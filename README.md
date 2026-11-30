# Job Watcher

[![tests](https://github.com/ekschallenberg/Pacheco.com/actions/workflows/tests.yml/badge.svg)](https://github.com/ekschallenberg/Pacheco.com/actions/workflows/tests.yml)

A tool that watches the job market once a day. A GitHub Actions workflow pulls the open positions from 17 employers' public job boards, compares them with the day before, records what is new and what is gone, opens a GitHub Issue for the day, and publishes the result as an installable GitHub Pages site.

**Role watched:** financial analyst (FP&A, data/BI, credit, treasury and related analyst roles). Every posting the boards return is kept; the role only marks postings with `in_role`.

## Sources

Every board returns JSON to a request with no login. No board has more than 5,000 postings, so no search term is used.

| Source | Employer | Applicant tracking system |
|---|---|---|
| greenhouse-stripe | Stripe | Greenhouse |
| greenhouse-robinhood | Robinhood | Greenhouse |
| greenhouse-coinbase | Coinbase | Greenhouse |
| greenhouse-affirm | Affirm | Greenhouse |
| greenhouse-brex | Brex | Greenhouse |
| greenhouse-databricks | Databricks | Greenhouse |
| greenhouse-sofi | SoFi | Greenhouse |
| greenhouse-chime | Chime | Greenhouse |
| greenhouse-block | Block | Greenhouse |
| greenhouse-toast | Toast | Greenhouse |
| greenhouse-gusto | Gusto | Greenhouse |
| greenhouse-betterment | Betterment | Greenhouse |
| lever-palantir | Palantir | Lever |
| lever-spotify | Spotify | Lever |
| ashby-ramp | Ramp | Ashby |
| ashby-notion | Notion | Ashby |
| ashby-plaid | Plaid | Ashby |

## Title rule

`in_role` is `true` when the title does not match `engineer|scientist|developer|designer|sales|recruit` and either
(a) contains `FP&A` / `FP and A` / `financial planning`, or
(b) contains `analyst` or `analytics` **and** a field word: `financ`, `accounting`, `treasury`, `credit`, `investment`, `revenue`, `pricing`, `business intelligence`, `BI`, `data`, `strategy`, `risk`, `supply chain`, `planning`, `reporting`, `forecast`.
The rule lives in `jobwatcher/role.py`. Because the history is rebuilt from the raw files, changing it applies to every day.

## Rebuild the history file from the raw files

```bash
python -m jobwatcher.build
```

This reads only `data/raw/` (no network) and writes `data/history.csv`; running it again produces the same file.

## How a day works

`python -m jobwatcher.pipeline` (run by `.github/workflows/daily.yml`): fetch each source into `data/raw/<date>/<source>.json.gz` (a failing source writes no file and does not stop the run), rebuild `data/history.csv`, write `data/status.json`, open the day's Issue (titled with the UTC date, listing new and removed postings with links) and close the previous day's, then the workflow commits `data/`. A second run on the same day replaces that day's raw files and updates that day's Issue, so each day counts once.

## Files

| File | What it does |
|---|---|
| `jobwatcher/sources.py` | The watch list, each source's ATS and URL, and the fetch function |
| `jobwatcher/normalize.py` | Converts each ATS's JSON to the common columns |
| `jobwatcher/role.py` | The title rule |
| `jobwatcher/details.py` | Reads salary, degree, language and experience from each posting's description and writes `data/details.json` |
| `jobwatcher/build.py` | Builds `data/history.csv` and `data/details.json` from the raw files (first seen, last seen, removed, reopened) |
| `jobwatcher/status.py` | Builds `data/status.json` |
| `jobwatcher/issues.py` | Opens/updates the daily GitHub Issue and closes older ones |
| `jobwatcher/pipeline.py` | The daily run |
| `jobwatcher/paths.py` | Fixed data paths |
| `tests/` | pytest suite: conversion per source, title rule, first/last-seen and removed logic, posting highlights, the preferences rules (run under Node), pipeline and status |
| `.github/workflows/daily.yml` | Runs the pipeline once a day and commits the data |
| `.github/workflows/tests.yml` | Runs pytest on every push |
| `data/raw/<date>/<source>.json.gz` | What each source returned, compressed |
| `data/history.csv` | One row per posting |
| `data/details.json` | Posting highlights (salary, degree, language, experience) read from the descriptions |
| `data/status.json` | Describes the latest run |
| `index.html` | Today page: last run, source status, four counts, new and removed postings |
| `browse.html` | Browse page: role/all switch, employer/location/days-open filters, title search, sort, apply links, starred shortlist saved in the browser |
| `market.html` | Market page: six sections, each computed in the browser from the history file |
| `assets/app.js` | Shared navigation, the new-postings ticker, data loading, CSV parsing, service worker registration |
| `assets/market.js` | The Market calculations |
| `assets/preferences.js` | The rules behind the Browse page's **Matches My Preferences** tab (places, field, level, salary floor) |
| `assets/charts.js` | Inline SVG charts |
| `assets/style.css` | Shared fonts and colors |
| `assets/icon-192.png`, `assets/icon-512.png` | App icons |
| `manifest.webmanifest`, `sw.js` | Make the site installable and usable offline (last loaded data) |
| `requirements.txt` | `requests`, `pytest` |

## Ticker and posting highlights

- **Ticker:** a scrolling row under the page buttons on every page lists postings first seen in the last 7 days (newest first, first-run postings excluded). It pauses on hover and stops moving for visitors who prefer reduced motion.
- **Highlights:** each posting on the Browse page shows Salary, Degree, Language and Experience under the first-seen line. They are read from the description the job board returned (Greenhouse is requested with `content=true` so descriptions are included); Lever and Ashby pay fields are used first when present. An item the board does not state shows **Not Listed**. Salary is a pay range or hourly/annual pay (bonuses, relocation and funding amounts are ignored); degree is the level and field named; language needs a fluency cue; experience is years of work experience with the field when stated. The rules are in `jobwatcher/details.py` and are rebuilt from the raw files by `python -m jobwatcher.build`.

## Matches My Preferences

The Browse page has a **Matches My Preferences** tab. It applies the plain rules in `assets/preferences.js` in the browser every time the page loads, so new postings are checked automatically after each daily run. The rules: an office or hybrid role in New York, Chicago or Europe (roles that are only "Remote" never match); a finance title (wealth management is a favorite and is not filtered by the "not these jobs" list); early career (no senior, director or lead titles, and nothing that asks for more than 3 years of experience); no required language other than English; and pay of at least $70,000 a year when a salary is listed (hourly pay and unlisted pay are not filtered). Each match shows the place and early-career labels. The rules look at titles, locations and the highlights in `data/details.json`, so they are a first pass, not a read of the whole description. Edit the settings at the top of `assets/preferences.js` to change what matches.

## Shortlist import and export

The shortlist is stored in the browser. On the Browse page, **Import or Export Shortlist** accepts a code (`JW1:` followed by base64 of a JSON list of posting IDs) to star those postings, and **Copy My Shortlist Code** copies the current shortlist as a code so it can be moved to another browser. Postings in a code that are no longer in the history file are skipped and counted. A code contains only posting IDs.

## Data files

`data/history.csv` columns: `posting_id, source, source_id, employer, title, location, department, posted_date, url, in_role, first_run, first_seen, last_seen, status, removed_date`. Dates are UTC `YYYY-MM-DD`; a column a source does not provide (`posted_date`, `department`) is empty. `first_run` is `true` for a posting listed in its source's first raw file, so its real start date is unknown.

`data/details.json` maps `posting_id` to `{salary, degree, language, experience}`; a missing posting or key means Not Listed.

`data/status.json` keys: `run_time`, `first_run_date`, `days_with_success`, `open`, `new_today`, `removed_today`, `sources` (each with `name`, `ok`, `count`).

## Run it locally

```bash
pip install -r requirements.txt
python -m pytest
python -m jobwatcher.pipeline
python -m http.server   # then open http://localhost:8000
```

Built with Claude Code.
