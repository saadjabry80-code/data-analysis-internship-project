"""Observed trending duration.

A dataset of trending *snapshots* tells us on which collection dates a video was
seen on the trending chart, nothing more. We therefore report:

* ``first_observed`` / ``last_observed`` — first and last snapshot dates.
* ``observed_days`` — distinct dates the video appeared.
* ``observed_span_days`` — last − first + 1 (an upper bound on continuous trending
  *within the observation window*; the video may have trended before/after it).
* ``collection_days_in_span`` — dates on which the country was actually sampled
  inside that span. ``continuity = observed_days / collection_days_in_span``: 1.0
  means it was present in every snapshot we took; lower values mean it dropped
  off and came back (or the chart was sampled when it was absent).
* ``left_censored`` / ``right_censored`` — the video was already trending on the
  first collection date / still trending on the last one, so its true duration
  is unknown and likely longer than observed.

None of these values is the exact start/end of trending on YouTube.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_durations(snapshots: pd.DataFrame) -> pd.DataFrame:
    """``snapshots`` needs video_id, country, trending_date, views (+ optional title/category_name)."""
    if snapshots.empty:
        return pd.DataFrame(columns=[
            "video_id", "country", "title", "category_name", "first_observed", "last_observed",
            "observed_days", "snapshots", "observed_span_days", "collection_days_in_span",
            "continuity", "max_gap_days", "views_first", "views_last", "views_gain",
            "left_censored", "right_censored"])

    s = snapshots.copy()
    s["trending_date"] = pd.to_datetime(s["trending_date"]).dt.normalize()

    # Collection calendar per country = all dates on which that country was sampled.
    calendars = {c: np.array(sorted(g.unique()), dtype="datetime64[ns]")
                 for c, g in s.groupby("country")["trending_date"]}
    bounds = {c: (cal[0], cal[-1]) for c, cal in calendars.items()}

    s = s.sort_values(["video_id", "country", "trending_date"])
    first_cols = {c: (c, "last") for c in ("title", "category_name") if c in s.columns}
    agg = s.groupby(["video_id", "country"], sort=False).agg(
        first_observed=("trending_date", "min"),
        last_observed=("trending_date", "max"),
        observed_days=("trending_date", "nunique"),
        snapshots=("trending_date", "size"),
        views_first=("views", "first"),
        views_last=("views", "last"),
        **first_cols,
    ).reset_index()

    gaps = (s.groupby(["video_id", "country"], sort=False)["trending_date"]
            .apply(lambda d: int(d.drop_duplicates().diff().dt.days.max()) if d.nunique() > 1 else 0))
    agg = agg.merge(gaps.rename("max_gap_days").reset_index(), on=["video_id", "country"])

    agg["observed_span_days"] = (agg["last_observed"] - agg["first_observed"]).dt.days + 1

    def coll_days(row) -> int:
        cal = calendars[row["country"]]
        lo = np.searchsorted(cal, np.datetime64(row["first_observed"]), "left")
        hi = np.searchsorted(cal, np.datetime64(row["last_observed"]), "right")
        return int(hi - lo)

    agg["collection_days_in_span"] = agg.apply(coll_days, axis=1)
    agg["continuity"] = (agg["observed_days"] / agg["collection_days_in_span"].replace(0, np.nan)).round(3)
    agg["views_gain"] = (agg["views_last"] - agg["views_first"]).clip(lower=0)
    agg["left_censored"] = agg.apply(lambda r: r["first_observed"] == bounds[r["country"]][0], axis=1)
    agg["right_censored"] = agg.apply(lambda r: r["last_observed"] == bounds[r["country"]][1], axis=1)
    return agg


def duration_summary(d: pd.DataFrame) -> dict:
    if d.empty:
        return {"n": 0}
    return {
        "n": int(len(d)),
        "mean_observed_days": round(float(d["observed_days"].mean()), 2),
        "median_observed_days": float(d["observed_days"].median()),
        "p90_observed_days": float(d["observed_days"].quantile(0.9)),
        "max_observed_days": int(d["observed_days"].max()),
        "mean_continuity": round(float(d["continuity"].mean()), 3),
        "share_single_day": round(float((d["observed_days"] == 1).mean()), 4),
        "share_censored": round(float((d["left_censored"] | d["right_censored"]).mean()), 4),
    }
