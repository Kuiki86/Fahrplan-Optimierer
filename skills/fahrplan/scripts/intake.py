"""Conservative batch intake; unresolved evidence blocks release."""
import json, re, zipfile, tempfile, hashlib
from pathlib import Path
from collections import Counter

def batch(paths, parser):
    rows=[]; issues=[]; sources=[]; seen=set()
    def consume(p):
        digest=hashlib.sha256(p.read_bytes()).hexdigest()
        if digest in seen:
            issues.append({'type':'duplicate_pdf','source':digest[:12]}); return
        seen.add(digest)
        try:
            d=parser(p)
            if not d['rows']: raise ValueError('Keine Anwesenheit erkannt')
            rows.extend(d['rows']); issues.extend(d['issues']); sources.append(digest)
        except Exception as e:
            issues.append({'type':'unsupported_or_invalid_pdf','source':digest[:12],'error':type(e).__name__})
    for path in map(Path,paths):
        if path.suffix.lower()=='.pdf': consume(path)
        elif path.suffix.lower()=='.zip':
            try:
                with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as td:
                    entries=[i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith('.pdf')]
                    if not entries or len(entries)>200 or sum(i.file_size for i in entries)>100_000_000: raise ValueError('ZIP limits')
                    for n,i in enumerate(entries):
                        p=Path(td)/f'{n}.pdf'; p.write_bytes(z.read(i)); consume(p)
            except Exception as e: issues.append({'type':'invalid_zip','error':type(e).__name__})
        else: issues.append({'type':'unsupported_input'})
    for key,n in Counter((r['code'],r['week'],r['day']) for r in rows).items():
        if n>1: issues.append({'type':'duplicate_day','key':key})
    return dict(rows=rows,issues=issues,reviewed=False,sources=sources)
