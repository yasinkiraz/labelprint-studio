"""Experimental editable object recovery from a BTW's saved preview.

ZXing decodes barcode values; local OCR supplies editable text and approximate
bounds. No source raster is included in printable elements. This is NOT a native
binary-layout converter; dynamic sources cannot be reconstructed this way.
"""
from __future__ import annotations

import base64
import html
import hashlib
import io
import math
from numbers import Real
import re
import threading
import traceback
from pathlib import PureWindowsPath

from .btw_archive import normalized, summary
from .errors import AppError
from .logs import LOG

_lock = threading.Lock()
_ocr = None


def _failure(stage, error):
    # Exceptions from OCR/native libraries can contain paths or label data.
    # Keep API/log diagnostics to stage, exception type and frame locations.
    frames = ' > '.join(f'{PureWindowsPath(f.filename).name}:{f.lineno}'
                        for f in traceback.extract_tb(error.__traceback__))
    LOG.error('BTW recovery failure stage=%s type=%s frames=%s', stage, type(error).__name__, frames)
    return AppError('btw.recovery_failed',
                    'Editable recovery failed at {stage} ({error_type}). Run tools/diagnose_btw.py for local diagnostics',
                    stage=stage, error_type=type(error).__name__)


def dependencies():
    try:
        import zxingcpp
        from PIL import Image
        import numpy
        from rapidocr_onnxruntime import RapidOCR
        return zxingcpp, Image, numpy, RapidOCR
    except (ImportError, OSError):
        raise AppError('btw.dependencies', 'Install requirements-btw.txt on the server to enable editable recovery') from None


def _recognize(image, numpy, RapidOCR):
    global _ocr
    if _ocr is None:
        try:
            _ocr = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
        except Exception as error:
            raise _failure('ocr-model-load', error) from error
    try:
        rows, _ = _ocr(numpy.array(image))
        return rows or []
    except Exception as error:
        raise _failure('ocr-recognition', error) from error


def _bounds(points):
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def _placement(bounds, page, pixels, rotation=0):
    x0, y0, x1, y1 = bounds
    sx, sy = page['w'] / pixels[0], page['h'] / pixels[1]
    w, h = max(0.1, (x1 - x0) * sx), max(0.1, (y1 - y0) * sy)
    cx, cy = (x0 + x1) * sx / 2, (y0 + y1) * sy / 2
    if rotation % 180 == 90:
        w, h = h, w
    return {'x': round(cx - w / 2, 3), 'y': round(cy - h / 2, 3),
            'w': round(w, 3), 'h': round(h, 3), 'rot': rotation % 360}


def _barcode_rotation(result):
    """ZXing wheels expose either rotation (new) or orientation (older).

    Do not eagerly read the deprecated property, and never turn a missing or
    malformed angle into a silently unrotated production label.
    """
    missing = object()
    angle = getattr(result, 'rotation', missing)
    if angle is missing:
        angle = getattr(result, 'orientation', missing)
    if angle is missing:
        raise AttributeError('ZXing result exposes neither rotation nor orientation')
    if isinstance(angle, bool) or not isinstance(angle, Real) or not math.isfinite(angle):
        raise ValueError('ZXing returned an invalid barcode angle')
    return int(round(angle)) % 360


def _barcode(result, page, pixels, number):
    # Only map formats the application's encoder can regenerate.
    names = {'Code 128': 'CODE128', 'EAN-13': 'EAN13', 'EAN-8': 'EAN8', 'UPC-A': 'UPC',
             'Code 39': 'CODE39', 'ITF': 'ITF', 'Codabar': 'codabar'}
    name = str(result.format)
    sid = result.symbology_identifier
    is_gs1 = sid in (']d2', ']C1', ']Q3', ']Q5')
    if not result.valid or not result.text or (is_gs1 and name != 'Data Matrix'):
        return None
    # Binary payloads and control characters cannot be faithfully represented by
    # current label text encoders. Keep them in the unresolved report instead.
    value = result.text
    if name == 'QR Code' and not is_gs1 and result.bytes != value.encode('utf-8'):
        return None
    if name == 'Data Matrix' and not is_gs1:
        try:
            if result.bytes != value.encode('latin-1'):
                return None
        except UnicodeEncodeError:
            return None
        if re.search(r'\{[^{}]+\}', value):
            return None
    if any(ord(c) < 32 for c in value):
        return None
    if name == 'QR Code':
        element = {'type': 'qr', 'ecc': result.ec_level if result.ec_level in ('L', 'M', 'Q', 'H') else 'M'}
    elif name == 'Data Matrix':
        element = {'type': 'datamatrix', 'gs1': is_gs1}
    elif name in names:
        element = {'type': 'barcode', 'format': names[name], 'showText': False, 'textSize': 8}
    else:
        return None
    pos = result.position
    bounds = _bounds([(p.x, p.y) for p in [pos.top_left, pos.top_right, pos.bottom_right, pos.bottom_left]])
    # DM renderer includes its one-module quiet zone inside element bounds.
    if element['type'] == 'datamatrix':
        version = str(result.extra.get('Version', ''))
        size = re.fullmatch(r'(\d+)x(\d+)', version)
        if size:
            mx = (bounds[2] - bounds[0]) / int(size[2])
            my = (bounds[3] - bounds[1]) / int(size[1])
            bounds = [bounds[0] - mx, bounds[1] - my, bounds[2] + mx, bounds[3] + my]
    element.update(_placement(bounds, page, pixels, _barcode_rotation(result)))
    element.update(id=f'btw-code-{number}', value=value, color='#000000')
    return element


def _text(row, page, pixels, candidates, number):
    points, recognized, confidence = row
    if not recognized.strip():
        return None
    original = next((v for v in candidates if normalized(v) == normalized(recognized)), None)
    value = original or recognized
    bounds = _bounds(points)
    # The OCR quadrilateral is in screen coordinates. Vertical writing needs
    # explicit review because the source's text direction is not decoded.
    rotation = 90 if bounds[3] - bounds[1] > 2 * (bounds[2] - bounds[0]) and len(value) > 4 else 0
    placement = _placement(bounds, page, pixels, rotation)
    # Font and baseline are estimates; fit keeps longer corrected text in-box.
    size = max(3, min(144, placement['h'] * 72 / 25.4))
    return {'id': f'btw-text-{number}', 'type': 'text', **placement,
            'html': '<div>' + html.escape(value) + '</div>', 'font': 'Arial', 'size': round(size, 2),
            'color': '#000000', 'align': 'left', 'dir': 'ltr', 'valign': 'middle',
            'pad': [0, 0, 0, 0], 'wrap': False, 'fit': True,
            'btwRecovery': {'ocrText': recognized, 'confidence': round(float(confidence), 4),
                            'nativeDiacriticsRestored': original is not None, 'requiresReview': True}}


def unresolved_hints(hints, recovered_types):
    unresolved = []
    for source, target in [('BcQrcodeData', 'qr'), ('BcDatamatrixData', 'datamatrix'), ('BcC128Data', 'barcode')]:
        if source in hints and target not in recovered_types:
            unresolved.append({'kind': 'source-hint', 'format': source,
                               'reason': 'source archive declares this type, but none was recovered; object count unknown'})
    for source in ['PictureData', 'LineData', 'BoxData']:
        if source in hints:
            unresolved.append({'kind': 'source-hint', 'format': source,
                               'reason': 'artwork/geometry not recovered; object count unknown'})
    return unresolved


def suggest_crop(preview):
    """Conservative white-paper bounding box; a suggestion, NEVER verification.

    It works for the supplied grey-margin/white-paper previews. Artwork, dark
    stock or different backgrounds can defeat it, so every result stays draft.
    """
    from PIL import Image, ImageChops
    image = Image.open(io.BytesIO(preview['png'])).convert('RGB')
    channels = image.split()
    white = ImageChops.darker(ImageChops.darker(channels[0], channels[1]), channels[2]).point(lambda p: 255 if p > 235 else 0)
    bounds = white.getbbox()
    if not bounds:
        return [0, 0, image.width, image.height]
    x0, y0, x1, y1 = bounds
    # Include one pixel of outline without exceeding the preview.
    x0, y0 = max(0, x0 - 1), max(0, y0 - 1)
    x1, y1 = min(image.width, x1 + 1), min(image.height, y1 + 1)
    return [x0, y0, x1 - x0, y1 - y0]


def recover(filename, data, metadata, preview, crop, page):
    zxing, Image, numpy, RapidOCR = dependencies()
    if not _lock.acquire(blocking=False):
        raise AppError('btw.busy', 'Another BTW recovery is running; try again when it finishes')
    stage = 'preview-decode'
    try:
        image = Image.open(io.BytesIO(preview['png'])).convert('RGB')
        x, y, w, h = crop
        image = image.crop((x, y, x + w, y + h))
        original_size = image.size
        # Keep OCR memory bounded; all model coordinates are scaled consistently.
        factor = min(1, 1800 / max(image.size), math.sqrt(2_000_000 / (w * h)))
        if factor < 1:
            image = image.resize((max(1, round(w * factor)), max(1, round(h * factor))))
        pixels = image.size
        stage = 'archive-inspection'
        archive_info = summary(data)
        stage = 'barcode-decode'
        decoded = zxing.read_barcodes(image)
        elements, unresolved = [], []
        masked = image.copy()
        from PIL import ImageDraw
        draw = ImageDraw.Draw(masked)
        for i, result in enumerate(decoded):
            stage = 'barcode-properties'
            element = _barcode(result, page, pixels, i)
            if element:
                elements.append(element)
            else:
                unresolved.append({'kind': 'barcode', 'format': str(result.format), 'reason': 'unsupported encoding or payload'})
            # Never OCR barcode modules as text, even for unsupported formats.
            stage = 'barcode-mask'
            pos = result.position
            bounds = _bounds([(p.x, p.y) for p in [pos.top_left, pos.top_right, pos.bottom_right, pos.bottom_left]])
            draw.rectangle((bounds[0] - 2, bounds[1] - 2, bounds[2] + 2, bounds[3] + 2), fill='white')
        stage = 'ocr'
        rows = _recognize(masked, numpy, RapidOCR)
        stage = 'text-properties'
        for i, row in enumerate(rows):
            element = _text(row, page, pixels, archive_info['textCandidates'], i)
            if element:
                elements.append(element)
        unresolved.extend(unresolved_hints(archive_info['declaredTypes'], {e['type'] for e in elements}))
        if not elements:
            raise AppError('btw.no_objects', 'No editable text or supported barcode could be recovered from this preview')
        warnings = [
            'EXPERIMENTAL EDITABLE RECOVERY, NOT A NATIVE BTW CONVERSION. Barcode values were decoded from the saved preview; text was recognized by local OCR. The preview can contain stale/sample data.',
            'All dynamic sources, scripts, counters, date calculations, database bindings, forms and printer/media settings require manual reconstruction. Fonts, rotations and positions are estimates.',
            'Logos, lines, borders, hidden/clipped objects and undecodable codes may be missing. Compare every object to the source and scan physical barcode output before production use.',
        ]
        if unresolved:
            warnings.append(f'{len(unresolved)} unresolved code/artwork/type report entries. These are NOT exact missing-object counts; review the source.')
        stage = 'label-build'
        name = PureWindowsPath(filename).stem[:100] or 'BarTender'
        return [{'version': 1, 'name': name + ' (BTW draft)', 'kind': 'label',
                 'page': {**page, 'printRotate': 0, 'bg': '#FFFFFF'}, 'elements': elements, 'variables': [],
                 'meta': {'source': filename, 'fonts': ['Arial'], 'warnings': warnings,
                          'importMode': 'btw-editable-recovery', 'requiresReview': True,
                          'btw': {'method': 'preview-decoding-and-local-ocr', 'sha256': hashlib.sha256(data).hexdigest(), 'application': metadata['application'],
                                  'declaredTypes': archive_info['declaredTypes'], 'cropPixels': crop,
                                  'sourcePixels': list(original_size), 'textObjects': sum(e['type'] == 'text' for e in elements),
                                  'barcodeObjects': sum(e['type'] != 'text' for e in elements), 'unresolved': unresolved,
                                  'referencePreview': 'data:image/png;base64,' + base64.b64encode(preview['png']).decode('ascii')}}}]
    except AppError:
        raise
    except Exception as error:
        raise _failure(stage, error) from error
    finally:
        _lock.release()
