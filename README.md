<a href="https://preternix.com"><img src="https://preternix.com/apple-touch-icon.png" alt="Preternix" width="56" height="56"></a>

# preternix

## Switch from Compass, Clockworks, Streamers or Apify in 10 seconds

**5x to 30x cheaper on the ten jobs below. $0 start fee. No login or cookies for the sites.** Change one call and keep your saved input:

```diff
- run = apify.actor("compass/crawler-google-places").call(run_input=saved_input)
+ run = client.drop_in("compass/crawler-google-places").call(saved_input)
```

| Job | You use today | Call | Starter | Business | Cheaper |
|---|---|---|---:|---:|---:|
| Google Maps places | `compass/crawler-google-places` | `client.google_maps.search()` | $3.00 to **$0.07** | $1.50 to **$0.05** | **30x** |
| Instagram posts | `apify/instagram-scraper` | `client.instagram.scrape()` | $2.30 to **$0.08** | $1.50 to **$0.08** | **18x** |
| TikTok videos | `clockworks/tiktok-scraper` | `client.tiktok.scrape()` | $3.00 to **$0.17** | $1.70 to **$0.15** | **11x** |
| YouTube videos | `streamers/youtube-scraper` | `client.youtube.scrape()` | $3.00 to **$0.25** | $2.40 to **$0.19** | **11x** |
| LinkedIn jobs | `curious_coder/linkedin-jobs-scraper` | `client.linkedin.jobs()` | $1.00 to **$0.055** | $1.00 to **$0.049** | **18x** |
| Facebook posts | `apify/facebook-posts-scraper` | `client.facebook.posts()` | $4.00 to **$0.45** | $2.00 to **$0.34** | **5x** |
| Facebook comments | `apify/facebook-comments-scraper` | `client.facebook.comments()` | $2.00 to **$0.15** | $1.40 to **$0.12** | **11x** |
| Meta Ad Library ads | `curious_coder/facebook-ads-library-scraper` | `client.meta_ads.search()` | $0.75 to **$0.13** | $0.75 to **$0.10** | **5x** |
| Reddit posts | `automation-lab/reddit-scraper` | `client.reddit.search()` | $1.00 to **$0.07** | $0.60 to **$0.05** | **12x** |
| Amazon products | `junglee/Amazon-crawler` | `client.amazon.products()` | $4.00 to **$0.25** | $3.00 to **$0.19** | **15x** |

USD per 1,000 results, Apify Store list prices checked December 24, 2026. "Cheaper" is the smallest gap over the Free, Starter, Scale and Business plans, rounded down, before start fees and add-ons.

Run 23 Apify Actors from Python. Start a search, page through the results or reattach to a run by ID. The SDK requires Python 3.10+ and has no runtime dependencies.

- **Inputs** follow the bundled Apify schemas. Your editor can check field names and allowed values before you start a paid run.
- **Billing** defaults to a cap of 5 USD per run. The quick start caps one run at 0.10 USD. Apify bills the account linked to your token.
- **Retries** cover reads and failures known to occur before a run starts. If a start request times out, check Apify Console before starting another run.
- **Migration** supports column mappings for 20 Actors. Use `compat="rival"` to map results to their column names and check the mapping before switching pipelines.

## Install

```bash
python -m pip install preternix
```

Set your Apify API token as `APIFY_TOKEN`, or pass it to `PreternixClient(token=token)` from a secret store.

## Quick start

```python
from preternix import PreternixClient

client = PreternixClient()  # reads APIFY_TOKEN

run = client.google_maps.search({
    "searchStringsArray": ["dentist"],
    "locationQuery": "Austin, TX, USA",
    "maxCrawledPlacesPerSearch": 5,
}, max_total_charge_usd=0.10)

for place in run.items():
    print(place["title"], place.get("phone"), place.get("website"))
```

The method starts the run, waits for it to finish and returns a `Run`. `run.items()` pages through the results; `run.collect()` returns them as one list.

Save `run.id` to read these results again with `client.run(run.id)`. This retrieves the existing run without starting another paid search.

Each line below starts a separate run with the default cap of 5 USD. Pick one to try with the same client.

```python
videos = client.tiktok.search({"keywords": ["skincare routine"], "maxVideosPerKeyword": 200})
transcripts = client.youtube.transcripts({"urls": ["https://www.youtube.com/watch?v=IELMSD2kdmk"]})
jobs = client.linkedin.jobs({"keywords": "data engineer", "location": "Berlin", "postedWithin": "pastWeek"})
posts = client.reddit.search({"searches": ["espresso grinder"], "maxResults": 500})
ads = client.meta_ads.search({"searchQueries": ["running shoes"], "country": "US"})
products = client.amazon.products({"keywords": ["usb c hub"], "maxItemsPerStartUrl": 100})
reels = client.instagram_reels.search({"keywords": ["latte art"], "maxResultsPerKeyword": 100})
```

## Actors and methods

Prices are the list price per 1,000 result rows on the Apify Free and Business plans, read from the public Apify Store on December 24, 2026. There is no start fee and Apify platform usage is included. Facebook Posts Scraper also charges $0.15 (Free) or $0.12 (Business) per 1,000 comments when you turn on `includeComments`. Prices can change, so check each Actor's Store page.

<!-- BEGIN ACTORS -->
| Platform | Method | Preternix Actor | Actor ID | Per 1,000 rows, Free / Business | Column names `compat` can return |
|---|---|---|---|---:|---|
| Google Maps | `client.google_maps.search()` | [Google Maps Scraper](https://apify.com/deepmine/google-maps-scraper) | `tCSAxbHnQ5BBxJOFK` | $0.07 / $0.05 | `compass/crawler-google-places`, `lukaskrivka/google-maps-with-contact-details` |
| Google Maps | `client.google_maps.reviews()` | [Google Maps Reviews Scraper](https://apify.com/deepmine/google-maps-reviews-scraper) | `ncYI1IULrE3QcWDZj` | $0.035 / $0.025 | `compass/google-maps-reviews-scraper` |
| Instagram | `client.instagram.scrape()` | [Instagram Scraper](https://apify.com/deepmine/instagram-scraper) | `wUmOKV5HV0IaQ4r4d` | $0.08 / $0.08 | `apify/instagram-scraper` |
| Instagram | `client.instagram_reels.search()` | [Instagram Reels Search](https://apify.com/deepmine/instagram-reels-search) | `snzcjRT2aFXVctn7N` | $0.65 / $0.49 | `apify/instagram-reel-scraper` |
| Instagram | `client.instagram.profiles()` | [Instagram Profile Scraper](https://apify.com/deepmine/instagram-profile-scraper) | `1KZWzXLQKCUEM7zyC` | $0.49 / $0.45 | `apify/instagram-profile-scraper` |
| Instagram | `client.instagram.related()` | [Instagram Related Profiles Scraper](https://apify.com/deepmine/instagram-related-profiles) | `niC7VIZ1k3kvCIDvp` | $0.29 / $0.25 | none, Preternix columns only |
| TikTok | `client.tiktok.scrape()` | [TikTok Scraper](https://apify.com/deepmine/tiktok-scraper) | `vWLDh80tLmggRWba3` | $0.17 / $0.15 | `clockworks/tiktok-scraper` |
| TikTok | `client.tiktok.search()` | [TikTok Search API & Scraper: Video Search by Keyword](https://apify.com/deepmine/tiktok-search-api) | `1SpIR6vF0cL8oUfaU` | $0.15 / $0.12 | `xmolodtsov/tiktok-search-scraper` |
| TikTok | `client.tiktok.comments()` | [TikTok Comments Scraper](https://apify.com/deepmine/tiktok-comments-scraper) | `ta2wlC3ylMM9Gio8v` | $0.15 / $0.10 | `clockworks/tiktok-comments-scraper` |
| YouTube | `client.youtube.scrape()` | [YouTube Scraper](https://apify.com/deepmine/youtube-scraper) | `5VwXmeTWZgeo0fxXf` | $0.25 / $0.19 | `streamers/youtube-scraper` |
| YouTube | `client.youtube.transcripts()` | [YouTube Transcript Scraper](https://apify.com/deepmine/youtube-transcript-scraper) | `OWaOXhgz5ctv4lyHA` | $0.39 / $0.29 | `pintostudio/youtube-transcript-scraper` |
| YouTube | `client.youtube.captions()` | [YouTube Captions API](https://apify.com/deepmine/youtube-captions-api) | `NT1UycXdUM4S3eSxK` | $0.39 / $0.29 | none, Preternix columns only |
| LinkedIn | `client.linkedin.jobs()` | [LinkedIn Jobs Scraper](https://apify.com/deepmine/linkedin-jobs-search) | `0IXbIKrdAJaQ1rQVM` | $0.055 / $0.049 | `curious_coder/linkedin-jobs-scraper`, `valig/linkedin-jobs-scraper` |
| Google Jobs | `client.jobs.google()` | [Google Jobs Scraper](https://apify.com/deepmine/google-jobs-scraper) | `VPN5NmiGYyJmwG9Xd` | $0.25 / $0.19 | none, Preternix columns only |
| Job boards | `client.jobs.boards()` | [All-in-One Job Board Scraper](https://apify.com/deepmine/all-in-one-job-board-scraper) | `3e5hxoFyQQTjDtR0A` | $0.19 / $0.15 | none, Preternix columns only |
| Reddit | `client.reddit.search()` | [Reddit Scraper](https://apify.com/deepmine/reddit-scraper) | `avf0RUdxmNzcfNrQL` | $0.07 / $0.05 | `trudax/reddit-scraper-lite`, `automation-lab/reddit-scraper` |
| Reddit | `client.reddit.comments()` | [Reddit Comments Scraper](https://apify.com/deepmine/reddit-comments-scraper) | `ahyFINjmc7xFdFeLg` | $0.15 / $0.12 | none, Preternix columns only |
| Reddit | `client.reddit.subreddits()` | [Subreddit Scraper](https://apify.com/deepmine/subreddit-scraper) | `sh3I1h9R7jsOPPUOt` | $0.07 / $0.05 | none, Preternix columns only |
| Amazon | `client.amazon.products()` | [Amazon Scraper](https://apify.com/deepmine/amazon-scraper) | `GsN8igy4o34xIpKM8` | $0.25 / $0.19 | `junglee/amazon-crawler` |
| Facebook | `client.facebook.posts()` | [Facebook Posts Scraper](https://apify.com/deepmine/facebook-posts-scraper) | `XGivOUAkUfVQgA5h9` | $0.45 / $0.34 | `apify/facebook-posts-scraper` |
| Facebook | `client.facebook.comments()` | [Facebook Comments Scraper](https://apify.com/deepmine/facebook-comments-scraper) | `zr30S8WDFvgRPbIBF` | $0.15 / $0.12 | `apify/facebook-comments-scraper` |
| Meta Ad Library | `client.meta_ads.search()` | [Facebook (Meta) Ads Library Scraper](https://apify.com/deepmine/meta-ad-library) | `wzZZyjZ3cBiGxpCix` | $0.13 / $0.10 | `curious_coder/facebook-ads-library-scraper` |
| Google Search | `client.google_search.search()` | [Google Search Scraper](https://apify.com/deepmine/google-search-scraper) | `uc5ZtP1Rj3ehlCb5K` | $0.18 / $0.12 | `apify/google-search-scraper` |
<!-- END ACTORS -->

Need an Actor by name instead? `client.actor("google-maps-scraper")` accepts the Store name, `deepmine/<name>` or the Actor ID, and still calls by ID. `ACTORS` lists every Actor with its ID, prices and method.

## Spend caps and run options

Every method takes the Actor input first and options as keyword arguments:

```python
run = client.youtube.scrape(
    {"searchQueries": ["espresso"], "maxResults": 2000},
    max_total_charge_usd=1.5,
    timeout_secs=1800,
)
```

| Option | Default | What it does |
|---|---|---|
| `max_total_charge_usd` | `5` | Spend cap for the run in USD, sent to Apify. `math.inf` runs without a cap. |
| `memory_mbytes` | `512` | Run memory in MB, a power of 2 from 128 to 32768. |
| `timeout_secs` | Actor setting | Run time limit, enforced by Apify. |
| `wait_secs` | until finished | How long to wait. `0` returns as soon as the run has started. With `timeout_secs` set, the wait ends 30 seconds after it. |
| `abort_on_timeout` | `True` | Abort the run if the wait ends first, so it stops charging. |
| `build` | Actor default | Build tag or number, such as `"latest"`. |
| `compat` | off | `"rival"` or `"merge"`, see below. |
| `compat_actor` | first listed | Which Actor's column names `compat` returns. |

Set client-wide defaults once:

```python
client = PreternixClient(max_total_charge_usd=1, timeout_secs=3600)
```

Size a cap from the row count you want with `estimate_usd(actor, rows, plan)`:

```python
from preternix import estimate_usd

payload = {"searchStringsArray": ["dentist"], "locationQuery": "Austin, TX", "maxCrawledPlacesPerSearch": 5000}
cap = estimate_usd("google-maps-scraper", 5000)  # 0.35 (Free plan list price)
run = client.google_maps.search(payload, max_total_charge_usd=cap)
print(run.charged_usd, run.budget_reached)
```

When the cap is reached, Apify stops charging and the run ends with the rows it already has. `run.budget_reached` is `True` in that case and `run.charged_usd` reports what the run charged. Raise `max_total_charge_usd` to get more rows.

## Waiting, aborting and reading rows

```python
run = client.facebook.posts({"startUrls": [{"url": "https://www.facebook.com/nasa"}]}, wait_secs=0)
print(run.id, run.status)   # save this ID to resume polling later

# To cancel an active run instead of waiting, use run.abort().
later = client.run(run.id)
later.wait(wait_secs=600)

for row in later.items(page_size=1000, limit=5000, fields=["url", "text"]):
    print(row.get("url"))
```

`run.items()` reads the run's dataset page by page with `offset` and `limit`, so large runs never sit in memory at once.

## Errors

Every error derives from `PreternixError`.

| Error | When |
|---|---|
| `PreternixAuthError` | No token, or Apify refused it (HTTP 401 or 403). |
| `PreternixBudgetError` | Apify did not start the run because the account cannot pay for it (HTTP 402 or a usage limit). |
| `PreternixValidationError` | A wrong option or input, caught before anything is sent. Also a `ValueError`. |
| `PreternixRunError` | The run ended FAILED, ABORTED or TIMED-OUT. `error.run` still reads the rows it saved. |
| `PreternixTimeoutError` | The wait ended before the run finished. `error.aborted` tells whether the run was aborted. |
| `PreternixApiError` | Any other API answer, such as invalid input or an unknown run, after retries. |

```python
from preternix import PreternixRunError

try:
    client.tiktok.scrape({"hashtags": ["fyp"]}, wait_secs=900)
except PreternixRunError as error:
    saved = error.run.collect()  # rows saved before it stopped are already paid for
    raise
```

Error messages never contain your token.

## Retries

| Request | Retried on |
|---|---|
| Reading a run, its rows, or aborting it | HTTP 429, 500, 502, 503, 504 and network errors |
| Starting a run | HTTP 429 and connections that never opened |

Up to 4 retries wait longer each time, starting near half a second, and follow `Retry-After`. Tune them with `max_retries`, `retry_delay_ms`, `max_retry_delay_ms` and `request_timeout_secs`. If a run start fails after it may have reached Apify, the SDK does not resend it and the error says to check your runs first.

## Keep your column names: compat

Switching from another Apify Actor? `compat="rival"` returns rows with that Actor's column names and shapes, using the column maps bundled with the SDK:

```python
run = client.linkedin.jobs({"keywords": "data engineer"}, compat="rival")
rows = run.collect()  # rows[0]["companyName"], rows[0]["link"], ... as curious_coder/linkedin-jobs-scraper wrote them
```

- `compat="rival"`: only the columns of the Actor you used before.
- `compat="merge"`: every Preternix column, plus those column names next to them.
- `compat_actor`: for Actors that replace two (Google Maps, LinkedIn Jobs, Reddit), pick which one, for example `compat_actor="valig/linkedin-jobs-scraper"`. The type hints only accept Actors the method replaces.
- Change it per read: `run.collect(compat=False)` returns plain Preternix rows from the same run.
- Google Search rows stay one row per result. To group them into results pages like `apify/google-search-scraper`, pass them to `preternix.load_compat().to_rival_pages(rows)`.

Have a saved input for the old Actor? `drop_in` converts it and keeps the old column names:

```python
saved_clockworks_input = {"hashtags": ["espresso"], "resultsPerPage": 5}
drop_in = client.drop_in("clockworks/tiktok-scraper")
run = drop_in.call(saved_clockworks_input)  # runs deepmine/tiktok-scraper by its Actor ID
print(run.input_warnings)                   # every option that was renamed or left out, and why
rows = run.collect()                        # the column names your pipeline already reads
```

The column maps are also available on their own: `preternix.load_compat().normalize_rows(...)` and `.to_preternix_input(...)`.

## Rename-proof Actor IDs

Every Apify Actor has a permanent 17-character ID. The SDK always calls `/v2/acts/{actorId}/runs` with it, so your code keeps working even if an Actor's Store name changes later. The IDs are in the table above and in `ACTORS[name]["id"]`.

## Tests

```bash
python3 -m unittest   # offline suite against a local mock Apify API server
```

The suite never calls the real Apify API. It checks auth headers, Actor IDs, spend cap and memory parameters, paging, waiting, timeouts and aborts, budget and run errors, retries, and the column maps against their reference fixtures.

## FAQ

**Does the SDK cost anything?**
No. You pay each Actor's per-row price on your Apify account, exactly as when you run it in Apify Console.

**What happens when a run reaches its spend cap?**
It stops charging and ends with the rows it has. `run.budget_reached` tells you, and every row you got is complete.

**Can I run Actors without a spend cap?**
Yes: `max_total_charge_usd=math.inf` for one call, or on the client for every call.

**Is there an async client?**
Not yet. The client is thread-safe for separate runs, so you can start several runs from a thread pool, or start them with `wait_secs=0` and wait for each one later.

**Why 512 MB?**
It is the default memory of every one of these Actors. Memory does not change the per-row price, and a smaller run leaves more of your plan's memory free for other runs at the same time. Raise `memory_mbytes` if you need to.

## High volume

Running 100,000 rows a month or more, or need custom terms? Write to **enterprise@preternix.com**.

[Preternix](https://preternix.com). Web data infrastructure and applied compute systems.

## License

[MIT](./LICENSE)
