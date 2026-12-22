"""Rain simulator for test scenarios (Demo mode).

Only the RAIN is simulated. Everything else in a demo run is real: the agent plans with the language
model, the elevation tool fetches real ground heights, the real risk engine decides, and a real approval
request waits for a person. Every simulated answer says so in its source, so it can never pass for a
real forecast.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

SOURCE = "HYDRA rain simulator (test data, not a forecast)"

# rain for the next 24 hours (mm per hour), for the site and for points upstream of it
SCENARIOS = {
    # a storm over the mountains while the site stays almost dry: the classic flash-flood case
    "upstream_storm": {"site": [0.2] * 6 + [0] * 18, "upstream": [4, 5, 4, 3, 2, 1] + [0] * 18,
                       # with no known upstream points, the storm falls on the site itself
                       "site_alone": [3, 6, 5, 4, 2, 1] + [0] * 18},
    "light_rain": {"site": [0.5, 1, 0.5, 0.3, 0, 0] + [0] * 18, "upstream": [1, 1.5, 1, 0.5, 0, 0] + [0] * 18},
    "dry": {"site": [0] * 24, "upstream": [0] * 24},
    "outage": None,  # the weather service does not answer
}


def simulated_weather(scenario: str, role: str, has_upstream: bool = True) -> dict:
    """Same shape as data.weather.get_weather, so the agent and the engine treat it the same way.
    role = "site" or "upstream"."""
    pattern = SCENARIOS.get(scenario, SCENARIOS["upstream_storm"])
    if pattern is None:
        return {"ok": False, "error": "simulated outage: the weather service did not answer",
                "data_quality": "unavailable", "source": SOURCE}
    key = "site_alone" if role == "site" and not has_upstream and "site_alone" in pattern else role
    return {
        "ok": True,
        "source": SOURCE,
        "data_quality": "ok",
        "fetched_at": datetime.now(ZoneInfo("Asia/Amman")).isoformat(timespec="seconds"),
        "hourly_next_24h_mm": list(pattern[key]),
    }
