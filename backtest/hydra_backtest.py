#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HYDRA rules backtest (hindcast)
===============================

What it does
------------
Re-implements the HYDRA risk engine (risk_engine/assessment.py of
github.com/loojen/hydra, checked at commit a703f22 of 2026-12-24) rule for rule,
and runs it hour by hour on historical hourly rainfall from the Open-Meteo
archive (https://archive-api.open-meteo.com/v1/archive).

The archive is treated as a PERFECT FORECAST: at every hour t the engine is shown
the rain of the hourly time stamps t .. t+5, exactly the way the live system is
shown the first 6 values of its 24-hour Open-Meteo forecast (data/weather.py).
Each region uses its own site and upstream points, like monitor.py does.

Two rainfall datasets are run separately:
  * ecmwf_ifs  ECMWF IFS analysis archive on Open-Meteo, ~9 km grid, from 2017
  * era5       ECMWF ERA5 reanalysis, 0.25 degree grid (~25-30 km)

Neither is a forecast. This tests the RULES (would they have fired if the
forecast had been right, and how often), not forecast skill. Coarse grids
smooth out convective downpours, so real peaks were probably higher.

Usage
-----
  python hydra_backtest.py                        # built-in copy of the config (commit a703f22)
  python hydra_backtest.py --repo PATH/TO/hydra   # read areas + thresholds from the team's
                                                  # hydra_core/config.py (parsed, never run)
  python hydra_backtest.py --winters 2017 2024    # first and last winter (start years)
  python hydra_backtest.py --no-winters           # only the 2018 events (quick)

Standard library only (Python 3.9+). Answers from the API are cached in ./cache
(delete it to fetch again); results go to ./results. The free Open-Meteo API is
for non-commercial use; the script paces itself to its 600-calls-a-minute limit.

Time zone: data is fetched in UTC (the live system does the same) and converted
to Jordan time here, because Jordan changed its UTC offset several times in
these years (summer time until 2022, permanent UTC+3 since).
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE_DIR = HERE / "cache"
RESULTS_DIR = HERE / "results"

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
USER_AGENT = "hydra-backtest/1.0"
MODELS = ("ecmwf_ifs", "era5")
MODEL_NOTE = {
    "ecmwf_ifs": "ECMWF IFS analysis archive (Open-Meteo), ~9 km grid, from 2017",
    "era5": "ECMWF ERA5 reanalysis, 0.25 degree grid (~25-30 km)",
}
CALLS_PER_MINUTE = 600          # Open-Meteo free tier
CALL_BUDGET_PER_REQUEST = 520   # keep each request comfortably under one minute of budget

ELEVATED, NOT_ELEVATED, UNABLE = "Elevated Risk", "No Elevated Indicators", "Unable to Assess"

# Events checked hour by hour (Jordan local time).
# Flood time for 25 Oct 2018: Al Mamlaka TV timeline - the sky clouded over and
# "everything changed" at about 13:45; civil defence got the first call at 14:33.
# (AFP quoted the operation commander: heavy rain from about 15:00, flood "within an hour".)
EVENTS = (
    {"id": "2018-10-25", "title": "Dead Sea / Zarqa Ma'in flood of 25 Oct 2018",
     "start": "2018-10-20T00:00", "end": "2018-10-28T23:00", "flood_local": "2018-10-25T13:45"},
    {"id": "2018-11-09", "title": "Floods of 9 Nov 2018 (Madaba, Petra and others)",
     "start": "2018-11-05T00:00", "end": "2018-11-12T23:00", "flood_local": None},
)
CHART_AREA = "zarqa_main"
CHART_START, CHART_END = "2018-10-24T00:00", "2018-10-26T23:00"


# ----------------------------------------------------------------------------- config
@dataclass(frozen=True)
class Point:
    lat: float
    lon: float
    label: str = ""

    @property
    def key(self) -> str:
        return f"{self.lat:.4f},{self.lon:.4f}"


@dataclass(frozen=True)
class Area:
    id: str
    name_en: str
    name_ar: str
    site: Point
    upstream: tuple


# Copy of hydra_core/config.py at commit a703f22 (2026-12-24). Use --repo to read the live file.
SNAPSHOT_SOURCE = "built-in copy of hydra_core/config.py, commit a703f22 (2026-12-24)"
SNAPSHOT_AREAS = (
    Area("zarqa_main", "Wadi Zarqa Ma'in (pilot basin)", "وادي زرقاء ماعين (الحوض التجريبي)",
         Point(31.615, 35.585, "Zarqa Ma'in outlet / Dead Sea road"),
         (Point(31.685, 35.735, "Ma'in"), Point(31.718, 35.795, "Madaba"),
          Point(31.640, 35.680, "Upper Zarqa Ma'in"), Point(31.790, 35.810, "Hisban"))),
    Area("dead_sea", "Dead Sea (Sweimeh)", "البحر الميت (السويمة)",
         Point(31.785, 35.590, "Sweimeh"),
         (Point(31.870, 35.820, "Na'ur"), Point(31.980, 35.750, "Wadi Shu'ayb"),
          Point(31.760, 35.700, "Siyagha / lower Wadi Hisban"))),
    Area("amman", "Amman", "عمّان",
         Point(31.952, 35.934, "Downtown Amman (Ras al-Ain)"),
         (Point(31.990, 35.860, "Sweileh"), Point(31.900, 35.880, "Wadi as-Seer"))),
    Area("zarqa", "Zarqa", "الزرقاء",
         Point(32.072, 36.088, "Zarqa city"),
         (Point(31.985, 35.960, "Amman (Seil Amman)"), Point(32.020, 36.030, "Russeifa"))),
    Area("irbid", "Irbid", "إربد",
         Point(32.556, 35.850, "Irbid city"),
         (Point(32.480, 35.860, "Huwwara"),)),
    Area("madaba", "Madaba", "مادبا",
         Point(31.718, 35.795, "Madaba city"),
         (Point(31.770, 35.830, "Hisban plateau"), Point(31.690, 35.840, "East Madaba"))),
    Area("mujib", "Wadi Mujib", "وادي الموجب",
         Point(31.466, 35.572, "Mujib outlet"),
         (Point(31.500, 35.780, "Dhiban"), Point(31.350, 35.750, "Upper Mujib"),
          Point(31.420, 35.900, "Wadi Wala junction"))),
    Area("petra", "Petra (Wadi Musa)", "البترا (وادي موسى)",
         Point(30.322, 35.444, "Petra Siq"),
         (Point(30.320, 35.480, "Wadi Musa town"), Point(30.300, 35.520, "Taybeh road"))),
    Area("aqaba", "Aqaba", "العقبة",
         Point(29.532, 35.006, "Aqaba city"),
         (Point(29.650, 35.080, "Wadi Yutm"), Point(29.800, 35.250, "Upper Wadi Yutm"))),
)
SNAPSHOT_THRESHOLDS = {
    "moderate": 5.0, "high": 15.0, "severe": 30.0, "intensity_moderate": 8.0,
    "intensity_high": 20.0, "upstream_contrast_ratio": 2.0,
    "min_completeness": 0.9, "max_plausible_mm_h": 150.0,
}
SNAPSHOT_WINDOW_HOURS = 6


def load_repo_config(repo: Path):
    """Read areas, thresholds and the window length from the team's files without running them."""
    cfg_path = repo / "hydra_core" / "config.py"
    tree = ast.parse(cfg_path.read_text(encoding="utf-8"), filename=str(cfg_path))

    def lit(node):
        return ast.literal_eval(node)

    def point(node) -> Point:
        if not (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Point"):
            raise ValueError(f"expected Point(...) at line {getattr(node, 'lineno', '?')}")
        args = [lit(a) for a in node.args]
        kw = {k.arg: lit(k.value) for k in node.keywords}
        lat = args[0] if len(args) > 0 else kw["lat"]
        lon = args[1] if len(args) > 1 else kw["lon"]
        label = args[2] if len(args) > 2 else kw.get("label", "")
        return Point(float(lat), float(lon), str(label))

    found, thresholds = [], {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Area":
            kw = {k.arg: k.value for k in node.keywords}
            area = Area(lit(kw["id"]), lit(kw["name_en"]) if "name_en" in kw else "",
                        lit(kw["name_ar"]) if "name_ar" in kw else "",
                        point(kw["site"]), tuple(point(e) for e in kw["upstream"].elts))
            found.append((node.lineno, area))
        elif isinstance(node, ast.ClassDef) and node.name == "Thresholds":
            for stmt in node.body:
                if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value:
                    thresholds[stmt.target.id] = float(lit(stmt.value))
    if not found:
        raise ValueError(f"no Area(...) entries found in {cfg_path}")
    missing = set(SNAPSHOT_THRESHOLDS) - set(thresholds)
    if missing:
        raise ValueError(f"thresholds missing from {cfg_path}: {sorted(missing)}")

    window = SNAPSHOT_WINDOW_HOURS
    asm_path = repo / "risk_engine" / "assessment.py"
    if asm_path.exists():
        for node in ast.parse(asm_path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "WINDOW_HOURS" for t in node.targets):
                window = int(lit(node.value))
    areas = tuple(a for _, a in sorted(found, key=lambda x: x[0]))
    return areas, thresholds, window, f"parsed from {cfg_path}"


# ----------------------------------------------------------------------------- Jordan time
try:
    from zoneinfo import ZoneInfo
    _AMMAN = ZoneInfo("Asia/Amman")
except Exception:  # Windows without the tzdata package
    _AMMAN = None

# Asia/Amman UTC-offset changes (UTC instant, new offset), from the Windows time zone data;
# used only when Python has no time zone database. Valid for 2017 onwards.
_AMMAN_CHANGES = [(datetime.fromisoformat(s), h) for s, h in (
    ("2017-03-30T22:00", 3), ("2017-10-26T22:00", 2), ("2018-03-29T22:00", 3),
    ("2018-10-25T22:00", 2), ("2019-03-28T22:00", 3), ("2019-10-24T22:00", 2),
    ("2020-03-26T22:00", 3), ("2020-10-29T22:00", 2), ("2021-03-25T22:00", 3),
    ("2021-10-28T22:00", 2), ("2022-02-24T22:00", 3))]


def amman_offset(utc: datetime) -> int:
    if _AMMAN is not None:
        return int(utc.replace(tzinfo=timezone.utc).astimezone(_AMMAN).utcoffset().total_seconds() // 3600)
    offset = 2
    for instant, hours in _AMMAN_CHANGES:
        if utc >= instant:
            offset = hours
        else:
            break
    return offset


def to_local(utc: datetime) -> datetime:
    return utc + timedelta(hours=amman_offset(utc))


def utc_hours_for_local_range(start_local: datetime, end_local: datetime) -> list[datetime]:
    """Every UTC hour whose Jordan local time falls in [start_local, end_local]."""
    t, last, out = start_local - timedelta(hours=4), end_local - timedelta(hours=1), []
    while t <= last:
        if start_local <= to_local(t) <= end_local:
            out.append(t)
        t += timedelta(hours=1)
    return out


# ----------------------------------------------------------------------------- HTTP + cache
def http_json(url: str, params: dict, tries: int = 8):
    full = url + "?" + urllib.parse.urlencode(params, safe=",")
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(full, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", "replace")[:300]
            if err.code == 429:
                if "daily" in body.lower():
                    raise RuntimeError(f"Open-Meteo daily limit reached: {body}") from err
                if "hourly" in body.lower():
                    now = datetime.now(timezone.utc)
                    wait = (60 - now.minute) * 60 + 60
                else:
                    wait = 65
                print(f"    rate limit ({body.strip()}), waiting {wait} s", flush=True)
                time.sleep(wait)
                continue
            if 500 <= err.code < 600 and attempt < tries:
                print(f"    server error {err.code}, retrying", flush=True)
                time.sleep(10 * attempt)
                continue
            raise RuntimeError(f"HTTP {err.code} from Open-Meteo: {body}") from err
        except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
            if attempt >= tries:
                raise
            print(f"    network error ({err}), retrying", flush=True)
            time.sleep(10 * attempt)
    raise RuntimeError("Open-Meteo did not answer")


def fetch_archive(points: list[Point], model: str, start: str, end: str) -> list[dict]:
    """Hourly precipitation (UTC) for several points; cached on disk; paced to the free tier."""
    ident = json.dumps([[p.key for p in points], model, start, end])
    path = CACHE_DIR / f"archive_{model}_{start}_{end}_{hashlib.sha1(ident.encode()).hexdigest()[:12]}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    params = {
        "latitude": ",".join(f"{p.lat:.4f}" for p in points),
        "longitude": ",".join(f"{p.lon:.4f}" for p in points),
        "start_date": start, "end_date": end,
        "hourly": "precipitation", "models": model, "timezone": "GMT",
    }
    data = http_json(ARCHIVE_URL, params)
    data = data if isinstance(data, list) else [data]
    if len(data) != len(points):
        raise RuntimeError(f"expected {len(points)} locations, got {len(data)}")
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    weight = len(points) * max(1.0, days / 14)
    time.sleep(min(75.0, max(1.0, weight / CALLS_PER_MINUTE * 60 * 1.15)))
    return data


def fetch_elevations(points: dict[str, Point]) -> dict[str, float | None]:
    """Copernicus DEM elevation through Open-Meteo, as data/elevation.py uses (centre value)."""
    path = CACHE_DIR / "elevation.json"
    cached = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    missing = [k for k in points if k not in cached]
    for i in range(0, len(missing), 100):
        part = missing[i:i + 100]
        data = http_json(ELEVATION_URL, {
            "latitude": ",".join(f"{points[k].lat:.6f}" for k in part),
            "longitude": ",".join(f"{points[k].lon:.6f}" for k in part),
        })
        for k, value in zip(part, data.get("elevation") or []):
            cached[k] = value
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cached, indent=1), encoding="utf-8")
    return {k: cached.get(k) for k in points}


# ----------------------------------------------------------------------------- the engine
class Engine:
    """Line-by-line re-implementation of risk_engine/assessment.py (check_point, total_and_peak,
    drains_to_site, assess). Same thresholds, same rounding, same three outcomes."""

    def __init__(self, thresholds: dict, window: int):
        self.t, self.W = thresholds, window

    def check_point(self, values) -> bool:
        if values is None:
            return False
        values = list(values)[: self.W]
        if len(values) < self.W:
            return False
        present = [v for v in values if v is not None]
        if len(present) / self.W < self.t["min_completeness"]:
            return False
        if any(v < 0 or v > self.t["max_plausible_mm_h"] for v in present):
            return False
        return True

    def total_and_peak(self, values):
        vals = [v for v in values[: self.W] if v is not None]
        return round(sum(vals), 1), round(max(vals, default=0.0), 1)

    @staticmethod
    def drains_to_site(up_elev, site_elev) -> bool:
        if up_elev is None or site_elev is None:
            return True
        return up_elev > site_elev

    def assess(self, site_vals, site_elev, upstream):
        """upstream = [(label, values, elevation)]; returns the level and which rules fired."""
        t = self.t
        site_ok = self.check_point(site_vals)
        good = [(lab, vals) for lab, vals, elev in upstream
                if self.check_point(vals) and self.drains_to_site(elev, site_elev)]
        res = {"level": UNABLE, "A": False, "B": False, "C": False, "severe": False,
               "site_total": None, "up_totals": {}, "up_max": None, "up_max_label": "", "peak": None}
        if not site_ok and not good:
            return res
        points = []
        site_total = 0.0
        if site_ok:
            site_total, site_peak = self.total_and_peak(site_vals)
            res["site_total"] = site_total
            points.append(("site", "site", site_total, site_peak))
        for lab, vals in good:
            total, peak = self.total_and_peak(vals)
            res["up_totals"][lab] = total
            points.append((lab, "upstream", total, peak))
        for lab, role, total, peak in points:
            if total >= t["high"]:                       # rule A
                res["A"] = True
                if total >= t["severe"]:
                    res["severe"] = True
            if peak >= t["intensity_high"]:              # rule B
                res["B"] = True
        if site_ok and good:                             # rule C
            up_label, up_max = max(((lab, tot) for lab, role, tot, _ in points if role == "upstream"),
                                   key=lambda x: x[1])
            res["up_max"], res["up_max_label"] = up_max, up_label
            if up_max >= t["moderate"] and up_max >= t["upstream_contrast_ratio"] * max(site_total, 0.1):
                res["C"] = True
        elif res["up_totals"]:
            res["up_max_label"], res["up_max"] = max(res["up_totals"].items(), key=lambda x: x[1])
        res["peak"] = max(p[3] for p in points)
        res["level"] = ELEVATED if (res["A"] or res["B"] or res["C"]) else NOT_ELEVATED
        return res


# ----------------------------------------------------------------------------- data plumbing
def unique_points(areas) -> dict[str, Point]:
    pts = {}
    for a in areas:
        for p in (a.site, *a.upstream):
            pts.setdefault(p.key, p)
    return pts


def probe_cells(points: dict[str, Point], model: str) -> dict[str, dict]:
    """Which grid cell the API uses for each point (and a short series to prove shared cells match)."""
    keys = list(points)
    data = fetch_archive([points[k] for k in keys], model, "2018-10-24", "2018-10-26")
    return {k: {"cell_lat": d.get("latitude"), "cell_lon": d.get("longitude"),
                "dem_m": d.get("elevation"), "probe": tuple(d["hourly"]["precipitation"])}
            for k, d in zip(keys, data)}


def representatives(cells: dict[str, dict]) -> dict[str, list[str]]:
    """Points in the same cell with an identical series are fetched once."""
    groups: dict[tuple, list[str]] = {}
    for k, c in cells.items():
        groups.setdefault((c["cell_lat"], c["cell_lon"], c["probe"]), []).append(k)
    return {members[0]: members for members in groups.values()}


def load_range(store: dict, model: str, reps: dict[str, list[str]], points: dict[str, Point],
               start: str, end: str) -> None:
    rep_keys = list(reps)
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    per_location = max(1.0, days / 14)
    chunk = max(1, int(CALL_BUDGET_PER_REQUEST // per_location))
    for i in range(0, len(rep_keys), chunk):
        part = rep_keys[i:i + chunk]
        print(f"  {model}: {start} .. {end}, {len(part)} grid cells", flush=True)
        data = fetch_archive([points[k] for k in part], model, start, end)
        for k, d in zip(part, data):
            hourly = d.get("hourly") or {}
            series = {datetime.fromisoformat(s): (None if v is None else float(v))
                      for s, v in zip(hourly.get("time", []), hourly.get("precipitation", []))}
            for member in reps[k]:
                store.setdefault(model, {}).setdefault(member, {}).update(series)


def run(engine: Engine, areas, model: str, store: dict, elev: dict, hours: list[datetime]):
    """Yield (utc_hour, area, result) for every hour and area, as the monitor would."""
    series = store.get(model, {})
    prepared = []
    for a in areas:
        prepared.append((a, series.get(a.site.key, {}), elev.get(a.site.key),
                         [(p.label, series.get(p.key, {}), elev.get(p.key)) for p in a.upstream]))
    W = engine.W
    for t in hours:
        window = [t + timedelta(hours=h) for h in range(W)]
        for a, site_series, site_elev, ups in prepared:
            site_vals = [site_series.get(x) for x in window]
            up_vals = [(lab, [ser.get(x) for x in window], el) for lab, ser, el in ups]
            yield t, a, engine.assess(site_vals, site_elev, up_vals)


def fmt(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:   # utf-8-sig: Excel shows Arabic correctly
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def episodes(times_local: list[datetime]) -> list[tuple[datetime, datetime]]:
    """Merge consecutive elevated hours into (first, last) episodes."""
    out = []
    for t in sorted(times_local):
        if out and t - out[-1][1] <= timedelta(hours=1):
            out[-1] = (out[-1][0], t)
        else:
            out.append((t, t))
    return out


# ----------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description="Backtest the HYDRA risk rules on historical rainfall.")
    ap.add_argument("--repo", type=Path, help="path to a checkout of github.com/loojen/hydra")
    ap.add_argument("--winters", type=int, nargs=2, metavar=("FIRST", "LAST"), default=(2017, 2024),
                    help="start years of the first and last winter (Oct-Apr) to count")
    ap.add_argument("--no-winters", action="store_true", help="only run the 2018 events")
    ap.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    args = ap.parse_args()

    if args.repo:
        areas, thresholds, window, source = load_repo_config(args.repo)
    else:
        areas, thresholds, window, source = SNAPSHOT_AREAS, dict(SNAPSHOT_THRESHOLDS), SNAPSHOT_WINDOW_HOURS, SNAPSHOT_SOURCE
    engine = Engine(thresholds, window)
    points = unique_points(areas)
    print(f"Config: {source}; {len(areas)} areas, {len(points)} distinct points, window {window} h")
    print(f"Thresholds: {thresholds}")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    elev = fetch_elevations(points)
    store: dict = {}
    cell_rows, reps_by_model = [], {}
    for model in args.models:
        cells = probe_cells(points, model)
        reps_by_model[model] = representatives(cells)
        for a in areas:
            site_cell = (cells[a.site.key]["cell_lat"], cells[a.site.key]["cell_lon"])
            for role, p in [("site", a.site)] + [("upstream", q) for q in a.upstream]:
                c = cells[p.key]
                cell_rows.append({
                    "model": model, "area_id": a.id, "area_ar": a.name_ar, "role": role, "label": p.label,
                    "lat": p.lat, "lon": p.lon, "elevation_m": elev.get(p.key),
                    "counted_as_upstream": "" if role == "site" else Engine.drains_to_site(elev.get(p.key), elev.get(a.site.key)),
                    "grid_cell_lat": c["cell_lat"], "grid_cell_lon": c["cell_lon"],
                    "same_cell_as_site": "" if role == "site" else (c["cell_lat"], c["cell_lon"]) == site_cell,
                })
        print(f"{model}: {len(points)} points fall in {len(reps_by_model[model])} distinct grid series")
    write_csv(RESULTS_DIR / "grid_cells.csv", cell_rows)

    # ------------------------------------------------------------------ 2018 events
    for model in args.models:
        load_range(store, model, reps_by_model[model], points, "2018-10-18", "2018-11-14")

    hourly_rows, summary_rows, chart_rows = [], [], []
    for ev in EVENTS:
        start_l, end_l = datetime.fromisoformat(ev["start"]), datetime.fromisoformat(ev["end"])
        hours = utc_hours_for_local_range(start_l, end_l)
        flood = datetime.fromisoformat(ev["flood_local"]) if ev["flood_local"] else None
        for model in args.models:
            per_area: dict[str, dict] = {a.id: {"elev": [], "rules": set(), "site_max": (0.0, None),
                                                "up_max": (0.0, None, ""), "peak": (0.0, None), "unable": 0}
                                         for a in areas}
            for t, a, r in run(engine, areas, model, store, elev, hours):
                lt = to_local(t)
                acc = per_area[a.id]
                if r["level"] == UNABLE:
                    acc["unable"] += 1
                if r["level"] == ELEVATED:
                    acc["elev"].append(lt)
                    acc["rules"].update(k for k in "ABC" if r[k])
                    if r["severe"]:
                        acc["rules"].add("A-severe")
                if r["site_total"] is not None and r["site_total"] > acc["site_max"][0]:
                    acc["site_max"] = (r["site_total"], lt)
                if r["up_max"] is not None and r["up_max"] > acc["up_max"][0]:
                    acc["up_max"] = (r["up_max"], lt, r["up_max_label"])
                if r["peak"] is not None and r["peak"] > acc["peak"][0]:
                    acc["peak"] = (r["peak"], lt)
                hourly_rows.append({
                    "event": ev["id"], "model": model, "area_id": a.id, "local_time": fmt(lt), "utc_time": fmt(t),
                    "level": r["level"], "rule_A": int(r["A"]), "rule_B": int(r["B"]), "rule_C": int(r["C"]),
                    "severe": int(r["severe"]), "site_next6h_mm": r["site_total"],
                    "max_upstream_next6h_mm": r["up_max"], "max_upstream_point": r["up_max_label"],
                    "heaviest_hour_mm": r["peak"],
                    "upstream_next6h_mm": json.dumps(r["up_totals"], ensure_ascii=False),
                })
            for a in areas:
                acc = per_area[a.id]
                eps = episodes(acc["elev"])
                lead = ""
                if flood:
                    ref = flood.strftime("%H:%M")
                    prior = [e for e in eps if e[0] <= flood]
                    later = [e for e in eps if e[0] > flood]
                    # an evaluation at hour t stands for every scan from t to t+59 min
                    if prior and flood - prior[-1][1] < timedelta(hours=1):
                        s = prior[-1][0]
                        lead = f"alert on at {ref}, on since {fmt(s)} ({(flood - s).total_seconds() / 3600:.1f} h earlier)"
                    elif prior and flood - prior[-1][1] <= timedelta(hours=12):
                        lead = f"an alert ran {fmt(prior[-1][0])} -> {fmt(prior[-1][1])}, off again before {ref}"
                    elif later:
                        lead = f"first alert {fmt(later[0][0])} ({(later[0][0] - flood).total_seconds() / 3600:.1f} h after {ref})"
                    else:
                        lead = "no alert"
                summary_rows.append({
                    "event": ev["id"], "model": model, "area_id": a.id, "area_ar": a.name_ar,
                    "reached_elevated": bool(acc["elev"]), "elevated_hours": len(acc["elev"]),
                    "first_elevated_local": fmt(acc["elev"][0]) if acc["elev"] else "",
                    "episodes_local": "; ".join(f"{fmt(s)} -> {e.strftime('%H:%M') if s.date() == e.date() else fmt(e)}"
                                                for s, e in eps),
                    "rules_fired": "+".join(sorted(acc["rules"])),
                    "peak_site_next6h_mm": acc["site_max"][0], "peak_site_at": fmt(acc["site_max"][1]),
                    "peak_upstream_next6h_mm": acc["up_max"][0], "peak_upstream_at": fmt(acc["up_max"][1]),
                    "peak_upstream_point": acc["up_max"][2],
                    "heaviest_hour_mm": acc["peak"][0], "heaviest_hour_window_start": fmt(acc["peak"][1]),
                    "unable_hours": acc["unable"], "lead_vs_reported_flood": lead,
                })

    # per-point series for the chart (Zarqa Ma'in, every point, both models)
    chart_area = next(a for a in areas if a.id == CHART_AREA)
    c_hours = utc_hours_for_local_range(datetime.fromisoformat(CHART_START), datetime.fromisoformat(CHART_END))
    window_len = engine.W
    for model in args.models:
        s = store[model]
        for t in c_hours:
            hrs = [t + timedelta(hours=h) for h in range(window_len)]
            row = {"model": model, "local_time": fmt(to_local(t)), "utc_time": fmt(t)}
            for role, p in [("site", chart_area.site)] + [("upstream", q) for q in chart_area.upstream]:
                vals = [s.get(p.key, {}).get(x) for x in hrs]
                row[f"{p.label} [{role}] next{window_len}h_mm"] = (round(sum(v for v in vals if v is not None), 1)
                                                                   if all(v is not None for v in vals) else "")
                row[f"{p.label} [{role}] hour_mm"] = s.get(p.key, {}).get(t, "")
            site_vals = [s.get(chart_area.site.key, {}).get(x) for x in hrs]
            ups = [(q.label, [s.get(q.key, {}).get(x) for x in hrs], elev.get(q.key)) for q in chart_area.upstream]
            r = engine.assess(site_vals, elev.get(chart_area.site.key), ups)
            row.update({"level": r["level"], "rule_A": int(r["A"]), "rule_B": int(r["B"]), "rule_C": int(r["C"])})
            chart_rows.append(row)

    write_csv(RESULTS_DIR / "events_2018_hourly.csv", hourly_rows)
    write_csv(RESULTS_DIR / "events_2018_summary.csv", summary_rows)
    write_csv(RESULTS_DIR / f"{CHART_AREA}_2018-10-24_26.csv", chart_rows)

    # ------------------------------------------------------------------ winters
    winter_rows = []
    if not args.no_winters:
        first, last = args.winters
        for model in args.models:
            for y in range(first, last + 1):
                load_range(store, model, reps_by_model[model], points, f"{y}-09-30", f"{y + 1}-05-01")
        for model in args.models:
            for y in range(first, last + 1):
                start_l, end_l = datetime(y, 10, 1, 0), datetime(y + 1, 4, 30, 23)
                hours = utc_hours_for_local_range(start_l, end_l)
                n_days = (end_l.date() - start_l.date()).days + 1
                acc = {a.id: {"days": {}, "hours_elev": 0, "B_without_A": 0, "C": 0, "C_only": 0, "unable": 0}
                       for a in areas}
                for t, a, r in run(engine, areas, model, store, elev, hours):
                    x = acc[a.id]
                    if r["level"] == UNABLE:
                        x["unable"] += 1
                        continue
                    if r["level"] != ELEVATED:
                        continue
                    day = to_local(t).date()
                    flags = x["days"].setdefault(day, set())
                    flags.update(k for k in "ABC" if r[k])
                    if r["severe"]:
                        flags.add("S")
                    x["hours_elev"] += 1
                    x["B_without_A"] += int(r["B"] and not r["A"])
                    x["C"] += int(r["C"])
                    x["C_only"] += int(r["C"] and not r["A"] and not r["B"])
                for a in areas:
                    x = acc[a.id]
                    days = x["days"]
                    winter_rows.append({
                        "model": model, "winter": f"{y}/{str(y + 1)[2:]}", "area_id": a.id, "area_ar": a.name_ar,
                        "days_in_winter": n_days, "days_elevated": len(days),
                        "days_rule_A": sum("A" in f for f in days.values()),
                        "days_rule_B": sum("B" in f for f in days.values()),
                        "days_rule_C": sum("C" in f for f in days.values()),
                        "days_only_rule_C": sum(f == {"C"} for f in days.values()),
                        "days_severe_30mm": sum("S" in f for f in days.values()),
                        "hours_elevated": x["hours_elev"], "hours_rule_B_without_A": x["B_without_A"],
                        "hours_rule_C": x["C"], "hours_only_rule_C": x["C_only"], "hours_unable": x["unable"],
                    })
        write_csv(RESULTS_DIR / "winter_alert_days.csv", winter_rows)

        summary = []
        for model in args.models:
            for a in areas:
                rows = [r for r in winter_rows if r["model"] == model and r["area_id"] == a.id]
                if not rows:
                    continue
                d = [r["days_elevated"] for r in rows]
                summary.append({
                    "model": model, "area_id": a.id, "area_ar": a.name_ar, "winters": len(rows),
                    "mean_days_elevated": round(sum(d) / len(d), 1), "min_days": min(d), "max_days": max(d),
                    "mean_days_rule_A": round(sum(r["days_rule_A"] for r in rows) / len(rows), 1),
                    "mean_days_only_rule_C": round(sum(r["days_only_rule_C"] for r in rows) / len(rows), 1),
                    "mean_days_severe_30mm": round(sum(r["days_severe_30mm"] for r in rows) / len(rows), 1),
                    "total_hours_rule_B_without_A": sum(r["hours_rule_B_without_A"] for r in rows),
                    "total_hours_rule_C": sum(r["hours_rule_C"] for r in rows),
                    "total_hours_unable": sum(r["hours_unable"] for r in rows),
                })
        write_csv(RESULTS_DIR / "winter_summary.csv", summary)

    info = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config_source": source, "thresholds": thresholds, "window_hours": window,
        "models": {m: MODEL_NOTE[m] for m in args.models},
        "api": ARCHIVE_URL, "elevation_api": ELEVATION_URL,
        "winters": None if args.no_winters else list(args.winters),
        "time_zone": "Asia/Amman via zoneinfo" if _AMMAN else "Asia/Amman via built-in offset table",
        "method": "archive rainfall used as a perfect forecast; engine re-implemented from risk_engine/assessment.py",
    }
    (RESULTS_DIR / "run_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------------ console digest
    print("\n=== 2018 events ===")
    for r in summary_rows:
        if r["area_id"] in ("zarqa_main", "dead_sea", "madaba", "mujib", "petra") or r["reached_elevated"]:
            print(f"{r['event']} {r['model']:9s} {r['area_id']:10s} elevated={str(r['reached_elevated']):5s} "
                  f"hours={r['elevated_hours']:3d} rules={r['rules_fired'] or '-':10s} "
                  f"site6h={r['peak_site_next6h_mm']:5} up6h={r['peak_upstream_next6h_mm']:5} "
                  f"({r['peak_upstream_point']}) peak1h={r['heaviest_hour_mm']} | {r['lead_vs_reported_flood']}")
            if r["episodes_local"]:
                print(f"      episodes: {r['episodes_local']}")
    if winter_rows:
        print("\n=== winters: mean high-risk days per winter (Oct-Apr) ===")
        for s in summary:
            print(f"{s['model']:9s} {s['area_id']:10s} mean={s['mean_days_elevated']:5} (min {s['min_days']}, "
                  f"max {s['max_days']}) A={s['mean_days_rule_A']} onlyC={s['mean_days_only_rule_C']} "
                  f"severe={s['mean_days_severe_30mm']} B_without_A_hours={s['total_hours_rule_B_without_A']} "
                  f"C_hours={s['total_hours_rule_C']} unable_hours={s['total_hours_unable']}")
    print(f"\nResults written to {RESULTS_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
