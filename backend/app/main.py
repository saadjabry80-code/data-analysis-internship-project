"""FastAPI application entry point: ``uvicorn app.main:app --reload``."""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.deps import RateLimiter
from .api.routes import router
from .config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("trendlens")

settings = get_settings()
app = FastAPI(title="TrendLens API", version="1.0.0",
              description="YouTube trending analytics: ingestion, cleaning, SQL analytics, NLP and reports.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["*"])
limiter = RateLimiter(settings.rate_limit_per_minute)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = uuid.uuid4().hex[:8]
    started = time.monotonic()
    try:
        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            limiter.check(request)
        response = await call_next(request)
    except Exception as e:  # HTTPException from limiter or unexpected errors
        from fastapi import HTTPException

        if isinstance(e, HTTPException):
            return JSONResponse({"detail": e.detail}, status_code=e.status_code, headers=e.headers)
        log.exception("unhandled error rid=%s", rid)
        return JSONResponse({"detail": "Internal server error", "request_id": rid}, status_code=500)
    response.headers["X-Request-ID"] = rid
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    log.info("%s %s %s %.0fms rid=%s", request.method, request.url.path, response.status_code,
             (time.monotonic() - started) * 1000, rid)
    return response


app.include_router(router)


@app.get("/")
def root():
    return {"name": "TrendLens API", "docs": "/docs", "health": "/api/health"}
