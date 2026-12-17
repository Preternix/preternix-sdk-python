"""A local mock of the Apify API v2 endpoints the SDK uses: start a run, read it, abort it and page through its
dataset. Every request is recorded so tests can check paths, query parameters, headers and bodies.
Twin of ts/test/mock-apify.mjs."""

from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import parse_qsl, urlsplit

TOKEN = "test-token-7f3c9a1b2d4e"
TERMINAL = ("SUCCEEDED", "FAILED", "TIMED-OUT", "ABORTED")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class Recorded:
    method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: Any
    url: str


@dataclass
class Failure:
    method: str
    path: re.Pattern[str]
    status: int
    type: str | None = None
    message: str | None = None
    body: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    remaining: int = 1


class MockApify:
    """scenario keys: rows(actor_id, input), polls_to_finish, final_status, never_finish, finish_extras(run), hold_ms,
    abort_status (SUCCEEDED simulates a run that finished on its own just before the abort)."""

    def __init__(self, **scenario: Any) -> None:
        self.scenario: dict[str, Any] = {
            "rows": lambda actor_id, body: [{"n": 1}, {"n": 2}, {"n": 3}],
            "polls_to_finish": 1,
            "final_status": "SUCCEEDED",
            "never_finish": False,
            "finish_extras": None,
            "hold_ms": 20,
            "abort_status": "ABORTED",
            **scenario,
        }
        self.requests: list[Recorded] = []
        self.runs: dict[str, dict[str, Any]] = {}
        self.datasets: dict[str, list[Any]] = {}
        self.failures: list[Failure] = []
        self.next_id = 1
        self.lock = threading.Lock()
        mock = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - quiet test output
                pass

            def do_GET(self) -> None:  # noqa: N802
                mock._handle(self)

            def do_POST(self) -> None:  # noqa: N802
                mock._handle(self)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        self.thread.start()

    def __enter__(self) -> "MockApify":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def fail(self, method: str, path: str, status: int, *, type: str | None = None, message: str | None = None,  # noqa: A002
             body: Any = None, headers: dict[str, str] | None = None, times: int = 1) -> None:
        """The next ``times`` requests matching method and path regex get this answer."""
        self.failures.append(Failure(method, re.compile(path), status, type, message, body, headers or {}, times))

    def find(self, method: str, pattern: str) -> list[Recorded]:
        rx = re.compile(pattern)
        return [r for r in self.requests if r.method == method and rx.search(r.path)]

    # --------------------------------------------------------------------------------------------- server side

    @staticmethod
    def _send(h: BaseHTTPRequestHandler, status: int, body: Any, headers: dict[str, str] | None = None) -> None:
        data = b"" if body is None else json.dumps(body).encode("utf-8")
        h.send_response(status)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            h.send_header(k, v)
        h.end_headers()
        h.wfile.write(data)

    def _error(self, h: BaseHTTPRequestHandler, status: int, type_: str, message: str,
               headers: dict[str, str] | None = None) -> None:
        self._send(h, status, {"error": {"type": type_, "message": message}}, headers)

    def _handle(self, h: BaseHTTPRequestHandler) -> None:
        length = int(h.headers.get("Content-Length") or 0)
        raw = h.rfile.read(length).decode("utf-8") if length else ""
        parts = urlsplit(h.path)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = raw
        with self.lock:
            self.requests.append(Recorded(h.command, parts.path, query, {k.lower(): v for k, v in h.headers.items()}, body, h.path))
        if h.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._error(h, 401, "token-not-valid", "Authentication token is not valid.")
        with self.lock:
            failure = next((f for f in self.failures if f.remaining > 0 and f.method == h.command and f.path.search(parts.path)), None)
            if failure:
                failure.remaining -= 1
        if failure:
            if failure.type:
                return self._error(h, failure.status, failure.type, failure.message or "Mock failure.", failure.headers)
            return self._send(h, failure.status, failure.body if failure.body is not None
                              else {"error": {"type": "mock-error", "message": "Mock failure."}}, failure.headers)

        m = re.fullmatch(r"/v2/acts/([^/]+)/runs", parts.path)
        if h.command == "POST" and m:
            actor_id = m.group(1)
            with self.lock:
                n = self.next_id
                self.next_id += 1
            run_id, dataset_id = f"RUN{n:014d}", f"DS{n:015d}"
            options: dict[str, Any] = {
                "build": query.get("build", "latest"),
                "timeoutSecs": int(query["timeout"]) if "timeout" in query else 3600,
                "memoryMbytes": int(query["memory"]) if "memory" in query else 4096,
            }
            if "maxTotalChargeUsd" in query:
                options["maxTotalChargeUsd"] = float(query["maxTotalChargeUsd"])
            run = {"id": run_id, "actId": actor_id, "status": "RUNNING", "statusMessage": None, "startedAt": _now(),
                   "finishedAt": None, "defaultDatasetId": dataset_id, "defaultKeyValueStoreId": f"KV{run_id[3:]}",
                   "options": options, "polls": 0}
            with self.lock:
                self.runs[run_id] = run
                self.datasets[dataset_id] = self.scenario["rows"](actor_id, body)
            return self._send(h, 201, {"data": run})
        m = re.fullmatch(r"/v2/actor-runs/([^/]+)", parts.path)
        if h.command == "GET" and m:
            run = self.runs.get(m.group(1))
            if run is None:
                return self._error(h, 404, "record-not-found", "Actor run was not found")
            with self.lock:
                run["polls"] += 1
                finishing = run["status"] not in TERMINAL and not self.scenario["never_finish"] \
                    and run["polls"] >= self.scenario["polls_to_finish"]
                if finishing:
                    run["status"] = self.scenario["final_status"]
                    run["finishedAt"] = _now()
                    if self.scenario["finish_extras"]:
                        run.update(self.scenario["finish_extras"](run))
            if not finishing and int(query.get("waitForFinish", "0")) > 0 and run["status"] == "RUNNING":
                time.sleep(self.scenario["hold_ms"] / 1000)
            return self._send(h, 200, {"data": run})
        m = re.fullmatch(r"/v2/actor-runs/([^/]+)/abort", parts.path)
        if h.command == "POST" and m:
            run = self.runs.get(m.group(1))
            if run is None:
                return self._error(h, 404, "record-not-found", "Actor run was not found")
            with self.lock:
                if run["status"] not in TERMINAL:
                    run["status"] = self.scenario["abort_status"]
                    run["finishedAt"] = _now()
            return self._send(h, 200, {"data": run})
        m = re.fullmatch(r"/v2/datasets/([^/]+)/items", parts.path)
        if h.command == "GET" and m:
            rows = self.datasets.get(m.group(1))
            if rows is None:
                return self._error(h, 404, "record-not-found", "Dataset was not found")
            offset = int(query.get("offset", "0"))
            limit = int(query["limit"]) if "limit" in query else len(rows)
            page = rows[offset:offset + limit]
            if query.get("fields"):
                keep = query["fields"].split(",")
                page = [{k: r[k] for k in keep if k in r} for r in page]
            return self._send(h, 200, page, {
                "X-Apify-Pagination-Total": str(len(rows)),
                "X-Apify-Pagination-Offset": str(offset),
                "X-Apify-Pagination-Limit": str(limit),
                "X-Apify-Pagination-Count": str(len(page)),
            })
        return self._error(h, 404, "page-not-found", f"No route for {h.command} {parts.path}")


RowsFn = Callable[[str, Any], list[Any]]
