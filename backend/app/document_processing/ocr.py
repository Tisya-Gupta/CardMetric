"""Reads text from a picture on this server. The recognition package is optional."""

import importlib.util
import io
import logging
from functools import lru_cache
from threading import Lock
from typing import Any

from PIL import Image

logger = logging.getLogger(__name__)
_one_at_a_time = Lock()


def is_installed() -> bool:
    return importlib.util.find_spec("rapidocr_onnxruntime") is not None


@lru_cache
def _reader() -> Any:
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def read_lines(jpeg: bytes) -> list[str]:
    """Text in reading order. An empty list when nothing could be read; never an exception."""
    import numpy

    try:
        with Image.open(io.BytesIO(jpeg)) as image:
            pixels = numpy.asarray(image.convert("RGB"))[:, :, ::-1]
        with _one_at_a_time:
            found, _ = _reader()(pixels)
    except Exception:
        logger.exception("text recognition failed")
        return []
    boxes = [
        (min(p[1] for p in box), max(p[1] for p in box), min(p[0] for p in box), text)
        for box, text, _ in found or []
    ]
    return join_rows(boxes)


def join_rows(boxes: list[tuple[float, float, float, str]]) -> list[str]:
    """Pieces at the same height form one line: "Total" on the left and its amount on the right."""
    rows: list[list[tuple[float, float, float, str]]] = []
    for box in sorted(boxes):
        top, bottom = box[0], box[1]
        row = rows[-1] if rows else None
        if row and (top + bottom) / 2 < row[0][1] and top < (row[0][0] + row[0][1]) / 2 + (bottom - top) / 2:
            row.append(box)
        else:
            rows.append([box])
    return [" ".join(piece[3].strip() for piece in sorted(row, key=lambda b: b[2])) for row in rows]
