"""Money in minor units, with checked arithmetic only."""

from dataclasses import dataclass
from typing import Final, Self, final, override

MAX_MINOR_UNITS: Final = 2**64 - 1
"""The largest amount: Rust's `u64::MAX`, so this core and the Rust one agree on every contract."""


def require_unsigned64(value: int, what: str) -> None:
    """Check that `value` is exactly an `int` in `0..=MAX_MINOR_UNITS`; `what` names it in errors.

    Raises:
        TypeError: when `value` is not exactly an `int` (a `bool` is an `int` subclass).
        ValueError: when `value` is outside `0..=MAX_MINOR_UNITS`.
    """
    if type(value) is not int:
        msg = f"{what} must be an int, not {type(value).__name__}"
        raise TypeError(msg)
    if not 0 <= value <= MAX_MINOR_UNITS:
        msg = f"{what} out of range: {value}"
        raise ValueError(msg)


@final
@dataclass(frozen=True, slots=True, order=True)
class Amount:
    """An amount of money in minor units, for example cents.

    Every operation is checked: an amount never goes below zero or above `MAX_MINOR_UNITS`.
    Untrusted input is parsed at the boundary first, so the constructor's guard only fires on a
    programming error.

    Raises:
        TypeError: when `minor_units` is not exactly an `int` (a `bool` is an `int` subclass).
        ValueError: when `minor_units` is outside `0..=MAX_MINOR_UNITS`.
    """

    minor_units: int

    def __post_init__(self) -> None:
        require_unsigned64(self.minor_units, "amount")

    def is_zero(self) -> bool:
        """Return whether this is the zero amount."""
        return self.minor_units == 0

    def checked_add(self, other: Self) -> Self | None:
        """Return the sum, or `None` when it would exceed `MAX_MINOR_UNITS`."""
        total = self.minor_units + other.minor_units
        return type(self)(total) if total <= MAX_MINOR_UNITS else None

    def checked_sub(self, other: Self) -> Self | None:
        """Return the difference, or `None` when it would be below zero."""
        if other.minor_units > self.minor_units:
            return None
        return type(self)(self.minor_units - other.minor_units)

    @override
    def __str__(self) -> str:
        return str(self.minor_units)


ZERO: Final = Amount(0)
"""The zero amount: the balance of a freshly opened account."""
