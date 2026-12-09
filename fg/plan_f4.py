"""Build run specs for the F4 arms (FG4) from a states JSON.

States JSON: a list (or ``{"states": [...]}``) of objects with ``task_id``, ``seed``, optional ``plan`` (plan-v1
artifact; default ``c2_plans.plan_v1_path_for``), optional ``role`` and ``state_id`` (same format as ``fg.plan_f3``).

    python -m fg.plan_f4 BATCH --states-json STATES.json [--arms F4-tdd,F4-stress] [--study DIR]
        [--no-lazy-author] [--out FILE]
    python -m fg.plan_f4 BATCH-ESC --states-json STATES.json --escalation-from DIR\\OF\\F4-tdd\\BATCH
        [--provider api|cache-only|fixed] [--out FILE]

``F4-tdd-esc`` is identical to ``F4-tdd`` up to its escalation point, so it is only built with
``--escalation-from <F4-tdd batch dir>``: a state gets an ``F4-tdd-esc`` spec only when its ``F4-tdd`` record
(``result.json`` -> ``f4.escalation_point.reached``) shows that the point was reached (deterministic fork).
Every spec pins the plan artifact, F3-spec-v1 and F4 feedback-template SHA-256 digests. Escalation specs also pin
F3-review-v1 and the source public-check trajectory through the escalation point. Specs never contain hidden outcomes.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from guided_agent.common import sha256_file, write_json

from . import c2_plans
from . import f3_augment
from . import f3_specs
from . import f4_tdd
from . import ledger_fg
from .plan_f3 import _check_plan, load_states
from .f4_tdd import F4_ARMS

STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg3-study')
DEFAULT_ARMS = ('F4-tdd', 'F4-stress')
ESC_ARM = 'F4-tdd-esc'


def _state_key(state: dict) -> tuple[str, int, str]:
    task, seed = state['task_id'], int(state['seed'])
    return task, seed, state.get('state_id') or f"{task.removeprefix('lcb-atcoder-')}@{seed}"


def escalation_states(batch_dir: str | Path) -> dict[tuple[str, int, str], dict]:
    """Index completed F4-tdd runs with an escalation point by their exact state."""
    batch_dir = Path(batch_dir)
    if not batch_dir.is_dir():
        raise ValueError(f'F4-tdd batch directory does not exist: {batch_dir}')
    out = {}
    for rp in sorted(batch_dir.glob('*/result.json')):
        if '.incomplete-' in rp.parent.name:
            continue
        rec = json.loads(rp.read_text(encoding='utf-8'))
        if rec.get('arm') != 'F4-tdd' or rec.get('setup_error') or rec.get('exit_status') == 'infra_error':
            continue
        f4 = rec.get('f4') or {}
        point = f4.get('escalation_point') or {}
        if point.get('reached') and isinstance(point.get('action'), int) and point.get('candidate_sha256'):
            key = _state_key(rec)
            if key in out:
                raise ValueError(f'multiple F4-tdd escalation points for state {key}')
            out[key] = dict(point, source_run_id=rec.get('run_id'), source_batch=rec.get('batch') or batch_dir.name,
                            cohort=rec.get('cohort'),
                            plan_sha256=(rec.get('plan_provenance') or {}).get('artifact_sha256'))
            if 'checks' in f4:
                out[key]['check_prefix'] = f4_tdd.check_trajectory(
                    [check for check in f4['checks'] if check['action'] <= point['action']])
    return out


def build_f4_specs(batch: str, states: list[dict], arms=DEFAULT_ARMS, *, study: str | Path | None = None,
                   lazy_author: bool = True, spec_effort: str = f3_specs.DEFAULT_F3_SPEC_EFFORT,
                   provider: str = 'api', review_effort: str = f3_augment.DEFAULT_F3_EFFORT,
                   spec_dir: str | Path | None = None, cohort: str = 'fg4-f4-v1', verify_plan: bool = True,
                   escalation_from: str | Path | None = None) -> list[dict]:
    study_path = Path(study) if study else STUDY_ROOT
    arms = tuple(arms)
    for arm in arms:
        if arm not in F4_ARMS:
            raise ValueError(f'not an F4 arm: {arm!r}')
    if ESC_ARM in arms and escalation_from is None:
        raise ValueError('F4-tdd-esc forks from F4-tdd: pass --escalation-from <F4-tdd batch dir>')
    if escalation_from is not None and arms != (ESC_ARM,):
        raise ValueError('--escalation-from builds F4-tdd-esc specs only')
    esc = escalation_states(escalation_from) if escalation_from is not None else None
    specs = []
    run_ids = set()
    for st in states:
        task, seed, state_id = _state_key(st)
        fork = esc.get((task, seed, state_id)) if esc is not None else None
        if esc is not None and fork is None:
            continue
        plan_path = Path(st['plan']) if st.get('plan') else c2_plans.plan_v1_path_for(study_path, task)
        if verify_plan:
            _check_plan(plan_path, task)
        plan_sha = sha256_file(plan_path)
        if fork and fork.get('plan_sha256') not in (None, plan_sha):
            raise ValueError(f'fork plan differs from the source F4-tdd plan for {state_id}')
        short = task.replace('lcb-atcoder-', '')
        for arm in arms:
            rid = f'{batch}-{short}-{arm}-s{seed}'
            if rid in run_ids:
                raise ValueError(f'duplicate F4 run ID {rid} for state {state_id}')
            run_ids.add(rid)
            cfg = {
                'spec_prompt_id': f3_specs.F3_SPEC_PROMPT_ID,
                'spec_prompt_sha256': f3_specs.SPEC_PROMPT_SHA256[f3_specs.F3_SPEC_PROMPT_ID],
                'templates_sha256': f4_tdd.TEMPLATES_SHA256,
                'lazy_author': bool(lazy_author), 'spec_effort': spec_effort,
                'max_author_attempts': f3_specs.DEFAULT_MAX_AUTHOR_ATTEMPTS,
                'spec_dir': str(Path(spec_dir) if spec_dir else study_path / 'f3' / 'specs'),
                'judge_time_limit_s': 6.0, 'max_reports': f4_tdd.MAX_SPEC_REPORTS,
            }
            if arm == ESC_ARM:
                cfg.update(prompt_id=f4_tdd.ESC_PROMPT_ID,
                           prompt_sha256=f3_augment.F3_PROMPT_SHA256[f4_tdd.ESC_PROMPT_ID],
                           provider={'provider': provider, 'model': f3_augment.DEFAULT_F3_MODEL,
                                     'effort': review_effort, 'cache': True, 'allow_new': provider != 'cache-only',
                                     'api_model': ledger_fg.PINNED_API_MODEL})
            spec = {
                'run_id': rid, 'task_id': task, 'arm': arm, 'seed': seed, 'state_id': state_id,
                'role': st.get('role'), 'batch': batch, 'study': str(study_path),
                'cohort': (fork or {}).get('cohort') or st.get('cohort') or cohort,
                'plan': str(plan_path), 'plan_sha256': plan_sha,
                'output': str(study_path / 'runs' / batch / rid), 'f4': cfg,
            }
            if st.get('batch'):
                spec['source_batch'] = st['batch']
            if fork:
                spec['fork_of'] = fork
            specs.append(spec)
    return specs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='Build F4 run specs.')
    ap.add_argument('batch')
    ap.add_argument('--states-json')
    ap.add_argument('--states', help='literal short_task@seed list')
    ap.add_argument('--arms')
    ap.add_argument('--study', default=str(STUDY_ROOT))
    ap.add_argument('--no-lazy-author', action='store_true', help='use only pre-authored F3 specs')
    ap.add_argument('--spec-effort', default=f3_specs.DEFAULT_F3_SPEC_EFFORT, choices=('low', 'medium'))
    ap.add_argument('--provider', default='api', choices=('api', 'cache-only', 'fixed'))
    ap.add_argument('--review-effort', default=f3_augment.DEFAULT_F3_EFFORT, choices=('low', 'medium', 'high'))
    ap.add_argument('--escalation-from', help='F4-tdd batch dir: emit F4-tdd-esc only for states that reached it')
    ap.add_argument('--spec-dir')
    ap.add_argument('--cohort', help='cohort label for states without one')
    ap.add_argument('--out')
    args = ap.parse_args(argv)
    states = load_states(args.states_json, args.states)
    if not states:
        raise SystemExit('no states')
    arms = [a.strip() for a in args.arms.split(',') if a.strip()] if args.arms else (
        [ESC_ARM] if args.escalation_from else list(DEFAULT_ARMS))
    document = json.loads(Path(args.states_json).read_text(encoding='utf-8')) if args.states_json else None
    source_cohort = document.get('cohort') if isinstance(document, dict) else None
    source_batch = document.get('batch') if isinstance(document, dict) else None
    if source_batch:
        for state in states:
            state.setdefault('batch', source_batch)
    specs = build_f4_specs(args.batch, states, arms, study=args.study, lazy_author=not args.no_lazy_author,
                           spec_effort=args.spec_effort, provider=args.provider, review_effort=args.review_effort,
                           spec_dir=args.spec_dir, cohort=source_cohort or args.cohort or 'fg4-f4-v1',
                           escalation_from=args.escalation_from)
    out = Path(args.out) if args.out else Path(args.study) / 'plans' / f'{args.batch}.specs.json'
    write_json(out, specs)
    print(f'{len(specs)} specs ({len(states)} states considered, arms {arms}) -> {out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
