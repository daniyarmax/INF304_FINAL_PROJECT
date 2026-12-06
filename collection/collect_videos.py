"""Step 2 — collect a random sample of videos per channel within the publication window.

Collection method: YouTube Data API v3 (`playlistItems.list` on each channel's
uploads playlist, then `videos.list` in batches of 50 IDs). `search.list` is
deliberately NOT used (100 units per call versus 1).

Sampling design
---------------
For every channel we list all uploads published inside the window
[window_end - PUBLICATION_WINDOW_DAYS, window_end] and draw a simple random
sample of at most MAX_VIDEOS_PER_CHANNEL videos (seeded, reproducible). This
avoids the bias of taking only the newest videos, which would all be very young.

The window is fixed on the first run and stored in
data/interim/collection_window.json, so that a resumed run uses the same window.

Resumability: progress is committed per channel (table channel_progress);
re-running skips finished channels. If the daily quota runs out the script
stops cleanly and can be resumed the next day.

Usage
-----
    python -m collection.collect_videos                  # all channels
    python -m collection.collect_videos --pilot 3        # pilot: first 3 channels
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime, timedelta, timezone

from src.utils import chunked, get_logger, parse_iso8601_duration, to_int, utc_now_iso
from src import database as db
from src.video_format import classify_format
from src.youtube_client import QuotaExceededError, YouTubeAPIError, YouTubeClient
from config import settings

log = get_logger("collect_videos")
SCRIPT = "collect_videos"
WINDOW_FILE = settings.INTERIM_DIR / "collection_window.json"
VIDEO_PARTS = "snippet,contentDetails,statistics,player"


def get_window(reset: bool = False) -> tuple[datetime, datetime]:
    if WINDOW_FILE.exists() and not reset:
        data = json.loads(WINDOW_FILE.read_text())
    else:
        end = datetime.now(timezone.utc).replace(microsecond=0)
        start = end - timedelta(days=settings.PUBLICATION_WINDOW_DAYS)
        data = {"window_start": start.isoformat(), "window_end": end.isoformat(),
                "days": settings.PUBLICATION_WINDOW_DAYS,
                "max_videos_per_channel": settings.MAX_VIDEOS_PER_CHANNEL,
                "random_seed": settings.RANDOM_SEED}
        WINDOW_FILE.parent.mkdir(parents=True, exist_ok=True)
        WINDOW_FILE.write_text(json.dumps(data, indent=2))
    return datetime.fromisoformat(data["window_start"]), datetime.fromisoformat(data["window_end"])


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def list_ids_in_window(client: YouTubeClient, channel: dict, start: datetime,
                       end: datetime) -> tuple[list[str], str]:
    """Walk the uploads playlist (newest first) and keep IDs inside the window."""
    ids, oldest_seen, stopped_by = [], None, "end_of_playlist"
    pages = client.paginate(
        "playlistItems",
        {"part": "contentDetails", "playlistId": channel["uploads_playlist_id"], "maxResults": 50},
        save_prefix=channel["channel_id"], max_pages=settings.MAX_PLAYLIST_PAGES_PER_CHANNEL)
    page_count = 0
    for page in pages:
        page_count += 1
        page_dates = []
        for item in page.get("items", []):
            details = item.get("contentDetails", {})
            published = details.get("videoPublishedAt")   # absent for private/deleted
            if not published:
                continue
            ts = _parse_ts(published)
            page_dates.append(ts)
            if start <= ts <= end:
                ids.append(details["videoId"])
        if page_dates:
            oldest_seen = min(page_dates)
            # uploads playlist is newest-first: once a whole page is older than
            # the window there is nothing left to collect
            if max(page_dates) < start:
                stopped_by = "window_start_reached"
                break
    if page_count >= settings.MAX_PLAYLIST_PAGES_PER_CHANNEL and stopped_by == "end_of_playlist":
        stopped_by = "page_cap"
    note = f"pages={page_count}; stop={stopped_by}; oldest_seen={oldest_seen}"
    return list(dict.fromkeys(ids)), note


def video_row(item: dict, channel: dict, collected_at: str) -> dict:
    snippet, content = item.get("snippet", {}), item.get("contentDetails", {})
    stats, player = item.get("statistics", {}), item.get("player", {})
    duration = parse_iso8601_duration(content.get("duration"))
    width, height = to_int(player.get("embedWidth")), to_int(player.get("embedHeight"))
    title, description = snippet.get("title", ""), snippet.get("description", "")
    return {
        "video_id": item["id"],
        "channel_id": snippet.get("channelId", channel["channel_id"]),
        "channel_name": snippet.get("channelTitle", channel["channel_name"]),
        "subscriber_count": channel.get("subscriber_count"),
        "title": title,
        "description": description,
        "tags": "|".join(snippet.get("tags", [])),
        "default_language": snippet.get("defaultLanguage"),
        "default_audio_language": snippet.get("defaultAudioLanguage"),
        "category_id": snippet.get("categoryId"),
        "duration_iso": content.get("duration"),
        "duration_seconds": duration,
        "definition": content.get("definition"),
        "caption": content.get("caption"),
        "embed_width": width,
        "embed_height": height,
        "live_broadcast_content": snippet.get("liveBroadcastContent"),
        "published_at": snippet.get("publishedAt"),
        # likes / comments may be hidden or disabled -> None, never 0
        "views": to_int(stats.get("viewCount")),
        "likes": to_int(stats.get("likeCount")),
        "comments": to_int(stats.get("commentCount")),
        "video_format": classify_format(duration, width, height,
                                        snippet.get("liveBroadcastContent"),
                                        f"{title} {description}"),
        "video_url": f"https://www.youtube.com/watch?v={item['id']}",
        "is_generated": 0,
        "source_collected_at": collected_at,
    }


def fetch_video_details(client: YouTubeClient, ids: list[str], channel: dict) -> list[dict]:
    rows = []
    for i, batch in enumerate(chunked(ids, 50)):
        payload = client.get("videos", {"part": VIDEO_PARTS, "id": ",".join(batch),
                                        "maxHeight": 720, "maxResults": 50},
                             save_as=f"{channel['channel_id']}_b{i:02d}")
        collected_at = utc_now_iso()
        rows.extend(video_row(it, channel, collected_at) for it in payload.get("items", []))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect sampled videos per channel")
    parser.add_argument("--pilot", type=int, default=0, help="only the first N channels")
    parser.add_argument("--reset-window", action="store_true", help="start a new window")
    args = parser.parse_args(argv)

    settings.ensure_directories()
    db.init_db()
    start, end = get_window(args.reset_window)
    log.info("Publication window: %s -> %s", start.date(), end.date())
    client = YouTubeClient()

    with db.session() as conn:
        channels = [dict(r) for r in conn.execute(
            "SELECT * FROM channels WHERE uploads_playlist_id IS NOT NULL "
            "ORDER BY rowid LIMIT ?", (settings.MAX_CHANNELS,))]
        done = db.done_channel_ids(conn)
        db.start_run(conn, client.run_id, SCRIPT, utc_now_iso())
    if args.pilot:
        channels = channels[:args.pilot]
    todo = [c for c in channels if c["channel_id"] not in done]
    log.info("%d channels selected, %d already done, %d to process",
             len(channels), len(channels) - len(todo), len(todo))

    status, total_new = "ok", 0
    for n, channel in enumerate(todo, 1):
        try:
            ids, note = list_ids_in_window(client, channel, start, end)
            rng = random.Random(f"{settings.RANDOM_SEED}-{channel['channel_id']}")
            sample = sorted(rng.sample(ids, min(len(ids), settings.MAX_VIDEOS_PER_CHANNEL)))
            rows = fetch_video_details(client, sample, channel)
            snapshots = [{"video_id": r["video_id"], "run_id": client.run_id,
                          "collected_at": r["source_collected_at"], "is_available": 1,
                          "views": r["views"], "likes": r["likes"], "comments": r["comments"]}
                         for r in rows]
            with db.session() as conn:
                new = db.insert_videos(conn, rows)
                db.insert_snapshots(conn, snapshots)
                db.set_channel_progress(conn, channel["channel_id"], "done", len(ids),
                                        len(rows), utc_now_iso(), note)
            total_new += new
            log.info("[%d/%d] %s: %d in window, %d sampled, %d new (%s) | quota %d",
                     n, len(todo), channel["channel_name"], len(ids), len(rows), new, note,
                     client.quota_used)
        except QuotaExceededError as exc:
            status = "quota_stopped"
            log.error("Quota stop at channel %s: %s. Re-run tomorrow to resume.",
                      channel["channel_name"], exc)
            break
        except YouTubeAPIError as exc:
            log.error("Channel %s failed: %s", channel["channel_name"], exc)
            with db.session() as conn:
                db.set_channel_progress(conn, channel["channel_id"], "failed", None, None,
                                        utc_now_iso(), str(exc)[:500])

    with db.session() as conn:
        db.finish_run(conn, client.run_id, SCRIPT, utc_now_iso(), status, client.quota_used,
                      total_new, f"window {start.date()}..{end.date()}")
    log.info("Finished (%s): %d new videos, quota used %d units. Table counts: %s",
             status, total_new, client.quota_used, db.table_counts())
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
