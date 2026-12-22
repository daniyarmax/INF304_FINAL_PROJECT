# What Makes YouTube Videos Popular in Kazakhstan?
### A Comparative Analysis of Kazakh- and Russian-Language Content — INF304 Final Project (topic E1)

This project collects its own data from the official YouTube Data API v3. It covers 24 Kazakhstan-based channels across 6 content categories (sport, comedy, podcast, show, series, politics) and a random sample of up to 30 videos per channel from the last 12 months. The same videos are re-measured every day, and the data is combined with the Kazakhstan public-holiday calendar. The analysis looks at which video and channel characteristics are associated with views.

> **Status (2026-12-12):** collection, cleaning, wrangling, visualisation, aggregation and
> modelling are all done on real data — 610 videos, 24 channels. The daily snapshot cron is
> running (started today) toward the 14–21 day time-series requirement. See
> `docs/requirements_checklist.md` for the full item-by-item status, and
> **`docs/documentation.md` for a detailed technical walkthrough of every script and module.**

## Project structure

```
config/          settings.py (parameters), channels_seed.csv (candidate channels)
collection/      collection scripts (submitted as required)
  collect_channels.py   resolve channels → channels, categories
  collect_videos.py     sample videos per channel → videos (+ first snapshot)
  collect_snapshots.py  daily statistics → video_snapshots (append-only)
  collect_holidays.py   Kazakhstan holidays (second source)
src/             shared code: utils, database, youtube_client, language_detection, video_format,
                 cleaning.py (step 3: types/missing/dupes/PII/outliers/units/language),
                 wrangling.py (step 4: merge with holidays, reshape snapshots)
data/raw/        untouched API responses (JSON), never modified
data/interim/    intermediate files (channel resolution audit, collection window, holidays)
data/clean/      videos_clean, channels_clean, videos_with_holidays, snapshots_wide (CSV)
database/        youtube.db (SQLite)
analysis.ipynb   main notebook (runs top to bottom; visualisation, aggregation, modelling)
reports/         slides.pptx/.pdf, report.pdf (16 pages incl. appendix), figures/ (9 charts produced by the notebook)
docs/            documentation.md (detailed technical reference, start here for the code),
                 report.md (source for reports/report.pdf), methodology.md,
                 requirements_checklist.md, data_dictionary.csv,
                 cleaning_log.csv, wrangling_log.csv, defence_script.md
tests/           offline unit tests (fixtures are test-only, never used as data)
scripts/         build_data_dictionary.py, daily snapshot runner + macOS launchd job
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

Quota estimate: channels ≈ 25-70 units, playlist listing ≈ 1-400 units per channel, video details ≈ 1 unit per 50 videos, daily snapshot ≈ 15-30 units. A full run with 24 channels and 610 videos has used 161 units total so far — well inside the free 10,000-unit daily quota.

## Cleaning, wrangling and analysis

```bash
.venv/bin/python -m src.cleaning                    # -> data/clean/{videos,channels}_clean.csv
.venv/bin/python -m src.wrangling                   # -> data/clean/videos_with_holidays.csv, snapshots_wide.csv
.venv/bin/python -m scripts.build_data_dictionary   # -> docs/data_dictionary.csv

.venv/bin/jupyter nbconvert --to notebook --execute --inplace analysis.ipynb
```

See `docs/documentation.md` for exactly what each step does and why.

## Ethics in brief

The project uses the official API only, with at least 1 s between requests and an identifying User-Agent. It collects only public channel- and video-level data: no viewer data and no comment text. E-mails and phone numbers are removed from descriptions during cleaning. The key is stored in `.env` only. Details are in `docs/methodology.md` and the report.
