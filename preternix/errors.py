"""Every error the SDK raises derives from PreternixError."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .run import Run


class PreternixError(Exception):
    """Base class of every error the SDK raises."""

    def __init__(self, message: str, *, http_status: int | None = None, error_type: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        #: HTTP status Apify answered with, when the error came from the API.
        self.http_status = http_status
        #: Apify error type, e.g. ``not-enough-usage-to-run-paid-actor``.
        self.type = error_type


class PreternixAuthError(PreternixError):
    """No token, or Apify refused the token (HTTP 401 or 403). Never retried."""


class PreternixBudgetError(PreternixError):
    """Apify refused to start the run because the account cannot pay for it (HTTP 402 or a usage limit). Never retried."""


class PreternixValidationError(PreternixError, ValueError):
    """An option or input the SDK can tell is wrong before sending anything."""


class PreternixApiError(PreternixError):
    """Any other API failure: invalid input, unknown Actor, rate limits or network errors after every retry."""


class PreternixRunError(PreternixError):
    """The run ended without succeeding (FAILED, ABORTED or TIMED-OUT).

    Rows it saved before it stopped were charged and stay readable: ``for row in error.run.items(): ...``
    """

    def __init__(self, message: str, run: "Run", *, http_status: int | None = None, error_type: str | None = None) -> None:
        super().__init__(message, http_status=http_status, error_type=error_type)
        self.run = run

    @property
    def run_status(self) -> str:
        """Last known status of the run that raised this error."""
        return self.run.status


class PreternixTimeoutError(PreternixRunError):
    """The SDK stopped waiting before the run finished. ``aborted`` tells whether the SDK aborted the run."""

    def __init__(self, message: str, run: "Run", aborted: bool) -> None:
        super().__init__(message, run)
        self.aborted = aborted
