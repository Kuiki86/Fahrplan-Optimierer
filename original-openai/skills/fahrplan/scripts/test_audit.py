from copy import deepcopy
from engine import solve
from audit_engine import inspect,release,AuditError
rows=[dict(code=c,week=w,day=0,start='8:00',end='13:00',building='B',changes=0) for w in ('A','B') for c in ('AA','BB','CC','DD')]
data=dict(rows=rows,reviewed=True,issues=[])
r=solve(data)
if not release(data,r)['ok']: raise RuntimeError('valid rejected')
def reject(d,x):
    if inspect(d,x)['ok']: raise RuntimeError('invalid accepted')
for mode in ('missing','duplicate','week','score','direction','driver'):
    x=deepcopy(r)
    if mode=='missing': x['trips'].pop()
    if mode=='duplicate': x['trips'].append(x['trips'][0])
    if mode=='week': x['trips'][0]['person']=('AA','X',0)
    if mode=='score': x['scores'][0]+=1
    if mode=='direction': x['trips'][0]['direction']='bad'
    if mode=='driver': x['trips'][0]['driver']=('ZZ','A',0)
    reject(data,x)
j=next(t['driver'] for t in r['trips'])
reject(dict(data,driver_preferences={j[0]:{'can_drive':False}}),r)
reject(dict(data,reviewed=False),r)
x=deepcopy(r); x.pop('scores')
try: release(data,x)
except AuditError: pass
else: raise RuntimeError('release without scores')
print('PASS independent audit and release mutations')
