"""Read-only research helpers for the observed BTW 2016 MFC archive family.

This is not an object-layout decoder. Extracted strings are hints only: neither
scripts nor database connection strings are executed or followed.
"""
from __future__ import annotations

import re
import struct
import unicodedata
import zlib

MAX_ARCHIVE = 8 * 1024 * 1024


def archive(data: bytes) -> bytes | None:
    attempts = 0
    for match in re.finditer(b'\x78', data):
        pos = match.start()
        if pos + 1 >= len(data) or (data[pos] * 256 + data[pos + 1]) % 31:
            continue
        attempts += 1
        if attempts > 256:
            break
        try:
            decoder = zlib.decompressobj()
            # Check the archive signature without inflating arbitrary PNG data.
            start = decoder.decompress(data[pos:], 64)
            if not start.startswith(b'\xff\xfe\xff\x09B\x00a\x00r\x00T\x00e\x00n\x00d\x00e\x00r\x00'):
                continue
            result = start + decoder.decompress(decoder.unconsumed_tail, MAX_ARCHIVE - len(start) + 1)
            if len(result) > MAX_ARCHIVE or not decoder.eof:
                continue
            return result
        except zlib.error:
            continue
    return None


def strings(data: bytes):
    """Bounded MFC Unicode CString candidates; offsets retained for diagnostics."""
    for match in re.finditer(b'\xff\xfe\xff', data):
        pos = match.end()
        if pos >= len(data):
            continue
        length = data[pos]
        pos += 1
        if length == 255:
            if pos + 2 > len(data):
                continue
            length = struct.unpack_from('<H', data, pos)[0]
            pos += 2
            if length == 65535:
                if pos + 4 > len(data):
                    continue
                length = struct.unpack_from('<I', data, pos)[0]
                pos += 4
        if not 0 < length <= 8192 or pos + length * 2 > len(data):
            continue
        try:
            value = data[pos:pos + length * 2].decode('utf-16le')
        except UnicodeError:
            continue
        if all(c.isprintable() or c in '\r\n\t' for c in value):
            yield match.start(), value


def text_candidates(data: bytes) -> list[str]:
    """Only observed payload strings following the common source-format tail.

    These are used ONLY to restore diacritics when OCR text is otherwise equal.
    They are not interpreted as visible objects or assigned guessed positions.
    """
    previous = -1000
    result = []
    for offset, value in strings(data):
        if value == '(???) ???-????':
            previous = offset
        elif offset - previous < 120 and value and len(value) <= 2000:
            if value not in ('Sample Text', '\u00d6rnek Yaz\u0131'):
                result.append(value)
            previous = -1000
    return list(dict.fromkeys(result))


def normalized(text: str) -> str:
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                           if not unicodedata.combining(c)).split())


def summary(data: bytes) -> dict:
    content = archive(data)
    if content is None:
        return {'archiveFound': False, 'declaredTypes': [], 'textCandidates': []}
    types = set()
    for match in re.finditer(rb'\xff\xff..([\x01-\x40])\x00([A-Za-z][A-Za-z0-9]{2,40})', content, re.S):
        name = match[2][:match[1][0]].decode('ascii')
        if len(name) == match[1][0]:
            types.add(name)
    return {'archiveFound': True, 'declaredTypes': sorted(types),
            'textCandidates': text_candidates(content)}
