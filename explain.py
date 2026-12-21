"""Turn the risk engine's result into plain words for citizens, plus a WhatsApp share link.

Uses the numbers in assessment["details"] (written by risk_engine/assessment.py) and the same
thresholds as the engine, so the words always match the decision. Nothing here changes the decision.
"""
from html import escape
from urllib.parse import quote

from hydra_core.config import THRESHOLDS as T

SITE_URL = "https://hydra-jordan.streamlit.app"

W = {
    "here": {"en": "at your location", "ar": "عندك"},
    "up": {"en": "upstream ({label})", "ar": "أعلى الوادي ({label})"},
    "heavy": {"en": "Heavy rain expected {where}: {mm} mm in the next 6 hours (limit {lim} mm).",
              "ar": "متوقع مطر غزير {where}: {mm} ملم خلال 6 ساعات (الحد {lim} ملم)."},
    "severe": {"en": "Very heavy rain expected {where}: {mm} mm in the next 6 hours (limit {lim} mm).",
               "ar": "متوقع مطر شديد جداً {where}: {mm} ملم خلال 6 ساعات (الحد {lim} ملم)."},
    "burst": {"en": "A strong burst of rain {where}: {mm} mm in one hour (limit {lim} mm).",
              "ar": "دفعة مطر قوية {where}: {mm} ملم بساعة وحدة (الحد {lim} ملم)."},
    "contrast": {"en": "Much more rain upstream ({up} mm) than at your location ({site} mm). "
                       "Water can reach you even if the sky above you is clear.",
                 "ar": "المطر أعلى الوادي ({up} ملم) أكثر بكثير من عندك ({site} ملم). "
                       "المية ممكن توصلك حتى لو السما صافية فوقك."},
    "calm": {"en": "The most rain expected in the next 6 hours is {mm} mm, below the limit ({lim} mm).",
             "ar": "أعلى مطر متوقع خلال 6 ساعات {mm} ملم، وهاد أقل من الحد ({lim} ملم)."},
    "ups": {"en": "We also checked {n} point(s) upstream, because rain there runs down to you.",
            "ar": "فحصنا كمان {n} نقطة أعلى الوادي، لأنه المطر هناك بينزل لعندك."},
    "no_ups": {"en": "No upstream points are known here, so only your location was checked.",
               "ar": "ما في نقاط أعلى الوادي معروفة هون، ففحصنا مكانك بس."},
    "unable": {"en": "We could not get reliable rain data for this place right now, so we cannot judge it.",
               "ar": "ما قدرنا نجيب بيانات مطر موثوقة لهالمكان هلأ، فما بنقدر نحكم عليه."},
    "outside": {"en": "This location is outside Jordan, which HYDRA covers.",
                "ar": "هالموقع برّا الأردن، وHYDRA بيغطي الأردن بس."},
    "card_site": {"en": "Your location", "ar": "عندك"},
    "card_up": {"en": "Upstream", "ar": "أعلى الوادي"},
    "mm6": {"en": "mm in the next 6 h", "ar": "ملم خلال 6 ساعات"},
    "limit": {"en": "limit", "ar": "الحد"},
    "mm": {"en": "mm", "ar": "ملم"},
    "demo": {"en": "TEST (simulated data)", "ar": "تجربة (بيانات محاكاة)"},
    "check": {"en": "Check your area", "ar": "افحص منطقتك"},
    "proto": {"en": "Student prototype, not an official warning.", "ar": "نموذج طلابي، مش تحذير رسمي."},
}
LEVEL_EMOJI = {"ELEVATED": "⚠️", "NOT_ELEVATED": "✅", "UNABLE": "❓"}


def _w(key: str, lang: str, **kw) -> str:
    return W[key][lang].format(**kw)


def _num(x) -> str:
    return f"{float(x):g}"


def _points(a: dict) -> tuple[dict | None, list[dict]]:
    pts = (a.get("details") or {}).get("points") or []
    site = next((p for p in pts if p.get("role") == "site"), None)
    return site, [p for p in pts if p.get("role") == "upstream"]


def has_details(a: dict) -> bool:
    site, ups = _points(a)
    return site is not None or bool(ups)


def plain_reasons(a: dict, level: str, lang: str) -> list[tuple[str, str]]:
    """[(icon, sentence)] in simple words, built from the same numbers and limits as the engine."""
    if any("outside Jordan" in r for r in a.get("reasons", [])):
        return [("🗺️", _w("outside", lang))]
    if level == "UNABLE" or not has_details(a):
        return [("❓", _w("unable", lang))]

    site, ups = _points(a)
    out = []
    for p in ([site] if site else []) + ups:
        where = _w("here", lang) if p is site else _w("up", lang, label=p.get("label", ""))
        total, peak = float(p.get("total_mm", 0)), float(p.get("peak_mm_h", 0))
        if total >= T.high:
            key = "severe" if total >= T.severe else "heavy"
            out.append(("🌧️", _w(key, lang, where=where, mm=_num(total), lim=_num(T.high))))
        if peak >= T.intensity_high:
            out.append(("⚡", _w("burst", lang, where=where, mm=_num(peak), lim=_num(T.intensity_high))))
    if site and ups:
        up_max = max(float(p.get("total_mm", 0)) for p in ups)
        site_total = float(site.get("total_mm", 0))
        if up_max >= T.moderate and up_max >= T.upstream_contrast_ratio * max(site_total, 0.1):
            out.append(("🌊", _w("contrast", lang, up=_num(up_max), site=_num(site_total))))
    if not out:
        top = max(float(p.get("total_mm", 0)) for p in ([site] if site else []) + ups)
        out.append(("☀️", _w("calm", lang, mm=_num(top), lim=_num(T.high))))
    out.append(("⛰️", _w("ups", lang, n=len(ups))) if ups else ("📍", _w("no_ups", lang)))
    return out


def reasons_html(items: list[tuple[str, str]]) -> str:
    return '<div class="why-list">' + "".join(
        f'<div class="why-item"><span class="why-ico">{i}</span><span>{escape(s)}</span></div>' for i, s in items) + "</div>"


def rain_cards_html(a: dict, lang: str) -> str:
    """One card per checked point: rain in the next 6 hours, with a bar up to the limit."""
    site, ups = _points(a)
    cards = []
    for p in ([site] if site else []) + ups:
        total = float(p.get("total_mm", 0))
        color = "#EF4444" if total >= T.high else "#F59E0B" if total >= T.moderate else "#34D399"
        width = max(3, min(100, total / T.high * 100))
        title = (f'📍 {escape(_w("card_site", lang))}' if p is site else
                 f'⛰️ {escape(_w("card_up", lang))} · {escape(str(p.get("label", "")))}')
        cards.append(
            f'<div class="rain-card"><div class="rc-t">{title}</div>'
            f'<div class="rc-n"><b>{_num(total)}</b> {escape(_w("mm6", lang))}</div>'
            f'<div class="rc-bar"><span style="width:{width:.0f}%;background:{color}"></span></div>'
            f'<div class="rc-l">{escape(_w("limit", lang))}: {_num(T.high)} {escape(_w("mm", lang))}</div></div>')
    return f'<div class="rain-cards">{"".join(cards)}</div>' if cards else ""


def whatsapp_url(level: str, place: str, risk_text: str, summary: str, tip: str, lang: str, demo: bool) -> str:
    lines = ([f"[{_w('demo', lang)}]"] if demo else []) + [
        f"🌊 HYDRA · {place}",
        f"{LEVEL_EMOJI.get(level, '')} {risk_text}",
        summary,
        f"• {tip}",
        f"{_w('check', lang)}: {SITE_URL}",
        f"({_w('proto', lang)})",
    ]
    return "https://wa.me/?text=" + quote("\n".join(lines))


CSS = """
<style>
.why-list { display: flex; flex-direction: column; gap: 10px; margin: 4px 0 14px 0; }
.why-item { display: flex; gap: 12px; align-items: flex-start; font-size: 17px; line-height: 1.55; }
.why-ico { font-size: 26px; line-height: 1.1; flex: none; }
.rain-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 6px 0 16px 0; }
.rain-card { border: 1px solid rgba(54,185,216,.35); border-radius: 16px; padding: 14px 16px; }
.rc-t { font-weight: 700; font-size: 15px; margin-bottom: 6px; }
.rc-n { font-size: 15px; opacity: .85; } .rc-n b { font-size: 30px; opacity: 1; margin-inline-end: 4px; }
.rc-bar { height: 10px; border-radius: 6px; background: rgba(148,163,184,.25); margin: 8px 0 4px 0; overflow: hidden; }
.rc-bar span { display: block; height: 100%; border-radius: 6px; }
.rc-l { font-size: 12.5px; opacity: .7; }
.st-key-wa_share a { background: #25D366 !important; border-color: #25D366 !important; min-height: 54px;
                     border-radius: 14px !important; }
.st-key-wa_share a, .st-key-wa_share a * { color: #FFFFFF !important; font-size: 18px !important; font-weight: 800 !important; }
.st-key-wa_share a:hover { filter: brightness(1.06); }
</style>
"""
