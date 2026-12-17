"""HTTP transport on urllib.request: auth header, retries with backoff, error mapping and token redaction."""

from __future__ import annotations

import errno
import http.client
import json
import random
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Literal, Mapping
from urllib.parse import urlencode

from ._version import __version__
from .errors import PreternixApiError, PreternixAuthError, PreternixBudgetError

QueryValue = str | int | float | bool | None
Retry = Literal["always", "unsent"]

RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
BUDGET_TYPE = re.compile(r"usage|charge|credit|payment|billing|balance", re.I)
MAX_RETRY_AFTER_SECS = 60.0
UNSENT_ERRNOS = frozenset({errno.ECONNREFUSED, errno.ENETUNREACH, errno.EHOSTUNREACH})

# The function that sends one request. Tests may replace it to simulate network failures.
Opener = Callable[..., Any]
_urlopen: Opener = urllib.request.urlopen


@dataclass(frozen=True)
class ApiResponse:
    status: int
    headers: Mapping[str, str]
    data: Any


def _never_sent(err: BaseException) -> bool:
    """True when the connection was never opened, so repeating the request cannot start a second run."""
    reason: Any = err.reason if isinstance(err, urllib.error.URLError) else err
    if isinstance(reason, (ConnectionRefusedError, socket.gaierror)):
        return True
    return isinstance(reason, OSError) and getattr(reason, "errno", None) in UNSENT_ERRNOS


def _retry_after_secs(headers: Mapping[str, str] | None) -> float | None:
    raw = headers.get("Retry-After") if headers is not None else None
    if not raw:
        return None
    try:
        return min(max(0.0, float(raw)), MAX_RETRY_AFTER_SECS)
    except ValueError:
        pass
    try:
        at = parsedate_to_datetime(raw).timestamp()
    except (TypeError, ValueError, IndexError):
        return None
    return min(max(0.0, at - time.time()), MAX_RETRY_AFTER_SECS)


def _query_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


class Transport:
    def __init__(self, *, token: str, base_url: str, max_retries: int, retry_delay_ms: int, max_retry_delay_ms: int,
                 request_timeout_secs: float, user_agent: str | None) -> None:
        self._token = token
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._retry_delay_ms = retry_delay_ms
        self._max_retry_delay_ms = max_retry_delay_ms
        self.request_timeout_secs = request_timeout_secs
        self._user_agent = f"preternix-sdk-python/{__version__}" + (f" {user_agent}" if user_agent else "")

    def redact(self, text: str) -> str:
        """Removes the token from any text that may reach logs or error messages."""
        return text.replace(self._token, "***") if self._token else text

    def _backoff(self, attempt: int) -> float:
        base = min(self._max_retry_delay_ms, self._retry_delay_ms * 2**attempt)
        return base * (0.5 + random.random() * 0.5) / 1000.0

    def request(self, method: Literal["GET", "POST"], path: str, *, retry: Retry,
                query: Mapping[str, QueryValue] | None = None, body: Any = None,
                timeout_secs: float | None = None) -> ApiResponse:
        params = {k: _query_text(v) for k, v in (query or {}).items() if v is not None}
        url = f"{self._base_url}/v2{path}" + (f"?{urlencode(params)}" if params else "")
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
            "User-Agent": self._user_agent,
        }
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        attempt = 0
        while True:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with _urlopen(req, timeout=timeout_secs or self.request_timeout_secs) as resp:
                    raw = resp.read()
                    return ApiResponse(resp.status, resp.headers, self._parse(raw, resp.status))
            except urllib.error.HTTPError as err:
                status = err.code
                err_headers = err.headers
                error_type, message = self._api_error(err)
            except (urllib.error.URLError, OSError, http.client.HTTPException) as err:
                unsent = _never_sent(err)
                if (retry == "always" or unsent) and attempt < self._max_retries:
                    time.sleep(self._backoff(attempt))
                    attempt += 1
                    continue
                raise self._network_error(method, path, err, unsent, retry) from err

            if status in (401, 403):
                raise PreternixAuthError(
                    f"Apify refused the token (HTTP {status}{': ' + message if message else ''}). "
                    "Check APIFY_TOKEN and its permissions.", http_status=status, error_type=error_type)
            if status == 402 or (error_type is not None and BUDGET_TYPE.search(error_type)):
                raise PreternixBudgetError(
                    "Apify did not start the run because the account cannot pay for it"
                    + (f": {message}" if message else ".")
                    + " Check your balance and usage limits in Apify Console.", http_status=status, error_type=error_type)
            retryable = status == 429 or (retry == "always" and status in RETRY_STATUSES)
            if retryable and attempt < self._max_retries:
                wait = _retry_after_secs(err_headers)
                time.sleep(wait if wait is not None else self._backoff(attempt))
                attempt += 1
                continue
            hint = (" The run may have started. Check Apify Console for the run ID before retrying to avoid a second charge."
                    if retry == "unsent" and status >= 500 else "")
            raise PreternixApiError(
                f"Apify answered HTTP {status} to {method} {path}{f' ({error_type})' if error_type else ''}"
                + (f": {message}" if message else ".") + hint, http_status=status, error_type=error_type)

    def _network_error(self, method: str, path: str, err: BaseException, unsent: bool, retry: Retry) -> PreternixApiError:
        reason: Any = err.reason if isinstance(err, urllib.error.URLError) else err
        text = "no answer in time" if isinstance(reason, (TimeoutError, socket.timeout)) else str(reason) or type(reason).__name__
        hint = (" The run may have started. Check Apify Console for the run ID before retrying to avoid a second charge."
                if retry == "unsent" and not unsent else "")
        return PreternixApiError(self.redact(f"Could not reach Apify for {method} {path} ({text}).{hint}"))

    @staticmethod
    def _parse(raw: bytes, status: int) -> Any:
        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as err:
            raise PreternixApiError(f"Apify sent a response that is not JSON (HTTP {status}).", http_status=status) from err

    def _api_error(self, err: urllib.error.HTTPError) -> tuple[str | None, str]:
        try:
            text = err.read().decode("utf-8", "replace")
        except OSError:
            text = ""
        finally:
            err.close()
        error_type: str | None = None
        message = ""
        try:
            error = json.loads(text).get("error") or {}
            if isinstance(error.get("type"), str):
                error_type = error["type"]
            if isinstance(error.get("message"), str):
                message = error["message"]
        except (ValueError, AttributeError):
            message = text[:300]
        return error_type, self.redact(message.strip())[:500]
