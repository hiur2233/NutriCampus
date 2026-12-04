"""TASK-010 PR24 follow-up: independently enumerated budget portfolio checks."""
from copy import deepcopy
import importlib.util
import itertools
import random
from collections import Counter
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from services.api import core
from services.api.optimization import solve, solver
from services.api.optimization.budget_policy import solve_budget
from services.api.optimization.validation import validate_plan
from test_campus_scale import offering


def semantic(plate):
    return frozenset((d['canteen'],d['category'],''.join(d['name'].split()).casefold()) for d in plate)


def exhaustive(payload, rows, required=()):
    return [p for n in (1,3) for p in itertools.combinations(rows,n)
            if set(required).issubset(d['id'] for d in p)
            and core.validate_plan([d['id'] for d in p],payload,rows)['pass']]


class BudgetPolicyTests(unittest.TestCase):
    def backends(self):
        yield 'enumeration'
        if importlib.util.find_spec('ortools'):
            yield 'cp_sat'

    def check(self,result,payload,rows,required=()):
        prices=[p['price_fen'] for p in result['plans']]
        self.assertEqual(prices,sorted(prices,reverse=True))
        self.assertTrue(all(p<=payload.get('budget_fen',2000) for p in prices))
        keys=[]
        for p in result['plans']:
            self.assertTrue(validate_plan(p['ids'],payload,rows,required_ids=required)['pass'])
            keys.append(semantic(p['items']))
        self.assertEqual(len(keys),len(set(keys)))

    def test_example_sorted_22_17_5_and_goal_does_not_hide_high_price(self):
        rows=[offering(str(p),name=str(p),price_fen=p) for p in (500,1700,2200)]
        rows += [offering('rice','主食',name='杂粮饭',price_fen=100),
                 offering('tofu','配菜',name='豆腐',price_fen=100),
                 offering('veg','蔬菜',name='青菜',price_fen=300)]
        for backend in self.backends():
            r=solve_budget({'budget_fen':3000},rows,backend=backend)
            self.assertEqual(r['status'],'ok')
            self.assertEqual([p['price_fen'] for p in r['plans']],[2200,1700,500])
            self.check(r,{'budget_fen':3000},rows)

    def test_full_small_subsets_match_price_envelope_and_economy_with_and_without_pruning(self):
        rows=[offering(f'{cat}{i}',cat,name=('米饭','土豆','青菜')[j]+str(i),price_fen=100+200*i)
              for j,cat in enumerate(core.CATEGORIES) for i in range(4)]
        rows += [offering('cheap',name='省钱套餐',price_fen=200),
                 offering('expensive',name='贵套餐',price_fen=1700)]
        for backend in self.backends():
            for prune in (True,False):
                for budget in (500,1500,2000,3000):
                    payload={'budget_fen':budget}
                    plates=exhaustive(payload,rows)
                    r=solve_budget(payload,rows,backend=backend,prune=prune)
                    self.assertEqual(r['status'],'ok')
                    self.check(r,payload,rows)
                    self.assertEqual(r['diagnostics']['max_feasible_price_fen'],max(sum(d['price_fen'] for d in p) for p in plates))
                    self.assertEqual(r['plans'][0]['price_fen'],r['diagnostics']['max_feasible_price_fen'])
                    self.assertEqual(r['plans'][-1]['price_fen'],min(sum(d['price_fen'] for d in p) for p in plates))

    def test_explicit_keep_is_hard_and_automatic_previous_is_only_price_tie_hint(self):
        rows=[offering('rice','主食',price_fen=200),offering('side','配菜',price_fen=700),
              offering('veg','蔬菜',price_fen=300),offering('high',name='高价套餐',price_fen=2900)]
        for backend in self.backends():
            payload={'budget_fen':3000,'previous_ids':['rice','side','veg']}
            r=solve_budget(payload,rows,backend=backend)
            self.assertEqual(r['plans'][0]['price_fen'],2900)
            ctx={'required_ids':['rice']}
            r=solve_budget(payload,rows,backend=backend,recommendation_context=ctx)
            self.check(r,payload,rows,['rice'])
            self.assertTrue(all('rice' in p['ids'] for p in r['plans']))
            r=solve_budget(dict(payload,excluded_ids=['rice']),rows,backend=backend,recommendation_context=ctx)
            self.assertEqual(r['status'],'infeasible')
            self.assertFalse(r['plans'])
            self.assertTrue(any('保留' in w for w in r['warnings']))

    def test_five_regenerations_new_semantic_tops_even_with_many_same_price_names_and_pruning(self):
        rows=[offering(str(i),name=f'近预算套餐{i}',price_fen=2900) for i in range(18)]
        rows += [offering('cheap',name='省钱套餐',price_fen=500)]
        for backend in self.backends():
            history=[]; tops=[]
            for _ in range(5):
                r=solve_budget({'budget_fen':3000},rows,backend=backend,recommendation_context={'recent_plan_ids':history[-20:]})
                self.assertEqual(r['status'],'ok')
                self.check(r,{'budget_fen':3000},rows)
                tops.append(semantic(r['plans'][0]['items']))
                history.extend(p['ids'] for p in r['plans'])
            self.assertEqual(len(set(tops)),5)

    def test_reserving_cheaper_same_name_cannot_hide_the_attainable_maximum(self):
        rows = [offering('same-cheap', name='同名套餐', price_fen=500),
                offering('same-high', name='同名套餐', price_fen=3000),
                offering('other-a', name='别的套餐甲', price_fen=2200),
                offering('other-b', name='别的套餐乙', price_fen=1700)]
        for backend in self.backends():
            r = solve_budget({'budget_fen':3000}, rows, backend=backend)
            self.assertEqual([p['price_fen'] for p in r['plans']],[3000,2200,1700])
            self.check(r,{'budget_fen':3000},rows)
            r = solve_budget({'budget_fen':3000}, rows[:2], backend=backend)
            self.assertEqual([p['price_fen'] for p in r['plans']],[3000])
            self.check(r,{'budget_fen':3000},rows[:2])

    def test_rotation_shortage_is_not_misreported_as_hard_constraint_shortage(self):
        rows = [offering('seen',name='旧的高价盘',price_fen=3000),
                offering('fresh',name='新的近预算盘',price_fen=2700),
                offering('cheap',name='省钱盘',price_fen=500)]
        payload = {'budget_fen':3000}
        self.assertEqual(len(exhaustive(payload,rows)),3)
        for backend in self.backends():
            r = solve_budget(payload,rows,backend=backend,
                             recommendation_context={'recent_plan_ids':[['seen']]})
            self.assertEqual([p['price_fen'] for p in r['plans']],[2700,500])
            self.assertIn('轮换',''.join(r['warnings']))
            self.assertNotIn('硬约束且菜名组合不同的完整餐盘不足',''.join(r['warnings']))
            self.check(r,payload,rows)

    def test_true_1050_ceiling_and_one_plate_repeat_explained(self):
        rows=[offering('only',price_fen=1050)]
        for backend in self.backends():
            r=solve_budget({'budget_fen':3000},rows,backend=backend,recommendation_context={'recent_plan_ids':[['only']]})
            self.assertEqual(r['status'],'ok')
            self.assertEqual([p['price_fen'] for p in r['plans']],[1050])
            self.assertEqual(r['diagnostics']['max_feasible_price_fen'],1050)
            self.assertIn('10.50',''.join(r['warnings']))
            self.assertIn('重复',''.join(r['warnings']))
            self.check(r,{'budget_fen':3000},rows)

    def test_unknown_ingredients_are_never_relaxed_to_achieve_budget(self):
        rows=[offering('high',name='未知套餐',price_fen=3000,meat=None,egg=None),
              offering('safe',name='合成已知套餐',price_fen=500)]
        for backend in self.backends():
            r=solve_budget({'budget_fen':3000,'prefs':['noMeat','noEgg']},rows,backend=backend)
            self.assertEqual([p['ids'] for p in r['plans']],[['safe']])
            self.check(r,{'budget_fen':3000,'prefs':['noMeat','noEgg']},rows)

    def test_isolation_no_input_mutation_and_stale_or_invalid_context(self):
        rows=[offering(str(i),name=str(i)) for i in range(8)]
        payload={'budget_fen':3000}
        ctx={'recent_plan_ids':[['0']], 'required_ids':[]}
        before=deepcopy((payload,rows,ctx))
        for backend in self.backends():
            a=solve_budget(payload,rows,backend=backend,recommendation_context=ctx)
            b=solve_budget(payload,rows,backend=backend,recommendation_context={'recent_plan_ids':[['deleted-id']]})
            c=solve_budget(payload,rows,backend=backend)
            self.assertEqual(b['diagnostics']['recent_plate_count'],0)
            self.assertEqual(c['diagnostics']['recent_plate_count'],0)
            self.assertEqual((payload,rows,ctx),before)
            for invalid in ({'recent_plan_ids':[['0','0','1']]},{'recent_plan_ids':[[]]},
                            {'required_ids':['0','1','2','3']},{'recent_plan_ids':[['0']]*21},{'arbitrary':True}):
                with self.assertRaises(ValueError):
                    solve_budget(payload,rows,backend=backend,recommendation_context=invalid)


    def test_seeded_full_subset_oracle_checks_each_conditional_near_plate(self):
        rng = random.Random(20261204)
        for case in range(12):
            rows = [offering(str(i), (*core.CATEGORIES, '套餐')[i%4],
                             name=('杂粮饭','豆腐','青菜','套餐')[i%4]+str(i//4),
                             price_fen=rng.choice([100,200,400,700])) for i in range(12)]
            payload = {'budget_fen':rng.choice([600,1000,2000]), 'previous_ids':['2']}
            plates = exhaustive(payload, rows)
            recent_items = rng.sample(plates, min(2,len(plates)))
            recent = {semantic(p) for p in recent_items}
            ctx = {'recent_plan_ids':[[d['id'] for d in p] for p in recent_items]}
            for backend in self.backends():
                for prune in (True,False):
                    r = solve_budget(payload,rows,backend=backend,prune=prune,recommendation_context=ctx)
                    self.assertEqual(r['status'],'ok')
                    self.check(r,payload,rows)
                    self.assertEqual(r['plans'][-1]['price_fen'],min(sum(d['price_fen'] for d in p) for p in plates))
                    remaining = [p for p in plates if semantic(p) != semantic(r['plans'][-1]['items'])]
                    overlap = Counter(k for p in recent for k in p)
                    floor = r['diagnostics']['near_floor_fen']
                    ceiling = payload['budget_fen']
                    for plan in r['plans'][:-1]:
                        options = [p for p in remaining if floor <= sum(d['price_fen'] for d in p) <= ceiling]
                        if not options:
                            options = [p for p in remaining if sum(d['price_fen'] for d in p) <= ceiling]
                        def rank(plate):
                            return (int(semantic(plate) in recent), -sum(d['price_fen'] for d in plate),
                                    sum(overlap[k] for k in semantic(plate)),
                                    -core._preference(plate,'balanced'),
                                    -len(set(payload['previous_ids']) & {d['id'] for d in plate}))
                        self.assertEqual(rank(plan['items']),min(rank(p) for p in options),(case,backend,prune))
                        key = semantic(plan['items'])
                        overlap.update(key)
                        remaining = [p for p in remaining if semantic(p) != key]
                        ceiling = plan['price_fen']

    @unittest.skipUnless(importlib.util.find_spec('ortools'),'optional OR-Tools unavailable')
    def test_later_timeout_does_not_claim_the_envelope_incumbent_is_novelty_optimal(self):
        cp = solver._cp_module()
        maximum = cp.CpSolver()
        unknown = SimpleNamespace(parameters=SimpleNamespace(), solve=lambda _:cp.UNKNOWN,
                                  status_name=lambda _: 'UNKNOWN')
        rows = [offering('one',price_fen=2900)]
        with patch.object(cp,'CpSolver',side_effect=[maximum,unknown]):
            r = solve_budget({'budget_fen':3000},rows)
        self.assertEqual(r['status'],'degraded')
        self.assertEqual(r['diagnostics']['max_feasible_price_fen'],2900)
        self.assertTrue(r['diagnostics']['max_price_proven'])
        self.assertFalse(r['diagnostics']['primary_optimal'])
        self.assertEqual(r['diagnostics']['plan_optimal'],[False])
        self.check(r,{'budget_fen':3000},rows)

    @unittest.skipUnless(importlib.util.find_spec('ortools'),'optional OR-Tools unavailable')
    def test_envelope_timeout_returns_checked_incumbent_without_proven_maximum(self):
        cp=solver._cp_module(); engine=cp.CpSolver(); actual=engine.solve
        def feasible(model):
            self.assertEqual(actual(model),cp.OPTIMAL)
            return cp.FEASIBLE
        with patch.object(engine,'solve',side_effect=feasible),patch.object(cp,'CpSolver',return_value=engine):
            r=solve_budget({'budget_fen':3000},[offering('one',price_fen=2900)])
        self.assertEqual(r['status'],'degraded')
        self.assertIsNone(r['diagnostics']['max_feasible_price_fen'])
        self.assertFalse(r['diagnostics']['infeasibility_proven'])
        self.assertEqual(r['diagnostics']['plan_optimal'],[False])
        self.assertTrue(r['plans'])


if __name__=='__main__':
    unittest.main()
