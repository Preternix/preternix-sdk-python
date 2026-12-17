"""Official typed SDK for Preternix Actors on Apify.

    from preternix import PreternixClient

    client = PreternixClient()  # reads APIFY_TOKEN
    run = client.google_maps.search({"searchStringsArray": ["dentist"], "locationQuery": "Austin, TX, USA"})
    for place in run.items():
        print(place["title"])

Every call uses the Actor's immutable ID, 512 MB of memory and a 5 USD spend cap unless you change them.
"""

from ._catalog import (
    ACTORS,
    CATALOG_CHECKED_AT,
    COMPAT_SHA256,
    COMPAT_VERSION,
    PLAN_TIERS,
    PREVIOUS_ACTORS,
    ActorName,
    Plan,
    PreviousActor,
    PriceTier,
)
from ._version import __version__
from .client import ActorHandle, DropIn, PreternixClient, resolve_actor, resolve_previous_actor
from .compat import load_compat
from .errors import (
    PreternixApiError,
    PreternixAuthError,
    PreternixBudgetError,
    PreternixError,
    PreternixRunError,
    PreternixTimeoutError,
    PreternixValidationError,
)
from .options import DEFAULTS, CompatMode, DatasetItem, InputWarning, RunStatus
from .pricing import estimate_usd
from .run import Run

VERSION = __version__

__all__ = [
    "ACTORS",
    "CATALOG_CHECKED_AT",
    "COMPAT_SHA256",
    "COMPAT_VERSION",
    "DEFAULTS",
    "PLAN_TIERS",
    "PREVIOUS_ACTORS",
    "VERSION",
    "ActorHandle",
    "ActorName",
    "CompatMode",
    "DatasetItem",
    "DropIn",
    "InputWarning",
    "Plan",
    "PreternixApiError",
    "PreternixAuthError",
    "PreternixBudgetError",
    "PreternixClient",
    "PreternixError",
    "PreternixRunError",
    "PreternixTimeoutError",
    "PreternixValidationError",
    "PreviousActor",
    "PriceTier",
    "Run",
    "RunStatus",
    "__version__",
    "estimate_usd",
    "load_compat",
    "resolve_actor",
    "resolve_previous_actor",
]
