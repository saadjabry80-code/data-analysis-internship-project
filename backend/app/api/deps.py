from __future__ import annotations

import time
from collections import defaultdict, deque
from functools import lru_cache
from typing import Optional

from fastapi import Depends, Header, HTTPException, Query, Request, UploadFile

from ..config import Settings, get_settings
from ..core.youtube_client import QuotaTracker, YouTubeClient
from ..db.adapter import Database
from ..db.session import get_database
from ..services.analytics_service import AnalyticsService
from ..services.filters import Filters


def db_dep() -> Database:
    return get_database()


@lru_cache
def _service() -> AnalyticsService:
    return AnalyticsService(get_database())


def service_dep() -> AnalyticsService:
    return _service()


@lru_cache
def _yt() -> YouTubeClient:
    s = get_settings()
    return YouTubeClient(s.youtube_api_key, quota=QuotaTracker(daily_budget=s.youtube_daily_quota))


def youtube_dep() -> YouTubeClient:
    return _yt()


def filters_dep(
    country: Optional[str] = Query(None, description="Comma-separated ISO alpha-2 codes"),
    category: Optional[str] = Query(None, description="Comma-separated category names"),
    date_from: Optional[str] = Query(None, description="YYYY-MM-DD"),
    date_to: Optional[str] = Query(None, description="YYYY-MM-DD"),
    sentiment: Optional[str] = Query(None, description="positive,neutral,negative,unsupported"),
    source: Optional[str] = Query(None, description="upload,kaggle,api,demo"),
    min_views: Optional[float] = Query(None, ge=0),
    min_engagement: Optional[float] = Query(None, ge=0, le=1000),
    max_engagement: Optional[float] = Query(None, ge=0, le=1000),
    q: Optional[str] = Query(None, max_length=200),
) -> Filters:
    try:
        return Filters.from_query(country=country, category=category, date_from=date_from, date_to=date_to,
                                  sentiment=sentiment, source=source, min_views=min_views,
                                  min_engagement=min_engagement, max_engagement=max_engagement, q=q)
    except ValueError as e:
        raise HTTPException(422, str(e))


def require_admin(x_admin_token: Optional[str] = Header(None), settings: Settings = Depends(get_settings)) -> None:
    """Protects mutating endpoints when ADMIN_TOKEN is set (single-workspace deployments)."""
    if settings.admin_token and x_admin_token != settings.admin_token:
        raise HTTPException(401, "Missing or invalid X-Admin-Token header")


async def read_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks, aborting as soon as it exceeds the size limit."""
    chunks, total = [], 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(413, f"File exceeds the {max_bytes // (1024 * 1024)} MB limit")
        chunks.append(chunk)
    return b"".join(chunks)


class RateLimiter:
    """Sliding-window limiter per client IP (in-process; use a gateway/Redis for multi-instance)."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, deque] = defaultdict(deque)

    def check(self, request: Request) -> None:
        if self.per_minute <= 0:
            return
        ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        q = self.hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            raise HTTPException(429, "Too many requests; slow down.", headers={"Retry-After": "30"})
        q.append(now)
