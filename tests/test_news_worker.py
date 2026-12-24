"""Command line of the news worker: --once exit codes and the default loop."""
from types import SimpleNamespace

import pytest

from src import database
from src.jobs import preflight
from src.news import worker


@pytest.fixture
def engine(monkeypatch):
    fake = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
    monkeypatch.setattr(database, "engine", fake)
    return fake


@pytest.fixture
def signals(monkeypatch):
    handlers = {}
    monkeypatch.setattr(worker.signal, "signal", lambda sig, fn: handlers.__setitem__(sig, fn))
    return handlers


@pytest.mark.parametrize("refreshed", [True, False])     # False: not due, or lock held
def test_once_runs_one_check_and_exits_zero(engine, signals, monkeypatch, refreshed):
    calls = []
    monkeypatch.setattr(worker, "run_once", lambda e: calls.append(e) or refreshed)
    assert worker.main(["--once"]) == 0
    assert calls == [engine] and signals == {}


def test_once_logs_and_exits_nonzero_when_the_check_raises(engine, signals, monkeypatch, caplog):
    def fail(_):
        raise RuntimeError("db down")

    monkeypatch.setattr(worker, "run_once", fail)
    assert worker.main(["--once"]) == 1
    assert "could not refresh" in caplog.text and "db down" in caplog.text


def test_once_uses_redacted_logging(engine, signals, monkeypatch):
    events = []
    monkeypatch.setattr(preflight, "configure_logging", lambda: events.append("logging"))
    monkeypatch.setattr(worker, "run_once", lambda e: events.append("check"))
    worker.main(["--once"])
    assert events == ["logging", "check"]


@pytest.mark.parametrize("fake", [None, SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))])
def test_once_needs_a_postgres_database(monkeypatch, fake):
    monkeypatch.setattr(database, "engine", fake)
    with pytest.raises(SystemExit) as exc:
        worker.main(["--once"])
    assert exc.value.code not in (None, 0)


def test_default_loops_every_30s_through_errors_until_signalled(engine, signals, monkeypatch):
    calls, waits = [], []

    class Event:
        stopped = False

        def is_set(self):
            return self.stopped

        def set(self):
            self.stopped = True

        def wait(self, seconds):
            waits.append(seconds)
            if len(waits) == 3:
                signals[worker.signal.SIGTERM]()

    def run_once(e):
        calls.append(e)
        if len(calls) == 1:
            raise RuntimeError("db starting")

    monkeypatch.setattr(worker, "threading", SimpleNamespace(Event=Event))
    monkeypatch.setattr(worker, "run_once", run_once)
    assert worker.main([]) is None
    assert calls == [engine] * 3 and waits == [30] * 3
    assert set(signals) == {worker.signal.SIGINT, worker.signal.SIGTERM}
