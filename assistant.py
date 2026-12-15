import streamlit as st
from langchain_deepseek import ChatDeepSeek

MAX_QUESTIONS = 10

SYSTEM = (
    "You are the assistant of HYDRA, a flood early-warning website prototype. "
    "Answer only two kinds of questions: how the website works, and rain and flood topics in general. "
    "Never state the flood risk level of a specific place, never approve reports, never promise protection. "
    "The decision belongs to the risk engine and to the human operator. "
    "If a question is outside these two topics, apologise briefly. "
    "Reply in the language of the question, briefly. Your answers are guidance only, not an official warning.\n\n"
    "FACTS ABOUT HYDRA (use only these when describing the website; if asked about anything else "
    "about the website, say you do not have that information and do not guess):\n"
    "- Citizens can check an area on the 'Check My Area' page. Staff pages (operator and EOC) need a staff password.\n"
    "- Rain data comes from weather services (Open-Meteo, and MET Norway as an additional source) and elevation data "
    "from a digital elevation model. For some areas, points upstream in the valley are checked too.\n"
    "- The risk level is calculated by a rule-based risk engine written as ordinary code, not by the AI model. "
    "The rules use rainfall thresholds that are prototype settings. The possible results are: "
    "Elevated Risk, No Elevated Indicators, and Unable to Assess (when data is missing or unreliable).\n"
    "- An AI agent plans which data tools to use, fetches the data, and passes it to the risk engine. "
    "It retries a failed tool once, and every step is written to an audit log.\n"
    "- Only for Elevated Risk, a human operator must review and approve before a report is sent to the emergency "
    "operations center (EOC). There is never an automatic approval.\n"
    "- HYDRA is a prototype and does not replace official warnings."
)

TEXT = {
    "en": {"button": "💬 HYDRA assistant", "note": "Guidance only, not an official warning.",
           "input": "Type your question", "send": "Send",
           "limit": "You reached the question limit for this session.",
           "error": "Could not answer right now, please try again later."},
    "ar": {"button": "💬 مساعد HYDRA", "note": "إجابات إرشادية، وليست تحذيرًا رسميًا.",
           "input": "اكتب سؤالك", "send": "إرسال",
           "limit": "وصلت للحد الأقصى من الأسئلة في هذه الجلسة.",
           "error": "تعذّر الرد الآن، حاول لاحقًا."},
}

CSS = """
<style>
.st-key-hydra_ai { position: fixed; bottom: 1.2rem; right: 1.2rem; z-index: 999; width: auto; }
</style>
"""


def _ask(question, history):
    llm = ChatDeepSeek(model="deepseek-v4-flash")
    messages = [("system", SYSTEM)] + history[-6:] + [("user", question)]
    return llm.invoke(messages).content


def assistant_button(language="en"):
    t = TEXT.get(language, TEXT["en"])
    st.markdown(CSS, unsafe_allow_html=True)
    history = st.session_state.setdefault("hydra_ai_history", [])
    count = st.session_state.get("hydra_ai_count", 0)

    with st.container(key="hydra_ai"):
        with st.popover(t["button"]):
            st.caption(t["note"])
            for role, text in history:
                with st.chat_message("user" if role == "user" else "assistant"):
                    st.write(text)

            if count >= MAX_QUESTIONS:
                st.info(t["limit"])
                return

            with st.form("hydra_ai_form", clear_on_submit=True):
                question = st.text_input(t["input"])
                sent = st.form_submit_button(t["send"])

            if sent and question.strip():
                st.session_state["hydra_ai_count"] = count + 1
                try:
                    answer = _ask(question.strip(), history)
                except Exception:
                    answer = t["error"]
                history.append(("user", question.strip()))
                history.append(("assistant", answer))
                st.rerun()
