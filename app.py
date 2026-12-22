"""HYDRA entry point: run with `streamlit run app.py`.

The language / appearance switch (top of the page) and the prototype settings (sidebar)
live here so they appear on every page, and st.navigation gives the pages translated names.
"""
import inspect

import streamlit as st

from brand import sidebar_brand
from hydra_core.config import load_settings
from theme import apply_theme
from ui import is_staff, lang, tt

st.set_page_config(page_title="HYDRA | Flood Early Warning", page_icon="🌊", layout="wide")
load_settings()  # loads .env / Streamlit secrets into the environment once


@st.cache_resource(show_spinner=False)
def _start_monitoring() -> bool:
    """The agent checks every area by itself every 30 minutes (monitor.py). Started once per server."""
    try:
        import monitor
        return monitor.ensure_started()
    except Exception:
        return False


_start_monitoring()

# -----------------------------
# SESSION DEFAULTS (same keys as the original app)
# -----------------------------
st.session_state.setdefault("language", "English")
st.session_state.setdefault("theme", "Light")
st.session_state.setdefault("data_mode", "live")
st.session_state.setdefault("demo_scenario", "upstream_storm")

# -----------------------------
# NAVIGATION
# -----------------------------
# Citizens see only the public pages. The operator and EOC pages are not in the menu
# (and cannot be opened by URL) until the staff password is entered on the Staff login page.
public = [
    st.Page("views/Home.py", title=tt("nav_home"), icon="🌊", default=True),
    st.Page("views/Citizen.py", title=tt("nav_citizen"), icon="📍"),
]
staff_title = "Staff" if lang() == "en" else "الموظفون"
if is_staff():
    staff = [
        st.Page("views/Operator.py", title=tt("nav_operator"), icon="🛡️"),
        st.Page("views/EOC.py", title=tt("nav_eoc"), icon="🚨"),
        st.Page("views/Staff.py", title="Log out" if lang() == "en" else "تسجيل الخروج", icon="🔓"),
    ]
else:
    staff = [st.Page("views/Staff.py", title="Staff login" if lang() == "en" else "دخول الموظفين", icon="🔒")]
current = st.navigation({"": public, staff_title: staff}, position="sidebar")

# -----------------------------
# LANGUAGE & THEME: top of every page; prototype settings stay in the sidebar
# -----------------------------
# Each choice is kept in its own session key, so it survives page changes and language switches.
def keep(widget_key, store_key, options, fmt):
    value = st.session_state[widget_key]
    if value not in options:  # some Streamlit versions return the shown label instead of the value
        value = next((o for o in options if fmt(o) == value), None)
    if value is not None:      # a label from the other language: keep the previous choice
        st.session_state[store_key] = value


def choice(widget, label, options, store_key, format_func=str, **kw):
    stored = st.session_state[store_key] if st.session_state[store_key] in options else options[0]
    start = {"default": stored} if widget is st.segmented_control else {"index": options.index(stored)}
    widget(label, options, **start,
           key=f"w_{store_key}", format_func=format_func,
           on_change=keep, args=(f"w_{store_key}", store_key, options, format_func), **kw)


# Sidebar labels are shown in both languages, so they never change when the language changes.
BOTH = {
    "Light": "Light / فاتح", "Dark": "Dark / داكن",
    "live": "Live data / بيانات حية", "demo": "Demo / عرض توضيحي",
    "upstream_storm": "Storm upstream / عاصفة بأعالي الوادي", "light_rain": "Light rain / أمطار خفيفة",
    "dry": "Dry / جاف", "outage": "Data outage / انقطاع البيانات",
}

# one option always stays selected (older Streamlit versions have no `required`)
REQUIRED = {"required": True} if "required" in inspect.signature(st.segmented_control).parameters else {}
LANG_SHORT = {"English": "EN", "العربية": "العربية"}
THEME_ICON = {"Light": ":material/light_mode:", "Dark": ":material/dark_mode:"}

with st.container(key="topbar", horizontal=True, horizontal_alignment="right"):
    choice(st.segmented_control, "Language / اللغة", ["English", "العربية"], "language",
           format_func=LANG_SHORT.get, label_visibility="collapsed", **REQUIRED)
    choice(st.segmented_control, "Appearance / المظهر", ["Light", "Dark"], "theme",
           format_func=THEME_ICON.get, label_visibility="collapsed", **REQUIRED)

with st.sidebar:
    st.markdown(sidebar_brand(tt("brand_sub")), unsafe_allow_html=True)
    with st.expander("Prototype settings / إعدادات النموذج", expanded=st.session_state.data_mode == "demo"):
        choice(st.radio, "Data source / مصدر البيانات", ["live", "demo"], "data_mode", format_func=BOTH.get)
        if st.session_state.data_mode == "demo":
            choice(st.selectbox, "Scenario / السيناريو", ["upstream_storm", "light_rain", "dry", "outage"],
                   "demo_scenario", format_func=BOTH.get)

apply_theme()
from assistant import assistant_button
assistant_button("en" if lang() == "en" else "ar")
current.run()
