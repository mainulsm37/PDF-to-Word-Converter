from __future__ import annotations

import re
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from docx.oxml.ns import qn

SOURCE = Path("Docx_Input")
DEST = Path("Formatted_Output")
FONT = "Noto Serif Bengali"  # Consistent Bengali MCQ typography

QUESTION = re.compile(r"^\s*(?:প্রশ্ন\s*)?(?:\d+|[০-৯]+)[.)।ঃ:]?\s*")
OPTION = re.compile(r"^\s*[কখগঘঙচছজঝঞ]\s*[).ঃ:]\s*")
ANSWER = re.compile(r"^\s*(?:উত্তর|সঠিক উত্তর)\s*[:：]")
EXPLANATION = re.compile(r"^\s*(?:ব্যাখ্যা|সমাধান)\s*[:：]")
META = re.compile(r"^\s*[\(\（].*(?:বিসিএস|পরীক্ষা|সাল|প্রশ্নপত্র|নিয়োগ|প্রাথমিক|NTRCA).*[\)\）]\s*$", re.I)

def paragraph_text(p):
    return "".join(p.iter_inner_content_text()) if hasattr(p, "iter_inner_content_text") else p.text

def set_run_font(run, *, size=11, bold=None, italic=None):
    run.font.name = FONT
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        from docx.oxml import OxmlElement
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        rfonts.set(qn(f"w:{key}"), FONT)

def format_paragraph(p):
    text = p.text.strip()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.18
    p.paragraph_format.keep_together = True

    if not text:
        p.paragraph_format.space_after = Pt(2)
        return

    is_question = bool(QUESTION.match(text)) and not OPTION.match(text)
    is_option = bool(OPTION.match(text))
    is_answer = bool(ANSWER.match(text))
    is_explanation = bool(EXPLANATION.match(text))
    is_meta = bool(META.match(text))

    if is_question:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.keep_with_next = True
    elif is_meta:
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.keep_with_next = True
    elif is_option:
        p.paragraph_format.left_indent = Cm(0.45)
        p.paragraph_format.space_after = Pt(2)
    elif is_answer:
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(3)
    elif is_explanation:
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(9)

    for run in p.runs:
        if is_question:
            set_run_font(run, size=12, bold=True)
        elif is_meta:
            set_run_font(run, size=10, italic=True)
        elif is_answer:
            set_run_font(run, size=11, bold=True if run.text.strip().startswith(("উত্তর", "সঠিক উত্তর")) else None)
        elif is_explanation:
            set_run_font(run, size=11, bold=True if run.text.strip().startswith(("ব্যাখ্যা", "সমাধান")) else None)
        else:
            set_run_font(run, size=11)

def walk_paragraphs(container):
    for p in container.paragraphs:
        yield p
    for table in container.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from walk_paragraphs(cell)

def format_docx(source: Path, target: Path):
    doc = Document(source)
    section_count = 0
    for section in doc.sections:
        section.top_margin = Cm(1.8)
        section.bottom_margin = Cm(1.8)
        section.left_margin = Cm(2.0)
        section.right_margin = Cm(2.0)
        section_count += 1

    count = 0
    for p in walk_paragraphs(doc):
        format_paragraph(p)
        count += 1

    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target)
    # Reopen to verify package integrity and retain native equation nodes.
    check = Document(target)
    equation_count = len(check.element.xpath(".//m:oMath | .//m:oMathPara"))
    return count, equation_count, section_count

def main():
    files = sorted(SOURCE.rglob("*.docx"))
    if not files:
        raise SystemExit("No DOCX files found in Docx_Input/")
    DEST.mkdir(parents=True, exist_ok=True)
    failures = []
    for source in files:
        relative = source.relative_to(SOURCE)
        target = DEST / relative
        try:
            paragraphs, equations, sections = format_docx(source, target)
            print(f"OK {relative}: paragraphs={paragraphs}, OMML_nodes={equations}, sections={sections}")
        except Exception as exc:
            failures.append((str(relative), repr(exc)))
            print(f"FAILED {relative}: {exc}")
    print(f"Processed {len(files) - len(failures)}/{len(files)} DOCX files.")
    if failures:
        raise SystemExit("Formatting failures: " + "; ".join(f"{name}: {error}" for name, error in failures))

if __name__ == "__main__":
    main()
