"""GPU wall-time and API request/USD estimates for FG3 benchmark arms (expected and reservation, separately).

    E:\\CSC2108Local\\.venv\\Scripts\\python.exe -m fg.bench_estimates --tasks 60 --seeds 3 [--arms A B C F3-verify G3-replan ...]

Every constant is measured, with its source:

* official final-main (60 tasks x 3 seeds, Ollama 0.40.17, RTX 4080 SUPER): ``results/final-main/report/runs.csv`` and
  ``results/final-main/study/api-ledger.json``. Per-attempt wall mean: A 71.7 s, B 20.7 s, C 50.3 s (medians 42.0 /
  12.0 / 15.8 s). C public-failure rate 21.7 % (39/180), C final public pass 82.2 %, C PPHF 19/180. B: 3.17
  requests/attempt (161/180 runs used 3, max 8; bootstrap p99.9 of a 180-run total = 600), $0.01028 standard per
  attempt, conservative ledger cost $0.0225 per coder request. plan-v1: $0.00951 standard, $0.0571 conservative.
* FG2 (``results/fg2-exploration/runs.analysis.json``, ``api-ledger-fg2.sanitized.json``): pilot population wall
  ratio to live C (non-triggered states carried as C): G2-replan 0.63, G2-refresh 0.69, G2-sham 0.92, F2-replan 1.20,
  F2-blind-pass 1.39. Per request (standard / conservative): G2-replan $0.01387 / $0.0832, G2-refresh $0.01117 /
  $0.0670, F2-replan $0.01235 / $0.0741, F2-blind $0.01301 / $0.0780, F2-spec-prop $0.01388 / $0.0833.

The F3/G3 arms are frozen later; their rates here are FG2-like placeholders (trigger = C public-failure rate for G,
lazy spec at the first public pass + review rate for F) and must be replaced by the frozen pilot rates at freeze.
"""
import argparse
import json
import math
from pathlib import Path

C_WALL = 50.3
WALL = {'A': 71.7, 'B': 20.7, 'C': C_WALL}
PLAN = {'std': 0.00951, 'cons': 0.0571}
B = {'req_exp': 3.17, 'req_res': 4.5, 'std_att': 0.01028, 'cons_req': 0.0225}
C_PUBLIC_FAIL, C_PUBLIC_PASS, C_PPHF = 39 / 180, 148 / 180, 19 / 180

# kind -> (wall ratio to C, mid-run calls per attempt expected, reservation, std $/call, cons $/call,
#          per-task spec calls expected, reservation, uses plan-v1)
KINDS = {
    'A': dict(gpu=True, wall=WALL['A'], plan=False),
    'B': dict(gpu=False, wall=WALL['B'], plan=False),
    'C': dict(gpu=True, wall=C_WALL, plan=True),
    'G': dict(gpu=True, wall=C_WALL * 1.0, plan=True, calls_exp=C_PUBLIC_FAIL, calls_res=0.5, std=0.01387, cons=0.0832),
    'G-sham': dict(gpu=True, wall=C_WALL * 1.0, plan=True),
    'F': dict(gpu=True, wall=C_WALL * 1.25, plan=True, calls_exp=0.15, calls_res=0.30, std=0.01235, cons=0.0741,
              spec_exp=0.92, spec_res=1.10, spec_std=0.01388, spec_cons=0.0833),
    'F-audit': dict(gpu=True, wall=C_WALL * 1.4, plan=True, calls_exp=C_PUBLIC_PASS, calls_res=1.0, std=0.01301,
                    cons=0.0780),
}
PER_ATTEMPT_CAP_SECONDS = 600 + 60  # frozen local budget + container/setup; excluded frontier waits come on top
HIDDEN_SCORING_SECONDS_PER_ATTEMPT = 2.3  # official: 900 attempts scored in ~35 min


def kind_of(arm):
    if arm in ('A', 'B', 'C'):
        return arm
    low = arm.lower()
    if arm.startswith('G'):
        return 'G-sham' if 'sham' in low else 'G'
    if arm.startswith('F'):
        return 'F-audit' if ('audit' in low or 'blind-pass' in low) else 'F'
    return 'C'


def arm_estimate(arm, n_tasks, seeds):
    k = KINDS[kind_of(arm)]
    att = n_tasks * seeds
    out = {'arm': arm, 'kind': kind_of(arm), 'attempts': att, 'lane': 'gpu' if k['gpu'] else 'api',
           'wall_hours': round(att * k['wall'] / 3600, 2), 'uses_plan_v1': k['plan']}
    if out['kind'] == 'B':
        req_e, req_r = att * B['req_exp'], att * B['req_res']
        out |= {'requests_expected': math.ceil(req_e), 'requests_reservation': math.ceil(req_r),
                'std_usd_expected': round(att * B['std_att'], 2),
                'cons_usd_expected': round(req_e * B['cons_req'], 2),
                'cons_usd_reservation': round(req_r * B['cons_req'] * 1.5, 2)}
        return out
    calls_e = att * k.get('calls_exp', 0)
    calls_r = att * k.get('calls_res', 0)
    spec_e = n_tasks * k.get('spec_exp', 0)
    spec_r = n_tasks * k.get('spec_res', 0)
    out |= {'requests_expected': math.ceil(calls_e + spec_e), 'requests_reservation': math.ceil(calls_r + spec_r),
            'std_usd_expected': round(calls_e * k.get('std', 0) + spec_e * k.get('spec_std', 0), 2),
            'cons_usd_expected': round(calls_e * k.get('cons', 0) + spec_e * k.get('spec_cons', 0), 2),
            'cons_usd_reservation': round((calls_r * k.get('cons', 0) + spec_r * k.get('spec_cons', 0)) * 1.5, 2)}
    return out


def plan_estimate(n_tasks):
    return {'arm': 'plan-v1 (shared by C/F/G)', 'requests_expected': n_tasks, 'requests_reservation': n_tasks + 3,
            'std_usd_expected': round(n_tasks * PLAN['std'], 2), 'cons_usd_expected': round(n_tasks * PLAN['cons'], 2),
            'cons_usd_reservation': round((n_tasks + 3) * 0.3885, 2)}  # official max single plan cons cost


def table(arms, n_tasks=60, seeds=3):
    rows = [arm_estimate(a, n_tasks, seeds) for a in arms]
    if any(r['uses_plan_v1'] for r in rows):
        rows.append(plan_estimate(n_tasks))
    keys = ('requests_expected', 'requests_reservation', 'std_usd_expected', 'cons_usd_expected', 'cons_usd_reservation')
    total = {k: round(sum(r.get(k, 0) for r in rows), 2) for k in keys}
    total['gpu_hours'] = round(sum(r.get('wall_hours', 0) for r in rows if r.get('lane') == 'gpu'), 2)
    total['api_lane_hours'] = round(sum(r.get('wall_hours', 0) for r in rows if r.get('lane') == 'api'), 2)
    total['hidden_scoring_hours'] = round(sum(r.get('attempts', 0) for r in rows) * HIDDEN_SCORING_SECONDS_PER_ATTEMPT
                                          / 3600, 2)
    return rows, total


def outstanding(spec):
    """A spec still needs (re)running: no result.json, or a result ``fg.bench.classify`` does not call 'done'
    (retryable infra or a ledger refusal, which is rerun after an approved raise)."""
    result = Path(spec['output']) / 'result.json'
    if not result.is_file():
        return True
    from .bench import classify
    try:
        return classify(json.loads(result.read_text(encoding='utf-8'))) != 'done'
    except (OSError, ValueError):
        return True


def reservation_for_specs(specs):
    """Planned reservation for the outstanding specs (preflight): requests and conservative USD (+1 pending bound).
    Outstanding = no result yet, or an infra / ledger-refused result that the launcher will rerun."""
    todo = [s for s in specs if outstanding(s)]
    reqs = usd = 0.0
    plans_missing = {s['plan'] for s in todo if s.get('plan') and not Path(s['plan']).is_file()}
    for s in todo:
        e = arm_estimate(s['arm'], 1, 1)
        reqs += e.get('requests_reservation', 0) if e['kind'] != 'F' else 0.30
        usd += e.get('cons_usd_reservation', 0) if e['kind'] != 'F' else 0.30 * 0.0741 * 1.5
    tasks_f = {s['task_id'] for s in todo if kind_of(s['arm']) == 'F'}
    reqs += len(tasks_f) * 1.10 + len(plans_missing)
    usd += len(tasks_f) * 1.10 * 0.0833 * 1.5 + len(plans_missing) * 0.3885
    return {'requests': math.ceil(reqs), 'usd_conservative': round(usd + 0.50, 2), 'attempts': len(todo),
            'plans_to_author': len(plans_missing)}


def markdown(rows, total):
    head = ('| Arm | Lane | Attempts | Wall h (expected) | Req expected | Req reservation | Std $ expected | '
            'Cons $ expected | Cons $ reservation |\n|---|---|---:|---:|---:|---:|---:|---:|---:|\n')
    body = ''.join(f"| {r['arm']} | {r.get('lane', '-')} | {r.get('attempts', '-')} | {r.get('wall_hours', '-')} | "
                   f"{r['requests_expected']} | {r['requests_reservation']} | {r['std_usd_expected']} | "
                   f"{r['cons_usd_expected']} | {r['cons_usd_reservation']} |\n" for r in rows)
    tail = (f"| **Total** | | | GPU {total['gpu_hours']} / API lane {total['api_lane_hours']} | "
            f"{total['requests_expected']} | {total['requests_reservation']} | {total['std_usd_expected']} | "
            f"{total['cons_usd_expected']} | {total['cons_usd_reservation']} |\n")
    return head + body + tail


def main(argv=None):
    p = argparse.ArgumentParser(prog='fg.bench_estimates')
    p.add_argument('--tasks', type=int, default=60)
    p.add_argument('--seeds', type=int, default=3)
    p.add_argument('--arms', nargs='+', default=['A', 'B', 'C', 'F3-verify', 'G3-replan'])
    p.add_argument('--json', action='store_true')
    args = p.parse_args(argv)
    rows, total = table(args.arms, args.tasks, args.seeds)
    print(json.dumps({'rows': rows, 'total': total}, indent=1) if args.json else markdown(rows, total)
          + f"\nhidden scoring ~{total['hidden_scoring_hours']} h")


if __name__ == '__main__':
    main()
