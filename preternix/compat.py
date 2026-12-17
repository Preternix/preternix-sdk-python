"""The column mapper of the Preternix drop-in migrator, loaded on first use.

Runs without ``compat`` never parse its tables. You can also use it on its own::

    from preternix.compat import load_compat
    rows = load_compat().normalize_rows("apify/instagram-reel-scraper", items)
"""

from __future__ import annotations

import importlib
from types import ModuleType

_loaded: ModuleType | None = None


def load_compat() -> ModuleType:
    """The bundled ``preternix_compat`` module (normalize_rows, to_preternix_input, PAIRS, ...)."""
    global _loaded
    if _loaded is None:
        _loaded = importlib.import_module("preternix._vendor.preternix_compat")
    return _loaded
