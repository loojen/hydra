"""Point elevation retrieval and local terrain comparison for HYDRA."""

import math

try:
    from .weather import (
        MET_URL, NoLandError, fetch_with_cache, get_json, met_headers, valid_coords,
    )
except ImportError:
    from weather import (
        MET_URL, NoLandError, fetch_with_cache, get_json, met_headers, valid_coords,
    )

URL = "https://api.open-meteo.com/v1/elevation"
OFFSET_M = 500


def surrounding_points(lat, lon, offset_m=OFFSET_M):
    """Return center plus four cardinal samples approximately offset_m away.

    Longitude spacing is adjusted for latitude. Coordinates are clamped at the
    poles/dateline so edge locations remain valid global coordinates.
    """
    if not valid_coords(lat, lon):
        raise ValueError("invalid_coordinates")
    lat, lon = float(lat), float(lon)
    if not isinstance(offset_m, (int, float)) or isinstance(offset_m, bool) \
            or not math.isfinite(offset_m) or offset_m <= 0:
        raise ValueError("invalid_offset")

    d_lat = float(offset_m) / 111_320.0
    cos_lat = abs(math.cos(math.radians(lat)))
    d_lon = d_lat / max(cos_lat, 0.01)
    return [
        (lat, lon),
        (min(90.0, lat + d_lat), lon),
        (max(-90.0, lat - d_lat), lon),
        (lat, min(180.0, lon + d_lon)),
        (lat, max(-180.0, lon - d_lon)),
    ]


def _valid_elevation(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and -12_000 <= value <= 10_000)


def _fetch_elevation(lat, lon):
    """Try Copernicus DEM through Open-Meteo, then MET Norway as a fallback."""
    try:
        return _fetch_elevation_open_meteo(lat, lon)
    except NoLandError:
        # A confirmed sea/no-land response is not a provider outage.
        raise
    except Exception as first_error:
        try:
            return _fetch_elevation_met(lat, lon)
        except Exception as second_error:
            raise RuntimeError(
                f"Open-Meteo: {first_error}; MET Norway: {second_error}"
            ) from second_error


def _fetch_elevation_met(lat, lon):
    data = get_json(MET_URL, {"lat": f"{lat:.4f}", "lon": f"{lon:.4f}"}, met_headers())
    coords = (data.get("geometry") or {}).get("coordinates") or []
    # MET Norway geometry coordinates are [longitude, latitude, height in metres].
    height = coords[2] if isinstance(coords, (list, tuple)) and len(coords) > 2 else None
    if not _valid_elevation(height):
        raise ValueError("incomplete_elevation_data")
    return {
        "elevation_m": float(height),
        "below_surroundings_m": None,  # This provider supplies a single point only.
        "source": "MET Norway terrain height (api.met.no, CC BY 4.0)",
    }


def _fetch_elevation_open_meteo(lat, lon):
    points = surrounding_points(lat, lon)
    data = get_json(URL, {
        "latitude": ",".join(f"{point[0]:.6f}" for point in points),
        "longitude": ",".join(f"{point[1]:.6f}" for point in points),
    })
    values = data.get("elevation")
    if (not isinstance(values, list) or len(values) != 5
            or any(not _valid_elevation(value) for value in values)):
        raise ValueError(data.get("reason", "incomplete_elevation_data"))
    if all(value == 0 for value in values):
        raise NoLandError("no_land_elevation_data")

    center, surrounding = values[0], values[1:]
    surrounding_average = sum(surrounding) / len(surrounding)
    return {
        "elevation_m": float(center),
        "below_surroundings_m": round(surrounding_average - center, 1),
        "surrounding_elevations_m": [float(value) for value in surrounding],
        "surrounding_average_m": round(surrounding_average, 1),
        "sample_offset_m": OFFSET_M,
        "source": "Open-Meteo (Copernicus DEM)",
    }


def get_elevation(lat, lon):
    """Get elevation; terrain data is cached indefinitely when fully sampled.

    A single-point MET Norway fallback is returned but is not treated as a complete
    five-point terrain sample, so a later call can retry the richer DEM source.
    """
    return fetch_with_cache(
        "elevation", lat, lon, _fetch_elevation,
        fresh_for=float("inf"),
        complete=lambda data: (
            data.get("below_surroundings_m") is not None
            and isinstance(data.get("surrounding_elevations_m"), list)
            and len(data["surrounding_elevations_m"]) == 4
        ),
    )


if __name__ == "__main__":
    print(get_elevation(31.95, 35.93))
    print(get_elevation(999, 0))
    print(get_elevation(35.0, 20.0))
