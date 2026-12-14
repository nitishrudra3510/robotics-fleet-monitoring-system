from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Inches, Pt
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.lib import colors


ASSESSMENT_DIR = Path(__file__).resolve().parent
MARKDOWN_PATH = ASSESSMENT_DIR / "Robotics_Support_Specialist_Assessment.md"
DOCX_PATH = ASSESSMENT_DIR / "Robotics_Support_Specialist_Assessment.docx"
PDF_PATH = ASSESSMENT_DIR / "Robotics_Support_Specialist_Assessment.pdf"


def clean_markdown(line: str) -> str:
    line = line.strip()
    for marker in ("**", "`"):
        line = line.replace(marker, "")
    return line


def add_docx_markdown(document: Document, lines: list[str]) -> None:
    in_code = False
    code_lines: list[str] = []
    for line in lines:
        if line.startswith("```"):
            if in_code:
                paragraph = document.add_paragraph()
                run = paragraph.add_run("\n".join(code_lines))
                run.font.name = "Consolas"
                run.font.size = Pt(9)
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not line.strip():
            continue
        if line.startswith("# "):
            document.add_heading(clean_markdown(line), level=1)
        elif line.startswith("## "):
            document.add_heading(clean_markdown(line), level=2)
        elif line.startswith("### "):
            document.add_heading(clean_markdown(line), level=3)
        elif line.startswith("- "):
            document.add_paragraph(clean_markdown(line[2:]), style="List Bullet")
        elif line.startswith("> "):
            paragraph = document.add_paragraph()
            run = paragraph.add_run(clean_markdown(line[2:]))
            run.italic = True
        else:
            document.add_paragraph(clean_markdown(line))


def build_docx() -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)
    add_docx_markdown(document, MARKDOWN_PATH.read_text(encoding="utf-8").splitlines())
    document.save(DOCX_PATH)


def build_pdf() -> None:
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AssessmentTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=12,
    )
    h1_style = ParagraphStyle(
        "AssessmentH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=12,
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "AssessmentH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#334155"),
        spaceBefore=9,
        spaceAfter=5,
    )
    body_style = styles["BodyText"]
    body_style.fontName = "Helvetica"
    body_style.fontSize = 9.5
    body_style.leading = 13

    story = []
    in_code = False
    code_lines: list[str] = []
    lines = MARKDOWN_PATH.read_text(encoding="utf-8").splitlines()
    for line in lines:
        if line.startswith("```"):
            if in_code:
                story.append(Preformatted("\n".join(code_lines), styles["Code"]))
                story.append(Spacer(1, 4))
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not line.strip():
            continue
        if line.startswith("# "):
            story.append(Paragraph(clean_markdown(line), title_style))
        elif line.startswith("## "):
            story.append(Paragraph(clean_markdown(line), h1_style))
        elif line.startswith("### "):
            story.append(Paragraph(clean_markdown(line), h2_style))
        elif line.startswith("- "):
            story.append(Paragraph("• " + clean_markdown(line[2:]), body_style))
        elif line.startswith("> "):
            quote = clean_markdown(line[2:])
            story.append(Paragraph(f"<i>{quote}</i>", body_style))
        elif line.startswith("|"):
            continue
        elif line.startswith("---"):
            continue
        else:
            story.append(Paragraph(clean_markdown(line), body_style))

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Robotics Support Specialist Assessment",
    )
    doc.build(story)


if __name__ == "__main__":
    build_docx()
    build_pdf()
    print(DOCX_PATH)
    print(PDF_PATH)
