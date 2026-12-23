"""Offline test suite for the preternix package against a real local mock of the Apify API.

Every test id (T01..T23) has a twin with the same id and title in ts/test/sdk.test.mjs.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
import unittest
import urllib.error
from pathlib import Path
from typing import Any
from unittest import mock

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(HERE))

import preternix  # noqa: E402
from preternix import (  # noqa: E402
    ACTORS,
    COMPAT_SHA256,
    DEFAULTS,
    PREVIOUS_ACTORS,
    PreternixApiError,
    PreternixAuthError,
    PreternixBudgetError,
    PreternixClient,
    PreternixError,
    PreternixRunError,
    PreternixTimeoutError,
    PreternixValidationError,
    __version__,
    estimate_usd,
    load_compat,
)
from preternix import _http  # noqa: E402
from mock_apify import TOKEN, MockApify  # noqa: E402

SOURCE = PKG.parent.parent / "t7501-dropin-migrator-v2"
CASES = json.loads((HERE / "fixtures/cases.json").read_text(encoding="utf-8"))
GOLDEN = json.loads((HERE / "fixtures/golden.json").read_text(encoding="utf-8"))
mapper = load_compat()

# The 23 Preternix Actors: SDK method, Store name, immutable Actor ID, list price per 1,000 rows (Free, Business).
EXPECTED = [
    ("google_maps", "search", "google-maps-scraper", "tCSAxbHnQ5BBxJOFK", 0.07, 0.05),
    ("google_maps", "reviews", "google-maps-reviews-scraper", "ncYI1IULrE3QcWDZj", 0.035, 0.025),
    ("instagram", "scrape", "instagram-scraper", "wUmOKV5HV0IaQ4r4d", 0.08, 0.08),
    ("instagram_reels", "search", "instagram-reels-search", "snzcjRT2aFXVctn7N", 0.65, 0.49),
    ("instagram", "profiles", "instagram-profile-scraper", "1KZWzXLQKCUEM7zyC", 0.49, 0.45),
    ("instagram", "related", "instagram-related-profiles", "niC7VIZ1k3kvCIDvp", 0.29, 0.25),
    ("tiktok", "scrape", "tiktok-scraper", "vWLDh80tLmggRWba3", 0.17, 0.15),
    ("tiktok", "search", "tiktok-search-api", "1SpIR6vF0cL8oUfaU", 0.15, 0.12),
    ("tiktok", "comments", "tiktok-comments-scraper", "ta2wlC3ylMM9Gio8v", 0.15, 0.1),
    ("youtube", "scrape", "youtube-scraper", "5VwXmeTWZgeo0fxXf", 0.25, 0.19),
    ("youtube", "transcripts", "youtube-transcript-scraper", "OWaOXhgz5ctv4lyHA", 0.39, 0.29),
    ("youtube", "captions", "youtube-captions-api", "NT1UycXdUM4S3eSxK", 0.39, 0.29),
    ("linkedin", "jobs", "linkedin-jobs-search", "0IXbIKrdAJaQ1rQVM", 0.055, 0.049),
    ("jobs", "google", "google-jobs-scraper", "VPN5NmiGYyJmwG9Xd", 0.25, 0.19),
    ("jobs", "boards", "all-in-one-job-board-scraper", "3e5hxoFyQQTjDtR0A", 0.19, 0.15),
    ("reddit", "search", "reddit-scraper", "avf0RUdxmNzcfNrQL", 0.07, 0.05),
    ("reddit", "comments", "reddit-comments-scraper", "ahyFINjmc7xFdFeLg", 0.15, 0.12),
    ("reddit", "subreddits", "subreddit-scraper", "sh3I1h9R7jsOPPUOt", 0.07, 0.05),
    ("amazon", "products", "amazon-scraper", "GsN8igy4o34xIpKM8", 0.25, 0.19),
    ("facebook", "posts", "facebook-posts-scraper", "XGivOUAkUfVQgA5h9", 0.69, 0.49),
    ("facebook", "comments", "facebook-comments-scraper", "zr30S8WDFvgRPbIBF", 0.15, 0.12),
    ("meta_ads", "search", "meta-ad-library", "wzZZyjZ3cBiGxpCix", 0.13, 0.1),
    ("google_search", "search", "google-search-scraper", "uc5ZtP1Rj3ehlCb5K", 0.18, 0.12),
]
FAST = {"retry_delay_ms": 1, "max_retry_delay_ms": 5}


def make_client(m: MockApify, **options: Any) -> PreternixClient:
    return PreternixClient(TOKEN, base_url=m.url, **{**FAST, **options})


def starts(m: MockApify):
    return m.find("POST", r"^/v2/acts/[^/]+/runs$")


def polls(m: MockApify):
    return m.find("GET", r"^/v2/actor-runs/[^/]+$")


def aborts(m: MockApify):
    return m.find("POST", r"^/v2/actor-runs/[^/]+/abort$")


def pages(m: MockApify):
    return m.find("GET", r"^/v2/datasets/[^/]+/items$")


def sample_rows(pair_id: str) -> list[dict[str, Any]]:
    """Rows that fill every column a column map reads, so each map entry is exercised."""
    pair = mapper.PAIRS["pairs"][pair_id]
    row: dict[str, Any] = {key: f"{key}-value" for key in pair["output"].get("keep", [])}
    for entry in pair["output"].get("map", []):
        source = entry[1]
        if source == "*":
            continue
        candidates = [source] if isinstance(source, str) else [c[0] if isinstance(c, list) else c for c in source]
        for path in candidates:
            parts = path.split(".")
            cur = row
            for part in parts[:-1]:
                if not isinstance(cur.get(part), dict):
                    cur[part] = {}
                cur = cur[part]
            cur.setdefault(parts[-1], 42)
    return [row, {**row, "extraColumn": "kept in merge mode"}]


class SdkTests(unittest.TestCase):
    maxDiff = None

    def test_t01_bearer_token_header(self) -> None:
        """T01 sends the token as a Bearer header and never in the URL"""
        with MockApify() as m:
            run = make_client(m).google_maps.search({"searchStringsArray": ["dentist"], "locationQuery": "Austin, TX"})
            run.collect()
            self.assertGreaterEqual(len(m.requests), 3)
            for r in m.requests:
                self.assertEqual(r.headers["authorization"], f"Bearer {TOKEN}")
                self.assertNotIn(TOKEN, r.url)
                self.assertNotIn("token", r.query)

    def test_t02_missing_token_and_env(self) -> None:
        """T02 refuses to start without a token and reads APIFY_TOKEN"""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("APIFY_TOKEN", None)
            with self.assertRaises(PreternixAuthError):
                PreternixClient()
            with self.assertRaises(PreternixAuthError):
                PreternixClient("")
            for token in ("  ", "Bearer sample", "two\nlines"):
                with self.assertRaises(PreternixAuthError):
                    PreternixClient(token)
            os.environ["APIFY_TOKEN"] = "  " + TOKEN + "\n"
            with MockApify() as m:
                run = PreternixClient(base_url=m.url).tiktok.search({"keywords": ["skincare"]})
                self.assertEqual(run.status, "SUCCEEDED")
                self.assertEqual(starts(m)[0].headers["authorization"], f"Bearer {TOKEN}")

    def test_t03_auth_errors(self) -> None:
        """T03 maps HTTP 401 and 403 to PreternixAuthError without retries and hides the token"""
        with MockApify() as m:
            bad = PreternixClient("wrong-token", base_url=m.url, **FAST)
            with self.assertRaises(PreternixAuthError) as ctx:
                bad.reddit.search({"searches": ["rust"]})
            self.assertIsInstance(ctx.exception, PreternixError)
            self.assertEqual(ctx.exception.http_status, 401)
            self.assertEqual(len(m.requests), 1)
            m.fail("POST", r"/runs$", 403, type="insufficient-permissions", message=f"Token {TOKEN} cannot run this Actor")
            with self.assertRaises(PreternixAuthError) as ctx:
                make_client(m).reddit.search({"searches": ["rust"]})
            self.assertEqual(ctx.exception.http_status, 403)
            self.assertNotIn(TOKEN, str(ctx.exception))
            self.assertIn("***", str(ctx.exception))
            self.assertEqual(len(m.requests), 2)

    def test_t04_immutable_actor_ids(self) -> None:
        """T04 every method starts its Actor by immutable Actor ID"""
        with MockApify() as m:
            client = make_client(m)
            for res, method, _name, actor_id, _free, _business in EXPECTED:
                payload = {"queries": ["coffee"]} if res == "google_search" or (res, method) == ("jobs", "google") else {}
                run = getattr(getattr(client, res), method)(payload, wait_secs=0)
                self.assertEqual(run.actor_id, actor_id)
                self.assertEqual(starts(m)[-1].path, f"/v2/acts/{actor_id}/runs")
            self.assertEqual(len(starts(m)), 23)
            for ref in ("google-maps-scraper", "deepmine/google-maps-scraper", "deepmine~google-maps-scraper",
                        "tCSAxbHnQ5BBxJOFK", "https://apify.com/deepmine/google-maps-scraper"):
                client.actor(ref).start({"searchStringsArray": ["cafe"]})
                self.assertEqual(starts(m)[-1].path, "/v2/acts/tCSAxbHnQ5BBxJOFK/runs")
            self.assertTrue(all("~" not in r.path and "deepmine" not in r.path for r in m.requests))
            with self.assertRaises(PreternixValidationError):
                client.actor("compass/crawler-google-places")

    def test_t05_catalog_parity(self) -> None:
        """T05 catalog matches the 23 Actor IDs, 20 previous Actors and Dec 17 prices"""
        self.assertEqual(len(ACTORS), 23)
        self.assertEqual(len(PREVIOUS_ACTORS), 20)
        for res, method, name, actor_id, free, business in EXPECTED:
            a = ACTORS[name]
            self.assertEqual(a["id"], actor_id)
            self.assertEqual(a["method"], f"{res}.{method}")
            self.assertEqual(a["storeName"], f"deepmine/{name}")
            self.assertEqual(a["defaultMemoryMbytes"], 512)
            self.assertEqual(a["pricePer1000Usd"]["FREE"], free)
            self.assertEqual(a["pricePer1000Usd"]["GOLD"], business)
        for p in PREVIOUS_ACTORS.values():
            self.assertEqual(ACTORS[p["replacedBy"]]["id"], p["replacedById"])
            self.assertIn(p["actor"], ACTORS[p["replacedBy"]]["compatActors"])
        for a in ACTORS.values():
            self.assertNotRegex(f"{a['name']} {a['title']}", re.compile(r"onlyfans|fansly|adult|nsfw", re.I))
        if not SOURCE.is_dir():
            return
        catalog = json.loads((SOURCE / "data/catalog.json").read_text(encoding="utf-8"))
        snap = json.loads((SOURCE / "data/live-snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(len(catalog["rivals"]), 20)
        for r in catalog["rivals"]:
            p = PREVIOUS_ACTORS[r["rival"]]
            self.assertEqual([p["actorId"], p["replacedById"], ACTORS[p["replacedBy"]]["storeName"]],
                             [r["rivalId"], r["targetId"], r["target"]])
        native = json.loads((PKG.parent / "tools/native-snapshot.json").read_text(encoding="utf-8"))
        for a in ACTORS.values():
            live = snap["actors"].get(a["storeName"]) or native["actors"][a["storeName"]]
            self.assertEqual(not a["compatActors"], a["storeName"] in native["actors"], a["storeName"])
            self.assertEqual(live["id"], a["id"])
            for event, info in live["pricing"]["events"].items():
                for tier in ("FREE", "BRONZE", "SILVER", "GOLD"):
                    self.assertEqual(a["events"][event]["usd"][tier], float(info["usd"][tier]))
        readme = (SOURCE / "README.md").read_text(encoding="utf-8")
        table = readme.split("<!-- BEGIN SUPPORTED -->")[1].split("<!-- END SUPPORTED -->")[0]
        for line in [l for l in table.splitlines() if l.startswith("| ") and "`deepmine/" in l]:
            cells = [c.strip() for c in line.split("|")]
            actor_id = cells[4].replace("`", "")
            free, business = (float(s.replace("$", "")) for s in cells[6].replace("*", "").split(" / "))
            a = next(x for x in ACTORS.values() if x["id"] == actor_id)
            self.assertEqual([a["pricePer1000Usd"]["FREE"], a["pricePer1000Usd"]["GOLD"]], [free, business], line)

    def test_readme_opening_table_quotes_the_catalog_prices(self) -> None:
        """The side-by-side table at the top of the README matches the bundled prices and methods"""
        lead = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8").split("## Install")[0]
        rows = re.findall(r"^\| [^|]+ \| `([^`]+)` \| `client\.([\w.]+)\(\)` \| \$[\d.]+ to \*\*\$([\d.]+)\*\* \| \$[\d.]+ to \*\*\$([\d.]+)\*\* \| \*\*\d+x\*\* \|$", lead, re.M)
        self.assertEqual(len(rows), 10)
        for previous, method, starter, business in rows:
            actor = ACTORS[PREVIOUS_ACTORS[previous.lower()]["replacedBy"]]
            self.assertEqual(actor["method"], method)
            self.assertEqual([actor["pricePer1000Usd"]["BRONZE"], actor["pricePer1000Usd"]["GOLD"]], [float(starter), float(business)], previous)

    def test_t06_defaults(self) -> None:
        """T06 sends 512 MB memory, a 5 USD spend cap and the input as JSON by default"""
        with MockApify() as m:
            payload = {"keywords": "data engineer", "location": "Berlin", "maxResults": 50}
            make_client(m).linkedin.jobs(payload)
            start = starts(m)[0]
            self.assertEqual(start.query, {"memory": "512", "maxTotalChargeUsd": "5"})
            self.assertEqual(start.body, payload)
            self.assertTrue(start.headers["content-type"].startswith("application/json"))
            self.assertEqual(DEFAULTS["memory_mbytes"], 512)
            self.assertEqual(DEFAULTS["max_total_charge_usd"], 5)

    def test_t07_option_overrides(self) -> None:
        """T07 per-call and client options override the defaults"""
        with MockApify() as m:
            client = make_client(m)
            client.amazon.products({"keywords": ["usb c hub"]}, max_total_charge_usd=2.5, memory_mbytes=1024,
                                   timeout_secs=120, build="beta")
            self.assertEqual(starts(m)[-1].query, {"memory": "1024", "timeout": "120", "maxTotalChargeUsd": "2.5", "build": "beta"})
            client.amazon.products({}, max_total_charge_usd=math.inf)
            self.assertEqual(starts(m)[-1].query, {"memory": "512"})
            client.amazon.products({}, max_total_charge_usd=float("inf"))
            self.assertEqual(starts(m)[-1].query, {"memory": "512"})
            tuned = PreternixClient(TOKEN, base_url=m.url, max_total_charge_usd=1, memory_mbytes=256, timeout_secs=60)
            tuned.amazon.products({})
            self.assertEqual(starts(m)[-1].query, {"memory": "256", "timeout": "60", "maxTotalChargeUsd": "1"})
            uncapped = PreternixClient(TOKEN, base_url=m.url, max_total_charge_usd=math.inf)
            uncapped.amazon.products({})
            self.assertEqual(starts(m)[-1].query, {"memory": "512"})

    def test_t08_validation(self) -> None:
        """T08 rejects bad options before sending anything"""
        with MockApify() as m:
            client = make_client(m)
            bad: list[tuple[Any, dict[str, Any]]] = [
                ({}, {"memory_mbytes": 300}), ({}, {"memory_mbytes": 64}), ({}, {"memory_mbytes": 65536}),
                ({}, {"max_total_charge_usd": 0}), ({}, {"max_total_charge_usd": -1}),
                ({}, {"max_total_charge_usd": float("nan")}), ({}, {"max_total_charge_usd": "5"}),
                ({}, {"timeout_secs": 0}), ({}, {"wait_secs": -1}), ({}, {"compat": "bogus"}),
                ({}, {"compat": "rival", "compat_actor": "apify/instagram-scraper"}), (["not", "an", "object"], {}),
            ]
            for payload, options in bad:
                with self.assertRaises(PreternixValidationError, msg=repr(options)):
                    client.google_maps.search(payload, **options)
            with self.assertRaises(PreternixValidationError):
                PreternixClient(TOKEN, memory_mbytes=100)
            with self.assertRaises(PreternixValidationError):
                PreternixClient(TOKEN, max_total_charge_usd=0)
            self.assertEqual(len(m.requests), 0)

    def test_t09_budget_refusals(self) -> None:
        """T09 maps HTTP 402 and usage-limit refusals to PreternixBudgetError without retries"""
        with MockApify() as m:
            client = make_client(m)
            m.fail("POST", r"/runs$", 402, type="not-enough-usage-to-run-paid-actor", message="You do not have enough usage left.")
            with self.assertRaises(PreternixBudgetError) as ctx:
                client.youtube.transcripts({"urls": ["https://www.youtube.com/watch?v=IELMSD2kdmk"]})
            self.assertEqual(ctx.exception.http_status, 402)
            self.assertEqual(ctx.exception.type, "not-enough-usage-to-run-paid-actor")
            self.assertEqual(len(starts(m)), 1)
            m.fail("POST", r"/runs$", 400, type="max-total-charge-usd-below-minimum", message="The spend cap is below the minimum.")
            with self.assertRaises(PreternixBudgetError):
                client.youtube.transcripts({})
            self.assertEqual(len(starts(m)), 2)
            self.assertEqual(len(m.runs), 0)

    def test_t10_charged_usd_and_budget_reached(self) -> None:
        """T10 reports charged USD and whether the spend cap stopped the run"""
        pricing = {"pricingModel": "PAY_PER_EVENT", "pricingPerEvent": {"actorChargeEvents": {
            "apify-default-dataset-item": {"eventTitle": "Place", "eventPriceUsd": 0.00007}}}}
        count = {"n": 71428}
        extras = lambda run: {"chargedEventCounts": {"apify-default-dataset-item": count["n"]}, "pricingInfo": pricing}  # noqa: E731
        with MockApify(finish_extras=extras) as m:
            client = make_client(m)
            capped = client.google_maps.search({"searchStringsArray": ["dentist"]})
            self.assertEqual(capped.max_total_charge_usd, 5)
            self.assertEqual(capped.charged_usd, 4.99996)
            self.assertTrue(capped.budget_reached)
            count["n"] = 1000
            small = client.google_maps.search({"searchStringsArray": ["dentist"]})
            self.assertEqual(small.charged_usd, 0.07)
            self.assertFalse(small.budget_reached)
            uncapped = client.google_maps.search({}, max_total_charge_usd=math.inf)
            self.assertIsNone(uncapped.max_total_charge_usd)
            self.assertFalse(uncapped.budget_reached)

    def test_t11_pagination(self) -> None:
        """T11 pages through every dataset row with offset and limit"""
        rows = [{"i": i} for i in range(2345)]
        with MockApify(rows=lambda actor_id, body: rows) as m:
            run = make_client(m).tiktok.scrape({"hashtags": ["fyp"]})
            self.assertEqual([r["i"] for r in run.items()], [r["i"] for r in rows])
            self.assertEqual([(p.query["offset"], p.query["limit"], p.query["skipHidden"]) for p in pages(m)],
                             [("0", "1000", "true"), ("1000", "1000", "true"), ("2000", "1000", "true")])
            before = len(pages(m))
            limited = run.collect(limit=1500, page_size=1000)
            self.assertEqual(len(limited), 1500)
            self.assertEqual([(p.query["offset"], p.query["limit"]) for p in pages(m)[before:]], [("0", "1000"), ("1000", "500")])
            tail = run.collect(offset=2300, page_size=100)
            self.assertEqual([r["i"] for r in tail], [r["i"] for r in rows[2300:]])
            picked = run.collect(limit=2, fields=["i"])
            self.assertEqual(pages(m)[-1].query["fields"], "i")
            self.assertEqual(len(picked), 2)

    def test_t12_wait_polling(self) -> None:
        """T12 waits with waitForFinish polls until the run succeeds"""
        with MockApify(polls_to_finish=3) as m:
            client = make_client(m)
            run = client.facebook.posts({"startUrls": [{"url": "https://www.facebook.com/nasa"}]})
            self.assertEqual(run.status, "SUCCEEDED")
            self.assertTrue(run.succeeded)
            self.assertEqual(len(polls(m)), 3)
            for p in polls(m):
                self.assertEqual(p.query["waitForFinish"], "60")
            started = client.facebook.comments({"startUrls": [{"url": "https://www.facebook.com/nasa/posts/1"}]}, wait_secs=0)
            self.assertEqual(started.status, "RUNNING")
            started.wait()
            self.assertEqual(started.status, "SUCCEEDED")

    def test_t13_timeout_aborts(self) -> None:
        """T13 aborts the run when the wait times out"""
        with MockApify(never_finish=True) as m:
            began = time.monotonic()
            with self.assertRaises(PreternixTimeoutError) as ctx:
                make_client(m).meta_ads.search({"searchQueries": ["running shoes"]}, wait_secs=0.3)
            err = ctx.exception
            self.assertIsInstance(err, PreternixRunError)
            self.assertTrue(err.aborted)
            self.assertEqual(err.run.status, "ABORTED")
            self.assertEqual(err.run_status, "ABORTED")
            self.assertLess(time.monotonic() - began, 5)
            self.assertEqual(len(aborts(m)), 1)
            self.assertNotIn("gracefully", aborts(m)[0].query)
        with MockApify(never_finish=True, abort_status="SUCCEEDED") as m:
            run = make_client(m).meta_ads.search({"searchQueries": ["trail shoes"]}, wait_secs=0.2)
            self.assertEqual(run.status, "SUCCEEDED")
            self.assertEqual(len(aborts(m)), 1)

    def test_t14_timeout_without_abort(self) -> None:
        """T14 keeps the run going when abortOnTimeout is false and can reattach to it"""
        with MockApify(never_finish=True) as m:
            client = make_client(m, abort_on_timeout=True)
            with self.assertRaises(PreternixTimeoutError) as ctx:
                client.instagram_reels.search({"keywords": ["latte art"]}, wait_secs=0.2, abort_on_timeout=False)
            self.assertFalse(ctx.exception.aborted)
            self.assertEqual(ctx.exception.run.status, "RUNNING")
            self.assertEqual(len(aborts(m)), 0)
            again = client.run(ctx.exception.run.id)
            self.assertEqual(again.status, "RUNNING")
            self.assertEqual(again.actor_name, "instagram-reels-search")
            again.abort()
            self.assertEqual(again.status, "ABORTED")

    def test_t15_explicit_abort(self) -> None:
        """T15 run.abort() aborts a running run, gracefully when asked"""
        with MockApify(never_finish=True) as m:
            run = make_client(m).youtube.scrape({"searchQueries": ["espresso"]}, wait_secs=0)
            self.assertFalse(run.finished)
            run.abort(gracefully=True)
            self.assertEqual(run.status, "ABORTED")
            self.assertTrue(run.finished)
            self.assertEqual([(a.path, a.query.get("gracefully")) for a in aborts(m)],
                             [(f"/v2/actor-runs/{run.id}/abort", "true")])

    def test_t16_failed_runs(self) -> None:
        """T16 throws PreternixRunError for FAILED and TIMED-OUT runs and keeps their rows readable"""
        for status in ("FAILED", "TIMED-OUT"):
            with MockApify(final_status=status, finish_extras=lambda run: {"statusMessage": "Something broke"}) as m:
                with self.assertRaises(PreternixRunError) as ctx:
                    make_client(m).reddit.search({"searches": ["espresso"]})
                err = ctx.exception
                self.assertNotIsInstance(err, PreternixTimeoutError)
                self.assertEqual(err.run_status, status)
                self.assertIn("Something broke", str(err))
                self.assertEqual(err.run.collect(), [{"n": 1}, {"n": 2}, {"n": 3}])

    def test_t17_retries(self) -> None:
        """T17 retries reads and rate limits but never repeats a run start that may have reached Apify"""
        with MockApify() as m:
            client = make_client(m)
            m.fail("GET", r"^/v2/actor-runs/[^/]+$", 500)
            m.fail("GET", r"^/v2/actor-runs/[^/]+$", 503)
            run = client.google_search.search({"queries": ["coffee"]})
            self.assertEqual(run.status, "SUCCEEDED")
            self.assertEqual(len(polls(m)), 3)

            m.fail("GET", r"/items$", 429, type="rate-limit-exceeded", headers={"Retry-After": "1"})
            began = time.monotonic()
            self.assertEqual(len(run.collect()), 3)
            self.assertGreaterEqual(time.monotonic() - began, 0.9, "Retry-After was not honored")

            m.fail("POST", r"/runs$", 500)
            with self.assertRaises(PreternixApiError) as ctx:
                client.google_search.search({"queries": ["tea"]})
            self.assertIn("may have started", str(ctx.exception))
            self.assertEqual(len(starts(m)), 2)

            m.fail("POST", r"/runs$", 429, type="rate-limit-exceeded")
            before = len(m.runs)
            client.google_search.search({"queries": ["matcha"]})
            self.assertEqual(len(starts(m)), 4)
            self.assertEqual(len(m.runs), before + 1)

        real = _http._urlopen
        with MockApify() as m:
            calls = {"n": 0}

            def refused_once(req: Any, timeout: float) -> Any:
                calls["n"] += 1
                if calls["n"] == 1:
                    raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
                return real(req, timeout=timeout)

            with mock.patch.object(_http, "_urlopen", refused_once):
                make_client(m).tiktok.comments({"videos": ["https://www.tiktok.com/@a/video/1"]}, wait_secs=0)
            self.assertEqual(len(m.runs), 1)

            def reset_on_start(req: Any, timeout: float) -> Any:
                if req.get_method() == "POST":
                    raise ConnectionResetError(104, "Connection reset by peer")
                return real(req, timeout=timeout)

            with mock.patch.object(_http, "_urlopen", reset_on_start):
                with self.assertRaises(PreternixApiError) as ctx:
                    make_client(m).tiktok.comments({})
            self.assertIn("may have started", str(ctx.exception))
            self.assertEqual(len(m.runs), 1)

    def test_t18_api_errors(self) -> None:
        """T18 maps invalid input and unknown runs to PreternixApiError with the Apify message"""
        with MockApify() as m:
            client = make_client(m)
            m.fail("POST", r"/runs$", 400, type="invalid-input", message="Input is not valid: Field input.queries is required")
            with self.assertRaises(PreternixApiError) as ctx:
                client.google_search.search({"queries": []})
            self.assertEqual(ctx.exception.http_status, 400)
            self.assertEqual(ctx.exception.type, "invalid-input")
            self.assertIn("Field input.queries is required", str(ctx.exception))
            self.assertEqual(len(starts(m)), 1)
            with self.assertRaises(PreternixApiError) as ctx:
                client.run("NOPE0000000000000")
            self.assertEqual(ctx.exception.http_status, 404)

    def test_t19_golden_compat(self) -> None:
        """T19 compat returns the exact golden columns of the Actor used before"""
        rows_for: dict[str, Any] = {"rows": []}
        with MockApify(rows=lambda actor_id, body: rows_for["rows"]) as m:
            client = make_client(m)
            self.assertEqual(len(GOLDEN), 11)
            for pair_id, case in CASES.items():
                previous = mapper.PAIRS["pairs"][pair_id]["rival"]
                name = PREVIOUS_ACTORS[previous]["replacedBy"]
                rows_for["rows"] = case["ourRows"]
                run = client.actor(name).call({}, compat="rival", compat_actor=previous)
                self.assertEqual(run.collect(), GOLDEN[pair_id]["rivalRows"], f"{pair_id} rival")
                self.assertEqual(run.collect(compat="merge"), GOLDEN[pair_id]["mergeRows"], f"{pair_id} merge")
                self.assertEqual(run.collect(compat=False), case["ourRows"], f"{pair_id} plain")
            rows_for["rows"] = CASES["curious-coder-linkedin-jobs-scraper"]["ourRows"]
            plain = client.linkedin.jobs({"keywords": "data"})
            self.assertEqual(plain.collect(), rows_for["rows"])
            by_default = client.linkedin.jobs({"keywords": "data"}, compat="rival")
            self.assertEqual(by_default.collect(), GOLDEN["curious-coder-linkedin-jobs-scraper"]["rivalRows"])

    def test_t20_compat_all_previous_actors(self) -> None:
        """T20 compat matches the bundled column mapper for all 20 previous Actors"""
        data = (PKG / "preternix/_vendor/preternix_compat.py").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), COMPAT_SHA256)
        if SOURCE.is_dir():
            self.assertEqual(data, (SOURCE / "compat/preternix_compat.py").read_bytes())
        self.assertEqual(len(mapper.list_pairs()), 20)
        rows_for: dict[str, Any] = {"rows": []}
        with MockApify(rows=lambda actor_id, body: rows_for["rows"]) as m:
            client = make_client(m)
            for p in PREVIOUS_ACTORS.values():
                rows_for["rows"] = sample_rows(mapper.pair_for(p["actor"]))
                run = client.actor(p["replacedBy"]).call({}, compat="rival", compat_actor=p["actor"])
                got = run.collect()
                self.assertEqual(got, mapper.normalize_rows(p["actor"], rows_for["rows"]), p["actor"])
                self.assertTrue(got[0], f"{p['actor']} mapped no columns")
                self.assertEqual(run.collect(compat="merge"), mapper.normalize_rows(p["actor"], rows_for["rows"], mode="merge"))

    def test_t21_drop_in(self) -> None:
        """T21 dropIn converts a saved input, runs the replacement by ID and keeps the old columns"""
        rows = CASES["valig-linkedin-jobs-scraper"]["ourRows"]
        with MockApify(rows=lambda actor_id, body: rows) as m:
            client = make_client(m)
            saved = {"title": "Data Engineer", "keywords": "data engineer", "location": "Berlin", "limit": 50,
                     "datePosted": "r86400", "companyName": "Acme", "easyApply": True, "splitByLocation": True}
            expected = mapper.to_preternix_input("valig/linkedin-jobs-scraper", saved)
            drop = client.drop_in("valig~linkedin-jobs-scraper")
            self.assertEqual(drop.actor["id"], "0IXbIKrdAJaQ1rQVM")
            self.assertEqual(drop.convert_input(saved), {"input": expected["input"], "warnings": expected["warnings"]})
            self.assertEqual(len(m.requests), 0)
            run = drop.call(saved)
            start = starts(m)[0]
            self.assertEqual(start.path, "/v2/acts/0IXbIKrdAJaQ1rQVM/runs")
            self.assertEqual(start.body, expected["input"])
            self.assertEqual(start.query, {"memory": "512", "maxTotalChargeUsd": "5"})
            self.assertEqual(list(run.input_warnings), expected["warnings"])
            self.assertEqual(run.collect(), mapper.normalize_rows("valig/linkedin-jobs-scraper", rows))
            self.assertEqual(drop.call(saved, compat=False).collect(), rows)
            self.assertEqual(client.drop_in("https://apify.com/compass/crawler-google-places").actor["id"], "tCSAxbHnQ5BBxJOFK")
            with self.assertRaises(PreternixValidationError):
                client.drop_in("someone/unknown-scraper")

    def test_t22_estimate_usd(self) -> None:
        """T22 estimates list prices per plan for spend caps"""
        self.assertEqual(estimate_usd("google-maps-scraper", 100000), 7)
        self.assertEqual(estimate_usd("google-maps-scraper", 100000, "business"), 5)
        self.assertEqual(estimate_usd("linkedin-jobs-search", 100000, "business"), 4.9)
        self.assertEqual(estimate_usd("linkedin-jobs-search", 100000, "starter"), 5.5)
        self.assertEqual(estimate_usd("google-maps-reviews-scraper", 1234), 0.04319)
        self.assertEqual(estimate_usd("youtube-transcript-scraper", 0), 0)
        with self.assertRaises(PreternixValidationError):
            estimate_usd("google-maps-scraper", 10, "gold")
        with self.assertRaises(PreternixValidationError):
            estimate_usd("google-maps-scraper", -1)
        with self.assertRaises(PreternixValidationError):
            estimate_usd("unknown-actor", 10)

    def test_t23_user_agent(self) -> None:
        """T23 identifies itself with the SDK version in the User-Agent header"""
        pyproject = (PKG / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1), __version__)
        self.assertEqual(preternix.VERSION, __version__)
        with MockApify() as m:
            make_client(m, user_agent="my-app/2.1").google_maps.reviews({"placeIds": ["ChIJN1t_tDeuEmsRUsoyG83frY4"]}, wait_secs=0)
            self.assertEqual(m.requests[0].headers["user-agent"], f"preternix-sdk-python/{__version__} my-app/2.1")

    def test_t24_native_actors(self) -> None:
        """T24 Actors without a column map run with Preternix columns and refuse compat before starting"""
        with MockApify() as m:
            client = make_client(m)
            for name in ("instagram-related-profiles", "youtube-captions-api", "reddit-comments-scraper",
                         "subreddit-scraper", "google-jobs-scraper", "all-in-one-job-board-scraper"):
                self.assertEqual(tuple(ACTORS[name]["compatActors"]), ())
            with self.assertRaises(PreternixValidationError):
                client.reddit.comments({"startUrls": [{"url": "https://www.reddit.com/r/a/comments/1/"}]}, compat="rival")
            with self.assertRaisesRegex(PreternixValidationError, "no column map"):
                client.jobs.google({"queries": ["nurse"]}, compat="merge")
            self.assertEqual(len(starts(m)), 0)
            run = client.youtube.captions({"urls": ["https://www.youtube.com/watch?v=9bZkp7q19f0"]}, wait_secs=0)
            self.assertEqual(run.actor_id, "NT1UycXdUM4S3eSxK")
            self.assertEqual(starts(m)[-1].query, {"memory": "512", "maxTotalChargeUsd": "5"})


if __name__ == "__main__":
    unittest.main()
