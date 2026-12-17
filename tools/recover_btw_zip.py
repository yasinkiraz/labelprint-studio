"""Batch recovery of EDITABLE DRAFTS, not native BTW conversion.

python tools/recover_btw_zip.py input.zip --output data/btw-drafts
Every result MUST be visually reviewed and physical barcode output scanned.
The ZIP is read in-place, never extracted. Output uses generated safe names.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.btw_import import MAX_FILE, _read, convert  # noqa: E402
from app.library import Library  # noqa: E402
from app.btw_recovery import dependencies, suggest_crop  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zip', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--limit', type=int, default=2000)
    args = parser.parse_args()
    dependencies()
    if args.output.exists() and any(args.output.iterdir()):
        parser.error('Output directory must be empty to avoid overwriting reviewed labels')
    args.output.mkdir(parents=True, exist_ok=True)
    report = {'method': 'preview-decoding-and-local-ocr', 'productionReady': False,
              'drafts': 0, 'failed': 0, 'textObjects': 0, 'barcodeObjects': 0, 'files': []}
    with zipfile.ZipFile(args.zip) as archive:
        infos = [i for i in archive.infolist() if not i.is_dir() and i.filename.lower().endswith('.btw')]
        if len(infos) > 2000 or sum(i.file_size for i in infos) > 256 * 1024 * 1024:
            parser.error('Archive exceeds 2000 BTW files or 256 MiB uncompressed')
        for index, info in enumerate(infos[:max(0, args.limit)]):
            entry = {'source': info.filename, 'status': 'failed'}
            try:
                if not 0 < info.file_size <= MAX_FILE:
                    raise ValueError('File size exceeds recovery limits')
                data = archive.read(info)
                meta, previews = _read(data)
                if not previews or not meta['page']:
                    raise ValueError('No preview or physical label dimensions')
                # A preview does not necessarily represent the live template;
                # the selected image and all inferred geometry require review.
                preview = max(range(len(previews)), key=lambda i: previews[i]['w'] * previews[i]['h'])
                crop = suggest_crop(previews[preview])
                [label] = convert(info.filename, data, {'mode': 'editable-recovery', 'confirmed': True,
                                    'preview': preview, 'crop': crop, 'page': meta['page']})
                label['meta']['btw']['cropWasAutoSuggested'] = True
                filename = f'{index:04d}-{Library.clean_name(label["name"])[:140]}.lbl'
                (args.output / filename).write_text(json.dumps(label, ensure_ascii=False, indent=2), encoding='utf-8')
                entry.update(status='draft', output=filename, textObjects=label['meta']['btw']['textObjects'],
                             barcodeObjects=label['meta']['btw']['barcodeObjects'],
                             unresolved=len(label['meta']['btw']['unresolved']))
                report['drafts'] += 1
                report['textObjects'] += entry['textObjects']
                report['barcodeObjects'] += entry['barcodeObjects']
            except Exception as error:
                # Do not abort the rest of the batch or expose connection strings.
                entry['error'] = getattr(error, 'code', type(error).__name__)
                report['failed'] += 1
            report['files'].append(entry)
            print(f'{index + 1}/{min(len(infos), args.limit)} {entry["status"]}', flush=True)
            (args.output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'files'}), flush=True)


if __name__ == '__main__':
    main()
