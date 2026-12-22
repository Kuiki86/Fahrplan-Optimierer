"""Explicit event review; never clear issues without a decision."""
from collections import defaultdict
import re

def minute(t):
    if not isinstance(t,str) or not re.fullmatch(r'\d{1,2}:\d{2}',t): raise ValueError('Ungültige Uhrzeit')
    h,m=map(int,t.split(':'))
    if h>23 or m>59: raise ValueError('Ungültige Uhrzeit')
    return h*60+m

def finalize(draft, events, decisions, confirmed=False):
    if confirmed is not True: raise ValueError('Sichtprüfung erforderlich')
    if set(decisions)!=set(map(str,range(len(draft['issues'])))): raise ValueError('Offene Prüfpunkte')
    if any(not isinstance(v,str) or not v.strip() for v in decisions.values()): raise ValueError('Begründung fehlt')
    groups=defaultdict(list)
    for e in events:
        if not re.fullmatch(r'[A-Z0-9]{2,6}',e['code']) or e['week'] not in ('A','B','AB') or type(e['day']) is not int or not 0<=e['day']<5 or e['building'] not in ('B','C') or minute(e['start'])>=minute(e['end']): raise ValueError('Ungültiger Termin')
        for w in e['week']: groups[e['code'],w,e['day']].append(e)
    if not groups: raise ValueError('Keine Termine')
    expected={(r['code'],r['week'],r['day']) for r in draft['rows']}
    if not expected.issubset(groups): raise ValueError('Anwesenheitstag fehlt')
    rows=[]
    for (code,w,day),es in sorted(groups.items()):
        es=sorted(es,key=lambda e:minute(e['start']))
        if any(minute(a['end'])>minute(b['start']) for a,b in zip(es,es[1:])): raise ValueError('Terminüberschneidung')
        rows.append(dict(code=code,week=w,day=day,start=es[0]['start'],end=es[-1]['end'],building=es[0]['building'],end_building=es[-1]['building'],changes=sum(a['building']!=b['building'] for a,b in zip(es,es[1:])),events=es,early_duty=es[0].get('kind')=='early_duty',bus_duty=es[-1].get('kind')=='bus_duty'))
    return dict(rows=rows,issues=[],reviewed=True,review_log=decisions,sources=draft.get('sources',[]))
