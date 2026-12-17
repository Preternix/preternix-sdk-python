"""One Actor run on Apify: wait for it, abort it and page through its dataset."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Iterator, Mapping, Sequence
from urllib.parse import quote

from ._catalog import ACTORS
from ._http import Transport
from ._validate import check_compat, check_count
from .compat import load_compat
from .errors import PreternixApiError, PreternixRunError, PreternixTimeoutError, PreternixValidationError
from .options import DEFAULTS, TERMINAL_STATUSES, DatasetItem, InputWarning

MAX_WAIT_FOR_FINISH_SECS = 60
IDLE_POLL_SECS = 0.25
MAX_PAGE_SIZE = 250_000

_ACTOR_BY_ID: dict[str, Mapping[str, Any]] = {a["id"]: a for a in ACTORS.values()}


def actor_by_id(actor_id: str) -> Mapping[str, Any] | None:
    """The Preternix Actor behind an Actor ID, if it is one of the SDK's Actors."""
    return _ACTOR_BY_ID.get(actor_id)


@dataclass(frozen=True)
class RunSettings:
    """How a run was started. Internal."""

    wait_secs: float | None = None
    timeout_secs: int | None = None
    abort_on_timeout: bool = True
    compat: str | None = None
    compat_actor: str | None = None
    input_warnings: Sequence[InputWarning] = field(default_factory=tuple)


def parse_run(data: Any) -> dict[str, Any]:
    """Checks the run object Apify sent. Internal."""
    run = data.get("data") if isinstance(data, dict) else None
    if not isinstance(run, dict) or not all(isinstance(run.get(k), str) for k in ("id", "actId", "status", "defaultDatasetId")):
        raise PreternixApiError("Apify sent a run object without id, actId, status or defaultDatasetId.")
    return run


class Run:
    """One Actor run on Apify. Read its rows with ``items()`` or ``collect()``, wait with ``wait()``, stop it with ``abort()``."""

    def __init__(self, transport: Transport, info: dict[str, Any], settings: RunSettings) -> None:
        self._transport = transport
        self._info = info
        self._settings = settings

    def __repr__(self) -> str:
        return f"<Run {self.id} {self.status} actor={self.actor_name or self.actor_id}>"

    @property
    def info(self) -> Mapping[str, Any]:
        """The Apify run object as last read."""
        return self._info

    @property
    def id(self) -> str:
        """Run ID to save if you need to reattach later."""
        return self._info["id"]

    @property
    def actor_id(self) -> str:
        """The immutable Actor ID the run belongs to."""
        return self._info["actId"]

    @property
    def actor_name(self) -> str | None:
        """The Preternix Actor, when the run belongs to one of the SDK's Actors."""
        actor = actor_by_id(self.actor_id)
        return actor["name"] if actor else None

    @property
    def status(self) -> str:
        """Last observed Apify status. Call refresh() for an update."""
        return self._info["status"]

    @property
    def dataset_id(self) -> str:
        """ID of the default dataset containing the saved rows."""
        return self._info["defaultDatasetId"]

    @property
    def finished(self) -> bool:
        """Whether the run has stopped, including failure, timeout or cancellation."""
        return self.status in TERMINAL_STATUSES

    @property
    def succeeded(self) -> bool:
        """Whether Apify reported a successful run."""
        return self.status == "SUCCEEDED"

    @property
    def input_warnings(self) -> Sequence[InputWarning]:
        """Input options the SDK changed or left out when it converted a saved input (``drop_in``)."""
        return self._settings.input_warnings

    @property
    def console_url(self) -> str:
        """Link to the run and its logs in Apify Console."""
        return f"https://console.apify.com/view/runs/{self.id}"

    @property
    def max_total_charge_usd(self) -> float | None:
        """The spend cap Apify applied to this run, in USD."""
        cap = (self._info.get("options") or {}).get("maxTotalChargeUsd")
        return cap if isinstance(cap, (int, float)) and not isinstance(cap, bool) else None

    def _events(self) -> Mapping[str, Any] | None:
        pricing = self._info.get("pricingInfo") or {}
        events = (pricing.get("pricingPerEvent") or {}).get("actorChargeEvents")
        return events if isinstance(events, dict) else None

    @property
    def charged_usd(self) -> float | None:
        """What the run has charged so far, in USD, from its charged event counts and event prices."""
        counts = self._info.get("chargedEventCounts")
        events = self._events()
        if not isinstance(counts, dict) or events is None:
            return None
        total = 0.0
        for event, count in counts.items():
            price = (events.get(event) or {}).get("eventPriceUsd")
            if not isinstance(count, (int, float)) or not isinstance(price, (int, float)):
                return None
            total += count * price
        return round(total * 1e6) / 1e6

    @property
    def budget_reached(self) -> bool:
        """True when the spend cap stopped the run early: what is left of the cap cannot pay for one more row."""
        cap = self.max_total_charge_usd
        charged = self.charged_usd
        events = self._events()
        if cap is None or charged is None or events is None:
            return False
        actor = actor_by_id(self.actor_id)
        row_price = (events.get(actor["primaryEvent"]) or {}).get("eventPriceUsd") if actor else None
        if not isinstance(row_price, (int, float)):
            prices = [e.get("eventPriceUsd") for e in events.values() if isinstance(e, dict)]
            prices = [p for p in prices if isinstance(p, (int, float)) and p > 0]
            row_price = min(prices) if prices else None
        return row_price is not None and charged + row_price > cap + 1e-9

    def refresh(self, wait_for_finish: int = 0) -> "Run":
        """Reads the run again. ``wait_for_finish`` (0 to 60 seconds) lets Apify hold the answer until the run ends."""
        check_count("wait_for_finish", wait_for_finish, 0, MAX_WAIT_FOR_FINISH_SECS)
        response = self._transport.request(
            "GET", f"/actor-runs/{quote(self.id, safe='')}", retry="always",
            query={"waitForFinish": wait_for_finish if wait_for_finish > 0 else None},
            timeout_secs=max(self._transport.request_timeout_secs, wait_for_finish + 30))
        self._info = parse_run(response.data)
        return self

    def wait(self, *, wait_secs: float | None = None, abort_on_timeout: bool | None = None) -> "Run":
        """Waits until the run finishes.

        Returns when it SUCCEEDED; raises PreternixRunError when it FAILED, was ABORTED or TIMED-OUT, and
        PreternixTimeoutError when the wait ends first (aborting the run unless ``abort_on_timeout`` is False).
        """
        timeout_secs = self._settings.timeout_secs
        if wait_secs is None:
            wait_secs = self._settings.wait_secs
        if wait_secs is None and timeout_secs is not None:
            wait_secs = timeout_secs + DEFAULTS["timeout_grace_secs"]
        abort = self._settings.abort_on_timeout if abort_on_timeout is None else abort_on_timeout
        if wait_secs is not None and (isinstance(wait_secs, bool) or not wait_secs >= 0):
            raise PreternixValidationError(f"wait_secs must be 0 or more, got {wait_secs!r}.")
        deadline = math.inf if wait_secs is None else time.monotonic() + wait_secs
        polled = False
        while not self.finished:
            remaining = deadline - time.monotonic()
            if remaining <= 0 and polled:
                self._stop_waiting(abort, wait_secs or 0)
                break
            polled = True
            wait_for_finish = int(max(0, min(MAX_WAIT_FOR_FINISH_SECS, remaining if remaining != math.inf else 60)))
            self.refresh(wait_for_finish)
            if not self.finished and wait_for_finish == 0:
                time.sleep(max(0.0, min(IDLE_POLL_SECS, deadline - time.monotonic())))
        if not self.succeeded:
            note = f": {self._info['statusMessage']}" if self._info.get("statusMessage") else ""
            raise PreternixRunError(
                f"Run {self.id} ended with status {self.status}{note}. Rows it saved before it stopped are still "
                f"readable with error.run.items(). Log: {self.console_url}", self)
        return self

    def _stop_waiting(self, abort: bool, wait_secs: float) -> None:
        """The wait ran out: aborts the run (unless told not to) and raises PreternixTimeoutError.

        Returns normally only when the run finished on its own just before the abort, so ``wait()`` reports its
        real outcome.
        """
        secs = f"{wait_secs:g}"
        if not abort:
            raise PreternixTimeoutError(
                f"Stopped waiting for run {self.id} after {secs} s. It is still {self.status}: reattach with "
                f"client.run('{self.id}') or stop it with run.abort().", self, False)
        try:
            self.abort()
        except Exception as err:  # noqa: BLE001 - any failure leaves the run going
            try:
                self.refresh()
            except Exception:  # noqa: BLE001 - keep the abort error below
                pass
            if self.finished:
                return
            raise PreternixTimeoutError(
                f"Stopped waiting for run {self.id} after {secs} s and could not abort it ({err}). Abort it in "
                f"Apify Console so it stops charging: {self.console_url}", self, False) from err
        if self.status not in ("ABORTED", "ABORTING") and self.finished:
            return
        raise PreternixTimeoutError(
            f"Stopped waiting for run {self.id} after {secs} s and aborted it so it stops charging. Rows it saved "
            "before that are still readable with error.run.items().", self, True)

    def abort(self, *, gracefully: bool = False) -> "Run":
        """Aborts the run. ``gracefully`` gives the Actor a few seconds to save its state first."""
        response = self._transport.request(
            "POST", f"/actor-runs/{quote(self.id, safe='')}/abort", retry="always",
            query={"gracefully": True if gracefully else None})
        self._info = parse_run(response.data)
        return self

    def _compat_for(self, compat: Any, compat_actor: str | None) -> tuple[str, str] | None:
        mode = self._settings.compat if compat is None else check_compat(compat)
        if mode is None:
            return None
        actor = actor_by_id(self.actor_id)
        allowed = list(actor["compatActors"]) if actor else []
        chosen = compat_actor or self._settings.compat_actor or (allowed[0] if allowed else None)
        if chosen is None or chosen not in allowed:
            raise PreternixValidationError(
                f"compat has no column map for {chosen} on this Actor. Available: {', '.join(allowed) or 'none'}.")
        return mode, chosen

    def items(self, *, page_size: int | None = None, limit: int | None = None, offset: int | None = None,
              fields: Sequence[str] | None = None, compat: Any = None,
              compat_actor: str | None = None) -> Iterator[DatasetItem]:
        """Every row of the run's dataset, one page at a time.

        With ``compat``, rows come back with the column names of the Actor you used before. ``compat=None`` uses
        the run's setting and ``compat=False`` returns plain Preternix rows.
        """
        size = DEFAULTS["page_size"] if page_size is None else page_size
        check_count("page_size", size, 1, MAX_PAGE_SIZE)
        check_count("limit", limit, 0)
        check_count("offset", offset, 0)
        chosen = self._compat_for(compat, compat_actor)
        return self._pages(size, limit, offset or 0, fields, chosen)

    def _pages(self, size: int, limit: int | None, offset: int, fields: Sequence[str] | None,
               chosen: tuple[str, str] | None) -> Iterator[DatasetItem]:
        mapper = load_compat() if chosen else None
        remaining: float = math.inf if limit is None else limit
        while remaining > 0:
            page_limit = int(min(size, remaining))
            response = self._transport.request(
                "GET", f"/datasets/{quote(self.dataset_id, safe='')}/items", retry="always",
                query={"format": "json", "skipHidden": True, "offset": offset, "limit": page_limit,
                       "fields": ",".join(fields) if fields else None})
            rows = response.data if response.data is not None else []
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise PreternixApiError(f"Dataset {self.dataset_id} sent rows that are not JSON objects.")
            page = mapper.normalize_rows(chosen[1], rows, mode=chosen[0]) if mapper and chosen else rows
            yield from page
            offset += len(rows)
            remaining -= len(rows)
            try:
                total = int(response.headers.get("X-Apify-Pagination-Total") or "")
            except ValueError:
                total = None
            if len(rows) < page_limit or (total is not None and offset >= total):
                break

    def collect(self, *, page_size: int | None = None, limit: int | None = None, offset: int | None = None,
                fields: Sequence[str] | None = None, compat: Any = None,
                compat_actor: str | None = None) -> list[DatasetItem]:
        """Every row of the run's dataset as one list. Same options as ``items()``."""
        return list(self.items(page_size=page_size, limit=limit, offset=offset, fields=fields, compat=compat,
                               compat_actor=compat_actor))
