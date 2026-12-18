"""Typed client for Preternix Actors on Apify."""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from ._catalog import ACTORS, PREVIOUS_ACTORS
from ._http import Transport
from ._resources import (
    AmazonResource,
    FacebookResource,
    GoogleMapsResource,
    GoogleSearchResource,
    InstagramReelsResource,
    InstagramResource,
    LinkedinResource,
    MetaAdsResource,
    RedditResource,
    TiktokResource,
    YoutubeResource,
    create_resources,
)
from ._validate import (
    check_bool,
    check_build,
    check_cap,
    check_compat,
    check_count,
    check_input,
    check_memory,
    check_timeout,
    check_wait,
)
from .compat import load_compat
from .errors import PreternixAuthError, PreternixValidationError
from .options import DEFAULTS, InputWarning
from .run import Run, RunSettings, parse_run

_ID_RE = re.compile(r"^[A-Za-z0-9]{17}$")
_UNSET: Any = object()


def _actor_key(ref: str) -> str:
    """Normalize a Store name, URL or Actor ID for catalog lookup."""
    key = re.sub(r"^https?://(www\.|console\.)?apify\.com/", "", ref.strip(), flags=re.I)
    key = re.sub(r"^(actors|acts)/", "", key, flags=re.I)
    key = re.sub(r"[?#].*$", "", key).rstrip("/")
    return key if _ID_RE.match(key) else key.replace("~", "/", 1).lower()


_ACTOR_KEYS: dict[str, Mapping[str, Any]] = {}
for _a in ACTORS.values():
    for _k in (_a["name"], _a["storeName"], _a["id"]):
        _ACTOR_KEYS[_k] = _a
_PREVIOUS_KEYS: dict[str, Mapping[str, Any]] = {}
for _p in PREVIOUS_ACTORS.values():
    _PREVIOUS_KEYS[_p["actor"].lower()] = _p
    _PREVIOUS_KEYS[_p["actorId"]] = _p


def resolve_actor(ref: str) -> Mapping[str, Any]:
    """The Preternix Actor for a name (``google-maps-scraper``), Store name (``deepmine/google-maps-scraper``) or Actor ID."""
    info = _ACTOR_KEYS.get(_actor_key(ref)) if isinstance(ref, str) else None
    if info is None:
        raise PreternixValidationError(f'Unknown Preternix Actor "{ref}". Known Actors: {", ".join(ACTORS)}.')
    return info


def resolve_previous_actor(ref: str) -> Mapping[str, Any]:
    """The Actor you used before, by ``owner/name``, ``owner~name``, Store URL or Actor ID."""
    info = _PREVIOUS_KEYS.get(_actor_key(ref)) if isinstance(ref, str) else None
    if info is None:
        raise PreternixValidationError(
            f'No Preternix drop-in is listed for "{ref}". Supported: {", ".join(PREVIOUS_ACTORS)}.')
    return info


@dataclass(frozen=True)
class _Resolved:
    max_total_charge_usd: float | None
    memory_mbytes: int
    timeout_secs: int | None
    wait_secs: float | None
    abort_on_timeout: bool
    build: str | None


class ActorHandle:
    """Runs one Preternix Actor by name, Store name or Actor ID."""

    def __init__(self, info: Mapping[str, Any], invoke: Callable[..., Run]) -> None:
        self.info = info
        self._invoke = invoke

    def call(self, input: Mapping[str, Any] | None = None, **options: Any) -> Run:
        """Starts the run and waits for it to finish (unless ``wait_secs`` says otherwise)."""
        return self._invoke(self.info["name"], input, options)

    def start(self, input: Mapping[str, Any] | None = None, **options: Any) -> Run:
        """Starts the run and returns at once. Same as ``call`` with ``wait_secs=0``."""
        return self._invoke(self.info["name"], input, {**options, "wait_secs": 0})


class DropIn:
    """Runs the Preternix replacement of an Actor you used before, with your saved input and its column names."""

    def __init__(self, client: "PreternixClient", previous: Mapping[str, Any]) -> None:
        self._client = client
        self.previous_actor = previous
        self.actor = ACTORS[previous["replacedBy"]]

    def convert_input(self, input: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Your saved input for the previous Actor, rewritten for the Preternix Actor.

        Returns ``{"input": ..., "warnings": [{"field", "reason"}, ...]}``.
        """
        body = check_input(input)
        job = load_compat().to_preternix_input(self.previous_actor["actor"], body)
        if job["actorId"] != self.actor["id"]:
            raise RuntimeError(f"Column map targets {job['actorId']}, catalog says {self.actor['id']}.")
        return {"input": job["input"], "warnings": [{"field": w["field"], "reason": w["reason"]} for w in job["warnings"]]}

    def call(
        self,
        input: Mapping[str, Any] | None = None,
        *,
        max_total_charge_usd: float | None = None,
        memory_mbytes: int | None = None,
        timeout_secs: float | None = None,
        wait_secs: float | None = None,
        abort_on_timeout: bool | None = None,
        build: str | None = None,
        compat: Any = "rival",
    ) -> Run:
        """Converts the input, runs the Preternix Actor and returns rows with the previous Actor's column names.

        ``compat=None`` (or False) returns plain Preternix rows.
        """
        run = self._client._resolve(dict(max_total_charge_usd=max_total_charge_usd, memory_mbytes=memory_mbytes,
                                         timeout_secs=timeout_secs, wait_secs=wait_secs,
                                         abort_on_timeout=abort_on_timeout, build=build))
        mode = check_compat(compat)
        job = self.convert_input(input)
        return self._client._start(self.actor, job["input"], run, mode, self.previous_actor["actor"],
                                   tuple(InputWarning(field=w["field"], reason=w["reason"]) for w in job["warnings"]))


class PreternixClient:
    """Typed client for Preternix Actors on Apify.

    Every call uses the Actor's immutable ID, a 512 MB default memory and a spend cap per run (5 USD unless you
    change it; ``math.inf`` turns it off).
    """

    google_maps: GoogleMapsResource
    instagram: InstagramResource
    instagram_reels: InstagramReelsResource
    tiktok: TiktokResource
    youtube: YoutubeResource
    linkedin: LinkedinResource
    reddit: RedditResource
    amazon: AmazonResource
    facebook: FacebookResource
    meta_ads: MetaAdsResource
    google_search: GoogleSearchResource

    def __init__(
        self,
        token: str | None = None,
        *,
        base_url: str | None = None,
        max_total_charge_usd: float | None = None,
        memory_mbytes: int | None = None,
        timeout_secs: float | None = None,
        abort_on_timeout: bool | None = None,
        max_retries: int | None = None,
        retry_delay_ms: int | None = None,
        max_retry_delay_ms: int | None = None,
        request_timeout_secs: float | None = None,
        user_agent: str | None = None,
    ) -> None:
        token = token if token is not None else os.environ.get("APIFY_TOKEN")
        token = token.strip() if isinstance(token, str) else None
        if not token:
            raise PreternixAuthError("No Apify API token. Pass token=... or set the APIFY_TOKEN environment variable.")
        if re.search(r"\s", token):
            raise PreternixAuthError("Pass one Apify API token without spaces or a Bearer prefix.")
        check_count("max_retries", max_retries, 0, 20)
        check_count("retry_delay_ms", retry_delay_ms, 0)
        check_count("max_retry_delay_ms", max_retry_delay_ms, 0)
        request_timeout = DEFAULTS["request_timeout_secs"] if request_timeout_secs is None else request_timeout_secs
        if isinstance(request_timeout, bool) or not isinstance(request_timeout, (int, float)) \
                or not math.isfinite(request_timeout) or request_timeout <= 0:
            raise PreternixValidationError(f"request_timeout_secs must be more than 0, got {request_timeout!r}.")
        self._defaults = _Resolved(
            max_total_charge_usd=check_cap(DEFAULTS["max_total_charge_usd"] if max_total_charge_usd is None else max_total_charge_usd),
            memory_mbytes=check_memory(DEFAULTS["memory_mbytes"] if memory_mbytes is None else memory_mbytes),
            timeout_secs=check_timeout(timeout_secs),
            wait_secs=None,
            abort_on_timeout=DEFAULTS["abort_on_timeout"] if check_bool("abort_on_timeout", abort_on_timeout) is None else bool(abort_on_timeout),
            build=None,
        )
        self._transport = Transport(
            token=token,
            base_url=base_url or DEFAULTS["base_url"],
            max_retries=DEFAULTS["max_retries"] if max_retries is None else max_retries,
            retry_delay_ms=DEFAULTS["retry_delay_ms"] if retry_delay_ms is None else retry_delay_ms,
            max_retry_delay_ms=DEFAULTS["max_retry_delay_ms"] if max_retry_delay_ms is None else max_retry_delay_ms,
            request_timeout_secs=float(request_timeout),
            user_agent=user_agent,
        )
        for name, resource in create_resources(self).items():
            setattr(self, name, resource)

    def _resolve(self, options: Mapping[str, Any]) -> _Resolved:
        cap = options.get("max_total_charge_usd")
        memory = options.get("memory_mbytes")
        timeout = options.get("timeout_secs")
        abort = check_bool("abort_on_timeout", options.get("abort_on_timeout"))
        return _Resolved(
            max_total_charge_usd=self._defaults.max_total_charge_usd if cap is None else check_cap(cap),
            memory_mbytes=self._defaults.memory_mbytes if memory is None else check_memory(memory),
            timeout_secs=self._defaults.timeout_secs if timeout is None else check_timeout(timeout),
            wait_secs=check_wait(options.get("wait_secs")),
            abort_on_timeout=self._defaults.abort_on_timeout if abort is None else abort,
            build=check_build(options.get("build")),
        )

    def _invoke(self, name: str, input: Mapping[str, Any] | None, options: Mapping[str, Any]) -> Run:
        known = {"max_total_charge_usd", "memory_mbytes", "timeout_secs", "wait_secs", "abort_on_timeout", "build",
                 "compat", "compat_actor"}
        unknown = sorted(set(options) - known)
        if unknown:
            raise PreternixValidationError(f"Unknown option(s): {', '.join(unknown)}.")
        info = resolve_actor(name)
        run = self._resolve(options)
        body = check_input(input)
        mode = check_compat(options.get("compat"))
        compat_actor = options.get("compat_actor")
        if compat_actor is not None and compat_actor not in info["compatActors"]:
            raise PreternixValidationError(
                f"compat_actor {compat_actor} has no column map for {info['storeName']}. "
                f"Available: {', '.join(info['compatActors']) or 'none'}.")
        if mode and not info["compatActors"]:
            raise PreternixValidationError(
                f"{info['storeName']} has no column map, so compat is not available. Run it without compat.")
        if mode and compat_actor is None:
            compat_actor = info["compatActors"][0]
        return self._start(info, body, run, mode, compat_actor, ())

    def _start(self, info: Mapping[str, Any], input: dict[str, Any], run: _Resolved, compat: str | None,
               compat_actor: str | None, input_warnings: tuple[InputWarning, ...]) -> Run:
        response = self._transport.request(
            "POST", f"/acts/{info['id']}/runs", retry="unsent", body=input,
            query={"memory": run.memory_mbytes, "timeout": run.timeout_secs,
                   "maxTotalChargeUsd": run.max_total_charge_usd, "build": run.build})
        settings = RunSettings(
            wait_secs=run.wait_secs if run.wait_secs is not None and run.wait_secs > 0 else None,
            timeout_secs=run.timeout_secs,
            abort_on_timeout=run.abort_on_timeout,
            compat=compat,
            compat_actor=compat_actor,
            input_warnings=input_warnings,
        )
        started = Run(self._transport, parse_run(response.data), settings)
        return started if run.wait_secs == 0 else started.wait()

    def actor(self, ref: str) -> ActorHandle:
        """Any of the SDK's Actors by name (``google-maps-scraper``), Store name or immutable Actor ID."""
        return ActorHandle(resolve_actor(ref), self._invoke)

    def run(
        self,
        run_id: str,
        *,
        compat: Any = None,
        compat_actor: str | None = None,
        wait_secs: float | None = None,
        abort_on_timeout: bool | None = None,
        timeout_secs: float | None = None,
    ) -> Run:
        """Reattaches to a run you started earlier, e.g. after ``wait_secs=0`` or a PreternixTimeoutError."""
        if not isinstance(run_id, str) or not run_id.strip():
            raise PreternixValidationError("run_id is empty. Pass run.id from a previous run or copy the run ID from Apify Console.")
        mode = check_compat(compat)
        waits = check_wait(wait_secs)
        abort = check_bool("abort_on_timeout", abort_on_timeout)
        timeout = check_timeout(timeout_secs)
        from urllib.parse import quote

        response = self._transport.request("GET", f"/actor-runs/{quote(run_id.strip(), safe='')}", retry="always")
        return Run(self._transport, parse_run(response.data), RunSettings(
            wait_secs=waits if waits is not None and waits > 0 else None,
            timeout_secs=timeout,
            abort_on_timeout=self._defaults.abort_on_timeout if abort is None else abort,
            compat=mode,
            compat_actor=compat_actor,
        ))

    def drop_in(self, previous_actor: str) -> DropIn:
        """The Preternix replacement of an Actor you used before.

        Your saved input is converted for it and rows come back with the previous Actor's column names, so existing
        code keeps working.
        """
        return DropIn(self, resolve_previous_actor(previous_actor))
