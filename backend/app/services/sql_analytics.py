"""SQL analytics. These queries run unchanged on PostgreSQL and SQLite.

They are also shown to users on the Data Explorer page as worked examples.
"""
from __future__ import annotations

from ..db.adapter import Database
from .filters import BASE_FROM, CATEGORY_EXPR, Filters, having_clause, where_clause

# One row per (video, country) with its peak observed stats, then aggregate by category.
CATEGORY_SQL = """
SELECT category_name,
       COUNT(DISTINCT video_id)                    AS videos,
       COUNT(*)                                    AS entries,
       SUM(peak_views)                             AS total_views,
       AVG(peak_views)                             AS avg_views,
       AVG(peak_likes)                             AS avg_likes,
       AVG(peak_comments)                          AS avg_comments,
       AVG(CASE WHEN peak_views > 0 AND NOT (peak_likes IS NULL AND peak_comments IS NULL)
                THEN (COALESCE(peak_likes, 0) + COALESCE(peak_comments, 0)) * 100.0 / peak_views END)
                                                   AS avg_engagement,
       AVG(days * 1.0)                             AS avg_trending_days
FROM (
    SELECT s.video_id, s.country, {cat} AS category_name,
           MAX(s.views) AS peak_views, MAX(s.likes) AS peak_likes, MAX(s.comments) AS peak_comments,
           COUNT(DISTINCT s.trending_date) AS days
    {base}
    WHERE {where}
    GROUP BY s.video_id, s.country, {cat}
    {having}
) per_video
GROUP BY category_name
ORDER BY avg_views DESC
"""

CATEGORY_BY_COUNTRY_SQL = """
SELECT country, category_name, COUNT(*) AS entries
FROM (
    SELECT s.video_id, s.country, {cat} AS category_name
    {base}
    WHERE {where}
    GROUP BY s.video_id, s.country, {cat}
    {having}
) per_video
GROUP BY country, category_name
ORDER BY country, entries DESC
"""

EXAMPLES = [
    {
        "title": "Average and total views per category (peak per video-country)",
        "sql": CATEGORY_SQL.format(cat=CATEGORY_EXPR, base=BASE_FROM.strip(), where="1=1", having="").strip(),
    },
    {
        "title": "Category popularity by country",
        "sql": CATEGORY_BY_COUNTRY_SQL.format(cat=CATEGORY_EXPR, base=BASE_FROM.strip(), where="1=1", having="").strip(),
    },
    {
        "title": "Videos observed trending on the most distinct days",
        "sql": """SELECT s.video_id, v.title, s.country,
       MIN(s.trending_date) AS first_observed, MAX(s.trending_date) AS last_observed,
       COUNT(DISTINCT s.trending_date) AS observed_days
FROM video_snapshots s JOIN videos v ON v.video_id = s.video_id
GROUP BY s.video_id, v.title, s.country
ORDER BY observed_days DESC
LIMIT 20""",
    },
    {
        "title": "Daily trending volume per country",
        "sql": """SELECT trending_date, country, COUNT(DISTINCT video_id) AS videos
FROM video_snapshots
WHERE trending_date BETWEEN :date_from AND :date_to
GROUP BY trending_date, country
ORDER BY trending_date""",
    },
]


def category_aggregates(db: Database, f: Filters) -> list[dict]:
    params: dict = {}
    sql = CATEGORY_SQL.format(cat=CATEGORY_EXPR, base=BASE_FROM, where=where_clause(f, params),
                              having=having_clause(f, params))
    return db.fetchall(sql, params)


def category_by_country(db: Database, f: Filters) -> list[dict]:
    params: dict = {}
    sql = CATEGORY_BY_COUNTRY_SQL.format(cat=CATEGORY_EXPR, base=BASE_FROM, where=where_clause(f, params),
                                         having=having_clause(f, params))
    return db.fetchall(sql, params)
