# Defence speech — spoken script for `reports/slides (1).pdf`

Matches the 15-slide deck exactly, slide by slide, with the presenter badges shown on each
slide: **Kadir** (slides 3–5, Collection & cleaning), **Daniyar** (slides 6–9, Wrangling &
visualisation), **Sayat** (slides 10–13, Modelling & limits). Slides 1-2 and 14-15 are shared.

Estimated total speaking time below is **~11 minutes** at a natural pace. The assignment asks
for 10 — see "If you're running long" at the end for the first three lines to cut live.

---

## Slide 1 — Title (Kadir, ~25s)

> Good [morning/afternoon]. Today we're answering one question: **what makes a YouTube video
> popular in Kazakhstan?** Our evidence is twenty-four Kazakhstan-based channels, six hundred
> ten videos, collected end-to-end through the YouTube Data API — nothing scraped, nothing
> borrowed from a ready-made dataset. I'm Kadir, and together with Daniyar and Sayat, we'll walk
> you through how we collected this data, what it actually shows, and where it still falls
> short.

## Slide 2 — Roadmap (Kadir, ~20s)

> We've split the work into three parts. I'll cover **collection and cleaning** — how we got the
> data and made it trustworthy. Daniyar takes **wrangling and visualisation** — merging in
> holidays and six-plus charts of what the data shows. And Sayat closes with **aggregation,
> modelling, and what we still don't know.**

---

## Part A — Kadir: Collection & cleaning

### Slide 3 — Why these 24 channels (~50s)

> Our research question: what combination of format, timing, language and channel drives view
> counts for Kazakhstani YouTube content? We didn't scrape a ready-made dataset — we hand-picked
> twenty-four channels across six everyday categories popular with Kazakh audiences: seven
> comedy channels, six series, three each of sport, podcast and show, and two politics channels.
> Every one of them was resolved to a real `@handle` and verified live through the API.

### Slide 4 — A pipeline we built and ran ourselves (~55s)

> Here's the pipeline, start to finish. Channels resolve to handles, we pull videos from the last
> twelve months, we snapshot views, likes and comments daily, and everything lands in one SQLite
> database — a single source of truth. All twenty-four channels resolved on the first production
> run. We collected six hundred ten videos, spending about one hundred sixty-one of our
> ten-thousand-unit daily quota — plenty of headroom left. And I'll say this plainly: our very
> first API key wasn't actually an API key — it was a Google OAuth client ID. Two collection runs
> failed before we caught it. That's exactly the kind of thing we want to show you, not hide.

### Slide 5 — Cleaning, honestly (~55s)

> Cleaning, and we tried to do it honestly — flag problems, don't hide them. Zero duplicates
> among the six hundred ten videos. We redacted ninety-eight e-mails, thirty-one phone numbers
> and two hundred thirty-nine URLs out of video descriptions — that's our privacy pass. Nine
> videos got **flagged** as statistical outliers by the IQR rule on log views — flagged, not
> dropped, because removing the videos that went viral would bias the exact question we're
> trying to answer. And every video got a language label: two hundred ninety-one Russian, two
> hundred eighty Kazakh, thirty-four mixed — almost an even split. Over to Daniyar.

---

## Part B — Daniyar: Wrangling & visualisation

### Slide 6 — Merging a second source, reshaping a third (~60s)

> Thanks, Kadir. Two wrangling steps here. First, a **merge**: we left-joined every video onto a
> Kazakhstan public-holiday calendar, combining the Nager.Date API with the Python `holidays`
> package. Thirty of our six hundred ten videos — about five percent — were published on a day at
> least one source lists as a holiday, and twenty of those on an official public holiday, like
> Nauryz Meyramy. Second, a **reshape**: we pivoted our daily view-count snapshots from long
> format into wide format — one column per day, which is the shape a real time series needs. And
> look at the holiday chart: videos published on a public holiday had a median of seventy-eight
> thousand views versus about thirty-one thousand on a regular day. Suggestive — but only twenty
> holiday videos, so we're not calling it conclusive yet.

### Slide 7 — What the numbers look like (~50s)

> Two findings here. Show channels and comedy channels crush sport — a hundred sixty thousand and
> a hundred thirty thousand median views versus just two thousand for sport, roughly an
> **eighty-times gap**. And format matters just as much: regular videos get two hundred
> thirty-three thousand median views against just fifteen thousand for Shorts — even though
> Shorts outnumber regular videos two to one in our sample.

### Slide 8 — Duration and timing both matter (~50s)

> Longer videos trend toward higher views — a correlation of about zero-point-four-seven on the
> log scale — mostly driven by the regular-length videos. And there's no single best day to post:
> comedy peaks on Friday at four hundred twenty-one thousand median views, while show peaks on
> Sunday at two hundred sixty-seven thousand. The right answer depends entirely on category.

### Slide 9 — Five ways to summarise 610 rows (~55s)

> Before I hand off to Sayat — five different ways we summarised these six hundred ten rows.
> `groupby` with multiple aggregate functions at once. A `pivot_table` crossing category against
> format. A `crosstab` of category against language. A `transform` step that z-scores views
> *within* each category, to surface each category's own standout videos. And a custom `apply`
> function — a per-channel outlier share that pandas doesn't give you out of the box. Sayat, over
> to you.

---

## Part C — Sayat: Modelling & limits

### Slide 10 — Predicting log(views) — and testing it honestly (~65s)

> Thanks, Daniyar. We're predicting log of views, from duration, publish timing, language,
> subscriber count and tags — **deliberately excluding** likes and comments, because those are
> measured at the same time as views and would just leak the answer. Here's the pitfall we caught
> ourselves: with only twenty-three channels actually contributing videos, one single eighty-twenty
> train/test split is basically a coin flip — it gave **every single model** a negative
> R-squared. So instead we used five-fold GroupKFold, where every channel gets held out exactly
> once. No channel's videos ever cross between train and test. That's the number we actually
> report.

### Slide 11 — Random forest beats the baseline, reliably (~55s)

> And here's that number. Averaged over five channel-grouped folds, random forest gets a mean
> absolute error of one-point-four-three and an R-squared of about zero-point-two-three — beating
> both linear regression and a naive mean-only baseline. But just as important as the average:
> random forest's fold-to-fold spread is much tighter — plus or minus zero-point-one-four, versus
> plus or minus zero-point-three-three for linear regression. That consistency across channels
> it's never seen is, if anything, the stronger claim than the R-squared number by itself.

### Slide 12 — What the model actually leans on (~50s)

> So what's the model leaning on? Video duration, by a wide margin — about forty-nine percent of
> its total importance. Then channel subscriber count at twelve percent, and whether the text was
> classified as Russian-language, at eleven percent. Those three alone account for over seventy
> percent of what the random forest uses to predict views.

### Slide 13 — What this result does — and doesn't — show (~60s)

> And we want to be upfront about limits. Twenty-three to twenty-four channels is enough for a
> class project, not enough to speak for all of Kazakh YouTube. We don't have a real time series
> yet — our daily snapshot job needs fourteen to twenty-one days to accumulate before we can plot
> an actual trend. Everything here is **correlation, not causation** — Russian-language text
> being predictive says nothing about *why*; audience size and category are the more likely
> story. And on ethics: we only ever collected public video and channel metadata, and any e-mail
> or phone number that showed up in a description was redacted before we analysed anything.

---

## Closing — shared (slides 14–15, ~70s total)

### Slide 14 — Done: what we delivered

> **Sayat:** To sum up where we are. Collection pipeline: done — six hundred ten videos from
> twenty-four channels, with a live-verified API key.
>
> **Kadir:** Cleaning: done — types parsed, personal data redacted, outliers flagged, every
> video's language classified.
>
> **Daniyar:** Wrangling: done — the holiday merge and the long-to-wide snapshot reshape. Charts
> and aggregation: done — six-plus charts and five aggregation techniques, all living in
> `analysis.ipynb`.

### Slide 15 — Thank you / Q&A

> **Sayat (or whoever wraps up):** That's what we have. Thank you — we're happy to take
> questions, and if it's useful, we can run the live collection script, open the notebook, or walk
> through any chart on screen right now.

---

## If you're running long

The script above runs to roughly 11 minutes read at a normal pace. To get closer to 10, cut
these first, in order — each loses ~15–20 seconds without losing a finding or a number:

1. Slide 4: drop the sentence "That's exactly the kind of thing we want to show you, not hide."
   (the API-key story still lands without the editorializing line).
2. Slide 10: drop "No channel's videos ever cross between train and test." (redundant with the
   sentence right before it).
3. Slide 13: shorten "audience size and category are the more likely story" to "audience size
   and category more likely explain it."
