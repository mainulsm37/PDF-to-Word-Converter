#!/usr/bin/env python3
"""Batch convert PDFs to editable DOCX, using quality-checked Bengali OCR when needed."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import fitz
import pytesseract
from docx import Document
from docx.shared import Inches, Pt
from PIL import Image, ImageEnhance, ImageOps
from pytesseract import Output
from pdf2docx import Converter
from math_equations import add_ocr_page
from math_ocr import recognise_math_lines


BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
LETTER_OR_DIGIT_RE = re.compile(r"[\w\u0980-\u09FF]", re.UNICODE)
SUSPICIOUS_RE = re.compile(r"[�Ǩ²�]")
LATIN_RUN_RE = re.compile(r"[A-Za-z]{4,}")


def extract_pdf_text(pdf_path: Path) -> str:
    with fitz.open(pdf_path) as pdf:
        return "\n".join(page.get_text("text") for page in pdf)


def bengali_text_quality(text: str) -> tuple[float, int, int]:
    bengali_count = len(BENGALI_RE.findall(text))
    meaningful_count = len(LETTER_OR_DIGIT_RE.findall(text))
    suspicious_count = len(SUSPICIOUS_RE.findall(text))
    ratio = bengali_count / max(meaningful_count, 1)
    return ratio, bengali_count, suspicious_count


def needs_bengali_ocr(pdf_path: Path) -> tuple[bool, str]:
    text = extract_pdf_text(pdf_path)
    ratio, bengali_count, suspicious_count = bengali_text_quality(text)
    if bengali_count < 40 or (ratio < 0.12 and len(text.strip()) > 100):
        return True, f"PDF text layer has too little Bengali Unicode (ratio={ratio:.2f}, Bengali chars={bengali_count})"
    if suspicious_count >= 3:
        return True, f"PDF text layer contains suspicious legacy/replacement glyphs ({suspicious_count})"
    return False, f"PDF text layer looks usable (Bengali ratio={ratio:.2f})"


def prepare_ocr_image(image: Image.Image) -> Image.Image:
    """Improve faint scans while retaining thin Bengali vowel marks and math strokes."""
    gray = ImageOps.grayscale(image)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    gray = ImageEnhance.Contrast(gray).enhance(1.25)
    # Upscaling helps Tesseract distinguish Bengali matras and small punctuation.
    return gray.resize((gray.width * 2, gray.height * 2), Image.Resampling.LANCZOS)


def ocr_candidate(image: Image.Image, psm: int) -> tuple[str, float, float]:
    config = f"--oem 1 --psm {psm} -c preserve_interword_spaces=1"
    data = pytesseract.image_to_data(image, lang="ben+eng", config=config, output_type=Output.DICT)
    # Rebuild readable lines from the same TSV pass; avoids running Tesseract twice per candidate.
    grouped_lines = {}
    for index, word in enumerate(data.get("text", [])):
        word = word.strip()
        if not word:
            continue
        key = (
            data["page_num"][index], data["block_num"][index],
            data["par_num"][index], data["line_num"][index],
        )
        grouped_lines.setdefault(key, []).append(word)
    text = "\n".join(" ".join(words) for words in grouped_lines.values())
    confidences = []
    for value in data.get("conf", []):
        try:
            confidence = float(value)
            if confidence >= 0:
                confidences.append(confidence)
        except (TypeError, ValueError):
            pass
    mean_confidence = sum(confidences) / len(confidences) if confidences else 0.0

    ratio, bengali_count, suspicious_count = bengali_text_quality(text)
    latin_runs = len(LATIN_RUN_RE.findall(text))
    token_count = max(len(text.split()), 1)
    # Confidence is important, but Bengali recognition must also contribute;
    # otherwise an English-heavy result can incorrectly win on a Bengali page.
    score = (
        mean_confidence * 0.45
        + ratio * 32
        + min(bengali_count, 250) * 0.08
        - suspicious_count * 8
        - (latin_runs / token_count) * 12
    )
    return text, score, mean_confidence


def recognize_page(image: Image.Image) -> tuple[str, int, float]:
    """Compare two layout modes and keep the OCR result with the better text score."""
    enhanced = prepare_ocr_image(image)
    candidates = []
    for candidate_image, psm in ((image, 3), (enhanced, 6)):
        text, score, confidence = ocr_candidate(candidate_image, psm)
        candidates.append((score, text, psm, confidence))
    score, text, psm, confidence = max(candidates, key=lambda item: item[0])
    selected_image = image if psm == 3 else enhanced
    math_lines = recognise_math_lines(selected_image, text.splitlines(), psm)
    return "\n".join(math_lines), psm, confidence


def ocr_to_docx(pdf_path: Path, output_path: Path, dpi: int = 300) -> None:
    """Render each page and write the best Bengali+English OCR result into DOCX."""
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)

    normal = document.styles["Normal"]
    normal.font.name = "Noto Sans Bengali"
    normal.font.size = Pt(10)

    with fitz.open(pdf_path) as pdf:
        total_pages = len(pdf)
        for page_number, page in enumerate(pdf, start=1):
            pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            text, psm, confidence = recognize_page(image)
            if page_number > 1:
                document.add_page_break()
            if text.strip():
                add_ocr_page(document, text.splitlines())
            else:
                document.add_paragraph(f"[পৃষ্ঠা {page_number}: OCR-এ কোনো লেখা পাওয়া যায়নি]")
            print(
                f"  OCR page {page_number}/{total_pages} complete "
                f"(selected PSM {psm}, confidence {confidence:.1f})"
            )

    document.core_properties.title = f"OCR converted: {pdf_path.stem}"
    document.core_properties.subject = "Bengali OCR; proofread mathematical symbols and answers"
    document.save(output_path)


def convert_one(pdf_path: Path, output_dir: Path, force_ocr: bool = False) -> tuple[bool, str]:
    output_path = output_dir / f"{pdf_path.stem}.docx"
    converter = None
    try:
        use_ocr, reason = needs_bengali_ocr(pdf_path)
        if force_ocr:
            use_ocr, reason = True, "OCR explicitly requested"

        if use_ocr:
            if not shutil.which("tesseract"):
                raise RuntimeError(
                    "Bengali OCR দরকার, কিন্তু Tesseract পাওয়া যায়নি। "
                    "Windows-এ Tesseract OCR এবং Bengali (ben) language data ইনস্টল করুন।"
                )
            available = set(pytesseract.get_languages(config=""))
            if "ben" not in available:
                raise RuntimeError("Tesseract-এর Bengali (ben) language data ইনস্টল নেই।")
            print(f"  Method: quality-checked Bengali OCR — {reason}")
            ocr_to_docx(pdf_path, output_path)
            return True, f"OK (Bengali OCR): {pdf_path.name} -> {output_path.name}"

        print(f"  Method: direct layout conversion — {reason}")
        converter = Converter(str(pdf_path))
        converter.convert(str(output_path), start=0, end=None)
        return True, f"OK: {pdf_path.name} -> {output_path.name}"
    except Exception as exc:
        if output_path.exists():
            output_path.unlink()
        return False, f"FAILED: {pdf_path.name}: {exc}"
    finally:
        if converter is not None:
            converter.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert PDFs into editable Word DOCX files.")
    parser.add_argument("--input-dir", default="PDF-Input", help="Folder containing PDF files")
    parser.add_argument("--output-dir", default="Output", help="Folder for DOCX files")
    parser.add_argument("--ocr", action="store_true", help="Force Bengali OCR for every PDF")
    parser.add_argument("pdf", nargs="*", help="Optional individual PDF file paths")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_files = [Path(item) for item in args.pdf] if args.pdf else sorted(input_dir.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found. Add PDFs to: {input_dir.resolve()}")
        return 1

    succeeded = failed = 0
    for pdf_path in pdf_files:
        if not pdf_path.is_file():
            failed += 1
            print(f"FAILED: File not found: {pdf_path}")
            continue
        ok, message = convert_one(pdf_path, output_dir, force_ocr=args.ocr)
        print(message)
        if ok:
            succeeded += 1
        else:
            failed += 1

    print(f"\nFinished. Converted: {succeeded}; Failed: {failed}")
    print(f"Word files: {output_dir.resolve()}")
    return 0 if succeeded and not failed else (0 if succeeded else 1)


if __name__ == "__main__":
    sys.exit(main())
