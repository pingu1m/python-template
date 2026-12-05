"""The HTTP shell: FastAPI over the same `handle` as the CLI, and the generated API contract.

`app` builds the application and maps outcomes to statuses and stable codes; `schemas` holds the
request and response bodies; `openapi` writes and checks `contracts/api/ledger.openapi.json`.
"""
