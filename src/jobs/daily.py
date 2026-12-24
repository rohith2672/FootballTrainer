"""Daily job: refresh match data, then store predictions for upcoming fixtures.

    python -m src.jobs.daily

Exits non-zero when anything needs attention (the reasons are the last log
line). A failed refresh does not stop predictions from existing history. Only a
total failure of a source or of the fixture feed fails the job; failures of
single leagues are warnings.

Project modules are imported inside the functions, after the configuration
check: importing ``src.database`` parses DATABASE_URL (see ``preflight``).
"""
import logging
from typing import List

from src.jobs import preflight

logger = logging.getLogger("src.jobs.daily")


def refresh_data() -> List[str]:
    """Run the data refresh; returns the problems that must fail the job."""
    from src.ingestion.ingest import ALL_LEAGUES, DOMESTIC_LEAGUES
    from src.ingestion.refresh import refresh

    summary = refresh()
    problems = []
    # refresh() fetches one season, so each source counts at most one error per league.
    for source, leagues in (("couk", DOMESTIC_LEAGUES), ("fdorg", ALL_LEAGUES)):
        errors = summary[source]["errors"]
        if errors >= len(leagues):
            problems.append(f"{source} refresh failed for every league")
        elif errors:
            logger.warning("%s refresh failed for %d of %d leagues", source, errors, len(leagues))
    return problems


def store_predictions() -> List[str]:
    """Predict upcoming fixtures and save them; returns the problems that must fail the job."""
    from src import database
    from src.api import history_cache, model_store, store, upcoming
    from src.features.columns import LEAGUES

    state = model_store.load_model_state()
    if not state.ready:
        return [f"model not ready ({state.error})"]

    history_cache.invalidate()      # use the rows the refresh just wrote
    with database.SessionLocal() as db:
        # predict_upcoming(persist=True) hides whether anything was saved, so
        # persist here with the same filter and check the returned count.
        results, failed = upcoming.predict_upcoming(state, db, LEAGUES, persist=False)
        if len(failed) == len(LEAGUES):
            return ["upcoming fixtures could not be fetched for any league"]
        if failed:
            logger.warning("No upcoming fixtures fetched for: %s", ", ".join(failed))

        now = store.utcnow()
        pending = [r for r in results if now < r["kickoff"]]
        to_store = [r for r in pending if r["prediction_available"]]
        # One all-or-nothing statement: 0 means it failed and was rolled back. (The
        # count can be below len(to_store) because duplicate fixtures are merged.)
        saved = store.persist_predictions(db, to_store, state.version, now) if to_store else 0

    logger.info("Predictions: fixtures=%d predictable=%d saved=%d model=%s",
                len(pending), len(to_store), saved, state.version)
    if pending and not to_store:
        return [f"none of the {len(pending)} upcoming fixtures could be predicted"]
    if to_store and not saved:
        return [f"{len(to_store)} predictions could not be saved"]
    return []


def main() -> int:
    preflight.configure_logging()
    errors = preflight.config_errors(need_api_key=True)
    if errors:
        logger.error("Daily job not started: %s", "; ".join(errors))
        return 1

    problems: List[str] = []
    for name, step in (("data refresh", refresh_data), ("predictions", store_predictions)):
        try:
            problems += step()
        except Exception as exc:
            logger.exception("Daily job: %s failed", name)
            problems.append(f"{name} raised {type(exc).__name__}")
    if problems:
        logger.error("Daily job finished with problems: %s", "; ".join(problems))
        return 1
    logger.info("Daily job finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
