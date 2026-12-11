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


def state_label(state: str) -> str:
    from hydra_core.reports import STATE_LABEL   # imported here so the home page needs no analysis modules
    return STATE_LABEL[lang()].get(state, state)


def level_label(level) -> str:
    from hydra_core.reports import LEVEL_LABEL
    return LEVEL_LABEL[lang()].get(level, str(level))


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