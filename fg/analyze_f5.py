"""Summarize FG5 decisions, paired outcomes, telemetry and authoring costs."""

from __future__ import annotations

import argparse
import itertools
import random
import re
from pathlib import Path

from guided_agent.common import read_json, sha256_file, sha256_text, write_json

from . import f5_plan, plan_f5

ARMS = ('C', *f5_plan.F5_ARMS)
COMPARISONS = [('C-refined', 'C'), ('F5-spec', 'C'), ('F5-exec', 'C'),
               ('F5-spec', 'C-refined'), ('F5-exec', 'C-refined'), ('F5-exec', 'F5-spec')]


def _read(path):
    return read_json(path) if path.is_file() else None


def _run(study, batch, run_id, *, task_id, seed, arm, sealed):
    root = study / 'runs' / batch
    result = _read(root / run_id / 'result.json')
    evaluated = None if sealed or result is None else _read(root / 'eval' / f'{run_id}.json')
    run = {'batch': batch, 'run_id': run_id, 'status': 'unscored'}
    if result is None:
        return run
    for field, expected in (('run_id', run_id), ('task_id', task_id), ('seed', seed), ('arm', arm)):
        if field in result and result[field] != expected:
            raise ValueError(f'run {field} mismatch for {run_id}')
    exit_status = result.get('exit_status')
    if evaluated:
        for field in ('run_id', 'task_id', 'seed', 'arm', 'submission_sha256'):
            if field in result and field in evaluated and result[field] != evaluated[field]:
                raise ValueError(f'evaluation {field} mismatch for {run_id}')
    if exit_status in ('infra_error', 'infrastructure_error'):
        run['status'] = 'infra_error'
    elif evaluated:
        run['status'] = evaluated['status']
    trace = result.get('public_trace')
    first_pass = next((step.get('action') for step in trace or [] if step.get('status') == 'pass'), None)
    public_pass = result.get('public_pass') if trace is None else any(step.get('status') == 'pass' for step in trace)
    reasons = (result.get('inference') or {}).get('done_reasons')
    return run | {'exit_status': exit_status, 'n_actions': result.get('n_actions'),
                  'submission_present': bool(result['submission_sha256']) if 'submission_sha256' in result else None,
                  'public_pass': public_pass, 'first_public_pass_action': first_pass,
                  'length_truncations': reasons.count('length') if isinstance(reasons, list) else None,
                  'local_coding_seconds': result.get('local_coding_seconds_net', result.get('local_coding_seconds')),
                  'wall_seconds': result.get('wall_seconds'), 'origin_arm': result.get('arm'),
                  'review_sha256': (result.get('plan_provenance') or {}).get('f5_review_sha256')}


def _request_cost(task_id, attempts, ledger):
    calls = []
    for attempt in attempts:
        if attempt.get('refused_before_send') or attempt.get('status') == 'inherited':
            continue
        request_id = attempt.get('request_id')
        call_id = attempt.get('f5_call_id')
        matching = [row for row in ledger if row.get('task_id') == task_id and (
            (request_id and row.get('request_id') == request_id)
            or (call_id and row.get('f5_call_id') == call_id))]
        if not matching and attempt.get('status') == 'api_error' and attempt.get('at') and not call_id:
            # Frozen F3 failure artifacts lack request IDs. Accept only a unique matching reservation.
            matching = [row for row in ledger if row.get('task_id') == task_id and row.get('kind') == 'f3-spec'
                        and row.get('messages_sha256') == attempt.get('messages_sha256')
                        and row.get('attempt') == attempt['attempt'] and row.get('reserved_utc', '~') <= attempt['at']
                        and row.get('state') != 'completed']
        if len(matching) == 1:
            row, = matching
            calls.append({'request_id': row.get('request_id'), 'f5_call_id': row.get('f5_call_id'),
                          'state': row.get('state'), 'standard_usd': row.get('cost_usd_standard'),
                          'reserved_usd': row.get('bound_usd_conservative'), 'source': 'ledger'})
        elif request_id or call_id or attempt.get('status') == 'api_error' or attempt.get('cost_usd') is not None:
            fallback = attempt.get('cost_usd') if attempt.get('status') != 'api_error' else None
            calls.append({'request_id': request_id, 'f5_call_id': call_id, 'state': 'unmatched',
                          'standard_usd': fallback, 'reserved_usd': None, 'source': 'artifact'})
    return calls


def _plan_row(task_id, arm, review, plan_words):
    delivered_words = len(review['delivered_plan_text'].split()) if review else None
    return {'task_id': task_id, 'arm': arm, 'verdict': review.get('verdict'),
            'status': review.get('status', 'missing'), 'words': delivered_words,
            'revised_words': review.get('revised_words'),
            'delta': delivered_words - plan_words if delivered_words is not None else None,
            'findings_count': len(re.findall(r'^\s*\d+[.)]\s', review.get('findings') or '', re.M)),
            'check_label': review.get('check_label'), 'discrepancy_label': review.get('discrepancy_label'),
            'reproduced': review.get('reproduced'), 'inherited_from': review.get('inherited_from')}


def _paired(cells, arm, baseline):
    per_task = {}
    for cell in cells:
        row = per_task.setdefault(cell['task_id'], {'rescue': 0, 'regression': 0, 'net': 0, 'pairs': 0})
        new, old = (cell['arms'][name]['status'] for name in (arm, baseline))
        if any(value in ('unscored', 'infra_error', 'infrastructure_error', 'error', None) for value in (new, old)):
            continue
        rescue = int(new == 'pass' and old != 'pass')
        regression = int(new != 'pass' and old == 'pass')
        row['rescue'] += rescue
        row['regression'] += regression
        row['net'] += rescue - regression
        row['pairs'] += 1
    totals = {key: sum(row[key] for row in per_task.values()) for key in ('rescue', 'regression', 'net', 'pairs')}
    deltas = [row['net'] for row in per_task.values() if row['pairs']]
    if deltas:
        signs = itertools.product((-1, 1), repeat=len(deltas))
        p = sum(abs(sum(s * d for s, d in zip(draw, deltas))) >= abs(totals['net']) for draw in signs) / 2**len(deltas)
        rng = random.Random(2108)
        boot = sorted(sum(rng.choices(deltas, k=len(deltas))) for _ in range(2000))
        totals |= {'task_sign_flip_p': p, 'task_bootstrap_net_95': [boot[50], boot[1949]]}
    return {'arm': arm, 'baseline': baseline, **totals, 'per_task': per_task}


def _totals(cells, arm, costs):
    runs = [cell['arms'][arm] for cell in cells]
    passes = sum(run['status'] == 'pass' for run in runs)
    cold = sum(sum(call['standard_usd'] or 0 for call in costs[cell['task_id']][arm]) for cell in cells)
    attempts = [call for task in costs.values() for call in task[arm]]
    unknown = sum(call['standard_usd'] is None for call in attempts)
    unique_usd = sum(call['standard_usd'] or 0 for call in attempts)
    scored = sum(run['status'] not in ('unscored', 'infra_error', 'infrastructure_error', 'error', None) for run in runs)
    return {'passes': passes, 'scored': scored, 'cells': len(runs), 'known_cold_usd': round(cold, 6),
            'known_usd_per_attempt': round(cold / len(runs), 6) if runs else None,
            'known_usd_per_hidden_pass': round(cold / passes, 6) if passes and scored == len(runs) else None,
            'known_usd_per_attempt_amortized_3': round(unique_usd / (3 * len(costs)), 6) if costs else None,
            'matched_ledger_calls': sum(call['source'] == 'ledger' for call in attempts),
            'unknown_standard_costs': unknown,
            'reserved_usd': round(sum(call['reserved_usd'] or 0 for call in attempts), 6),
            'zero_action': sum(run.get('n_actions') == 0 for run in runs),
            'missing_submissions': sum(run.get('submission_present') is False for run in runs),
            'public_pass': sum(run.get('public_pass') is True for run in runs),
            'public_pass_hidden_fail': sum(run.get('public_pass') is True and run['status'] not in (
                'pass', 'unscored', 'infra_error', 'infrastructure_error', 'error', None) for run in runs),
            'length_truncations': sum(run.get('length_truncations') or 0 for run in runs),
            'local_coding_minutes': round(sum(run.get('local_coding_seconds') or 0 for run in runs) / 60, 3),
            'runner_wall_minutes': round(sum(run.get('wall_seconds') or 0 for run in runs) / 60, 3),
            'unscored': sum(run['status'] == 'unscored' for run in runs),
            'infra': sum(run['status'] in ('infra_error', 'infrastructure_error', 'error') for run in runs)}


def analyze(cohort, *, study, batches, ledger, f3=None, sealed=False):
    """Resolve each delivered text to its matched baseline or one of the supplied run batches."""
    study = Path(study)
    cells, plans, costs = [], [], {}
    for row in cohort['tasks']:
        task_id = f5_plan.normalize_task_id(row['task_id'])
        short = plan_f5._short(task_id)
        plan = read_json(row['plan'])
        if plan['task_id'] != task_id or plan['kind'] != 'plan' or plan['prompt_id'] != 'plan-v1':
            raise ValueError(f'invalid plan-v1 artifact for {task_id}')
        text, plan_digest = plan['text'], sha256_file(row['plan'])
        statement_digest = plan['statement_sha256']
        plan_attempt = plan | {key: value for key, value in (plan.get('generation') or {}).items()
                               if plan.get(key) is None}
        reviews, review_hashes = {}, {}
        for arm in f5_plan.F5_ARMS:
            path = f5_plan.review_path(study, task_id, arm)
            record = _read(path)
            if record:
                if (record.get('task_id') != task_id or record.get('arm') != arm
                        or record.get('schema') != f5_plan.REVIEW_SCHEMA or record.get('plan_v1_sha256') != plan_digest
                        or record.get('statement_sha256') != statement_digest
                        or record.get('plan_v1_text_sha256') != sha256_text(text)
                        or record.get('delivered_plan_sha256') != sha256_text(record['delivered_plan_text'])):
                    raise ValueError(f'invalid review binding at {path}')
                if record['status'] == 'inherited':
                    parent = record['inherited_arm']
                    if (record['inherited_from'] != review_hashes.get(parent)
                            or record['delivered_plan_text'] != reviews.get(parent, {}).get('delivered_plan_text')):
                        raise ValueError(f'invalid inherited decision at {path}')
                review_hashes[arm] = sha256_file(path)
            reviews[arm] = record or {}
            plans.append(_plan_row(task_id, arm, reviews[arm], len(text.split())))

        spec_dir = study / 'f3' / 'specs' / 'bundles'
        spec_paths = sorted(spec_dir.glob(f'{task_id}.f3.fail*.json')) + [spec_dir / f'{task_id}.f3.bundle.json']
        spec_attempts = [record for path in spec_paths if (record := _read(path))]
        model = _read(f5_plan.artifact_dir(study, task_id) / 'model.json') or {}
        arm_costs = {'C': _request_cost(task_id, [plan_attempt], ledger)}
        for arm, review in reviews.items():
            arm_costs[arm] = list(arm_costs['C'])
            if arm != 'C-refined' and review:
                arm_costs[arm] += _request_cost(task_id, spec_attempts, ledger)
            if arm == 'F5-exec' and model:
                arm_costs[arm] += _request_cost(task_id, [*model.get('prior_attempts', []), model], ledger)
            if review:
                arm_costs[arm] += _request_cost(task_id, [*review.get('prior_attempts', []), review], ledger)
                if review['status'] == 'inherited':
                    parent = review['inherited_arm']
                    parent_review = reviews[parent]
                    inherited_calls = [*parent_review.get('prior_attempts', []), parent_review]
                    if parent_review.get('inherited_arm') == 'C-refined':
                        control = reviews['C-refined']
                        inherited_calls += [*control.get('prior_attempts', []), control]
                    arm_costs[arm] += _request_cost(task_id, inherited_calls, ledger)
        costs[task_id] = arm_costs

        for seed in map(int, row['seeds']):
            match = row['c_runs'][str(seed)]
            baseline = _run(study, match['batch'], match['run_id'], task_id=task_id, seed=seed, arm='C', sealed=sealed)
            runs = {'C': baseline}
            by_text = {text: [baseline]}
            for arm, review in reviews.items():
                batch = batches.get(arm)
                delivered = review.get('delivered_plan_text')
                if batch is None or delivered in (None, text):
                    continue
                run = _run(study, batch, f'{batch}-{short}-{arm}-s{seed}',
                           task_id=task_id, seed=seed, arm=arm, sealed=sealed)
                if (run.get('exit_status') and run['status'] not in ('infra_error', 'infrastructure_error')
                        and run.get('review_sha256') != review_hashes[arm]):
                    raise ValueError(f'run review binding mismatch for {run["run_id"]}')
                by_text.setdefault(delivered, []).append(run)
            for arm, review in reviews.items():
                choices = by_text.get(review.get('delivered_plan_text'), [])
                chosen = next((run for run in choices if run['status'] not in ('unscored', 'infra_error',
                                                                               'infrastructure_error', 'error')), None)
                if chosen is None:
                    chosen = next((run for run in choices if run.get('exit_status')), None)
                runs[arm] = (chosen or {'status': 'unscored'}) | {'decision_status': review.get('status', 'missing')}
            state = f'{short}@{seed}'
            if f3 is not None:
                runs['F3-A4'] = {'status': f3.get(state, 'unscored') if not sealed else 'unscored'}
            cells.append({'task_id': task_id, 'state': state, 'seed': seed, 'stratum': row.get('stratum'), 'arms': runs})
    comparisons = COMPARISONS + ([('F3-A4', 'C'), ('F5-spec', 'F3-A4'), ('F5-exec', 'F3-A4')] if f3 is not None else [])
    return {'sealed': sealed, 'cells': cells, 'plans': plans,
            'paired': [_paired(cells, arm, baseline) for arm, baseline in comparisons],
            'costs_by_task': costs, 'totals': {arm: _totals(cells, arm, costs) for arm in ARMS}}


def markdown(report):
    lines = ['# FG5 analysis', '', '## Outcomes by cell', '', '| State | Stratum | C | R | T | X | F3-A4 |',
             '|---|---|---|---|---|---|---|']
    for cell in report['cells']:
        statuses = [cell['arms'].get(arm, {}).get('status', '—') for arm in (*ARMS, 'F3-A4')]
        lines.append('| ' + ' | '.join([cell['state'], cell['stratum'] or '—', *statuses]) + ' |')
    lines += ['', '## Paired results', '', '| Arm | Baseline | Scored pairs | Rescues | Regressions | Net |',
              '|---|---|---:|---:|---:|---:|']
    for comparison in report['paired']:
        keys = ('arm', 'baseline', 'pairs', 'rescue', 'regression', 'net')
        lines.append('| ' + ' | '.join(str(comparison[k]) for k in keys) + ' |')
    lines += ['', '## Paired results by task', '', '| Task | Arm | Baseline | Pairs | Rescues | Regressions | Net |',
              '|---|---|---|---:|---:|---:|---:|']
    for comparison in report['paired']:
        for task_id, row in comparison['per_task'].items():
            values = [task_id, comparison['arm'], comparison['baseline'], *(row[k] for k in ('pairs', 'rescue', 'regression', 'net'))]
            lines.append('| ' + ' | '.join(map(str, values)) + ' |')
    lines += ['', '## Plan decisions', '', '| Task | Arm | Verdict | Status | Delivered words | Delta | Findings | Discrepancy | Parent SHA-256 |',
              '|---|---|---|---|---:|---:|---:|---|---|']
    for row in report['plans']:
        keys = ('task_id', 'arm', 'verdict', 'status', 'words', 'delta', 'findings_count', 'discrepancy_label', 'inherited_from')
        lines.append('| ' + ' | '.join(str(row[k]) if row[k] is not None else '—' for k in keys) + ' |')
    lines += ['', '## Local telemetry and authoring costs', '',
              '| Arm | Zero actions | Missing submission | Public pass | Public pass / hidden fail | Length truncations | Coding min | Known cold USD/attempt | Known cold USD/pass | Unknown costs |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for arm, row in report['totals'].items():
        keys = ('zero_action', 'missing_submissions', 'public_pass', 'public_pass_hidden_fail', 'length_truncations',
                'local_coding_minutes', 'known_usd_per_attempt', 'known_usd_per_hidden_pass', 'unknown_standard_costs')
        lines.append('| ' + ' | '.join([arm, *(str(row[k]) if row[k] is not None else '—' for k in keys)]) + ' |')
    return '\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cohort', type=Path, required=True)
    parser.add_argument('--study', type=Path, default=f5_plan.STUDY_ROOT)
    parser.add_argument('--batch', action='append', default=[], metavar='ARM=BATCH')
    parser.add_argument('--f3', type=Path, help='optional F3-A4 TASK@SEED to status JSON')
    parser.add_argument('--sealed', action='store_true', help='skip all hidden outcome reads')
    parser.add_argument('--ledger', type=Path, help='defaults to the read-only fg3 ledger under --study')
    parser.add_argument('--out', type=Path, required=True, help='output filename prefix for JSON and Markdown')
    args = parser.parse_args(argv)
    batches = {}
    for arg in args.batch:
        arm, sep, batch = arg.partition('=')
        if not sep or arm not in ARMS or arm in batches or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', batch):
            parser.error('--batch requires a distinct ARM=BATCH pair with a simple batch name')
        batches[arm] = batch
    cohort = read_json(args.cohort)
    if 'C' in batches:
        cohort = plan_f5.c_run_cohort(cohort, read_json(args.study / 'plans' / f'{batches["C"]}.specs.json'))
    f3 = read_json(args.f3) if args.f3 and not args.sealed else None
    ledger = read_json(args.ledger or args.study / 'api-ledger-fg3.json')['requests']
    report = analyze(cohort, study=args.study, batches=batches, ledger=ledger, f3=f3, sealed=args.sealed)
    write_json(f'{args.out}.json', report)
    Path(f'{args.out}.md').write_text(markdown(report), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
