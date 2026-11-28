"""Automatic column detection: map arbitrary dataset headers to the canonical schema."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

CANONICAL_FIELDS: list[str] = [
    "video_id", "title", "channel_title", "category_id", "category_name", "tags",
    "views", "likes", "comments", "published_at", "trending_date", "country",
    "thumbnail_url", "video_duration", "description", "source_type", "collected_at",
]

REQUIRED_FIELDS: set[str] = {"video_id", "title", "views", "trending_date"}

# Ordered by preference: earlier synonyms win when several columns match.
SYNONYMS: dict[str, list[str]] = {
    "video_id": ["video_id", "videoid", "id", "video", "yt_id"],
    "title": ["title", "video_title", "videotitle", "name"],
    "channel_title": ["channel_title", "channeltitle", "channel", "channel_name", "uploader", "creator"],
    "category_id": ["category_id", "categoryid", "category_code", "cat_id"],
    "category_name": ["category_name", "category", "genre", "category_title"],
    "tags": ["tags", "video_tags", "keywords", "tag_list"],
    "views": ["views", "view_count", "viewcount", "views_count", "total_views", "num_views"],
    "likes": ["likes", "like_count", "likecount", "likes_count", "num_likes"],
    "comments": ["comment_count", "comments", "commentcount", "comments_count", "num_comments"],
    "published_at": ["publish_time", "published_at", "publishedat", "publish_date",
                     "upload_date", "published", "publish_datetime", "upload_time"],
    "trending_date": ["trending_date", "trendingdate", "trending_day", "snapshot_date", "date"],
    "country": ["country", "country_code", "region", "region_code", "regioncode", "geo"],
    "thumbnail_url": ["thumbnail_link", "thumbnail_url", "thumbnail", "thumbnails", "thumb"],
    "video_duration": ["duration", "video_duration", "duration_seconds", "length", "content_duration"],
    "description": ["description", "video_description", "desc"],
    "source_type": ["source_type", "source"],
    "collected_at": ["collected_at", "fetched_at", "scraped_at", "retrieved_at", "collection_time"],
}

_FILENAME_COUNTRY = re.compile(
    r"(?:^|[\\/_\-\s])([A-Z]{2})(?=[_\-\s]?(?:videos|youtube|trending|yt)|[_\-][a-z])", re.ASCII
)


def normalize_header(h: str) -> str:
    h = str(h).strip().lower()
    h = re.sub(r"[^0-9a-z]+", "_", h)
    return h.strip("_")


@dataclass
class ColumnDetection:
    mapping: dict[str, str]                      # canonical -> source column
    confidence: dict[str, str]                   # canonical -> "exact" | "synonym"
    unmapped_source: list[str] = field(default_factory=list)
    missing_required: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "mapping": self.mapping,
            "confidence": self.confidence,
            "unmapped_source": self.unmapped_source,
            "missing_required": self.missing_required,
            "canonical_fields": CANONICAL_FIELDS,
            "required_fields": sorted(REQUIRED_FIELDS),
        }


def detect_columns(columns: list[str]) -> ColumnDetection:
    norm_to_src: dict[str, str] = {}
    for c in columns:
        norm_to_src.setdefault(normalize_header(c), c)

    mapping: dict[str, str] = {}
    confidence: dict[str, str] = {}
    used: set[str] = set()
    for canon in CANONICAL_FIELDS:
        for i, syn in enumerate(SYNONYMS.get(canon, [canon])):
            src = norm_to_src.get(syn)
            if src is not None and src not in used:
                mapping[canon] = src
                confidence[canon] = "exact" if i == 0 else "synonym"
                used.add(src)
                break

    # A bare "category" column holding integers is really a category id; the
    # cleaning step handles that case, so detection stays name-based only.
    unmapped = [c for c in columns if c not in used]
    missing = sorted(f for f in REQUIRED_FIELDS if f not in mapping)
    return ColumnDetection(mapping, confidence, unmapped, missing)


def country_from_filename(filename: str | None) -> str | None:
    """Infer a country code from names like ``USvideos.csv`` or ``IN_youtube_trending_data.csv``."""
    if not filename:
        return None
    base = filename.rsplit("/", 1)[-1]
    m = re.match(r"^([A-Z]{2})(?:videos|_|-|\s)", base)
    if m:
        return m.group(1)
    m = _FILENAME_COUNTRY.search(base)
    return m.group(1) if m else None
