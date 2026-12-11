"""EOC simulation: stores reports sent by the agent, approval requests and an audit log (SQLite).

Owner: Darjeen (interfaces + EOC). Used by:
  - the agent (Suhad):   send_to_eoc(report) inside send_node, after human approval
  - the admin page:      save_approval_request / list_pending / record_decision
  - the EOC page:        list_reports / get_report / audit_log
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DB_PATH = Path(__file__).resolve().parent / "eoc.db"
TZ = ZoneInfo("Asia/Amman")

REQUIRED = ("region", "risk_level", "reasons", "sources", "time", "data_quality")

# Both spellings are accepted, so the pages work whichever one the risk engine uses.
RISK_ALIASES = {
    "ELEVATED": "ELEVATED", "ELEVATED RISK": "ELEVATED", "ELEVATED RISK INDICATORS": "ELEVATED",
    "NOT_ELEVATED": "NOT_ELEVATED", "NO ELEVATED INDICATORS": "NOT_ELEVATED",
    "UNABLE": "UNABLE", "UNABLE TO ASSESS": "UNABLE",
}


def now() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def normalize_risk_level(value) -> str:
    """'Elevated Risk' / 'ELEVATED' -> 'ELEVATED'. Anything unknown -> 'UNABLE'."""
    return RISK_ALIASES.get(str(value or "").strip().upper(), "UNABLE")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id   TEXT PRIMARY KEY,
            received_at TEXT NOT NULL,
            thread_id   TEXT,
            region_name TEXT,
            risk_level  TEXT NOT NULL,
            decision    TEXT,
            reviewer    TEXT,
            status      TEXT NOT NULL,
            report_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS approvals (
            thread_id    TEXT PRIMARY KEY,
            requested_at TEXT NOT NULL,
            region_name  TEXT,
            risk_level   TEXT,
            request_json TEXT NOT NULL,
            status       TEXT NOT NULL,      -- pending / approved / rejected
            reviewer     TEXT,
            note         TEXT,
            decided_at   TEXT
        );
        CREATE TABLE IF NOT EXISTS audit_log (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            ts        TEXT NOT NULL,
            actor     TEXT NOT NULL,
            action    TEXT NOT NULL,
            report_id TEXT,
            details   TEXT
        );
    """)
    return conn


def log_event(actor: str, action: str, report_id: str | None = None, details: str = "") -> None:
    with _connect() as conn:
        conn.execute("INSERT INTO audit_log (ts, actor, action, report_id, details) VALUES (?,?,?,?,?)",
                     (now(), actor, action, report_id, details))


# ------------------------------------------------------------------ reports (EOC)
def send_to_eoc(report: dict) -> str:
    """Save an approved report for the EOC and return its report id.

    The report must contain the 6 agreed fields. Raises ValueError if a field is missing
    or if the report was not approved by a human.
    """
    missing = [k for k in REQUIRED if k not in report]
    if missing:
        raise ValueError(f"Report is missing fields: {', '.join(missing)}")
    if report.get("decision") != "approve":
        raise ValueError("Only reports approved by a human can be sent to the EOC")

    report_id = f"EOC-{datetime.now(TZ):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4].upper()}"
    region = report["region"]
    region_name = region.get("name") if isinstance(region, dict) else str(region)
    with _connect() as conn:
        conn.execute(
            "INSERT INTO reports (report_id, received_at, thread_id, region_name, risk_level, decision, reviewer, status, report_json) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (report_id, now(), report.get("thread_id"), region_name, normalize_risk_level(report["risk_level"]),
             report.get("decision"), report.get("reviewer"), "received",
             json.dumps(report, ensure_ascii=False, default=str)))
    log_event(report.get("reviewer") or "agent", "report_sent_to_eoc", report_id,
              f"{region_name}: {report['risk_level']}")
    return report_id


def _report_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["report"] = json.loads(d.pop("report_json"))
    return d


def list_reports(limit: int = 200) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM reports ORDER BY received_at DESC LIMIT ?", (limit,)).fetchall()
    return [_report_row(r) for r in rows]


def get_report(report_id: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    return _report_row(row) if row else None


def audit_log(limit: int = 300) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ approval requests (admin page)
def save_approval_request(thread_id: str, assessment: dict, approval_request: dict | None = None) -> None:
    """Called when the agent stops at interrupt(): stores what the admin must decide."""
    region = assessment.get("region", {})
    region_name = region.get("name") if isinstance(region, dict) else str(region)
    payload = {"assessment": assessment, "approval_request": approval_request or {}}
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO approvals (thread_id, requested_at, region_name, risk_level, request_json, status) "
            "VALUES (?,?,?,?,?, 'pending')",
            (thread_id, now(), region_name, normalize_risk_level(assessment.get("risk_level")),
             json.dumps(payload, ensure_ascii=False, default=str)))
    log_event("agent", "approval_requested", None, f"thread {thread_id}: {region_name}")


def list_pending() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM approvals WHERE status = 'pending' ORDER BY requested_at").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d.update(json.loads(d.pop("request_json")))
        out.append(d)
    return out


def record_decision(thread_id: str, decision: str, reviewer: str, note: str = "") -> None:
    """Admin decision. decision = 'approve' or 'reject'. A named reviewer is required, and a reason to reject."""
    if decision not in ("approve", "reject"):
        raise ValueError("decision must be 'approve' or 'reject'")
    if not (reviewer or "").strip():
        raise ValueError("A reviewer name is required")
    if decision == "reject" and not (note or "").strip():
        raise ValueError("A reason is required to reject")
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE approvals SET status = ?, reviewer = ?, note = ?, decided_at = ? WHERE thread_id = ? AND status = 'pending'",
            ("approved" if decision == "approve" else "rejected", reviewer.strip(), note.strip(), now(), thread_id))
        if cur.rowcount == 0:
            raise ValueError("No pending request with this thread id")
    log_event(reviewer.strip(), "approved" if decision == "approve" else "rejected", None,
              f"thread {thread_id}" + (f": {note.strip()}" if note.strip() else ""))