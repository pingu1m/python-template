"""Hypothesis settings shared by every test, and the PostgreSQL fixtures (`tests/postgres.py`).

Deadlines are off because shared CI runners pause at random and a slow example is not a bug. In CI
the search is derandomized, so a failure reproduces from the commit alone. This `ci` profile
replaces Hypothesis's built-in one, which matches it except that it suppresses the `too_slow` health
check; here a strategy that turns slow fails instead of quietly running fewer examples.
"""

import os

from hypothesis import settings

settings.register_profile("dev", deadline=None, print_blob=True)
settings.register_profile("ci", deadline=None, print_blob=True, derandomize=True, database=None)
IN_CI = bool(os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"))
"""Whether this run is in CI: most services set `CI`; GitHub Actions also sets `GITHUB_ACTIONS`."""

settings.load_profile("ci" if IN_CI else "dev")

pytest_plugins = ("tests.postgres",)
