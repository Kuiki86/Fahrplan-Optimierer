from engine import solve,audit,capacities
rows=[dict(code=f'T{i}',week='A',day=0,start='8:00',end='13:00',building='B',changes=0) for i in range(4)]
data=dict(rows=rows,reviewed=True,issues=[],driver_capacities={'T0':3})
assert capacities(data)=={'T0':3,'T1':4,'T2':4,'T3':4}
def trips(driver):
 return dict(trips=[dict(direction=d,person=(r['code'],'A',0),driver=(driver,'A',0)) for d in ('hin','ab') for r in rows])
audit(data,trips('T1'))
try: audit(data,trips('T0'))
except AssertionError: pass
else: raise AssertionError('overload accepted')
audit(data,solve(data))
for d in (dict(data,capacity=3),dict(data,driver_capacities={'T9':3}),dict(data,driver_capacities={'T0':6})):
 try: capacities(d)
 except ValueError: pass
 else: raise AssertionError('invalid capacity accepted')
print('PASS individual capacity, passenger exception, global rejection')

rows.append(dict(rows[0],code='T4'))
van=dict(data,driver_capacities={'T0':5})
assert capacities(van)['T0']==5
audit(van,trips('T0'))
audit(van,solve(van))
assert capacities(dict(van,driver_capacities={'T0':4}))['T0']==4
print('PASS van capacity and explicit default')
