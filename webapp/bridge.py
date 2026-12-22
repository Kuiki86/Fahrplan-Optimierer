"""Thin JSON bridge between the web UI and the unchanged Fahrplan engine V1.5.5.

No planning rules live here. Every decision (validation, solving, auditing,
change handling, export) is delegated to the original engine modules. The only
own code is (a) JSON plumbing and (b) a presentation view of an audited
result, which groups existing trips into cars for display.
"""
import base64
import hashlib
import json
import os
import tempfile
import time
import traceback
from collections import defaultdict
from copy import deepcopy

import engine
import audit_engine
import review
import changes
import change_store
import conflicts
import global_conflicts
import variants as variants_mod
from duties import duty
import assist

ENGINE_FILES = ('engine.py', 'duties.py', 'audit_engine.py', 'review.py', 'changes.py',
                'change_store.py', 'conflicts.py', 'global_conflicts.py', 'variants.py',
                'export_pdf.py', 'intake.py')
SCORE_KEYS = ('target_deviation', 'mixed_passengers', 'solo_legs', 'vehicle_days',
              'week_imbalance', 'negative_building_changes', 'mixed_duty_passengers')


def _notify(**msg):
    """Progress message to the browser UI (only inside the Pyodide web worker)."""
    try:
        import js
        from pyodide.ffi import to_js
        js.postMessage(to_js(msg, dict_converter=js.Object.fromEntries))
    except Exception:
        pass


def _minutes(t):
    h, m = map(int, t.split(':'))
    return h * 60 + m


def integrity(directory, manifest):
    """Compare the loaded engine files with the original manifest (sha256)."""
    expected = {m['path'].rsplit('/', 1)[-1]: m['sha256'] for m in manifest
                if m['path'].startswith('skills/fahrplan/scripts/')}
    files = []
    for name in ENGINE_FILES:
        with open(os.path.join(directory, name), 'rb') as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        files.append(dict(file=name, sha256=digest, ok=expected.get(name) == digest))
    meta = next((m for m in manifest if m.get('engine_version')), {})
    return dict(ok=all(f['ok'] for f in files), files=files, version=meta.get('engine_version', '1.5.5'),
                base=meta.get('base'), changed=meta.get('changed', []))


def view(data, result):
    """Presentation only: group audited trips into numbered cars (same numbering as export_pdf)."""
    rows = {(r['code'], r['week'], r['day']): r for r in data['rows']}
    groups = defaultdict(list)
    for t in result['trips']:
        groups[t['direction'], tuple(t['driver'])].append(tuple(t['person']))
    nums = {}
    for day in range(5):
        drivers = sorted({j[0] for d, j in groups if j[2] == day})
        nums.update({(day, c): i + 1 for i, c in enumerate(drivers)})
    periods = data.get('period_times', {})
    cars = []
    for (d, j), ps in groups.items():
        time = rows[j]['start' if d == 'hin' else 'end']
        members = []
        for p in sorted(ps, key=lambda p: (p != j, p[0])):
            r = rows[p]
            building = r['building'] if d == 'hin' else r.get('end_building')
            members.append(dict(code=p[0], driver=p == j, c=building == 'C', duty=duty(r, d)))
        clock = '%02d:%02d' % divmod(_minutes(time), 60)
        cars.append(dict(direction=d, day=j[2], week=j[1], time=clock, minutes=_minutes(time),
                         period=periods.get(d, {}).get(clock), car=nums[j[2], j[0]], driver=j[0],
                         members=members, blue=any(m['duty'] for m in members)))
    cars.sort(key=lambda c: (c['direction'], c['day'], c['minutes'], c['car'], c['week']))
    return cars


def _package(data, result, with_diagnosis=True):
    report = audit_engine.release(data, result)
    out = dict(result=result, audit=report, view=view(data, result),
               metrics=dict(zip(SCORE_KEYS, result['scores'])))
    if with_diagnosis:
        out['diagnosis'] = conflicts.diagnose(data, result)
    return out


# ---------------------------------------------------------------- API calls

def api_validate(p):
    data = p['data']
    caps = engine.capacities(data)
    prefs = engine.preferences(data)
    return dict(capacities=caps, preferences=prefs)


def _period_suggestions(rows):
    """Lesson numbers as printed in the template: first slot of an event -> its start, last slot -> its end.
    Only unambiguous pairs are suggested; the user confirms them."""
    seen = {'hin': defaultdict(set), 'ab': defaultdict(set)}
    for r in rows:
        for e in r.get('events', []):
            if e.get('slots'):
                seen['hin']['%02d:%02d' % divmod(_minutes(e['start']), 60)].add(e['slots'][0])
                seen['ab']['%02d:%02d' % divmod(_minutes(e['end']), 60)].add(e['slots'][-1])
    return {d: {t: next(iter(s)) for t, s in sorted(m.items()) if len(s) == 1} for d, m in seen.items()}


def api_import(p):
    """Read uploaded Untis PDFs/ZIPs with the engine's own batch intake and parser."""
    import intake, zipfile
    labels = {}
    for path, name in zip(p['paths'], p['names']):
        raw = open(path, 'rb').read()
        labels[hashlib.sha256(raw).hexdigest()[:12]] = name
        if name.lower().endswith('.zip'):
            try:
                with zipfile.ZipFile(path) as z:
                    for i in z.infolist():
                        if not i.is_dir() and i.filename.lower().endswith('.pdf'):
                            labels.setdefault(hashlib.sha256(z.read(i)).hexdigest()[:12], name + ' › ' + i.filename)
            except Exception:
                pass
    count = sum(1 for v in labels.values() if not v.lower().endswith('.zip'))
    state = dict(done=0, timings=[])
    profile = p.get('profile')
    if profile:
        assist.check_profile(profile)
    stats = dict(reassigned=0, unknown=0)

    def parse_with_progress(path):
        """engine.parse unchanged; only reports which file is being read."""
        name = labels.get(hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12], '')
        _notify(progress='Stundenpläne werden gelesen', stage='import', pct=100 * state['done'] / max(count, 1),
                done=state['done'], count=count, name=name)
        t = time.perf_counter()
        try:
            parsed = engine.parse(path)
            try:
                assist.supplement(path, parsed, profile, stats)   # Vorschläge, Ergänzungen, Schulprofil
            except Exception:
                pass
            return parsed
        finally:
            state['done'] += 1
            state['timings'].append(round((time.perf_counter() - t) * 1000))

    draft = intake.batch(p['paths'], parse_with_progress)
    _notify(progress='Prüfung wird vorbereitet', stage='import', pct=100, done=state['done'], count=state['done'])
    files = [dict(source=s[:12], name=labels.get(s[:12], s[:12])) for s in draft['sources']]
    return dict(draft=draft, labels=labels, files=files, period_times=_period_suggestions(draft['rows']),
                timings_ms=state['timings'], profile_stats=stats if profile else None)


def api_check_profile(p):
    assist.check_profile(p['profile'])
    return dict(ok=True)


def api_finalize(p):
    out = review.finalize(p['draft'], p['events'], p['decisions'], confirmed=p.get('confirmed') is True)
    if p.get('period_times'):
        out['period_times'] = p['period_times']
    return dict(data=out)


def api_solve(p):
    data = p['data']
    try:
        result = engine.solve(data, p.get('profile', 'balanced'), time_limit=float(p.get('time_limit', 30)),
                              changes_priority=p.get('changes_priority') is True)
    except engine.InfeasibleError as e:
        return dict(infeasible=True, error=str(e), diagnosis=conflicts.diagnose(data))
    return _package(data, result)


def api_inspect(p):
    """Independent audit of a supplied result (e.g. a loaded project file)."""
    report = audit_engine.inspect(p['data'], p['result'])
    out = dict(audit=report)
    if report['ok']:
        out['view'] = view(p['data'], p['result'])
        if 'scores' in p['result']:
            out['metrics'] = dict(zip(SCORE_KEYS, p['result']['scores']))
        out['diagnosis'] = conflicts.diagnose(p['data'], p['result'])
    return out


def api_variants(p):
    v = variants_mod.variants(p['data'])
    for entry in v['variants']:
        entry['view'] = view(p['data'], entry['result'])
    return v


def api_verify(p):
    return dict(conflicts=global_conflicts.verify(p['data'], p['result'], budget=float(p.get('budget', 60))))


def api_check_edit(p):
    """Validate one change against the engine's own rules without solving."""
    changes.apply(p['data'], {p['key']: p['edit']})
    return dict(ok=True)


def api_select(p):
    fixed, flexible = change_store.select(p['records'], p.get('monday'), p.get('week'))
    return dict(fixed=fixed, flexible=flexible)


def api_plan(p):
    data, previous = p['data'], p['result']
    updated, result = change_store.plan(data, previous, p['records'], p.get('monday'), p.get('week'),
                                        time_limit=float(p.get('time_limit', 30)))
    out = _package(updated, result)
    out['data'] = updated
    return out


def api_journal_save(p):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'journal.json')
        change_store.save(path, p['records'])
        with open(path, encoding='utf8') as f:
            return dict(text=f.read())


def api_journal_load(p):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'journal.json')
        with open(path, 'w', encoding='utf8') as f:
            f.write(p['text'])
        return dict(records=change_store.load(path))


def api_export(p):
    import export_pdf
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'fahrplan.pdf')
        report = export_pdf.export(p['data'], p['result'], path)
        with open(path, 'rb') as f:
            return dict(pdf=base64.b64encode(f.read()).decode('ascii'), audit=report)


API = {name[4:]: fn for name, fn in globals().items() if name.startswith('api_')}


def call(name, payload_json):
    """Entry point for the UI. Errors from the engine are reported verbatim."""
    try:
        payload = json.loads(payload_json)
        value = API[name](deepcopy(payload))
        return json.dumps(dict(ok=True, value=value), ensure_ascii=False, default=list)
    except Exception as e:  # report every engine refusal unchanged
        return json.dumps(dict(ok=False, error=str(e) or type(e).__name__, type=type(e).__name__,
                               trace=traceback.format_exc(limit=3)), ensure_ascii=False)
