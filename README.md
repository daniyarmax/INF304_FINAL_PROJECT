# What Makes YouTube Videos Popular in Kazakhstan?
### A Comparative Analysis of Kazakh- and Russian-Language Content — INF304 Final Project (topic E1)

This project collects its own data from the official YouTube Data API v3. It covers about 55 Kazakhstan-based channels and a random sample of up to 30 videos per channel from the last 12 months. The same videos are re-measured every day, and the data is combined with the Kazakhstan public-holiday calendar. The analysis looks at which video and channel characteristics are associated with views.

> **Status (2026-11-08):** the foundation, the collection code and the holiday source are in place. YouTube collection is waiting for an API key. See `docs/requirements_checklist.md`.

## Project structure

```
config/          settings.py (parameters), channels_seed.csv (candidate channels)
collection/      collection scripts (submitted as required)
  collect_channels.py   resolve channels → channels, categories
  collect_videos.py     sample videos per channel → videos (+ first snapshot)
  collect_snapshots.py  daily statistics → video_snapshots (append-only)
  collect_holidays.py   Kazakhstan holidays (second source)
src/             shared code: utils, database, youtube_client, language_detection, video_format
data/raw/        untouched API responses (JSON), never modified
data/interim/    intermediate files (channel resolution audit, collection window, holidays)
data/clean/      cleaned datasets used by the analysis
database/        youtube.db (SQLite)
analysis.ipynb   main notebook (runs top to bottom)
reports/         report.pdf, slides.pdf, figures/
docs/            requirements checklist, methodology, data dictionary, cleaning log
tests/           offline unit tests (fixtures are test-only, never used as data)
scripts/         daily snapshot runner + macOS launchd job
```

## Setup

```bash
cd INF304_FINAL_PROJECT
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # then put your key in .env
.venv/bin/python -m pytest -q # offline tests, no key needed
```

### API key (one-time, free)

1. Open https://console.cloud.google.com/ and create a project (for example `inf304-youtube`).
2. Go to **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Go to **APIs & Services → Credentials → Create credentials → API key**.
4. Optional but recommended: **restrict the key** to *YouTube Data API v3*.
5. Paste the key into `.env` as `YOUTUBE_API_KEY=...`. The `.env` file is git-ignored. Never put the key in code, the report or the slides.

## Running the collection

```bash
# 1. second source (no key needed)
.venv/bin/python -m collection.collect_holidays --years 2025 2026

# 2. channels (~70 quota units)
.venv/bin/python -m collection.collect_channels
#    review data/interim/channel_resolution.csv; fix handles in config/channels_seed.csv, re-run
#    optional: --search-fallback (100 units per unresolved channel)

# 3. pilot (week-12 requirement: 50+ rows)
.venv/bin/python -m collection.collect_videos --pilot 3

# 4. full collection (resumable; if the daily quota runs out, re-run the next day)
.venv/bin/python -m collection.collect_videos

# 5. daily snapshots for 14-21 days
.venv/bin/python -m collection.collect_snapshots
cp scripts/kz.inf304.snapshot.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/kz.inf304.snapshot.plist   # runs daily at 10:00
```

Quota estimate: channels ≈ 70 units, playlist listing ≈ 1–400 units per channel, video details ≈ 1 unit per 50 videos, daily snapshot ≈ 30 units. The full run fits in one or two days of the free 10,000-unit quota.

## Ethics in brief

The project uses the official API only, with at least 1 s between requests and an identifying User-Agent. It collects only public channel- and video-level data: no viewer data and no comment text. E-mails and phone numbers are removed from descriptions during cleaning. The key is stored in `.env` only. Details are in `docs/methodology.md` and the report.
