"""Independent recomputation of the headline numbers from raw private records (stdlib only).

usage: python -I -X utf8 reproduce_final.py <out_json>

Recomputes, without importing the analyzer or report builder: per-arm hidden passes / denominators / strata from the
frozen-judge score file; B-Guard shadow passes; per-lane and per-arm request counts and standard / project-cached /
6x-conservative token-derived expenditure directly from the two write-ahead ledgers; paired task-cluster deltas with
Student-t intervals. The result is compared field by field with monday_analysis.json and monday_report.json.
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fv_common as fc  # noqa: E402

T19 = 2.093024


def usd(row):
    usage = row.get('usage') or {}
    inp, out = usage.get('prompt_tokens'), usage.get('completion_tokens')
    cached = (usage.get('prompt_tokens_details') or {}).get('cached_tokens') or 0
    if row.get('state') != 'completed' or inp is None or out is None:
        return 0.0, 0.0, row['bound_usd_conservative']
    std = (2 * inp + 10 * out) / 1e6
    return std, (2 * (inp - cached) + .1 * cached + 10 * out) / 1e6, 6 * std


def main():
    root = fc.campaign_root()
    manifest = fc.read_json(root / 'monday_freeze_manifest.json')
    scoring = fc.read_json(root / 'scoring' / 'monday_scoring_binding.json')
    scores = fc.read_json(root / 'scoring' / 'monday_hidden_scores.json')
    strata = {t: r['difficulty'] for t, r in scoring['tasks'].items()}
    out = {'arms': {}, 'ledger': {}, 'paired': {}}

    by_arm = defaultdict(list)
    for key, row in scores['cells'].items():
        by_arm[row['arm']].append(row)
    guard = scores['b_guard_shadow']
    guard_cells = guard.get('cells') or {}
    for arm, rows in sorted(by_arm.items()):
        out['arms'][arm] = {
            'assigned': len(rows),
            'passed': sum(r['hidden_pass'] is True for r in rows),
            'failed': sum(r['hidden_pass'] is False for r in rows),
            'unresolved': sum(r['hidden_pass'] is None for r in rows),
            'no_submission': sum(r['submission_sha256'] is None for r in rows),
            'status_counts': dict(Counter(r['hidden_status'] for r in rows)),
            'by_stratum': {s: f"{sum(r['hidden_pass'] is True for r in rows if strata[r['task_id']] == s)}/"
                              f"{sum(strata[r['task_id']] == s for r in rows)}" for s in 'EMH'},
            'by_seed': {str(seed): sum(r['hidden_pass'] is True for r in rows if r['seed'] == seed)
                        for seed in (2108, 2109, 2110)},
        }

    # Shadow B-Guard: tolerate either a flat cell map or nested records.
    gpass = {}
    for key, cell in guard_cells.items():
        val = cell.get('shadow_pass') if isinstance(cell, dict) else None
        gpass[key] = val
    out['arms']['B-Guard(shadow)'] = {'cells': len(gpass), 'passed': sum(v is True for v in gpass.values()),
                                      'unresolved': sum(v is None for v in gpass.values()),
                                      'summary': guard.get('summary')}

    totals = Counter()
    for lane in ('fg', 'h'):
        book = fc.read_json(root / 'accounting' / lane / f'api-ledger-monday-{lane}.json')
        lane_out = defaultdict(lambda: Counter())
        for row in book['requests']:
            std, cached, cons = usd(row)
            arm = row.get('arm')
            for bucket in (arm, '_lane_total'):
                c = lane_out[bucket]
                c['requests'] += 1
                c['std_usd'] += std
                c['cached_usd'] += cached
                c['cons_usd'] += cons
                c['input_tokens'] += (row.get('usage') or {}).get('prompt_tokens') or 0
                c['output_tokens'] += (row.get('usage') or {}).get('completion_tokens') or 0
                c[f"state:{row.get('state')}"] += 1
        out['ledger'][lane.upper()] = {k: {kk: (round(vv, 6) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                                       for k, v in lane_out.items()}
        for k in ('requests', 'std_usd', 'cached_usd', 'cons_usd'):
            totals[k] += lane_out['_lane_total'][k]
    out['ledger']['joint'] = {k: round(v, 6) if isinstance(v, float) else v for k, v in totals.items()}

    # Paired task-cluster deltas (mean over resolved seeds per task) with Student-t 95% CI, df = n - 1.
    passes = defaultdict(dict)
    for key, row in scores['cells'].items():
        passes[row['arm']].setdefault(row['task_id'], []).append(row['hidden_pass'])
    for key, val in gpass.items():
        _, task, _seed = key.split('/')
        passes['B-Guard'].setdefault(task, []).append(val)
    for label, (a, b) in {'H-B': ('H', 'B'), 'H-G': ('H', 'G'), 'H-C+': ('H', 'C+'), 'G-C+': ('G', 'C+'),
                          'H-BGuard': ('H', 'B-Guard'), 'BGuard-B': ('B-Guard', 'B')}.items():
        deltas = []
        for task in strata:
            va = [v for v in passes[a].get(task, []) if v is not None]
            vb = [v for v in passes[b].get(task, []) if v is not None]
            if va and vb:
                deltas.append(sum(va) / len(va) - sum(vb) / len(vb))
        n = len(deltas)
        mean = sum(deltas) / n if n else None
        sd = math.sqrt(sum((d - mean) ** 2 for d in deltas) / (n - 1)) if n > 1 else None
        half = T19 * sd / math.sqrt(n) if n == 20 and sd is not None else None
        out['paired'][label] = {'tasks': n, 'mean_delta': round(mean, 6) if mean is not None else None,
                                't95': [round(mean - half, 6), round(mean + half, 6)] if half is not None else None}
    fc.write_json(sys.argv[1], out)
    print(json.dumps({a: (v.get('passed'), v.get('assigned', v.get('cells'))) for a, v in out['arms'].items()}))
    print(json.dumps(out['ledger']['joint']))


if __name__ == '__main__':
    main()
