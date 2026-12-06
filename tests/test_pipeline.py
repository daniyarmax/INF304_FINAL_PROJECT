"""Offline tests of the collection and storage code (no API key, no network)."""
import json
from pathlib import Path

import pytest

from src import database as db
from src.language_detection import classify
from src.utils import chunked, parse_iso8601_duration, save_raw_json, to_int
from src.video_format import classify_format
from collection.collect_videos import video_row
from collection.collect_holidays import assign_periods

FIXTURES = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------- utils
@pytest.mark.parametrize("iso,expected", [
    ("PT1H2M3S", 3723), ("PT45S", 45), ("PT10M", 600), ("P1DT1S", 86401),
    ("P0D", 0), ("", None), (None, None), ("garbage", None)])
def test_parse_duration(iso, expected):
    assert parse_iso8601_duration(iso) == expected


def test_to_int_and_chunked():
    assert to_int("12") == 12 and to_int(None) is None and to_int("x") is None
    assert [len(c) for c in chunked(list(range(120)), 50)] == [50, 50, 20]


def test_raw_json_never_overwritten(tmp_path):
    p1 = save_raw_json({"a": 1}, tmp_path, "x")
    p2 = save_raw_json({"a": 2}, tmp_path, "x")
    assert p1 != p2 and json.loads(p1.read_text()) == {"a": 1}


# ---------------------------------------------------------------- format
def test_format_rules():
    assert classify_format(45, 405, 720) == "short"          # vertical, short
    assert classify_format(45, 720, 405) == "regular"        # horizontal clip
    assert classify_format(600, 405, 720) == "regular"       # too long for a Short
    assert classify_format(0, None, None) == "live"
    assert classify_format(100, None, None, text="Dance #shorts") == "short"
    assert classify_format(None, None, None) == "unknown"


# ---------------------------------------------------------------- language
@pytest.mark.parametrize("title,expected", [
    ("Жаңа ән: Қазақстан туралы бүгінгі жаңалықтар", "kazakh"),
    ("Президент жаңа заң туралы айтты", "kazakh"),
    ("Новости Казахстана: что произошло за неделю", "russian"),
    ("Как заработать в Алматы и не потерять деньги", "russian"),
    ("Official music video", "other"),
    ("🔥🔥🔥", "unknown"),
])
def test_language_examples(title, expected):
    assert classify(title).language == expected


def test_mixed_language():
    r = classify("Қазақ тілі және русский язык что это такое бүгін")
    assert r.language in {"mixed", "kazakh", "russian"}
    assert 0 <= r.confidence <= 1


def test_channel_name_not_used():
    # identical text -> identical result regardless of where it is published
    assert classify("Новости дня").language == "russian"


# ---------------------------------------------------------------- parsing + db
def test_video_row_and_database_roundtrip(tmp_path):
    payload = json.loads((FIXTURES / "videos_list_response.json").read_text())
    channel = {"channel_id": "UCtestchannel000000000001", "channel_name": "Test Channel",
               "subscriber_count": 1000}
    rows = [video_row(item, channel, "2026-11-08T10:00:00Z") for item in payload["items"]]
    assert rows[0]["duration_seconds"] == 225 and rows[0]["video_format"] == "regular"
    assert rows[1]["video_format"] == "short"
    assert rows[1]["likes"] is None and rows[1]["comments"] is None   # missing != 0

    dbp = tmp_path / "t.db"
    db.init_db(dbp)
    with db.session(dbp) as conn:
        db.upsert_channels(conn, [{"channel_id": channel["channel_id"], "channel_name": "Test",
                                   "collected_at": "2026-11-08T10:00:00Z"}])
        assert db.insert_videos(conn, rows) == 2
        assert db.insert_videos(conn, rows) == 0          # duplicates ignored
        snap = [{"video_id": r["video_id"], "run_id": "r1", "collected_at": "2026-11-08T10:00:00Z",
                 "is_available": 1, "views": r["views"], "likes": r["likes"],
                 "comments": r["comments"]} for r in rows]
        assert db.insert_snapshots(conn, snap) == 2
        assert db.insert_snapshots(conn, snap) == 0       # same timestamp -> no duplicate
        snap2 = [dict(s, collected_at="2026-11-09T10:00:00Z", run_id="r2") for s in snap]
        assert db.insert_snapshots(conn, snap2) == 2      # new day -> appended
    counts = db.table_counts(dbp)
    assert counts["videos"] == 2 and counts["video_snapshots"] == 4


def test_foreign_key_enforced(tmp_path):
    dbp = tmp_path / "t.db"
    db.init_db(dbp)
    with pytest.raises(Exception):
        with db.session(dbp) as conn:
            db.insert_snapshots(conn, [{"video_id": "nope", "run_id": "r", "collected_at": "t",
                                        "is_available": 1, "views": 1, "likes": 1, "comments": 1}])


def test_holiday_periods():
    import pandas as pd
    df = pd.DataFrame({"date": ["2025-03-21", "2025-03-22", "2025-03-23", "2025-05-01"],
                       "holiday_name": ["Nauryz Meyramy"] * 3 + ["Unity Day"]})
    out = assign_periods(df)
    assert out["holiday_period"].tolist() == ["Nauryz Meyramy 2025"] * 3 + ["Unity Day 2025"]


# ---------------------------------------------------------------- client
class _FakeResponse:
    def __init__(self, status, payload):
        self.status_code, self._payload = status, payload

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, responses):
        self.responses, self.headers, self.calls = list(responses), {}, []

    def get(self, url, params=None, timeout=None):
        self.calls.append(params)
        return self.responses.pop(0)


def test_client_retries_saves_raw_and_hides_key(tmp_path, monkeypatch):
    from src import youtube_client as yc
    monkeypatch.setattr(yc.YouTubeClient, "_sleep_backoff", staticmethod(lambda a: None))
    session = _FakeSession([_FakeResponse(503, {}), _FakeResponse(200, {"items": [1]})])
    client = yc.YouTubeClient(api_key="SECRET123", raw_dir=tmp_path, delay=0, session=session)
    out = client.get("videos", {"id": "a"}, save_as="t")
    assert out == {"items": [1]} and client.quota_used == 1 and len(session.calls) == 2
    saved = next(tmp_path.rglob("*.json")).read_text()
    assert "SECRET123" not in saved


def test_client_quota_exceeded(tmp_path):
    from src import youtube_client as yc
    err = {"error": {"errors": [{"reason": "quotaExceeded"}]}}
    client = yc.YouTubeClient(api_key="k", raw_dir=tmp_path, delay=0,
                              session=_FakeSession([_FakeResponse(403, err)]))
    with pytest.raises(yc.QuotaExceededError):
        client.get("videos", {"id": "a"})


def test_client_requires_key():
    from src import youtube_client as yc
    with pytest.raises(yc.MissingAPIKeyError):
        yc.YouTubeClient(api_key="")
