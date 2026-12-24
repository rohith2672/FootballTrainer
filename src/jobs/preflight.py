"""Configuration checks and log redaction for the scheduled jobs.

    python -m src.jobs.preflight             # DATABASE_URL
    python -m src.jobs.preflight --api-key   # DATABASE_URL and FOOTBALL_DATA_API_KEY

The repository is public, so its Actions logs are too. GitHub only masks a secret
as a whole string, while driver errors quote parts of it (host, user), and
``src.database`` parses DATABASE_URL at import, where a malformed value raises
errors that quote pieces of the password. So this module must not import
anything that imports ``src.database``, and its messages never contain values.
"""
import argparse
import logging
import os
from typing import List, Set
from urllib.parse import unquote

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

DB_VAR = "DATABASE_URL"
KEY_VAR = "FOOTBALL_DATA_API_KEY"
BAD_URL = (
    f"{DB_VAR} is not a valid PostgreSQL URL (expected postgresql://user:password@host/dbname; "
    "no spaces or line breaks, and special characters in the password percent-encoded)"
)


def _env(name: str) -> str:
    return (os.getenv(name) or "").strip()     # unset Actions secrets arrive as ""


def _valid_database_url(value: str) -> bool:
    try:
        url = make_url(value)
    except Exception:       # the exception text can quote parts of the URL
        return False
    host = url.host or ""
    return (
        url.drivername.split("+")[0] in ("postgres", "postgresql")
        and bool(host) and "@" not in host and not any(c.isspace() for c in value)
    )


def config_errors(*, need_api_key: bool) -> List[str]:
    """Problems with the environment (after loading ``.env``); never includes values."""
    load_dotenv()
    errors = []
    if not _env(DB_VAR):
        errors.append(f"{DB_VAR} is not set")
    elif not _valid_database_url(os.environ[DB_VAR]):
        errors.append(BAD_URL)
    if need_api_key:
        key = _env(KEY_VAR)
        if not key:
            errors.append(f"{KEY_VAR} is not set")
        elif not key.isascii() or not key.isprintable() or " " in key:
            # requests rejects such a header with an error that quotes the key
            errors.append(f"{KEY_VAR} contains whitespace or non-ASCII characters")
    return errors


def secret_values() -> List[str]:
    """Strings to keep out of logs, longest first: API key, database URL and its parts."""
    url = _env(DB_VAR)
    found: Set[str] = {url, _env(KEY_VAR)}
    userinfo, at, location = url.partition("://")[2].rpartition("@")
    if at:
        user, _, password = userinfo.partition(":")
        host = location.split("/")[0].split("?")[0].split(":")[0]
        found |= {user, unquote(user), password, unquote(password), host}
    return sorted(filter(None, found), key=len, reverse=True)


class RedactingFormatter(logging.Formatter):
    """Formats the whole record, traceback included, then removes ``secret_values``."""

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        for value in secret_values():
            text = text.replace(value, "***")
        return text


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingFormatter("%(asctime)s %(levelname)s %(name)s - %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check the scheduled jobs' configuration.")
    parser.add_argument("--api-key", action="store_true", help=f"also require {KEY_VAR}")
    args = parser.parse_args(argv)
    in_actions = os.getenv("GITHUB_ACTIONS") == "true"
    errors = config_errors(need_api_key=args.api_key)
    for error in errors:
        print(f"::error::{error}" if in_actions else error)
    if errors:
        return 1
    if in_actions:
        # Mask the parts for the rest of the job (alembic prints raw tracebacks).
        for value in secret_values():
            print("::add-mask::" + value.replace("%", "%25"))
    print("Configuration OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
