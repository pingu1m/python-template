# shellcheck shell=bash
# What the dev-flow commands (scripts/dev/, docs/dev-flow.md) need to know about this project:
# its gate, its slow lane, its roles and how each is built and started. The rest of scripts/dev is
# the same in every project made from Felipe's templates; this file is the project's own.

# Tools `just test` checks for before it starts (git and gitleaks are always checked). Every other
# tool the gate runs comes from the locked environment that `uv run --locked` syncs.
GATE_TOOLS="uv"

# Migration files named before ids became the UTC minute they were written; every newer file is
# YYYYMMDDHHMM_name.sql (scripts/dev/migrations-check).
MIGRATIONS_LEGACY="0001_events.sql"

# The roles a machine can run. server: the bank-account HTTP service (src/ledger/http, run by
# uvicorn).
ROLES_AVAILABLE="server"

# lint_fast: format and lint checks that run nothing of the project: ruff, typos, the gate's tidy.
lint_fast() {
    uv run --locked --quiet ruff format --check . &&
        uv run --locked --quiet ruff check . &&
        uv run --locked --quiet typos &&
        uv run --locked --quiet python -m tools.gate tidy
}

# gate: every check and every fast test (`python -m tools.gate ci`, what CI runs in a gated project).
gate() { uv run --locked python -m tools.gate ci; }

# gate_quick: what `just test` runs when the commit that passed was only rebased over files it does
# not touch: format, lint, typos, tidy, and the types still check.
gate_quick() { lint_fast && uv run --locked --quiet basedpyright; }

# The code a second system has to pass again (`just release`): anything else is covered by this
# machine's gate, and the slow lane runs the whole gate on the build host.
OS_CODE_PATHS="pyproject.toml uv.lock uv.toml .python-version Dockerfile scripts/dev/*"
OS_CODE_MARKER='sys\.platform|os\.name|platform\.(system|machine)|import (fcntl|msvcrt|resource|termios|pwd|grp)|signal\.SIG'

# The Postgres the store tests and mutants run against when TEST_DATABASE_URL names none: CI's.
DEV_FLOW_POSTGRES_IMAGE=${DEV_FLOW_POSTGRES_IMAGE:-postgres:18-alpine}

# The slow lane (`just test-slow`, after a change lands): every leg runs and is reported. What a
# leg finds is fixed forward. The Lean leg runs where the model is (`formal_model`).
SLOW_LEGS="gate crosshair mutants"
[ ! -d verification/lean-model ] || SLOW_LEGS="$SLOW_LEGS lean"
slow_leg() { "slow_$1"; }
slow_gate() { uv run --locked python -m tools.gate ci; }
# A long search of the laws for counterexamples.
slow_crosshair() {
    uv run --locked --group symbolic crosshair check --analysis_kind=asserts \
        --per_condition_timeout=30 --report_all tests/laws.py
}
# Mutation testing of the source files changed since the last passing slow run, of all of them when
# there is none. Code only database tests reach needs a Postgres: TEST_DATABASE_URL, else a
# throwaway one.
slow_mutants() {
    with_postgres TEST_DATABASE_URL \
        uv run --locked --group mutation python -m tools.gate mutants ${SLOW_BASE:+"$SLOW_BASE"}
}
slow_lean() {
    (cd verification/lean-model && lake build && ../check-axioms.sh AxiomCheck.lean) &&
        verification/spec-mutants.sh &&
        LEDGER_LEAN_ORACLE="$ROOT/verification/lean-model/.lake/build/bin/ledger-oracle" \
            uv run --locked pytest -q tests/core/test_lean_oracle.py
}

default_port() { printf '18082\n'; }
default_data_dir() { printf '\n'; }

# health_url ROLE PORT: what answers 2xx when the role is up (an account nobody opened reads as
# `unopened`, in memory too).
health_url() { printf 'http://127.0.0.1:%s/accounts/health-probe\n' "$2"; }

# version_url_of ROLE PORT: `GET /version` names the commit the service runs (LEDGER_COMMIT, from
# deploy's RELEASE_COMMIT); `just host init` writes it as version_url, so a deploy is healthy only
# when the commit it built is the one answering.
version_url_of() { printf 'http://127.0.0.1:%s/version\n' "$2"; }

# build_role ROLE SOURCE OUT: install the exported tag in SOURCE, with its locked runtime
# dependencies only (no dev tools, not editable), into a virtual environment in the release folder
# OUT. The environment runs without the source tree; uv's cache makes a rebuild quick.
build_role() {
    (cd "$2" && UV_PROJECT_ENVIRONMENT="$3/venv" uv sync --locked --no-dev --no-editable --quiet)
}

# start_command ROLE PORT DATA_DIR: the command line that runs ROLE from its release folder.
# Without LEDGER_DATABASE_URL (a cofre key) the service keeps events in memory. The venv's scripts
# name the folder it was built in, so python runs uvicorn as a module; it writes no bytecode, so
# the release keeps matching its SHA256SUMS.
start_command() {
    printf 'env PYTHONDONTWRITEBYTECODE=1 LEDGER_COMMIT="$RELEASE_COMMIT" LEDGER_TAG="$RELEASE_TAG" ./venv/bin/python -m uvicorn --factory ledger.http.app:app_from_environment --host 127.0.0.1 --port %s\n' "$2"
}

# The compose runtime: the Dockerfile's image (uvicorn on 0.0.0.0:8000), told its commit and tag.
image_build() { docker build --quiet --tag "$3" "$2" >/dev/null; }
container_port() { printf '8000\n'; }
container_env() { printf 'LEDGER_COMMIT=%s\nLEDGER_TAG=%s\n' "$RELEASE_COMMIT" "$RELEASE_TAG"; }
