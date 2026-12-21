import streamlit as st

from brand import icon
from jordan_map import jordan_map_svg
from ui import CITIZEN_PAGE, EOC_PAGE, OPERATOR_PAGE, STAFF_PAGE, esc, footer, is_staff, lang, section, tt

L = lang()
HOME = {
    "title": {"en": "Flood monitoring in Jordan", "ar": "رصد السيول في الأردن"},
    "sub": {"en": "Check flood risk where you are.", "ar": "تحقق من خطر السيول في مكانك."},
    "cta": {"en": "Check flood risk in my area", "ar": "تحقق من خطر السيول في منطقتي"},
    "why_t": {"en": "Why check your wadi?", "ar": "ليش تفحص واديك؟"},
    "why_d": {"en": "Rain upstream can reach your wadi even when the sky above you is clear.",
              "ar": "المطر أعلى الوادي ممكن يوصل لواديك حتى لو السما فوقك صافية."},
    "map_note": {"en": "Dots: the areas HYDRA watches", "ar": "النقاط: المناطق اللي بيراقبها HYDRA"},
}


def h(key: str) -> str:
    return HOME[key][L]


# simple drawing of a wadi: dry rocky banks, a thin stream, rain far upstream (no photo, so no copyright issue)
WADI_ART = """
<svg class="why-art" viewBox="0 0 200 150" role="img" aria-hidden="true">
  <rect width="200" height="150" rx="16" fill="#BFE6F4"/>
  <circle cx="160" cy="34" r="15" fill="#FBBF24"/>
  <g fill="#E5E7EB"><ellipse cx="44" cy="30" rx="22" ry="11"/><ellipse cx="62" cy="24" rx="16" ry="10"/></g>
  <g stroke="#38BDF8" stroke-width="2" stroke-linecap="round"><line x1="40" y1="44" x2="36" y2="54"/>
     <line x1="52" y1="44" x2="48" y2="54"/><line x1="64" y1="42" x2="60" y2="52"/></g>
  <path d="M0 70 L40 58 L70 72 L100 60 L130 76 L170 62 L200 72 L200 150 L0 150 Z" fill="#C9A27A"/>
  <path d="M0 98 C40 86 60 104 100 94 C140 84 160 100 200 92 L200 150 L0 150 Z" fill="#B08560"/>
  <path d="M86 150 C92 128 104 118 112 100 C118 88 130 82 140 76" fill="none" stroke="#3B9FD8" stroke-width="7" stroke-linecap="round"/>
  <g fill="#9CA3AF"><ellipse cx="60" cy="128" rx="12" ry="7"/><ellipse cx="140" cy="122" rx="10" ry="6"/>
     <ellipse cx="170" cy="138" rx="14" ry="8"/><ellipse cx="30" cy="140" rx="10" ry="6"/></g>
  <g fill="#4D7C0F"><circle cx="22" cy="104" r="7"/><circle cx="180" cy="104" r="8"/><circle cx="74" cy="110" r="5"/></g>
</svg>
"""

# ---------------- hero: title on one side, the map of Jordan on the other
st.markdown(f"""
<div class="hero hero2">
  <div class="hero-grid">
    <div class="hero-text">
      <div class="hero-brand">» HYDRA</div>
      <h1 class="hero-title">{esc(h("title"))}</h1>
      <p class="hero-sub">{esc(h("sub"))}</p>
    </div>
    <div class="hero-visual">{jordan_map_svg(L)}<span class="map-note">{esc(h("map_note"))}</span></div>
  </div>
</div>
""", unsafe_allow_html=True)

# one big, clear button: the main thing a citizen came to do
if st.button(f"📍 {h('cta')}", type="primary", key="home_cta", width="stretch"):
    st.switch_page(CITIZEN_PAGE)

# ---------------- why check your wadi
st.markdown(f"""
<div class="why-card">
  {WADI_ART}
  <div class="why-text"><h3>{esc(h("why_t"))}</h3><p>{esc(h("why_d"))}</p></div>
</div>
""", unsafe_allow_html=True)

# ---------------- the idea behind HYDRA
facts = "".join(f'<div class="sq fact"><div class="num">{esc(tt(f"fact{i}_n"))}</div>'
                f'<p>{esc(tt(f"fact{i}"))}</p></div>' for i in (1, 2, 3))
st.markdown(f"""
<div class="tagline">
  <h3>{esc(tt("tagline"))}</h3>
  <p>{esc(tt("tagline_sub"))}</p>
</div>
<div class="sq-grid three facts">{facts}</div>
<p class="src">{esc(tt("facts_src"))}</p>
""", unsafe_allow_html=True)

# ---------------- how it works: four square steps
section(tt("how_title"))
steps = [("map", 1), ("data", 2), ("gauge", 3), ("person", 4)]
st.markdown('<div class="sq-grid four">' + "".join(
    f'<div class="sq step"><span class="n">{n}</span>{icon(ic, 40)}<h4>{esc(tt(f"how_{n}_t"))}</h4>'
    f'<p>{esc(tt(f"how_{n}_d"))}</p></div>' for ic, n in steps) + "</div>", unsafe_allow_html=True)

# ---------------- system modules: square tiles, the whole tile is clickable
section(tt("modules"))
with st.container(key="modules"):
    cols = st.columns(3)
    for col, (ic, key, page) in zip(cols, [("pin", "m_citizen", CITIZEN_PAGE), ("shield", "m_operator", OPERATOR_PAGE if is_staff() else STAFF_PAGE),
                                            ("eoc", "m_eoc", EOC_PAGE if is_staff() else STAFF_PAGE)]):
        with col:
            st.markdown(f'<div class="sq mod">{icon(ic, 52)}<h4>{esc(tt(key))}</h4>'
                        f'<p>{esc(tt(key + "_d"))}</p><span class="go">{esc(tt("open"))} →</span></div>',
                        unsafe_allow_html=True)
            st.page_link(page, label=tt(key))

st.divider()
footer()
