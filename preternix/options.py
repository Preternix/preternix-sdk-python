"""Option types and defaults shared by every Actor call."""

from __future__ import annotations

from types import MappingProxyType
from typing import Any, Dict, Literal, Mapping, TypedDict

CompatMode = Literal["rival", "merge"]
"""Column names for the ``compat`` option.

``"rival"``: only the columns of the Actor you used before, in its shapes (a drop-in for existing pipelines).
``"merge"``: every Preternix column, plus the column names of the Actor you used before next to them.
"""

RunStatus = Literal["READY", "RUNNING", "SUCCEEDED", "FAILED", "TIMING-OUT", "TIMED-OUT", "ABORTING", "ABORTED"]

TERMINAL_STATUSES = frozenset({"SUCCEEDED", "FAILED", "TIMED-OUT", "ABORTED"})

DatasetItem = Dict[str, Any]
"""One dataset row. Rows are plain JSON objects."""

DEFAULTS: Mapping[str, Any] = MappingProxyType({
    "base_url": "https://api.apify.com",
    # Spend cap per run in USD. Pass math.inf to run without a cap.
    "max_total_charge_usd": 5.0,
    "memory_mbytes": 512,
    "abort_on_timeout": True,
    "max_retries": 4,
    "retry_delay_ms": 500,
    "max_retry_delay_ms": 15_000,
    "request_timeout_secs": 90.0,
    "page_size": 1000,
    # Extra wait after timeout_secs for Apify to mark a run TIMED-OUT before the SDK stops waiting.
    "timeout_grace_secs": 30,
})


class InputWarning(TypedDict):
    """An input option the SDK changed or left out when converting a saved input, with the reason."""

    field: str
    reason: str
