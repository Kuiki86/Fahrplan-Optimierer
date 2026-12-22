#!/usr/bin/env python3
"""Build the static web app (webapp/dist) from the unchanged engine sources.

The build refuses to run if any engine file differs from ORIGINAL_MANIFEST.json,
so the browser always computes with the audited V1.5.5 engine.

    python webapp/build.py --reportlab-wheel reportlab-4.4.9-py3-none-any.whl
    python webapp/build.py --pyodide-index /pyodide/   # local test build
"""
import argparse, hashlib, json, shutil, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / 'skills/fahrplan/scripts'
CDN = 'https://cdn.jsdelivr.net/pyodide/v0.29.5/full/'
CORE = ('pyodide.js', 'pyodide.asm.js', 'pyodide.asm.wasm', 'python_stdlib.zip')
PACKAGES = ('numpy', 'scipy', 'pillow', 'pymupdf')
ENGINE_VERSION = '1.5.6'
# Freigegebene Abweichungen vom Original V1.5.5 (Freigabe 22.12.2026): nur die Option changes_priority.
# strip() bildet jede Zeile auf die Originalzeile ab (None = zusätzliche Zeile); der Build prüft das.
ALLOWED_CHANGES = {'engine.py': dict(strip=lambda l: None if ('V1.5.6' in l or l.startswith(' if changes_priority:') or 'o.insert(o.index(0)+1,5)' in l)
                                     else l.replace(', changes_priority=False', ''))}
sys.path[:0] = [str(HERE), str(SCRIPTS)]
from bridge import ENGINE_FILES  # noqa: E402  (pure constant import; bridge imports engine lazily below)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--reportlab-wheel', type=Path, required=True, help='reportlab py3-none-any wheel (pure Python)')
    p.add_argument('--pyodide-dir', type=Path, help='entpackte Pyodide-0.29.5-Distribution: Laufzeit und Pakete werden ins Artefakt gelegt (empfohlen)')
    p.add_argument('--pyodide-index', help='nur diese Quelle verwenden (Test), z. B. /pyodide/')
    p.add_argument('--out', type=Path, default=HERE / 'dist')
    p.add_argument('--source-url', default='', help='öffentlicher Quellcode (AGPL-3.0, Netzwerk-Klausel), z. B. https://github.com/NAME/REPO')
    p.add_argument('--fonts-dir', type=Path, default=HERE / 'fonts', help='selbst gehostete Schriften (woff2)')
    p.add_argument('--example', type=Path, default=ROOT / 'examples/synthetic_demo.json')
    a = p.parse_args()

    original = {m['path'].rsplit('/', 1)[-1]: m['sha256'] for m in json.loads((ROOT / 'ORIGINAL_MANIFEST.json').read_text(encoding='utf-8'))
                if m['path'].startswith('skills/fahrplan/scripts/')}
    files, manifest, changed = {}, [], []
    for name in ENGINE_FILES:
        raw = (SCRIPTS / name).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != original.get(name):
            if name not in ALLOWED_CHANGES:
                raise SystemExit(f'Engine-Datei weicht ohne Freigabe vom Original ab: {name}')
            ref = (ROOT / 'original-openai/skills/fahrplan/scripts' / name).read_text(encoding='utf-8').splitlines()
            mine = [ALLOWED_CHANGES[name]['strip'](l) for l in raw.decode('utf-8').splitlines()]
            if [l for l in mine if l is not None] != ref:
                raise SystemExit(f'{name}: Änderung geht über die freigegebene Option hinaus')
            changed.append(name)
        files[name] = raw.decode('utf-8')
        manifest.append(dict(path='skills/fahrplan/scripts/' + name, sha256=digest))
    manifest.append(dict(path='_engine', engine_version=ENGINE_VERSION if changed else '1.5.5', base='1.5.5', changed=changed))

    example = json.loads(a.example.read_text(encoding='utf-8'))
    if example.get('synthetic') is not True:
        raise SystemExit('Beispiel muss als synthetisch gekennzeichnet sein')

    rl = {}
    with zipfile.ZipFile(a.reportlab_wheel) as z:
        for info in z.infolist():
            n = info.filename
            if n.startswith('reportlab/') and n.endswith('.py'):
                rl[n] = z.read(info).decode('utf-8')
            elif n.endswith('LICENSE') or n.endswith('LICENSE.txt'):
                rl['reportlab/LICENSE.txt'] = z.read(info).decode('utf-8', 'replace')
    if 'reportlab/__init__.py' not in rl:
        raise SystemExit('Kein ReportLab-Wheel')

    out = a.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / 'engine_bundle.json').write_text(json.dumps(dict(
        files=files, bridge=(HERE / 'bridge.py').read_text(encoding='utf-8'),
        extra={'assist.py': (HERE / 'assist.py').read_text(encoding='utf-8')},
        profile=json.loads((HERE / 'profiles/igs_friesland_nord.json').read_text(encoding='utf-8')),
        manifest=manifest, example=example), ensure_ascii=False), encoding='utf-8')
    (out / 'reportlab_bundle.json').write_text(json.dumps(rl, ensure_ascii=False), encoding='utf-8')
    if a.pyodide_index:
        sources = [a.pyodide_index]
    elif a.pyodide_dir:
        sources = ['pyodide/']   # keine fremden Server (Datenschutz, Artefakt-Freigabe)
        vend = out / 'pyodide'; vend.mkdir()
        lock = json.loads((a.pyodide_dir / 'pyodide-lock.json').read_text(encoding='utf-8'))
        if lock['info']['python'] != '3.13.2':
            raise SystemExit('Pyodide-Version passt nicht (erwartet 0.29.5 / Python 3.13.2)')
        keep = set()
        def need(n):
            if n not in keep:
                keep.add(n); [need(d) for d in lock['packages'][n]['depends']]
        for n in PACKAGES: need(n)
        lock['packages'] = {n: v for n, v in lock['packages'].items() if n in keep}
        (vend / 'pyodide-lock.json').write_text(json.dumps(lock), encoding='utf-8')
        for f in list(CORE) + [lock['packages'][n]['file_name'] for n in sorted(keep)]:
            src = a.pyodide_dir / f
            if src.stat().st_size > 32 * 1024 * 1024:
                raise SystemExit(f'{f} ist größer als 32 MiB (Artefakt-Grenze)')
            if 'sha256' in lock['packages'].get(f.split('-')[0], {}):
                if hashlib.sha256(src.read_bytes()).hexdigest() != lock['packages'][f.split('-')[0]]['sha256']:
                    raise SystemExit(f'Prüfsumme von {f} stimmt nicht')
            # archives (.zip/.whl) are not served by the artifact viewer: stored with a served suffix (.wasm), same bytes
            shutil.copy(src, vend / (f + '.wasm' if f.endswith(('.zip', '.whl')) else f))
    else:
        sources = [CDN]
    (out / 'worker.js').write_text((HERE / 'src/worker.js').read_text(encoding='utf-8')
                                   .replace('__PYODIDE_SOURCES__', json.dumps(sources)), encoding='utf-8')
    (out / 'index.html').write_text((HERE / 'src/index.html').read_text(encoding='utf-8').replace('__SOURCE_URL__', a.source_url or '__SOURCE_URL__'), encoding='utf-8')
    (out / 'fonts').mkdir()
    for f in sorted(a.fonts_dir.glob('*.woff2')):
        shutil.copy(f, out / 'fonts' / f.name)
    shutil.copy(ROOT / 'LICENSE', out / 'LICENSE.txt')
    (out / 'THIRD_PARTY_NOTICES.txt').write_text((ROOT / 'THIRD_PARTY_NOTICES.md').read_text(encoding='utf-8'), encoding='utf-8')
    sizes = {f.name: f.stat().st_size for f in out.iterdir()}
    print(json.dumps(dict(out=str(out), sources=sources, files=sizes, pyodide_files=sorted(f.name for f in (out / 'pyodide').iterdir()) if (out / 'pyodide').exists() else []), indent=1))


if __name__ == '__main__':
    main()
