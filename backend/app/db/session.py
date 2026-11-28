"""Engine + adapter construction.

* PostgreSQL (recommended): ``postgresql+psycopg://user:pass@host:5432/trendlens`` —
  schema managed by Alembic (``alembic upgrade head``).
* SQLite (local fallback, no server needed): ``sqlite:///./trendlens.db`` — schema
  created automatically from ``schema_sqlite.sql``.
"""
from __future__ import annotations

from functools import lru_cache

from ..config import get_settings
from .adapter import Database, SqlAlchemyDatabase, SqliteDatabase


@lru_cache
def get_database() -> Database:
    url = get_settings().database_url
    if url.startswith("sqlite:///"):
        db: Database = SqliteDatabase(url.removeprefix("sqlite:///"))
    else:
        from sqlalchemy import create_engine

        engine = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10, pool_recycle=1800)
        db = SqlAlchemyDatabase(engine)
    from ..services.repository import seed_reference

    seed_reference(db)
    return db
