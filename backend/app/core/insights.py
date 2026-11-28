"""Automated data storytelling.

Every insight is computed from the numbers passed in; templates only phrase them.
Each insight carries its sample size, date range and a caveat, and none makes
causal claims. Groups smaller than ``MIN_N`` are excluded from comparisons.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

MIN_N = 30


def _fmt(n: float | None) -> str:
    if n is None:
        return "n/a"
    a = abs(n)
    if a >= 1e9:
        return f"{n / 1e9:.2f}B"
    if a >= 1e6:
        return f"{n / 1e6:.2f}M"
    if a >= 1e3:
        return f"{n / 1e3:.1f}K"
    return f"{n:.0f}" if float(n).is_integer() else f"{n:.2f}"


def _insight(kind: str, title: str, text: str, *, n: int, dr: dict, metric: str, value: Any,
             caveat: str, confidence: str = "medium", data: dict | None = None) -> dict:
    return {"kind": kind, "title": title, "text": text, "sample_size": int(n),
            "date_range": {"start": dr.get("start"), "end": dr.get("end")}, "metric": metric, "value": value,
            "caveat": caveat, "confidence": confidence, "data": data or {}}


def _conf(n: int) -> str:
    return "high" if n >= 500 else "medium" if n >= 100 else "low"


def generate(b: dict) -> list[dict]:
    dr = b["date_range"]
    out: list[dict] = []
    trending_caveat = "Based on trending videos only; videos that never trended are not in the data."

    # 1. highest average / median views by category
    cats = [c for c in b.get("categories", []) if c["entries"] >= MIN_N and c["category_name"] != "Unknown"]
    if len(cats) >= 2:
        top = max(cats, key=lambda c: c["median_views"])
        overall_med = pd.Series([c["median_views"] for c in cats]).median()
        out.append(_insight(
            "category_views", f"{top['category_name']} has the highest median views",
            f"Among categories with at least {MIN_N} trending entries, {top['category_name']} has the highest "
            f"median peak views ({_fmt(top['median_views'])}, n={top['entries']}), versus a median of "
            f"{_fmt(overall_med)} across category medians. Its mean is {_fmt(top['avg_views'])}; a large gap "
            "between mean and median indicates a few very large videos.",
            n=top["entries"], dr=dr, metric="median_views", value=top["median_views"],
            caveat=trending_caveat, confidence=_conf(top["entries"])))
        dom = max(cats, key=lambda c: c["entries"])
        out.append(_insight(
            "category_share", f"{dom['category_name']} is the most frequent trending category",
            f"{dom['category_name']} accounts for {dom['share_of_entries'] * 100:.1f}% of trending video-country "
            f"entries ({dom['entries']} entries).",
            n=sum(c["entries"] for c in b["categories"]), dr=dr, metric="share_of_entries",
            value=dom["share_of_entries"], caveat="Share of trending entries, not of all uploads.",
            confidence="high"))
        eng = max(cats, key=lambda c: c["median_engagement"] or 0)
        out.append(_insight(
            "category_engagement", f"{eng['category_name']} shows the strongest engagement",
            f"{eng['category_name']} has the highest median engagement rate ({eng['median_engagement']:.2f}%, "
            f"n={eng['entries']}). Engagement = (likes + comments) / views × 100, a proxy from public counts.",
            n=eng["entries"], dr=dr, metric="median_engagement", value=eng["median_engagement"],
            caveat="Proxy metric; not impression-based engagement.", confidence=_conf(eng["entries"])))

    # 2. regions: dominant category per region and highest engagement country
    regions = [r for r in b.get("regions", []) if r["videos"] >= MIN_N]
    for r in regions[:6]:
        if r.get("top_category") and r.get("top_category_share"):
            out.append(_insight(
                "region_category", f"{r['top_category']} leads in {r['name']}",
                f"In {r['name']} ({r['country']}), {r['top_category']} is the most common trending category at "
                f"{r['top_category_share'] * 100:.1f}% of {r['videos']} trending videos.",
                n=r["videos"], dr=dr, metric="top_category_share", value=r["top_category_share"],
                caveat="Country samples differ in size and collection days; compare shares, not counts.",
                confidence=_conf(r["videos"])))
    if len(regions) >= 2:
        best = max(regions, key=lambda r: r["median_engagement"] or 0)
        worst = min(regions, key=lambda r: r["median_engagement"] or 0)
        out.append(_insight(
            "region_engagement", f"{best['name']} has the highest median engagement",
            f"{best['name']} has the highest median engagement rate ({best['median_engagement']:.2f}%, "
            f"n={best['videos']}); {worst['name']} has the lowest ({worst['median_engagement']:.2f}%, "
            f"n={worst['videos']}).",
            n=sum(r["videos"] for r in regions), dr=dr, metric="median_engagement",
            value=best["median_engagement"],
            caveat="Medians are used because view counts are heavily skewed.", confidence="medium"))

    # 3. sentiment association (statistical, non-causal)
    sent = b.get("sentiment") or {}
    for t in sent.get("tests", []):
        if t.get("kruskal_p") is None:
            continue
        sig = t["kruskal_p"] < 0.05
        groups = {g["label"]: g for g in sent.get("groups", [])}
        detail = ", ".join(f"{k}: median {_fmt(g['median_views'])} views (n={g['n']})" for k, g in groups.items())
        out.append(_insight(
            "sentiment_association",
            ("Title sentiment is associated with " if sig else "No clear link between title sentiment and ") + t["metric"],
            t["interpretation"] + (f" Groups — {detail}." if t["metric"].startswith("views") else ""),
            n=sent.get("n", 0), dr=dr, metric=t["metric"], value=t.get("kruskal_p"),
            caveat="Association within trending videos; not causal. Sentiment model accuracy on short titles is limited.",
            confidence="medium" if sent.get("n", 0) >= 300 else "low", data=t))

    # 4. durations
    d: pd.DataFrame | None = b.get("durations")
    if d is not None and len(d) >= MIN_N:
        by = d.groupby("category_name")["observed_days"].agg(["mean", "size"])
        by = by[(by["size"] >= MIN_N) & (by.index != "Unknown")]
        if len(by) >= 2:
            top = by["mean"].idxmax()
            out.append(_insight(
                "duration_category", f"{top} videos stay on the trending chart longest",
                f"{top} videos were observed trending for {by.loc[top, 'mean']:.1f} distinct days on average "
                f"(n={int(by.loc[top, 'size'])}), versus {d['observed_days'].mean():.1f} days overall.",
                n=int(by.loc[top, "size"]), dr=dr, metric="mean_observed_days", value=float(by.loc[top, "mean"]),
                caveat="Observed days between snapshots, not exact continuous trending time; videos at the "
                       "edges of the date range are censored.", confidence=_conf(int(by.loc[top, "size"]))))

    # 5. period comparison and emerging keywords
    p = b.get("period")
    if p:
        prev, rec = p["previous"], p["recent"]
        if prev["median_views"] and rec["median_views"]:
            change = (rec["median_views"] / prev["median_views"] - 1) * 100
            out.append(_insight(
                "period_change", "Median views " + ("rose" if change > 0 else "fell") + " in the recent period",
                f"Median peak views moved from {_fmt(prev['median_views'])} ({prev['start']}–{prev['end']}, "
                f"n={prev['entries']}) to {_fmt(rec['median_views'])} ({rec['start']}–{rec['end']}, n={rec['entries']}), "
                f"a {change:+.1f}% change. Top category: {prev['top_category']} → {rec['top_category']}.",
                n=prev["entries"] + rec["entries"], dr=dr, metric="median_views_change_pct", value=round(change, 2),
                caveat="Periods are the two halves of the selected date range.", confidence="medium"))
        em = [e for e in p.get("emerging_keywords", []) if e["lift"] >= 2][:5]
        if em:
            terms = ", ".join(f"“{e['term']}” ({e['recent_count']} titles)" for e in em)
            out.append(_insight(
                "emerging_keywords", "Keywords appearing more often recently",
                f"Compared with the earlier half of the period, these title keywords grew most in share: {terms}.",
                n=rec["videos"], dr=dr, metric="keyword_lift", value=em[0]["lift"],
                caveat="Frequency change only; small counts can fluctuate.", confidence="low",
                data={"keywords": em}))

    if "demo" in (b.get("sources") or []):
        for i in out:
            i["caveat"] = "DEMO DATA (synthetic) — not real YouTube findings. " + i["caveat"]
    return out


def executive_summary(b: dict, found: list[dict]) -> str:
    k = b["kpis"]
    dr = b["date_range"]
    src = ", ".join(b.get("sources") or []) or "unknown"
    lines = [
        f"This analysis covers {k['total_videos']:,} unique trending videos ({k['snapshots']:,} daily snapshots) "
        f"across {k['countries']} countr{'y' if k['countries'] == 1 else 'ies'} from {dr['start']} to {dr['end']} "
        f"(data source: {src})."
    ]
    if k.get("median_views") is not None:
        lines.append(f"The median trending video peaked at {_fmt(k['median_views'])} observed views, with a median "
                     f"engagement rate of {k['median_engagement_rate']:.2f}%.")
    for i in found[:4]:
        lines.append(i["text"])
    if "demo" in (b.get("sources") or []):
        lines.insert(0, "DEMO DATA: the figures below come from a synthetic sample dataset and are not real findings.")
    lines.append("All findings describe associations within trending videos and should not be read as causal.")
    return " ".join(lines)
