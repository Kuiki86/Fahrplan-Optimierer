#!/usr/bin/env python3
"""Run original executable regression scripts in an isolated temporary copy.
The original sources remain byte-identical; only hardcoded test output paths
are mapped into the temporary workspace for portability.
"""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
HEAVY = {'test_dense.py', 'test_export_large.py', 'test_export_rows.py', 'test_repair.py'}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--quick', action='store_true', help='Skip four lengthy tests')
    p.add_argument('--review-pdf', type=Path, help='Original fixture required by test_review.py')
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--timeout', type=int, default=180, help='Per-test timeout in seconds')
    p.add_argument('--report', type=Path, help='Save JSON report')
    args = p.parse_args()
    if args.jobs < 1 or args.timeout < 1: p.error('jobs/timeout must be positive')
    if args.review_pdf and not args.review_pdf.is_file(): p.error('review PDF not found')
    review_pdf = str(args.review_pdf.resolve()) if args.review_pdf else None
    with tempfile.TemporaryDirectory(prefix='fahrplan-tests-') as td:
        root = Path(td); scripts = root/'scripts'; output = root/'out'; scratch = root/'scratch'
        shutil.copytree(HERE/'scripts', scripts)
        output.mkdir(); scratch.mkdir()
        for f in scripts.glob('test_*.py'):
            src = f.read_text(encoding='utf-8')
            src = src.replace('/mnt/data/', output.as_posix()+'/').replace('/tmp/fp150', scratch.as_posix())
            f.write_text(src, encoding='utf-8')
        tests = sorted(scripts.glob('test_*.py'))
        env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
        def run(f):
            if f.name == 'test_review.py' and not review_pdf:
                return {'test': f.name, 'status': 'SKIP', 'reason': 'Original PDF fixture not supplied'}
            if args.quick and f.name in HEAVY:
                return {'test': f.name, 'status': 'SKIP', 'reason': 'Quick mode'}
            command = [sys.executable, str(f)]
            if f.name == 'test_review.py': command.append(review_pdf)
            start = time.monotonic()
            try:
                res = subprocess.run(command, cwd=scripts, env=env, capture_output=True, text=True, timeout=args.timeout)
                return {'test':f.name, 'status':'PASS' if res.returncode == 0 else 'FAIL', 'seconds': round(time.monotonic()-start, 3), 'stdout':res.stdout, 'stderr':res.stderr}
            except subprocess.TimeoutExpired:
                return {'test':f.name, 'status':'TIMEOUT', 'seconds':round(time.monotonic()-start,3)}
        results=[]
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for future in concurrent.futures.as_completed([pool.submit(run,f) for f in tests]):
                item=future.result(); results.append(item); print(item['status'], item['test'], item.get('seconds',''), flush=True)
        results.sort(key=lambda x:x['test'])
    summary={s:sum(r['status']==s for r in results) for s in ('PASS','FAIL','SKIP','TIMEOUT')}
    print(summary,flush=True)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps({'summary':summary,'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
    return int(bool(summary['FAIL'] or summary['TIMEOUT']))

if __name__ == '__main__': raise SystemExit(main())
