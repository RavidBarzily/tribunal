"""Keeps the trials in a Neon Postgres database."""

import ssl
from typing import Any
from urllib.parse import unquote, urlsplit

import pg8000.native
from pg8000.exceptions import Error as PostgresError

from tribunal.secret_text import DATABASE_NAME, read_secret
from tribunal.trial_store import COMPLETE, DatabaseError, StoredTrial

TIMEOUT_SECONDS = 10
DEFAULT_PORT = 5432
CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS trials (
        run_id text PRIMARY KEY,
        status text NOT NULL,
        protocol text NOT NULL,
        budget text NOT NULL
    )
"""
SAVE_TRIAL = """
    INSERT INTO trials (run_id, status, protocol, budget)
    VALUES (:run_id, :status, :protocol, :budget)
"""
FIND_NEWEST = """
    SELECT run_id, status, protocol, budget FROM trials
    WHERE status = :status ORDER BY run_id DESC LIMIT 1
"""


class NeonDatabase:
    """Opens a new connection each time, because Neon closes idle ones."""

    def save(self, trial: StoredTrial) -> None:
        run_statement(
            SAVE_TRIAL,
            run_id=trial.run_id,
            status=trial.status,
            protocol=trial.protocol,
            budget=trial.budget,
        )

    def newest_complete(self) -> StoredTrial | None:
        rows = run_statement(FIND_NEWEST, status=COMPLETE)
        return StoredTrial(*rows[0]) if rows else None


def run_statement(statement: str, **values: str) -> list[Any]:
    """Run one statement and return its rows, or raise DatabaseError."""
    options = connection_options(read_secret(DATABASE_NAME))
    try:
        with pg8000.native.Connection(**options) as connection:
            connection.run(CREATE_TABLE)
            return connection.run(statement, **values) or []
    except (PostgresError, OSError) as error:
        raise DatabaseError(describe_error(error)) from error


def connection_options(address: str) -> dict[str, Any]:
    """Split the address into what pg8000 needs, or raise DatabaseError."""
    if address == "":
        raise DatabaseError(f"{DATABASE_NAME} is missing")
    try:
        parts = urlsplit(address)
        port = parts.port or DEFAULT_PORT
    except ValueError:
        # The original error is left out, because it can quote the address.
        raise DatabaseError(f"{DATABASE_NAME} is not a valid address") from None

    database = unquote(parts.path.removeprefix("/"))
    if not (parts.hostname and parts.username and parts.password and database):
        raise DatabaseError(f"{DATABASE_NAME} is not a complete address")

    # The options after "?" are not for pg8000. This context always requires TLS.
    return {
        "user": unquote(parts.username),
        "password": unquote(parts.password),
        "host": parts.hostname,
        "port": port,
        "database": database,
        "ssl_context": ssl.create_default_context(),
        "timeout": TIMEOUT_SECONDS,
    }


def describe_error(error: Exception) -> str:
    """Name the error without its text, which can hold the database host."""
    details = error.args[0] if error.args else None
    code = details.get("C") if isinstance(details, dict) else None
    name = type(error).__name__
    return name if code is None else f"{name} with Postgres code {code}"
