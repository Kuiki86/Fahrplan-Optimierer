import json,sys
from engine import solve,audit
from conflicts import diagnose

def variants(data):
    out=[]; seen={}; failures=[]
    for profile in ('balanced','fair','efficient'):
        try: r=solve(data,profile)
        except RuntimeError as e:
            failures.append({'profile':profile,'error':str(e)}); continue
        audit(data,r)
        key=tuple(sorted((t['direction'],tuple(t['person']),tuple(t['driver'])) for t in r['trips']))
        if key in seen:
            seen[key]['profiles'].append(profile); continue
        entry={'profiles':[profile],'result':r,'metrics':dict(zip(('target_deviation','mixed_passengers','solo_legs','vehicle_days','week_imbalance','negative_building_changes','mixed_duty_passengers'),r['scores'])),'diagnosis':diagnose(data,r)}
        seen[key]=entry;out.append(entry)
    return {'variants':out,'failures':failures,'complete':not failures}
if __name__=='__main__':
    with open(sys.argv[1]) as f: print(json.dumps(variants(json.load(f)),ensure_ascii=False,indent=2))
