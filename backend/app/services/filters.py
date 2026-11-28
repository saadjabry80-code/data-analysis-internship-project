"""Dashboard filters -> parameterised SQL WHERE clauses."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date

from ..db.adapter import in_clause

SENTIMENTS = {"positive", "neutral", "negative", "unsupported"}
SOURCE_TYPES = {"upload", "kaggle", "api", "demo"}


@dataclass
class Filters:
    countries: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    date_from: date | None = None
    date_to: date | None = None
    sentiments: list[str] = field(default_factory=list)
    source_types: list[str] = field(default_factory=list)
    min_views: float | None = None          # applied to peak observed views per video-country
    min_engagement: float | None = None     # applied to peak-based engagement rate (%)
    max_engagement: float | None = None
    search: str | None = None

    def __post_init__(self):
        self.countries = sorted({c.strip().upper() for c in self.countries if c and len(c.strip()) == 2})
        self.categories = sorted({c.strip() for c in self.categories if c and c.strip()})[:100]
        self.sentiments = sorted({s.lower() for s in self.sentiments if s and s.lower() in SENTIMENTS})
        self.source_types = sorted({s.lower() for s in self.source_types if s and s.lower() in SOURCE_TYPES})
        if self.search:
            self.search = self.search.strip()[:200] or None
        if self.date_from and self.date_to and self.date_from > self.date_to:
            self.date_from, self.date_to = self.date_to, self.date_from

    def cache_key(self) -> str:
        d = asdict(self)
        return hashlib.sha1(json.dumps(d, default=str, sort_keys=True).encode()).hexdigest()

    def describe(self) -> dict:
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in asdict(self).items() if v not in (None, [], "")}

    @classmethod
    def from_query(cls, *, country: str | None = None, category: str | None = None,
                   date_from: str | None = None, date_to: str | None = None, sentiment: str | None = None,
                   source: str | None = None, min_views: float | None = None,
                   min_engagement: float | None = None, max_engagement: float | None = None,
                   q: str | None = None) -> "Filters":
        def split(v: str | None) -> list[str]:
            return [x for x in (v or "").split(",") if x.strip()]

        def parse_d(v: str | None) -> date | None:
            if not v:
                return None
            try:
                return date.fromisoformat(v[:10])
            except ValueError:
                raise ValueError(f"Invalid date {v!r}; use YYYY-MM-DD")

        return cls(countries=split(country), categories=split(category), date_from=parse_d(date_from),
                   date_to=parse_d(date_to), sentiments=split(sentiment), source_types=split(source),
                   min_views=min_views, min_engagement=min_engagement, max_engagement=max_engagement, search=q)


CATEGORY_EXPR = "COALESCE(c.name, 'Unknown')"

BASE_FROM = """
FROM video_snapshots s
JOIN videos v ON v.video_id = s.video_id
LEFT JOIN categories c ON c.id = v.category_id
LEFT JOIN sentiment_results sr
       ON sr.video_id = s.video_id AND sr.field = 'title' AND sr.is_primary = TRUE
"""


def where_clause(f: Filters, params: dict) -> str:
    """Snapshot-level filters. Peak-level filters (views/engagement) are applied by callers."""
    parts = ["1=1"]
    if f.countries:
        parts.append(f"s.country IN {in_clause('ctry', f.countries, params)}")
    if f.categories:
        parts.append(f"{CATEGORY_EXPR} IN {in_clause('cat', f.categories, params)}")
    if f.date_from:
        params["date_from"] = f.date_from.isoformat()
        parts.append("s.trending_date >= :date_from")
    if f.date_to:
        params["date_to"] = f.date_to.isoformat()
        parts.append("s.trending_date <= :date_to")
    if f.sentiments:
        parts.append(f"sr.label IN {in_clause('sent', f.sentiments, params)}")
    if f.source_types:
        parts.append(f"s.source_type IN {in_clause('src', f.source_types, params)}")
    if f.search:
        params["q"] = f"%{f.search.lower()}%"
        parts.append("(LOWER(v.title) LIKE :q OR LOWER(v.channel_title) LIKE :q OR LOWER(v.video_id) LIKE :q)")
    return " AND ".join(parts)


def having_clause(f: Filters, params: dict) -> str:
    """Peak-level filters for queries grouped by (video_id, country)."""
    parts = []
    if f.min_views is not None:
        params["min_views"] = float(f.min_views)
        parts.append("MAX(s.views) >= :min_views")
    eng = ("(COALESCE(MAX(s.likes), 0) + COALESCE(MAX(s.comments), 0)) * 100.0 / NULLIF(MAX(s.views), 0)")
    if f.min_engagement is not None:
        params["min_eng"] = float(f.min_engagement)
        parts.append(f"{eng} >= :min_eng")
    if f.max_engagement is not None:
        params["max_eng"] = float(f.max_engagement)
        parts.append(f"{eng} <= :max_eng")
    return ("HAVING " + " AND ".join(parts)) if parts else ""
