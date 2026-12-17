"""Professional radiology-style PDF report (ReportLab Platypus)."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

import config

PRIMARY = colors.HexColor("#0E7490")
PRIMARY_LIGHT = colors.HexColor("#E6F4F7")
DANGER = colors.HexColor("#DC2626")
OK = colors.HexColor("#059669")
WARN = colors.HexColor("#D97706")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")

URGENCY_COLORS = {"routine": OK, "priority": WARN, "urgent": DANGER}


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=ss["Title"], fontSize=17, textColor=PRIMARY, spaceAfter=2, alignment=0),
        "sub": ParagraphStyle("sub", parent=ss["Normal"], fontSize=8.5, textColor=MUTED),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, textColor=PRIMARY, spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle("body", parent=ss["Normal"], fontSize=9.8, leading=14),
        "small": ParagraphStyle("small", parent=ss["Normal"], fontSize=7.8, leading=10, textColor=MUTED),
        "cell": ParagraphStyle("cell", parent=ss["Normal"], fontSize=9, leading=11.5),
        "cellb": ParagraphStyle("cellb", parent=ss["Normal"], fontSize=9, leading=11.5, fontName="Helvetica-Bold"),
        "caption": ParagraphStyle("caption", parent=ss["Normal"], fontSize=8, textColor=MUTED, alignment=TA_CENTER),
        "verdict": ParagraphStyle("verdict", parent=ss["Normal"], fontSize=12, fontName="Helvetica-Bold", textColor=colors.white),
    }


def _esc(text) -> str:
    return (str(text or "-").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _img(path: Path, max_w: float, max_h: float) -> Image:
    im = Image(str(path))
    ratio = min(max_w / im.imageWidth, max_h / im.imageHeight)
    im.drawWidth, im.drawHeight = im.imageWidth * ratio, im.imageHeight * ratio
    return im


def _header_footer(study):
    def draw(canvas, doc):
        w, h = A4
        canvas.saveState()
        canvas.setFillColor(PRIMARY)
        canvas.rect(0, h - 9 * mm, w, 9 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(15 * mm, h - 6 * mm, config.INSTITUTION_NAME)
        canvas.drawRightString(w - 15 * mm, h - 6 * mm, f"Study ID: {study['id']}")
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(15 * mm, 10 * mm, "AI-generated decision-support report - must be reviewed and validated by a qualified physician.")
        canvas.drawRightString(w - 15 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()
    return draw


def build_pdf(study: dict, study_dir: Path, out_path: Path) -> None:
    st = _styles()
    p = study["patient"]
    dets = study["detections"]
    rep = study["report"]
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Fracture report - {p.get('name')}", author=config.INSTITUTION_NAME)
    usable = A4[0] - 30 * mm
    story = []

    # ---- Title ---------------------------------------------------------
    story += [
        Paragraph("Musculoskeletal Radiograph Report", st["title"]),
        Paragraph(f"{_esc(config.INSTITUTION_ADDRESS)} &nbsp;|&nbsp; AI fracture detection", st["sub"]),
        Spacer(1, 6),
    ]

    # ---- Patient / exam table -----------------------------------------
    rows = [
        ["Patient name", p.get("name"), "Patient ID", p.get("patient_id")],
        ["Age / Sex", f"{p.get('age') or '-'} / {p.get('sex') or '-'}", "Exam date", study["created_display"]],
        ["Body region", p.get("body_part"), "Referring physician", p.get("physician")],
        ["Clinical history", p.get("clinical_notes"), "", ""],
    ]
    data = [[Paragraph(_esc(c), st["cellb"] if i % 2 == 0 else st["cell"]) for i, c in enumerate(r)] for r in rows]
    t = Table(data, colWidths=[28 * mm, usable / 2 - 28 * mm, 34 * mm, usable / 2 - 34 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), PRIMARY_LIGHT),
        ("BACKGROUND", (2, 0), (2, -2), PRIMARY_LIGHT),
        ("SPAN", (1, 3), (3, 3)),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [t, Spacer(1, 8)]

    # ---- Verdict banner -----------------------------------------------
    positive = len(dets) > 0
    urgency = rep["urgency"]
    verdict = (f"RESULT: {len(dets)} SUSPECTED FRACTURE SITE(S) DETECTED" if positive
               else "RESULT: NO FRACTURE DETECTED")
    vt = Table([[Paragraph(verdict, st["verdict"]),
                 Paragraph(f"Priority: {urgency.upper()}", st["verdict"])]],
               colWidths=[usable * 0.7, usable * 0.3])
    vt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), DANGER if positive else OK),
        ("BACKGROUND", (1, 0), (1, 0), URGENCY_COLORS.get(urgency, MUTED)),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [vt, Spacer(1, 6)]

    # ---- Summary for the treating physician -----------------------------
    summary = [Paragraph("<b>Summary for the treating physician</b>", st["cell"]), Spacer(1, 3),
               Paragraph(_esc(rep.get("summary")), st["body"])]
    so = study.get("second_opinion")
    if so:
        agree = "agrees with" if so.get("agrees") else "DISAGREES with"
        summary += [Spacer(1, 4), Paragraph(
            f"<b>Second opinion</b> ({_esc(so['model'])}): {_esc(so['label'])}, fracture probability "
            f"{so['fracture_probability'] * 100:.1f}% - {agree} the detector.", st["cell"])]
    if rep.get("body_part_identified"):
        summary += [Spacer(1, 2), Paragraph(f"<b>Region identified on image:</b> {_esc(rep['body_part_identified'])}", st["cell"])]
    box = Table([[summary]], colWidths=[usable])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PRIMARY_LIGHT),
        ("LINEBEFORE", (0, 0), (0, -1), 3, PRIMARY),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [box, Spacer(1, 4)]

    # ---- Images: original vs annotated -------------------------------
    img_w, img_h = usable / 2 - 4 * mm, 85 * mm
    imgs = Table(
        [[_img(study_dir / "original.jpg", img_w, img_h), _img(study_dir / "annotated.jpg", img_w, img_h)],
         [Paragraph("Original radiograph", st["caption"]), Paragraph("AI analysis (enhanced, fracture sites marked)", st["caption"])]],
        colWidths=[usable / 2, usable / 2])
    imgs.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TOPPADDING", (0, 0), (-1, 0), 4), ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
    ]))
    story += [Paragraph("Images", st["h2"]), imgs]

    # ---- Detection table ----------------------------------------------
    story.append(Paragraph("Detected findings", st["h2"]))
    if positive:
        anat = {int(x.get("id", 0)): x for x in rep.get("sites", []) if isinstance(x, dict)}
        head = ["#", "Classification", "Confidence", "Location", "Zoom"]
        rows = [[Paragraph(h, st["cellb"]) for h in head]]
        for d in dets:
            crop = study_dir / f"finding_{d['id']}.jpg"
            rows.append([
                Paragraph(str(d["id"]), st["cell"]),
                Paragraph(_esc(d["label"]), st["cell"]),
                Paragraph(f"{d['confidence'] * 100:.1f}%", st["cell"]),
                Paragraph(_esc(anat[d["id"]]["anatomical_location"]) + "<br/><font size=7.5 color='#64748B'>"
                          + _esc(anat[d["id"]].get("description", "")) + "</font>" if d["id"] in anat
                          else _esc(d["location"]), st["cell"]),
                _img(crop, 26 * mm, 26 * mm) if crop.exists() else "",
            ])
        dt = Table(rows, colWidths=[10 * mm, 38 * mm, 24 * mm, usable - 104 * mm, 32 * mm], repeatRows=1)
        dt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_LIGHT),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (4, 1), (4, -1), "CENTER"),
        ]))
        story.append(dt)
    else:
        story.append(Paragraph(
            f"No region exceeded the detection threshold of {config.CONF_THRESHOLD * 100:.0f}% confidence.", st["body"]))

    # ---- Narrative ------------------------------------------------------
    story += [
        KeepTogether([Paragraph("Findings", st["h2"]), Paragraph(_esc(rep["findings"]), st["body"])]),
        KeepTogether([Paragraph("Impression", st["h2"]),
                      Paragraph(_esc(rep["impression"]).replace("\n", "<br/>"), st["body"])]),
    ]
    if rep.get("attention_areas"):
        rows = [[Paragraph("Area", st["cellb"]), Paragraph("Why it needs attention", st["cellb"])]]
        rows += [[Paragraph(_esc(a.get("area")), st["cell"]), Paragraph(_esc(a.get("reason")), st["cell"])]
                 for a in rep["attention_areas"]]
        at = Table(rows, colWidths=[usable * 0.35, usable * 0.65])
        at.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#FEF3C7")),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story += [KeepTogether([Paragraph("Areas requiring attention", st["h2"]), at])]

    def bullets(title, items):
        if items:
            story.append(Paragraph(title, st["h2"]))
            story.extend(Paragraph(f"&bull; {_esc(r)}", st["body"]) for r in items)

    bullets("Recommendations for the physician", rep["recommendations"])
    bullets("Suggested further imaging", rep.get("suggested_imaging"))
    bullets("Red flags to check clinically", rep.get("red_flags"))

    # ---- Method + sign-off ---------------------------------------------
    story += [
        Spacer(1, 10),
        Paragraph(
            f"Method: {_esc(study['engine'])}; confidence threshold {config.CONF_THRESHOLD * 100:.0f}%; "
            f"radiograph enhanced with CLAHE contrast equalisation. Narrative: "
            f"{('AI draft by ' + str(study.get('llm_model'))) if study['report_source'] in ('gemini', 'openai') else 'rule-based template'}.",
            st["small"]),
        Spacer(1, 18),
    ]
    sign = Table([["______________________________", "______________________________"],
                  ["Reviewing radiologist (signature)", "Date"]],
                 colWidths=[usable / 2, usable / 2])
    sign.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8.5), ("TEXTCOLOR", (0, 1), (-1, 1), MUTED)]))
    story += [sign, Spacer(1, 8), Paragraph(
        "Disclaimer: this report was produced by an automated AI system for clinical decision support only. "
        "It is not a diagnosis. Small, non-displaced or occult fractures may not be detected. All results must be "
        "confirmed by a qualified healthcare professional.", st["small"])]

    hf = _header_footer(study)
    doc.build(story, onFirstPage=hf, onLaterPages=hf)
