"""Recognize standalone mathematical expressions from the same OCR line stream."""
from __future__ import annotations

import re
from typing import Any

import pytesseract
from PIL import Image
from pytesseract import Output

BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
MATH_SIGNAL_RE = re.compile(r"[=<>≤≥≠≈±×÷*/^√∫∑%]|(?<=\s)[−-](?=\s)")
WORD_RE = re.compile(r"[A-Za-z]{2,}")
_ALLOWED_WORDS = {"sin", "cos", "tan", "cot", "sec", "cosec", "log", "ln", "lim", "max", "min", "mod"}
_MODEL = None


def _get_model():
    global _MODEL
    if _MODEL is None:
        from pix2tex.cli import LatexOCR
        _MODEL = LatexOCR()
    return _MODEL


def _candidate(text: str) -> bool:
    value = " ".join(text.split()).strip()
    if not value or len(value) > 180 or len(value.split()) > 18:
        return False
    if len(BENGALI_RE.findall(value)) > 2:
        return False
    words = {word.lower() for word in WORD_RE.findall(value)}
    if words - _ALLOWED_WORDS:
        return False
    has_number = bool(re.search(r"[0-9০-৯]", value))
    has_variable = bool(re.search(r"\b[a-zA-Z]\b", value))
    has_operator = bool(MATH_SIGNAL_RE.search(value))
    return has_operator and (has_number or has_variable)


def recognise_math_lines(image: Image.Image, lines: list[str], psm: int) -> list[str]:
    """Replace likely equation lines with Pix2Tex TeX; keep source OCR on uncertainty."""
    try:
        # Use the same bilingual OCR engine/layout mode as convert.py. This makes
        # the line indexes and bounding boxes correspond, unlike English-only OCR.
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

        # Keep the OCR line ordering used by convert.py. Do not try to match
        # English-only OCR text against Bengali+English output text.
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
            if (not prediction or len(prediction) > 700 or
                    not re.search(r"[=<>+\-*/^_{}\\]", prediction)):
                continue
            updated[line_index] = r"\(" + prediction + r"\)"
            converted += 1
        print(f"  Math OCR: {len(candidates)} candidate line(s), {converted} converted to TeX")
        return updated
    except ImportError:
        print("  Math OCR is not installed; keeping original OCR text.")
        return lines
    except Exception as exc:
        print(f"  Math OCR skipped for this page: {exc}")
        return lines
