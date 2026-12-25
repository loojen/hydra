#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Draws the presentation chart for the Zarqa Ma'in flood of 25 Oct 2018 from the files
hydra_backtest.py writes to results/ (run that first):

    python make_chart.py

Writes zarqa_main_2018-10-25.html (an HTML page with an SVG chart, Arabic text) and renders it
to zarqa_main_2018-10-25.png with headless Chrome or Edge, so no plotting library is needed.
If neither browser is found, open the HTML file and take a screenshot.
"""
from __future__ import annotations

import csv
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SERIES_CSV = RESULTS / "zarqa_main_2018-10-24_26.csv"
CELLS_CSV = RESULTS / "grid_cells.csv"
INFO_JSON = RESULTS / "run_info.json"
OUT_HTML = HERE / "zarqa_main_2018-10-25.html"
OUT_PNG = HERE / "zarqa_main_2018-10-25.png"

# Flood time (Jordan local time). Al Mamlaka TV timeline: the bus arrived 11:30 in fair weather, the sky
# clouded over and "everything changed" at about 13:45, civil defence got the first call at 14:33.
FLOOD = datetime(2018, 10, 25, 13, 45)
X0, X1 = datetime(2018, 10, 24, 18), datetime(2018, 10, 26, 12)     # chart window, local time
Y_MAX = 35.0
PANELS = [("ecmwf_ifs", "ECMWF IFS", "شبكة نحو 9 كم"), ("era5", "ERA5", "شبكة نحو 25 كم")]

# Reference palette of the dataviz skill (references/palette.md), light mode. Categorical slots are used
# in their fixed order; the order is what is validated for colour-vision deficiency.
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, AXIS, CRITICAL, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#dc3c3d", "#ffffff"
FONT = "'Segoe UI', Tahoma, Arial, sans-serif"

AR_NAME = {"Zarqa Ma'in outlet / Dead Sea road": "مصب زرقاء ماعين", "Ma'in": "ماعين", "Madaba": "مادبا",
           "Upper Zarqa Ma'in": "زرقاء ماعين العليا", "Hisban": "حسبان"}
AR_MONTH = {10: "تشرين الأول", 11: "تشرين الثاني"}

# SVG geometry (px, before the 2x device scale of the PNG)
SVG_W, PL, PR, PT, PH = 1488, 104, 1462, 18, 300
STRIP_H, STRIP_GAP = 14, 4


def ar(label: str) -> str:
    return AR_NAME.get(label, label)


def hours_ar(h: float) -> str:
    n = max(1, round(h))
    if n == 1:
        return "ساعة"
    if n == 2:
        return "ساعتين"
    return f"{n} ساعات" if n <= 10 else f"{n} ساعة"


def load():
    rows = list(csv.DictReader(SERIES_CSV.open(encoding="utf-8-sig")))
    cols = []
    for c in rows[0]:
        m = re.match(r"^(.*) \[(site|upstream)\] next(\d+)h_mm$", c)
        if m:
            cols.append((m.group(1), m.group(2), c))
    data: dict[str, list[dict]] = {}
    for r in rows:
        data.setdefault(r["model"], []).append({
            "utc": datetime.fromisoformat(r["utc_time"]), "local": datetime.fromisoformat(r["local_time"]),
            "v": {lab: (float(r[c]) if r[c] != "" else None) for lab, _, c in cols},
            "A": r["rule_A"] == "1", "B": r["rule_B"] == "1", "C": r["rule_C"] == "1",
            "elevated": r["level"] == "Elevated Risk"})
    for d in data.values():
        d.sort(key=lambda x: x["utc"])
    elev = {}
    if CELLS_CSV.exists():
        for r in csv.DictReader(CELLS_CSV.open(encoding="utf-8-sig")):
            if r["area_id"] == "zarqa_main" and r["elevation_m"]:
                elev[r["label"]] = round(float(r["elevation_m"]))
    info = json.loads(INFO_JSON.read_text(encoding="utf-8")) if INFO_JSON.exists() else {}
    return cols, data, elev, info


def group_series(rows, labels):
    """Points whose series are identical (same grid cell) are drawn as one line."""
    groups = []
    for lab in labels:
        ser = tuple(r["v"][lab] for r in rows)
        for g in groups:
            if g["ser"] == ser:
                g["members"].append(lab)
                break
        else:
            groups.append({"ser": ser, "members": [lab]})
    return groups


def episodes(rows):
    eps = []
    for r in rows:
        if r["elevated"]:
            if eps and r["utc"] - eps[-1][-1]["utc"] <= timedelta(hours=1):
                eps[-1].append(r)
            else:
                eps.append([r])
    return eps


def headline(rows, flood_utc, labels):
    vals = [(r["v"][lab], lab) for r in rows if r["utc"] <= flood_utc for lab in labels if r["v"][lab] is not None
            and r["local"] >= X0]
    top, top_lab = max(vals) if vals else (0.0, "")
    eps = episodes([r for r in rows if r["local"] >= X0 - timedelta(hours=12)])
    active = [e for e in eps if e[0]["utc"] <= flood_utc < e[-1]["utc"] + timedelta(hours=1)]
    if active:
        e = active[0]
        first = e[0]
        rule = "A" if first["A"] else ("C" if first["C"] else "B")
        s = f"التنبيه يعمل منذ {first['local']:%H:%M} بالقاعدة {rule}"
        first_a = next((r for r in e if r["A"]), None)
        if first_a is not None and first_a is not first:
            lead = (flood_utc - first_a["utc"]).total_seconds() / 3600
            s += f"، وتنضم القاعدة A عند {first_a['local']:%H:%M}، أي قبل السيل بنحو {hours_ar(lead)}"
        else:
            lead = (flood_utc - first["utc"]).total_seconds() / 3600
            s += f"، أي قبل السيل بنحو {hours_ar(lead)}"
        return s + f". أعلى مجموع لست ساعات قبل السيل {top:.1f} مم ({ar(top_lab)})."
    later = [e for e in eps if e[0]["utc"] > flood_utc]
    s = f"لا تنبيه قبل السيل، فأعلى مجموع لست ساعات قبله {top:.1f} مم فقط في أي نقطة."
    if later:
        f = later[0][0]
        lag = (f["utc"] - flood_utc).total_seconds() / 3600
        s += f" أول تنبيه {f['local']:%H:%M} بالقاعدة {'A' if f['A'] else 'C'}، بعد السيل بنحو {hours_ar(lag)}."
    return s


# ----------------------------------------------------------------------------- SVG helpers
def t(x, y, s, size=13, color=INK2, anchor="middle", rtl=False, weight=400):
    """Text at (x, y). anchor is the visual side that sits at x: left, right or middle."""
    if rtl:
        ta = {"right": "start", "left": "end", "middle": "middle"}[anchor]
        extra = ' direction="rtl"'
    else:
        ta = {"left": "start", "right": "end", "middle": "middle"}[anchor]
        extra = ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{ta}"{extra}>{html.escape(s)}</text>')


def panel_svg(rows, groups, colors, tmap, flood_utc, thresholds, labels_spec):
    u0, u1 = tmap[X0], tmap[X1]
    span = (u1 - u0).total_seconds()

    def X(u):
        return PL + (u - u0).total_seconds() / span * (PR - PL)

    def Y(v):
        return PT + PH - min(v, Y_MAX) / Y_MAX * PH

    out = []
    strip_a = PT + PH + 12
    strip_c = strip_a + STRIP_H + STRIP_GAP
    tick_y = strip_c + STRIP_H + 22
    height = tick_y + 24

    # grid: hairlines at 10 and 20, the baseline at 0; day boundaries as vertical hairlines
    for v in (10, 20):
        out.append(f'<line x1="{PL}" x2="{PR}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{GRID}" stroke-width="1"/>')
    ticks = []
    tk = X0
    while tk <= X1:
        ticks.append(tk)
        tk += timedelta(hours=6)
    for tk in ticks:
        if tk.hour == 0 and tk in tmap:
            out.append(f'<line x1="{X(tmap[tk]):.1f}" x2="{X(tmap[tk]):.1f}" y1="{PT}" y2="{PT + PH}" '
                       f'stroke="{GRID}" stroke-width="1"/>')
    # thresholds: 1.5px dashed reference lines in the secondary ink, under the data, named at the end
    names = {thresholds["severe"]: "شديد", thresholds["high"]: "القاعدة A", thresholds["moderate"]: "حدّ القاعدة C"}
    for v, name in names.items():
        out.append(f'<line x1="{PL}" x2="{PR}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{INK2}" '
                   f'stroke-width="1.5" stroke-dasharray="6 4"/>')
        out.append(t(PR - 4, Y(v) - 6, f"{v:g} مم · {name}", 13, INK2, "right", rtl=True))
    out.append(f'<line x1="{PL}" x2="{PR}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="{AXIS}" stroke-width="1"/>')
    # y ticks
    for v in (0, 10, 20, 30):
        label = f"{v} مم" if v == 30 else str(v)
        out.append(t(PL - 10, Y(v) + 4.5, label, 13, INK2, "right", rtl=(v == 30)))

    # data lines, site last so it sits on top
    order = sorted(groups, key=lambda g: 0 if g["role"] == "site" else 1, reverse=True)
    for g in order:
        segs, cur = [], []
        for r, v in zip(rows, g["ser"]):
            if v is None or not (X0 <= r["local"] <= X1 + timedelta(hours=1)) or r["utc"] > u1:
                if cur:
                    segs.append(cur)
                cur = []
                continue
            cur.append(f"{X(r['utc']):.1f},{Y(v):.1f}")
        if cur:
            segs.append(cur)
        for s in segs:
            out.append(f'<polyline points="{" ".join(s)}" fill="none" stroke="{colors[g["key"]]}" stroke-width="2" '
                       f'stroke-linejoin="round" stroke-linecap="round"/>')

    # rule strips: one cell per hour in which the rule fired, 2px surface gap between cells
    for ys, key, name in ((strip_a, "A", "القاعدة A"), (strip_c, "C", "القاعدة C")):
        out.append(f'<rect x="{PL}" y="{ys}" width="{PR - PL}" height="{STRIP_H}" fill="#f4f4f4" rx="2"/>')
        for r in rows:
            if r[key] and u0 <= r["utc"] < u1:
                x_a, x_b = X(r["utc"]) + 1, min(X(r["utc"] + timedelta(hours=1)), PR) - 1
                out.append(f'<rect x="{x_a:.1f}" y="{ys}" width="{max(1.0, x_b - x_a):.1f}" height="{STRIP_H}" '
                           f'fill="{CRITICAL}" rx="2"/>')
        out.append(t(PL - 10, ys + STRIP_H - 2, name, 12, INK2, "right", rtl=True))

    # flood marker
    fx = X(flood_utc)
    out.append(f'<line x1="{fx:.1f}" x2="{fx:.1f}" y1="{PT - 6}" y2="{strip_c + STRIP_H}" stroke="{INK}" stroke-width="1.5"/>')
    out.append(t(fx + 7, PT + 12, f"السيل نحو {FLOOD:%H:%M}", 14, INK, "left", rtl=True, weight=600))

    # direct labels (names in text ink, never in the series colour), with a dot or leader where needed
    for spec in labels_spec:
        g = spec["group"]
        if spec.get("dot"):
            px, py = X(spec["dot"][0]), Y(spec["dot"][1])
            if spec.get("leader"):
                lx, ly = X(spec["at"][0]), Y(spec["at"][1])
                out.append(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{lx:.1f}" y2="{ly - 5:.1f}" stroke="{INK2}" stroke-width="1"/>')
            out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{colors[g["key"]]}" stroke="{SURFACE}" stroke-width="2"/>')
        out.append(t(X(spec["at"][0]) + spec.get("dx", 0), Y(spec["at"][1]), spec["text"], 14, INK,
                     spec.get("anchor", "middle"), rtl=True, weight=600))

    # x axis: time ticks, dates under midnight and the first tick
    for tk in ticks:
        if tk not in tmap:
            continue
        x = X(tmap[tk])
        out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{strip_c + STRIP_H + 4}" y2="{strip_c + STRIP_H + 9}" stroke="{AXIS}"/>')
        out.append(t(x, tick_y, f"{tk:%H:%M}", 13, INK2, "middle"))
        if tk.hour == 0 or tk == X0:
            out.append(t(x, tick_y + 18, f"{tk.day} {AR_MONTH[tk.month]}", 13, INK, "middle", rtl=True, weight=600))
    height += 14
    body = "\n".join(out)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" height="{height}" viewBox="0 0 {SVG_W} {height}" '
            f'style="direction:ltr" font-family="{html.escape(FONT)}">\n{body}\n</svg>')


def nearest_row(rows, local_dt):
    return min(rows, key=lambda r: abs((r["local"] - local_dt).total_seconds()))


def label_specs(model, rows, groups):
    """Hand-placed direct labels for this event, anchored on the data (positions found from the series)."""
    specs = []
    by_member = {m: g for g in groups for m in g["members"]}

    def peak(g, lo=X0, hi=X1):
        cands = [(v, r) for r, v in zip(rows, g["ser"]) if v is not None and lo <= r["local"] <= hi]
        return max(cands, key=lambda c: c[0]) if cands else (0.0, rows[0])

    site = next(g for g in groups if g["role"] == "site")
    ups = [g for g in groups if g["role"] == "upstream"]
    if model == "ecmwf_ifs":
        v, _ = peak(site, X0, FLOOD)
        flat = [r for r, x in zip(rows, site["ser"]) if x is not None and X0 <= r["local"] <= FLOOD and x >= v - 0.05]
        mid = flat[0]["utc"] + (flat[-1]["utc"] - flat[0]["utc"]) / 2
        specs.append({"group": site, "at": (mid, max(0.8, v - 3.6)), "text": f"الموقع: {v:.1f} مم"})
        g = by_member.get("Ma'in")
        if g:
            specs.append({"group": g, "at": (nearest_row(rows, datetime(2018, 10, 25, 2, 30))["utc"] + timedelta(minutes=30),
                                             max(x for x in g["ser"][:] if x is not None and x < 16) + 2.6),
                          "text": " + ".join(ar(m) for m in g["members"])})
        g = by_member.get("Hisban")
        if g:
            v, r = peak(g, X0, FLOOD)
            specs.append({"group": g, "dot": (r["utc"], v), "at": (r["utc"], v + 0.6), "dx": -12, "anchor": "right",
                          "text": f"{ar('Hisban')}: {v:.1f} مم"})
        g = by_member.get("Madaba")
        if g and len(g["members"]) == 1:
            r = nearest_row(rows, datetime(2018, 10, 25, 13))
            v = g["ser"][rows.index(r)]
            r2 = nearest_row(rows, datetime(2018, 10, 25, 16, 30))
            specs.append({"group": g, "dot": (r["utc"], v), "leader": True, "at": (r2["utc"], v + 3.2), "anchor": "left",
                          "text": ar("Madaba")})
    else:
        up = max(ups, key=lambda g: max(x for x in g["ser"] if x is not None)) if ups else None
        if up:
            v, r = peak(up)
            names = [ar(m) for m in up["members"]]
            txt = "النقاط العليا الأربع في خلية واحدة" if len(names) == 4 else " + ".join(names)
            specs.append({"group": up, "at": (r["utc"], v + 2.4), "text": txt})
        v, r = peak(site)
        specs.append({"group": site, "at": (r["utc"] + timedelta(minutes=30), max(0.6, v - 2.6)), "text": "المصب (الموقع)"})
    return specs


def build_html():
    cols, data, elev, info = load()
    th = info.get("thresholds") or {"moderate": 5.0, "high": 15.0, "severe": 30.0}
    thresholds = {k: float(th[k]) for k in ("moderate", "high", "severe")}
    labels = [lab for lab, _, _ in cols]
    roles = {lab: role for lab, role, _ in cols}

    any_rows = next(iter(data.values()))
    tmap = {}
    for r in any_rows:
        tmap.setdefault(r["local"], r["utc"])
    flood_hour = FLOOD.replace(minute=0)
    flood_utc = tmap[flood_hour] + (FLOOD - flood_hour)

    colors, slot = {}, 0
    panels = []
    for model, title, grid in PANELS:
        rows = data.get(model)
        if not rows:
            continue
        groups = group_series(rows, labels)
        for g in groups:
            g["role"] = "site" if any(roles[m] == "site" for m in g["members"]) else "upstream"
            known = next((colors[m] for m in g["members"] if m in colors), None)
            if known is None:
                known = SLOTS[slot % len(SLOTS)]
                slot += 1
            g["key"] = g["members"][0]
            for m in g["members"]:
                colors.setdefault(m, known)
            colors[g["key"]] = known
        panels.append((model, title, grid, rows, groups))

    first_groups = panels[0][4]
    legend = []
    for g in first_groups:
        parts = []
        for m in g["members"]:
            e = elev.get(m)
            if e is None:
                parts.append(html.escape(ar(m)))
            elif e < 0:
                parts.append(f"{html.escape(ar(m))} ({-e} م تحت سطح البحر)")
            else:
                parts.append(f"{html.escape(ar(m))} ({e} م)")
        name = " و".join(parts)
        if g["role"] == "site":
            name += " · الموقع"
        elif len(g["members"]) > 1:
            name += " · خلية IFS واحدة"
        legend.append(f'<span class="key"><i class="sw" style="border-color:{colors[g["key"]]}"></i>{name}</span>')
    legend.append('<span class="key"><i class="sw dash"></i>حدود القواعد</span>')
    legend.append('<span class="key"><i class="sw block"></i>ساعة أطلقت فيها القاعدة تنبيهًا</span>')

    panel_html = []
    for model, title, grid, rows, groups in panels:
        svg = panel_svg(rows, groups, colors, tmap, flood_utc, thresholds, label_specs(model, rows, groups))
        head = headline(rows, flood_utc, labels)
        panel_html.append(f'<section class="panel"><h2>{title} <span class="grid">({grid})</span>: '
                          f'<span class="msg">{html.escape(head)}</span></h2>{svg}</section>')

    raw = info.get("config_source", "")
    m = re.search(r"commit (\w+) \((\d{4}-\d{2}-\d{2})\)", raw)
    months = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول",
              "تشرين الأول", "تشرين الثاني", "كانون الأول"]
    if m:
        y_, mo_, d_ = (int(x) for x in m.group(2).split("-"))
    src = (f"الالتزام {m.group(1)} بتاريخ {d_} {months[mo_ - 1]} {y_}" if m else
           "كما قُرئت من نسخة المستودع المحلية" if raw.startswith("parsed") else "")
    b_fired = any(r["B"] for _, _, _, rows, _ in panels for r in rows if X0 <= r["local"] <= X1)
    b_note = ("B (20 مم أو أكثر في ساعة واحدة) انطلقت في بعض الساعات." if b_fired else
              "B (20 مم أو أكثر في ساعة واحدة) لم تنطلق في أي ساعة هنا.")
    page = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>HYDRA backtest: Zarqa Ma'in, 25 Oct 2018</title>
<style>
html, body {{ margin: 0; background: {SURFACE}; }}
body {{ width: 1600px; font-family: {FONT}; color: {INK}; }}
.wrap {{ padding: 26px 56px 22px 56px; }}
h1 {{ font-size: 29px; font-weight: 600; margin: 0 0 6px; }}
.sub {{ font-size: 16.5px; color: {INK2}; line-height: 1.55; margin: 0; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 8px 26px; margin: 14px 0 0; font-size: 15px; }}
.key {{ display: inline-flex; align-items: center; gap: 8px; }}
.sw {{ display: inline-block; width: 26px; height: 0; border-top: 2.5px solid; }}
.sw.dash {{ border-top: 1.5px dashed {INK2}; }}
.sw.block {{ width: 14px; height: 14px; border: 0; border-radius: 2px; background: {CRITICAL}; }}
.panel h2 {{ font-size: 16.5px; font-weight: 600; margin: 20px 0 2px; line-height: 1.45; }}
.panel h2 .grid {{ font-weight: 400; color: {INK2}; }}
.panel h2 .msg {{ font-weight: 400; }}
svg {{ display: block; }}
footer {{ font-size: 13px; color: {INK2}; line-height: 1.65; margin-top: 8px; border-top: 1px solid {GRID}; padding-top: 8px; }}
footer b {{ color: {INK}; font-weight: 600; }}
</style></head>
<body><div class="wrap">
<h1>فاجعة البحر الميت، 25 تشرين الأول 2018: هل كانت قواعد HYDRA ستُطلق التنبيه في وادي زرقاء ماعين؟</h1>
<p class="sub">مجموع المطر في الساعات الست التالية عند المصب (الموقع) وعند النقاط العليا التي تصب فيه، أي ما كان محرك HYDRA سيقارنه بحدوده في كل ساعة
لو كانت التوقعات مطابقة لما حدث فعلًا. اللوحتان بالمقياس نفسه؛ الفرق بينهما هو دقة شبكة البيانات فقط.</p>
<div class="legend">{''.join(legend)}</div>
{''.join(panel_html)}
<footer>
<b>القواعد:</b> A = مجموع 15 مم أو أكثر خلال 6 ساعات في أي نقطة؛ C = نقطة عليا تتلقى 5 مم أو أكثر وضعف ما يتلقاه الموقع على الأقل؛
{b_note} كل خانة في الشريط الأحمر ساعة واحدة كان الفحص الآلي سيُظهر فيها «خطر مرتفع».<br>
<b>المصادر:</b> أمطار ساعية من Open-Meteo Historical Weather API (ECMWF IFS وERA5)؛ القواعد كما في risk_engine/assessment.py والنقاط كما في hydra_core/config.py
({src})؛ وقت السيل من رواية قناة المملكة (وصلت الحافلة 11:30، وتغيّر الطقس فجأة نحو 13:45، وأول بلاغ للدفاع المدني 14:33). التوقيت محلي للأردن (عادت الساعة من التوقيت الصيفي ليلة 25–26 تشرين الأول).<br>
<b>حدود الاختبار:</b> هذه بيانات تحليل لاحق لا توقعات حقيقية، والشبكات الخشنة تُضعف ذروات العواصف الرعدية؛ لذلك يختبر الرسم القواعد نفسها، لا قدرة أي نموذج على التنبؤ بالعاصفة مسبقًا.
</footer>
</div></body></html>
"""
    OUT_HTML.write_text(page, encoding="utf-8")
    return OUT_HTML


def find_browser():
    cands = [os.environ.get("CHROME_PATH"),
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"),
             shutil.which("microsoft-edge")]
    return next((c for c in cands if c and Path(c).exists()), None)


def render_png(page: Path, png: Path, width=1600, height=1196) -> bool:
    exe = find_browser()
    if not exe:
        print("Chrome/Edge not found: open", page, "in a browser and take a screenshot.")
        return False
    profile = tempfile.mkdtemp(prefix="hydra-chart-")
    try:
        if png.exists():
            png.unlink()
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        "--no-default-browser-check", "--disable-extensions", f"--user-data-dir={profile}",
                        "--force-device-scale-factor=2", f"--window-size={width},{height}",
                        f"--screenshot={png}", page.as_uri()],
                       check=True, timeout=180, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    return png.exists()


if __name__ == "__main__":
    page = build_html()
    print("wrote", page)
    if render_png(page, OUT_PNG):
        print("wrote", OUT_PNG)
