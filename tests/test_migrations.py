"""Alembic migrations against PostgreSQL: up, down, up again, and no drift from the models.

Alembic runs in a subprocess because ``alembic/env.py`` reads DATABASE_URL (its
``load_dotenv`` never replaces a variable that is already set) and reconfigures
logging. The URL passed is TEST_DATABASE_URL restricted to a throwaway schema.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from src.models import Base, Team
from tests._pgtest import isolated_schema

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def empty_schema():
    with isolated_schema() as (url, schema):
        engine = create_engine(url, connect_args={"connect_timeout": 5})
        try:
            with engine.connect() as conn:  # migrations must not be able to land elsewhere
                assert conn.execute(text("SELECT current_schemas(false)")).scalar() == [schema]
            yield url, engine
        finally:
            engine.dispose()


def alembic(url, *args):
    done = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=ROOT,
                          env={**os.environ, "DATABASE_URL": url},
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr


def tables(engine):
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_upgrade_downgrade_upgrade_matches_the_models(empty_schema):
    url, engine = empty_schema
    alembic(url, "upgrade", "head")
    assert tables(engine) == set(Base.metadata.tables)
    alembic(url, "downgrade", "base")
    assert tables(engine) == set()
    alembic(url, "upgrade", "head")
    assert tables(engine) == set(Base.metadata.tables)

    with engine.connect() as conn:
        context = MigrationContext.configure(
            conn, opts={"compare_type": True, "compare_server_default": True})
        assert compare_metadata(context, Base.metadata) == []

    # Checked by name too: autogenerate may match an unnamed constraint by its columns.
    in_db = inspect(engine).get_unique_constraints("teams")
    assert [(c["name"], c["column_names"]) for c in in_db] == [("uq_teams_name", ["name"])]
    in_model = [c.name for c in Team.__table__.constraints if c.name and c.name.startswith("uq_")]
    assert in_model == ["uq_teams_name"]
