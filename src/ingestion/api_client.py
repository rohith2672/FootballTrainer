import datetime as dt
import os
import time
import threading
from collections import deque
from contextvars import ContextVar
from email.utils import parsedate_to_datetime

import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://api.football-data.org/v4"

# v4 accepts a comma-separated status filter; fixtures with a confirmed kickoff
# are TIMED, not SCHEDULED, so both are needed.
UPCOMING_STATUSES = "SCHEDULED,TIMED"

# Rate limiter: free tier allows 10 requests per 60 seconds
_RATE_LIMIT = 10
_RATE_WINDOW = 60.0
_request_times: deque = deque()
_lock = threading.Lock()

# Used when a 429 has no usable Retry-After, and the most we ever wait for one.
_DEFAULT_RETRY_AFTER = 60
_MAX_RETRY_AFTER = 120

# Jobs wait and retry (the default). A web request must answer quickly, so the
# API calls use_fail_fast() at the start of each request; the setting lives and
# dies with that request's context. Worker threads need a copied context.
_fail_fast: ContextVar[bool] = ContextVar("api_client_fail_fast", default=False)


class UpstreamUnavailable(RuntimeError):
    """A fail-fast request was given up without calling football-data.org."""


def use_fail_fast() -> None:
    """Never sleep in the current context: one attempt, and only if a slot is free."""
    _fail_fast.set(True)


def get_api_key() -> str:
    """The football-data.org token, read from the environment at call time."""
    return os.getenv("FOOTBALL_DATA_API_KEY", "").strip()


def _wait_for_rate_limit() -> None:
    """Take one of the 10 slots per minute, waiting for it unless failing fast.

    The slot is recorded under the lock at the moment it is granted; waiting
    happens outside the lock, so waiters never block other callers.
    """
    while True:
        with _lock:
            now = time.monotonic()
            while _request_times and now - _request_times[0] >= _RATE_WINDOW:
                _request_times.popleft()
            if len(_request_times) < _RATE_LIMIT:
                _request_times.append(now)
                return
            wait = _RATE_WINDOW - (now - _request_times[0])
        if _fail_fast.get():
            raise UpstreamUnavailable("Local request limit reached; not waiting for a slot")
        time.sleep(max(wait, 0.01))


def _retry_after_seconds(value: str | None) -> int:
    """Seconds to wait for a Retry-After header (delta-seconds or HTTP-date)."""
    text = (value or "").strip()
    try:
        seconds = int(text)
    except ValueError:
        try:
            when = parsedate_to_datetime(text)
            if when.tzinfo is None:
                when = when.replace(tzinfo=dt.timezone.utc)
            seconds = int(when.timestamp() - time.time()) + 1       # round up
        except (TypeError, ValueError, OverflowError, IndexError):
            seconds = _DEFAULT_RETRY_AFTER
    return min(max(seconds, 0), _MAX_RETRY_AFTER)


def _get(path: str, params: dict | None = None, retries: int = 3) -> dict:
    url = f"{BASE_URL}{path}"
    headers = {"X-Auth-Token": get_api_key()}
    if _fail_fast.get():
        retries = 1

    for attempt in range(retries):
        _wait_for_rate_limit()
        response = requests.get(url, headers=headers, params=params, timeout=10)

        if response.status_code == 200:
            return response.json()

        last = attempt == retries - 1
        if response.status_code == 429:
            # server-side rate limit hit — back off and retry
            if not last:
                time.sleep(_retry_after_seconds(response.headers.get("Retry-After")))
            continue

        if response.status_code >= 500 and not last:
            time.sleep(2 ** attempt)
            continue

        response.raise_for_status()

    raise RuntimeError(f"Failed to GET {url} after {retries} attempts")


def get_matches(league_code: str, season: int, status: str | None = None) -> dict:
    """Fetch all matches for a competition and season (optionally one status filter)."""
    params: dict = {"season": season}
    if status:
        params["status"] = status
    return _get(f"/competitions/{league_code}/matches", params=params)


def get_teams(league_code: str, season: int | None = None) -> dict:
    """Fetch all teams for a competition."""
    params = {"season": season} if season is not None else None
    return _get(f"/competitions/{league_code}/teams", params=params)


def get_upcoming_matches(league_code: str) -> dict:
    """Fetch upcoming matches (SCHEDULED = date TBC, TIMED = kickoff time set)."""
    return _get(
        f"/competitions/{league_code}/matches", params={"status": UPCOMING_STATUSES}
    )


# ---------------------------------------------------------------------------
# Upcoming-fixture cache (the API fans out to 6 leagues per request; the free
# tier allows 10 requests/minute, so successful responses are reused for a while).
# ---------------------------------------------------------------------------
UPCOMING_TTL_SECONDS = 600.0
UPCOMING_FAILURE_TTL_SECONDS = 30.0   # fail-fast callers do not refetch a failed league sooner
_upcoming_cache: dict = {}            # league -> (monotonic fetched_at, payload)
_upcoming_failures: dict = {}         # league -> monotonic time of the last failed fetch
_cache_lock = threading.Lock()        # guards the dicts
_league_locks: dict = {}              # league -> Lock (one in-flight fetch per league)


def get_upcoming_matches_cached(league_code: str, ttl: float | None = None) -> dict:
    """``get_upcoming_matches`` with an in-memory TTL cache (thread-safe).

    Only successful responses are cached; exceptions propagate, and an expired
    payload is never served. Concurrent callers for the same league share one
    fetch. Fail-fast callers also remember a failed fetch for
    ``UPCOMING_FAILURE_TTL_SECONDS``; patient callers neither read nor write that.
    """
    ttl = UPCOMING_TTL_SECONDS if ttl is None else ttl
    fail_fast = _fail_fast.get()

    def fresh():
        entry = _upcoming_cache.get(league_code)
        if entry is not None and time.monotonic() - entry[0] < ttl:
            return entry[1]
        failed_at = _upcoming_failures.get(league_code) if fail_fast else None
        if failed_at is not None and time.monotonic() - failed_at < UPCOMING_FAILURE_TTL_SECONDS:
            raise UpstreamUnavailable(f"{league_code} failed moments ago; not retrying yet")
        return None

    with _cache_lock:
        hit = fresh()
        if hit is not None:
            return hit
        league_lock = _league_locks.setdefault(league_code, threading.Lock())

    with league_lock:
        with _cache_lock:
            hit = fresh()
        if hit is not None:
            return hit
        try:
            payload = get_upcoming_matches(league_code)
        except UpstreamUnavailable:
            raise                       # nothing was sent, so there is nothing to spare
        except Exception:
            if fail_fast:
                with _cache_lock:
                    _upcoming_failures[league_code] = time.monotonic()
            raise
        with _cache_lock:
            _upcoming_failures.pop(league_code, None)
            _upcoming_cache[league_code] = (time.monotonic(), payload)
        return payload


def clear_cache() -> None:
    """Drop all cached upstream responses (used by tests)."""
    with _cache_lock:
        _upcoming_cache.clear()
        _upcoming_failures.clear()
