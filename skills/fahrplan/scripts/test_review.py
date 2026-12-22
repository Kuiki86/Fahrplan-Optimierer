from review import finalize
from engine import parse,solve
from intake import batch
from pathlib import Path
import tempfile,zipfile,sys
p=Path(sys.argv[1]); d=parse(p)
assert len(d['rows'])==10
assert {i['label'] for i in d['issues']} >= {'HofAB','GebB','Jg.10','C-HuT-1.T'}
with tempfile.TemporaryDirectory() as td:
 z=Path(td)/'real.zip'
 with zipfile.ZipFile(z,'w') as f:f.write(p,'schedule.pdf')
 assert batch([z],parse)['rows']==d['rows']
e=[dict(code='ABC',week='AB',day=0,start='07:30',end='07:45',building='B'),dict(code='ABC',week='AB',day=0,start='07:45',end='12:20',building='C')]
draft=dict(rows=[],issues=[{}]); r=finalize(draft,e,{'0':'Aufsicht bestätigt'},True)
assert len(r['rows'])==2 and all(x['start']=='07:30' and x['changes']==1 for x in r['rows']); solve(r)
for events,decisions,confirmed in [(e,{},True),(e,{'0':'ok'},False),(e+[e[0]],{'0':'ok'},True)]:
 try: finalize(draft,events,decisions,confirmed)
 except ValueError: pass
 else: raise AssertionError('review gate')
print('PASS: real PDF, real ZIP, duty integration, AB expansion, mobility, review gate, overlap, solver integration')
