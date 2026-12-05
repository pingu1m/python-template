# contracts/events/

The golden event corpus: stored events, exactly as a store keeps them, that every later version of
the core must still read. Shared in format and content with the sibling templates.

- `ledger/v1/*.json`: one stream each, with every event's `stream_version`, `event_type`,
  `event_version` and weak-schema `payload`.
- `ledger/v1/expected-state.json`: for each corpus file, the state its events replay to (status,
  balance, applied command ids) and the account summary they project to.

Files here are **append-only**. `tools/tidy.py` fails the gate when a corpus file is modified or
deleted; `expected-state.json` may only gain keys. A new event version adds a new file (or a new
`v2/` folder) and a new case in `src/ledger/core/upcast.py`, never an edit here.

Checked by `tests/shell/test_corpus.py` (the gate) and by
`uv run python -m ledger replay-check contracts/events/ledger/v1` (also in the gate).
