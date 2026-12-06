"""SQLite storage layer.

Tables
------
channels          one row per channel (metadata at collection time)
categories        YouTube video category id -> name (region KZ)
videos            one row per unique video (first-collection statistics)
video_snapshots   repeated statistics; append-only, never overwritten
holidays          Kazakhstan public holidays / days off (second source)
collection_runs   audit trail of every collection run
channel_progress  makes video collection resumable per channel

Design notes
------------
* Primary keys prevent duplicate channels / videos / holidays.
* video_snapshots has UNIQUE(video_id, collected_at) so re-running the same
  insert cannot duplicate a snapshot, while separate runs are always kept.
* Columns derived later (language, video_format) are nullable and filled by
  the processing pipeline, keeping raw-collected fields untouched.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator

import pandas as pd

from src.utils import PROJECT_ROOT  # noqa: F401  (ensures sys.path)
from config import settings

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS channels (
    channel_id            TEXT PRIMARY KEY,
    handle                TEXT,
    channel_name          TEXT NOT NULL,
    country               TEXT,
    kz_basis              TEXT,
    seed_group            TEXT,
    subscriber_count      INTEGER,
    hidden_subscriber_count INTEGER,
    channel_view_count    INTEGER,
    channel_video_count   INTEGER,
    uploads_playlist_id   TEXT,
    channel_published_at  TEXT,
    default_language      TEXT,
    collected_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    category_id   TEXT PRIMARY KEY,
    category_name TEXT NOT NULL,
    assignable    INTEGER,
    collected_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS videos (
    video_id               TEXT PRIMARY KEY,
    channel_id             TEXT NOT NULL REFERENCES channels(channel_id),
    channel_name           TEXT,
    subscriber_count       INTEGER,
    title                  TEXT,
    description            TEXT,
    tags                   TEXT,
    default_language       TEXT,
    default_audio_language TEXT,
    language               TEXT,
    language_confidence    REAL,
    language_method        TEXT,
    category_id            TEXT,
    duration_iso           TEXT,
    duration_seconds       INTEGER,
    definition             TEXT,
    caption                TEXT,
    embed_width            INTEGER,
    embed_height           INTEGER,
    live_broadcast_content TEXT,
    published_at           TEXT NOT NULL,
    views                  INTEGER,
    likes                  INTEGER,
    comments               INTEGER,
    video_format           TEXT,
    video_url              TEXT,
    is_generated           INTEGER NOT NULL DEFAULT 0,
    source_collected_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_videos_channel   ON videos(channel_id);
CREATE INDEX IF NOT EXISTS idx_videos_published ON videos(published_at);

CREATE TABLE IF NOT EXISTS video_snapshots (
    snapshot_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id      TEXT NOT NULL REFERENCES videos(video_id),
    run_id        TEXT NOT NULL,
    collected_at  TEXT NOT NULL,
    is_available  INTEGER NOT NULL DEFAULT 1,
    views         INTEGER,
    likes         INTEGER,
    comments      INTEGER,
    UNIQUE (video_id, collected_at)
);
CREATE INDEX IF NOT EXISTS idx_snap_video ON video_snapshots(video_id);
CREATE INDEX IF NOT EXISTS idx_snap_time  ON video_snapshots(collected_at);

CREATE TABLE IF NOT EXISTS holidays (
    date             TEXT NOT NULL,
    holiday_name     TEXT NOT NULL,
    local_name       TEXT,
    is_public_holiday INTEGER NOT NULL,
    is_day_off       INTEGER NOT NULL,
    holiday_type     TEXT,
    holiday_period   TEXT,
    source           TEXT NOT NULL,
    collected_at     TEXT NOT NULL,
    PRIMARY KEY (date, holiday_name, source)
);

CREATE TABLE IF NOT EXISTS collection_runs (
    run_id        TEXT NOT NULL,
    script        TEXT NOT NULL,
    started_at    TEXT NOT NULL,
    finished_at   TEXT,
    status        TEXT,
    quota_used    INTEGER,
    rows_written  INTEGER,
    notes         TEXT,
    PRIMARY KEY (run_id, script)
);

CREATE TABLE IF NOT EXISTS channel_progress (
    channel_id    TEXT PRIMARY KEY REFERENCES channels(channel_id),
    status        TEXT NOT NULL,          -- done | failed
    ids_in_window INTEGER,
    ids_sampled   INTEGER,
    updated_at    TEXT NOT NULL,
    message       TEXT
);
"""


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or settings.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Connection that commits on success and rolls back on error."""
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with session(db_path) as conn:
        conn.executescript(SCHEMA)


# --------------------------------------------------------------------------
# Generic helpers
# --------------------------------------------------------------------------
def _upsert(conn: sqlite3.Connection, table: str, rows: Iterable[dict],
            key_cols: tuple[str, ...], update: bool = True) -> int:
    rows = list(rows)
    if not rows:
        return 0
    cols = list(rows[0].keys())
    placeholders = ", ".join(f":{c}" for c in cols)
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
    if update:
        updates = ", ".join(f"{c}=excluded.{c}" for c in cols if c not in key_cols)
        sql += f" ON CONFLICT({', '.join(key_cols)}) DO UPDATE SET {updates}"
    else:
        sql += f" ON CONFLICT({', '.join(key_cols)}) DO NOTHING"
    before = conn.total_changes
    conn.executemany(sql, rows)
    return conn.total_changes - before


def upsert_channels(conn, rows: Iterable[dict]) -> int:
    return _upsert(conn, "channels", rows, ("channel_id",))


def upsert_categories(conn, rows: Iterable[dict]) -> int:
    return _upsert(conn, "categories", rows, ("category_id",))


def insert_videos(conn, rows: Iterable[dict]) -> int:
    """Insert new videos; an already-stored video is NOT overwritten.

    The first-collection statistics are the cross-sectional observation used
    in the analysis; later statistics go to video_snapshots instead.
    """
    return _upsert(conn, "videos", rows, ("video_id",), update=False)


def insert_snapshots(conn, rows: Iterable[dict]) -> int:
    return _upsert(conn, "video_snapshots", rows, ("video_id", "collected_at"), update=False)


def upsert_holidays(conn, rows: Iterable[dict]) -> int:
    return _upsert(conn, "holidays", rows, ("date", "holiday_name", "source"))


def update_video_language(conn, rows: Iterable[dict]) -> int:
    """rows: dicts with video_id, language, language_confidence, language_method."""
    before = conn.total_changes
    conn.executemany(
        "UPDATE videos SET language=:language, language_confidence=:language_confidence, "
        "language_method=:language_method WHERE video_id=:video_id", list(rows))
    return conn.total_changes - before


def set_channel_progress(conn, channel_id: str, status: str, ids_in_window: int | None,
                         ids_sampled: int | None, updated_at: str, message: str = "") -> None:
    _upsert(conn, "channel_progress", [dict(
        channel_id=channel_id, status=status, ids_in_window=ids_in_window,
        ids_sampled=ids_sampled, updated_at=updated_at, message=message)], ("channel_id",))


def start_run(conn, run_id: str, script: str, started_at: str) -> None:
    conn.execute("INSERT OR REPLACE INTO collection_runs (run_id, script, started_at, status) "
                 "VALUES (?, ?, ?, 'running')", (run_id, script, started_at))
    conn.commit()


def finish_run(conn, run_id: str, script: str, finished_at: str, status: str,
               quota_used: int, rows_written: int, notes: str = "") -> None:
    conn.execute("UPDATE collection_runs SET finished_at=?, status=?, quota_used=?, "
                 "rows_written=?, notes=? WHERE run_id=? AND script=?",
                 (finished_at, status, quota_used, rows_written, notes, run_id, script))
    conn.commit()


# --------------------------------------------------------------------------
# Retrieval
# --------------------------------------------------------------------------
def read_table(table: str, db_path: Path | None = None) -> pd.DataFrame:
    with session(db_path) as conn:
        return pd.read_sql_query(f"SELECT * FROM {table}", conn)


def query(sql: str, params: tuple | dict = (), db_path: Path | None = None) -> pd.DataFrame:
    with session(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def done_channel_ids(conn) -> set[str]:
    return {r[0] for r in conn.execute(
        "SELECT channel_id FROM channel_progress WHERE status='done'")}


def all_video_ids(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT video_id FROM videos ORDER BY video_id")]


def table_counts(db_path: Path | None = None) -> dict[str, int]:
    tables = ["channels", "categories", "videos", "video_snapshots", "holidays",
              "collection_runs", "channel_progress"]
    with session(db_path) as conn:
        return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


if __name__ == "__main__":
    init_db()
    print("Database initialised at", settings.DB_PATH)
    print(table_counts())
