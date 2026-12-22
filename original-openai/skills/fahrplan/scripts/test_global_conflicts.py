from engine import solve
from global_conflicts import verify
r=dict(code='ABC',week='A',day=0,start='08:00',end='13:00',building='B',changes=0)
data=dict(rows=[r],reviewed=True,issues=[])
result=solve(data)
a=verify(data,result)
assert len(a)==3 and all(i['classification']=='unvermeidbar' for i in a),a
assert all(i['classification']=='ungeklaert' for i in verify(data,result,0))
print('PASS: infeasibility and expired budget')
