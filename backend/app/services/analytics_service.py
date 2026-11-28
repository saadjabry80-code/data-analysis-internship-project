"""Builds API responses from the database, with a small in-process cache keyed by
(data version, filters). The cache is invalidated automatically whenever new
snapshots or sentiment results are written."""
from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass

import pandas as pd

from ..core import analytics as an
from ..core import insights as ins
from ..core.duration import compute_durations, duration_summary
from ..db.adapter import Database
from . import repository as repo
from . import sql_analytics
from .filters import Filters


@dataclass
class Frames:
    s: pd.DataFrame          # snapshots
    vc: pd.DataFrame         # video-country (peak)
    v: pd.DataFrame          # video (peak across countries)
    d: pd.DataFrame          # observed durations


class AnalyticsService:
    def __init__(self, db: Database, cache_size: int = 32):
        self.db = db
        self._cache: OrderedDict[str, Frames] = OrderedDict()
        self._lock = threading.Lock()
        self._size = cache_size

    # ------------------------------------------------------------- frames
    def frames(self, f: Filters) -> Frames:
        key = f"{repo.data_version(self.db)}:{f.cache_key()}"
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
        s = an.prepare_snapshots(repo.load_snapshots(self.db, f))
        vc = an.video_country_frame(s)
        if len(vc) and (f.min_views is not None or f.min_engagement is not None or f.max_engagement is not None):
            mask = pd.Series(True, index=vc.index)
            if f.min_views is not None:
                mask &= vc["views"] >= f.min_views
            if f.min_engagement is not None:
                mask &= vc["engagement_rate"] >= f.min_engagement
            if f.max_engagement is not None:
                mask &= vc["engagement_rate"] <= f.max_engagement
            vc = vc[mask].reset_index(drop=True)
            keys = set(zip(vc["video_id"], vc["country"]))
            s = s[[k in keys for k in zip(s["video_id"], s["country"])]].reset_index(drop=True)
        v = an.video_frame(vc)
        d = compute_durations(s[["video_id", "country", "trending_date", "views", "title", "category_name"]]) \
            if len(s) else compute_durations(pd.DataFrame())
        fr = Frames(s, vc, v, d)
        with self._lock:
            self._cache[key] = fr
            while len(self._cache) > self._size:
                self._cache.popitem(last=False)
        return fr

    def _base(self, fr: Frames, f: Filters) -> dict:
        return {"filters": f.describe(), "date_range": an.date_range(fr.s),
                "sample": {"videos": int(len(fr.v)), "video_country": int(len(fr.vc)), "snapshots": int(len(fr.s))},
                "sources": sorted(fr.s["source_type"].dropna().unique().tolist()) if len(fr.s) else []}

    # ------------------------------------------------------------- pages
    def overview(self, f: Filters, tz: str = "UTC") -> dict:
        fr = self.frames(f)
        if fr.s.empty:
            return {**self._base(fr, f), "empty": True}
        cats = pd.DataFrame(an.category_stats(fr.vc))
        regions = an.regional(fr.vc, fr.s, fr.d)
        return an.clean_json({
            **self._base(fr, f), "empty": False,
            "kpis": an.kpis(fr.s, fr.vc, fr.v, fr.d),
            "trending_over_time": an.trending_over_time(fr.s),
            "categories": cats.head(12).to_dict(orient="records"),
            "sentiment": an.sentiment_overview(fr.vc)["distribution"],
            "views_by_country": [{k: r[k] for k in ("country", "name", "iso3", "videos", "total_views",
                                                     "median_views", "avg_engagement")} for r in regions],
            "top_videos": an.top_videos(fr.v, 10),
            "engagement_by_category": cats.sort_values("avg_engagement", ascending=False).head(12)[
                ["category_name", "avg_engagement", "median_engagement", "entries"]].to_dict(orient="records"),
            "publish_heatmap": an.publish_heatmap(fr.vc, tz),
            "views_histogram": an.views_histogram(fr.v),
        })

    def videos(self, f: Filters, *, sort: str = "views", order: str = "desc", page: int = 1,
               page_size: int = 24) -> dict:
        fr = self.frames(f)
        vc = fr.vc
        allowed = {"views", "likes", "comments", "engagement_rate", "published_at", "last_trending", "trending_days"}
        sort = sort if sort in allowed else "views"
        page_size = max(1, min(page_size, 100))
        total = len(vc)
        if total:
            vc = vc.sort_values(sort, ascending=(order == "asc"), na_position="last")
        start = (max(page, 1) - 1) * page_size
        items = vc.iloc[start:start + page_size]
        cols = ["video_id", "title", "channel_title", "country", "category_name", "views", "likes", "comments",
                "published_at", "first_trending", "last_trending", "trending_days", "engagement_rate",
                "sentiment_label", "thumbnail_url", "source_type"]
        return {**self._base(fr, f), "total": total, "page": page, "page_size": page_size,
                "pages": (total + page_size - 1) // page_size,
                "items": an.records(items[[c for c in cols if c in items.columns]]) if total else []}

    def compare(self, ids: list[str]) -> list[dict]:
        out = []
        for vid in ids[:6]:
            h = repo.video_history(self.db, vid)
            if h:
                snaps = h["snapshots"]
                peak = max(snaps, key=lambda s: s["views"] or 0) if snaps else {}
                out.append({"video": h["video"], "peak": peak, "countries": sorted({s["country"] for s in snaps}),
                            "observed_days": len({s["trending_date"] for s in snaps}),
                            "sentiment": next((s for s in h["sentiment"] if s["is_primary"]), None),
                            "snapshots": snaps})
        return out

    def categories(self, f: Filters) -> dict:
        fr = self.frames(f)
        sql_rows = sql_analytics.category_aggregates(self.db, f)
        medians = fr.vc.groupby("category_name")["views"].median().to_dict() if len(fr.vc) else {}
        med_eng = fr.vc.groupby("category_name")["engagement_rate"].median().to_dict() if len(fr.vc) else {}
        for r in sql_rows:
            r["median_views"] = medians.get(r["category_name"])
            r["median_engagement"] = med_eng.get(r["category_name"])
        total = sum(r["entries"] for r in sql_rows) or 1
        for i, r in enumerate(sql_rows, 1):
            r["rank_avg_views"] = i
            r["share_of_entries"] = r["entries"] / total
        dur = fr.d.groupby("category_name")["observed_days"].mean().to_dict() if len(fr.d) else {}
        return an.clean_json({**self._base(fr, f), "categories": sql_rows, "computed_with": "SQL (aggregates) + pandas (medians)",
                              "matrix": an.category_matrix(fr.vc), "by_country": an.category_by_country(fr.vc),
                              "avg_observed_days": dur})

    def sentiment(self, f: Filters) -> dict:
        fr = self.frames(f)
        return an.clean_json({**self._base(fr, f), **an.sentiment_overview(fr.vc),
                              "association": an.sentiment_association(fr.vc), "text": an.text_analytics(fr.vc),
                              "examples": {"positive": an.title_examples(fr.vc, "positive"),
                                           "negative": an.title_examples(fr.vc, "negative")},
                              "model": repo.meta(self.db)["sentiment_model"]})

    def regions(self, f: Filters) -> dict:
        fr = self.frames(f)
        sent = an.sentiment_overview(fr.vc)["by_country"] if len(fr.vc) else []
        return an.clean_json({**self._base(fr, f), "countries": an.regional(fr.vc, fr.s, fr.d),
                              "category_by_country": an.category_by_country(fr.vc), "sentiment_by_country": sent})

    def duration(self, f: Filters) -> dict:
        fr = self.frames(f)
        d = fr.d
        if d.empty:
            return {**self._base(fr, f), "summary": {"n": 0}}
        dist = d["observed_days"].value_counts().sort_index()
        by_cat = d.groupby("category_name").agg(n=("video_id", "size"), mean_days=("observed_days", "mean"),
                                                 median_days=("observed_days", "median"),
                                                 mean_continuity=("continuity", "mean")).reset_index()
        by_cat = by_cat[by_cat["n"] >= 5].sort_values("mean_days", ascending=False)
        by_country = d.groupby("country").agg(n=("video_id", "size"), mean_days=("observed_days", "mean"),
                                              median_days=("observed_days", "median"),
                                              collection_days=("collection_days_in_span", "max")).reset_index()
        cal = fr.s.groupby("country")["trending_date"].nunique().to_dict()
        by_country["country_collection_days"] = by_country["country"].map(cal)
        longest = d.sort_values(["observed_days", "views_last"], ascending=False).head(25)
        box = [{"category": c, "values": g["observed_days"].tolist()}
               for c, g in d.groupby("category_name") if len(g) >= 5]
        timeline_ids = longest.head(12)[["video_id", "country"]].values.tolist()
        tl = fr.s.merge(pd.DataFrame(timeline_ids, columns=["video_id", "country"]), on=["video_id", "country"])
        timeline = [{"video_id": vid, "country": c, "title": g["title"].iloc[-1],
                     "dates": g["trending_date"].dt.strftime("%Y-%m-%d").tolist(), "views": g["views"].tolist()}
                    for (vid, c), g in tl.sort_values("trending_date").groupby(["video_id", "country"])]
        return an.clean_json({
            **self._base(fr, f), "summary": duration_summary(d),
            "distribution": [{"days": int(k), "count": int(v)} for k, v in dist.items()],
            "by_category": an.records(by_cat), "by_country": an.records(by_country),
            "box_by_category": box, "longest": an.records(longest), "timeline": timeline,
            "method": "Observed duration = distinct snapshot dates on which a video appeared in a country's "
                      "trending chart. It is not the exact continuous trending time on YouTube.",
        })

    def time(self, f: Filters, tz: str = "UTC") -> dict:
        fr = self.frames(f)
        return an.clean_json({**self._base(fr, f), **an.time_analytics(fr.s, fr.vc, tz)})

    def insights(self, f: Filters) -> dict:
        fr = self.frames(f)
        if fr.s.empty:
            return {**self._base(fr, f), "insights": [], "executive_summary": "No data matches the current filters."}
        bundle = {
            "date_range": an.date_range(fr.s), "kpis": an.kpis(fr.s, fr.vc, fr.v, fr.d),
            "categories": an.category_stats(fr.vc), "regions": an.regional(fr.vc, fr.s, fr.d),
            "sentiment": an.sentiment_association(fr.vc), "durations": fr.d,
            "period": an.period_comparison(fr.s), "keywords": an.text_analytics(fr.vc)["keywords"][:10],
            "sources": sorted(fr.s["source_type"].dropna().unique().tolist()),
        }
        found = ins.generate(bundle)
        return an.clean_json({**self._base(fr, f), "insights": found,
                              "executive_summary": ins.executive_summary(bundle, found)})
