"""Build run specs for Condition F2 batches.

Usage:
    python -m fg.plan_f2 BATCH --states ID[,ID] --arms ARM[,ARM]
        [--f2-provider api|cache-only|fixed] [--bank-dir DIR] [--existing-bank-dir DIR]
        [--lazy-author] [--spec-effort low|medium] [--effort medium]
        [--include-metamorphic] [--skip-difficulties easy] [--out FILE]

State IDs may come from ``plans/host-cohort.json``, ``plans/cohort-v1.json``,
or literal ``short_task@seed`` / ``lcb-atcoder-short@seed`` specs.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from . import f2_augment
from .runner_fg import ARMS, F2_ARMS

STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')


def _load_state_index(study: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for fname in ('cohort-v1.json', 'host-cohort.json'):
        p = study / 'plans' / fname
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            for val in data.values():
                if isinstance(val, list):
                    for item in val:
                        if isinstance(item, dict) and item.get('state_id') and item.get('task_id'):
                            out[item['state_id']] = item
    return out


def parse_state_id(sid: str, index: dict[str, dict]) -> tuple[str, int]:
    if sid in index:
        return index[sid]['task_id'], int(index[sid]['seed'])
    tail = sid.split(':')[-1]
    if '@' not in tail:
        raise ValueError(f'Cannot resolve state_id {sid!r}: not in cohort and missing @seed')
    raw_task, seed_str = tail.rsplit('@', 1)
    task = raw_task if raw_task.startswith('lcb-atcoder-') else f'lcb-atcoder-{raw_task}'
    return task, int(seed_str)


def build_f2_specs(
    batch: str,
    state_ids: list[str],
    arms: list[str],
    *,
    study: str | Path | None = None,
    f2_provider: str = 'api',
    bank_dir: str | Path | None = None,
    existing_bank_dir: str | Path | None = None,
    lazy_author: bool = False,
    require_kind_match: bool = False,
    spec_effort: str = 'low',
    effort: str = 'medium',
    prompt_version: str = 'v2',
    include_metamorphic: bool = False,
    skip_difficulties: list[str] | tuple[str, ...] = (),
    at_fail_reverify_on_pass: bool = False,
    blind_trigger: str = 'gate_fail',
    cohort: str = 'fg2-f2-v1',
    f2_options: dict | None = None,
) -> list[dict]:
    if prompt_version == 'v2':
        prompt_map = f2_augment.F2_PROMPT_FOR_MODE_V2
    elif prompt_version == 'v1':
        prompt_map = f2_augment.F2_PROMPT_FOR_MODE_V1
    else:
        raise ValueError(f'Unknown prompt_version: {prompt_version!r} (expected v2 or v1)')

    study_path = Path(study) if study else STUDY_ROOT
    index = _load_state_index(study_path)
    specs: list[dict] = []

    for arm in arms:
        if arm not in ARMS:
            raise ValueError(f'Unknown arm: {arm!r}')

    for sid in state_ids:
        task, seed = parse_state_id(sid, index)
        short = task.replace('lcb-atcoder-', '')
        for arm in arms:
            rid = f'{batch}-{short}-{arm}-s{seed}'
            spec: dict = {
                'run_id': rid,
                'task_id': task,
                'arm': arm,
                'seed': seed,
                'state_id': sid,
                'batch': batch,
                'study': str(study_path),
                'cohort': cohort,
                'plan': str(study_path / 'guidance' / 'final-plans' / f'{task}.plan-v1.api.json'),
                'output': str(study_path / 'runs' / batch / rid),
            }
            if arm in F2_ARMS:
                f2_mode = F2_ARMS[arm]
                spec_kind = 'oracle' if f2_mode == 'oracle-replan' else 'property'
                f2_cfg: dict = {
                    'include_metamorphic': bool(include_metamorphic),
                    'lazy_author': bool(lazy_author),
                    'require_kind_match': bool(require_kind_match),
                    'spec_effort': spec_effort,
                    'blind_trigger': blind_trigger,
                    'at_fail_reverify_on_pass': bool(at_fail_reverify_on_pass),
                }
                if f2_mode != 'sham':
                    pid = prompt_map[f2_mode]
                    f2_cfg['prompt_id'] = pid
                    f2_cfg['prompt_sha256'] = f2_augment.F2_PROMPT_SHA256[pid]
                if skip_difficulties:
                    f2_cfg['skip_difficulties'] = list(skip_difficulties)
                if bank_dir and not lazy_author:
                    f2_cfg['bank_path'] = str(Path(bank_dir) / f'{task}.bank.json')
                else:
                    f2_cfg['bank_dir'] = str(Path(bank_dir) if bank_dir else study_path / 'banks' / 'f2' / spec_kind)
                    if existing_bank_dir:
                        f2_cfg['existing_bank_dir'] = str(Path(existing_bank_dir))
                if f2_mode != 'sham':
                    f2_cfg['provider'] = {
                        'provider': f2_provider,
                        'effort': effort,
                        'cache': True,
                        'allow_new': f2_provider != 'cache-only',
                    }
                if f2_options:
                    f2_cfg.update(f2_options)
                spec['f2'] = f2_cfg
            elif arm.startswith('F-'):
                bdir = Path(bank_dir) if bank_dir else study_path / 'banks' / 'd2-api'
                spec['f'] = {'bank_path': str(bdir / f'{task}.bank.json'), 'options': {}}
            specs.append(spec)
    return specs


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description='Build batch run specs for Condition F2 arms.')
    p.add_argument('batch')
    p.add_argument('--states', required=True, help='Comma-separated state IDs (or task@seed)')
    p.add_argument('--arms', required=True, help='Comma-separated arm names (e.g. F2-replan,F2-example,F2-blind,F2-sham)')
    p.add_argument('--study', default=None)
    p.add_argument('--f2-provider', default='api', choices=('api', 'cache-only', 'fixed'))
    p.add_argument('--bank-dir', default=None)
    p.add_argument('--existing-bank-dir', default=None)
    p.add_argument('--lazy-author', action='store_true')
    p.add_argument('--require-kind-match', action='store_true')
    p.add_argument('--spec-effort', default='low', choices=('low', 'medium', 'high'))
    p.add_argument('--effort', default='medium', choices=('low', 'medium', 'high'))
    p.add_argument('--prompt-version', default='v2', choices=('v2', 'v1'))
    p.add_argument('--include-metamorphic', action='store_true')
    p.add_argument('--skip-difficulties', default='')
    p.add_argument('--at-fail-reverify-on-pass', action='store_true')
    p.add_argument('--blind-trigger', default='gate_fail', choices=('gate_fail', 'first_public_pass'))
    p.add_argument('--cohort', default='fg2-f2-v1')
    p.add_argument('--f2-options', default='{}')
    p.add_argument('--out', default=None)
    a = p.parse_args(argv)

    study_path = Path(a.study) if a.study else STUDY_ROOT
    skip_diffs = [d.strip() for d in a.skip_difficulties.split(',') if d.strip()]
    specs = build_f2_specs(
        a.batch,
        [s.strip() for s in a.states.split(',') if s.strip()],
        [x.strip() for x in a.arms.split(',') if x.strip()],
        study=study_path,
        f2_provider=a.f2_provider,
        bank_dir=a.bank_dir,
        existing_bank_dir=a.existing_bank_dir,
        lazy_author=a.lazy_author,
        require_kind_match=a.require_kind_match,
        spec_effort=a.spec_effort,
        effort=a.effort,
        prompt_version=a.prompt_version,
        include_metamorphic=a.include_metamorphic,
        skip_difficulties=skip_diffs,
        at_fail_reverify_on_pass=a.at_fail_reverify_on_pass,
        blind_trigger=a.blind_trigger,
        cohort=a.cohort,
        f2_options=json.loads(a.f2_options),
    )
    out = Path(a.out or study_path / 'plans' / f'{a.batch}.specs.json')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(specs, indent=1), encoding='utf-8')
    print(f'{out} ({len(specs)} specs)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
