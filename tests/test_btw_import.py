"""Synthetic fixtures only. No proprietary/customer BTW files are committed."""
import base64
import math
import struct
import zlib

import pytest

from app import btw_import
from app.errors import AppError
from app.printer_router import resolve
from app.server import App


def chunk(kind, payload):
    return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload) & 0xFFFFFFFF)


def png(w=20, h=10):
    return (btw_import.PNG + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress((b'\x00' + b'\xff' * w * 3) * h)) + chunk(b'IEND', b''))


def btw(size='104 x 50,8 mm', templates='1', image=None):
    return ('\r\nBar Tender Format File\r\n'
            f'<Metadata><Application>BarTender 2016 R4</Application><Templates>{templates}</Templates>'
            f'<TemplateSize>{size}</TemplateSize><Title>Example</Title></Metadata>\r\n').encode() + (png() if image is None else image)


def options(**overrides):
    return {'mode': 'editable-recovery', 'confirmed': True, 'preview': 0,
            'crop': [1, 2, 18, 7], 'page': {'w': 50, 'h': 20}, **overrides}


def test_inspection_and_editable_gateway(monkeypatch):
    data = btw()
    report = btw_import.inspect(data)
    assert report['native_object_conversion'] is False
    assert report['page'] == {'w': 104.0, 'h': 50.8}
    assert report['previews'][0]['w'] == 20
    def recover(filename, received, metadata, preview, crop, page):
        assert received == data
        assert preview['png'] == png()
        assert crop == [1, 2, 18, 7]
        assert page == {'w': 50, 'h': 20}
        return [{'meta': {'importMode': 'btw-editable-recovery'}}]
    monkeypatch.setattr('app.btw_recovery.recover', recover)
    [label] = btw_import.convert('Example.btw', data, options())
    with pytest.raises(AppError) as error:
        resolve(label, {})
    assert error.value.code == 'btw.kiosk'


@pytest.mark.parametrize('size,expected', [('2 x 1 in', {'w': 50.8, 'h': 25.4}),
    ('5 × 2 cm', {'w': 50, 'h': 20}), ('bad', None), ('0 x 0 mm', None)])
def test_metadata_units(size, expected):
    assert btw_import.inspect(btw(size))['page'] == expected


@pytest.mark.parametrize('patch', [{'confirmed': False}, {'confirmed': 'yes'}, {'mode': 'editable'}, {'mode': 'static-preview'},
    {'preview': -1}, {'preview': True}, {'preview': 100}, {'crop': [0, 0, 21, 10]},
    {'crop': [0, 0, 0, 10]}, {'crop': [1.5, 0, 10, 10]}, {'crop': [True, 0, 10, 10]},
    {'page': {'w': math.inf, 'h': 20}}, {'page': {'w': math.nan, 'h': 20}},
    {'page': {'w': 50, 'h': 0}}, {'page': {'w': '50', 'h': 20}}, {'crop': None}])
def test_explicit_consent_and_bounds(patch):
    with pytest.raises(AppError):
        btw_import.convert('x.btw', btw(), options(**patch))


def test_rejects_multitemplate_and_opaque_files():
    for count in ['2', '0', 'bad']:
        with pytest.raises(AppError) as error:
            btw_import.convert('x.btw', btw(templates=count), options())
        assert error.value.code == 'btw.templates'
    for data in [b'not btw', b'', b'Bar Tender Format File\n<Metadata>bad', b'x' * (btw_import.MAX_FILE + 1)]:
        with pytest.raises(AppError):
            btw_import.inspect(data)
    with pytest.raises(AppError) as error:
        btw_import.inspect(btw(image=b'no image'))
    assert error.value.code == 'btw.no_preview'


def test_png_validation():
    for image in [png()[:-1], png().replace(b'IDAT', b'FAKE'), png(w=16001, h=1),
                  btw_import.PNG + struct.pack('>I', 0xFFFFFFFF) + b'IHDR']:
        with pytest.raises(AppError):
            btw_import.inspect(btw(image=image))
    # A malformed embedded PNG must not hide a later valid candidate.
    report = btw_import.inspect(btw(image=btw_import.PNG + b'bad' + png()))
    assert len(report['previews']) == 1


def test_import_route_requires_explicit_mode(monkeypatch):
    app = App.__new__(App)
    app.library = app.history = None
    payload = {'filename': 'x.btw', 'data': base64.b64encode(btw()).decode()}
    report = app.route('POST', '/api/btw/inspect', {}, payload)
    assert report['mode'] == 'editable-recovery'
    with pytest.raises(AppError) as error:
        app.route('POST', '/api/import', {}, payload)
    assert error.value.code == 'btw.consent'
    monkeypatch.setattr('app.btw_recovery.recover', lambda *a: [{'elements': [], 'page': {'w': 50, 'h': 20}, 'meta': {'fonts': [], 'warnings': [], 'importMode': 'btw-editable-recovery'}}])
    result = app.route('POST', '/api/import', {}, {**payload, 'btw': options()})
    assert result['labels'][0]['meta']['importMode'] == 'btw-editable-recovery'
