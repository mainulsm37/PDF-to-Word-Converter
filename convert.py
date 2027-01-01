#!/usr/bin/env python3
"""Batch convert text-based PDFs to editable DOCX files."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pdf2docx import Converter


def convert_one(pdf_path: Path, output_dir: Path) -> tuple[bool, str]:
    output_path = output_dir / f"{pdf_path.stem}.docx"
    converter = None
    try:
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
    parser = argparse.ArgumentParser(
        description="Convert every PDF in a folder into an editable Word DOCX file."
    )
    parser.add_argument("--input-dir", default="PDF-Input", help="Folder containing PDF files")
    parser.add_argument("--output-dir", default="Word-Output", help="Folder for DOCX files")
    parser.add_argument("pdf", nargs="*", help="Optional individual PDF file paths")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    pdf_files = [Path(item) for item in args.pdf] if args.pdf else sorted(input_dir.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found. Add PDFs to: {input_dir.resolve()}")
        return 1

    succeeded = 0
    failed = 0
    for pdf_path in pdf_files:
        if not pdf_path.is_file():
            failed += 1
            print(f"FAILED: File not found: {pdf_path}")
            continue
        ok, message = convert_one(pdf_path, output_dir)
        print(message)
        if ok:
            succeeded += 1
        else:
            failed += 1

    print(f"\nFinished. Converted: {succeeded}; Failed: {failed}")
    print(f"Word files: {output_dir.resolve()}")
    return 0 if succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
