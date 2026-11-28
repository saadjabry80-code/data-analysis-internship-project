"""Settings from environment variables (see ../.env.example). No secrets are hard-coded."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    database_url: str
    youtube_api_key: str | None
    storage_dir: Path
    cors_origins: list[str]
    max_upload_mb: int
    youtube_daily_quota: int
    youtube_max_pages: int
    sentiment_backend: str
    rate_limit_per_minute: int
    admin_token: str | None = field(default=None, repr=False)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    _load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    storage = Path(os.getenv("STORAGE_DIR", "./storage")).resolve()
    storage.mkdir(parents=True, exist_ok=True)
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///./trendlens.db"),
        youtube_api_key=os.getenv("YOUTUBE_API_KEY") or None,
        storage_dir=storage,
        cors_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
        max_upload_mb=int(os.getenv("MAX_UPLOAD_MB", "100")),
        youtube_daily_quota=int(os.getenv("YOUTUBE_DAILY_QUOTA", "10000")),
        youtube_max_pages=int(os.getenv("YOUTUBE_MAX_PAGES", "4")),
        sentiment_backend=os.getenv("SENTIMENT_BACKEND", "auto"),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "120")),
        admin_token=os.getenv("ADMIN_TOKEN") or None,
    )
