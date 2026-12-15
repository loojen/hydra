"""Weather data access, validation, fallback providers, and disk cache for HYDRA."""

import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

URL = "https://api.open-meteo.com/v1/forecast"
HISTORICAL_URL = "https://archive-api.open-meteo.com/v1/archive"
CACHE_DIR = Path(__file__).parent / "cache"
WEATHER_FRESH_S = 30 * 60
REQUEST_TIMEOUT_S = 12
MAX_RETRIES = 2

# Backup forecast provider. MET Norway requires an identifying User-Agent and attribution.
MET_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"


class NoLandError(ValueError):
    """The requested point has no land elevation (a valid sea result)."""


def met_headers():
    contact = os.getenv("MET_CONTACT", "").strip()
    return {"User-Agent": f"HYDRA-flood-risk/1.0 ({contact})".strip()}


# Kept for compatibility with code that may import the old constant.
MET_HEADERS = met_headers()


def valid_coords(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError, OverflowError):
        return False
    return (math.isfinite(lat) and math.isfinite(lon)
            and -90 <= lat <= 90 and -180 <= lon <= 180)


def in_jordan(lat, lon):
    """Return whether a coordinate is inside the approximate Jordan bounding box."""
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError, OverflowError):
        return False
    return 29.18 <= lat <= 33.38 and 34.88 <= lon <= 39.30


def _is_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def get_json(url, params, headers=None):
    """GET JSON with bounded retries for rate limits and temporary server failures."""
    full_url = url + "?" + urllib.parse.urlencode(params, safe=",")
    request_headers = {"Accept": "application/json"}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(full_url, headers=request_headers)

    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_S) as response:
                payload = json.load(response)
            if not isinstance(payload, dict):
                raise ValueError("invalid_api_response")
            if payload.get("error"):
                raise ValueError(str(payload.get("reason") or "provider_error"))
            return payload
        except urllib.error.HTTPError as error:
            retryable = error.code == 429 or 500 <= error.code < 600
            if not retryable or attempt >= MAX_RETRIES:
                raise
            retry_after = error.headers.get("Retry-After") if error.headers else None
            try:
                delay = min(max(float(retry_after), 1.0), 8.0) if retry_after else 2 ** attempt
            except (TypeError, ValueError):
                delay = 2 ** attempt
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt >= MAX_RETRIES:
                raise
            time.sleep(2 ** attempt)


def _parse_timestamp(value):
    if not isinstance(value, str):
        raise ValueError("invalid_timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _age_minutes(data, fallback_path=None):
    try:
        fetched = _parse_timestamp(data["fetched_at"])
        return max(0, int((datetime.now(timezone.utc) - fetched).total_seconds() // 60))
    except (KeyError, TypeError, ValueError, OverflowError):
        if fallback_path is not None:
            try:
                return max(0, int((time.time() - fallback_path.stat().st_mtime) // 60))
            except OSError:
                pass
        return None


def _cache_is_complete(data, complete):
    return isinstance(data, dict) and bool(complete(data))


def fetch_with_cache(name, lat, lon, fetch, fresh_for=0, complete=lambda data: True):
    """Fetch data with coordinate validation, freshness metadata, and offline fallback.

    Fresh cache entries are reused. If the provider is unavailable, a complete older
    entry may be returned with ``data_quality='stale'`` so callers can distinguish it.
    """
    if not valid_coords(lat, lon):
        return {"ok": False, "data_quality": "unavailable", "error": "invalid_coordinates"}

    lat, lon = float(lat), float(lon)
    outside = not in_jordan(lat, lon)  # informational only; global coordinates are allowed
    safe_name = "".join(ch for ch in str(name) if ch.isalnum() or ch in "-_" )
    if not safe_name:
        return {"ok": False, "data_quality": "unavailable", "error": "invalid_cache_name"}
    path = CACHE_DIR / f"{safe_name}_{lat:.4f}_{lon:.4f}.json"

    saved = None
    try:
        candidate = json.loads(path.read_text(encoding="utf-8"))
        if _cache_is_complete(candidate, complete):
            saved = candidate
            age_seconds = max(0, time.time() - path.stat().st_mtime)
            if fresh_for and age_seconds < fresh_for:
                result = dict(saved)
                result.update(ok=True, data_quality="ok", outside_jordan=outside,
                              from_cache=True, age_minutes=_age_minutes(saved, path))
                return result
    except (OSError, ValueError, TypeError):
        saved = None

    try:
        result = fetch(lat, lon)
        if not isinstance(result, dict) or not _cache_is_complete(result, complete):
            raise ValueError("incomplete_data")
    except NoLandError as error:
        return {"ok": False, "data_quality": "unavailable", "error": str(error),
                "outside_jordan": outside, "from_cache": False}
    except Exception as error:
        if saved is None:
            return {"ok": False, "data_quality": "unavailable", "error": str(error),
                    "outside_jordan": outside, "from_cache": False}
        stale = dict(saved)
        stale.update(ok=True, data_quality="stale", error=str(error),
                     outside_jordan=outside, from_cache=True,
                     age_minutes=_age_minutes(saved, path))
        return stale

    result = dict(result)
    result.update(ok=True, lat=lat, lon=lon,
                  fetched_at=datetime.now(timezone.utc).isoformat(),
                  data_quality="ok", outside_jordan=outside,
                  from_cache=False, age_minutes=0)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_suffix(path.suffix + ".tmp")
        temp_path.write_text(json.dumps(result, allow_nan=False), encoding="utf-8")
        temp_path.replace(path)  # atomic replacement avoids partially written cache files
    except (OSError, TypeError, ValueError):
        # The live API result remains usable even if the cache cannot be written.
        pass
    return result


def get_rain(lat, lon):
    """Use Open-Meteo first, then MET Norway if the primary source fails."""
    try:
        return get_rain_open_meteo(lat, lon)
    except Exception as first_error:
        try:
            return get_rain_met(lat, lon)
        except Exception as second_error:
            raise RuntimeError(
                f"Open-Meteo: {first_error}; MET Norway: {second_error}"
            ) from second_error


def get_rain_met(lat, lon):
    data = get_json(MET_URL, {"lat": f"{lat:.4f}", "lon": f"{lon:.4f}"}, met_headers())
    series = (data.get("properties") or {}).get("timeseries") or []
    if not isinstance(series, list):
        raise ValueError("incomplete_rain_data")

    cutoff = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    hourly = {}
    for item in series:
        try:
            moment = _parse_timestamp(item.get("time"))
            value = (((item.get("data") or {}).get("next_1_hours") or {})
                     .get("details") or {}).get("precipitation_amount")
        except (AttributeError, TypeError, ValueError):
            continue
        if cutoff <= moment < cutoff + timedelta(hours=24) and _is_number(value):
            hourly[moment] = float(value)

    future = [hourly.get(cutoff + timedelta(hours=hour)) for hour in range(24)]
    if any(value is None for value in future):
        raise ValueError("incomplete_rain_data")
    return {
        "rain_past_24h_mm": None,  # MET Norway forecast endpoint does not provide past rainfall.
        "rain_next_24h_mm": round(sum(future), 1),
        "max_hourly_next_24h_mm": max(future),
        "hourly_next_24h_mm": future,
        "dates": [], "rain_mm": [], "past_days": 0, "forecast_days": 1,
        "source": "MET Norway (api.met.no, CC BY 4.0)",
    }


def get_rain_open_meteo(lat, lon):
    data = get_json(URL, {
        "latitude": lat, "longitude": lon,
        "hourly": "precipitation", "daily": "precipitation_sum",
        "past_hours": 25, "forecast_hours": 25,
        "past_days": 3, "forecast_days": 3, "timezone": "UTC",
    })
    hourly = data.get("hourly") or {}
    times, precipitation = hourly.get("time"), hourly.get("precipitation")
    if (not isinstance(times, list) or not isinstance(precipitation, list)
            or len(times) != len(precipitation) or not times):
        raise ValueError("incomplete_rain_data")

    cutoff = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    past_by_hour, future_by_hour = {}, {}
    for stamp, value in zip(times, precipitation):
        moment = _parse_timestamp(stamp)
        if not _is_number(value):
            raise ValueError("invalid_rain_value")
        if cutoff - timedelta(hours=24) <= moment < cutoff:
            past_by_hour[moment] = float(value)
        elif cutoff <= moment < cutoff + timedelta(hours=24):
            future_by_hour[moment] = float(value)

    expected_past = [cutoff - timedelta(hours=h) for h in range(24, 0, -1)]
    expected_future = [cutoff + timedelta(hours=h) for h in range(24)]
    if any(moment not in past_by_hour for moment in expected_past + expected_future):
        raise ValueError("incomplete_rain_data")
    past = [past_by_hour[moment] for moment in expected_past]
    future = [future_by_hour[moment] for moment in expected_future]

    daily = data.get("daily") or {}
    dates, rain_mm = daily.get("time"), daily.get("precipitation_sum")
    if (not isinstance(dates, list) or not isinstance(rain_mm, list)
            or len(dates) != len(rain_mm) or not dates
            or any(not isinstance(day, str) for day in dates)
            or any(not _is_number(value) for value in rain_mm)):
        raise ValueError("incomplete_daily_rain_data")

    return {
        "rain_past_24h_mm": round(sum(past), 1),
        "rain_next_24h_mm": round(sum(future), 1),
        "max_hourly_next_24h_mm": max(future),
        "hourly_next_24h_mm": future,
        "dates": dates, "rain_mm": [float(value) for value in rain_mm],
        "past_days": 3, "forecast_days": 3, "source": "Open-Meteo",
    }


def get_historical_rain(lat, lon, start_date, end_date):
    """Fetch daily historical precipitation from Open-Meteo Archive API.

    Dates must be ISO ``YYYY-MM-DD`` strings. This helper is separate from the
    live forecast path and does not change the data contract used by the risk engine.
    """
    if not valid_coords(lat, lon):
        return {"ok": False, "data_quality": "unavailable", "error": "invalid_coordinates"}
    try:
        start = date.fromisoformat(str(start_date))
        end = date.fromisoformat(str(end_date))
    except (TypeError, ValueError):
        return {"ok": False, "data_quality": "unavailable", "error": "invalid_date_range"}
    if end < start:
        return {"ok": False, "data_quality": "unavailable", "error": "invalid_date_range"}

    data = get_json(HISTORICAL_URL, {
        "latitude": float(lat), "longitude": float(lon),
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "daily": "precipitation_sum", "timezone": "UTC",
    })
    daily = data.get("daily") or {}
    dates, rainfall = daily.get("time"), daily.get("precipitation_sum")
    expected_days = (end - start).days + 1
    if (not isinstance(dates, list) or not isinstance(rainfall, list)
            or len(dates) != expected_days or len(rainfall) != expected_days
            or any(not _is_number(value) for value in rainfall)):
        raise ValueError("incomplete_historical_rain_data")
    return {
        "ok": True, "lat": float(lat), "lon": float(lon),
        "dates": dates, "rain_mm": [float(value) for value in rainfall],
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "source": "Open-Meteo Historical Weather API",
        "data_quality": "ok",
    }


def get_weather(lat, lon):
    return fetch_with_cache("weather", lat, lon, get_rain,
                            fresh_for=WEATHER_FRESH_S)


if __name__ == "__main__":
    print(get_weather(31.95, 35.93))
    print(get_weather(30.04, 31.24))
    print(get_weather(999, 0))
