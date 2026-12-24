"""src.jobs.daily failure handling: no network, no database."""
from unittest.mock import MagicMock

import pytest
import requests

from src import database
from src.api import history_cache, model_store, store
from src.ingestion import ingest, refresh as refresh_module
from src.jobs import daily, preflight
from tests.helpers_api import (  # noqa: F401  (fixtures)
    MODEL_VERSION,
    api_env,
    fx_payload,
    harness,
    make_history,
    soon,
)

A, B = "Arsenal FC", "Chelsea FC"
LEAGUES = ["PL", "PD", "SA", "BL1", "FL1", "CL"]


class Job:
    """What the patched refresh does, and what happened, in order."""

    def __init__(self, harness):
        self.api = harness
        self.events = []
        self.couk_errors = self.fdorg_errors = 0
        self.refresh_error = None
        self.on_refresh = lambda: None
        self.saved = None               # persist_predictions result; None = number of rows


@pytest.fixture
def job(harness, monkeypatch):  # noqa: F811
    j = Job(harness)
    harness.upstream["PL"] = fx_payload((101, A, B, soon(3), "TIMED"))
    monkeypatch.setenv("DATABASE_URL", "postgresql://owner:pw@db.example.test/app")

    def refresh():
        j.events.append("refresh")
        j.on_refresh()
        if j.refresh_error:
            raise j.refresh_error
        return {"season": 2026, "couk": {"errors": j.couk_errors}, "fdorg": {"errors": j.fdorg_errors}}

    monkeypatch.setattr(refresh_module, "refresh", refresh)

    load_history = store.load_history

    def history(db):
        j.events.append("history")
        return load_history(db)

    monkeypatch.setattr(store, "load_history", history)

    def persist(db, rows, model_version, now=None):
        j.events.append("persist")
        assert db is session.__enter__.return_value and now is not None
        harness.persisted.append((list(rows), model_version))
        return len(rows) if j.saved is None else j.saved

    monkeypatch.setattr(store, "persist_predictions", persist)
    session = MagicMock()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    return j


def test_success_refreshes_then_predicts_then_saves(job, caplog):
    with caplog.at_level("INFO"):
        assert daily.main() == 0
    assert job.events == ["refresh", "history", "persist"]
    (rows, version), = job.api.persisted
    assert [r["fixture_id"] for r in rows] == [101] and version == MODEL_VERSION
    assert "fixtures=1 predictable=1 saved=1" in caplog.text


def test_predictions_use_history_loaded_after_the_refresh(job):
    """A team that only the refresh brings in is predictable despite a warm cache."""
    full = job.api.history
    job.api.history = full[(full.home_team != B) & (full.away_team != B)]
    history_cache.get_history(None)

    def add_team():
        job.api.history = full

    job.on_refresh = add_team
    assert daily.main() == 0
    assert len(job.api.persisted[0][0]) == 1


@pytest.mark.parametrize("name", ["DATABASE_URL", "FOOTBALL_DATA_API_KEY"])
def test_missing_configuration_stops_before_any_work(job, monkeypatch, caplog, name):
    monkeypatch.setenv(name, "")        # not delenv: load_dotenv would read the real .env
    assert daily.main() == 1
    assert f"{name} is not set" in caplog.text
    assert job.events == [] and job.api.upstream_calls == []


def test_partial_refresh_errors_only_warn(job, caplog):
    job.couk_errors, job.fdorg_errors = 4, 5
    assert daily.main() == 0
    assert "couk refresh failed for 4 of 5 leagues" in caplog.text
    assert "fdorg refresh failed for 5 of 6 leagues" in caplog.text
    assert job.api.persisted


@pytest.mark.parametrize("source,count", [("couk", 5), ("fdorg", 6)])
def test_source_down_for_every_league_still_predicts_but_fails(job, caplog, source, count):
    setattr(job, f"{source}_errors", count)
    assert daily.main() == 1
    assert f"{source} refresh failed for every league" in caplog.text
    assert job.api.persisted


def test_refresh_raising_still_predicts_but_fails(job, caplog):
    history_cache.get_history(None)
    job.events.clear()
    job.refresh_error = RuntimeError("Failed to GET after 3 attempts")
    assert daily.main() == 1
    assert job.events == ["refresh", "history", "persist"]      # cache dropped here too
    assert "data refresh raised RuntimeError" in caplog.text


def test_model_not_ready_fails(job, monkeypatch, caplog):
    monkeypatch.setattr(model_store, "load_model_state",
                        lambda: model_store.ModelState(error="no such file"))
    assert daily.main() == 1
    assert "model not ready (no such file)" in caplog.text
    assert job.events == ["refresh"] and job.api.upstream_calls == []


def test_all_fixture_requests_failing_fails(job, caplog):
    job.api.upstream = {code: RuntimeError("down") for code in LEAGUES}
    assert daily.main() == 1
    assert "could not be fetched for any league" in caplog.text


def test_some_fixture_requests_failing_only_warns(job, caplog):
    job.api.upstream.update({code: RuntimeError("down") for code in LEAGUES[1:]})
    assert daily.main() == 0
    assert "No upcoming fixtures fetched for: PD, SA, BL1, FL1, CL" in caplog.text
    assert job.api.persisted


def test_no_upcoming_fixtures_is_success(job):
    job.api.upstream = {}
    assert daily.main() == 0
    assert job.api.persisted == []


def test_predictions_that_were_not_saved_fail(job, caplog):
    job.saved = 0           # store.persist_predictions swallows DB errors and returns 0
    assert daily.main() == 1
    assert "1 predictions could not be saved" in caplog.text


def test_database_error_while_predicting_fails(job, monkeypatch, caplog):
    def down(db):
        raise RuntimeError("no connection")

    monkeypatch.setattr(store, "load_history", down)
    assert daily.main() == 1
    assert "predictions raised RuntimeError" in caplog.text


def test_fixtures_without_any_prediction_fail(job, caplog):
    job.api.history = make_history().iloc[:0]       # e.g. an empty hosted database
    assert daily.main() == 1
    assert "none of the 1 upcoming fixtures could be predicted" in caplog.text
    assert job.api.persisted == []


def test_only_predictable_fixtures_before_kickoff_are_saved(job):
    job.api.upstream["PL"] = fx_payload(
        (1, A, B, soon(-1), "TIMED"), (2, A, B, soon(3), "TIMED"), (3, A, "Celtic FC", soon(3), "TIMED"))
    assert daily.main() == 0
    assert [r["fixture_id"] for r in job.api.persisted[0][0]] == [2]


def _real_refresh(monkeypatch, tmp_path, fdorg_error):
    def fail(error):
        def call(*args, **kwargs):
            raise error
        return call

    monkeypatch.setattr(ingest.csv_history, "download_season", fail(requests.ConnectionError("down")))
    monkeypatch.setattr(ingest, "get_matches", fail(fdorg_error))
    monkeypatch.setattr(ingest.time, "sleep", lambda s: None)
    return refresh_module.refresh(raw_dir=tmp_path, session=MagicMock())


def test_real_refresh_of_dead_sources_reaches_the_thresholds(monkeypatch, tmp_path):
    summary = _real_refresh(monkeypatch, tmp_path, requests.ConnectionError("down"))
    assert summary["couk"]["errors"] == len(ingest.DOMESTIC_LEAGUES) == 5
    assert summary["fdorg"]["errors"] == len(ingest.ALL_LEAGUES) == 6


def test_real_refresh_raises_when_rate_limit_retries_run_out(monkeypatch, tmp_path):
    """api_client gives up after three 429s with RuntimeError, which refresh() does not count."""
    with pytest.raises(RuntimeError):
        _real_refresh(monkeypatch, tmp_path, RuntimeError("Failed to GET"))


def test_logging_is_redacted(job, monkeypatch):
    called = []
    monkeypatch.setattr(preflight, "configure_logging", lambda: called.append(True))
    daily.main()
    assert called
