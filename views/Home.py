import streamlit as st

from brand import hero_illustration, icon
from ui import CITIZEN_PAGE, EOC_PAGE, OPERATOR_PAGE, STAFF_PAGE, esc, footer, is_staff, section, tt

# ---------------- hero: the story (rain upstream, clear sky where people are)
st.markdown(f"""
<div class="hero with-cta">
  <div class="hero-grid">
    <div class="hero-text">
      <h1>HYDRA</h1>
      <h2>{esc(tt("brand_sub"))}</h2>
      <p>{esc(tt("home_desc"))}</p>
    </div>
    <div class="hero-visual">{hero_illustration(tt("art_rain"), tt("art_clear"), tt("art_flow"))}</div>
  </div>
</div>
""", unsafe_allow_html=True)

# square call-to-action tile, placed inside the hero by CSS (.st-key-home_cta)
if st.button(tt("check_my_area"), type="primary", key="home_cta"):
    st.switch_page(CITIZEN_PAGE)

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
