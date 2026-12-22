from engine import solve
from export_pdf import export
import fitz
from pathlib import Path
Path("/tmp/fp150").mkdir(exist_ok=True)
from pathlib import Path
rows=[]
for w in 'AB':
 for d in range(5):
  for i in range(30):
   g=(i//5+d+(w=='B' and i>=20))%3
   if d==1: g=0 if g==1 else g
   if d==3: g=1 if g==2 else g
   rows.append(dict(code=f'T{i+1:02}',week=w,day=d,start=['7:45','8:25','9:25'][g],end=['12:20','13:10','14:35'][g],building='BC'[i//5%2],end_building='BC'[i//5%2],changes=(i+d)%3))
data=dict(rows=rows,reviewed=True,issues=[],period_times={'hin':{'07:45':1,'08:25':2,'09:25':3},'ab':{'12:20':6,'13:10':7,'14:35':9}})
r=solve(data); print(r['status']); path='/mnt/data/Fahrplan_Muster_Zeilen.pdf'; export(data,r,path)
with fitz.open(path) as doc:
 for i,p in enumerate(doc):
  print(i,p.rect,len(p.get_text())); p.get_pixmap().save(f'/tmp/fp150/rows-{i}.png')
  for label in ('1. Hin:','2. Hin:','3. Hin:','6. Ab:','7. Ab:','9. Ab:'):
   hits=p.search_for(label)
   if hits: assert max(x.y0 for x in hits)-min(x.y0 for x in hits)<1, label
 print('PASS aligned rows')
