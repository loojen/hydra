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
    "en": {"button": "💧 Ask HYDRA", "hint": "Questions about the site?", "note": "Guidance only, not an official warning.",
           "input": "Type your question", "send": "Send",
           "limit": "You reached the question limit for this session.",
           "error": "Could not answer right now, please try again later."},
    "ar": {"button": "💧 اسأل HYDRA", "hint": "عندك سؤال عن الموقع؟", "note": "إجابات إرشادية، وليست تحذيرًا رسميًا.",
           "input": "اكتب سؤالك", "send": "إرسال",
           "limit": "وصلت للحد الأقصى من الأسئلة في هذه الجلسة.",
           "error": "تعذّر الرد الآن، حاول لاحقًا."},
}

# a big floating "drop" button, kept above Streamlit's own "Manage app" button in the corner
CSS = """
<style>
.st-key-hydra_ai { position: fixed; bottom: 4.2rem; right: 1.4rem; z-index: 999; width: auto !important; }
.st-key-hydra_ai::before { content: "HINT"; position: absolute; bottom: 74px; right: 4px; white-space: nowrap;
    background: #0B1F33; color: #FFFFFF; font-size: 14px; font-weight: 600; padding: 8px 14px;
    border-radius: 14px 14px 4px 14px; box-shadow: 0 6px 18px rgba(11, 31, 51, .25);
    animation: hydra-hint 7s ease 1s forwards; opacity: 0; pointer-events: none; }
.st-key-hydra_ai [data-testid="stPopover"] > div > button, .st-key-hydra_ai button[data-testid="stPopoverButton"] {
    min-height: 62px; padding: 0 24px 0 20px; border: none !important;
    border-radius: 50% 50% 50% 50% / 60% 60% 40% 40%; border-radius: 999px 999px 999px 18px;
    background: linear-gradient(135deg, #22D3EE, #0EA5E9) !important;
    box-shadow: 0 10px 26px rgba(14, 165, 233, .45); animation: hydra-bob 3s ease-in-out infinite; }
.st-key-hydra_ai button p, .st-key-hydra_ai button span, .st-key-hydra_ai button div {
    color: #0B1F33 !important; font-size: 19px !important; font-weight: 800 !important; }
.st-key-hydra_ai button:hover { filter: brightness(1.08); }
@keyframes hydra-bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
@keyframes hydra-hint { 0% { opacity: 0; transform: translateY(6px); } 10%, 85% { opacity: 1; transform: none; }
                        100% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .st-key-hydra_ai button { animation: none; } }
@media (max-width: 640px) {
    .st-key-hydra_ai { bottom: 3.6rem; right: .9rem; }
    .st-key-hydra_ai button p, .st-key-hydra_ai button span { font-size: 17px !important; }
}
</style>
"""


def _ask(question, history):
    llm = ChatDeepSeek(model="deepseek-v4-flash")
    messages = [("system", SYSTEM)] + history[-6:] + [("user", question)]
    return llm.invoke(messages).content


def assistant_button(language="en"):
    t = TEXT.get(language, TEXT["en"])
    st.markdown(CSS.replace("HINT", t["hint"]), unsafe_allow_html=True)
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
