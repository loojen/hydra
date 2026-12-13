"""HYDRA risk engine: turns rainfall and elevation data into one of three results.

The engine only does arithmetic and rule checks. It never calls the internet and never uses
the language model, so the same input always gives the same result, and every result comes
with the reasons that produced it.

Input (one dict per point, from the weather and elevation tools):
    {"label": "Madaba", "lat": 31.718, "lon": 35.795,
     "elevation_m": 780,                      # optional, from the elevation tool
     "precip_mm": [0.0, 1.2, 4.5, ...]}      # hourly rain for the coming hours (None = missing)

Output (the shape the agent, the pages and the EOC already use):
    {"region", "risk_level", "reasons", "sources", "time", "data_quality", "details"}
    risk_level is one of: "Elevated Risk", "No Elevated Indicators", "Unable to Assess".
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from hydra_core.config import THRESHOLDS, Thresholds

ELEVATED = "Elevated Risk"
NOT_ELEVATED = "No Elevated Indicators"
UNABLE = "Unable to Assess"

WINDOW_HOURS = 6          # we look at the next 6 hours of forecast rain
TZ = ZoneInfo("Asia/Amman")


# ------------------------------------------------------------------ step 1: check the data
def check_point(point: dict, t: Thresholds = THRESHOLDS) -> tuple[bool, str]:
    """Is this point's rainfall series usable? Returns (ok, problem)."""
    if point.get("precip_mm") is None:
        return False, point.get("error") or "no forecast data"
    values = list(point.get("precip_mm"))[:WINDOW_HOURS]
    if len(values) < WINDOW_HOURS:
        return False, "fewer than 6 hours of forecast"
    present = [v for v in values if v is not None]
    if len(present) / WINDOW_HOURS < t.min_completeness:
        return False, "too many missing hours"
    if any(v < 0 or v > t.max_plausible_mm_h for v in present):
        return False, "impossible rainfall value"
    return True, ""


def total_and_peak(point: dict) -> tuple[float, float]:
    """Total rain over the window (mm) and the heaviest single hour (mm/h)."""
    values = [v for v in point["precip_mm"][:WINDOW_HOURS] if v is not None]
    return round(sum(values), 1), round(max(values, default=0.0), 1)


def drains_to_site(upstream: dict, site: dict) -> bool:
    """Water flows downhill: an 'upstream' point lower than the site cannot send water to it.
    If an elevation is missing we keep the point (we cannot prove it is lower)."""
    up, down = upstream.get("elevation_m"), site.get("elevation_m")
    if up is None or down is None:
        return True
    return up > down


# ------------------------------------------------------------------ step 2: apply the rules
def assess(region: dict, site: dict, upstream: list[dict], sources: list[str],
           stale: bool = False, data_time: str | None = None, t: Thresholds = THRESHOLDS) -> dict:
    """Run the full assessment for one site and its upstream points."""
    reasons: list[str] = []
    details: dict = {"window_hours": WINDOW_HOURS, "points": []}

    site_ok, problem = check_point(site, t)
    if not site_ok:
        reasons.append(f"Site data rejected ({problem}).")

    good_upstream = []
    for p in upstream:
        ok, problem = check_point(p, t)
        if not ok:
            reasons.append(f"{p.get('label', 'Upstream point')}: data rejected ({problem}).")
        elif not drains_to_site(p, site):
            reasons.append(f"{p.get('label', 'Upstream point')}: lower than the site, so it is not counted as upstream.")
        else:
            good_upstream.append(p)

    # Without the site and without any upstream point there is nothing to judge.
    if not site_ok and not good_upstream:
        return _result(region, UNABLE, reasons + ["No usable rainfall data, so the risk cannot be assessed."],
                       sources, "unavailable", data_time, details)

    site_total, site_peak = total_and_peak(site) if site_ok else (0.0, 0.0)
    if site_ok:
        details["points"].append({"label": site.get("label", "Site"), "role": "site",
                                  "total_mm": site_total, "peak_mm_h": site_peak})
    for p in good_upstream:
        total, peak = total_and_peak(p)
        details["points"].append({"label": p.get("label", "Upstream point"), "role": "upstream",
                                  "total_mm": total, "peak_mm_h": peak})

    triggers = []
    for pt in details["points"]:
        where = f"{pt['label']} ({pt['role']})"
        # Rule A: a lot of rain in 6 hours anywhere in the catchment
        if pt["total_mm"] >= t.high:
            level = "severe" if pt["total_mm"] >= t.severe else "heavy"
            triggers.append(f"{where}: {level} rain, {pt['total_mm']} mm in the next {WINDOW_HOURS} h "
                            f"(limit {t.high} mm).")
        # Rule B: a short, very intense burst
        if pt["peak_mm_h"] >= t.intensity_high:
            triggers.append(f"{where}: intense burst of {pt['peak_mm_h']} mm in one hour "
                            f"(limit {t.intensity_high} mm/h).")

    # Rule C: the HYDRA case - rain upstream while the sky above the site is clear
    if site_ok and good_upstream:
        up_max = max(pt["total_mm"] for pt in details["points"] if pt["role"] == "upstream")
        if up_max >= t.moderate and up_max >= t.upstream_contrast_ratio * max(site_total, 0.1):
            triggers.append(f"Rain upstream ({up_max} mm) is at least {t.upstream_contrast_ratio:g}x the rain at "
                            f"the site ({site_total} mm): water can arrive under clear skies.")

    level = ELEVATED if triggers else NOT_ELEVATED
    if not triggers:
        reasons.append(f"No rule was triggered: the highest 6-hour total is "
                       f"{max(pt['total_mm'] for pt in details['points'])} mm (limit {t.high} mm).")
    quality = "stale" if stale else "ok"
    if stale:
        reasons.append("Live data was unavailable; this uses the last saved data and may be out of date.")
    return _result(region, level, triggers + reasons, sources, quality, data_time, details)


def _result(region, level, reasons, sources, quality, data_time, details) -> dict:
    return {
        "region": region,
        "risk_level": level,
        "reasons": reasons,
        "sources": list(sources),
        "time": data_time or datetime.now(TZ).isoformat(timespec="seconds"),
        "data_quality": quality,
        "details": details,
    }
