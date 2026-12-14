"""Offline analysis of sealed Monday scoring outputs using only the standard library."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
from html import escape
import io
import json
import math
from pathlib import Path
import random
import re
from statistics import stdev


ARMS = ('B', 'C+', 'G', 'H', 'B-Guard')
SEEDS = (2108, 2109, 2110)
STRATA = {'E': 4, 'M': 8, 'H': 8}
PAIRS = {
    'H-B': ('H', 'B'), 'H-G': ('H', 'G'), 'H-C+': ('H', 'C+'),
    'G-C+': ('G', 'C+'), 'H-BGuard': ('H', 'B-Guard'), 'BGuard-B': ('B-Guard', 'B'),
}
BASES = ('recurring', 'cold_with_plan', 'amortized_3seed_with_plan', 'operational')
PRICES = ('cold_usd', 'project_cached_usd', 'conservative_usd')
GPU_PRICES = (0.10, 0.25, 0.50, 1.00)
BOOTSTRAP_LABEL = 'csc2108-monday-bootstrap-v1'
BOOTSTRAP_SEED = int.from_bytes(hashlib.sha256(BOOTSTRAP_LABEL.encode()).digest(), 'big')
BOOTSTRAP_RUNS = 20_000
T95 = (None, 12.706205, 4.302653, 3.182446, 2.776445, 2.570582, 2.446912,
       2.364624, 2.306004, 2.262157, 2.228139, 2.200985, 2.178813, 2.160369,
       2.144787, 2.131450, 2.119905, 2.109816, 2.100922, 2.093024)
DEFECTS = frozenset({
    'invalid_hidden_input', 'float_tolerance_mismatch', 'multi_valid_answer_exact_match',
    'output_size_limit_artifact', 'resource_limit_artifact', 'other_spec_judge_mismatch',
})
ADJUDICATION_SCHEMA = 'csc2108-monday-judge-adjudication-v1'
COUNTS = ('assigned', 'attempted', 'completed', 'scored', 'candidate_passed',
          'candidate_failed', 'no_submission', 'unresolved')
NON_EQUIVALENCE = 'Zero observed losses and non-significant differences do not establish equivalence or noninferiority.'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def is_sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def read_bound_json(path, expected_sha=None):
    def unique_object(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), 'Duplicate JSON object key')
        return obj

    raw = Path(path).read_bytes()
    if expected_sha is not None:
        require(hashlib.sha256(raw).hexdigest() == expected_sha, 'Bound artifact file hash mismatch')
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_object)


def key(arm, task, seed):
    return f'{arm}/{task}/{seed}'


def rate(num, den):
    return num / den if den else None


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def percentile(sorted_values, p):
    if not sorted_values:
        return None
    index = (len(sorted_values) - 1) * p
    lo, hi = math.floor(index), math.ceil(index)
    return sorted_values[lo] + (index - lo) * (sorted_values[hi] - sorted_values[lo])


def stats(values):
    observed = sorted(x for x in values if numeric(x))
    total = math.fsum(observed) if observed else None
    return {'n': len(observed), 'total': total, 'mean': rate(total, len(observed)),
            'p50': percentile(observed, .5), 'p90': percentile(observed, .9)}


def load_design(manifest, report, scores):
    require(manifest['schema'] == 'csc2108-monday-freeze-v1'
            and manifest['mode'] == 'monday_validation_240', 'Invalid freeze manifest schema or mode')
    campaign = manifest['campaign_sha256']
    require(campaign == digest({k: v for k, v in manifest.items()
                               if k not in ('campaign_sha256', 'created_utc')}), 'Invalid campaign digest')
    cohort = manifest['cohort']['binding_sha256']
    require(is_sha(cohort), 'Invalid cohort binding')
    for doc, schema in ((report, 'csc2108-monday-report-v1'), (scores, 'csc2108-monday-hidden-scores-v1')):
        require(doc['schema'] == schema and doc['campaign_sha256'] == campaign
                and doc['cohort_sha256'] == cohort, 'Report or scores do not bind the frozen campaign')
    require(is_sha(scores['decisions_seal_sha256'])
            and scores['decisions_sealed_utc'] <= scores['scoring_started_utc'], 'Invalid scoring seal binding')
    require(report['h_policy'] == manifest['h_policy']['name'], 'Selected H policy differs from freeze')

    schedule = manifest['schedule']
    tasks = sorted(manifest['cohort']['task_ids'])
    require(len(tasks) == len(set(tasks)) == manifest['cohort']['task_count'] == 20
            and tasks == sorted(schedule['task_ids']), 'Invalid frozen task roster')
    expected = {key(a, t, s) for a in ARMS[:4] for t in tasks for s in SEEDS}
    require(tuple(schedule['seeds']) == SEEDS and tuple(schedule['arms']) == ARMS[:4]
            and len(schedule['cell_keys']) == schedule['total_cells'] == 240
            and set(schedule['cell_keys']) == expected
            and schedule['schedule_sha256'] == digest(schedule['cell_keys']), 'Invalid frozen cell matrix')

    plan = manifest['plan_bindings']
    require(plan['plan_count'] == 20 and plan['cell_binding_count'] == 120
            and set(plan['task_plan_hashes']) == set(tasks)
            and all(is_sha(sha) for sha in plan['task_plan_hashes'].values()), 'Invalid frozen plan bindings')
    arms = report['arms']
    require(set(arms) == set(ARMS), 'Report must cover the four live arms and B-Guard')
    # M08 publishes stratum totals, while M07 publishes task identities. Neither publishes their join.
    # It is available only in the authorized post-seal scoring binding.
    require(all(arms[a]['scheduled'] == 60 and all(arms[a]['by_difficulty'][d]['n'] == 3 * n
                for d, n in STRATA.items()) for a in ARMS), 'Invalid reported arm or stratum assignments')
    require(set(scores['cells']) <= expected and scores['total_cells'] == len(scores['cells']),
            'Invalid live score keys or count')
    shadow_keys = {key('B', t, s) for t in tasks for s in SEEDS}
    require(set(scores['b_guard_shadow']['cells']) <= shadow_keys, 'Invalid shadow score keys')
    return tasks, expected


def load_strata(manifest, report, scores, stratum_binding=None):
    """Read either explicit per-task labels or the authorized scorer-side binding."""
    labels = {}
    sources = [manifest['cohort'].get('difficulty_by_task', {}), report.get('difficulty_by_task', {}),
               scores.get('difficulty_by_task', {})]
    if stratum_binding is not None:
        if 'tasks' in stratum_binding:
            require(stratum_binding['cohort_sha256'] == manifest['cohort']['binding_sha256'],
                    'Scoring binding belongs to a different cohort')
            sources.append({t: row['difficulty'] for t, row in stratum_binding['tasks'].items()})
        else:
            raise ValueError('Expected the authorized scorer-side binding')
    for source in sources:
        for task, label in source.items():
            require(label in STRATA and labels.get(task, label) == label, 'Invalid or conflicting stratum labels')
            labels[task] = label
    require(set(labels) == set(manifest['cohort']['task_ids']) and Counter(labels.values()) == STRATA,
            'Missing the task-to-stratum join. Supply the authorized post-seal --scoring-binding.')
    return labels


def score_matrix(tasks, scores):
    matrix = {}
    for arm in ARMS:
        for task in tasks:
            for seed in SEEDS:
                source_key = key('B' if arm == 'B-Guard' else arm, task, seed)
                shadow = arm == 'B-Guard'
                records = scores['b_guard_shadow']['cells'] if shadow else scores['cells']
                row = records.get(source_key)
                if row is None:
                    matrix[arm, task, seed] = {'status': 'missing', 'pass': None, 'source': None, 'suite': None}
                    continue
                require((row['key'], row['task_id'], row['seed']) == (source_key, task, seed)
                        and (shadow or row['arm'] == arm), 'Score row identity mismatch')
                result = row['shadow_pass' if shadow else 'hidden_pass']
                status = row['shadow_status' if shadow else 'hidden_status']
                bool_ok = result is None or type(result) is bool
                scored = status in ('pass', 'candidate_failure')
                require(bool_ok and (result is (status == 'pass') if scored else
                        (result is None or (status == 'no_submission' and result is False))),
                        'Inconsistent score status and pass flag')
                if shadow:
                    source = row['action2_source_sha256'] if row['guard_fired'] else row['final_b_source_sha256']
                    suite = (row.get('verdict') or {}).get('tests_sha256')
                    live = matrix['B', task, seed]
                    require(live['status'] == 'missing' or (row['final_b_source_sha256'] == live['source'] and
                            (not suite or suite == live['suite'])), 'B-Guard score does not bind its B cell')
                    if not row['guard_fired'] and live['status'] != 'missing':
                        require((status, result) == (live['status'], live['pass']), 'B-Guard fallthrough changed a verdict')
                else:
                    source, suite = row['submission_sha256'], row['hidden_suite_sha256']
                    require(is_sha(suite), 'Missing frozen hidden suite binding')
                if source is not None:
                    require(is_sha(source), 'Invalid candidate digest')
                if scored:
                    verdict = row['verdict']
                    require(is_sha(source) and is_sha(suite) and verdict['code_sha256'] == source
                            and verdict['tests_sha256'] == suite and verdict['task_id'] == task
                            and verdict['suite'] == 'hidden' and verdict['status'] == status,
                            'Hidden verdict does not bind the scored candidate')
                if status == 'no_submission':
                    require(source is None, 'No-submission score carries a candidate digest')
                matrix[arm, task, seed] = {'status': status, 'pass': result, 'source': source, 'suite': suite}
    for task in tasks:
        suites = {matrix[a, task, s]['suite'] for a in ARMS for s in SEEDS} - {None}
        require(len(suites) <= 1, 'Hidden suite varies across arms or seeds of a task')
    return matrix


def load_records(path, manifest, scores, expected, matrix):
    if path is None:
        return {}
    seal = read_bound_json(path)
    core = {k: v for k, v in seal.items() if k not in ('seal_sha256', 'decisions_sealed_utc')}
    require(seal['schema'] == 'csc2108-monday-decisions-sealed-v1'
            and seal['campaign_sha256'] == scores['campaign_sha256']
            and seal['cohort_sha256'] == scores['cohort_sha256']
            and seal['seal_sha256'] == scores['decisions_seal_sha256'] == digest(core)
            and seal['decisions_sealed_utc'] == scores['decisions_sealed_utc']
            and seal['total_cells'] == 240 and set(seal['cells']) == expected, 'Invalid decisions seal')
    run_root = (Path(manifest['cohort']['root']) / 'runs' / seal['campaign_sha256'][:12]).resolve()
    records = {}
    for cell_key, entry in sorted(seal['cells'].items()):
        arm, task, seed_text = cell_key.split('/')
        seed = int(seed_text)
        result_path = Path(entry['result_path']).resolve()
        require(result_path.is_relative_to(run_root) and result_path.name == 'result.json'
                and is_sha(entry['result_sha256']), 'Invalid sealed result location or digest')
        result = read_bound_json(result_path, entry['result_sha256'])
        score = matrix[arm, task, seed]
        require(result['key'] == cell_key and result['campaign_sha256'] == seal['campaign_sha256']
                and result['cohort_sha256'] == seal['cohort_sha256']
                and (result['arm'], result['task_id'], result['seed']) == (arm, task, seed)
                and result['submission_sha256'] == entry['submission_sha256']
                and (score['status'] == 'missing' or score['source'] == result['submission_sha256']),
                'Run record does not bind its sealed cell and score')
        if arm in ('C+', 'G'):
            require(result['plan_artifact_sha256'] == manifest['plan_bindings']['task_plan_hashes'][task],
                    'Run record does not bind its frozen plan')
        records[arm, task, seed] = result
    return records


def load_plan_latency(path, manifest):
    if path is None:
        return {}
    ref = manifest['plan_bindings']
    plans = read_bound_json(path, ref['file_sha256'])
    core = {k: v for k, v in plans.items() if k not in ('bindings_sha256', 'created_utc')}
    require(plans['schema'] == 'csc2108-monday-plan-bindings-v1'
            and plans['cohort_sha256'] == manifest['cohort']['binding_sha256']
            and plans['bindings_sha256'] == ref['bindings_sha256'] == digest(core)
            and {t: p['artifact_sha256'] for t, p in plans['plans'].items()} == ref['task_plan_hashes'],
            'Invalid frozen plan latency binding')
    return {task: row.get('latency_seconds') for task, row in plans['plans'].items()}


def arm_outcomes(matrix, tasks, arm):
    rows = [matrix[arm, task, seed] for task in tasks for seed in SEEDS]
    counts = Counter(row['status'] for row in rows)
    passed = sum(row['pass'] is True for row in rows)
    unresolved = sum(row['pass'] is None for row in rows)
    n = len(rows)
    return {'assigned': n, 'scored': counts['pass'] + counts['candidate_failure'],
            'candidate_passed': passed, 'candidate_failed': counts['candidate_failure'],
            'no_submission': counts['no_submission'], 'unresolved': unresolved,
            'missing_score_rows': counts['missing'], 'pass_rate': rate(passed, n),
            'pass_rate_bounds': [rate(passed, n), rate(passed + unresolved, n)],
            'scored_pass_rate': rate(passed, counts['pass'] + counts['candidate_failure'])}


def seed_consistency(matrix, tasks, arm):
    distribution = dict.fromkeys(('0/3', '1/3', '2/3', '3/3'), 0)
    deviations = []
    for task in tasks:
        values = [matrix[arm, task, seed]['pass'] for seed in SEEDS]
        if None not in values:
            distribution[f'{sum(values)}/3'] += 1
            deviations.append(stdev(values))
    return {'distribution': distribution, 'unresolved_tasks': len(tasks) - len(deviations),
            'within_task_sample_sd': stats(deviations),
            'seed_pass_rates': {str(s): rate(sum(matrix[arm, t, s]['pass'] is True for t in tasks), len(tasks))
                                for s in SEEDS}}


def bootstrap_draws(tasks, labels):
    groups = [[i for i, t in enumerate(tasks) if labels[t] == d] for d in STRATA]
    rng = random.Random(BOOTSTRAP_SEED)
    return [tuple(rng.choice(group) for group in groups for _ in group) for _ in range(BOOTSTRAP_RUNS)] if tasks else []


def clustered(values, draws):
    n = len(values)
    mean = rate(math.fsum(values), n)
    se = stdev(values) / math.sqrt(n) if n >= 2 else None
    span = T95[n - 1] * se if n >= 2 else None
    simulations = sorted(math.fsum(values[i] for i in draw) / n for draw in draws) if n else []
    return {'n_tasks': n, 'mean_delta': mean, 'cluster_se': se, 'df': n - 1 if n >= 2 else None,
            't_critical': T95[n - 1] if n >= 2 else None,
            'student_t_ci95': [mean - span, mean + span] if span is not None else None,
            'bootstrap_ci95': [percentile(simulations, .025), percentile(simulations, .975)] if n else None}


def upper_zero(n):
    return 1 - .05 ** (1 / n) if n else None


def paired(matrix, tasks, labels):
    draws = bootstrap_draws(tasks, labels)
    results = {}
    for label, (a, b) in PAIRS.items():
        counts = Counter()
        totals, lower, upper, resolved_task_deltas = [], [], [], []
        task_losses = fully_resolved = 0
        for task in tasks:
            differences = []
            observed = 0
            for seed in SEEDS:
                left, right = matrix[a, task, seed], matrix[b, task, seed]
                x, y = left['pass'], right['pass']
                minimum, maximum = int(x is True) - int(y is not False), int(x is not False) - int(y is True)
                lower.append(minimum)
                upper.append(maximum)
                observed += int(x is True) - int(y is True)
                if x is None or y is None:
                    missing = left['status'] == 'missing' or right['status'] == 'missing'
                    counts['missing_pairs' if missing else 'scoring_unresolved_pairs'] += 1
                    continue
                delta = int(x) - int(y)
                differences.append(delta)
                outcome = 'wins' if delta > 0 else 'losses' if delta < 0 else 'ties_pass' if x else 'ties_fail'
                counts[outcome] += 1
            totals.append(observed / len(SEEDS))
            if differences:
                resolved_task_deltas.append(math.fsum(differences) / len(differences))
            fully_resolved += len(differences) == len(SEEDS)
            task_losses += -1 in differences
        n = len(tasks) * len(SEEDS)
        keys = ('wins', 'losses', 'ties_pass', 'ties_fail', 'missing_pairs', 'scoring_unresolved_pairs')
        unknown = counts['missing_pairs'] + counts['scoring_unresolved_pairs']
        net = counts['wins'] - counts['losses']
        results[label] = {
            'arm_a': a, 'arm_b': b, 'total_pairs': n, **{k: counts[k] for k in keys},
            'unresolved_pairs': unknown, 'resolved_pairs': n - unknown,
            'pass_rate_delta_bounds': [rate(sum(lower), n), rate(sum(upper), n)],
            'all_unknown_plus_minus_one_envelope': [rate(net - unknown, n), rate(net + unknown, n)],
            'task_clustered_pass_rate': clustered(totals, draws),
            'conditional_resolved_pair_mean_delta': rate(math.fsum(resolved_task_deltas), len(resolved_task_deltas)),
            'conditional_resolved_pair_n_tasks': len(resolved_task_deltas),
            'fully_resolved_task_count': fully_resolved, 'tasks_with_observed_loss': task_losses,
            'zero_loss_upper95_task': upper_zero(fully_resolved) if task_losses == 0 else None,
            'zero_loss_upper95_cell_descriptive': upper_zero(n - unknown) if counts['losses'] == 0 else None,
        }
    return results


def adjudicate(document, scores, tasks, matrix):
    if document is None:
        return None
    require(set(document) <= {'schema', 'campaign_sha256', 'flags', 'verified_rejudging'}
            and document['schema'] == ADJUDICATION_SCHEMA
            and document['campaign_sha256'] == scores['campaign_sha256'], 'Invalid adjudication header or campaign')
    treatment = {}
    scoped, ids = set(), set()
    subtypes = Counter()
    flags = document['flags']
    require(isinstance(flags, list), 'Adjudication flags must be a list')
    for flag in flags:
        required = {'task_id', 'category', 'defect_subtype', 'blinded_adjudication_id',
                    'independent_evidence_sha256', 'arm_consistent_treatment'}
        require(required <= set(flag) <= required | {'case_index'}, 'Adjudication flag has missing or selective fields')
        task, index = flag['task_id'], flag.get('case_index')
        flag_id, action = flag['blinded_adjudication_id'], flag['arm_consistent_treatment']
        require(task in tasks and ('case_index' not in flag or (type(index) is int and index >= 1))
                and (task, index) not in scoped, 'Invalid or duplicate adjudication scope')
        require(flag['category'] == 'verified_judge_defect' and flag['defect_subtype'] in DEFECTS
                and isinstance(flag_id, str) and bool(flag_id.strip()) and flag_id not in ids
                and is_sha(flag['independent_evidence_sha256']), 'Only verified defects with blinded evidence qualify')
        require(action in ('exclude_task_sensitivity', 'rejudge_all_arms_with_verified_checker')
                and treatment.get(task, action) == action, 'Inconsistent or invalid task treatment')
        scoped.add((task, index))
        ids.add(flag_id)
        treatment[task] = action
        subtypes[flag['defect_subtype']] += 1

    excluded = {t for t, action in treatment.items() if action == 'exclude_task_sensitivity'}
    rejudged = set(treatment) - excluded
    packages = document.get('verified_rejudging', {})
    require(isinstance(packages, dict) and set(packages) == rejudged, 'Verified checker packages must match treatment tasks')
    updated = dict(matrix)
    check_status = {'pass': True, 'candidate_failure': False, 'no_submission': False, 'unresolved': None}
    for task, package in packages.items():
        fields = {'checker_sha256', 'independent_checker_evidence_sha256', 'frozen_suite_sha256', 'cells'}
        require(set(package) == fields and all(is_sha(package[f]) for f in fields - {'cells'}),
                'Verified checker package is missing independent evidence or digests')
        suite = package['frozen_suite_sha256']
        existing = {matrix[a, task, s]['suite'] for a in ARMS for s in SEEDS} - {None}
        require(existing == {suite}, 'Rejudging must bind the original hidden suite')
        cells = package['cells']
        require(set(cells) == {key(a, task, s) for a in ARMS for s in SEEDS},
                'Rejudging must cover all five arms and all three seeds')
        by_source = {}
        for arm in ARMS:
            for seed in SEEDS:
                cell = cells[key(arm, task, seed)]
                old = matrix[arm, task, seed]
                require(set(cell) == {'submission_sha256', 'status'} and cell['status'] in check_status
                        and cell['submission_sha256'] == old['source'], 'Rejudge score changed candidate identity')
                status = cell['status']
                if old['pass'] is None:
                    require(status == 'unresolved', 'Rejudging cannot fill an unresolved frozen score')
                    continue
                if old['status'] == 'no_submission':
                    require(status == 'no_submission', 'Rejudging cannot fill a missing submission')
                    continue
                require(status in ('pass', 'candidate_failure') and is_sha(old['source'])
                        and by_source.get(old['source'], status) == status,
                        'Rejudge score is missing or disagrees for identical candidate bytes')
                by_source[old['source']] = status
                updated[arm, task, seed] = old | {'status': status, 'pass': check_status[status]}
    return updated, [task for task in tasks if task not in excluded], {
        'adjudication_sha256': digest(document), 'verified_flags': len(flags), 'verified_subtypes': dict(subtypes),
        'excluded_tasks': len(excluded), 'rejudged_tasks': len(rejudged),
    }


def public_pass(checks, source, *, compact=False):
    if checks is None:
        return None
    if source is None:
        return False
    for check in checks:
        candidate = check.get('sha') if compact else check.get('source_sha256')
        if (candidate == (source[:12] if compact else source)
                and check.get('authoritative', True) is True
                and check.get('status') in ('pass', 'passed')
                and type(check.get('total')) is int and check['total'] > 0
                and check.get('passed') == check['total']):
            return True
    return False


def served_public(arm, record, shadow, cell):
    source = cell['source']
    if cell['status'] == 'missing':
        return None
    if arm == 'B-Guard' and shadow.get('guard_fired') is True:
        return True
    if cell['status'] == 'no_submission':
        return False
    if record is None or source is None:
        return None
    if arm in ('C+', 'G'):
        return public_pass(record.get('public_trace'), source, compact=True)
    if arm == 'H':
        stages = [record.get(name) for name in ('local', 'frontier')]
        traces = [stage['public_checks'] for stage in stages if stage and 'public_checks' in stage]
        return public_pass([check for trace in traces for check in trace], source) if traces else None
    return public_pass(record.get('public_checks'), source)


def pphf(values, assigned):
    public_passes = sum(public is True for public, _ in values)
    known = sum(public is False or (public is True and hidden is not None) for public, hidden in values)
    known_public_passes = sum(public is True and hidden is not None for public, hidden in values)
    failures = sum(public is True and hidden is False for public, hidden in values)
    return {'public_passes': public_passes, 'public_passes_with_hidden_verdict': known_public_passes,
            'pphf': failures, 'known_pphf_classifications': known, 'assigned': assigned,
            'known_pphf_per_assigned': rate(failures, assigned),
            'pphf_given_public_pass_and_hidden_verdict': rate(failures, known_public_passes),
            'pphf_rate_bounds': [rate(failures, assigned), rate(failures + assigned - known, assigned)]}


def inference_seconds(arm, record):
    if arm in ('B', 'B-Guard'):
        return 0.0
    if record is None:
        return None
    if arm == 'H':
        local = (record.get('local') or {}).get('gpu_seconds')
        accounting = record.get('accounting') or {}
        extra = (accounting.get('verification_attempt2_inference_seconds', 0),
                 accounting.get('har_repair_inference_seconds', 0))
        if numeric(local) and all(map(numeric, extra)):
            return math.fsum((local, *extra))
        return record.get('local_inference_seconds')
    inference = record.get('inference') or {}
    durations = (inference.get('prompt_eval_duration'), inference.get('eval_duration'))
    if (inference.get('calls_captured') == record.get('model_calls') and all(map(numeric, durations))):
        return math.fsum(durations) / 1e9
    return None


def check_execution_seconds(checks):
    if checks is None:
        return None
    total = 0.0
    for check in checks:
        cases = check.get('cases')
        if cases is None:
            return None
        for case in cases:
            seconds = case.get('time_s')
            if seconds is None and case.get('verdict') in ('CE', 'MISSING'):
                continue
            if not numeric(seconds):
                return None
            total += seconds
    return total


def v1_record(record):
    verification = (record.get('local') or {}).get('verification') or {}
    har = (record.get('har') or {}).get('verification') or {}
    return har.get('v1') or verification.get('v1') or (
        verification if verification.get('verifier') == 'v1_timing' else {})


def execution_timing(arm, record, shadow):
    if record is None:
        return None, None
    if arm in ('B', 'B-Guard'):
        checks = record.get('public_checks')
        if checks is not None and arm == 'B-Guard' and shadow.get('guard_fired'):
            checks = [c for c in checks if (c.get('action', c.get('action_index')) or 0) <= 2]
        return check_execution_seconds(checks), 0.0
    if arm in ('C+', 'G'):
        trace = record.get('public_trace')
        return check_execution_seconds(trace), 0.0
    stages = [record.get(name) for name in ('local', 'frontier')]
    checks = [check_execution_seconds(stage.get('public_checks')) for stage in stages if stage]
    public = math.fsum(checks) if checks and all(map(numeric, checks)) else None
    verification = (record.get('accounting') or {}).get('verification_exec_seconds')
    return public, verification if numeric(verification) else v1_record(record).get('exec_seconds')


def report_stats(value, default_n):
    return {k: value.get(k) for k in ('total', 'mean', 'p50', 'p90')} | {
        'n': default_n if value.get('total') is not None else 0}


def cost_metrics(report_arm, assigned, correct):
    output = {}
    for basis in BASES:
        totals = report_arm['costs'][basis]
        output[basis] = {}
        for price in PRICES:
            total = totals[f'{price}_total']
            require(numeric(total), 'Invalid reconciled arm cost')
            output[basis][price] = {'total': total, 'per_assigned': rate(total, assigned),
                                   'per_hidden_correct': rate(total, correct)}
    return output


def arm_analysis(arm, matrix, tasks, labels, report_arm, scores, records, plan_latency):
    overall = arm_outcomes(matrix, tasks, arm)
    overall['completed'] = report_arm['completed']
    cells_with_output = overall['assigned'] - overall['missing_score_rows']
    overall['attempted'] = report_arm.get('attempted', max(overall['completed'], cells_with_output))
    require(0 <= overall['completed'] <= overall['attempted'] <= overall['assigned'], 'Invalid arm completion counts')
    by_difficulty = {d: arm_outcomes(matrix, [t for t in tasks if labels[t] == d], arm) for d in STRATA}
    if not overall['missing_score_rows']:
        require(all(row['candidate_passed'] == report_arm['by_difficulty'][d]['passed']
                    and row['unresolved'] == report_arm['by_difficulty'][d]['unresolved']
                    for d, row in by_difficulty.items()), 'Score and report stratum counts disagree')
    costs = cost_metrics(report_arm, overall['assigned'], overall['candidate_passed'])

    observed_public, local_public, gpu, cpu_public, cpu_verify, wall, latencies, replan = ([] for _ in range(8))
    for task in tasks:
        for seed in SEEDS:
            record = records.get(('B' if arm == 'B-Guard' else arm, task, seed))
            shadow = scores['b_guard_shadow']['cells'].get(key('B', task, seed), {}) if arm == 'B-Guard' else {}
            cell = matrix[arm, task, seed]
            public = served_public(arm, record, shadow, cell)
            observed_public.append((public, cell['pass']))
            if arm in ('C+', 'G'):
                local_public.append((public, cell['pass']))
                controller = (record or {}).get('c_plus' if arm == 'C+' else 'g') or {}
                replan.append(controller.get('trigger_observed'))
            elif arm == 'H':
                local = (record or {}).get('local') or {}
                local_hash = local.get('submission_sha256')
                local_verdict = cell['pass'] if local_hash and local_hash == cell['source'] else None
                local_public.append((public_pass(local.get('public_checks'), local_hash), local_verdict))
            gpu.append(inference_seconds(arm, record))
            public_seconds, verify_seconds = execution_timing(arm, record, shadow)
            cpu_public.append(public_seconds)
            cpu_verify.append(verify_seconds)
            duration = (record or {}).get('wall_seconds', (record or {}).get('outer_wall_seconds')) if arm != 'B-Guard' else None
            wall.append(duration)
            plan_time = plan_latency.get(task) if arm in ('C+', 'G') else 0.0
            latencies.append((duration, plan_time))
    n = overall['assigned']
    exact_cpu = [p + v for p, v in zip(cpu_public, cpu_verify) if numeric(p) and numeric(v)]
    observed_cpu = [sum(x for x in (p, v) if numeric(x)) for p, v in zip(cpu_public, cpu_verify)
                    if numeric(p) or numeric(v)]
    wall_summary = stats(wall) if records else report_stats(report_arm['wall_seconds'], overall['completed'])
    gpu_summary = stats(gpu)
    if arm == 'H' and not records:
        gpu_summary = report_stats(report_arm['local_inference_seconds'], overall['completed'])
    plan_wall = {'recurring': wall_summary}
    for basis, share in (('cold_with_plan', 1), ('amortized_3seed_with_plan', 3)):
        plan_wall[basis] = (stats(d + p / share for d, p in latencies if numeric(d) and numeric(p))
                            if arm in ('C+', 'G') else wall_summary)
    telemetry_rate = None
    if arm in ('C+', 'G'):
        observed = sum(type(value) is bool for value in replan)
        hits = sum(value is True for value in replan)
        telemetry_rate = {'triggered': hits if observed else None, 'observed': observed,
                          'assigned': n, 'rate_among_observed': rate(hits, observed),
                          'rate_per_assigned': rate(hits, n) if observed == n else None}
    return {'outcomes': overall, 'by_difficulty': by_difficulty,
            'seed_consistency': seed_consistency(matrix, tasks, arm),
            'pphf': {'overall': pphf(observed_public, n), 'local': pphf(local_public, n) if local_public else None},
            'api_costs': costs, 'recurring_requests': report_arm['requests_recurring_total'],
            'gpu_inference_seconds': gpu_summary,
            'gpu_seconds_basis': {'B': 'No local inference', 'B-Guard': 'No local inference',
                                  'C+': 'Captured Ollama prompt and generation evaluation duration',
                                  'G': 'Captured Ollama prompt and generation evaluation duration',
                                  'H': 'Native GPU interval with recorded inference fallback' if records
                                  else 'M08 local inference wall-time proxy'}[arm],
            'cpu_execution_seconds': {'public_cases': stats(cpu_public), 'verification': stats(cpu_verify),
                                      'fully_measured_cells': stats(exact_cpu), 'available_components': stats(observed_cpu)},
            'wall_seconds': plan_wall, 'replan_trigger': telemetry_rate}


def stage_telemetry(stage, records):
    n = stage['total_cells']
    output = {f: stage[f] for f in ('total_cells', 'local_accepted', 'local_accepted_hidden_pass',
                                   'local_accepted_wrong', 'stage2_entered', 'frontier_guard_fired',
                                   'frontier_guard_hidden_pass', 'fallback_diagnostic_count')}
    for f in ('local_accepted', 'stage2_entered', 'frontier_guard_fired'):
        output[f'{f}_rate'] = rate(output[f], n)
    output['guard_rate_among_stage2'] = rate(output['frontier_guard_fired'], output['stage2_entered'])
    output['frontier_api_wait_seconds'] = report_stats(stage['frontier_api_wait_seconds'], n)
    output['v1'] = dict(stage['v1_verification'])
    output['v1']['abstentions'] = None
    output['v1']['sandbox_count_source'] = 'M08 adapter (may count empty runs lists)'
    if records:
        v1 = [v1_record(row) for (arm, _, _), row in records.items() if arm == 'H']
        raw = [row for row in v1 if row]
        count_known = all(type(row.get('sandbox_ran')) is bool for row in raw)
        if count_known and len(v1) == n:
            output['v1']['sandbox_runs'] = sum(row['sandbox_ran'] for row in raw)
            output['v1']['sandbox_count_source'] = 'sealed native verifier records'
            output['v1']['abstentions'] = sum(bool(row.get('abstention_reason'))
                                               or row.get('reason') in ('unsupported_grammar', 'stress_input_generation_failed')
                                               for row in raw)
    for field in ('evaluated', 'triggers', 'sandbox_runs', 'abstentions'):
        count = output['v1'][field]
        output['v1'][f'{field}_rate_per_assigned'] = rate(count, n) if count is not None else None
    output['v1']['coverage_among_triggered'] = rate(output['v1']['sandbox_runs'], output['v1']['triggers'])
    output['v1']['coverage_among_evaluated'] = rate(output['v1']['sandbox_runs'], output['v1']['evaluated'])
    return output


def physical_accounting(reconciliation):
    require(reconciliation['reconciled_ok'] is True and not reconciliation['unaccounted_ledger_rows'],
            'Physical campaign ledger was not reconciled')
    physical = reconciliation['physical_totals']
    for split in ('by_lane', 'by_bucket'):
        rows = reconciliation[split].values()
        require(sum(r['requests'] for r in rows) == physical['requests']
                and all(math.isclose(math.fsum(r[p] for r in rows), physical[p], abs_tol=1e-6, rel_tol=0)
                        for p in PRICES), 'Physical campaign totals disagree with ledger reconciliation')
    return {k: reconciliation[k] for k in ('physical_totals', 'by_lane', 'by_bucket', 'plan_v1_physical_calls',
                                          'replay_requests', 'refused_requests', 'operational_retries_total')}


def matched_attribution(rows):
    output = {}
    for price in PRICES[:2]:
        row = rows[price]
        b, guard, h = (row[k] for k in ('B_mean', 'B_Guard_mean', 'H_observed_mean'))
        r, matched = row['H_matched_R_mean'], row['H_matched_P_mean']
        output[price] = {
            'n_cells': row['n_cells'], 'B_mean': b, 'B_Guard_mean': guard, 'H_observed_mean': h,
            'R_matched_mean': r, 'H_matched_mean': matched, 'B_minus_R': b - r,
            'B_minus_BGuard': b - guard, 'overlap': row['overlap_A_times_B_minus_G'],
            'B_minus_H_observed': b - h, 'B_minus_H_matched': b - matched,
            'BGuard_minus_H_observed': guard - h, 'BGuard_minus_H_matched': guard - matched,
            'gross_local_avoidance': row['local_contribution_B_minus_R'],
            'observed_minus_matched_residual': h - matched,
        }
    return output


def hardware_sensitivity(arms):
    # Use tracked CPU components as a lower cost scenario and expose exact coverage alongside it.
    compute = {}
    for arm, summary in arms.items():
        n = summary['outcomes']['assigned']
        gpu = summary['gpu_inference_seconds']
        cpu = summary['cpu_execution_seconds']
        compute[arm] = {'gpu_hours_per_assigned': rate(gpu['total'] / 3600, n) if gpu['n'] == n else None,
                        'tracked_cpu_hours_per_assigned': rate((cpu['available_components']['total'] or 0) / 3600, n),
                        'cpu_coverage_complete': cpu['fully_measured_cells']['n'] == n}
    prices, break_even = {}, {}
    for basis in BASES[:3]:
        prices[basis], break_even[basis] = {}, {}
        for price in PRICES[:2]:
            intercept = {arm: arms[arm]['api_costs'][basis][price]['per_assigned']
                         + compute[arm]['tracked_cpu_hours_per_assigned'] for arm in ARMS}
            slopes = {arm: compute[arm]['gpu_hours_per_assigned'] for arm in ARMS}
            prices[basis][price] = [
                {'gpu_usd_per_hour': gpu_rate, 'usd_per_assigned': {
                    arm: intercept[arm] + gpu_rate * slopes[arm] if slopes[arm] is not None else None for arm in ARMS}}
                for gpu_rate in GPU_PRICES]
            break_even[basis][price] = {}
            for comp in ('B', 'B-Guard'):
                delta_hours = slopes['H'] - slopes[comp] if None not in (slopes['H'], slopes[comp]) else None
                savings = intercept[comp] - intercept['H']
                crossing = savings / delta_hours if delta_hours else None
                break_even[basis][price][f'H vs {comp}'] = {
                    'gpu_usd_per_hour': crossing, 'nonnegative_gpu_usd_per_hour': crossing if crossing is not None and crossing >= 0 else None,
                    'delta_gpu_hours_per_assigned': delta_hours, 'baseline_minus_h_at_zero_gpu_usd': savings,
                    'cpu_coverage_complete': compute['H']['cpu_coverage_complete'] and compute[comp]['cpu_coverage_complete'],
                }
    return {'cpu_usd_per_hour': 1.0, 'compute': compute, 'prices': prices, 'gpu_break_even': break_even}


def analyze(report, scores, manifest, *, adjudication=None, scoring_binding=None,
            decisions_seal=None, plan_bindings=None):
    tasks, expected = load_design(manifest, report, scores)
    labels = load_strata(manifest, report, scores, scoring_binding)
    matrix = score_matrix(tasks, scores)
    if scoring_binding is not None:
        for (arm, task, seed), row in matrix.items():
            require(row['suite'] is None or row['suite'] == scoring_binding['tasks'][task]['hidden_suite_sha256'],
                    'Score and scoring binding disagree about the hidden suite')
    records = load_records(decisions_seal, manifest, scores, expected, matrix)
    plans = load_plan_latency(plan_bindings, manifest)
    resolved = adjudicate(adjudication, scores, tasks, matrix)
    arms = {a: arm_analysis(a, matrix, tasks, labels, report['arms'][a], scores, records, plans) for a in ARMS}
    comparisons = paired(matrix, tasks, labels)
    for label, row in comparisons.items():
        source = report['paired_comparisons'][label]
        require((source['arm_a'], source['arm_b']) == (row['arm_a'], row['arm_b']), 'Invalid M08 comparison identity')
        row['cost_basis'] = source['cost_basis']
        for name in ('task_clustered_cold_usd', 'task_clustered_cached_usd'):
            row[name] = source[name]
    sensitivity = {'status': 'no_adjudication_supplied'}
    if resolved is not None:
        adjusted, retained, provenance = resolved
        sensitivity = {'status': 'verified_judge_defect_sensitivity', **provenance,
                       'retained_task_counts': {d: sum(labels[t] == d for t in retained) for d in STRATA},
                       'arms': {a: arm_outcomes(adjusted, retained, a) for a in ARMS},
                       'by_difficulty': {a: {d: arm_outcomes(adjusted, [t for t in retained if labels[t] == d], a)
                                             for d in STRATA} for a in ARMS},
                       'seed_consistency': {a: seed_consistency(adjusted, retained, a) for a in ARMS},
                       'paired': paired(adjusted, retained, labels)}

    return {'schema': 'csc2108-monday-analysis-v1', 'campaign_sha256': scores['campaign_sha256'],
            'cohort_sha256': scores['cohort_sha256'], 'decisions_seal_sha256': scores['decisions_seal_sha256'],
            'h_policy': report['h_policy'], 'task_counts': dict(STRATA),
            'input_sha256': {'manifest': digest(manifest), 'report': digest(report), 'scores': digest(scores),
                             'scoring_binding': digest(scoring_binding) if scoring_binding is not None else None},
            'methodology': {'primary_outcome': 'observed frozen-judge passes per assigned attempt',
                            'bootstrap_draws': BOOTSTRAP_RUNS, 'bootstrap_seed_label': BOOTSTRAP_LABEL,
                            'bootstrap_seed_sha256': format(BOOTSTRAP_SEED, '064x'),
                            'warning': NON_EQUIVALENCE,
                            'zero_loss_unit': 'fully resolved task, with loss on any paired seed',
                            'zero_loss_cell_note': 'Cell bound is descriptive because seeds share a task.'},
            'primary_frozen_judge': {'arms': arms, 'paired': comparisons}, 'judge_defect_sensitivity': sensitivity,
            'physical_campaign': physical_accounting(report['ledger_reconciliation']),
            'b_guard_shadow': scores['b_guard_shadow']['summary'],
            'matched_b_attribution': matched_attribution(report['matched_b_attribution']),
            'h_telemetry': stage_telemetry(report['h_stage_breakdown'], records),
            'plan_authoring_seconds': {'cold': stats(plans.values()),
                                       'amortized_3seed': stats(t / 3 for t in plans.values() if numeric(t))},
            'hardware_sensitivity': hardware_sensitivity(arms),
            'telemetry_inputs': {'sealed_records': bool(records), 'plan_bindings': bool(plans)}}


def fmt(value):
    if value is None:
        return '—'
    if isinstance(value, float):
        return f'{value:.6g}'
    if isinstance(value, (list, tuple)):
        return '[' + ', '.join(fmt(x) for x in value) + ']'
    return str(value).replace('|', '\\|').replace('\n', ' ')


def table(headers, rows):
    lines = [headers, ('---',) * len(headers), *rows]
    return '\n'.join('| ' + ' | '.join(map(fmt, row)) + ' |' for row in lines)


def arm_table(arms, *, sensitivity=False):
    fields = COUNTS if not sensitivity else tuple(c for c in COUNTS if c not in ('attempted', 'completed'))
    return table(('Arm', *(c.replace('_', ' ').capitalize() for c in fields), 'Pass rate', 'Pass bounds'),
                 [(a, *(arms[a].get(c) for c in fields), arms[a].get('pass_rate'), arms[a].get('pass_rate_bounds'))
                  for a in ARMS])


def paired_table(pairs):
    return table(('Pair', 'Total', 'Wins', 'Losses', 'Tie pass', 'Tie fail', 'Missing', 'Unresolved scores',
                  'Delta bounds', 'Tasks', 'Mean delta', 'Student-t 95% CI', 'Bootstrap 95% CI', 'Zero-loss upper 95%'),
                 [(label, *(row.get(f) for f in ('total_pairs', 'wins', 'losses', 'ties_pass', 'ties_fail',
                                                  'missing_pairs', 'scoring_unresolved_pairs', 'pass_rate_delta_bounds')),
                   *(row.get('task_clustered_pass_rate', {}).get(f) for f in
                     ('n_tasks', 'mean_delta', 'student_t_ci95', 'bootstrap_ci95')), row.get('zero_loss_upper95_task'))
                  for label, row in pairs.items()])


def difficulty_table(arms):
    return table(('Arm', 'Stratum', 'Assigned', 'Passed', 'Unresolved', 'Pass rate'),
                 [(a, d, *(arms[a].get(d, {}).get(f) for f in ('assigned', 'candidate_passed', 'unresolved', 'pass_rate')))
                  for a in ARMS for d in STRATA])


def seed_table(arms):
    return table(('Arm', '0/3', '1/3', '2/3', '3/3', 'Unresolved tasks', 'Mean within-task sample SD', *SEEDS),
                 [(a, *(row.get('distribution', {}).get(f'{j}/3') for j in range(4)), row.get('unresolved_tasks'),
                   row.get('within_task_sample_sd', {}).get('mean'),
                   *(row.get('seed_pass_rates', {}).get(str(seed)) for seed in SEEDS)) for a, row in arms.items()])


def stage_table(telemetry, arms):
    fields = ('local_accepted', 'local_accepted_hidden_pass', 'local_accepted_wrong', 'stage2_entered',
              'frontier_guard_fired', 'frontier_guard_hidden_pass', 'guard_rate_among_stage2', 'fallback_diagnostic_count')
    v1 = telemetry.get('v1', {})
    rows = [(f.replace('_', ' '), telemetry.get(f), telemetry.get(f'{f}_rate')) for f in fields]
    rows.extend((f'V1 {f.replace("_", " ")}', v1.get(f), v1.get(f'{f}_rate_per_assigned'))
                for f in ('evaluated', 'triggers', 'sandbox_runs', 'abstentions'))
    rows.extend((f'V1 {f.replace("_", " ")}', None, v1.get(f))
                for f in ('coverage_among_triggered', 'coverage_among_evaluated'))
    for arm in ('C+', 'G'):
        row = (arms[arm].get('replan_trigger') or {})
        rows.append((f'{arm} replan trigger ({fmt(row.get("observed"))} observed)',
                     row.get('triggered'), row.get('rate_per_assigned')))
    return table(('Event', 'Count or ratio', 'Rate'), rows)


def cost_table(arms, bases=BASES):
    headers = ('Arm', 'Basis', 'Price', 'Total USD', 'USD per assigned', 'USD per hidden-correct')
    return table(headers, [(a, b, p, *(arms[a].get('api_costs', {}).get(b, {}).get(p, {}).get(f)
                                       for f in ('total', 'per_assigned', 'per_hidden_correct')))
                           for a in ARMS for b in bases for p in PRICES])


def time_table(arms):
    rows = []
    for arm in ARMS:
        data = arms[arm]
        clock = data.get('wall_seconds', {})
        cpu = data.get('cpu_execution_seconds', {})
        measures = {'wall recurring': clock.get('recurring', {}), 'wall cold': clock.get('cold_with_plan', {}),
                    'wall amortized': clock.get('amortized_3seed_with_plan', {}),
                    'GPU inference': data.get('gpu_inference_seconds', {}),
                    'public judge execution': cpu.get('public_cases', {}), 'verification': cpu.get('verification', {}),
                    'available CPU components': cpu.get('available_components', {})}
        rows.extend((arm, name, *(values.get(f) for f in ('n', 'total', 'mean', 'p50', 'p90')))
                    for name, values in measures.items())
    return table(('Arm', 'Timing', 'Measured cells', 'Total s', 'Mean s', 'p50 s', 'p90 s'), rows)


def hardware_table(hardware):
    prices = hardware.get('prices', {})
    break_even = hardware.get('gpu_break_even', {})
    empty = [{'gpu_usd_per_hour': p, 'usd_per_assigned': dict.fromkeys(ARMS)} for p in GPU_PRICES]
    rows = [(basis, price, row['gpu_usd_per_hour'], *(row['usd_per_assigned'][a] for a in ARMS))
            for basis in BASES[:3] for price in PRICES[:2] for row in prices.get(basis, {}).get(price, empty)]
    cross = [(basis, price, pair, item.get('gpu_usd_per_hour'), item.get('cpu_coverage_complete'))
             for basis in BASES[:3] for price in PRICES[:2] for pair in ('H vs B', 'H vs B-Guard')
             for item in [break_even.get(basis, {}).get(price, {}).get(pair, {})]]
    return (table(('Basis', 'API price', 'GPU USD/hr', *ARMS), rows) + '\n\n'
            + table(('Basis', 'API price', 'Pair', 'GPU break-even USD/hr', 'CPU coverage complete'), cross))


def reporting_markdown(data=None):
    primary = data['primary_frozen_judge'] if data else {}
    arms = primary.get('arms', {a: {} for a in ARMS})
    pairs = primary.get('paired', {p: {} for p in PAIRS})
    stage = data['h_telemetry'] if data else {}
    lines = ['# Monday independent validation' if data else '# Monday independent validation reporting templates',
             '## Primary frozen-judge results',
             'Pass rates use assigned attempts. B-Guard is a shadow of official B.',
             arm_table({a: row.get('outcomes', {}) for a, row in arms.items()}),
             '## Paired frozen-judge results',
             'Intervals resample independent tasks within the frozen 4E/8M/8H strata. The paired point estimate is '
             'the difference in observed pass yield. Bounds allow an unresolved outcome on either side to vary.',
             NON_EQUIVALENCE, paired_table(pairs),
             '## Difficulty strata (4E / 8M / 8H)', difficulty_table({a: r.get('by_difficulty', {}) for a, r in arms.items()}),
             '## Three-seed consistency', seed_table({a: r.get('seed_consistency', {}) for a, r in arms.items()}),
             '## Public-pass/hidden-fail (PPHF)',
             table(('Arm', 'Scope', 'Public passes', 'Public passes with verdict', 'PPHF', 'Classified',
                    'Observed PPHF / assigned', 'PPHF / known public passes', 'Bounds'),
                   [(a, scope, *(p.get(f) for f in ('public_passes', 'public_passes_with_hidden_verdict', 'pphf',
                      'known_pphf_classifications', 'known_pphf_per_assigned',
                      'pphf_given_public_pass_and_hidden_verdict', 'pphf_rate_bounds')))
                    for a in ARMS for scope in ('overall', 'local')
                    for p in [(arms[a].get('pphf') or {}).get(scope) or {}]]),
             '## API economics',
             'Standard rates are $2/M input and $10/M output. Project rates price cached input at $0.10/M. '
             'The conservative column combines six-times completed charges with held reservations for missing usage.',
             cost_table(arms), '## Physical ledger and matched attribution']
    ledger = data['physical_campaign'] if data else {}
    physical = ledger.get('physical_totals', {})
    lines.append(table(('Ledger group', 'Requests', 'Standard USD', 'Cached USD', 'Conservative USD', 'Missing usage'),
                       [(name, row.get('requests'), *(row.get(p) for p in PRICES), row.get('missing_usage_requests'))
                        for name, row in [('Physical total', physical), *ledger.get('by_bucket', {}).items()]]))
    lines.append(table(('Ledger event', 'Count'), [(name.replace('_', ' '), ledger.get(name)) for name in
                     ('plan_v1_physical_calls', 'replay_requests', 'refused_requests', 'operational_retries_total')]))
    attribution = data['matched_b_attribution'] if data else {p: {} for p in PRICES[:2]}
    lines.append(table(('API price', 'B − R', 'B − B-Guard', 'Overlap', 'Observed B − H', 'Matched B − H',
                        'Observed B-Guard − H', 'Matched B-Guard − H', 'Observed − matched H'),
                       [(p, *(row.get(f) for f in ('B_minus_R', 'B_minus_BGuard', 'overlap', 'B_minus_H_observed',
                         'B_minus_H_matched', 'BGuard_minus_H_observed', 'BGuard_minus_H_matched',
                         'observed_minus_matched_residual'))) for p, row in attribution.items()]))
    lines.extend(('## Compute and latency',
                  'CPU columns show measured candidate execution and verifier intervals. Partial coverage is visible '
                  'in the counts. B-Guard wall time is unavailable.', time_table(arms)))
    plan = data['plan_authoring_seconds'] if data else {'cold': {}, 'amortized_3seed': {}}
    lines.append(table(('Shared plan latency', 'Plans measured', 'Total s', 'Mean s', 'p50 s', 'p90 s'),
                       [(name, *(row.get(f) for f in ('n', 'total', 'mean', 'p50', 'p90'))) for name, row in plan.items()]))
    lines.extend(('## Hardware sensitivity',
                  'USD per assigned attempt at $1.00 per CPU-hour, using available CPU components. '
                  'Incomplete CPU coverage yields a partial-cost scenario. A negative crossing is outside the quoted price range.',
                  hardware_table(data['hardware_sensitivity'] if data else {}),
                  '## H-P-Stress-EA stages and V1 telemetry', stage_table(stage, arms)))
    if data:
        lines.append(f'V1 sandbox count source is {fmt(stage["v1"]["sandbox_count_source"])}.')
    lines.append('## Judge-defect sensitivity')
    sensitivity = data['judge_defect_sensitivity'] if data else {}
    if not data or 'arms' in sensitivity:
        lines.append('Verified task-level treatments apply across all four live arms, B-Guard and all three seeds.')
        if data:
            lines.append(f'Verified flags {sensitivity["verified_flags"]} · Tasks excluded {sensitivity["excluded_tasks"]} '
                         f'· Tasks rejudged {sensitivity["rejudged_tasks"]}.')
        lines.extend((arm_table(sensitivity.get('arms', {a: {} for a in ARMS}), sensitivity=True),
                      paired_table(sensitivity.get('paired', {p: {} for p in PAIRS}))))
    else:
        lines.append('No judge adjudication package was supplied.')
    return '\n\n'.join(lines) + '\n'


def csv_text(fields, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def arm_csv(arms):
    rows = []
    for arm, summary in arms.items():
        outcomes = summary['outcomes']
        row = {'arm': arm, **{f: outcomes[f] for f in COUNTS}, 'pass_rate': outcomes['pass_rate'],
               'pass_rate_upper': outcomes['pass_rate_bounds'][1],
               'gpu_inference_seconds': summary['gpu_inference_seconds']['total'],
               'tracked_cpu_seconds': summary['cpu_execution_seconds']['available_components']['total'],
               'wall_mean_seconds': summary['wall_seconds']['recurring']['mean'],
               'wall_p50_seconds': summary['wall_seconds']['recurring']['p50'],
               'wall_p90_seconds': summary['wall_seconds']['recurring']['p90']}
        for basis, prices in summary['api_costs'].items():
            for price, values in prices.items():
                row.update({f'{basis}_{price}_{f}': v for f, v in values.items()})
        rows.append(row)
    return csv_text(list(rows[0]), rows)


def pair_csv(comparisons):
    rows = []
    for pair, row in comparisons.items():
        fields = ('arm_a', 'arm_b', 'total_pairs', 'wins', 'losses', 'ties_pass', 'ties_fail', 'missing_pairs',
                  'scoring_unresolved_pairs', 'unresolved_pairs', 'resolved_pairs', 'tasks_with_observed_loss',
                  'fully_resolved_task_count', 'zero_loss_upper95_task', 'zero_loss_upper95_cell_descriptive')
        stat = row['task_clustered_pass_rate']
        out = {'pair': pair, **{f: row[f] for f in fields},
               **{f: stat[f] for f in ('n_tasks', 'df', 't_critical', 'mean_delta', 'cluster_se')}}
        for name, bounds in (('pass_rate_delta_bound', row['pass_rate_delta_bounds']),
                             ('student_t_ci95', stat['student_t_ci95']), ('bootstrap_ci95', stat['bootstrap_ci95'])):
            out[f'{name}_lower'], out[f'{name}_upper'] = bounds or (None, None)
        rows.append(out)
    return csv_text(list(rows[0]), rows)


def figure(title, subtitle, series, *, x_label, y_label, x_max=None, y_max=None, connect=False):
    colors = ('#2655a0', '#a74815', '#18664d', '#733b97', '#434c5b')
    points = [(x, y) for values in series.values() for x, y in values if x is not None and y is not None]
    x_max = x_max or (max((x for x, _ in points), default=0) * 1.08 or 1)
    y_max = y_max or (max((y for _, y in points), default=0) * 1.12 or 1)
    x0, y0, width, height = 100, 354, 538, 255

    def sx(x):
        return x0 + width * x / x_max

    def sy(y):
        return y0 - height * y / y_max

    def label(x, y, value, extra=''):
        return f'<text x="{x:.2f}" y="{y:.2f}" {extra}>{escape(str(value))}</text>'

    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 790 443" role="img" '
             'aria-labelledby="title desc">', f'<title id="title">{escape(title)}</title>',
             f'<desc id="desc">{escape(subtitle)}</desc>', '<rect width="790" height="443" fill="#fff"/>',
             '<g font-family="system-ui, sans-serif" font-size="13" fill="#202b3b">',
             label(30, 40, title, 'font-size="24" font-weight="700"'), label(30, 66, subtitle),
             label(x0 + width / 2, 407, x_label, 'text-anchor="middle"'),
             label(28, y0 - height / 2, y_label, f'text-anchor="middle" transform="rotate(-90 28 {y0 - height / 2})"')]
    for i in range(6):
        x, y = width * i / 5 + x0, y0 - height * i / 5
        parts.extend((f'<path d="M{x0} {y:.2f}h{width} M{x:.2f} {y0}v{-height}" stroke="#e0e5ed"/>',
                      label(x, y0 + 23, f'{x_max * i / 5:.3g}', 'text-anchor="middle"'),
                      label(x0 - 10, y + 4, f'{y_max * i / 5:.3g}', 'text-anchor="end"')))
    parts.append(f'<path d="M{x0} {y0 - height}v{height}h{width}" fill="none" stroke="#596577"/>')
    for index, (arm, data) in enumerate(series.items()):
        color = colors[index]
        y = 125 + index * 27
        parts.extend((f'<circle cx="668" cy="{y - 4}" r="5" fill="{color}"/>',
                      label(682, y, arm if any(b is not None for _, b in data) else f'{arm} (N/A)')))
        if connect and all(b is not None for _, b in data):
            vertices = ' '.join(f'{sx(a):.2f},{sy(b):.2f}' for a, b in data)
            parts.append(f'<polyline points="{vertices}" fill="none" stroke="{color}" stroke-width="2"/>')
        for x, value in data:
            if x is not None and value is not None:
                parts.append(f'<circle cx="{sx(x):.2f}" cy="{sy(value):.2f}" r="5" fill="{color}" '
                             f'stroke="#fff" stroke-width="1"><title>{escape(arm)} '
                             f'({x:.5g}, {value:.5g})</title></circle>')
    return '\n'.join([*parts, '</g>', '</svg>', ''])


def outputs(analysis):
    primary = analysis['primary_frozen_judge']
    arms = primary['arms']
    basis, price = 'amortized_3seed_with_plan', 'project_cached_usd'
    cost_points = {a: [(row['api_costs'][basis][price]['per_assigned'], 100 * row['outcomes']['pass_rate'])]
                   for a, row in arms.items()}
    hardware = analysis['hardware_sensitivity']['prices'][basis][price]
    hardware_points = {a: [(row['gpu_usd_per_hour'], row['usd_per_assigned'][a]) for row in hardware] for a in ARMS}
    return {
        'monday_analysis.json': json.dumps(analysis, indent=2, ensure_ascii=False, allow_nan=False) + '\n',
        'monday_analysis_report.md': reporting_markdown(analysis),
        'monday_arm_summary.csv': arm_csv(arms),
        'monday_paired_summary.csv': pair_csv(primary['paired']),
        'fig_cost_vs_pass.svg': figure('Cached API cost and hidden pass rate',
                                      'Frozen-judge observed yield with shared plans amortized over three seeds',
                                      cost_points, x_label='API USD per assigned attempt', y_label='Hidden pass rate (%)', y_max=100),
        'fig_hardware_sensitivity.svg': figure('Hardware price sensitivity',
                                             'Cached amortized API plus tracked CPU at $1/hour and GPU inference',
                                             hardware_points, x_label='GPU USD per hour', y_label='USD per assigned attempt',
                                             x_max=1.05, connect=True),
    }


def optional_artifact(explicit, default):
    return explicit if explicit is not None else default if default.is_file() else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    templates = commands.add_parser('templates', help='Generate empty reporting tables')
    run = commands.add_parser('analyze', help='Analyze sealed scoring outputs')
    for option in ('report', 'scores', 'manifest'):
        run.add_argument(f'--{option}', type=Path, required=True)
    run.add_argument('--adjudication', type=Path)
    run.add_argument('--scoring-binding', type=Path, help='Override the adjacent scorer-side task/stratum binding')
    run.add_argument('--decisions-seal', type=Path, help='Override the adjacent decisions seal for runtime telemetry')
    run.add_argument('--plan-bindings', type=Path, help='Override the adjacent plan binding for authoring latency')
    for command in (templates, run):
        command.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        inputs = []
        if args.command == 'templates':
            rendered = {'monday_reporting_templates.md': reporting_markdown()}
        else:
            inputs.extend((args.report, args.scores, args.manifest))
            report, scores, manifest = (read_bound_json(path) for path in inputs)
            root = args.manifest.parent
            sibling = args.scores.parent / 'monday_scoring_binding.json'
            if not sibling.is_file():
                sibling = root / 'scoring' / sibling.name
            scoring = optional_artifact(args.scoring_binding, sibling)
            decisions = optional_artifact(args.decisions_seal, root / 'queue' / 'decisions_sealed.json')
            plans = optional_artifact(args.plan_bindings, root / 'plans' / 'monday_plan_bindings.json')
            inputs.extend(path for path in (scoring, decisions, plans, args.adjudication) if path is not None)
            analysis = analyze(report, scores, manifest, decisions_seal=decisions, plan_bindings=plans,
                               scoring_binding=read_bound_json(scoring) if scoring else None,
                               adjudication=read_bound_json(args.adjudication) if args.adjudication else None)
            rendered = outputs(analysis)
        normalized_inputs = {path.resolve() for path in inputs}
        targets = {args.out_dir / name: contents for name, contents in rendered.items()}
        require(not any(path.is_symlink() or path.resolve() in normalized_inputs for path in targets),
                'Output files must not redirect or overwrite an input')
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for path, contents in targets.items():
            path.write_text(contents, encoding='utf-8', newline='\n')
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        parser.exit(2, f'Analysis input or output error: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
