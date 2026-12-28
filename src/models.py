from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from src.database import Base


def _default_match_day(context):
    """ORM-insert fallback: UTC day of `date` when match_day is not given."""
    return context.get_current_parameters()["date"].date()


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("name", name="uq_teams_name"),)

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    league = Column(String, nullable=False)


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        # Natural key shared by football-data.org and football-data.co.uk rows.
        UniqueConstraint(
            "league", "match_day", "home_team", "away_team", name="uq_matches_natural_key"
        ),
        UniqueConstraint("provider_id", name="uq_matches_provider_id"),
    )

    # Surrogate key (BIGSERIAL). Pre-existing rows keep their old id, which was
    # the football-data.org match id; that value is also copied to provider_id.
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    # football-data.org match id; NULL for football-data.co.uk-only rows.
    provider_id = Column(BigInteger, nullable=True)
    date = Column(DateTime, nullable=False)  # naive UTC; midnight when kickoff is unknown
    kickoff = Column(DateTime, nullable=True)  # naive UTC, only when a real time is known
    match_day = Column(Date, nullable=False, default=_default_match_day)  # UTC calendar day of `date`
    home_team = Column(String, nullable=False)
    away_team = Column(String, nullable=False)
    home_goals = Column(Integer)
    away_goals = Column(Integer)
    result = Column(String(1))  # H / D / A
    season = Column(Integer, nullable=False)  # season start year (July 1 rollover)
    league = Column(String, nullable=False)

    home_shots = Column(Integer, nullable=True)
    away_shots = Column(Integer, nullable=True)
    home_shots_on_target = Column(Integer, nullable=True)
    away_shots_on_target = Column(Integer, nullable=True)

    # Decimal 1X2 odds; odds_source names the bookmaker/market column chain used
    # (e.g. "pinnacle_close"), see src/ingestion/csv_history.py ODDS_CHAIN.
    odds_home = Column(Float, nullable=True)
    odds_draw = Column(Float, nullable=True)
    odds_away = Column(Float, nullable=True)
    odds_source = Column(String, nullable=True)

    source = Column(String, nullable=False, default="fdorg", server_default="fdorg")  # fdorg | couk


class Prediction(Base):
    """A model prediction stored before kickoff (basis of the live track record).

    One row per (fixture natural key, model_version); re-predicting before
    kickoff overwrites the probabilities, so the stored row is the latest
    pre-kickoff prediction. Rows are never touched once kickoff has passed.
    Timestamps are naive UTC (set from Python, not server defaults).
    """

    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint(
            "league", "match_day", "home_team", "away_team", "model_version",
            name="uq_predictions_fixture_model",
        ),
        Index("ix_predictions_kickoff", "kickoff"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    fixture_id = Column(BigInteger, nullable=True)  # football-data.org match id
    league = Column(String, nullable=False)
    match_day = Column(Date, nullable=False)        # UTC calendar day of kickoff
    home_team = Column(String, nullable=False)
    away_team = Column(String, nullable=False)
    kickoff = Column(DateTime, nullable=False)      # naive UTC
    model_version = Column(String, nullable=False)
    home_win = Column(Float, nullable=False)
    draw = Column(Float, nullable=False)
    away_win = Column(Float, nullable=False)
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)


class NewsArticle(Base):
    """Short-lived publisher headline cache; never used as model features."""

    __tablename__ = "news_articles"
    __table_args__ = (
        UniqueConstraint("source", "url", name="uq_news_source_url"),
        Index("ix_news_published_at", "published_at"),
    )

    id = Column(String(64), primary_key=True)
    source = Column(String(40), nullable=False)
    provider_id = Column(String, nullable=False)
    title = Column(String, nullable=False)
    url = Column(String, nullable=False)
    publisher = Column(String(80), nullable=False)
    published_at = Column(DateTime, nullable=True)
    fetched_at = Column(DateTime, nullable=False)


class NewsFeedState(Base):
    """Refresh metadata persists even when a successful feed contains no items."""

    __tablename__ = "news_feed_states"

    source = Column(String(40), primary_key=True)
    etag = Column(String, nullable=True)
    last_modified = Column(String, nullable=True)
    last_attempt_at = Column(DateTime, nullable=True)
    last_success_at = Column(DateTime, nullable=True)
    next_check_at = Column(DateTime, nullable=True)
