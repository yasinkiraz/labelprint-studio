import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.errors import AppError
from app.file_watcher import FileWatcher, parse
from app.printer_router import resolve, zpl_job, print_pages
from app.erp_connector import fetch


def test_routing_uses_profile():
    profiles = {'Hat1': {'method': 'driver', 'printer': 'Zebra'}}
    resolved = resolve({'target_printer': 'Hat1'}, profiles)
    assert resolved == profiles['Hat1']
    resolved['printer'] = 'changed'
    assert profiles['Hat1']['printer'] == 'Zebra'
    with pytest.raises(AppError):
        resolve({}, profiles)


def test_zpl_raster_and_network():
    pages = [{'w': 8, 'h': 1, 'bits': b'\x80', 'copies': 2}]
    assert b'^GFA,1,1,1,80^FS^PQ2^XZ' in zpl_job(pages, {})
    with patch('app.printing.send_tcp', return_value=50) as tcp:
        assert print_pages(pages, {'method': 'network', 'language': 'zpl', 'host': 'printer'})['ok']
        assert tcp.call_args.args[:2] == ('printer', 9100)
    with pytest.raises(AppError):
        zpl_job([{'w': 8, 'h': 2, 'bits': b''}], {})


def test_queue_stable_and_invalid(tmp_path):
    source = tmp_path / 'in'
    source.mkdir()
    queue = tmp_path / 'queue'
    (source / 'a.txt').write_text('label.lbl|ABC|001|2', encoding='utf-8')
    watcher = FileWatcher(source, queue, lambda name: None)
    watcher.scan()
    assert not list(queue.glob('*.json'))
    watcher.scan()
    data = json.loads(next(queue.glob('*.json')).read_text())
    assert data['status'] == 'pending'
    assert data['jobs'][0]['copies'] == 2
    watcher.scan()
    assert len(list(queue.glob('*.json'))) == 1
    (source / 'bad.csv').write_text('invalid')
    watcher.scan()
    watcher.scan()
    assert list((source / 'Hatalilar').glob('*.csv'))


@pytest.mark.parametrize('text', ['', 'x|y|z|0', 'x|y|z|10001', 'a|b'])
def test_invalid_queue(text):
    with pytest.raises(ValueError):
        parse(text)


def test_erp_disabled():
    with pytest.raises(AppError, match='yapılandırılmamış'):
        fetch({}, '123')
    with pytest.raises(AppError):
        fetch({}, '')


def test_erp_sanitizes_errors():
    with pytest.raises(AppError) as error:
        fetch({'kind': 'rest', 'url': 'http://secret.invalid'}, '123')
    assert 'secret' not in str(error.value)


def test_operator_cannot_mutate_library_or_bypass_routing(monkeypatch):
    import threading
    import urllib.request
    import urllib.error
    from types import SimpleNamespace
    from http.server import ThreadingHTTPServer
    from app.server import make_handler
    monkeypatch.setenv('LABELPRINT_ADMIN_TOKEN', 'admin-test')
    monkeypatch.setenv('LABELPRINT_OPERATOR_TOKEN', 'operator-test')
    app = SimpleNamespace(enterprise={}, route=lambda *args: {'ok': True})
    server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(app))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for path in ['/api/library/save', '/api/print', '/api/settings/get', '/api/printer/command']:
            req = urllib.request.Request(f'http://127.0.0.1:{server.server_port}{path}', data=b'{}',
                                         headers={'Authorization': 'Bearer operator-test'})
            with pytest.raises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(req)
            assert error.value.code == 403
        req = urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/library/tree',
                                     headers={'Authorization': 'Bearer operator-test'})
        with urllib.request.urlopen(req) as response:
            assert response.status == 200
    finally:
        server.shutdown()
        server.server_close()
