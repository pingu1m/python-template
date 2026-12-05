"""Pytest fixtures: a fresh PostgreSQL schema per test, with every migration applied.

The tests that need it skip when `LEDGER_TEST_DATABASE_URL` is unset, so the gate needs no
database. CI's `store-integration` job (and `mutants`) start a Postgres service and set it, so
there they run. A skip in the gate is not a pass: the store laws hold for PostgreSQL only where
that job is green.
"""

import os
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Final

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

DATABASE_URL_VARIABLE: Final = "LEDGER_TEST_DATABASE_URL"
"""Where the store tests find a PostgreSQL server they may create schemas in."""

MIGRATIONS: Final = Path(__file__).parents[1] / "migrations"
"""The plain SQL migrations, applied in file-name order like any runner would."""


def apply_migrations(connection: psycopg.Connection[tuple[object, ...]]) -> None:
    """Run every migration file, oldest first, each in its own transaction."""
    for path in sorted(MIGRATIONS.glob("*.sql")):
        with connection.transaction():
            _ = connection.execute(path.read_bytes())


@pytest.fixture
def database_url() -> Generator[str]:
    """A connection string whose `search_path` is a new, migrated schema, dropped afterwards."""
    url = os.environ.get(DATABASE_URL_VARIABLE)
    if not url:
        pytest.skip(f"{DATABASE_URL_VARIABLE} is not set; CI's store-integration job sets it")
    schema = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as admin:
        _ = admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        scoped = make_conninfo(url, options=f"-csearch_path={schema}")
        try:
            with psycopg.connect(scoped, autocommit=True) as connection:
                apply_migrations(connection)
            yield scoped
        finally:
            _ = admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


@pytest.fixture
def connection(database_url: str) -> Generator[psycopg.Connection[tuple[object, ...]]]:
    """An autocommit connection to the test schema."""
    with psycopg.connect(database_url, autocommit=True) as opened:
        yield opened
