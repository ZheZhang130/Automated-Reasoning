"""Build run specs for FG2 G2 / C2 / C2+G2 batches:

    python -m fg.plan_g2 BATCH --states ID[,ID] --arms ARM[,ARM] [--g-provider api] [--c2-dir DIR] [--out FILE]
    python -m fg.plan_g2 BATCH --pilot --seeds 2108[,2109] --arms ARM[,ARM]

Supports all arms in ``fg.runner_fg.G2_C2_ARMS`` (G2-replan, G2-refresh, G2-diagnosis, G2-sham, G2-defer-replan,
G2-defer-sham, G2x-replan, C2-refined, C2-direct, and C2-*+G2-* combinations) as well as paired ``C``.
"""
import argparse
import json
import os
from pathlib import Path

from . import c2_plans, runner_fg

DEFAULT_STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')


def _cohort_states(study):
    path = Path(study) / 'plans' / 'cohort-v1.json'
    if not path.is_file():
        return {}
    sel = json.loads(path.read_text(encoding='utf-8'))
    out = {}
    for key in ('g_fail', 'g_safe', 'g_fail_reserve', 'f_fail', 'f_safe'):
        for s in sel.get(key) or []:
            out[s['state_id']] = s
    return out


def parse_state_id(sid, cohort_map):
    if sid in cohort_map:
        s = cohort_map[sid]
        return s['task_id'], int(s['seed'])
    body = sid.split(':')[-1]
    short, seed_s = body.split('@')
    task_id = short if short.startswith('lcb-') else ('lcb-atcoder-' + short)
    return task_id, int(seed_s)


def pilot_state_ids(study, seeds):
    pilot = json.loads((Path(study) / 'plans' / 'pilot-cohort.json').read_text(encoding='utf-8'))
    out = []
    for t in pilot['tasks']:
        short = t['task_id'].replace('lcb-atcoder-', '')
        for seed in seeds:
            out.append(f'pilot:{short}@{int(seed)}')
    return out


def build(batch, state_ids, arms, *, study=None, cohort='fg2-dev-v1', g_provider='api', c2_dir=None,
          g_options=None, require_c2_exists=False):
    study = Path(study or os.environ.get('CSC2108_STUDY_ROOT') or DEFAULT_STUDY)
    c2_dir = Path(c2_dir or study / 'artifacts' / 'c2' / 'api')
    cohort_map = _cohort_states(study)
    specs = []
    for arm in arms:
        if arm not in runner_fg.ARMS:
            raise ValueError(f'Unknown arm {arm!r}')
    for sid in state_ids:
        task_id, seed = parse_state_id(sid, cohort_map)
        short = task_id.replace('lcb-atcoder-', '')
        for arm in arms:
            rid = f'{batch}-{short}-{arm}-s{seed}'
            c2_mode, g2_mode, g2_policy = runner_fg.G2_C2_ARMS.get(arm, (None, None, None))
            spec = {
                'run_id': rid,
                'task_id': task_id,
                'arm': arm,
                'seed': seed,
                'state_id': sid,
                'batch': batch,
                'study': str(study),
                'cohort': cohort,
                'output': str(study / 'runs' / batch / rid),
            }
            if c2_mode != 'direct':
                spec['plan'] = str(study / 'guidance' / 'final-plans' / f'{task_id}.plan-v1.api.json')
            if c2_mode is not None:
                c2_path = c2_plans.artifact_path(c2_dir, task_id, c2_mode)
                if require_c2_exists and not c2_path.is_file():
                    raise FileNotFoundError(f'Missing C2 artifact for {task_id} ({c2_mode}): {c2_path}')
                spec['c2_plan'] = str(c2_path)
            if g2_mode is not None:
                g2_cfg = {'trigger_policy': g2_policy}
                if g2_mode != 'sham':
                    g2_cfg['provider'] = {'provider': g_provider, 'purpose': f'fg2-{batch}'} | dict(g_options or {})
                spec['g2'] = g2_cfg
            elif arm.startswith('G-') and arm != 'G-sham':
                spec['g'] = {'provider': {'provider': g_provider, 'purpose': f'fg-{batch}'} | dict(g_options or {})}
            specs.append(spec)
    return specs


def main():
    p = argparse.ArgumentParser()
    p.add_argument('batch')
    p.add_argument('--states', default=None)
    p.add_argument('--pilot', action='store_true')
    p.add_argument('--seeds', default='2108')
    p.add_argument('--arms', required=True)
    p.add_argument('--study', default=None)
    p.add_argument('--cohort', default=None)
    p.add_argument('--g-provider', default='api')
    p.add_argument('--c2-dir', default=None)
    p.add_argument('--g-options', default='{}')
    p.add_argument('--require-c2-exists', action='store_true')
    p.add_argument('--out', default=None)
    a = p.parse_args()

    study = Path(a.study or os.environ.get('CSC2108_STUDY_ROOT') or DEFAULT_STUDY)
    if a.pilot:
        seeds = [int(s) for s in a.seeds.split(',') if s.strip()]
        state_ids = pilot_state_ids(study, seeds)
        cohort = a.cohort or 'fg2-pilot-v1'
    elif a.states:
        state_ids = [s.strip() for s in a.states.split(',') if s.strip()]
        cohort = a.cohort or 'fg2-dev-v1'
    else:
        p.error('Specify --states or --pilot')

    arms = [x.strip() for x in a.arms.split(',') if x.strip()]
    specs = build(
        a.batch, state_ids, arms, study=study, cohort=cohort, g_provider=a.g_provider,
        c2_dir=a.c2_dir, g_options=json.loads(a.g_options), require_c2_exists=a.require_c2_exists,
    )
    out = Path(a.out or study / 'plans' / f'{a.batch}.specs.json')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(specs, indent=1), encoding='utf-8')
    print(out, len(specs))


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    main()
