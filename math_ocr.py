"""Recognize likely standalone mathematical lines from scanned PDF pages."""
from __future__ import annotations

import re
from typing import Any

import pytesseract
from PIL import Image
from pytesseract import Output

BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
MATH_SIGNAL_RE = re.compile(r"[=<>≤≥≠≈±×÷*/^√∫∑]|(?<=\s)[−-](?=\s)")
LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")
_MODEL = None


def _get_model():
    global _MODEL
    if _MODEL is None:
        from pix2tex.cli import LatexOCR
        _MODEL = LatexOCR()
    return _MODEL


def _candidate(text: str) -> bool:
    value = text.strip()
    if not value or len(value) > 140 or len(value.split()) > 16:
        return False
    if len(BENGALI_RE.findall(value)) >= 2 or LATIN_WORD_RE.search(value):
        return False
    return bool(re.search(r"[0-9০-৯]", value) and MATH_SIGNAL_RE.search(value))


def _normalise(value: str) -> str:
    return " ".join(value.split()).strip()


def recognise_math_lines(image: Image.Image, lines: list[str], psm: int) -> list[str]:
    """Convert conservative standalone equation candidates to TeX delimiters."""
    try:
        data = pytesseract.image_to_data(
            image, lang="eng",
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

        candidates = []
        for item in grouped.values():
            source = " ".join(item["words"])
            if _candidate(source):
                candidates.append((source, min(item["x0"]), min(item["y0"]),
                                   max(item["x1"]), max(item["y1"])))
        if not candidates:
            return lines

        model = _get_model()
        updated = list(lines)
        used: set[int] = set()
        converted = 0
        for source, x0, y0, x1, y1 in candidates[:8]:
            normal = _normalise(source)
            target = next((i for i, line in enumerate(updated)
                           if i not in used and _normalise(line) == normal), None)
            if target is None:
                continue
            pad_x = max(12, int((x1 - x0) * 0.06))
            pad_y = max(18, int((y1 - y0) * 0.9))
            crop = image.crop((max(0, x0-pad_x), max(0, y0-pad_y),
                               min(image.width, x1+pad_x), min(image.height, y1+pad_y)))
            if crop.width < 28 or crop.height < 12:
                continue
            try:
                prediction = str(model(crop)).strip().strip("$").strip()
            except Exception as exc:
                print(f"  Math OCR candidate skipped: {exc}")
                continue
            if (not prediction or len(prediction) > 500 or
                    not re.search(r"[=<>+\-*/^_{}\\]", prediction)):
                continue
            updated[target] = r"\(" + prediction + r"\)"
            used.add(target)
            converted += 1
        if converted:
            print(f"  Math OCR: converted {converted} standalone formula line(s) to TeX")
        return updated
    except ImportError:
        print("  Math OCR is not installed; keeping original OCR text.")
        return lines
    except Exception as exc:
        print(f"  Math OCR skipped for this page: {exc}")
        return lines
