import json
import stat
from unittest.mock import MagicMock

import pytest

from app.core.youtube_client import QuotaExhausted, QuotaTracker, YouTubeAPIError, YouTubeClient, items_to_rows
from app.services import import_service as imp
from app.services import report_service as rs
from app.services import repository as repo
from app.services import youtube_service as yts
from app.services.filters import Filters
from conftest import FIXTURES


# ------------------------------------------------------------------ imports
def test_upload_validation():
    with pytest.raises(ValueError):
        imp.validate_upload("evil.exe", 10, 1000)
    with pytest.raises(ValueError):
        imp.validate_upload("big.csv", 5000, 1000)
    with pytest.raises(ValueError):
        imp.validate_upload("empty.csv", 0, 1000)
    imp.validate_upload("ok.CSV", 10, 1000)
    assert imp.safe_filename("../../etc/passwd") == "passwd"
    assert "/" not in imp.safe_filename("a/b\\c.csv")


def test_import_end_to_end_keeps_original_and_logs(db, tmp_path):
    data = (FIXTURES / "messy_trending.csv").read_bytes()
    res = imp.run_import(db, data=data, filename="messy_trending.csv", storage_dir=tmp_path)
    assert res["status"] == "completed" and res["rows_retained"] == 8
    row = db.fetchone("SELECT * FROM dataset_imports WHERE id = :id", {"id": res["import_id"]})
    orig = tmp_path / row["original_path"].split(str(tmp_path) + "/")[1]
    assert orig.read_bytes() == data                       # original unchanged
    assert not (orig.stat().st_mode & stat.S_IWUSR)        # stored read-only
    cleaned = (tmp_path / "cleaned" / f"import_{res['import_id']}_cleaned.csv").read_text()
    assert cleaned.count("\n") == 9                        # header + 8 rows
    logs = repo.import_logs(db, res["import_id"])
    assert any(l["step"] == "duplicates" for l in logs)
    assert json.loads(row["removed_by_reason"])["duplicate_snapshot"] == 1
    # Re-importing the same file upserts instead of duplicating snapshots.
    imp.run_import(db, data=data, filename="messy_trending.csv", storage_dir=tmp_path)
    assert db.scalar("SELECT COUNT(*) FROM video_snapshots") == 8


def test_import_failure_is_recorded(db, tmp_path):
    bad = b"foo,bar\n1,2\n"
    with pytest.raises(ValueError):
        imp.run_import(db, data=bad, filename="bad.csv", storage_dir=tmp_path)
    row = repo.list_imports(db)[0]
    assert row["status"] == "failed" and "Required columns" in row["error"]


def test_preview_detects_columns():
    p = imp.preview((FIXTURES / "messy_trending.csv").read_bytes(), "messy_trending.csv")
    assert p["row_count"] == 13 and p["detection"]["missing_required"] == []
    assert len(p["preview"]) == 13


def test_sentiment_persisted_with_primary_flag(loaded_db):
    n_videos = loaded_db.scalar("SELECT COUNT(*) FROM videos")
    n_primary = loaded_db.scalar("SELECT COUNT(*) FROM sentiment_results WHERE is_primary = TRUE")
    assert n_primary == n_videos
    unsupported = loaded_db.scalar("SELECT COUNT(*) FROM sentiment_results WHERE label = 'unsupported'")
    assert unsupported > 0  # Hindi/Japanese/German demo titles are not forced through English model


# ------------------------------------------------------------------ reports & exports
def test_pdf_report_and_workbook(loaded_db, svc, tmp_path):
    r = rs.generate_pdf_report(loaded_db, svc, Filters(), tmp_path)
    pdf = (tmp_path / "reports" / f"report_{r['id']}.pdf").read_bytes()
    assert pdf.startswith(b"%PDF") and len(pdf) > 50_000
    assert rs.list_reports(loaded_db)[0]["status"] == "completed"
    wb = rs.workbook(svc, Filters(countries=["US"]))
    assert wb[:2] == b"PK"


def test_report_with_no_data_fails_cleanly(loaded_db, svc, tmp_path):
    with pytest.raises(ValueError):
        rs.generate_pdf_report(loaded_db, svc, Filters(countries=["ZZ"]), tmp_path)
    assert rs.list_reports(loaded_db)[0]["status"] == "failed"


def test_explorer_whitelists_columns_and_sort(loaded_db):
    out = rs.explorer(loaded_db, Filters(), ["title", "views", "password; DROP TABLE videos"], "views; --", "desc", 1, 10)
    assert out["columns"] == ["title", "views"]
    assert len(out["rows"]) == 10
    views = [r["views"] for r in out["rows"]]
    assert views == sorted(views, reverse=True)       # unknown sort falls back to views
    data, mime, _ = rs.explorer_export(loaded_db, Filters(countries=["GB"]), ["video_id", "country"], "views", "desc", "csv")
    lines = data.decode("utf-8-sig").strip().splitlines()
    assert lines[0] == "video_id,country" and all(l.endswith(",GB") for l in lines[1:])


def test_csv_export_neutralises_formulas():
    import pandas as pd

    from app.core.exports import to_csv_bytes

    out = to_csv_bytes(pd.DataFrame({"title": ["=HYPERLINK(\"x\")", "ok"]})).decode("utf-8-sig")
    assert "'=HYPERLINK" in out


# ------------------------------------------------------------------ YouTube client (mocked HTTP)
def _resp(status, payload):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = payload
    r.text = json.dumps(payload)
    return r


ITEM = {"id": "vid00000001", "snippet": {"title": "Great match highlights", "channelTitle": "Sports",
                                          "categoryId": "17", "publishedAt": "2026-11-27T10:00:00Z",
                                          "tags": ["football"], "thumbnails": {"high": {"url": "https://i/x.jpg"}}},
        "statistics": {"viewCount": "1000", "likeCount": "50", "commentCount": "5"},
        "contentDetails": {"duration": "PT3M2S"}}


def test_youtube_client_paginates_retries_and_caches():
    session = MagicMock()
    session.get.side_effect = [
        _resp(503, {"error": {"message": "backend"}}),
        _resp(200, {"items": [ITEM], "nextPageToken": "p2"}),
        _resp(200, {"items": [dict(ITEM, id="vid00000002")]}),
    ]
    sleeps = []
    c = YouTubeClient("KEY", session=session, sleep=sleeps.append, min_interval=0)
    items, info = c.most_popular("us", max_pages=3)
    assert len(items) == 2 and info["pages"] == 2
    assert c.quota.used == 3                         # failed attempt also costs quota
    assert any(s >= 2 for s in sleeps)               # backoff happened
    params = session.get.call_args_list[1].kwargs["params"]
    assert params["chart"] == "mostPopular" and params["regionCode"] == "US"
    c.most_popular("us", max_pages=3)                # served from cache
    assert session.get.call_count == 3


def test_youtube_client_quota_and_errors():
    c = YouTubeClient(None)
    with pytest.raises(YouTubeAPIError):
        c.most_popular("US")
    session = MagicMock()
    session.get.return_value = _resp(403, {"error": {"errors": [{"reason": "quotaExceeded"}], "message": "q"}})
    c = YouTubeClient("KEY", session=session, sleep=lambda s: None, min_interval=0)
    with pytest.raises(QuotaExhausted):
        c.most_popular("US")
    q = QuotaTracker(daily_budget=1)
    q.spend(1)
    with pytest.raises(QuotaExhausted):
        q.spend(1)


def test_collect_stores_api_snapshot(db):
    session = MagicMock()
    session.get.side_effect = [_resp(200, {"items": [{"id": "17", "snippet": {"title": "Sports"}}]}),
                               _resp(200, {"items": [ITEM]})]
    c = YouTubeClient("KEY", session=session, sleep=lambda s: None, min_interval=0)
    out = yts.collect(db, c, "us", None, max_pages=1)
    assert out["items"] == 1 and out["status"] == "completed"
    snap = db.fetchone("SELECT * FROM video_snapshots")
    assert snap["source_type"] == "api" and snap["country"] == "US" and snap["views"] == 1000
    v = db.fetchone("SELECT * FROM videos")
    assert v["duration_seconds"] == 182
    assert yts.history(db)[0]["status"] == "completed"


def test_items_to_rows_shape():
    from datetime import datetime, timezone

    rows = items_to_rows([ITEM], "gb", datetime(2026, 11, 28, tzinfo=timezone.utc))
    assert rows[0]["country"] == "GB" and rows[0]["trending_date"] == "2026-11-28"
    assert rows[0]["tags"] == "football" and rows[0]["source_type"] == "api"
