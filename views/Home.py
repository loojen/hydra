import streamlit as st

from brand import icon
from jordan_map import jordan_map_svg
from theme import palette
from ui import CITIZEN_PAGE, EOC_PAGE, OPERATOR_PAGE, STAFF_PAGE, active_alerts_banner, esc, footer, is_staff, lang, tt

try:
    from monitor import last_scan_time, latest_states
except Exception:  # monitoring not available: the map just shows the areas
    last_scan_time = latest_states = lambda: None

L = lang()
P = palette()
HOME = {
    "title": {"en": "Flood monitoring in Jordan", "ar": "رصد السيول في الأردن"},
    "sub": {"en": "Check flood risk where you are.", "ar": "تحقق من خطر السيول في مكانك."},
    "cta": {"en": "Check flood risk in my area", "ar": "تحقق من خطر السيول في منطقتي"},
    "why_t": {"en": "Why check your wadi?", "ar": "ليش تفحص واديك؟"},
    "why_d": {"en": "Rain upstream can reach your wadi even when the sky above you is clear.",
              "ar": "المطر أعلى الوادي ممكن يوصل لواديك حتى لو السما فوقك صافية."},
    "map_note": {"en": "Dots: the areas HYDRA watches", "ar": "النقاط: المناطق اللي بيراقبها HYDRA"},
    "map_scan": {"en": "Last automatic check {time} · 🟢 no elevated signs · 🟠 elevated · ⚪ unable",
                 "ar": "آخر فحص تلقائي {time} · 🟢 ما في مؤشرات · 🟠 خطر مرتفع · ⚪ تعذّر"},
    # the flood story
    "story_t": {"en": "How does a flood reach you?", "ar": "كيف بيوصلك السيل؟"},
    "s1_t": {"en": "Rain on the mountains", "ar": "مطر فوق الجبال"},
    "s1_d": {"en": "A storm falls far upstream, where you can't see it.", "ar": "عاصفة بتنزل بعيد أعلى الوادي، وانت ما بتشوفها."},
    "s2_t": {"en": "The wadi collects it", "ar": "الوادي بيجمع المية"},
    "s2_d": {"en": "Dry ground can't soak it up, so it rushes down the wadi.", "ar": "الأرض الناشفة ما بتشربها، فبتنزل بسرعة بالوادي."},
    "s3_t": {"en": "It reaches you", "ar": "بتوصل لعندك"},
    "s3_d": {"en": "Within minutes, even under a sunny sky.", "ar": "خلال دقائق، حتى لو الشمس طالعة فوقك."},
    # numbers
    "nums_t": {"en": "Why it matters", "ar": "ليش هاد مهم؟"},
    "n2": {"en": "flood waves: Oct 2018, Nov 2018, Oct 2026", "ar": "موجات سيول: تشرين الأول 2018، تشرين الثاني 2018، تشرين الأول 2026"},
    "n3": {"en": "alerts go out without a person's approval", "ar": "تنبيهات بتطلع بدون موافقة إنسان"},
    # how HYDRA protects you
    "how_t": {"en": "How HYDRA protects you", "ar": "كيف بيحميك HYDRA؟"},
    "h1_t": {"en": "You choose a place", "ar": "بتختار مكانك"},
    "h1_d": {"en": "Your location or an area from the list.", "ar": "موقعك أو منطقة من القائمة."},
    "h2_t": {"en": "It checks the rain", "ar": "بيفحص المطر"},
    "h2_d": {"en": "At your place and upstream, from live weather data.", "ar": "عندك وأعلى الوادي، من بيانات طقس حيّة."},
    "h3_t": {"en": "Clear rules decide", "ar": "قواعد واضحة بتقرّر"},
    "h3_d": {"en": "Fixed rainfall limits, not a guess.", "ar": "حدود مطر ثابتة، مش تخمين."},
    "h4_t": {"en": "A person approves", "ar": "إنسان بيوافق"},
    "h4_d": {"en": "No alert goes out without staff approval.", "ar": "ما في تنبيه بيطلع بدون موافقة المسؤول."},
    # safety
    "safe_t": {"en": "If you see a flood, what do you do?", "ar": "إذا شفت سيل، شو بتعمل؟"},
    "f1_t": {"en": "Go to high ground", "ar": "اطلع لمكان عالي"},
    "f1_d": {"en": "Leave the wadi floor right away. Don't wait to see the water.",
             "ar": "اطلع من بطن الوادي فوراً، ولا تستنى تشوف المية."},
    "f2_t": {"en": "Never cross the water", "ar": "لا تقطع المية أبداً"},
    "f2_d": {"en": "About 30 cm of moving water can float a car.", "ar": "حوالي 30 سم من المية الجارية بترفع سيارة."},
    "f3_t": {"en": "Call 911", "ar": "اتصل على 911"},
    "f3_d": {"en": "Follow the Civil Defence. Official warnings always come first.",
             "ar": "اتبع تعليمات الدفاع المدني. التحذيرات الرسمية أولاً دايماً."},
    "team": {"en": "For the HYDRA team", "ar": "لفريق HYDRA"},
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


def story_svg() -> str:
    """Rain on the mountain -> water runs down the wadi -> reaches people under a sunny sky.
    In Arabic the scene is mirrored so the story reads from right to left."""
    rain = "".join(f'<line class="rain" x1="{x}" y1="70" x2="{x - 6}" y2="88" style="animation-delay:{d}s"/>'
                   for x, d in [(92, 0), (112, .5), (132, 1.1), (152, .3), (172, .8), (122, 1.4), (162, 1.7)])
    scene = f"""
      <rect width="900" height="230" fill="url(#sky)"/>
      <circle cx="790" cy="52" r="26" fill="#FBBF24"/><circle cx="790" cy="52" r="38" fill="#FBBF24" opacity=".18"/>
      <g fill="#64748B"><ellipse cx="135" cy="50" rx="62" ry="24"/><ellipse cx="95" cy="58" rx="40" ry="18"/>
         <ellipse cx="180" cy="60" rx="38" ry="17"/></g>
      {rain}
      <path d="M0 230 L0 120 L70 82 L130 108 L200 70 L280 128 L360 150 L900 168 L900 230 Z" fill="#7C5A3C"/>
      <path d="M0 230 L0 160 L120 140 L260 170 L420 178 L600 186 L900 192 L900 230 Z" fill="#B08560"/>
      <path d="M190 92 C230 130 260 150 330 160 C430 175 520 168 620 186 C680 196 720 200 780 204"
            fill="none" stroke="#1E88C8" stroke-width="9" stroke-linecap="round"/>
      <path class="flow" d="M190 92 C230 130 260 150 330 160 C430 175 520 168 620 186 C680 196 720 200 780 204"
            fill="none" stroke="#9BE7FF" stroke-width="4" stroke-linecap="round"/>
      <g fill="#F8FAFC" stroke="#334155" stroke-width="2">
         <rect x="800" y="150" width="34" height="28"/><rect x="842" y="158" width="28" height="20"/></g>
      <g fill="#334155"><path d="M796 152 L817 134 L838 152 Z"/><path d="M839 160 L856 146 L873 160 Z"/></g>
      <g stroke="#0F172A" stroke-width="3" stroke-linecap="round" fill="none">
         <circle cx="770" cy="150" r="6" fill="#0F172A"/><path d="M770 156 V176 M770 176 L762 192 M770 176 L778 192 M760 164 H780"/></g>
    """
    badges = [(150, 30, 1), (450, 140, 2), (735, 120, 3)]
    if L == "ar":
        scene = f'<g transform="translate(900,0) scale(-1,1)">{scene}</g>'
        badges = [(900 - x, y, n) for x, y, n in badges]
    nums = "".join(f'<g><circle cx="{x}" cy="{y}" r="17" fill="#0B1F33" stroke="#22D3EE" stroke-width="3"/>'
                   f'<text x="{x}" y="{y + 6}" text-anchor="middle" font-size="18" font-weight="800" fill="#FFFFFF">{n}</text></g>'
                   for x, y, n in badges)
    return (f'<svg class="story-art" viewBox="0 0 900 230" role="img" aria-hidden="true">'
            f'<defs><linearGradient id="sky" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="#94A3B8"/><stop offset=".45" stop-color="#BAE6FD"/>'
            f'<stop offset="1" stop-color="#E0F2FE"/></linearGradient></defs>{scene}{nums}</svg>')


# styles used only on this page
st.markdown(f"""
<style>
.home-h {{ font-size: 28px; font-weight: 800; margin: 34px 0 14px 0; color: {P['text']}; }}
.story {{ background: {P['card']}; border: 1px solid {P['border']}; border-radius: 22px; overflow: hidden; }}
.story-art {{ width: 100%; height: auto; display: block; }}
.story-steps {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0; }}
.story-steps > div {{ padding: 16px 18px; border-inline-start: 1px solid {P['border']}; }}
.story-steps > div:first-child {{ border-inline-start: none; }}
.story-steps b {{ display: block; font-size: 18px; color: {P['text']}; margin-bottom: 4px; }}
.story-steps b span {{ color: #0EA5C6; margin-inline-end: 6px; }}
.story-steps p {{ margin: 0; font-size: 15px; line-height: 1.5; color: {P['muted']} !important; }}

.nums {{ background: linear-gradient(120deg, #0B1F33, #145374); border-radius: 22px; padding: 26px 28px; }}
.nums-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }}
.nums-grid > div {{ text-align: {"right" if L == "ar" else "left"}; }}
.nums .big {{ display: inline-block; font-size: 54px; font-weight: 800; color: #22D3EE; line-height: 1; direction: ltr;
             text-shadow: 0 0 22px rgba(34, 211, 238, .45); }}
.nums p {{ color: #D6EAF2 !important; font-size: 16px; line-height: 1.5; margin: 8px 0 0 0; }}
.nums .src {{ color: #8FB3C7 !important; font-size: 12px; margin-top: 16px; }}

.river {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; position: relative; }}
.river::before {{ content: ""; position: absolute; top: 38px; left: 12%; right: 12%; height: 4px; border-radius: 4px;
                 background: repeating-linear-gradient(90deg, #22D3EE 0 18px, transparent 18px 30px);
                 background-size: 30px 4px; animation: hydra-river 1.2s linear infinite; z-index: 0; }}
@keyframes hydra-river {{ to {{ background-position: 30px 0; }} }}
.rstep {{ text-align: center; position: relative; z-index: 1; }}
.rstep .badge2 {{ width: 76px; height: 76px; margin: 0 auto 10px; border-radius: 50%; background: {P['card']};
                 border: 3px solid #22D3EE; display: flex; align-items: center; justify-content: center; color: #0EA5C6;
                 box-shadow: 0 6px 16px rgba(14, 165, 198, .18); }}
.rstep h4 {{ font-size: 17px; font-weight: 800; margin: 0 0 4px 0; text-align: center !important; color: {P['text']} !important; }}
.rstep p {{ font-size: 14px; line-height: 1.5; margin: 0; text-align: center !important; color: {P['muted']} !important; }}

.safe {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
.safe > div {{ background: {P['card']}; border: 1px solid {P['border']}; border-top: 6px solid #F59E0B; border-radius: 18px;
              padding: 18px; }}
.safe .emo {{ font-size: 40px; line-height: 1; margin-bottom: 8px; }}
.safe h4 {{ font-size: 19px; font-weight: 800; margin: 0 0 4px 0; color: {P['text']} !important; }}
.safe p {{ font-size: 15px; line-height: 1.5; margin: 0; color: {P['muted']} !important; }}

.team-h {{ font-size: 13px; color: {P['muted']}; margin: 30px 0 6px 0; }}
.st-key-team [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 10px; }}
.st-key-team [data-testid="stColumn"] {{ min-width: 0 !important; flex: 0 1 auto !important; width: auto !important; }}

@media (prefers-reduced-motion: reduce) {{ .river::before {{ animation: none; }} }}
@media (max-width: 640px) {{
  .home-h {{ font-size: 22px; margin-top: 26px; }}
  .story-steps {{ grid-template-columns: 1fr; }}
  .story-steps > div {{ border-inline-start: none; border-top: 1px solid {P['border']}; padding: 12px 14px; }}
  .story-steps > div:first-child {{ border-top: none; }}
  .nums {{ padding: 20px; }}
  .nums-grid {{ grid-template-columns: 1fr; gap: 14px; }}
  .nums .big {{ font-size: 40px; }}
  .river {{ grid-template-columns: 1fr 1fr; row-gap: 18px; }}
  .river::before {{ display: none; }}
  .safe {{ grid-template-columns: 1fr; }}
  .safe > div {{ display: grid; grid-template-columns: 52px 1fr; column-gap: 10px; padding: 14px; }}
  .safe .emo {{ grid-row: span 2; font-size: 38px; }}
}}
</style>
""", unsafe_allow_html=True)

active_alerts_banner()

# the dots take the colour of the latest automatic check, when there is one
states = latest_states() or {}
last = last_scan_time()
map_note = h("map_scan").format(time=last[11:16]) if last and states else h("map_note")

# ---------------- hero: title on one side, the map of Jordan on the other
st.markdown(f"""
<div class="hero hero2">
  <div class="hero-grid">
    <div class="hero-text">
      <div class="hero-brand">» HYDRA</div>
      <h1 class="hero-title">{esc(h("title"))}</h1>
      <p class="hero-sub">{esc(h("sub"))}</p>
    </div>
    <div class="hero-visual">{jordan_map_svg(L, states)}<span class="map-note">{esc(map_note)}</span></div>
  </div>
</div>
""", unsafe_allow_html=True)

# one big, clear button: the main thing a citizen came to do
if st.button(f"📍 {h('cta')}", type="primary", key="home_cta", width="stretch"):
    st.session_state.citizen_choice = "__gps__"  # open the check page with "My current location" chosen
    st.switch_page(CITIZEN_PAGE)

# ---------------- why check your wadi
st.markdown(f"""
<div class="why-card">
  {WADI_ART}
  <div class="why-text"><h3>{esc(h("why_t"))}</h3><p>{esc(h("why_d"))}</p></div>
</div>
""", unsafe_allow_html=True)

# ---------------- the flood story in 3 steps
steps = "".join(f'<div><b><span>{n}</span>{esc(h(f"s{n}_t"))}</b><p>{esc(h(f"s{n}_d"))}</p></div>' for n in (1, 2, 3))
st.markdown(f"""
<div class="home-h">{esc(h("story_t"))}</div>
<div class="story">{story_svg()}<div class="story-steps">{steps}</div></div>
""", unsafe_allow_html=True)

# ---------------- why it matters: big numbers on a dark band
nums = [(tt("fact1_n"), tt("fact1")), (tt("fact2_n"), h("n2")), (tt("fact3_n"), h("n3"))]
st.markdown(f"""
<div class="home-h">{esc(h("nums_t"))}</div>
<div class="nums">
  <div class="nums-grid">{"".join(f'<div><div class="big">{esc(n)}</div><p>{esc(d)}</p></div>' for n, d in nums)}</div>
  <p class="src">{esc(tt("facts_src"))}</p>
</div>
""", unsafe_allow_html=True)

# ---------------- how HYDRA protects you: 4 steps joined by a flowing line
river = "".join(f'<div class="rstep"><div class="badge2">{icon(ic, 38)}</div>'
                f'<h4>{esc(h(f"h{n}_t"))}</h4><p>{esc(h(f"h{n}_d"))}</p></div>'
                for n, ic in [(1, "pin"), (2, "data"), (3, "gauge"), (4, "person")])
st.markdown(f'<div class="home-h">{esc(h("how_t"))}</div><div class="river">{river}</div>', unsafe_allow_html=True)

# ---------------- what to do in a flood
safe = "".join(f'<div><div class="emo">{e}</div><h4>{esc(h(f"f{n}_t"))}</h4><p>{esc(h(f"f{n}_d"))}</p></div>'
               for n, e in [(1, "⛰️"), (2, "⛔"), (3, "📞")])
st.markdown(f'<div class="home-h">{esc(h("safe_t"))}</div><div class="safe">{safe}</div>', unsafe_allow_html=True)

# ---------------- small links for the team (staff pages ask for the password first)
st.markdown(f'<div class="team-h">🔒 {esc(h("team"))}</div>', unsafe_allow_html=True)
with st.container(key="team"):
    c1, c2, _ = st.columns([1, 1, 2])
    c1.page_link(OPERATOR_PAGE if is_staff() else STAFF_PAGE, label=tt("m_operator"), icon="🛡️")
    c2.page_link(EOC_PAGE if is_staff() else STAFF_PAGE, label=tt("m_eoc"), icon="🖥️")

st.divider()
footer()
