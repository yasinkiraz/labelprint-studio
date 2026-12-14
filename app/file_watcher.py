"""Stable-file ingestion. Durable queue only: never implies a physical print succeeded."""
import csv
import io
import json
import os
import threading
import uuid
from pathlib import Path


def parse(text):
    rows = list(csv.reader(io.StringIO(text), delimiter='|'))
    jobs = []
    for row in rows:
        if not row or not any(row):
            continue
        if len(row) != 4 or not row[0].strip():
            raise ValueError('Beklenen: SABLON.lbl|URUN_KODU|SERI_NO|ADET')
        copies = int(row[3])
        if not 1 <= copies <= 10000:
            raise ValueError('Adet 1–10000 olmalı')
        jobs.append({'template': row[0], 'values': {'urun_kodu': row[1], 'seri_no': row[2]}, 'copies': copies})
    if not jobs:
        raise ValueError('Dosya boş')
    return jobs


class FileWatcher:
    def __init__(self, source, queue, validate):
        self.source, self.queue = Path(source), Path(queue)
        self.validate = validate
        self.stop_event = threading.Event()
        self.seen = {}

    def scan(self):
        self.queue.mkdir(parents=True, exist_ok=True)
        for path in self.source.iterdir():
            if not path.is_file() or path.suffix.lower() not in ('.txt', '.csv'):
                continue
            stat = path.stat()
            signature = (stat.st_size, stat.st_mtime_ns)
            if self.seen.get(path) != signature:
                self.seen[path] = signature
                continue
            # Claim before processing. Crash leaves a visible .processing file for review;
            # it is never automatically resent after an ambiguous failure.
            claimed = path.with_name(path.name + '.processing')
            os.rename(path, claimed)
            try:
                if stat.st_size > 1024 * 1024:
                    raise ValueError('Dosya çok büyük')
                jobs = parse(claimed.read_text(encoding='utf-8-sig'))
                for job in jobs:
                    self.validate(job['template'])
                dest = self.queue / (uuid.uuid4().hex + '.json')
                temp = dest.with_suffix('.tmp')
                temp.write_text(json.dumps({'status': 'pending', 'source': path.name, 'jobs': jobs}, ensure_ascii=False), encoding='utf-8')
                os.replace(temp, dest)
                folder = self.source / 'KuyrugaAlinanlar'
            except Exception as ex:
                folder = self.source / 'Hatalilar'
                folder.mkdir(exist_ok=True)
                (folder / (uuid.uuid4().hex + '.error.txt')).write_text(str(ex), encoding='utf-8')
            folder.mkdir(exist_ok=True)
            claimed.rename(folder / (uuid.uuid4().hex + '-' + path.name))
            self.seen.pop(path, None)

    def run(self):
        from .logs import LOG
        while not self.stop_event.wait(2):
            try:
                self.scan()
            except OSError:
                LOG.warning('Dosya kuyruğuna erişilemiyor')

    def start(self):
        threading.Thread(target=self.run, name='file-queue', daemon=True).start()
