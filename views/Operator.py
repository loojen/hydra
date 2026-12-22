"""Admin panel: the agent stops here, and a named person approves or rejects."""
import streamlit as st

import agent_bridge
import agent_trace
import explain
import terrain
from risk_engine.from_tools import upstream_points
from simulation import eoc
from ui import EOC_PAGE, badge, fmt_time, footer, lang, page_head, section, state_class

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


page_head(t("title"), t("sub"))
st.markdown(explain.CSS + agent_trace.CSS, unsafe_allow_html=True)
if agent_bridge.AGENT_CONNECTED:
    st.success(t("agent_on"))
else:  # say why, so a broken file is noticed at once instead of silently running in demo
    st.warning(t("agent_off"))
    if agent_bridge.AGENT_ERROR:
        st.caption(t("agent_err", err=agent_bridge.AGENT_ERROR))

reviewer = st.text_input(t("reviewer"), key="admin_name").strip()

# message from the last decision (kept across the page refresh)
last = st.session_state.pop("admin_last", None)
if last:
    if last.get("report_id"):
        st.success(t("sent", id=last["report_id"]))
        st.page_link(EOC_PAGE, label=f"🚨 {t('open_eoc')} →")
    else:
        st.info(t("rejected"))

section(t("pending"))
pending = eoc.list_pending()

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
        st.subheader(req["region_name"], anchor=False)
        st.markdown(badge(RISK[level][L], state_class(level))
                    + badge(f"{t('requested')}: {fmt_time(req['requested_at'])}")
                    + (badge("DEMO", "demo") if tid.startswith("demo-") else ""), unsafe_allow_html=True)
        if isinstance(region, dict) and "lat" in region:
            st.caption(f"{t('coords')}: {region['lat']}, {region['lon']}")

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
        msg = (req.get("approval_request") or {}).get("message")
        if msg:
            st.markdown(f"**{t('action')}:** {msg}")

        confirm = st.checkbox(t("confirm"), key=f"ok_{tid}")
        b1, b2 = st.columns(2)
        with b1:
            if st.button(f"✅ {t('approve')}", type="primary", key=f"ap_{tid}",
                         disabled=not (reviewer and confirm)):
                try:
                    st.session_state.admin_last = agent_bridge.resume(tid, "approve", reviewer)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        with b2:
            reason = st.text_input(t("reason"), key=f"why_{tid}").strip()
            if st.button(t("reject"), key=f"rj_{tid}", disabled=not (reviewer and reason),
                         help=None if reason else t("need_reason")):
                try:
                    st.session_state.admin_last = agent_bridge.resume(tid, "reject", reviewer, reason)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

if pending and not reviewer:
    st.caption(t("need_name"))

footer()
