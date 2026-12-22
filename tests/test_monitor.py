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


def test_messages_are_skipped_without_secrets(monkeypatch):
    for name in ("ALERT_EMAIL_USER", "ALERT_EMAIL_APP_PASSWORD", "ALERT_EMAILS", "TWILIO_ACCOUNT_SID", "ALERT_PHONES"):
        monkeypatch.delenv(name, raising=False)
    out = notify.send_alert({"ar": "x", "en": "y"}, "Irbid", "EOC-1")
    assert out["sent"] is False and out["email"]["reason"] == "not configured" and out["sms"]["reason"] == "not configured"


def test_messages_are_always_marked_as_test():
    text = notify.format_message({"ar": "نص", "en": "text"}, "Irbid", "EOC-1", scenario="upstream_storm")
    assert "TEST" in text and "تجريبي" in text and "not an official warning" in text
    assert "تجربة" in notify.sms_text({"ar": "نص"}, "Irbid") and len(notify.sms_text({"ar": "x" * 900}, "Irbid")) <= 300


def test_email_is_sent_to_hidden_recipients(monkeypatch):
    sent = {}

    class FakeSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def login(self, user, password): sent["login"] = user
        def sendmail(self, frm, to, body): sent.update(frm=frm, to=to, body=body)
    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setenv("ALERT_EMAIL_USER", "hydra.test@example.com")
    monkeypatch.setenv("ALERT_EMAIL_APP_PASSWORD", "app-password")
    monkeypatch.setenv("ALERT_EMAILS", "a@example.com, b@example.com")
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)
    out = notify.send_alert({"ar": "تنبيه", "en": "alert"}, "Irbid", "EOC-1")
    assert out["sent"] is True and out["email"]["count"] == 2
    assert set(sent["to"]) >= {"a@example.com", "b@example.com"}
    assert "a@example.com" not in sent["body"].split("Subject")[0]  # not shown in the headers (Bcc)


def test_a_failing_channel_never_raises(monkeypatch):
    monkeypatch.setenv("ALERT_EMAIL_USER", "x@example.com")
    monkeypatch.setenv("ALERT_EMAIL_APP_PASSWORD", "bad")
    monkeypatch.setenv("ALERT_EMAILS", "a@example.com")
    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", lambda *a, **k: (_ for _ in ()).throw(OSError("no network")))
    out = notify.send_alert({"ar": "x", "en": "y"}, "Irbid", "EOC-1")
    assert out["sent"] is False and "OSError" in out["email"]["reason"]


def test_email_falls_back_to_brevo_when_smtp_is_blocked(monkeypatch):
    monkeypatch.setenv("ALERT_EMAIL_USER", "hydra.test@example.com")
    monkeypatch.setenv("ALERT_EMAIL_APP_PASSWORD", "app-password")
    monkeypatch.setenv("ALERT_EMAILS", "a@example.com")
    monkeypatch.setenv("BREVO_API_KEY", "key")
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)

    def blocked(*a, **k):
        raise notify.smtplib.SMTPServerDisconnected("closed")
    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", blocked)
    monkeypatch.setattr(notify.smtplib, "SMTP", blocked)
    calls = []
    monkeypatch.setattr(notify.requests, "post", lambda url, **k: calls.append(k["json"]) or type("R", (), {"status_code": 201})())
    out = notify.send_alert({"ar": "تنبيه", "en": "alert"}, "Irbid", "EOC-1")
    assert out["sent"] is True and out["email"]["via"] == "brevo"
    assert calls[0]["bcc"] == [{"email": "a@example.com"}]


def test_email_can_go_through_the_apps_script_relay(monkeypatch):
    for name in ("ALERT_EMAIL_APP_PASSWORD", "BREVO_API_KEY", "TWILIO_ACCOUNT_SID"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("EMAIL_RELAY_URL", "https://script.google.com/macros/s/test/exec")
    monkeypatch.setenv("EMAIL_RELAY_SECRET", "secret")
    monkeypatch.setenv("ALERT_EMAILS", "a@example.com, b@example.com")
    sent = []
    monkeypatch.setattr(notify.requests, "post", lambda url, **k: sent.append(k["json"]) or
                        type("R", (), {"ok": False, "status_code": 302, "text": "", "headers": {"Location": "https://echo"}})())
    monkeypatch.setattr(notify.requests, "get", lambda url, **k:
                        type("R", (), {"ok": True, "status_code": 200, "text": "OK", "headers": {}})())
    out = notify.send_alert({"ar": "تنبيه", "en": "alert"}, "Irbid", "EOC-1")
    assert out["sent"] is True and out["email"]["via"] == "apps-script"
    assert sent[0]["to"] == ["a@example.com", "b@example.com"] and sent[0]["secret"] == "secret"
