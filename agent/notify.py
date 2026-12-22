"""Publish an approved alert to a Telegram test channel.

Runs only after a person approved the report (called from send_node). Every message says it is a
TEST from a student prototype. Needs two secrets: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID; without them
nothing is sent and the agent just notes it in its log.
"""
import os

import requests

API = "https://api.telegram.org/bot{token}/sendMessage"


def configured() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def format_message(alert: dict, place: str, report_id: str, scenario: str | None = None) -> str:
    head = "🧪 [HYDRA – تنبيه تجريبي / TEST ALERT]"
    if scenario:
        head += "\n(سيناريو محاكاة – simulated scenario)"
    return (f"{head}\n📍 {place}\n\n{alert.get('ar', '')}\n\n{alert.get('en', '')}\n\n"
            f"ℹ️ نموذج طلابي، مش تحذير رسمي. Student prototype, not an official warning.\n"
            f"Report: {report_id}")


def send_alert(alert: dict, place: str, report_id: str, scenario: str | None = None) -> dict:
    """{"sent": bool, "reason": str}; never raises."""
    if not alert:
        return {"sent": False, "reason": "no alert message"}
    if not configured():
        return {"sent": False, "reason": "telegram not configured"}
    try:
        resp = requests.post(API.format(token=os.environ["TELEGRAM_BOT_TOKEN"]), timeout=10, json={
            "chat_id": os.environ["TELEGRAM_CHAT_ID"],
            "text": format_message(alert, place, report_id, scenario),
            "disable_web_page_preview": True,
        })
        ok = resp.ok and resp.json().get("ok")
        return {"sent": bool(ok), "reason": "" if ok else f"telegram answered {resp.status_code}"}
    except Exception as e:  # never show the token: only the error type
        return {"sent": False, "reason": f"telegram error: {e.__class__.__name__}"}
