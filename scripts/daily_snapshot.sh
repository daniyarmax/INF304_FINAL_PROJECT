#!/bin/zsh
# Daily snapshot of video statistics. Scheduled by launchd (see README).
cd "$(dirname "$0")/.." || exit 1
./.venv/bin/python -m collection.collect_snapshots >> logs/daily_snapshot_cron.log 2>&1
