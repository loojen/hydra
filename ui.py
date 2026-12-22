"""Shared Streamlit helpers used by every page."""
from __future__ import annotations

import html
from datetime import datetime

import streamlit as st

from hydra_core.config import AREAS, DEFAULT_AREA
from hydra_core.i18n import APPROVAL_LABEL, STATUS_LABEL, t

CITIZEN_PAGE = "views/Citizen.py"
OPERATOR_PAGE = "views/Operator.py"
EOC_PAGE = "views/EOC.py"
STAFF_PAGE = "views/Staff.py"


def is_staff() -> bool:
    """True once the staff password was entered in this browser session."""
    return bool(st.session_state.get("staff_ok"))


def lang() -> str:
    return "ar" if st.session_state.get("language", "English") == "العربية" else "en"


def tt(key: str, **kw) -> str:
    return t(key, lang(), **kw)


def esc(x) -> str:
    return html.escape(str(x))


def page_head(title: str, sub: str = "") -> None:
    st.markdown(f'<div class="page-head"><h1>{esc(title)}</h1>'
                + (f"<p>{esc(sub)}</p>" if sub else "") + "</div>", unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="section-title">{esc(title)}</div>', unsafe_allow_html=True)


def demo_banner() -> None:
    st.markdown(f'<div class="demo-banner">⚠ {esc(tt("demo_banner"))}</div>', unsafe_allow_html=True)


def notice(text: str) -> None:
    st.markdown(f'<div class="notice">{esc(text)}</div>', unsafe_allow_html=True)


def footer() -> None:
    notice(tt("disclaimer"))
    st.markdown(f'<p class="footer">{esc(tt("footer"))}</p>', unsafe_allow_html=True)


def state_class(state: str) -> str:
    return {"ELEVATED": "elevated", "NOT_ELEVATED": "ok"}.get(state, "na")


def badge(text: str, cls: str = "") -> str:
    return f'<span class="badge {cls}">{esc(text)}</span>'


def status_label(status: str) -> str:
    return STATUS_LABEL.get(status, {}).get(lang(), status)


def approval_label(a: str) -> str:
    return APPROVAL_LABEL.get(a, {}).get(lang(), a)


def area_ids() -> list[str]:
    return list(AREAS)


def area_name(area_id: str) -> str:
    a = AREAS.get(area_id)
    return a.name(lang()) if a else area_id


def fmt_time(iso: str | None) -> str:
    if not iso:
        return "-"
    try:
        return datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return iso


def is_demo_mode() -> bool:
    return st.session_state.get("data_mode", "live") == "demo"


def default_area() -> str:
    return DEFAULT_AREA


ALERT_HOURS = 6


def active_alerts_banner() -> None:
    """Red banner on the public pages while an approved Elevated Risk report is less than 6 hours old."""
    try:
        from datetime import timedelta

        from simulation import eoc
        since = datetime.now(eoc.TZ) - timedelta(hours=ALERT_HOURS)
        recent = [r for r in eoc.list_reports(limit=50)
                  if r.get("risk_level") == "ELEVATED" and datetime.fromisoformat(r["received_at"]) >= since]
    except Exception:
        return
    if not recent:
        return
    ar = lang() == "ar"
    places = []
    for r in recent:
        rep = r.get("report") or {}
        test = bool(rep.get("scenario")) or any("DEMO" in s or "simulator" in s for s in rep.get("sources", []))
        name = r.get("region_name") or "-"
        if name not in [p[0] for p in places]:
            places.append((name, test))
    names = "، ".join(f"{n}{' (تجربة)' if t_ else ''}" for n, t_ in places) if ar else \
        ", ".join(f"{n}{' (test)' if t_ else ''}" for n, t_ in places)
    text = (f"🚨 تنبيه تجريبي فعّال (وافق عليه المسؤول): خطر سيول مرتفع في {names}. "
            f"ابتعد عن الأودية واتبع تعليمات الدفاع المدني (911).") if ar else \
        (f"🚨 Active test alert (approved by staff): elevated flash flood risk in {names}. "
         f"Stay away from wadis and follow the Civil Defence (911).")
    st.markdown(f'<div style="background:#DC2626;color:#fff;border-radius:14px;padding:14px 18px;'
                f'font-weight:700;font-size:16px;margin:0 0 14px 0;line-height:1.6">{esc(text)}</div>',
                unsafe_allow_html=True)
