"""Central project configuration.

All paths and tunable collection parameters live here so that scripts and the
notebook share one source of truth. Secrets are read from the environment
(or a local, git-ignored `.env` file) and are never hard-coded.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_YOUTUBE_DIR = RAW_DIR / "youtube"          # every API response, untouched
RAW_HOLIDAYS_DIR = RAW_DIR / "holidays"
INTERIM_DIR = DATA_DIR / "interim"
CLEAN_DIR = DATA_DIR / "clean"
DB_PATH = PROJECT_ROOT / "database" / "youtube.db"
LOG_DIR = PROJECT_ROOT / "logs"
DOCS_DIR = PROJECT_ROOT / "docs"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

CHANNEL_SEED_PATH = CONFIG_DIR / "channels_seed.csv"

# --------------------------------------------------------------------------
# Credentials (never commit real values)
# --------------------------------------------------------------------------
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()

# --------------------------------------------------------------------------
# YouTube collection parameters
# --------------------------------------------------------------------------
YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
REGION_CODE = "KZ"

# Publication window: videos published in the N days before the collection run.
PUBLICATION_WINDOW_DAYS = int(os.getenv("PUBLICATION_WINDOW_DAYS", 365))

# How many videos to sample per channel (random sample within the window).
# ~55 channels x 30 videos ~ 1,650 candidate videos -> >= 1,200 after cleaning.
MAX_VIDEOS_PER_CHANNEL = int(os.getenv("MAX_VIDEOS_PER_CHANNEL", 30))
# Upper bound on channels actually used, and pages scanned per uploads playlist.
MAX_CHANNELS = int(os.getenv("MAX_CHANNELS", 60))
MAX_PLAYLIST_PAGES_PER_CHANNEL = int(os.getenv("MAX_PLAYLIST_PAGES", 400))

RANDOM_SEED = 42

# Politeness / robustness
REQUEST_DELAY_SECONDS = float(os.getenv("REQUEST_DELAY_SECONDS", 1.0))
MAX_RETRIES = 5
BACKOFF_BASE_SECONDS = 2.0
REQUEST_TIMEOUT_SECONDS = 30
USER_AGENT = "INF304-student-research/1.0 (university data analytics project)"

# Quota: the default daily quota of a free key is 10,000 units.
DAILY_QUOTA_UNITS = int(os.getenv("DAILY_QUOTA_UNITS", 10_000))
QUOTA_SAFETY_MARGIN = 500
QUOTA_COST = {
    "channels": 1,
    "playlistItems": 1,
    "videos": 1,
    "videoCategories": 1,
    "search": 100,
}

# Shorts: YouTube allows Shorts up to 180 s (since Oct 2024).
SHORTS_MAX_SECONDS = 180

# --------------------------------------------------------------------------
# Second source: public holidays
# --------------------------------------------------------------------------
NAGER_API_URL = "https://date.nager.at/api/v3/PublicHolidays/{year}/{country}"
HOLIDAY_COUNTRY = "KZ"


def ensure_directories() -> None:
    """Create every folder the pipeline writes to (idempotent)."""
    for path in (RAW_YOUTUBE_DIR, RAW_HOLIDAYS_DIR, INTERIM_DIR, CLEAN_DIR,
                 DB_PATH.parent, LOG_DIR, DOCS_DIR, FIGURES_DIR):
        path.mkdir(parents=True, exist_ok=True)
