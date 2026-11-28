"""HTTP-level tests. Require FastAPI + httpx (pip install -r requirements-dev.txt)."""
import os
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from conftest import FIXTURES  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch, demo_files):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'api.db'}")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "0")
    from app import config
    from app.api import deps
    from app.db import session

    config.get_settings.cache_clear()
    session.get_database.cache_clear()
    deps._service.cache_clear()
    deps._yt.cache_clear()
    from app.main import app

    c = TestClient(app)
    for f in demo_files[:2]:
        r = c.post("/api/imports", files={"file": (f.name, f.read_bytes(), "text/csv")},
                   data={"source_type": "demo"})
        assert r.status_code == 202, r.text
    return c


def test_health_and_meta(client):
    assert client.get("/api/health").json()["status"] == "ok"
    m = client.get("/api/meta").json()
    assert m["has_demo_data"] is True and len(m["countries"]) == 2


def test_overview_filters(client):
    all_ = client.get("/api/overview").json()
    us = client.get("/api/overview", params={"country": "US"}).json()
    assert us["kpis"]["total_videos"] < all_["kpis"]["total_videos"]
    assert client.get("/api/overview", params={"date_from": "bad"}).status_code == 422
    assert client.get("/api/overview", params={"tz": "Mars/Base"}).status_code == 422


def test_video_list_detail_compare(client):
    page = client.get("/api/videos", params={"sort": "likes", "page_size": 5}).json()
    assert len(page["items"]) == 5
    vid = page["items"][0]["video_id"]
    d = client.get(f"/api/videos/{vid}").json()
    assert d["video"]["youtube_url"].endswith(vid)
    cmp = client.get("/api/videos/compare", params={"ids": f"{vid},{page['items'][1]['video_id']}"}).json()
    assert len(cmp) == 2
    assert client.get("/api/videos/doesnotexist").status_code == 404


def test_upload_preview_and_validation(client):
    r = client.post("/api/imports/preview", files={"file": ("m.csv", (FIXTURES / "messy_trending.csv").read_bytes())})
    assert r.status_code == 200 and r.json()["row_count"] == 13
    r = client.post("/api/imports/preview", files={"file": ("x.exe", b"MZ")})
    assert r.status_code == 422


def test_exports_and_reports(client):
    r = client.get("/api/explorer/export", params={"format": "xlsx", "columns": "title,views"})
    assert r.status_code == 200 and r.content[:2] == b"PK"
    r = client.post("/api/reports", json={"title": "Test report"})
    assert r.status_code == 200
    pdf = client.get(f"/api/reports/{r.json()['id']}/download")
    assert pdf.content.startswith(b"%PDF")
    imp_id = client.get("/api/imports").json()[0]["id"]
    assert client.get(f"/api/imports/{imp_id}/cleaned").status_code == 200


def test_youtube_without_key(client, monkeypatch):
    assert client.get("/api/youtube/status").json()["configured"] in (True, False)
    if not os.getenv("YOUTUBE_API_KEY"):
        assert client.post("/api/youtube/collect", json={"region": "US"}).status_code == 503
