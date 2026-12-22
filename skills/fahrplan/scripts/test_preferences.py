from engine import solve,audit
rows=[dict(code=c,week='A',day=d,start='8:00',end='13:00',building='B',changes=0) for c in ('AA','BB','CC') for d in range(3)]
data=dict(rows=rows,reviewed=True,issues=[],driver_preferences={'AA':{'can_drive':False},'BB':{'fixed':[0],'excluded':[1]},'CC':{'target':1}})
r=solve(data); audit(data,r)
assert all(t['driver'][0]!='AA' for t in r['trips'])
assert any(t['driver']==('BB','A',0) for t in r['trips'])
assert all(t['driver']!=('BB','A',1) for t in r['trips'])
print('PASS preferences and solo objective')
