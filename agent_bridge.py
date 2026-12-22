"""Bridge between the pages and the agent (agent/workflow.py).

If agent/workflow.py exists, the real agent is used. It must provide
start_run / resume_run (the older names start_assessment / resume_assessment also work).
If not yet, a clearly labelled DEMO mode lets the pages be built and tested,
and switches to the real agent automatically once the file is added.
"""
from __future__ import annotations

import inspect
import uuid

from simulation import eoc

AGENT_ERROR = ""
try:
    from agent.workflow import resume_run as _real_resume
    from agent.workflow import start_run as _real_start
    AGENT_CONNECTED = True
except ImportError:
    try:  # older names
        from agent.workflow import resume_assessment as _real_resume
        from agent.workflow import start_assessment as _real_start
        AGENT_CONNECTED = True
    except ImportError:
        AGENT_CONNECTED = False
except Exception as exc:  # the agent exists but failed to load: keep the site up in demo mode
    AGENT_CONNECTED = False
    AGENT_ERROR = f"{exc.__class__.__name__}: {exc}"

DEMO_RESULTS = {
    "upstream_storm": ("Elevated Risk", ["DEMO: heavy rain forecast upstream in the next 6 hours",
                                         "DEMO: little rain at the site itself; water can arrive under clear skies"]),
    "light_rain": ("No Elevated Indicators", ["DEMO: light rain only, below the thresholds"]),
    "dry": ("No Elevated Indicators", ["DEMO: no significant rain forecast"]),
    "outage": ("Unable to Assess", ["DEMO: weather data unavailable"]),
}


def start(region: dict, scenario: str = "upstream_storm", demo: bool = False, routine: bool = False) -> dict:
    """Run an assessment. region = {"name": ..., "lat": ..., "lon": ...}

    Returns {"thread_id", "assessment", "status", "approval_request", "demo"}.
    status is "waiting_approval" when the agent stopped for a human decision.
    demo=True uses the clearly labelled demo scenarios even when the agent is connected.
    """
    if AGENT_CONNECTED and not demo:
        out = _call_real_start(region, routine=routine)
        out["demo"] = False
    elif AGENT_CONNECTED and "scenario" in _params(_real_start):
        # test scenario through the REAL agent and engine: only the rain is simulated (data/scenarios.py)
        out = _call_real_start(region, scenario=scenario)
        out["demo"] = True
    else:  # the agent is not available: fixed, clearly labelled results so the pages still work
        out = _demo_start(region, scenario)
    if out.get("status") == "waiting_approval":
        # Store the request so it shows on the admin page (safe to call twice).
        eoc.save_approval_request(out["thread_id"], out["assessment"], out.get("approval_request"))
    return out


def resume(thread_id: str, decision: str, reviewer: str, note: str = "") -> dict:
    """Continue the agent after the admin's decision ('approve' or 'reject')."""
    real = AGENT_CONNECTED and not thread_id.startswith("demo-")
    params = _params(_real_resume) if real else []
    if not (real and "approved" in params and "reviewer" in params):
        eoc.record_decision(thread_id, decision, reviewer, note)  # the agent does not record it itself
    if real:
        try:
            if "approved" in params and "reviewer" in params:  # resume_run(thread_id, approved, reviewer, note)
                result = _real_resume(thread_id, decision == "approve", reviewer, note)
            elif "approved" in params:                         # resume_run(thread_id, approved)
                result = _real_resume(thread_id, decision == "approve")
            else:
                result = _real_resume(thread_id, decision=decision, reviewer=reviewer, note=note)
        except RuntimeError as exc:  # the agent's paused run was lost (e.g. a full restart)
            saved = next((p for p in _all_requests() if p["thread_id"] == thread_id), None)
            if saved is None:
                raise ValueError(str(exc)) from exc
            # the request and its assessment are still saved: finish the person's decision from them
            eoc.record_decision(thread_id, decision, reviewer, note)
            eoc.log_event(reviewer, "agent_run_recovered", None, f"thread {thread_id}: finished from the saved request")
            if decision != "approve":
                return {"status": "rejected", "report_id": None, "demo": False, "recovered": True}
            alert = (saved.get("approval_request") or {}).get("alert")
            report = {**saved["assessment"], "thread_id": thread_id, "decision": "approve", "reviewer": reviewer,
                      "decided_at": eoc.now(), "action": "send_report_to_eoc", "alert_message": alert}
            report_id = eoc.send_to_eoc(report)
            try:  # the approved alert still goes out by email
                from notify import send_alert
                notified = send_alert(alert, saved.get("region_name", ""), report_id, saved["assessment"].get("scenario"))
            except Exception as e:
                notified = {"sent": False, "reason": f"error: {e.__class__.__name__}"}
            return {"status": "sent", "report_id": report_id, "demo": False, "recovered": True, "notified": notified}
        if not isinstance(result, dict):
            result = {"status": "sent" if decision == "approve" else "rejected", "report_id": result}
        return dict(result, demo=False)
    return _demo_resume(thread_id, decision, reviewer)


# ---------------------------------------------------------------- real agent
def _params(func) -> list[str]:
    try:
        return list(inspect.signature(func).parameters)
    except (TypeError, ValueError):
        return []


def _call_real_start(region: dict, scenario: str | None = None, routine: bool = False) -> dict:
    """Call the agent whether it takes start_run(lat, lon) or start_run(region=...)."""
    if "lat" in _params(_real_start):
        extra = {"region_name": region.get("name")} if "region_name" in _params(_real_start) else {}
        if scenario:
            extra["scenario"] = scenario
        if routine and "routine" in _params(_real_start):
            extra["routine"] = True
        out = _real_start(region["lat"], region["lon"], **extra)
    else:
        out = _real_start(region=region)
    if not isinstance(out, dict):  # the agent gave back only a thread id
        out = {"thread_id": str(out), "status": "waiting_approval"}
    out = dict(out)
    if "waiting_for_approval" in out:  # start_run(lat, lon) shape: {waiting_for_approval, request, ...}
        request = out.get("request") or {}
        out["status"] = "waiting_approval" if out["waiting_for_approval"] else "done"
        if request.get("assessment"):
            out["assessment"] = request["assessment"]
        if out["waiting_for_approval"]:
            out["approval_request"] = {"message": request.get("question", ""), "plan": request.get("plan", []),
                                       "alert": request.get("alert")}
    if not out.get("assessment"):
        out.pop("assessment", None)
    out.setdefault("assessment", {
        "region": region, "risk_level": "Unable to Assess", "time": eoc.now(), "data_quality": "unavailable",
        "reasons": ["The agent did not return an assessment."], "sources": [],
    })
    out["assessment"].setdefault("region", region)
    if isinstance(out["assessment"].get("region"), dict) and region.get("name"):
        out["assessment"]["region"] = {**out["assessment"]["region"], "name": region["name"]}  # the area name people chose
    return out


# ---------------------------------------------------------------- demo mode
def _demo_start(region: dict, scenario: str) -> dict:
    level, reasons = DEMO_RESULTS.get(scenario, DEMO_RESULTS["upstream_storm"])
    quality = "unavailable" if level == "Unable to Assess" else "ok"
    assessment = {
        "region": region,
        "risk_level": level,
        "reasons": reasons,
        "sources": ["DEMO (simulated data)"],
        "time": eoc.now(),
        "data_quality": quality,
    }
    elevated = eoc.normalize_risk_level(level) == "ELEVATED"
    return {
        "thread_id": f"demo-{uuid.uuid4().hex[:8]}",
        "assessment": assessment,
        "status": "waiting_approval" if elevated else "done",
        "approval_request": {
            "proposed_action": "send_report_to_eoc",
            "message": f"DEMO: send a flood risk report for {region.get('name')} to the EOC.",
        } if elevated else None,
        "demo": True,
    }


def _demo_resume(thread_id: str, decision: str, reviewer: str) -> dict:
    if decision != "approve":
        return {"status": "rejected", "report_id": None, "demo": True}
    request = next((p for p in _all_requests() if p["thread_id"] == thread_id), None)
    if request is None:
        return {"status": "error", "report_id": None, "demo": True}
    report = {**request["assessment"], "thread_id": thread_id, "decision": "approve",
              "reviewer": reviewer, "decided_at": eoc.now(), "action": "send_report_to_eoc"}
    return {"status": "sent", "report_id": eoc.send_to_eoc(report), "demo": True}


def _all_requests() -> list[dict]:
    import json
    with eoc._connect() as conn:
        rows = conn.execute("SELECT thread_id, request_json FROM approvals").fetchall()
    return [dict(thread_id=r["thread_id"], **json.loads(r["request_json"])) for r in rows]
