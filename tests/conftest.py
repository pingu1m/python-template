"""Hypothesis settings shared by every test.

Deadlines are off because shared CI runners pause at random and a slow example is not a bug. In CI
the search is derandomized, so a failure reproduces from the commit alone.
"""

import os

from hypothesis import settings

settings.register_profile("dev", deadline=None, print_blob=True)
settings.register_profile("ci", deadline=None, print_blob=True, derandomize=True, database=None)
settings.load_profile("ci" if os.environ.get("CI") else "dev")
