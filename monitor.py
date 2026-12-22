"""Automatic monitoring: the agent checks every monitored area by itself, every 30 minutes.

- Uses LIVE data only (never a test scenario).
- Routine scans use the agent's fixed plan, so they do not spend the language model's credit;
  the model is still used to write the alert when risk is found.
- If an area is at Elevated Risk, the agent stops and waits for a person, exactly as for a citizen's
  check. An area that already has a request waiting is skipped, so the admin is not flooded.
- Each result is saved (table `scans`), so the home map shows the latest state of every area,
  and a later scan shows whether the risk went up or down (the automatic re-check).

The loop runs in a background thread of the website, so it works while the site is awake.
Turn it off with the setting HYDRA_MONITOR=off.
"""
import os
import sqlite3
import threading
import time

from hydra_core.config import AREAS
from simulation import eoc

INTERVAL_S = 30 * 60
FIRST_DELAY_S = 60
_lock = threading.Lock()
_started = False


def _db():
    conn = sqlite3.connect(eoc.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS scans (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, area_id TEXT NOT NULL,
                        area_name TEXT, level TEXT NOT NULL, thread_id TEXT, waiting INTEGER DEFAULT 0)""")
    return conn


def latest_states() -> dict:
    """{area_id: "ELEVATED" | "NOT_ELEVATED" | "UNABLE"} from the newest scan of each area."""
    try:
        conn = _db()
        try:
            rows = conn.execute("SELECT area_id, level FROM scans WHERE id IN "
                                "(SELECT MAX(id) FROM scans GROUP BY area_id)").fetchall()
        finally:
            conn.close()
        return {r["area_id"]: r["level"] for r in rows}
    except Exception:
        return {}


def last_scan_time() -> str | None:
    try:
        conn = _db()
        try:
            row = conn.execute("SELECT MAX(ts) AS ts FROM scans").fetchone()
        finally:
            conn.close()
        return row["ts"] if row else None
    except Exception:
        return None


def scan_once() -> list[dict]:
    """Check every area once with live data. Returns one line per area."""
    import agent_bridge  # imported here: the agent loads only when a scan really runs
    if not agent_bridge.AGENT_CONNECTED:
        return []
    if not _lock.acquire(blocking=False):  # a scan is already running
        return []
    results = []
    try:
        waiting = {p["region_name"] for p in eoc.list_pending()}
        for area_id, area in AREAS.items():
            if area.name_en in waiting:
                results.append({"area": area.name_en, "skipped": "request already waiting"})
                continue
            region = {"name": area.name_en, "lat": area.site.lat, "lon": area.site.lon}
            try:
                out = agent_bridge.start(region, routine=True)
                level = eoc.normalize_risk_level(out["assessment"].get("risk_level"))
                waits = out.get("status") == "waiting_approval"
            except Exception as e:
                level, waits, out = "UNABLE", False, {"thread_id": "", "error": str(e)[:120]}
            conn = _db()
            try:
                conn.execute("INSERT INTO scans (ts, area_id, area_name, level, thread_id, waiting) VALUES (?,?,?,?,?,?)",
                             (eoc.now(), area_id, area.name_en, level, out.get("thread_id", ""), int(waits)))
                conn.commit()
            finally:
                conn.close()
            results.append({"area": area.name_en, "level": level, "waiting": waits})
        eoc.log_event("agent", "automatic_scan", None,
                      f"{len(AREAS)} areas: " + ", ".join(f"{r['area']}={r.get('level', 'skipped')}" for r in results))
    finally:
        _lock.release()
    return results


def _loop():
    time.sleep(FIRST_DELAY_S)
    while True:
        try:
            scan_once()
        except Exception:
            pass  # a failed scan must never stop the loop
        time.sleep(INTERVAL_S)


def ensure_started() -> bool:
    """Start the background loop once per server. Returns True if monitoring is on."""
    global _started
    if os.getenv("HYDRA_MONITOR", "on").lower() == "off":
        return False
    if not _started:
        _started = True
        threading.Thread(target=_loop, name="hydra-monitor", daemon=True).start()
    return True
