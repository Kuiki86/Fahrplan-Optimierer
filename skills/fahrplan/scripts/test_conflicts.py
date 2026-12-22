from conflicts import diagnose
from engine import solve
r=dict(code='ABC',week='A',day=0,start='08:00',end='13:00',building='B',changes=0)
d=dict(rows=[r],reviewed=True,issues=[])
x=diagnose(d,solve(d)); assert sum(i['kind']=='solo' for i in x['issues'])==2
assert any(i['kind']=='target_deviation' for i in x['issues'])
d['driver_preferences']={'ABC':{'can_drive':False}}
assert len(diagnose(d)['issues'])==2
print('conflicts OK')
