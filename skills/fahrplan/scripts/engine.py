from duties import duty
import json,sys,re
from collections import defaultdict,Counter
from pathlib import Path

def parse(path):
 import fitz
 days=['Montag','Dienstag','Mittwoch','Donnerstag','Freitag']; out=[]; issues=[]
 with fitz.open(path) as doc:
  for p in doc:
   words=p.get_text('words'); headers=[next(w for w in words if w[4]==d) for d in days]; xs=[(w[0]+w[2])/2 for w in headers]; step=(xs[-1]-xs[0])/4; left=xs[0]-step/2; top=headers[0][1]; code=next(w[4] for w in sorted(words,key=lambda w:w[0]) if top-30<w[1]<top-10 and w[0]<left and re.fullmatch('[A-Z]{2,6}',w[4])); rows=[]
   for w in words:
    if w[0]<left and w[1]>top and re.fullmatch(r'\d{1,2}',w[4]):
     times=sorted([t for t in words if t[0]<left and abs(t[1]-w[1])<12 and re.fullmatch(r'\d{1,2}:\d{2}',t[4])],key=lambda t:t[1]);
     if len(times)==2: rows.append((int(w[4]),w[1]+6,times[0][4],times[1][4]))
   if len(rows)<6: raise ValueError('Unbekanntes Stundenraster')
   seen=set(); events=[]
   for d in p.get_drawings():
    r=d['rect']; f=d['fill']; day=min(range(5),key=lambda i:abs(xs[i]-(r.x0+r.x1)/2))
    if not f or not .35*step<r.width<1.1*step or abs((r.x0+r.x1)/2-xs[day])+r.width/2>step*.53 or r.y0<top+10: continue
    slots=[s for s in rows if r.y0<s[1]<r.y1]; key=(day,tuple(s[0] for s in slots))
    if not slots: continue
    tokens=[w[4] for w in words if r.x0<(w[0]+w[2])/2<r.x1 and r.y0<(w[1]+w[3])/2<r.y1]
    if not tokens: continue
    signature=(key,tuple(round(v,1) for v in r),tuple(tokens),tuple(f))
    if signature in seen: continue
    seen.add(signature)
    markers=set(tokens)&{'WA','WB'}
    week='A' if markers=={'WA'} else 'B' if markers=={'WB'} else 'AB'
    building='C' if (f[0]>.9 and f[1]>.9 and f[2]<.85) or any(re.fullmatch(r'C\d+|Con\d+',t) for t in tokens) else 'B' if any(re.fullmatch(r'[AB]\d+',t) for t in tokens) else '?'
    if len(markers)>1 or (r.width<.8*step and not markers):
     issues.append(dict(code=code,day=day,label='Mehrdeutige Woche',slots=key[1])); continue
    if building=='?': issues.append(dict(code=code,day=day,label='Unbekanntes Gebäude',slots=key[1]))
    events.append(dict(day=day,week=week,start=slots[0][2],end=slots[-1][3],building=building,slots=key[1]))
   for i,e in enumerate(events):
    for other in events[:i]:
     if e['day']==other['day'] and set(e['week'])&set(other['week']) and set(e['slots'])&set(other['slots']):
      issues.append(dict(code=code,day=e['day'],label='Überlagerte Termine',slots=e['slots']))
   # Duty boxes require human confirmation, never silently omit.
   for w in words:
    if left<w[0]<xs[-1]+step/2 and top<w[1]<p.rect.height and re.search(r'Hof|Geb|HuT|Jg\.|Bus|Aufsicht',w[4]):
     issue=dict(code=code,day=min(range(5),key=lambda i:abs(xs[i]-(w[0]+w[2])/2)),label=w[4],y=round(w[1],1));
     gaps=[(a,b) for a,b in zip(rows,rows[1:]) if a[3]!=b[2] and a[1]+10<w[1]<b[1]]
     if gaps: issue.update(candidate_start=gaps[0][0][3],candidate_end=gaps[0][1][2])
     if issue not in issues: issues.append(issue)
   for week in 'AB':
    for day in range(5):
     es=sorted([e for e in events if e['day']==day and week in e['week']],key=lambda e:minutes(e['start']));
     if es: out.append(dict(code=code,week=week,day=day,start=es[0]['start'],end=es[-1]['end'],building=es[0]['building'],end_building=es[-1]['building'],changes=sum(a['building']!=b['building'] for a,b in zip(es,es[1:]) if '?' not in (a['building'],b['building'])),events=es))
 return dict(rows=out,issues=issues,reviewed=False)
def minutes(t):
 h,m=map(int,t.split(':')); return 60*h+m

def capacities(data):
 default=data.get('capacity',4)
 overrides=data.get('driver_capacities',{})
 codes={r['code'] for r in data['rows']}
 if type(default) is not int or default != 4: raise ValueError('Globale Kapazität muss 4 sein')
 if not isinstance(overrides,dict) or any(c not in codes or type(v) is not int or v not in (3,4,5) for c,v in overrides.items()): raise ValueError('Ungültige individuelle Kapazität')
 return {c:overrides.get(c,default) for c in codes}

def preferences(data):
 codes={r['code'] for r in data['rows']}; raw=data.get('driver_preferences',{})
 if not isinstance(raw,dict) or set(raw)-codes: raise ValueError('Unbekannte Fahrerwünsche')
 out={}
 for c in codes:
  v=raw.get(c,{})
  if not isinstance(v,dict) or set(v)-{'can_drive','target','fixed','excluded'}: raise ValueError('Ungültiger Fahrerwunsch')
  can=v.get('can_drive',True); target=v.get('target',2); fixed=v.get('fixed',[]); excluded=v.get('excluded',[])
  if type(can) is not bool or type(target) is not int or target not in (1,2,3) or any(not isinstance(x,list) or any(type(d) is not int or not 0<=d<5 for d in x) for x in (fixed,excluded)) or set(fixed)&set(excluded) or (fixed and not can): raise ValueError('Widersprüchliche Fahrerwünsche')
  out[c]=dict(can_drive=can,target=target if can else 0,fixed=fixed,excluded=excluded)
 return out

class InfeasibleError(RuntimeError): pass

def solve(data, profile="balanced", time_limit=30, probe=None, previous=None, locked=None, repair=False, duty_first=False, changes_priority=False):
 import time as clock
 deadline=clock.monotonic()+time_limit
 orders={"balanced":[0,1,6,2,3,4,5],"fair":[0,4,1,6,2,3,5],"efficient":[3,6,2,0,1,4,5]}
 if profile not in orders: raise ValueError("Unbekanntes Profil")
 caps=capacities(data); prefs=preferences(data)
 import numpy as np
 from scipy.optimize import milp,Bounds,LinearConstraint
 from scipy.sparse import lil_matrix
 if not data.get('reviewed') or data.get('issues'): raise ValueError('Extraktion und Aufsichten zuerst bestätigen/korrigieren')
 rows=data['rows']; n=len(rows); keys=[(r['code'],r['week'],r['day']) for r in rows]; assert len(set(keys))==n
 for r in rows:
  assert r['week'] in 'AB' and 0<=r['day']<5 and r['building'] in ('B','C') and minutes(r['start'])<=minutes(r['end'])
 edges={}; k=n; constraints=[]; upper=[1]*n; integrality=[1]*n
 def add(a,l,u): constraints.append((a,l,u))
 for i,r in enumerate(rows):
  p=prefs[r['code']]
  if not p['can_drive'] or r['day'] in p['excluded']: upper[i]=0
  if r['day'] in p['fixed']: add({i:1},1,1)
 old={(t["direction"],tuple(t["person"])):tuple(t["driver"]) for t in previous["trips"]} if previous is not None else {}
 buckets={}; incoming=defaultdict(dict)
 for direction,time in [('hin','start'),('ab','end')]:
  cohort=defaultdict(list)
  for i,r in enumerate(rows):
   cohort[r['week'],r['day'],minutes(r[time]),r['building'] if direction=='hin' else '*',duty(r,direction),i if previous is not None else -1].append(i)
  for g,ids in cohort.items():
   buckets[direction,g]=ids
   co={i:1 for i in ids}
   for j,r in enumerate(rows):
    if upper[j] and (r['week'],r['day'],minutes(r[time]))==g[:3] and len(ids)>int(j in ids):
     edges[direction,g,j]=k;co[k]=1;incoming[direction,j][k]=1;k+=1;upper.append(min(caps[r['code']]-1,len(ids)-int(j in ids)));integrality.append(1)
   add(co,len(ids),len(ids))
   for (dd,gg,j),v in edges.items():
    if dd==direction and gg==g: add({v:1,j:-upper[v]},-np.inf,0)
  for j,r in enumerate(rows):
   add({**incoming[direction,j],j:1-caps[r['code']]},-np.inf,0)
 groups=defaultdict(list)
 for i,r in enumerate(rows): groups[r['code'],r['week']].append(i)
 dev=[]; balance=[]
 def deviation(coeff,target,store):
  nonlocal k
  v=k;k+=1;upper.append(5);integrality.append(0);store.append(v);add({**coeff,v:-1},-np.inf,target);add({**{i:-a for i,a in coeff.items()},v:-1},-np.inf,-target)
 for (code,week),ids in groups.items(): deviation({i:1 for i in ids},prefs[code]["target"],dev)
 for code in set(r['code'] for r in rows): deviation({i:1 if r['week']=='A' else -1 for i,r in enumerate(rows) if r['code']==code},0,balance)
 solo=[]
 for direction in ('hin','ab'):
  for i in range(n):
   if not upper[i] or (direction=='ab' and duty(rows[i],direction)): continue
   v=k;k+=1;upper.append(1);integrality.append(0);solo.append(v)
   add({i:1,v:-1,**{e:-1 for e in incoming[direction,i]}},-np.inf,0)
 objectives=[{i:1 for i in dev},{v:1 for (d,g,j),v in edges.items() if d=='hin' and g[3]!=rows[j]['building']},{i:1 for i in solo},{i:1 for i in range(n)},{i:1 for i in balance},{i:-r['changes'] for i,r in enumerate(rows)},{v:1 for (d,g,j),v in edges.items() if g[4]!=duty(rows[j],d)}]; scores=[]
 if previous is not None:
  stability={}
  for i,key in enumerate(keys):
   stability[i]=sum(3 for d in ("hin","ab") if (d,key) in old and old[d,key]!=key)
  for (d,g,j),v in edges.items():
   key=keys[g[5]]
   if (d,key) in old and old[d,key]!=keys[j]: stability[v]=5 if old[d,key]==key else 3
  objectives.append(stability)
  orders[profile].append(7)
  if repair: orders[profile]=[7]+orders[profile][:-1]
  if duty_first: orders[profile]=[6]+[i for i in orders[profile] if i!=6]
 # V1.5.6 (Freigabe 22.12.2026): Gebäudewechsel an Fahrtagen (Ziel 5) direkt nach dem Fahrtag-Ziel (Ziel 0)
 if changes_priority:
  o=[i for i in orders[profile] if i!=5]; o.insert(o.index(0)+1,5); orders[profile]=o
 if locked:
  for (d,key),driver in locked.items():
   i=keys.index(key); j=keys.index(driver)
   if i==j: add({i:1},1,1)
   else:
    matches=[v for (dd,g,jj),v in edges.items() if dd==d and jj==j and g[5]==i]
    if not matches: raise InfeasibleError("Fixierte Fahrt nicht moeglich")
    add({matches[0]:1},1,1)
 if probe:
  kind=probe['kind']
  if kind=='target_deviation':
   ids=groups[probe['code'],probe['week']]; target=probe['target']; add({i:1 for i in ids},target,target)
  elif kind=='solo':
   j=keys.index(tuple(probe['driver'])); add({j:1,**{e:-1 for e in incoming[probe['direction'],j]}},-np.inf,0)
  elif kind=='mixed_building':
   j=keys.index(tuple(probe['driver'])); add({v:1 for (d,g,i),v in edges.items() if d=='hin' and i==j and g[3]!=rows[j]['building']},0,0)
  else: raise ValueError('Unbekannter Konflikt')
 best=None; status='optimal'; proven={}
 for idx in orders[profile]:
  if idx==3 and proven.get(0)==0:
   value=sum(prefs[code]["target"] for code,week in groups);scores.append(value);proven[idx]=value;continue
  if idx==4 and proven.get(0)==0 and all((code,week) in groups for code in prefs for week in ('A','B')):
   scores.append(0);proven[idx]=0;continue
  remaining=deadline-clock.monotonic()
  if remaining<=0: status='feasible';break
  obj=objectives[idx];c=np.zeros(k)
  for i,v in obj.items(): c[i]=v
  a=lil_matrix((len(constraints),k)); lo=[];hi=[]
  for q,(co,l,u) in enumerate(constraints):
   for i,v in co.items(): a[q,i]=v
   lo.append(l);hi.append(u)
  res=milp(c,integrality=integrality,bounds=Bounds(np.zeros(k),upper),constraints=LinearConstraint(a.tocsr(),lo,hi),options={'time_limit':remaining,'mip_rel_gap':0})
  if res.x is not None: best=res.x
  if res.status==2 and best is None: raise InfeasibleError(res.message)
  if res.status!=0:
   if res.status!=1 or best is None: raise RuntimeError(f'Solver nicht optimal: {res.message}')
   status='feasible';break
  score=round(res.fun);scores.append(score);proven[idx]=score;add(obj,score,score)

 if best is None: raise RuntimeError('Keine gültige Lösung innerhalb des Zeitlimits')
 trips=[]
 for direction in ('hin','ab'):
  for j in range(n):
   if best[j]>.5: trips.append(dict(direction=direction,person=keys[j],driver=keys[j]))
  for (d,g),ids in buckets.items():
   if d!=direction: continue
   passengers=iter(i for i in ids if best[i]<.5)
   for (dd,gg,j),v in edges.items():
    if (dd,gg)==(d,g):
     for _ in range(round(best[v])): trips.append(dict(direction=d,person=keys[next(passengers)],driver=keys[j]))
   assert next(passengers,None) is None
 # Recompute actual scores, including slack variables which may not be minimized yet.
 drivers={tuple(t['driver']) for t in trips if t['direction']=='hin'}
 counts=Counter((j[0],j[1]) for j in drivers); sizes=Counter((t['direction'],tuple(t['driver'])) for t in trips)
 actual=[sum(abs(counts[code,week]-prefs[code]['target']) for code,week in groups),sum(t['direction']=='hin' and rows[keys.index(tuple(t['person']))]['building']!=rows[keys.index(tuple(t['driver']))]['building'] for t in trips),sum(v==1 and not (d=='ab' and duty(rows[keys.index(j)],d)) for (d,j),v in sizes.items()),len(drivers),sum(abs(counts[c,'A']-counts[c,'B']) for c in prefs),-sum(r['changes'] for i,r in enumerate(rows) if keys[i] in drivers),sum(duty(rows[keys.index(tuple(t['person']))],t['direction'])!=duty(rows[keys.index(tuple(t['driver']))],t['direction']) for t in trips)]
 result=dict(trips=trips,scores=actual,profile=profile,status=status,proven_stages=len(scores));audit(data,result)
 if previous is not None:
  result["changed_assignments"]=sum(old.get((t["direction"],tuple(t["person"])),tuple(t["driver"]))!=tuple(t["driver"]) for t in trips)
 return result

from audit_engine import audit

if __name__=='__main__':
 mode=sys.argv[1]
 if mode=='batch':
  from intake import batch
  data=batch(sys.argv[2:],parse)
 elif mode=='parse': data=parse(sys.argv[2])
 elif mode=='solve': data=solve(json.loads(Path(sys.argv[2]).read_text()))
 else: raise ValueError('Unbekannter Modus')
 print(json.dumps(data,ensure_ascii=False,indent=2))
