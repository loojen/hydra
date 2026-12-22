"""The whole agent, end to end, with the rain simulator (no internet needed).

Only the rain is simulated; the plan, the elevation tool (replaced here by a fixed answer so the test
runs offline), the real risk engine and the human-approval stop are the real code paths.
"""
import agent.workflow as wf
from data.scenarios import SOURCE

IRBID = (32.556, 35.85)


def _fake_elevation(lat, lon):
    # upstream points are higher than the city, as in reality
    return {"ok": True, "elevation_m": 600 if lat > 32.54 else 760, "data_quality": "ok", "source": "test"}


def _run(monkeypatch, scenario, lat_lon=IRBID):
    monkeypatch.setitem(wf.TOOLS, "get_elevation", _fake_elevation)
    monkeypatch.setattr(wf, "llm", None)  # use the safe default plan, so no API key is needed
    return wf.start_run(*lat_lon, region_name="Irbid", scenario=scenario)


def test_upstream_storm_stops_for_human_approval(monkeypatch):
    out = _run(monkeypatch, "upstream_storm")
    assert out["waiting_for_approval"] is True
    assert out["thread_id"].startswith("sim-")
    state = wf.app.get_state({"configurable": {"thread_id": out["thread_id"]}}).values
    a = state["assessment"]
    assert a["risk_level"] == "Elevated Risk"
    assert a["scenario"] == "upstream_storm"
    assert SOURCE in a["sources"]            # always labelled as simulated
    assert state["upstream"]                 # upstream points were really checked


def test_dry_scenario_needs_no_approval(monkeypatch):
    out = _run(monkeypatch, "dry")
    assert out["waiting_for_approval"] is False
    assert out["assessment"]["risk_level"] == "No Elevated Indicators"


def test_outage_scenario_never_says_safe(monkeypatch):
    out = _run(monkeypatch, "outage")
    assert out["assessment"]["risk_level"] == "Unable to Assess"


def test_storm_with_no_upstream_points_falls_on_the_site(monkeypatch):
    out = _run(monkeypatch, "upstream_storm", lat_lon=(32.34, 36.21))  # Mafraq: no known upstream points
    assert out["waiting_for_approval"] is True


def test_real_runs_are_not_marked_as_scenarios(monkeypatch):
    monkeypatch.setitem(wf.TOOLS, "get_elevation", _fake_elevation)
    monkeypatch.setitem(wf.TOOLS, "get_weather", lambda lat, lon: {
        "ok": True, "hourly_next_24h_mm": [0] * 24, "data_quality": "ok", "source": "real"})
    monkeypatch.setattr(wf, "llm", None)
    out = wf.start_run(*IRBID, region_name="Irbid")
    assert out["thread_id"].startswith("run-")
    assert "scenario" not in out["assessment"]


def test_paused_runs_survive_a_restart(monkeypatch):
    """Requests waiting for approval are kept in a file, not only in memory."""
    assert type(wf.CHECKPOINTER).__name__ == "SqliteSaver"
    out = _run(monkeypatch, "upstream_storm")
    # a fresh connection to the same file sees the paused run, as a restarted server would
    import sqlite3
    from langgraph.checkpoint.sqlite import SqliteSaver
    fresh = wf.graph.compile(checkpointer=SqliteSaver(sqlite3.connect(wf.AGENT_DB, check_same_thread=False)))
    snap = fresh.get_state({"configurable": {"thread_id": out["thread_id"]}})
    assert "approval" in snap.next


def test_lost_run_is_finished_from_the_saved_request(monkeypatch):
    import agent_bridge
    from simulation import eoc
    out = _run(monkeypatch, "upstream_storm")
    eoc.save_approval_request(out["thread_id"], out["request"]["assessment"])
    def lost(thread_id, approved, reviewer, note=""):  # same signature as the real resume_run
        raise RuntimeError("run lost")
    monkeypatch.setattr(agent_bridge, "_real_resume", lost)
    result = agent_bridge.resume(out["thread_id"], "approve", "Duty Operator")
    assert result["status"] == "sent" and result["recovered"] is True


def test_every_step_is_logged_in_the_database(monkeypatch):
    from audit_log import read_log
    out = _run(monkeypatch, "upstream_storm")
    events = [e["event"] for e in read_log(out["thread_id"])]
    for needed in ("plan_fallback_used", "step_executed", "assessed", "approval_requested"):
        assert needed in events
        
