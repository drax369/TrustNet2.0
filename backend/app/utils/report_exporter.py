import os
import io
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment,
    Border, Side
)


# ─── Colour constants ─────────────────────────────────────────────────────
RED    = colors.HexColor("#E24B4A")
AMBER  = colors.HexColor("#F59E0B")
GREEN  = colors.HexColor("#22C55E")
DARK   = colors.HexColor("#1A1D27")
LIGHT  = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#E2E8F0")


def get_risk_colour(score: float):
    if score >= 60:
        return RED
    elif score >= 30:
        return AMBER
    return GREEN


def get_risk_label(score: float) -> str:
    if score >= 60:
        return "HIGH RISK"
    elif score >= 30:
        return "SUSPICIOUS"
    return "CLEAN"


# ─── PDF Export ───────────────────────────────────────────────────────────

def export_report_pdf(report_data: dict) -> bytes:
    """
    Generate a formatted PDF report from analysis data.
    Returns PDF as bytes.
    """
    buffer = io.BytesIO()
    doc    = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=0.75*inch, leftMargin=0.75*inch,
        topMargin=0.75*inch, bottomMargin=0.75*inch
    )

    styles  = getSampleStyleSheet()
    story   = []

    report  = report_data.get("report", report_data)
    score   = report.get("combined_risk_score", 0)
    risk_colour = get_risk_colour(score)

    # ── Title style ───────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "TrustNetTitle",
        parent    = styles["Heading1"],
        fontSize  = 22,
        textColor = DARK,
        spaceAfter = 4
    )
    sub_style = ParagraphStyle(
        "TrustNetSub",
        parent    = styles["Normal"],
        fontSize  = 10,
        textColor = colors.HexColor("#64748B"),
        spaceAfter = 12
    )
    section_style = ParagraphStyle(
        "TrustNetSection",
        parent    = styles["Heading2"],
        fontSize  = 13,
        textColor = DARK,
        spaceBefore = 16,
        spaceAfter  = 8
    )
    body_style = ParagraphStyle(
        "TrustNetBody",
        parent    = styles["Normal"],
        fontSize  = 10,
        textColor = colors.HexColor("#374151"),
        spaceAfter = 6,
        leading   = 16
    )

    # ── Header ────────────────────────────────────────────────────────
    story.append(Paragraph("🛡 TrustNet Analysis Report", title_style))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')} | "
        f"File: {report.get('filename', 'Unknown')}",
        sub_style
    ))
    story.append(HRFlowable(width="100%", thickness=1,
                            color=BORDER, spaceAfter=12))

    # ── Verdict box ───────────────────────────────────────────────────
    risk_label = get_risk_label(score)
    verdict_data = [
        [
            Paragraph(f"<b>{risk_label}</b>", ParagraphStyle(
                "Verdict", fontSize=18,
                textColor=risk_colour, alignment=TA_CENTER
            )),
            Paragraph(f"<b>{score}/100</b>", ParagraphStyle(
                "Score", fontSize=18,
                textColor=risk_colour, alignment=TA_CENTER
            )),
        ]
    ]
    verdict_table = Table(verdict_data, colWidths=["50%", "50%"])
    verdict_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
        ("BOX",          (0,0), (-1,-1), 1, BORDER),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [colors.HexColor("#F8FAFC")]),
        ("VALIGN",       (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",   (0,0), (-1,-1), 14),
        ("BOTTOMPADDING",(0,0), (-1,-1), 14),
    ]))
    story.append(verdict_table)
    story.append(Spacer(1, 8))

    # Recommended action
    action = report.get("recommended_action", "")
    if action:
        story.append(Paragraph(f"<b>Recommended Action:</b> {action}", body_style))
        story.append(Paragraph(
            f"<b>Urgency:</b> {report.get('urgency', '')}",
            body_style
        ))

    # ── Layer scores table ────────────────────────────────────────────
    story.append(Paragraph("Detection Layer Results", section_style))

    layer_health = report.get("layer_health", [])
    if layer_health:
        table_data = [["Layer", "Score", "Status"]]
        for layer in layer_health:
            s      = layer.get("score", 0)
            status = layer.get("status", "clean")
            colour = (RED if status == "high" else
                      AMBER if status == "medium" else
                      GREEN if status == "clean" else
                      colors.HexColor("#94A3B8"))
            table_data.append([
                layer.get("layer", ""),
                f"{s}/100" if not layer.get("skipped") else "Skipped",
                status.upper()
            ])

        t = Table(table_data, colWidths=["50%", "20%", "30%"])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0), DARK),
            ("TEXTCOLOR",     (0,0), (-1,0), colors.white),
            ("FONTNAME",      (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,-1), 10),
            ("ROWBACKGROUNDS",(0,1), (-1,-1),
             [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID",          (0,0), (-1,-1), 0.5, BORDER),
            ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING",    (0,0), (-1,-1), 8),
            ("BOTTOMPADDING", (0,0), (-1,-1), 8),
            ("LEFTPADDING",   (0,0), (-1,-1), 10),
        ]))
        story.append(t)

    # ── Key flags ─────────────────────────────────────────────────────
    flags = report.get("prioritised_flags", [])
    high_flags = [f for f in flags
                  if f.get("severity") in ("high", "medium")]
    if high_flags:
        story.append(Paragraph("Key Red Flags", section_style))
        for i, flag in enumerate(high_flags[:10], 1):
            story.append(Paragraph(
                f"{i}. [{flag.get('layer','')}] {flag.get('flag','')}",
                body_style
            ))

    # ── Plain English report ──────────────────────────────────────────
    story.append(Paragraph("Full Analysis Report", section_style))
    plain = report.get("plain_english_report", "")
    if plain:
        for line in plain.split("\n"):
            if line.strip():
                story.append(Paragraph(
                    line.replace("─", "-"),
                    body_style
                ))

    # ── Footer ────────────────────────────────────────────────────────
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
    story.append(Paragraph(
        "This report was generated automatically by TrustNet AI. "
        "All flagged items should be verified by a qualified officer "
        "before any action is taken.",
        ParagraphStyle("Footer", fontSize=8,
                       textColor=colors.HexColor("#94A3B8"),
                       alignment=TA_CENTER)
    ))

    doc.build(story)
    return buffer.getvalue()


# ─── Excel Export ─────────────────────────────────────────────────────────

def export_report_excel(report_data: dict) -> bytes:
    """
    Generate a formatted Excel report from analysis data.
    Returns Excel file as bytes.
    """
    report = report_data.get("report", report_data)
    score  = report.get("combined_risk_score", 0)

    wb = openpyxl.Workbook()

    # ── Sheet 1: Summary ──────────────────────────────────────────────
    ws = wb.active
    ws.title = "Summary"
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 40

    # Header
    ws["A1"] = "TrustNet Analysis Report"
    ws["A1"].font = Font(bold=True, size=16, color="1A1D27")
    ws.merge_cells("A1:B1")

    ws["A2"] = f"Generated: {datetime.now().strftime('%d %B %Y %H:%M')}"
    ws["A2"].font = Font(size=10, color="64748B")
    ws.merge_cells("A2:B2")

    # Risk verdict
    risk_colour_hex = (
        "E24B4A" if score >= 60 else
        "F59E0B" if score >= 30 else
        "22C55E"
    )
    ws["A4"] = "VERDICT"
    ws["A4"].font = Font(bold=True, size=12)
    ws["B4"] = get_risk_label(score)
    ws["B4"].font = Font(bold=True, size=12, color=risk_colour_hex)

    ws["A5"] = "Risk Score"
    ws["B5"] = f"{score}/100"
    ws["B5"].font = Font(bold=True, color=risk_colour_hex)

    ws["A6"] = "Filename"
    ws["B6"] = report.get("filename", "")

    ws["A7"] = "Recommended Action"
    ws["B7"] = report.get("recommended_action", "")

    ws["A8"] = "Urgency"
    ws["B8"] = report.get("urgency", "")

    # Layer scores
    ws["A10"] = "LAYER RESULTS"
    ws["A10"].font = Font(bold=True, size=12)

    headers = ["Layer", "Score", "Status"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=11, column=col, value=h)
        cell.font      = Font(bold=True, color="FFFFFF")
        cell.fill      = PatternFill("solid", fgColor="1A1D27")
        cell.alignment = Alignment(horizontal="center")

    layer_health = report.get("layer_health", [])
    for row_idx, layer in enumerate(layer_health, 12):
        s      = layer.get("score", 0)
        status = layer.get("status", "clean")
        colour = (
            "FECACA" if status == "high" else
            "FDE68A" if status == "medium" else
            "BBF7D0" if status == "clean" else
            "E2E8F0"
        )
        ws.cell(row=row_idx, column=1,
                value=layer.get("layer",""))
        ws.cell(row=row_idx, column=2,
                value=f"{s}/100" if not layer.get("skipped") else "Skipped")
        cell = ws.cell(row=row_idx, column=3,
                       value=status.upper())
        cell.fill = PatternFill("solid", fgColor=colour)

    # ── Sheet 2: Flags ────────────────────────────────────────────────
    ws2 = wb.create_sheet("Red Flags")
    ws2.column_dimensions["A"].width = 25
    ws2.column_dimensions["B"].width = 15
    ws2.column_dimensions["C"].width = 60

    ws2["A1"] = "Red Flags"
    ws2["A1"].font = Font(bold=True, size=14)
    ws2.merge_cells("A1:C1")

    for col, h in enumerate(["Layer", "Severity", "Flag"], 1):
        cell = ws2.cell(row=2, column=col, value=h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1A1D27")

    flags = report.get("prioritised_flags", [])
    for row_idx, flag in enumerate(flags, 3):
        sev    = flag.get("severity", "info")
        colour = (
            "FECACA" if sev == "high" else
            "FDE68A" if sev == "medium" else
            "E0F2FE"
        )
        ws2.cell(row=row_idx, column=1,
                 value=flag.get("layer", ""))
        cell = ws2.cell(row=row_idx, column=2,
                        value=sev.upper())
        cell.fill = PatternFill("solid", fgColor=colour)
        ws2.cell(row=row_idx, column=3,
                 value=flag.get("flag", ""))

    # ── Sheet 3: Full Report ──────────────────────────────────────────
    ws3 = wb.create_sheet("Full Report")
    ws3.column_dimensions["A"].width = 100
    ws3["A1"] = "Plain English Report"
    ws3["A1"].font = Font(bold=True, size=14)

    plain = report.get("plain_english_report", "")
    for row_idx, line in enumerate(plain.split("\n"), 2):
        ws3.cell(row=row_idx, column=1, value=line)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()