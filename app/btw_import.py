"""Bounded BTW container/PNG reader and experimental editable-recovery gateway.

Not a native object-layout decoder. No source scripts or external paths run.
"""
from __future__ import annotations

import base64
import math
import re
import struct
import zlib
from xml.etree import ElementTree as ET

from .errors import AppError

MAX_FILE = 12 * 1024 * 1024
MAX_PIXELS = 16_000_000
MAX_PREVIEWS = 12
PNG = b"\x89PNG\r\n\x1a\n"



def _error(code="btw.invalid", message="Invalid or unsupported BarTender file"):
    return AppError(code, message)


def _png_at(data: bytes, start: int):
    """Validate chunk bounds/CRC before exposing an embedded PNG to the browser."""
    pos = start + len(PNG)
    width = height = 0
    seen_data = False
    while pos + 12 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        end = pos + 12 + length
        if length > MAX_FILE or end > len(data):
            return None
        kind = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        crc = struct.unpack_from(">I", data, pos + 8 + length)[0]
        if zlib.crc32(kind + payload) & 0xFFFFFFFF != crc:
            return None
        if pos == start + 8:
            if kind != b"IHDR" or length != 13:
                return None
            width, height, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", payload)
            if not (0 < width <= 16000 and 0 < height <= 16000 and width * height <= MAX_PIXELS):
                return None
            allowed = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
            if depth not in allowed.get(color, ()) or comp or filt or interlace not in (0, 1):
                return None
        elif kind == b"IHDR":
            return None
        if kind == b"IDAT":
            seen_data = True
        if kind == b"IEND":
            return (end, width, height) if width and seen_data and not length else None
        pos = end
    return None


def _read(data: bytes):
    if not data or len(data) > MAX_FILE:
        raise _error("btw.size", "BTW files must be between 1 byte and 12 MiB")
    header = data[:65536]
    if not data.lstrip().startswith(b"Bar Tender Format File"):
        raise _error()
    match = re.search(rb"<Metadata>.*?</Metadata>", header, re.S)
    if not match or b"<!DOCTYPE" in header or b"<!ENTITY" in header:
        raise _error()
    try:
        root = ET.fromstring(match.group().decode("utf-8-sig"))
    except (UnicodeError, ET.ParseError):
        raise _error() from None
    size = root.findtext("TemplateSize", "")
    # Comma decimal separators occur in Turkish/German BTW metadata.
    dimensions = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*[x×]\s*(\d+(?:[.,]\d+)?)\s*(mm|cm|in|inch|inches|\")\s*", size, re.I)
    page = None
    if dimensions:
        factor = {"mm": 1, "cm": 10}.get(dimensions[3].lower(), 25.4)
        w, h = (float(dimensions[i].replace(",", ".")) * factor for i in (1, 2))
        if 0 < w <= 2000 and 0 < h <= 2000:
            page = {"w": round(w, 3), "h": round(h, 3)}
    try:
        templates = int(root.findtext("Templates", "0"))
    except ValueError:
        templates = 0
    metadata = {"application": root.findtext("Application", "")[:200], "templates": templates,
                "page": page, "title": root.findtext("Title", "")[:200]}
    previews = []
    pos = 0
    attempts = 0
    while len(previews) < MAX_PREVIEWS:
        start = data.find(PNG, pos)
        if start < 0:
            break
        attempts += 1
        if attempts > 64:
            break
        result = _png_at(data, start)
        if result:
            end, w, h = result
            previews.append({"png": data[start:end], "w": w, "h": h})
            pos = end
        else:
            pos = start + 8
    return metadata, previews


def inspect(data: bytes) -> dict:
    metadata, previews = _read(data)
    if not previews:
        raise _error("btw.no_preview", "No usable embedded PNG preview; object conversion is not supported")
    from .btw_archive import summary
    info = summary(data)
    return {**metadata, "mode": "editable-recovery", "native_object_conversion": False,
            "declaredTypes": info["declaredTypes"],
            "previews": [{"index": i, "w": p["w"], "h": p["h"],
                          "src": "data:image/png;base64," + base64.b64encode(p["png"]).decode("ascii")}
                         for i, p in enumerate(previews)]}


def convert(filename: str, data: bytes, options: dict) -> list[dict]:
    if not isinstance(options, dict) or options.get("mode") != "editable-recovery" or options.get("confirmed") is not True:
        raise _error("btw.consent", "Experimental editable recovery requires explicit confirmation; native object conversion is unavailable")
    metadata, previews = _read(data)
    if metadata["templates"] != 1:
        raise _error("btw.templates", "Recovery only supports files declaring exactly one template")
    index = options.get("preview")
    if type(index) is not int or not 0 <= index < len(previews):
        raise _error("btw.crop", "Select a valid preview and crop rectangle")
    preview = previews[index]
    crop = options.get("crop")
    if (not isinstance(crop, list) or len(crop) != 4
            or any(type(v) is not int for v in crop)):
        raise _error("btw.crop", "Select a valid preview and crop rectangle")
    x, y, cw, ch = crop
    if not (0 <= x < preview["w"] and 0 <= y < preview["h"] and cw > 0 and ch > 0
            and x + cw <= preview["w"] and y + ch <= preview["h"]):
        raise _error("btw.crop", "Select a valid preview and crop rectangle")
    page = options.get("page")
    if not isinstance(page, dict):
        raise _error("btw.dimensions", "Confirm the label width and height in millimetres")
    dims = [page.get(k) for k in ("w", "h")]
    if any(type(v) not in (int, float) or not math.isfinite(v) or not 1 <= v <= 2000 for v in dims):
        raise _error("btw.dimensions", "Confirm the label width and height in millimetres")
    w, h = dims
    from .btw_recovery import recover
    return recover(filename, data, metadata, preview, crop, {"w": w, "h": h})
