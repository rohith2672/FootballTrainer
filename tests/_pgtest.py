"""Isolated PostgreSQL fixture for ingestion tests.

Set TEST_DATABASE_URL to a throwaway database; every test gets its own fresh
schema (created from the SQLAlchemy models and dropped afterwards), so nothing
in the configured application database is touched.  Without the variable the
tests using ``db_session`` or ``isolated_schema`` are skipped.
"""

import os
import uuid
from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from src.models import Base
from src.db_url import sqlalchemy_url


@contextmanager
def isolated_schema():
    """Yield ``(url, schema)``: an empty throwaway schema and a URL whose search_path is only that."""
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set - skipping PostgreSQL integration tests")

    url = sqlalchemy_url(url)
    schema = f"t_{uuid.uuid4().hex[:12]}"
    admin = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        with admin.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    except OperationalError:
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not reachable")

    scoped = make_url(url).update_query_dict({"options": f"-csearch_path={schema}"})
    try:
        yield scoped.render_as_string(hide_password=False), schema
    finally:
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def db_session():
    with isolated_schema() as (url, _schema):
        engine = create_engine(url, connect_args={"connect_timeout": 5})
        session = sessionmaker(bind=engine)()
        try:
            Base.metadata.create_all(engine)
            yield session
        finally:
            session.close()
            engine.dispose()
