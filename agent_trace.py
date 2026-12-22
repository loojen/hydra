"""What did the agent actually do? A step-by-step trace for the admin panel.

Reads the paused run's real state from the agent's checkpointer (the plan it chose, and the result of
every tool call for the site and each upstream point). Read only: it never changes the run.
Runs are kept in memory, so after an app restart the trace of an old request is no longer available.
"""
from html import escape

try:
    from agent.workflow import DEFAULT_PLAN, app as _agent_app
except Exception:  # agent not available: the admin panel still works, just without the trace
    _agent_app, DEFAULT_PLAN = None, None

W = {
    "plan": {"en": "Planned {n} step(s)", "ar": "خطّط {n} خطوات"},
    "plan_ai": {"en": "plan written by the AI model", "ar": "الخطة كتبها نموذج الذكاء الاصطناعي"},
    "plan_routine": {"en": "automatic 30-minute scan: fixed plan, to save the model's credit",
                     "ar": "مسح تلقائي كل 30 دقيقة: خطة ثابتة لتوفير رصيد النموذج"},
    "plan_fb": {"en": "the AI model did not answer, so the safe default plan was used",
                "ar": "النموذج ما ردّ، فاستعمل الخطة الاحتياطية الآمنة"},
    "get_weather": {"en": "Fetched rainfall", "ar": "جاب بيانات المطر"},
    "get_elevation": {"en": "Fetched ground height", "ar": "جاب ارتفاع الأرض"},
    "site": {"en": "your site", "ar": "الموقع"},
    "assess": {"en": "Risk engine decided: {level}", "ar": "محرك الخطر قرّر: {level}"},
    "assess_d": {"en": "fixed rules in code, the AI model does not compute any number",
                 "ar": "قواعد ثابتة بالكود، والنموذج ما بيحسب ولا رقم"},
    "alert_ai": {"en": "Wrote the alert message", "ar": "كتب رسالة التنبيه"},
    "alert_ai_d": {"en": "drafted by the AI model, every number checked against the engine",
                   "ar": "كتبها نموذج الذكاء الاصطناعي، وكل رقم فيها انفحص مقابل المحرك"},
    "alert_tpl_d": {"en": "the model's draft was not used ({why}), so the fixed template was used",
                    "ar": "مسودة النموذج ما انقبلت ({why})، فانستعمل القالب الثابت"},
    "wait": {"en": "Stopped and waiting for a human decision", "ar": "وقف وبيستنى قرار إنسان"},
    "wait_d": {"en": "nothing is sent until a person approves", "ar": "ما بينبعث إشي قبل موافقة إنسان"},
    "ok": {"en": "ok", "ar": "تمام"},
    "stale": {"en": "saved data", "ar": "بيانات محفوظة"},
    "fail": {"en": "failed", "ar": "فشل"},
    "demo": {"en": "Test request with simulated data: there are no real agent steps to show.",
             "ar": "طلب تجريبي ببيانات محاكاة: ما في خطوات وكيل حقيقية نعرضها."},
    "gone": {"en": "The step-by-step trace is no longer in memory (the app restarted since this request).",
             "ar": "خطوات الوكيل لهالطلب ما عادت بالذاكرة (الموقع أعاد التشغيل بعد الطلب)."},
}


def _w(key, lang, **kw):
    return W[key][lang].format(**kw)


def _state(thread_id: str) -> dict | None:
    if _agent_app is None or thread_id.startswith("demo-"):
        return None
    try:
        snap = _agent_app.get_state({"configurable": {"thread_id": thread_id}})
        return dict(snap.values) if snap and snap.values else None
    except Exception:
        return None


def _chip(result: dict, label: str, lang: str) -> str:
    result = result or {}
    if result.get("ok") and str(result.get("data_quality", "")).lower() != "stale":
        icon, word, cls = "✅", _w("ok", lang), "ok"
    elif result.get("ok"):
        icon, word, cls = "🕘", _w("stale", lang), "warn"
    else:
        icon, word, cls = "❌", _w("fail", lang), "bad"
    src = result.get("source") or ""
    title = f' title="{escape(str(src))}"' if src else ""
    return f'<span class="tr-chip {cls}"{title}>{icon} {escape(label)} · {escape(word)}</span>'


def trace_html(thread_id: str, level_text: str, lang: str) -> str:
    """HTML timeline of the run, or a short note when the trace is not available."""
    if thread_id.startswith("demo-"):
        return f'<p class="tr-note">{escape(_w("demo", lang))}</p>'
    s = _state(thread_id)
    if not s or not s.get("plan"):
        return f'<p class="tr-note">{escape(_w("gone", lang))}</p>'

    plan = s["plan"]
    steps = [("🧠", _w("plan", lang, n=len(plan)),
              _w("plan_routine", lang) if s.get("routine") else
              _w("plan_fb", lang) if plan == DEFAULT_PLAN else _w("plan_ai", lang), "")]
    for step in plan:
        tool = step.get("tool", "")
        key = "weather" if tool == "get_weather" else "elevation"
        chips = _chip(s.get(key), _w("site", lang), lang) + "".join(
            _chip(p.get(key), p.get("label", ""), lang) for p in s.get("upstream", []))
        steps.append(("🛠️", W.get(tool, {}).get(lang, tool), step.get("reason", ""), chips))
    steps.append(("⚖️", _w("assess", lang, level=level_text), _w("assess_d", lang), ""))
    alert = s.get("alert")
    if alert:
        why = "; ".join(alert.get("problems") or []) or "-"
        steps.append(("📝", _w("alert_ai", lang),
                      _w("alert_ai_d", lang) if alert.get("by") == "ai" else _w("alert_tpl_d", lang, why=why), ""))
    steps.append(("✋", _w("wait", lang), _w("wait_d", lang), ""))

    rows = "".join(
        f'<div class="tr-step"><div class="tr-ico">{i}</div><div><b>{escape(t)}</b>'
        f'<div class="tr-d">{escape(str(d))}</div>{c}</div></div>' for i, t, d, c in steps)
    return f'<div class="trace">{rows}</div>'


CSS = """
<style>
.trace { border-inline-start: 3px solid #22D3EE; margin: 4px 0 10px 14px; padding-inline-start: 4px; }
.tr-step { display: flex; gap: 12px; align-items: flex-start; margin: 0 0 12px -22px; }
.tr-ico { width: 36px; height: 36px; flex: none; border-radius: 50%; background: #0B1F33; display: flex;
          align-items: center; justify-content: center; font-size: 17px; }
.tr-d { font-size: 13.5px; opacity: .75; margin: 2px 0 4px 0; }
.tr-chip { display: inline-block; font-size: 12.5px; padding: 2px 9px; border-radius: 999px; margin: 2px 4px 2px 0;
           border: 1px solid rgba(148,163,184,.4); }
.tr-chip.ok { background: rgba(52,211,153,.12); } .tr-chip.warn { background: rgba(245,158,11,.14); }
.tr-chip.bad { background: rgba(239,68,68,.14); }
.tr-note { font-size: 14px; opacity: .8; }
</style>
"""
