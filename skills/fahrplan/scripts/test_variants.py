from variants import variants
from engine import audit
rows=[dict(code=f'T{i}',week=w,day=d,start='7:45',end='12:20',building='B',changes=0) for w in 'AB' for d in range(4) for i in range(4)]
data=dict(rows=rows,reviewed=True,issues=[])
r=variants(data); assert r['complete']; assert len(r['variants'])>=2
for v in r['variants']: audit(data,v['result'])
a=next(v for v in r['variants'] if 'balanced' in v['profiles']); b=next(v for v in r['variants'] if 'efficient' in v['profiles']); assert a['metrics']['target_deviation']==0; assert b['metrics']['vehicle_days']<a['metrics']['vehicle_days']
s=variants(dict(data,rows=rows[:1]));assert len(s['variants'])==1 and len(s['variants'][0]['profiles'])==3
print('PASS variants, tradeoff, audit, deduplication')
