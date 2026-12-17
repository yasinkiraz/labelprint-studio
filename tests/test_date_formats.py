import shutil
import subprocess
from pathlib import Path

import pytest


def test_browser_date_formats():
    node = shutil.which('node')
    if not node:
        pytest.skip('Node required for date formatter tests')
    subprocess.run([node, str(Path(__file__).with_suffix('.cjs'))], check=True,
                   capture_output=True, text=True)
