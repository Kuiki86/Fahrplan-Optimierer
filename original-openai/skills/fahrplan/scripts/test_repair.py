from engine import solve
from changes import replan,apply
from audit_engine import release
from time import monotonic
rows=[dict(code=f'T{i}',week=w,day=d,start='07:45',end='13:10',building='B',changes=0) for w in 'AB' for d in range(5) for i in range(30)]
data=dict(rows=rows,reviewed=True,issues=[],period_times={'hin':{'07:45':1,'08:25':2},'ab':{'13:10':7}})
b=solve(data); print('baseline',b['status'],flush=True)
for n in (1,5,15):
 edits={f'T{i}-A-0':{'hin':'2','early':True} for i in range(n)}
 t=monotonic(); u,r=replan(data,edits,b,time_limit=15); release(u,r)
 old={(x['direction'],tuple(x['person'])):tuple(x['driver']) for x in b['trips']}
 assert all(old[x['direction'],tuple(x['person'])]==tuple(x['driver']) for x in r['trips'] if tuple(x['person'])[1:]!=('A',0))
 print(n,round(monotonic()-t,2),r['changed_assignments'],r['repair_scope'],flush=True)
try: apply(data,{'T0-A-0':{'hin':'0','ab':'0','early':True}})
except ValueError: pass
else: raise AssertionError('duty contradiction')
