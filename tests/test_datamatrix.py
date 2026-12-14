"""Optional Node encoder and independent ZXing decoder checks."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def fixtures():
    node = shutil.which('node')
    if not node:
        pytest.skip('Node is needed for the bundled browser encoder tests')
    result = subprocess.run([node, str(ROOT / 'tests/test_datamatrix.cjs'), '--fixtures'],
                            cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def test_bundled_datamatrix_encoder():
    assert len(fixtures()) == 2


def test_independent_datamatrix_decode():
    zxing = pytest.importorskip('zxingcpp')
    Image = pytest.importorskip('PIL.Image')
    for matrix, expected, identifier in zip(fixtures(),
            [b'ABC123', b'01095060001343521727010110LOT123\x1d21SER001'], [']d1', ']d2']):
        image = Image.new('L', (matrix['width'] + 4, matrix['height'] + 4), 255)
        for y in range(matrix['height']):
            for x in range(matrix['width']):
                if matrix['pixels'][y * matrix['width'] + x]:
                    image.putpixel((x + 2, y + 2), 0)
        result = zxing.read_barcode(image.resize((image.width * 8, image.height * 8), Image.Resampling.NEAREST))
        assert result is not None
        assert result.symbology_identifier == identifier
        assert result.bytes == expected
