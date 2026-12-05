"""The OpenAPI document as the contract states it: FastAPI's output without tool-specific parts.

Three things FastAPI and Pydantic add are not part of the contract, and the other backends don't
produce them, so they are removed or normalised here, once, for the served `/openapi.json` and for
`contracts/api/ledger.openapi.json` alike:

- schema `title` keys (the API's own title in `info` stays);
- FastAPI's default `422` validation response and its two schemas: the boundary answers a malformed
  request with `400` and an `ErrorBody` instead;
- whole numbers written as floats (`0.0`), which become integers (`0`).
"""

from typing import Final, cast

VALIDATION_SCHEMAS: Final = frozenset({"HTTPValidationError", "ValidationError"})
"""FastAPI's schemas for its default validation response, which this API never sends."""

DEFAULT_VALIDATION_REF: Final = "#/components/schemas/HTTPValidationError"
"""How a response points at FastAPI's default validation schema."""


def clean(document: dict[str, object]) -> dict[str, object]:
    """The contract form of FastAPI's OpenAPI document; see the module docstring."""
    return {key: value if key == "info" else _clean_value(value) for key, value in document.items()}


def _clean_value(node: object) -> object:
    if isinstance(node, dict):
        fields = cast("dict[str, object]", node)  # pragma: no mutate -- cast is a runtime no-op
        return {
            key: _clean_value(value)
            for key, value in fields.items()
            if not _is_tool_output(key, value)
        }
    if isinstance(node, list):
        items = cast("list[object]", node)  # pragma: no mutate -- cast is a runtime no-op
        return [_clean_value(value) for value in items]
    if isinstance(node, float) and node.is_integer():
        return int(node)
    return node


def _is_tool_output(key: str, value: object) -> bool:
    """Whether one entry of a JSON object is tool output rather than contract."""
    is_title = key == "title" and isinstance(value, str)
    is_default_validation = key == "422" and DEFAULT_VALIDATION_REF in str(value)
    return is_title or is_default_validation or key in VALIDATION_SCHEMAS
