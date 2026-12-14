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


def split_markdown_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_markdown_table_separator(line: str) -> bool:
    cells = split_markdown_table_row(line)
    return bool(cells) and all(
        set(cell.replace(":", "").strip()) <= {"-"}
        for cell in cells
    )


def markdown_table_rows(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    index = start
    while index < len(lines) and lines[index].startswith("|"):
        line = lines[index]
        if not is_markdown_table_separator(line):
            rows.append(split_markdown_table_row(line))
        index += 1
    return rows, index


def add_docx_markdown(document: Document, lines: list[str]) -> None:
    in_code = False
    code_lines: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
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
            index += 1
            continue
        if in_code:
            code_lines.append(line)
            index += 1
            continue
        if not line.strip():
            index += 1
            continue
        if line.startswith("|"):
            rows, index = markdown_table_rows(lines, index)
            if rows:
                table = document.add_table(rows=len(rows), cols=len(rows[0]))
                table.style = "Table Grid"
                for row_index, row in enumerate(rows):
                    for column_index, cell_text in enumerate(row):
                        table.cell(row_index, column_index).text = clean_markdown(
                            cell_text
                        )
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
        index += 1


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
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            if in_code:
                story.append(Preformatted("\n".join(code_lines), styles["Code"]))
                story.append(Spacer(1, 4))
                code_lines = []
                in_code = False
            else:
                in_code = True
            index += 1
            continue
        if in_code:
            code_lines.append(line)
            index += 1
            continue
        if not line.strip():
            index += 1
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
            rows, index = markdown_table_rows(lines, index)
            if rows:
                table = Table(
                    [[clean_markdown(cell) for cell in row] for row in rows],
                    repeatRows=1,
                    hAlign="LEFT",
                )
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                            ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 4),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                            ("TOPPADDING", (0, 0), (-1, -1), 3),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                        ]
                    )
                )
                story.append(table)
                story.append(Spacer(1, 6))
            continue
        elif line.startswith("---"):
            index += 1
            continue
        else:
            story.append(Paragraph(clean_markdown(line), body_style))
        index += 1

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
