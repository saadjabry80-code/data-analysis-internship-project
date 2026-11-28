"""REST API. All analytics endpoints accept the shared filter query parameters."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from ..config import Settings, get_settings
from ..core.youtube_client import QuotaExhausted, YouTubeAPIError, YouTubeClient
from ..db.adapter import Database
from ..services import import_service as imp
from ..services import report_service as rs
from ..services import repository as repo
from ..services import sql_analytics
from ..services import youtube_service as yts
from ..services.analytics_service import AnalyticsService
from ..services.filters import Filters
from .deps import db_dep, filters_dep, read_upload, require_admin, service_dep, youtube_dep

log = logging.getLogger("trendlens.api")
router = APIRouter(prefix="/api")


# ------------------------------------------------------------------ meta
@router.get("/health")
def health(db: Database = Depends(db_dep), settings: Settings = Depends(get_settings)):
    db.scalar("SELECT 1")
    return {"status": "ok", "database": db.dialect, "youtube_configured": bool(settings.youtube_api_key)}


@router.get("/meta")
def meta(db: Database = Depends(db_dep)):
    return repo.meta(db)


@router.get("/activity")
def activity(db: Database = Depends(db_dep)):
    return repo.activity(db)


# ------------------------------------------------------------------ analytics
@router.get("/overview")
def overview(f: Filters = Depends(filters_dep), tz: str = Query("UTC", max_length=64),
             svc: AnalyticsService = Depends(service_dep)):
    return svc.overview(f, _tz(tz))


@router.get("/videos")
def videos(f: Filters = Depends(filters_dep), sort: str = "views", order: str = Query("desc", pattern="^(asc|desc)$"),
           page: int = Query(1, ge=1), page_size: int = Query(24, ge=1, le=100),
           svc: AnalyticsService = Depends(service_dep)):
    return svc.videos(f, sort=sort, order=order, page=page, page_size=page_size)


@router.get("/videos/compare")
def compare(ids: str = Query(..., description="Comma-separated video IDs (max 6)"),
            svc: AnalyticsService = Depends(service_dep)):
    return svc.compare([i.strip() for i in ids.split(",") if i.strip()])


@router.get("/videos/{video_id}")
def video_detail(video_id: str, db: Database = Depends(db_dep)):
    h = repo.video_history(db, video_id[:32])
    if not h:
        raise HTTPException(404, "Video not found")
    return h


@router.get("/categories")
def categories(f: Filters = Depends(filters_dep), svc: AnalyticsService = Depends(service_dep)):
    return svc.categories(f)


@router.get("/sentiment")
def sentiment(f: Filters = Depends(filters_dep), svc: AnalyticsService = Depends(service_dep)):
    return svc.sentiment(f)


@router.post("/sentiment/recompute", dependencies=[Depends(require_admin)])
def sentiment_recompute(db: Database = Depends(db_dep)):
    return repo.run_sentiment(db, recompute=True)


@router.get("/regions")
def regions(f: Filters = Depends(filters_dep), svc: AnalyticsService = Depends(service_dep)):
    return svc.regions(f)


@router.get("/duration")
def duration(f: Filters = Depends(filters_dep), svc: AnalyticsService = Depends(service_dep)):
    return svc.duration(f)


@router.get("/time")
def time_analytics(f: Filters = Depends(filters_dep), tz: str = Query("UTC", max_length=64),
                   svc: AnalyticsService = Depends(service_dep)):
    return svc.time(f, _tz(tz))


@router.get("/insights")
def insights(f: Filters = Depends(filters_dep), svc: AnalyticsService = Depends(service_dep)):
    return svc.insights(f)


def _tz(tz: str) -> str:
    from zoneinfo import ZoneInfo

    try:
        ZoneInfo(tz)
        return tz
    except Exception:
        raise HTTPException(422, f"Unknown time zone {tz!r}")


# ------------------------------------------------------------------ explorer & exports
@router.get("/explorer")
def explorer(f: Filters = Depends(filters_dep), columns: Optional[str] = None, sort: str = "views",
             order: str = Query("desc", pattern="^(asc|desc)$"), page: int = Query(1, ge=1),
             page_size: int = Query(50, ge=1, le=500), db: Database = Depends(db_dep)):
    cols = [c for c in (columns or "").split(",") if c]
    return rs.explorer(db, f, cols, sort, order, page, page_size)


@router.get("/explorer/export")
def explorer_export(f: Filters = Depends(filters_dep), columns: Optional[str] = None, sort: str = "views",
                    order: str = Query("desc", pattern="^(asc|desc)$"),
                    format: str = Query("csv", pattern="^(csv|xlsx)$"), db: Database = Depends(db_dep)):
    data, mime, name = rs.explorer_export(db, f, [c for c in (columns or "").split(",") if c], sort, order, format)
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/explorer/sql-examples")
def sql_examples():
    return sql_analytics.EXAMPLES


@router.get("/exports/workbook")
def export_workbook(f: Filters = Depends(filters_dep), svc: AnalyticsService = Depends(service_dep)):
    data = rs.workbook(svc, f)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="trendlens_analysis.xlsx"'})


# ------------------------------------------------------------------ imports
@router.post("/imports/preview")
async def import_preview(file: UploadFile = File(...), settings: Settings = Depends(get_settings)):
    name = file.filename or "upload.csv"
    data = await read_upload(file, settings.max_upload_bytes)
    try:
        imp.validate_upload(name, len(data), settings.max_upload_bytes)
        return imp.preview(data, name)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/imports", dependencies=[Depends(require_admin)], status_code=202)
async def import_create(background: BackgroundTasks, file: UploadFile = File(...),
                        column_mapping: Optional[str] = Form(None), country: Optional[str] = Form(None),
                        source_type: str = Form("upload"), category_file: Optional[UploadFile] = File(None),
                        db: Database = Depends(db_dep), settings: Settings = Depends(get_settings)):
    if source_type not in {"upload", "kaggle", "demo"}:
        raise HTTPException(422, "source_type must be upload, kaggle or demo")
    name = file.filename or "upload.csv"
    data = await read_upload(file, settings.max_upload_bytes)
    cat = await read_upload(category_file, 5 * 1024 * 1024) if category_file else None
    try:
        imp.validate_upload(name, len(data), settings.max_upload_bytes)
        mapping = imp.parse_mapping(column_mapping)
        if country and len(country.strip()) != 2:
            raise ValueError("country must be a 2-letter ISO code")
    except ValueError as e:
        raise HTTPException(422, str(e))
    original = imp.store_original(settings.storage_dir, data, name)
    import_id = repo.create_import(db, filename=name, source_type=source_type, file_type=Path(name).suffix[1:],
                                   encoding=None, country_hint=(country or "").upper() or None,
                                   original_path=str(original))

    def work():
        try:
            imp.run_import(db, data=data, filename=name, storage_dir=settings.storage_dir, source_type=source_type,
                           mapping=mapping, country_hint=country, category_json=cat, original_path=original,
                           import_id=import_id)
        except Exception:
            log.exception("import %s failed", import_id)

    background.add_task(work)
    return {"import_id": import_id, "status": "processing"}


@router.get("/imports")
def imports_list(db: Database = Depends(db_dep)):
    return repo.list_imports(db)


@router.get("/imports/{import_id}")
def import_get(import_id: int, db: Database = Depends(db_dep)):
    rows = [r for r in repo.list_imports(db, 1000) if r["id"] == import_id]
    if not rows:
        raise HTTPException(404, "Import not found")
    return {**rows[0], "log": repo.import_logs(db, import_id)}


@router.get("/imports/{import_id}/cleaned")
def import_cleaned(import_id: int, db: Database = Depends(db_dep), settings: Settings = Depends(get_settings)):
    row = db.fetchone("SELECT cleaned_path, filename FROM dataset_imports WHERE id = :id", {"id": import_id})
    if not row or not row["cleaned_path"]:
        raise HTTPException(404, "No cleaned file for this import")
    path = Path(row["cleaned_path"]).resolve()
    if settings.storage_dir not in path.parents or not path.exists():
        raise HTTPException(404, "File unavailable")
    return FileResponse(path, media_type="text/csv", filename=f"cleaned_{imp.safe_filename(row['filename'])}.csv")


@router.post("/demo/load", dependencies=[Depends(require_admin)])
def load_demo(db: Database = Depends(db_dep), settings: Settings = Depends(get_settings)):
    """Import the bundled SYNTHETIC sample files (tagged source_type='demo')."""
    folder = Path(__file__).resolve().parents[3] / "sample_data"
    files = sorted(folder.glob("*videos_demo.csv"))
    if not files:
        raise HTTPException(404, "Sample files not found; run sample_data/generate_demo_data.py")
    results = []
    for f in files:
        r = imp.run_import(db, data=f.read_bytes(), filename=f.name, storage_dir=settings.storage_dir,
                           source_type="demo")
        results.append({k: r[k] for k in ("import_id", "rows_in", "rows_retained", "rows_removed")} | {"file": f.name})
    return {"imports": results, "note": "Demo data is synthetic and labelled as such throughout the app."}


# ------------------------------------------------------------------ live YouTube
class CollectRequest(BaseModel):
    region: str = Field(..., min_length=2, max_length=2)
    category_id: Optional[int] = Field(None, ge=1, le=100)
    max_pages: Optional[int] = Field(None, ge=1, le=10)


@router.get("/youtube/status")
def youtube_status(yt: YouTubeClient = Depends(youtube_dep)):
    return {"configured": yt.configured, "quota": yt.quota.status(),
            "note": "Uses videos.list?chart=mostPopular. Each page costs 1 quota unit."}


@router.post("/youtube/collect", dependencies=[Depends(require_admin)])
def youtube_collect(body: CollectRequest, db: Database = Depends(db_dep), yt: YouTubeClient = Depends(youtube_dep),
                    settings: Settings = Depends(get_settings)):
    if not yt.configured:
        raise HTTPException(503, "YOUTUBE_API_KEY is not set on the server. See README → 'Configure the YouTube API'.")
    try:
        return yts.collect(db, yt, body.region, body.category_id, body.max_pages or settings.youtube_max_pages)
    except QuotaExhausted as e:
        raise HTTPException(429, str(e))
    except YouTubeAPIError as e:
        raise HTTPException(502, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/youtube/collections")
def youtube_collections(db: Database = Depends(db_dep)):
    return yts.history(db)


# ------------------------------------------------------------------ reports
class ReportRequest(BaseModel):
    title: str = Field("YouTube Trending Analytics Report", max_length=120)


@router.post("/reports", dependencies=[Depends(require_admin)])
def report_create(body: ReportRequest, f: Filters = Depends(filters_dep), db: Database = Depends(db_dep),
                  svc: AnalyticsService = Depends(service_dep), settings: Settings = Depends(get_settings)):
    try:
        return rs.generate_pdf_report(db, svc, f, settings.storage_dir, body.title)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/reports")
def report_list(db: Database = Depends(db_dep)):
    return rs.list_reports(db)


@router.get("/reports/{report_id}/download")
def report_download(report_id: int, db: Database = Depends(db_dep), settings: Settings = Depends(get_settings)):
    row = db.fetchone("SELECT file_path, status FROM report_records WHERE id = :id", {"id": report_id})
    if not row or row["status"] != "completed":
        raise HTTPException(404, "Report not found or not ready")
    path = Path(row["file_path"]).resolve()
    if settings.storage_dir not in path.parents or not path.exists():
        raise HTTPException(404, "File unavailable")
    return FileResponse(path, media_type="application/pdf", filename=f"trendlens_report_{report_id}.pdf")
