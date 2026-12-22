"""Admin panel: the agent stops here, and a named person approves or rejects."""
from datetime import datetime

import pandas as pd
import streamlit as st

import agent_bridge
import agent_trace
import monitor
import explain
import terrain
from risk_engine.from_tools import upstream_points
from simulation import eoc
from ui import EOC_PAGE, badge, esc, fmt_time, footer, lang, page_head, section, state_class

L = lang()

TXT = {
    "title": {"en": "Admin Panel", "ar": "لوحة المسؤول"},
    "sub": {"en": "The agent stops before any report is sent and waits for a human decision. Review each request, then approve or reject it.",
            "ar": "الوكيل بيوقف قبل ما يبعث أي تقرير وبيستنى قرار إنسان. راجع كل طلب، وبعدين وافق أو ارفض."},
    "agent_on": {"en": "Agent connected (agent/workflow.py)", "ar": "الوكيل متصل (agent/workflow.py)"},
    "agent_off": {"en": "DEMO mode: the agent is not connected yet, so test requests use simulated data.",
                  "ar": "وضع تجريبي: الوكيل لسا مش متصل، فطلبات التجربة بتستعمل بيانات مُحاكاة."},
    "reviewer": {"en": "Your name (required to decide)", "ar": "اسمك (مطلوب لاتخاذ القرار)"},
    "need_name": {"en": "Enter your name above to approve or reject.", "ar": "اكتب اسمك فوق حتى تقدر توافق أو ترفض."},
    "pending": {"en": "Requests waiting for a decision", "ar": "طلبات بانتظار القرار"},
    "none": {"en": "No requests are waiting. They appear here when the agent finds elevated risk.",
             "ar": "ما في طلبات بتستنى. بتظهر هون لما الوكيل يلاقي خطر مرتفع."},
    "make_test": {"en": "Create a test request (demo)", "ar": "إنشاء طلب تجريبي"},
    "requested": {"en": "Requested", "ar": "وقت الطلب"},
    "coords": {"en": "Coordinates", "ar": "الإحداثيات"},
    "reasons": {"en": "Why the agent stopped", "ar": "ليش الوكيل وقف"},
    "sources": {"en": "Data sources", "ar": "مصادر البيانات"},
    "quality": {"en": "Data quality", "ar": "جودة البيانات"},
    "action": {"en": "Proposed action", "ar": "الإجراء المقترح"},
    "confirm": {"en": "I reviewed this request and I am responsible for this decision.",
                "ar": "راجعت هذا الطلب وأنا مسؤول عن هذا القرار."},
    "approve": {"en": "Approve and send to EOC", "ar": "موافقة وإرسال لمركز العمليات"},
    "reason": {"en": "Reason (required to reject)", "ar": "السبب (مطلوب للرفض)"},
    "reject": {"en": "Reject", "ar": "رفض"},
    "sent": {"en": "Approved. Report {id} was sent to the EOC.", "ar": "تمت الموافقة. التقرير {id} انبعث لمركز العمليات."},
    "rejected": {"en": "Rejected. Nothing was sent.", "ar": "تم الرفض. ما انبعث شي."},
    "open_eoc": {"en": "Open EOC", "ar": "فتح مركز العمليات"},
    "stale": {"en": "This assessment used saved (older) data.", "ar": "هذا التقييم استعمل بيانات محفوظة (قديمة)."},
    "agent_err": {"en": "Reason: {err}", "ar": "السبب: {err}"},
    "why": {"en": "Why the agent stopped", "ar": "ليش الوكيل وقف"},
    "tab_trace": {"en": "🤖 What the agent did", "ar": "🤖 شو عمل الوكيل"},
    "tab_map": {"en": "🗺️ Map", "ar": "🗺️ الخريطة"},
    "tab_tech": {"en": "📄 Technical details", "ar": "📄 التفاصيل التقنية"},
    "k_pending": {"en": "Waiting for a decision", "ar": "بانتظار القرار"},
    "k_ok": {"en": "Approved today", "ar": "وافقت اليوم"},
    "k_no": {"en": "Rejected today", "ar": "رفضت اليوم"},
    "duty": {"en": "Duty officer", "ar": "المسؤول المناوب"},
    "auto": {"en": "Auto-refresh (new requests appear by themselves)", "ar": "تحديث تلقائي (الطلبات الجديدة بتطلع لحالها)"},
    "decide": {"en": "Your decision", "ar": "قرارك"},
    "s1": {"en": "Name written", "ar": "كتبت اسمك"},
    "s2": {"en": "Request reviewed", "ar": "راجعت الطلب"},
    "s3": {"en": "Approve or reject", "ar": "وافق أو ارفض"},
    "recent": {"en": "Latest decisions", "ar": "آخر القرارات"},
    "c_time": {"en": "Time", "ar": "الوقت"},
    "c_area": {"en": "Area", "ar": "المنطقة"},
    "c_dec": {"en": "Decision", "ar": "القرار"},
    "c_who": {"en": "By", "ar": "مين"},
    "c_note": {"en": "Reason", "ar": "السبب"},
    "d_ok": {"en": "✅ Approved", "ar": "✅ موافقة"},
    "d_no": {"en": "❌ Rejected", "ar": "❌ رفض"},
    "alert_t": {"en": "Proposed alert message", "ar": "رسالة التنبيه المقترحة"},
    "alert_ai": {"en": "Written by the AI agent. Every number was checked against the risk engine.",
                 "ar": "كتبها الوكيل الذكي، وكل رقم فيها انفحص مقابل محرك الخطر."},
    "alert_tpl": {"en": "Fixed template (the AI draft was not used).", "ar": "قالب ثابت (مسودة الذكاء الاصطناعي ما انستعملت)."},
    "scan_info": {"en": "🤖 The agent checks all {n} areas by itself every 30 minutes (live data). Last check: {time}.",
                  "ar": "🤖 الوكيل بيفحص كل المناطق ({n}) لحاله كل 30 دقيقة (بيانات حية). آخر فحص: {time}."},
    "scan_never": {"en": "not yet", "ar": "لسا ما صار"},
    "scan_now": {"en": "🔄 Check all areas now", "ar": "🔄 افحص كل المناطق هلّق"},
    "scan_done": {"en": "Checked {n} areas: {elev} elevated, {skip} skipped (request already waiting).",
                  "ar": "انفحصت {n} مناطق: {elev} فيها خطر مرتفع، و{skip} انتركت (في طلب بيستنى)."},
    "mail_ok": {"en": "📧 Alert emailed to {n} people.", "ar": "📧 انبعت التنبيه بالإيميل لـ {n} أشخاص."},
    "mail_no": {"en": "📧 The alert email was not sent: {why}", "ar": "📧 إيميل التنبيه ما انبعت: {why}"},
    "need_reason": {"en": "Write a reason to reject.", "ar": "اكتب سبب حتى تقدر ترفض."},
}
QUALITY = {
    "ok": {"en": "Checks passed", "ar": "اجتازت الفحص"},
    "stale": {"en": "Saved (older) data", "ar": "بيانات محفوظة (قديمة)"},
    "degraded": {"en": "Partly missing", "ar": "ناقصة جزئياً"},
    "unavailable": {"en": "Unavailable", "ar": "غير متوفرة"},
    "failed": {"en": "Failed checks", "ar": "ما اجتازت الفحص"},
}
RISK = {
    "ELEVATED": {"en": "Elevated Risk Indicators", "ar": "مؤشرات خطر مرتفعة"},
    "NOT_ELEVATED": {"en": "No Elevated Indicators", "ar": "لا توجد مؤشرات مرتفعة"},
    "UNABLE": {"en": "Unable to Assess", "ar": "تعذّر التقييم"},
}


def t(key: str, **kw) -> str:
    text = TXT[key][L]
    return text.format(**kw) if kw else text


CSS = """
<style>
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 6px 0 16px 0; }
.kpi { border-radius: 18px; padding: 16px 18px; border: 1px solid rgba(148,163,184,.35); }
.kpi .n { font-size: 40px; font-weight: 800; line-height: 1; direction: ltr; display: inline-block; }
.kpi .l { font-size: 14.5px; opacity: .8; margin-top: 6px; }
.kpi.wait { background: rgba(245,158,11,.12); border-color: rgba(245,158,11,.5); } .kpi.wait .n { color: #F59E0B; }
.kpi.ok { background: rgba(52,211,153,.10); } .kpi.ok .n { color: #10B981; }
.kpi.no { background: rgba(148,163,184,.10); } .kpi.no .n { color: #94A3B8; }
.req-head { border-radius: 16px; padding: 14px 18px; margin: -4px 0 12px 0; border-inline-start: 7px solid; }
.req-head h3 { margin: 0 0 4px 0 !important; font-size: 22px !important; }
.req-head p { margin: 0 !important; font-size: 14px; opacity: .85; }
.req-head.elevated { background: rgba(245,158,11,.13); border-color: #F59E0B; }
.req-head.ok { background: rgba(14,165,198,.10); border-color: #0EA5C6; }
.req-head.na { background: rgba(148,163,184,.12); border-color: #94A3B8; }
.steps3 { display: flex; gap: 8px; flex-wrap: wrap; margin: 2px 0 10px 0; }
.steps3 span { font-size: 13.5px; padding: 4px 12px; border-radius: 999px; border: 1px solid rgba(148,163,184,.45); }
.steps3 span.done { background: rgba(52,211,153,.16); border-color: #34D399; }
.dec-title { font-size: 18px; font-weight: 800; margin: 14px 0 6px 0; }
.stButton button:disabled { opacity: .42 !important; cursor: not-allowed; filter: grayscale(.4); }
@media (max-width: 640px) { .kpis { gap: 8px; } .kpi { padding: 12px; } .kpi .n { font-size: 30px; } .kpi .l { font-size: 12.5px; } }
</style>
"""
HEAD_CLASS = {"ELEVATED": "elevated", "NOT_ELEVATED": "ok", "UNABLE": "na"}


def decided_today() -> list[dict]:
    """Decisions made today (read only), newest first."""
    today = datetime.now(eoc.TZ).strftime("%Y-%m-%d")
    try:
        with eoc._connect() as conn:
            rows = conn.execute("SELECT region_name, status, reviewer, note, decided_at FROM approvals "
                                "WHERE status != 'pending' AND decided_at LIKE ? ORDER BY decided_at DESC",
                                (f"{today}%",)).fetchall()
        return [dict(r) for r in rows]
    except Exception:
        return []


page_head(t("title"), t("sub"))
st.markdown(explain.CSS + agent_trace.CSS + CSS, unsafe_allow_html=True)
if agent_bridge.AGENT_CONNECTED:
    st.success(t("agent_on"))
else:  # say why, so a broken file is noticed at once instead of silently running in demo
    st.warning(t("agent_off"))
    if agent_bridge.AGENT_ERROR:
        st.caption(t("agent_err", err=agent_bridge.AGENT_ERROR))

pending = eoc.list_pending()
today = decided_today()
n_ok = sum(1 for d in today if d["status"] == "approved")
st.markdown(f"""<div class="kpis">
  <div class="kpi wait"><div class="n">{len(pending)}</div><div class="l">⏳ {t("k_pending")}</div></div>
  <div class="kpi ok"><div class="n">{n_ok}</div><div class="l">✅ {t("k_ok")}</div></div>
  <div class="kpi no"><div class="n">{len(today) - n_ok}</div><div class="l">❌ {t("k_no")}</div></div>
</div>""", unsafe_allow_html=True)

# ---------------- automatic monitoring (monitor.py)
s1, s2 = st.columns([3, 1.2], vertical_alignment="center")
last_scan = monitor.last_scan_time()
s1.caption(t("scan_info", n=len(monitor.AREAS), time=fmt_time(last_scan) if last_scan else t("scan_never")))
if s2.button(t("scan_now"), key="scan_now", width="stretch", disabled=not agent_bridge.AGENT_CONNECTED):
    with st.spinner("..."):
        res = monitor.scan_once()
    st.session_state.scan_msg = t("scan_done", n=len(res), elev=sum(1 for r in res if r.get("level") == "ELEVATED"),
                                  skip=sum(1 for r in res if r.get("skipped")))
    st.rerun()
if st.session_state.get("scan_msg"):
    st.info(st.session_state.pop("scan_msg"))

c1, c2 = st.columns([2, 1.3], vertical_alignment="bottom")
reviewer = c1.text_input(f"👤 {t('duty')} · {t('reviewer')}", key="admin_name").strip()
auto = c2.toggle(t("auto"), key="op_auto", value=True)


# auto-refresh: a small check every 20 s; the page reloads only when the number of requests changes
@st.fragment(run_every=20 if auto else None)
def _watch(seen: int):
    if len(eoc.list_pending()) != seen:
        st.rerun()


_watch(len(pending))

# message from the last decision (kept across the page refresh)
last = st.session_state.pop("admin_last", None)
if last:
    if last.get("report_id"):
        st.success(t("sent", id=last["report_id"]))
        note = last.get("notified")
        if isinstance(note, dict):  # did the approved alert go out by email / SMS?
            mail = note.get("email") or {}
            if note.get("sent"):
                st.info(t("mail_ok", n=mail.get("count", "?")))
            else:
                st.warning(t("mail_no", why=note.get("reason") or "-"))
        st.page_link(EOC_PAGE, label=f"🚨 {t('open_eoc')} →")
    else:
        st.info(t("rejected"))

section(t("pending"))
if not pending:
    st.info(t("none"))
    demo_mode = st.session_state.get("data_mode") == "demo"
    if (demo_mode or not agent_bridge.AGENT_CONNECTED) and st.button(t("make_test"), key="make_test"):
        agent_bridge.start({"name": "Wadi Zarqa Ma'in", "lat": 31.615, "lon": 35.585}, "upstream_storm", demo=True)
        st.rerun()

for req in pending:
    a = req["assessment"]
    tid = req["thread_id"]
    level = eoc.normalize_risk_level(a.get("risk_level"))
    region = a.get("region", {})
    with st.container(border=True):
        coords = (f" · {t('coords')}: {region['lat']}, {region['lon']}"
                  if isinstance(region, dict) and "lat" in region else "")
        st.markdown(f'<div class="req-head {HEAD_CLASS.get(level, "na")}"><h3>{esc(req["region_name"])}</h3>'
                    f'<p>{badge(RISK[level][L], state_class(level))}'
                    f'{badge("DEMO", "demo") if tid.startswith(("demo-", "sim-")) else ""}'
                    f' {esc(t("requested"))}: {esc(fmt_time(req["requested_at"]))}{esc(coords)}</p></div>',
                    unsafe_allow_html=True)

        # why: the same plain words and rain cards the citizen sees
        st.markdown(f"**{t('why')}:**")
        if explain.has_details(a):
            st.markdown(explain.reasons_html(explain.plain_reasons(a, level, L)), unsafe_allow_html=True)
            st.markdown(explain.rain_cards_html(a, L), unsafe_allow_html=True)
        else:
            for r in a.get("reasons", []):
                st.markdown(f"- {r}")
        quality = str(a.get("data_quality", "")).lower()
        if quality == "stale":
            st.warning(t("stale"))

        tab_trace, tab_map, tab_tech = st.tabs([t("tab_trace"), t("tab_map"), t("tab_tech")])
        with tab_trace:
            st.markdown(agent_trace.trace_html(tid, RISK[level][L], L), unsafe_allow_html=True)
        with tab_map:
            if isinstance(region, dict) and "lat" in region:
                try:
                    lat, lon = float(region["lat"]), float(region["lon"])
                    terrain.show(lat, lon, upstream_points(lat, lon), L, key=f"3d_{tid}")
                except Exception:
                    st.caption("-")
        with tab_tech:
            st.markdown(f"**{t('reasons')}:**")
            for r in a.get("reasons", []):
                st.markdown(f"- {r}")
            st.markdown(f"**{t('sources')}:** {', '.join(a.get('sources', []))}")
            st.markdown(f"**{t('quality')}:** {QUALITY.get(quality, {'en': quality or '-', 'ar': quality or '-'})[L]}")
        alert = (req.get("approval_request") or {}).get("alert")
        if alert:  # the message the agent proposes; nothing is sent to anyone before approval
            st.markdown(f"**📝 {t('alert_t')}:**")
            st.info(alert.get(L) or alert.get("en", ""))
            st.caption(t("alert_ai") if alert.get("by") == "ai" else t("alert_tpl"))
        msg = (req.get("approval_request") or {}).get("message")
        if msg:
            st.markdown(f"**{t('action')}:** {msg}")

        # the decision, in 3 clear steps
        st.markdown(f'<div class="dec-title">✋ {esc(t("decide"))}</div>', unsafe_allow_html=True)
        steps_box = st.empty()
        confirm = st.checkbox(t("confirm"), key=f"ok_{tid}")
        steps_box.markdown(
            '<div class="steps3">'
            f'<span class="{"done" if reviewer else ""}">{"✅" if reviewer else "1"} {esc(t("s1"))}</span>'
            f'<span class="{"done" if confirm else ""}">{"✅" if confirm else "2"} {esc(t("s2"))}</span>'
            f'<span>3 {esc(t("s3"))}</span></div>', unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        with b1:
            if st.button(f"✅ {t('approve')}", type="primary", key=f"ap_{tid}", width="stretch",
                         disabled=not (reviewer and confirm)):
                try:
                    st.session_state.admin_last = agent_bridge.resume(tid, "approve", reviewer)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        with b2:
            reason = st.text_input(t("reason"), key=f"why_{tid}").strip()
            if st.button(f"❌ {t('reject')}", key=f"rj_{tid}", disabled=not (reviewer and reason), width="stretch",
                         help=None if reason else t("need_reason")):
                try:
                    st.session_state.admin_last = agent_bridge.resume(tid, "reject", reviewer, reason)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

if pending and not reviewer:
    st.caption(t("need_name"))

# ---------------- what was decided today
if today:
    section(t("recent"))
    st.dataframe(pd.DataFrame([{
        t("c_time"): fmt_time(d["decided_at"]),
        t("c_area"): d["region_name"],
        t("c_dec"): t("d_ok") if d["status"] == "approved" else t("d_no"),
        t("c_who"): d["reviewer"] or "-",
        t("c_note"): d["note"] or "",
    } for d in today[:8]]), hide_index=True, width="stretch")

footer()
