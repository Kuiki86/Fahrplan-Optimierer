"""Non-destructive, confirmed day overrides; exact period mapping required."""
from copy import deepcopy

def apply(data, edits):
    out=deepcopy(data)
    rows={(r['code'],r['week'],r['day']):r for r in out['rows']}
    for key, edit in edits.items():
        if set(edit)-{'hin','ab','early','bus'}: raise ValueError('Nicht unterstuetzte Aenderungsoption')
        code,week,day=key.rsplit('-',2); key=(code,week,int(day))
        if key not in rows: raise ValueError('Unbekannter oder freier Tag')
        r=rows[key]
        if str(edit.get('hin'))=='0' or str(edit.get('ab'))=='0':
            if edit.get('early',r.get('early_duty',False)) or edit.get('bus',r.get('bus_duty',False)): raise ValueError('Keine Fahrt trotz Aufsicht')
            if str(edit.get('hin'))!=str(edit.get('ab')): raise ValueError('Beide Fahrten erforderlich')
            del rows[key]; continue
        for field,direction in [('start','hin'),('end','ab')]:
            if direction in edit:
                matches=[t for t,p in out.get('period_times',{}).get(direction,{}).items() if str(p)==str(edit[direction])]
                if len(matches)!=1: raise ValueError('Stundenzeit nicht eindeutig bestaetigt')
                r[field]=matches[0]
        if tuple(map(int,r['start'].split(':')))>tuple(map(int,r['end'].split(':'))): raise ValueError('Rueckfahrt vor Hinfahrt')
        for a,b in [('early','early_duty'),('bus','bus_duty')]:
            if a in edit:
                if type(edit[a]) is not bool: raise ValueError('Aufsicht ungueltig')
                r[b]=edit[a]
    out['rows']=list(rows.values())
    codes={r['code'] for r in out['rows']}
    for field in ('driver_preferences','driver_capacities'):
        if field in out: out[field]={k:v for k,v in out[field].items() if k in codes}
    return out

def replan(data, edits, previous, time_limit=30):
    from engine import solve, InfeasibleError
    from audit_engine import release, inspect
    from time import monotonic
    release(data,previous)
    updated=apply(data,edits)
    deadline=monotonic()+time_limit
    old={(r['code'],r['week'],r['day']):r for r in data['rows']}
    new={(r['code'],r['week'],r['day']):r for r in updated['rows']}
    affected={k for k in old.keys()|new.keys() if old.get(k)!=new.get(k)}
    assignments={(t['direction'],tuple(t['person'])):tuple(t['driver']) for t in previous['trips']}
    candidate=deepcopy(previous)
    candidate['trips']=[t for t in candidate['trips'] if tuple(t['person']) in new]
    candidate.pop('scores',None)
    report=inspect(updated,candidate)
    duty_changed=any(old[k].get(f,False)!=new[k].get(f,False) for k in old.keys() & new.keys() for f in ('early_duty','bus_duty'))
    if report['ok'] and not duty_changed:
        candidate.update(scores=report['scores'],status='feasible',proven_stages=0,changed_assignments=0,repair_scope='unchanged')
        release(updated,candidate)
        return updated,candidate
    # Keep unaffected days fixed first; then allow global changes.
    days={k[1:] for k in affected}
    for scope in ('days','global'):
        remaining=deadline-monotonic()
        if remaining<=0: break
        locked={k:j for k,j in assignments.items() if k[1] in new and j in new and k[1][1:] not in days} if scope=='days' else None
        try:
            result=solve(updated,time_limit=remaining if scope=='global' else remaining*.65,previous=previous,locked=locked,repair=True, duty_first=duty_changed)
        except (InfeasibleError,RuntimeError):
            continue
        release(updated,result)
        result['repair_scope']=scope
        result['local_proven_stages']=result['proven_stages']
        if scope=='days': result.update(status='feasible',proven_stages=0)
        return updated,result
    raise RuntimeError('Keine auditierte Reparatur im Zeitbudget; bisheriger Plan bleibt erhalten')
