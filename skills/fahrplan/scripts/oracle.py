"""Independent exhaustive enumeration for tiny instances; no MILP calls."""
from duties import duty
from itertools import product
from collections import Counter,defaultdict
from engine import capacities,preferences,minutes
ORDERS={'balanced':[0,1,6,2,3,4,5],'fair':[0,4,1,6,2,3,5],'efficient':[3,6,2,0,1,4,5]}
def exhaustive(data,profile='balanced'):
 rows=data['rows']; n=len(rows)
 if n>8: raise ValueError('Oracle maximal 8 Tagesdatensätze')
 caps=capacities(data); prefs=preferences(data); best=None; bestscore=None
 for bits in product((0,1),repeat=n):
  ds=[i for i in range(n) if bits[i]]
  if any((bits[i] and (not prefs[r['code']]['can_drive'] or r['day'] in prefs[r['code']]['excluded'])) or (not bits[i] and r['day'] in prefs[r['code']]['fixed']) for i,r in enumerate(rows)): continue
  legs=[]
  for field in ('start','end'):
   choices=[[i] if bits[i] else [j for j in ds if (r['week'],r['day'],minutes(r[field]))==(rows[j]['week'],rows[j]['day'],minutes(rows[j][field]))] for i,r in enumerate(rows)]
   valid=[]
   for a in product(*choices):
    count=Counter(a)
    if any(v>caps[rows[j]['code']] for j,v in count.items()): continue
    valid.append((sum(rows[i]['building']!=rows[j]['building'] for i,j in enumerate(a)),sum(v==1 and not (field=='end' and duty(rows[j],'ab')) for j,v in count.items()),sum(duty(rows[i],'hin' if field=='start' else 'ab')!=duty(rows[j],'hin' if field=='start' else 'ab') for i,j in enumerate(a))))
   legs.append(valid)
  counts=Counter((rows[i]['code'],rows[i]['week']) for i in ds)
  dev=sum(abs(counts[c,w]-prefs[c]['target']) for c,w in {(r['code'],r['week']) for r in rows})
  bal=sum(abs(counts[c,'A']-counts[c,'B']) for c in prefs)
  for h,a in product(*legs):
   score=[dev,h[0],h[1]+a[1],len(ds),bal,-sum(rows[i]['changes'] for i in ds),h[2]+a[2]]
   key=tuple(score[i] for i in ORDERS[profile])
   if best is None or key<best: best=key;bestscore=score
 return bestscore
