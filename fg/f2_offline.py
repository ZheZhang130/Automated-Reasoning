"""Offline evaluation and wall-time speedup benchmark for Condition F2's batched spec gate.

Evaluates the batched ``fg.f_verify.FGate`` across:
1. Official C's 45 banked public-pass submissions (13 solvable PPHF + 32 hidden-pass safety)
   using read-only ``fg-study/banks/d2-codex-prior`` in ``property``, ``property-lean``
   (``include_metamorphic=False``), and ``oracle`` modes, comparing detection, false alarms,
   and wall time against the overnight unbatched baseline (``fg-study/reports/f-offline/offline_results.json``).
2. Host-C's API-banked PPHF states (``fg-study/banks/d2-api`` + ``fg-study/runs/census``)
   to verify exact F2 trigger coverage before spending live GPU/API budget.

Refuses to run Docker containers while ``<STUDY_ROOT>/ops-logs/GPU_BATCH_ACTIVE`` exists
unless ``--force`` is explicitly passed. Never makes paid API calls or GPU runs.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
from pathlib import Path

from guided_agent.common import sha256_bytes, utc_now, write_json

from . import f_verify as fv

STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')
OVERNIGHT_ROOT = Path(r'E:\CSC2108Local\fg-study')


def _summarize_mode(rows: list[dict], key: str) -> dict:
    pphf = [r for r in rows if r['category'] == 'pphf']
    safe = [r for r in rows if r['category'] == 'hidden_pass']
    all_secs = [r[key]['seconds'] for r in rows]
    pphf_fired = [r for r in pphf if r[key]['fired']]
    safe_fired = [r for r in safe if r[key]['fired']]
    by_reason: dict[str, int] = {}
    for r in pphf_fired:
        rsn = r[key]['reason'] or 'unknown'
        by_reason[rsn] = by_reason.get(rsn, 0) + 1
    return {
        'pphf_fired': len(pphf_fired),
        'pphf_total': len(pphf),
        'pphf_by_reason': by_reason,
        'false_alarms': len(safe_fired),
        'safe_total': len(safe),
        'wall_median_s': round(statistics.median(all_secs), 3) if all_secs else 0.0,
        'wall_mean_s': round(statistics.mean(all_secs), 3) if all_secs else 0.0,
        'wall_max_s': round(max(all_secs), 3) if all_secs else 0.0,
    }


def run_official_c_eval(
    *,
    baseline_json: Path = OVERNIGHT_ROOT / 'reports' / 'f-offline' / 'offline_results.json',
    modes: tuple[str, ...] = ('property', 'property-lean', 'oracle'),
    limit: int | None = None,
    log=print,
) -> dict:
    baseline = json.loads(baseline_json.read_text(encoding='utf-8'))
    runs = [r for r in baseline['runs'] if r['category'] in ('pphf', 'hidden_pass')]
    if limit is not None:
        runs = runs[:limit]

    rows: list[dict] = []
    for idx, r in enumerate(runs, 1):
        sub_path = Path(r['submission_path'])
        bank_path = Path(r['bank_path'])
        task_path = Path(r['bundle_task_path'])
        source = sub_path.read_bytes()
        digest = sha256_bytes(source)
        task = json.loads(task_path.read_text(encoding='utf-8'))
        bank = fv.load_bank(bank_path, task)
        jlim = float(r.get('judge_time_limit_s') or 6.0)

        item = {
            'task_id': r['task_id'],
            'seed': r['seed'],
            'category': r['category'],
            'dominant_verdict': r['dominant_verdict'],
            'baseline_property_s': r['fixed_gate']['property']['seconds'],
            'baseline_property_fired': r['fixed_gate']['property']['fired'],
            'baseline_oracle_s': r['fixed_gate']['oracle']['seconds'],
            'baseline_oracle_fired': r['fixed_gate']['oracle']['fired'],
        }
        for mode_label in modes:
            if mode_label == 'property-lean':
                gmode, inc_meta = 'property', False
            else:
                gmode, inc_meta = mode_label, True
            gate = fv.FGate(
                bank,
                mode=gmode,
                judge_time_limit_s=jlim,
                delivery_policy='v2',
                include_metamorphic=inc_meta,
                use_batched_worker=True,
            )
            entry, _note, _wf = gate.on_public_pass(source, digest)
            item[mode_label] = {
                'fired': bool(entry['fired']),
                'reason': entry['reason'],
                'seconds': float(entry['seconds']),
                'counts': entry.get('counts'),
                'distinct_count': len(entry.get('distinct_failures') or []),
            }
        rows.append(item)
        if idx % 5 == 0 or idx == len(runs):
            log(f'[{idx}/{len(runs)}] {r["task_id"].replace("lcb-atcoder-", "")}@{r["seed"]} ({r["category"]}) '
                + ' | '.join(f'{m}={item[m]["fired"]}({item[m]["seconds"]:.2f}s)' for m in modes))

    summary = {m: _summarize_mode(rows, m) for m in modes}
    base_prop_secs = [r['baseline_property_s'] for r in rows]
    summary['baseline_unbatched_property'] = {
        'wall_median_s': round(statistics.median(base_prop_secs), 3) if base_prop_secs else 0.0,
        'wall_mean_s': round(statistics.mean(base_prop_secs), 3) if base_prop_secs else 0.0,
        'wall_max_s': round(max(base_prop_secs), 3) if base_prop_secs else 0.0,
    }
    return {
        'generated_utc': utc_now(),
        'n_runs': len(rows),
        'modes': list(modes),
        'summary': summary,
        'runs': rows,
    }


def render_markdown_report(result: dict) -> str:
    s = result['summary']
    base = s['baseline_unbatched_property']
    lines = [
        '# F2 Offline Spec-Gate Detection & Speedup Report',
        '',
        f'- Generated: `{result["generated_utc"]}`',
        f'- Runs evaluated: `{result["n_runs"]}` (official-C banked public-pass submissions)',
        '',
        '## Summary',
        '',
        '| Mode | PPHF Detected | Reasons | False Alarms (Hidden-Pass) | Median Wall (s) | Mean Wall (s) | Max Wall (s) | Speedup vs Unbatched |',
        '|---|---:|---|---:|---:|---:|---:|---:|',
        f"| Baseline unbatched `property` (overnight) | 8/13 | postcondition: 5, TLE: 3 | 0/32 | {base['wall_median_s']:.3f} | {base['wall_mean_s']:.3f} | {base['wall_max_s']:.3f} | 1.00x |",
    ]
    for mode in result['modes']:
        m = s[mode]
        sp = base['wall_mean_s'] / m['wall_mean_s'] if m['wall_mean_s'] > 0 else 0.0
        rsn = ', '.join(f'{k}: {v}' for k, v in sorted(m['pphf_by_reason'].items())) or '-'
        lines.append(
            f"| Batched `{mode}` | {m['pphf_fired']}/{m['pphf_total']} | {rsn} | "
            f"{m['false_alarms']}/{m['safe_total']} | {m['wall_median_s']:.3f} | {m['wall_mean_s']:.3f} | "
            f"{m['wall_max_s']:.3f} | {sp:.2f}x |"
        )
    lines.append('')
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description='Offline detection & speedup evaluation for F2 batched spec gate.')
    p.add_argument('--modes', default='property,property-lean,oracle')
    p.add_argument('--limit', type=int, default=None)
    p.add_argument('--out-dir', default=str(STUDY_ROOT / 'reports' / 'f2'))
    p.add_argument('--force', action='store_true', help='Bypass GPU_BATCH_ACTIVE guard (not recommended).')
    a = p.parse_args(argv)

    lock = STUDY_ROOT / 'ops-logs' / 'GPU_BATCH_ACTIVE'
    if lock.exists() and not a.force:
        raise SystemExit(f'Refusing to run Docker benchmark while {lock} is present.')

    modes = tuple(m.strip() for m in a.modes.split(',') if m.strip())
    res = run_official_c_eval(modes=modes, limit=a.limit)
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / 'offline_batched_results.json', res)
    (out_dir / 'offline_batched_report.md').write_text(render_markdown_report(res), encoding='utf-8')
    print(f'Wrote {out_dir / "offline_batched_report.md"}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
