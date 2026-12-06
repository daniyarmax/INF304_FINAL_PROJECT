# Methodology and Architecture

_Working document. It records design decisions as they are made, so the report and the defence can cite them. Last updated: 2026-11-08._

## 1. Research question

**Main question:** Which video and channel characteristics are associated with the popularity of YouTube videos published by Kazakhstan-based channels?

**Sub-questions:** (1) Kazakh vs Russian language, (2) duration, (3) category, (4) publication hour/day and public holidays, (5) engagement, (6) can popularity be estimated with a regression model?

The study is **observational**: every result is an association, not a causal effect.

## 2. Pipeline

```
config/channels_seed.csv ──► collect_channels ──► channels, categories ─┐
                                                                       │  SQLite
            uploads playlists ──► collect_videos ──► videos (+1st snapshot)│  database/youtube.db
                                     daily ──► collect_snapshots ──► video_snapshots
Nager.Date API (+ python-holidays) ──► collect_holidays ──► holidays ───┘
                                                                       │
          every API response ──► data/raw/... (untouched JSON)         ▼
                                     src/cleaning.py → src/feature_engineering.py
                                                  ▼
                                   data/clean/*.csv → analysis.ipynb → reports/
```

## 3. Data sources

| Source | Access | Used for | Notes |
|---|---|---|---|
| YouTube Data API v3 | Free API key (your Google account) | channels, videos, statistics | Official API; no scraping. Quota: 10,000 units/day. |
| YouTube Data API v3, repeated daily | same | `video_snapshots` (time series) | ~30 units per daily run for 1,500 videos. |
| Nager.Date public holidays API | Open, no key | `holidays` (second source) | `https://date.nager.at/api/v3/PublicHolidays/{year}/KZ` |
| `holidays` Python package | Open-source library | cross-check, religious and transferred days off | Encodes the Law of RK "On holidays in the Republic of Kazakhstan". |

**Sources checked and rejected**
* adilet.zan.kz (official legal-acts portal): the act pages are rendered by JavaScript, and the data endpoint `/api/` is disallowed in robots.txt, so the page is not scraped. It is cited as the legal reference only.
* YouTube RSS feeds (`/feeds/videos.xml`): disallowed in youtube.com/robots.txt, so they are not used even as a backup.
* Scraping youtube.com pages: against the YouTube Terms of Service, so not used.

**Backup source (week 12 requirement), proposed:** the official Telegram API (Telethon) for the public Telegram channels of the same Kazakh media outlets. It is a different platform, so using it would change the scope. That decision is yours.

## 4. Channel selection

* `config/channels_seed.csv` lists 66 candidate channels across news, entertainment, music, education, business, government, regional TV and kids. The groups were chosen so that both Kazakh- and Russian-language content is likely to be present.
* `collect_channels` resolves each handle with `channels.list?forHandle=` (1 unit). Unresolved handles can be found with `--search-fallback` (`search.list`, 100 units). Every search match is flagged `resolved_needs_review` in `data/interim/channel_resolution.csv` and must be checked by a person.
* **Inclusion rule:** a channel is kept if its API `snippet.country` is `KZ`, **or** if its Kazakhstan basis (`kz_basis` column) is documented and has been checked by a person. Many Kazakh channels do not fill in the country field.
* **The seed list is a convenience sample, not a random sample of Kazakh YouTube.** This channel-selection bias is a stated limitation.

## 5. Video sampling

* Window: the 365 days before the first collection run. The window is fixed in `data/interim/collection_window.json`, so a resumed run uses the same window.
* For each channel, all uploads in the window are listed through the uploads playlist (`playlistItems.list`, 1 unit per 50 videos). Then a **seeded simple random sample** of up to 30 videos is drawn. Taking only the newest videos would bias the sample towards very young videos.
* Details for the sampled videos come from `videos.list` (50 IDs per call), with parts `snippet, contentDetails, statistics, player`.
* Very active channels (for example, news posting more than 50 videos a day) are capped at 400 playlist pages. If the cap is reached, it is recorded in `channel_progress.message`.

## 6. Repeated collection (time series)

* `collect_snapshots` runs once a day at about 10:00 local time (launchd job, `scripts/`). It appends one row per video with the views, likes and comments at that time.
* Deleted or private videos are recorded with `is_available = 0`, so they are not silently dropped.
* Snapshots are extra observations of the same videos. **They do not count towards the 1,000-row minimum.**

## 7. Language classification

`src/language_detection.py` is rule-based and transparent:
* Kazakh-only letters (ә ғ қ ң ө ұ ү һ і) and the Kazakh Latin alphabet are strong Kazakh evidence. Plain Cyrillic words are weak Russian evidence, because many Kazakh words have no special letters.
* Kazakh and Russian function-word lists add evidence for each language.
* The title is weighted double. The description is truncated to 1,000 characters, and URLs and hashtags are stripped.
* The uploader's declared language is used only as a weak tie-breaker.
* Labels: `kazakh`, `russian`, `mixed`, `other` (for example English), `unknown`. Each label comes with a confidence score.
* The channel name or location is never used.
* **Validation:** a stratified sample of 100 videos will be exported for manual labelling (`docs/language_validation_sample.csv`), and precision and recall will be reported.
* Limitations: the classifier labels only the text metadata, not the spoken language. Code-switching and transliteration cause errors.

## 8. Video format (Short vs regular)

The API has no Shorts flag. A video counts as a `short` when its duration is ≤ 180 s **and** its embed player is vertical (embedHeight > embedWidth from `part=player`). This is a heuristic and is documented as a limitation.

## 9. Planned modelling (summary)

* Target: `log1p(views)`. Models: DummyRegressor (baseline), Linear Regression, Random Forest.
* `GroupShuffleSplit` by `channel_id`, so that no channel appears in both the training and test sets.
* Preprocessing is fitted inside the training pipeline only.
* **Leakage rules:** likes and comments are never used as predictors, because they are measured at the same time as the target. `video_age_days` is included only as exposure time, and this is stated explicitly.
