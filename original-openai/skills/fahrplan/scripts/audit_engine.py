"""Independent trip-level validation, without solver or assertions."""
from duties import duty
from collections import Counter, defaultdict

class AuditError(AssertionError):
    pass

def inspect(data, result):
    errors=[]
    def require(ok, msg):
        if not ok: errors.append(msg)
    try:
        require(data.get('reviewed') is True and not data.get('issues'), 'Import nicht freigegeben')
        rows={}
        def minute(s):
            h,m=map(int,s.split(':'))
            if not (0<=h<24 and 0<=m<60): raise ValueError('Ungueltige Uhrzeit')
            return h*60+m
        for r in data['rows']:
            k=(r['code'],r['week'],r['day'])
            require(k not in rows,'Doppelter Tagesdatensatz')
            require(isinstance(k[0],str) and bool(k[0]) and k[1] in ('A','B') and type(k[2]) is int and 0<=k[2]<5,'Ungueltiger Tag')
            require(r['building'] in ('B','C') and minute(r['start'])<=minute(r['end']) and type(r['changes']) is int and r['changes']>=0,'Ungueltige Tagesdaten')
            rows[k]=r
        codes={k[0] for k in rows}; caps=data.get('driver_capacities',{}); prefs=data.get('driver_preferences',{})
        require(type(data.get('capacity',4)) is int and data.get('capacity',4)==4,'Globale Kapazitaet')
        require(not(set(caps)-codes) and all(type(v) is int and v in (3,4,5) for v in caps.values()),'Kapazitaetskonfiguration')
        require(not(set(prefs)-codes),'Unbekannte Fahrerwuensche')
        for p in prefs.values():
            require(not(set(p)-{'can_drive','target','fixed','excluded'}) and type(p.get('can_drive',True)) is bool and type(p.get('target',2)) is int and p.get('target',2) in (1,2,3),'Fahrerwunsch ungueltig')
            f,e=p.get('fixed',[]),p.get('excluded',[])
            require(all(isinstance(x,list) and all(type(d) is int and 0<=d<5 for d in x) for x in (f,e)) and not(set(f)&set(e)) and (not f or p.get('can_drive',True)),'Fahrertage ungueltig')
        counts=Counter(); cars=defaultdict(list); drivers=defaultdict(set); mixed=0; duty_mixed=0
        for t in result['trips']:
            d=t['direction']; p=tuple(t['person']); j=tuple(t['driver'])
            if d not in ('hin','ab') or p not in rows or j not in rows or p[1:]!=j[1:]:
                errors.append('Ungueltige Fahrtzuordnung'); continue
            time='start' if d=='hin' else 'end'
            require(minute(rows[p][time])==minute(rows[j][time]),'Wartezeit / Zeitkonflikt')
            counts[d,p]+=1; cars[d,j].append(p); drivers[d].add(j)
            duty_mixed+=int(duty(rows[p],d)!=duty(rows[j],d))
            mixed+=int(d=='hin' and rows[p]['building']!=rows[j]['building'])
        for (d,j),ps in cars.items():
            require(j in ps,'Fahrer fehlt im eigenen Auto')
            require(len(ps)<=caps.get(j[0],4),'Ueberbelegung')
        require(drivers['hin']==drivers['ab'],'Fahrerwechsel zwischen Hin und Rueckfahrt')
        for j in rows:
            p=prefs.get(j[0],{})
            require(all(counts[d,j]==1 for d in ('hin','ab')),'Fehlende oder doppelte Fahrt')
            if not p.get('can_drive',True) or j[2] in p.get('excluded',[]): require(j not in drivers['hin'] and j not in drivers['ab'],'Fahrverbot verletzt')
            if j[2] in p.get('fixed',[]): require(j in drivers['hin'],'Pflichtfahrt fehlt')
        c=Counter((j[0],j[1]) for j in drivers['hin'])
        groups={(j[0],j[1]) for j in rows}
        scores=[sum(abs(c[k]-(prefs.get(k[0],{}).get('target',2) if prefs.get(k[0],{}).get('can_drive',True) else 0)) for k in groups),mixed,sum(len(ps)==1 and not (d=='ab' and duty(rows[j],d)) for (d,j),ps in cars.items()),len(drivers['hin']),sum(abs(c[x,'A']-c[x,'B']) for x in codes),-sum(rows[j]['changes'] for j in drivers['hin']),duty_mixed]
        if 'scores' in result: require(result['scores']==scores,'Qualitaetskennzahlen stimmen nicht')
        return dict(ok=not errors,errors=errors,scores=scores,fahrtage={f'{a}-{b}':v for (a,b),v in c.items()},fahrzeuge=len(drivers['hin']))
    except (KeyError,TypeError,ValueError,AttributeError,IndexError) as e:
        return dict(ok=False,errors=errors+[f'Ungueltige Daten: {e}'])

def audit(data,result):
    report=inspect(data,result)
    if not report['ok']: raise AuditError('; '.join(report['errors']))
    return report

def release(data,result):
    report=audit(data,result)
    if 'scores' not in result: raise AuditError('Qualitaetskennzahlen fehlen')
    return report
