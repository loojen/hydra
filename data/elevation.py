import math

try:
    from .weather import MET_URL, fetch_with_cache, get_json, met_headers
except ImportError:
    from weather import MET_URL, fetch_with_cache, get_json, met_headers

URL = "https://api.open-meteo.com/v1/elevation"
OFFSET_M = 500


def surrounding_points(lat, lon):
    d_lat = OFFSET_M / 111_320
    d_lon = d_lat / max(math.cos(math.radians(lat)), 0.01)
    return [(lat, lon), (lat + d_lat, lon), (lat - d_lat, lon),
            (lat, lon + d_lon), (lat, lon - d_lon)]



def _fetch_elevation(lat, lon):
    """Open-Meteo first; if it refuses (busy, down), the height MET Norway gives with its forecast."""
    try:
        return _fetch_elevation_open_meteo(lat, lon)
    except ValueError:
        raise                      # Open-Meteo answered but the data is bad: report it
    except Exception as first_error:
        try:
            return _fetch_elevation_met(lat, lon)
        except Exception as second_error:
            raise RuntimeError(f"Open-Meteo: {first_error}; MET Norway: {second_error}") from second_error


def _fetch_elevation_met(lat, lon):
    data = get_json(MET_URL, {"lat": f"{lat:.4f}", "lon": f"{lon:.4f}"}, met_headers())
    coords = (data.get("geometry") or {}).get("coordinates") or []
    height = coords[2] if len(coords) > 2 else None   # [lon, lat, height in metres]
    if not isinstance(height, (int, float)) or isinstance(height, bool) or not math.isfinite(height):
        raise ValueError("incomplete_elevation_data")
    return {
        "elevation_m": height,
        "below_surroundings_m": None,      # MET Norway gives one point only
        "source": "MET Norway terrain height (api.met.no, CC BY 4.0)",
    }


def _fetch_elevation_open_meteo(lat, lon):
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
