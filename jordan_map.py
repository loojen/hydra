"""Jordan outline drawn as SVG for the home page, with the monitored areas as dots.

Border points: Natural Earth via the open "countries" dataset (github.com/mledoze/countries, ODbL).
Longitude/latitude are projected with a simple equirectangular projection, which is accurate
enough for a country this small.
"""
import math
from html import escape

from hydra_core.config import AREAS

# (longitude, latitude) of Jordan's border
JORDAN_BORDER = [
    (34.961, 29.361), (34.96, 29.368), (34.96, 29.377), (34.961, 29.396), (34.967, 29.449), (34.974, 29.471),
    (34.977, 29.477), (34.989, 29.49), (35.003, 29.519), (35.005, 29.526), (35.004, 29.532), (35.002, 29.535),
    (34.98, 29.546), (34.977, 29.57), (34.975, 29.577), (35.007, 29.641), (35.076, 29.859), (35.076, 29.877),
    (35.073, 29.885), (35.072, 29.898), (35.072, 29.921), (35.073, 29.954), (35.102, 30.044), (35.104, 30.052),
    (35.107, 30.056), (35.112, 30.062), (35.125, 30.077), (35.144, 30.094), (35.157, 30.109), (35.162, 30.119),
    (35.165, 30.126), (35.167, 30.152), (35.161, 30.319), (35.156, 30.415), (35.159, 30.444), (35.206, 30.595),
    (35.22, 30.622), (35.256, 30.682), (35.292, 30.759), (35.3, 30.791), (35.338, 30.887), (35.355, 30.918),
    (35.361, 30.924), (35.368, 30.929), (35.391, 30.942), (35.396, 30.947), (35.402, 30.956), (35.455, 31.1),
    (35.462, 31.121), (35.462, 31.149), (35.459, 31.158), (35.454, 31.171), (35.433, 31.2), (35.411, 31.225),
    (35.452, 31.351), (35.471, 31.401), (35.474, 31.412), (35.476, 31.428), (35.479, 31.449), (35.478, 31.497),
    (35.479, 31.529), (35.483, 31.562), (35.49, 31.604), (35.498, 31.642), (35.526, 31.712), (35.539, 31.735),
    (35.555, 31.762), (35.556, 31.766), (35.549, 31.828), (35.536, 31.93), (35.526, 31.995), (35.524, 31.997),
    (35.523, 31.999), (35.522, 32.001), (35.516, 32.041), (35.559, 32.203), (35.568, 32.211), (35.572, 32.222),
    (35.573, 32.226), (35.562, 32.37), (35.56, 32.384), (35.557, 32.388), (35.553, 32.394), (35.547, 32.405),
    (35.572, 32.646), (35.61, 32.676), (35.616, 32.68), (35.628, 32.686), (35.632, 32.687), (35.649, 32.685),
    (35.681, 32.707), (35.683, 32.708), (35.698, 32.716), (35.763, 32.749), (35.794, 32.744), (35.929, 32.722),
    (35.934, 32.719), (36.003, 32.663), (36.026, 32.614), (36.08, 32.543), (36.126, 32.528), (36.166, 32.518),
    (36.197, 32.533), (36.314, 32.46), (36.347, 32.433), (36.4, 32.382), (36.487, 32.376), (36.489, 32.376),
    (36.516, 32.363), (36.643, 32.349), (36.724, 32.337), (36.838, 32.314), (36.866, 32.342), (37.153, 32.5),
    (37.494, 32.687), (37.496, 32.689), (37.499, 32.69), (37.625, 32.758), (37.959, 32.937), (38.319, 33.129),
    (38.534, 33.241), (38.697, 33.327), (38.795, 33.378), (39.086, 32.502), (38.986, 32.478), (39.044, 32.304),
    (39.26, 32.356), (39.301, 32.236), (39.197, 32.155), (39.072, 32.058), (39.005, 32.006), (38.488, 31.879),
    (37.987, 31.754), (37.964, 31.748), (37.709, 31.685), (37.472, 31.625), (37.202, 31.556), (37.005, 31.506),
    (37.295, 31.217), (37.49, 31.023), (37.561, 30.951), (38.001, 30.504), (37.667, 30.336), (37.503, 30.002),
    (37.41, 29.986), (37.034, 29.918), (36.744, 29.865), (36.501, 29.503), (36.273, 29.337), (36.07, 29.189),
    (35.541, 29.272), (35.187, 29.327), (34.961, 29.361),
]

LON_MIN, LON_MAX = 34.85, 39.35
LAT_MIN, LAT_MAX = 29.10, 33.45
WIDTH = 420
_K = math.cos(math.radians(31.3))                       # shrink longitude so the shape is not stretched
HEIGHT = round(WIDTH * (LAT_MAX - LAT_MIN) / ((LON_MAX - LON_MIN) * _K))

# dot colours by state (same meaning as the rest of the site)
STATE_COLOR = {"ELEVATED": "#F59E0B", "NOT_ELEVATED": "#34D399", "UNABLE": "#CBD5E1", None: "#36B9D8"}


def _xy(lon: float, lat: float) -> tuple[float, float]:
    x = (lon - LON_MIN) / (LON_MAX - LON_MIN) * WIDTH
    y = (LAT_MAX - lat) / (LAT_MAX - LAT_MIN) * HEIGHT
    return round(x, 1), round(y, 1)


def jordan_map_svg(lang: str = "en", states: dict | None = None) -> str:
    """SVG of Jordan with one dot per monitored area.

    states = {area_id: "ELEVATED" | "NOT_ELEVATED" | "UNABLE"} (optional, e.g. from the last scan).
    Without states every dot is drawn in the site's accent colour.
    """
    states = states or {}
    outline = " ".join(f"{x},{y}" for x, y in (_xy(lon, lat) for lon, lat in JORDAN_BORDER))
    dots = []
    for area_id, area in AREAS.items():
        x, y = _xy(area.site.lon, area.site.lat)
        color = STATE_COLOR.get(states.get(area_id), STATE_COLOR[None])
        name = escape(area.name(lang))
        dots.append(
            f'<g class="jm-dot"><title>{name}</title>'
            f'<circle cx="{x}" cy="{y}" r="9" fill="{color}" opacity=".25"/>'
            f'<circle cx="{x}" cy="{y}" r="4.5" fill="{color}" stroke="#0B1F33" stroke-width="1.2"/></g>')
    return (
        f'<svg class="jordan-map" viewBox="-12 -12 {WIDTH + 24} {HEIGHT + 24}" role="img" '
        f'aria-label="{"خريطة الأردن والمناطق المراقبة" if lang == "ar" else "Map of Jordan and the monitored areas"}">'
        f'<defs><filter id="jm-glow" x="-20%" y="-20%" width="140%" height="140%">'
        f'<feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
        f'</filter></defs>'
        f'<polygon points="{outline}" fill="rgba(54,185,216,.10)" stroke="#36D6EE" stroke-width="2.4" '
        f'stroke-linejoin="round" filter="url(#jm-glow)"/>'
        + "".join(dots) + "</svg>"
    )
