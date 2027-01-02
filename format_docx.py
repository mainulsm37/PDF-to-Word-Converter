from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Cm, Pt
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SOURCE = Path("Docx_Input")
DEST = Path("Formatted_Output")
FONT = "Noto Serif Bengali"

QUESTION = re.compile(r"^\s*(?:প্রশ্ন\s*)?(?:\d+|[০-৯]+)[.)।ঃ:]?\s*")
OPTION_MARK = re.compile(r"(?<![\w])(?=[কখগঘ]\s*[)）.ঃ:])")
OPTION = re.compile(r"^\s*[কখগঘঙচছজঝঞ]\s*[).ঃ:]\s*")
ANSWER = re.compile(r"^\s*(?:উত্তর|সঠিক উত্তর)\s*[:：]")
EXPLANATION = re.compile(r"^\s*(?:ব্যাখ্যা|সমাধান)\s*[:：]")
EXAM_KEYWORD = re.compile(r"(?:বিসিএস|পরীক্ষা|সাল|প্রশ্নপত্র|নিয়োগ|প্রাথমিক|NTRCA)", re.I)

def find_exam_suffix(text):
    """Return (start, end) for a trailing exam label, including nested parentheses."""
    stripped_end = len(text.rstrip())
    if not stripped_end or text[stripped_end - 1] not in ")]）":
        return None
    pairs = {")": "(", "）": "（"}
    expected = []
    for index in range(stripped_end - 1, -1, -1):
        char = text[index]
        if char in pairs:
            expected.append(pairs[char])
        elif char in "（(":
            if not expected or expected[-1] != char:
                continue
            expected.pop()
            if not expected:
                candidate = text[index:stripped_end]
                if EXAM_KEYWORD.search(candidate):
                    return index, stripped_end
                return None
    return None

def has_math(p):
    return bool(p._p.xpath(".//m:oMath | .//m:oMathPara"))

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
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        rfonts.set(qn(f"w:{key}"), FONT)

def replace_single_run(p, pieces):
    # Only used for plain-text paragraphs; paragraphs containing equations are untouched.
    old = p.runs[0]
    p.clear()
    for text, bold, italic in pieces:
        if not text:
            continue
        run = p.add_run()
        if OPTION.match(text):
            run.add_break(WD_BREAK.LINE)
        run.add_text(text)
        set_run_font(run, size=12 if bold else 11, bold=bold, italic=italic)

def format_paragraph(p):
    text = p.text.strip()
    pf = p.paragraph_format
    pf.space_after = Pt(4)
    pf.line_spacing = 1.18
    pf.keep_together = True

    if not text:
        pf.space_after = Pt(2)
        return

    is_question = bool(QUESTION.match(text)) and not OPTION.match(text)
    is_option = bool(OPTION.match(text))
    is_answer = bool(ANSWER.match(text))
    is_explanation = bool(EXPLANATION.match(text))

    if is_question:
        pf.space_before = Pt(10)
        pf.space_after = Pt(5)
        pf.keep_with_next = True
        # A trailing exam label stays on the same line but is italic, not bold.
        if len(p.runs) == 1 and not has_math(p):
            full = p.runs[0].text
            option_matches = list(OPTION_MARK.finditer(full))
            first_option = option_matches[0].start() if option_matches else len(full)
            question_part = full[:first_option].rstrip()
            pieces = []
            meta = find_exam_suffix(question_part)
            if meta:
                pieces.append((question_part[:meta[0]].rstrip(), True, False))
                pieces.append((question_part[meta[0]:meta[1]], False, True))
            else:
                pieces.append((question_part, True, False))
            if option_matches:
                for i, match in enumerate(option_matches):
                    start = match.start()
                    end = option_matches[i + 1].start() if i + 1 < len(option_matches) else len(full)
                    pieces.append((full[start:end].strip(), False, False))
            replace_single_run(p, pieces)
        else:
            for run in p.runs:
                set_run_font(run, size=12, bold=True, italic=False)
            if p.runs:
                meta = find_exam_suffix(p.text)
                if meta:
                    for run in p.runs:
                        set_run_font(run, size=12, bold=True, italic=False)
                    # Rebuild plain-text question runs so nested exam labels stay italic.
                    if not has_math(p):
                        full_text = p.text
                        p.clear()
                        question_run = p.add_run(full_text[:meta[0]].rstrip())
                        set_run_font(question_run, size=12, bold=True, italic=False)
                        exam_run = p.add_run(" " + full_text[meta[0]:meta[1]])
                        set_run_font(exam_run, size=11, bold=False, italic=True)
    elif is_option:
        pf.left_indent = Cm(0.45)
        pf.space_after = Pt(2)
        for run in p.runs:
            set_run_font(run, size=11, bold=False, italic=False)
    elif is_answer:
        pf.left_indent = Cm(0.45)
        pf.space_before = Pt(4)
        pf.space_after = Pt(3)
        pf.keep_with_next = True
    elif is_explanation:
        pf.left_indent = Cm(0.45)
        pf.space_before = Pt(2)
        pf.space_after = Pt(9)
        pf.keep_together = False

    # Put compact, same-paragraph options on separate visual lines.
    if is_question and len(p.runs) == 1 and not has_math(p):
        run = p.runs[0]
        if OPTION_MARK.search(run.text):
            run.text = OPTION_MARK.sub("\n", run.text)

    # Bold only the answer/explanation label, leaving its content regular.
    if (is_answer or is_explanation) and not has_math(p):
        full = p.text
        label = re.match(r"^\s*(?:উত্তর|সঠিক উত্তর|ব্যাখ্যা|সমাধান)\s*[:：]", full)
        if label:
            p.clear()
            label_run = p.add_run(full[:label.end()])
            set_run_font(label_run, size=11, bold=True, italic=False)
            content_run = p.add_run(full[label.end():])
            set_run_font(content_run, size=11, bold=False, italic=False)
    else:
        for run in p.runs:
            set_run_font(run, size=11)

    # Question and option runs were styled separately above.
    # Do not re-bold every run here: that would incorrectly bold the options.

def walk_paragraphs(container):
    for p in container.paragraphs:
        yield p
    for table in container.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from walk_paragraphs(cell)

def split_inline_options(p):
    """Move inline MCQ options into real, separate Word paragraphs."""
    if has_math(p) or not p.runs:
        return 0
    full = p.text.strip()
    matches = list(OPTION_MARK.finditer(full))
    if len(matches) < 2:
        return 0

    question_text = full[:matches[0].start()].rstrip()
    option_texts = [
        full[m.start():(matches[i + 1].start() if i + 1 < len(matches) else len(full))].strip()
        for i, m in enumerate(matches)
    ]
    if not question_text or not all(OPTION.match(value) for value in option_texts):
        return 0

    # Keep the original paragraph for the question; create actual sibling
    # paragraphs for each option so Word treats them as independent lines.
    p.clear()
    question_run = p.add_run(question_text)
    meta = find_exam_suffix(question_text)
    if meta:
        question_run.text = question_text[:meta[0]].rstrip()
        set_run_font(question_run, size=12, bold=True, italic=False)
        exam_run = p.add_run(" " + question_text[meta[0]:meta[1]])
        set_run_font(exam_run, size=11, bold=False, italic=True)
    else:
        set_run_font(question_run, size=12, bold=True, italic=False)

    anchor = p._p
    for value in option_texts:
        new_p = OxmlElement("w:p")
        anchor.addnext(new_p)
        anchor = new_p
        option_p = __import__("docx.text.paragraph", fromlist=["Paragraph"]).Paragraph(new_p, p._parent)
        option_p.paragraph_format.left_indent = Cm(0.45)
        option_p.paragraph_format.space_after = Pt(2)
        option_p.paragraph_format.line_spacing = 1.18
        option_run = option_p.add_run(value)
        set_run_font(option_run, size=11, bold=False, italic=False)
    return len(option_texts)


def format_docx(source: Path, target: Path):
    doc = Document(source)
    for section in doc.sections:
        section.top_margin = Cm(1.8)
        section.bottom_margin = Cm(1.8)
        section.left_margin = Cm(2.0)
        section.right_margin = Cm(2.0)

    count = 0
    original_paragraphs = list(walk_paragraphs(doc))
    for p in original_paragraphs:
        split_inline_options(p)
    for p in walk_paragraphs(doc):
        format_paragraph(p)
        count += 1

    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target)
    check = Document(target)
    equation_count = len(check.element.xpath(".//m:oMath | .//m:oMathPara"))
    return count, equation_count, len(doc.sections)


def validate_formatter():
    doc = Document()
    question = doc.add_paragraph(
        "৮৭৯. বাংলাদেশের একটি জীবন্ত জীবাশ্মের নাম—(১৭তম বিসিএস)"
        "ক) রাজ কাঁকড়া খ) গন্ডার গ) পিপীলিকাভুক্ত ম্যানিস ঘ) স্লো লোরিস"
    )
    assert split_inline_options(question) == 4, "Inline options were not split into four Word paragraphs."
    format_paragraph(question)
    option_paragraphs = doc.paragraphs[1:]
    assert len(option_paragraphs) == 4, "Each option must be a separate Word paragraph."
    assert all(OPTION.match(p.text) and len(p.runs) == 1 for p in option_paragraphs)
    assert all(p.runs[0].bold is False for p in option_paragraphs), "Options must be regular weight."
    assert any(run.text.strip() == "(১৭তম বিসিএস)" and run.italic and not run.bold for run in question.runs)
    assert any(run.text.strip().startswith("৮৭৯.") and run.bold for run in question.runs)

    nested = doc.add_paragraph("২. বাংলাদেশের প্রাচীনতম জনপদ কোনটি? (৪৮তম বিশেষ (স্বাস্থ্য) বিসিএস)")
    format_paragraph(nested)
    assert any("৪৮তম বিশেষ (স্বাস্থ্য) বিসিএস" in run.text and run.italic and not run.bold for run in nested.runs), "Nested exam label must be italic."
    assert [p.text for p in option_paragraphs] == [
        "ক) রাজ কাঁকড়া", "খ) গন্ডার",
        "গ) পিপীলিকাভুক্ত ম্যানিস", "ঘ) স্লো লোরিস"
    ], "Option text/order changed during splitting."

    answer = doc.add_paragraph("উত্তর: খ")
    format_paragraph(answer)
    assert answer.runs[0].text.strip() == "উত্তর:" and answer.runs[0].bold
    assert answer.runs[-1].text.strip() == "খ" and answer.runs[-1].bold is False

    explanation = doc.add_paragraph("ব্যাখ্যা: নির্বাণ বৌদ্ধধর্মের ধারণা।")
    format_paragraph(explanation)
    assert explanation.runs[0].text.strip() == "ব্যাখ্যা:" and explanation.runs[0].bold
    assert explanation.runs[-1].bold is False

    standalone = doc.add_paragraph("ক) হিন্দুধর্ম")
    standalone.runs[0].bold = True
    format_paragraph(standalone)
    assert standalone.runs[0].bold is False
    print("Formatter regression checks passed.")

def main():
    validate_formatter()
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
