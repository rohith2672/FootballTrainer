"""Scheduled-job configuration checks and log redaction."""
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.jobs import preflight

ROOT = Path(__file__).resolve().parents[1]
GOOD = "postgresql://dbowner:s3cr%40tpw@ep-cool.example.test:5432/appdb?sslmode=require"
# An unescaped "@" or ":" in the password makes naive parsers quote pieces of it.
MALFORMED = [
    "SENTINELgarbage",
    "postgresql://owner:SENTINELa@SENTINELb:SENTINELc@host.test/db",
    "postgresql://owner:SENTINELa@SENTINELb@host.test/db",
    "mysql://owner:SENTINELa@host.test/db",
    "postgresql://owner:SENTINELa@/db",
    "postgresql://owner:SENTINELa@host.test/db\n",
]


@pytest.fixture(autouse=True)
def env(monkeypatch):
    # Set, never delete: load_dotenv would refill a missing variable from the real .env.
    monkeypatch.setenv("DATABASE_URL", GOOD)
    monkeypatch.setenv("FOOTBALL_DATA_API_KEY", "k3y-value")
    monkeypatch.setenv("GITHUB_ACTIONS", "false")


def test_valid_configuration():
    assert preflight.config_errors(need_api_key=True) == []


@pytest.mark.parametrize("blank", ["", "  \n"])
def test_blank_values_are_missing(monkeypatch, blank):
    monkeypatch.setenv("DATABASE_URL", blank)
    monkeypatch.setenv("FOOTBALL_DATA_API_KEY", blank)
    assert preflight.config_errors(need_api_key=False) == ["DATABASE_URL is not set"]
    assert preflight.config_errors(need_api_key=True) == [
        "DATABASE_URL is not set", "FOOTBALL_DATA_API_KEY is not set"]


@pytest.mark.parametrize("url", MALFORMED)
def test_malformed_url_rejected_without_quoting_it(monkeypatch, capsys, url):
    monkeypatch.setenv("DATABASE_URL", url)
    assert preflight.main([]) == 1
    out = "".join(capsys.readouterr())
    assert "not a valid PostgreSQL URL" in out and "SENTINEL" not in out


@pytest.mark.parametrize("key", ["SENTINEL\nx", "SENTINEL x", "SENTINEL\u00e9"])
def test_unusable_api_key_rejected_without_quoting_it(monkeypatch, capsys, key):
    monkeypatch.setenv("FOOTBALL_DATA_API_KEY", key)
    assert preflight.main(["--api-key"]) == 1
    assert "SENTINEL" not in "".join(capsys.readouterr())
    assert preflight.main([]) == 0         # the news workflow does not need the key


def test_masks_are_emitted_only_inside_actions(monkeypatch, capsys):
    assert preflight.main([]) == 0
    assert capsys.readouterr().out == "Configuration OK\n"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert preflight.main([]) == 0
    lines = capsys.readouterr().out.splitlines()
    for part in ("dbowner", "s3cr%2540tpw", "s3cr@tpw", "ep-cool.example.test"):
        assert f"::add-mask::{part}" in lines


def test_formatter_redacts_message_and_traceback():
    fmt = preflight.RedactingFormatter("%(message)s")
    try:
        raise RuntimeError(f"connect to ep-cool.example.test as dbowner s3cr@tpw; {GOOD}")
    except RuntimeError:
        record = logging.LogRecord("x", logging.ERROR, __file__, 1, "key %s",
                                   ("k3y-value",), sys.exc_info())
    text = fmt.format(record)
    assert "RuntimeError" in text and "key ***" in text
    for part in ("ep-cool", "dbowner", "s3cr", "k3y-value"):
        assert part not in text


@pytest.mark.parametrize("module", ["src.jobs.preflight", "src.jobs.daily"])
def test_processes_do_not_leak_a_malformed_url(module):
    """Real processes: src.database must not be imported before the URL is checked."""
    done = subprocess.run([sys.executable, "-m", module], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "DATABASE_URL": MALFORMED[1]}, timeout=60)
    out = done.stdout + done.stderr
    assert done.returncode == 1
    assert "not a valid PostgreSQL URL" in out and "SENTINEL" not in out
