import random,time,json
from collections import Counter
from engine import solve,audit
from export_pdf import export
import fitz
for seed in (42,43,44):
 rng=random.Random(seed); rows=[]
 for w in 'AB':
  for d in range(5):
   for i in range(30):
    g=(i//5+d+(w=='B' and i>=20))%3
    rows.append(dict(code=f'T{i:02}',week=w,day=d,start=['07:45','08:25','09:25'][g],end=['12:20','13:10','14:35'][(g+(i//5)%2)%3],building='BC'[i//5%2],changes=rng.randrange(3),early_duty=g==0 and rng.random()<.45,bus_duty=rng.random()<.20))
 data=dict(rows=rows,reviewed=True,issues=[],driver_capacities={f'T{i:02}':3+i%3 for i in range(30)},driver_preferences={f'T{i:02}':dict(can_drive=i not in (4,14,24),target=2) for i in range(30)},period_times={'hin':{'07:45':1,'08:25':2,'09:25':3},'ab':{'12:20':6,'13:10':7,'14:35':9}})
 t=time.monotonic(); r=solve(data,time_limit=30); elapsed=time.monotonic()-t; audit(data,r)
 lookup={(x['code'],x['week'],x['day']):x for x in rows}; groups={}
 for x in r['trips']: groups.setdefault((x['direction'],tuple(x['driver'])),[]).append(tuple(x['person']))
 stats={}
 for direction,key in [('hin','early_duty'),('ab','bus_duty')]:
  gs=[v for (di,j),v in groups.items() if di==direction and any(lookup[p][key] for p in v)]
  stats[direction]=dict(duties=sum(x[key] for x in rows),cars=len(gs),mixed=sum(not all(lookup[p][key] for p in v) for v in gs),solo=sum(len(v)==1 for v in gs))
 path=f'/mnt/data/Belastungstest_Aufsicht_{seed}.pdf'; export(data,r,path)
 with fitz.open(path) as doc:
  blue=sum(s['color']==0x164EAD and 'Auto' in s['text'] for p in doc for b in p.get_text('dict')['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans']); pages=len(doc)
 print(json.dumps(dict(seed=seed,seconds=round(elapsed,2),status=r['status'],stages=r['proven_stages'],scores=r['scores'],stats=stats,pages=pages,blue=blue)),flush=True)
