"""Collect live mostPopular snapshots and store them."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from ..core import cleaning
from ..core.reference import is_valid_country_code
from ..core.schema_map import CANONICAL_FIELDS
from ..core.youtube_client import YouTubeClient, items_to_rows
from ..db.adapter import Database
from . import repository as repo


def collect(db: Database, client: YouTubeClient, region: str, category_id: int | None = None,
            max_pages: int = 4) -> dict:
    region = region.upper()
    if not is_valid_country_code(region):
        raise ValueError("region must be an ISO 3166-1 alpha-2 code, e.g. US")
    requested = datetime.now(timezone.utc)
    row = db.fetchone("""INSERT INTO api_collections (country, category_id, requested_at, status)
                         VALUES (:c, :cat, :t, 'running') RETURNING id""",
                      {"c": region, "cat": category_id, "t": requested.isoformat()})
    cid = int(row["id"])
    try:
        try:
            overrides = client.categories(region)
        except Exception:
            overrides = None  # fall back to the default mapping
        items, info = client.most_popular(region, category_id, max_pages=max_pages)
        rows = items_to_rows(items, region, requested)
        frame = pd.DataFrame(rows, columns=CANONICAL_FIELDS).astype("object")
        res = cleaning.clean_dataframe(frame, {c: c for c in CANONICAL_FIELDS}, source_type="api",
                                       category_overrides=overrides, collected_at=requested)
        counts = repo.persist_clean_frame(db, res.frame, collection_id=cid)
        sent_info = repo.run_sentiment(db)
        repo.write_logs(db, res.log, collection_id=cid)
        db.execute("""UPDATE api_collections SET status='completed', items=:n, pages=:p, quota_units=:q
                      WHERE id=:id""", {"n": counts["snapshots"], "p": info["pages"], "q": info["quota_units"] + 1,
                                         "id": cid})
        return {"collection_id": cid, "status": "completed", "region": region, "category_id": category_id,
                "items": counts["snapshots"], "pages": info["pages"], "quota": client.quota.status(),
                "sentiment": sent_info, "collected_at": requested.isoformat(),
                "note": "This is a snapshot of YouTube's current most-popular chart, not a full trending history."}
    except Exception as e:
        db.execute("UPDATE api_collections SET status='failed', error=:e WHERE id=:id", {"e": str(e)[:500], "id": cid})
        raise


def history(db: Database, limit: int = 50) -> list[dict]:
    rows = db.fetchall("SELECT * FROM api_collections ORDER BY id DESC LIMIT :l", {"l": limit})
    for r in rows:
        if r.get("requested_at") is not None and not isinstance(r["requested_at"], str):
            r["requested_at"] = r["requested_at"].isoformat()
    return rows
