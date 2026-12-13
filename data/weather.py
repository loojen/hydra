import json
import math
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timedelta, timezone

URL = "https://api.open-meteo.com/v1/forecast"
CACHE_DIR = Path(__file__).parent / "cache"


def valid_coords(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180

def in_jordan(lat, lon):
    return 29.18 <= float(lat) <= 33.38 and 34.88 <= float(lon) <= 39.30

def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0

def get_json(url, params):
    full = url + "?" + urllib.parse.urlencode(params, safe=",")
    with urllib.request.urlopen(full, timeout=10) as response:
        return json.load(response)


def fetch_with_cache(name, lat, lon, fetch):
    if not valid_coords(lat, lon):
        return {"ok": False, "data_quality": "unavailable", "error": "invalid_coordinates"}
    if not in_jordan(lat, lon):
        return {"ok": False, "data_quality": "unavailable", "error": "outside_coverage_area"}
    lat, lon = float(lat), float(lon)
    path = CACHE_DIR / f"{name}_{lat:.4f}_{lon:.4f}.json"
    try:
        result = fetch(lat, lon)
    except ValueError as error:
        return {"ok": False, "data_quality": "unavailable", "error": str(error)}
    except Exception as error:
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"ok": False, "data_quality": "unavailable", "error": str(error)}
        old.update(ok=True, data_quality="stale", error=str(error))
        return old
    result.update(ok=True, lat=lat, lon=lon, fetched_at=datetime.now(timezone.utc).isoformat(), data_quality="ok")
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        path.write_text(json.dumps(result), encoding="utf-8")
    except OSError:
        pass
    return result

def get_rain(lat, lon):
    data = get_json(URL, {
        "latitude": lat, "longitude": lon,
        "hourly": "precipitation", "daily": "precipitation_sum",
        "past_hours": 25, "forecast_hours": 25,
        "past_days": 3, "forecast_days": 3,
        "timezone": "UTC",
    })
    hourly = data.get("hourly") or {}
    times, precip = hourly.get("time"), hourly.get("precipitation")
    if not times or not precip or len(times) != len(precip):
        raise ValueError("incomplete_rain_data")

    now = datetime.now(timezone.utc)
    cutoff = now.replace(minute=0, second=0, microsecond=0)  # آخر ساعة مكتملة
    past, future = [], []
    for stamp, value in zip(times, precip):
        moment = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)
        if cutoff - timedelta(hours=24) <= moment < cutoff:
            past.append(value)
        elif cutoff <= moment < cutoff + timedelta(hours=24):
            future.append(value)
    for values in (past, future):
        if len(values) != 24 or any(not _is_number(v) for v in values):
            raise ValueError("incomplete_rain_data")

    block = data.get("daily") or {}
    dates, rain_mm = block.get("time"), block.get("precipitation_sum")
    if (not dates or not rain_mm or len(dates) != 6 or len(rain_mm) != 6
            or any(not _is_number(v) for v in rain_mm)):
        raise ValueError("incomplete_daily_rain_data")

    return {
        "rain_past_24h_mm": round(sum(past), 1),
        "rain_next_24h_mm": round(sum(future), 1),
        "max_hourly_next_24h_mm": max(future),
        "hourly_next_24h_mm": future,  # hour by hour, used by the risk engine
        "dates": dates, "rain_mm": rain_mm,
        "past_days": 3, "forecast_days": 3, "source": "Open-Meteo",
    }

def get_weather(lat, lon):
    return fetch_with_cache("weather", lat, lon, get_rain)


if __name__ == "__main__":
    print(get_weather(31.95, 35.93))
    print(get_weather(30.04, 31.24))   # القاهرة: لازم outside_coverage_area
    print(get_weather(999, 0))
