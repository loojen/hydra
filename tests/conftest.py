"""Shared test setup: tests never touch the real EOC database or the real audit log."""
import os
import tempfile

import pytest

# the agent keeps paused runs in a SQLite file: use a throw-away one for tests (set before the agent loads)
os.environ.setdefault("HYDRA_AGENT_DB", os.path.join(tempfile.mkdtemp(), "agent_state_test.db"))

from simulation import eoc


@pytest.fixture(autouse=True)
def _isolated_files(tmp_path, monkeypatch):
    monkeypatch.setattr(eoc, "DB_PATH", tmp_path / "eoc_test.db")
    monkeypatch.chdir(tmp_path)  # the agent writes audit_log.jsonl in the working folder
