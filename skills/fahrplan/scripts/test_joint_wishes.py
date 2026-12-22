from change_store import plan
from engine import solve
from audit_engine import release
rows=[dict(code=c,week=w,day=0,start='07:45',end='13:10',building='B',changes=0) for c in ('A1','B1') for w in 'AB']
data=dict(rows=rows,reviewed=True,issues=[],period_times={'hin':{'07:45':1,'08:25':2},'ab':{'13:10':7}},driver_preferences={'B1':{'can_drive':False}})
b=solve(data)
r=[dict(key=f'{c}-A-0',duration='permanent',priority='flexible',edit={'hin':'2'}) for c in ('A1','B1')]
u,x=plan(data,b,r);release(u,x);assert x['wish_report']['maximum_proven'];assert len(x['wish_report']['accepted'])==2
print('joint wishes PASS')
