from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem


def render_pdf(text: str, path: str):
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=18, spaceAfter=4, alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=3)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.5, leading=12.5)
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm)
    flow, bullets = [], []

    def flush():
        nonlocal bullets
        if bullets:
            flow.append(ListFlowable([ListItem(Paragraph(escape(b), body)) for b in bullets],
                                     bulletType="bullet", leftIndent=12, bulletFontSize=7))
            bullets = []

    for raw in text.split("\n"):
        ln = raw.rstrip()
        if ln.startswith("- ") or ln.startswith("* "):
            bullets.append(ln[2:])
            continue
        flush()
        if ln.startswith("# "):
            flow.append(Paragraph(escape(ln[2:]), h1))
        elif ln.startswith("## "):
            flow.append(Paragraph(escape(ln[3:]), h2))
        elif ln.strip():
            flow.append(Paragraph(escape(ln.replace("**", "")), body))
        else:
            flow.append(Spacer(1, 3))
    flush()
    doc.build(flow or [Paragraph("(empty)", body)])
    return path
