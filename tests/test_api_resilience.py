"""Outages end to end: web requests fail fast, the daily job waits, DB errors are 503.

These use the real ``api_client._get`` (the harness replaces it) with
``requests.get`` and the clock faked.
"""
from unittest.mock import MagicMock
from urllib.parse import quote

import pytest
from sqlalchemy.exc import OperationalError

from src import database
from src.api import store
from src.features.columns import LEAGUES
from src.ingestion import api_client
from src.jobs import daily
from tests.helpers_api import (  # noqa: F401  (fixtures)
    api_env,
    client,
    db_override,
    fx_payload,
    harness,
    soon,
)
from tests.test_api_client import Clock, _make_response

A, B = "Arsenal FC", "Chelsea FC"
REAL_GET = api_client._get


@pytest.fixture
def clock(harness, monkeypatch):  # noqa: F811
    c = Clock()
    monkeypatch.setattr(api_client, "time", c)
    monkeypatch.setattr(api_client, "_get", REAL_GET)
    api_client._request_times.clear()
    yield c
    api_client._request_times.clear()


@pytest.fixture
def http(clock, monkeypatch):
    get = MagicMock(return_value=_make_response(429, {}, {"Retry-After": "60"}))
    monkeypatch.setattr(api_client.requests, "get", get)
    return get


def test_upcoming_fails_fast_when_upstream_is_rate_limited(client, clock, http):  # noqa: F811
    for _ in range(2):                                  # the second is answered from memory
        assert client.get("/upcoming").status_code == 503
    assert http.call_count == len(LEAGUES) and clock.slept == []


def test_team_profile_fails_fast_too(client, clock, http):  # noqa: F811
    resp = client.get(f"/teams/{quote(A)}")
    assert resp.status_code == 200 and resp.json()["next_fixture_status"] == "unavailable"
    assert http.call_count == 2 and clock.slept == []


def test_upcoming_without_free_slots_does_not_wait(client, clock, http):  # noqa: F811
    api_client._request_times.extend([clock.now] * 10)
    assert client.get("/upcoming").status_code == 503
    assert not http.called and clock.slept == []


def test_daily_predictions_wait_for_slots_used_by_the_refresh(clock, http, harness, monkeypatch):  # noqa: F811
    http.return_value = _make_response(200, fx_payload((101, A, B, soon(3), "TIMED")))
    monkeypatch.setattr(database, "SessionLocal", lambda: MagicMock())
    for code in LEAGUES:                                # what refresh() has just done
        api_client.get_matches(code, 2026)
    assert daily.store_predictions() == []
    assert http.call_count == 12                        # every league was fetched
    assert clock.slept and harness.persisted


@pytest.mark.parametrize("method,url,patched", [
    ("get", "/teams", "list_team_names"),
    ("get", "/track-record", "fetch_settled"),
    ("get", "/upcoming", "load_history"),
    ("post", "/predict", "load_history"),
])
def test_database_errors_are_a_generic_503(client, harness, monkeypatch, caplog, method, url, patched):  # noqa: F811
    def down(*args, **kwargs):
        raise OperationalError("SELECT secret_col FROM matches", {},
                               Exception("db.internal.example: password hunter2 rejected"))

    harness.upstream["PL"] = fx_payload((101, A, B, soon(3), "TIMED"))
    monkeypatch.setattr(store, patched, down)
    body = {"json": {"home_team": A, "away_team": B, "date": "2026-03-01"}} if method == "post" else {}
    resp = getattr(client, method)(url, **body)
    assert resp.status_code == 503
    assert resp.json() == {"detail": "Database unavailable"}
    assert "database error" in caplog.text


@pytest.mark.parametrize("db_status", ["down", "unconfigured"])
def test_health_is_degraded_not_503_without_a_database(client, harness, db_status):  # noqa: F811
    harness.db_status = db_status
    resp = client.get("/health")
    assert resp.status_code == 200
    assert (resp.json()["status"], resp.json()["db"]) == ("degraded", db_status)
