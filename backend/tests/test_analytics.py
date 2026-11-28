import math

import numpy as np
import pandas as pd
import pytest

from app.core import analytics as an
from app.core.duration import compute_durations
from app.services import sql_analytics
from app.services.filters import Filters


def test_engagement_rate_safe():
    likes = pd.Series([10, np.nan, 5, np.nan])
    comments = pd.Series([5, 5, np.nan, np.nan])
    views = pd.Series([100, 0, 50, 100])
    r = an.engagement_rate(likes, comments, views)
    assert r.iloc[0] == 15
    assert math.isnan(r.iloc[1])           # zero views
    assert r.iloc[2] == 10                 # missing comments count as 0
    assert math.isnan(r.iloc[3])           # both missing -> unknown


def test_duration_observed_vs_span_and_censoring():
    s = pd.DataFrame({
        "video_id": ["a", "a", "a", "b", "c", "c"],
        "country": ["US"] * 6,
        "trending_date": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-05", "2026-01-03",
                                         "2026-01-02", "2026-01-03"]),
        "views": [10, 20, 50, 5, 1, 2],
    })
    # US was sampled on 1,2,3,5 (not 4)
    d = compute_durations(s).set_index("video_id")
    assert d.loc["a", "observed_days"] == 3
    assert d.loc["a", "observed_span_days"] == 5
    assert d.loc["a", "collection_days_in_span"] == 4      # day 4 never sampled
    assert d.loc["a", "continuity"] == 0.75
    assert d.loc["a", "max_gap_days"] == 3
    assert d.loc["a", "views_gain"] == 40
    assert bool(d.loc["a", "left_censored"]) and bool(d.loc["a", "right_censored"])
    assert not d.loc["c", "left_censored"] and d.loc["c", "continuity"] == 1.0


def test_sql_category_aggregates_match_pandas(svc):
    f = Filters()
    sql_rows = {r["category_name"]: r for r in sql_analytics.category_aggregates(svc.db, f)}
    pd_rows = {r["category_name"]: r for r in an.category_stats(svc.frames(f).vc)}
    assert set(sql_rows) == set(pd_rows)
    for cat, r in sql_rows.items():
        p = pd_rows[cat]
        assert r["entries"] == p["entries"]
        assert r["videos"] == p["videos"]
        assert r["total_views"] == pytest.approx(p["total_views"])
        assert r["avg_views"] == pytest.approx(p["avg_views"])
        assert r["avg_engagement"] == pytest.approx(p["avg_engagement"], rel=1e-9)


def test_sql_filters_match_pandas_with_peak_filters(svc):
    f = Filters(countries=["US", "GB"], min_views=500_000, min_engagement=2.0)
    fr = svc.frames(f)
    assert set(fr.vc["country"]) <= {"US", "GB"}
    assert (fr.vc["views"] >= 500_000).all() and (fr.vc["engagement_rate"] >= 2.0).all()
    sql_total = sum(r["entries"] for r in sql_analytics.category_aggregates(svc.db, f))
    assert sql_total == len(fr.vc)


def test_filters_reject_injection(svc):
    evil = "US'); DROP TABLE videos; --"
    f = Filters(countries=[evil, "US"], categories=["Music' OR '1'='1"], search="'; DELETE FROM videos; --")
    assert f.countries == ["US"]   # invalid codes dropped
    out = svc.videos(f)
    assert out["total"] == 0       # search string treated literally
    assert svc.db.scalar("SELECT COUNT(*) FROM videos") > 0


def test_counts_do_not_double_count_multi_day_videos(svc):
    fr = svc.frames(Filters())
    assert len(fr.vc) == fr.s.groupby(["video_id", "country"]).ngroups
    assert len(fr.v) == fr.s["video_id"].nunique()
    k = an.kpis(fr.s, fr.vc, fr.v, fr.d)
    assert k["total_videos"] == len(fr.v)
    assert k["total_views"] == pytest.approx(fr.v["views"].sum())


def test_overview_and_pages_are_json_safe(svc):
    import json

    f = Filters()
    for name in ["overview", "categories", "sentiment", "regions", "duration", "time", "insights"]:
        out = getattr(svc, name)(f)
        json.dumps(out, allow_nan=False)
    ov = svc.overview(f)
    assert ov["kpis"]["countries"] == 5
    assert len(ov["top_videos"]) == 10
    assert sum(sum(r) for r in ov["publish_heatmap"]["z"]) == ov["publish_heatmap"]["n"]


def test_empty_filters_return_empty_state(svc):
    out = svc.overview(Filters(countries=["ZZ"]))
    assert out["empty"] is True
    for name in ["categories", "sentiment", "regions", "time", "insights", "videos"]:
        getattr(svc, name)(Filters(countries=["ZZ"]))
    assert svc.duration(Filters(countries=["ZZ"]))["summary"]["n"] == 0


def test_regional_normalisation_fields(svc):
    rows = svc.regions(Filters())["countries"]
    for r in rows:
        assert r["collection_days"] > 0
        assert r["videos_per_collection_day"] == pytest.approx(r["snapshots"] / r["collection_days"], rel=1e-2)
        assert 0 <= r["positive_share"] <= 1


def test_publish_heatmap_timezone_shift():
    vc = pd.DataFrame({"published_at": pd.to_datetime(["2026-01-05T23:30:00Z"], utc=True)})
    utc = an.publish_heatmap(vc, "UTC")
    ist = an.publish_heatmap(vc, "Asia/Kolkata")
    assert utc["z"][0][23] == 1                # Monday 23h UTC
    assert ist["z"][1][5] == 1                 # Tuesday 05h IST
