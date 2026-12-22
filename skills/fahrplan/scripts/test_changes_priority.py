"""V1.5.6: Option changes_priority (Gebäudewechsel direkt nach dem Fahrtag-Ziel).
Ohne Option identisch zu V1.5.5; mit Option nie schlechter beim Fahrtag-Ziel und nie weniger Gebäudewechsel an Fahrtagen."""
import random
from engine import solve
from audit_engine import release

rng = random.Random(7)
rows = []
codes = ['T%02d' % i for i in range(10)]
for i, c in enumerate(codes):
    for w in 'AB':
        for d in range(5):
            s = rng.choice(['07:45', '08:30']); e = rng.choice(['13:10', '13:55'])
            ch = rng.choice([0, 0, 1, 2, 3])
            rows.append(dict(code=c, week=w, day=d, start=s, end=e, building=rng.choice('BC'), end_building=rng.choice('BC'),
                             changes=ch, early_duty=False, bus_duty=False))
data = dict(rows=rows, reviewed=True, issues=[])
base = solve(data, time_limit=30)
again = solve(data, time_limit=30, changes_priority=False)
assert base['scores'] == again['scores'], 'Standard muss unverändert bleiben'
pri = solve(data, time_limit=30, changes_priority=True)
release(data, base); release(data, pri)
assert pri['scores'][0] == base['scores'][0], 'Fahrtag-Ziel bleibt erste Stufe'
assert pri['scores'][5] <= base['scores'][5], (pri['scores'], base['scores'])
print('PASS changes_priority', base['scores'], pri['scores'], base['status'], pri['status'])
