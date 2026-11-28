"""PDF report generation (ReportLab + Matplotlib).

The report is assembled only from analytics results passed in; it computes no
numbers of its own besides formatting.
"""
from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,  # noqa: E402
                                Spacer, Table, TableStyle)

INK = colors.HexColor("#14161c")
MUTED = colors.HexColor("#5b6170")
GOLD = colors.HexColor("#b8892b")
BLUE = "#2f6bff"
PALETTE = ["#2f6bff", "#d4a537", "#8b5cf6", "#14b8a6", "#ef4444", "#64748b", "#f97316", "#0ea5e9"]


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=24, textColor=INK,
                                alignment=TA_LEFT, spaceAfter=6),
        "subtitle": ParagraphStyle("st", parent=ss["Normal"], fontSize=11, textColor=MUTED, spaceAfter=18),
        "h1": ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=15, textColor=INK,
                             spaceBefore=12, spaceAfter=6),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, textColor=INK,
                             spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("b", parent=ss["BodyText"], fontSize=10.5, leading=15, textColor=INK),
        "small": ParagraphStyle("s", parent=ss["BodyText"], fontSize=8.5, leading=11, textColor=MUTED),
        "banner": ParagraphStyle("bn", parent=ss["BodyText"], fontSize=10, leading=14, textColor=colors.white,
                                 backColor=colors.HexColor("#b45309"), borderPadding=6, spaceAfter=10),
    }


def _fmt(v: Any, pct: bool = False, dec: int = 1) -> str:
    if v is None:
        return "—"
    if pct:
        return f"{v:.2f}%"
    if isinstance(v, (int, float)):
        a = abs(v)
        if a >= 1e9:
            return f"{v / 1e9:.{dec}f}B"
        if a >= 1e6:
            return f"{v / 1e6:.{dec}f}M"
        if a >= 1e4:
            return f"{v / 1e3:.{dec}f}K"
        return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}"
    return str(v)


def _fig_to_image(fig, width_mm: float = 170) -> Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    img = Image(buf)
    ratio = img.imageHeight / img.imageWidth
    img.drawWidth = width_mm * mm
    img.drawHeight = width_mm * mm * ratio
    return img


def _style_ax(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#c9ccd3")
    ax.spines["bottom"].set_color("#c9ccd3")
    ax.tick_params(colors="#3a3f4b", labelsize=8)
    ax.grid(axis="x" if ax.get_xlim() else "y", color="#eceef2", linewidth=0.6)
    ax.set_axisbelow(True)


def _barh(labels, values, title, xlabel, color=BLUE):
    fig, ax = plt.subplots(figsize=(7.2, 0.32 * len(labels) + 1.0))
    ax.barh(labels[::-1], values[::-1], color=color, height=0.62)
    ax.set_title(title, fontsize=10, loc="left", color="#14161c", fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=8, color="#5b6170")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: _fmt(x, dec=1)))
    _style_ax(ax)
    return fig


def _table(rows: list[list[Any]], header: list[str], col_widths=None) -> Table:
    t = Table([header] + rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 8.5),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f6f8")]),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, GOLD),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def build_pdf(data: dict, title: str = "YouTube Trending Analytics Report") -> bytes:
    """``data`` keys: overview, categories, sentiment, regions, duration, time, insights, imports, filters."""
    st = _styles()
    buf = io.BytesIO()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, f"TrendLens · {title}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page} · generated {generated}")
        canvas.setStrokeColor(GOLD)
        canvas.setLineWidth(0.6)
        canvas.line(18 * mm, A4[1] - 12 * mm, A4[0] - 18 * mm, A4[1] - 12 * mm)
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
                            bottomMargin=18 * mm, title=title, author="TrendLens")
    ov, cats, sent, reg = data["overview"], data["categories"], data["sentiment"], data["regions"]
    dur, tm, ins = data["duration"], data["time"], data["insights"]
    k = ov.get("kpis", {})
    dr = ov.get("date_range", {})
    sources = ov.get("sources", [])
    E: list = []

    # ---- cover + 1. executive summary
    E.append(Paragraph(title, st["title"]))
    E.append(Paragraph(f"Data window {dr.get('start')} to {dr.get('end')} · sources: {', '.join(sources) or '—'} · "
                       f"filters: {data.get('filters') or 'none'}", st["subtitle"]))
    if "demo" in sources:
        E.append(Paragraph("DEMO DATA — this report includes a synthetic sample dataset. Figures derived from it are "
                           "illustrative and are not real YouTube findings.", st["banner"]))
    E.append(Paragraph("1. Executive summary", st["h1"]))
    E.append(Paragraph(ins.get("executive_summary", ""), st["body"]))
    kp = [["Metric", "Value", "Metric", "Value"], ["Unique videos", _fmt(k.get("total_videos")), "Total peak views", _fmt(k.get("total_views"))],
          ["Snapshots", _fmt(k.get("snapshots")), "Countries", _fmt(k.get("countries"))],
          ["Categories", _fmt(k.get("categories")), "Date range days", _fmt((k.get("date_range") or {}).get("days"))],
          ["Median peak views", _fmt(k.get("median_views")), "Mean peak views", _fmt(k.get("avg_views"))],
          ["Median engagement", _fmt(k.get("median_engagement_rate"), pct=True),
           "Avg observed trending days", _fmt(k.get("avg_observed_trending_days"))]]
    E.append(Spacer(1, 6))
    E.append(_table(kp[1:], kp[0], col_widths=[45 * mm, 40 * mm, 50 * mm, 39 * mm]))

    # ---- 2. dataset description
    E.append(Paragraph("2. Dataset description", st["h1"]))
    E.append(Paragraph(
        "Each record is a <b>snapshot</b>: a video observed on a country's trending chart on a given date. "
        "Metrics in this report use each video's <b>peak observed</b> views, likes and comments, so a video that "
        "trended for several days is counted once per country. Global totals count each video once across countries.",
        st["body"]))
    imps = data.get("imports") or []
    if imps:
        E.append(_table([[i["filename"], i["source_type"], i["status"], _fmt(i.get("rows_in")),
                          _fmt(i.get("rows_retained")), _fmt(i.get("rows_removed"))] for i in imps[:12]],
                        ["File", "Source", "Status", "Rows in", "Retained", "Removed"],
                        col_widths=[62 * mm, 20 * mm, 22 * mm, 22 * mm, 22 * mm, 22 * mm]))

    # ---- 3. cleaning methodology
    E.append(Paragraph("3. Data cleaning methodology", st["h1"]))
    for line in [
        "Column names are detected automatically (e.g. <i>comment_count</i> → comments) and can be remapped manually.",
        "Counts such as “1,234” or “1.2M” are normalised; invalid or negative values become missing and are logged.",
        "Kaggle trending dates (yy.dd.mm) and ISO timestamps are parsed; publish times are stored in UTC.",
        "Rows missing a video ID, title, valid trending date, country or views are removed, each with a recorded reason.",
        "Duplicate snapshots (same video, country, date and source) keep the row with the highest views.",
        "Original uploads are stored unchanged; a cleaned CSV is produced separately.",
    ]:
        E.append(Paragraph("• " + line, st["body"]))
    reasons: dict[str, int] = {}
    for i in imps:
        for r, n in (i.get("removed_by_reason") or {}).items():
            reasons[r] = reasons.get(r, 0) + n
    if reasons:
        E.append(Spacer(1, 4))
        E.append(_table([[r.replace("_", " "), _fmt(n)] for r, n in sorted(reasons.items(), key=lambda x: -x[1])],
                        ["Removal reason", "Rows"], col_widths=[120 * mm, 30 * mm]))

    # ---- 4. categories
    E.append(PageBreak())
    E.append(Paragraph("4. Category analysis", st["h1"]))
    crow = [c for c in cats.get("categories", []) if c.get("entries")][:14]
    if crow:
        E.append(_fig_to_image(_barh([c["category_name"] for c in crow], [c["median_views"] or 0 for c in crow],
                                     "Median peak views by category", "views")))
        E.append(_table([[c["category_name"], _fmt(c["entries"]), _fmt(c["avg_views"]), _fmt(c["median_views"]),
                          _fmt(c["avg_engagement"], pct=True), _fmt(c.get("avg_trending_days"))] for c in crow],
                        ["Category", "Entries", "Mean views", "Median views", "Avg eng.", "Avg days"],
                        col_widths=[50 * mm, 20 * mm, 25 * mm, 27 * mm, 24 * mm, 24 * mm]))
        E.append(Paragraph("Mean views are pulled up by a few very large videos; medians describe a typical video.",
                           st["small"]))

    # ---- 5. sentiment
    E.append(PageBreak())
    E.append(Paragraph("5. Sentiment analysis", st["h1"]))
    dist = sent.get("distribution", [])
    if dist:
        fig, ax = plt.subplots(figsize=(4.2, 3.0))
        cmap = {"positive": "#14b8a6", "neutral": "#94a3b8", "negative": "#ef4444", "unsupported": "#d4a537"}
        ax.pie([d["count"] for d in dist], labels=[f"{d['label']} ({d['share'] * 100:.0f}%)" for d in dist],
               colors=[cmap.get(d["label"], "#64748b") for d in dist], wedgeprops={"width": 0.42},
               textprops={"fontsize": 8})
        ax.set_title("Title sentiment", fontsize=10, loc="left", fontweight="bold")
        E.append(_fig_to_image(fig, 95))
    E.append(Paragraph(f"Model: {sent.get('model') or '—'}. Titles in languages the model does not support are "
                       "labelled <i>unsupported</i> instead of being forced through an English model.", st["body"]))
    for t in (sent.get("association") or {}).get("tests", []):
        E.append(Paragraph("• " + t.get("interpretation", ""), st["body"]))

    # ---- 6. regions
    E.append(PageBreak())
    E.append(Paragraph("6. Regional comparisons", st["h1"]))
    rows = reg.get("countries", [])
    if rows:
        E.append(_table([[r["name"], _fmt(r["videos"]), _fmt(r["collection_days"]), _fmt(r["median_views"]),
                          _fmt(r["median_engagement"], pct=True), r.get("top_category") or "—",
                          f"{(r.get('positive_share') or 0) * 100:.0f}%"] for r in rows],
                        ["Country", "Videos", "Days", "Median views", "Median eng.", "Top category", "Positive"],
                        col_widths=[34 * mm, 18 * mm, 15 * mm, 25 * mm, 23 * mm, 38 * mm, 20 * mm]))
        E.append(Paragraph("Countries have different sample sizes and collection days; compare medians and shares.",
                           st["small"]))

    # ---- 7. duration
    E.append(Paragraph("7. Trending duration analysis", st["h1"]))
    s = dur.get("summary", {})
    if s.get("n"):
        E.append(Paragraph(
            f"Across {s['n']:,} video-country pairs, the mean observed trending duration is "
            f"{s['mean_observed_days']} distinct days (median {s['median_observed_days']:.0f}, 90th percentile "
            f"{s['p90_observed_days']:.0f}, max {s['max_observed_days']}). {s['share_single_day'] * 100:.0f}% appeared "
            f"on a single day; {s['share_censored'] * 100:.0f}% touch the start or end of the data window, so their "
            "real duration is unknown.", st["body"]))
        dd = dur.get("distribution", [])[:30]
        fig, ax = plt.subplots(figsize=(7.2, 2.6))
        ax.bar([d["days"] for d in dd], [d["count"] for d in dd], color="#8b5cf6", width=0.75)
        ax.set_title("Distribution of observed trending days", fontsize=10, loc="left", fontweight="bold")
        ax.set_xlabel("distinct days observed", fontsize=8)
        _style_ax(ax)
        E.append(_fig_to_image(fig))
        E.append(Paragraph(dur.get("method", ""), st["small"]))

    # ---- 8. time series
    E.append(PageBreak())
    E.append(Paragraph("8. Time-series findings", st["h1"]))
    daily = tm.get("daily", [])
    if daily:
        fig, ax = plt.subplots(figsize=(7.2, 2.8))
        ax.plot([d["date"] for d in daily], [d["videos"] for d in daily], color="#94a3b8", linewidth=0.8, label="daily")
        ax.plot([d["date"] for d in daily], [d["videos_7d"] for d in daily], color=BLUE, linewidth=1.8, label="7-day avg")
        ax.set_xticks(range(0, len(daily), max(1, len(daily) // 8)))
        ax.tick_params(axis="x", rotation=30)
        ax.legend(fontsize=7, frameon=False)
        ax.set_title("Unique trending videos per day", fontsize=10, loc="left", fontweight="bold")
        _style_ax(ax)
        E.append(_fig_to_image(fig))
    hm = tm.get("publish_heatmap", {})
    if hm.get("n"):
        fig, ax = plt.subplots(figsize=(7.2, 2.4))
        ax.imshow(hm["z"], aspect="auto", cmap="Blues")
        ax.set_yticks(range(7), hm["weekdays"], fontsize=7)
        ax.set_xticks(range(0, 24, 2), [str(h) for h in range(0, 24, 2)], fontsize=7)
        ax.set_title(f"Publishing activity by weekday and hour ({hm['tz']})", fontsize=10, loc="left", fontweight="bold")
        E.append(_fig_to_image(fig))

    # ---- 9. key visualisations (top videos) & insights
    E.append(Paragraph("9. Key findings", st["h1"]))
    for i in ins.get("insights", [])[:10]:
        E.append(KeepTogether([Paragraph(f"<b>{i['title']}</b>", st["h2"]), Paragraph(i["text"], st["body"]),
                               Paragraph(f"n = {i['sample_size']:,} · {i['date_range']['start']}–{i['date_range']['end']} · "
                                         f"confidence: {i['confidence']} · {i['caveat']}", st["small"])]))
    tv = ov.get("top_videos", [])
    if tv:
        E.append(Paragraph("Top 10 videos by peak observed views", st["h2"]))
        E.append(_table([[Paragraph((v["title"] or "")[:70], st["small"]), v.get("category_name") or "—",
                          _fmt(v["views"]), _fmt(v.get("engagement_rate"), pct=True)] for v in tv],
                        ["Title", "Category", "Views", "Eng."], col_widths=[92 * mm, 36 * mm, 22 * mm, 22 * mm]))

    # ---- 10. limitations, 11. conclusions
    E.append(PageBreak())
    E.append(Paragraph("10. Limitations", st["h1"]))
    for line in [
        "Trending data only: conclusions do not generalise to all YouTube uploads.",
        "Snapshots are intermittent; observed duration is a lower bound bounded by the collection window.",
        "Engagement rate uses public likes and comments divided by views; it is not impression-based.",
        "Live API data reflects YouTube's current most-popular chart at collection time, not a full history.",
        "Sentiment models are imperfect on short, slang-heavy or mixed-language titles; unsupported languages are excluded.",
        "Statistical tests show association, not causation; multiple comparisons inflate false-positive risk.",
    ]:
        E.append(Paragraph("• " + line, st["body"]))
    E.append(Paragraph("11. Final conclusions", st["h1"]))
    concl = [i["text"] for i in ins.get("insights", [])[:3]]
    E.append(Paragraph(" ".join(concl) if concl else "Not enough data to draw conclusions.", st["body"]))
    E.append(Spacer(1, 10))
    E.append(Paragraph("Data sources: uploaded datasets (e.g. Kaggle “Trending YouTube Video Statistics”), the "
                       "official YouTube Data API v3 (videos.list, chart=mostPopular), and synthetic demo data where "
                       "indicated.", st["small"]))
    doc.build(E, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()
