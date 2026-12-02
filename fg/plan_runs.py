"""Build run specs for one batch: python -m fg.plan_runs BATCH --states ID[,ID] --arms ARM[,ARM] [--g-provider api]
[--bank-dir DIR] [--out FILE]. State IDs come from plans/cohort-v1.json (or 'task@seed' for any official C state)."""
import argparse
import json
import os
from pathlib import Path

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')


def _states():
    sel = json.loads((STUDY / 'plans' / 'cohort-v1.json').read_text(encoding='utf-8'))
    out = {}
    for key in ('g_fail', 'g_safe', 'g_fail_reserve', 'f_fail', 'f_safe'):
        for s in sel[key]:
            out[s['state_id']] = s
    return out


def build(batch, state_ids, arms, *, g_provider='api', bank_dir=None, f_options=None, g_options=None):
    states = _states()
    bank_dir = Path(bank_dir or STUDY / 'banks' / 'd2-codex-prior')
    specs = []
    for sid in state_ids:
        if sid in states:
            s = states[sid]
            task, seed = s['task_id'], s['seed']
        else:
            short, seed = sid.split(':')[-1].split('@')
            task, seed = 'lcb-atcoder-' + short, int(seed)
        for arm in arms:
            short = task.replace('lcb-atcoder-', '')
            rid = f'{batch}-{short}-{arm}-s{seed}'
            spec = {'run_id': rid, 'task_id': task, 'arm': arm, 'seed': seed, 'state_id': sid, 'batch': batch,
                    'study': str(STUDY), 'cohort': 'fg-dev-v1',
                    'plan': str(STUDY / 'guidance' / 'final-plans' / f'{task}.plan-v1.api.json'),
                    'output': str(STUDY / 'runs' / batch / rid)}
            if arm.startswith('F-'):
                spec['f'] = {'bank_path': str(bank_dir / f'{task}.bank.json'), 'options': dict(f_options or {})}
            if arm.startswith('G-') and arm != 'G-sham':
                spec['g'] = {'provider': {'provider': g_provider, 'purpose': f'fg-{batch}'} | dict(g_options or {})}
            specs.append(spec)
    return specs


def main():
    p = argparse.ArgumentParser()
    p.add_argument('batch')
    p.add_argument('--states', required=True)
    p.add_argument('--arms', required=True)
    p.add_argument('--g-provider', default='api')
    p.add_argument('--bank-dir', default=None)
    p.add_argument('--f-options', default='{}')
    p.add_argument('--g-options', default='{}')
    p.add_argument('--out', default=None)
    a = p.parse_args()
    specs = build(a.batch, a.states.split(','), a.arms.split(','), g_provider=a.g_provider, bank_dir=a.bank_dir,
                  f_options=json.loads(a.f_options), g_options=json.loads(a.g_options))
    out = Path(a.out or STUDY / 'plans' / f'{a.batch}.specs.json')
    out.write_text(json.dumps(specs, indent=1), encoding='utf-8')
    print(out, len(specs))


if __name__ == '__main__':
    main()
