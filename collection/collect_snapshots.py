"""Step 3 — repeated collection: daily statistics snapshot of every stored video.

Collection method: repeated collection over time (course weeks 5 and 11),
using `videos.list?part=statistics` in batches of 50 IDs (1 quota unit per 50
videos, so ~30 units per day for 1,500 videos).

Every run APPENDS rows to video_snapshots; nothing is overwritten. Videos that
are no longer returned by the API (deleted / made private) get a row with
is_available = 0 and empty statistics so that the disappearance is recorded.

A guard prevents a second snapshot on the same Kazakhstan calendar day
(UTC+5) unless --force is given. Schedule this script daily at the same time
(see scripts/daily_snapshot.sh and README).

Usage
-----
    python -m collection.collect_snapshots
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone

from src.utils import chunked, get_logger, to_int, utc_now, utc_now_iso
from src import database as db
from src.youtube_client import QuotaExceededError, YouTubeAPIError, YouTubeClient

log = get_logger("collect_snapshots")
SCRIPT = "collect_snapshots"
KZ_TZ = timezone(timedelta(hours=5))


def already_ran_today(conn) -> bool:
    today_kz = utc_now().astimezone(KZ_TZ).date().isoformat()
    for (finished,) in conn.execute(
            "SELECT finished_at FROM collection_runs WHERE script=? AND status='ok'", (SCRIPT,)):
        if finished and db_ts_to_kz_date(finished) == today_kz:
            return True
    return False


def db_ts_to_kz_date(ts: str) -> str:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(KZ_TZ).date().isoformat()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Daily statistics snapshot")
    parser.add_argument("--force", action="store_true", help="allow a 2nd run on the same day")
    args = parser.parse_args(argv)

    db.init_db()
    with db.session() as conn:
        if already_ran_today(conn) and not args.force:
            log.info("A snapshot was already taken today (Asia/Almaty date). Use --force to override.")
            return 0
        video_ids = db.all_video_ids(conn)
    if not video_ids:
        log.error("No videos in the database yet. Run collect_videos first.")
        return 1

    client = YouTubeClient()
    collected_at = utc_now_iso()        # one timestamp per run -> aligned daily panel
    with db.session() as conn:
        db.start_run(conn, client.run_id, SCRIPT, collected_at)

    status, rows = "ok", []
    try:
        for i, batch in enumerate(chunked(video_ids, 50)):
            payload = client.get("videos", {"part": "statistics", "id": ",".join(batch),
                                            "maxResults": 50}, save_as=f"stats_b{i:03d}")
            returned = {it["id"]: it.get("statistics", {}) for it in payload.get("items", [])}
            for vid in batch:
                stats = returned.get(vid)
                rows.append({"video_id": vid, "run_id": client.run_id, "collected_at": collected_at,
                             "is_available": int(stats is not None),
                             "views": to_int(stats.get("viewCount")) if stats else None,
                             "likes": to_int(stats.get("likeCount")) if stats else None,
                             "comments": to_int(stats.get("commentCount")) if stats else None})
    except (QuotaExceededError, YouTubeAPIError) as exc:
        status = "partial"
        log.error("Snapshot interrupted: %s", exc)

    with db.session() as conn:
        written = db.insert_snapshots(conn, rows)
        db.finish_run(conn, client.run_id, SCRIPT, utc_now_iso(), status, client.quota_used,
                      written, f"{len(video_ids)} videos requested")
    unavailable = sum(1 for r in rows if not r["is_available"])
    log.info("Snapshot %s: %d rows written (%d unavailable), quota %d units",
             status, written, unavailable, client.quota_used)
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
