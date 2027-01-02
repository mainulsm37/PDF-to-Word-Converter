"""Recognize only high-density standalone mathematical expressions."""
from __future__ import annotations

import re
from typing import Any

import pytesseract
from PIL import Image
from pytesseract import Output

BENGALI_RE = re.compile(r"[\\u0980-\\u09FF]")
WORD_RE = re.compile(r"[A-Za-z]{2,}")
_ALLOWED_WORDS = {"sin", "cos", "tan", "cot", "sec", "cosec", "log", "ln", "lim", "max", "min", "mod"}
_ALLOWED_LINE = re.compile(r"^[0-9০-৯A-Za-z\\s=<>≤≥≠≈±×÷*/^√∫∑%().,\\[\\]{}|:;_−+\\\\-]+$")
_OPERATOR_RE = re.compile(r"[=<>≤≥≠≈±×÷*/^√∫∑%]")
_MODEL = None


def _get_model():
    global _MODEL
    if _MODEL is None:
        from pix2tex.cli import LatexOCR
        _MODEL = LatexOCR()
    return _MODEL


def _candidate(text: str) -> bool:
    """Accept compact equations, including simple one-digit inequalities such as x < 1."""
    value = " ".join(text.split()).strip()
    if not value or len(value) > 100 or len(value.split()) > 12:
        return False
    if BENGALI_RE.search(value) or not _ALLOWED_LINE.fullmatch(value):
        return False
    words = {word.lower() for word in WORD_RE.findall(value)}
    if words - _ALLOWED_WORDS:
        return False
    compact = re.sub(r"\\s+", "", value)
    # A single numeral is enough for forms such as x < 1, 0 < x < 1,
    # while the operator and density checks still reject ordinary prose.
    if len(re.findall(r"[0-9০-৯]", compact)) < 1:
        return False
    if not _OPERATOR_RE.search(value):
        return False
    math_chars = len(re.findall(r"[0-9০-৯A-Za-z=<>≤≥≠≈±×÷*/^√∫∑%().,\\[\\]{}|_−+\\\\-]", compact))
    return math_chars / max(len(compact), 1) >= 0.72


def _valid_prediction(prediction: str) -> bool:
    value = prediction.strip()
    if not value or len(value) > 220 or "\\n" in value or BENGALI_RE.search(value):
        return False
    if not re.search(r"[0-9A-Za-z]", value) or not re.search(r"[=<>+\\-*/^_{}\\\\]", value):
        return False
    if len(re.findall(r"[A-Za-z]{2,}", value)) > 3:
        return False
    return True


def recognise_math_lines(image: Image.Image, lines: list[str], psm: int) -> list[str]:
    """Replace only clear standalone equations; otherwise preserve original OCR."""
    try:
        data = pytesseract.image_to_data(
            image, lang="ben+eng",
            config=f"--oem 1 --psm {psm} -c preserve_interword_spaces=1",
            output_type=Output.DICT,
        )
        grouped: dict[tuple[int, int, int, int], dict[str, Any]] = {}
        for i, raw in enumerate(data.get("text", [])):
            word = raw.strip()
            if not word:
                continue
            key = (data["page_num"][i], data["block_num"][i],
                   data["par_num"][i], data["line_num"][i])
            item = grouped.setdefault(key, {"words": [], "x0": [], "y0": [], "x1": [], "y1": []})
            item["words"].append(word)
            item["x0"].append(int(data["left"][i]))
            item["y0"].append(int(data["top"][i]))
            item["x1"].append(int(data["left"][i]) + int(data["width"][i]))
            item["y1"].append(int(data["top"][i]) + int(data["height"][i]))

        records = list(grouped.values())
        candidates = []
        for line_index, item in enumerate(records):
            source = " ".join(item["words"])
            if line_index < len(lines) and _candidate(source):
                candidates.append((line_index, min(item["x0"]), min(item["y0"]),
                                   max(item["x1"]), max(item["y1"])))
        if not candidates:
            return lines

        model = _get_model()
        updated = list(lines)
        converted = 0
        for line_index, x0, y0, x1, y1 in candidates:
            pad_x = max(18, int((x1 - x0) * 0.10))
            pad_y = max(22, int((y1 - y0) * 1.2))
            crop = image.crop((max(0, x0-pad_x), max(0, y0-pad_y),
                               min(image.width, x1+pad_x), min(image.height, y1+pad_y)))
            if crop.width < 28 or crop.height < 12:
                continue
            try:
                prediction = str(model(crop)).strip().strip("$").strip()
            except Exception as exc:
                print(f"  Math OCR candidate skipped: {exc}")
                continue
            if not _valid_prediction(prediction):
                continue
            updated[line_index] = r"\\(" + prediction + r"\\)"
            converted += 1
        print(f"  Math OCR: {len(candidates)} candidate line(s), {converted} converted to TeX")
        return updated
    except ImportError:
        print("  Math OCR is not installed; keeping original OCR text.")
        return lines
    except Exception as exc:
        print(f"  Math OCR skipped for this page: {exc}")
        return lines
