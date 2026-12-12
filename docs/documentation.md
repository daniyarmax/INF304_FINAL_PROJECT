# Project Documentation — What Makes a YouTube Video Popular in Kazakhstan?

_Topic E1, INF304 final project. This is the detailed technical reference: what every
piece of code does, how data flows through the pipeline, the database schema, and the
exact, real numbers produced as of 2026-12-12. For other angles on the same project, see:_

| Document | What it's for |
|---|---|
| `README.md` | Quickstart: setup, environment, how to run the pipeline |
| `docs/methodology.md` | Research design: question, sources, sampling, modelling plan, *why* |
| `docs/requirements_checklist.md` | Assignment grading checklist, item-by-item status |
| `docs/data_dictionary.csv` | Every column in every table: meaning, type, unit, source |
| `docs/cleaning_log.csv` / `docs/wrangling_log.csv` | Row counts affected by each cleaning/wrangling step |
| `docs/defence_script.md` | Defence presentation script, split into 3 parts, with Q&A prep |
| `analysis.ipynb` | The actual analysis: charts, aggregation, modelling, with findings |

---

## 1. What this project does, in one paragraph

The project collects its own data on 24 Kazakhstani YouTube channels across 6 content
categories (sport, comedy, podcast, show, series, politics) via the official YouTube Data
API v3, samples 610 videos published in the last 365 days, re-measures the same videos
daily to build a time series, combines the result with Kazakhstan's public-holiday
calendar (a second, independently-collected source), cleans and wrangles the data, and
analyses which video- and channel-level characteristics are associated with view counts —
an **observational** question, not a causal one.

---

## 2. Architecture: the pipeline end to end

```
config/channels_seed.csv (24 channels, hand-curated handles)
        │
        ▼
collection/collect_channels.py  ──► channels, categories tables (SQLite)
        │                            + data/interim/channel_resolution.csv (audit)
        ▼
collection/collect_videos.py    ──► videos table (first-collection snapshot)
        │                            + video_snapshots (first row per video)
        │                            + data/raw/youtube/<endpoint>/<run_id>/*.json (untouched)
        ▼
collection/collect_snapshots.py ──► video_snapshots (append-only, one run/day via launchd)
                                     (collection/collect_holidays.py runs independently,
                                      any time, not depending on the video pipeline)
        │
        ▼
src/cleaning.py    ──► data/clean/videos_clean.csv, data/clean/channels_clean.csv
        │                + docs/cleaning_log.csv
        ▼
src/wrangling.py   ──► data/clean/videos_with_holidays.csv  (merge, week-8 requirement)
        │                data/clean/snapshots_wide.csv       (reshape, week-8 requirement)
        │                + docs/wrangling_log.csv
        ▼
analysis.ipynb     ──► reports/figures/*.png  (charts, aggregation, modelling results)
```

Every arrow is a real, runnable step — not a diagram of intent. The database
(`database/youtube.db`) is the single source of truth that every later stage reads from;
nothing downstream re-touches the API.

---

## 3. Repository layout

```
config/
  settings.py            all paths and tunable parameters (one source of truth)
  channels_seed.csv       24 hand-curated channels: name, handle, channel_id, seed_group, kz_basis
collection/               one script per collection step (see section 4)
src/                       shared library code, imported by collection/ and analysis.ipynb
  database.py              SQLite schema + all read/write helpers
  youtube_client.py        polite, quota-aware, retrying HTTP client for the YouTube API
  language_detection.py    rule-based Kazakh/Russian/mixed classifier
  video_format.py          Short vs. regular vs. live heuristic
  utils.py                 logging, raw-JSON persistence, ISO-8601 duration parsing
  cleaning.py              the cleaning pipeline (types, missing, dupes, text, outliers, units, language)
  wrangling.py             the wrangling pipeline (merge with holidays, reshape snapshots)
scripts/
  build_data_dictionary.py  regenerates docs/data_dictionary.csv from a maintained column list
  daily_snapshot.sh         shell wrapper launchd calls once a day
  kz.inf304.snapshot.plist  macOS launchd job definition (10:00 daily)
data/
  raw/                     every API response, untouched, named by run_id — never edited
  interim/                 channel_resolution.csv (audit), collection_window.json, holidays_combined.csv
  clean/                   videos_clean.csv, channels_clean.csv, videos_with_holidays.csv, snapshots_wide.csv
database/youtube.db        SQLite database (see section 5 for schema)
analysis.ipynb             the notebook: visualisation, aggregation, modelling
reports/figures/           09 PNG charts produced by the notebook
docs/                      see the table in section 0 above
tests/                     25 offline unit tests (no network, no API key needed)
```

---

## 4. Module-by-module reference

### 4.1 `config/settings.py`
Every path (`RAW_YOUTUBE_DIR`, `CLEAN_DIR`, `DB_PATH`, ...) and every tunable constant
(`PUBLICATION_WINDOW_DAYS=365`, `MAX_VIDEOS_PER_CHANNEL=30`, `MAX_CHANNELS=60`,
`RANDOM_SEED=42`, `REQUEST_DELAY_SECONDS=1.0`, `DAILY_QUOTA_UNITS=10000`) lives here, read
once at import time. `YOUTUBE_API_KEY` is read from `.env` via `python-dotenv` and never
hard-coded. `ensure_directories()` creates every folder the pipeline writes to, called at
the start of every script.

### 4.2 `collection/collect_channels.py`
Reads `config/channels_seed.csv`. Resolves each row to a real channel via three methods,
in order: (a) explicit `channel_id` (batched 50 per call, 1 quota unit per batch), (b)
`@handle` via `forHandle` (1 unit each), (c) optional `--search-fallback` via
`search.list` (100 units each, flagged `resolved_needs_review` for a human to check).
Writes `channels`/`categories` tables and `data/interim/channel_resolution.csv` (one row
per seed entry: resolved / not_found / resolved_needs_review).
**Last real run (`20261212T113802Z`): 25 quota units, 24/24 channels resolved, 0 not_found.**

### 4.3 `collection/collect_videos.py`
For each channel: walks its uploads playlist (`playlistItems.list`, newest-first, 1 unit
per 50 items) collecting every video published inside a fixed 365-day window (the window
is frozen in `data/interim/collection_window.json` on first run, so a resumed run uses the
same window). Draws a **seeded random sample** (`random.Random(f"{SEED}-{channel_id}")`,
not just the newest videos) of up to 30 videos, then fetches full details
(`videos.list`, 50 IDs per call, parts `snippet,contentDetails,statistics,player`).
Progress is committed per channel (`channel_progress` table) so a quota-exhausted run
resumes the next day without re-fetching finished channels. `--pilot N` limits to the
first N channels (used for the Week-12 pilot requirement).
**Real runs: pilot (90 videos, 19 units) then full (520 more videos, 103 units) = 610 videos total, 122 units.**

### 4.4 `collection/collect_snapshots.py`
Re-fetches current `views`/`likes`/`comments` for every video already in the database and
appends a row to `video_snapshots` (never overwrites `videos`, which holds the
first-collection cross-sectional values used as the main-table observation). Refuses to
run twice on the same Asia/Almaty calendar day unless `--force` is passed. Deleted/private
videos are recorded with `is_available=0`, not silently dropped.
**First run (`20261212T114512Z`): 610 rows written, 13 quota units. Scheduled daily via
launchd from 2026-12-12 onward — this is the 14–21 day clock for the time-series
requirement (C10).**

### 4.5 `collection/collect_holidays.py`
Fetches Nager.Date's public-holiday API and cross-checks it against the `python-holidays`
package (which also encodes religious/transferred days off that Nager.Date omits). Writes
`holidays` (both sources, one row each — deliberately *not* deduplicated here, so the
cross-check itself is auditable) and `docs/holiday_source_crosscheck.csv`.
**Real run (`20261108T050521Z`): 26 Nager.Date rows + 41 python-holidays rows = 67 rows,
covering 42 unique dates for 2025–2026.**

### 4.6 `src/database.py`
SQLite schema (7 tables — see section 5) plus generic `_upsert()`/read helpers used by
every collection script. Design choices worth knowing: `videos.insert_videos()` never
overwrites an existing row (first-collection stats are the fixed cross-sectional
observation); `video_snapshots` has `UNIQUE(video_id, collected_at)` so re-running the
same collection can't duplicate a row, but a new day always appends; foreign keys are
enforced (`PRAGMA foreign_keys = ON`), so a snapshot for a video that doesn't exist yet is
rejected at the database level, not just in application code.

### 4.7 `src/youtube_client.py`
A single `YouTubeClient.get(endpoint, params, save_as=...)` call handles: throttling
(`REQUEST_DELAY_SECONDS` between requests), exponential-backoff retries on 429/5xx,
quota accounting against a local budget (stops before the real daily cap is hit), and
`QuotaExceededError` specifically for Google's own `quotaExceeded`/`dailyLimitExceeded`
response. Every successful response is saved untouched (`save_raw_json`, never overwrites
— appends a numeric suffix instead) under `data/raw/youtube/<endpoint>/<run_id>/`. The API
key is stripped from every saved file and every log line.

### 4.8 `src/language_detection.py`
Rule-based, not a statistical language-ID library (those are weak on short Kazakh text and
confuse it with Russian). Signals: Kazakh-only Cyrillic letters (ә ғ қ ң ө ұ ү һ і) and the
2021 Kazakh Latin alphabet are strong Kazakh evidence; plain Cyrillic without those letters
is *weak* Russian evidence (many Kazakh words have no special letters); Kazakh/Russian
stopword lists add further evidence; the uploader's declared `defaultAudioLanguage` is only
a weak tie-breaker. Title is weighted double over description. Labels:
`kazakh`/`russian`/`mixed`/`other`/`unknown`, each with a confidence score. The channel
name or declared country is **never** used as a signal. Applied to all 610 videos during
cleaning (not at collection time): 291 Russian, 280 Kazakh, 34 mixed, 3 unknown, 2 other.

### 4.9 `src/video_format.py`
No official "is this a Short" flag exists in the API, so a video counts as `short` only
when **both** duration ≤180s *and* the embed player is vertical (`embedHeight >
embedWidth`, from `part=player`); otherwise `regular`, unless `liveBroadcastContent` says
`live`/`upcoming`. Falls back to a `#shorts` text check only when player dimensions are
missing. Documented as a heuristic, not a ground truth. Result: 406 Shorts, 204 regular, 0
live or unknown in the current 610-video sample.

### 4.10 `src/cleaning.py` (see also `docs/cleaning_log.csv` for exact counts)
Eight ordered steps, each logged with rows-before/affected/after: **types** (parse
`published_at`, derive Asia/Almaty `publish_hour_local`/`publish_weekday_local`/
`publish_date_local`, cast counts to nullable `Int64`); **missing** (document, don't
impute, `default_audio_language` gaps); **duplicates** (0 found — the collection code
already prevents them); **text/PII** (strip whitespace; redact e-mails/phones, replace
URLs with `[url]` — 98/31/239 redactions respectively); **outliers** (flag, don't drop, 9
videos outside 1.5×IQR of `log1p(views)` *within their own `video_format` group* — dropping
viral videos would bias the exact popularity question this project studies);
**units/derived** (`duration_minutes`, `engagement_rate`, `video_age_days`, all via NumPy);
**language** (run `src.language_detection` — not done at collection time — and write the
result back into the `videos` table via `db.update_video_language`); **channels** (cast
counts, add `kz_basis_documented` flag). One real bug was found and fixed mid-build: some
descriptions wrote e-mails as `user@gmail. com` (a space before the TLD, an anti-autolink
trick) which the first regex missed; the regex was broadened and a follow-up check
confirmed no real PII was left (only legitimate public `@handle` social mentions remained).

### 4.11 `src/wrangling.py` (see also `docs/wrangling_log.csv`)
Two operations, both required by week 8 of the assignment: **merge** — `videos_clean` (left)
joined with the two holiday sources, first collapsed to one row per date (a day counts as
a holiday if *either* source says so), on `publish_date_local == date`; 30/610 videos
(4.9%) matched a holiday date, 20 of those an official public holiday. **Reshape** —
`video_snapshots` pivoted from long (one row per video per collection run) to wide (one
`views_<date>` column per Asia/Almaty calendar day); currently 1 date column, grows by one
automatically each day the snapshot cron runs.

### 4.12 `scripts/build_data_dictionary.py`
Not part of the collection/cleaning pipeline — a standalone generator for
`docs/data_dictionary.csv`. Maintains a flat list of `(table, column, meaning, type, unit,
source)` tuples for all 6 downstream tables (`videos_clean.csv`, `channels_clean.csv`,
`holidays`, `categories`, `videos_with_holidays.csv`, `snapshots_wide.csv`) and writes them
with `pandas.to_csv` (avoids hand-written-CSV comma bugs). Currently documents 72 columns.
Re-run it whenever a column is added, renamed, or removed; don't hand-edit the CSV.

### 4.13 `scripts/daily_snapshot.sh` + `kz.inf304.snapshot.plist`
The shell script `cd`s to the project root and runs `collect_snapshots.py`, logging to
`logs/daily_snapshot_cron.log`. The plist is a macOS launchd job (label
`kz.inf304.snapshot`) that fires it daily at 10:00 local time, resilient to the Mac being
asleep at that moment (launchd runs it on wake instead). Installed on 2026-12-12 via:
```
cp scripts/kz.inf304.snapshot.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/kz.inf304.snapshot.plist
```

### 4.14 `analysis.ipynb`
The only notebook (by design — see `docs/requirements_checklist.md`, section H, for why a
single notebook was chosen over the master prompt's 7). Structured as numbered **Parts**,
not strictly the course's week numbers, because several weeks' work already lives in
standalone scripts rather than notebook cells:
- **Part 1** — recap of collection/cleaning/wrangling with real numbers (no new
  computation; a narrative summary).
- **Part 2** — 7 charts (histogram, bar, box, scatter, heatmap, pie, +1 bonus bar), each
  with a title, axis labels, units, and a one-sentence finding in the markdown cell below.
- **Part 3** — aggregation: `groupby().agg()` with multiple functions, a `pivot_table`, a
  `crosstab`, one `transform` (within-category z-score), one `apply` (custom per-channel
  outlier-share statistic).
- **Part 4** — time series: explicit placeholder, blocked on the snapshot cron (started
  2026-12-12, needs 14–21 days).
- **Part 5** — modelling: `DummyRegressor` vs. `LinearRegression` vs.
  `RandomForestRegressor` on `log1p(views)`. Demonstrates *why* a single
  `GroupShuffleSplit` is untrustworthy with only 23 channels (negative R² for every
  model), then reports 5-fold `GroupKFold` instead (random forest: MAE≈1.43±0.14,
  R²≈0.23±0.17, beating both linear regression and the baseline on mean *and* stability),
  plus a feature-importance chart (duration ≈49%, subscriber count ≈12%, Russian-language
  flag ≈11%).
- **Part 6** — ethics/limitations write-up: explicit placeholder, not yet written.

Executes top-to-bottom with `jupyter nbconvert --to notebook --execute --inplace
analysis.ipynb`, 0 errors, as of 2026-12-12.

### 4.15 `tests/test_pipeline.py`
25 offline unit tests, no network and no API key required: ISO-8601 duration parsing,
Short/regular/live classification rules, Kazakh/Russian/mixed classification examples
(including an explicit test that channel name never changes the result), the raw-JSON
"never overwrite" guarantee, a full video-row → SQLite round trip (insert, duplicate
rejection, snapshot append semantics), foreign-key enforcement, holiday-period grouping,
and the HTTP client's retry/backoff/quota/key-redaction behaviour against a fake session
(no real network calls in tests).

---

## 5. Database schema (`database/youtube.db`)

Full column-level detail (every table, every column, its meaning/type/unit/source) is in
`docs/data_dictionary.csv` — this section is the short structural reference.

| Table | Grain | Real row count (2026-12-12) |
|---|---|---|
| `channels` | one row per resolved channel | 24 |
| `categories` | one row per YouTube video category (region KZ) | 31 |
| `videos` | one row per sampled video (first-collection stats) | 610 |
| `video_snapshots` | one row per video per collection run (append-only) | 1,220 |
| `holidays` | one row per (date, holiday name, source) | 67 |
| `collection_runs` | one row per script invocation (audit trail) | 7 |
| `channel_progress` | one row per channel (resumability bookkeeping) | 24 |

Key relationships: `videos.channel_id → channels.channel_id`,
`video_snapshots.video_id → videos.video_id` (foreign-key enforced),
`videos.category_id → categories.category_id` (not FK-enforced, since YouTube's category
list can change independently of when a video was collected).

---

## 6. Full run history (real, not illustrative)

| run_id | script | status | quota | rows written | notes |
|---|---|---|---|---|---|
| `20261108T050521Z` | `collect_holidays` | ok | 0 | 67 | years 2025–2026; 26 Nager.Date + 41 python-holidays |
| `20261206T174147Z` | `collect_channels` | error | 1 | 0 | ran before the API key was fixed (see section 7) |
| `20261212T111630Z` | `collect_channels` | error | 1 | 0 | same, after the channel-list pivot, before the key fix |
| `20261212T113802Z` | `collect_channels` | ok | 25 | 24 | all 24 seed channels resolved, 0 not_found |
| `20261212T114016Z` | `collect_videos` | ok | 19 | 90 | pilot run, first 3 channels |
| `20261212T114317Z` | `collect_videos` | ok | 103 | 520 | full run, remaining 21 channels |
| `20261212T114512Z` | `collect_snapshots` | ok | 13 | 610 | day-1 snapshot, all 610 videos |

Total quota spent so far: **161 units**, well inside the free 10,000-unit daily cap.

---

## 7. Notable incidents (kept here so they aren't re-discovered the hard way)

1. **Wrong credential type in `.env`.** `YOUTUBE_API_KEY` initially held an OAuth 2.0
   Client ID (`...apps.googleusercontent.com`), not an API key — Google returned
   `API_KEY_INVALID`. A real key is `AIzaSy...`-style, generated via **APIs & Services →
   Credentials → Create credentials → API key** in Google Cloud Console, not "OAuth client
   ID". Fixed 2026-12-12; see the two `error` rows in section 6 for when this was hit.
2. **Channel seed list was fully replaced, not appended, mid-project.** The original 66
   news/business/government/music channels were swapped out entirely for the current
   24-channel sport/comedy/podcast/show/series/politics list. If you see references to 55
   or 66 channels in older notes, they describe a state that no longer exists — the current
   `config/channels_seed.csv` is the only source of truth.
3. **Email-redaction regex gap.** `src/cleaning.py`'s first PII regex missed e-mails
   written as `user@gmail. com` (a deliberate space before the TLD, meant to dodge
   auto-linking). Found via a post-cleaning leftover-`@` check, fixed by allowing optional
   whitespace after the dot in `EMAIL_RE`. Always re-run that leftover-`@` sanity check
   after any regex change to this function.
4. **`classify_frame` crashes on NaN, not just missing strings.** Passing a pandas `NaN`
   (a float) into `src.language_detection.classify()`'s `or`-chain raises
   `AttributeError: 'float' object has no attribute 'lower'`, because NaN is *truthy* in
   Python. Worked around in `src/cleaning.py` by `.fillna("")` before calling
   `classify_frame`, without touching the tested `language_detection.py` module itself.

---

## 8. Reproducing everything from scratch

```bash
cd INF304_FINAL_PROJECT
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # paste a real AIzaSy... API key into YOUTUBE_API_KEY
.venv/bin/python -m pytest -q   # 25 tests, offline, should pass before touching the API

.venv/bin/python -m collection.collect_holidays --years 2025 2026
.venv/bin/python -m collection.collect_channels
.venv/bin/python -m collection.collect_videos --pilot 3   # cheap sanity check first
.venv/bin/python -m collection.collect_videos             # full run, resumable
.venv/bin/python -m collection.collect_snapshots          # repeat daily (launchd handles this)

.venv/bin/python -m src.cleaning
.venv/bin/python -m src.wrangling
.venv/bin/python -m scripts.build_data_dictionary

.venv/bin/jupyter nbconvert --to notebook --execute --inplace analysis.ipynb
```

Every step above writes a log line to `logs/<script_name>.log` and a row to
`collection_runs` (for the collection scripts), so a run's outcome is always auditable
after the fact, not just visible in the terminal at the time.
