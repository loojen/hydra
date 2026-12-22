"""Send an approved alert to a short list of people: by email and, if set up, by SMS.

Runs only after a person approved the report (called from send_node). Every message says it is a
TEST from a student prototype. The recipients live only in the app's Secrets (never in the code or the
database), and each channel works on its own: a missing or failing channel never stops the other one
or the agent.

Email, way 1 (free, Gmail over SMTP; some hosts block SMTP):
    ALERT_EMAIL_USER          the Gmail address that sends
    ALERT_EMAIL_APP_PASSWORD  a Gmail "app password" (not the normal password)
    ALERT_EMAILS              recipients, separated by commas
Email, way 2 (free, your own Gmail through a small Google Apps Script, over normal HTTPS):
    EMAIL_RELAY_URL           the web-app address of the script (docs/email_relay.gs)
    EMAIL_RELAY_SECRET        a password you choose, written both in the script and here
    ALERT_EMAILS              recipients, separated by commas
Email, way 3 (free Brevo plan, over normal HTTPS, used when SMTP fails or is not set up):
    BREVO_API_KEY             API key from brevo.com
    ALERT_EMAIL_USER          the sender address, verified in Brevo
    ALERT_EMAILS              recipients, separated by commas
SMS (optional, Twilio, paid; a trial account can only text numbers verified in Twilio):
    TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM
    ALERT_PHONES              recipients in international form (+9627...), separated by commas
"""
import os
import re
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

import requests

MAX_SMS = 5  # protects the paid SMS credit


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


def smtp_configured() -> bool:
    return bool(os.getenv("ALERT_EMAIL_USER") and os.getenv("ALERT_EMAIL_APP_PASSWORD") and _list("ALERT_EMAILS"))


def relay_configured() -> bool:
    return bool(os.getenv("EMAIL_RELAY_URL") and os.getenv("EMAIL_RELAY_SECRET") and _list("ALERT_EMAILS"))


def brevo_configured() -> bool:
    return bool(os.getenv("BREVO_API_KEY") and os.getenv("ALERT_EMAIL_USER") and _list("ALERT_EMAILS"))


def email_configured() -> bool:
    return smtp_configured() or relay_configured() or brevo_configured()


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


def _email_html(alert, place, report_id, scenario) -> str:
    return (f'<div dir="rtl" style="font-family:Arial,sans-serif;font-size:16px;line-height:1.7">'
            f'<p style="background:#FEF3C7;padding:8px 12px;border-radius:8px"><b>🧪 تنبيه تجريبي من HYDRA</b>'
            f'{" (سيناريو محاكاة)" if scenario else ""}</p>'
            f'<p><b>📍 {escape(place)}</b></p><p>{escape(alert.get("ar", ""))}</p></div>'
