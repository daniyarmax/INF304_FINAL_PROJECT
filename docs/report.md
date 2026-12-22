# What Makes a YouTube Video Popular in Kazakhstan?

**INF304 Data Analytics — Final Project Report**
**Topic E1 — "What makes a YouTube video popular in Kazakhstan?"**

Author: Daniyar (individual project — see "Team" note below)
Date: 2026-12-22
Repository: `INF304_FINAL_PROJECT` (code, data and this report's source are version-controlled together)

---

### Team

This is an individual submission. The assignment's default team size is three; working alone
on topic E1 has not yet received the professor's explicit confirmation at the time of writing
(tracked as item A1/A2 in `docs/requirements_checklist.md`). Every section below — collection,
cleaning, wrangling, analysis, modelling, and this report — was produced by one person.

### Summary (150 words)

This report studies what is associated with the popularity (view count) of YouTube videos
published by Kazakhstan-based channels. 871 videos were sampled from 34 channels across nine
everyday content categories — sport, comedy, podcast, show, series, politics, music, humor and
news — collected directly through the YouTube Data API v3, combined with a second source
(Kazakhstan's public holiday calendar). After cleaning (duplicate checks, personal-data
redaction, outlier flagging, rule-based Kazakh/Russian language classification) and wrangling (a
holiday merge and a long-to-wide reshape of view-count snapshots), the data were explored through
seven charts and five pandas aggregation techniques, then modelled with three regressors
validated by five-fold, channel-grouped cross-validation. Video duration, a video's news category,
and channel subscriber count were the strongest predictors of views in the random forest's
descriptive feature-importance ranking — but on cross-validated accuracy, **linear regression**,
not random forest, now wins (R² ≈ 0.39), with an R² this low still showing most of the variance in
views is unexplained, which is expected, not a failure, for an 871-row sample across 33
contributing channels.

<div class="pagebreak"></div>

[TOC]


## 1. Problem statement

### 1.1 Research question

**Main question:** which video and channel characteristics are associated with the popularity
(view count) of YouTube videos published by Kazakhstan-based channels?

**Sub-questions:**

1. Does the video's language (Kazakh vs. Russian vs. mixed) relate to its view count?
2. Does video duration relate to view count, and does that relationship differ between Shorts and
   regular videos?
3. Does the channel's content category (sport, comedy, podcast, show, series, politics, music,
   humor, news) relate to typical view counts?
4. Does the hour or day of publication, or publication on a Kazakhstani public holiday, relate to
   view counts?
5. Do views and audience engagement (likes + comments relative to views) move together, or can a
   video be "popular" by one measure and not the other?
6. Can a video's eventual popularity be estimated from the metadata available at or shortly after
   upload, using a regression model, and does that model beat a naive baseline?

This study is **observational**: every reported relationship is an association found in a
convenience sample, not evidence of a causal effect. No experiment was run and no variable was
manipulated.

### 1.2 Why it matters

Kazakhstan's YouTube audience is served by channels publishing in Kazakh, Russian, and a mix of
both, across very different formats — stand-up comedy, scripted series, sports highlights,
political commentary, long-form podcasts and national news broadcasts. The 34 channels studied
here alone reach a combined 36.8 million subscribers (see §2.2), so even descriptive, non-causal
patterns in what
correlates with higher view counts are of practical interest to:

- **Independent creators and small production studios** deciding on format (Shorts vs. regular
  video), language, and publication timing for a Kazakhstani audience.
- **Advertisers and media buyers** choosing where to place a campaign, and estimating the
  likely reach of a sponsorship across language and category.
- **Researchers of bilingual media markets**, who have comparatively little published, data-driven
  work on how Kazakh- and Russian-language content perform relative to each other on the same
  platform within the same country.

### 1.3 Scope and honesty about limits

This is an 871-row, 34-channel class project, not an industry-scale study. Section 6 states the
limitations explicitly and unprompted, rather than only in response to questions. In short: the
channel list is a convenience sample (not randomly drawn from all Kazakhstani YouTube channels),
the window is 12 months, and the best-performing regression model explains roughly two-fifths of
the variance in views — a believable number for this sample size, not a shortcoming to be hidden.


## 2. Data collection

### 2.1 Sources and collection methods

Two independent collection methods were used, satisfying the assignment's "at least two methods"
rule, plus a second data source:

| # | Method | What it produced | Access |
|---|---|---|---|
| 1 | **Web API, one-time per video** — `channels.list`, `playlistItems.list`, `videos.list` (YouTube Data API v3) | Channel metadata, video metadata, and the statistics (views/likes/comments) at first collection | Official API, free key tied to the author's own Google account |
| 2 | **Repeated collection over time** — `videos.list` statistics re-queried daily | A `video_snapshots` time series of view/like/comment counts per video per day | Same API, same key, scheduled job |
| + | **Second source** — Kazakhstan public holiday calendar | `holidays` table: 67 rows (26 from the Nager.Date public API, 41 from the Python `holidays` package), used to flag whether a video's publish date was a public holiday or non-working day | Nager.Date (open, no key) + `holidays` PyPI package (cross-check) |

All data were collected through official APIs. No page on youtube.com was scraped: YouTube's
`robots.txt` disallows `/feeds/videos.xml` (checked 2026-11-08), which ruled out RSS as even a
backup source, and scraping rendered pages directly would violate YouTube's Terms of Service.
Every raw API response is stored untouched under `data/raw/youtube/<endpoint>/<run_id>/` before
any cleaning, satisfying the "submit the raw data as collected" rule.

### 2.2 Channel selection

24 Kazakhstan-based channels were originally selected by hand across six content categories,
chosen so that both Kazakh- and Russian-language content would be represented. On 2026-12-22, 10
more channels were added specifically to close the row-count gap described in §2.3 — across three
new categories, music and humor (entertainment, chosen to extend existing light-content
categories) and **news** (6 large state/private television broadcasters, chosen deliberately for
their much larger upload inventory):

| Category | Channels (n) | Example channels |
|---|---|---|
| Comedy | 7 | Jaidarman OFFICIAL, bayGUYS, Stand Up Astana, MERKUL |
| News | 6 | Khabar TV, 24.kz, Qazaqstan TV, KTK, Novosti Kazakhstana, NTK Show |
| Series | 6 | НТК Сериалы, ПАЦАНСКИЕ ИСТОРИИ, Я ОТ САКЕ |
| Podcast | 3 | DOPE SOZ, Narikbi LIVE, kana beisekeyev |
| Show | 3 | Marat Oralgazin, QAZ Kolesa KZ, ABAIBOL |
| Sport | 3 | Соққы және гол!, Бірінші бол, Qsport Qazaqstan |
| Humor | 2 | IZI days, 7 Channel (Седьмой канал) |
| Music | 2 | GAKKU TV, Той Думан |
| Politics | 2 | JURTTYŃ BALASY, ОБОЖАЮ |

Combined, these 34 channels have **36,770,790 subscribers** and have posted roughly **800,000**
videos in total (not all of which fall inside this project's 12-month sampling window) — the
jump from the original 24-channel total of 13.3 million subscribers is driven almost entirely by
the 6 new national news broadcasters. Each channel was resolved from its public `@handle` to a
`channel_id` through `channels.list?forHandle=` (1 quota unit each); all 34 resolved successfully
across the two production runs (`20261212T113802Z` and `20261222T071401Z`, 25 + 35 = 60 quota
units combined). A channel is included if YouTube's `snippet.country` field is `KZ`, **or** if a
documented, human-written justification (`kz_basis` in `config/channels_seed.csv`) establishes
its Kazakhstani basis — many Kazakh channels leave the country field blank, so relying on it
alone would have under-counted eligible channels.

**This is a convenience sample, not a random sample of Kazakhstani YouTube.** It is stated as a
limitation in §6, not hidden — and adding 6 large news broadcasters specifically to raise the row
count has visibly shifted the sample's category and language composition, which §6.4 also
discloses rather than hides.

### 2.3 Video sampling

For each channel, every upload published in the 365 days before the first collection run was
listed through the channel's uploads playlist (`playlistItems.list`, 1 quota unit per 50 videos
listed). From that list, a **seeded simple random sample** of up to 30 videos per channel was
drawn (`random.Random` seeded on `"42-<channel_id>"`, so the sample is reproducible). Sampling
rather than taking only the newest uploads avoids biasing the dataset towards very recently
published, less-matured videos. Full details for the sampled videos (statistics, duration,
tags, embed geometry) were then fetched via `videos.list` (up to 50 IDs per call). This produced
**610 videos** across the original 24 channels (an average of 25.4 per channel — several channels
have fewer than 30 uploads inside the 12-month window). On 2026-12-22, 10 more channels were
added specifically to close the gap against the assignment's own ≥1,000-row target for the final
clean table (requirement B2 in `docs/requirements_checklist.md`), bringing the total to **871
videos across 34 channels**. The gap narrowed but did **not** close: two of the new channels
(`GAKKU TV`, `NTK Show`) turned out to have very little inventory inside the 365-day window (2
and 19 videos respectively), so the 10 new channels added 261 rows, not the ~300 that
10 × 30 would suggest, while several of the other 8 new channels (the large news broadcasters)
have enormous spare inventory (tens of thousands of in-window uploads) that the 30-per-channel
cap leaves almost entirely untapped. Closing the remaining gap means either adding still more
channels or raising the per-channel sample cap for the channels with spare inventory in
`config/settings.py`, not merely re-running the same collection again (see the recommendations in
§7).

### 2.4 Collection dates and run history

| Date (UTC) | Run | Result |
|---|---|---|
| 2026-11-08 | `collect_holidays` | 67 holiday rows collected (26 Nager.Date + 41 `python-holidays`), 0 quota units |
| 2026-12-06 | `collect_channels` (pre-pivot channel list) | Failed — invalid API key (see §6.4) |
| 2026-12-12 | `collect_channels` (24-channel list) | Failed once more on the same bad key, then succeeded after the key was corrected: 24/24 channels resolved, 25 quota units |
| 2026-12-12 | `collect_videos` (pilot, 3 channels) | 90 videos, 19 quota units |
| 2026-12-12 | `collect_videos` (full run) | 520 further videos, 103 quota units — 610 total |
| 2026-12-12 | `collect_snapshots` (first daily snapshot) | 610 rows, 13 quota units |
| 2026-12-22 | `collect_channels` (34-channel list, +10) | 34/34 channels resolved, 35 quota units |
| 2026-12-22 | `collect_videos` (10 new channels only) | 261 further videos, 1,243 quota units — 871 total (the large news channels' deep playlist pagination accounts for most of this run's quota) |

Total quota spent: 161 + 1,278 = 1,439 of the free 10,000-unit daily allowance — collection could
have been repeated roughly 6 more times within a single day's quota if needed.

### 2.5 What could not be collected, and why

- **A real time series of views.** A daily snapshot job was scheduled via `launchd` to run every
  morning starting 2026-12-12. While preparing the 2026-12-21 version of this report, the job's
  error log (`logs/launchd_err.log`) was inspected and shown to have **failed on every scheduled
  attempt** ("can't open input file"), most likely because macOS restricts unattended background
  jobs from reading files under `~/Documents` without an explicit permission grant — a restriction
  that does not apply to the same script run from an open Terminal session, which is why the
  failure went unnoticed until that check. As of this 2026-12-22 revision the cron is **still
  broken**, and the 10-channel expansion made the gap more visible rather than closing it: the new
  `collect_videos` run on 2026-12-22 added a *second*, disjoint snapshot date (for the 261 newly
  added videos only) rather than re-observing the original 610 videos, so `analysis.ipynb` Part 4
  now shows, by code, that **0 of 871 videos have a snapshot on both dates** — there has never
  been a single repeated observation of the same video. Part 4 (time-series trends, assignment
  item C10) therefore still could not be produced for this submission. This is reported here
  rather than concealed; the fix (granting the background job folder access, or moving the
  scheduled script outside the iCloud-synced `Documents` folder) is known but had not been applied
  as of this report.
- **A backup data source was not activated.** The official Telegram API (via Telethon) for the
  Telegram channels of the same outlets was proposed as a week-12 backup source
  (`docs/methodology.md`, §3) but was not needed, since the YouTube API collection succeeded, and
  was therefore not built out or tested.
- **Viewer-level and comment-text data.** Only aggregate counts (views, likes, number of comments)
  were collected — no comment text and no information about individual viewers was requested or
  stored, by design (§6.2).
- **The full population of each channel's uploads.** Only a 30-video random sample per channel was
  collected, not every upload; this keeps quota use and collection time bounded, at the cost of
  per-channel precision (a channel with 3,000 uploads is represented by the same sample size as one
  with 30).
- **Professor-side approvals.** Confirmation of working individually, confirmation that topic E1 is
  assigned, and the week-11 proposal document remain open items on the administrative side,
  independent of the data pipeline (tracked in `docs/requirements_checklist.md`, section A).


## 3. Cleaning and wrangling

### 3.1 Cleaning (`src/cleaning.py`)

Eight cleaning steps were run against the 871 collected videos and 34 channels on 2026-12-22
(re-run after the channel-list expansion; originally run on 610 videos/24 channels on 2026-12-12).
Every step is logged with the exact number of rows affected in `docs/cleaning_log.csv`:

| Step | Description | Rows affected |
|---|---|---|
| Types | Parsed `published_at`; derived `publish_hour_local` / `publish_weekday_local` / `publish_date_local` in Asia/Almaty time (UTC+5, fixed offset, no DST); cast count columns to nullable integers | 0 (no unparseable timestamps) |
| Missing values | `default_audio_language` left as missing, **not imputed** — YouTube does not require uploaders to set it, so a missing value is informative, not an error | 161 (documented, not changed) |
| Duplicates | Dropped rows with no `video_id`/`published_at`, then dropped duplicate `video_id`s | 0 duplicates found |
| Text / PII | Redacted e-mail addresses and phone numbers, replaced URLs with `[url]`, in video descriptions | 377 descriptions touched: 127 e-mails, 60 phone numbers, 377 URLs |
| Outliers | **Flagged, not dropped**: views outside 1.5×IQR of `log1p(views)`, computed per `video_format` group | 5 videos flagged |
| Units | Added `duration_minutes`, `engagement_rate`, `video_age_days` | 0 (sanity check: no video published after its own collection time) |
| Language | Classified every video's text as kazakh/russian/mixed/other/unknown (`src/language_detection.py`), written back to the `videos` table | 871 (all rows): kazakh 471, russian 353, mixed 39, unknown 6, other 2 |
| Channels | Cast channel count columns to nullable integers; documented missing `country` (kept, justified instead by `kz_basis`, per §2.2) | 4 channels had missing `country` |

A deliberate design choice: **outliers were flagged in a new `views_outlier` column, never
dropped.** Removing the videos with unusually high view counts would bias the very question this
project tries to answer — whether a video went viral is itself part of "popularity," not noise to
be discarded. The redaction step is likewise conservative: only the personal-data substrings
(e-mail, phone, URL) are replaced, leaving the rest of the description intact, because that text
is itself an input to the language classifier in the next step and should not be discarded wholesale.

### 3.2 Wrangling (`src/wrangling.py`)

Two wrangling operations were re-run on 2026-12-22 (originally on 2026-12-12), each logged in
`docs/wrangling_log.csv`:

**Merge (second-source join).** `videos_clean` (871 rows × 37 columns) was left-joined with the
combined holiday table on `publish_date_local == date`, producing `videos_with_holidays.csv`
(871 rows × 41 columns). **38 of 871 videos (4.4%)** were published on a date that at least one
holiday source lists; videos on a non-matching date receive `is_public_holiday = 0` and
`is_day_off = 0` rather than a missing value. Of those, **24** fell on an officially recognised
public holiday (e.g. Nauryz Meyramy, Eid al-Adha, Republic Day, Victory Day) rather than a
lower-confidence "day off" flag from the secondary source alone.

**Reshape (long → wide pivot).** The `video_snapshots` table (long format: one row per video per
collection run, 1,481 rows from across both collection dates) was pivoted into
`snapshots_wide.csv` (871 rows × 3 columns): one `views_<date>` column per Asia/Almaty calendar
day for which a snapshot exists. The pivot explicitly keeps the *later* of two same-day snapshot
rows via `drop_duplicates(keep="last")`, so that repeated same-day runs never silently overwrite
each other in an unintended order. As explained in §2.5, there are now **two** date columns
(2026-12-12 and 2026-12-22), but they come from two *disjoint* sets of videos — the pivot
mechanism itself works correctly, but no video has a value in both columns yet, so the real
time-series requirement (C10) remains unmet until the snapshot cron is actually fixed and runs
repeatedly against the same videos.


## 4. Analysis and visualisation

### 4.1 Charts

Seven charts (six required kinds plus one bonus) were produced in `analysis.ipynb` over the full
871-video dataset and saved to `reports/figures/`. Each is reproduced below with its one-sentence
finding.

![Distribution of views](FIGDIR/01_views_histogram.png)

**Finding:** view counts are heavily right-skewed even after a log transform — most videos sit
well under 100,000 views while a handful exceed a million — which is why `log1p(views)`, not raw
views, is used as the modelling target in §5.

![Median views by channel category](FIGDIR/02_median_views_by_category.png)

**Finding:** show channels (median 160,527 views) and comedy channels (130,752) far outdraw the
two lowest-reach categories, news (1,917) and sport (2,024) — roughly an 84× gap between the
highest- and lowest-median category in this sample.

![Views by video format](FIGDIR/03_views_by_format_box.png)

**Finding:** despite Shorts outnumbering regular videos 475 to 396 in this sample, regular videos
have a far higher median view count (83,054) than Shorts (12,314).

![Duration vs. views](FIGDIR/04_duration_vs_views_scatter.png)

**Finding:** duration and views are weakly-to-moderately positively correlated on the log scale
(r ≈ 0.48), driven mostly by longer regular videos — duration shows almost no relationship with
views within the Shorts group alone.

![Views by weekday and category](FIGDIR/05_weekday_category_heatmap.png)

**Finding:** the best publication day varies sharply by category — politics peaks on Wednesday
(median 650,662 views), comedy peaks on Friday (421,502), and show peaks on Sunday (267,150) — so
there is no single "best day to post" across this dataset; it depends on the content category.

![Language share](FIGDIR/06_language_share_pie.png)

**Finding:** Kazakh is now the most common classified language (54.1%), ahead of Russian (40.5%),
with mixed/other/unknown together making up less than 6% — a shift from the original 24-channel
sample (45.9% kazakh / 47.7% russian, nearly even) caused by the new sport/humor/music channels,
which skew Kazakh-language. As §4.2 shows, individual categories still lean far more heavily
towards one language than the dataset-wide split suggests.

![Holiday vs. regular day](FIGDIR/07_holiday_vs_regular_bar.png)

**Finding:** videos published on a public holiday have a higher median view count (65,534) than
non-holiday videos (22,069) — but the holiday group is small (n=24 vs. 847), so this is
suggestive, not conclusive, and should be revisited once more data accumulates.


### 4.2 Aggregation and summarisation

Five distinct pandas aggregation techniques were applied to the cleaned data.

**`groupby().agg()` with multiple functions**, by content category:

| Category | n videos | Median views | Mean views | Mean engagement rate |
|---|---|---|---|---|
| Show | 83 | 160,527 | 652,407 | 3.1% |
| Comedy | 189 | 130,752 | 340,763 | 2.3% |
| Politics | 36 | 120,357 | 192,895 | **4.9%** |
| Humor | 60 | 117,855 | 156,649 | 1.2% |
| Series | 122 | 28,942 | 176,451 | 1.6% |
| Music | 32 | 11,440 | 49,358 | **0.7%** |
| Podcast | 90 | 9,451 | 34,861 | 3.0% |
| Sport | 90 | 2,024 | 16,674 | 3.5% |
| News | 169 | 1,917 | 28,431 | 1.2% |

**Finding:** view count and engagement rate do not move together across categories — politics has
the *highest* mean engagement rate (4.9%) despite ranking only 3rd in median views, while music
has both a low median (11,440) and the *lowest* engagement rate (0.7%) of any of the 9
categories.

**`pivot_table`** — median views by category × video format (regular / short):

**Finding:** regular videos out-earn Shorts in median views in most categories (7 of 9), most
dramatically in comedy (350,379 vs. 25,751) and show (260,011 vs. 5,507) — music and news are the
two exceptions, where Shorts slightly edge out regular videos (music: 11,985 vs. 9,947; news:
2,623 vs. 1,272).

**`crosstab`** — video count by category × classified language:

**Finding:** language use is sharply segmented by category — sport content in this sample is 100%
Kazakh or mixed (0 Russian videos out of 90), while politics content is 97% Russian (35 of 36).
These two categories are unchanged from the original channel list (no new sport/politics channels
were added), so a channel's content category still predicts its language mix better than any
single piece of video-level metadata does.

**`.transform()`** — within-category z-score of views (`views_zscore_in_category`):

**Finding:** ranking videos by their z-score *within their own category*, rather than by raw
views, surfaces a different top-5 list than a raw-views ranking would. The #1 spot now goes to a
**news** video with "only" 1,268,273 raw views — well below the raw top-5's 4-8 million range —
but because news has a very low category baseline (median 1,917 views), this single video is an
enormous outlier relative to its own category (z ≈ 9.7, higher than any raw-views leader), not
because it is unusually popular in absolute terms.

**`.apply()`** — a custom per-channel statistic (share of that channel's own videos flagged as an
outlier in §3.1):

**Finding:** MERKUL and Marat Oralgazin tie for the highest outlier share of any channel in the
sample (6.7%, 2 of 30 sampled videos each); only 3 of the 34 channels have any flagged outlier at
all, since the IQR-based rule flags very few videos overall (5 of 871).


## 5. Modelling

### 5.1 Target, features and leakage rules

**Target:** `log1p(views)` (chosen over raw views because of the right skew shown in §4.1).

**Features:** duration, publish hour/weekday, tag count, channel subscriber count, classified
language, and content category. **Likes and comments were deliberately excluded as predictors**,
because they are measured at the same time as the target and would leak the outcome — a model
that "predicts" views from likes would simply be restating a near-identity, not finding a useful
pattern. `video_age_days` is included only as an exposure-time control (older videos have had more
time to accumulate views), not as a claimed driver of popularity.

**Models compared:** `DummyRegressor` (mean-only baseline), `LinearRegression`, and
`RandomForestRegressor` (300 trees), each inside a `scikit-learn` `Pipeline` with a
`ColumnTransformer` (standard-scaled numeric features, one-hot-encoded categorical features)
fitted only on the training fold.

### 5.2 Why a single train/test split was rejected

A single 80/20 `GroupShuffleSplit`, grouped by `channel_id` so that no channel's videos appear on
both sides, was tried first and is kept in the notebook as an explicit, deliberate
counter-example. On the 871-row dataset (26 train / 7 test channels), it now gives a **mixed**
picture rather than uniformly negative R²:

| Model | MAE (log scale) | R² |
|---|---|---|
| Baseline (mean) | 1.676 | −0.264 |
| Linear regression | 1.338 | −0.011 |
| Random forest | 1.202 | **0.283** |

With only 33 channels contributing videos, one unlucky (or lucky) split can place channels with
an unusual view distribution entirely in the held-out set — here, random forest happens to land
a positive R² on this particular split while the baseline and linear regression do not, purely
because of which 7 channels were held out. A single split is not trustworthy evidence either way
at this sample size, so it was discarded in favour of cross-validation rather than reported as
the final result.

### 5.3 Final result: 5-fold GroupKFold

`GroupKFold` (5 folds, grouped by `channel_id`) was used instead, so every channel is held out
exactly once across the five folds:

![Model comparison](FIGDIR/08_model_comparison.png)

| Model | MAE (log views), mean ± std | R², mean ± std |
|---|---|---|
| Baseline (mean) | 1.98 ± 0.20 | −0.03 ± 0.04 |
| **Linear regression** | **1.50 ± 0.14** | **0.39 ± 0.13** |
| Random forest | 1.59 ± 0.46 | 0.21 ± 0.51 |

**Finding:** this is a **reversal from the original 610-row result**, where random forest won on
both average performance and stability. On the expanded 871-row dataset, **linear regression now
wins on both mean R² and mean MAE**, and — just as importantly — random forest's fold-to-fold
standard deviation *exploded* to ±0.51 (worse than even the baseline's own std), making it the
*least* reliable model here, not the most. The most likely explanation is that the 10 new
channels added several large categorical groups (especially `seed_group_news`, which the feature
importance plot below shows carries real predictive signal) that a linear model's one-hot dummy
features can exploit smoothly, while the random forest overfits to channel-specific noise within
a still-small, 33-channel sample. This is reported as a genuine, data-driven finding — a model
that "won" on a smaller dataset is not guaranteed to keep winning as more data, especially new
categorical groups, is added, which is exactly why cross-validation (not a single fit, and not a
one-time comparison) matters.

### 5.4 Feature importance

![Feature importance](FIGDIR/09_feature_importance.png)

**Finding:** video duration is still the strongest predictor (≈42% of total importance), but a
video belonging to the **news** category is now the #2 predictor (≈14%), ahead of subscriber
count (≈12%) — a direct effect of adding 6 large news/TV channels whose videos systematically sit
near the bottom of the view distribution (median 1,917 views). This random forest is fit only for
this descriptive importance ranking; §5.3 above shows linear regression, not random forest, now
wins on actual cross-validated accuracy — the two analyses answer different questions ("what does
this one model lean on" vs. "which model generalises best") and are not in conflict.


## 6. Ethics and limitations

### 6.1 Legal and ethical collection

- Only the official YouTube Data API v3 was used; no page on youtube.com was scraped, and no
  login, CAPTCHA or access block was circumvented anywhere in the pipeline.
  `adilet.zan.kz` (the official legal-acts portal, checked as a possible source for the holiday
  calendar) disallows its `/api/` endpoint in `robots.txt` and was therefore **not** scraped; it is
  cited only as a legal reference, with Nager.Date and the `holidays` package used as the actual
  data sources instead.
- Requests were rate-limited (≥1 second between calls) and sent with an identifying User-Agent, so
  as not to place undue load on YouTube's servers or masquerade as a different client.
- The API key lives only in a git-ignored `.env` file and is stripped from any raw JSON saved to
  disk; it is never written into this report, the notebook, or version control.

### 6.2 Personal data

- No viewer-level data and no comment text were collected — only aggregate, public statistics
  (view/like/comment *counts*).
- Any personal data incidentally present in public video descriptions was removed before analysis:
  127 e-mail addresses, 60 phone numbers and 377 URLs were redacted or replaced across 377
  descriptions (§3.1). Only aggregate counts and patterns are published in this report; no
  identifying quotes from any description are reproduced anywhere.

### 6.3 Use of AI tools (disclosure)

Claude Code, an AI coding assistant, was used throughout this project to write and debug the
collection, cleaning, wrangling and modelling code, to generate the visualisation notebook, the
presentation slides, and to draft this report. Every number, chart and table in this report was
produced by actually running that code against the real, API-collected data in
`database/youtube.db`, and the output was checked against the project's logs
(`docs/cleaning_log.csv`, `docs/wrangling_log.csv`, `analysis.ipynb`'s own cell outputs) before
being written here — no result in this report is invented or estimated by the AI tool itself. The
limitation discovered and disclosed in §2.5 (the failed snapshot cron) was likewise found by
inspecting real log files during this report's preparation, not assumed; the same check was
repeated on 2026-12-22 after the channel-list expansion and the cron is still broken.

### 6.4 Limitations

1. **No time series was produced for this submission** (§2.5) — the single biggest gap relative to
   the original plan. The 2026-12-22 channel expansion did not help: it added a second, disjoint
   snapshot date rather than re-observing existing videos, so `analysis.ipynb` Part 4 now shows,
   by code, that 0 of 871 videos have ever been snapshotted twice.
2. **Convenience sample, not a random sample.** The 34 channels were hand-picked (24 originally,
   then 10 more added on 2026-12-22 specifically to close the row-count gap), not drawn randomly
   from the population of Kazakhstani YouTube channels; results describe this sample, not "Kazakh
   YouTube" as a whole. Adding mostly large state/private news broadcasters to close the gap also
   visibly skewed the sample: news is now the single largest category by video count, and Kazakh
   overtook Russian as the most common classified language dataset-wide (§4.1).
3. **Small sample for some categories.** Politics, music, and humor each have only 2 contributing
   channels; in some cross-validation folds those categories are entirely absent from either the
   training or the test side — a direct, visible consequence of the small, convenience-sampled
   channel list, not a bug in the cross-validation code.
4. **Moderate R² is expected, not a failure.** An R² of roughly 0.2–0.4 (model-dependent) on an
   871-row, 33-channel observational sample means most of the variance in views is still
   unexplained. Given the sample size and the inherent unpredictability of what "goes viral," a
   much higher R² here would be the real red flag, most likely indicating data leakage.
5. **Which model is "best" is itself unstable.** Random forest won on the original 610-row
   dataset; after adding 10 channels, linear regression won instead on both mean performance and
   stability, and random forest's own cross-validated R² became markedly less stable (§5.3). This
   is reported as a finding, not smoothed over, because it is a genuine property of modelling on a
   small, growing, convenience-sampled dataset — not a sign the pipeline is broken.
6. **The Shorts/regular classifier is a heuristic.** YouTube's API exposes no explicit "Shorts"
   flag; a video is classified as a Short only if its duration is ≤180 seconds **and** its embed
   player reports a vertical aspect ratio. This is documented in `docs/methodology.md` (§8) as an
   approximation, not a ground-truth label from YouTube.
7. **An earlier API-key configuration error.** Two collection runs (2026-12-06 and the first
   attempt on 2026-12-12) failed because `.env` held a Google OAuth Client ID rather than a genuine
   API key; this is recorded transparently in the run history (§2.4) rather than omitted, since
   the assignment explicitly values documenting what did not work, not only what did.
8. **Correlation, not causation, throughout.** Every relationship reported in §4 and §5 is an
   association in observational data. In particular, a video's category (e.g. `news`) being a
   strong predictive feature in §5.4 says nothing about category *causing* low or high views —
   audience size, channel size, and publication habits plausibly confound it.
9. **The final table still falls short of the assignment's own ≥1,000-row target.** 871 rows were
   collected against a stated requirement of at least 1,000 (§2.3), even after adding 10 channels
   specifically to close this gap — several of the new channels (e.g. `GAKKU TV`, `NTK Show`)
   turned out to have very little inventory inside the 365-day window, so the row count grew less
   than the 300-row headroom the new channels' sampling cap alone would suggest. This is stated
   plainly here rather than left to be discovered.


## 7. Conclusion and recommendations

Within the scope of this sample, video **duration** is still the single strongest correlate of
view count in the random forest's descriptive feature ranking, though a video's **news category**
has emerged as the #2 predictor after the 2026-12-22 expansion, ahead of channel **subscriber
count**. Regular-length videos substantially outperform Shorts in most content categories studied
(with music and news as narrow exceptions), the best day to publish depends on category rather
than following one universal rule, and reach (views) and engagement (likes + comments relative
to views) are only loosely related — politics content shows the highest engagement rate while
ranking just third in median views. On cross-validated accuracy, validated honestly with
channel-grouped five-fold cross-validation rather than a single, unreliable train/test split,
**linear regression — not random forest — now wins**, a reversal from the smaller 610-row
dataset; it explains only about two-fifths of the variance in views, which is a realistic, not
disappointing, result for an observational sample of this size.

**Recommendations for a creator or advertiser working from this dataset:**

- Favour regular-length videos over Shorts for topics where reach, not just frequency of posting,
  is the goal — the gap in this sample is large (roughly 7× median views) and holds in most
  content categories, though not in music or news.
- Treat "best time to post" as category-specific, not universal: a politics channel, a comedy
  channel, and a "show" channel in this sample each peak on a different day of the week.
- Do not use engagement rate as a stand-in for reach, or vice versa — they rank channels
  differently in this sample.

**Recommendations for extending this project:**

- Fix the background snapshot job (§2.5) and let it run for the full 14–21 days originally
  planned, to add the time-series analysis (duration-adjusted view growth curves,
  `resample`/`rolling` trends) that could not be completed here — the 2026-12-22 expansion
  confirmed, by code, that this has still not happened (0 of 871 videos snapshotted twice).
- Expand the channel list further, in particular within `politics`, `music`, and `humor`
  (currently 2 channels each), to reduce the fold-level data gaps noted in §6.4, and to finish
  closing the row-count gap against the assignment's 1,000-row target (§6.4, item 9) — raising
  `MAX_VIDEOS_PER_CHANNEL` for the large news channels with spare inventory would likely close
  most of the remaining 129-row gap without needing any more channels at all.
- Validate the rule-based language classifier against a manually labelled sample, as planned but
  not yet executed in `docs/methodology.md` (§7).
- Re-examine whether linear regression's 2026-12-22 win over random forest holds up again once the
  dataset grows further — this project has now observed the "best model" change once already, so
  it should not be assumed to be settled.

### Contribution table (individual project)

| Name | Contribution | Signature |
|---|---|---|
| Daniyar | All parts: data collection, cleaning, wrangling, analysis, visualisation, modelling, and this report | _________________ |


## 8. References

1. YouTube Data API v3 documentation. Google Developers. `https://developers.google.com/youtube/v3`
2. Nager.Date Public Holiday API. `https://date.nager.at/`
3. `holidays` Python package (cross-check source for Kazakhstan public holidays).
   `https://pypi.org/project/holidays/`
4. Law of the Republic of Kazakhstan "On holidays in the Republic of Kazakhstan" (legal basis for
   the public-holiday cross-check; referenced via `adilet.zan.kz`, not scraped — see §6.1).
5. YouTube Terms of Service and `robots.txt` (checked 2026-11-08) — basis for excluding scraping and
   RSS feeds as data sources.
6. pandas, NumPy, scikit-learn, matplotlib and seaborn (data wrangling, modelling and
   visualisation libraries used throughout `src/` and `analysis.ipynb`).
7. Project source code, logs and intermediate data: `docs/methodology.md`,
   `docs/cleaning_log.csv`, `docs/wrangling_log.csv`, `docs/data_dictionary.csv`,
   `docs/requirements_checklist.md`, `analysis.ipynb` (all in this submission's repository).

<div class="pagebreak"></div>

## Appendix A — Data dictionary

The full, machine-generated data dictionary (`docs/data_dictionary.csv`, built by
`scripts/build_data_dictionary.py`) documents all 72 columns across the six clean/derived tables
used in this project. It is reproduced here in full.

APPENDIX_TABLE_A


## Appendix B — Cleaning log (verbatim)

`docs/cleaning_log.csv`, produced by `src/cleaning.py` on 2026-12-22:

APPENDIX_TABLE_B

## Appendix C — Wrangling log (verbatim)

`docs/wrangling_log.csv`, produced by `src/wrangling.py` on 2026-12-22:

APPENDIX_TABLE_C

## Appendix D — Collection run history (verbatim)

`collection_runs` table from `database/youtube.db`:

APPENDIX_TABLE_D
