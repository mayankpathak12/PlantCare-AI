"""Build a branded, two-page PDF report from a completed plant scan."""

from html import escape
from io import BytesIO
import uuid


def _readable_class(class_name):
    return class_name.replace("___", " - ").replace("_", " ").strip()


def generate_scan_pdf(result, leaf_image=None, disease_details=None):
    """Return a PDF byte string without importing ReportLab during app startup."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import (
        Image as PDFImage,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle
    )
    from reportlab.graphics.shapes import Drawing, Rect

    forest = colors.HexColor("#17452d")
    emerald = colors.HexColor("#23945a")
    light_green = colors.HexColor("#eaf4ed")
    muted = colors.HexColor("#52665a")
    border = colors.HexColor("#d4e2d7")
    ink = colors.HexColor("#20372a")

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=58,
        bottomMargin=48,
        title="PlantCare AI Plant Health Report",
        author="PlantCare AI"
    )

    base_styles = getSampleStyleSheet()
    brand_style = ParagraphStyle(
        "PlantCareBrand",
        parent=base_styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=forest,
        alignment=TA_LEFT,
        spaceAfter=2
    )
    subtitle_style = ParagraphStyle(
        "PlantCareSubtitle",
        parent=base_styles["Normal"],
        fontSize=11,
        leading=15,
        textColor=muted,
        spaceAfter=10
    )
    section_style = ParagraphStyle(
        "PlantCareSection",
        parent=base_styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=forest,
        spaceBefore=8,
        spaceAfter=6,
        keepWithNext=True
    )
    body_style = ParagraphStyle(
        "PlantCareBody",
        parent=base_styles["BodyText"],
        fontSize=9.5,
        leading=14,
        textColor=ink,
        spaceAfter=5
    )
    table_style = ParagraphStyle(
        "PlantCareTable",
        parent=body_style,
        fontSize=9,
        leading=12,
        spaceAfter=0
    )
    small_style = ParagraphStyle(
        "PlantCareSmall",
        parent=body_style,
        fontSize=8,
        leading=11,
        textColor=muted
    )
    centered_style = ParagraphStyle(
        "PlantCareCentered",
        parent=body_style,
        alignment=TA_CENTER
    )

    def paragraph(value, style=body_style):
        return Paragraph(escape(str(value or "Not available")), style)

    details = disease_details or {}
    class_name = result.get("class", "Unknown")
    readable = _readable_class(class_name)
    crop = details.get("crop", readable.split(" - ", 1)[0])
    disease = details.get("disease", readable.split(" - ")[-1])
    confidence = max(0.0, min(1.0, float(result.get("confidence", 0.0))))
    report_id = result.get("report_id") or f"PC-{uuid.uuid4().hex[:12].upper()}"
    timestamp = result.get("timestamp", "Not available")
    filename = result.get("image_name", "Uploaded plant image")

    confidence_bar = Drawing(250, 18)
    confidence_bar.add(
        Rect(0, 4, 250, 10, fillColor=light_green, strokeColor=border)
    )
    confidence_bar.add(
        Rect(0, 4, 250 * confidence, 10, fillColor=emerald, strokeColor=emerald)
    )

    story = [
        Paragraph("PlantCare AI", brand_style),
        Paragraph("PLANT HEALTH SCREENING REPORT", subtitle_style),
        Paragraph(
            f"<b>Report ID</b> {escape(report_id)}"
            f"&nbsp;&nbsp;&nbsp; <b>Scan time</b> {escape(str(timestamp))}",
            small_style
        ),
        Spacer(1, 12)
    ]

    image_flowable = paragraph(
        "Image preview unavailable.",
        centered_style
    )
    if leaf_image is not None:
        image_buffer = BytesIO()
        leaf_image.convert("RGB").save(image_buffer, format="JPEG", quality=90)
        image_buffer.seek(0)
        image_flowable = PDFImage(
            image_buffer,
            width=2.3 * inch,
            height=2.25 * inch,
            kind="bound"
        )

    summary_rows = [
        [paragraph("DETECTED CROP", small_style), paragraph(crop, table_style)],
        [paragraph("PREDICTED CLASS", small_style), paragraph(disease, table_style)],
        [paragraph("MODEL CONFIDENCE", small_style), paragraph(f"{confidence * 100:.2f}%", table_style)],
        [paragraph("IMAGE FILE", small_style), paragraph(filename, table_style)]
    ]
    summary_table = Table(
        summary_rows,
        colWidths=[1.25 * inch, 2.45 * inch],
        hAlign="LEFT"
    )
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), light_green),
        ("BOX", (0, 0), (-1, -1), 0.6, border),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, border),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8)
    ]))

    scan_layout = Table(
        [[image_flowable, summary_table]],
        colWidths=[2.45 * inch, 3.75 * inch],
        hAlign="LEFT"
    )
    scan_layout.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0)
    ]))
    story.extend([
        scan_layout,
        Spacer(1, 12),
        Paragraph("Confidence indicator", section_style),
        confidence_bar,
        Spacer(1, 9),
        Paragraph("Top 3 model predictions", section_style)
    ])

    prediction_rows = [[
        paragraph("Rank", small_style),
        paragraph("Predicted class", small_style),
        paragraph("Confidence", small_style)
    ]]
    predictions = result.get("top_predictions", [])
    for rank, prediction in enumerate(predictions[:3], start=1):
        prediction_rows.append([
            paragraph(str(rank), table_style),
            paragraph(_readable_class(prediction.get("class", "Unknown")), table_style),
            paragraph(
                f"{float(prediction.get('confidence', 0.0)) * 100:.2f}%",
                table_style
            )
        ])
    if len(prediction_rows) == 1:
        prediction_rows.append([
            paragraph("1", table_style),
            paragraph(readable, table_style),
            paragraph(f"{confidence * 100:.2f}%", table_style)
        ])

    prediction_table = Table(
        prediction_rows,
        colWidths=[0.6 * inch, 4.25 * inch, 1.35 * inch],
        repeatRows=1
    )
    prediction_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), forest),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_green]),
        ("BOX", (0, 0), (-1, -1), 0.6, border),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, border),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
    ]))
    story.extend([
        prediction_table,
        Spacer(1, 13),
        paragraph(
            "This report summarizes an image-based screening result. It is not a "
            "confirmed diagnosis; check the plant directly and consult a qualified "
            "local agricultural adviser before making treatment decisions.",
            small_style
        ),
        PageBreak(),
        Paragraph("Plant Health Guidance", brand_style),
        Paragraph(
            f"{escape(crop)} · {escape(disease)} · Scan {escape(str(timestamp))}",
            subtitle_style
        ),
        Spacer(1, 8)
    ])

    guidance_sections = [
        ("Visible symptoms", details.get("symptoms")),
        ("Possible cause", details.get("cause")),
        ("Treatment guidance", details.get("treatment")),
        ("Prevention and crop care", details.get("prevention"))
    ]
    for heading, content in guidance_sections:
        story.append(Paragraph(escape(heading), section_style))
        story.append(paragraph(content, body_style))

    story.extend([
        Spacer(1, 8),
        Paragraph("Important observations", section_style),
        paragraph(
            "The prediction is based on the submitted image and supported model classes. "
            "Lighting, focus, leaf age, mixed symptoms, and background conditions can "
            "affect the result. Compare the suggested symptoms with the whole plant "
            "and local growing conditions.",
            body_style
        ),
        Spacer(1, 8),
        paragraph(
            "<b>Educational disclaimer:</b> PlantCare AI provides preliminary "
            "screening support only. This report does not replace in-person inspection "
            "or professional agronomic diagnosis. Follow local label and safety "
            "requirements for any crop treatment.",
            small_style
        )
    ])

    def draw_page(canvas: Canvas, doc):
        canvas.saveState()
        page_width, page_height = A4
        canvas.setStrokeColor(border)
        canvas.setLineWidth(0.6)
        canvas.line(42, page_height - 43, page_width - 42, page_height - 43)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(forest)
        canvas.drawString(42, page_height - 34, "PLANTCARE AI  |  PLANT HEALTH")
        canvas.setStrokeColor(border)
        canvas.line(42, 34, page_width - 42, 34)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(muted)
        canvas.drawString(42, 22, "Educational screening report · Verify before treatment")
        canvas.drawRightString(page_width - 42, 22, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    return buffer.getvalue()
