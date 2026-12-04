"""PR24 follow-up acceptance; public reference data, no model or remote writes."""
import argparse
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import http.client
from http.server import ThreadingHTTPServer
import itertools
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time
import types
from unittest.mock import patch
import uuid

from services.api import campus_menu, core
from services.api.integrations import Integrations
from services.api.server import APIHandler
from services.api.optimization import solve, validate_plan
from services.api.optimization.budget_policy import solve_budget


def canonical(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))


def audit_prices(payload, rows):
    """Exact attainable prices, retaining each hard-feature/price signature.

    No optimizer filter/model/ranker is called. Price vectors, not numbers of
    recipes, are counted. Every witness uses authoritative unchanged rows and
    A's independent validator. Goal is deliberately not a hard exclusion.
    """
    c=core._conditions(payload)
    pools=defaultdict(lambda:defaultdict(dict))
    for d in rows:
        if (d['available'] is True and d['id'] not in c['excluded']
                and c['canteen'] in ('','all','所有食堂',d['canteen'])
                and all(d[tag] is False for tag in c['tags'])
                and (c['taste']!='mild' or d['spicy'] is False)):
            pools[d['canteen']][d['category']].setdefault((d['price_fen'],d['spicy'] is True),d)
    prices={}
    for pool in pools.values():
        plates=itertools.chain(((d,) for d in pool['套餐'].values()),
            itertools.product(*(pool[k].values() for k in core.CATEGORIES)))
        for plate in plates:
            ids=[d['id'] for d in plate]
            if core.validate_plan(ids,payload,list(plate))['pass']:
                prices.setdefault(sum(d['price_fen'] for d in plate),ids)
    return {'payload':payload,'maximum_fen':max(prices,default=None),'minimum_fen':min(prices,default=None),
            'attainable_total_prices_fen':sorted(prices), 'witness_ids_by_total':prices,
            'note':'Exact price envelope for complete same-canteen plates; not a recipe count or supply guarantee.'}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--baseline',type=Path,required=True)
    cli.add_argument('--repeat',type=int,default=3)
    args=cli.parse_args()
    if args.repeat<1:cli.error('repeat must be positive')
    args.out.mkdir(parents=True,exist_ok=False)
    run_id='TASK-010-budget-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    old=types.ModuleType('services.api.optimization.pr24_before_budget')
    old.__package__='services.api.optimization'
    exec(compile(args.baseline.read_text(),str(args.baseline),'exec'),old.__dict__)
    output=[]
    stream=(args.out/'observations.jsonl').open('w',encoding='utf-8')
    def record(phase,payload,result,elapsed,extra=None):
        x={'run_id':run_id,'phase':phase,'payload':payload,'status':result['status'],'duration_ms':elapsed,
           'plans':[{'ids':p['ids'],'names':[d['name'] for d in p['items']], 'price_fen':p['price_fen'],
                     'valid':validate_plan(p['ids'],payload,rows)['pass']} for p in result['plans']],
           'warnings':result['warnings'],'diagnostics':result.get('diagnostics'), **(extra or {})}
        stream.write(canonical(x)+'\n');stream.flush();output.append(x)
        return x
    with TemporaryDirectory() as tmp:
        db=Path(tmp)/'campus.sqlite3'
        stats=campus_menu.import_catalog(Path('services/api/campus_data/zjut-20261202.csv'),
            Path('services/api/campus_data/zjut-20261202-sources.csv'),path=db)
        with patch.dict(os.environ,{'NUTRICAMPUS_CAMPUS_DB':str(db)}):rows=campus_menu.menu()
        cases=[{'canteen':can,'budget_fen':b,'prefs':[],'taste':'all','goal':'balanced'}
               for can in ('家和堂','养贤府') for b in (1500,2000,3000)]
        audits=[audit_prices(p,rows) for p in cases]
        for pref in ('noMeat','noEgg'):
            audits.append(audit_prices(dict(cases[2],prefs=[pref]),rows))
        (args.out/'price-audit.json').write_text(json.dumps(audits,ensure_ascii=False,indent=2)+'\n')
        source_files=['services/api/optimization/'+p for p in ('solver.py','budget_policy.py','validation.py','budget_experiments.py')]
        manifest={'run_id':run_id,'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
          'pr24_commit':'9055a63','main_commit':'934ad87','repeat':args.repeat,'time_limit_s':2,'seed':0,'threads':1,
          'dataset_kind':'campus_reference','human_verified':False,'supply':'unknown','ingredient_facts':'all original labels unknown',
          'import':stats,'snapshot_sha256':hashlib.sha256(canonical(rows).encode()).hexdigest(),
          'python':platform.python_version(),'platform':platform.platform(),
          'source_sha256':{f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in source_files},
          'baseline_sha256':hashlib.sha256(args.baseline.read_bytes()).hexdigest(),
          'http_forwarder':'proposed C-only test adapter, NOT current production A/D integration; no shared session state',
          'recent_history':'last 20 displayed plates supplied explicitly per request, includes all three returned plates'}
        (args.out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
        for rep in range(args.repeat):
            variants=[('pr24',old.solve),('budget_cp_sat',lambda p,d:solve_budget(p,d,backend='cp_sat')),
                      ('budget_enumeration',lambda p,d:solve_budget(p,d,backend='enumeration'))]
            for case_id,payload in enumerate(cases):
                for variant,engine in variants if rep%2==0 else reversed(variants):
                    start=time.perf_counter();result=engine(payload,rows)
                    record('price_comparison',payload,result,(time.perf_counter()-start)*1000,
                        {'repeat':rep,'case':case_id,'variant':variant,'oracle_max_fen':audits[case_id]['maximum_fen']})
        for backend in ('cp_sat','enumeration'):
            history=[]
            for turn in range(5):
                payload=cases[2];ctx={'recent_plan_ids':deepcopy(history[-20:]),'required_ids':[]}
                start=time.perf_counter();r=solve_budget(payload,rows,backend=backend,recommendation_context=ctx)
                record('five_generations',payload,r,(time.perf_counter()-start)*1000,
                       {'turn':turn,'variant':backend,'recommendation_context':ctx})
                history.extend(p['ids'] for p in r['plans'])
        # Actual A HTTP pipeline: current behavior vs the precise proposed
        # keyword-forwarding boundary. Only test handler composition differs.
        def forward(payload,dishes):
            return solve(payload,dishes,recommendation_context=payload.get('recommendation_context'))
        with patch.dict(os.environ,{'NUTRICAMPUS_CAMPUS_DB':str(db)}):
            for variant,fn in (('current_http',solve),('proposed_context_forwarder',forward)):
                class Handler(APIHandler):
                    menu_mode='campus'
                    integrations=Integrations(solver=fn,validator=validate_plan)
                    def log_message(self,*args):pass
                server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
                thread=Thread(target=server.serve_forever,daemon=True);thread.start()
                history=[];previous=[]
                try:
                    for turn in range(5):
                        payload=dict(cases[2],previous_ids=previous)
                        if variant=='proposed_context_forwarder':payload['recommendation_context']={'recent_plan_ids':history[-20:],'required_ids':[]}
                        conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                        start=time.perf_counter()
                        try:
                            with patch('services.api.integrations.core.plan',side_effect=AssertionError('C fallback forbidden')):
                                conn.request('POST','/api/plan',json.dumps(payload),{'Content-Type':'application/json'})
                                response=conn.getresponse();result=json.loads(response.read())
                            record('http',payload,result,(time.perf_counter()-start)*1000,
                                   {'variant':variant,'turn':turn,'http_status':response.status,
                                    'forwarder_is_test_only':variant=='proposed_context_forwarder'})
                            previous=result['plans'][0]['ids'] if result['plans'] else []
                            history.extend(p['ids'] for p in result['plans'])
                        finally:conn.close()
                finally:server.shutdown();thread.join();server.server_close()
    stream.close()
    summary={'run_id':run_id,'observations':len(output),'timeouts':sum(r['status']=='degraded' for r in output),
             'returned_plans':sum(len(r['plans']) for r in output),
             'violating_plans':sum(not p['valid'] for r in output for p in r['plans']),'variants':{}}
    for variant in sorted({r['variant'] for r in output}):
        records=[r for r in output if r['variant']==variant]
        times=sorted(r['duration_ms'] for r in records)
        summary['variants'][variant]={'observations':len(records),'timeouts':sum(r['status']=='degraded' for r in records),
            'mean_ms':statistics.mean(times),'p50_ms':statistics.median(times),'p95_ms':times[__import__('math').ceil(.95*len(times))-1]}
    for phase,variant in [('five_generations','cp_sat'),('five_generations','enumeration'),('http','current_http'),('http','proposed_context_forwarder')]:
        records=[r for r in output if r['phase']==phase and r['variant']==variant]
        keys={tuple(sorted((d['category'],''.join(d['name'].split()).casefold()) for d in rows if d['id'] in r['plans'][0]['ids']))
              for r in records if r['plans']}
        summary['variants'][variant]['unique_first_plates_in_five']=len(keys)
    (args.out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
