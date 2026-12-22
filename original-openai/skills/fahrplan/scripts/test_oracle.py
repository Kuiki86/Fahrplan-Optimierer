from oracle import exhaustive
from engine import solve,audit
import random,time
rng=random.Random(137)
for case in range(12):
 rows=[dict(code=f'T{i}',week='A',day=0,start=rng.choice(['8:00','9:00']),end=rng.choice(['12:00','13:00']),building=rng.choice(['B','C']),changes=rng.randrange(3)) for i in range(5)]
 data=dict(rows=rows,reviewed=True,issues=[],driver_capacities={'T0':3,'T1':5})
 for p in ('balanced','fair','efficient'):
  assert solve(data,p)['scores']==exhaustive(data,p),(case,p)
print('PASS 36 exhaustive comparisons')
for n in (5,10,20,40):
 # staggered cohorts; not a worst-case dense instance
 rows=[dict(code=f'T{i}',week=w,day=d,start=f'{8+i//5}:00',end=f'{13+i//5}:00',building='BC'[i%2],changes=i%3) for w in 'AB' for d in range(2) for i in range(n)]
 data=dict(rows=rows,reviewed=True,issues=[]); t=time.monotonic(); r=solve(data);audit(data,r);print(n,round(time.monotonic()-t,2),r['scores'],flush=True)
