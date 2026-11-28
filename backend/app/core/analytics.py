"""Analytics on the snapshot frame.

Three grains are used and must not be mixed up:

* **snapshot** — one row per (video, country, trending date). Used for time series
  and trending duration.
* **video-country** — one row per video per country, carrying its *peak observed*
  stats. Used for category, sentiment and regional comparisons, so a video that
  trended for 10 days is counted once, not 10 times.
* **video** — one row per video across all countries (peak stats). Used for global
  totals and the top-videos ranking, so a video trending in 5 countries is not
  counted 5 times.
"""
from __future__ import annotations

import math
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import keywords as kw
from .reference import country_iso3, country_name

VC_COLUMNS = ["video_id", "country", "views", "likes", "comments", "first_trending", "last_trending",
              "trending_days", "title", "channel_title", "category_id", "category_name", "published_at", "tags",
              "thumbnail_url", "duration_seconds", "sentiment_label", "sentiment_score", "language",
              "source_type", "engagement_rate"]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# ----------------------------------------------------------------- helpers
def clean_json(obj: Any) -> Any:
    """Recursively convert numpy/pandas scalars to JSON-safe Python values (NaN -> None)."""
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (pd.Timestamp,)):
        return None if pd.isna(obj) else obj.isoformat()
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(obj, np.bool_):
        return bool(obj)
    if obj is pd.NA or obj is pd.NaT:
        return None
    return obj


def records(df: pd.DataFrame) -> list[dict]:
    return clean_json(df.to_dict(orient="records"))


def engagement_rate(likes: pd.Series, comments: pd.Series, views: pd.Series) -> pd.Series:
    """((likes + comments) / views) × 100. NaN when views are 0/missing.

    Missing likes or comments (e.g. disabled) count as 0, but if *both* are missing
    the rate is NaN. This is a public-statistics proxy, not an impression-based rate.
    """
    both_missing = likes.isna() & comments.isna()
    num = likes.fillna(0) + comments.fillna(0)
    v = views.where(views > 0)
    rate = num / v * 100
    return rate.where(~both_missing)


# ----------------------------------------------------------------- frames
def prepare_snapshots(snap: pd.DataFrame) -> pd.DataFrame:
    s = snap.copy()
    if s.empty:
        for c in ["engagement_rate"]:
            s[c] = pd.Series(dtype="float64")
        return s
    s["trending_date"] = pd.to_datetime(s["trending_date"]).dt.normalize()
    s["published_at"] = pd.to_datetime(s.get("published_at"), utc=True, errors="coerce")
    for c in ["views", "likes", "comments", "duration_seconds", "sentiment_score"]:
        if c in s.columns:
            s[c] = pd.to_numeric(s[c], errors="coerce")
    s["category_name"] = s["category_name"].fillna("Unknown") if "category_name" in s else "Unknown"
    if "sentiment_label" not in s:
        s["sentiment_label"] = None
    s["engagement_rate"] = engagement_rate(s["likes"], s["comments"], s["views"])
    return s


def video_country_frame(s: pd.DataFrame) -> pd.DataFrame:
    if s.empty:
        return pd.DataFrame(columns=VC_COLUMNS)
    s = s.sort_values("trending_date")
    g = s.groupby(["video_id", "country"], sort=False)
    out = g.agg(
        views=("views", "max"), likes=("likes", "max"), comments=("comments", "max"),
        first_trending=("trending_date", "min"), last_trending=("trending_date", "max"),
        trending_days=("trending_date", "nunique"),
        title=("title", "last"), channel_title=("channel_title", "last"),
        category_id=("category_id", "last"), category_name=("category_name", "last"),
        published_at=("published_at", "last"), tags=("tags", "last"),
        thumbnail_url=("thumbnail_url", "last"), duration_seconds=("duration_seconds", "last"),
        sentiment_label=("sentiment_label", "last"), sentiment_score=("sentiment_score", "last"),
        language=("language", "last"), source_type=("source_type", "last"),
    ).reset_index()
    out["engagement_rate"] = engagement_rate(out["likes"], out["comments"], out["views"])
    return out


def video_frame(vc: pd.DataFrame) -> pd.DataFrame:
    if vc.empty:
        return vc.copy()
    g = vc.sort_values("last_trending").groupby("video_id", sort=False)
    out = g.agg(
        views=("views", "max"), likes=("likes", "max"), comments=("comments", "max"),
        title=("title", "last"), channel_title=("channel_title", "last"),
        category_name=("category_name", "last"), published_at=("published_at", "last"),
        thumbnail_url=("thumbnail_url", "last"), sentiment_label=("sentiment_label", "last"),
        first_trending=("first_trending", "min"), last_trending=("last_trending", "max"),
        countries=("country", lambda c: sorted(set(c))),
        trending_days=("trending_days", "max"),
    ).reset_index()
    out["country_count"] = out["countries"].map(len)
    out["engagement_rate"] = engagement_rate(out["likes"], out["comments"], out["views"])
    return out


def date_range(s: pd.DataFrame) -> dict:
    if s.empty:
        return {"start": None, "end": None, "days": 0}
    lo, hi = s["trending_date"].min(), s["trending_date"].max()
    return {"start": lo.date().isoformat(), "end": hi.date().isoformat(), "days": int((hi - lo).days) + 1}


# ----------------------------------------------------------------- overview
def kpis(s: pd.DataFrame, vc: pd.DataFrame, v: pd.DataFrame, durations: pd.DataFrame | None = None) -> dict:
    if v.empty:
        return {"total_videos": 0, "snapshots": 0}
    return clean_json({
        "total_videos": len(v),
        "video_country_pairs": len(vc),
        "snapshots": len(s),
        "total_views": float(v["views"].sum()),
        "avg_views": float(v["views"].mean()),
        "median_views": float(v["views"].median()),
        "avg_likes": float(v["likes"].mean()),
        "avg_comments": float(v["comments"].mean()),
        "avg_engagement_rate": float(vc["engagement_rate"].mean()),
        "median_engagement_rate": float(vc["engagement_rate"].median()),
        "countries": int(s["country"].nunique()),
        "categories": int(vc["category_name"].nunique()),
        "avg_observed_trending_days": float(durations["observed_days"].mean()) if durations is not None and len(durations) else None,
        "date_range": date_range(s),
    })


def trending_over_time(s: pd.DataFrame) -> list[dict]:
    if s.empty:
        return []
    daily = s.groupby("trending_date").agg(videos=("video_id", "nunique"), snapshots=("video_id", "size"),
                                           avg_views=("views", "mean")).reset_index()
    daily["videos_7d"] = daily["videos"].rolling(7, min_periods=1).mean().round(2)
    daily["date"] = daily["trending_date"].dt.strftime("%Y-%m-%d")
    return records(daily.drop(columns="trending_date"))


def views_histogram(v: pd.DataFrame, bins: int = 24) -> dict:
    vals = v["views"].dropna()
    vals = vals[vals > 0]
    if vals.empty:
        return {"bins": [], "scale": "log10"}
    logs = np.log10(vals)
    counts, edges = np.histogram(logs, bins=bins)
    return {"scale": "log10", "bins": [
        {"from": float(10 ** edges[i]), "to": float(10 ** edges[i + 1]), "count": int(counts[i])}
        for i in range(len(counts))]}


def publish_heatmap(vc: pd.DataFrame, tz: str = "UTC") -> dict:
    p = vc.dropna(subset=["published_at"])
    if p.empty:
        return {"tz": tz, "z": [[0] * 24 for _ in range(7)], "n": 0, "weekdays": WEEKDAYS}
    local = pd.to_datetime(p["published_at"], utc=True).dt.tz_convert(ZoneInfo(tz))
    grid = pd.crosstab(local.dt.weekday, local.dt.hour).reindex(index=range(7), columns=range(24), fill_value=0)
    return {"tz": tz, "weekdays": WEEKDAYS, "hours": list(range(24)), "z": grid.values.tolist(), "n": int(len(p))}


def top_videos(v: pd.DataFrame, n: int = 10, by: str = "views") -> list[dict]:
    cols = ["video_id", "title", "channel_title", "category_name", "views", "likes", "comments",
            "engagement_rate", "countries", "trending_days", "thumbnail_url", "sentiment_label"]
    return records(v.nlargest(n, by)[[c for c in cols if c in v.columns]])


# ----------------------------------------------------------------- categories
def category_stats(vc: pd.DataFrame) -> list[dict]:
    if vc.empty:
        return []
    g = vc.groupby("category_name")
    t = g.agg(videos=("video_id", "nunique"), entries=("video_id", "size"),
              total_views=("views", "sum"), avg_views=("views", "mean"), median_views=("views", "median"),
              avg_likes=("likes", "mean"), avg_comments=("comments", "mean"),
              avg_engagement=("engagement_rate", "mean"), median_engagement=("engagement_rate", "median"),
              avg_trending_days=("trending_days", "mean")).reset_index()
    t["share_of_entries"] = (t["entries"] / t["entries"].sum()).round(4)
    t = t.sort_values("avg_views", ascending=False)
    t["rank_avg_views"] = range(1, len(t) + 1)
    return records(t)


def category_matrix(vc: pd.DataFrame, min_n: int = 5) -> dict:
    """Percentile rank (0–100) of each category on several metrics: comparable across metrics."""
    stats = pd.DataFrame(category_stats(vc))
    if stats.empty:
        return {"categories": [], "metrics": [], "z": [], "raw": []}
    stats = stats[stats["entries"] >= min_n]
    metrics = {"median_views": "Median views", "avg_engagement": "Avg engagement %",
               "avg_trending_days": "Avg observed days", "entries": "Trending entries",
               "avg_comments": "Avg comments"}
    ranks = stats[list(metrics)].rank(pct=True) * 100
    return clean_json({"categories": stats["category_name"].tolist(), "metrics": list(metrics.values()),
                       "z": ranks.round(1).values.tolist(), "raw": stats[list(metrics)].round(2).values.tolist(),
                       "min_n": min_n})


def category_by_country(vc: pd.DataFrame) -> dict:
    if vc.empty:
        return {"countries": [], "categories": [], "counts": [], "shares": []}
    ct = pd.crosstab(vc["country"], vc["category_name"])
    shares = ct.div(ct.sum(axis=1), axis=0)
    order = ct.sum(axis=0).sort_values(ascending=False).index
    ct, shares = ct[order], shares[order]
    return clean_json({"countries": ct.index.tolist(), "categories": ct.columns.tolist(),
                       "counts": ct.values.tolist(), "shares": shares.round(4).values.tolist(),
                       "row_totals": ct.sum(axis=1).tolist()})


# ----------------------------------------------------------------- sentiment
def _rank_biserial(u: float, n1: int, n2: int) -> float:
    return 1 - 2 * u / (n1 * n2)


def sentiment_association(vc: pd.DataFrame) -> dict:
    """Is title sentiment associated with views/engagement? Non-parametric tests, no causal claims."""
    from scipy import stats as st

    d = vc[vc["sentiment_label"].isin(["positive", "neutral", "negative"])].copy()
    out: dict[str, Any] = {"n": int(len(d)), "tests": [], "groups": []}
    if d.empty:
        return out
    d["log_views"] = np.log10(d["views"].clip(lower=1))
    for label, g in d.groupby("sentiment_label"):
        out["groups"].append({"label": label, "n": int(len(g)), "median_views": float(g["views"].median()),
                              "mean_views": float(g["views"].mean()),
                              "median_engagement": float(g["engagement_rate"].median())})
    for metric, col in [("views (log10)", "log_views"), ("engagement rate", "engagement_rate")]:
        groups = [g[col].dropna().values for _, g in d.groupby("sentiment_label")]
        groups = [x for x in groups if len(x) >= 5]
        test: dict[str, Any] = {"metric": metric}
        if len(groups) >= 2:
            h, p = st.kruskal(*groups)
            test.update({"kruskal_h": float(h), "kruskal_p": float(p)})
        pos = d.loc[d["sentiment_label"] == "positive", col].dropna()
        neg = d.loc[d["sentiment_label"] == "negative", col].dropna()
        if len(pos) >= 5 and len(neg) >= 5:
            u, p2 = st.mannwhitneyu(pos, neg, alternative="two-sided")
            test.update({"pos_vs_neg_u": float(u), "pos_vs_neg_p": float(p2),
                         "rank_biserial": round(_rank_biserial(u, len(pos), len(neg)), 4),
                         "n_positive": int(len(pos)), "n_negative": int(len(neg))})
        p_main = test.get("kruskal_p")
        test["interpretation"] = _interpret(test)
        out["tests"].append(test)
    return clean_json(out)


def _interpret(t: dict) -> str:
    p = t.get("kruskal_p")
    if p is None:
        return "Not enough titles per sentiment group to test."
    r = t.get("rank_biserial")
    size = ""
    if r is not None:
        a = abs(r)
        size = " (negligible effect)" if a < 0.1 else " (small effect)" if a < 0.3 else " (moderate effect)" if a < 0.5 else " (large effect)"
    if p < 0.05:
        return (f"Sentiment groups differ in {t['metric']} (Kruskal–Wallis p={p:.3g}){size}. "
                "This is an association in trending videos only, not evidence that sentiment causes performance.")
    return f"No statistically significant difference in {t['metric']} across sentiment groups (p={p:.3g})."


def sentiment_overview(vc: pd.DataFrame) -> dict:
    if vc.empty:
        return {"distribution": [], "by_category": [], "by_country": [], "languages": []}
    lab = vc["sentiment_label"].fillna("not analyzed")
    dist = lab.value_counts().rename_axis("label").reset_index(name="count")
    dist["share"] = (dist["count"] / dist["count"].sum()).round(4)

    def by(col: str) -> list[dict]:
        sub = vc[vc["sentiment_label"].isin(["positive", "neutral", "negative"])]
        if sub.empty:
            return []
        ct = pd.crosstab(sub[col], sub["sentiment_label"])
        n = ct.sum(axis=1)
        sh = ct.div(n, axis=0).round(4)
        rows = []
        for key in ct.index:
            rows.append({"group": key, "n": int(n[key]),
                         **{f"{l}_share": float(sh.loc[key].get(l, 0.0)) for l in ["positive", "neutral", "negative"]}})
        return sorted(rows, key=lambda r: -r["n"])

    langs = vc["language"].fillna("und").value_counts().rename_axis("language").reset_index(name="count")
    return clean_json({"distribution": records(dist), "by_category": by("category_name"),
                       "by_country": by("country"), "languages": records(langs.head(15)),
                       "unsupported": int((lab == "unsupported").sum())})


def title_examples(vc: pd.DataFrame, label: str, n: int = 6) -> list[dict]:
    sub = vc[vc["sentiment_label"] == label].dropna(subset=["sentiment_score"])
    sub = sub.sort_values("sentiment_score", ascending=(label == "negative")).drop_duplicates("video_id")
    return records(sub.head(n)[["video_id", "title", "sentiment_score", "views", "country", "category_name"]])


def text_analytics(vc: pd.DataFrame) -> dict:
    titles = vc.drop_duplicates("video_id")["title"].dropna()
    return {
        "keywords": kw.top_keywords(titles, 40),
        "phrases": kw.top_phrases(titles, 20),
        "tags": kw.top_tags(vc.drop_duplicates("video_id")["tags"].dropna(), 30),
        "emotional_words": kw.top_emotional_words(titles, 20),
        "by_category": kw.keywords_by_group(vc, "category_name", n=8),
        "by_country": kw.keywords_by_group(vc, "country", n=8),
        "positive_keywords": kw.top_keywords(vc.loc[vc["sentiment_label"] == "positive", "title"].dropna(), 15),
        "negative_keywords": kw.top_keywords(vc.loc[vc["sentiment_label"] == "negative", "title"].dropna(), 15),
    }


# ----------------------------------------------------------------- regions
def regional(vc: pd.DataFrame, s: pd.DataFrame, durations: pd.DataFrame | None = None) -> list[dict]:
    rows = []
    if vc.empty:
        return rows
    for c, g in vc.groupby("country"):
        cats = g["category_name"].value_counts()
        sent = g["sentiment_label"].value_counts(normalize=True)
        hours = pd.to_datetime(g["published_at"], utc=True).dt.hour.dropna()
        snaps = s[s["country"] == c]
        d = durations[durations["country"] == c] if durations is not None and len(durations) else None
        rows.append({
            "country": c, "name": country_name(c), "iso3": country_iso3(c),
            "videos": int(g["video_id"].nunique()), "snapshots": int(len(snaps)),
            "collection_days": int(snaps["trending_date"].nunique()),
            "videos_per_collection_day": round(len(snaps) / max(1, snaps["trending_date"].nunique()), 2),
            "avg_views": float(g["views"].mean()), "median_views": float(g["views"].median()),
            "total_views": float(g["views"].sum()),
            "avg_engagement": float(g["engagement_rate"].mean()),
            "median_engagement": float(g["engagement_rate"].median()),
            "top_category": cats.index[0] if len(cats) else None,
            "top_category_share": round(float(cats.iloc[0] / cats.sum()), 4) if len(cats) else None,
            "positive_share": float(sent.get("positive", 0)), "neutral_share": float(sent.get("neutral", 0)),
            "negative_share": float(sent.get("negative", 0)),
            "avg_duration_seconds": float(g["duration_seconds"].mean()) if g["duration_seconds"].notna().any() else None,
            "peak_publish_hour_utc": int(hours.mode().iloc[0]) if len(hours) else None,
            "avg_observed_days": float(d["observed_days"].mean()) if d is not None and len(d) else None,
            "top_keywords": [k["term"] for k in kw.top_keywords(g.drop_duplicates("video_id")["title"], 6)],
        })
    return clean_json(sorted(rows, key=lambda r: -r["videos"]))


# ----------------------------------------------------------------- time
def time_analytics(s: pd.DataFrame, vc: pd.DataFrame, tz: str = "UTC") -> dict:
    if s.empty:
        return {"daily": [], "weekday": [], "monthly": [], "category_monthly": {}, "sentiment_monthly": [],
                "publish_heatmap": publish_heatmap(vc, tz), "trending_heatmap": {}}
    daily = s.groupby("trending_date").agg(videos=("video_id", "nunique"), avg_views=("views", "mean"),
                                           avg_engagement=("engagement_rate", "mean")).reset_index()
    for c in ["videos", "avg_views", "avg_engagement"]:
        daily[f"{c}_7d"] = daily[c].rolling(7, min_periods=1).mean()
    daily["date"] = daily["trending_date"].dt.strftime("%Y-%m-%d")

    wd = s.groupby(s["trending_date"].dt.weekday).agg(
        snapshots=("video_id", "size"), dates=("trending_date", "nunique")).reindex(range(7), fill_value=0)
    wd["per_collection_day"] = (wd["snapshots"] / wd["dates"].replace(0, np.nan)).round(2)
    weekday = [{"weekday": WEEKDAYS[i], **clean_json(wd.loc[i].to_dict())} for i in range(7)]

    s2 = s.assign(month=s["trending_date"].dt.to_period("M").astype(str))
    monthly = s2.groupby("month").agg(videos=("video_id", "nunique"), snapshots=("video_id", "size"),
                                      avg_views=("views", "mean"), collection_days=("trending_date", "nunique")).reset_index()

    vc2 = vc.assign(month=pd.to_datetime(vc["first_trending"]).dt.to_period("M").astype(str))
    cm = pd.crosstab(vc2["month"], vc2["category_name"], normalize="index").round(4)
    top_cats = vc2["category_name"].value_counts().head(8).index
    cat_monthly = {"months": cm.index.tolist(), "series": [
        {"category": c, "shares": cm[c].tolist()} for c in top_cats if c in cm.columns]}

    sub = vc2[vc2["sentiment_label"].isin(["positive", "neutral", "negative"])]
    sm = pd.crosstab(sub["month"], sub["sentiment_label"], normalize="index").round(4).reset_index() if len(sub) else pd.DataFrame()

    trend_grid = pd.crosstab(s["trending_date"].dt.isocalendar().week.astype(int),
                             s["trending_date"].dt.weekday).reindex(columns=range(7), fill_value=0)
    return clean_json({
        "daily": records(daily.drop(columns="trending_date")),
        "weekday": weekday,
        "monthly": records(monthly),
        "category_monthly": cat_monthly,
        "sentiment_monthly": records(sm) if len(sm) else [],
        "publish_heatmap": publish_heatmap(vc, tz),
        "trending_heatmap": {"weeks": trend_grid.index.tolist(), "weekdays": WEEKDAYS, "z": trend_grid.values.tolist()},
    })


def period_comparison(s: pd.DataFrame) -> dict | None:
    """Compare the second half of the date range with the first half."""
    if s.empty or s["trending_date"].nunique() < 4:
        return None
    dates = np.sort(s["trending_date"].unique())
    mid = dates[len(dates) // 2]
    prev, rec = s[s["trending_date"] < mid], s[s["trending_date"] >= mid]

    def summ(x: pd.DataFrame) -> dict:
        vcx = video_country_frame(x)
        cats = vcx["category_name"].value_counts(normalize=True)
        return {"start": x["trending_date"].min().date().isoformat(), "end": x["trending_date"].max().date().isoformat(),
                "videos": int(vcx["video_id"].nunique()), "entries": int(len(vcx)),
                "median_views": float(vcx["views"].median()), "avg_engagement": float(vcx["engagement_rate"].mean()),
                "top_category": cats.index[0] if len(cats) else None,
                "top_category_share": float(cats.iloc[0]) if len(cats) else None,
                "titles": vcx.drop_duplicates("video_id")["title"].dropna().tolist()}

    p, r = summ(prev), summ(rec)
    emerging = kw.emerging_keywords(r.pop("titles"), p.pop("titles"))
    return clean_json({"previous": p, "recent": r, "emerging_keywords": emerging})
