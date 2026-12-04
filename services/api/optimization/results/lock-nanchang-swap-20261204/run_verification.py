"""Direct C verification only; no AI, browser, production DB or history dependency."""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import os
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from services.api import campus_menu, core
from services.api.optimization import solve, validate_plan
from services.api.optimization.budget_policy import solve_budget


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path, required=True)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    files = ['services/api/optimization/'+p for p in ('solver.py','budget_policy.py','validation.py')]
    source_hash = {f: hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files}
    with TemporaryDirectory() as tmp:
        db = Path(tmp)/'campus.sqlite3'
        stats = campus_menu.import_catalog(ROOT/'services/api/campus_data/zjut-20261202.csv',
            ROOT/'services/api/campus_data/zjut-20261202-sources.csv', path=db)
        with patch.dict(os.environ, {'NUTRICAMPUS_CAMPUS_DB': str(db)}): rows = campus_menu.menu()
    noodles = [d for d in rows if d['canteen']=='家和堂' and d['name']=='南昌拌粉']
    eggs = [d for d in rows if d['canteen']=='家和堂' and d['name']=='煎蛋']
    assert {d['id'] for d in noodles} == {'FOOD-20261202-0012','FOOD-20261202-0367'}
    assert [d['id'] for d in eggs] == ['FOOD-20261202-0001']
    veg = min((d for d in rows if d['canteen']=='家和堂' and d['category']=='蔬菜'),
              key=lambda d:(d['price_fen'],d['id']))
    canonical = json.dumps(rows,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    manifest = {'timestamp':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
      'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
      'source_sha256':source_hash,'snapshot_sha256':hashlib.sha256(canonical).hexdigest(),
      'import':stats,'dataset_kind':'campus_reference','supply':'unknown','human_verified':False,
      'python':platform.python_version(),'platform':platform.platform(),
      'kept_offerings':[{k:d[k] for k in ('id','name','price_fen')} for d in noodles],
      'excluded_offerings':[{k:d[k] for k in ('id','name','price_fen')} for d in eggs],
      'scope':'direct algorithm; explicit required_ids keyword and excluded_ids; no A/B AI parameter transport tested'}
    observations = []
    for noodle in noodles:
        previous = [noodle['id'],eggs[0]['id'],veg['id']]
        base = {'canteen':'家和堂','budget_fen':3000,'prefs':[],'taste':'all','goal':'balanced'}
        assert core.validate_plan(previous,base,rows)['pass']
        payload = dict(base,previous_ids=previous,excluded_ids=[d['id'] for d in eggs])
        context = {'required_ids':[noodle['id']]}
        for backend in ('production_cp_sat','enumeration'):
            start = time.perf_counter()
            result = (solve(payload,rows,recommendation_context=context) if backend=='production_cp_sat' else
                      solve_budget(payload,rows,backend='enumeration',recommendation_context=context))
            plans = []
            for plan in result['plans']:
                check = validate_plan(plan['ids'],payload,rows,required_ids=[noodle['id']])
                independent = core.validate_plan(plan['ids'],payload,rows)
                plans.append({'ids':plan['ids'],'names':[d['name'] for d in plan['items']],
                    'price_fen':plan['price_fen'],'required_id_kept':noodle['id'] in plan['ids'],
                    'excluded_ids_absent':not (set(payload['excluded_ids']) & set(plan['ids'])),
                    'replacement_side_present':any(d['category']=='配菜' and d['id'] not in payload['excluded_ids'] for d in plan['items']),
                    'authoritative_price_matches':plan['price_fen']==check['price_fen'],
                    'within_budget':plan['price_fen']<=3000,'c_check':check,'a_check':independent})
            observations.append({'backend':backend,'payload':payload,'recommendation_context':context,
                'status':result['status'],'duration_ms':(time.perf_counter()-start)*1000,
                'plans':plans,'diagnostics':result['diagnostics'],'warnings':result['warnings']})
    passed = lambda p: all(p[k] for k in ('required_id_kept','excluded_ids_absent','replacement_side_present',
        'authoritative_price_matches','within_budget')) and p['c_check']['pass'] and p['a_check']['pass']
    plans = [p for o in observations for p in o['plans']]
    summary = {'observations':len(observations),'returned_plans':len(plans),
        'all_checks_pass':all(o['status']=='ok' and len(o['plans'])==3 for o in observations) and all(map(passed,plans)),
        'violating_plans':sum(not passed(p) for p in plans),'ai_transport_tested':False,
        'history_or_D_required_for_this_check':False,
        'algorithm_source_unchanged':source_hash=={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files}}
    (args.out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    (args.out/'observations.jsonl').write_text(''.join(json.dumps(o,ensure_ascii=False)+'\n' for o in observations))
    (args.out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary,ensure_ascii=False))
    assert summary['all_checks_pass'] and summary['algorithm_source_unchanged']


if __name__=='__main__': main()
