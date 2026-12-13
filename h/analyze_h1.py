"""Master reproducible analyzer and sanitized exporter for CSC2108 H1 experiments.

Reads raw H1 study artifacts (Phase 1 42-task disjoint probe, Phase 2 24-task live
disjoint panel + 10-task 2-seed stability panel + 4-task fidelity panel, C+ live smoke,
T low-effort audit probe, and api-ledger-h1.json), reconciles every paid API request,
computes observed and variance-reduced matched-B statistics (undiscounted, project-cached,
and conservative USD; wall latency p50/mean/p90; local GPU seconds), and writes sanitized
JSON/CSV exports with zero private paths, secrets, raw hidden suites, or reserved IDs.
"""
import ast
import csv
import hashlib
import json
import math
import pathlib
import re
from collections import Counter, defaultdict

from guided_agent.common import REPO, utc_now
from h import policies

STUDY = pathlib.Path(r'E:\CSC2108Local\h1-study')
OUT_DIR = REPO / 'h/docs/h1/exports'

RATE_IN = 2.0 / 1_000_000.0
RATE_CACHED = 0.10 / 1_000_000.0
RATE_OUT = 10.0 / 1_000_000.0
MONDAY_WEIGHTS = {'easy': 0.20, 'medium': 0.40, 'hard': 0.40}


def percentile(values, p):
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None
    if len(vals) == 1:
        return round(float(vals[0]), 3)
    idx = (len(vals) - 1) * (p / 100.0)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return round(float(vals[lo]), 3)
    return round(float(vals[lo] + (vals[hi] - vals[lo]) * (idx - lo)), 3)


def call_costs(calls):
    std = cached = cons = 0.0
    in_tok = c_tok = out_tok = r_tok = 0
    for c in calls or []:
        u = c.get('usage') or {}
        pt = int(u.get('prompt_tokens') or 0)
        ct = int(((u.get('prompt_tokens_details') or {}).get('cached_tokens')) or 0)
        ot = int(u.get('completion_tokens') or 0)
        rt = int(((u.get('completion_tokens_details') or {}).get('reasoning_tokens')) or 0)
        in_tok += pt
        c_tok += ct
        out_tok += ot
        r_tok += rt
        std += pt * RATE_IN + ot * RATE_OUT
        cached += max(0, pt - ct) * RATE_IN + ct * RATE_CACHED + ot * RATE_OUT
        cons += float(c.get('cost_usd_conservative') or (6.0 * (pt * RATE_IN + ot * RATE_OUT)))
    return {
        'requests': len(calls or []),
        'input_tokens': in_tok,
        'cached_tokens': c_tok,
        'output_tokens': out_tok,
        'reasoning_tokens': r_tok,
        'std_usd': round(std, 6),
        'cached_usd': round(cached, 6),
        'cons_usd': round(cons, 6),
    }


def max_loop_depth(code_text: str) -> int:
    try:
        tree = ast.parse(code_text)
    except SyntaxError:
        return -1

    def walk(node, depth):
        best = depth
        for child in ast.iter_child_nodes(node):
            nd = depth + (1 if isinstance(child, (ast.For, ast.AsyncFor, ast.While)) else 0)
            best = max(best, walk(child, nd))
        return best

    return walk(tree, 0)


def max_constraint_log10(statement: str) -> float:
    """Rough deployable parser of largest numeric constraint bound in statement."""
    best = 0.0
    for m in re.finditer(r'10\s*\^\s*\{?\s*(\d+)\s*\}?', statement):
        best = max(best, float(m.group(1)))
    for m in re.finditer(r'(\d+)\s*(?:\\times|\*|x)\s*10\s*\^\s*\{?\s*(\d+)\s*\}?', statement):
        val = float(m.group(1)) * (10.0 ** int(m.group(2)))
        if val > 0:
            best = max(best, math.log10(val))
    for m in re.finditer(r'\b(\d{4,12})\b', statement):
        v = int(m.group(1))
        if v not in (998244353, 1000000007):
            best = max(best, math.log10(v))
    return round(best, 2)


def load_diff_map():
    m = {}
    for p in (
        STUDY / 'work/firewall/consumed_allowlist.json',
        STUDY / 'work/c_plus_smoke/disjoint_consumed_inventory.json',
    ):
        if p.is_file():
            data = json.loads(p.read_text(encoding='utf-8'))
            for r in data.get('tasks') or []:
                if isinstance(r, dict) and r.get('task_id') and r.get('difficulty'):
                    m[r['task_id']] = r['difficulty']
    return m


def load_statement(tid: str) -> str:
    tj = STUDY / 'staged' / tid / 'bundle/task.json'
    if tj.is_file():
        d = json.loads(tj.read_text(encoding='utf-8'))
        for k in ('statement', 'problem_statement', 'prompt'):
            if isinstance(d.get(k), str) and d[k].strip():
                return d[k]
    return ''


def load_live_rows(batch: str, tasks, modes, seeds):
    diff_map = load_diff_map()
    by_mode = {}
    for mode in modes:
        rows = []
        for tid in tasks:
            diff = diff_map.get(tid, '?')
            for seed in seeds:
                d = STUDY / 'runs' / batch / mode / f'{tid}-s{seed}'
                rec = json.loads((d / 'record.json').read_text(encoding='utf-8'))
                sc = json.loads((d / 'hidden-score.json').read_text(encoding='utf-8'))
                scores = sc.get('scores') or {}
                sub_v = (scores.get('submission') or {}).get('verdict') or {}
                loc = rec.get('local') or {}
                fr = rec.get('frontier') or {}
                calls = fr.get('calls') or []
                costs = call_costs(calls)

                shadow = rec.get('b_guard_shadow') or fr.get('b_guard_shadow') or {}
                shadow_fired = bool(shadow or ('b_guard_shadow' in scores))
                shadow_pass = None
                shadow_costs = None
                shadow_same_hash = None
                if mode == 'B-live':
                    if shadow_fired:
                        sv = (scores.get('b_guard_shadow') or scores.get('submission') or {}).get('verdict') or {}
                        shadow_pass = sv.get('status') == 'pass'
                        shadow_costs = call_costs(calls[:2])
                        shadow_same_hash = (shadow.get('source_sha256') == rec.get('submission_sha256'))
                    else:
                        shadow_pass = sub_v.get('status') == 'pass'
                        shadow_costs = costs
                        shadow_same_hash = True

                # Check AST / strict diagnostics if local accepted
                code_lines = None
                loop_d = None
                c_log10 = None
                if rec.get('accepted_stage') == 'local' and (d / 'submission.py').is_file():
                    code = (d / 'submission.py').read_text(encoding='utf-8')
                    code_lines = len(code.splitlines())
                    loop_d = max_loop_depth(code)
                    c_log10 = max_constraint_log10(load_statement(tid))

                rows.append({
                    'batch': batch, 'task_id': tid, 'seed': seed, 'difficulty': diff, 'mode': mode,
                    'exit_status': rec.get('exit_status'), 'error_category': rec.get('error_category'),
                    'accepted_stage': rec.get('accepted_stage'),
                    'infra_retries': rec.get('infra_retries', 0),
                    'local_actions': loc.get('actions'),
                    'local_first_reply_tokens': loc.get('first_reply_tokens'),
                    'local_elapsed_seconds': round(float(loc.get('elapsed_seconds') or 0.0), 3),
                    'local_inference_seconds': round(float(loc.get('inference_seconds') or 0.0), 3),
                    'frontier_exit': fr.get('exit_status'),
                    'frontier_guard_fired': bool(fr.get('exit_status') == 'GuardedEarlyStop' or (fr.get('guard') or {}).get('fired')),
                    'outer_wall_seconds': round(float(rec.get('outer_wall_seconds') or 0.0), 3),
                    'submission_sha256': rec.get('submission_sha256'),
                    'hidden_pass': sub_v.get('status') == 'pass',
                    'hidden_passed': sub_v.get('passed'),
                    'hidden_total': sub_v.get('total'),
                    'verdict_counts': sub_v.get('verdict_counts'),
                    'code_lines': code_lines,
                    'max_loop_depth': loop_d,
                    'max_constraint_log10': c_log10,
                    'costs': costs,
                    'shadow_fired': shadow_fired,
                    'shadow_pass': shadow_pass,
                    'shadow_same_hash': shadow_same_hash,
                    'shadow_costs': shadow_costs,
                })
        by_mode[mode] = rows
    return by_mode


def summarize_live_panel(by_mode, label: str):
    """Compute raw, per-difficulty, Monday-reweighted, and variance-reduced matched-B summaries."""
    b_rows = {(r['task_id'], r['seed']): r for r in by_mode['B-live']}
    arms = {}

    def _agg(rows, cost_fn, pass_fn, req_fn, wall_fn, gpu_fn, extra_fn=None):
        n = len(rows)
        n_pass = sum(1 for r in rows if pass_fn(r))
        std_tot = sum(cost_fn(r)['std_usd'] for r in rows)
        cac_tot = sum(cost_fn(r)['cached_usd'] for r in rows)
        cons_tot = sum(cost_fn(r)['cons_usd'] for r in rows)
        req_tot = sum(req_fn(r) for r in rows)
        walls = [wall_fn(r) for r in rows if wall_fn(r) is not None]
        gpus = [gpu_fn(r) for r in rows]

        by_diff = {}
        for d in ('easy', 'medium', 'hard'):
            dr = [r for r in rows if r['difficulty'] == d]
            dn = len(dr)
            if dn == 0:
                continue
            dp = sum(1 for r in dr if pass_fn(r))
            by_diff[d] = {
                'n': dn, 'pass': dp, 'pass_rate': round(dp / dn, 4),
                'std_usd_per_att': round(sum(cost_fn(r)['std_usd'] for r in dr) / dn, 6),
                'cached_usd_per_att': round(sum(cost_fn(r)['cached_usd'] for r in dr) / dn, 6),
                'req_per_att': round(sum(req_fn(r) for r in dr) / dn, 3),
                'mean_wall_s': round(sum(wall_fn(r) for r in dr) / dn, 2) if all(wall_fn(r) is not None for r in dr) else None,
                'mean_gpu_s': round(sum(gpu_fn(r) for r in dr) / dn, 2),
            }

        mon = None
        if all(d in by_diff for d in ('easy', 'medium', 'hard')):
            mon = {
                'pass_rate': round(sum(MONDAY_WEIGHTS[d] * by_diff[d]['pass_rate'] for d in MONDAY_WEIGHTS), 4),
                'std_usd_per_att': round(sum(MONDAY_WEIGHTS[d] * by_diff[d]['std_usd_per_att'] for d in MONDAY_WEIGHTS), 6),
                'cached_usd_per_att': round(sum(MONDAY_WEIGHTS[d] * by_diff[d]['cached_usd_per_att'] for d in MONDAY_WEIGHTS), 6),
                'req_per_att': round(sum(MONDAY_WEIGHTS[d] * by_diff[d]['req_per_att'] for d in MONDAY_WEIGHTS), 3),
                'mean_gpu_s': round(sum(MONDAY_WEIGHTS[d] * by_diff[d]['mean_gpu_s'] for d in MONDAY_WEIGHTS), 2),
            }

        res = {
            'n': n, 'pass': n_pass, 'pass_rate': round(n_pass / n, 4),
            'requests_total': req_tot, 'req_per_att': round(req_tot / n, 3),
            'std_usd_total': round(std_tot, 6), 'std_usd_per_att': round(std_tot / n, 6),
            'std_usd_per_pass': round(std_tot / n_pass, 6) if n_pass else None,
            'cached_usd_total': round(cac_tot, 6), 'cached_usd_per_att': round(cac_tot / n, 6),
            'cached_usd_per_pass': round(cac_tot / n_pass, 6) if n_pass else None,
            'cons_usd_total': round(cons_tot, 6),
            'wall_mean_s': round(sum(walls) / len(walls), 2) if walls else None,
            'wall_p50_s': percentile(walls, 50),
            'wall_p90_s': percentile(walls, 90),
            'gpu_total_s': round(sum(gpus), 2),
            'gpu_mean_s': round(sum(gpus) / n, 2),
            'by_difficulty': by_diff,
            'monday_reweighted': mon,
        }
        if extra_fn:
            res.update(extra_fn(rows))
        return res

    # 1. B-live
    arms['B-live'] = _agg(
        by_mode['B-live'],
        cost_fn=lambda r: r['costs'],
        pass_fn=lambda r: r['hidden_pass'],
        req_fn=lambda r: r['costs']['requests'],
        wall_fn=lambda r: r['outer_wall_seconds'],
        gpu_fn=lambda r: 0.0,
    )
    # 2. B-Guard (shadow from B-live)
    arms['B-Guard'] = _agg(
        by_mode['B-live'],
        cost_fn=lambda r: r['shadow_costs'],
        pass_fn=lambda r: bool(r['shadow_pass']),
        req_fn=lambda r: r['shadow_costs']['requests'],
        wall_fn=lambda r: None,
        gpu_fn=lambda r: 0.0,
        extra_fn=lambda rows: {
            'guard_fired': sum(1 for r in rows if r['shadow_fired']),
            'same_hash_as_final_b': sum(1 for r in rows if r['shadow_same_hash']),
        },
    )

    # 3. Live H-R and H-P + Variance-Reduced Matched-B Counterfactuals
    for mode in ('H-R', 'H-P'):
        if mode not in by_mode:
            continue
        rows = by_mode[mode]
        arms[mode] = _agg(
            rows,
            cost_fn=lambda r: r['costs'],
            pass_fn=lambda r: r['hidden_pass'],
            req_fn=lambda r: r['costs']['requests'],
            wall_fn=lambda r: r['outer_wall_seconds'],
            gpu_fn=lambda r: r['local_inference_seconds'],
            extra_fn=lambda rs: {
                'local_accepted': sum(1 for r in rs if r['accepted_stage'] == 'local'),
                'local_accepted_hidden_pass': sum(1 for r in rs if r['accepted_stage'] == 'local' and r['hidden_pass']),
                'local_accepted_wrong': sum(1 for r in rs if r['accepted_stage'] == 'local' and not r['hidden_pass']),
                'frontier_escalated': sum(1 for r in rs if r['accepted_stage'] == 'frontier'),
                'frontier_guard_fired': sum(1 for r in rs if r['frontier_guard_fired']),
                'paired_b_wins': sum(1 for r in rs if r['hidden_pass'] and not b_rows[(r['task_id'], r['seed'])]['hidden_pass']),
                'paired_b_losses': sum(1 for r in rs if (not r['hidden_pass']) and b_rows[(r['task_id'], r['seed'])]['hidden_pass']),
            },
        )
        # Variance-reduced matched-B counterfactual: keep live Stage 1 decision & local outcome;
        # on escalations plug paired B-live (for H-R) or paired B-Guard shadow (for H-P) cost & verdict!
        vr_key = f'{mode} (matched-B variance-reduced)'
        use_shadow = (mode == 'H-P')
        arms[vr_key] = _agg(
            rows,
            cost_fn=lambda r, us=use_shadow: (
                {'requests': 0, 'std_usd': 0.0, 'cached_usd': 0.0, 'cons_usd': 0.0}
                if r['accepted_stage'] == 'local'
                else (b_rows[(r['task_id'], r['seed'])]['shadow_costs'] if us else b_rows[(r['task_id'], r['seed'])]['costs'])
            ),
            pass_fn=lambda r, us=use_shadow: (
                r['hidden_pass']
                if r['accepted_stage'] == 'local'
                else (bool(b_rows[(r['task_id'], r['seed'])]['shadow_pass']) if us else b_rows[(r['task_id'], r['seed'])]['hidden_pass'])
            ),
            req_fn=lambda r, us=use_shadow: (
                0 if r['accepted_stage'] == 'local'
                else (b_rows[(r['task_id'], r['seed'])]['shadow_costs']['requests'] if us else b_rows[(r['task_id'], r['seed'])]['costs']['requests'])
            ),
            wall_fn=lambda r: None,
            gpu_fn=lambda r: r['local_inference_seconds'],
        )

    # Add savings vs B-live and vs B-Guard
    b_std = arms['B-live']['std_usd_per_att']
    b_cac = arms['B-live']['cached_usd_per_att']
    bg_std = arms['B-Guard']['std_usd_per_att']
    bg_cac = arms['B-Guard']['cached_usd_per_att']
    for k, v in arms.items():
        v['savings_vs_b_std_pct'] = round(100.0 * (1.0 - v['std_usd_per_att'] / b_std), 2) if b_std else None
        v['savings_vs_b_cached_pct'] = round(100.0 * (1.0 - v['cached_usd_per_att'] / b_cac), 2) if b_cac else None
        v['savings_vs_bguard_std_pct'] = round(100.0 * (1.0 - v['std_usd_per_att'] / bg_std), 2) if bg_std else None
        v['savings_vs_bguard_cached_pct'] = round(100.0 * (1.0 - v['cached_usd_per_att'] / bg_cac), 2) if bg_cac else None
        if v.get('monday_reweighted') and arms['B-live'].get('monday_reweighted'):
            mb_s = arms['B-live']['monday_reweighted']['std_usd_per_att']
            mb_c = arms['B-live']['monday_reweighted']['cached_usd_per_att']
            mbg_s = arms['B-Guard']['monday_reweighted']['std_usd_per_att']
            mbg_c = arms['B-Guard']['monday_reweighted']['cached_usd_per_att']
            v['monday_reweighted']['savings_vs_b_std_pct'] = round(100.0 * (1.0 - v['monday_reweighted']['std_usd_per_att'] / mb_s), 2)
            v['monday_reweighted']['savings_vs_b_cached_pct'] = round(100.0 * (1.0 - v['monday_reweighted']['cached_usd_per_att'] / mb_c), 2)
            v['monday_reweighted']['savings_vs_bguard_std_pct'] = round(100.0 * (1.0 - v['monday_reweighted']['std_usd_per_att'] / mbg_s), 2)
            v['monday_reweighted']['savings_vs_bguard_cached_pct'] = round(100.0 * (1.0 - v['monday_reweighted']['cached_usd_per_att'] / mbg_c), 2)

    return {'label': label, 'arms': arms}


def reconcile_ledger():
    ledger = json.loads((STUDY / 'api-ledger-h1.json').read_text(encoding='utf-8'))
    reqs = ledger.get('requests') or []
    by_cond = defaultdict(lambda: {'requests': 0, 'completed': 0, 'failed': 0, 'input_tokens': 0, 'cached_tokens': 0, 'output_tokens': 0, 'reasoning_tokens': 0, 'std_usd': 0.0, 'cached_usd': 0.0, 'cons_usd': 0.0})
    sanitized_entries = []
    tot_std = tot_cac = tot_cons = 0.0
    for i, r in enumerate(reqs):
        cond = r.get('condition') or r.get('arm') or 'unknown'
        u = r.get('usage') or {}
        pt = int(u.get('prompt_tokens') or 0)
        ct = int(((u.get('prompt_tokens_details') or {}).get('cached_tokens')) or 0)
        ot = int(u.get('completion_tokens') or 0)
        rt = int(((u.get('completion_tokens_details') or {}).get('reasoning_tokens')) or 0)
        std = float(r.get('cost_usd_standard') or 0.0)
        cac = max(0, pt - ct) * RATE_IN + ct * RATE_CACHED + ot * RATE_OUT
        cons = float(r.get('cost_usd_conservative') or r.get('bound_usd_conservative') or 0.0)
        tot_std += std
        tot_cac += cac
        tot_cons += cons

        g = by_cond[cond]
        g['requests'] += 1
        if r.get('state') == 'completed':
            g['completed'] += 1
        else:
            g['failed'] += 1
        g['input_tokens'] += pt
        g['cached_tokens'] += ct
        g['output_tokens'] += ot
        g['reasoning_tokens'] += rt
        g['std_usd'] = round(g['std_usd'] + std, 6)
        g['cached_usd'] = round(g['cached_usd'] + cac, 6)
        g['cons_usd'] = round(g['cons_usd'] + cons, 6)

        sanitized_entries.append({
            'index': i,
            'condition': cond,
            'kind': r.get('kind'),
            'purpose': r.get('purpose'),
            'task_id': r.get('task_id'),
            'seed': r.get('seed'),
            'state': r.get('state'),
            'observed_model': r.get('observed_model'),
            'observed_effort': r.get('observed_reasoning_effort'),
            'finish_reason': r.get('finish_reason'),
            'prompt_tokens': pt,
            'cached_tokens': ct,
            'output_tokens': ot,
            'reasoning_tokens': rt,
            'cost_usd_standard': round(std, 6),
            'cost_usd_cached': round(cac, 6),
            'cost_usd_conservative': round(cons, 6),
            'request_id_sha256': hashlib.sha256(str(r.get('request_id') or '').encode('utf-8')).hexdigest()[:16] if r.get('request_id') else None,
        })

    return {
        'profile': ledger.get('profile'),
        'max_requests': ledger.get('max_requests'),
        'max_conservative_usd': ledger.get('max_conservative_usd'),
        'requests_used': len(reqs),
        'requests_remaining': int(ledger.get('max_requests') or 350) - len(reqs),
        'total_std_usd': round(tot_std, 6),
        'total_cached_usd': round(tot_cac, 6),
        'total_cons_usd': round(tot_cons, 6),
        'conservative_usd_remaining': round(float(ledger.get('max_conservative_usd') or 60.0) - tot_cons, 6),
        'by_condition': dict(by_cond),
        'entries': sanitized_entries,
    }


def ast_diagnostic_on_phase1_and_seed2109():
    """Retrospective H2 hypothesis diagnostic: nested-loop AST depth >=2 + constraint >=10^4 on H-R accepts."""
    p1 = json.loads((STUDY / 'work/phase1_analysis.json').read_text(encoding='utf-8'))
    rows = []
    # Phase 1 H-R accepts
    for r in p1['tasks']:
        if r['cuts']['H-R']['accepted']:
            tid = r['task_id']
            code = (STUDY / 'runs/phase1-disjoint/local-probe' / f'{tid}-s2108/submission.py').read_text(encoding='utf-8')
            stmt = load_statement(tid)
            ld = max_loop_depth(code)
            cl = max_constraint_log10(stmt)
            rows.append({
                'source': 'phase1_s2108', 'task_id': tid, 'difficulty': r['difficulty'],
                'hidden_pass': r['sub_hidden_pass'], 'first_reply_tokens': r['first_reply_tokens'],
                'code_lines': len(code.splitlines()), 'max_loop_depth': ld, 'max_constraint_log10': cl,
                'flagged_nested_largeN': (ld >= 2 and cl >= 4.0),
            })
    # Add seed 2109 local accepts (especially abc356_e@2109!)
    m10 = json.loads((STUDY / 'work/phase0/h1_phase2_seed2109_10.json').read_text(encoding='utf-8'))
    for row in m10['tasks']:
        tid = row['task_id']
        d = STUDY / 'runs/phase2-disjoint/H-P' / f'{tid}-s2109'
        rec = json.loads((d / 'record.json').read_text(encoding='utf-8'))
        if rec.get('accepted_stage') == 'local':
            sc = json.loads((d / 'hidden-score.json').read_text(encoding='utf-8'))
            hp = sc['scores']['submission']['verdict']['status'] == 'pass'
            code = (d / 'submission.py').read_text(encoding='utf-8')
            stmt = load_statement(tid)
            ld = max_loop_depth(code)
            cl = max_constraint_log10(stmt)
            rows.append({
                'source': 'phase2_s2109', 'task_id': tid, 'difficulty': row['difficulty'],
                'hidden_pass': hp, 'first_reply_tokens': rec['local']['first_reply_tokens'],
                'code_lines': len(code.splitlines()), 'max_loop_depth': ld, 'max_constraint_log10': cl,
                'flagged_nested_largeN': (ld >= 2 and cl >= 4.0),
            })
    return rows


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    m24 = json.loads((STUDY / 'work/phase0/h1_phase2_live_24.json').read_text(encoding='utf-8'))
    m16 = json.loads((STUDY / 'work/phase0/h1_phase2_live_16.json').read_text(encoding='utf-8'))
    m10 = json.loads((STUDY / 'work/phase0/h1_phase2_seed2109_10.json').read_text(encoding='utf-8'))
    mf4 = json.loads((STUDY / 'work/phase0/h1_fidelity_4.json').read_text(encoding='utf-8'))

    t24 = [r['task_id'] for r in m24['tasks']]
    t16 = [r['task_id'] for r in m16['tasks']]
    t20_monday = (
        [r['task_id'] for r in m24['tasks'] if r['difficulty'] == 'easy'][:4]
        + [r['task_id'] for r in m24['tasks'] if r['difficulty'] == 'medium'][:8]
        + [r['task_id'] for r in m24['tasks'] if r['difficulty'] == 'hard'][:8]
    )
    t10 = [r['task_id'] for r in m10['tasks']]
    tf4 = [r['task_id'] for r in mf4['tasks']]

    live_24 = load_live_rows('phase2-disjoint', t24, ('B-live', 'H-R', 'H-P'), (2108,))
    live_20_mon = {m: [r for r in rows if r['task_id'] in set(t20_monday)] for m, rows in live_24.items()}
    live_16 = {m: [r for r in rows if r['task_id'] in set(t16)] for m, rows in live_24.items()}
    live_10_2s = load_live_rows('phase2-disjoint', t10, ('B-live', 'H-P'), (2108, 2109))
    live_fid4 = load_live_rows('phase2-fidelity', tf4, ('B-live', 'H-R', 'H-P'), (2108,))

    p1 = json.loads((STUDY / 'work/phase1_analysis.json').read_text(encoding='utf-8'))
    c_plus = json.loads((STUDY / 'work/c_plus_smoke/smoke_results.json').read_text(encoding='utf-8'))
    t_probe = json.loads((STUDY / 'work/t_probe/t_probe_results.json').read_text(encoding='utf-8'))
    fw_att = json.loads((STUDY / 'work/firewall/validation_cohort_attestation.json').read_text(encoding='utf-8'))
    ledger_rec = reconcile_ledger()
    ast_diag = ast_diagnostic_on_phase1_and_seed2109()

    master = {
        'generated_utc': utc_now(),
        'policy_sha256': {name: policies.policy_sha256(name) for name in policies.POLICY_DEFINITIONS},
        'firewall_attestation': fw_att,
        'phase1_disjoint_42': {
            'probe_stats': p1['probe_stats'],
            'cuts': p1['cuts'],
            'skip_ablation': p1['skip_ablation'],
        },
        'phase2_disjoint_24_s2108': summarize_live_panel(live_24, 'Disjoint 24 tasks (4E/8M/12H), seed 2108'),
        'phase2_disjoint_20_monday_shape_s2108': summarize_live_panel(live_20_mon, 'Disjoint 20-task Monday-shape prefix (4E/8M/8H), seed 2108'),
        'phase2_disjoint_16_prereg_s2108': summarize_live_panel(live_16, 'Pre-registered 16-task disjoint panel (4E/6M/6H), seed 2108'),
        'phase2_disjoint_10_2seeds': summarize_live_panel(live_10_2s, 'Disjoint 10-task Monday-ratio panel (2E/4M/4H), seeds 2108+2109'),
        'phase2_fidelity_4_s2108': summarize_live_panel(live_fid4, 'Historical 4-task fidelity check, seed 2108'),
        't_probe_6': {k: v for k, v in t_probe.items() if k != 'rows'},
        't_probe_rows': [
            {k: v for k, v in r.items() if k != 'request_id'}
            for r in t_probe.get('rows', [])
        ],
        'c_plus_smoke_summary': {
            'tasks': [
                {
                    'task_id': r.get('task_id'),
                    'difficulty': r.get('difficulty'),
                    'triggered': r.get('trigger_observed', r.get('triggered')),
                    'decision': r.get('decision'),
                    'delivered': r.get('delivered'),
                    'actions': r.get('actions'),
                    'public_pass': r.get('public_pass'),
                    'hidden_pass': r.get('hidden_pass'),
                    'wall_seconds': r.get('wall_seconds'),
                    'std_usd': r.get('cost_usd_standard', r.get('std_usd')),
                }
                for r in (c_plus.get('cells') or c_plus.get('results') or c_plus.get('rows') or [])
            ]
        },
        'h2_ast_complexity_diagnostic': ast_diag,
        'ledger_reconciliation': {k: v for k, v in ledger_rec.items() if k != 'entries'},
    }

    (OUT_DIR / 'h1_master_summary.json').write_text(json.dumps(master, indent=2) + '\n', encoding='utf-8')
    (OUT_DIR / 'h1_ledger_sanitized.json').write_text(json.dumps(ledger_rec, indent=2) + '\n', encoding='utf-8')

    # Write flat sanitized CSV of all live H1 cells
    flat_rows = []
    for rows_map in (live_24, live_10_2s, live_fid4):
        for mode, rows in rows_map.items():
            for r in rows:
                key = (r['batch'], r['mode'], r['task_id'], r['seed'])
                flat_rows.append((key, r))
    dedup = {}
    for k, r in flat_rows:
        dedup[k] = r
    csv_fields = [
        'batch', 'mode', 'task_id', 'seed', 'difficulty', 'accepted_stage', 'exit_status', 'error_category',
        'infra_retries', 'hidden_pass', 'hidden_passed', 'hidden_total',
        'local_actions', 'local_first_reply_tokens', 'local_elapsed_seconds', 'local_inference_seconds',
        'frontier_exit', 'frontier_guard_fired', 'outer_wall_seconds',
        'requests', 'input_tokens', 'cached_tokens', 'output_tokens', 'reasoning_tokens',
        'std_usd', 'cached_usd', 'cons_usd', 'shadow_fired', 'shadow_pass', 'submission_sha256',
    ]
    with (OUT_DIR / 'h1_live_cells.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=csv_fields)
        w.writeheader()
        for k in sorted(dedup):
            r = dedup[k]
            c = r['costs']
            w.writerow({
                **{fld: r.get(fld) for fld in csv_fields if fld in r},
                'requests': c['requests'], 'input_tokens': c['input_tokens'],
                'cached_tokens': c['cached_tokens'], 'output_tokens': c['output_tokens'],
                'reasoning_tokens': c['reasoning_tokens'],
                'std_usd': c['std_usd'], 'cached_usd': c['cached_usd'], 'cons_usd': c['cons_usd'],
            })

    # Print crisp verification summary
    print('=== EXPORTED h1_master_summary.json, h1_ledger_sanitized.json, h1_live_cells.csv ===')
    for key in ('phase2_disjoint_24_s2108', 'phase2_disjoint_20_monday_shape_s2108', 'phase2_disjoint_10_2seeds'):
        blk = master[key]
        print(f"\n--- {blk['label']} ---")
        for arm, a in blk['arms'].items():
            m = a.get('monday_reweighted') or {}
            print(f"  {arm:36s}: pass={a['pass']:2d}/{a['n']:2d} ({100*a['pass_rate']:5.1f}%) | std=${a['std_usd_per_att']:.5f} ({a['savings_vs_b_std_pct']:+5.1f}% vs B, {a['savings_vs_bguard_std_pct']:+5.1f}% vs BG) | cac=${a['cached_usd_per_att']:.5f} ({a['savings_vs_b_cached_pct']:+5.1f}% vs B, {a['savings_vs_bguard_cached_pct']:+5.1f}% vs BG) | wall={a['wall_mean_s']}s (p90={a['wall_p90_s']}s) | gpu={a['gpu_mean_s']}s")
            if m:
                print(f"    -> Monday-reweighted (20/40/40)   : pass={100*m['pass_rate']:5.1f}% | std=${m['std_usd_per_att']:.5f} ({m['savings_vs_b_std_pct']:+5.1f}% vs B, {m['savings_vs_bguard_std_pct']:+5.1f}% vs BG) | cac=${m['cached_usd_per_att']:.5f} ({m['savings_vs_b_cached_pct']:+5.1f}% vs B, {m['savings_vs_bguard_cached_pct']:+5.1f}% vs BG)")
    print('\n--- H2 AST/Complexity Diagnostic on all H-R local accepts (Phase 1 + Seed 2109) ---')
    for x in ast_diag:
        print(f"  {x['source']:12s} {x['task_id']:22s} ({x['difficulty']:6s}) hid={str(x['hidden_pass']):5s} tok1={x['first_reply_tokens']:3d} lines={x['code_lines']:2d} loop_depth={x['max_loop_depth']} max_log10={x['max_constraint_log10']:4.1f} flag={x['flagged_nested_largeN']}")
    print('\n--- H1 LEDGER BY CONDITION ---')
    print(json.dumps(master['ledger_reconciliation'], indent=2))


if __name__ == '__main__':
    main()
