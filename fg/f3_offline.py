"""Offline reliability evaluation of F3 specs (research cohort labelling only; nothing here reaches a model).

For each task: load (or author) the F3 spec, compile + admit it on public examples, and run the F3 gate on
(a) known hidden-passing candidates (official/live C and official B submissions whose hidden eval passed) ->
state-level false alarms, and (b) known public-pass / hidden-fail candidates -> detection.
Hidden verdicts are used ONLY to label these offline cohorts; gate inputs, admission and labels never see them.
Public-pass status is recomputed locally from the public examples.

Spec sources (reported separately, never mixed): ``F3-spec-v1`` (this cycle, statement-only, low/medium effort)
and the legacy statement-only bundles ``F2-spec-prop-v1`` (FG2 lean, no reference) and ``D2_BUNDLE_V1`` (FG1,
with reference) re-admitted under the F3 rules.

Usage::

    python -m fg.f3_offline candidates --tasks abc383_d,abc385_e            # cohort census (no Docker)
    python -m fg.f3_offline evaluate --tasks ... --sources legacy,f3 --out DIR  # admission + gate (Docker)
    python -m fg.f3_offline author --tasks ... --effort low                  # PAID: needs BUDGET_APPROVED
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections import Counter
from pathlib import Path

from guided_agent.common import sha256_bytes, utc_now, write_json

from . import f3_gate
from . import f3_specs

ROOT = Path(r'E:\CSC2108Local')
STUDIES = {'fg': ROOT / 'fg-study', 'fg2': ROOT / 'fg2-study', 'fg3': ROOT / 'fg3-study', 'final': ROOT / 'final-study'}
FG3 = Path(os.environ.get('CSC2108_FG3_ROOT') or ROOT / 'fg3-study')
F3_DIR = FG3 / 'f3'
SPEC_DIR = F3_DIR / 'specs'
LEGACY_DIRS = {
    'F2-spec-prop-v1': ROOT / 'fg2-study' / 'banks' / 'f2' / 'property' / 'bundles',
    'D2_BUNDLE_V1': ROOT / 'fg-study' / 'banks' / 'd2-api-bundles',
}
JUDGE_DEFECT_TASKS = frozenset({'lcb-atcoder-abc388_d', 'lcb-atcoder-abc392_f'})
BUDGET_MARKER = FG3 / 'BUDGET_APPROVED'
AUTHOR_CAP = 45
AUTHOR_COUNTER = F3_DIR / 'offline_author_calls.json'
MAX_SAFE_PER_TASK = 6
MAX_PPHF_PER_TASK = 8


def full_task(t: str) -> str:
    return t if t.startswith('lcb-atcoder-') else 'lcb-atcoder-' + t


def task_meta(task: str) -> tuple[str, list[dict]] | None:
    for root in (STUDIES['fg3'], STUDIES['fg2'], STUDIES['fg'], STUDIES['final']):
        d = root / 'bundles' / task
        if (d / 'task.json').exists() and (d / 'public_tests.json').exists():
            meta = json.loads((d / 'task.json').read_text(encoding='utf-8'))
            return meta['statement'], json.loads((d / 'public_tests.json').read_text(encoding='utf-8'))
    return None


# ---------------------------------------------------------------------------------------------- cohort census
def discover_candidates(tasks: set[str] | None = None, *, arms=('C', 'B')) -> list[dict]:
    """All hidden-evaluated submissions of the given arms across studies (deduplicated per task+sha)."""
    out: dict[tuple[str, str], dict] = {}
    for sname, root in STUDIES.items():
        runs = root / 'runs'
        if not runs.is_dir():
            continue
        for eval_dir in runs.glob('*/eval'):
            batch = eval_dir.parent
            for ef in eval_dir.glob('*.json'):
                try:
                    rec = json.loads(ef.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                task, arm, rid = rec.get('task_id'), rec.get('arm') or rec.get('condition'), rec.get('run_id')
                if not task or arm not in arms or (tasks and task not in tasks) or rec.get('suite') not in (None,
                                                                                                         'hidden'):
                    continue
                if arm == 'B' and sname != 'final':
                    continue
                status = rec.get('status')
                if status not in ('pass', 'candidate_failure'):
                    continue
                sha = rec.get('submission_sha256')
                names = [str(rid)]
                if str(rid).startswith(batch.name + '-'):  # final-study: <batch>-<task>-<arm>-s<seed>-<hash8>
                    names.append(str(rid)[len(batch.name) + 1:].rsplit('-', 1)[0])
                sub = next((batch / n / 'submission.py' for n in names if (batch / n / 'submission.py').exists()), None)
                if sub is None or not sha or sha256_bytes(sub.read_bytes()) != sha:
                    continue
                key = (task, sha)
                if key in out:
                    out[key]['sources'].append(f'{sname}:{rid}')
                    continue
                out[key] = {'task_id': task, 'sha256': sha, 'path': str(sub), 'arm': arm, 'study': sname,
                            'run_id': rid, 'hidden_pass': status == 'pass', 'hidden_passed': rec.get('passed'),
                            'hidden_total': rec.get('total'), 'sources': [f'{sname}:{rid}']}
    return sorted(out.values(), key=lambda c: (c['task_id'], not c['hidden_pass'], c['study'], c['run_id']))


def select_candidates(cands: list[dict]) -> list[dict]:
    """Per task: all hidden-fail candidates (cap) + a spread of hidden-pass candidates (cap), C before B."""
    by_task: dict[str, list[dict]] = {}
    for c in cands:
        by_task.setdefault(c['task_id'], []).append(c)
    chosen = []
    for task, cs in by_task.items():
        fails = [c for c in cs if not c['hidden_pass']][:MAX_PPHF_PER_TASK]
        passes = sorted([c for c in cs if c['hidden_pass']], key=lambda c: (c['arm'] != 'C', c['study'], c['run_id']))
        chosen += fails + passes[:MAX_SAFE_PER_TASK]
    return chosen


# ---------------------------------------------------------------------------------------------- bundles
def load_bundle(task: str, source: str, statement: str) -> tuple[dict | None, str | None]:
    try:
        if source == 'F3-spec-v1':
            p = SPEC_DIR / 'bundles' / f'{task}.f3.bundle.json'
            if not p.exists():
                fails = sorted((SPEC_DIR / 'bundles').glob(f'{task}.f3.fail*.json'))
                return None, ('author_failed' if fails else 'absent')
            return f3_specs.verify_f3_bundle(json.loads(p.read_text(encoding='utf-8')), task_id=task,
                                             statement=statement), None
        d = LEGACY_DIRS[source]
        cand = [d / f'{task}.property.bundle.json', d / f'{task}.bundle.json']
        p = next((c for c in cand if c.exists()), None)
        if p is None:
            return None, 'absent'
        return f3_specs.bundle_from_legacy(json.loads(p.read_text(encoding='utf-8')), task_id=task,
                                           statement=statement), None
    except Exception as exc:
        return None, f'compile_rejected: {type(exc).__name__}: {exc}'[:200]


def author_cost(task: str) -> dict:
    """Spend for F3 authorings of a task (successful + failed), from persisted records."""
    total, n, fails = 0.0, 0, 0
    for p in sorted((SPEC_DIR / 'bundles').glob(f'{task}.f3.*.json')):
        try:
            rec = json.loads(p.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        n += 1
        fails += rec.get('status') != 'ok'
        total += float(rec.get('cost_usd') or 0.0)
    return {'calls': n, 'failed': fails, 'cost_usd': round(total, 6)}


# ---------------------------------------------------------------------------------------------- evaluate
def evaluate(tasks: list[str], sources: list[str], out_dir: Path, *, stress_policy='record', docker_runner=None,
             log=print) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    tasks = [full_task(t) for t in tasks]
    cands = select_candidates(discover_candidates(set(tasks)))
    rows = []
    for task in tasks:
        meta = task_meta(task)
        if meta is None:
            log(f'{task}: no task bundle')
            continue
        statement, public = meta
        tc = [c for c in cands if c['task_id'] == task]
        sources_bytes = [Path(c['path']).read_bytes() for c in tc]
        for source in sources:
            bundle, err = load_bundle(task, source, statement)
            row = {'task_id': task, 'source': source, 'judge_defect_task': task in JUDGE_DEFECT_TASKS,
                   'compile': 'ok' if bundle else err, 'candidates': len(tc)}
            if source == 'F3-spec-v1':
                row['author'] = author_cost(task)
                if bundle is not None:
                    row['effort'] = bundle.get('effort')
            if bundle is None:
                if err != 'absent':
                    rows.append(row)
                    log(f'{task} {source}: {err}')
                continue
            t0 = time.monotonic()
            try:
                bank = f3_specs.compile_f3_bank(bundle, public, docker_runner=docker_runner)
            except Exception as exc:
                row['compile'] = f'admission_error: {type(exc).__name__}: {exc}'[:200]
                rows.append(row)
                continue
            write_json(out_dir / 'banks' / f'{task}.{source}.bank.json', bank)
            row.update(admission=bank['admission'], reference_status=bank['reference_status'],
                       admitted=sorted(bank['admitted_properties']),
                       quarantined=[(q['id'], q['reason']) for q in bank['quarantined_properties']],
                       usable=bank['usable'], validator_ok=bank['validator_ok'],
                       compile_seconds=bank['compile_seconds'])
            results = f3_gate.gate_batch(sources_bytes, bank, stress_policy=stress_policy, include_public=public,
                                         docker_runner=docker_runner) if tc else []
            row['gate_seconds'] = round(time.monotonic() - t0 - bank['compile_seconds'], 2)
            states = []
            for c, r in zip(tc, results):
                pub = r.get('public_local') or {}
                states.append({'sha12': c['sha256'][:12], 'arm': c['arm'], 'study': c['study'], 'run_id': c['run_id'],
                               'hidden_pass': c['hidden_pass'], 'hidden': f"{c['hidden_passed']}/{c['hidden_total']}",
                               'public_pass': pub.get('cases') is not None and pub.get('passed') == pub.get('cases'),
                               'label': r['label'], 'triggering': r['triggering'], 'reason': r.get('reason'),
                               'violations': ((r.get('witness') or {}).get('violations') or [])[:3],
                               'stress': (r.get('stress_failure') or {}).get('kind')})
            row['states'] = states
            safe = [s for s in states if s['hidden_pass'] and s['public_pass']]
            pphf = [s for s in states if not s['hidden_pass'] and s['public_pass']]
            row.update(n_safe=len(safe), false_alarms=sum(s['triggering'] for s in safe),
                       safe_stress=sum(s['label'] == 'STRESS_FAILURE' for s in safe),
                       n_pphf=len(pphf), detected=sum(s['triggering'] for s in pphf),
                       pphf_stress=sum(s['label'] == 'STRESS_FAILURE' for s in pphf),
                       labels=dict(Counter(s['label'] for s in states if s['public_pass'])))
            rows.append(row)
            log(f"{task} {source}: ref={row['reference_status']} adm={len(row['admitted'])} "
                f"q={len(row['quarantined'])} safe={row['n_safe']} FA={row['false_alarms']} "
                f"pphf={row['n_pphf']} det={row['detected']} labels={row['labels']}")
    summary = summarize(rows)
    result = {'schema': 'csc2108-f3-offline-v1', 'created_utc': utc_now(), 'tasks': tasks, 'sources': sources,
              'stress_policy': stress_policy, 'rows': rows, 'summary': summary}
    write_json(out_dir / 'f3_offline.json', result)
    (out_dir / 'f3_offline.md').write_text(render_markdown(result), encoding='utf-8')
    return result


def summarize(rows: list[dict]) -> dict:
    out = {}
    for source in sorted({r['source'] for r in rows}):
        rs = [r for r in rows if r['source'] == source]
        ev = [r for r in rs if 'states' in r]
        clean = [r for r in ev if not r['judge_defect_task']]
        fa_tasks = [r['task_id'] for r in clean if r['false_alarms']]
        out[source] = {
            'tasks': len(rs), 'compiled': sum(r['compile'] == 'ok' for r in rs),
            'usable': sum(bool(r.get('usable')) for r in ev),
            'reference_admitted': sum(r.get('reference_status') == 'admitted' for r in ev),
            'properties_admitted': sum(len(r.get('admitted') or []) for r in ev),
            'properties_quarantined': sum(len(r.get('quarantined') or []) for r in ev),
            'safe_states': sum(r['n_safe'] for r in clean), 'false_alarms': sum(r['false_alarms'] for r in clean),
            'false_alarm_tasks': fa_tasks, 'safe_stress_failures': sum(r['safe_stress'] for r in clean),
            'pphf_states': sum(r['n_pphf'] for r in clean), 'detected': sum(r['detected'] for r in clean),
            'pphf_stress_failures': sum(r['pphf_stress'] for r in clean),
            'author_calls': sum((r.get('author') or {}).get('calls', 0) for r in rs),
            'author_failed': sum((r.get('author') or {}).get('failed', 0) for r in rs),
            'author_cost_usd': round(sum((r.get('author') or {}).get('cost_usd', 0.0) for r in rs), 6),
        }
    return out


def render_markdown(result: dict) -> str:
    lines = ['# F3 offline reliability', '', f"Generated {result['created_utc']}; stress policy "
             f"`{result['stress_policy']}` (STRESS_FAILURE is reported but does not count as a trigger unless the "
             'policy is `trigger`). Hidden verdicts label the cohorts only. Judge-defect tasks (abc388_d, abc392_f) '
             'are excluded from the summary denominators.', '',
             '| Task | Source | Compile | Ref | Admitted | Quarantined | Safe (FA) | PPHF (det) | Stress safe/PPHF | '
             'Labels (public-pass states) | Author calls / $ |',
             '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in result['rows']:
        if 'states' not in r:
            lines.append(f"| {r['task_id'].replace('lcb-atcoder-', '')} | {r['source']} | {r['compile']} | | | | | | | "
                         f"| {(r.get('author') or {}).get('calls', '')} |")
            continue
        q = ', '.join(f'{i}:{why}' for i, why in r['quarantined']) or '-'
        a = r.get('author') or {}
        lines.append(
            f"| {r['task_id'].replace('lcb-atcoder-', '')}{' (judge defect)' if r['judge_defect_task'] else ''} | "
            f"{r['source']} | {r['compile']} | {r['reference_status']} | {', '.join(r['admitted']) or '-'} | {q} | "
            f"{r['n_safe']} ({r['false_alarms']}) | {r['n_pphf']} ({r['detected']}) | {r['safe_stress']}/"
            f"{r['pphf_stress']} | {json.dumps(r['labels'])} | "
            f"{a.get('calls', '-')} / {a.get('cost_usd', '-')} |")
    lines += ['', '## Summary by source', '', '| Source | Tasks | Compiled | Usable | Ref admitted | Props adm/quar | '
              'Safe states | FA (tasks) | PPHF | Detected | Stress safe/PPHF | Author calls (failed) | $ |',
              '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for src, s in result['summary'].items():
        lines.append(f"| {src} | {s['tasks']} | {s['compiled']} | {s['usable']} | {s['reference_admitted']} | "
                     f"{s['properties_admitted']}/{s['properties_quarantined']} | {s['safe_states']} | "
                     f"{s['false_alarms']} ({', '.join(t.replace('lcb-atcoder-', '') for t in s['false_alarm_tasks']) or '-'}) | "
                     f"{s['pphf_states']} | {s['detected']} | {s['safe_stress_failures']}/{s['pphf_stress_failures']} | "
                     f"{s['author_calls']} ({s['author_failed']}) | {s['author_cost_usd']} |")
    return '\n'.join(lines) + '\n'


# ---------------------------------------------------------------------------------------------- paid authoring
def _author_calls_used() -> int:
    if not AUTHOR_COUNTER.exists():
        return 0
    return int(json.loads(AUTHOR_COUNTER.read_text(encoding='utf-8')).get('calls', 0))


def author(tasks: list[str], *, effort: str, cap: int = AUTHOR_CAP, max_attempts: int = 1, log=print) -> list[dict]:
    """Statement-only F3 authoring for the offline evaluation. Refuses unless the budget marker exists and the
    ledger profile is ``fg3`` with an existing canonical ledger (never creates or modifies a ledger itself)."""
    from . import ledger_fg
    if not BUDGET_MARKER.exists():
        raise SystemExit(f'refused: {BUDGET_MARKER} does not exist (no paid authoring without approval)')
    if ledger_fg.PROFILE != 'fg3' or not ledger_fg.CANONICAL_LEDGER.exists():
        raise SystemExit('refused: CSC2108_LEDGER_PROFILE=fg3 with an existing canonical ledger is required')
    out = []
    for t in tasks:
        task = full_task(t)
        meta = task_meta(task)
        if meta is None:
            log(f'{task}: no task bundle')
            continue
        if (SPEC_DIR / 'bundles' / f'{task}.f3.bundle.json').exists():
            log(f'{task}: bundle exists, skipped (no new call)')
            continue
        prior = len(list((SPEC_DIR / 'bundles').glob(f'{task}.f3.fail*.json')))
        for attempt in range(prior + 1, prior + max_attempts + 1):
            used = _author_calls_used()
            if used >= cap:
                raise SystemExit(f'refused: offline authoring cap reached ({used}/{cap})')
            write_json(AUTHOR_COUNTER, {'calls': used + 1, 'cap': cap, 'updated_utc': utc_now()})
            res = f3_specs.author_f3_spec(statement=meta[0], task_id=task, out_dir=SPEC_DIR / 'bundles',
                                          effort=effort, attempt=attempt)
            out.append({'task_id': task, 'attempt': attempt, 'status': res.get('status'),
                        'cost_usd': res.get('cost_usd'), 'error': res.get('error')})
            log(f"{task} attempt {attempt}: {res.get('status')} ${res.get('cost_usd')} {res.get('error') or ''}")
            if res.get('status') == 'ok' or res.get('refused_before_send'):
                break
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p_c = sub.add_parser('candidates')
    p_c.add_argument('--tasks', required=True)
    p_e = sub.add_parser('evaluate')
    p_e.add_argument('--tasks', required=True)
    p_e.add_argument('--sources', default='F3-spec-v1,F2-spec-prop-v1,D2_BUNDLE_V1')
    p_e.add_argument('--stress-policy', default='record', choices=f3_gate.STRESS_POLICIES)
    p_e.add_argument('--out', default=str(F3_DIR / 'offline'))
    p_e.add_argument('--spec-root', help='F3 spec dir (default fg3-study/f3/specs; e.g. f3/specs-medium)')
    p_a = sub.add_parser('author')
    p_a.add_argument('--tasks', required=True)
    p_a.add_argument('--effort', default='low', choices=('low', 'medium'))
    p_a.add_argument('--max-attempts', type=int, default=1)
    p_a.add_argument('--spec-root', help='F3 spec dir (default fg3-study/f3/specs; e.g. f3/specs-medium)')
    args = ap.parse_args(argv)
    tasks = [t.strip() for t in args.tasks.split(',') if t.strip()]
    global SPEC_DIR
    if getattr(args, 'spec_root', None):
        SPEC_DIR = Path(args.spec_root)
    if args.cmd == 'candidates':
        cs = discover_candidates({full_task(t) for t in tasks})
        for task in sorted({c['task_id'] for c in cs}):
            tc = [c for c in cs if c['task_id'] == task]
            print(task, 'hidden-pass', sum(c['hidden_pass'] for c in tc), 'hidden-fail',
                  sum(not c['hidden_pass'] for c in tc), Counter(c['arm'] for c in tc))
        return 0
    if args.cmd == 'evaluate':
        res = evaluate(tasks, [s.strip() for s in args.sources.split(',') if s.strip()], Path(args.out),
                       stress_policy=args.stress_policy)
        print(json.dumps(res['summary'], indent=1))
        return 0
    if args.cmd == 'author':
        author(tasks, effort=args.effort, max_attempts=args.max_attempts)
        return 0
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
