"""List prices per plan, for spend caps."""

from __future__ import annotations

from ._catalog import ACTORS, PLAN_TIERS
from ._validate import check_count
from .errors import PreternixValidationError


def estimate_usd(actor: str, rows: int, plan: str = "free") -> float:
    """What ``rows`` dataset rows of an Actor cost at its list price on an Apify plan, in USD.

    Handy as a spend cap: ``max_total_charge_usd=estimate_usd("google-maps-scraper", 5000)``.
    Prices can change; check the Actor's Store page.
    """
    info = ACTORS.get(actor) if isinstance(actor, str) else None
    if info is None:
        raise PreternixValidationError(f'Unknown Preternix Actor "{actor}".')
    check_count("rows", rows, 0)
    tier = PLAN_TIERS.get(plan) if isinstance(plan, str) else None
    if tier is None:
        raise PreternixValidationError(f"plan must be free, starter, scale or business, got {plan!r}.")
    price = info["events"][info["primaryEvent"]]["usd"][tier]
    return rows * round(price * 1e6) / 1e6
