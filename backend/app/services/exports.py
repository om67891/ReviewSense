"""Formula-safe CSV and evidence-linked PDF export services."""

from __future__ import annotations

import csv
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.security import sanitize_csv_cell


def generate_reviews_csv(
    reviews: list[Any],
    run: Any,
    product: Any,
    filters_desc: str = "none",
) -> str:
    """Export anonymized reviews and metadata as spreadsheet-formula-injection-safe CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "run_id",
        "source_mode",
        "marketplace",
        "product_title",
        "active_filters",
        "review_id",
        "source_review_id",
        "rating",
        "title",
        "cleaned_text",
        "language",
        "sentiment",
        "verified_purchase",
        "review_date",
        "word_count",
        "char_count",
        "quality_flags",
        "source_url",
    ])
    for r in reviews:
        sent_lbl = r.sentiment_result.final_label if r.sentiment_result else ""
        writer.writerow([
            sanitize_csv_cell(run.id),
            sanitize_csv_cell(run.source_mode),
            sanitize_csv_cell(product.marketplace if product else ""),
            sanitize_csv_cell(product.title if product else ""),
            sanitize_csv_cell(filters_desc),
            sanitize_csv_cell(r.id),
            sanitize_csv_cell(r.source_review_id or ""),
            sanitize_csv_cell(r.rating if r.rating is not None else ""),
            sanitize_csv_cell(r.title),
            sanitize_csv_cell(r.cleaned_text),
            sanitize_csv_cell(r.language),
            sanitize_csv_cell(sent_lbl),
            sanitize_csv_cell(r.verified_purchase),
            sanitize_csv_cell(r.review_date or ""),
            sanitize_csv_cell(r.word_count),
            sanitize_csv_cell(r.char_count),
            sanitize_csv_cell(",".join(r.quality_flags or [])),
            sanitize_csv_cell(r.source_url),
        ])
    return buf.getvalue()


def generate_analysis_pdf(
    run: Any,
    product: Any,
    metrics: dict[str, Any],
    filters_desc: str = "none",
) -> bytes:
    """Generate transparent, evidence-linked PDF report with method and sample limitations."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="ReviewSense Analysis Report")
    styles = getSampleStyleSheet()
    story: list[Any] = []

    title_str = product.title if product and product.title else "Analyzed Product"
    story.append(Paragraph("ReviewSense — Product Review Intelligence Report", styles["Title"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"<b>Product:</b> {title_str}", styles["Normal"]))
    story.append(
        Paragraph(
            f"<b>Marketplace / Mode:</b> {product.marketplace if product else 'unknown'} ({run.source_mode}) | "
            f"<b>Run ID:</b> {run.id} | <b>Created:</b> {str(run.created_at)[:19]}",
            styles["Normal"],
        )
    )
    story.append(Paragraph(f"<b>Active Filters:</b> {filters_desc}", styles["Normal"]))
    story.append(Spacer(1, 10))

    q = metrics["quality"]
    k = metrics["kpis"]
    story.append(Paragraph("1. Data Quality & Sample KPIs", styles["Heading2"]))
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Input Rows", str(q["input_rows"]), "Analyzed Reviews", str(k["analyzed_reviews"])],
        ["Quarantined Rows", str(q["quarantined_rows"]), "Duplicates Excluded", str(q["duplicate_rows_excluded"])],
        ["Mean Sample Rating", str(k["mean_sample_rating"]), "Median Sample Rating", str(k["median_sample_rating"])],
        ["Positive Sentiment %", f"{k['positive_sentiment_pct']}%", "Negative Sentiment %", f"{k['negative_sentiment_pct']}%"],
        ["Marketplace Aggregate", str(q["marketplace_aggregate_rating"]), "Most Discussed Aspect", str(k["most_discussed_aspect"])],
    ]
    t = Table(kpi_rows, colWidths=[125, 115, 130, 115])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)
    story.append(Spacer(1, 10))

    aspects = metrics.get("aspects", [])
    if aspects:
        story.append(Paragraph("2. Aspect Sentiment & Pros / Pain Points", styles["Heading2"]))
        asp_rows = [["Aspect", "Reviews", "Hits", "Pos %", "Neg %"]]
        for a in aspects[:8]:
            asp_rows.append([
                a["aspect"],
                str(a["reviews_mentioning"]),
                str(a["mention_hits"]),
                f"{a['positive_share_pct']}%" if a["positive_share_pct"] is not None else "n/a",
                f"{a['negative_share_pct']}%" if a["negative_share_pct"] is not None else "n/a",
            ])
        t2 = Table(asp_rows, colWidths=[120, 85, 85, 95, 100])
        t2.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t2)
        story.append(Spacer(1, 10))

    complaints = metrics.get("complaint_clusters", [])
    story.append(Paragraph("3. Evidence-Linked Recommendations", styles["Heading2"]))
    if complaints:
        for c in complaints[:3]:
            ex_txt = c["sample_complaints"][0]["excerpt"][:120] if c["sample_complaints"] else "See filtered reviews."
            story.append(
                Paragraph(
                    f"• Address <b>{c['aspect']}</b> complaints ({c['negative_reviews']} negative/mixed reviews): \"{ex_txt}\"",
                    styles["Normal"],
                )
            )
    else:
        story.append(Paragraph("• No concentrated aspect complaints detected within the current sample.", styles["Normal"]))

    story.append(Spacer(1, 12))
    story.append(Paragraph("4. Methodology & Limitations", styles["Heading2"]))
    story.append(
        Paragraph(
            "Pipeline: Validate -> Deduplicate -> Clean UI artifacts (preserving negation/emoji) -> Language detection "
            "(en/hi/hi-en) -> TextBlob, VADER & calibrated hybrid sentiment -> Phrase-level ABSA. "
            "Limitation: Observations reflect only the collected/filtered sample and are NOT representative of all customers.",
            styles["Normal"],
        )
    )

    doc.build(story)
    return buf.getvalue()
