import json
import os
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import TypedDict, List
from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
try:  # saves paused runs in a file, so a restart does not lose requests waiting for approval
    from langgraph.checkpoint.sqlite import SqliteSaver
except ImportError:
    SqliteSaver = None
from langgraph.types import interrupt, Command

# عشان بايثون يشوف مجلدات data و simulation (جنب agent) وملفات agent نفسها،
# سواء شغّلنا الملف مباشرة أو استدعته الواجهة (from agent.workflow import ...)
_AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_AGENT_DIR))
sys.path.insert(0, _AGENT_DIR)

from data.weather import get_weather
from data.elevation import get_elevation
from data.scenarios import simulated_weather
from simulation.eoc import send_to_eoc, save_approval_request, record_decision
from risk_engine.from_tools import upstream_points, assess_from_tools
from audit_log import current_thread, write_log
from alert_writer import write_alert
from notify import send_alert

load_dotenv()

try:
    # short timeout: a slow model must never keep a citizen waiting (the agent has safe fallbacks)
    llm = ChatDeepSeek(model="deepseek-v4-flash", request_timeout=25, max_retries=1)
except Exception as e:  # no API key: the agent still runs with the default plan
    llm = None
    write_log("llm_unavailable", {"reason": str(e)[:200]})

# الأدوات اللي بتقدر الخطة تختار منها (اسم الأداة -> الدالة)
TOOLS = {
    "get_weather": get_weather,
    "get_elevation": get_elevation,
}

# خطة احتياطية: بتنستخدم بس لو النموذج اللغوي ما رد أو رجّع خطة مش صالحة
DEFAULT_PLAN = [
    {"tool": "get_weather", "reason": "بيانات الأمطار لتقييم الخطر"},
    {"tool": "get_elevation", "reason": "الارتفاع عن سطح البحر لتقييم الخطر"},
]


class AgentState(TypedDict):
    goal: str
    lat: float
    lon: float
    thread_id: str
    region_name: str
    plan: List[dict]
    weather: dict
    elevation: dict
    upstream: List[dict]
    assessment: dict
    approved: bool
    reviewer: str
    status: str
    report_id: str
    scenario: str  # test scenario name: only the rain is simulated, everything else is real
    alert: dict    # alert message drafted by the model and checked by code (only for Elevated Risk)
    routine: bool  # automatic scan: fixed plan, so routine checks do not spend model credit
    notified: dict # result of sending the approved alert (email, and SMS if set up)


def parse_plan(text: str) -> List[dict]:
    """بيحوّل جواب النموذج لخطوات، وبيقبل بس الأدوات المعروفة."""
    text = text.replace("```json", "").replace("```", "").strip()
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        raise ValueError("الجواب مش قائمة JSON")
    raw = json.loads(text[start:end + 1])

    steps, seen = [], set()
    for item in raw:
        tool = item.get("tool") if isinstance(item, dict) else None
        if tool in TOOLS and tool not in seen:
            seen.add(tool)
            steps.append({"tool": tool, "reason": str(item.get("reason", ""))[:200]})
    if not steps:
        raise ValueError("ما في أداة صالحة بالخطة")
    return steps


def _upstream_names(state) -> str:
    names = [label for label, _, _ in upstream_points(state["lat"], state["lon"])]
    return "، ".join(names) if names else "ما في (رح ينفحص المكان نفسه بس)"


def plan_node(state: AgentState) -> dict:
    prompt = f"""أنت وكيل لتقييم خطر الفيضانات.
الهدف: {state['goal']}
المكان: {state.get('region_name') or 'إحداثيات بدون اسم'} (خط العرض {state['lat']}، خط الطول {state['lon']})
نقاط أعلى الوادي المعروفة لهالمكان: {_upstream_names(state)}

الأدوات المتاحة لجلب البيانات:
- get_weather: بيانات الأمطار عند الإحداثيات
- get_elevation: الارتفاع عن سطح البحر عند الإحداثيات

بعد جلب البيانات، محرك تقييم الخطر بيشتغل تلقائيًا، وبعدها بيُعرض التقرير على المسؤول.
اختر الأدوات اللازمة بالترتيب المناسب، مع سبب قصير لكل خطوة.
أجب بصيغة JSON فقط، على شكل قائمة كائنات، بدون أي كلام ثاني. مثال:
[{{"tool": "get_weather", "reason": "..."}}, {{"tool": "get_elevation", "reason": "..."}}]"""

    if state.get("routine"):
        # automatic scan every 30 minutes: the fixed plan is enough, and it saves the model's credit.
        # The model is still used to write the alert if something is found.
        write_log("plan_routine", {"steps": DEFAULT_PLAN})
        return {"plan": DEFAULT_PLAN}
    try:
        if llm is None:
            raise RuntimeError("no language model configured")
        response = llm.invoke(prompt)
        plan = parse_plan(response.content)
        write_log("plan_created", {"steps": plan})
    except Exception as e:
        # النموذج ما رد أو الخطة مش صالحة: منكمل بالخطة الاحتياطية
        plan = DEFAULT_PLAN
        write_log("plan_fallback_used", {"reason": str(e)[:200]})
    return {"plan": plan}


def _run_tool(tool, lat, lon):
    try:
        result = TOOLS[tool](lat, lon)
    except Exception as e:
        result = {
            "ok": False,
            "error": str(e)[:200],
            "data_quality": "unavailable"
        }

    if not result.get("ok") and result.get("error") != "outside_coverage_area":  # retrying cannot fix that one
        write_log("tool_retry", {
            "tool": tool,
            "lat": lat,
            "lon": lon,
            "reason": str(result.get("error"))[:200]
        })

        time.sleep(1)

        try:
            result = TOOLS[tool](lat, lon)
        except Exception as e:
            result = {
                "ok": False,
                "error": str(e)[:200],
                "data_quality": "unavailable"
            }

        if result.get("ok"):
            write_log("tool_recovered", {
                "tool": tool,
                "lat": lat,
                "lon": lon
            })
        else:
            write_log("tool_failed_continuing", {
                "tool": tool,
                "lat": lat,
                "lon": lon,
                "reason": str(result.get("error"))[:200]
            })

    write_log("step_executed", {
        "tool": tool,
        "lat": lat,
        "lon": lon,
        "ok": result.get("ok"),
        "data_quality": result.get("data_quality"),
    })

    return result

def execute_plan_node(state: AgentState) -> dict:
    # بننفّذ الأدوات اللي اختارتها الخطة، بنفس الترتيب،
    # للموقع نفسه وللنقاط اللي فوق الوادي (إذا المنطقة معروفة)
    points = upstream_points(state["lat"], state["lon"])
    weather, elevation = {}, {}
    upstream = [{"label": label, "lat": a, "lon": b, "weather": {}, "elevation": {}} for label, a, b in points]
    scenario = state.get("scenario")
    for step in state["plan"]:
        tool = step["tool"]
        key = "weather" if tool == "get_weather" else "elevation"
        if scenario and tool == "get_weather":
            # test scenario: the rain comes from the simulator (clearly labelled), all other tools stay real
            result = simulated_weather(scenario, "site", has_upstream=bool(upstream))
            write_log("step_executed", {"tool": tool, "lat": state["lat"], "lon": state["lon"],
                                        "ok": result.get("ok"), "scenario": scenario})
        else:
            result = _run_tool(tool, state["lat"], state["lon"])
        if key == "weather":
            weather = result
        else:
            elevation = result
        if scenario and tool == "get_weather":
            for p in upstream:
                p[key] = simulated_weather(scenario, "upstream")
                write_log("step_executed", {"tool": tool, "lat": p["lat"], "lon": p["lon"],
                                            "ok": p[key].get("ok"), "scenario": scenario})
        elif upstream:
            # the upstream points are checked at the same time, so a slow source does not add up point by point
            with ThreadPoolExecutor(max_workers=4) as pool:
                jobs = [pool.submit(copy_context().run, _run_tool, tool, p["lat"], p["lon"]) for p in upstream]
                for p, job in zip(upstream, jobs):
                    p[key] = job.result()
    return {"weather": weather, "elevation": elevation, "upstream": upstream}


def assess_node(state: AgentState) -> dict:
    # محرك الخطر بيشتغل دايمًا. لو الخطة ما جابت بيانات كافية، بيطلع Unable to Assess
    # محرك راما (risk_engine): الحساب كله بكود عادي، النموذج اللغوي ما بيحسب أي رقم
    region = {"name": state.get("region_name") or f"{state['lat']}, {state['lon']}", "lat": state["lat"], "lon": state["lon"]}
    upstream = [(p["label"], p["weather"], p["elevation"]) for p in state.get("upstream", [])]
    assessment = assess_from_tools(region, (state["weather"], state["elevation"]), upstream)
    if state.get("scenario"):
        assessment["scenario"] = state["scenario"]  # so every page can label it as a test
    write_log("assessed", {"risk_level": assessment["risk_level"], "scenario": state.get("scenario")})
    try:
        def _q(r):
            r = r or {}
            return {
                "ok": r.get("ok"),
                "data_quality": r.get("data_quality"),
                "fetched_at": r.get("fetched_at")
            }

        write_log("evidence_trace", {
            "risk_level": assessment["risk_level"],
            "reasons": assessment.get("reasons"),
            "sources": assessment.get("sources"),
            "data_quality": assessment.get("data_quality"),
            "site": {
                "weather": _q(state["weather"]),
                "elevation": _q(state["elevation"])
            },
            "upstream": [
                {
                    "label": p["label"],
                    "weather": _q(p["weather"]),
                    "elevation": _q(p["elevation"])
                }
                for p in state.get("upstream", [])
            ],
        })

    except Exception as e:
        write_log("evidence_trace_failed", {
            "reason": str(e)[:200]
        })
    return {"assessment": assessment}


def draft_alert_node(state: AgentState) -> dict:
    # النموذج بيكتب رسالة التنبيه، والكود بيفحص كل رقم فيها. القرار ما بيتغيّر، وما في إرسال قبل موافقة إنسان
    alert = write_alert(llm, state["assessment"])
    write_log("alert_drafted", {"by": alert["by"], "problems": alert["problems"]})
    return {"alert": alert}


APPROVAL_QUESTION = "هل توافق على إرسال التقرير لمركز العمليات؟"


def request_approval_node(state: AgentState) -> dict:
    # بنحفظ طلب الموافقة بقاعدة EOC بخطوة لحالها، عشان ما ينعاد عند الاستئناف
    save_approval_request(state["thread_id"], state["assessment"],
                          {"message": APPROVAL_QUESTION, "alert": state.get("alert")})
    write_log("approval_requested", {"thread_id": state["thread_id"]})
    return {}


def approval_node(state: AgentState) -> dict:
    # الوكيل يوقف هون ويعرض للمسؤول شو بده قرار. هاي قاعدة ثابتة، النموذج ما بيقدر يتجاوزها
    answer = interrupt({
        "question": APPROVAL_QUESTION,
        "alert": state.get("alert"),
        "lat": state["lat"],
        "lon": state["lon"],
        "plan": state["plan"],
        "assessment": state["assessment"],
    })
    approved = bool(answer["approved"])
    write_log("human_decision", {"approved": approved})
    return {"approved": approved, "reviewer": answer.get("reviewer", "")}


def send_node(state: AgentState) -> dict:
    # الإجراء الحقيقي: التقرير بينحفظ بقاعدة EOC
    report = {
        **state["assessment"],
        "decision": "approve",
        "reviewer": state["reviewer"],
        "thread_id": state["thread_id"],
        "alert_message": state.get("alert"),
    }
    try:
        report_id = send_to_eoc(report)
    except Exception as e:
        write_log("eoc_send_failed", {"reason": str(e)[:200]})
        return {"status": "send_failed"}
    write_log("report_sent", {"report_id": report_id})
    # the approved alert goes by email (and SMS if set up) to the test list, only after a person approved it
    place = state["assessment"].get("region", {}).get("name", "")
    notified = send_alert(state.get("alert"), place, report_id, state.get("scenario"))
    write_log("alert_published" if notified["sent"] else "alert_not_published", notified)
    return {"status": "sent", "report_id": report_id, "notified": notified}


def cancel_node(state: AgentState) -> dict:
    write_log("report_rejected", {"risk_level": state["assessment"]["risk_level"]})
    return {"status": "rejected"}


def done_node(state: AgentState) -> dict:
    # ما في خطر مرتفع (أو ما قدرنا نقيّم): ما في تقرير لـ EOC، فما في داعي لموافقة
    write_log("no_report_needed", {"risk_level": state["assessment"]["risk_level"]})
    return {"status": "done"}


def route_after_assess(state: AgentState) -> str:
    return "draft_alert" if state["assessment"]["risk_level"] == "Elevated Risk" else "done"


def route_after_approval(state: AgentState) -> str:
    return "send" if state["approved"] else "cancel"


graph = StateGraph(AgentState)
graph.add_node("plan", plan_node)
graph.add_node("execute_plan", execute_plan_node)
graph.add_node("assess", assess_node)
graph.add_node("draft_alert", draft_alert_node)
graph.add_node("request_approval", request_approval_node)
graph.add_node("approval", approval_node)
graph.add_node("send", send_node)
graph.add_node("cancel", cancel_node)
graph.add_node("done", done_node)

graph.set_entry_point("plan")
graph.add_edge("plan", "execute_plan")
graph.add_edge("execute_plan", "assess")
graph.add_conditional_edges("assess", route_after_assess, {"draft_alert": "draft_alert", "done": "done"})
graph.add_edge("draft_alert", "request_approval")
graph.add_edge("request_approval", "approval")
graph.add_conditional_edges("approval", route_after_approval, {"send": "send", "cancel": "cancel"})
graph.add_edge("send", END)
graph.add_edge("cancel", END)
graph.add_edge("done", END)

# where paused runs are kept: a SQLite file next to the EOC database (override with HYDRA_AGENT_DB)
AGENT_DB = os.getenv("HYDRA_AGENT_DB") or os.path.join(os.path.dirname(_AGENT_DIR), "simulation", "agent_state.db")


def _make_checkpointer():
    if SqliteSaver is None:
        write_log("checkpointer_memory_only", {"reason": "langgraph-checkpoint-sqlite is not installed"})
        return MemorySaver()
    try:
        conn = sqlite3.connect(AGENT_DB, check_same_thread=False)  # the website calls the agent from several threads
        return SqliteSaver(conn)
    except Exception as e:  # e.g. a read-only disk: keep working, only in memory
        write_log("checkpointer_memory_only", {"reason": str(e)[:200]})
        return MemorySaver()


CHECKPOINTER = _make_checkpointer()
app = graph.compile(checkpointer=CHECKPOINTER)


def start_run(lat: float, lon: float, thread_id: str = None, region_name: str = None,
              scenario: str = None, routine: bool = False) -> dict:
    """بيشغّل الوكيل لحد ما يوقف عند موافقة المسؤول (أو يخلص).
    لوحة المسؤول بتستدعيها بعد ما المواطن يختار منطقة.
    scenario: سيناريو تجريبي (مثلاً "upstream_storm"). المطر بس بيجي من المحاكي، والباقي كله حقيقي."""
    prefix = "sim" if scenario else "run"
    thread_id = thread_id or f"{prefix}-{datetime.now(ZoneInfo('Asia/Amman')):%Y%m%d-%H%M%S-%f}"
    current_thread.set(thread_id)  # every log entry of this run carries its id
    config = {"configurable": {"thread_id": thread_id}}
    result = app.invoke({
        "goal": "قيّم خطر الفيضان عند هالإحداثيات",
        "lat": float(lat),
        "lon": float(lon),
        "thread_id": thread_id,
        "region_name": region_name,
        "scenario": scenario,
        "routine": routine,
    }, config)

    if "__interrupt__" in result:
        return {
            "thread_id": thread_id,
            "waiting_for_approval": True,
            "request": result["__interrupt__"][0].value,
        }
    return {
        "thread_id": thread_id,
        "waiting_for_approval": False,
        "status": result.get("status"),
        "assessment": result.get("assessment"),
        "plan": result.get("plan"),
    }


def resume_run(thread_id: str, approved: bool, reviewer: str, note: str = "") -> dict:
    """بتكمّل الوكيل بعد قرار المسؤول. بتحفظ القرار بقاعدة EOC وبتكمل الوكيل.
    ما لازم الواجهة تستدعي record_decision لحالها."""
    config = {"configurable": {"thread_id": thread_id}}
    current_thread.set(thread_id)

    # لازم الوكيل يكون واقف فعلاً عند الموافقة
    snapshot = app.get_state(config)
    if "approval" not in (snapshot.next or ()):
        raise RuntimeError(
            "هالطلب مش بانتظار موافقة (ممكن خلص أو السيرفر انعاد تشغيله). شغّلي التقييم من جديد."
        )

    # بيرمي ValueError لو ما في اسم مراجع أو ما في سبب للرفض، والوكيل بيضل واقف
    record_decision(thread_id, "approve" if approved else "reject", reviewer, note)

    result = app.invoke(
        Command(resume={"approved": bool(approved), "reviewer": reviewer.strip()}),
        config,
    )
    return {
        "thread_id": thread_id,
        "status": result.get("status"),
        "report_id": result.get("report_id"),
        "notified": result.get("notified"),
    }


if __name__ == "__main__":
    try:
        lat = float(input("خط العرض (مثلاً 31.95): ").strip())
        lon = float(input("خط الطول (مثلاً 35.93): ").strip())
    except ValueError:
        # مدخل مش رقم: منكمل وفحص الإحداثيات بيطلع Unable to Assess
        lat, lon = 999.0, 999.0
        print("المدخل مش رقم، رح نكمل ونشوف شو بيطلع.")

    run = start_run(lat, lon)

    if run["waiting_for_approval"]:
        request = run["request"]
        print("\n===== بانتظار موافقة المسؤول =====")
        print(request["question"])
        print("الإحداثيات:", request["lat"], request["lon"])
        print("خطوات الوكيل:")
        for step in request["plan"]:
            print("  -", step["tool"], ":", step["reason"])
        print("مستوى الخطر:", request["assessment"]["risk_level"])
        print("الأسباب:", request["assessment"]["reasons"])
        print("المصادر:", request["assessment"]["sources"])
        print("جودة البيانات:", request["assessment"]["data_quality"])
        choice = input("اكتبي y للموافقة أو n للرفض: ").strip().lower()
        approved = choice == "y"

        final = resume_run(
            run["thread_id"],
            approved,
            "admin",
            "" if approved else "رفض من المسؤول",
        )
    else:
        final = run

    print("\nالحالة النهائية:", final["status"])
    if final.get("report_id"):
        print("رقم التقرير بـ EOC:", final["report_id"])
