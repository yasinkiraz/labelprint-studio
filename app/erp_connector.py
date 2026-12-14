"""Optional ERP adapters. Credentials are environment references, never API settings."""
import os
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
import json
from .errors import AppError


def fetch(config, work_order):
    if not work_order or len(work_order) > 128:
        raise AppError('erp.input', 'Geçerli iş emri girin.')
    kind = config.get('kind')
    try:
        if kind == 'odbc':
            import pyodbc
            with pyodbc.connect(os.environ[config['connection_env']], timeout=5) as conn:
                cursor = conn.cursor()
                cursor.timeout = 10
                cursor.execute(config['query'], work_order)
                row = cursor.fetchone()
                data = dict(zip((d[0] for d in cursor.description), row)) if row else {}
        elif kind == 'rest':
            url = config['url']
            if urlsplit(url).scheme != 'https':
                raise ValueError('HTTPS required')
            # Endpoint is administrator-owned; the operator supplies only the lookup value.
            with urlopen(url + ('&' if '?' in url else '?') + urlencode({'work_order': work_order}), timeout=10) as response:
                data = json.loads(response.read(1024 * 1024))
        else:
            raise AppError('erp.disabled', 'ERP bağlantısı yapılandırılmamış.')
        if not isinstance(data, dict) or not data:
            raise AppError('erp.empty', 'İş emri bulunamadı.')
        mapping = config.get('mapping', {})
        return {key: str(data.get(column, '') or '') for key, column in mapping.items()} if mapping else {k: str(v) for k, v in data.items()}
    except AppError:
        raise
    except Exception:
        # Drivers may include credentials in exceptions. Never return/log their messages.
        raise AppError('erp.failed', 'ERP sorgusu başarısız. Sunucu bağlantı ayarlarını kontrol edin.') from None
