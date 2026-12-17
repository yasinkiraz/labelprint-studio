"""Server-owned printer profiles; template routing never trusts operator settings."""
from . import printing
from .errors import AppError


def resolve(label, profiles):
    if label.get('meta', {}).get('importMode') in ('btw-static-preview', 'btw-editable-recovery'):
        raise AppError("btw.kiosk", "Unverified BTW recovery drafts cannot be used in ERP/kiosk printing; use the designer to review and print")
    target = label.get('target_printer')
    if not target or target not in profiles:
        raise AppError('router.target', 'Şablon için geçerli target_printer tanımlayın.')
    settings = dict(profiles[target])
    if settings.get('method') not in ('driver', 'tspl', 'network'):
        raise AppError('router.method', 'Desteklenmeyen baskı yöntemi.')
    return settings


def zpl_job(pages, settings):
    chunks = []
    for page in pages:
        w, h = int(page['w']), int(page['h'])
        bits = page['bits']
        size = ((w + 7) // 8) * h
        if len(bits) != size:
            raise printing.PrintError('print.bad_bitmap', 'The image data has the wrong size')
        if settings.get('invert'):
            bits = bytes(b ^ 255 for b in bits)
        chunks.append(f'^XA^PW{w}^LL{h}^FO0,0^GFA,{size},{size},{(w+7)//8},'.encode()
                      + bits.hex().upper().encode()
                      + f"^FS^PQ{int(page.get('copies', 1))}^XZ".encode())
    return b''.join(chunks)


def print_pages(pages, settings, name='Label'):
    if settings.get('method') == 'driver' or settings.get('language', 'tspl') == 'tspl':
        return printing.print_pages(pages, settings, name)
    if settings.get('language') != 'zpl':
        raise AppError('router.language', 'Bu komut dili desteklenmiyor; Windows driver kullanın.')
    data = zpl_job(pages, settings)
    if settings.get('method') == 'network':
        count = printing.send_tcp(settings['host'], int(settings.get('port', 9100)), data)
    else:
        count = printing.send_raw(printing.resolve_printer(settings['printer']), data, name)
    return {'ok': True, 'bytes': count}
