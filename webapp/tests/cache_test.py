"""Download-once check with a normal (disk-cached) Chrome profile.
    python webapp/tests/cache_test.py DIST PYODIDE_DIR
"""
import http.server,threading,sys,tempfile,time
from pathlib import Path
DIST,PYO=Path(sys.argv[1]),Path(sys.argv[2]); GETS={}
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith('/pyodide/'): self.send_header('Cache-Control','public, max-age=31536000, immutable')
        super().end_headers()
    def do_GET(self):
        GETS[self.path]=GETS.get(self.path,0)+1; return super().do_GET()
    def translate_path(self,path):
        path=path.split('?')[0]
        return str(PYO/path[9:]) if path.startswith('/pyodide/') and not (DIST/'pyodide').exists() else str(DIST/path.lstrip('/'))
    def log_message(self,*a): pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),H); threading.Thread(target=s.serve_forever,daemon=True).start()
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    ctx=p.chromium.launch_persistent_context(tempfile.mkdtemp(),executable_path='/usr/bin/google-chrome',args=['--no-sandbox'],headless=True)
    pg=ctx.new_page(); pg.goto(f'http://127.0.0.1:{s.server_port}/index.html')
    pg.wait_for_selector('#engine b:has-text("Engine V")',timeout=240000)
    pg.wait_for_function("!document.querySelector('#busy')||!document.querySelector('#busy').textContent",timeout=120000); time.sleep(2)
    first={k:v for k,v in GETS.items() if k.endswith(('.whl','.wasm','.zip'))}; print('erster Besuch:',first)
    pg.reload(); pg.wait_for_selector('#engine b:has-text("Engine V")',timeout=240000); time.sleep(3)
    again={k:v for k,v in GETS.items() if k.endswith(('.whl','.wasm','.zip'))}; print('nach Neuladen:',again)
    assert len(first)==6 and all(v==1 for v in first.values()), 'doppelter Download'
    assert again==first, 'Neuladen hat erneut heruntergeladen'
    print('PASS cache: jede große Datei einmal geladen, Neuladen ohne Download')
    ctx.close()
