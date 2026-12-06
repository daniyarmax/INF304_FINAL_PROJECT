"""Step 1 — resolve the channel seed list and store channel metadata.

Collection method: YouTube Data API v3 (`channels.list`, `videoCategories.list`,
optionally `search.list`).

Input : config/channels_seed.csv  (candidate Kazakhstan channels)
Output: channels + categories tables in database/youtube.db,
        raw JSON in data/raw/youtube/<endpoint>/<run_id>/,
        data/interim/channel_resolution.csv (audit of every seed row).

Usage
-----
    python -m collection.collect_channels                 # handles / ids only (cheap)
    python -m collection.collect_channels --search-fallback   # + search.list for
                                                          #   unresolved names (100 units each)
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from src.utils import chunked, get_logger, to_int, utc_now_iso
from src import database as db
from src.youtube_client import QuotaExceededError, YouTubeAPIError, YouTubeClient
from config import settings

log = get_logger("collect_channels")
SCRIPT = "collect_channels"
CHANNEL_PARTS = "snippet,statistics,contentDetails"


def channel_row(item: dict, seed: dict, collected_at: str) -> dict:
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    hidden = bool(stats.get("hiddenSubscriberCount", False))
    return {
        "channel_id": item["id"],
        "handle": snippet.get("customUrl") or seed.get("handle"),
        "channel_name": snippet.get("title", ""),
        "country": snippet.get("country"),
        "kz_basis": seed.get("kz_basis"),
        "seed_group": seed.get("seed_group"),
        "subscriber_count": None if hidden else to_int(stats.get("subscriberCount")),
        "hidden_subscriber_count": int(hidden),
        "channel_view_count": to_int(stats.get("viewCount")),
        "channel_video_count": to_int(stats.get("videoCount")),
        "uploads_playlist_id": item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads"),
        "channel_published_at": snippet.get("publishedAt"),
        "default_language": snippet.get("defaultLanguage"),
        "collected_at": collected_at,
    }


def load_seed() -> pd.DataFrame:
    seed = pd.read_csv(settings.CHANNEL_SEED_PATH, dtype=str).fillna("")
    seed["seed_order"] = range(len(seed))
    return seed


def resolve(client: YouTubeClient, seed: pd.DataFrame, search_fallback: bool) -> tuple[list, list]:
    collected_at = utc_now_iso()
    rows, audit = [], []

    # (a) explicit channel ids, batched 50 per call
    by_id = seed[seed["channel_id"] != ""]
    for batch in chunked(by_id.to_dict("records"), 50):
        ids = ",".join(r["channel_id"] for r in batch)
        payload = client.get("channels", {"part": CHANNEL_PARTS, "id": ids, "maxResults": 50},
                             save_as="by_id")
        found = {it["id"]: it for it in payload.get("items", [])}
        for r in batch:
            item = found.get(r["channel_id"])
            if item:
                rows.append(channel_row(item, r, collected_at))
            audit.append({**r, "status": "resolved" if item else "not_found",
                          "method": "id", "resolved_id": item["id"] if item else "",
                          "resolved_title": item["snippet"]["title"] if item else ""})

    # (b) handles, one call each (forHandle accepts a single value)
    unresolved = []
    for r in seed[(seed["channel_id"] == "") & (seed["handle"] != "")].to_dict("records"):
        payload = client.get("channels", {"part": CHANNEL_PARTS, "forHandle": r["handle"]},
                             save_as=f"handle_{r['handle'].lstrip('@')}")
        items = payload.get("items", [])
        if items:
            rows.append(channel_row(items[0], r, collected_at))
            audit.append({**r, "status": "resolved", "method": "handle",
                          "resolved_id": items[0]["id"], "resolved_title": items[0]["snippet"]["title"]})
        else:
            unresolved.append(r)

    # (c) optional search fallback for names whose handle did not resolve
    for r in unresolved:
        if not search_fallback:
            audit.append({**r, "status": "not_found", "method": "handle",
                          "resolved_id": "", "resolved_title": ""})
            continue
        payload = client.get("search", {"part": "snippet", "q": r["channel_name"], "type": "channel",
                                        "regionCode": settings.REGION_CODE, "maxResults": 1},
                             save_as=f"search_{r['seed_order']:03d}")
        items = payload.get("items", [])
        if not items:
            audit.append({**r, "status": "not_found", "method": "search",
                          "resolved_id": "", "resolved_title": ""})
            continue
        cid = items[0]["snippet"]["channelId"]
        details = client.get("channels", {"part": CHANNEL_PARTS, "id": cid}, save_as=f"by_id_{cid}")
        if details.get("items"):
            rows.append(channel_row(details["items"][0], r, collected_at))
        # search matches must be checked by a human before the final analysis
        audit.append({**r, "status": "resolved_needs_review", "method": "search",
                      "resolved_id": cid, "resolved_title": items[0]["snippet"]["title"]})
    return rows, audit


def collect_categories(client: YouTubeClient) -> list[dict]:
    payload = client.get("videoCategories", {"part": "snippet", "regionCode": settings.REGION_CODE,
                                             "hl": "en"}, save_as="categories_kz")
    now = utc_now_iso()
    return [{"category_id": it["id"], "category_name": it["snippet"]["title"],
             "assignable": int(it["snippet"].get("assignable", False)), "collected_at": now}
            for it in payload.get("items", [])]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--search-fallback", action="store_true",
                        help="use search.list (100 quota units each) for unresolved handles")
    args = parser.parse_args(argv)

    settings.ensure_directories()
    db.init_db()
    client = YouTubeClient()
    seed = load_seed()
    started = utc_now_iso()
    with db.session() as conn:
        db.start_run(conn, client.run_id, SCRIPT, started)

    status, rows, audit, categories = "ok", [], [], []
    try:
        categories = collect_categories(client)
        rows, audit = resolve(client, seed, args.search_fallback)
    except QuotaExceededError as exc:
        status = "quota_stopped"
        log.error("%s", exc)
    except YouTubeAPIError as exc:
        status = "error"
        log.error("%s", exc)

    # de-duplicate (two seed rows may point at the same channel)
    unique_rows = list({r["channel_id"]: r for r in rows}.values())
    with db.session() as conn:
        db.upsert_categories(conn, categories)
        written = db.upsert_channels(conn, unique_rows)
        db.finish_run(conn, client.run_id, SCRIPT, utc_now_iso(), status, client.quota_used,
                      written, f"{len(unique_rows)} unique channels from {len(seed)} seed rows")

    audit_df = pd.DataFrame(audit)
    audit_path = settings.INTERIM_DIR / "channel_resolution.csv"
    audit_df.to_csv(audit_path, index=False)
    if not audit_df.empty:
        log.info("Resolution summary:\n%s", audit_df["status"].value_counts().to_string())
    log.info("Stored %d unique channels; %d categories; quota used %d units; audit -> %s",
             len(unique_rows), len(categories), client.quota_used, audit_path)
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
