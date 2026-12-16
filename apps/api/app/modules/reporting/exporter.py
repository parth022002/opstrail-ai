from __future__ import annotations

import csv
import io
import json
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize_csv_cell(value: Any) -> str:
    """Prevent spreadsheet formula injection (Security T-05)."""
    if value is None:
        return ""
    text = str(value)
    stripped = text.lstrip(" ")
    if stripped and stripped[0] in FORMULA_PREFIXES:
        return "'" + text
    return text


def generate_kpi_csv(
    *,
    dataset_name: str,
    dataset_version_id: str,
    run_id: str,
    result: dict,
    is_synthetic: bool = False,
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "dataset_name",
            "dataset_version_id",
            "run_id",
            "source_nature",
            "metric_id",
            "metric_version",
            "label",
            "status",
            "value",
            "p50",
            "p90",
            "unit",
            "numerator",
            "denominator",
            "period_basis",
            "population_label",
            "caveats",
        ]
    )
    source_nature = "SYNTHETIC" if is_synthetic else "OBSERVED_UPLOAD"
    for m in result.get("metrics", []):
        caveat_text = " | ".join(m.get("caveats") or ([m["unavailable_reason"]] if m.get("unavailable_reason") else []))
        writer.writerow(
            [
                neutralize_csv_cell(dataset_name),
                neutralize_csv_cell(dataset_version_id),
                neutralize_csv_cell(run_id),
                source_nature,
                neutralize_csv_cell(m.get("metric_id")),
                neutralize_csv_cell(m.get("metric_version")),
                neutralize_csv_cell(m.get("label")),
                neutralize_csv_cell(m.get("status")),
                neutralize_csv_cell(m.get("value")),
                neutralize_csv_cell(m.get("p50")),
                neutralize_csv_cell(m.get("p90")),
                neutralize_csv_cell(m.get("unit")),
                neutralize_csv_cell(m.get("numerator")),
                neutralize_csv_cell(m.get("denominator")),
                neutralize_csv_cell(m.get("period_basis")),
                neutralize_csv_cell(m.get("population_label")),
                neutralize_csv_cell(caveat_text),
            ]
        )
    return buf.getvalue().encode("utf-8")


def generate_evidence_csv(
    *,
    run_id: str,
    findings: list[dict],
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "finding_id",
            "run_id",
            "title",
            "metric_id",
            "target_segment",
            "reference_segment",
            "target_n",
            "reference_n",
            "masked_case_id",
            "priority",
            "category",
            "primary_queue",
            "cycle_hours",
            "handoff_count",
            "ping_pong",
            "event_ids",
        ]
    )
    for f in findings:
        comp = f.get("comparison_json") or {}
        cases = (f.get("evidence_json") or {}).get("cases") or []
        if not cases:
            writer.writerow(
                [
                    neutralize_csv_cell(f.get("id")),
                    neutralize_csv_cell(run_id),
                    neutralize_csv_cell(f.get("title")),
                    neutralize_csv_cell(f.get("metric_id")),
                    neutralize_csv_cell(f.get("target_segment")),
                    neutralize_csv_cell(f.get("reference_segment")),
                    neutralize_csv_cell(comp.get("target_n")),
                    neutralize_csv_cell(comp.get("reference_n")),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                ]
            )
            continue
        for c in cases:
            writer.writerow(
                [
                    neutralize_csv_cell(f.get("id")),
                    neutralize_csv_cell(run_id),
                    neutralize_csv_cell(f.get("title")),
                    neutralize_csv_cell(f.get("metric_id")),
                    neutralize_csv_cell(f.get("target_segment")),
                    neutralize_csv_cell(f.get("reference_segment")),
                    neutralize_csv_cell(comp.get("target_n")),
                    neutralize_csv_cell(comp.get("reference_n")),
                    neutralize_csv_cell(c.get("case_id_masked")),
                    neutralize_csv_cell(c.get("priority")),
                    neutralize_csv_cell(c.get("category")),
                    neutralize_csv_cell(c.get("primary_queue")),
                    neutralize_csv_cell(c.get("cycle_hours")),
                    neutralize_csv_cell(c.get("handoff_count")),
                    neutralize_csv_cell(c.get("ping_pong")),
                    neutralize_csv_cell(";".join(c.get("event_ids") or [])),
                ]
            )
    return buf.getvalue().encode("utf-8")


def generate_manifest_json(
    *,
    workspace_name: str,
    dataset_name: str,
    dataset_version: dict,
    run_id: str,
    manifest: dict,
    filters: dict,
) -> bytes:
    payload = {
        "brand": "OpsTrail AI",
        "workspace_name": workspace_name,
        "dataset_name": dataset_name,
        "dataset_version": dataset_version,
        "run_id": run_id,
        "filters": filters,
        "manifest": manifest,
    }
    return json.dumps(payload, indent=2, default=str).encode("utf-8")


def generate_analysis_pdf(
    *,
    workspace_name: str,
    dataset_name: str,
    source_checksum: str,
    is_synthetic: bool,
    run_id: str,
    readiness: dict,
    result: dict,
    findings: list[dict],
    actions: list[dict],
    manifest: dict,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story: list[Any] = []

    navy = colors.HexColor("#0B1430")
    cyan = colors.HexColor("#087F96")
    border = colors.HexColor("#DCE4EF")
    cloud = colors.HexColor("#F5F7FB")

    title_banner = Table(
        [
            [
                Paragraph(
                    "<b>OpsTrail AI — Process Intelligence Report</b><br/>"
                    "<font size=9 color='#AAB7D0'>Trace Every Process. Improve Every Outcome.</font>",
                    styles["Title"],
                )
            ]
        ],
        colWidths=[520],
    )
    title_banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), navy),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("PADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    story.append(title_banner)
    story.append(Spacer(1, 12))

    summary = result.get("summary", {})
    source_tag = "SYNTHETIC DEMO DATASET" if is_synthetic else "OBSERVED UPLOADED LOG"
    story.append(
        Paragraph(
            f"<b>Workspace:</b> {workspace_name} &nbsp;|&nbsp; <b>Dataset:</b> {dataset_name} ({source_tag})<br/>"
            f"<b>Run ID:</b> {run_id} &nbsp;|&nbsp; <b>Period:</b> {str(summary.get('period_start', ''))[:10]} to {str(summary.get('period_end', ''))[:10]}<br/>"
            f"<b>Population:</b> {summary.get('case_count', 0)} cases / {summary.get('event_count', 0)} events "
            f"({summary.get('resolved_case_count', 0)} resolved, {summary.get('open_case_count', 0)} open)<br/>"
            f"<b>Checksum SHA-256:</b> <font size=8>{source_checksum}</font>",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 10))

    # Data Readiness
    story.append(Paragraph("<b>1. Data Readiness & Accounting</b>", styles["Heading2"]))
    story.append(
        Paragraph(
            f"Status: <b>{readiness.get('status', 'unknown')}</b> | "
            f"Source rows: {readiness.get('source_rows', 0)} | "
            f"Accepted: {readiness.get('accepted_rows', 0)} | "
            f"Rejected: {readiness.get('rejected_rows', 0)} | "
            f"Duplicate candidates: {readiness.get('duplicate_candidates', 0)}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 10))

    # KPI Table
    story.append(Paragraph("<b>2. Governed Incident KPIs (Observed)</b>", styles["Heading2"]))
    kpi_rows = [["ID", "Metric", "Value", "P90", "Unit", "Status"]]
    for m in result.get("metrics", []):
        kpi_rows.append(
            [
                m.get("metric_id", ""),
                Paragraph(str(m.get("label", "")), styles["Normal"]),
                str(m.get("value") if m.get("value") is not None else "—"),
                str(m.get("p90") if m.get("p90") is not None else "—"),
                str(m.get("unit", "")),
                str(m.get("status", "")),
            ]
        )
    kpi_table = Table(kpi_rows, colWidths=[38, 220, 62, 62, 68, 70])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, cloud]),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 12))

    # Top Variants
    story.append(Paragraph("<b>3. Top Process Variants</b>", styles["Heading2"]))
    var_rows = [["ID", "Sequence", "Cases", "Share", "Median (h)"]]
    for v in result.get("variants", [])[:8]:
        var_rows.append(
            [
                v.get("variant_id", ""),
                Paragraph(str(v.get("sequence", ""))[:140], styles["Normal"]),
                str(v.get("case_count", 0)),
                f"{round(float(v.get('share', 0)) * 100, 1)}%",
                str(v.get("median_cycle_hours") if v.get("median_cycle_hours") is not None else "—"),
            ]
        )
    var_table = Table(var_rows, colWidths=[52, 290, 52, 56, 70])
    var_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), cyan),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(var_table)
    story.append(Spacer(1, 12))

    # Findings & Actions
    story.append(Paragraph("<b>4. Saved Findings & Improvement Actions</b>", styles["Heading2"]))
    if findings:
        for f in findings[:6]:
            story.append(Paragraph(f"• <b>{f.get('title')}</b>: {f.get('summary')}", styles["Normal"]))
    else:
        story.append(Paragraph("No persisted findings recorded for this run yet.", styles["Normal"]))
    story.append(Spacer(1, 6))
    if actions:
        for a in actions[:8]:
            story.append(
                Paragraph(
                    f"• [{a.get('status')}] <b>{a.get('title')}</b> — Owner: {a.get('owner_label')} | Target KPI: {a.get('target_kpi')} | Review: {a.get('review_date') or 'TBD'}",
                    styles["Normal"],
                )
            )
    else:
        story.append(Paragraph("No improvement actions linked yet.", styles["Normal"]))
    story.append(Spacer(1, 12))

    # Limitations & Reproducibility
    story.append(Paragraph("<b>5. Limitations & Reproducibility Manifest</b>", styles["Heading2"]))
    story.append(
        Paragraph(
            f"Metric Version: {manifest.get('metric_version', '1.0.0')} | "
            f"Output SHA-256: <font size=8>{manifest.get('output_sha256', '')}</font><br/>"
            "Observational comparisons identify associations and candidate bottlenecks; they do not independently prove causal root cause.",
            styles["Normal"],
        )
    )

    doc.build(story)
    return buf.getvalue()
