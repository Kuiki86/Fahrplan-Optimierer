from change_store import select,save,load,plan
from engine import solve
from tempfile import TemporaryDirectory
from pathlib import Path
rows=[dict(code=c,week=w,day=0,start='07:45',end='13:10',building='B',changes=0) for c in ('A1','B1') for w in 'AB']
data=dict(rows=rows,reviewed=True,issues=[],period_times={'hin':{'07:45':1,'08:25':2},'ab':{'13:10':7}})
r=[dict(key='A1-A-0',duration='once',date='2026-12-07',priority='fixed',edit={'hin':'2'})]
assert not select(r)[0] and not select(r,'2026-12-14','B')[0]
assert select(r,'2026-12-07','A')[0]
with TemporaryDirectory() as d:
 p=Path(d)/'changes.json';save(p,r);assert load(p)==r
b=solve(data);u,x=plan(data,b,r,'2026-12-07','A');assert u['rows'][0]['start']=='08:25' and data['rows'][0]['start']=='07:45'
f=[dict(key='A1-A-0',duration='permanent',priority='flexible',edit={'hin':'99'})]
u,x=plan(data,b,f);assert x['wish_report']['not_accepted'] and u==data
print('ledger, date, fixed, flexible rejection OK')
