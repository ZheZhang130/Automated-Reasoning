"""Build run specs for FG3 Condition G development screens and pilots.

Given a states JSON (task, seed, plan path, role such as ``C-fail`` or ``self-recover``), emits specs for
``G3-replan``, ``G3-defer``, ``G3-refresh``, ``G3-codeonly``, ``G2-replan`` (v1 reference), and ``G2-sham``,
with optional repeated independent frontier draws (``draw_index`` in both ``run_id`` and cache binding key).

Provider ``purpose`` strings are distinct per arm (``fg3-<batch>-<arm>``). The paid-API ledger profile is NOT
hardcoded here; the orchestrator selects it at runtime via ``CSC2108_LEDGER_PROFILE``.

Usage:
    python -m fg.plan_g3 g3dev --states-json E:\\CSC2108Local\\fg3-study\\plans\\g3-dev-states.json \\
        --arms G3-replan,G3-defer,G3-refresh,G3-codeonly,G2-replan,G2-sham \\
        --repeat-states abc394_e@2109,abc398_g@2108 --repeat-draws 3 \\
        --out E:\\CSC2108Local\\fg3-study\\plans\\g3dev.specs.json
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from . import c2_plans, runner_fg

DEFAULT_STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg3-study')
DEFAULT_ARMS = ('G3-replan', 'G3-defer', 'G3-refresh', 'G3-codeonly', 'G2-replan', 'G2-sham')


def normalize_task_id(raw: str) -> str:
    tid = str(raw).strip()
    if not tid:
        raise ValueError('Empty task_id')
    return tid if tid.startswith('lcb-') else ('lcb-atcoder-' + tid)


def short_task_id(task_id: str) -> str:
    return task_id.replace('lcb-atcoder-', '')


def _is_sham_arm(arm: str) -> bool:
    return arm.endswith('-sham') or arm in ('C', 'C+LB', 'C-R0')


def load_states(path: Path | str, *, study: Path | None = None) -> list[dict[str, Any]]:
    """Load states from a list JSON, ``{"states": [...]}``, or role-bucketed cohort JSON."""
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    items: list[dict[str, Any]] = []
    if isinstance(raw, list):
        items = list(raw)
    elif isinstance(raw, dict):
        if isinstance(raw.get('states'), list):
            items = list(raw['states'])
        else:
            role_keys = (
                ('g_fail', 'C-fail'),
                ('c_fail', 'C-fail'),
                ('g_safe', 'self-recover'),
                ('self_recover', 'self-recover'),
                ('c_pass', 'C-pass'),
            )
            for key, default_role in role_keys:
                for entry in (raw.get(key) or []):
                    row = dict(entry)
                    row.setdefault('role', default_role)
                    items.append(row)
    else:
        raise ValueError(f'Unsupported states JSON shape in {path}: {type(raw).__name__}')

    study_root = Path(study or DEFAULT_STUDY)
    normalized: list[dict[str, Any]] = []
    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            raise ValueError(f'State #{idx} must be a dict, got {type(entry).__name__}')
        raw_task = entry.get('task_id') or entry.get('task')
        if not raw_task:
            raise ValueError(f'State #{idx} missing task_id/task: {entry}')
        if 'seed' not in entry:
            raise ValueError(f'State #{idx} missing seed: {entry}')
        task_id = normalize_task_id(raw_task)
        seed = int(entry['seed'])
        short = short_task_id(task_id)
        state_key = f'{short}@{seed}'
        plan_path = entry.get('plan') or entry.get('plan_path')
        if not plan_path:
            plan_path = str(c2_plans.plan_v1_path_for(study_root, task_id))
        draws = entry.get('draws')
        if draws is not None:
            if isinstance(draws, bool) or not isinstance(draws, int) or draws < 1:
                raise ValueError(f'State {state_key} has invalid draws={draws!r}')
        normalized.append({
            'task_id': task_id,
            'short_task_id': short,
            'seed': seed,
            'state_key': state_key,
            'state_id': str(entry.get('state_id') or state_key),
            'plan': str(plan_path),
            'role': str(entry.get('role') or 'unspecified'),
            'draws': draws,
        })
    return normalized


def _matches_state_selector(state: dict[str, Any], selectors: set[str]) -> bool:
    if not selectors:
        return False
    candidates = {
        state['state_key'],
        state['state_id'],
        f"{state['task_id']}@{state['seed']}",
        state['state_id'].split(':')[-1],
    }
    return bool(candidates & selectors)


def build(
    batch: str,
    states: list[dict[str, Any]],
    arms: list[str] | tuple[str, ...] = DEFAULT_ARMS,
    *,
    study: Path | str | None = None,
    cohort: str = 'fg3-g-dev-v1',
    g_provider: str = 'api',
    g_options: dict[str, Any] | None = None,
    draws: int = 1,
    repeat_states: set[str] | list[str] | tuple[str, ...] = (),
    repeat_draws: int | None = None,
    repeat_arms: set[str] | list[str] | tuple[str, ...] | None = None,
    repeat_sham: bool = False,
    always_tag_draw: bool = False,
    roles: set[str] | list[str] | tuple[str, ...] | None = None,
    require_plan_exists: bool = False,
    purpose_prefix: str | None = None,
) -> list[dict[str, Any]]:
    """Build deterministic, resumable run specs for Condition G3 (and G2 reference) batches."""
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 1:
        raise ValueError(f'draws must be a positive int, got {draws!r}')
    if repeat_draws is not None and (isinstance(repeat_draws, bool) or not isinstance(repeat_draws, int) or repeat_draws < 1):
        raise ValueError(f'repeat_draws must be a positive int, got {repeat_draws!r}')

    study_root = Path(study or os.environ.get('CSC2108_STUDY_ROOT') or DEFAULT_STUDY)
    arm_list = list(arms)
    for arm in arm_list:
        if arm not in runner_fg.ARMS:
            raise ValueError(f'Unknown arm {arm!r}')

    repeat_state_set = {s.strip() for s in repeat_states if str(s).strip()}
    repeat_arm_set = {a.strip() for a in repeat_arms if str(a).strip()} if repeat_arms is not None else None
    role_filter = {r.strip() for r in roles if str(r).strip()} if roles is not None else None
    prefix = purpose_prefix or f'fg3-{batch}'
    extra_opts = dict(g_options or {})

    specs: list[dict[str, Any]] = []
    seen_run_ids: set[str] = set()

    for raw_state in states:
        task_id = normalize_task_id(raw_state.get('task_id') or raw_state.get('task'))
        seed = int(raw_state['seed'])
        short = short_task_id(task_id)
        state_key = f'{short}@{seed}'
        role = str(raw_state.get('role') or 'unspecified')
        if role_filter is not None and role not in role_filter:
            continue
        plan_path = str(raw_state.get('plan') or raw_state.get('plan_path') or c2_plans.plan_v1_path_for(study_root, task_id))
        if require_plan_exists and not Path(plan_path).is_file():
            raise FileNotFoundError(f'Missing plan-v1 artifact for {task_id}: {plan_path}')
        state_obj = {
            'task_id': task_id,
            'short_task_id': short,
            'seed': seed,
            'state_key': state_key,
            'state_id': str(raw_state.get('state_id') or state_key),
            'plan': plan_path,
            'role': role,
            'draws': raw_state.get('draws'),
        }
        is_selected_repeat = _matches_state_selector(state_obj, repeat_state_set)

        for arm in arm_list:
            # Determine number of independent draws for this (state, arm)
            if _is_sham_arm(arm) and not repeat_sham:
                n_draws = 1
            else:
                n_draws = draws
                if state_obj['draws'] is not None:
                    n_draws = max(n_draws, int(state_obj['draws']))
                if is_selected_repeat and repeat_draws is not None:
                    if repeat_arm_set is None or arm in repeat_arm_set:
                        n_draws = max(n_draws, repeat_draws)

            for draw_idx in range(1, n_draws + 1):
                tag_draw = always_tag_draw or n_draws > 1
                rid = f'{batch}-{short}-{arm}-s{seed}' + (f'-d{draw_idx}' if tag_draw else '')
                if rid in seen_run_ids:
                    raise ValueError(f'Duplicate run_id generated: {rid!r}')
                seen_run_ids.add(rid)

                spec: dict[str, Any] = {
                    'run_id': rid,
                    'task_id': task_id,
                    'arm': arm,
                    'seed': seed,
                    'draw_index': draw_idx,
                    'role': role,
                    'state_id': state_obj['state_id'],
                    'batch': batch,
                    'study': str(study_root),
                    'cohort': cohort,
                    'plan': plan_path,
                    'output': str(study_root / 'runs' / batch / rid),
                }

                # Arm-distinct provider purpose string; ledger profile left to CSC2108_LEDGER_PROFILE.
                arm_purpose = f'{prefix}-{arm}'

                if arm in runner_fg.G3_ARMS:
                    _, g3_policy = runner_fg.G3_ARMS[arm]
                    prov_cfg = {'provider': g_provider, 'purpose': arm_purpose} | extra_opts
                    spec['g3'] = {
                        'trigger_policy': g3_policy,
                        'draw_index': draw_idx,
                        'provider': prov_cfg,
                    }
                elif arm in runner_fg.G2_C2_ARMS:
                    _, g2_mode, g2_policy = runner_fg.G2_C2_ARMS[arm]
                    if g2_mode is not None:
                        g2_cfg: dict[str, Any] = {'trigger_policy': g2_policy}
                        if g2_mode != 'sham':
                            prov_cfg = {'provider': g_provider, 'purpose': arm_purpose} | extra_opts
                            # G2's frozen binding_key has no draw_index; isolate draw > 1 cache directory cleanly.
                            if draw_idx > 1 and 'cache_dir' not in prov_cfg:
                                prov_cfg['cache_dir'] = str(study_root / 'artifacts' / 'g2' / f'{g_provider}-d{draw_idx}')
                            g2_cfg['provider'] = prov_cfg
                        spec['g2'] = g2_cfg
                elif arm.startswith('G-') and arm != 'G-sham':
                    spec['g'] = {'provider': {'provider': g_provider, 'purpose': arm_purpose} | extra_opts}

                specs.append(spec)

    return specs


def main(argv=None):
    p = argparse.ArgumentParser(description='Emit Condition G3 (+ G2 reference) batch specs from a states JSON.')
    p.add_argument('batch', help='Batch name (used in run_id, output dir, and provider purpose prefix).')
    p.add_argument('--states-json', required=True, help='JSON file listing states (task_id, seed, plan, role).')
    p.add_argument('--arms', default=','.join(DEFAULT_ARMS),
                   help=f'Comma-separated arm list (default: {",".join(DEFAULT_ARMS)}).')
    p.add_argument('--study', default=None, help=f'Study root directory (default: {DEFAULT_STUDY}).')
    p.add_argument('--cohort', default='fg3-g-dev-v1', help='Cohort label stored in each spec.')
    p.add_argument('--g-provider', default='api', help='Frontier provider kind (default: api).')
    p.add_argument('--g-options', default='{}', help='Extra provider JSON options (e.g. effort/timeout).')
    p.add_argument('--draws', type=int, default=1, help='Default independent frontier draws per (state, arm).')
    p.add_argument('--repeat-states', default='', help='Comma-separated state keys/IDs for repeated draws.')
    p.add_argument('--repeat-draws', type=int, default=None, help='Draw count for --repeat-states.')
    p.add_argument('--repeat-arms', default=None, help='Comma-separated arms to repeat on --repeat-states.')
    p.add_argument('--repeat-sham', action='store_true', help='Also repeat deterministic sham/C arms.')
    p.add_argument('--always-tag-draw', action='store_true', help='Always append -d1 to run_id even when draws=1.')
    p.add_argument('--roles', default=None, help='Optional comma-separated role filter (e.g. C-fail,self-recover).')
    p.add_argument('--require-plan-exists', action='store_true', help='Fail if any referenced plan-v1 file is missing.')
    p.add_argument('--purpose-prefix', default=None, help='Override provider purpose prefix (default: fg3-<batch>).')
    p.add_argument('--out', default=None, help='Output specs JSON path (default: <study>/plans/<batch>.specs.json).')
    args = p.parse_args(argv)

    study = Path(args.study or os.environ.get('CSC2108_STUDY_ROOT') or DEFAULT_STUDY)
    states = load_states(args.states_json, study=study)
    arms = [x.strip() for x in args.arms.split(',') if x.strip()]
    repeat_states = [x.strip() for x in args.repeat_states.split(',') if x.strip()]
    repeat_arms = [x.strip() for x in args.repeat_arms.split(',') if x.strip()] if args.repeat_arms else None
    roles = [x.strip() for x in args.roles.split(',') if x.strip()] if args.roles else None

    specs = build(
        args.batch,
        states,
        arms,
        study=study,
        cohort=args.cohort,
        g_provider=args.g_provider,
        g_options=json.loads(args.g_options),
        draws=args.draws,
        repeat_states=repeat_states,
        repeat_draws=args.repeat_draws,
        repeat_arms=repeat_arms,
        repeat_sham=args.repeat_sham,
        always_tag_draw=args.always_tag_draw,
        roles=roles,
        require_plan_exists=args.require_plan_exists,
        purpose_prefix=args.purpose_prefix,
    )

    out = Path(args.out or study / 'plans' / f'{args.batch}.specs.json')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(specs, indent=1), encoding='utf-8')

    by_arm = Counter(s['arm'] for s in specs)
    by_role = Counter(s['role'] for s in specs)
    frontier_max = sum(1 for s in specs if not _is_sham_arm(s['arm']))
    print(f'{out}: {len(specs)} specs (max_frontier_calls={frontier_max})')
    print('  by_arm:', dict(by_arm))
    print('  by_role:', dict(by_role))


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    main()
