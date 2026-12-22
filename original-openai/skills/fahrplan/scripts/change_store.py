"""Portable, explicit change ledger; original data is never overwritten."""
from copy import deepcopy
from datetime import date
from pathlib import Path
import json, os, tempfile
from time import monotonic
from changes import apply, replan
from audit_engine import release

def save(path, records):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,delete=False) as f:
        tmp=f.name; json.dump({'schema':1,'records':records},f,ensure_ascii=False,indent=2)
    try: os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def load(path):
    obj=json.loads(Path(path).read_text(encoding='utf8'))
    if obj['schema']!=1 or not isinstance(obj['records'],list): raise ValueError('Unbekanntes Aenderungsformat')
    return obj['records']

def select(records, monday=None, week=None):
    if monday is not None:
        monday=date.fromisoformat(monday)
        if monday.weekday()!=0 or week not in ('A','B'): raise ValueError('Montag und bestaetigte A/B-Woche erforderlich')
    fixed={}; flexible={}
    for r in records:
        if r['priority'] not in ('fixed','flexible') or r['duration'] not in ('permanent','both','once'): raise ValueError('Unbekannte Option')
        code,w,d=r['key'].rsplit('-',2)
        if w not in ('A','B') or d not in tuple(map(str,range(5))): raise ValueError('Ungueltiger Tag')
        if r['duration']=='once':
            when=date.fromisoformat(r['date'])
            if when.weekday()!=0: raise ValueError('Datum muss Montag sein')
            if when!=monday or w!=week: continue
        for target in ('A','B') if r['duration']=='both' else (w,):
            key=f'{code}-{target}-{d}'
            dest=fixed if r['priority']=='fixed' else flexible
            dest.setdefault(key,{}).update(r['edit'])
    for key in flexible.keys() & fixed.keys():
        flexible[key]={k:v for k,v in flexible[key].items() if k not in fixed[key]}
    return fixed,{k:v for k,v in flexible.items() if v}

def plan(data, previous, records, monday=None, week=None, time_limit=30):
    """Search descending cardinalities; retain audited incumbent on timeout."""
    from itertools import combinations
    from engine import InfeasibleError
    deadline=monotonic()+time_limit
    fixed,flex=select(records,monday,week)
    current,result=replan(data,fixed,previous,time_limit=max(.01,(deadline-monotonic())*(.5 if flex else 1)))
    keys=sorted(flex); valid=[]; rejected={}
    for key in keys:
        try: apply(current,{key:flex[key]})
        except ValueError as e: rejected[key]=str(e)
        else: valid.append(key)
    best_data,best=current,result; accepted=(); attempts=0
    # Bounded search, including jointly feasible wishes; no false proof on solver timeout.
    for size in range(len(valid),0,-1):
        found=False
        for subset in combinations(valid,size):
            remaining=deadline-monotonic()
            if remaining<=.05 or attempts>=128: break
            attempts+=1
            try:
                updated,new=replan(current,{k:flex[k] for k in subset},result,time_limit=min(remaining, max(.05,remaining*.6)))
                release(updated,new)
            except (ValueError,RuntimeError,InfeasibleError): continue
            best_data,best,accepted=updated,new,subset; found=True; break
        if found or deadline-monotonic()<=.05 or attempts>=128: break
    for key in keys:
        if key not in accepted: rejected.setdefault(key,'Nicht in gefundener Teilmenge; keine Unmoeglichkeitsbescheinigung')
    release(best_data,best)
    best['wish_report']={'accepted':list(accepted),'not_accepted':rejected,'method':'bounded descending subset search','attempts':attempts,'maximum_proven':len(accepted)==len(keys)}
    return best_data,best
