"""The HTTP API's request and response bodies: the trust boundary for the service.

Pydantic parses every body in strict mode, so strings for numbers, floats, booleans, unknown fields
and amounts outside `0..=2^64 - 1` are refused with `invalid-request` before the core sees them.
The schemas are the contract `contracts/api/ledger.openapi.json` is generated from.
"""

from typing import Annotated, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.json_schema import SkipJsonSchema

from ledger.core import MAX_MINOR_UNITS

type Unsigned64 = Annotated[int, Field(ge=0)]
"""A whole number from 0 to 2^64 - 1: Rust's `u64`. The schema states the lower bound; requests
check the upper one (`CommandRequest`), so every backend agrees on the range."""

type CommandName = Literal["open", "deposit", "withdraw", "close"]
"""What a command asks the account to do."""

type AccountStatus = Literal["unopened", "open", "closed"]
"""Where the account is in its life."""

_STRICT = ConfigDict(strict=True, extra="forbid", frozen=True)
"""Every body: strict types, no unknown fields, immutable once parsed."""


class CommandRequest(BaseModel):
    """A command for one account. `amount` is required for deposit and withdraw, else absent."""

    model_config: ClassVar[ConfigDict] = _STRICT

    id: Unsigned64 = Field(description="Client-chosen idempotency key, unique per account.")
    command: CommandName
    amount: Unsigned64 | SkipJsonSchema[None] = Field(
        default=None, description="Minor units, e.g. cents."
    )

    @field_validator("id", "amount")
    @classmethod
    def fits_unsigned_64(cls, value: int | None) -> int | None:
        """Refuse a number above `MAX_MINOR_UNITS`, the largest `u64`."""
        if value is not None and value > MAX_MINOR_UNITS:
            msg = f"must be at most {MAX_MINOR_UNITS}"
            raise ValueError(msg)
        return value


class CommandResult(BaseModel):
    """An accepted command (or a safe retry) and its outcome in the contract vocabulary."""

    model_config: ClassVar[ConfigDict] = _STRICT

    command_id: Unsigned64
    outcome: str = Field(description="`opened`, `deposited N`, `withdrew N`, `closed` or `no-op`.")


class AccountView(BaseModel):
    """An account's current state, replayed from its events."""

    model_config: ClassVar[ConfigDict] = _STRICT

    account_id: str
    status: AccountStatus
    balance: Unsigned64
    version: int = Field(ge=0, description="How many events the account's stream holds.")


class VersionView(BaseModel):
    """The build this service runs: the commit it was built from and, for a release, its tag."""

    model_config: ClassVar[ConfigDict] = _STRICT

    commit: str = Field(description="The full commit id, or `unknown` when nobody set it.")
    tag: str = Field(description="The release tag, such as `v1.2.3`, or empty outside a release.")


class ErrorBody(BaseModel):
    """Why a request was refused or failed. `code` is stable; `message` is for people."""

    model_config: ClassVar[ConfigDict] = _STRICT

    code: str
    message: str
