"""Step 4 — data wrangling: combine sources, reshape repeated measurements.

Reads `data/clean/videos_clean.csv` (main source, already cleaned) and the
`holidays` table (second source, collected by collect_holidays.py from
Nager.Date + python-holidays) and the `video_snapshots` table (repeated
collection over time), and writes:

  * data/clean/videos_with_holidays.csv  — main table MERGED with the second
    source on publish_date_local == holidays.date (week 8 "merge" requirement).
  * data/clean/snapshots_wide.csv        — video_snapshots RESHAPED from long
    (one row per video per collection run) to wide (one column per calendar
    day collected, Asia/Almaty) (week 8 "reshape" requirement). It gains a
    new column every day the snapshot cron runs; today it has one.
  * docs/wrangling_log.csv               — one row per wrangling step.

Usage
-----
    python -m src.wrangling
"""
from __future__ import annotations

from datetime import timedelta, timezone

import pandas as pd

from src import database as db
from src.utils import get_logger
from config import settings

log = get_logger("wrangling")

KZ_TZ = timezone(timedelta(hours=5))  # Asia/Almaty, UTC+5, no DST (matches src/cleaning.py)


def _step(steps: list[dict], name: str, description: str, before, after, notes: str = "") -> None:
    steps.append({"step": name, "description": description, "before": before, "after": after,
                  "notes": notes})
    log.info("%-10s %-60s %s -> %s", name, description, before, after)


# -------------------------------------------------------------------------- C6: merge
def combine_holiday_sources(holidays: pd.DataFrame) -> pd.DataFrame:
    """Collapse the two holiday sources (Nager.Date, python-holidays) to one row
    per date: a day counts as a holiday/day-off if EITHER source says so."""
    return (holidays.groupby("date")
            .agg(is_public_holiday=("is_public_holiday", "max"),
                 is_day_off=("is_day_off", "max"),
                 holiday_period=("holiday_period", "first"),
                 holiday_name=("holiday_name", lambda s: " / ".join(sorted(set(s)))))
            .reset_index())


def merge_videos_holidays(videos: pd.DataFrame, holidays: pd.DataFrame,
                          steps: list[dict]) -> pd.DataFrame:
    before_cols = videos.shape[1]
    combined = combine_holiday_sources(holidays)
    merged = videos.merge(combined, how="left", left_on="publish_date_local", right_on="date")
    merged["is_public_holiday"] = merged["is_public_holiday"].fillna(0).astype(int)
    merged["is_day_off"] = merged["is_day_off"].fillna(0).astype(int)
    merged = merged.drop(columns=["date"])

    matched = int((merged["holiday_name"].notna()).sum())
    _step(steps, "merge", "pd.merge: videos_clean (main source, left) with holidays "
          "(second source: Nager.Date + python-holidays, right) on publish_date_local == date",
          f"{len(videos)} rows x {before_cols} cols", f"{len(merged)} rows x {merged.shape[1]} cols",
          notes=f"{matched} videos were published on a day that at least one holiday source lists "
                f"({matched / len(merged):.1%}); the rest get is_public_holiday=0, is_day_off=0")
    return merged


# -------------------------------------------------------------------------- C7: reshape
def reshape_snapshots_wide(snapshots: pd.DataFrame, steps: list[dict]) -> pd.DataFrame:
    """Long (video_id, collected_at, views) -> wide (video_id, views_<date>, ...).

    One column is added per calendar day (Asia/Almaty) the snapshot cron runs;
    when two collections land on the same day (e.g. the first-collection run
    and a same-day manual snapshot), the later one wins.
    """
    before = f"{len(snapshots)} rows x {snapshots.shape[1]} cols"
    snaps = snapshots.copy()
    snaps["collected_at"] = pd.to_datetime(snaps["collected_at"], utc=True)
    snaps["snapshot_date"] = snaps["collected_at"].dt.tz_convert(KZ_TZ).dt.date.astype(str)
    snaps = snaps.sort_values("collected_at").drop_duplicates(["video_id", "snapshot_date"], keep="last")

    wide = snaps.pivot(index="video_id", columns="snapshot_date", values="views")
    wide.columns = [f"views_{c}" for c in wide.columns]
    wide = wide.reset_index()

    _step(steps, "reshape", "pivot video_snapshots long (video_id, collected_at, views) "
          "to wide (one views_<date> column per Asia/Almaty calendar day)", before,
          f"{len(wide)} rows x {wide.shape[1]} cols",
          notes=f"{len(wide.columns) - 1} date column(s) so far; grows by one each day the "
                f"snapshot cron runs (needs 14-21 days for the time-series requirement)")
    return wide


# -------------------------------------------------------------------------- main
def main() -> int:
    settings.ensure_directories()
    steps: list[dict] = []

    videos = pd.read_csv(settings.CLEAN_DIR / "videos_clean.csv")
    holidays = db.read_table("holidays")
    snapshots = db.read_table("video_snapshots")
    log.info("Loaded %d videos, %d holiday rows, %d snapshot rows", len(videos), len(holidays),
             len(snapshots))

    merged = merge_videos_holidays(videos, holidays, steps)
    wide = reshape_snapshots_wide(snapshots, steps)

    merged_path = settings.CLEAN_DIR / "videos_with_holidays.csv"
    wide_path = settings.CLEAN_DIR / "snapshots_wide.csv"
    merged.to_csv(merged_path, index=False)
    wide.to_csv(wide_path, index=False)

    log_path = settings.DOCS_DIR / "wrangling_log.csv"
    pd.DataFrame(steps).to_csv(log_path, index=False)

    log.info("Wrote %d rows -> %s", len(merged), merged_path)
    log.info("Wrote %d rows -> %s", len(wide), wide_path)
    log.info("Wrote wrangling log (%d steps) -> %s", len(steps), log_path)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
