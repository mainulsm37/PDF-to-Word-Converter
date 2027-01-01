"""Insert MathJax-rendered TeX expressions as editable Word OMML equations.

Only explicitly delimited TeX is converted. Plain OCR fragments are never guessed
into equations because that can silently change mathematical meaning.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from docx.oxml import parse_xml

MATH_RE = re.compile(r"\\\\\((.+?)\\\\\)|\\$\\$(.+?)\\$\\$|(?<!\\$)\\$(?!\\$)(.+?)(?<!\\$)\\$(?!\\$)")
BRIDGE = Path(__file__).with_name("mathjax_bridge.mjs")


def add_ocr_page(document, lines: list[str]) -> None:
    """Add OCR lines, converting delimited TeX to native editable Word equations."""
    cleaned = [line.rstrip() for line in lines if line.strip()]
    matches: list[tuple[int, int, str]] = []
    for line_index, line in enumerate(cleaned):
        for match in MATH_RE.finditer(line):
            tex = next((group for group in match.groups() if group is not None), "").strip()
            if tex:
                matches.append((line_index, match.start(), tex))

    omml_results: list[str] = []
    if matches:
        try:
            completed = subprocess.run(
                ["node", str(BRIDGE)],
                input=json.dumps([item[2] for item in matches], ensure_ascii=False),
                text=True, encoding="utf-8", capture_output=True, check=True, timeout=90,
            )
            omml_results = json.loads(completed.stdout)
            if len(omml_results) != len(matches):
                raise ValueError("MathJax bridge returned an unexpected equation count")
        except Exception as exc:
            print(f"  Math equation conversion skipped for this page: {exc}")

    by_line: dict[int, list[tuple[int, int, str]]] = {}
    for item, omml in zip(matches, omml_results):
        line_index, _, _ = item
        by_line.setdefault(line_index, []).append((item[1], len(item[2]), omml))

    for line_index, line in enumerate(cleaned):
        paragraph = document.add_paragraph()
        replacements = by_line.get(line_index, [])
        if not replacements:
            paragraph.add_run(line)
            continue
        cursor = 0
        match_index = 0
        for match in MATH_RE.finditer(line):
            tex = next((group for group in match.groups() if group is not None), "").strip()
            if not tex:
                continue
            paragraph.add_run(line[cursor:match.start()])
            omml = replacements[match_index][2] if match_index < len(replacements) else ""
            match_index += 1
            if omml:
                try:
                    paragraph._p.append(parse_xml(omml))
                except Exception:
                    paragraph.add_run(match.group(0))
            else:
                paragraph.add_run(match.group(0))
            cursor = match.end()
        paragraph.add_run(line[cursor:])
