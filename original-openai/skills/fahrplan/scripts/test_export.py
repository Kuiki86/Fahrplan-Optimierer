from engine import solve
from export_pdf import export
from audit_engine import AuditError
from tempfile import TemporaryDirectory
from pathlib import Path
import fitz
rows=[dict(code=c,week=w,day=d,start='8:00',end='13:00',building='C',end_building='C',changes=0) for w in ('A','B') for d in range(5) for c in ('AA','BB','CC','DD')]
data=dict(rows=rows,reviewed=True,issues=[]); r=solve(data)
with TemporaryDirectory() as tmp:
    p=Path(tmp)/'test.pdf'; export(data,r,p)
    with fitz.open(p) as doc:
        assert len(doc)==2
        assert all('Montag' in page.get_text() and 'Auto' in page.get_text() for page in doc)
    r['trips'].pop(); bad=Path(tmp)/'bad.pdf'
    try: export(data,r,bad)
    except AuditError: assert not bad.exists()
    else: raise RuntimeError('invalid export')
print('PASS PDF and audit gate')
