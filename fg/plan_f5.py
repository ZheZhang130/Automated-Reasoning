"""Build paired FG5 run specs and carry-forward records from a cohort."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from guided_agent.common import read_json, write_json

from . import f5_plan
from .plan_f3 import build_f3_specs


def _short(task_id):
    return task_id.removeprefix('lcb-atcoder-')


def c_run_cohort(cohort, c_specs):
    """Attach the registered C specs to a cohort without inspecting run outcomes."""
    by_task = {}
    for spec in c_specs:
        if spec['arm'] != 'C':
            raise ValueError('the baseline spec list must contain only C')
        tid, seed = f5_plan.normalize_task_id(spec['task_id']), str(int(spec['seed']))
        row = by_task.setdefault(tid, {'plan': spec['plan'], 'c_runs': {}})
        if spec['plan'] != row['plan'] or seed in row['c_runs']:
            raise ValueError(f'inconsistent baseline specs for {tid}@{seed}')
        row['c_runs'][seed] = {'batch': spec['batch'], 'run_id': spec['run_id']}
    tasks = []
    for row in cohort['tasks']:
        baseline = by_task[f5_plan.normalize_task_id(row['task_id'])]
        seeds = row.get('seeds', cohort.get('seeds'))
        if set(map(str, seeds)) != set(baseline['c_runs']):
            raise ValueError(f'baseline seeds do not match cohort for {row["task_id"]}')
        tasks.append(row | baseline | {'seeds': seeds})
    return cohort | {'tasks': tasks}


def build_f5_specs(batch, cohort, arms=f5_plan.F5_ARMS, *, study=f5_plan.STUDY_ROOT, integrated=()):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', batch):
        raise ValueError('batch must be a single run directory name')
    arms = tuple(arms)
    if set(arms) - set(f5_plan.F5_ARMS) or len(arms) != len(set(arms)):
        raise ValueError('choose distinct review arms; select integrated states separately')
    arms = tuple(arm for arm in f5_plan.F5_ARMS if arm in arms)
    study = Path(study)
    integrated = set(integrated)
    specs, carry, states = [], [], set()
    for row in cohort['tasks']:
        task = f5_plan.PlanReview(row['task_id'], study=study, plan_path=row['plan'])
        task_id = task.task_id
        short = _short(task_id)
        artifacts = {}
        for seed in map(int, row['seeds']):
            state = f'{short}@{seed}'
            if state in states:
                raise ValueError(f'duplicate cohort state {state}')
            states.add(state)
            state_arms = arms + ((f5_plan.INTEGRATED_ARM,) if state in integrated else ())
            planned = {}
            for arm in state_arms:
                review_arm = 'F5-exec' if arm == f5_plan.INTEGRATED_ARM else arm
                if review_arm not in artifacts:
                    path = f5_plan.review_path(study, task_id, review_arm)
                    record, digest = task._load_review(review_arm)
                    artifacts[review_arm] = path, digest, record
                path, digest, record = artifacts[review_arm]
                status, delivered = record['status'], record['delivered_plan_text']
                if arm == f5_plan.INTEGRATED_ARM and delivered == task.plan:
                    raise ValueError(f'integrated state {state} requires a changed F5-exec plan')
                matched = row['c_runs'][str(seed)] if delivered == task.plan else planned.get(delivered)
                if arm != f5_plan.INTEGRATED_ARM and matched is not None:
                    carry.append({'task_id': task_id, 'seed': seed, 'arm': arm, 'status': status,
                                  'carried_from': {'batch': matched['batch'], 'run_id': matched['run_id']}})
                    continue
                run_id = f'{batch}-{short}-{arm}-s{seed}'
                label = cohort.get('cohort') or 'fg5-v1'
                spec = {'run_id': run_id, 'task_id': task_id, 'arm': arm, 'seed': seed, 'state_id': state,
                        'batch': batch, 'study': str(study), 'cohort': label, 'plan': str(task.plan_path),
                        'f5_review': str(path), 'f5_review_sha256': digest,
                        'output': str(study / 'runs' / batch / run_id)}
                if arm == f5_plan.INTEGRATED_ARM:
                    f3, = build_f3_specs(batch, [spec], arms=('F3-verify',), study=study, stress_policy='trigger',
                                         cohort=label, verify_plan=False)
                    spec['f3'] = f3['f3']
                else:
                    planned[delivered] = {'batch': batch, 'run_id': run_id}
                specs.append(spec)
    unknown = integrated - states
    if unknown:
        raise ValueError(f'integrated states absent from cohort: {", ".join(sorted(unknown))}')
    return specs, carry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch')
    parser.add_argument('--cohort', type=Path, required=True)
    parser.add_argument('--c-batch', help='registered C batch for a validation cohort without inline C runs')
    parser.add_argument('--arms', nargs='*', choices=f5_plan.F5_ARMS, default=f5_plan.F5_ARMS)
    parser.add_argument('--integrated', nargs='+', metavar='TASK@SEED', default=())
    parser.add_argument('--study', type=Path, default=f5_plan.STUDY_ROOT)
    parser.add_argument('--out', type=Path, help='output filename prefix')
    args = parser.parse_args(argv)
    integrated = []
    for state in args.integrated:
        task, sep, seed = state.rpartition('@')
        if not sep or not seed.isdecimal():
            parser.error('--integrated requires explicit TASK@SEED states')
        integrated.append(f'{_short(f5_plan.normalize_task_id(task))}@{int(seed)}')
    cohort = read_json(args.cohort)
    if args.c_batch:
        cohort = c_run_cohort(cohort, read_json(args.study / 'plans' / f'{args.c_batch}.specs.json'))
    specs, carry = build_f5_specs(args.batch, cohort, args.arms, study=args.study, integrated=integrated)
    out = args.out or args.study / 'plans' / args.batch
    write_json(f'{out}.specs.json', specs)
    write_json(f'{out}.carry.json', carry)
    print(f'{len(specs)} run specs and {len(carry)} carry-forward records written to {out}.*.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
