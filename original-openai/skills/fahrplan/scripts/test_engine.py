from engine import solve,audit
from copy import deepcopy
rows=[dict(code=f'T{i}',week=w,day=d,start='7:45',end='12:20',building='C' if i<2 else 'B',changes=3 if i==0 and d<2 else 0) for w in 'AB' for d in range(4) for i in range(4)]
data=dict(rows=rows,reviewed=True,issues=[])
r=solve(data);assert r['scores'][0]==0;assert r['scores'][1]==0;assert r['scores'][5]==-12
assert all(v==2 for v in audit(data,r)['fahrtage'].values())
bad=deepcopy(r);bad['trips'].pop()
try: audit(data,bad)
except AssertionError: pass
else: raise AssertionError('missing trip accepted')
try: solve(dict(data,reviewed=False))
except ValueError: pass
else: raise AssertionError('unreviewed data accepted')
print('PASS: fairness, building separation, mobility, missing trip, review gate')
