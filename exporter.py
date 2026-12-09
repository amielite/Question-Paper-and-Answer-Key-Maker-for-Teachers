"""Printable question paper and answer key as PDF (ReportLab)."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SECTIONS = [("mcq", "Section A: Multiple Choice Questions"),
            ("short", "Section B: Short Answer Questions"),
            ("long", "Section C: Long Answer Questions")]


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontSize=17, spaceAfter=2),
        "sub": ParagraphStyle("s", parent=ss["Normal"], alignment=TA_CENTER, fontSize=11, leading=15),
        "sec": ParagraphStyle("sec", parent=ss["Heading3"], spaceBefore=12, spaceAfter=6),
        "q": ParagraphStyle("q", parent=ss["Normal"], fontSize=11, leading=15),
        "opt": ParagraphStyle("o", parent=ss["Normal"], fontSize=10.5, leading=14, leftIndent=22),
        "ans": ParagraphStyle("a", parent=ss["Normal"], fontSize=10.5, leading=14, leftIndent=22,
                              textColor=colors.HexColor("#14532d")),
        "note": ParagraphStyle("n", parent=ss["Normal"], fontSize=9.5, leading=13),
    }


def _header(meta, st, key=False):
    total = meta["total_marks"]
    title = (meta.get("school") or "").strip()
    out = []
    if title:
        out.append(Paragraph(escape(title), st["title"]))
    exam = escape(meta.get("exam") or "Examination") + (" (ANSWER KEY)" if key else "")
    out.append(Paragraph(exam, st["sub"]))
    out.append(Paragraph(f"Subject: {escape(meta.get('subject') or '-')}", st["sub"]))
    grid = Table([[f"Time: {meta.get('duration', 60)} minutes", f"Maximum Marks: {total}"]],
                 colWidths=[85 * mm, 85 * mm])
    grid.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 11), ("ALIGN", (0, 0), (0, 0), "LEFT"),
                              ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    out += [Spacer(1, 6), grid, HRFlowable(width="100%", thickness=1, color=colors.black, spaceBefore=4)]
    if not key:
        out += [Spacer(1, 4), Paragraph("<b>Instructions:</b> Answer all questions. Marks are shown in brackets.",
                                        st["note"])]
    return out


def _build(meta, questions, key):
    st = _styles()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm, title=meta.get("exam", "Exam"))
    flow = _header(meta, st, key)
    n = 0
    for t, heading in SECTIONS:
        group = [q for q in questions if q["type"] == t]
        if not group:
            continue
        sec_marks = sum(q["marks"] for q in group)
        flow.append(Paragraph(f"{heading} [{sec_marks} marks]", st["sec"]))
        for q in group:
            n += 1
            flow.append(Paragraph(f"<b>Q{n}.</b> {escape(q['question'])} <b>[{q['marks']}]</b>", st["q"]))
            if t == "mcq":
                for i, o in enumerate(q["options"]):
                    flow.append(Paragraph(f"({'ABCD'[i]}) {escape(o)}", st["opt"]))
            if key:
                if t == "mcq":
                    idx = "ABCD".index(q["answer"]) if q["answer"] in "ABCD" else 0
                    txt = f"<b>Answer: ({q['answer']})</b> {escape(q['options'][idx])}"
                else:
                    txt = f"<b>Model answer:</b> {escape(q['answer'])}"
                flow.append(Paragraph(txt, st["ans"]))
            flow.append(Spacer(1, 8))
    doc.build(flow)
    return buf.getvalue()


def paper_pdf(meta, questions) -> bytes:
    return _build(meta, questions, key=False)


def answer_key_pdf(meta, questions) -> bytes:
    return _build(meta, questions, key=True)
