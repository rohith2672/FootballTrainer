import contextvars
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch, MagicMock

import pytest
import requests

from src.ingestion import api_client
from src.ingestion.api_client import get_matches, get_teams, _wait_for_rate_limit, _request_times, _RATE_LIMIT, _RATE_WINDOW


@pytest.fixture(autouse=True)
def _clean_client_state():
    """The limiter and caches are process-wide; a full limiter would really sleep."""
    _request_times.clear()
    api_client.clear_cache()
    yield
    _request_times.clear()
    api_client.clear_cache()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_response(status_code: int, json_body: dict, headers: dict | None = None):
    mock = MagicMock()
    mock.status_code = status_code
    mock.json.return_value = json_body
    mock.headers = headers or {}
    mock.raise_for_status = MagicMock()
    if status_code >= 400:
        mock.raise_for_status.side_effect = requests.HTTPError(response=mock)
    return mock


@pytest.fixture(autouse=True)
def _fresh_rate_limiter():
    """Each test starts with an empty window (otherwise ~10 calls in, a test sleeps 60s)."""
    _request_times.clear()
    yield
    _request_times.clear()


MATCHES_PAYLOAD = {
    "matches": [
        {
            "id": 1,
            "utcDate": "2023-08-12T14:00:00Z",
            "homeTeam": {"name": "Arsenal FC"},
            "awayTeam": {"name": "Nottingham Forest FC"},
            "score": {"fullTime": {"home": 2, "away": 1}},
        }
    ]
}

TEAMS_PAYLOAD = {
    "teams": [
        {"id": 57, "name": "Arsenal FC"},
        {"id": 61, "name": "Chelsea FC"},
    ]
}


# ---------------------------------------------------------------------------
# get_matches
# ---------------------------------------------------------------------------

class TestGetMatches:
    def test_returns_json_on_200(self):
        with patch("src.ingestion.api_client.requests.get") as mock_get:
            mock_get.return_value = _make_response(200, MATCHES_PAYLOAD)
            result = get_matches("PL", 2023)

        assert result == MATCHES_PAYLOAD
        call_args = mock_get.call_args
        assert "/competitions/PL/matches" in call_args.args[0]
        assert call_args.kwargs["params"] == {"season": 2023}

    def test_passes_auth_header(self):
        with patch("src.ingestion.api_client.requests.get") as mock_get:
            mock_get.return_value = _make_response(200, MATCHES_PAYLOAD)
            get_matches("PL", 2023)

        headers = mock_get.call_args.kwargs["headers"]
        assert "X-Auth-Token" in headers

    def test_raises_on_404(self):
        with patch("src.ingestion.api_client.requests.get") as mock_get:
            mock_get.return_value = _make_response(404, {"message": "not found"})
            with pytest.raises(requests.HTTPError):
                get_matches("XX", 2023)

    def test_retries_on_500(self):
        ok = _make_response(200, MATCHES_PAYLOAD)
        err = _make_response(500, {})
        with patch("src.ingestion.api_client.requests.get", side_effect=[err, ok]) as mock_get:
            with patch("src.ingestion.api_client.time.sleep"):
                result = get_matches("PL", 2023)

        assert result == MATCHES_PAYLOAD
        assert mock_get.call_count == 2

    def test_raises_after_all_retries_fail(self):
        err = _make_response(500, {})
        with patch("src.ingestion.api_client.requests.get", return_value=err):
            with patch("src.ingestion.api_client.time.sleep"):
                with pytest.raises((requests.HTTPError, RuntimeError)):
                    get_matches("PL", 2023)

    def test_retries_on_429_with_retry_after(self):
        rate_limited = _make_response(429, {}, headers={"Retry-After": "1"})
        ok = _make_response(200, MATCHES_PAYLOAD)
        with patch("src.ingestion.api_client.requests.get", side_effect=[rate_limited, ok]):
            with patch("src.ingestion.api_client.time.sleep") as mock_sleep:
                result = get_matches("PL", 2023)

        assert result == MATCHES_PAYLOAD
        mock_sleep.assert_called_with(1)


# ---------------------------------------------------------------------------
# get_teams
# ---------------------------------------------------------------------------

class TestGetTeams:
    def test_returns_json_on_200(self):
        with patch("src.ingestion.api_client.requests.get") as mock_get:
            mock_get.return_value = _make_response(200, TEAMS_PAYLOAD)
            result = get_teams("PL")

        assert result == TEAMS_PAYLOAD
        assert "/competitions/PL/teams" in mock_get.call_args.args[0]

    def test_no_season_param_sent(self):
        with patch("src.ingestion.api_client.requests.get") as mock_get:
            mock_get.return_value = _make_response(200, TEAMS_PAYLOAD)
            get_teams("PL")

        # get_teams should not pass a season param
        params = mock_get.call_args.kwargs.get("params")
        assert params is None or "season" not in (params or {})


# ---------------------------------------------------------------------------
# Rate limiter
# ---------------------------------------------------------------------------

class TestRateLimiter:
    def test_does_not_exceed_rate_limit(self):
        """Firing RATE_LIMIT+1 calls must trigger at least one sleep."""
        _request_times.clear()

        sleep_calls = []

        def fake_sleep(secs):
            sleep_calls.append(secs)
            _request_times.clear()          # as if the window had passed

        with patch("src.ingestion.api_client.time.sleep", side_effect=fake_sleep):
            with patch("src.ingestion.api_client.time.monotonic") as mock_mono:
                # all calls happen at t=0, so they stack up
                mock_mono.return_value = 0.0
                for _ in range(_RATE_LIMIT + 1):
                    _wait_for_rate_limit()

        assert len(sleep_calls) >= 1, "Rate limiter should have slept at least once"


# ---------------------------------------------------------------------------
# get_upcoming_matches / status filter
# ---------------------------------------------------------------------------

class TestUpcoming:
    def test_requests_scheduled_and_timed(self):
        from src.ingestion.api_client import get_upcoming_matches

        with patch("src.ingestion.api_client.requests.get") as mock_get:
            mock_get.return_value = _make_response(200, MATCHES_PAYLOAD)
            get_upcoming_matches("PL")

        assert mock_get.call_args.kwargs["params"] == {"status": "SCHEDULED,TIMED"}
        assert "/competitions/PL/matches" in mock_get.call_args.args[0]

    def test_get_matches_optional_status(self):
        with patch("src.ingestion.api_client.requests.get") as mock_get:
            mock_get.return_value = _make_response(200, MATCHES_PAYLOAD)
            get_matches("CL", 2024, status="FINISHED")

        assert mock_get.call_args.kwargs["params"] == {"season": 2024, "status": "FINISHED"}


# ---------------------------------------------------------------------------
# Waiting (jobs) versus failing fast (web requests)
# ---------------------------------------------------------------------------

class Clock:
    """Monotonic and wall clock that only sleeping moves; safe across threads."""

    def __init__(self):
        self.now = 1000.0
        self.slept = []
        self.lock_was_free = []
        self._guard = threading.Lock()

    def monotonic(self):
        return self.now

    def time(self):
        return 1_800_000_000 + self.now

    def sleep(self, seconds):
        assert seconds >= 0
        free = api_client._lock.acquire(timeout=5)
        if free:
            api_client._lock.release()
        with self._guard:
            self.lock_was_free.append(free)
            self.slept.append(seconds)
            self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(api_client, "time", c)
    return c


@pytest.fixture
def upstream(monkeypatch):
    get = MagicMock(return_value=_make_response(200, MATCHES_PAYLOAD))
    monkeypatch.setattr(api_client.requests, "get", get)
    return get


def fast(fn, *args):
    """Run ``fn`` the way a web request does."""
    def run():
        api_client.use_fail_fast()
        return fn(*args)
    return contextvars.copy_context().run(run)


@pytest.mark.parametrize("status", [429, 500])
def test_no_sleep_after_the_last_attempt(clock, upstream, status):
    upstream.return_value = _make_response(status, {}, {"Retry-After": "7"})
    # An exhausted 429 stays a RuntimeError: ingest_fdorg would swallow an HTTPError.
    with pytest.raises(RuntimeError if status == 429 else requests.HTTPError):
        get_matches("PL", 2023)
    assert upstream.call_count == 3
    assert clock.slept == ([7, 7] if status == 429 else [1, 2])


@pytest.mark.parametrize("value,expected", [
    ("5", 5), (" 0 ", 0), ("-5", 0), ("99999", 120),
    (None, 60), ("", 60), ("soon", 60), ("1.5", 60), ("Wed, 99 Foo 2026 00:00:00 GMT", 60),
    ("Fri, 15 Jan 2027 08:00:20 GMT", 21), ("Fri, 15 Jan 2027 08:00:20 -0000", 21),
    ("Fri, 15 Jan 2027 07:00:00 GMT", 0), ("Sat, 15 Jan 2028 08:00:00 GMT", 120),
])
def test_retry_after_forms(clock, value, expected):
    clock.now = 0.0                                    # wall clock: 2027-01-15 08:00:00 UTC
    assert api_client._retry_after_seconds(value) == expected


def test_limit_holds_under_concurrency_and_lock_is_free_while_sleeping(clock, monkeypatch):
    granted = []

    class Recorder(api_client.deque):
        def append(self, item):
            granted.append(item)
            super().append(item)

    monkeypatch.setattr(api_client, "_request_times", Recorder())
    with ThreadPoolExecutor(max_workers=25) as pool:
        for f in [pool.submit(_wait_for_rate_limit) for _ in range(25)]:
            f.result(timeout=20)
    assert len(granted) == 25
    assert all(b - a >= _RATE_WINDOW for a, b in zip(granted, granted[_RATE_LIMIT:]))
    assert clock.slept and all(clock.lock_was_free)


@pytest.mark.parametrize("status", [429, 503])
def test_fail_fast_makes_one_attempt_without_sleeping(clock, upstream, status):
    upstream.return_value = _make_response(status, {}, {"Retry-After": "60"})
    with pytest.raises((RuntimeError, requests.HTTPError)):
        fast(get_matches, "PL", 2023)
    assert upstream.call_count == 1 and clock.slept == []


def test_fail_fast_without_a_slot_raises_and_takes_none(clock, upstream):
    _request_times.extend([clock.now] * _RATE_LIMIT)
    with pytest.raises(api_client.UpstreamUnavailable):
        fast(api_client.get_upcoming_matches_cached, "PL")
    assert len(_request_times) == _RATE_LIMIT and clock.slept == [] and not upstream.called
    clock.now += _RATE_WINDOW                          # not remembered as a failed league
    assert fast(api_client.get_upcoming_matches_cached, "PL") == MATCHES_PAYLOAD


def test_fail_fast_does_not_leak_out_of_its_context(clock, upstream):
    fast(get_matches, "PL", 2023)
    _request_times.extend([clock.now] * _RATE_LIMIT)
    assert get_matches("PL", 2023) == MATCHES_PAYLOAD
    assert clock.slept == [60.0]


def test_failed_league_is_remembered_for_web_callers_only(clock, upstream):
    cached = api_client.get_upcoming_matches_cached
    upstream.return_value = _make_response(500, {})
    with pytest.raises(requests.HTTPError):
        fast(cached, "PL")
    clock.now += api_client.UPCOMING_FAILURE_TTL_SECONDS - 1
    with pytest.raises(api_client.UpstreamUnavailable):
        fast(cached, "PL")
    assert upstream.call_count == 1

    upstream.return_value = _make_response(200, MATCHES_PAYLOAD)
    fast(cached, "PD")                                 # other leagues are unaffected
    assert cached("PL") == MATCHES_PAYLOAD             # a job ignores it, and clears it
    assert fast(cached, "PL") == MATCHES_PAYLOAD
    assert upstream.call_count == 3


def test_failed_league_is_retried_after_the_ttl_and_jobs_record_nothing(clock, upstream):
    cached = api_client.get_upcoming_matches_cached
    upstream.return_value = _make_response(404, {})
    with pytest.raises(requests.HTTPError):
        cached("PL")                                   # patient failure: not recorded
    for _ in range(2):
        with pytest.raises(requests.HTTPError):
            fast(cached, "PL")
        clock.now += api_client.UPCOMING_FAILURE_TTL_SECONDS
    assert upstream.call_count == 3


def test_expired_payload_is_not_served_when_the_refetch_fails(clock, upstream):
    cached = api_client.get_upcoming_matches_cached
    fast(cached, "PL")
    clock.now += api_client.UPCOMING_TTL_SECONDS
    upstream.return_value = _make_response(500, {})
    with pytest.raises(requests.HTTPError):
        fast(cached, "PL")


def test_waiters_on_a_failing_league_share_the_one_request(clock, upstream):
    entered, release = threading.Event(), threading.Event()

    def slow(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        return _make_response(500, {})

    upstream.side_effect = slow
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(fast, api_client.get_upcoming_matches_cached, "PL") for _ in range(5)]
        assert entered.wait(10)
        release.set()
        assert all(f.exception(timeout=10) is not None for f in futures)
    assert upstream.call_count == 1
