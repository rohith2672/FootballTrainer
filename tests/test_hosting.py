"""Hosting support: /livez, history TTL setting, connection pre-ping, workflows."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from src import database
from src.api import history_cache, model_store, store
from src.api.main import app
from src.ingestion import api_client

ROOT = Path(__file__).resolve().parents[1]


def test_livez_needs_no_model_database_or_upstream(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("/livez must not touch dependencies")

    monkeypatch.setattr(model_store, "load_model_state",
                        lambda: model_store.ModelState(error="missing"))
    monkeypatch.setattr(database, "SessionLocal", None)
    monkeypatch.setattr(store, "ping_db", forbidden)
    monkeypatch.setattr(api_client, "_get", forbidden)
    with TestClient(app) as client:
        response = client.get("/livez")
    assert response.status_code == 200 and response.json() == {"status": "ok"}


@pytest.mark.parametrize("raw,expected", [("3600", 3600.0), (" 0.5 ", 0.5), ("", 300.0)])
def test_history_ttl_from_env(monkeypatch, caplog, raw, expected):
    monkeypatch.setenv("HISTORY_CACHE_TTL_SECONDS", raw)
    assert history_cache._ttl_from_env() == expected
    assert caplog.text == ""


@pytest.mark.parametrize("raw", ["abc", "nan", "inf", "-inf", "0", "-5"])
def test_unusable_history_ttl_warns_and_uses_default(monkeypatch, caplog, raw):
    monkeypatch.setenv("HISTORY_CACHE_TTL_SECONDS", raw)
    assert history_cache._ttl_from_env() == 300.0
    assert "HISTORY_CACHE_TTL_SECONDS" in caplog.text


def test_settings_reach_the_cache_and_the_engine():
    """Import-time wiring, checked in a fresh process (nothing connects)."""
    code = ("from src import database; from src.api import history_cache;"
            "print(history_cache.TTL_SECONDS, database.engine.pool._pre_ping)")
    env = {**os.environ, "HISTORY_CACHE_TTL_SECONDS": "1234",
           "DATABASE_URL": "postgresql://u:p@db.example.test/app"}
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=60)
    assert done.stdout.split() == ["1234.0", "True"], done.stderr


@pytest.mark.parametrize("name,cron,commands", [
    ("news", "7,37 * * * *", ["python -m src.jobs.preflight", "python -m src.news.worker --once"]),
    ("daily", "23 5 * * *", ["python -m src.jobs.preflight --api-key", "alembic upgrade head",
                             "python -m src.jobs.daily"]),
])
def test_workflow(name, cron, commands):
    text = (ROOT / ".github" / "workflows" / f"{name}.yml").read_text(encoding="utf-8")
    flow = yaml.safe_load(text)
    triggers = flow[True]                       # YAML 1.1 reads the key "on" as true
    assert triggers["schedule"] == [{"cron": cron}] and "workflow_dispatch" in triggers
    assert set(triggers) == {"schedule", "workflow_dispatch"}       # never on pull requests
    assert flow["permissions"] == {"contents": "read"}
    assert flow["concurrency"]["cancel-in-progress"] is False
    (job,) = flow["jobs"].values()
    assert job["timeout-minutes"] <= 30 and "env" not in flow and "env" not in job
    runs = [s["run"] for s in job["steps"] if "run" in s]
    assert runs == ["pip install -r requirements-serve.txt", *commands]
    assert not any("secrets." in r for r in runs)
    for step in job["steps"]:
        if step.get("run") in commands:
            assert step["env"]["DATABASE_URL"] == "${{ secrets.DATABASE_URL }}"
        else:
            assert "env" not in step
