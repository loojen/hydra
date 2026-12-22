"""Send an approved alert to a short list of people: by email and, if set up, by SMS.

Runs only after a person approved the report (called from send_node). Every message says it is a
TEST from a student prototype. The recipients live only in the app's Secrets (never in the code or the
database), and each channel works on its own: a missing or failing channel never stops the other one
or the agent.

Email (free, Gmail):
    ALERT_EMAIL_USER          the Gmail address that sends
    ALERT_EMAIL_APP_PASSWORD  a Gmail "app password" (not the normal password)
    ALERT_EMAILS              recipients, separated by commas
SMS (optional, Twilio, paid; a trial account can only text numbers verified in Twilio):
    TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM
    ALERT_PHONES              recipients in international form (+9627...), separated by commas
"""
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

import requests

MAX_SMS = 5  # protects the paid SMS credit


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


def email_configured() -> bool:
    return bool(os.getenv("ALERT_EMAIL_USER") and os.getenv("ALERT_EMAIL_APP_PASSWORD") and _list("ALERT_EMAILS"))


def sms_configured() -> bool:
    return bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN")
                and os.getenv("TWILIO_FROM") and _list("ALERT_PHONES"))


def format_message(alert: dict, place: str, report_id: str, scenario: str | None = None) -> str:
    head = "🧪 [HYDRA – تنبيه تجريبي / TEST ALERT]"
    if scenario:
        head += "\n(سيناريو محاكاة – simulated scenario)"
    return (f"{head}\n📍 {place}\n\n{alert.get('ar', '')}\n\n{alert.get('en', '')}\n\n"
            f"ℹ️ نموذج طلابي، مش تحذير رسمي. Student prototype, not an official warning.\n"
            f"Report: {report_id}")


def sms_text(alert: dict, place: str, scenario: str | None = None) -> str:
    """Short Arabic text (Arabic SMS parts hold only 70 characters each)."""
    tag = "تجربة/محاكاة" if scenario else "تجربة"
    return f"HYDRA ({tag}) {place}: {alert.get('ar', '')} نموذج طلابي، مش تحذير رسمي."[:300]


def _send_email(alert, place, report_id, scenario) -> dict:
    user, to = os.environ["ALERT_EMAIL_USER"], _list("ALERT_EMAILS")
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"🧪 HYDRA test alert – {place}"
    msg["From"] = user
    msg["To"] = user          # recipients go in Bcc, so they do not see each other's addresses
    text = format_message(alert, place, report_id, scenario)
    html = (f'<div dir="rtl" style="font-family:Arial,sans-serif;font-size:16px;line-height:1.7">'
            f'<p style="background:#FEF3C7;padding:8px 12px;border-radius:8px"><b>🧪 تنبيه تجريبي من HYDRA</b>'
            f'{" (سيناريو محاكاة)" if scenario else ""}</p>'
            f'<p><b>📍 {escape(place)}</b></p><p>{escape(alert.get("ar", ""))}</p></div>'
            f'<div dir="ltr" style="font-family:Arial,sans-serif;font-size:15px;line-height:1.6">'
            f'<p>{escape(alert.get("en", ""))}</p>'
            f'<p style="color:#64748B;font-size:13px">Student prototype (RoboCraft 2.0.0), not an official warning. '
            f'Official warnings come from the Civil Defence and the Jordan Meteorological Department. '
            f'Report {escape(report_id)}.</p></div>')
    msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(user, os.environ["ALERT_EMAIL_APP_PASSWORD"])
        smtp.sendmail(user, [user] + to, msg.as_string())
    return {"sent": True, "count": len(to)}


def _send_sms(alert, place, scenario) -> dict:
    sid, token = os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"]
    body = sms_text(alert, place, scenario)
    ok, failed = 0, 0
    for phone in _list("ALERT_PHONES")[:MAX_SMS]:
        resp = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", timeout=15,
                             auth=(sid, token), data={"From": os.environ["TWILIO_FROM"], "To": phone, "Body": body})
        ok, failed = (ok + 1, failed) if resp.status_code in (200, 201) else (ok, failed + 1)
    return {"sent": ok > 0, "count": ok, "failed": failed}


def send_alert(alert: dict, place: str, report_id: str, scenario: str | None = None) -> dict:
    """{"sent": bool, "reason": str, "email": {...}, "sms": {...}}; never raises, never logs addresses or keys."""
    if not alert:
        return {"sent": False, "reason": "no alert message"}
    result = {}
    for name, ready, send in (("email", email_configured, lambda: _send_email(alert, place, report_id, scenario)),
                              ("sms", sms_configured, lambda: _send_sms(alert, place, scenario))):
        if not ready():
            result[name] = {"sent": False, "reason": "not configured"}
            continue
        try:
            result[name] = send()
        except Exception as e:  # only the error type: no address, number or key ends up in the log
            result[name] = {"sent": False, "reason": f"error: {e.__class__.__name__}"}
    sent = any(r.get("sent") for r in result.values())
    reason = "" if sent else "; ".join(f"{k}: {v.get('reason', 'failed')}" for k, v in result.items())
    return {"sent": sent, "reason": reason, **result}
