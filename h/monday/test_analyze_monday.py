"""Offline tests for the Monday reporting interface with an in-memory artifact store."""

from copy import deepcopy
import csv
import hashlib
import io
import json
from pathlib import Path
from statistics import stdev
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from . import analyze_monday as analysis


def sha(label):
    return hashlib.sha256(label.encode()).hexdigest()


def artifact_bytes(doc):
    return (json.dumps(doc, indent=2) + '\n').encode()


def bundle(standard, requests=1):
    return {'cold_usd': standard, 'project_cached_usd': standard * .8,
            'conservative_usd': standard * 6, 'requests': requests, 'missing_usage_requests': 0}


class MemoryArtifacts:
    def __init__(self):
        self.files = {}
        self.root = Path('synthetic-campaign').resolve()

    def write(self, path, doc):
        raw = artifact_bytes(doc)
        self.files[path] = raw
        return hashlib.sha256(raw).hexdigest()

    def run(self, args):
        def write(path, text, *, encoding, newline):
            self.files[path] = text.encode(encoding)
            return len(text)

        with (patch.object(Path, 'read_bytes', lambda path: self.files[path]),
              patch.object(Path, 'is_file', lambda path: path in self.files),
              patch.object(Path, 'mkdir', autospec=True),
              patch.object(Path, 'write_text', write)):
            return analysis.main([str(arg) for arg in args])


class CampaignFixture:
    def __init__(self):
        self.io = MemoryArtifacts()
        root = self.io.root
        self.manifest_path = root / 'monday_freeze_manifest.json'
        self.binding_path = root / 'scoring' / 'monday_scoring_binding.json'
        self.scores_path = root / 'scoring' / 'monday_hidden_scores.json'
        self.report_path = root / 'scoring' / 'monday_report.json'
        self.seal_path = root / 'queue' / 'decisions_sealed.json'
        self.plan_path = root / 'plans' / 'monday_plan_bindings.json'
        self.adjudication_path = root / 'judge_adjudication.json'
        self.out = root / 'analysis'
        self.tasks = [f'syn-{name}-{i + 1:02}' for name, count in (('easy', 4), ('medium', 8), ('hard', 8))
                      for i in range(count)]
        self.labels = {t: t.split('-')[1][0].upper() for t in self.tasks}
        self.suites = {t: sha(f'synthetic suite {t}') for t in self.tasks}
        self.cohort = sha('synthetic cohort')
        self.plans = {t: {'artifact_sha256': sha(f'synthetic plan {t}'), 'latency_seconds': i * 3 + 3}
                      for i, t in enumerate(self.tasks)}
        keys = [analysis.key(a, t, s) for t in self.tasks for s in analysis.SEEDS for a in analysis.ARMS[:4]]
        plan_binding = {'schema': 'csc2108-monday-plan-bindings-v1', 'cohort_sha256': self.cohort, 'plans': self.plans}
        plan_binding['bindings_sha256'] = analysis.digest(plan_binding)
        file_sha = self.io.write(self.plan_path, plan_binding)
        self.manifest = {
            'schema': 'csc2108-monday-freeze-v1', 'mode': 'monday_validation_240',
            'cohort': {'binding_sha256': self.cohort, 'root': str(root), 'task_ids': self.tasks, 'task_count': 20},
            'h_policy': {'name': 'H-P-Stress-EA'},
            'schedule': {'task_ids': self.tasks, 'arms': list(analysis.ARMS[:4]), 'seeds': list(analysis.SEEDS),
                         'total_cells': 240, 'cell_keys': keys, 'schedule_sha256': analysis.digest(keys)},
            'plan_bindings': {'file_sha256': file_sha, 'bindings_sha256': plan_binding['bindings_sha256'],
                              'plan_count': 20, 'cell_binding_count': 120,
                              'task_plan_hashes': {t: p['artifact_sha256'] for t, p in self.plans.items()}},
        }
        self.manifest['campaign_sha256'] = self.campaign = analysis.digest(self.manifest)
        self.binding = {'cohort_sha256': self.cohort, 'signature': sha('synthetic signature'),
                        'tasks': {t: {'difficulty': self.labels[t], 'hidden_suite_sha256': self.suites[t]}
                                  for t in self.tasks}}
        self.io.write(self.manifest_path, self.manifest)
        self.io.write(self.binding_path, self.binding)
        self.cells = {}
        self.shadow = {}
        self.sealed = {}
        for i, task in enumerate(self.tasks):
            for j, seed in enumerate(analysis.SEEDS):
                for arm in analysis.ARMS[:4]:
                    self.make_cell(arm, task, seed, i, j)
        seal = {'schema': 'csc2108-monday-decisions-sealed-v1', 'campaign_sha256': self.campaign,
                'cohort_sha256': self.cohort, 'total_cells': 240, 'cells': self.sealed}
        seal['seal_sha256'] = analysis.digest(seal)
        seal['decisions_sealed_utc'] = '2026-01-01T01:02:03+00:00'
        self.io.write(self.seal_path, seal)
        self.scores = {'schema': 'csc2108-monday-hidden-scores-v1', 'campaign_sha256': self.campaign,
                       'cohort_sha256': self.cohort, 'decisions_seal_sha256': seal['seal_sha256'],
                       'decisions_sealed_utc': seal['decisions_sealed_utc'],
                       'scoring_started_utc': '2026-01-01T01:03:00+00:00', 'total_cells': 240, 'cells': self.cells,
                       'b_guard_shadow': {'cells': self.shadow, 'summary': {'total': 60, 'guard_fired': 2}}}
        self.report = self.make_report()
        self.save()

    def verdict(self, task, source, status):
        return {'task_id': task, 'tests_sha256': self.suites[task], 'code_sha256': source,
                'suite': 'hidden', 'status': status}

    def make_cell(self, arm, task, seed, i, j):
        cell_key = analysis.key(arm, task, seed)
        status, result = 'pass', True
        if ((arm == 'B' and (i, j) in ((0, 0), (1, 1))) or arm == 'C+' or (arm == 'G' and i == 0)
                or (arm == 'H' and (i, j) == (1, 0))):
            status, result = 'candidate_failure', False
        if arm == 'H' and (i, j) in ((1, 1), (2, 0)):
            status = 'no_submission' if i == 1 else 'infrastructure_failure'
            result = False if i == 1 else None
        source = sha(cell_key) if status in ('pass', 'candidate_failure') else None
        verdict = self.verdict(task, source, status) if source else None
        self.cells[cell_key] = {'task_id': task, 'seed': seed, 'arm': arm, 'key': cell_key,
                                'hidden_status': status, 'hidden_pass': result, 'verdict': verdict,
                                'submission_sha256': source, 'hidden_suite_sha256': self.suites[task]}
        if arm == 'B':
            fired = (i, j) in ((0, 0), (3, 0))
            source2 = sha(cell_key + 'action 2') if fired else None
            shadow_status = ('pass' if i == 0 else 'unresolved_mismatch') if fired else status
            shadow_result = (True if i == 0 else None) if fired else result
            shadow_verdict = None if shadow_result is None else self.verdict(task, source2 or source, shadow_status)
            self.shadow[cell_key] = {'task_id': task, 'seed': seed, 'key': cell_key, 'guard_fired': fired,
                                     'shadow_status': shadow_status, 'shadow_pass': shadow_result,
                                     'action2_source_sha256': source2, 'final_b_source_sha256': source,
                                     'verdict': shadow_verdict, 'costs': bundle(.015 if fired else .030)}
        check = {'source_sha256': source, 'authoritative': True, 'status': 'pass', 'passed': 1, 'total': 1,
                 'action': 2, 'cases': [{'verdict': 'AC', 'time_s': 1 if arm == 'B' else 2}]}
        record = {'task_id': task, 'seed': seed, 'arm': arm, 'key': cell_key, 'submission_sha256': source,
                  'campaign_sha256': self.campaign, 'cohort_sha256': self.cohort, 'wall_seconds': 10 + i + j,
                  'terminal_status': 'completed', 'public_checks': [check]}
        if arm in ('C+', 'G'):
            record['plan_artifact_sha256'] = self.plans[task]['artifact_sha256']
            record['public_trace'] = [check | {'sha': source[:12]}]
            record['c_plus' if arm == 'C+' else 'g'] = {'trigger_observed': j == (0 if arm == 'C+' else 1)}
            record['model_calls'] = 2
            record['inference'] = {'calls_captured': 2, 'prompt_eval_duration': 9_000_000_000,
                                   'eval_duration': 18_000_000_000}
        if arm == 'H':
            record['local_inference_seconds'] = 36.0
            record['accounting'] = {'verification_exec_seconds': 1.0}
            record['local'] = {'submission_sha256': source, 'public_checks': [check]}
            if i < 6:
                record['local']['verification'] = {
                    'verifier': 'v1_timing', 'triggered': i < 4, 'sandbox_ran': i < 2,
                    'reason': 'unsupported_grammar' if i == 2 else 'timing_passed' if i < 2 else 'not_triggered',
                    'runs': []}
            if j == 2:
                record['frontier'] = {'public_checks': [check]}
                local_sha = sha(cell_key + 'local rejected')
                record['local']['submission_sha256'] = local_sha
                record['local']['public_checks'] = [check | {'source_sha256': local_sha, 'cases': []}]
        path = self.io.root / 'runs' / self.campaign[:12] / arm.replace('+', 'plus') / f'{task}-s{seed}' / 'result.json'
        result_sha = self.io.write(path, record)
        self.sealed[cell_key] = {'result_sha256': result_sha, 'result_path': str(path), 'submission_sha256': source}

    def make_report(self):
        costs = {'B': .03, 'C+': .022, 'G': .018, 'H': .02,
                 'B-Guard': sum(r['costs']['cold_usd'] for r in self.shadow.values()) / 60}
        arms = {}
        for arm in analysis.ARMS:
            field = 'shadow_pass' if arm == 'B-Guard' else 'hidden_pass'
            scores = list(self.shadow.values()) if arm == 'B-Guard' else [r for r in self.cells.values() if r['arm'] == arm]
            grouped = {d: [r for r in scores if self.labels[r['task_id']] == d] for d in analysis.STRATA}
            recurring = costs[arm] * 60
            plan = .3 if arm in ('C+', 'G') else 0
            costs_by_basis = dict(zip(analysis.BASES, (recurring, recurring + plan, recurring + plan / 3, recurring)))
            arms[arm] = {'scheduled': 60, 'completed': 60, 'requests_recurring_total': 60,
                         'wall_seconds': {'total': None if arm == 'B-Guard' else 1230, 'mean': None if arm == 'B-Guard' else 20.5},
                         'local_inference_seconds': {'total': 2160 if arm == 'H' else 0},
                         'costs': {b: {f'{p}_total': bundle(total)[p] for p in analysis.PRICES}
                                   for b, total in costs_by_basis.items()},
                         'by_difficulty': {d: {'n': len(rows), 'passed': sum(r[field] is True for r in rows),
                                               'unresolved': sum(r[field] is None for r in rows)} for d, rows in grouped.items()}}
        physical = bundle(5.7, 260)
        physical['missing_usage_requests'] = 1
        physical['conservative_usd'] += .12
        stage = {'total_cells': 60, 'local_accepted': 40, 'local_accepted_hidden_pass': 37, 'local_accepted_wrong': 2,
                 'stage2_entered': 20, 'frontier_guard_fired': 10, 'frontier_guard_hidden_pass': 10,
                 'fallback_diagnostic_count': 0, 'frontier_api_wait_seconds': {'total': 80, 'mean': 4 / 3},
                 'v1_verification': {'evaluated': 18, 'triggers': 12, 'sandbox_runs': 18, 'seconds': {'total': 45}}}
        matched = {p: {'n_cells': 60, 'B_mean': .03 * mult, 'B_Guard_mean': costs['B-Guard'] * mult,
                       'H_observed_mean': .02 * mult, 'H_matched_R_mean': .01 * mult, 'H_matched_P_mean': .009 * mult,
                       'overlap_A_times_B_minus_G': .0004 * mult, 'local_contribution_B_minus_R': .02 * mult}
                   for p, mult in zip(analysis.PRICES, (1, .8))}
        return {'schema': 'csc2108-monday-report-v1', 'campaign_sha256': self.campaign, 'cohort_sha256': self.cohort,
                'h_policy': 'H-P-Stress-EA', 'arms': arms, 'h_stage_breakdown': stage, 'matched_b_attribution': matched,
                'paired_comparisons': {name: {'arm_a': a, 'arm_b': b, 'cost_basis': 'amortized_3seed_with_plan',
                                             'task_clustered_cold_usd': {'n_tasks': 20, 'mean_delta': -.01},
                                             'task_clustered_cached_usd': {'n_tasks': 20, 'mean_delta': -.008}}
                                       for name, (a, b) in analysis.PAIRS.items()},
                'ledger_reconciliation': {'reconciled_ok': True, 'physical_totals': physical,
                                          'by_lane': {'FG': bundle(4.5, 200), 'H': bundle(1.2, 60)},
                                          'by_bucket': {'plan-v1': bundle(.1, 20), 'other': physical | {
                                              'requests': 240, 'cold_usd': 5.6, 'project_cached_usd': 4.48,
                                              'conservative_usd': 33.72}},
                                          'plan_v1_physical_calls': 20, 'replay_requests': 3, 'refused_requests': 0,
                                          'operational_retries_total': 1, 'unaccounted_ledger_rows': []}}

    def save(self):
        self.report['ledger_reconciliation']['by_lane']['FG']['conservative_usd'] = 27.12
        self.io.write(self.scores_path, self.scores)
        self.io.write(self.report_path, self.report)

    def run(self, *, adjudication=None, out=None):
        args = ['analyze', '--manifest', self.manifest_path, '--scores', self.scores_path, '--report', self.report_path,
                '--out-dir', out or self.out]
        if adjudication is not None:
            self.io.write(self.adjudication_path, adjudication)
            args.extend(('--adjudication', self.adjudication_path))
        return self.io.run(args)

    def result(self):
        return json.loads(self.io.files[self.out / 'monday_analysis.json'])

    def adjudication(self):
        excluded, repaired = self.tasks[0], self.tasks[4]

        def flag(task, action, index=None):
            row = {'task_id': task, 'category': 'verified_judge_defect', 'defect_subtype': 'invalid_hidden_input',
                   'arm_consistent_treatment': action, 'blinded_adjudication_id': sha(task)[:12],
                   'independent_evidence_sha256': sha('evidence ' + task)}
            return row if index is None else row | {'case_index': index}

        cells = {}
        for seed in analysis.SEEDS:
            for arm in analysis.ARMS:
                record = self.cells[analysis.key('B' if arm == 'B-Guard' else arm, repaired, seed)]
                cells[analysis.key(arm, repaired, seed)] = {'submission_sha256': record['submission_sha256'], 'status': 'pass'}
        return {'schema': analysis.ADJUDICATION_SCHEMA, 'campaign_sha256': self.campaign,
                'flags': [flag(excluded, 'exclude_task_sensitivity', 3), flag(repaired, 'rejudge_all_arms_with_verified_checker')],
                'verified_rejudging': {repaired: {'checker_sha256': sha('checker'),
                                                  'independent_checker_evidence_sha256': sha('checker evidence'),
                                                  'frozen_suite_sha256': self.suites[repaired], 'cells': cells}}}


class AnalyzeMondayTest(unittest.TestCase):
    def setUp(self):
        self.fixture = CampaignFixture()

    def test_templates_are_blank_and_cover_the_reporting_design(self):
        files = self.fixture.io
        out = files.root / 'templates'
        self.assertEqual(files.run(['templates', '--out-dir', out]), 0)
        text = files.files[out / 'monday_reporting_templates.md'].decode()
        for required in (*analysis.ARMS, *analysis.PAIRS, '4E / 8M / 8H', 'Three-seed consistency',
                         'Hardware sensitivity', 'V1 telemetry', 'Judge-defect sensitivity', 'Primary frozen-judge'):
            self.assertIn(required, text)
        self.assertIn('| H | — | — | — |', text)
        self.assertIn('| H-B | — | — |', text)
        self.assertNotIn('syn-', text)

    def test_full_analysis_cli(self):
        f = self.fixture
        self.assertEqual(f.run(), 0)
        result = f.result()
        self.assertTrue(all(result['telemetry_inputs'].values()))
        primary = result['primary_frozen_judge']
        h = primary['arms']['H']
        self.assertEqual({field: h['outcomes'][field] for field in analysis.COUNTS},
                         dict(zip(analysis.COUNTS, (60, 60, 60, 58, 57, 1, 1, 1))))
        self.assertEqual(h['outcomes']['pass_rate_bounds'], [57 / 60, 58 / 60])
        self.assertEqual([row['assigned'] for row in h['by_difficulty'].values()], [12, 24, 24])
        self.assertEqual(h['by_difficulty']['E']['pass_rate'], 9 / 12)
        self.assertEqual(h['seed_consistency']['distribution'], {'0/3': 0, '1/3': 1, '2/3': 0, '3/3': 18})
        self.assertEqual(h['seed_consistency']['unresolved_tasks'], 1)
        self.assertAlmostEqual(h['seed_consistency']['within_task_sample_sd']['mean'], stdev([0, 0, 1]) / 19)
        self.assertEqual(h['seed_consistency']['seed_pass_rates']['2108'], 18 / 20)
        self.assertEqual(h['pphf']['overall']['pphf'], 1)
        self.assertEqual(h['pphf']['overall']['public_passes'], 58)
        self.assertEqual(h['pphf']['overall']['pphf_given_public_pass_and_hidden_verdict'], 1 / 58)
        self.assertEqual(h['pphf']['local']['public_passes_with_hidden_verdict'], 38)
        self.assertEqual(h['pphf']['local']['pphf'], 1)
        self.assertEqual(primary['arms']['C+']['pphf']['local']['pphf'], 60)
        self.assertEqual(h['gpu_inference_seconds']['total'], 2160)
        self.assertEqual(primary['arms']['C+']['gpu_inference_seconds']['total'], 1620)
        self.assertEqual(h['cpu_execution_seconds']['public_cases']['total'], 120)
        self.assertEqual(h['cpu_execution_seconds']['verification']['total'], 60)
        self.assertEqual(h['cpu_execution_seconds']['fully_measured_cells']['total'], 180)
        self.assertEqual(h['wall_seconds']['recurring'], {'n': 60, 'total': 1230.0, 'mean': 20.5, 'p50': 20.5, 'p90': 28.1})
        self.assertEqual(primary['arms']['B-Guard']['wall_seconds']['recurring']['n'], 0)
        self.assertEqual(primary['arms']['C+']['replan_trigger']['rate_per_assigned'], 1 / 3)
        self.assertEqual(primary['arms']['G']['replan_trigger']['triggered'], 20)
        self.assertEqual(result['plan_authoring_seconds']['cold']['mean'], 31.5)
        self.assertEqual(result['plan_authoring_seconds']['amortized_3seed']['mean'], 10.5)
        self.assertEqual(primary['arms']['C+']['wall_seconds']['cold_with_plan']['mean'], 52.0)
        self.assertEqual(primary['arms']['G']['wall_seconds']['amortized_3seed_with_plan']['mean'], 31.0)
        stage = result['h_telemetry']
        self.assertEqual((stage['local_accepted'], stage['stage2_entered'], stage['frontier_guard_fired']), (40, 20, 10))
        self.assertEqual(stage['guard_rate_among_stage2'], .5)
        self.assertEqual([stage['v1'][k] for k in ('evaluated', 'triggers', 'sandbox_runs', 'abstentions')], [18, 12, 6, 3])
        self.assertEqual(stage['v1']['coverage_among_triggered'], .5)

    def test_paired_estimates_and_zero_loss_cluster_unit(self):
        f = self.fixture
        f.run()
        pairs = f.result()['primary_frozen_judge']['paired']
        self.assertEqual(set(pairs), set(analysis.PAIRS))
        row = pairs['H-B']
        self.assertEqual(tuple(row[k] for k in ('wins', 'losses', 'ties_pass', 'ties_fail', 'unresolved_pairs')), (1, 1, 56, 1, 1))
        self.assertEqual(row['pass_rate_delta_bounds'], [-1 / 60, 0])
        self.assertEqual(row['all_unknown_plus_minus_one_envelope'], [-1 / 60, 1 / 60])
        task = row['task_clustered_pass_rate']
        self.assertEqual((task['n_tasks'], task['df'], task['t_critical']), (20, 19, 2.093024))
        self.assertEqual(task['mean_delta'], -1 / 60)
        expected_se = stdev([1 / 3, -1 / 3, -1 / 3] + [0] * 17) / 20 ** .5
        self.assertEqual(task['cluster_se'], expected_se)
        self.assertEqual(task['student_t_ci95'], [-1 / 60 - 2.093024 * expected_se, -1 / 60 + 2.093024 * expected_se])
        self.assertEqual(task['bootstrap_ci95'], [-4 / 60, 2 / 60])
        self.assertIsNone(row['zero_loss_upper95_task'])
        shadow = pairs['BGuard-B']
        self.assertEqual(shadow['fully_resolved_task_count'], 19)
        self.assertAlmostEqual(shadow['zero_loss_upper95_task'], 1 - .05 ** (1 / 19))
        self.assertAlmostEqual(shadow['zero_loss_upper95_cell_descriptive'], 1 - .05 ** (1 / 59))
        self.assertAlmostEqual(pairs['G-C+']['zero_loss_upper95_task'], 1 - .05 ** (1 / 20))

    def test_economics_and_hardware(self):
        f = self.fixture
        f.run()
        result = f.result()
        arms = result['primary_frozen_judge']['arms']
        costs = arms['H']['api_costs']['recurring']
        self.assertAlmostEqual(costs['cold_usd']['per_hidden_correct'], 1.2 / 57)
        self.assertAlmostEqual(costs['cold_usd']['per_assigned'], .02)
        self.assertAlmostEqual(costs['project_cached_usd']['total'], .96)
        self.assertAlmostEqual(costs['conservative_usd']['total'], 7.2)
        self.assertIsNone(arms['C+']['api_costs']['cold_with_plan']['cold_usd']['per_hidden_correct'])
        for basis, delta in (('recurring', 0), ('cold_with_plan', .3), ('amortized_3seed_with_plan', .1)):
            self.assertAlmostEqual(arms['C+']['api_costs'][basis]['cold_usd']['total'], 1.32 + delta)
        ledger = result['physical_campaign']
        self.assertEqual(ledger['physical_totals']['requests'], 260)
        self.assertAlmostEqual(ledger['physical_totals']['conservative_usd'], 34.32)
        self.assertEqual(ledger['plan_v1_physical_calls'], 20)
        self.assertEqual(ledger['operational_retries_total'], 1)
        self.assertAlmostEqual(ledger['physical_totals']['cold_usd'], 5.7)
        matched = result['matched_b_attribution']['cold_usd']
        self.assertAlmostEqual(matched['B_minus_R'], .02)
        self.assertAlmostEqual(matched['B_minus_BGuard'], .0005)
        self.assertAlmostEqual(matched['overlap'], .0004)
        self.assertAlmostEqual(matched['B_minus_H_observed'], .01)
        self.assertAlmostEqual(matched['BGuard_minus_H_matched'], .0205)
        self.assertAlmostEqual(matched['observed_minus_matched_residual'], .011)
        hardware = result['hardware_sensitivity']
        points = hardware['prices']['recurring']['cold_usd']
        self.assertEqual([r['gpu_usd_per_hour'] for r in points], list(analysis.GPU_PRICES))
        for point in points:
            self.assertAlmostEqual(point['usd_per_assigned']['H'], .02 + (3 + 36 * point['gpu_usd_per_hour']) / 3600)
        breaks = hardware['gpu_break_even']['recurring']['cold_usd']
        self.assertAlmostEqual(breaks['H vs B']['gpu_usd_per_hour'], (.03 - .02 - 2 / 3600) / .01)
        self.assertAlmostEqual(breaks['H vs B-Guard']['gpu_usd_per_hour'], (.0295 - .02 - 2 / 3600) / .01)

    def test_deterministic_artifacts_and_stratified_resamples(self):
        f = self.fixture
        f.run()
        initial = {p.name: data for p, data in f.io.files.items() if p.parent == f.out}
        f.run(out=f.out.with_name('repeat'))
        repeated = {p.name: data for p, data in f.io.files.items() if p.parent.name == 'repeat'}
        self.assertEqual(initial, repeated)
        self.assertEqual(set(initial), {'monday_analysis.json', 'monday_analysis_report.md', 'monday_arm_summary.csv',
                                        'monday_paired_summary.csv', 'fig_cost_vs_pass.svg', 'fig_hardware_sensitivity.svg'})
        for name in ('fig_cost_vs_pass.svg', 'fig_hardware_sensitivity.svg'):
            root = ElementTree.fromstring(initial[name])
            self.assertTrue(root.tag.endswith('}svg'))
            self.assertGreater(len(root.findall('.//{*}circle')), 5)
        arms = list(csv.DictReader(io.StringIO(initial['monday_arm_summary.csv'].decode())))
        pairs = list(csv.DictReader(io.StringIO(initial['monday_paired_summary.csv'].decode())))
        self.assertEqual([r['arm'] for r in arms], list(analysis.ARMS))
        self.assertEqual([r['pair'] for r in pairs], list(analysis.PAIRS))
        self.assertEqual(pairs[0]['n_tasks'], '20')
        self.assertIn(analysis.NON_EQUIVALENCE, initial['monday_analysis_report.md'].decode())
        self.assertNotIn('syn-', initial['monday_analysis.json'].decode())
        draw = analysis.bootstrap_draws(f.tasks, f.labels)
        self.assertEqual(len(draw), 20_000)
        self.assertTrue(all(sum(i < 4 for i in sample) == 4 and sum(4 <= i < 12 for i in sample) == 8 for sample in draw))

    def test_missing_score_keeps_assignments_and_tight_bounds(self):
        f = self.fixture
        del f.cells[analysis.key('B', f.tasks[5], 2108)]
        f.scores['total_cells'] -= 1
        f.save()
        f.run()
        primary = f.result()['primary_frozen_judge']
        self.assertEqual(primary['arms']['B']['outcomes']['assigned'], 60)
        self.assertEqual(primary['arms']['B']['outcomes']['attempted'], 60)
        self.assertEqual(primary['arms']['B']['outcomes']['missing_score_rows'], 1)
        row = primary['paired']['H-B']
        self.assertEqual(row['missing_pairs'], 1)
        self.assertEqual(row['scoring_unresolved_pairs'], 1)
        self.assertEqual(row['pass_rate_delta_bounds'], [-1 / 60, 1 / 60])
        self.assertEqual(row['task_clustered_pass_rate']['mean_delta'], 0)

    def test_missing_telemetry_is_explicit(self):
        f = self.fixture
        del f.io.files[f.seal_path], f.io.files[f.plan_path]
        f.run()
        data = f.result()
        self.assertFalse(any(data['telemetry_inputs'].values()))
        arms = data['primary_frozen_judge']['arms']
        self.assertEqual(arms['H']['gpu_inference_seconds']['total'], 2160)
        self.assertIsNone(arms['C+']['gpu_inference_seconds']['total'])
        self.assertIsNone(arms['C+']['wall_seconds']['cold_with_plan']['p50'])
        self.assertIsNone(data['h_telemetry']['v1']['abstentions'])
        self.assertFalse(data['hardware_sensitivity']['compute']['H']['cpu_coverage_complete'])

    def test_verified_adjudication_applies_to_all_arms_and_preserves_primary(self):
        f = self.fixture
        f.run()
        primary = f.result()['primary_frozen_judge']
        f.run(adjudication=f.adjudication())
        data = f.result()
        self.assertEqual(primary, data['primary_frozen_judge'])
        sensitivity = data['judge_defect_sensitivity']
        self.assertEqual((sensitivity['excluded_tasks'], sensitivity['rejudged_tasks']), (1, 1))
        self.assertEqual(sensitivity['retained_task_counts'], {'E': 3, 'M': 8, 'H': 8})
        self.assertTrue(all(row['assigned'] == 57 for row in sensitivity['arms'].values()))
        self.assertEqual(sensitivity['arms']['C+']['candidate_passed'], 3)
        self.assertTrue(all(row['task_clustered_pass_rate']['n_tasks'] == 19 for row in sensitivity['paired'].values()))
        report = f.io.files[f.out / 'monday_analysis_report.md'].decode()
        self.assertIn('## Judge-defect sensitivity', report)
        self.assertIn('2 verified flags, 1 excluded tasks and 1 rejudged tasks', report)

    def test_rejects_selective_unverified_and_unbound_adjudications(self):
        f = self.fixture
        base = f.adjudication()
        for label, edits in (
                ('arm selection', {'arm': 'H'}),
                ('missing evidence', {'independent_evidence_sha256': ''}),
                ('unresolved suspicion', {'category': 'suspected_unresolved_limitation'}),
                ('unblinded flag', {'blinded_adjudication_id': ' '}),
                ('unknown task', {'task_id': 'syn-unknown-01'}),
                ('invalid case', {'case_index': 0})):
            with self.subTest(label=label):
                invalid = deepcopy(base)
                invalid['flags'][0].update(edits)
                with patch('sys.stderr', new_callable=io.StringIO), self.assertRaises(SystemExit) as error:
                    f.run(adjudication=invalid)
                self.assertEqual(error.exception.code, 2)
        for lapse in ('omit cell', 'change source', 'disagree on identical source', 'wrong suite'):
            with self.subTest(lapse=lapse):
                invalid = deepcopy(base)
                task = f.tasks[4]
                package = invalid['verified_rejudging'][task]
                shadow = analysis.key('B-Guard', task, 2108)
                if lapse == 'omit cell':
                    del package['cells'][shadow]
                elif lapse == 'change source':
                    package['cells'][shadow]['submission_sha256'] = sha('unbound source')
                elif lapse == 'disagree on identical source':
                    package['cells'][shadow]['status'] = 'candidate_failure'
                else:
                    package['frozen_suite_sha256'] = sha('unbound suite')
                with patch('sys.stderr', new_callable=io.StringIO), self.assertRaises(SystemExit):
                    f.run(adjudication=invalid)
        self.assertFalse(any(p.parent == f.out for p in f.io.files))

    def test_rejects_mismatched_or_missing_bound_inputs(self):
        f = self.fixture
        f.io.files[f.plan_path] += b' '
        with patch('sys.stderr', new_callable=io.StringIO) as error, self.assertRaises(SystemExit):
            f.run()
        self.assertIn('file hash mismatch', error.getvalue())
        del f.io.files[f.plan_path], f.io.files[f.binding_path]
        with patch('sys.stderr', new_callable=io.StringIO) as error, self.assertRaises(SystemExit):
            f.run()
        self.assertIn('task-to-stratum join', error.getvalue())
        self.assertFalse(any(p.parent == f.out for p in f.io.files))


if __name__ == '__main__':
    unittest.main()
