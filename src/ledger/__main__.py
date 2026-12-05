"""`python -m ledger`: the JSON-lines CLI, or `python -m ledger replay-check ...`."""

import sys

from ledger import cli, replay_check

if sys.argv[1:2] == ["replay-check"]:
    sys.exit(replay_check.main(sys.argv[2:]))
cli.main()
