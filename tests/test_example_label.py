"""The reconstructed example is editable and compatible with Library."""
import json
import re
from pathlib import Path

from app.library import Library


def test_lehim_fifo_example(tmp_path):
    source = Path(__file__).resolve().parents[1] / 'examples' / 'lehim-fifo.lbl'
    label = json.loads(source.read_text(encoding='utf-8'))
    assert label['page']['w'] == 104
    assert label['page']['h'] == 50.8
    assert len(label['elements']) == 10
    names = {v['name'] for v in label['variables']}
    tokens = set()
    for element in label['elements']:
        assert element['type'] == 'text'
        assert element['x'] >= 0 and element['y'] >= 0
        assert element['x'] + element['w'] <= label['page']['w']
        assert element['y'] + element['h'] <= label['page']['h']
        tokens.update(re.findall(r'\{(\w+)\}', element['html']))
    assert tokens == names
    library = Library(tmp_path)
    path, uid = library.save('Lehim FIFO', label, None)
    loaded = library.read(path)
    assert loaded['uid'] == uid
    assert loaded['variables'] == label['variables']
