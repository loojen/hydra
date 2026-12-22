"""The agent writes the alert message, and code checks it.

The language model drafts a short public alert in Arabic and English from the engine's facts.
Code then checks the draft: every number in it must come from the engine (or be a fixed safety number
such as 911), it must be short, and it must point people to the Civil Defence. If the model is not
available or the draft fails any check, a fixed template is used instead. The message never changes the
risk decision, and nothing is sent to anyone before a person approves.
"""
import json
import re

from hydra_core.config import THRESHOLDS as T

ALLOWED_FIXED = {"911", "6", "24", "30", "1"}  # emergency number, hours in the window, 30 cm of water, 1 hour
MAX_WORDS = 60
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _num(x) -> str:
    return f"{float(x):g}"


def facts(assessment: dict) -> dict:
    """The only facts the model may use: place, result and the rain at each checked point."""
    pts = (assessment.get("details") or {}).get("points") or []
    region = assessment.get("region") or {}
    return {
        "place": region.get("name", "") if isinstance(region, dict) else str(region),
        "result": assessment.get("risk_level", ""),
        "limit_6h_mm": _num(T.high),
        "limit_1h_mm": _num(T.intensity_high),
        "points": [{"name": p.get("label", ""), "where": "site" if p.get("role") == "site" else "upstream",
                    "rain_next_6h_mm": _num(p.get("total_mm", 0)), "peak_1h_mm": _num(p.get("peak_mm_h", 0))}
                   for p in pts],
    }


def _allowed_numbers(f: dict) -> set[str]:
    nums = set(ALLOWED_FIXED) | {f["limit_6h_mm"], f["limit_1h_mm"]}
    for p in f["points"]:
        for key in ("rain_next_6h_mm", "peak_1h_mm"):
            v = float(p[key])
            nums |= {_num(v), _num(round(v)), f"{v:.1f}"}
    return nums


def check(text: str, f: dict) -> list[str]:
    """Problems with a draft (empty list = it passed)."""
    problems = []
    plain = text.translate(ARABIC_DIGITS)
    bad = [n for n in re.findall(r"\d+(?:\.\d+)?", plain) if _num(n) not in _allowed_numbers(f)]
    if bad:
        problems.append(f"numbers not from the engine: {', '.join(bad)}")
    if len(plain.split()) > MAX_WORDS:
        problems.append("too long")
    if not any(w in plain for w in ("911", "الدفاع المدني", "Civil Defence", "Civil Defense")):
        problems.append("does not point to the Civil Defence")
    return problems


def template(f: dict) -> dict:
    """Fixed wording, used when the model is not available or its draft fails the checks."""
    up = [p for p in f["points"] if p["where"] == "upstream"]
    top = max(up, key=lambda p: float(p["rain_next_6h_mm"])) if up else (f["points"][0] if f["points"] else None)
    mm = top["rain_next_6h_mm"] if top else "-"
    return {
        "ar": f"تنبيه تجريبي من HYDRA لمنطقة {f['place']}: متوقع {mm} ملم مطر خلال 6 ساعات أعلى الوادي. "
              f"ابتعد عن الأودية ومجاري المياه حتى لو ما في مطر عندك، واتبع تعليمات الدفاع المدني (911).",
        "en": f"HYDRA test alert for {f['place']}: {mm} mm of rain expected upstream in the next 6 hours. "
              f"Stay away from wadis and watercourses even if it is dry where you are, and follow the Civil Defence (911).",
    }


PROMPT = """You write a short flood alert for ordinary people in Jordan (including older people), in Arabic and in English.
Use ONLY these facts. Do not add any other number, place or claim. Do not say it is official.
Keep it simple, like a text message:
1. One sentence: heavy rain is expected upstream of the place (give only the biggest 6-hour rain number, in mm).
2. One sentence: water can reach the wadi even if the sky is clear.
3. One sentence: stay away from wadis and do not cross flowing water; follow the Civil Defence (911).
Do NOT mention limits, thresholds, peak hours or technical words. At most 40 words each. Use Western digits (0-9).
The Arabic should be clear and simple (Modern Standard Arabic is fine).
Facts (JSON): {facts}
Answer with JSON only: {{"ar": "...", "en": "..."}}"""


def write_alert(llm, assessment: dict) -> dict:
    """{"ar", "en", "by": "ai" | "template", "problems": [...]}; never raises."""
    f = facts(assessment)
    if llm is not None:
        try:
            raw = llm.invoke(PROMPT.format(facts=json.dumps(f, ensure_ascii=False))).content
            raw = raw.replace("```json", "").replace("```", "").strip()
            draft = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
            ar, en = str(draft.get("ar", "")).strip(), str(draft.get("en", "")).strip()
            problems = (check(ar, f) + check(en, f)) if ar and en else ["empty draft"]
            if not problems:
                return {"ar": ar, "en": en, "by": "ai", "problems": []}
            return {**template(f), "by": "template", "problems": problems}
        except Exception as e:
            return {**template(f), "by": "template", "problems": [f"model error: {str(e)[:120]}"]}
    return {**template(f), "by": "template", "problems": ["no language model"]}
