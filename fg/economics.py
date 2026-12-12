"""Cold-start and amortized frontier economics for C, F and G arms (python -m fg.economics BATCH [BATCH ...]).

Costs are token-derived (usage x list price), not invoices. Upfront artifacts (C plan, F bank) are counted once per
task: cold = one attempt pays the whole artifact; amortized = the artifact is shared by the official 3 seeds.
Per-attempt G calls are paid only by triggered attempts. Replayed (cached) artifacts cost 0 in the run record; their
original cost is used here so a replay never makes an arm look cheaper than a fresh draw.
"""
import json
import os
import statistics
import sys
from collections import defaultdict
from pathlib import Path

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
SEEDS = 3
B_OFFICIAL_PER_ATTEMPT = 1.8496 / 180  # historical context only (official B, same model, different cohort)


def plan_cost(task_id):
    art = json.loads((STUDY / 'guidance' / 'final-plans' / f'{task_id}.plan-v1.api.json').read_text(encoding='utf-8'))
    return float(art.get('cost_usd') or 0.0)


def bank_cost(task_id):
    p = STUDY / 'banks' / 'd2-api-bundles' / f'{task_id}.bundle.json'
    return float(json.loads(p.read_text(encoding='utf-8')).get('cost_usd') or 0.0) if p.exists() else None


def g_cost(record):
    resp = (record.get('g') or {}).get('response') or {}
    cost = resp.get('cost_usd')
    if cost in (None, 0.0) and resp.get('original_cost_usd') is not None:
        cost = resp['original_cost_usd']
    return float(cost or 0.0)


def summarize(batches):
    per_arm = defaultdict(list)
    for batch in batches:
        for rp in sorted((STUDY / 'runs' / batch).glob('*/result.json')):
            rec = json.loads(rp.read_text(encoding='utf-8'))
            ev_path = rp.parent.parent / 'eval' / f"{rec['run_id']}.json"
            ev = json.loads(ev_path.read_text(encoding='utf-8')) if ev_path.exists() else {}
            arm, task = rec['arm'], rec['task_id']
            p = plan_cost(task)
            upfront = p + ((bank_cost(task) or 0.0) if arm.startswith('F-') else 0.0)
            run_time = g_cost(rec) if arm.startswith('G-') else 0.0
            per_arm[arm].append({'cold': upfront + run_time, 'amortized': upfront / SEEDS + run_time,
                                 'pass': ev.get('status') == 'pass',
                                 # wall time net of the excluded frontier wait and gate time (audit fix)
                                 'wall': (rec.get('wall_seconds') or 0.0) - (rec.get('frontier_wait_seconds') or 0.0)
                                 - (rec.get('verification_seconds') or 0.0),
                                 'local_net': rec.get('local_coding_seconds_net') or rec.get('local_coding_seconds') or 0,
                                 'frontier_wait': rec.get('frontier_wait_seconds') or 0.0,
                                 'verification': rec.get('verification_seconds') or 0.0})
    rows = []
    for arm, xs in sorted(per_arm.items()):
        passes = sum(x['pass'] for x in xs)
        cold = sum(x['cold'] for x in xs)
        amort = sum(x['amortized'] for x in xs)
        rows.append({'arm': arm, 'runs': len(xs), 'passes': passes,
                     'cold_usd_per_attempt': round(cold / len(xs), 5), 'amortized_usd_per_attempt': round(amort / len(xs), 5),
                     'amortized_usd_per_pass': round(amort / passes, 5) if passes else None,
                     'median_wall_s': round(statistics.median(x['wall'] for x in xs), 1),
                     'median_frontier_wait_s': round(statistics.median(x['frontier_wait'] for x in xs), 1),
                     'median_verification_s': round(statistics.median(x['verification'] for x in xs), 1)})
    return rows


def main(argv):
    rows = summarize(argv)
    print('| Arm | Runs | Passes | Cold $/attempt | Amortized $/attempt | Amortized $/pass | Median net wall s | '
          'Median frontier wait s | Median verification s |')  # wall = net of wait and gate
    print('| --- |' + ' --- |' * 8)
    for r in rows:
        print(f"| {r['arm']} | {r['runs']} | {r['passes']} | {r['cold_usd_per_attempt']:.4f} | "
              f"{r['amortized_usd_per_attempt']:.4f} | {r['amortized_usd_per_pass'] if r['amortized_usd_per_pass'] is not None else '-'} | "
              f"{r['median_wall_s']} | {r['median_frontier_wait_s']} | {r['median_verification_s']} |")
    print(f'\nHistorical context only: official B averaged ${B_OFFICIAL_PER_ATTEMPT:.4f} per attempt on final-main.')


if __name__ == '__main__':
    main(sys.argv[1:])
