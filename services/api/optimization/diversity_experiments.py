"""Local before/after B-feedback audit; no model calls or supply certification."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import statistics
import subprocess
import time
import types
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
from services.api import campus_menu
from services.api.optimization import solver
from services.api.optimization.validation import validate_plan


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--repeat', type=int, default=3)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error('repeat must be positive')
    args.out.mkdir(parents=True, exist_ok=False)
    old = types.ModuleType('services.api.optimization.before_diversity')
    old.__package__ = 'services.api.optimization'
    exec(compile(args.baseline.read_text(), str(args.baseline), 'exec'), old.__dict__)
    with TemporaryDirectory() as temp:
        db = Path(temp)/'reference.sqlite3'
        stats = campus_menu.import_catalog(Path('services/api/campus_data/zjut-20261202.csv'),
            Path('services/api/campus_data/zjut-20261202-sources.csv'), path=db)
        with patch.dict(os.environ, {'NUTRICAMPUS_CAMPUS_DB': str(db)}):
            rows = campus_menu.menu()
    canonical = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    manifest = {'kind': 'campus_reference', 'supply': 'unknown', 'human_verified': False,
        'import': stats, 'snapshot_sha256': hashlib.sha256(canonical).hexdigest(),
        'git_base': subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
        'python': platform.python_version(), 'platform': platform.platform(),
        'repeat': args.repeat, 'time_limit_s': 2, 'threads': 1, 'seed': 0,
        'baseline_sha256': hashlib.sha256(args.baseline.read_bytes()).hexdigest(),
        'solver_sha256': hashlib.sha256(Path(solver.__file__).read_bytes()).hexdigest(),
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (args.out/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
    observations = []
    cases = [{'canteen': canteen, 'budget_fen': budget} for canteen in ('', '养贤府', '家和堂')
             for budget in (500, 3000)]
    cases += [{'budget_fen': budget, 'prefs': [pref]} for budget in (500,3000) for pref in ('noMeat','noEgg')]
    variants = [(version, backend, getattr(module, 'solve_'+backend))
                for version, module in [('before', old), ('after', solver)]
                for backend in ('enumeration','cp_sat')]
    with (args.out/'observations.jsonl').open('w') as stream:
        for repeat in range(args.repeat):
            for case_id, payload in enumerate(cases):
                for version, backend, engine in (variants if repeat%2==0 else list(reversed(variants))):
                    start = time.perf_counter()
                    result = engine(payload, rows)
                    record = {'repeat': repeat, 'case': case_id, 'payload': payload,
                        'version': version, 'backend': backend, 'status': result['status'],
                        'elapsed_ms': (time.perf_counter()-start)*1000,
                        'diagnostics': result['diagnostics'], 'warnings': result['warnings'],
                        'plans': [{'ids': p['ids'], 'names': [d['name'] for d in p['items']],
                            'price_fen': p['price_fen'],
                            'valid': validate_plan(p['ids'],payload,rows)['pass']} for p in result['plans']]}
                    stream.write(json.dumps(record,ensure_ascii=False)+'\n'); stream.flush()
                    observations.append(record)
    summary = {}
    for version,backend,_ in variants:
        records = [r for r in observations if r['version']==version and r['backend']==backend]
        times = sorted(r['elapsed_ms'] for r in records)
        plans = [p for r in records for p in r['plans']]
        summary[version+'/'+backend] = {'observations': len(records),
            'timeouts': sum(r['status']=='degraded' for r in records),
            'returned_plans': len(plans), 'violations': sum(not p['valid'] for p in plans),
            'mean_ms': statistics.mean(times), 'p50_ms': statistics.median(times),
            'p95_ms': times[__import__('math').ceil(.95*len(times))-1]}
    (args.out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary,ensure_ascii=False))


if __name__ == '__main__':
    run()
