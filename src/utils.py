"""Shared helpers: logging, raw-data persistence, time and duration parsing."""
from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import settings  # noqa: E402

_ISO_DURATION = re.compile(
    r"^P(?:(?P<days>\d+)D)?"
    r"(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


def get_logger(name: str) -> logging.Logger:
    """Logger that writes to stdout and to logs/<name>.log."""
    settings.ensure_directories()
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(fmt)
    file_handler = logging.FileHandler(settings.LOG_DIR / f"{name}.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(stream)
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """UTC timestamp in ISO-8601 with seconds precision, e.g. 2026-11-08T10:00:00Z."""
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def run_id() -> str:
    """Filesystem-safe identifier for one collection run."""
    return utc_now().strftime("%Y%m%dT%H%M%SZ")


def save_raw_json(payload: Any, folder: Path, name: str) -> Path:
    """Write an untouched API payload to disk.

    Raw files are never overwritten: if the name exists, a numeric suffix is
    appended. This preserves the 'raw data as collected' requirement.
    """
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    counter = 1
    while path.exists():
        path = folder / f"{name}_{counter}.json"
        counter += 1
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return path


def parse_iso8601_duration(value: str | None) -> int | None:
    """Convert a YouTube ISO-8601 duration (e.g. 'PT1H2M3S') to seconds.

    Returns None for missing/unparseable values (e.g. live streams with 'P0D'
    are returned as 0, which the cleaning step flags).
    """
    if not value or not isinstance(value, str):
        return None
    match = _ISO_DURATION.match(value.strip())
    if not match:
        return None
    parts = {k: int(v) if v else 0 for k, v in match.groupdict().items()}
    return parts["days"] * 86400 + parts["hours"] * 3600 + parts["minutes"] * 60 + parts["seconds"]


def chunked(items: list, size: int) -> Iterator[list]:
    """Yield consecutive slices of `items` of length `size`."""
    for start in range(0, len(items), size):
        yield items[start:start + size]


def to_int(value: Any) -> int | None:
    """YouTube returns counts as strings; convert safely (None if absent)."""
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def unique_preserve_order(items: Iterable) -> list:
    seen: set = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out
