"""Evidence-based diagnostics; local candidates are not global feasibility proofs."""
from duties import duty
from collections import Counter, defaultdict
from engine import capacities, preferences, minutes, audit

def diagnose(data, result=None):
    caps=capacities(data); prefs=preferences(data)
    rows={(r['code'],r['week'],r['day']):r for r in data['rows']}
    def candidates(p,d):
        field='start' if d=='hin' else 'end'
        return [j for j,r in rows.items() if j[1:]==p[1:] and minutes(r[field])==minutes(rows[p][field]) and prefs[j[0]]['can_drive'] and j[2] not in prefs[j[0]]['excluded']]
    issues=[]
    for p in rows:
        for d in ('hin','ab'):
            if not candidates(p,d): issues.append(dict(kind='no_driver',person=p,direction=d,proof='no_eligible_time_match'))
    if result is None: return dict(issues=issues,scope='local_checks_only')
    audit(data,result)
    cars=defaultdict(list)
    for t in result['trips']: cars[t['direction'],tuple(t['driver'])].append(tuple(t['person']))
    counts=Counter((j[0],j[1]) for d,j in cars if d=='hin')
    for c,w in sorted({p[:2] for p in rows}):
        actual=counts[c,w]; target=prefs[c]['target']
        if actual!=target: issues.append(dict(kind='target_deviation',code=c,week=w,actual=actual,target=target,proof='not_established'))
    for (d,j),ps in cars.items():
        if len(ps)==1 and not (d=='ab' and duty(rows[j],d)):
            peers=[p for p in rows if p!=j and j in candidates(p,d)]
            issues.append(dict(kind='solo',driver=j,direction=d,compatible_peers=peers,proof='no_time_matched_passenger' if not peers else 'not_established'))
        if d=='hin' and len({rows[p]['building'] for p in ps})>1:
            issues.append(dict(kind='mixed_building',driver=j,passengers=ps,proof='not_established'))
    return dict(issues=issues,scope='audited_result_local_evidence')
