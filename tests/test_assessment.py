"""Tests for the risk engine. Run with:  pytest -q"""
from risk_engine.assessment import ELEVATED, NOT_ELEVATED, UNABLE, assess
from simulation import eoc

REGION = {"name": "Test area", "lat": 31.6, "lon": 35.6}
SOURCES = ["Open-Meteo forecast (test values)"]


def point(label, rain, elevation=None):
    return {"label": label, "lat": 31.6, "lon": 35.6, "elevation_m": elevation, "precip_mm": rain}


DRY = [0.0] * 6


def test_storm_upstream_clear_site_is_elevated():
    """The HYDRA case: heavy rain upstream, nothing at the site."""
    out = assess(REGION, point("Site", DRY, -200), [point("Madaba", [2, 4, 6, 5, 2, 1], 780)], SOURCES)
    assert out["risk_level"] == ELEVATED
    assert any("clear skies" in r for r in out["reasons"])


def test_light_rain_everywhere_is_not_elevated():
    out = assess(REGION, point("Site", [0.5] * 6), [point("Up", [0.8] * 6)], SOURCES)
    assert out["risk_level"] == NOT_ELEVATED


def test_dry_is_not_elevated():
    out = assess(REGION, point("Site", DRY), [point("Up", DRY)], SOURCES)
    assert out["risk_level"] == NOT_ELEVATED


def test_heavy_rain_at_site_is_elevated():
    out = assess(REGION, point("Site", [3, 3, 3, 3, 3, 3]), [], SOURCES)
    assert out["risk_level"] == ELEVATED


def test_intense_single_hour_is_elevated():
    out = assess(REGION, point("Site", DRY), [point("Up", [0, 0, 22, 0, 0, 0])], SOURCES)
    assert out["risk_level"] == ELEVATED
    assert any("intense burst" in r for r in out["reasons"])


def test_no_data_is_unable_not_a_crash():
    out = assess(REGION, point("Site", []), [point("Up", None)], SOURCES)
    assert out["risk_level"] == UNABLE
    assert out["data_quality"] == "unavailable"


def test_missing_hours_are_rejected():
    out = assess(REGION, point("Site", [None, None, 1, None, None, 0]), [], SOURCES)
    assert out["risk_level"] == UNABLE


def test_impossible_values_are_rejected():
    out = assess(REGION, point("Site", [0, 0, 999, 0, 0, 0]), [], SOURCES)
    assert out["risk_level"] == UNABLE


def test_upstream_point_lower_than_site_is_ignored():
    """A point below the site cannot drain into it, so its rain must not raise the risk."""
    out = assess(REGION, point("Site", DRY, 500), [point("Lower", [5, 5, 5, 5, 5, 5], 100)], SOURCES)
    assert out["risk_level"] == NOT_ELEVATED
    assert any("lower than the site" in r for r in out["reasons"])


def test_stale_data_is_marked():
    out = assess(REGION, point("Site", DRY), [point("Up", DRY)], SOURCES, stale=True)
    assert out["data_quality"] == "stale"


def test_one_bad_upstream_point_does_not_stop_the_assessment():
    out = assess(REGION, point("Site", DRY), [point("Broken", None), point("Up", [4, 4, 4, 4, 0, 0])], SOURCES)
    assert out["risk_level"] == ELEVATED


def test_result_fits_the_eoc_and_pages():
    """The result must have every field the EOC needs, and its level must be understood by the pages."""
    out = assess(REGION, point("Site", DRY), [point("Up", DRY)], SOURCES)
    assert all(key in out for key in eoc.REQUIRED)
    for level, expected in [(ELEVATED, "ELEVATED"), (NOT_ELEVATED, "NOT_ELEVATED"), (UNABLE, "UNABLE")]:
        assert eoc.normalize_risk_level(level) == expected
