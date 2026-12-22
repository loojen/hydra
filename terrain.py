"""Terrain view for the citizen page.

1. A topographic map (mountains and wadis visible) with the site, the upstream points,
   and an animated line showing which way the water would run.
2. A ground profile: how much the land drops from the highest upstream point to the site.

Elevations: Copernicus DEM through the Open-Meteo elevation API (one request for all points).
The profile follows a straight line between the two points, not the real wadi channel.
"""
import math

import altair as alt
import folium
import pydeck as pdk
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
from folium.plugins import AntPath

ELEV_URL = "https://api.open-meteo.com/v1/elevation"
# free open elevation tiles (Terrarium format, from the AWS Open Data "Terrain Tiles"), no key needed
TERRAIN_TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
TEXTURE_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
EXAGGERATION = 2  # heights are doubled in 3D so the valleys are easy to see
PROFILE_STEPS = 30

TXT = {
    "topo": {"en": "Terrain", "ar": "تضاريس"},
    "plain": {"en": "Plain map", "ar": "خريطة عادية"},
    "you": {"en": "Your location", "ar": "موقعك"},
    "up_ok": {"en": "Upstream: rain here can flow down to you", "ar": "أعلى الوادي: المطر هون ممكن ينزل لعندك"},
    "up_low": {"en": "Lower than your location, so not counted", "ar": "أوطى من موقعك، فما انحسبت"},
    "m": {"en": "m", "ar": "م"},
    "key": {"en": "🔴 Your location · 🔵 Upstream points · ⚪ Lower points (not counted) · moving line = the way water runs",
            "ar": "🔴 موقعك · 🔵 نقاط أعلى الوادي · ⚪ نقاط أوطى (ما انحسبت) · الخط المتحرك = طريق المية"},
    "only_site": {"en": "🔴 Your location. No upstream points are known here, so only this spot was checked.",
                  "ar": "🔴 موقعك. ما في نقاط أعلى الوادي معروفة هون، فانفحص هالمكان بس."},
    "prof_t": {"en": "How the ground slopes down to you", "ar": "كيف الأرض بتنزل لعندك"},
    "drop": {"en": "The ground drops about **{drop} m** over **{km} km**, from {up} down to your location. "
                   "Rain up there can run down to you.",
             "ar": "الأرض بتنزل حوالي **{drop} م** خلال **{km} كم**، من {up} لموقعك. "
                   "فالمطر هناك ممكن يجري لعندك."},
    "flat": {"en": "The ground between {up} and your location is almost flat (about {drop} m).",
             "ar": "الأرض بين {up} وموقعك شبه مستوية (حوالي {drop} م)."},
    "x": {"en": "Distance from upstream (km)", "ar": "المسافة من أعلى الوادي (كم)"},
    "y": {"en": "Height above sea level (m)", "ar": "الارتفاع عن سطح البحر (م)"},
    "line_note": {"en": "Straight line between the two points, not the exact wadi channel.",
                  "ar": "خط مستقيم بين النقطتين، مش مجرى الوادي بالزبط."},
    "btn3d": {"en": "🏔️ See the valley in 3D", "ar": "🏔️ شوف الوادي 3D"},
    "help3d": {"en": "Drag to move · right-drag (or two fingers) to tilt and turn · heights shown ×2 so the valleys are clear.",
               "ar": "اسحب للتحريك · اسحب بالزر اليمين (أو بإصبعين) للميلان واللف · الارتفاعات مضاعفة ×2 عشان الوديان تبيّن."},
    "rep_none": {"en": "No reports yet.", "ar": "ما في تقارير لسا."},
    "no_elev": {"en": "Height data is not available right now, so the ground profile is hidden.",
                "ar": "بيانات الارتفاع مش متوفرة هلأ، فرسمة الأرض مخفية."},
}


def _t(key: str, lang: str) -> str:
    return TXT[key][lang]


@st.cache_data(show_spinner=False, max_entries=500)
def _elevations(points: tuple) -> list:
    """Heights in metres for many points in one request. Raises on any problem (errors are not cached)."""
    resp = requests.get(ELEV_URL, timeout=10, headers={"User-Agent": "flood-risk-agent/1.0"}, params={
        "latitude": ",".join(f"{a:.5f}" for a, _ in points),
        "longitude": ",".join(f"{b:.5f}" for _, b in points)})
    resp.raise_for_status()
    values = resp.json().get("elevation") or []
    if len(values) != len(points) or not all(isinstance(v, (int, float)) and -500 < v < 9000 for v in values):
        raise ValueError("bad elevation answer")
    return [float(v) for v in values]


def _km(a: tuple, b: tuple) -> float:
    """Great-circle distance in km (haversine)."""
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _line(a: tuple, b: tuple, n: int = PROFILE_STEPS) -> list:
    return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]


def _map_html(site: tuple, ups: list, heights: dict, lang: str) -> str:
    m = folium.Map(location=site, zoom_start=11, tiles=None, control_scale=True)
    folium.TileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", name=_t("topo", lang), max_zoom=17,
                     attr='Map data: &copy; OpenStreetMap contributors, SRTM | Map style: &copy; OpenTopoMap (CC-BY-SA)'
                     ).add_to(m)
    folium.TileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", name=_t("plain", lang), max_zoom=19,
                     attr="&copy; OpenStreetMap contributors").add_to(m)

    unit = _t("m", lang)
    site_h = heights.get("site")
    for label, lat, lon in ups:
        h = heights.get(label)
        counted = h is None or site_h is None or h > site_h
        if counted:  # the water would run from here to the site
            AntPath([(lat, lon), site], color="#0EA5E9", weight=5, delay=900, dash_array=[12, 18],
                    pulse_color="#BAE6FD").add_to(m)
        tip = f"{label}" + (f" · {h:.0f} {unit}" if h is not None else "") + \
              f"<br>{_t('up_ok' if counted else 'up_low', lang)}"
        folium.CircleMarker((lat, lon), radius=9, color="#FFFFFF", weight=2, fill=True, fill_opacity=1,
                            fill_color="#2F80ED" if counted else "#CBD5E1", tooltip=tip).add_to(m)
    tip = _t("you", lang) + (f" · {site_h:.0f} {unit}" if site_h is not None else "")
    folium.CircleMarker(site, radius=11, color="#FFFFFF", weight=3, fill=True, fill_opacity=1,
                        fill_color="#E5484D", tooltip=tip).add_to(m)

    if ups:
        m.fit_bounds([site] + [(a, b) for _, a, b in ups], padding=(40, 40))
    folium.LayerControl(collapsed=False).add_to(m)
    return m.get_root().render()


def _view_3d(site: tuple, ups: list, heights: dict, lang: str) -> None:
    """Mountains and wadis in 3D, with the site, the upstream points and the way water runs."""
    z = lambda h: ((h or 0) * EXAGGERATION) + 60  # draw the dots a little above the ground
    site_h = heights.get("site")
    dots = [{"pos": [site[1], site[0], z(site_h)], "color": [229, 72, 77], "name": _t("you", lang),
             "h": f"{site_h:.0f} {_t('m', lang)}" if site_h is not None else ""}]
    paths = []
    for label, a, b in ups:
        h = heights.get(label)
        counted = h is None or site_h is None or h > site_h
        dots.append({"pos": [b, a, z(h)], "color": [47, 128, 237] if counted else [203, 213, 225], "name": label,
                     "h": f"{h:.0f} {_t('m', lang)}" if h is not None else ""})
        if counted:  # follow the ground between the two points, so the line is never hidden inside a hill
            line = _line((a, b), site)
            try:
                ground = _elevations(tuple((round(x, 5), round(y, 5)) for x, y in line))
            except Exception:
                ground = [None] * len(line)
            paths.append({"path": [[y, x, z(g) + 30] for (x, y), g in zip(line, ground)]})

    lats = [site[0]] + [a for _, a, _ in ups]
    lons = [site[1]] + [b for _, _, b in ups]
    span = max(max(lats) - min(lats), max(lons) - min(lons), 0.02)
    zoom = max(9.5, min(13.5, 11.6 - math.log2(span / 0.08)))
    terrain_layer = pdk.Layer(
        "TerrainLayer", elevation_data=TERRAIN_TILES, texture=TEXTURE_TILES, max_zoom=14,
        elevation_decoder={"rScaler": 256 * EXAGGERATION, "gScaler": EXAGGERATION,
                           "bScaler": EXAGGERATION / 256, "offset": -32768 * EXAGGERATION})
    path_layer = pdk.Layer("PathLayer", paths, get_path="path", get_color=[14, 165, 233], width_min_pixels=5,
                           get_width=40, rounded=True, billboard=True)
    dot_layer = pdk.Layer("ScatterplotLayer", dots, get_position="pos", get_fill_color="color",
                          get_line_color=[255, 255, 255], stroked=True, line_width_min_pixels=2,
                          radius_min_pixels=9, radius_max_pixels=15, get_radius=120, pickable=True,
                          billboard=True)
    view = pdk.ViewState(latitude=sum(lats) / len(lats), longitude=sum(lons) / len(lons), zoom=zoom,
                         pitch=58, bearing=-20)
    st.pydeck_chart(pdk.Deck(layers=[terrain_layer, path_layer, dot_layer], initial_view_state=view,
                             map_provider=None, map_style=None,
                             tooltip={"text": "{name}\n{h}"}), height=460)
    st.caption(_t("help3d", lang) + "  ·  © OpenStreetMap contributors · Terrain Tiles (AWS Open Data, Mapzen)")


def show(lat: float, lon: float, ups: list, lang: str, key: str = "show_3d") -> None:
    """Draw the terrain map and, when possible, the ground profile. Never raises in front of a citizen."""
    site = (lat, lon)
    heights = {}
    try:
        values = _elevations(tuple([site] + [(a, b) for _, a, b in ups]))
        heights = {"site": values[0], **{label: v for (label, _, _), v in zip(ups, values[1:])}}
    except Exception:
        pass  # the map still works without heights

    components.html(_map_html(site, ups, heights, lang), height=430)
    st.markdown(f'<p style="font-size:15px; margin:6px 0 14px 0;">{_t("key", lang) if ups else _t("only_site", lang)}</p>',
                unsafe_allow_html=True)

    if st.toggle(_t("btn3d", lang), key=key):
        try:
            _view_3d(site, ups, heights, lang)
        except Exception:
            st.caption(_t("no_elev", lang))

    if not ups:
        return
    # profile from the highest upstream point down to the site
    known = [(heights[label], label, a, b) for label, a, b in ups if label in heights]
    if not known or "site" not in heights:
        st.caption(_t("no_elev", lang))
        return
    _, top_label, top_lat, top_lon = max(known)
    try:
        line = _line((top_lat, top_lon), site)
        line_h = _elevations(tuple((round(a, 5), round(b, 5)) for a, b in line))
    except Exception:
        st.caption(_t("no_elev", lang))
        return
    total_km = _km((top_lat, top_lon), site)
    df = pd.DataFrame({"km": [round(total_km * i / PROFILE_STEPS, 2) for i in range(PROFILE_STEPS + 1)],
                       "m": line_h})
    drop = round(line_h[0] - line_h[-1])

    st.markdown(f"**{_t('prof_t', lang)}**")
    if drop >= 20:
        st.markdown(_t("drop", lang).format(drop=drop, km=f"{total_km:.1f}", up=top_label))
    else:
        st.markdown(_t("flat", lang).format(drop=abs(drop), up=top_label))

    low = max(0, min(line_h) - 40)
    base = alt.Chart(df).encode(x=alt.X("km:Q", title=_t("x", lang)),
                                y=alt.Y("m:Q", title=_t("y", lang), scale=alt.Scale(domain=[low, max(line_h) + 20])))
    area = base.mark_area(line={"color": "#0E7490", "strokeWidth": 3}, opacity=.85, color=alt.Gradient(
        gradient="linear", x1=1, x2=1, y1=1, y2=0,
        stops=[alt.GradientStop(color="#B08560", offset=0), alt.GradientStop(color="#C9A27A", offset=1)])
    ).encode(y2=alt.datum(low), tooltip=[alt.Tooltip("km:Q", title=_t("x", lang)),
                                          alt.Tooltip("m:Q", title=_t("y", lang), format=".0f")])
    ends = pd.DataFrame({"km": [0, df["km"].iloc[-1]], "m": [line_h[0], line_h[-1]],
                         "c": ["#2F80ED", "#E5484D"], "lbl": [top_label, _t("you", lang)]})
    dots = alt.Chart(ends).mark_circle(size=220, stroke="white", strokeWidth=2).encode(
        x="km:Q", y="m:Q", color=alt.Color("c:N", scale=None))
    names = alt.Chart(ends).mark_text(dy=-16, fontWeight="bold").encode(x="km:Q", y="m:Q", text="lbl:N")
    st.altair_chart((area + dots + names).properties(height=230), width="stretch")
    st.caption(_t("line_note", lang))


RISK_COLOR = {"ELEVATED": "#EF4444", "NOT_ELEVATED": "#34D399", "UNABLE": "#94A3B8"}


def reports_map(points: list, lang: str, height: int = 380) -> None:
    """Overview for the EOC: one dot per report. points = [{"lat","lon","level","title"}]."""
    pts = [p for p in points if isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lon"), (int, float))]
    center, zoom = ((pts[0]["lat"], pts[0]["lon"]), 10) if len(pts) == 1 else ((31.3, 36.4), 7)
    m = folium.Map(location=center, zoom_start=zoom, tiles=None, control_scale=True)
    folium.TileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", name=_t("topo", lang), max_zoom=17,
                     attr='Map data: &copy; OpenStreetMap contributors, SRTM | Map style: &copy; OpenTopoMap (CC-BY-SA)'
                     ).add_to(m)
    folium.TileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", name=_t("plain", lang), max_zoom=19,
                     attr="&copy; OpenStreetMap contributors").add_to(m)
    for p in pts:
        folium.CircleMarker((p["lat"], p["lon"]), radius=10, color="#FFFFFF", weight=2, fill=True, fill_opacity=.95,
                            fill_color=RISK_COLOR.get(p.get("level"), "#94A3B8"), tooltip=p.get("title", "")).add_to(m)
    if len(pts) > 1:
        m.fit_bounds([(p["lat"], p["lon"]) for p in pts], padding=(40, 40), max_zoom=11)
    folium.LayerControl(collapsed=True).add_to(m)
    components.html(m.get_root().render(), height=height)
