from engine import solve
from export_pdf import export
import fitz
from pathlib import Path
Path("/tmp/fp150").mkdir(exist_ok=True)
from collections import Counter
rows=[dict(code=f'T{i:02}',week=w,day=d,start='8:00',end='13:00',building='BC'[i%2],end_building='BC'[i%2],changes=(i+d)%3) for w in 'AB' for d in range(5) for i in range(30)]
data=dict(rows=rows,reviewed=True,issues=[],driver_capacities={f'T{i:02}':3+i%3 for i in range(30)})
r=solve(data); export(data,r,'/mnt/data/Fahrplan_Muster_30.pdf')
with fitz.open('/mnt/data/Fahrplan_Muster_30.pdf') as doc:
 print('pages',len(doc),'status',r['status']);
 for i,p in enumerate(doc):
  print(i+1,len(p.get_text()),p.rect); assert 'Montag' in p.get_text(); p.get_pixmap(matrix=fitz.Matrix(1,1)).save(f'/tmp/fp150/sample-{i+1}.png')
