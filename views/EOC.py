"""EOC page: reports that reached the Emergency Operations Center, and the audit log."""
import pandas as pd
import streamlit as st

import agent_bridge  # noqa: F401  (loads the agent, which makes its log module importable)
import explain
import terrain
from simulation import eoc
try:
    from audit_log import read_log
except ImportError:  # the agent is not available
    read_log = None
from ui import badge, esc, fmt_time, footer, lang, page_head, section, state_class

try:  # optional PDF download; the page works without it
    from eoc_pdf import report_pdf
except Exception:
    report_pdf = None

L = lang()

# Labels for this page (English / Arabic)
TXT = {
    "title": {"en": "Emergency Operations Center", "ar": "مركز عمليات الطوارئ"},
    "sub": {"en": "Reports sent by the HYDRA agent after a human approved them, and a log of every step.",
            "ar": "التقارير اللي بعثها وكيل HYDRA بعد موافقة المسؤول، وسجل بكل خطوة."},
    "refresh": {"en": "Refresh", "ar": "تحديث"},
    "overview": {"en": "All reports on the map", "ar": "كل التقارير على الخريطة"},
    "legend": {"en": "🔴 Elevated risk · 🟢 No elevated indicators · ⚪ Unable to assess",
               "ar": "🔴 خطر مرتفع · 🟢 ما في مؤشرات مرتفعة · ⚪ تعذّر التقييم"},
    "alert_t": {"en": "Approved alert message", "ar": "رسالة التنبيه الموافق عليها"},
    "why_plain": {"en": "In plain words", "ar": "بكلام بسيط"},
    "m_reports": {"en": "Reports received", "ar": "التقارير الواصلة"},
    "m_elevated": {"en": "Elevated risk", "ar": "خطر مرتفع"},
    "m_pending": {"en": "Waiting for approval", "ar": "بانتظار الموافقة"},
    "m_log": {"en": "Logged actions", "ar": "عمليات بالسجل"},
    "tab_reports": {"en": "Reports", "ar": "التقارير"},
    "tab_log": {"en": "Audit log", "ar": "سجل العمليات"},
    "tab_agent": {"en": "🤖 Agent log", "ar": "🤖 سجل الوكيل"},
    "agent_help": {"en": "Every step the agent took: plans, tool calls, assessments, approvals. Kept in the database.",
                   "ar": "كل خطوة عملها الوكيل: الخطط، والأدوات، والتقييمات، والموافقات. محفوظة بقاعدة البيانات."},
    "c_run": {"en": "Run", "ar": "الطلب"},
    "c_event": {"en": "Step", "ar": "الخطوة"},
    "only_run": {"en": "Only this run (optional)", "ar": "طلب واحد بس (اختياري)"},
    "none": {"en": "No reports yet. Reports appear here after the admin approves them.",
             "ar": "لا توجد تقارير بعد. التقارير بتظهر هون بعد ما يوافق المسؤول عليها."},
    "open": {"en": "Open report", "ar": "فتح التقرير"},
    "reasons": {"en": "Why", "ar": "الأسباب"},
    "sources": {"en": "Data sources", "ar": "مصادر البيانات"},
    "approved_by": {"en": "Approved by", "ar": "وافق عليه"},
    "analysis": {"en": "Analysis time", "ar": "وقت التحليل"},
    "received": {"en": "Received", "ar": "وصل"},
    "coords": {"en": "Coordinates", "ar": "الإحداثيات"},
    "quality": {"en": "Data quality", "ar": "جودة البيانات"},
    "stale_note": {"en": "This report used saved (older) data because live data was not available.",
                   "ar": "هذا التقرير استعمل بيانات محفوظة (قديمة) لأن البيانات الحية لم تكن متوفرة."},
    "not_official": {"en": "AI-assisted risk indicators for decision support. Not an official warning.",
                     "ar": "مؤشرات خطر بمساعدة الذكاء الاصطناعي لدعم القرار، وليست تحذيرًا رسميًا."},
    "c_id": {"en": "Report ID", "ar": "رقم التقرير"},
    "c_region": {"en": "Area", "ar": "المنطقة"},
    "c_risk": {"en": "Risk", "ar": "الخطر"},
    "c_reviewer": {"en": "Approved by", "ar": "المسؤول"},
    "c_time": {"en": "Received", "ar": "وصل"},
    "c_actor": {"en": "Who", "ar": "مين"},
    "c_action": {"en": "Action", "ar": "العملية"},
    "pdf": {"en": "Download this report as PDF", "ar": "تنزيل التقرير PDF"},
    "c_details": {"en": "Details", "ar": "التفاصيل"},
}

RISK = {
    "ELEVATED": {"en": "Elevated Risk Indicators", "ar": "مؤشرات خطر مرتفعة"},
    "NOT_ELEVATED": {"en": "No Elevated Indicators", "ar": "لا توجد مؤشرات مرتفعة"},
    "UNABLE": {"en": "Unable to Assess", "ar": "تعذّر التقييم"},
}

QUALITY = {
    "ok": {"en": "Data checks passed", "ar": "البيانات اجتازت الفحص"},
    "stale": {"en": "Saved (older) data", "ar": "بيانات محفوظة (قديمة)"},
    "degraded": {"en": "Partly missing", "ar": "ناقصة جزئيًا"},
    "unavailable": {"en": "Unavailable", "ar": "غير متوفرة"},
    "failed": {"en": "Failed checks", "ar": "لم تجتز الفحص"},
}


def t(key: str) -> str:
    return TXT[key][L]


def risk_label(level: str) -> str:
    return RISK.get(level, RISK["UNABLE"])[L]


# ---------------- header
page_head(t("title"), t("sub"))
st.markdown(explain.CSS, unsafe_allow_html=True)
if st.button(f"↻ {t('refresh')}", key="eoc_refresh"):
    st.rerun()

reports = eoc.list_reports()
pending = eoc.list_pending()
log = eoc.audit_log()

c1, c2, c3, c4 = st.columns(4)
c1.metric(t("m_reports"), len(reports))
c2.metric(t("m_elevated"), sum(1 for r in reports if r["risk_level"] == "ELEVATED"))
c3.metric(t("m_pending"), len(pending))
c4.metric(t("m_log"), len(log))

tab_reports, tab_log, tab_agent = st.tabs([t("tab_reports"), t("tab_log"), t("tab_agent")])

# ---------------- reports
with tab_reports:
    if not reports:
        st.info(t("none"))
    else:
        table = pd.DataFrame([{
            t("c_id"): r["report_id"],
            t("c_time"): fmt_time(r["received_at"]),
            t("c_region"): r["region_name"],
            t("c_risk"): risk_label(r["risk_level"]),
            t("c_reviewer"): r["reviewer"] or "-",
        } for r in reports])
        section(t("overview"))
        terrain.reports_map([{
            "lat": (r.get("report") or {}).get("region", {}).get("lat"),
            "lon": (r.get("report") or {}).get("region", {}).get("lon"),
            "level": r["risk_level"],
            "title": f"{r['region_name']} · {risk_label(r['risk_level'])} · {fmt_time(r['received_at'])}",
        } for r in reports if isinstance((r.get("report") or {}).get("region"), dict)], L)
        st.caption(t("legend"))
        st.dataframe(table, hide_index=True, width="stretch")

        ids = [r["report_id"] for r in reports]
        chosen = st.selectbox(t("open"), ids, key="eoc_pick")
        row = eoc.get_report(chosen)
        rep = row["report"]
        level = row["risk_level"]
        region = rep.get("region", {})

        section(f"{row['region_name']} · {row['report_id']}")
        st.markdown(badge(risk_label(level), state_class(level))
                    + badge(f"{t('approved_by')}: {row['reviewer'] or '-'}"), unsafe_allow_html=True)

        reasons = "".join(f"<li>{esc(x)}</li>" for x in rep.get("reasons", []))
        st.markdown(f'<div class="result {state_class(level)}"><h2>{esc(risk_label(level))}</h2>'
                    f'<p><b>{esc(t("reasons"))}:</b></p><ul>{reasons}</ul>'
                    f'<p class="meta">{esc(t("not_official"))}</p></div>', unsafe_allow_html=True)

        alert = rep.get("alert_message")
        if isinstance(alert, dict) and (alert.get(L) or alert.get("en")):
            st.markdown(f"**📢 {t('alert_t')}:**")
            st.success(alert.get(L) or alert.get("en"))
        if explain.has_details(rep):
            st.markdown(f"**{t('why_plain')}:**")
            st.markdown(explain.reasons_html(explain.plain_reasons(rep, level, L)), unsafe_allow_html=True)
            st.markdown(explain.rain_cards_html(rep, L), unsafe_allow_html=True)

        quality = str(rep.get("data_quality", "")).lower()
        if quality == "stale":
            st.warning(t("stale_note"))

        d1, d2 = st.columns(2)
        with d1:
            st.markdown(f"**{t('analysis')}:** {fmt_time(rep.get('time'))}")
            st.markdown(f"**{t('received')}:** {fmt_time(row['received_at'])}")
            if isinstance(region, dict) and "lat" in region:
                st.markdown(f"**{t('coords')}:** {region['lat']}, {region['lon']}")
        with d2:
            st.markdown(f"**{t('quality')}:** {QUALITY.get(quality, {'en': quality, 'ar': quality})[L]}")
            st.markdown(f"**{t('sources')}:**")
            for s in rep.get("sources", []):
                st.markdown(f"- {s}")

        # optional: a printable PDF of this report (never breaks the page if it cannot be made)
        if report_pdf is not None:
            try:
                st.download_button(f"📄 {t('pdf')}", data=report_pdf(row), file_name=f"{row['report_id']}.pdf",
                                   mime="application/pdf", key=f"pdf_{row['report_id']}")
            except Exception:
                pass

# ---------------- audit log
with tab_log:
    if log:
        st.dataframe(pd.DataFrame([{
            t("c_time"): fmt_time(e["ts"]),
            t("c_actor"): e["actor"],
            t("c_action"): e["action"],
            t("c_id"): e["report_id"] or "-",
            t("c_details"): e["details"] or "",
        } for e in log]), hide_index=True, width="stretch")
    else:
        st.caption("-")

# ---------------- the agent's own log (from the database, survives restarts)
with tab_agent:
    st.caption(t("agent_help"))
    entries = read_log(limit=300) if read_log else []
    runs = sorted({e["thread_id"] for e in entries if e["thread_id"]}, reverse=True)
    only = st.selectbox(t("only_run"), [""] + runs, key="agent_run_filter")
    shown = [e for e in entries if not only or e["thread_id"] == only]
    if shown:
        st.dataframe(pd.DataFrame([{
            t("c_time"): fmt_time(e["ts"]),
            t("c_run"): e["thread_id"] or "-",
            t("c_event"): e["event"],
            t("c_details"): e["details"] or "",
        } for e in shown]), hide_index=True, width="stretch")
    else:
        st.caption("-")

footer()
