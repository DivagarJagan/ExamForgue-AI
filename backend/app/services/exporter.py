import csv
import io
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from docx import Document as DocxDocument
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import get_settings
from app.database import get_db_connection
from app.services.text_utils import is_or_followup, parse_choice_group

MIME_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "json": "application/json",
    "csv": "text/csv",
}


_TYPE_PREFIX_RE = re.compile(
    r"^\s*(?:case\s*study|short\s*answer|long\s*answer|essay|descriptive|mcq|objective)"
    r"(?:\s*\([^)]*\))?\s*[:\-–—]\s*",
    re.IGNORECASE,
)


def _clean_prompt_text(prompt: str) -> str:
    return _TYPE_PREFIX_RE.sub("", prompt.strip())


def _fetch_paper_bundle(paper_id: str) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    with get_db_connection() as conn:
        paper_row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        if not paper_row:
            raise ValueError(f"Paper '{paper_id}' not found.")
        q_rows = conn.execute(
            "SELECT * FROM paper_questions WHERE paper_id = ? ORDER BY order_index ASC",
            (paper_id,),
        ).fetchall()
    cleaned_questions: List[Dict[str, Any]] = []
    for r in q_rows:
        item = dict(r)
        item["prompt"] = _clean_prompt_text(item["prompt"])
        cleaned_questions.append(item)
    return dict(paper_row), cleaned_questions


def _split_institution_lines(header: str) -> List[str]:
    parts = [p.strip() for p in header.replace("·", "\n").replace("|", "\n").splitlines()]
    return [p for p in parts if p]


def _format_duration_label(minutes: int) -> str:
    hrs = minutes // 60
    rem = minutes % 60
    if hrs and rem:
        return f"{hrs} hr {rem} min"
    if hrs:
        return f"{hrs} Hour{'s' if hrs > 1 else ''}"
    return f"{minutes} Minutes"


def _remove_docx_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        edge = OxmlElement(f"w:{side}")
        edge.set(qn("w:val"), "none")
        borders.append(edge)
    tbl_pr.append(borders)


def _render_pdf(
    path: Path,
    paper: Dict[str, Any],
    questions: List[Dict[str, Any]],
    header: str,
) -> None:
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    usable_width = doc.width
    styles = getSampleStyleSheet()

    inst_name_style = ParagraphStyle(
        "InstName",
        parent=styles["Heading1"],
        fontName="Times-Bold",
        fontSize=15,
        leading=18,
        alignment=1,
        spaceAfter=2,
    )
    inst_detail_style = ParagraphStyle(
        "InstDetail",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=10,
        leading=13,
        alignment=1,
        textColor=colors.HexColor("#27272A"),
        spaceAfter=2,
    )
    paper_title_style = ParagraphStyle(
        "PaperTitle",
        parent=styles["Heading2"],
        fontName="Times-Bold",
        fontSize=12.5,
        leading=16,
        alignment=1,
        spaceBefore=6,
        spaceAfter=8,
    )
    meta_left_style = ParagraphStyle(
        "MetaLeft",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=10,
        leading=14,
        alignment=0,
    )
    meta_right_style = ParagraphStyle(
        "MetaRight",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=10,
        leading=14,
        alignment=2,
    )
    section_style = ParagraphStyle(
        "SectionCentered",
        parent=styles["Heading3"],
        fontName="Times-Bold",
        fontSize=11.5,
        leading=15,
        alignment=1,
        spaceBefore=14,
        spaceAfter=6,
    )
    q_num_style = ParagraphStyle(
        "QNum",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=10.5,
        leading=14,
        alignment=0,
    )
    q_text_style = ParagraphStyle(
        "QText",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=10.5,
        leading=14,
        alignment=4,  # justified
    )
    q_marks_style = ParagraphStyle(
        "QMarks",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=10.5,
        leading=14,
        alignment=2,
    )
    or_style = ParagraphStyle(
        "OrDivider",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=9.5,
        leading=12,
        alignment=1,
        spaceBefore=2,
        spaceAfter=2,
    )
    opt_style = ParagraphStyle(
        "OptionStyle",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=9.5,
        leading=13,
        leftIndent=14,
    )

    story: List[Any] = []

    # 1. Centered institution name & details
    header_lines = _split_institution_lines(header)
    if header_lines:
        story.append(Paragraph(header_lines[0], inst_name_style))
        for detail in header_lines[1:]:
            story.append(Paragraph(detail, inst_detail_style))
    story.append(Paragraph(paper["title"], paper_title_style))

    # 2. Two-column exam metadata (Left: Date & Time | Right: Total Marks & Course)
    meta_table = Table(
        [
            [
                Paragraph(f"Date: {paper['exam_date']}", meta_left_style),
                Paragraph(f"Max. Marks: {paper['total_marks']}", meta_right_style),
            ],
            [
                Paragraph(f"Time: {_format_duration_label(int(paper['duration_minutes']))}", meta_left_style),
                Paragraph(f"Course Code: {paper['course_code']}", meta_right_style),
            ],
        ],
        colWidths=[usable_width * 0.5, usable_width * 0.5],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#18181B")))

    # 3. Centered section headings + right-aligned marks column (NO general instructions, answer key, references, or matrix)
    col_num = 0.55 * inch
    col_marks = 0.65 * inch
    col_body = usable_width - col_num - col_marks

    current_section = None
    prev_number = ""
    pending_section_heading: Optional[Paragraph] = None
    for q in questions:
        if q["section_label"] != current_section:
            current_section = q["section_label"]
            prev_number = ""
            pending_section_heading = Paragraph(current_section.upper(), section_style)

        body_html = q["prompt"]
        if q["options_json"]:
            opts = json.loads(q["options_json"])
            opt_block = "<br/>".join(f"&nbsp;&nbsp;{o}" for o in opts)
            body_html = f"{body_html}<br/>{opt_block}"

        row_tbl = Table(
            [
                [
                    Paragraph(f"{q['number']}.", q_num_style),
                    Paragraph(body_html, q_text_style),
                    Paragraph(f"({q['marks']})", q_marks_style),
                ]
            ],
            colWidths=[col_num, col_body, col_marks],
        )
        row_tbl.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 2),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        if pending_section_heading is not None:
            story.append(KeepTogether([pending_section_heading, row_tbl]))
            pending_section_heading = None
        elif is_or_followup(prev_number, q["number"]):
            story.append(KeepTogether([Paragraph("(OR)", or_style), row_tbl]))
        else:
            story.append(row_tbl)
        prev_number = q["number"]

    doc.build(story)


def _render_docx(
    path: Path,
    paper: Dict[str, Any],
    questions: List[Dict[str, Any]],
    header: str,
) -> None:
    doc = DocxDocument()

    # Margins
    for section in doc.sections:
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.7)
        section.right_margin = Inches(0.7)

    # 1. Centered institution name & details
    header_lines = _split_institution_lines(header)
    for idx, line in enumerate(header_lines):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(line)
        run.font.name = "Times New Roman"
        if idx == 0:
            run.bold = True
            run.font.size = Pt(15)
        else:
            run.font.size = Pt(10)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(6)
    title.paragraph_format.space_after = Pt(8)
    t_run = title.add_run(paper["title"])
    t_run.bold = True
    t_run.font.name = "Times New Roman"
    t_run.font.size = Pt(12.5)

    # 2. Two-column exam metadata (Left: Date & Time | Right: Max Marks & Course Code)
    meta_tbl = doc.add_table(rows=2, cols=2)
    meta_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_tbl.autofit = False
    _remove_docx_table_borders(meta_tbl)

    meta_data = [
        (f"Date: {paper['exam_date']}", f"Max. Marks: {paper['total_marks']}"),
        (
            f"Time: {_format_duration_label(int(paper['duration_minutes']))}",
            f"Course Code: {paper['course_code']}",
        ),
    ]
    for r_idx, (left_txt, right_txt) in enumerate(meta_data):
        left_cell = meta_tbl.rows[r_idx].cells[0]
        right_cell = meta_tbl.rows[r_idx].cells[1]
        left_cell.width = Inches(3.55)
        right_cell.width = Inches(3.55)

        pl = left_cell.paragraphs[0]
        pl.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pl.paragraph_format.space_after = Pt(2)
        rl = pl.add_run(left_txt)
        rl.bold = True
        rl.font.name = "Times New Roman"
        rl.font.size = Pt(10)

        pr = right_cell.paragraphs[0]
        pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pr.paragraph_format.space_after = Pt(2)
        rr = pr.add_run(right_txt)
        rr.bold = True
        rr.font.name = "Times New Roman"
        rr.font.size = Pt(10)

    # Divider line under header
    rule = doc.add_paragraph()
    rule.paragraph_format.space_before = Pt(4)
    rule.paragraph_format.space_after = Pt(6)
    p_pr = rule._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "10")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "18181B")
    p_bdr.append(bottom)
    p_pr.append(p_bdr)

    # 3. Centered section headings + orderly 3-column table for right-aligned marks
    current_section = None
    prev_number = ""
    for q in questions:
        if q["section_label"] != current_section:
            current_section = q["section_label"]
            prev_number = ""
            sec_p = doc.add_paragraph()
            sec_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            sec_p.paragraph_format.space_before = Pt(12)
            sec_p.paragraph_format.space_after = Pt(6)
            sec_p.paragraph_format.keep_with_next = True
            sr = sec_p.add_run(current_section.upper())
            sr.bold = True
            sr.font.name = "Times New Roman"
            sr.font.size = Pt(11.5)
        elif is_or_followup(prev_number, q["number"]):
            or_p = doc.add_paragraph()
            or_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            or_p.paragraph_format.space_before = Pt(2)
            or_p.paragraph_format.space_after = Pt(2)
            orr = or_p.add_run("(OR)")
            orr.bold = True
            orr.font.name = "Times New Roman"
            orr.font.size = Pt(9.5)

        q_tbl = doc.add_table(rows=1, cols=3)
        q_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        q_tbl.autofit = False
        _remove_docx_table_borders(q_tbl)

        c_num, c_body, c_marks = q_tbl.rows[0].cells
        c_num.width = Inches(0.55)
        c_body.width = Inches(5.9)
        c_marks.width = Inches(0.65)

        p_num = c_num.paragraphs[0]
        p_num.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_num.paragraph_format.space_after = Pt(3)
        r_num = p_num.add_run(f"{q['number']}.")
        r_num.bold = True
        r_num.font.name = "Times New Roman"
        r_num.font.size = Pt(10.5)

        p_body = c_body.paragraphs[0]
        p_body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_body.paragraph_format.space_after = Pt(3)
        r_body = p_body.add_run(q["prompt"])
        r_body.font.name = "Times New Roman"
        r_body.font.size = Pt(10.5)

        if q["options_json"]:
            for opt in json.loads(q["options_json"]):
                po = c_body.add_paragraph()
                po.paragraph_format.left_indent = Inches(0.2)
                po.paragraph_format.space_after = Pt(1)
                ro = po.add_run(opt)
                ro.font.name = "Times New Roman"
                ro.font.size = Pt(9.5)

        p_marks = c_marks.paragraphs[0]
        p_marks.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_marks.paragraph_format.space_after = Pt(3)
        r_marks = p_marks.add_run(f"({q['marks']})")
        r_marks.bold = True
        r_marks.font.name = "Times New Roman"
        r_marks.font.size = Pt(10.5)

        prev_number = q["number"]

    doc.save(str(path))


def _render_json(
    path: Path,
    paper: Dict[str, Any],
    questions: List[Dict[str, Any]],
    header: str,
) -> None:
    payload = {
        "institution_header": header,
        "paper": {
            "id": paper["id"],
            "title": paper["title"],
            "course_code": paper["course_code"],
            "exam_date": paper["exam_date"],
            "duration_minutes": paper["duration_minutes"],
            "total_marks": paper["total_marks"],
        },
        "questions": [
            {
                "section": q["section_label"],
                "number": q["number"],
                "choice_group": parse_choice_group(q["number"]),
                "prompt": q["prompt"],
                "marks": int(q["marks"]),
                "options": json.loads(q["options_json"]) if q["options_json"] else None,
            }
            for q in questions
        ],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _render_csv(
    path: Path,
    questions: List[Dict[str, Any]],
) -> None:
    buffer = io.StringIO()
    cols = ["section", "number", "choice_group", "prompt", "marks"]
    writer = csv.DictWriter(buffer, fieldnames=cols)
    writer.writeheader()
    for q in questions:
        writer.writerow(
            {
                "section": q["section_label"],
                "number": q["number"],
                "choice_group": parse_choice_group(q["number"]) or "",
                "prompt": q["prompt"],
                "marks": q["marks"],
            }
        )
    path.write_text(buffer.getvalue(), encoding="utf-8")


def _build_friendly_filename(title: str, course_code: str, fmt: str, exports_dir: Path) -> str:
    """Create a clean filename from subject name and exam title (no random IDs)."""
    raw = (title or course_code or "Question_Paper").strip()
    # Strip leading course code if already repeated in the title
    if course_code and raw.lower().startswith(course_code.lower()):
        stripped = re.sub(r"^[\s\-–—:]+", "", raw[len(course_code) :]).strip()
        if stripped:
            raw = stripped
    raw = raw.replace("&", "and")
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", raw).strip("_")
    base = (cleaned or "Question_Paper")[:80]
    candidate = f"{base}.{fmt}"
    if not (exports_dir / candidate).exists():
        return candidate
    counter = 2
    while (exports_dir / f"{base}_{counter}.{fmt}").exists():
        counter += 1
    return f"{base}_{counter}.{fmt}"


def create_export_bundle(
    paper_id: str,
    fmt: str,
    include_answer_key: bool = False,
    include_blueprint_matrix: bool = False,
    institution_header: Optional[str] = None,
) -> Dict[str, Any]:
    settings = get_settings()
    settings.resolved_exports_dir.mkdir(parents=True, exist_ok=True)
    paper, questions = _fetch_paper_bundle(paper_id)

    export_id = f"exp-{uuid.uuid4().hex[:10]}"
    filename = _build_friendly_filename(
        paper["title"], paper["course_code"], fmt, settings.resolved_exports_dir
    )
    storage_path = settings.resolved_exports_dir / filename
    header = (institution_header or "ExamForge AI — Examination Paper").strip()

    if fmt == "pdf":
        _render_pdf(storage_path, paper, questions, header)
    elif fmt == "docx":
        _render_docx(storage_path, paper, questions, header)
    elif fmt == "json":
        _render_json(storage_path, paper, questions, header)
    elif fmt == "csv":
        _render_csv(storage_path, questions)
    else:
        raise ValueError(f"Unsupported export format: {fmt}")

    size_bytes = storage_path.stat().st_size
    now = datetime.now(timezone.utc).isoformat()

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO exports (
                id, paper_id, paper_title, format, filename, storage_path,
                size_bytes, include_answer_key, include_blueprint_matrix,
                institution_header, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                export_id,
                paper_id,
                paper["title"],
                fmt,
                filename,
                str(storage_path),
                size_bytes,
                0,
                0,
                header,
                now,
            ),
        )
        conn.commit()

    return {
        "id": export_id,
        "paper_id": paper_id,
        "paper_title": paper["title"],
        "format": fmt,
        "filename": filename,
        "size_bytes": size_bytes,
        "include_answer_key": False,
        "include_blueprint_matrix": False,
        "download_url": f"{settings.api_prefix}/export/{export_id}",
        "created_at": now,
    }
