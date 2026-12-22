"""Citizen page: choose an area (or any coordinates), get flood risk indicators and safety guidance."""
import math

import pandas as pd
import streamlit as st

import agent_bridge
import explain
import terrain
from hydra_core.config import AREAS
from risk_engine.from_tools import upstream_points
from simulation import eoc
from ui import active_alerts_banner, demo_banner, esc, fmt_time, footer, lang, page_head, section, state_class

try:  # asks the browser for the location; if the package is missing the GPS option just hides
    from streamlit_js_eval import streamlit_js_eval
except ImportError:
    streamlit_js_eval = None

L = lang()
OTHER = "__other__"
GPS = "__gps__"

# the browser asks the user for permission (like an app). High accuracy = use the phone's GPS, not only Wi-Fi.
GPS_JS = ("new Promise(done => { if (!navigator.geolocation) { done({error: 2}); return; } "
          "navigator.geolocation.getCurrentPosition("
          "p => done({lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy}), "
          "e => done({error: e.code}), {enableHighAccuracy: true, timeout: 20000, maximumAge: 0}); })")

TXT = {
    "title": {"en": "Check Flood Risk in Your Area", "ar": "تحقق من خطر السيول في منطقتك"},
    "sub": {"en": "Choose your area. HYDRA checks rainfall upstream and at your location, and tells you what it means.",
            "ar": "اختر منطقتك، وبيفحص HYDRA الأمطار بأعالي الوادي وبموقعك، وبيوضحلك شو معناها."},
    "area": {"en": "Your area", "ar": "منطقتك"},
    "pick": {"en": "Select an area", "ar": "اختر منطقة"},
    "other": {"en": "Other location (enter coordinates)", "ar": "موقع آخر (أدخل الإحداثيات)"},
    "gps": {"en": "📍 My current location", "ar": "📍 موقعي الحالي"},
    "gps_privacy": {"en": "Your location is used only for this check and is not saved on your device. "
                          "If risk is found, the admin sees an approximate location (about 100 m).",
                    "ar": "بنستعمل موقعك بس لهالفحص، وما بنحفظه على جهازك. "
                          "إذا طلع في خطر، المسؤول بيشوف موقع تقريبي (حوالي 100 م)."},
    "gps_wait": {"en": "Your browser is asking for your location. Press **Allow**.",
                 "ar": "المتصفح عم يطلب موقعك. اضغط **سماح (Allow)**."},
    "gps_ok": {"en": "Location found (accuracy about {acc} m).", "ar": "تم تحديد موقعك (الدقة حوالي {acc} م)."},
    "gps_rough": {"en": "The location is not very precise. Move the point below if it is wrong, or turn on GPS and try again.",
                  "ar": "الموقع مش دقيق كثير. عدّل النقطة تحت إذا غلط، أو شغّل الـ GPS وجرّب مرة ثانية."},
    "gps_denied": {"en": "Location access was blocked. Allow it from the 🔒 icon next to the address bar, or choose your area from the list.",
                   "ar": "الوصول للموقع ممنوع. اسمح فيه من أيقونة 🔒 جنب الرابط، أو اختر منطقتك من القائمة."},
    "gps_fail": {"en": "We could not get your location. Try again, or choose your area from the list.",
                 "ar": "ما قدرنا نجيب موقعك. جرّب مرة ثانية، أو اختر منطقتك من القائمة."},
    "gps_retry": {"en": "Try again", "ar": "جرّب مرة ثانية"},
    "gps_adjust": {"en": "Adjust the point by hand", "ar": "عدّل النقطة يدوياً"},
    "gps_outside": {"en": "This location is outside Jordan. HYDRA only covers Jordan.",
                    "ar": "هالموقع برّا الأردن. HYDRA بيغطي الأردن بس."},
    "my_loc": {"en": "My location", "ar": "موقعي"},
    "near": {"en": "Near {area}", "ar": "قرب {area}"},
    "lat": {"en": "Latitude", "ar": "خط العرض"},
    "lon": {"en": "Longitude", "ar": "خط الطول"},
    "name": {"en": "Place name (optional)", "ar": "اسم المكان (اختياري)"},
    "check": {"en": "Check My Area", "ar": "تحقق من منطقتي"},
    "need_area": {"en": "Please select an area first.", "ar": "يرجى اختيار منطقة أولاً."},
    "loading": {"en": "Checking rainfall and terrain data…", "ar": "جارٍ فحص بيانات الأمطار والتضاريس…"},
    "why": {"en": "Why this result?", "ar": "ليش هالنتيجة؟"},
    "share": {"en": "Share on WhatsApp", "ar": "شارك على واتساب"},
    "tech": {"en": "Technical details", "ar": "التفاصيل التقنية"},
    "guidance": {"en": "Safety guidance", "ar": "إرشادات السلامة"},
    "time": {"en": "Last analysis", "ar": "آخر تحليل"},
    "quality": {"en": "Data", "ar": "البيانات"},
    "sources": {"en": "Sources", "ar": "المصادر"},
    "stale": {"en": "Live data was not available, so this result uses the last saved data. It may be out of date.",
              "ar": "البيانات الحية مش متوفرة، فهاي النتيجة من آخر بيانات محفوظة، وممكن تكون قديمة."},
    "forwarded": {"en": "This result was sent to the admin for human review. You will not get an automatic alert from this page.",
                  "ar": "انبعثت هاي النتيجة للمسؤول للمراجعة البشرية. ما رح يوصلك تنبيه تلقائي من هالصفحة."},
    "not_guarantee": {"en": "This is not a guarantee of safety. Conditions can change quickly.",
                      "ar": "هاي مش ضمانة للسلامة، الأحوال ممكن تتغير بسرعة."},
    "map": {"en": "Where HYDRA looked", "ar": "وين فحص HYDRA"},
    "error": {"en": "The check could not be completed.", "ar": "ما قدرنا نكمّل الفحص."},
}

RISK = {
    "ELEVATED": {"en": "Elevated Risk Indicators", "ar": "مؤشرات خطر مرتفعة"},
    "NOT_ELEVATED": {"en": "No Elevated Indicators", "ar": "لا توجد مؤشرات خطر مرتفعة"},
    "UNABLE": {"en": "Unable to Assess", "ar": "تعذّر التقييم"},
}

SUMMARY = {
    "ELEVATED": {"en": "Available data indicates potentially elevated flash flood risk for {place}.",
                 "ar": "البيانات المتوفرة بتشير لاحتمال ارتفاع خطر السيول في {place}."},
    "NOT_ELEVATED": {"en": "Available data does not indicate elevated flash flood risk for {place} right now.",
                     "ar": "البيانات المتوفرة ما بتشير لخطر سيول مرتفع في {place} حالياً."},
    "UNABLE": {"en": "We could not assess {place} because the data was missing, outdated or unreliable.",
               "ar": "ما قدرنا نقيّم {place} لأن البيانات ناقصة أو قديمة أو غير موثوقة."},
}

QUALITY = {
    "ok": {"en": "Checks passed", "ar": "اجتازت الفحص"},
    "stale": {"en": "Saved (older) data", "ar": "بيانات محفوظة (قديمة)"},
    "unavailable": {"en": "Unavailable", "ar": "غير متوفرة"},
}

SAFETY = {
    "ELEVATED": {
        "en": ["Stay away from wadis, valley floors and watercourses, even if it is not raining where you are.",
               "Do not drive or walk through flowing water. About 30 cm of moving water can float a car.",
               "Postpone trips to wadis and the Dead Sea area until conditions are clear.",
               "Follow instructions from the Civil Defence and official authorities. In an emergency call 911."],
        "ar": ["ابتعد عن الأودية وبطونها ومجاري المياه، حتى لو ما في مطر بمكانك.",
               "لا تعبر المياه الجارية بالسيارة أو مشياً؛ نحو 30 سم من المياه الجارية بتكفي لرفع سيارة.",
               "أجّل الرحلات للأودية ومنطقة البحر الميت لحد ما تتحسن الأحوال.",
               "اتبع تعليمات الدفاع المدني والجهات الرسمية. بالطوارئ اتصل على 911."],
    },
    "NOT_ELEVATED": {
        "en": ["Conditions can change quickly in winter. Check again before going to wadis.",
               "If you see water rising or hear a roar upstream, move to higher ground immediately.",
               "Official warnings from the Jordan Meteorological Department and Civil Defence always come first."],
        "ar": ["الأحوال ممكن تتغير بسرعة بالشتاء، فتحقق مرة ثانية قبل ما تروح على الأودية.",
               "إذا شفت المية عم ترتفع أو سمعت هدير من فوق الوادي، اطلع فوراً لمكان مرتفع.",
               "التحذيرات الرسمية من دائرة الأرصاد الجوية والدفاع المدني إلها الأولوية دايماً."],
    },
    "UNABLE": {
        "en": ["We could not assess this area right now. Do not treat this as an all-clear.",
               "Check official sources: the Jordan Meteorological Department and Civil Defence.",
               "Avoid wadis during or after rain, and try again later."],
        "ar": ["ما قدرنا نقيّم هالمنطقة هلأ، فلا تعتبرها إشارة أمان.",
               "راجع المصادر الرسمية: دائرة الأرصاد الجوية الأردنية والدفاع المدني.",
               "تجنّب الأودية أثناء المطر وبعده، وجرّب مرة ثانية بعدين."],
    },
}


def t(key: str) -> str:
    return TXT[key][L]


def nearest_area(lat: float, lon: float):
    """The known area within 5 km of this point, or None (same rule the engine uses for upstream points)."""
    best, best_km = None, 5.0
    for area in AREAS.values():
        km = math.dist((lat, lon * math.cos(math.radians(lat))),
                       (area.site.lat, area.site.lon * math.cos(math.radians(lat)))) * 111.2
        if km <= best_km:
            best, best_km = area, km
    return best


def in_jordan(lat: float, lon: float) -> bool:
    return 29.1 <= lat <= 33.4 and 34.9 <= lon <= 39.3


def gps_region():
    """Ask the browser for the location; let the user move the point; return the region or None."""
    st.markdown('<style>[data-testid="stElementContainer"]:has(iframe[title*="streamlit_js_eval"])'
                '{height: 0; overflow: hidden; margin: -1rem 0 0 0;}</style>', unsafe_allow_html=True)
    st.caption(f"🔒 {t('gps_privacy')}")
    st.session_state.setdefault("gps_try", 0)
    loc = streamlit_js_eval(js_expressions=GPS_JS, key=f"gps_{st.session_state.gps_try}")

    if not loc:  # still waiting for the user to answer the browser
        st.info(t("gps_wait"))
        return None
    if "error" in loc:
        st.warning(t("gps_denied") if loc["error"] == 1 else t("gps_fail"))
        if st.button(t("gps_retry"), key="gps_retry"):
            st.session_state.gps_try += 1
            st.rerun()
        return None

    fix = (round(loc["lat"], 5), round(loc["lon"], 5))
    if st.session_state.get("gps_fix") != fix or "gps_lat" not in st.session_state:  # new location: fill the boxes
        st.session_state.gps_fix = fix
        st.session_state.gps_lat, st.session_state.gps_lon = fix
    acc = int(loc.get("acc") or 0)
    st.success(t("gps_ok").format(acc=acc))
    if acc > 500:
        st.warning(t("gps_rough"))

    with st.expander(t("gps_adjust"), expanded=acc > 500):
        c1, c2 = st.columns(2)
        lat = c1.number_input(t("lat"), min_value=-90.0, max_value=90.0, step=0.001, format="%.5f", key="gps_lat")
        lon = c2.number_input(t("lon"), min_value=-180.0, max_value=180.0, step=0.001, format="%.5f", key="gps_lon")
        if st.button(t("gps_retry"), key="gps_again"):
            st.session_state.gps_try += 1
            st.rerun()
    st.map(pd.DataFrame([{"lat": lat, "lon": lon}]), latitude="lat", longitude="lon",
           color="#e5484d", size=120, zoom=13, height=260)

    if not in_jordan(lat, lon):
        st.warning(t("gps_outside"))
    near = nearest_area(lat, lon)
    name = TXT["near"]["en"].format(area=near.name_en) if near else TXT["my_loc"]["en"]
    # about 100 m: enough for rain and terrain data, without sending the exact house
    return {"name": name, "lat": round(lat, 3), "lon": round(lon, 3)}


# ---------------- input
page_head(t("title"), t("sub"))
active_alerts_banner()

options = ([GPS] if streamlit_js_eval else []) + list(AREAS) + [OTHER]
if st.session_state.get("citizen_choice") not in options:  # e.g. coming back to the page
    st.session_state.citizen_choice = None
choice = st.selectbox(t("area"), options, placeholder=t("pick"), key="citizen_choice",
                      format_func=lambda k: t("gps") if k == GPS else t("other") if k == OTHER else AREAS[k].name(L))

region = None
if choice == GPS:
    region = gps_region()
elif choice == OTHER:
    c1, c2 = st.columns(2)
    lat = c1.number_input(t("lat"), min_value=-90.0, max_value=90.0, value=31.95, step=0.01, format="%.4f")
    lon = c2.number_input(t("lon"), min_value=-180.0, max_value=180.0, value=35.93, step=0.01, format="%.4f")
    name = st.text_input(t("name")).strip() or f"{lat:.4f}, {lon:.4f}"
    region = {"name": name, "lat": round(lat, 4), "lon": round(lon, 4)}
elif choice:
    a = AREAS[choice]
    region = {"name": a.name_en, "lat": a.site.lat, "lon": a.site.lon}

if st.button(f"📍 {t('check')}", type="primary", key="citizen_check"):
    if region is None:
        st.warning(t("need_area"))
    else:
        with st.spinner(t("loading")):
            try:
                st.session_state.citizen_out = agent_bridge.start(
                    region, st.session_state.get("demo_scenario", "upstream_storm"),
                    demo=st.session_state.get("data_mode") == "demo")
            except Exception as exc:  # never crash in front of a citizen
                st.session_state.citizen_out = {
                    "assessment": {"region": region, "risk_level": "Unable to Assess",
                                   "reasons": [f"{t('error')} ({exc.__class__.__name__})"],
                                   "sources": [], "time": eoc.now(), "data_quality": "unavailable"},
                    "status": "done", "demo": False}

# ---------------- result
out = st.session_state.get("citizen_out")
if out:
    a = out["assessment"]
    level = eoc.normalize_risk_level(a.get("risk_level"))
    place = a.get("region", {}).get("name", "")
    place = next((ar.name(L) for ar in AREAS.values() if ar.name_en == place), place)
    if place == TXT["my_loc"]["en"]:
        place = t("my_loc")
    elif place.startswith("Near "):
        en = place[5:]
        place = t("near").format(area=next((ar.name(L) for ar in AREAS.values() if ar.name_en == en), en))
    quality = str(a.get("data_quality", "")).lower()

    if out.get("demo"):
        demo_banner()
    st.markdown(
        f'<div class="result {state_class(level)}"><h2>{esc(RISK[level][L])}</h2>'
        f'<p>{esc(SUMMARY[level][L].format(place=place))}</p>'
        + (f'<p class="meta">{esc(t("not_guarantee"))}</p>' if level != "ELEVATED" else "")
        + "</div>", unsafe_allow_html=True)

    if quality == "stale":
        st.warning(t("stale"))

    # ---------------- why: plain words with icons, and the rain at each checked point
    st.markdown(explain.CSS, unsafe_allow_html=True)
    section(t("why"))
    if explain.has_details(a) or level == "UNABLE":
        st.markdown(explain.reasons_html(explain.plain_reasons(a, level, L)), unsafe_allow_html=True)
        st.markdown(explain.rain_cards_html(a, L), unsafe_allow_html=True)
    else:  # e.g. demo results, which have no numbers
        for r in a.get("reasons", []):
            st.markdown(f"- {r}")

    section(t("guidance"))
    for line in SAFETY[level][L]:
        st.markdown(f"- {line}")

    # ---------------- share with family on WhatsApp
    with st.container(key="wa_share"):
        st.link_button(f"📤 {t('share')}", explain.whatsapp_url(
            level, place, RISK[level][L], SUMMARY[level][L].format(place=place), SAFETY[level][L][0], L,
            demo=bool(out.get("demo"))), width="stretch")

    # ---------------- the exact engine output, for anyone who wants it (judges, staff)
    with st.expander(t("tech")):
        st.markdown(f"**{t('time')}:** {fmt_time(a.get('time'))}  \n"
                    f"**{t('quality')}:** {QUALITY.get(quality, {'en': quality, 'ar': quality})[L]}")
        for r in a.get("reasons", []):
            st.markdown(f"- {r}")
        if a.get("sources"):
            st.caption(f"{t('sources')}: " + ", ".join(a["sources"]))

    if out.get("status") == "waiting_approval":
        st.info(t("forwarded"))

    # ---------------- terrain map: the site (red), the upstream points (blue) and the way water runs
    r = a.get("region") or {}
    try:
        lat, lon = float(r["lat"]), float(r["lon"])
        valid = -90 <= lat <= 90 and -180 <= lon <= 180
    except (KeyError, TypeError, ValueError):
        valid = False  # no usable coordinates: skip the map, never crash in front of a citizen
    if valid:
        section(t("map"))
        try:
            terrain.show(lat, lon, upstream_points(lat, lon), L)
        except Exception:  # if the terrain view fails, fall back to the simple map
            st.map(pd.DataFrame([{"lat": lat, "lon": lon}]), latitude="lat", longitude="lon",
                   color="#e5484d", size=300, zoom=11)

footer()
