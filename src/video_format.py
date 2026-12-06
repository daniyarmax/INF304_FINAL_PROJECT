"""Classify a video as 'short', 'regular' or 'live' from API fields.

The YouTube Data API has no explicit "isShort" flag, so we use two observable
signals:

1. duration <= 180 s (YouTube's maximum Shorts length since October 2024);
2. vertical frame: the embed player dimensions returned by `videos.list`
   (part=player with maxHeight) are taller than wide.

A video is 'short' only when BOTH hold. Short horizontal clips stay
'regular'. When the player dimensions are missing we fall back to
'#shorts' in the title/description; otherwise 'regular'.
This is a heuristic and is documented as a limitation.
"""
from __future__ import annotations

from config import settings


def classify_format(duration_seconds: int | None, embed_width: int | None,
                    embed_height: int | None, live_broadcast_content: str | None = None,
                    text: str = "") -> str:
    if live_broadcast_content in {"live", "upcoming"}:
        return "live"
    if duration_seconds is None:
        return "unknown"
    if duration_seconds == 0:
        return "live"          # finished streams sometimes report P0D
    if duration_seconds > settings.SHORTS_MAX_SECONDS:
        return "regular"
    if embed_width and embed_height:
        return "short" if embed_height > embed_width else "regular"
    return "short" if "#short" in (text or "").lower() else "regular"
