"""Pytest fixtures: a fresh PostgreSQL schema per test, with every migration applied.

The tests that need it skip when `TEST_DATABASE_URL` is unset, so the gate needs no database.
CI's `store-integration` job (and `mutants`) start a Postgres service and set it, so there they
run. A skip in the gate is not a pass: the store laws hold for PostgreSQL only where that job is
green. So `store-integration` also sets `TEST_DATABASE_REQUIRED`: then a missing URL fails every
database test instead of skipping it, and the run fails unless at least one database test got its
schema. Neither name carries the package name, so renaming the package can't put them out of step.
"""

import os
import sys
import uuid
from collections.abc import Generator, Mapping
from pathlib import Path
from typing import Final

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

DATABASE_URL_VARIABLE: Final = "TEST_DATABASE_URL"
"""Where the store tests find a PostgreSQL server they may create schemas in."""

REQUIRED_VARIABLE: Final = "TEST_DATABASE_REQUIRED"
"""Set by a CI job that starts a database: there a skipped database test would be a false pass."""

MIGRATIONS: Final = Path(__file__).parents[1] / "migrations"
"""The plain SQL migrations, applied in file-name order like any runner would."""

schemas_created: list[str] = []
"""Every schema this session's `database_url` fixture created, for the required-run check."""


def apply_migrations(connection: psycopg.Connection[tuple[object, ...]]) -> None:
    """Run every migration file, oldest first, each in its own transaction."""
    for path in sorted(MIGRATIONS.glob("*.sql")):
        with connection.transaction():
            _ = connection.execute(path.read_bytes())


def database_required(environment: Mapping[str, str]) -> bool:
    """Whether this run must reach the database, as a CI job that starts one says."""
    return bool(environment.get(REQUIRED_VARIABLE))


def missing_url_problem(environment: Mapping[str, str]) -> str | None:
    """Why a database test must fail rather than skip, or None when it may skip."""
    if database_required(environment) and not environment.get(DATABASE_URL_VARIABLE):
        return f"{REQUIRED_VARIABLE} is set but {DATABASE_URL_VARIABLE} is not"
    return None


def required_run_problem(environment: Mapping[str, str], schemas: int) -> str | None:
    """Why a required run proves nothing about PostgreSQL, or None when it reached the database."""
    if database_required(environment) and schemas == 0:
        return f"{REQUIRED_VARIABLE} is set but no test reached the database"
    return None


def pytest_sessionfinish(session: pytest.Session) -> None:
    """Fail a required run in which no database test got as far as its schema.

    Collecting tests runs none (mutmut collects before it mutates), so a collection is never failed.
    """
    if session.config.getoption("collectonly") is True:
        return
    problem = required_run_problem(os.environ, len(schemas_created))
    if problem is not None:
        _ = sys.stderr.write(f"\n{problem}\n")
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture
def database_url() -> Generator[str]:
    """A connection string whose `search_path` is a new, migrated schema, dropped afterwards."""
    problem = missing_url_problem(os.environ)
    if problem is not None:
        pytest.fail(problem)
    url = os.environ.get(DATABASE_URL_VARIABLE)
    if not url:
        pytest.skip(f"{DATABASE_URL_VARIABLE} is not set; CI's store-integration job sets it")
    schema = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as admin:
        _ = admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        schemas_created.append(schema)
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
