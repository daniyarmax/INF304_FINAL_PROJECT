"""Build docs/data_dictionary.csv from the clean tables and the holidays/categories
tables, documenting every column's meaning, type, unit and source (assignment C3).

Usage
-----
    python -m scripts.build_data_dictionary
"""
from __future__ import annotations

import pandas as pd

from config import settings

ROWS = [
    # -------------------------------------------------------------- videos_clean.csv
    ("videos_clean.csv", "video_id", "Unique YouTube video identifier", "string (id)", "n/a",
     "YouTube Data API v3, videos.list id"),
    ("videos_clean.csv", "channel_id", "Channel that published the video; foreign key to channels_clean.channel_id",
     "string (id)", "n/a", "videos.list snippet.channelId"),
    ("videos_clean.csv", "channel_name", "Channel display name at the time this video was collected",
     "string", "n/a", "videos.list snippet.channelTitle"),
    ("videos_clean.csv", "subscriber_count", "Channel's subscriber count, copied onto the video row",
     "integer (nullable)", "subscribers", "channels.list statistics.subscriberCount, via collect_channels"),
    ("videos_clean.csv", "title", "Video title (whitespace-stripped)", "string", "n/a",
     "videos.list snippet.title"),
    ("videos_clean.csv", "description", "Video description; e-mails/phone numbers redacted, URLs replaced with [url]",
     "string", "n/a", "videos.list snippet.description; cleaned by src/cleaning.py"),
    ("videos_clean.csv", "tags", "Pipe-separated (|) uploader tags; empty string if none", "string", "n/a",
     "videos.list snippet.tags; normalized by src/cleaning.py"),
    ("videos_clean.csv", "default_language", "Language code the uploader declared for the video metadata (e.g. kk, ru)",
     "string (nullable)", "n/a", "videos.list snippet.defaultLanguage"),
    ("videos_clean.csv", "default_audio_language", "Language code the uploader declared for the spoken/audio track",
     "string (nullable)", "n/a", "videos.list snippet.defaultAudioLanguage"),
    ("videos_clean.csv", "language", "Classified text language: kazakh / russian / mixed / other / unknown",
     "string (category)", "n/a", "derived: src/language_detection.classify(), run in src/cleaning.py"),
    ("videos_clean.csv", "language_confidence", "Confidence of the language classification", "float", "0-1 scale",
     "derived: src/language_detection.classify()"),
    ("videos_clean.csv", "language_method", "Which evidence combination produced the language label",
     "string", "n/a", "derived: src/language_detection.classify()"),
    ("videos_clean.csv", "category_id", "YouTube video category code; foreign key to categories.category_id",
     "string (id)", "n/a", "videos.list snippet.categoryId"),
    ("videos_clean.csv", "duration_iso", "Raw ISO-8601 duration string as returned by the API (e.g. PT1H2M3S)",
     "string", "ISO-8601 duration", "videos.list contentDetails.duration"),
    ("videos_clean.csv", "duration_seconds", "Duration converted to seconds", "integer", "seconds",
     "derived from duration_iso, src/utils.parse_iso8601_duration"),
    ("videos_clean.csv", "definition", "Video resolution definition: hd or sd", "string (category)", "n/a",
     "videos.list contentDetails.definition"),
    ("videos_clean.csv", "caption", "Whether captions/subtitles are available", "boolean", "n/a",
     "videos.list contentDetails.caption"),
    ("videos_clean.csv", "embed_width", "Embed player width at maxHeight=720, used to infer vertical framing",
     "integer (nullable)", "pixels", "videos.list player.embedWidth"),
    ("videos_clean.csv", "embed_height", "Embed player height at maxHeight=720, used to infer vertical framing",
     "integer (nullable)", "pixels", "videos.list player.embedHeight"),
    ("videos_clean.csv", "live_broadcast_content", "Live-stream status: none / live / upcoming",
     "string (category)", "n/a", "videos.list snippet.liveBroadcastContent"),
    ("videos_clean.csv", "published_at", "When the video was published", "datetime (UTC, ISO-8601)", "n/a",
     "videos.list snippet.publishedAt; parsed in src/cleaning.py"),
    ("videos_clean.csv", "views", "View count at first collection", "integer (nullable)", "count",
     "videos.list statistics.viewCount (null means hidden, not zero)"),
    ("videos_clean.csv", "likes", "Like count at first collection", "integer (nullable)", "count",
     "videos.list statistics.likeCount (null means hidden/disabled, not zero)"),
    ("videos_clean.csv", "comments", "Comment count at first collection", "integer (nullable)", "count",
     "videos.list statistics.commentCount (null means disabled, not zero)"),
    ("videos_clean.csv", "video_format", "Heuristic format classification: short / regular / live / unknown",
     "string (category)", "n/a", "derived: src/video_format.classify_format()"),
    ("videos_clean.csv", "video_url", "Canonical watch URL", "string (url)", "n/a",
     "derived from video_id"),
    ("videos_clean.csv", "is_generated", "Flag required by the assignment for synthetic/generated rows; always 0 here",
     "integer (0/1)", "n/a", "constant, set by collection/collect_videos.py"),
    ("videos_clean.csv", "source_collected_at", "When this video's statistics were first collected",
     "datetime (UTC, ISO-8601)", "n/a", "collection run timestamp"),
    ("videos_clean.csv", "publish_hour_local", "Hour of publication in Asia/Almaty local time (UTC+5, no DST)",
     "integer", "hour of day, 0-23", "derived in src/cleaning.py from published_at"),
    ("videos_clean.csv", "publish_weekday_local", "Weekday of publication in Asia/Almaty local time",
     "string (category)", "n/a", "derived in src/cleaning.py from published_at"),
    ("videos_clean.csv", "publish_date_local", "Calendar date of publication in Asia/Almaty local time; join key for holidays.date",
     "string (date, YYYY-MM-DD)", "n/a", "derived in src/cleaning.py from published_at"),
    ("videos_clean.csv", "tag_count", "Number of tags in the tags field", "integer", "count",
     "derived in src/cleaning.py from tags"),
    ("videos_clean.csv", "log_views", "Natural log of (1 + views); used for the outlier rule and as a modelling target",
     "float", "log(1+views)", "derived in src/cleaning.py, numpy.log1p"),
    ("videos_clean.csv", "views_outlier", "True if log_views falls outside 1.5x IQR of its video_format group (flagged, not removed)",
     "boolean", "n/a", "derived in src/cleaning.py, numpy.percentile IQR rule"),
    ("videos_clean.csv", "duration_minutes", "Duration in minutes, rounded to 2 decimal places", "float", "minutes",
     "derived in src/cleaning.py from duration_seconds"),
    ("videos_clean.csv", "engagement_rate", "(likes + comments) / views", "float", "ratio",
     "derived in src/cleaning.py"),
    ("videos_clean.csv", "video_age_days", "Days between published_at and source_collected_at", "float", "days",
     "derived in src/cleaning.py"),

    # -------------------------------------------------------------- channels_clean.csv
    ("channels_clean.csv", "channel_id", "Unique channel identifier", "string (id)", "n/a",
     "channels.list id"),
    ("channels_clean.csv", "handle", "The @handle used to resolve the channel", "string", "n/a",
     "config/channels_seed.csv or channels.list snippet.customUrl"),
    ("channels_clean.csv", "channel_name", "Channel display title (whitespace-stripped)", "string", "n/a",
     "channels.list snippet.title"),
    ("channels_clean.csv", "country", "ISO country code the channel declared; often missing", "string (nullable)",
     "n/a", "channels.list snippet.country"),
    ("channels_clean.csv", "kz_basis", "Human-written justification that the channel is Kazakhstan-based when country is missing",
     "string", "n/a", "config/channels_seed.csv, manually curated"),
    ("channels_clean.csv", "seed_group", "Content category assigned when building the seed list "
     "(sport, comedy, podcast, show, series, politics)", "string (category)", "n/a", "config/channels_seed.csv"),
    ("channels_clean.csv", "subscriber_count", "Channel subscriber count at channel-collection time",
     "integer (nullable)", "subscribers", "channels.list statistics.subscriberCount"),
    ("channels_clean.csv", "hidden_subscriber_count", "1 if the owner hides the subscriber count (subscriber_count will be null)",
     "integer (0/1)", "n/a", "channels.list statistics.hiddenSubscriberCount"),
    ("channels_clean.csv", "channel_view_count", "All-time total view count across the whole channel",
     "integer", "views", "channels.list statistics.viewCount"),
    ("channels_clean.csv", "channel_video_count", "Total number of public videos on the channel (not just the sample)",
     "integer", "videos", "channels.list statistics.videoCount"),
    ("channels_clean.csv", "uploads_playlist_id", "YouTube playlist id listing all of the channel's uploads; used internally to sample videos",
     "string (id)", "n/a", "channels.list contentDetails.relatedPlaylists.uploads"),
    ("channels_clean.csv", "channel_published_at", "When the channel itself was created", "datetime (UTC, ISO-8601)",
     "n/a", "channels.list snippet.publishedAt"),
    ("channels_clean.csv", "default_language", "Uploader-declared default metadata language for the channel (all null in this sample)",
     "string (nullable)", "n/a", "channels.list snippet.defaultLanguage"),
    ("channels_clean.csv", "collected_at", "When this channel row was collected", "datetime (UTC, ISO-8601)", "n/a",
     "collection run timestamp"),
    ("channels_clean.csv", "kz_basis_documented", "True if kz_basis is non-empty; used for the inclusion rule "
     "(country == KZ OR kz_basis documented) from docs/methodology.md", "boolean", "n/a",
     "derived in src/cleaning.py from kz_basis"),

    # -------------------------------------------------------------- holidays (second source)
    ("holidays", "date", "Calendar date", "string (date, YYYY-MM-DD)", "n/a",
     "Nager.Date API / python-holidays package"),
    ("holidays", "holiday_name", "English holiday name", "string", "n/a", "Nager.Date / python-holidays"),
    ("holidays", "local_name", "Localized holiday name, if provided", "string (nullable)", "n/a", "Nager.Date"),
    ("holidays", "is_public_holiday", "Whether the day is an official public holiday", "integer (0/1)", "n/a",
     "Nager.Date 'global'/county flag, or default True for python-holidays rows"),
    ("holidays", "is_day_off", "Whether the day is a non-working day (can differ from is_public_holiday for substituted/bridge days)",
     "integer (0/1)", "n/a", "derived in collection/collect_holidays.py from the RK holidays law cross-check"),
    ("holidays", "holiday_type", "Category/type string as returned by the source (e.g. Public)", "string (category)",
     "n/a", "Nager.Date 'types' field"),
    ("holidays", "holiday_period", "Holiday name plus year, grouping multi-day holidays (e.g. 'Nauryz Meyramy 2025')",
     "string", "n/a", "derived in collection/collect_holidays.assign_periods()"),
    ("holidays", "source", "Which of the two holiday sources produced this row", "string (category: nager_date / python_holidays)",
     "n/a", "constant, set per collection script"),
    ("holidays", "collected_at", "When this row was collected", "datetime (UTC, ISO-8601)", "n/a",
     "collection run timestamp"),

    # -------------------------------------------------------------- videos_with_holidays.csv (wrangled)
    ("videos_with_holidays.csv", "* (all videos_clean.csv columns)",
     "Every column from videos_clean.csv, unchanged", "see videos_clean.csv rows above", "n/a",
     "src/wrangling.py, passthrough from the merge's left side"),
    ("videos_with_holidays.csv", "is_public_holiday", "Whether publish_date_local is an official public "
     "holiday in either holiday source; 0 if the date matched no holiday", "integer (0/1)", "n/a",
     "derived in src/wrangling.py: merge of videos_clean with holidays on publish_date_local == date"),
    ("videos_with_holidays.csv", "is_day_off", "Whether publish_date_local is a non-working day in either "
     "holiday source; 0 if the date matched no holiday", "integer (0/1)", "n/a",
     "derived in src/wrangling.py, same merge"),
    ("videos_with_holidays.csv", "holiday_name", "Name(s) of the holiday(s) on publish_date_local, "
     "'/'-joined if sources disagree on the name; null if the date is not a holiday", "string (nullable)",
     "n/a", "derived in src/wrangling.py, same merge"),
    ("videos_with_holidays.csv", "holiday_period", "Holiday name plus year grouping multi-day holidays "
     "(e.g. 'Nauryz Meyramy 2026'); null if the date is not a holiday", "string (nullable)", "n/a",
     "derived in src/wrangling.py, same merge"),

    # -------------------------------------------------------------- snapshots_wide.csv (wrangled)
    ("snapshots_wide.csv", "video_id", "Unique YouTube video identifier; foreign key to videos_clean.video_id",
     "string (id)", "n/a", "src/wrangling.py, pivoted from video_snapshots"),
    ("snapshots_wide.csv", "views_<YYYY-MM-DD>", "View count recorded on that Asia/Almaty calendar day; one "
     "such column per day the snapshot cron has run so far (currently 1)", "integer (nullable)", "count",
     "derived in src/wrangling.py: video_snapshots.views, pivoted long -> wide by snapshot_date"),

    # -------------------------------------------------------------- categories (lookup for videos.category_id)
    ("categories", "category_id", "YouTube numeric video category code", "string (id)", "n/a",
     "videoCategories.list id"),
    ("categories", "category_name", "Human-readable category name (e.g. Music, Sports)", "string", "n/a",
     "videoCategories.list snippet.title"),
    ("categories", "assignable", "Whether creators can currently assign this category to new uploads",
     "integer (0/1)", "n/a", "videoCategories.list snippet.assignable"),
    ("categories", "collected_at", "When the category list was collected", "datetime (UTC, ISO-8601)", "n/a",
     "collection run timestamp"),
]


def main() -> int:
    settings.ensure_directories()
    df = pd.DataFrame(ROWS, columns=["table", "column", "meaning", "type", "unit", "source"])
    path = settings.DOCS_DIR / "data_dictionary.csv"
    df.to_csv(path, index=False)
    print(f"Wrote {len(df)} column definitions across {df['table'].nunique()} tables -> {path}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
