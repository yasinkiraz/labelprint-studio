"""Local-only BTW recovery diagnostics. No network requests or label writes.

python tools/diagnose_btw.py
python tools/diagnose_btw.py --sample-name example.btw
python tools/diagnose_btw.py --file C:\\labels\\example.btw

Tracebacks may contain local paths or source data: review before sharing output.
"""
from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version
import platform
from pathlib import Path, PurePosixPath
import struct
import sys
import traceback
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.btw_import import MAX_FILE, _read, convert  # noqa: E402
from app.btw_recovery import dependencies, _recognize, suggest_crop, _barcode  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--file', type=Path)
    group.add_argument('--sample-name', help='Unique BTW basename inside --zip')
    parser.add_argument('--zip', type=Path, default=ROOT / 'SMT QR.zip')
    args = parser.parse_args()
    print('Python:', platform.python_version(), 'bits:', struct.calcsize('P') * 8, 'OS:', platform.system(), flush=True)
    for package in ['Pillow', 'numpy', 'zxing-cpp', 'rapidocr-onnxruntime', 'onnxruntime', 'opencv-python', 'opencv-python-headless']:
        try:
            print(package + ':', version(package), flush=True)
        except PackageNotFoundError:
            print(package + ': not installed', flush=True)
    stage = 'dependency-imports'
    try:
        zxing, Image, numpy, RapidOCR = dependencies()
        import cv2
        print('Loaded cv2:', cv2.__version__, flush=True)
        stage = 'barcode-smoke-test'
        symbol = zxing.create_barcode('DIAGNOSTIC-123', zxing.BarcodeFormat.QRCode)
        image = Image.fromarray(numpy.asarray(zxing.write_barcode_to_image(symbol, scale=4)))
        result = zxing.read_barcode(image)
        assert result is not None and result.text == 'DIAGNOSTIC-123'
        print('ZXing QR encode/decode: OK', flush=True)
        stage = 'barcode-property-compatibility'
        element = _barcode(result, {'w': 50, 'h': 30}, image.size, 0)
        assert element is not None and element['value'] == 'DIAGNOSTIC-123'
        print('ZXing result properties and angle mapping: OK', flush=True)
        stage = 'ocr-model-and-inference'
        _recognize(Image.new('RGB', (256, 128), 'white'), numpy, RapidOCR)
        print('OCR model load and inference: OK', flush=True)
        if args.file or args.sample_name:
            stage = 'source-read'
            if args.file:
                if args.file.stat().st_size > MAX_FILE:
                    raise ValueError('File exceeds recovery size limit')
                data, name = args.file.read_bytes(), args.file.name
            else:
                with zipfile.ZipFile(args.zip) as archive:
                    matches = [i for i in archive.infolist() if PurePosixPath(i.filename).name.casefold() == args.sample_name.casefold()]
                    if len(matches) != 1:
                        raise ValueError('Sample basename must match exactly one ZIP entry')
                    entry = matches[0]
                    if entry.file_size > MAX_FILE:
                        raise ValueError('File exceeds recovery size limit')
                    data, name = archive.read(entry), entry.filename
            stage = 'sample-recovery'
            metadata, previews = _read(data)
            if not previews or not metadata['page']:
                raise ValueError('No preview or metadata dimensions')
            index = max(range(len(previews)), key=lambda i: previews[i]['w'] * previews[i]['h'])
            [label] = convert(name, data, {'mode': 'editable-recovery', 'confirmed': True,
                'preview': index, 'crop': suggest_crop(previews[index]), 'page': metadata['page']})
            info = label['meta']['btw']
            print('Sample recovery: OK; texts:', info['textObjects'], 'codes:', info['barcodeObjects'], flush=True)
        print('Diagnostics complete. No labels saved or printed.', flush=True)
        return 0
    except Exception as error:
        print('FAILED stage:', stage, 'exception:', type(error).__name__, flush=True)
        print('LOCAL TRACEBACK (review for private paths/data before sharing):', flush=True)
        # Chained native exception is intentionally visible only in this opt-in local CLI.
        traceback.print_exception(type(error), error, error.__traceback__, file=sys.stdout)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
