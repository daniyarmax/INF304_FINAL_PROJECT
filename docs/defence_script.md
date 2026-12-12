# Defence Script — What makes a YouTube video popular in Kazakhstan? (Topic E1)

_Individual project (single-member contribution table per `docs/requirements_checklist.md`,
section H). The material below is split into **three parts** purely to structure the
10-minute presentation and the prep work — the same person (you) presents all three and
must be ready to answer questions on any of them, per the assignment's rule that "the
teacher asks each member about any part, including code." If a teammate is ever approved
and added, each part maps directly onto one presenter._

Last updated: 2026-12-12. Source of truth for every number below: `docs/requirements_checklist.md`,
`docs/cleaning_log.csv`, `docs/wrangling_log.csv`, `docs/data_dictionary.csv`, and `analysis.ipynb`.

---

## Before you present: current, honest status

| Done | Not yet done (and why) |
|---|---|
| Channel/video collection (24 channels, 610 videos) | Time series (C10) — blocked on the snapshot cron, which started 2026-12-12 and needs 14–21 days |
| Cleaning (types, duplicates, PII redaction, outliers, language) | Report write-up (`report.pdf`) and slides (`slides.pdf`) |
| Data dictionary (72 columns, 6 tables) | Ethics & limitations section of the report (the rules are *implemented* in code; the prose isn't written yet) |
| Wrangling (merge with holidays, reshape of snapshots) | Professor approval for working alone and for topic E1 — still unconfirmed |
| Visualisation (7 charts) and aggregation (groupby/pivot/crosstab/transform/apply) | Week-11 proposal doc, backup-source confirmation, research-article bonus decision |
| Modelling (baseline vs. linear regression vs. random forest) | |

Do not claim the project is "finished" at the defence — claim it is **on track, with a
clearly scoped remainder**, and point at this table if asked.

---

## Part A — Presenter 1: Data collection and cleaning (weeks 1–8)

**Own these files:** `config/channels_seed.csv`, `collection/*.py`, `src/cleaning.py`,
`src/database.py`, `docs/cleaning_log.csv`, `docs/methodology.md` (sections 1–7).

**What to say:**
- The research question: *which video and channel characteristics are associated with the
  popularity of YouTube videos published by Kazakhstan-based channels?* It's observational,
  not causal — say this proactively, before anyone asks.
- Channel selection: 24 Kazakhstani channels across 6 content categories — sport, comedy,
  podcast, show, series, politics (e.g. Jaidarman, Stand Up Astana, dope soz, NTK,
  JURTTYŃ BALASY). This is a convenience sample, not a random sample of Kazakh YouTube —
  state this as a limitation, don't wait to be asked.
- Collection method: YouTube Data API v3 only, two methods combined (web API +
  repeated/daily collection for the time series), stored in SQLite
  (`database/youtube.db`). 610 videos sampled from a 365-day window, a seeded random
  sample (not just the newest videos, which would bias towards young videos).
- Second source: Kazakhstan public holidays from the Nager.Date API, cross-checked against
  the `python-holidays` package.
- Cleaning, with exact numbers (`docs/cleaning_log.csv`):
  - 610 videos, **0 duplicates**, 0 invalid rows (the collection code already filters
    most problems before cleaning even runs).
  - **98 e-mails, 31 phone numbers, 239 URLs redacted** from descriptions — this is the
    ethics/privacy requirement in action, not an afterthought.
  - **9 videos flagged (not dropped)** as view-count outliers per video format, using the
    IQR rule on `log1p(views)`. Be ready to explain *why not dropped*: removing viral
    videos would bias the exact question this project is trying to answer.
  - Every video's **language classified** (Kazakh/Russian/mixed/other/unknown) — this
    didn't exist at collection time; it's a rule-based classifier in
    `src/language_detection.py` using Kazakh-specific letters and stopwords, not the
    channel's declared country.

**Likely questions and how to answer them:**
- *"Why SQLite and not just CSV files?"* — Because two collection methods are required and
  one of them is "repeated collection over time"; SQLite lets `video_snapshots` append
  daily without duplicating or overwriting the first-collected row, and `UNIQUE` constraints
  prevent accidental double-inserts, which plain CSV appends can't guarantee as cleanly.
- *"How do you know a channel is really Kazakhstani if the API's country field is empty?"*
  — The `kz_basis` column in `config/channels_seed.csv` documents a human-checked
  justification for every channel where `country` is missing (stated in
  `docs/methodology.md`, section 4).
- *"Show me the collection script running live."* — Be ready to run
  `python -m collection.collect_channels` or `python -m collection.collect_videos --pilot 3`
  from the terminal if asked (per the assignment's rule that the teacher may ask you to
  run a part of the collection live).
- *"Why redact phone numbers/e-mails instead of dropping the whole description?"* — The
  description text itself is used for language classification; dropping it would lose a
  real analytical signal, so only the PII substrings are replaced, not the whole field.

---

## Part B — Presenter 2: Wrangling and visualisation (week 8–9)

**Own these files:** `src/wrangling.py`, `docs/wrangling_log.csv`, `analysis.ipynb` (Parts
1–2), `reports/figures/01`–`07*.png`.

**What to say:**
- Merge (week 8 requirement): the main table (`videos_clean`) was merged with the holidays
  second source on `publish_date_local == date`. **30 of 610 videos** (4.9%) were published
  on a day at least one holiday source lists; 20 of those on an official public holiday.
- Reshape (week 8 requirement): `video_snapshots` was pivoted from long format (one row per
  video per collection run) to wide format (one `views_<date>` column per day). It has one
  date column today and gains one automatically every day the snapshot cron runs.
- Visualisation — walk through all 7 charts in `reports/figures/`, in order, each with its
  one-sentence finding already written under it in `analysis.ipynb`:
  1. **Histogram** — views are heavily right-skewed even on a log scale → justifies
     modelling `log1p(views)`, not raw views.
  2. **Bar (median views by category)** — show (160,527) and comedy (130,752) channels
     vastly outdraw sport (2,024): an ~80x gap.
  3. **Box plot (views by format)** — regular videos (233,444 median) crush Shorts
     (15,491) despite Shorts outnumbering them 406 to 204.
  4. **Scatter (duration vs. views)** — weak-to-moderate positive correlation on the log
     scale (r ≈ 0.47).
  5. **Heatmap (weekday × category)** — the best publish day depends on category: comedy
     peaks Friday (421,502), show peaks Sunday (267,150). There's no single "best day."
  6. **Pie (language share)** — Russian (47.7%) and Kazakh (45.9%) are almost even
     overall.
  7. **Bonus bar (holiday vs. regular day)** — holiday-published videos trend higher
     (78,504 vs 30,915 median), but n=20 is small — say this caveat unprompted.

**Likely questions and how to answer them:**
- *"Why merge on date instead of channel?"* — Because the holidays table has nothing to
  do with channels; it's a per-date property of Kazakhstan, so the natural join key is the
  video's own publish date (converted to Asia/Almaty local time first, since UTC dates
  can shift the calendar day).
- *"Isn't a pivot with only one date column pointless right now?"* — No: the mechanism is
  what's graded and what the time-series analysis will consume later; it already handles
  same-day duplicate collection runs correctly (keeps the later one), which matters once
  there are many days of data.
- *"Why pick these 6 chart types specifically?"* — Each answers a different sub-question
  from `docs/methodology.md` (language, format, duration, timing, holidays) — they weren't
  chosen just to hit a quota of "6 different kinds."

---

## Part C — Presenter 3: Aggregation, modelling, and ethics/limitations (week 10–12, 14–15)

**Own these files:** `analysis.ipynb` (Parts 3 and 5), `reports/figures/08`–`09*.png`,
`docs/methodology.md` (sections 8–9), `docs/requirements_checklist.md` (section D).

**What to say — aggregation:**
- `groupby().agg()` with several functions at once (count, median, mean, mean engagement
  rate) by category: politics has the *highest* mean engagement rate (4.9%) despite
  ranking only 3rd in median views — engagement and reach don't move together.
- `pivot_table`: regular beats Shorts in median views within *every single* category —
  most dramatically in comedy (350,379 vs 25,751).
- `crosstab`: language is sharply segmented by category — sport is 100% Kazakh/mixed (0
  Russian); politics is 97% Russian (35/36). A channel's category predicts its language
  better than any single metadata field.
- `transform` (z-score within category): re-ranking videos by how unusual they are
  *relative to their own category's baseline*, not by raw views, surfaces a different
  top-5 — including a sport video that only ranks highly because sport's own baseline is
  so low.
- `apply` (custom per-channel stat): Qsport Qazaqstan has the highest share of its own
  videos flagged as an outlier (10%, 3 of 30) of any channel sampled.

**What to say — modelling:**
- Target: `log1p(views)`. Models: `DummyRegressor` (baseline) vs. `LinearRegression` vs.
  `RandomForestRegressor`. Likes/comments were **deliberately excluded** as predictors —
  say this before being asked — because they're measured at the same time as the target
  (leakage). `video_age_days` is included only as an exposure-time control, not a claimed
  "driver" of popularity.
- **Show the single-split result first, and explain why it's a trap:** one random 80/20
  channel split (`GroupShuffleSplit`) gave *negative* R² for every model, including the
  baseline. With only 23 channels contributing videos, one unlucky split can make train and
  test look like different populations.
- **Then the real result:** 5-fold `GroupKFold` (grouped by `channel_id`, so no channel
  appears on both sides of a fold):

  | Model | MAE (log scale) | R² |
  |---|---|---|
  | Baseline (mean) | 1.87 ± 0.25 | −0.25 ± 0.28 |
  | Linear Regression | 1.50 ± 0.33 | 0.13 ± 0.39 |
  | **Random Forest** | **1.43 ± 0.14** | **0.23 ± 0.17** |

  Random forest wins on *both* average performance and fold-to-fold stability (much lower
  standard deviation) — that stability argument is the more defensible claim than the R²
  number alone.
- Feature importance: duration (~49%), subscriber count (~12%), Russian-language
  classification (~11%) — over 70% combined. Be ready to say this plainly: *duration is the
  single strongest signal of how many views a video gets in this dataset.*

**What to say — ethics and limitations (own this unprompted, don't wait for the Q&A):**
- Legal collection: official API only, no scraping, ≥1s between requests, identifying
  User-Agent, no viewer-level data or comment text collected.
- Personal data: e-mails/phone numbers/URLs redacted from descriptions during cleaning
  (give the exact counts from Part A: 98/31/239).
- Limits that matter most: (1) R² ≈ 0.2 means most of the variance in views is still
  unexplained — expected for 610 rows across 23 channels, not a failure; (2) the channel
  list is a convenience sample, so results don't generalise to all of Kazakh YouTube; (3)
  politics has only 2 channels, so that category sometimes vanishes entirely from a fold's
  train or test side — a direct, visible consequence of the small sample; (4) the "Short vs
  regular" classifier is a heuristic (duration + embed aspect ratio), documented as a
  limitation in `docs/methodology.md`, section 8.

**Likely questions and how to answer them:**
- *"Why is R² so low — is the model bad?"* — Reframe: the goal (per the assignment) is an
  honest answer, not a perfect model. An R² around 0.2 on a 610-row observational sample
  with only 23 channels is a believable, defensible number — a suspiciously high R² here
  would be the real red flag (likely leakage).
- *"Why random forest and not something fancier?"* — It already beats linear regression on
  both axes that matter (mean error and stability) on a dataset this size; adding
  complexity (e.g. gradient boosting) without more data would risk overfitting, and that
  tradeoff is worth stating explicitly if asked.
- *"Why GroupKFold and not plain K-fold?"* — Plain K-fold would let the same channel's
  videos appear in both train and test, so the model could partly just "memorize" a
  channel's typical view count instead of learning generalizable features — stated as a
  leakage rule in `docs/methodology.md`.

---

## Contribution table (F9 — individual project)

| Name | Contribution | Signature |
|---|---|---|
| _(your name)_ | All parts: collection, cleaning, wrangling, visualisation, aggregation, modelling, documentation | _(sign here)_ |

---

## If asked to run something live

Have a terminal open in the project root with the venv active (`source .venv/bin/activate`)
and be ready to run, in this order of increasing risk/cost:
1. `python -m pytest -q` — all 25 tests pass, 0 API calls, instant.
2. `python -m collection.collect_channels` — re-resolves the 24 seed channels (cheap, ~25
   quota units).
3. `python -m collection.collect_videos --pilot 3` — live collection for 3 channels.
4. `jupyter nbconvert --to notebook --execute --inplace analysis.ipynb` — re-runs the whole
   analysis from the current database state (takes a few seconds; do this ahead of time,
   not live, unless specifically asked).
