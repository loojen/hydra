import math

try:
    from .weather import fetch_with_cache, get_json
except ImportError:
    from weather import fetch_with_cache, get_json

URL = "https://api.open-meteo.com/v1/elevation"
OFFSET_M = 500


def surrounding_points(lat, lon):
    d_lat = OFFSET_M / 111_320
    d_lon = d_lat / max(math.cos(math.radians(lat)), 0.01)
    return [(lat, lon), (lat + d_lat, lon), (lat - d_lat, lon),
            (lat, lon + d_lon), (lat, lon - d_lon)]



def _fetch_elevation(lat, lon):
    points = surrounding_points(lat, lon)
    data = get_json(URL, {
        "latitude": ",".join(f"{p[0]:.6f}" for p in points),
        "longitude": ",".join(f"{p[1]:.6f}" for p in points),
    })
    values = data.get("elevation")
    if (not isinstance(values, list) or len(values) != 5
            or any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v)
                   for v in values)):
        raise ValueError(data.get("reason", "incomplete_elevation_data"))
    if all(v == 0 for v in values):
        raise ValueError("no_land_elevation_data")
    center, around = values[0], values[1:]
    return {
        "elevation_m": center,
        "below_surroundings_m": round(sum(around) / 4 - center, 1),
        "source": "Open-Meteo (Copernicus DEM)",
    }

def get_elevation(lat, lon):
    # the ground does not move: once saved, the height is reused and never asked for again
    return fetch_with_cache("elevation", lat, lon, _fetch_elevation, fresh_for=float("inf"))

if __name__ == "__main__":
    print(get_elevation(31.95, 35.93))
    print(get_elevation(999, 0))
