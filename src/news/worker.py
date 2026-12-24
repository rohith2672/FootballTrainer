"""Hourly worker: python -m src.news.worker (PostgreSQL, migrated schema).

``--once`` does a single check and exits, for external schedulers. It exits 0
when the feed was refreshed, was not due, or another worker holds the lock. A
failed download is also 0: ``refresh_due`` logs it and keeps the cached news.
"""
import argparse
from contextlib import contextmanager
import logging
import signal
import threading

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.news.service import refresh_due

logger = logging.getLogger(__name__)
LOCK_ID = 706641892173  # application-specific, PostgreSQL signed bigint


@contextmanager
def refresh_lock(connection):
    """Hold a session advisory lock on one connection across ORM commits."""
    acquired = connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_ID})
    connection.commit()
    try:
        yield bool(acquired)
    finally:
        if acquired:
            connection.rollback()
            connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK_ID})
            connection.commit()


def run_once(engine, now=None, **kwargs):
    with engine.connect() as connection:
        with refresh_lock(connection) as acquired:
            if not acquired:
                return False
            with Session(bind=connection) as db:
                return refresh_due(db, now, **kwargs)


def check_once(engine):
    """One ``run_once``; returns the process exit code."""
    from src.jobs.preflight import configure_logging
    configure_logging()     # redacts connection details: CI logs are public
    try:
        refreshed = run_once(engine)
    except Exception:
        logger.exception("News worker could not refresh")
        return 1
    logger.info("News check finished: %s",
                "refresh attempted" if refreshed else "not due, or another worker holds the lock")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Refresh the football news cache.")
    parser.add_argument("--once", action="store_true", help="check once and exit")
    args = parser.parse_args(argv)
    from src.database import engine
    if engine is None:
        raise SystemExit("DATABASE_URL is required for the news worker")
    if engine.dialect.name != "postgresql":
        raise SystemExit("The news worker requires PostgreSQL")
    if args.once:
        return check_once(engine)
    logging.basicConfig(level=logging.INFO)
    stopped = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stopped.set())
    while not stopped.is_set():
        try:
            run_once(engine)
        except Exception:
            logger.exception("News worker could not refresh; will retry")
        # Persisted next_check_at gates upstream calls to once per hour.
        # Short checks recover promptly from DB/migration startup delays.
        stopped.wait(30)


if __name__ == "__main__":
    raise SystemExit(main())
