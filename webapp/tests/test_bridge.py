"""Native (CPython) tests of the web bridge against the unchanged engine.
Run: python webapp/tests/test_bridge.py  (from the package root)
"""
import json, sys, base64
from pathlib import Path
from copy import deepcopy
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'skills/fahrplan/scripts'), str(ROOT / 'webapp')]
import bridge

def call(name, **payload):
    out = json.loads(bridge.call(name, json.dumps(payload)))
    return out

def ok(name, **payload):
    out = call(name, **payload)
    assert out['ok'], (name, out.get('error'), out.get('trace'))
    return out['value']

def fails(name, **payload):
    out = call(name, **payload)
    assert not out['ok'], (name, 'unexpectedly accepted')
    return out['error']

manifest = json.loads((ROOT / 'ORIGINAL_MANIFEST.json').read_text())
integ = bridge.integrity(str(ROOT / 'skills/fahrplan/scripts'), manifest)
assert [f['file'] for f in integ['files'] if not f['ok']] == ['engine.py'], integ  # V1.5.6: nur freigegebene Änderung
example = json.loads((ROOT / 'examples/synthetic_reviewed.json').read_text())
data = dict(example, period_times={'hin': {'07:45': 1, '08:25': 2}, 'ab': {'13:10': 7, '14:35': 9}})

# configuration validation is the engine's
ok('validate', data=data)
fails('validate', data=dict(data, driver_capacities={'AA': 6}))
fails('validate', data=dict(data, driver_capacities={'ZZ': 3}))
fails('validate', data=dict(data, driver_preferences={'AA': {'fixed': [0], 'excluded': [0]}}))
fails('solve', data=dict(data, reviewed=False))

# solve + audit + view
s = ok('solve', data=data, profile='balanced', time_limit=20)
assert s['audit']['ok'] and s['result']['status'] in ('optimal', 'feasible')
trips = s['result']['trips']
assert sum(len(c['members']) for c in s['view']) == len(trips)
for c in s['view']:
    assert sum(m['driver'] for m in c['members']) == 1 and c['members'][0]['code'] == c['driver']
# inspect rejects a tampered result
bad = deepcopy(s['result']); bad['trips'].pop()
assert not ok('inspect', data=data, result=bad)['audit']['ok']
assert ok('inspect', data=data, result=s['result'])['audit']['ok']

# capacities 3/5 and preferences honoured by engine
d2 = dict(data, driver_capacities={'AA': 3, 'BB': 5}, driver_preferences={'CC': {'can_drive': False}, 'DD': {'fixed': [0], 'target': 1}})
s2 = ok('solve', data=d2, time_limit=20)
assert all(t['driver'][0] != 'CC' for t in s2['result']['trips'])
assert any(t['driver'] == ['DD', 'A', 0] for t in s2['result']['trips'])

# variants, global conflict verification
v = ok('variants', data=data)
assert v['variants'] and all('view' in x for x in v['variants'])
g = ok('verify', data=data, result=s['result'], budget=5)
assert isinstance(g['conflicts'], list)

# change handling
ok('check_edit', data=data, key='AA-A-0', edit={'hin': '2'})
fails('check_edit', data=data, key='AA-A-0', edit={'hin': '5'})
fails('check_edit', data=data, key='AA-A-0', edit={'hin': '0', 'ab': '0', 'early': True})
recs = [dict(key='AA-A-0', duration='permanent', priority='fixed', edit={'hin': '2'}),
        dict(key='BB-A-1', duration='once', date='2026-12-14', priority='flexible', edit={'ab': '9'})]
sel = ok('select', records=recs)
assert 'AA-A-0' in sel['fixed'] and not sel['flexible']
sel = ok('select', records=recs, monday='2026-12-14', week='A')
assert 'BB-A-1' in sel['flexible']
fails('select', records=recs, monday='2026-12-15', week='A')
pl = ok('plan', data=data, result=s['result'], records=recs, monday='2026-12-14', week='A', time_limit=20)
assert pl['audit']['ok'] and 'wish_report' in pl['result']
row = next(r for r in pl['data']['rows'] if (r['code'], r['week'], r['day']) == ('AA', 'A', 0))
assert row['start'] == '08:25'
assert next(r for r in data['rows'] if (r['code'], r['week'], r['day']) == ('AA', 'A', 0))['start'] == '07:45'

# journal round trip
text = ok('journal_save', records=recs)['text']
assert ok('journal_load', text=text)['records'] == recs
fails('journal_load', text='{"schema":2,"records":[]}')

# review gate
draft = dict(rows=[dict(code='XY', week='A', day=0)], issues=[{'label': 'Bus'}], reviewed=False)
ev = [dict(code='XY', week='AB', day=0, start='07:45', end='13:10', building='B', kind='bus_duty')]
fails('finalize', draft=draft, events=ev, decisions={}, confirmed=True)
fails('finalize', draft=draft, events=ev, decisions={'0': 'ok'}, confirmed=False)
f = ok('finalize', draft=draft, events=ev, decisions={'0': 'Busaufsicht bestätigt'}, confirmed=True, period_times={'hin': {'07:45': 1}, 'ab': {'13:10': 7}})
assert f['data']['reviewed'] and f['data']['rows'][0]['bus_duty'] and f['data']['period_times']

# export gate
pdf = base64.b64decode(ok('export', data=data, result=s['result'])['pdf'])
assert pdf.startswith(b'%PDF')
fails('export', data=data, result=bad)
print('PASS bridge: integrity, validation, solve/audit/view, 3/5 capacity, preferences, variants, verify, changes, plan, journal, review gate, export gate')

# --- PDF/ZIP import through the engine's own intake + parser
import tempfile, importlib.util
spec = importlib.util.spec_from_file_location('fx', ROOT / 'webapp/tests/make_untis_fixtures.py'); fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
with tempfile.TemporaryDirectory() as td:
    out = fx.main(td)
    singles = sorted(str(p) for p in out.glob('Stundenplan_*.pdf'))
    paths = singles[5:] + [str(out / 'Sammlung.zip'), singles[0]]
    names = [Path(p).name for p in paths]
    imp = ok('import', paths=paths, names=names)
    import intake, engine as eng
    nat = intake.batch(paths, eng.parse)
    core = dict(imp['draft'], issues=[{k: v for k, v in i.items() if k != 'auto'} for i in imp['draft']['issues'] if 'detected_by' not in i])
    assert json.loads(json.dumps(nat)) == core, 'Engine-Ergebnis verändert'
    # Prüfhilfe: Vorschläge gegen die bekannten Vorgaben der Testpläne
    truth = json.loads((out / 'truth.json').read_text())
    got = {}
    for i in imp['draft']['issues']:
        if 'y' in i:
            got.setdefault((i['code'], i['day'], (i.get('auto') or {}).get('text', i['label'])), []).append((i.get('auto') or {}).get('choice'))
    sel = [(c, d, l, w) for c, d, l, w in truth if any(Path(x).name in ('Stundenplan_' + c + '.pdf', 'Sammlung.zip') for x in paths)]
    hit = sum(1 for c, d, l, w in sel if (got.get((c, d, l)) and w in got[(c, d, l)]) or (w == 'none' and (c, d, l) not in got))
    assert hit == len(sel), f'Vorschläge: {hit}/{len(sel)}'
    amb = [i for i in imp['draft']['issues'] if i.get('label') == 'Mehrdeutige Woche']
    assert amb and all(i['auto']['choice'] == 'AB' for i in amb), 'schmale Kästen ohne WA/WB = jede Woche'
    assert any(i.get('detected_by') and 'BUS' in i['label'] for i in imp['draft']['issues']), 'BUS C ergänzt'
    assert len({r['code'] for r in imp['draft']['rows']}) == 8
    assert any(i.get('type') == 'duplicate_pdf' for i in imp['draft']['issues'])
    assert imp['period_times']['hin']['07:45'] == 1 and imp['period_times']['ab']['14:40'] == 8
    assert any('›' in v for v in imp['labels'].values())
    bad = Path(td) / 'kaputt.pdf'; bad.write_bytes(b'not a pdf')
    imp2 = ok('import', paths=[str(bad)], names=['kaputt.pdf'])
    assert imp2['draft']['issues'][0]['type'] == 'unsupported_or_invalid_pdf'
print('PASS bridge import: PDFs + ZIP + duplicate + broken file, identical to native batch, period suggestions')

# --- Schulprofil IGS Friesland Nord (Freigabe 22.12.2026)
import assist
prof = json.loads((ROOT / 'webapp/profiles/igs_friesland_nord.json').read_text())
assert ok('check_profile', profile=prof)['ok']
for bad in (dict(prof, bus_duty_minutes=300), dict(prof, buildings={'A': 'X'}), dict(prof, rooms=[{'pattern': '(', 'building': 'A'}]), dict(prof, years=[{'from': 3, 'to': 7, 'building': 'A'}])):
    fails('check_profile', profile=bad)
W = (1, 1, 1); Y = (1, 1, 0)
cases = [(['*7.34.', 'MA', 'A066'], Y, 'A', 'Raum A066'), (['*10.1', 'BI', 'Con1'], W, 'C', 'Raum Con1'),
         (['*10.1', 'BI'], W, 'C', 'Fach BI, Jahrgang 10'), (['*Q2.', 'PH'], W, 'C', 'Fach PH, Jahrgang 13'), (['*7.2', 'BI'], W, 'B', 'Fach BI, Jahrgang 7'),
         (['*8.2', 'SP'], W, 'A', 'Fach SP, Jahrgang 8'), (['*Q1.', 'KU'], W, 'B', 'Fach KU, Jahrgang 12'),
         (['*Q2.', 'MA'], Y, 'C', 'Jahrgang 13'), (['*6.1', 'MA'], Y, 'A', 'Jahrgang 6'), (['MA'], Y, None, None)]
for tokens, fill, want, why in cases:
    got = assist.classify(tokens, fill, prof)
    assert got == (want, why), (tokens, got)
assert assist.classify(['MA'], Y, dict(prof, yellow_is_c=True))[0] == 'C'
with tempfile.TemporaryDirectory() as td:
    out = fx.main(td); singles = sorted(str(p) for p in out.glob('Stundenplan_*.pdf'))
    impp = ok('import', paths=singles, names=[Path(p).name for p in singles], profile=prof)
    assert impp['profile_stats'] is not None
    for r in impp['draft']['rows']:
        assert r['building'] == r['events'][0]['building'] and r['end_building'] == r['events'][-1]['building']
s3 = ok('solve', data=data, time_limit=20, changes_priority=True)
assert s3['audit']['ok']
print('PASS profile: rules room > subject > year, validation, import with profile, changes_priority via bridge')
