"""HYDRA visual identity (kept from the original theme.py, extended for all pages).

Same palette, fonts and session keys as the original:
  st.session_state.language in {"English", "العربية"}
  st.session_state.theme    in {"Light", "Dark"}
"""
import streamlit as st

ACCENT = "#36B9D8"

# faint topographic contour lines for the hero background
CONTOURS = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='600' height='300' viewBox='0 0 600 300'>"
            "<g fill='none' stroke='white' stroke-opacity='0.07' stroke-width='1.2'>"
            "<path d='M-20 60 C80 20 160 90 260 50 S440 10 620 70'/><path d='M-20 95 C90 55 170 125 270 85 S450 45 620 105'/>"
            "<path d='M-20 130 C100 90 180 160 280 120 S460 80 620 140'/><path d='M-20 165 C110 125 190 195 290 155 S470 115 620 175'/>"
            "<path d='M-20 200 C120 160 200 230 300 190 S480 150 620 210'/><path d='M-20 235 C130 195 210 265 310 225 S490 185 620 245'/>"
            "<path d='M-20 270 C140 230 220 300 320 260 S500 220 620 280'/></g></svg>\")")
PIN = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'>"
       "<path d='M24 4c-7.9 0-14.5 6.3-14.5 14.2C9.5 29 24 44 24 44s14.5-15 14.5-25.8C38.5 10.3 31.9 4 24 4z' fill='%230B1F33'/>"
       "<circle cx='24' cy='18.5' r='5.5' fill='%2336B9D8'/></svg>\")")


def palette():
    dark = st.session_state.get("theme", "Light") == "Dark"
    return {
        "dark": dark,
        "bg": "#0B1728" if dark else "#F3F7FC",
        "card": "#14263D" if dark else "#FFFFFF",
        "text": "#F1F5F9" if dark else "#142B45",
        "muted": "#AAB8C9" if dark else "#64748B",
        "border": "#24405F" if dark else "#DCE6F0",
        "accent": ACCENT,
        # result states: amber for elevated, slate-blue for not elevated, grey for unable
        "elev_bg": "#3A2A0E" if dark else "#FFF7E6",
        "elev_fg": "#FBBF24" if dark else "#B45309",
        "ok_bg": "#10314A" if dark else "#EAF6FB",
        "ok_fg": "#7DD3FC" if dark else "#0E6A8A",
        "na_bg": "#1F2A37" if dark else "#F1F5F9",
        "na_fg": "#CBD5E1" if dark else "#475569",
        "demo_bg": "#3B3208" if dark else "#FEF9C3",
        "demo_fg": "#FDE68A" if dark else "#854D0E",
    }


def apply_theme():
    p = palette()
    arabic = st.session_state.get("language", "English") == "العربية"
    font = "Alexandria" if arabic else "Inter"
    direction = "rtl" if arabic else "ltr"
    align = "right" if arabic else "left"

    # Dark mode: Streamlit's own message boxes and plain buttons stay light, so their light text vanished.
    DARK_FIXES = f"""
    [data-testid="stAlertContainer"] {{ background-color: {p['card']} !important; border: 1px solid {p['border']};
                                        border-inline-start: 5px solid {ACCENT}; }}
    [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{ border-inline-start-color: {p['elev_fg']}; }}
    [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{ border-inline-start-color: #F87171; }}
    [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{ border-inline-start-color: #34D399; }}
    [data-testid="stAlertContainer"] *, [data-testid="stAlertContainer"] p {{ color: {p['text']} !important; }}
    .stButton button[data-testid="stBaseButton-secondary"], .stDownloadButton button,
    [data-testid="stBaseButton-secondaryFormSubmit"] {{ background-color: {p['card']} !important; color: {p['text']} !important; }}
    .stButton button[data-testid="stBaseButton-secondary"] *, .stDownloadButton button * {{ color: {p['text']} !important; }}
    .stButton button[data-testid="stBaseButton-secondary"]:disabled {{ opacity: .55; }}
    input::placeholder, textarea::placeholder {{ color: {p['muted']} !important; opacity: 1; }}
    [data-baseweb="select"] [aria-hidden="true"], [data-baseweb="select"] div[class*="placeholder"] {{ color: {p['muted']} !important; }}
    [data-testid="stCheckbox"] label p, [data-testid="stRadio"] label p {{ color: {p['text']} !important; }}
    [data-testid="stTabs"] button p {{ color: {p['text']} !important; }}
    [data-testid="stMetricValue"], [data-testid="stMetricLabel"] p {{ color: {p['text']} !important; }}
    """

    st.markdown(f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Alexandria:wght@300;400;500;600;700;800&family=Inter:wght@300;400;500;600;700;800&display=swap');

    html, body, [class*="css"], .stMarkdown, .stButton button, input, textarea, select {{
        font-family: '{font}', sans-serif;
    }}
    .stApp {{ background-color: {p['bg']}; color: {p['text']}; }}
    [data-testid="stHeader"] {{ background: transparent; }}
    [data-testid="stSidebar"] {{ background-color: {p['card']}; border-inline-end: 1px solid {p['border']}; }}
    [data-testid="stSidebar"] * {{ color: {p['text']}; }}
    .block-container {{ direction: {direction}; padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1180px; }}
    .block-container p, .block-container li, .block-container label,
    .block-container h1, .block-container h2, .block-container h3, .block-container h4 {{ color: {p['text']}; text-align: {align}; }}
    [data-testid="stWidgetLabel"] p {{ color: {p['text']}; }}
    .stCaption, [data-testid="stCaptionContainer"] p {{ color: {p['muted']} !important; }}

    /* hero (from original home page) + topographic contour lines */
    .hero {{
        background: {CONTOURS}, linear-gradient(120deg, #102A43, #145374);
        background-size: cover; padding: 40px 44px; border-radius: 22px; color: white; margin-bottom: 22px;
    }}
    .hero h1 {{ font-size: 52px; font-weight: 800; letter-spacing: 2px; color: white !important; margin: 0 0 6px 0; }}
    .hero h2 {{ font-size: 25px; font-weight: 700; color: white !important; margin: 0 0 14px 0; line-height: 1.35; }}
    .hero p  {{ color: #D6EAF2 !important; font-size: 17px; margin: 0; line-height: 1.6; }}
    .hero-grid {{ display: grid; grid-template-columns: 1.05fr 1fr; gap: 28px; align-items: stretch; }}
    .hero.with-cta .hero-text {{ padding-bottom: 188px; }}
    .hero-visual {{ display: flex; align-items: center; justify-content: center; }}
    .hero-art {{ width: 100%; height: auto; max-height: 330px; direction: ltr; }}
    .art-lbl {{ fill: #D6EAF2; font-size: 13px; font-weight: 600; font-family: inherit; }}
    .art-lbl.small {{ font-size: 11px; opacity: .85; }}
    .rain {{ stroke: #7DD3FC; stroke-width: 2; stroke-linecap: round; animation: hydra-fall 1.9s linear infinite; }}
    .flow {{ stroke-dasharray: 14 12; animation: hydra-flow 2.4s linear infinite; }}
    @keyframes hydra-fall {{ 0% {{ transform: translateY(-6px); opacity: 0; }} 30% {{ opacity: 1; }}
                             100% {{ transform: translateY(24px); opacity: 0; }} }}
    @keyframes hydra-flow {{ to {{ stroke-dashoffset: -52; }} }}

    /* new home hero: title + map of Jordan */
    .hero.hero2 {{ padding: 34px 40px 30px; margin-bottom: 14px; }}
    .hero2 .hero-grid {{ grid-template-columns: 1.1fr 1fr; align-items: center; }}
    .hero-brand {{ color: #36D6EE; font-size: 30px; font-weight: 800; letter-spacing: 3px; margin-bottom: 18px; direction: ltr;
                   text-align: start; }}
    .hero2 .hero-title {{ font-size: 50px; font-weight: 800; line-height: 1.12; letter-spacing: 0; color: #FFFFFF !important;
                          margin: 0 0 14px 0; overflow-wrap: normal; word-break: keep-all; hyphens: none; }}
    .hero2 .hero-sub {{ font-size: 21px; color: #D6EAF2 !important; margin: 0; }}
    .hero2 .hero-visual {{ flex-direction: column; gap: 6px; }}
    .jordan-map {{ width: 100%; max-width: 330px; height: auto; direction: ltr; }}
    .jordan-map .jm-dot {{ cursor: help; }}
    .map-note {{ color: #9FC9DC; font-size: 12.5px; }}

    /* the main button: wide, bright, easy to hit on a phone */
    .st-key-home_cta {{ margin-bottom: 18px; }}
    .st-key-home_cta .stButton button[data-testid="stBaseButton-primary"] {{
        min-height: 72px; background: #22D3EE !important; border: none !important; border-radius: 16px !important;
        box-shadow: 0 8px 22px rgba(8, 47, 73, .25);
        transition: transform .15s ease, box-shadow .15s ease, background .15s ease;
        animation: hydra-pulse 1.6s ease-out .6s 2;
    }}
    .st-key-home_cta .stButton button[data-testid="stBaseButton-primary"] p {{
        color: #0B1F33 !important; font-size: 22px !important; font-weight: 800 !important;
    }}
    .st-key-home_cta .stButton button[data-testid="stBaseButton-primary"]:hover {{
        background: #5CE1F3 !important; transform: translateY(-2px); box-shadow: 0 12px 26px rgba(8, 47, 73, .32); }}
    .st-key-home_cta button:focus-visible {{ outline: 3px solid {ACCENT}; outline-offset: 3px; }}
    @keyframes hydra-pulse {{
        0%   {{ box-shadow: 0 8px 22px rgba(8,47,73,.25), 0 0 0 0 rgba(34,211,238,.7); }}
        100% {{ box-shadow: 0 8px 22px rgba(8,47,73,.25), 0 0 0 18px rgba(34,211,238,0); }}
    }}

    /* "why check your wadi" card */
    .why-card {{ display: flex; align-items: center; gap: 22px; background: {p['card']}; border: 1px solid {p['border']};
                 border-radius: 20px; padding: 18px; margin: 0 0 26px 0; box-shadow: 0 4px 14px rgba(15, 42, 68, .06); }}
    .why-art {{ width: 210px; min-width: 150px; height: auto; border-radius: 16px; direction: ltr; }}
    .why-text {{ border-inline-start: 4px solid #22D3EE; padding-inline-start: 18px; }}
    .why-text h3 {{ font-size: 26px; font-weight: 800; margin: 0 0 8px 0; }}
    .why-text p {{ font-size: 18px; line-height: 1.55; margin: 0; color: {p['muted']} !important; }}

    /* the idea behind HYDRA */
    .tagline {{ border-inline-start: 5px solid {ACCENT}; padding-inline-start: 18px; margin: 6px 0 18px 0; }}
    .tagline h3 {{ font-size: 25px; font-weight: 800; margin: 0 0 6px 0; }}
    .tagline p {{ color: {p['muted']} !important; font-size: 15.5px; line-height: 1.7; margin: 0; max-width: 820px; }}
    p.src {{ color: {p["muted"]} !important; font-size: 12.5px !important; margin-top: 8px; }}

    /* square tiles */
    .sq-grid {{ display: grid; gap: 14px; }}
    .sq-grid.four {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
    .sq-grid.three {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
    .sq {{ aspect-ratio: 1 / 1; min-width: 0; overflow-wrap: anywhere; background: {p['card']}; border: 1px solid {ACCENT}40; border-radius: 18px;
           padding: 18px; position: relative; display: flex; flex-direction: column; align-items: center;
           justify-content: center; text-align: center; gap: 8px; }}
    .sq h4 {{ color: {p['text']} !important; font-size: 17px; font-weight: 700; margin: 4px 0 0 0; text-align: center !important; }}
    .sq p {{ color: {p['muted']} !important; font-size: 14px; line-height: 1.55; margin: 0; text-align: center !important; }}
    .sq [data-testid="stHeaderActionElements"] {{ display: none; }}
    .sq-grid.facts {{ max-width: 760px; }}
    .sq .ico {{ color: {ACCENT}; flex: none; }}
    .sq.step .n {{ position: absolute; top: 12px; inset-inline-start: 14px; width: 26px; height: 26px; border-radius: 50%;
                   background: #145374; color: #fff; font-size: 13px; font-weight: 700; display: flex;
                   align-items: center; justify-content: center; }}
    .sq.fact .num {{ font-size: 48px; font-weight: 800; color: {ACCENT}; line-height: 1; direction: ltr; }}
    .sq.mod {{ transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease; }}
    .sq.mod h4 {{ color: {ACCENT} !important; font-size: 19px; }}
    .sq.mod .go {{ color: {ACCENT}; font-size: 13.5px; font-weight: 600; }}

    /* module tiles: keep 3 in a row on phones; the page link covers the whole tile */
    .st-key-modules [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 12px; }}
    .st-key-modules [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; width: auto !important;
                                                position: relative; }}
    .st-key-modules [data-testid="stColumn"] [data-testid="stElementContainer"]:has([data-testid="stPageLink"]) {{
        position: absolute; inset: 0; z-index: 3; margin: 0; }}
    .st-key-modules [data-testid="stPageLink"], .st-key-modules [data-testid="stPageLink"] * {{
        width: 100% !important; height: 100% !important; max-width: none !important; }}
    .st-key-modules [data-testid="stPageLink"] {{ opacity: 0; }}
    .st-key-modules [data-testid="stPageLink-NavLink"] {{ display: block; cursor: pointer; }}
    .st-key-modules [data-testid="stColumn"]:hover .sq.mod {{ transform: translateY(-3px); border-color: {ACCENT};
                                                             box-shadow: 0 10px 24px rgba(20, 83, 116, .15); }}

    /* language & appearance switch at the top of every page (kept below Streamlit's own header) */
    .st-key-topbar {{ margin-top: 1.6rem; gap: 10px; }}
    .st-key-topbar button {{ min-height: 36px; padding: 0 14px; font-weight: 600;
                             background: {p['card']} !important; border-color: {p['border']} !important; }}
    .st-key-topbar button, .st-key-topbar button * {{ color: {p['muted']} !important; }}
    .st-key-topbar button[aria-checked="true"], .st-key-topbar button[kind$="Active"] {{ background: {ACCENT}26 !important; border-color: {ACCENT} !important;
                                             color: {p['text']} !important; }}
    .st-key-topbar button[aria-checked="true"] *, .st-key-topbar button[kind$="Active"] * {{ color: {p['text']} !important; }}

    /* sidebar brand */
    .brand {{ display: flex; gap: 10px; align-items: center; margin: 2px 0 6px 0; }}
    .brand-name {{ font-size: 21px; font-weight: 800; letter-spacing: 1.5px; color: {p['text']}; }}
    .brand-sub {{ font-size: 12px; color: {p['muted']} !important; line-height: 1.4; }}

    @media (prefers-reduced-motion: reduce) {{
        .rain, .flow, .st-key-home_cta button {{ animation: none !important; transition: none !important; }}
    }}

    .page-head h1 {{ font-size: 34px; font-weight: 800; margin-bottom: 4px; }}
    .page-head p {{ color: {p['muted']} !important; font-size: 15.5px; max-width: 860px; }}

    .section-title {{ color: {p['text']}; font-size: 24px; font-weight: 700; margin: 28px 0 14px 0; }}

    .info-card, .hydra-card {{
        background: {p['card']}; border: 1px solid {ACCENT}40; border-radius: 16px;
        padding: 22px 24px; color: {p['text']}; height: 100%;
    }}
    .info-card {{ min-height: 150px; }}
    .info-card h3 {{ color: {ACCENT} !important; font-size: 19px; margin: 0 0 8px 0; }}
    .info-card p {{ color: {p['muted']} !important; line-height: 1.7; margin: 0; }}
    .hydra-title {{ color: {ACCENT}; font-weight: 800; }}

    .step-card {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 14px; padding: 18px; min-height: 150px; }}
    .step-card h4 {{ color: {ACCENT} !important; font-size: 16px; margin: 0 0 6px 0; }}
    .step-card p {{ color: {p['muted']} !important; font-size: 14px; line-height: 1.6; margin: 0; }}

    .result {{ border-radius: 18px; padding: 24px 26px; margin: 10px 0 16px 0; border-inline-start: 8px solid; }}
    .result h2 {{ margin: 0 0 6px 0; font-size: 26px; }}
    .result p {{ margin: 0; font-size: 16px; }}
    .result.elevated {{ background: {p['elev_bg']}; border-color: {p['elev_fg']}; }}
    .result.elevated h2 {{ color: {p['elev_fg']} !important; }}
    .result.ok {{ background: {p['ok_bg']}; border-color: {p['ok_fg']}; }}
    .result.ok h2 {{ color: {p['ok_fg']} !important; }}
    .result.na {{ background: {p['na_bg']}; border-color: {p['na_fg']}; }}
    .result.na h2 {{ color: {p['na_fg']} !important; }}

    .meta {{ color: {p['muted']}; font-size: 14px; margin: 4px 0 0 0; }}
    .demo-banner {{ background: {p['demo_bg']}; color: {p['demo_fg']} !important; border-radius: 10px;
                    padding: 10px 14px; font-weight: 600; margin: 6px 0 12px 0; }}
    .notice {{ border: 1px dashed {p['border']}; border-radius: 12px; padding: 12px 16px; color: {p['muted']};
               font-size: 13.5px; line-height: 1.6; margin-top: 18px; }}
    .badge {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
              margin-inline-end: 6px; border: 1px solid {p['border']}; color: {p['text']}; background: {p['bg']}; }}
    .badge.elevated {{ background: {p['elev_bg']}; color: {p['elev_fg']}; border-color: {p['elev_fg']}55; }}
    .badge.ok {{ background: {p['ok_bg']}; color: {p['ok_fg']}; border-color: {p['ok_fg']}55; }}
    .badge.na {{ background: {p['na_bg']}; color: {p['na_fg']}; }}
    .badge.demo {{ background: {p['demo_bg']}; color: {p['demo_fg']}; }}
    .footer {{ text-align: center !important; color: {p['muted']} !important; font-size: 13px; margin-top: 8px; }}

    .stButton button, .stDownloadButton button, [data-testid="stPageLink"] a {{ border-radius: 10px; }}
    .stButton button {{ border: 1px solid {ACCENT}; }}
    .stButton button[data-testid="stBaseButton-primary"] {{ background: #145374; border-color: #145374; color: #fff; font-weight: 600; }}
    .stButton button[data-testid="stBaseButton-primary"] p, .stButton button[data-testid="stBaseButton-primary"] * {{ color: #fff !important; }}
    .stButton button[data-testid="stBaseButton-primary"]:hover {{ background: #102A43; border-color: {ACCENT}; color: #fff; }}
    div[data-testid="stMetric"] {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 12px; padding: 10px 14px; }}

    /* dark mode: sidebar inputs */
    [data-testid="stSelectbox"] [role="group"], [data-testid="stSelectbox"] input,
    [data-testid="stMultiSelect"] [role="group"], [data-testid="stTextInput"] input,
    [data-testid="stSelectbox"] [data-baseweb="select"] div, [data-testid="stMultiSelect"] [data-baseweb="select"] div,
    [data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {{
        background-color: {p['card'] if p['dark'] else '#FFFFFF'} !important; border-color: {p['border']} !important;
        color: {p['text']} !important; }}
    [data-testid="stSelectbox"] [role="group"] *, [data-testid="stSelectbox"] input {{ color: {p['text']} !important; }}
    [role="listbox"], [role="listbox"] [role="option"] {{ background-color: {p['card']} !important; color: {p['text']} !important; }}
    [role="listbox"] [role="option"]:hover, [role="listbox"] [role="option"][data-focused] {{ background-color: {p['border']} !important; }}
    [data-baseweb="popover"] li, [data-baseweb="popover"] ul {{ background-color: {p['card']} !important; color: {p['text']} !important; }}
    [data-testid="stExpander"] details, [data-testid="stExpander"] summary {{ background-color: {p['card']} !important; color: {p['text']} !important; }}
    {DARK_FIXES if p['dark'] else ""}
    @media (max-width: 640px) {{
        .hero {{ padding: 26px 22px; }}
        .hero h1 {{ font-size: 38px; }}
        .hero h2 {{ font-size: 20px; }}
        .hero-grid {{ grid-template-columns: 1fr; gap: 0; }}
        .hero.hero2 {{ padding: 24px 20px; }}
        .hero2 .hero-grid {{ grid-template-columns: 1.15fr 1fr; gap: 10px; }}
        .hero-brand {{ font-size: 22px; margin-bottom: 10px; }}
        .hero2 .hero-title {{ font-size: 25px; }}
        .hero2 .hero-sub {{ font-size: 16px; }}
        .map-note {{ display: none; }}
        .st-key-home_cta .stButton button[data-testid="stBaseButton-primary"] p {{ font-size: 18px !important; }}
        .why-card {{ gap: 14px; padding: 12px; }}
        .why-art {{ width: 120px; min-width: 110px; }}
        .why-text h3 {{ font-size: 20px; }}
        .why-text p {{ font-size: 15px; }}
        .page-head h1 {{ font-size: 26px; }}
        .tagline h3 {{ font-size: 20px; }}
        .sq-grid {{ gap: 8px; }}
        .sq-grid.four {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        .sq {{ padding: 10px; border-radius: 14px; gap: 5px; }}
        .sq h4 {{ font-size: 14px; }}
        .sq p {{ font-size: 11.5px; line-height: 1.4; }}
        .sq .ico {{ width: 30px; height: 30px; }}
        .sq.step .n {{ width: 22px; height: 22px; font-size: 11px; top: 8px; inset-inline-start: 8px; }}
        .sq.fact .num {{ font-size: 28px; }}
        .sq.mod p {{ display: none; }}
        .sq.mod h4 {{ font-size: 12.5px; }}
        .st-key-modules [data-testid="stHorizontalBlock"] {{ gap: 8px; }}
    }}
    </style>
    """, unsafe_allow_html=True)
