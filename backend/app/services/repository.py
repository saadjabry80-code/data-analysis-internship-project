"""Persistence: imports, videos, snapshots, sentiment, logs, reports."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from ..core import sentiment as sent
from ..core.cleaning import LogEntry
from ..core.reference import YOUTUBE_CATEGORIES, country_iso3, country_name
from ..db.adapter import Database, chunked
from .filters import BASE_FROM, CATEGORY_EXPR, Filters, where_clause


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _val(v: Any) -> Any:
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    if hasattr(v, "item"):
        return v.item()
    return v


def _int(v: Any) -> int | None:
    v = _val(v)
    return None if v is None else int(round(float(v)))


# ------------------------------------------------------------------ reference data
def seed_reference(db: Database) -> None:
    db.executemany("INSERT INTO categories (id, name) VALUES (:id, :name) ON CONFLICT (id) DO NOTHING",
                   [{"id": k, "name": v} for k, v in YOUTUBE_CATEGORIES.items()])


def ensure_countries(db: Database, codes: list[str]) -> None:
    db.executemany(
        "INSERT INTO countries (code, name, iso3) VALUES (:code, :name, :iso3) ON CONFLICT (code) DO NOTHING",
        [{"code": c, "name": country_name(c), "iso3": country_iso3(c)} for c in sorted(set(codes))])


def ensure_categories(db: Database, pairs: dict[int, str]) -> None:
    db.executemany(
        """INSERT INTO categories (id, name) VALUES (:id, :name)
           ON CONFLICT (id) DO UPDATE SET name = excluded.name
           WHERE categories.name LIKE 'Category %' AND excluded.name NOT LIKE 'Category %'""",
        [{"id": int(k), "name": v} for k, v in pairs.items()])


# ------------------------------------------------------------------ imports
def create_import(db: Database, *, filename: str, source_type: str, file_type: str | None,
                  encoding: str | None, country_hint: str | None, original_path: str | None) -> int:
    row = db.fetchone(
        """INSERT INTO dataset_imports (filename, source_type, file_type, encoding, country_hint, status,
                                        original_path, created_at)
           VALUES (:filename, :source_type, :file_type, :encoding, :country_hint, 'processing', :original_path, :created_at)
           RETURNING id""",
        {"filename": filename, "source_type": source_type, "file_type": file_type, "encoding": encoding,
         "country_hint": country_hint, "original_path": original_path, "created_at": now_utc()})
    return int(row["id"])


def finish_import(db: Database, import_id: int, *, status: str, summary: dict | None = None,
                  mapping: dict | None = None, cleaned_path: str | None = None, error: str | None = None) -> None:
    s = summary or {}
    db.execute(
        """UPDATE dataset_imports SET status = :status, rows_in = :rows_in, rows_retained = :rows_retained,
               rows_removed = :rows_removed, rows_modified = :rows_modified, removed_by_reason = :rbr,
               column_mapping = :mapping, cleaned_path = :cleaned_path, error = :error, finished_at = :finished
           WHERE id = :id""",
        {"status": status, "rows_in": s.get("rows_in"), "rows_retained": s.get("rows_retained"),
         "rows_removed": s.get("rows_removed"), "rows_modified": s.get("rows_modified"),
         "rbr": json.dumps(s.get("removed_by_reason", {})), "mapping": json.dumps(mapping or {}),
         "cleaned_path": cleaned_path, "error": error, "finished": now_utc(), "id": import_id})


def write_logs(db: Database, entries: list[LogEntry], *, import_id: int | None = None,
               collection_id: int | None = None) -> None:
    ts = now_utc()
    db.executemany(
        """INSERT INTO processing_logs (import_id, collection_id, step, level, message, affected_rows, created_at)
           VALUES (:import_id, :collection_id, :step, :level, :message, :affected_rows, :created_at)""",
        [{"import_id": import_id, "collection_id": collection_id, "step": e.step, "level": e.level,
          "message": e.message, "affected_rows": int(e.affected_rows), "created_at": ts} for e in entries])


# ------------------------------------------------------------------ videos & snapshots
def persist_clean_frame(db: Database, df: pd.DataFrame, *, import_id: int | None = None,
                        collection_id: int | None = None) -> dict:
    """Upsert videos (latest metadata wins) and snapshots (one per video/country/date/source)."""
    if df.empty:
        return {"videos": 0, "snapshots": 0}
    ts = now_utc()
    ensure_countries(db, df["country"].dropna().unique().tolist())
    cats = (df.dropna(subset=["category_id"]).drop_duplicates("category_id")
            .set_index("category_id")["category_name"].to_dict())
    ensure_categories(db, {int(k): str(v) for k, v in cats.items()})

    latest = df.sort_values(["trending_date", "collected_at"]).drop_duplicates("video_id", keep="last")
    video_rows = [{
        "video_id": r.video_id, "title": r.title, "channel_title": _val(r.channel_title),
        "category_id": _int(r.category_id), "description": _val(r.description), "tags": _val(r.tags),
        "published_at": _val(r.published_at), "thumbnail_url": _val(r.thumbnail_url),
        "duration_seconds": _int(r.video_duration), "ts": ts,
    } for r in latest.itertuples(index=False)]
    sql_v = """INSERT INTO videos (video_id, title, channel_title, category_id, description, tags, published_at,
                                   thumbnail_url, duration_seconds, first_ingested_at, updated_at)
               VALUES (:video_id, :title, :channel_title, :category_id, :description, :tags, :published_at,
                       :thumbnail_url, :duration_seconds, :ts, :ts)
               ON CONFLICT (video_id) DO UPDATE SET
                   title = excluded.title,
                   channel_title = COALESCE(excluded.channel_title, videos.channel_title),
                   category_id = COALESCE(excluded.category_id, videos.category_id),
                   description = COALESCE(excluded.description, videos.description),
                   tags = COALESCE(excluded.tags, videos.tags),
                   published_at = COALESCE(excluded.published_at, videos.published_at),
                   thumbnail_url = COALESCE(excluded.thumbnail_url, videos.thumbnail_url),
                   duration_seconds = COALESCE(excluded.duration_seconds, videos.duration_seconds),
                   updated_at = excluded.updated_at"""
    snap_rows = [{
        "video_id": r.video_id, "country": r.country, "trending_date": r.trending_date.date().isoformat(),
        "collected_at": _val(r.collected_at), "views": _int(r.views), "likes": _int(r.likes),
        "comments": _int(r.comments), "source_type": r.source_type, "import_id": import_id,
        "collection_id": collection_id,
    } for r in df.itertuples(index=False)]
    sql_s = """INSERT INTO video_snapshots (video_id, country, trending_date, collected_at, views, likes, comments,
                                            source_type, import_id, collection_id)
               VALUES (:video_id, :country, :trending_date, :collected_at, :views, :likes, :comments,
                       :source_type, :import_id, :collection_id)
               ON CONFLICT (video_id, country, trending_date, source_type) DO UPDATE SET
                   views = excluded.views, likes = excluded.likes, comments = excluded.comments,
                   collected_at = excluded.collected_at, import_id = excluded.import_id,
                   collection_id = excluded.collection_id"""
    with db.transaction():
        for chunk in chunked(video_rows):
            db.executemany(sql_v, chunk)
        for chunk in chunked(snap_rows):
            db.executemany(sql_s, chunk)
    return {"videos": len(video_rows), "snapshots": len(snap_rows)}


def run_sentiment(db: Database, backend: sent.Backend | None = None, recompute: bool = False,
                  limit: int | None = None) -> dict:
    """Classify titles lacking a primary sentiment result (or all, if ``recompute``)."""
    backend = backend or sent.get_backend()
    if recompute:
        db.execute("UPDATE sentiment_results SET is_primary = FALSE WHERE field = 'title'")
    rows = db.fetchall(
        f"""SELECT v.video_id, v.title FROM videos v
            LEFT JOIN sentiment_results sr ON sr.video_id = v.video_id AND sr.field = 'title' AND sr.is_primary = TRUE
            WHERE sr.id IS NULL {'LIMIT :limit' if limit else ''}""", {"limit": limit} if limit else {})
    if not rows:
        return {"classified": 0, "model": backend.name}
    ts = now_utc()
    titles = [r["title"] for r in rows]
    primary = sent.analyze(titles, backend)
    baseline = sent.baseline_backend()
    base_res = sent.analyze(titles, baseline) if baseline and baseline.name != backend.name else None

    sql = """INSERT INTO sentiment_results (video_id, field, model, language, label, score, is_primary, created_at)
             VALUES (:video_id, 'title', :model, :language, :label, :score, :is_primary, :ts)
             ON CONFLICT (video_id, field, model) DO UPDATE SET
                 label = excluded.label, score = excluded.score, language = excluded.language,
                 is_primary = excluded.is_primary, created_at = excluded.created_at"""
    payload = [{"video_id": r["video_id"], "model": p.model, "language": p.language, "label": p.label,
                "score": p.score, "is_primary": True, "ts": ts} for r, p in zip(rows, primary)]
    if base_res:
        payload += [{"video_id": r["video_id"], "model": b.model, "language": b.language, "label": b.label,
                     "score": b.score, "is_primary": False, "ts": ts} for r, b in zip(rows, base_res)]
    with db.transaction():
        for chunk in chunked(payload):
            db.executemany(sql, chunk)
        for chunk in chunked([{"video_id": r["video_id"], "lang": p.language} for r, p in zip(rows, primary)]):
            db.executemany("UPDATE videos SET language = :lang WHERE video_id = :video_id", chunk)
    unsupported = sum(p.label == sent.UNSUPPORTED for p in primary)
    return {"classified": len(rows), "model": backend.name, "unsupported_language": unsupported,
            "baseline_model": baseline.name if base_res else None}


# ------------------------------------------------------------------ reading
SNAPSHOT_COLUMNS = f"""
    s.id AS snapshot_id, s.video_id, s.country, s.trending_date, s.collected_at, s.views, s.likes, s.comments,
    s.source_type, s.import_id, v.title, v.channel_title, v.category_id, {CATEGORY_EXPR} AS category_name,
    v.tags, v.published_at, v.thumbnail_url, v.duration_seconds, v.language,
    sr.label AS sentiment_label, sr.score AS sentiment_score
"""


def load_snapshots(db: Database, f: Filters) -> pd.DataFrame:
    params: dict = {}
    sql = f"SELECT {SNAPSHOT_COLUMNS} {BASE_FROM} WHERE {where_clause(f, params)}"
    df = db.read_df(sql, params)
    if not df.empty:
        df["trending_date"] = pd.to_datetime(df["trending_date"]).dt.normalize()
        df["published_at"] = pd.to_datetime(df["published_at"], utc=True, errors="coerce", format="mixed")
        df["collected_at"] = pd.to_datetime(df["collected_at"], utc=True, errors="coerce", format="mixed")
    return df


def data_version(db: Database) -> str:
    r = db.fetchone("SELECT COUNT(*) AS n, MAX(id) AS m FROM video_snapshots")
    s = db.fetchone("SELECT COUNT(*) AS n FROM sentiment_results WHERE is_primary = TRUE")
    return f"{r['n']}-{r['m']}-{s['n']}"


def meta(db: Database) -> dict:
    countries = db.fetchall("""SELECT s.country AS code, c.name, c.iso3, COUNT(*) AS snapshots,
                                      COUNT(DISTINCT s.video_id) AS videos
                               FROM video_snapshots s JOIN countries c ON c.code = s.country
                               GROUP BY s.country, c.name, c.iso3 ORDER BY videos DESC""")
    categories = db.fetchall(f"""SELECT {CATEGORY_EXPR} AS name, COUNT(DISTINCT v.video_id) AS videos
                                 FROM videos v LEFT JOIN categories c ON c.id = v.category_id
                                 GROUP BY {CATEGORY_EXPR} ORDER BY videos DESC""")
    sources = db.fetchall("""SELECT source_type, COUNT(*) AS snapshots, COUNT(DISTINCT video_id) AS videos,
                                    MIN(trending_date) AS first_date, MAX(trending_date) AS last_date
                             FROM video_snapshots GROUP BY source_type""")
    rng = db.fetchone("SELECT MIN(trending_date) AS start, MAX(trending_date) AS end_date FROM video_snapshots")
    last_import = db.fetchone("SELECT MAX(finished_at) AS t FROM dataset_imports WHERE status = 'completed'")
    last_coll = db.fetchone("SELECT MAX(requested_at) AS t FROM api_collections WHERE status = 'completed'")
    model = db.fetchone("""SELECT model, COUNT(*) AS n FROM sentiment_results WHERE is_primary = TRUE
                           GROUP BY model ORDER BY n DESC LIMIT 1""")
    times = [t for t in [last_import and last_import["t"], last_coll and last_coll["t"]] if t]
    return {
        "countries": countries, "categories": categories, "sources": sources,
        "date_range": {"start": _iso(rng["start"]) if rng else None, "end": _iso(rng["end_date"]) if rng else None},
        "last_updated": max(str(t) for t in times) if times else None,
        "sentiment_model": model["model"] if model else None,
        "has_demo_data": any(s["source_type"] == "demo" for s in sources),
        "empty": not sources,
    }


def _iso(v: Any) -> str | None:
    if v is None:
        return None
    return v.isoformat() if hasattr(v, "isoformat") else str(v)[:10]


def video_history(db: Database, video_id: str) -> dict | None:
    v = db.fetchone(f"""SELECT v.*, {CATEGORY_EXPR} AS category_name FROM videos v
                        LEFT JOIN categories c ON c.id = v.category_id WHERE v.video_id = :vid""", {"vid": video_id})
    if not v:
        return None
    snaps = db.fetchall("""SELECT country, trending_date, collected_at, views, likes, comments, source_type
                           FROM video_snapshots WHERE video_id = :vid ORDER BY trending_date, country""",
                        {"vid": video_id})
    sents = db.fetchall("""SELECT model, language, label, score, is_primary FROM sentiment_results
                           WHERE video_id = :vid AND field = 'title'""", {"vid": video_id})
    for s in snaps:
        s["trending_date"] = _iso(s["trending_date"])
        s["collected_at"] = _iso(s["collected_at"]) if s["collected_at"] else None
        views = s["views"] or 0
        s["engagement_rate"] = (((s["likes"] or 0) + (s["comments"] or 0)) / views * 100) if views > 0 else None
    for k in ("published_at", "first_ingested_at", "updated_at"):
        if v.get(k) is not None:
            v[k] = _iso(v[k]) if not isinstance(v[k], str) else v[k]
    v["tags"] = v["tags"].split("|") if v.get("tags") else []
    v["youtube_url"] = f"https://www.youtube.com/watch?v={video_id}"
    for s in sents:
        s["is_primary"] = bool(s["is_primary"])
    return {"video": v, "snapshots": snaps, "sentiment": sents}


def list_imports(db: Database, limit: int = 50) -> list[dict]:
    rows = db.fetchall("SELECT * FROM dataset_imports ORDER BY id DESC LIMIT :limit", {"limit": limit})
    for r in rows:
        for k in ("column_mapping", "removed_by_reason"):
            r[k] = json.loads(r[k]) if r.get(k) else {}
        for k in ("created_at", "finished_at"):
            r[k] = _iso(r[k]) if r.get(k) and not isinstance(r[k], str) else r.get(k)
    return rows


def import_logs(db: Database, import_id: int) -> list[dict]:
    rows = db.fetchall("""SELECT step, level, message, affected_rows, created_at FROM processing_logs
                          WHERE import_id = :id ORDER BY id""", {"id": import_id})
    for r in rows:
        r["created_at"] = _iso(r["created_at"]) if not isinstance(r["created_at"], str) else r["created_at"]
    return rows


def activity(db: Database, limit: int = 15) -> list[dict]:
    imports = db.fetchall("""SELECT 'import' AS kind, id, filename AS label, status, rows_retained AS items,
                                    COALESCE(finished_at, created_at) AS at, error
                             FROM dataset_imports ORDER BY id DESC LIMIT :l""", {"l": limit})
    colls = db.fetchall("""SELECT 'collection' AS kind, id, country AS label, status, items, requested_at AS at, error
                           FROM api_collections ORDER BY id DESC LIMIT :l""", {"l": limit})
    reports = db.fetchall("""SELECT 'report' AS kind, id, title AS label, status, NULL AS items, created_at AS at, error
                             FROM report_records ORDER BY id DESC LIMIT :l""", {"l": limit})
    rows = imports + colls + reports
    for r in rows:
        r["at"] = _iso(r["at"]) if r["at"] is not None and not isinstance(r["at"], str) else r["at"]
    return sorted(rows, key=lambda r: str(r["at"] or ""), reverse=True)[:limit]
