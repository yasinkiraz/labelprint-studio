import io
import struct
import zlib

import pytest

from app.btw_archive import archive, normalized, summary, text_candidates
from app.btw_recovery import _text, recover
from app.errors import AppError


def cstring(value):
    assert len(value) < 255
    return b'\xff\xfe\xff' + bytes([len(value)]) + value.encode('utf-16le')


def test_bounded_archive_and_unicode_candidates():
    native = cstring('BarTender') + b'\xff\xff\x01\x00\x08\x00TextData'
    native += cstring('(???) ???-????') + cstring('') + b'\xff\xff\xff\xff' + cstring('Ürün 123')
    data = b'other' + zlib.compress(b'not an archive') + zlib.compress(native)
    assert archive(data) == native
    assert text_candidates(native) == ['Ürün 123']
    assert summary(data)['declaredTypes'] == ['TextData']
    assert normalized(' ÜRÜN 123 ') == normalized('URUN 123')
    assert normalized('URUN 123') != normalized('URUN 128')
    assert summary(b'garbage')['archiveFound'] is False


def test_text_is_editable_escaped_and_never_fuzzily_changes_numbers():
    row = [[[10, 10], [100, 10], [100, 30], [10, 30]], 'URUN 123', .99]
    element = _text(row, {'w': 50, 'h': 20}, (200, 100), ['Ürün 123', 'Ürün 128'], 0)
    assert element['type'] == 'text'
    assert element['html'] == '<div>Ürün 123</div>'
    row[1] = '<script>128</script>'
    assert '&lt;script&gt;' in _text(row, {'w': 50, 'h': 20}, (200, 100), [], 0)['html']


@pytest.mark.parametrize('format_name,expected_type', [('QRCode', 'qr'), ('DataMatrix', 'datamatrix'), ('Code128', 'barcode')])
def test_actual_code_decode_to_editable_object(monkeypatch, format_name, expected_type):
    zxing = pytest.importorskip('zxingcpp')
    Image = pytest.importorskip('PIL.Image')
    numpy = pytest.importorskip('numpy')
    # Test the actual decoder, but stub OCR so default CI does not need model wheels.
    import app.btw_recovery as module
    monkeypatch.setattr(module, 'dependencies', lambda: (zxing, Image, numpy, object))
    monkeypatch.setattr(module, '_recognize', lambda *a: [])
    symbol = zxing.create_barcode('DRAFT-123', getattr(zxing.BarcodeFormat, format_name))
    array = numpy.asarray(zxing.write_barcode_to_image(symbol, scale=4))
    image = Image.fromarray(array)
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    [label] = recover('sample.btw', b'no-archive', {'application': 'test'}, {'png': buffer.getvalue()},
                      [0, 0, image.width, image.height], {'w': 50, 'h': 30})
    assert len(label['elements']) == 1
    element = label['elements'][0]
    assert element['type'] == expected_type and element['value'] == 'DRAFT-123'
    assert all(e['type'] != 'image' for e in label['elements'])
    assert label['meta']['requiresReview'] is True
    assert label['meta']['btw']['method'] == 'preview-decoding-and-local-ocr'
    assert label['variables'] == []


def test_no_fake_success_for_empty_image(monkeypatch):
    zxing = pytest.importorskip('zxingcpp')
    Image = pytest.importorskip('PIL.Image')
    numpy = pytest.importorskip('numpy')
    import app.btw_recovery as module
    monkeypatch.setattr(module, 'dependencies', lambda: (zxing, Image, numpy, object))
    monkeypatch.setattr(module, '_recognize', lambda *a: [])
    buffer = io.BytesIO()
    Image.new('RGB', (100, 100), 'white').save(buffer, format='PNG')
    for _ in range(2):  # exception must release the recovery lock
        with pytest.raises(AppError) as error:
            recover('empty.btw', b'', {'application': 'test'}, {'png': buffer.getvalue()}, [0, 0, 100, 100], {'w': 20, 'h': 20})
        assert error.value.code == 'btw.no_objects'


def test_ocr_failure_reports_stage_without_exposing_exception_text(monkeypatch, caplog):
    import app.btw_recovery as module
    secret = 'private-label-value-and-connection-password'
    monkeypatch.setattr(module, '_ocr', None)
    def broken_engine(**kwargs):
        raise RuntimeError(secret)
    with pytest.raises(AppError) as error:
        module._recognize(None, object, broken_engine)
    assert error.value.params == {'stage': 'ocr-model-load', 'error_type': 'RuntimeError'}
    assert secret not in str(error.value.to_json())
    assert secret not in caplog.text
    assert isinstance(error.value.__cause__, RuntimeError)


def test_ocr_inference_failure_is_distinguished(monkeypatch):
    import app.btw_recovery as module
    class NumpyStub:
        @staticmethod
        def array(image):
            return image
    def broken_inference(image):
        raise ValueError('sensitive label content')
    monkeypatch.setattr(module, '_ocr', broken_inference)
    with pytest.raises(AppError) as error:
        module._recognize(None, NumpyStub, object)
    assert error.value.params['stage'] == 'ocr-recognition'
    assert error.value.params['error_type'] == 'ValueError'
    assert 'sensitive' not in str(error.value)


@pytest.mark.parametrize('angle,expected', [(0, 0), (90, 90), (-90, 270), (180, 180)])
def test_legacy_zxing_orientation_recovers_qr_without_rotation_attribute(angle, expected):
    from types import SimpleNamespace as NS
    from app.btw_recovery import _barcode
    pos = NS(top_left=NS(x=10, y=10), top_right=NS(x=50, y=10),
             bottom_right=NS(x=50, y=50), bottom_left=NS(x=10, y=50))
    result = NS(format='QR Code', symbology_identifier=']Q1', valid=True,
                text='TEST-123', bytes=b'TEST-123', ec_level='M',
                position=pos, orientation=angle)
    assert not hasattr(result, 'rotation')
    element = _barcode(result, {'w': 50, 'h': 30}, (100, 100), 0)
    assert element['type'] == 'qr'
    assert element['value'] == 'TEST-123'
    assert element['rot'] == expected


def test_modern_zxing_does_not_access_deprecated_orientation():
    from app.btw_recovery import _barcode_rotation
    class Result:
        rotation = -90
        @property
        def orientation(self):
            raise AssertionError('Deprecated property must not be evaluated eagerly')
    assert _barcode_rotation(Result()) == 270


@pytest.mark.parametrize('result', [object(), type('Invalid', (), {'rotation': None})(),
    type('Invalid', (), {'rotation': float('nan')})(), type('Invalid', (), {'rotation': True})()])
def test_missing_or_invalid_barcode_angle_is_not_silently_zero(result):
    from app.btw_recovery import _barcode_rotation
    with pytest.raises((AttributeError, ValueError)):
        _barcode_rotation(result)
