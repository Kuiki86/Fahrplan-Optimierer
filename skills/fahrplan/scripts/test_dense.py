from engine import solve,audit
import time
for n in (10,30,40):
 rows=[dict(code=f'T{i}',week=w,day=d,start='8:00',end='13:00',building='BC'[i%2],changes=(i+d)%3) for w in 'AB' for d in range(5) for i in range(n)]
 data=dict(rows=rows,reviewed=True,issues=[],driver_capacities={f'T{i}':3+i%3 for i in range(n)})
 t=time.monotonic();r=solve(data,time_limit=30);audit(data,r);print(n,round(time.monotonic()-t,2),r['status'],r['proven_stages'],r['scores'],flush=True)
