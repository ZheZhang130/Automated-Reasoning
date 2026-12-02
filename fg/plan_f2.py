"""Build run specs for Condition F2 batches.

Usage:
    # Stage-1 locked cohort (8 PPHF + 5 mandatory safety states across ALL F2 arms + oracle-only state):
    python -m fg.plan_f2 f2s1 --stage1 --bank-dir E:\\CSC2108Local\\fg-study\\banks\\d2-api
        --out E:\\CSC2108Local\\fg2-study\\reports\\f2\\stage1_pphf.specs.json

    # Matched F2-at-fail vs F2-at-fail-public contrast on G trigger states (prepare, do not run):
    python -m fg.plan_f2 f2af --at-fail-contrast --existing-bank-dir E:\\CSC2108Local\\fg-study\\banks\\d2-api
        [--states G:abc399_b@2108,...] [--lazy-author] [--out FILE]

    # General batch or pilot batch:
    python -m fg.plan_f2 BATCH (--states ID[,ID] | --pilot [--seeds 2108]) --arms ARM[,ARM]
        [--f2-provider api|cache-only|fixed] [--bank-dir DIR] [--existing-bank-dir DIR]
        [--lazy-author] [--spec-effort low|medium] [--effort medium]
        [--allow-rechecks] [--max-packet-witnesses 1] [--include-metamorphic]
        [--skip-difficulties easy] [--out FILE]

State IDs may come from ``plans/host-cohort.json``, ``plans/cohort-v1.json``,
``plans/pilot-cohort.json``, or literal ``short_task@seed`` / ``lcb-atcoder-short@seed`` specs.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from guided_agent.common import sha256_file, sha256_text

from . import c2_plans
from . import f2_augment
from . import f2_specs
from . import ledger_fg
from .runner_fg import ARMS, F2_ARMS

STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')

# Locked Stage-1 development cohort (F2_DESIGN.md §7.1):
# 8 property-firing PPHF states + 5 mandatory safety states on EVERY F2 arm + 1 oracle-only state.
STAGE1_PPHF_STATES: tuple[str, ...] = (
    'abc391_d@2109',
    'abc394_f@2108',
    'abc394_f@2110',
    'abc397_b@2109',
    'abc398_g@2110',
    'abc391_d@2111',
    'abc394_f@2111',
    'abc397_b@2113',
)
STAGE1_SAFETY_STATES: tuple[str, ...] = (
    'abc387_f@2110',
    'abc391_d@2108',
    'arc191_a@2108',
    'abc391_d@2113',
    'abc397_b@2112',
)
STAGE1_ORACLE_ONLY_STATES: tuple[str, ...] = (
    'arc191_d@2109',
)
STAGE1_PROPERTY_ARMS: tuple[str, ...] = (
    'F2-replan',
    'F2-example',
    'F2-blind',
    'F2-sham',
)
AT_FAIL_CONTRAST_ARMS: tuple[str, ...] = (
    'F2-at-fail',
    'F2-at-fail-public',
)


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


def load_g_trigger_states(study: Path, *, include_safe: bool = True) -> list[str]:
    """Load G trigger state IDs from ``host-cohort.json`` (falling back to ``cohort-v1.json``)."""
    for fname in ('host-cohort.json', 'cohort-v1.json'):
        p = study / 'plans' / fname
        if not p.is_file():
            continue
        data = json.loads(p.read_text(encoding='utf-8'))
        keys = ('g_fail', 'g_safe') if include_safe else ('g_fail',)
        out: list[str] = []
        for k in keys:
            for item in data.get(k) or []:
                sid = item['state_id'] if isinstance(item, dict) else str(item)
                if sid and sid not in out:
                    out.append(sid)
        if out:
            return out
    raise FileNotFoundError(f'No host-cohort.json or cohort-v1.json with g_fail states under {study / "plans"}')


def pilot_state_ids(study: Path, seeds: list[int] | tuple[int, ...]) -> list[str]:
    pilot = json.loads((study / 'plans' / 'pilot-cohort.json').read_text(encoding='utf-8'))
    out: list[str] = []
    for t in pilot['tasks']:
        short = t['task_id'].replace('lcb-atcoder-', '')
        for seed in seeds:
            out.append(f'pilot:{short}@{int(seed)}')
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


def verify_parent_plan(plan_path: Path, task_id: str, *, study_path: Path | None = None) -> dict:
    """Verify that the resolved parent plan-v1 artifact exists and matches ``(task_id, plan-v1)``."""
    if not plan_path.is_file():
        raise FileNotFoundError(f'Missing parent plan-v1 artifact for {task_id}: {plan_path}')
    try:
        raw = json.loads(plan_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError(f'Unreadable parent plan artifact {plan_path}: {exc}') from exc
    if not isinstance(raw, dict):
        raise ValueError(f'Parent plan artifact must be a JSON object: {plan_path}')
    if raw.get('kind') != 'plan':
        raise ValueError(f'Parent plan artifact {plan_path} has kind={raw.get("kind")!r} (expected "plan")')
    if raw.get('task_id') != task_id:
        raise ValueError(
            f'Parent plan artifact {plan_path} task_id mismatch: {raw.get("task_id")!r} != {task_id!r}'
        )
    if raw.get('prompt_id') != 'plan-v1':
        raise ValueError(
            f'Parent plan artifact {plan_path} prompt_id mismatch: {raw.get("prompt_id")!r} != "plan-v1"'
        )
    if study_path is not None:
        task_json = study_path / 'bundles' / task_id / 'task.json'
        if task_json.is_file() and raw.get('statement_sha256'):
            task_meta = json.loads(task_json.read_text(encoding='utf-8'))
            stmt = task_meta.get('statement')
            if isinstance(stmt, str) and stmt:
                expected_sha = sha256_text(stmt)
                if raw['statement_sha256'] != expected_sha:
                    raise ValueError(
                        f'Parent plan artifact {plan_path} statement_sha256 mismatch for {task_id}'
                    )
    return raw


def build_f2_specs(
    batch: str,
    state_ids: list[str] | tuple[str, ...],
    arms: list[str] | tuple[str, ...],
    *,
    study: str | Path | None = None,
    f2_provider: str = 'api',
    bank_dir: str | Path | None = None,
    existing_bank_dir: str | Path | None = None,
    lazy_author: bool = False,
    require_kind_match: bool = False,
    require_bank_provenance: bool = True,
    verify_plan: bool = True,
    spec_effort: str = 'low',
    effort: str = 'medium',
    prompt_version: str = 'v2',
    include_metamorphic: bool = False,
    single_intervention: bool = True,
    max_packet_witnesses: int = f2_augment.DEFAULT_MAX_PACKET_WITNESSES,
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

    verified_plans: dict[str, Path] = {}
    verified_banks: dict[tuple[str, str], dict] = {}

    for sid in state_ids:
        task, seed = parse_state_id(sid, index)
        short = task.replace('lcb-atcoder-', '')

        if task not in verified_plans:
            plan_path = c2_plans.plan_v1_path_for(study_path, task)
            if verify_plan:
                verify_parent_plan(plan_path, task, study_path=study_path)
            verified_plans[task] = plan_path
        plan_path = verified_plans[task]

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
                'plan': str(plan_path),
                'output': str(study_path / 'runs' / batch / rid),
            }
            if arm in F2_ARMS:
                f2_mode = F2_ARMS[arm]
                spec_kind = 'oracle' if f2_mode == 'oracle-replan' else 'property'
                f2_cfg: dict = {
                    'include_metamorphic': bool(include_metamorphic),
                    'single_intervention': bool(single_intervention),
                    'max_augmentations': 1,
                    'max_fresh_deliveries': 3,
                    'max_packet_witnesses': max(1, int(max_packet_witnesses)),
                    'require_bank_provenance': bool(require_bank_provenance),
                    'lazy_author': bool(lazy_author) if f2_mode != 'at-fail-public' else False,
                    'require_kind_match': bool(require_kind_match),
                    'spec_effort': spec_effort,
                    'blind_trigger': 'first_public_pass' if arm == 'F2-blind-pass' else ('gate_fail' if arm == 'F2-blind' else blind_trigger),
                    'at_fail_reverify_on_pass': bool(at_fail_reverify_on_pass),
                }
                if f2_mode != 'sham':
                    pid = prompt_map[f2_mode]
                    f2_cfg['prompt_id'] = pid
                    f2_cfg['prompt_sha256'] = f2_augment.F2_PROMPT_SHA256[pid]
                if skip_difficulties:
                    f2_cfg['skip_difficulties'] = list(skip_difficulties)

                if f2_mode != 'at-fail-public':
                    if bank_dir and not lazy_author:
                        bpath = Path(bank_dir) / f'{task}.bank.json'
                        f2_cfg['bank_path'] = str(bpath)
                        if bpath.is_file():
                            cache_k = (str(bpath), spec_kind)
                            if cache_k not in verified_banks:
                                raw_bank = json.loads(bpath.read_text(encoding='utf-8'))
                                prov = (
                                    f2_specs.verify_bank_provenance(
                                        raw_bank, expected_mode=spec_kind, bank_path=bpath
                                    )
                                    if require_bank_provenance
                                    else {'bank_sha256': sha256_file(bpath)}
                                )
                                verified_banks[cache_k] = prov
                            prov = verified_banks[cache_k]
                            if prov.get('bank_sha256'):
                                f2_cfg['bank_sha256'] = prov['bank_sha256']
                            if require_bank_provenance:
                                f2_cfg['bank_provenance'] = {
                                    'source': prov['source'],
                                    'bundle_provider': prov['bundle_provider'],
                                    'prompt_name': prov['prompt_name'],
                                    'prompt_sha256': prov['prompt_sha256'],
                                }
                    else:
                        f2_cfg['bank_dir'] = str(
                            Path(bank_dir) if bank_dir else study_path / 'banks' / 'f2' / spec_kind
                        )
                        if existing_bank_dir:
                            f2_cfg['existing_bank_dir'] = str(Path(existing_bank_dir))

                if f2_mode != 'sham':
                    prov_cfg: dict = {
                        'provider': f2_provider,
                        'model': f2_augment.DEFAULT_F2_MODEL,
                        'effort': effort,
                        'cache': True,
                        'allow_new': f2_provider != 'cache-only',
                    }
                    if f2_provider in ('api', 'cache-only'):
                        prov_cfg['api_model'] = ledger_fg.PINNED_API_MODEL
                    f2_cfg['provider'] = prov_cfg

                if f2_options:
                    f2_cfg.update(f2_options)
                spec['f2'] = f2_cfg
            elif arm.startswith('F-'):
                bdir = Path(bank_dir) if bank_dir else study_path / 'banks' / 'd2-api'
                spec['f'] = {'bank_path': str(bdir / f'{task}.bank.json'), 'options': {}}
            specs.append(spec)
    return specs


def build_stage1_specs(
    batch: str = 'f2s1',
    *,
    study: str | Path | None = None,
    bank_dir: str | Path | None = None,
    include_oracle: bool = True,
    f2_provider: str = 'api',
    effort: str = 'medium',
    prompt_version: str = 'v2',
    single_intervention: bool = True,
    max_packet_witnesses: int = 1,
    verify_plan: bool = True,
    require_bank_provenance: bool = True,
    cohort: str = 'fg2-f2-stage1-v2',
) -> list[dict]:
    """Build the locked Stage-1 F2 specs with mandatory safety states on EVERY F2 arm.

    - Property-gate arms (``F2-replan``, ``F2-example``, ``F2-blind``, ``F2-sham``):
      8 PPHF + 5 mandatory safety states = 13 states x 4 arms = 52 specs.
    - Labelled oracle arm (``F2-oracle-replan``, when ``include_oracle=True``):
      8 PPHF + 1 oracle-only (``arc191_d@2109``) + 5 mandatory safety states = 14 specs.
    All arms pin the same verified parent plans, shared bank directory, gate policy,
    ``max_packet_witnesses=1``, and ``single_intervention=True`` (evidence-only contrast).
    """
    shared_states = list(STAGE1_PPHF_STATES) + list(STAGE1_SAFETY_STATES)
    shared_arms = list(STAGE1_PROPERTY_ARMS) + (['F2-oracle-replan'] if include_oracle else [])
    specs = build_f2_specs(
        batch,
        shared_states,
        shared_arms,
        study=study,
        f2_provider=f2_provider,
        bank_dir=bank_dir,
        lazy_author=False,
        effort=effort,
        prompt_version=prompt_version,
        include_metamorphic=False,
        single_intervention=single_intervention,
        max_packet_witnesses=max_packet_witnesses,
        verify_plan=verify_plan,
        require_bank_provenance=require_bank_provenance,
        cohort=cohort,
    )
    if include_oracle:
        specs.extend(build_f2_specs(
            batch,
            list(STAGE1_ORACLE_ONLY_STATES),
            ['F2-oracle-replan'],
            study=study,
            f2_provider=f2_provider,
            bank_dir=bank_dir,
            lazy_author=False,
            effort=effort,
            prompt_version=prompt_version,
            include_metamorphic=False,
            single_intervention=single_intervention,
            max_packet_witnesses=max_packet_witnesses,
            verify_plan=verify_plan,
            require_bank_provenance=require_bank_provenance,
            cohort=cohort,
        ))
    return specs


def build_at_fail_contrast_specs(
    batch: str,
    state_ids: list[str] | tuple[str, ...] | None = None,
    *,
    study: str | Path | None = None,
    include_g_safe: bool = True,
    f2_provider: str = 'api',
    bank_dir: str | Path | None = None,
    existing_bank_dir: str | Path | None = None,
    lazy_author: bool = False,
    spec_effort: str = 'low',
    effort: str = 'medium',
    prompt_version: str = 'v2',
    single_intervention: bool = True,
    max_packet_witnesses: int = 1,
    verify_plan: bool = True,
    require_bank_provenance: bool = True,
    cohort: str = 'fg2-at-fail-contrast-v1',
) -> list[dict]:
    """Build matched ``F2-at-fail`` (public+spec) vs ``F2-at-fail-public`` (public-only) specs.

    Usable on G trigger states (from ``host-cohort.json`` / ``cohort-v1.json`` or explicit
    ``state_ids``). Both arms share identical prefix, parent plan, trigger policy, candidate
    binding, reviewer model/settings, and rendering; only executable spec evidence differs.
    """
    study_path = Path(study) if study else STUDY_ROOT
    resolved_states = (
        list(state_ids) if state_ids else load_g_trigger_states(study_path, include_safe=include_g_safe)
    )
    return build_f2_specs(
        batch,
        resolved_states,
        list(AT_FAIL_CONTRAST_ARMS),
        study=study_path,
        f2_provider=f2_provider,
        bank_dir=bank_dir,
        existing_bank_dir=existing_bank_dir,
        lazy_author=lazy_author,
        spec_effort=spec_effort,
        effort=effort,
        prompt_version=prompt_version,
        include_metamorphic=False,
        single_intervention=single_intervention,
        max_packet_witnesses=max_packet_witnesses,
        at_fail_reverify_on_pass=False,
        verify_plan=verify_plan,
        require_bank_provenance=require_bank_provenance,
        cohort=cohort,
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description='Build batch run specs for Condition F2 arms.')
    p.add_argument('batch')
    p.add_argument('--states', default=None, help='Comma-separated state IDs (or task@seed)')
    p.add_argument('--arms', default=None, help='Comma-separated arm names (e.g. F2-replan,F2-example,F2-blind,F2-sham)')
    p.add_argument('--stage1', action='store_true', help='Build locked Stage-1 specs (8 PPHF + 5 safety on every F2 arm + oracle-only)')
    p.add_argument('--no-oracle', action='store_true', help='With --stage1, omit F2-oracle-replan')
    p.add_argument('--at-fail-contrast', action='store_true', help='Build matched F2-at-fail vs F2-at-fail-public contrast on G trigger states')
    p.add_argument('--no-g-safe', action='store_true', help='With --at-fail-contrast and no --states, omit g_safe states')
    p.add_argument('--pilot', action='store_true', help='Use pilot-cohort.json tasks with --seeds')
    p.add_argument('--seeds', default='2108', help='Comma-separated seeds for --pilot')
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
    p.add_argument('--allow-rechecks', action='store_true', help='Set single_intervention=False (enable post-first-intervention local rechecks)')
    p.add_argument('--max-packet-witnesses', type=int, default=1)
    p.add_argument('--skip-difficulties', default='')
    p.add_argument('--at-fail-reverify-on-pass', action='store_true')
    p.add_argument('--blind-trigger', default='gate_fail', choices=('gate_fail', 'first_public_pass'))
    p.add_argument('--cohort', default=None)
    p.add_argument('--f2-options', default='{}')
    p.add_argument('--out', default=None)
    a = p.parse_args(argv)

    study_path = Path(a.study) if a.study else STUDY_ROOT
    single_iv = not bool(a.allow_rechecks)

    if a.stage1:
        specs = build_stage1_specs(
            a.batch,
            study=study_path,
            bank_dir=a.bank_dir,
            include_oracle=not a.no_oracle,
            f2_provider=a.f2_provider,
            effort=a.effort,
            prompt_version=a.prompt_version,
            single_intervention=single_iv,
            max_packet_witnesses=a.max_packet_witnesses,
            cohort=a.cohort or 'fg2-f2-stage1-v2',
        )
    elif a.at_fail_contrast:
        explicit_states = [s.strip() for s in a.states.split(',') if s.strip()] if a.states else None
        specs = build_at_fail_contrast_specs(
            a.batch,
            explicit_states,
            study=study_path,
            include_g_safe=not a.no_g_safe,
            f2_provider=a.f2_provider,
            bank_dir=a.bank_dir,
            existing_bank_dir=a.existing_bank_dir,
            lazy_author=a.lazy_author,
            spec_effort=a.spec_effort,
            effort=a.effort,
            prompt_version=a.prompt_version,
            single_intervention=single_iv,
            max_packet_witnesses=a.max_packet_witnesses,
            cohort=a.cohort or 'fg2-at-fail-contrast-v1',
        )
    else:
        if a.pilot:
            seeds = [int(s) for s in a.seeds.split(',') if s.strip()]
            state_ids = pilot_state_ids(study_path, seeds)
            cohort = a.cohort or 'fg2-f2-pilot-v1'
        elif a.states:
            state_ids = [s.strip() for s in a.states.split(',') if s.strip()]
            cohort = a.cohort or 'fg2-f2-v1'
        else:
            p.error('Specify --stage1, --at-fail-contrast, --pilot, or --states')
        if not a.arms:
            p.error('--arms is required unless using --stage1 or --at-fail-contrast')
        arms = [x.strip() for x in a.arms.split(',') if x.strip()]
        skip_diffs = [d.strip() for d in a.skip_difficulties.split(',') if d.strip()]
        specs = build_f2_specs(
            a.batch,
            state_ids,
            arms,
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
            single_intervention=single_iv,
            max_packet_witnesses=a.max_packet_witnesses,
            skip_difficulties=skip_diffs,
            at_fail_reverify_on_pass=a.at_fail_reverify_on_pass,
            blind_trigger=a.blind_trigger,
            cohort=cohort,
            f2_options=json.loads(a.f2_options),
        )

    out = Path(a.out or study_path / 'plans' / f'{a.batch}.specs.json')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(specs, indent=1), encoding='utf-8')
    print(f'{out} ({len(specs)} specs)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
