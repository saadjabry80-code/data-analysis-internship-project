"""YouTube Data API v3 client (official API only — no scraping).

* ``videos.list`` with ``chart=mostPopular`` + ``regionCode`` (+ ``videoCategoryId``).
* Quota-aware: every call costs 1 unit; a daily budget (default 10,000, the
  standard project quota) is tracked in-process and requests stop before it is hit.
* Retries with exponential backoff on 429/5xx and network errors; 403
  ``quotaExceeded`` is not retried.
* TTL cache to avoid spending quota on repeated identical requests.
* Simple rate limit (min interval between calls).

The key comes from the ``YOUTUBE_API_KEY`` environment variable and is only ever
used server-side.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

import requests

log = logging.getLogger("trendlens.youtube")
API_BASE = "https://www.googleapis.com/youtube/v3"


class YouTubeAPIError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, reason: str | None = None):
        super().__init__(message)
        self.status = status
        self.reason = reason


class QuotaExhausted(YouTubeAPIError):
    pass


@dataclass
class QuotaTracker:
    daily_budget: int = 10_000
    used: int = 0
    day: date = field(default_factory=lambda: datetime.now(timezone.utc).date())
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def spend(self, units: int) -> None:
        with self._lock:
            today = datetime.now(timezone.utc).date()
            if today != self.day:  # Google resets quota at midnight Pacific; UTC is a safe approximation here
                self.day, self.used = today, 0
            if self.used + units > self.daily_budget:
                raise QuotaExhausted(f"Local quota budget exhausted ({self.used}/{self.daily_budget} units today)")
            self.used += units

    def status(self) -> dict:
        return {"used": self.used, "budget": self.daily_budget, "remaining": self.daily_budget - self.used,
                "day": self.day.isoformat()}


class YouTubeClient:
    def __init__(self, api_key: str | None, *, session: requests.Session | None = None,
                 quota: QuotaTracker | None = None, cache_ttl: float = 900, min_interval: float = 0.2,
                 max_retries: int = 3, timeout: float = 15, sleep=time.sleep):
        self.api_key = api_key
        self.session = session or requests.Session()
        self.quota = quota or QuotaTracker()
        self.cache_ttl = cache_ttl
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.timeout = timeout
        self._sleep = sleep
        self._cache: dict[tuple, tuple[float, dict]] = {}
        self._last_call = 0.0
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _get(self, resource: str, params: dict, cost: int = 1) -> dict:
        if not self.api_key:
            raise YouTubeAPIError("YOUTUBE_API_KEY is not configured on the server", status=None, reason="noKey")
        key = (resource, tuple(sorted(params.items())))
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < self.cache_ttl:
            log.info("youtube cache hit %s %s", resource, params)
            return hit[1]

        attempt = 0
        while True:
            with self._lock:
                wait = self.min_interval - (time.monotonic() - self._last_call)
                if wait > 0:
                    self._sleep(wait)
                self._last_call = time.monotonic()
            self.quota.spend(cost)
            started = time.monotonic()
            try:
                resp = self.session.get(f"{API_BASE}/{resource}", params={**params, "key": self.api_key},
                                        timeout=self.timeout)
            except requests.RequestException as e:
                status, reason, body = None, "network", None
                err: Exception = e
            else:
                status = resp.status_code
                log.info("youtube %s %s -> %s in %.0fms", resource,
                         {k: v for k, v in params.items()}, status, (time.monotonic() - started) * 1000)
                if status == 200:
                    data = resp.json()
                    self._cache[key] = (time.monotonic(), data)
                    return data
                try:
                    body = resp.json()
                    reason = (body.get("error", {}).get("errors") or [{}])[0].get("reason")
                    msg = body.get("error", {}).get("message", resp.text[:200])
                except ValueError:
                    reason, msg = None, resp.text[:200]
                err = YouTubeAPIError(f"YouTube API error {status}: {msg}", status, reason)
                if status == 403 and reason in {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"}:
                    raise QuotaExhausted(str(err), status, reason)
                if status in (400, 401, 403, 404):
                    raise err
            attempt += 1
            if attempt > self.max_retries:
                if isinstance(err, YouTubeAPIError):
                    raise err
                raise YouTubeAPIError(f"Network error contacting YouTube: {err}", None, "network")
            backoff = min(30, 2 ** attempt)
            log.warning("youtube retry %d after %s (sleep %ss)", attempt, status or reason, backoff)
            self._sleep(backoff)

    def most_popular(self, region: str, category_id: int | None = None, max_pages: int = 4) -> tuple[list[dict], dict]:
        """Fetch the current mostPopular chart (up to 50 × ``max_pages`` items)."""
        items: list[dict] = []
        token = None
        pages = 0
        while pages < max_pages:
            params: dict[str, Any] = {"part": "snippet,statistics,contentDetails", "chart": "mostPopular",
                                      "regionCode": region.upper(), "maxResults": 50}
            if category_id:
                params["videoCategoryId"] = int(category_id)
            if token:
                params["pageToken"] = token
            data = self._get("videos", params)
            pages += 1
            items.extend(data.get("items", []))
            token = data.get("nextPageToken")
            if not token:
                break
        return items, {"pages": pages, "quota_units": pages}

    def categories(self, region: str) -> dict[int, str]:
        data = self._get("videoCategories", {"part": "snippet", "regionCode": region.upper()})
        return {int(i["id"]): i["snippet"]["title"] for i in data.get("items", [])}


def items_to_rows(items: list[dict], region: str, collected_at: datetime) -> list[dict]:
    """Convert API items to canonical rows (source_type='api')."""
    rows = []
    for it in items:
        sn, stt, cd = it.get("snippet", {}), it.get("statistics", {}), it.get("contentDetails", {})
        thumbs = sn.get("thumbnails", {})
        thumb = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url")
        rows.append({
            "video_id": it.get("id"), "title": sn.get("title"), "channel_title": sn.get("channelTitle"),
            "category_id": sn.get("categoryId"), "tags": "|".join(sn.get("tags", [])) or None,
            "views": stt.get("viewCount"), "likes": stt.get("likeCount"), "comments": stt.get("commentCount"),
            "published_at": sn.get("publishedAt"), "trending_date": collected_at.date().isoformat(),
            "country": region.upper(), "thumbnail_url": thumb, "video_duration": cd.get("duration"),
            "description": sn.get("description"), "source_type": "api", "collected_at": collected_at.isoformat(),
        })
    return rows
