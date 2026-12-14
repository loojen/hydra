"""Staff login: the operator and EOC pages open only after the staff password is entered.

The password is never in the code (the repository is public). It is read from
STAFF_PASSWORD in Streamlit secrets (or a local .env file).
"""
import hmac
import os

import streamlit as st

from ui import footer, lang, notice, page_head

TEXT = {
    "title": {"en": "Staff login", "ar": "دخول الموظفين"},
    "sub": {"en": "For the duty operator and the Emergency Operations Centre only.",
            "ar": "للمسؤول المناوب ومركز عمليات الطوارئ فقط."},
    "password": {"en": "Staff password", "ar": "كلمة سر الموظفين"},
    "enter": {"en": "Log in", "ar": "دخول"},
    "wrong": {"en": "Wrong password.", "ar": "كلمة السر غلط."},
    "not_set": {"en": "Staff access is not set up yet (STAFF_PASSWORD is missing), so the staff pages stay locked.",
                "ar": "دخول الموظفين مش مفعّل بعد (STAFF_PASSWORD مش موجود)، فصفحات الموظفين بتضل مقفلة."},
    "in": {"en": "You are logged in as staff. The Operator and EOC pages are in the menu.",
           "ar": "إنتِ داخلة كموظفة. لوحة المشغّل ومركز العمليات صاروا بالقائمة."},
    "out": {"en": "Log out", "ar": "تسجيل الخروج"},
    "note": {"en": "Prototype protection: one shared staff password. A real system would give each person "
                   "their own account, with different rights for the operator and the EOC.",
             "ar": "حماية للنموذج الأولي: كلمة سر وحدة مشتركة للموظفين. بالنظام الحقيقي بيكون لكل شخص "
                   "حساب خاص، وصلاحيات مختلفة للمشغّل ولمركز العمليات."},
}


def tr(key):
    return TEXT[key][lang()]


page_head(tr("title"), tr("sub"))
expected = os.getenv("STAFF_PASSWORD", "")

if st.session_state.get("staff_ok"):
    st.success(tr("in"))
    if st.button(tr("out"), key="staff_logout"):
        st.session_state.staff_ok = False
        st.rerun()
elif not expected:
    st.warning(tr("not_set"))
else:
    with st.form("staff_login"):
        typed = st.text_input(tr("password"), type="password")
        if st.form_submit_button(tr("enter"), type="primary"):
            if hmac.compare_digest(typed.encode(), expected.encode()):
                st.session_state.staff_ok = True
                st.rerun()
            else:
                st.error(tr("wrong"))

notice(tr("note"))
footer()
