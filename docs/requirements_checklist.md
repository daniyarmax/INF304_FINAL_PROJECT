# INF304 Final Project — Requirements Checklist

Source of requirements: `inf304-final-project.md` (assignment specification in the workspace; no PDF version was found).
Topic: **E1 — What makes a YouTube video popular in Kazakhstan?**

Status legend: **DONE** (implemented and verified with evidence) · **IN PROGRESS** · **NOT STARTED** · **BLOCKED** (needs external input)

_Last updated: 2026-12-22 (channel list expanded from 24 to 34 channels — 10 new channels across music/humor/news — raising the dataset from 610 to 871 videos; `src/cleaning.py`, `src/wrangling.py`, and `analysis.ipynb` (all parts, including Part 4 and Part 6) re-run end-to-end on the new data; the dataset still falls short of the assignment's 1,000-row target even after the expansion, and the GroupKFold modelling result flipped from random forest to linear regression winning — both disclosed, not hidden)_

---

## A. Administrative / external dependencies

| # | Requirement (assignment) | Where / how | Evidence | Status |
|---|---|---|---|---|
| A1 | Teams of 3 | Individual project | Professor approval for working alone has **not** been confirmed | **BLOCKED** (professor) |
| A2 | Topic: one of 20 problems, one per group | E1 selected | Professor confirmation that E1 is assigned to you | **BLOCKED** (professor) |
| A3 | Week 11 proposal (1 page) | `docs/proposal.md` (to write) | — | NOT STARTED |
| A4 | Week 12 pilot: 50+ rows collected with our script; name a backup source | `collection/collect_videos.py --pilot 3` | Requires API key | **BLOCKED** (API key) |
| A5 | Week 12: show the source still works + backup source | Proposed backup: the official Telegram API (Telethon) for the public Telegram channels of the same Kazakh media outlets (post views, time). YouTube RSS feeds were checked and rejected: `Disallow: /feeds/videos.xml` in youtube.com/robots.txt (checked 2026-11-08) | `docs/methodology.md` | IN PROGRESS (your confirmation) |
| A6 | Research-article bonus (+7), decide by week 12 | Your decision | — | **BLOCKED** (your decision) |
| A7 | Week 13: 500+ rows; Week 14: 1,000+ raw and clean rows + data dictionary | Collection scripts | 871 raw/clean rows collected as of 2026-12-22 (past the 500 mark, still short of 1,000 — see B2) and data dictionary built (72 columns) | IN PROGRESS (500+ met, 1,000+ not yet; disclosed honestly in `analysis.ipynb` Part 1/6) |
| A8 | Final submission 48 h before the defence | — | — | NOT STARTED |

## B. Data rule

| # | Requirement | Where / how | Evidence | Status |
|---|---|---|---|---|
| B1 | Main data collected by us with code (no ready datasets) | YouTube Data API v3 collection scripts in `collection/` | Scripts exist and are unit-tested offline (`tests/test_pipeline.py`, 25 tests pass) | IN PROGRESS (key needed for real data) |
| B2 | ≥ 1,000 rows in the final clean main table | 34 channels × up to 30 videos/channel (`config/settings.py: MAX_VIDEOS_PER_CHANNEL`) | 871 rows collected as of 2026-12-22 (up from 610 on the original 24-channel list) — still below target; several of the 10 new channels (e.g. `GAKKU TV`, `NTK Show`) had very little inventory inside the 365-day window, so the gain fell short of the ~300-row headroom the cap alone would suggest | **GAP** (not an API-key issue; needs even more channels or a higher per-channel cap on the large channels with spare inventory — disclosed in `analysis.ipynb` Part 1/6) |
| B3 | ≤ 20 % generated rows, marked in `is_generated` | `videos.is_generated` column (always 0: no generated data is planned) | Schema in `src/database.py` | DONE (design) |
| B4 | At least one second source combined (merge/concat) | Kazakhstan holidays: Nager.Date API (+ python-holidays cross-check) | 26 Nager.Date rows and 41 package rows for 2025–26 collected on 2026-11-08; raw JSON in `data/raw/holidays/` | IN PROGRESS (merge happens in the notebook) |
| B5 | At least two collection methods | (1) Web API — YouTube Data API v3; (2) repeated collection over time — daily snapshots; (+) database storage in SQLite; (+) second API (Nager.Date) | `collection/collect_videos.py`, `collection/collect_snapshots.py`, `src/database.py` | IN PROGRESS |
| B6 | Raw data as collected is submitted | Every API response saved untouched under `data/raw/youtube/<endpoint>/<run_id>/` and `data/raw/holidays/` | `src/utils.save_raw_json` never overwrites (tested) | DONE (mechanism) |
| B7 | Not lecture datasets / not hand-copied / not AI-generated | — | Seed channel list only names channels; all values come from the API | DONE |

## C. Content requirements (weeks 1–15)

| # | Requirement | Where / how | Evidence | Status |
|---|---|---|---|---|
| C1 | Clean, commented code; functions for repeated steps; NumPy for ≥ 1 calculation | `src/`, `collection/`; NumPy in `src/cleaning.py` (`np.log1p`, `np.percentile`, `np.where`) | `src/cleaning.py` run on 871 real videos, 2026-12-22 | DONE |
| C2 | ≥ 2 collection methods, raw data saved | see B5, B6 | — | IN PROGRESS |
| C3 | Data dictionary (every column: meaning, type, unit, source) | `docs/data_dictionary.csv`, built by `scripts/build_data_dictionary.py` | 72 columns documented across `videos_clean.csv`, `channels_clean.csv`, `holidays`, `categories`, and 2 more tables (unchanged by the 2026-12-22 row-count growth — regenerate with the build script if columns themselves ever change) | DONE |
| C4 | Cleaning: types, missing values, duplicates, text cleaning (string methods/regex), outliers, units | `src/cleaning.py` | 871 videos / 34 channels cleaned 2026-12-22; see `docs/cleaning_log.csv` | DONE (re-run after the channel-list expansion; will re-run again as more data accumulates) |
| C5 | Table of changes with rows affected | `docs/cleaning_log.csv` | 8 steps logged, 2026-12-22 | DONE |
| C6 | ≥ 1 merge or concat of two sources | `src/wrangling.py`: `videos_clean` merged with `holidays` (Nager.Date + python-holidays) on `publish_date_local == date` | `data/clean/videos_with_holidays.csv`; 38/871 videos (4.4%) matched a holiday date, 2026-12-22 | DONE |
| C7 | One reshape (pivot, melt, stack or unstack) | `src/wrangling.py`: `video_snapshots` pivoted long → wide (one `views_<date>` column per day) | `data/clean/snapshots_wide.csv`; 2 date columns now (2026-12-12, 2026-12-22), but these are two *disjoint* sets of videos — zero videos have a value in both columns yet, since the snapshot cron that would re-observe the same videos is still broken (see C10) | DONE (reshape mechanics work; investigated and disclosed in `analysis.ipynb` Part 4 that it holds no real repeated observations yet) |
| C8 | ≥ 6 charts of different kinds, title/axis labels/units, one-sentence finding under each | `analysis.ipynb` Part 2 | 7 charts (histogram, bar, box, scatter, heatmap, pie, +1 bonus bar) on 871 real videos, saved to `reports/figures/`, 2026-12-22 | DONE |
| C9 | groupby with several functions; pivot table or crosstab; transform or apply | `analysis.ipynb` Part 3 | groupby+agg, pivot_table, crosstab, transform (z-score), apply (outlier share) all run on real data, 2026-12-22 | DONE |
| C10 | Time series: dates parsed, resample or rolling, trend/pattern by hour/day/month | daily snapshots + upload-hour/day patterns | Confirmed again 2026-12-22: the `launchd` daily snapshot job is still failing (`logs/launchd_err.log`), and the new channel-collection run on 2026-12-22 only added a *second disjoint* snapshot date rather than re-observing existing videos — `analysis.ipynb` Part 4 now shows, by code, that 0 of 871 videos have a snapshot on both dates. Disclosed in `analysis.ipynb` Part 4/6 and `reports/report.pdf` §2.5/§6.4 | **BLOCKED** (background job still needs a permission fix, then 14–21 days of it actually running) |
| C11 | Regression model, train/test split, compared with baseline | `analysis.ipynb` Part 5: DummyRegressor vs LinearRegression vs RandomForest, target `log1p(views)`, grouped by `channel_id` | Single `GroupShuffleSplit` shown to be unreliable (33 channels, high split-to-split variance); 5-fold `GroupKFold` instead: on the 871-row dataset, **linear regression** now wins (MAE≈1.50±0.14, R²≈0.39±0.13), ahead of random forest (MAE≈1.59±0.46, R²≈0.21±0.51) and the baseline — a reversal from the 610-row result where random forest won, reported as a genuine finding in `analysis.ipynb` Part 5/6, 2026-12-22 | DONE |
| C12 | Clear story: question, data, findings, answer | report + notebook | — | NOT STARTED |
| C13 | Ethics & privacy: legal collection, personal data removed, limits | report section + `analysis.ipynb` Part 6; descriptions scrubbed of e-mails/phones/URLs in cleaning | `src/cleaning.py` redacted 127 e-mails, 60 phone numbers, 377 URLs across 377 of 871 descriptions, 2026-12-22 (`docs/cleaning_log.csv`); written up in both `reports/report.pdf` §6 and `analysis.ipynb` Part 6 | DONE |

## D. Collection ethics rules

| # | Requirement | Where / how | Evidence | Status |
|---|---|---|---|---|
| D1 | Read ToS / robots.txt; use official API where scraping is forbidden | Official YouTube API only; no scraping of youtube.com. adilet.zan.kz checked: its `/api/` is disallowed in robots.txt, so it is **not** scraped | `docs/methodology.md` | DONE |
| D2 | ≥ 1 s between requests, clear User-Agent | `config/settings.py` (`REQUEST_DELAY_SECONDS=1.0`, `USER_AGENT`) used by `src/youtube_client.py` | Code | DONE |
| D3 | Never get around login/captcha/block | Not done anywhere | Code review | DONE |
| D4 | API keys only from own account, never in report/GitHub | `.env` (git-ignored), `.env.example` placeholder; key stripped from saved raw metadata | Test `test_client_retries_saves_raw_and_hides_key` | DONE |
| D5 | No names/phones/e-mails unless needed; remove before analysis | Only public channel-level data; no viewer data, no comments text. `src/cleaning.py` redacts e-mails/phones/URLs from descriptions | `docs/cleaning_log.csv` (`text_pii` step) | DONE |
| D6 | Publish counts/patterns, not identifying quotes | Report policy | `reports/report.pdf` §6.2 states only aggregate counts/patterns are published; no description text quoted | DONE |
| D7 | Disclose AI-tool use in the report | Report section "Use of AI tools" | `reports/report.pdf` §6.3 | DONE |

## E. Submission package

| # | Item | Planned location | Status |
|---|---|---|---|
| E1 | `report.pdf` (10–15 pages + appendix) | `reports/report.pdf` | DONE: 16-page PDF (12 body/front-matter + 4-page appendix), built from `docs/report.md` via markdown → HTML → headless Chrome, covering F1-F10 below with real figures/tables embedded |
| E2 | `collection/` scripts | `collection/` | IN PROGRESS (written, offline-tested) |
| E3 | `data/raw/` (as collected) and `data/clean/` | `data/raw/`, `data/clean/` | IN PROGRESS |
| E4 | `analysis.ipynb` runs top-to-bottom without errors | `analysis.ipynb` (project root) | DONE: all parts (1-6) run clean via `jupyter nbconvert --execute`, 0 errors, 2026-12-22, on the 871-row dataset. Part 4 is written as a real, code-backed investigation (0 of 871 videos have a snapshot on both dates) rather than a bare placeholder, since the cron is still broken — the actual time-series *trend* analysis itself remains blocked until that's fixed. Part 6 ethics/limitations write-up is now complete |
| E5 | `slides.pdf` | `reports/slides.pdf` | DONE: 15-slide deck built with pptxgenjs (`reports/slides.pptx` + `reports/slides.pdf`), covering collection/cleaning/wrangling/visualisation/aggregation/modelling/limitations with real figures and numbers from this project |

## F. Report structure (assignment)

| # | Section | Status |
|---|---|---|
| F1 | Title, team members, 150-word summary | DONE: `reports/report.pdf` §0 |
| F2 | Problem: question, why it matters, who would use it | DONE: `reports/report.pdf` §1 |
| F3 | Data collection: sources, methods, dates, rows, what could not be collected and why | DONE: `reports/report.pdf` §2, including the honestly-disclosed failed snapshot cron and the 610-vs-1,000-row gap |
| F4 | Cleaning & wrangling: every step with rows affected | DONE: `reports/report.pdf` §3 |
| F5 | Analysis & visualisation: ≥ 6 charts with findings | DONE: `reports/report.pdf` §4 (7 charts + 5 aggregation techniques) |
| F6 | Model: target, features, train/test, baseline comparison | DONE: `reports/report.pdf` §5 |
| F7 | Ethics & limitations | DONE: `reports/report.pdf` §6, including AI-tool disclosure (D7) |
| F8 | Conclusion and recommendations | DONE: `reports/report.pdf` §7 |
| F9 | Contribution table (signed) — individual project: one row, signed by you | IN PROGRESS (drafted, unsigned, in `docs/defence_script.md` and `reports/report.pdf` §7 — needs a physical/digital signature before final submission) |
| F10 | References; appendix with data dictionary | DONE: `reports/report.pdf` §8 and Appendix A-D (data dictionary, cleaning log, wrangling log, run history) |

## G. Defence

| # | Item | Status |
|---|---|---|
| G1 | 10-minute presentation (you present every part) | DONE (first draft): `reports/slides.pdf` — 15 slides, paced for ~10 minutes across the 3-part structure in `docs/defence_script.md` |
| G2 | Be able to run collection script / a notebook cell live | Scripts runnable; API key working, verified live 2026-12-12 |
| G3 | Q&A preparation | DONE (first draft): `docs/defence_script.md` — per-part talking points, anticipated questions, and what to run live |

## H. Differences between the master prompt and the assignment, and how they were resolved

| Topic | Master prompt | Assignment | Decision |
|---|---|---|---|
| Notebooks | 7 notebooks | single `analysis.ipynb` that runs top-to-bottom | One `analysis.ipynb` with the 7 parts as sections (avoids duplicated code; matches the submission list). |
| Folder names | `data/processed/`, `src/collect_*.py` | `data/clean/`, `collection/` | Follow the assignment: `data/clean/`, `collection/`; shared library code in `src/`. |
| Contribution table | — | required | Single-member table. |
| Generated data flag | — | `is_generated` column | Added to `videos` (all 0). |
| AI disclosure | — | required in report | Section will be added. |
| Language labels | Kazakh/Russian/Mixed/Unknown | — | Added `other` for clearly non-Kazakh/Russian Latin-script text (e.g. English) so it is not hidden inside `unknown`. |
