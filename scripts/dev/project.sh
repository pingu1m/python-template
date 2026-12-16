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

# slow: the slow lane: the gate, CrossHair's search of the laws, then mutation testing of the
# source files changed since the release remote's main (since HEAD's parent where there is no
# remote, as on the build host).
slow() {
    local base
    base=$(git rev-parse -q --verify origin/main || git rev-parse -q --verify HEAD~1 || true)
    uv run --locked python -m tools.gate ci &&
        uv run --locked --group symbolic crosshair check --analysis_kind=asserts \
            --per_condition_timeout=30 --report_all tests/laws.py &&
        if [ -n "$base" ]; then
            uv run --locked --group mutation python -m tools.gate mutants "$base"
        else
            say "one commit only: no base to mutation-test against"
        fi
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
