"""Automatic monitoring and the Telegram test channel (no internet needed)."""
import agent.workflow as wf
import monitor
import notify
from hydra_core.config import AREAS


def _tools(monkeypatch, rain_mm_per_hour):
    monkeypatch.setitem(wf.TOOLS, "get_weather", lambda lat, lon: {
        "ok": True, "hourly_next_24h_mm": [rain_mm_per_hour] * 6 + [0] * 18, "data_quality": "ok", "source": "test"})
    monkeypatch.setitem(wf.TOOLS, "get_elevation", lambda lat, lon: {"ok": True, "elevation_m": 500, "data_quality": "ok"})
    monkeypatch.setattr(wf, "llm", None)


def test_dry_day_scan_checks_every_area(monkeypatch):
    _tools(monkeypatch, 0)
    results = monitor.scan_once()
    assert len(results) == len(AREAS)
    assert all(r["level"] == "NOT_ELEVATED" for r in results)
    assert set(monitor.latest_states()) == set(AREAS)


def test_storm_waits_for_a_person_and_is_not_asked_twice(monkeypatch):
    _tools(monkeypatch, 5)  # 30 mm in 6 hours everywhere
    first = monitor.scan_once()
    assert all(r["level"] == "ELEVATED" and r["waiting"] for r in first)
    second = monitor.scan_once()
    assert all(r.get("skipped") for r in second)  # one waiting request per area is enough


def test_routine_scan_does_not_call_the_model(monkeypatch):
    _tools(monkeypatch, 0)

    class Boom:
        def invoke(self, prompt):
            raise AssertionError("the model must not be called for routine plans")
    monkeypatch.setattr(wf, "llm", Boom())
    monitor.scan_once()


def test_telegram_is_skipped_without_secrets(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    out = notify.send_alert({"ar": "x", "en": "y"}, "Irbid", "EOC-1")
    assert out == {"sent": False, "reason": "telegram not configured"}


def test_telegram_message_is_always_marked_as_test():
    text = notify.format_message({"ar": "نص", "en": "text"}, "Irbid", "EOC-1", scenario="upstream_storm")
    assert "TEST" in text and "تجريبي" in text and "not an official warning" in text
