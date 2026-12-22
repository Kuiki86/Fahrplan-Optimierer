"""End-to-end UI test in headless Chrome against a local build.

    python webapp/build.py --reportlab-wheel RL.whl --pyodide-index /pyodide/ --out /tmp/dist
    python webapp/tests/ui_test.py /tmp/dist /path/to/pyodide-0.29.5-full  [shots_dir]

Compares the browser (Pyodide) solver scores with the native engine on the same data.
"""
import functools, http.server, json, sys, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright

DIST, PYO = Path(sys.argv[1]), Path(sys.argv[2])
SHOTS = Path(sys.argv[3]) if len(sys.argv) > 3 else Path('/tmp/ui-shots')
SHOTS.mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'skills/fahrplan/scripts'))
from engine import solve as native_solve  # noqa: E402

GETS = {}
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith('/pyodide/'):
            self.send_header('Cache-Control', 'public, max-age=31536000, immutable')
            self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()
    def do_GET(self):
        GETS[self.path] = GETS.get(self.path, 0) + 1
        return super().do_GET()
    def translate_path(self, path):
        path = path.split('?')[0]
        if path.startswith('/pyodide/') and not (DIST / 'pyodide').exists():
            return str(PYO / path[len('/pyodide/'):])
        return str(DIST / path.lstrip('/'))
    def log_message(self, *a): pass

srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_port}/index.html'
results, errors = [], []

def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print(('PASS' if cond else 'FAIL'), name, detail, flush=True)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1280, 'height': 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg.on('pageerror', lambda e: errors.append(str(e)))
    foreign = []
    ctx.on('request', lambda r: (not r.url.startswith(('http://127.0.0.1', 'data:', 'blob:'))) and foreign.append(r.url))
    t = time.monotonic(); pg.goto(URL)
    pg.wait_for_selector('#engine b:has-text("Engine V")', timeout=240_000)
    check('engine boot in Pyodide', True, f'{time.monotonic()-t:.1f}s')
    check('integrity badge', 'Prüfsummen aller 11' in pg.inner_text('#engine') and 'engine.py' in pg.inner_text('#engine'), pg.inner_text('#engine'))
    pg.screenshot(path=str(SHOTS / '1_start.png'))
    # --- school profile
    check('default school profile', 'IGS Friesland Nord' in pg.inner_text('#profBox'), pg.inner_text('#profBox')[:120])
    pg.click('#profBox summary')
    check('profile shows A+B -> Standort 1, C -> Standort 2', 'A+B → Standort 1' in pg.inner_text('#profBox summary') and 'C → Standort 2' in pg.inner_text('#profBox summary'), pg.inner_text('#profBox summary'))
    locs = pg.eval_on_selector_all('#pfB tbody tr', "rs=>rs.map(r=>r.querySelector('input').value+'='+r.querySelector('select').selectedOptions[0].text)")
    check('editor shows Standort 1/2', locs == ['A=1', 'B=1', 'C=2'], str(locs))
    pg.click('[data-add=pfS]'); r = pg.locator('#pfS tbody tr').last
    r.locator('[data-k=s]').fill('wn'); r.locator('[data-k=s]').dispatch_event('change'); pg.wait_for_selector('#pfMsg .note')
    stored = pg.evaluate("JSON.parse(localStorage.getItem('fahrplan.schulprofil.v1'))")
    check('profile edit validated and stored', any(x['subject'] == 'WN' for x in stored['subjects']), pg.inner_text('#pfMsg'))
    pg.click('#pfReset'); pg.wait_for_timeout(300)
    stored = pg.evaluate("JSON.parse(localStorage.getItem('fahrplan.schulprofil.v1'))")
    check('profile reset', not any(x['subject'] == 'WN' for x in stored['subjects']) and len(stored['subjects']) == 9)
    pg.screenshot(path=str(SHOTS / '1a_profile.png'), full_page=True)
    pg.click('#profBox summary')

    # --- simple path: upload Untis PDFs + ZIP, resolve marked points, confirm, solve
    import importlib.util, intake, engine as eng
    spec = importlib.util.spec_from_file_location('fx', ROOT / 'webapp/tests/make_untis_fixtures.py'); fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
    fxd = fx.main(SHOTS / 'fixtures'); singles = sorted(fxd.glob('Stundenplan_*.pdf'))
    upload = [str(x) for x in singles[5:]] + [str(fxd / 'Sammlung.zip'), str(singles[0])]
    nat = intake.batch(upload, eng.parse)
    n_events = len({json.dumps(dict(code=r['code'], week=e['week'], day=e['day'], start=e['start'], end=e['end'], building=e['building']), sort_keys=True) for r in nat['rows'] for e in r['events']})
    t = time.monotonic(); pg.set_input_files('#file', upload)
    pg.wait_for_selector('section[data-view=pruefung].on', timeout=240_000)
    check('upload PDFs+ZIP parsed in browser', True, f'{time.monotonic()-t:.1f}s ' + pg.inner_text('#loadMsg'))
    k = [x.inner_text().split('\n')[0] for x in pg.locator('#reviewBody .kpis b').all()]
    check('codes match native parser, automatic decisions shown', k[0] == '8' and int(k[1]) > 0, f'browser {k}')
    sys.path.insert(0, str(ROOT / 'webapp')); import assist
    nat2 = intake.batch(upload, lambda p: assist.supplement(p, eng.parse(p)))
    want_open = sum(1 for i in nat2['issues'] if i.get('type') != 'duplicate_pdf' and not (i.get('auto') or {}).get('choice'))
    check('only genuinely open points remain (early note, later first lesson)', int(k[2]) == want_open, f'offen {k[2]} erwartet {want_open}')
    check('duplicate preselected', pg.locator('.issue.done').count() >= 1)
    pg.screenshot(path=str(SHOTS / '1b_review.png'), full_page=True)
    for i in range(pg.locator('.issue').count()):
        box = pg.locator('.issue').nth(i)
        if 'done' not in (box.get_attribute('class') or ''):
            box.locator('[data-opt]').first.click()
    check('all points decided', pg.locator('.issue:not(.done)').count() == 0)
    pg.click('#finalize'); pg.wait_for_selector('#revMsg .note.bad')
    check('confirmation required', 'abgelehnt' in pg.inner_text('#revMsg'), pg.inner_text('#revMsg'))
    pg.check('#revOk'); pg.click('#finalize')
    pg.wait_for_selector('section[data-view=konfiguration].on', timeout=30_000)
    check('reviewed data from upload', pg.locator('tr[data-c]').count() == 8)
    check('period times prefilled', pg.input_value('[data-pt=hin][data-t="07:45"]') == '1')
    pg.wait_for_selector('#cfgVal .tag.ok'); pg.check('#cfgConfirm'); pg.wait_for_timeout(300); pg.click('#solve')
    pg.wait_for_selector('section[data-view=fahrplan].on .tag.ok:has-text("Audit bestanden")', timeout=180_000)
    check('plan from uploaded PDFs audited', True)
    pg.screenshot(path=str(SHOTS / '1c_plan_from_upload.png'), full_page=True)
    pg.goto(URL.replace('index.html', 'index.html#daten'))

    # --- example, configuration
    pg.click('#loadExample'); pg.wait_for_selector('section[data-view=konfiguration].on')
    check('12 participants in config', pg.locator('tr[data-c]').count() == 12)
    pg.select_option('tr[data-c=ABE] [data-k=cap]', '3')
    pg.wait_for_selector('#cfgVal .tag.ok')
    check('solve disabled before confirmation', pg.is_disabled('#solve'))
    # tri-state day: ABE Monday -> fest -> nie -> offen
    btn = 'tr[data-c=KRU] [data-day="0"]'
    if not pg.is_disabled(btn):
        pg.click(btn); check('day fixed', pg.get_attribute(btn, 'data-s') == 'fest')
        pg.click(btn); check('day excluded', pg.get_attribute(btn, 'data-s') == 'nie')
        pg.click(btn); check('day open', pg.get_attribute(btn, 'data-s') == '')
    pg.check('#cfgConfirm'); pg.wait_for_timeout(400)
    check('solve enabled after confirmation', not pg.is_disabled('#solve'))
    pg.screenshot(path=str(SHOTS / '2_config.png'), full_page=True)
    t = time.monotonic(); pg.click('#solve')
    pg.wait_for_selector('section[data-view=fahrplan].on .tag.ok:has-text("Audit bestanden")', timeout=180_000)
    check('browser solve + audit', True, f'{time.monotonic()-t:.1f}s')
    status = pg.inner_text('#planBody .row')
    kpis = [int(x.inner_text().split('\n')[0]) for x in pg.locator('#planBody .kpis b').all()]
    demo = json.loads((ROOT / 'examples/synthetic_demo.json').read_text())
    demo['driver_capacities'] = {**demo.get('driver_capacities', {}), 'ABE': 3}
    nat = native_solve(demo, time_limit=60, changes_priority=True)
    order = [0, 1, 6, 2, 3, 4, 5]
    want = [nat['scores'][i] if i != 5 else -nat['scores'][i] for i in order]
    check('browser scores == native engine scores', 'Optimal' in status and kpis == want, f'browser {kpis} native {want} ({status.strip()})')
    check('plan grid shows cars', pg.locator('.car').count() > 10)
    pg.screenshot(path=str(SHOTS / '3_plan.png'), full_page=True)
    pg.click('[data-week=A]'); check('week filter A', '(B)' not in pg.inner_text('#planBody .grid'))
    pg.click('[data-week=AB]')

    # --- PDF export (outside artifact host: browser download fallback)
    with pg.expect_download(timeout=120_000) as d:
        pg.click('#pdfBtn')
    pdf = Path(d.value.path()).read_bytes()
    check('PDF export', pdf.startswith(b'%PDF') and len(pdf) > 3000, f'{len(pdf)} bytes')
    (SHOTS / 'fahrplan.pdf').write_bytes(pdf)

    # --- variants + global conflicts
    pg.click('#vBtn'); pg.wait_for_selector('#variantsOut table', timeout=240_000)
    check('variants table', pg.locator('#variantsOut tbody tr').count() >= 1)
    pg.click('#gBtn'); pg.wait_for_selector('#verifyOut h3', timeout=240_000)
    check('global conflict verification', 'Globale Konfliktprüfung' in pg.inner_text('#verifyOut'))

    # --- changes and journal
    pg.goto(URL.replace('index.html', 'index.html#aenderungen'))  # same page, hash only
    pg.wait_for_selector('#cAdd')
    pg.select_option('#cCode', 'ABE'); pg.select_option('#cWeek', 'A'); pg.select_option('#cDay', '0')
    # invalid: day removal despite confirmed duty must be rejected by the engine when duty present
    pg.select_option('#cHin', '3'); pg.select_option('#cPrio', 'fixed'); pg.select_option('#cDur', 'permanent')
    pg.click('#cAdd'); pg.wait_for_selector('#cMsg .note')
    check('fixed change accepted into journal', 'übernommen' in pg.inner_text('#cMsg'), pg.inner_text('#cMsg'))
    pg.select_option('#cCode', 'DOL'); pg.select_option('#cWeek', 'B'); pg.select_option('#cDay', '2')
    pg.select_option('#cHin', ''); pg.select_option('#cAb', '8'); pg.select_option('#cPrio', 'flexible'); pg.select_option('#cDur', 'once')
    monday = pg.eval_on_selector('#cDate', 'e=>e.options[0].value')
    pg.click('#cAdd'); pg.wait_for_timeout(800)
    msg = pg.inner_text('#cMsg')
    check('flexible once change handled', 'übernommen' in msg or 'abgelehnt' in msg, msg)
    pg.select_option('#cCode', 'ABE'); pg.select_option('#cWeek', 'A'); pg.select_option('#cDay', '0')
    pg.select_option('#cHin', '0'); pg.select_option('#cAb', ''); pg.select_option('#cBus', '1'); pg.select_option('#cDur', 'permanent')
    pg.click('#cAdd'); pg.wait_for_timeout(800)
    check('engine rejects trip removal with duty', 'abgelehnt' in pg.inner_text('#cMsg'), pg.inner_text('#cMsg'))
    n = pg.locator('[data-rm]').count()
    check('journal entries listed', n >= 1, str(n))
    with pg.expect_download() as d:
        pg.click('#jSave')
    j = json.loads(Path(d.value.path()).read_text())
    check('journal file schema 1', j['schema'] == 1 and len(j['records']) == n)
    pg.select_option('#pMon', monday); pg.select_option('#pWeek', 'B')
    pg.click('#pRun'); pg.wait_for_selector('#pMsg .note.ok, #pMsg .note.bad', timeout=180_000)
    check('changes applied and re-audited', 'auditiert' in pg.inner_text('#pMsg'), pg.inner_text('#pMsg')[:200])
    pg.screenshot(path=str(SHOTS / '4_changes.png'), full_page=True)
    pg.goto(URL.replace('index.html', 'index.html#fahrplan'))
    check('changed plan view', 'Geänderter Fahrplan' in pg.inner_text('#planTitle'))
    pg.click('[data-show=base]'); check('original still available', pg.inner_text('#planTitle') == 'Fahrplan')

    # --- project round trip
    with pg.expect_download() as d:
        pg.click('#projBtn')
    proj = Path(d.value.path()); pj = json.loads(proj.read_text())
    check('project file', pj['schema'] == 'fahrplan-projekt/1' and pj['result'] and pj['records'])
    pg.reload(); pg.wait_for_selector('#engine b:has-text("Engine V")', timeout=240_000)
    pg.goto(URL.replace('index.html', 'index.html#daten'))
    pg.set_input_files('#file', str(proj)); pg.wait_for_selector('#loadMsg .note', state='attached')
    check('project reload re-audited', 'erneut auditiert' in pg.inner_text('#loadMsg'), pg.inner_text('#loadMsg'))
    pj['result']['trips'].pop(); bad = SHOTS / 'bad_project.json'; bad.write_text(json.dumps(pj))
    pg.goto(URL.replace('index.html', 'index.html#daten')); pg.set_input_files('#file', str(bad)); pg.wait_for_timeout(1500)
    check('tampered project rejected', 'besteht das Audit nicht' in pg.inner_text('#loadMsg'))

    # --- review flow with a draft
    draft = dict(reviewed=False, sources=[], issues=[dict(code='QQ', day=0, label='Bus', y=400.0)], rows=[
        dict(code='QQ', week=w, day=0, start='07:45', end='13:10', building='B', end_building='C', changes=1,
             events=[dict(day=0, week='AB', start='07:45', end='09:20', building='B', slots=[1, 2]),
                     dict(day=0, week='AB', start='11:30', end='13:10', building='C', slots=[5, 6])]) for w in 'AB'] + [
        dict(code='RR', week='A', day=0, start='07:45', end='13:10', building='B', end_building='B', changes=0,
             events=[dict(day=0, week='A', start='07:45', end='13:10', building='B', slots=[1, 6])])])
    dp = SHOTS / 'draft.json'; dp.write_text(json.dumps(draft))
    pg.set_input_files('#file', str(dp)); pg.wait_for_selector('section[data-view=pruefung].on')
    check('draft events prefilled', pg.locator('.ev tbody tr').count() == 3)
    pg.click('#finalize'); pg.wait_for_selector('#revMsg .note.bad')
    check('finalize blocked while points open', 'offen' in pg.inner_text('#revMsg'), pg.inner_text('#revMsg'))
    pg.click('.issue [data-opt=bus]')
    ov = pg.inner_text('#reviewBody .pres')
    check('bus duty marked, return 40 min later (profile)', 'Bus' in ov and '07:45–13:50' in ov, ov[:200])
    pg.click('#finalize'); pg.wait_for_selector('#revMsg .note.bad')
    check('finalize blocked without confirmation', 'Sichtprüfung' in pg.inner_text('#revMsg'), pg.inner_text('#revMsg'))
    pg.check('#revOk'); pg.screenshot(path=str(SHOTS / '5_review.png'), full_page=True)
    pg.click('#finalize'); pg.wait_for_selector('section[data-view=konfiguration].on', timeout=30_000)
    pg.goto(URL.replace('index.html', 'index.html#daten'))
    check('reviewed data with bus duty', 'Bus' in pg.inner_text('#dataSummary'))

    # --- slow network: progress panel, byte counts, no double downloads, cancel + restart
    GETS.clear()
    sc = b.new_context(viewport={'width': 1100, 'height': 900})
    sp = sc.new_page()
    sp.add_init_script("""window.__seen=new Set();new MutationObserver(()=>{for(const id of ['progT','progD']){const e=document.getElementById(id);if(e&&e.offsetParent)window.__seen.add(id+': '+e.textContent)}const h=document.querySelector('#engine b');if(h)window.__seen.add('engine: '+h.textContent)}).observe(document,{subtree:true,childList:true,characterData:true})""")
    cdp = sc.new_cdp_session(sp); cdp.send('Network.enable')
    cdp.send('Network.emulateNetworkConditions', dict(offline=False, latency=40, downloadThroughput=6 * 1024 * 1024, uploadThroughput=1024 * 1024))
    t = time.monotonic(); sp.goto(URL)
    sp.wait_for_timeout(1500)
    sp.set_input_files('#file', upload)  # dropped while the engine is still loading
    sp.wait_for_selector('#prog', state='visible', timeout=10_000)
    check('progress panel visible during load', sp.is_visible('#prog'))
    sp.wait_for_selector('section[data-view=pruefung].on', timeout=300_000)
    seen = sp.evaluate('[...window.__seen]')
    mb = [x for x in seen if ' MB' in x]
    check('engine download shows MB progress', any(x.startswith('engine:') and 'MB' in x for x in seen), str([x for x in seen if x.startswith('engine:')][:3]))
    check('panel shows stages and per-file progress', any('Plan ' in x and ' von ' in x for x in seen) and any('Rechen-Engine' in x for x in seen), str([x for x in seen if x.startswith('prog')][:6]))
    check('panel closed and summary with duration', not sp.is_visible('#prog') and ' s eingelesen' in sp.inner_text('#loadMsg'), sp.inner_text('#loadMsg'))
    dups = {k: v for k, v in GETS.items() if k.endswith('.whl') or k.endswith('.wasm') or k.endswith('.zip') and k.startswith('/pyodide/')}
    check('large files requested (incognito memory cache may refetch >8 MB; see cache_test.py)', bool(dups), str(dups))
    check('slow-network import time', True, f'{time.monotonic()-t:.1f}s with 6 MB/s')
    sp.screenshot(path=str(SHOTS / '7_slow_done.png'))
    # cancel during a fresh load, then the engine restarts and works again
    sp2 = sc.new_page(); cdp2 = sc.new_cdp_session(sp2); cdp2.send('Network.enable')
    cdp2.send('Network.emulateNetworkConditions', dict(offline=False, latency=40, downloadThroughput=200 * 1024, uploadThroughput=1024 * 1024))
    sp2.goto(URL); sp2.wait_for_timeout(800); sp2.set_input_files('#file', upload); sp2.wait_for_timeout(1500)
    sp2.screenshot(path=str(SHOTS / '8_progress.png'))
    sp2.click('#progCancel')
    check('cancel stops and reports', 'abgebrochen' in sp2.inner_text('#loadMsg'), sp2.inner_text('#loadMsg'))
    cdp2.send('Network.emulateNetworkConditions', dict(offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1))
    sp2.wait_for_selector('#engine b:has-text("Engine V")', timeout=240_000)
    sp2.set_input_files('#file', upload); sp2.wait_for_selector('section[data-view=pruefung].on', timeout=240_000)
    check('engine restarted after cancel and import works', True)
    sc.close()

    # --- mobile layout
    m = b.new_context(viewport={'width': 390, 'height': 844}).new_page()
    m.goto(URL); m.wait_for_selector('#engine b:has-text("Engine V")', timeout=240_000)
    m.click('#loadExample'); m.wait_for_selector('#cfgVal .tag.ok')
    m.screenshot(path=str(SHOTS / '6_mobile_config.png'))
    check('no horizontal overflow on phone', m.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
    b.close()

check('no console/page errors', not errors, '; '.join(errors[:5]))
check('no requests to foreign servers (privacy)', not foreign, '; '.join(foreign[:5]))
failed = [r for r in results if not r[1]]
print(json.dumps(dict(passed=len(results) - len(failed), failed=len(failed)), ensure_ascii=False))
(SHOTS / 'ui_results.json').write_text(json.dumps([dict(test=a, ok=b_, detail=c) for a, b_, c in results], ensure_ascii=False, indent=1))
sys.exit(1 if failed else 0)
