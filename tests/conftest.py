"""Shared test setup: tests never touch the real EOC database or the real audit log."""
import pytest

from simulation import eoc


@pytest.fixture(autouse=True)
def _isolated_files(tmp_path, monkeypatch):
    monkeypatch.setattr(eoc, "DB_PATH", tmp_path / "eoc_test.db")
    monkeypatch.chdir(tmp_path)  # the agent writes audit_log.jsonl in the working folder
