"""Step 3 — clean the collected videos and channels tables.

Reads from `database/youtube.db` (raw, as collected), applies the cleaning
rules below in order, and writes:
  * data/clean/videos_clean.csv
  * data/clean/channels_clean.csv
  * docs/cleaning_log.csv   — one row per rule, with rows_before/affected/after

Cleaning rules (weeks 6-7 of the assignment)
---------------------------------------------
1. Types       — parse published_at to datetime; add Asia/Almaty local time
                 parts (hour/weekday/date) used later for the time-series
                 analysis; cast count columns to nullable integers.
2. Missing     — document (never silently impute) genuinely missing fields:
                 default_audio_language, channel country.
3. Duplicates  — drop exact video_id duplicates and rows with no video_id /
                 published_at (defensive; the collection script already
                 prevents both, so this is expected to remove 0 rows).
4. Text        — strip whitespace; redact e-mails, phone numbers and URLs
                 from descriptions (ethics rule: no personal data kept).
5. Outliers    — flag (not drop) extreme view counts per video_format using
                 the IQR rule on log1p(views); removing them would bias the
                 exact "what makes a video popular" question away from its
                 answer, so they stay in the table with a flag column.
6. Units       — duration in minutes as well as seconds; engagement_rate;
                 video_age_days at the time of collection.
7. Language    — run src.language_detection on title+description (not done
                 at collection time) and write the result back to the DB.

Usage
-----
    python -m src.cleaning
"""
from __future__ import annotations

import re
from datetime import timedelta, timezone

import numpy as np
import pandas as pd

from src import database as db
from src.language_detection import classify_frame
from src.utils import get_logger, utc_now_iso
from config import settings

log = get_logger("cleaning")

KZ_TZ = timezone(timedelta(hours=5))  # Asia/Almaty, UTC+5, no DST (matches collect_snapshots.py)

# Allows a space before the TLD ("user@gmail. com"), a common anti-autolink
# trick on YouTube; found via a leftover-"@" check after the first cleaning run.
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.\s*[\w-]+)+")
URL_RE = re.compile(r"https?://\S+|www\.\S+")
# Kazakhstani mobile numbers: +7/8 followed by 10 digits, with optional
# spaces/dashes/brackets. Deliberately broad: over-redacting a false-positive
# digit run is safer than leaving a real phone number in the clean table.
PHONE_RE = re.compile(r"(?:\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b")


def _step(steps: list[dict], name: str, description: str, before: int, affected: int,
          after: int, notes: str = "") -> None:
    steps.append({"step": name, "description": description, "rows_before": before,
                  "rows_affected": affected, "rows_after": after, "notes": notes})
    log.info("%-12s %-55s affected=%d rows=%d->%d", name, description, affected, before, after)


# -------------------------------------------------------------------------- load
def load_raw() -> tuple[pd.DataFrame, pd.DataFrame]:
    videos = db.read_table("videos")
    channels = db.read_table("channels")
    return videos, channels


# -------------------------------------------------------------------------- 1. types
def clean_types(df: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(df)
    df["published_at"] = pd.to_datetime(df["published_at"], utc=True, errors="coerce")
    df["source_collected_at"] = pd.to_datetime(df["source_collected_at"], utc=True, errors="coerce")
    bad_dates = int(df["published_at"].isna().sum())

    published_local = df["published_at"].dt.tz_convert(KZ_TZ)
    df["publish_hour_local"] = published_local.dt.hour
    df["publish_weekday_local"] = published_local.dt.day_name()
    df["publish_date_local"] = published_local.dt.date.astype("string")

    int_cols = ["views", "likes", "comments", "duration_seconds", "subscriber_count",
               "embed_width", "embed_height"]
    for col in int_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    _step(steps, "types", "parse published_at; add Asia/Almaty hour/weekday/date; cast counts to Int64",
          before, bad_dates, len(df), notes="rows_affected = unparseable published_at (should be 0)")
    return df


# -------------------------------------------------------------------------- 2. missing
def document_missing(df: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(df)
    missing_audio = int(df["default_audio_language"].isna().sum())
    _step(steps, "missing", "default_audio_language left as missing (not imputed): "
          "YouTube does not require uploaders to set it", before, missing_audio, before,
          notes="informational only; no rows changed")
    return df


# -------------------------------------------------------------------------- 3. duplicates
def drop_duplicates(df: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(df)
    df = df[df["video_id"].notna() & df["published_at"].notna()]
    dropped_missing_key = before - len(df)
    before2 = len(df)
    df = df.drop_duplicates(subset="video_id", keep="first")
    dropped_dupes = before2 - len(df)
    _step(steps, "duplicates", "drop rows with no video_id/published_at, then drop duplicate video_id",
          before, dropped_missing_key + dropped_dupes, len(df))
    return df


# -------------------------------------------------------------------------- 4. text
def clean_text(df: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(df)
    df["title"] = df["title"].fillna("").str.strip()
    desc = df["description"].fillna("").str.strip()

    has_email = desc.str.contains(EMAIL_RE)
    has_phone = desc.str.contains(PHONE_RE)
    has_url = desc.str.contains(URL_RE)

    desc = desc.str.replace(EMAIL_RE, "[redacted-email]", regex=True)
    desc = desc.str.replace(PHONE_RE, "[redacted-phone]", regex=True)
    desc = desc.str.replace(URL_RE, "[url]", regex=True)
    df["description"] = desc

    df["tags"] = df["tags"].fillna("").str.split("|").apply(
        lambda parts: "|".join(p.strip() for p in parts if p.strip()))
    df["tag_count"] = df["tags"].apply(lambda s: 0 if s == "" else s.count("|") + 1)

    _step(steps, "text_pii", "redact e-mails/phone numbers, replace URLs with [url] in description",
          before, int((has_email | has_phone | has_url).sum()), before,
          notes=f"emails={int(has_email.sum())} phones={int(has_phone.sum())} urls={int(has_url.sum())}")
    return df


# -------------------------------------------------------------------------- 5. outliers
def flag_outliers(df: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(df)
    df["log_views"] = np.log1p(df["views"].astype("float64"))
    flags = pd.Series(False, index=df.index)
    for _, grp in df.groupby("video_format"):
        q1, q3 = np.percentile(grp["log_views"], [25, 75])
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        flags.loc[grp.index] = (grp["log_views"] < lower) | (grp["log_views"] > upper)
    df["views_outlier"] = flags
    _step(steps, "outliers", "flag (do not drop) views outside 1.5*IQR of log1p(views), per video_format",
          before, int(flags.sum()), before,
          notes="kept in the table; removing viral videos would bias the popularity question")
    return df


# -------------------------------------------------------------------------- 6. units / derived
def add_derived_columns(df: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(df)
    df["duration_minutes"] = np.round(df["duration_seconds"].astype("float64") / 60, 2)
    views_f = df["views"].astype("float64")
    df["engagement_rate"] = np.where(
        views_f > 0, (df["likes"].fillna(0) + df["comments"].fillna(0)) / views_f, np.nan)
    age = (df["source_collected_at"] - df["published_at"]).dt.total_seconds() / 86400
    df["video_age_days"] = np.round(age, 2)
    negative_age = int((df["video_age_days"] < 0).sum())
    _step(steps, "units", "add duration_minutes, engagement_rate, video_age_days",
          before, negative_age, before,
          notes="rows_affected = videos whose published_at is after their own collection time (should be 0)")
    return df


# -------------------------------------------------------------------------- 7. language
def classify_languages(df: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(df)
    # classify_frame expects str|None for the declared-language columns; a pandas
    # NaN (a float, even after .where(..., None) under the pandas string dtype)
    # reaches classify()'s `or` chain and crashes on .lower(). "" is falsy too.
    text_input = df.assign(
        default_audio_language=df["default_audio_language"].fillna(""),
        default_language=df["default_language"].fillna(""))
    result = classify_frame(text_input, title_col="title", desc_col="description",
                            audio_col="default_audio_language", lang_col="default_language")
    df["language"] = result["language"]
    df["language_confidence"] = result["language_confidence"]
    df["language_method"] = result["language_method"]
    with db.session() as conn:
        db.update_video_language(conn, df[["video_id", "language", "language_confidence",
                                           "language_method"]].to_dict("records"))
    _step(steps, "language", "classify Kazakh/Russian/mixed/other/unknown from title+description "
          "(src.language_detection); written back to videos table", before, before, before,
          notes=str(df["language"].value_counts().to_dict()))
    return df


# -------------------------------------------------------------------------- channels
def clean_channels(channels: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    before = len(channels)
    channels["channel_name"] = channels["channel_name"].fillna("").str.strip()
    for col in ("subscriber_count", "channel_view_count", "channel_video_count"):
        channels[col] = pd.to_numeric(channels[col], errors="coerce").astype("Int64")
    missing_country = int(channels["country"].isna().sum())
    channels["kz_basis_documented"] = channels["kz_basis"].notna() & (channels["kz_basis"] != "")
    _step(steps, "channels", "cast subscriber/view/video counts to Int64; document missing "
          "country (kept, inclusion justified by kz_basis instead per methodology.md)",
          before, missing_country, before)
    return channels


# -------------------------------------------------------------------------- main
def main() -> int:
    settings.ensure_directories()
    steps: list[dict] = []
    videos, channels = load_raw()
    log.info("Loaded %d videos, %d channels from %s", len(videos), len(channels), settings.DB_PATH)

    videos = clean_types(videos, steps)
    videos = document_missing(videos, steps)
    videos = drop_duplicates(videos, steps)
    videos = clean_text(videos, steps)
    videos = flag_outliers(videos, steps)
    videos = add_derived_columns(videos, steps)
    videos = classify_languages(videos, steps)
    channels = clean_channels(channels, steps)

    videos_path = settings.CLEAN_DIR / "videos_clean.csv"
    channels_path = settings.CLEAN_DIR / "channels_clean.csv"
    videos.to_csv(videos_path, index=False)
    channels.to_csv(channels_path, index=False)

    log_df = pd.DataFrame(steps)
    log_path = settings.DOCS_DIR / "cleaning_log.csv"
    log_df.to_csv(log_path, index=False)

    log.info("Wrote %d clean videos -> %s", len(videos), videos_path)
    log.info("Wrote %d clean channels -> %s", len(channels), channels_path)
    log.info("Wrote cleaning log (%d steps) -> %s", len(log_df), log_path)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
