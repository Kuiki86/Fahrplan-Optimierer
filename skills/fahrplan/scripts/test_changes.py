from changes import apply,replan
from engine import solve
from copy import deepcopy
rows=[dict(code=f'T{i}',week=w,day=d,start='07:45',end='13:10',building='B',changes=0) for w in 'AB' for d in range(2) for i in range(4)]
data=dict(rows=rows,reviewed=True,issues=[],period_times={'hin':{'07:45':1,'08:25':2},'ab':{'13:10':7}})
original=deepcopy(data); baseline=solve(data)
updated,r=replan(data,{'T0-A-1':{'hin':'2','ab':'7','early':True}},baseline)
assert data==original and updated['rows'][4]['start']=='08:25' and updated['rows'][4]['early_duty']
assert r['repair_scope'] in ('days','unchanged','global')
_,same=replan(data,{},baseline); assert same['changed_assignments']==0
try: apply(data,{'T0-A-1':{'hin':'9'}})
except ValueError: pass
else: raise AssertionError('unknown period accepted')
print('PASS overrides, original, stability, unknown period')
