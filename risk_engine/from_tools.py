"""Connects the data tools (data/weather.py, data/elevation.py) to the risk engine.

The agent calls the tools itself, then passes their results here:

    from risk_engine.from_tools import upstream_points, assess_from_tools

    ups = upstream_points(lat, lon)                       # [(label, lat, lon), ...]
    site = (get_weather(lat, lon), get_elevation(lat, lon))
    upstream = [(label, get_weather(a, b), get_elevation(a, b)) for label, a, b in ups]
    result = assess_from_tools(region, site, upstream)

This file only reshapes the tool results; every rule lives in risk_engine/assessment.py.
"""
from __future__ import annotations

import math
from datetime import datetime

from hydra_core.config import AREAS
from risk_engine.assessment import TZ, assess

NEAR_KM = 5  # a location this close to a known area uses that area's upstream points


def _distance_km(lat1, lon1, lat2, lon2) -> float:
    """Great-circle distance between two points (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def upstream_points(lat: float, lon: float) -> list[tuple[str, float, float]]:
    """Upstream points of the nearest known area, or [] if the location is not near one."""
    best, best_km = None, NEAR_KM
    for area in AREAS.values():
        km = _distance_km(lat, lon, area.site.lat, area.site.lon)
        if km <= best_km:
            best, best_km = area, km
    if best is None:
        return []
    return [(p.label, p.lat, p.lon) for p in best.upstream]


def _point(label: str, weather: dict, elevation: dict) -> dict:
    """One tool result pair -> one engine point. A failed tool gives an empty rain list (rejected later)."""
    weather = weather or {}
    ok = bool(weather.get("ok"))
    point = {
        "label": label,
        "precip_mm": weather.get("hourly_next_24h_mm") if ok else None,
        "elevation_m": elevation.get("elevation_m") if elevation and elevation.get("ok") else None,
    }
    if not ok:  # say why the weather tool failed, e.g. timeout, HTTP 429, outside_coverage_area
        point["error"] = f"weather tool failed: {weather.get('error') or 'no answer'}"
    elif point["precip_mm"] is None:
        point["error"] = "weather tool gave no hourly rain (old data.weather version or old cache)"
    return point


def _local(stamp: str) -> str:
    """Tool times are in UTC; show them in Jordan time (Asia/Amman)."""
    try:
        return datetime.fromisoformat(stamp).astimezone(TZ).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return stamp


def assess_from_tools(region: dict, site: tuple[dict, dict],
                      upstream: list[tuple[str, dict, dict]] | None = None) -> dict:
    """region = {"name", "lat", "lon"}; site = (weather, elevation); upstream = [(label, weather, elevation)]."""
    upstream = upstream or []
    results = [site[0], site[1]] + [r for _, w, e in upstream for r in (w, e)]
    used = [r for r in results if r and r.get("ok")]

    sources = sorted({r.get("source", "") for r in used if r.get("source")})
    stale = any(r.get("data_quality") == "stale" for r in used)
    times = [r.get("fetched_at") for r in used if r.get("fetched_at")]

    out = assess(
        region,
        _point(region.get("name", "Site"), *site),
        [_point(label, w, e) for label, w, e in upstream],
        sources,
        stale=stale,
        data_time=_local(min(times)) if times else None,
    )
    if not upstream:
        out["reasons"].append("No upstream points are known for this location; only the site itself was checked.")
    site_weather = site[0] or {}
    if site_weather.get("ok") is False and site_weather.get("error") == "outside_coverage_area":
        out["reasons"].append("The location is outside Jordan, which HYDRA covers.")
    return out
