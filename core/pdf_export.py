"""Downloadable PDF summary: extracted values, reference ranges, AI explanation and disclaimer."""
from __future__ import annotations

import io
import re
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .analysis import RANGE_SOURCE_LABEL, range_text
from .prompts import DISCLAIMER

STATUS_COLOR = {"Low": "#B7791F", "High": "#C53030", "Normal": "#2F855A", "No range": "#4A5568"}


def _safe(text: str) -> str:
    """Escape for reportlab and drop characters the built-in Helvetica font cannot draw."""
    return escape(str(text).encode("cp1252", "replace").decode("cp1252"))


def _md_to_paragraphs(md: str, body: ParagraphStyle, head: ParagraphStyle) -> list:
    flow = []
    for line in md.splitlines():
        line = line.rstrip()
        if not line:
            flow.append(Spacer(1, 3))
            continue
        if line.startswith("#"):
            flow.append(Paragraph(_safe(line.lstrip("# ").strip()), head))
            continue
        text = _safe(re.sub(r"^[-*]\s+", "• ", line))
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        text = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<i>\1</i>", text)
        flow.append(Paragraph(text, body))
    return flow


def build_pdf(report: dict, params: list[dict]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title="AI Medical Report Assistant - Report Summary")
    ss = getSampleStyleSheet()
    title = ParagraphStyle("t", parent=ss["Title"], fontSize=18, textColor=colors.HexColor("#0E7C86"),
                           alignment=TA_LEFT)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, spaceBefore=10, spaceAfter=4,
                        textColor=colors.HexColor("#16323A"))
    h3 = ParagraphStyle("h3", parent=ss["Heading3"], fontSize=10.5, spaceBefore=6, spaceAfter=2)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.5, leading=13)
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=10.5, textColor=colors.HexColor("#4A5568"))
    cell = ParagraphStyle("c", parent=body, fontSize=8.5, leading=10.5)

    flow = [Paragraph("AI Medical Report Assistant - Report Summary", title)]
    meta = (f"File: {_safe(report['filename'])} &nbsp;|&nbsp; Report date: "
            f"{_safe(report.get('report_date') or 'not found in report')} &nbsp;|&nbsp; "
            f"Uploaded: {_safe(report['uploaded_at'][:10])} &nbsp;|&nbsp; "
            f"Generated: {datetime.now().strftime('%Y-%m-%d')}")
    flow += [Paragraph(meta, small), Spacer(1, 6)]

    box = Table([[Paragraph("<b>Medical disclaimer.</b> " + _safe(DISCLAIMER), small)]],
                colWidths=[doc.width])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF7E6")),
                             ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#E8A33D")),
                             ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    flow += [box, Paragraph("1. Values extracted from your report", h2),
             Paragraph("Taken directly from the report text. Where the report printed no reference "
                       "range, a generic default is shown and marked as such.", small), Spacer(1, 4)]

    header = ["Parameter", "Value", "Unit", "Reference range", "Range source", "Status"]
    data = [[Paragraph(f"<b>{h}</b>", cell) for h in header]]
    for p in params:
        sc = STATUS_COLOR.get(p["status"], "#4A5568")
        data.append([
            Paragraph(_safe(p["name"]), cell), Paragraph(f"{p['value']:g}", cell),
            Paragraph(_safe(p.get("unit") or ""), cell),
            Paragraph(_safe(range_text(p) if p.get("range_source") != "none" else "not available"), cell),
            Paragraph(_safe(RANGE_SOURCE_LABEL.get(p.get("range_source"), "-")), cell),
            Paragraph(f'<font color="{sc}"><b>{_safe(p["status"])}</b></font>', cell),
        ])
    widths = [doc.width * f for f in (0.24, 0.12, 0.15, 0.19, 0.18, 0.12)]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6F2F4")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C7CC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FBFC")]),
    ]))
    flow.append(table)

    flow.append(Paragraph("2. AI-generated explanation", h2))
    source = report.get("summary_source") or "unknown"
    flow.append(Paragraph(
        f"Generated by: {_safe(source)}. This section is <b>not part of the original report</b>, "
        "may contain mistakes, and is not medical advice.", small))
    flow.append(Spacer(1, 3))
    flow += _md_to_paragraphs(report.get("summary") or "No explanation was generated.", body, h3)

    flow += [Spacer(1, 10), Paragraph("Reminder", h3), Paragraph(_safe(DISCLAIMER), small)]
    doc.build(flow)
    return buf.getvalue()
