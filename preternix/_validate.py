"""Checks run before anything is sent, so a wrong option never reaches Apify."""

from __future__ import annotations

import math
from typing import Any, Mapping

from .errors import PreternixValidationError

MAX_SAFE_INTEGER = 2**53 - 1


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_count(name: str, value: Any, minimum: int, maximum: int = MAX_SAFE_INTEGER) -> None:
    if value is None:
        return
    if not (isinstance(value, int) and not isinstance(value, bool) and minimum <= value <= maximum):
        raise PreternixValidationError(f"{name} must be a whole number from {minimum} to {maximum}, got {value!r}.")


def check_cap(value: Any) -> float | None:
    """A spend cap in USD, or None for no cap (math.inf)."""
    if _is_number(value) and value == math.inf:
        return None
    if not _is_number(value) or not math.isfinite(value) or value <= 0:
        raise PreternixValidationError(
            f"max_total_charge_usd must be more than 0 USD, or math.inf for no spend cap, got {value!r}.")
    return value


def check_memory(value: Any) -> int:
    if not (isinstance(value, int) and not isinstance(value, bool) and 128 <= value <= 32768 and value & (value - 1) == 0):
        raise PreternixValidationError(f"memory_mbytes must be a power of 2 from 128 to 32768, got {value!r}.")
    return value


def check_timeout(value: Any) -> int | None:
    if value is None:
        return None
    if not _is_number(value) or not math.isfinite(value) or value <= 0:
        raise PreternixValidationError(f"timeout_secs must be more than 0, got {value!r}.")
    return math.ceil(value)


def check_wait(value: Any) -> float | None:
    if value is None:
        return None
    if not _is_number(value) or math.isnan(value) or value < 0:
        raise PreternixValidationError(f"wait_secs must be 0 or more, got {value!r}.")
    return value


def check_bool(name: str, value: Any) -> bool | None:
    if value is not None and not isinstance(value, bool):
        raise PreternixValidationError(f"{name} must be True or False, got {value!r}.")
    return value


def check_build(value: Any) -> str | None:
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise PreternixValidationError(f'build must be a build tag or number such as "latest", got {value!r}.')
    return value


def check_compat(value: Any) -> str | None:
    """None or False turn compat off; otherwise "rival" or "merge"."""
    if value is None or value is False:
        return None
    if value not in ("rival", "merge"):
        raise PreternixValidationError(f"compat must be 'rival', 'merge' or None, got {value!r}.")
    return value


def check_input(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise PreternixValidationError("The Actor input must be a dict (a JSON object).")
    return dict(value)
