#!/usr/bin/env python3
"""Batch convert PDFs to editable DOCX, using Bengali OCR when PDF text is garbled."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import fitz
import pytesseract
from docx import Document
from docx.shared import Inches
from pdf2docx import Converter
from PIL import Image


BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
LETTER_OR_DIGIT_RE = re.compile(r"[\w\u0980-\u09FF]", re.UNICODE)


def extract_pdf_text(pdf_path: Path) -> str:
    with fitz.open(pdf_path) as pdf:
        return "\n".join(page.get_text("text") for page in pdf)


def bengali_text_quality(text: str) -> tuple[float, int, int]:
    """Return Bengali-character ratio, Bengali count and suspicious-symbol count."""
    bengali_count = len(BENGALI_RE.findall(text))
    meaningful_count = len(LETTER_OR_DIGIT_RE.findall(text))
    suspicious_count = len(re.findall(r"[�Ǩ²�]", text))
    ratio = bengali_count / max(meaningful_count, 1)
    return ratio, bengali_count, suspicious_count


def needs_bengali_ocr(pdf_path: Path) -> tuple[bool, str]:
    text = extract_pdf_text(pdf_path)
    ratio, bengali_count, suspicious_count = bengali_text_quality(text)
    # Bengali-heavy PDFs should expose Bengali Unicode in their text layer.
    # A near-empty Bengali layer or known replacement/legacy glyphs is a strong
    # signal that direct PDF text extraction will produce damaged Word text.
    if bengali_count < 40 or (ratio < 0.12 and len(text.strip()) > 100):
        return True, f"PDF text layer has too little Bengali Unicode (ratio={ratio:.2f}, Bengali chars={bengali_count})"
    if suspicious_count >= 3:
        return True, f"PDF text layer contains suspicious legacy/replacement glyphs ({suspicious_count})"
    return False, f"PDF text layer looks usable (Bengali ratio={ratio:.2f})"


def ocr_to_docx(pdf_path: Path, output_path: Path, dpi: int = 300) -> None:
    """Render each page and write Bengali+English OCR text into a DOCX."""
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)

    with fitz.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            text = pytesseract.image_to_string(image, lang="ben+eng", config="--psm 3")
            if page_number > 1:
                document.add_page_break()
            if text.strip():
                for line in text.splitlines():
                    if line.strip():
                        document.add_paragraph(line.strip())
            else:
                document.add_paragraph(f"[পৃষ্ঠা {page_number}: OCR-এ কোনো লেখা পাওয়া যায়নি]")
            print(f"  OCR page {page_number}/{len(pdf)} complete")

    document.core_properties.title = f"OCR converted: {pdf_path.stem}"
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
            print(f"  Method: Bengali OCR — {reason}")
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
