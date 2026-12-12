"""Build run specs for the F3 arms from a states JSON.

States JSON: a list (or ``{"states": [...]}``) of objects with ``task_id``, ``seed``, optional ``plan`` (plan-v1
artifact path; default ``c2_plans.plan_v1_path_for``), optional ``role`` (e.g. ``pphf`` / ``safety`` / ``fresh``) and
optional ``state_id``.  Literal ``--states abc391_d@2109,...`` is accepted too.

    python -m fg.plan_f3 BATCH --states-json STATES.json [--arms F3-verify,F3-blind-gate,F3-example,F3-audit-pass]
        [--study E:\\CSC2108Local\\fg3-study] [--provider api|cache-only|fixed] [--lazy-author]
        [--spec-effort low|medium] [--stress-policy record|trigger] [--out FILE]

Every spec pins the review prompt id + sha256 and (for gated arms) the F3-spec-v1 sha256; the runner refuses a
mismatch.  Specs never contain hidden outcomes: ``role`` is a research label only and is not read by the runner.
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
from . import ledger_fg
from .runner_fg import ARMS, F3_ARMS

STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg3-study')
DEFAULT_ARMS = ('F3-verify', 'F3-blind-gate', 'F3-example', 'F3-audit-pass')


def load_states(path: str | Path | None = None, literal: str | None = None) -> list[dict]:
    states: list[dict] = []
    if path:
        raw = json.loads(Path(path).read_text(encoding='utf-8'))
        raw = raw.get('states', raw) if isinstance(raw, dict) else raw
        for item in raw:
            if isinstance(item, str):
                literal = (literal + ',' if literal else '') + item
                continue
            states.append(dict(item))
    for tok in (literal or '').split(','):
        tok = tok.strip()
        if not tok:
            continue
        sid = tok
        if ':' in tok:
            tok = tok.split(':', 1)[1]
        short, seed = tok.rsplit('@', 1)
        task = short if short.startswith('lcb-atcoder-') else 'lcb-atcoder-' + short
        states.append({'task_id': task, 'seed': int(seed), 'state_id': sid})
    for st in states:
        st['task_id'] = st['task_id'] if st['task_id'].startswith('lcb-atcoder-') else 'lcb-atcoder-' + st['task_id']
        st['seed'] = int(st['seed'])
        st.setdefault('state_id', f"{st['task_id'].replace('lcb-atcoder-', '')}@{st['seed']}")
    return states


def _check_plan(plan_path: Path, task_id: str) -> None:
    raw = json.loads(plan_path.read_text(encoding='utf-8'))
    if raw.get('kind') != 'plan' or raw.get('task_id') != task_id or raw.get('prompt_id') != 'plan-v1':
        raise ValueError(f'{plan_path} is not the plan-v1 artifact of {task_id}')


def build_f3_specs(batch: str, states: list[dict], arms=DEFAULT_ARMS, *, study: str | Path | None = None,
                   provider: str = 'api', lazy_author: bool = True, spec_effort: str = f3_specs.DEFAULT_F3_SPEC_EFFORT,
                   review_effort: str = f3_augment.DEFAULT_F3_EFFORT, stress_policy: str = 'record',
                   spec_dir: str | Path | None = None, cohort: str = 'fg3-f3-v1', verify_plan: bool = True) -> list[dict]:
    study_path = Path(study) if study else STUDY_ROOT
    for arm in arms:
        if arm not in F3_ARMS or arm not in ARMS:
            raise ValueError(f'not an F3 arm: {arm!r}')
    specs = []
    for st in states:
        task, seed = st['task_id'], st['seed']
        plan_path = Path(st['plan']) if st.get('plan') else c2_plans.plan_v1_path_for(study_path, task)
        if verify_plan:
            _check_plan(plan_path, task)
        short = task.replace('lcb-atcoder-', '')
        for arm in arms:
            mode = F3_ARMS[arm]
            pid = f3_augment.MODE_PROMPT[mode]
            rid = f'{batch}-{short}-{arm}-s{seed}'
            cfg = {
                'prompt_id': pid,
                'prompt_sha256': f3_augment.F3_PROMPT_SHA256[pid],
                'stress_policy': stress_policy,
                'max_recheck_notes': 1,
                'judge_time_limit_s': 6.0,
                'provider': {'provider': provider, 'model': f3_augment.DEFAULT_F3_MODEL, 'effort': review_effort,
                             'cache': True, 'allow_new': provider != 'cache-only',
                             'api_model': ledger_fg.PINNED_API_MODEL},
            }
            if f3_augment.MODE_USES_GATE[mode]:
                cfg.update(spec_prompt_id=f3_specs.F3_SPEC_PROMPT_ID,
                           spec_prompt_sha256=f3_specs.SPEC_PROMPT_SHA256[f3_specs.F3_SPEC_PROMPT_ID],
                           lazy_author=bool(lazy_author), spec_effort=spec_effort,
                           max_author_attempts=f3_specs.DEFAULT_MAX_AUTHOR_ATTEMPTS,
                           spec_dir=str(Path(spec_dir) if spec_dir else study_path / 'f3' / 'specs'))
            specs.append({
                'run_id': rid, 'task_id': task, 'arm': arm, 'seed': seed, 'state_id': st.get('state_id'),
                'role': st.get('role'), 'batch': batch, 'study': str(study_path), 'cohort': cohort,
                'plan': str(plan_path), 'plan_sha256': sha256_file(plan_path),
                'output': str(study_path / 'runs' / batch / rid), 'f3': cfg,
            })
    return specs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='Build F3 run specs.')
    ap.add_argument('batch')
    ap.add_argument('--states-json')
    ap.add_argument('--states', help='literal short_task@seed list')
    ap.add_argument('--arms', default=','.join(DEFAULT_ARMS))
    ap.add_argument('--study', default=str(STUDY_ROOT))
    ap.add_argument('--provider', default='api', choices=('api', 'cache-only', 'fixed'))
    ap.add_argument('--no-lazy-author', action='store_true', help='use only pre-authored F3 specs')
    ap.add_argument('--spec-effort', default=f3_specs.DEFAULT_F3_SPEC_EFFORT, choices=('low', 'medium'))
    ap.add_argument('--review-effort', default=f3_augment.DEFAULT_F3_EFFORT, choices=('low', 'medium', 'high'))
    ap.add_argument('--stress-policy', default='record', choices=('record', 'trigger'))
    ap.add_argument('--spec-dir')
    ap.add_argument('--cohort', default='fg3-f3-v1')
    ap.add_argument('--out')
    args = ap.parse_args(argv)
    states = load_states(args.states_json, args.states)
    if not states:
        raise SystemExit('no states')
    specs = build_f3_specs(args.batch, states, [a.strip() for a in args.arms.split(',') if a.strip()],
                           study=args.study, provider=args.provider, lazy_author=not args.no_lazy_author,
                           spec_effort=args.spec_effort, review_effort=args.review_effort,
                           stress_policy=args.stress_policy, spec_dir=args.spec_dir, cohort=args.cohort)
    out = Path(args.out) if args.out else Path(args.study) / 'plans' / f'{args.batch}.specs.json'
    write_json(out, specs)
    print(f'{len(specs)} specs ({len(states)} states x {len(specs) // max(1, len(states))} arms) -> {out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
