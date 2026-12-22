"""The agent's own log: every plan, tool call, assessment and decision.

Each entry is written twice:
1. to the EOC SQLite database (table agent_log), so it survives restarts and can be shown on the site;
2. to audit_log.jsonl, as before, for reading in a text editor.
A failure in either one never stops the agent.
"""
import json
import sqlite3
from contextvars import ContextVar
from datetime import datetime
from zoneinfo import ZoneInfo

# the run being logged; set by start_run / resume_run so every entry carries its thread id
current_thread: ContextVar[str] = ContextVar("current_thread", default="")
TZ = ZoneInfo("Asia/Amman")


def _db_write(ts: str, thread_id: str, event: str, details: str) -> None:
    from simulation import eoc  # imported here so this file stays usable on its own
    conn = sqlite3.connect(eoc.DB_PATH, timeout=10)
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS agent_log (
                            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, thread_id TEXT,
                            event TEXT NOT NULL, details TEXT)""")
        conn.execute("INSERT INTO agent_log (ts, thread_id, event, details) VALUES (?,?,?,?)",
                     (ts, thread_id, event, details))
        conn.commit()
    finally:
        conn.close()


def write_log(event, details):
    ts = datetime.now(TZ).isoformat(timespec="seconds")
    thread_id = current_thread.get()
    entry = {"time": ts, "thread_id": thread_id, "event": event, "details": details}
    text = json.dumps(details, ensure_ascii=False, default=str)
    try:
        _db_write(ts, thread_id, event, text)
    except Exception:
        pass
    try:
        with open("audit_log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    except Exception:
        pass


def read_log(thread_id: str | None = None, limit: int = 200) -> list[dict]:
    """Newest entries first, optionally for one run only."""
    try:
        from simulation import eoc
        conn = sqlite3.connect(eoc.DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            sql = "SELECT ts, thread_id, event, details FROM agent_log"
            args: tuple = ()
            if thread_id:
                sql, args = sql + " WHERE thread_id = ?", (thread_id,)
            rows = conn.execute(sql + " ORDER BY id DESC LIMIT ?", args + (limit,)).fetchall()
        finally:
            conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []


if __name__ == "__main__":
    write_log("test", {"msg": "hello"})
    print(read_log(limit=1))
