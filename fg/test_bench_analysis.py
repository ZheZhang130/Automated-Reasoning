"""Tests for fg.bench_analysis on synthetic data with known effects (no GPU, no API, no study roots)."""
from __future__ import annotations

import unittest

import numpy as np

from fg import bench_analysis as BA

DIFFS = ('easy', 'medium', 'hard')
C_RATE = {'easy': 0.9, 'medium': 0.6, 'hard': 0.3}


def synth(*, n_tasks=60, seeds=(2108, 2109, 2110), rescue=0.0, harm=0.0, label='G', rng=None, extra_arms=()):
    """Matched-state simulation: each task has a latent C pass probability; arm X copies C and flips C-fails to pass
    with prob ``rescue`` and C-passes to fail with prob ``harm`` (the FG3 matched-state structure)."""
    rng = rng or np.random.default_rng(0)
    cells, difficulty = [], {}
    for i in range(n_tasks):
        t = f'lcb-atcoder-t{i:03d}'
        d = DIFFS[i % 3]
        difficulty[t] = d
        p = float(np.clip(rng.normal(C_RATE[d], 0.15), 0.02, 0.98))
        for s in seeds:
            c = bool(rng.random() < p)
            base = {'task': t, 'seed': s, 'infra': False, 'difficulty': d, 'cold_usd': 0.01, 'gross_s': 60.0,
                    'plan_cost_usd': 0.009, 'actual_new_usd': 0.0, 'run_id': f'{t}-{s}'}
            cells.append(base | {'label': 'C', 'passed': c})
            x = (rng.random() < rescue) if not c else not (rng.random() < harm)
            trig = not c or rng.random() < 0.2
            cells.append(base | {'label': label, 'passed': bool(x), 'triggered': trig, 'delivered': trig,
                                 'cold_usd': 0.015, 'gross_s': 70.0, 'actual_new_usd': 0.005 if trig else 0.0})
            for lab in extra_arms:
                cells.append(base | {'label': lab, 'passed': c})
    return cells, difficulty


class StatsCore(unittest.TestCase):
    def test_sign_flip_exact(self):
        p, method, n = BA.sign_flip_p(np.array([1.0, 1.0, 1.0, 1.0, 0.0]))
        self.assertEqual(method, 'exact')
        self.assertEqual(n, 16)
        self.assertAlmostEqual(p, 2 / 16)
        self.assertEqual(BA.sign_flip_p(np.zeros(5))[0], 1.0)
        p, _, _ = BA.sign_flip_p(np.array([1 / 3, -1 / 3, 2 / 3]))
        self.assertAlmostEqual(p, 6 / 8)   # sums 2/3,-2/3,4/3,0,0,-4/3,2/3,-2/3 -> 6 of 8 reach |2/3|

    def test_sign_flip_monte_carlo_estimator(self):
        d = np.full(30, 1 / 3)
        p, method, n = BA.sign_flip_p(d, flips=2000, rng=np.random.default_rng(1))
        self.assertEqual(method, 'monte_carlo')
        self.assertAlmostEqual(p, 1 / 2001, places=6)   # (1 + hits)/(1 + B), never 0

    def test_holm(self):
        h = BA.holm({'F-C': 0.04, 'G-C': 0.01})
        self.assertTrue(h['G-C']['reject'] and h['F-C']['reject'])
        self.assertAlmostEqual(h['G-C']['p_holm'], 0.02)
        self.assertAlmostEqual(h['F-C']['p_holm'], 0.04)
        h = BA.holm({'F-C': 0.04, 'G-C': 0.03})
        self.assertFalse(h['G-C']['reject'] or h['F-C']['reject'])
        self.assertAlmostEqual(h['F-C']['p_holm'], 0.06)   # monotone

    def test_pass_at_k(self):
        self.assertAlmostEqual(BA.pass_at_k(3, 1, 1), 1 / 3)
        self.assertAlmostEqual(BA.pass_at_k(3, 1, 2), 2 / 3)
        self.assertEqual(BA.pass_at_k(3, 1, 3), 1.0)
        self.assertEqual(BA.pass_at_k(3, 0, 3), 0.0)
        self.assertIsNone(BA.pass_at_k(2, 1, 3))

    def test_paired_seeds_only(self):
        cells = [{'label': 'X', 'task': 't', 'seed': 1, 'passed': True},
                 {'label': 'X', 'task': 't', 'seed': 2, 'passed': True},
                 {'label': 'C', 'task': 't', 'seed': 1, 'passed': False}]
        names, d, _, _ = BA.paired_task_diffs(cells, 'X', 'C')
        self.assertEqual(names, ['t'])
        self.assertEqual(d.tolist(), [1.0])   # seed 2 has no C partner

    def test_stratified_bootstrap_keeps_strata_sizes(self):
        names = [f't{i}' for i in range(6)]
        diff = {n: ('a' if i < 3 else 'b') for i, n in enumerate(names)}
        v = np.array([0, 0, 0, 1, 1, 1], float)   # stratum b always 1 -> every resample mean is exactly 0.5
        (bm,) = BA.bootstrap_means([v], names, diff, boot=500, rng=np.random.default_rng(0))
        self.assertTrue(np.allclose(bm, 0.5))


class KnownEffects(unittest.TestCase):
    def test_large_effect_detected_null_not(self):
        cells, diff = synth(rescue=0.6, harm=0.02, label='G', rng=np.random.default_rng(3))
        f_cells, _ = synth(rescue=0.0, harm=0.0, label='F', rng=np.random.default_rng(3))
        cells += [c for c in f_cells if c['label'] == 'F']
        rep = BA.analyze(cells, difficulty=diff, primary=['F', 'G'], boot=2000, flips=20000)
        g, f = rep['primary']['G-C'], rep['primary']['F-C']
        true_g = np.mean([0.6 * (1 - c['passed']) - 0.02 * c['passed'] for c in cells if c['label'] == 'C'])
        self.assertLess(g['ci95'][0], true_g + 0.02)
        self.assertGreater(g['ci95'][1], true_g - 0.02)
        self.assertGreater(g['ci95'][0], 0)
        self.assertTrue(g['holm']['reject'])
        self.assertEqual(f['estimate'], 0.0)
        self.assertFalse(f['holm']['reject'])
        disc = rep['discordance']['G-vs-C']
        self.assertGreater(disc['rescues'], 20)
        self.assertEqual(rep['completeness']['G']['cells'], 180)

    def test_type_one_error_under_null(self):
        rng = np.random.default_rng(11)
        rejections = 0
        sims = 120
        for _ in range(sims):
            # exchangeable arms: both arms draw independently from the same per-task probability
            cells, diff = [], {}
            for i in range(60):
                t, d = f't{i}', DIFFS[i % 3]
                diff[t] = d
                p = float(np.clip(rng.normal(C_RATE[d], 0.15), 0.02, 0.98))
                for s in (1, 2, 3):
                    cells.append({'label': 'C', 'task': t, 'seed': s, 'passed': bool(rng.random() < p)})
                    cells.append({'label': 'X', 'task': t, 'seed': s, 'passed': bool(rng.random() < p)})
            c = BA.contrast(cells, 'X', 'C', diff, boot=200, flips=2000, seed=int(rng.integers(1 << 30)))
            rejections += c['p_signflip'] <= 0.05
        self.assertLessEqual(rejections / sims, 0.10)   # nominal 0.05; generous bound for 120 sims

    def test_few_discordant_tasks_ci_vs_test(self):
        # 4 tasks rescued once each, everything else identical: bootstrap excludes 0, sign-flip p = 2/16
        cells, diff = [], {}
        for i in range(60):
            t = f't{i}'
            diff[t] = DIFFS[i % 3]
            for s in (1, 2, 3):
                c = (i + s) % 2 == 0
                cells.append({'label': 'C', 'task': t, 'seed': s, 'passed': c})
                x = True if (i < 4 and s == (1 if i % 2 == 0 else 2)) else c
                cells.append({'label': 'G', 'task': t, 'seed': s, 'passed': x})
        res = BA.contrast(cells, 'G', 'C', diff, boot=4000, flips=1000)
        self.assertAlmostEqual(res['p_signflip'], 0.125)
        self.assertGreater(res['ci95'][0], 0)            # percentile CI alone would "support" the claim
        self.assertFalse(res['ci_test_agree'])
        st = BA.pareto_statement('G', 'C', {'estimate': res['estimate'], 'ci95': res['ci95'],
                                            'p_signflip': res['p_signflip']},
                                 {'ci95': [-0.01, -0.005]}, {'ci95': [-5.0, -1.0]})
        self.assertEqual(st['axes']['accuracy'], 'inconclusive')
        self.assertNotIn('Pareto-dominates', st['statement'])


class ParetoAndEconomics(unittest.TestCase):
    def test_pareto_refuses_without_ci(self):
        st = BA.pareto_statement('G', 'C', {'ci95': [0.05, 0.2], 'p_signflip': 0.001}, {'ci95': [-0.001, 0.004]},
                                 {'ci95': [-3, 8]})
        self.assertNotIn('dominates', st['statement'])
        st = BA.pareto_statement('G', 'C', {'ci95': [0.05, 0.2], 'p_signflip': 0.001}, {'ci95': [0.001, 0.004]},
                                 {'ci95': [-3, 8]})
        self.assertTrue(st['statement'].startswith('trade-off'))
        st = BA.pareto_statement('G', 'C', {'ci95': [0.05, 0.2], 'p_signflip': 0.001}, {'ci95': [-0.004, -0.001]},
                                 {'ci95': [-8, -3]})
        self.assertIn('Pareto-dominates', st['statement'])

    def test_economics_plan_once_per_task_and_failed_calls(self):
        cells = [{'label': 'G', 'task': 't1', 'seed': s, 'passed': s != 3, 'plan_cost_usd': 0.009,
                  'actual_new_usd': 0.01 if s == 1 else 0.0, 'cold_usd': 0.019 if s == 1 else 0.009,
                  'ledger_requests': 2 if s == 1 else 0, 'ledger_failed': 1 if s == 1 else 0, 'gross_s': 50.0 + s,
                  'net_s': 40.0} for s in (1, 2, 3)]
        e = BA.economics(cells, 'G')
        self.assertAlmostEqual(e['usd_plan_shared'], 0.009)
        self.assertAlmostEqual(e['actual_amortized_usd_per_attempt'], (0.01 + 0.009) / 3, places=6)
        self.assertAlmostEqual(e['actual_amortized_usd_per_success'], (0.01 + 0.009) / 2, places=6)
        self.assertEqual(e['requests_failed'], 1)
        self.assertAlmostEqual(e['cold_usd_per_attempt'], (0.019 + 0.009 + 0.009) / 3, places=6)

    def test_gap_closed_and_judge_sensitivity(self):
        cells, diff = synth(rescue=0.5, harm=0.0, label='G', rng=np.random.default_rng(5), extra_arms=())
        for c in [c for c in cells if c['label'] == 'C']:
            cells.append(c | {'label': 'B', 'passed': True})
        flagged = {'lcb-atcoder-t000', 'lcb-atcoder-t001'}
        rep = BA.analyze(cells, difficulty=diff, primary=['G'], flagged=flagged, boot=1000, flips=5000)
        gc = rep['secondary']['gap_closed_G']
        self.assertAlmostEqual(gc['estimate'], 0.5, delta=0.12)
        s = rep['sensitivity']['G-C']['excluding_flagged_tasks']
        self.assertEqual(s['tasks'], 58)
        self.assertIn('conclusion_differs', rep['sensitivity']['G-C'])
        md = BA.render(rep, title='synthetic')
        self.assertIn('Primary contrasts', md)
        self.assertIn('Pareto', md)

    ROWS = [
        {'arm': 'C', 'task_id': 't', 'seed': 1, 'run_id': 'c1', 'batch': 'b', 'evaluated': True, 'hidden': 'pass'},
        {'arm': 'C', 'task_id': 't', 'seed': 2, 'run_id': 'c2', 'batch': 'b', 'evaluated': True, 'hidden': 'fail'},
        {'arm': 'C', 'task_id': 't', 'seed': 3, 'run_id': 'c3', 'batch': 'b', 'evaluated': True, 'hidden': 'fail'},
        {'arm': 'G3-replan', 'task_id': 't', 'seed': 2, 'run_id': 'g2', 'batch': 'b', 'evaluated': True,
         'hidden': 'pass', 'draw_index': 1, 'triggered': True},
        {'arm': 'G3-replan', 'task_id': 't', 'seed': 2, 'run_id': 'g2d2', 'batch': 'b', 'evaluated': True,
         'hidden': 'fail', 'draw_index': 2},
    ]

    def test_cells_from_rows_carry_forward_manifest_only_and_draws(self):
        carry = {'source_label': 'C', 'reason': 'historical smoke', 'path': 'cf.json',
                 'cells': [{'label': 'G', 'task': 't', 'seed': 1, 'reason': 'not triggered (verified no-op)'}]}
        cells = BA.cells_from_rows(self.ROWS, mapping=BA.DEFAULT_MAP, difficulty={}, carry_forward=carry)
        g = {c['seed']: c for c in cells if c['label'] == 'G'}
        self.assertEqual(sorted(g), [1, 2])   # seed 3 is missing and NOT listed: stays missing (no arbitrary fill)
        self.assertTrue(g[1]['carried_forward'] and not g[2]['carried_forward'])
        self.assertEqual(g[1]['carry_reason'], 'not triggered (verified no-op)')
        self.assertTrue(any(c['label'] == '__dropped_draws__' for c in cells))
        rep = BA.analyze(cells, difficulty={}, primary=['G'], boot=200, flips=200)
        self.assertEqual(rep['carried_forward_cells'], 1)
        self.assertEqual(rep['discordance']['G-vs-C']['carried_forward'], 1)
        self.assertEqual(rep['completeness']['G']['missing_vs_grid'], 1)
        # a listed cell that exists live, or that has no source, is an error
        for bad in ({'label': 'G', 'task': 't', 'seed': 2}, {'label': 'G', 'task': 't', 'seed': 9}):
            with self.assertRaises(ValueError):
                BA.cells_from_rows(self.ROWS, mapping=BA.DEFAULT_MAP, difficulty={},
                                   carry_forward=carry | {'cells': [bad | {'reason': 'x'}]})

    def test_load_carry_forward_requires_reason_and_cells(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'cf.json'
            p.write_text(json.dumps({'source_label': 'C', 'cells': [{'label': 'G', 'task': 'abc1_a', 'seed': 1}]}),
                         encoding='utf-8')
            with self.assertRaises(ValueError):
                BA.load_carry_forward(p)
            p.write_text(json.dumps({'source_label': 'C', 'reason': 'FG2 pilot smoke',
                                     'cells': [{'label': 'G', 'task': 'abc1_a', 'seed': 1}]}), encoding='utf-8')
            cf = BA.load_carry_forward(p)
            self.assertEqual(cf['cells'][0]['task'], 'lcb-atcoder-abc1_a')

    def test_duplicate_cells_refused(self):
        rows = self.ROWS[:4] + [dict(self.ROWS[3], run_id='g2-again')]
        with self.assertRaises(ValueError):
            BA.cells_from_rows(rows, mapping=BA.DEFAULT_MAP, difficulty={})
        cells = BA.cells_from_rows(self.ROWS, mapping=BA.DEFAULT_MAP, difficulty={})
        with self.assertRaises(ValueError):
            BA.analyze(cells + [dict(cells[0])], difficulty={}, primary=['G'], boot=50, flips=50)
        with self.assertRaises(ValueError):
            BA.task_table(cells + [dict(cells[0])], 'C')

    def test_holm_family_never_shrinks(self):
        cells, diff = synth(rescue=0.5, label='G', rng=np.random.default_rng(2))
        with self.assertRaises(ValueError):   # F declared primary but absent
            BA.analyze(cells, difficulty=diff, primary=['F', 'G'], boot=50, flips=50)
        # F present but never evaluated: no estimable contrast -> error, not a silent 1-test family
        cells += [c | {'label': 'F', 'passed': None} for c in cells if c['label'] == 'C']
        with self.assertRaises(ValueError):
            BA.analyze(cells, difficulty=diff, primary=['F', 'G'], boot=50, flips=50)

    def test_integrity_failures_flagged_and_sensitivity(self):
        cells, diff = synth(rescue=0.6, label='G', rng=np.random.default_rng(4))
        bad_tasks = {f'lcb-atcoder-t{i:03d}' for i in range(5)}
        for c in cells:
            c['integrity_ok'] = not (c['label'] == 'G' and c['task'] in bad_tasks)
            c['integrity_flags'] = [] if c['integrity_ok'] else ['request_prefix_bytes_differ']
        rep = BA.analyze(cells, difficulty=diff, primary=['G'], boot=300, flips=2000)
        self.assertEqual(rep['integrity']['failed_cells'], 15)
        self.assertEqual(len(rep['integrity']['by_label']['G']), 15)
        self.assertEqual(rep['completeness']['G']['integrity_failed'], 15)
        self.assertEqual(rep['primary']['G-C']['tasks'], 60)   # primary stays ITT
        self.assertEqual(rep['sensitivity']['G-C']['excluding_integrity_failures']['tasks'], 55)
        md = BA.render(rep, title='t')
        self.assertIn('Integrity', md)
        self.assertIn('request_prefix_bytes_differ', md)


if __name__ == '__main__':
    unittest.main()
