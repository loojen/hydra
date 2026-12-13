"""Tests for the link between the data tools and the risk engine (no internet needed)."""
from risk_engine.assessment import ELEVATED, NOT_ELEVATED, UNABLE
from risk_engine.from_tools import assess_from_tools, upstream_points

REGION = {"name": "31.62, 35.59", "lat": 31.62, "lon": 35.59}


def weather(hourly, quality="ok"):
    return {"ok": True, "data_quality": quality, "hourly_next_24h_mm": hourly,
            "source": "Open-Meteo", "fetched_at": "2026-12-13T20:00:00+00:00"}


def elevation(m):
    return {"ok": True, "elevation_m": m, "source": "Open-Meteo (Copernicus DEM)"}


FAILED = {"ok": False, "data_quality": "unavailable", "error": "timeout"}
DRY = [0.0] * 24


def test_known_area_has_upstream_points():
    assert len(upstream_points(31.615, 35.585)) >= 3      # Zarqa Ma'in
    assert upstream_points(30.0, 37.5) == []              # desert, no known area


def test_storm_upstream_from_tool_results():
    out = assess_from_tools(REGION, (weather(DRY), elevation(-170)),
                            [("Madaba", weather([3, 4, 5, 4, 2, 1] + [0] * 18), elevation(780))])
    assert out["risk_level"] == ELEVATED
    assert "Open-Meteo" in out["sources"]


def test_dry_from_tool_results():
    out = assess_from_tools(REGION, (weather(DRY), elevation(-170)), [("Madaba", weather(DRY), elevation(780))])
    assert out["risk_level"] == NOT_ELEVATED


def test_all_tools_failed_is_unable():
    out = assess_from_tools(REGION, (FAILED, FAILED), [("Madaba", FAILED, FAILED)])
    assert out["risk_level"] == UNABLE


def test_outside_jordan_is_unable_with_reason():
    outside = {"ok": False, "data_quality": "unavailable", "error": "outside_coverage_area"}
    out = assess_from_tools({"name": "Cairo", "lat": 30.04, "lon": 31.24}, (outside, outside))
    assert out["risk_level"] == UNABLE
    assert any("outside Jordan" in r for r in out["reasons"])


def test_stale_tool_data_is_marked():
    out = assess_from_tools(REGION, (weather(DRY, "stale"), elevation(-170)))
    assert out["data_quality"] == "stale"
