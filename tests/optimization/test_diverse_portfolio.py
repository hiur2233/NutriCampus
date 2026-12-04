"""TASK-010 B-feedback regressions. Synthetic facts are not ingredient review."""
from types import SimpleNamespace
from unittest.mock import patch
import importlib.util
import unittest
from services.api.optimization import solver
from test_campus_scale import offering


class DiversePortfolioTests(unittest.TestCase):
    def engines(self):
        yield solver.solve_enumeration
        if importlib.util.find_spec('ortools'):
            yield solver.solve_cp_sat

    def test_higher_budget_keeps_economy_and_exposes_other_price_bands(self):
        rows = [offering(str(i), name=f'测试套餐{i}', price_fen=p)
                for i, p in enumerate([500]*6+[700, 1000, 1400])]
        for engine in self.engines():
            for prune in (True, False):
                low = engine({'budget_fen': 500}, rows, prune=prune)
                high = engine({'budget_fen': 3000}, rows, prune=prune)
                self.assertEqual([p['price_fen'] for p in low['plans']], [500]*3)
                self.assertEqual(high['plans'][0]['price_fen'], 500)
                self.assertEqual([p['price_fen'] for p in high['plans'][1:]], [1400, 1000])
                self.assertEqual(len({p['items'][0]['name'] for p in high['plans']}), 3)

    def test_same_name_at_other_window_does_not_count_as_new_dish(self):
        rows = [offering(str(i), name=' 同名 套餐 ', window=str(i), price_fen=500) for i in range(10)]
        rows += [offering('new1', name='另一个套餐', price_fen=700),
                 offering('new2', name='第三种套餐', price_fen=1000)]
        for engine in self.engines():
            result = engine({'budget_fen': 3000}, rows)
            self.assertEqual({p['items'][0]['name'] for p in result['plans']},
                             {' 同名 套餐 ', '另一个套餐', '第三种套餐'})

    def test_soft_bands_never_remove_only_cheap_feasible_plates(self):
        for engine in self.engines():
            result = engine({'budget_fen': 3000}, [offering(str(i), name=str(i), price_fen=100) for i in range(3)])
            self.assertEqual(result['status'], 'ok')
            self.assertEqual([p['price_fen'] for p in result['plans']], [100]*3)

    def test_unknown_tags_are_not_fixed_by_budget_and_warning_is_specific(self):
        for engine in self.engines():
            for pref in ('noEgg', 'noMeat'):
                rows = [offering('unknown', meat=None, egg=None, price_fen=10000)]
                for budget in (500, 3000):
                    result = engine({'prefs': [pref], 'budget_fen': budget}, rows)
                    self.assertEqual(result['status'], 'infeasible')
                    self.assertIn('提高预算不能解决', ''.join(result['warnings']))
                # A confirmed safe but expensive plate means budget CAN help;
                # never issue the categorical ingredient-only diagnosis here.
                rows += [offering('safe', price_fen=4000)]
                result = engine({'prefs': [pref], 'budget_fen': 3000}, rows)
                self.assertNotIn('提高预算不能解决', ''.join(result['warnings']))

    def test_budget_constraint_is_never_a_target_to_exceed(self):
        rows = [offering(str(i), name=str(i), price_fen=p) for i,p in enumerate([500, 700, 1000, 1400])]
        for engine in self.engines():
            result = engine({'budget_fen': 1000}, rows)
            self.assertTrue(all(p['price_fen'] <= 1000 for p in result['plans']))
            self.assertTrue(all(solver.validate_plan(p['ids'], {'budget_fen': 1000}, rows)['pass'] for p in result['plans']))

    @unittest.skipUnless(importlib.util.find_spec('ortools'), 'optional OR-Tools unavailable')
    def test_budget_band_timeout_keeps_checked_incumbent_without_claiming_optimum(self):
        cp = solver._cp_module()
        first, high_stage = cp.CpSolver(), cp.CpSolver()
        unknown = SimpleNamespace(parameters=SimpleNamespace(), solve=lambda _: cp.UNKNOWN)
        rows = [offering(str(i), name=str(i), price_fen=500+i*100) for i in range(4)]
        with patch.object(cp, 'CpSolver', side_effect=[first, high_stage, unknown]):
            result = solver.solve_cp_sat({'budget_fen': 3000}, rows)
        self.assertEqual(result['status'], 'degraded')
        self.assertEqual(len(result['plans']), 2)
        self.assertEqual(result['diagnostics']['plan_optimal'], [True, False])
        self.assertTrue(result['diagnostics']['primary_optimal'])
        self.assertFalse(result['diagnostics']['infeasibility_proven'])
        self.assertTrue(all(solver.validate_plan(p['ids'], {'budget_fen': 3000}, rows)['pass']
                            for p in result['plans']))


if __name__ == '__main__':
    unittest.main()
