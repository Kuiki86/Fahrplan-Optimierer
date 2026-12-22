#!/usr/bin/env python3
import hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'ORIGINAL_MANIFEST.json').read_text(encoding='utf-8'))
base=root/'original-openai'
def fnv(b):
    h=2166136261
    for x in b: h=((h^x)*16777619)&0xffffffff
    return h
actual={p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file()}
expected={x['path'] for x in manifest}
errors=[]
if actual!=expected: errors.append(f'Unexpected paths: {actual-expected}; missing: {expected-actual}')
for x in manifest:
    p=base/x['path']
    if not p.is_file(): continue
    b=p.read_bytes()
    if len(b)!=x['size_bytes'] or fnv(b)!=x['fnv1a32'] or hashlib.sha256(b).hexdigest()!=x['sha256']: errors.append(x['path'])
if errors: raise SystemExit('\n'.join(errors))
print(f'OK: {len(manifest)} original files verified')
