"""Statistical analysis for the FG3 confirmatory benchmark (``fg/docs/fg3/04_BENCHMARK_PROTOCOL.md`` §3–6).

    python -m fg.bench_analysis BATCH [BATCH ...] --study DIR --out REPORT.md --json REPORT.json
        [--map ARM=LABEL ...] [--primary F,G] [--baseline C] [--flagged-tasks T1,T2 | --flagged-file F]
        [--task-manifest M.json] [--boot 10000] [--flips 100000] [--carry-forward-manifest CF.json]

Unit of inference = task. Per task t and arm X: ``p_X(t)`` = mean hidden pass over that task's seeds; paired
contrast ``d_t = p_X(t) - p_C(t)`` over the seeds present for both arms. Estimate = mean ``d_t``; 95 % CI =
task-cluster percentile bootstrap stratified by difficulty; test = sign-flip permutation on ``d_t`` (exact when the
number of non-zero ``d_t`` <= 20, else Monte Carlo with the ``(1 + hits) / (1 + B)`` estimator); Holm over the
pre-declared primary family (default {F-C, G-C}). Secondary contrasts are descriptive (CI, unadjusted p).

Data loading reuses ``fg.analyze_fg3`` (pairing to matched C, eval binding, ledger joins, cold/actual USD, latency).
Labels come from each run's ``bench.label`` (benchmark specs), else ``--map ARM=LABEL``, else the runner arm name.
Gross latency is the runner's outer wall time (``analyze_fg3.gross_seconds``).

Population rules (Codex audit 2026-12-09, finding 3):
* a cell is (label, task, seed) at draw 1; duplicate cells are an error (never overwritten);
* the pre-declared primary (Holm) family is never shrunk: a primary label or the baseline without an estimable
  contrast is an error;
* integrity: each cell carries ``analyze_fg3``'s flags/pairing verdict. The primary analysis stays
  intention-to-treat on every cell; integrity-failed cells are listed in the report and a pre-specified sensitivity
  ``excluding_integrity_failures`` drops the affected (task, seed) pairs from both arms of the contrast;
* carry-forward exists only for historical smoke tests: ``--carry-forward-manifest`` names the exact
  {label, task, seed} cells (with the source label and a documented reason) that may be filled from the source
  arm; any other missing cell stays missing, and a listed cell that exists live or lacks a source is an error.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

RNG_SEED = 2108
DEFAULT_BOOT = 10_000
DEFAULT_FLIPS = 100_000
EXACT_MAX_NONZERO = 20
Z_975 = 1.959963984540054
Z_9875 = 2.241402727604947   # Holm first step for a 2-test family (alpha/2 two-sided = 0.0125 per tail)
Z_80 = 0.8416212335729143
DEFAULT_MAP = {'F3-verify': 'F', 'G3-replan': 'G'}


# ============================================================================================ core statistics
def task_table(cells: list[dict], label: str, *, exclude_infra: bool = False,
               drop: set | frozenset = frozenset()) -> dict[str, dict[int, float]]:
    """task -> seed -> pass (1.0/0.0) for one arm label; None outcomes and (task, seed) keys in ``drop`` dropped.
    Duplicate (label, task, seed) cells are refused, never overwritten."""
    out: dict[str, dict[int, float]] = defaultdict(dict)
    for c in cells:
        if c['label'] != label or c.get('passed') is None:
            continue
        if exclude_infra and c.get('infra'):
            continue
        if (c['task'], int(c['seed'])) in drop:
            continue
        if int(c['seed']) in out[c['task']]:
            raise ValueError(f"duplicate cell ({label}, {c['task']}, {c['seed']})")
        out[c['task']][int(c['seed'])] = 1.0 if c['passed'] else 0.0
    return dict(out)


def paired_task_diffs(cells: list[dict], x: str, y: str, *, tasks: set[str] | None = None,
                      exclude_infra: bool = False, drop: set | frozenset = frozenset()
                      ) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray]:
    """Returns (tasks, d_t, p_x(t), p_y(t)) over tasks with >= 1 seed present for both arms (paired seeds)."""
    tx = task_table(cells, x, exclude_infra=exclude_infra, drop=drop)
    ty = task_table(cells, y, exclude_infra=exclude_infra, drop=drop)
    names, d, px, py = [], [], [], []
    for t in sorted(set(tx) & set(ty)):
        if tasks is not None and t not in tasks:
            continue
        seeds = sorted(set(tx[t]) & set(ty[t]))
        if not seeds:
            continue
        a = float(np.mean([tx[t][s] for s in seeds]))
        b = float(np.mean([ty[t][s] for s in seeds]))
        names.append(t)
        px.append(a)
        py.append(b)
        d.append(a - b)
    return names, np.asarray(d, float), np.asarray(px, float), np.asarray(py, float)


def _strata_index(names: list[str], difficulty: dict[str, str]) -> dict[str, np.ndarray]:
    groups: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(names):
        groups[difficulty.get(t) or 'unknown'].append(i)
    return {k: np.asarray(v, int) for k, v in sorted(groups.items())}


def bootstrap_means(values: list[np.ndarray], names: list[str], difficulty: dict[str, str], *, boot: int,
                    rng: np.random.Generator) -> list[np.ndarray]:
    """Stratified task-cluster bootstrap: the same resampled task multiset is applied to every array in ``values``
    (so ratios/differences between arrays stay paired). Returns one array of ``boot`` resampled means per input."""
    n = len(names)
    if n == 0:
        return [np.full(boot, np.nan) for _ in values]
    strata = _strata_index(names, difficulty)
    sums = [np.zeros(boot) for _ in values]
    for idx in strata.values():
        draw = idx[rng.integers(0, len(idx), size=(boot, len(idx)))]
        for k, v in enumerate(values):
            sums[k] += v[draw].sum(axis=1)
    return [s / n for s in sums]


def percentile_ci(samples: np.ndarray, level: float = 0.95) -> tuple[float | None, float | None]:
    s = samples[np.isfinite(samples)]
    if s.size == 0:
        return None, None
    lo, hi = np.percentile(s, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return float(lo), float(hi)


def sign_flip_p(d: np.ndarray, *, flips: int = DEFAULT_FLIPS, rng: np.random.Generator | None = None,
                exact_max: int = EXACT_MAX_NONZERO) -> tuple[float, str, int]:
    """Two-sided sign-flip permutation p-value for mean(d) = 0 (paired exchangeability of arm labels within task).
    Exact enumeration over non-zero d when their count <= exact_max; else Monte Carlo with (1 + hits)/(1 + B)."""
    nz = d[np.abs(d) > 1e-12]
    m = nz.size
    if m == 0:
        return 1.0, 'exact', 0
    obs = abs(nz.sum())
    tol = 1e-9
    if m <= exact_max:
        codes = np.arange(2 ** m, dtype=np.int64)[:, None]
        signs = 1.0 - 2.0 * ((codes >> np.arange(m)) & 1)
        stats = np.abs(signs @ nz)
        return float(np.mean(stats >= obs - tol)), 'exact', 2 ** m
    rng = rng or np.random.default_rng(RNG_SEED)
    hits, done, chunk = 0, 0, 20_000
    while done < flips:
        b = min(chunk, flips - done)
        signs = rng.choice((-1.0, 1.0), size=(b, m))
        hits += int(np.sum(np.abs(signs @ nz) >= obs - tol))
        done += b
    return float((1 + hits) / (1 + flips)), 'monte_carlo', flips


def holm(pvals: dict[str, float], alpha: float = 0.05) -> dict[str, dict]:
    """Holm step-down: adjusted p (monotone) and reject decisions at family-wise alpha."""
    order = sorted(pvals, key=lambda k: pvals[k])
    m = len(order)
    out, running, stop = {}, 0.0, False
    for i, k in enumerate(order):
        adj = min(1.0, (m - i) * pvals[k])
        running = max(running, adj)
        reject = (not stop) and pvals[k] <= alpha / (m - i)
        if not reject:
            stop = True
        out[k] = {'p': pvals[k], 'p_holm': running, 'reject': reject, 'threshold': alpha / (m - i), 'rank': i + 1}
    return out


def pass_at_k(n: int, c: int, k: int) -> float | None:
    if n < k:
        return None
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def contrast(cells: list[dict], x: str, y: str, difficulty: dict[str, str], *, boot: int, flips: int,
             tasks: set[str] | None = None, exclude_infra: bool = False, seed: int = RNG_SEED,
             mde_z: float = Z_975, drop: set | frozenset = frozenset()) -> dict:
    names, d, px, py = paired_task_diffs(cells, x, y, tasks=tasks, exclude_infra=exclude_infra, drop=drop)
    rng = np.random.default_rng(seed)
    res: dict[str, Any] = {'x': x, 'y': y, 'tasks': len(names)}
    if not names:
        return res | {'estimate': None}
    (bd,) = bootstrap_means([d], names, difficulty, boot=boot, rng=rng)
    lo, hi = percentile_ci(bd)
    p, method, nperm = sign_flip_p(d, flips=flips, rng=rng)
    sd = float(np.std(bd, ddof=1)) if boot > 1 else None
    res |= {
        'estimate': float(d.mean()), 'x_rate': float(px.mean()), 'y_rate': float(py.mean()),
        'ci95': [lo, hi], 'p_signflip': p, 'p_method': method, 'permutations': nperm,
        'nonzero_tasks': int(np.sum(np.abs(d) > 1e-12)), 'x_better_tasks': int(np.sum(d > 1e-12)),
        'y_better_tasks': int(np.sum(d < -1e-12)), 'boot_se': sd,
        'mde_80': (mde_z + Z_80) * sd if sd is not None else None,
        'ci_test_agree': ((lo > 0 or hi < 0) == (p <= 0.05)) if lo is not None else None,
        'by_difficulty': {},
    }
    for stratum, idx in _strata_index(names, difficulty).items():
        res['by_difficulty'][stratum] = {'tasks': int(idx.size), 'estimate': float(d[idx].mean()),
                                         'x_rate': float(px[idx].mean()), 'y_rate': float(py[idx].mean())}
    return res


def gap_closed(cells: list[dict], x: str, c: str, b: str, difficulty: dict[str, str], *, boot: int,
               seed: int = RNG_SEED) -> dict:
    """(X - C) / (B - C) on tasks where all three arms have paired seeds; bootstrap of the ratio of means with the
    same resampled tasks for numerator and denominator. Resamples with denominator <= 0 are undefined (reported)."""
    tx, tc, tb = (task_table(cells, a) for a in (x, c, b))
    names, num, den = [], [], []
    for t in sorted(set(tx) & set(tc) & set(tb)):
        seeds = sorted(set(tx[t]) & set(tc[t]) & set(tb[t]))
        if not seeds:
            continue
        mx, mc, mb = (float(np.mean([tab[t][s] for s in seeds])) for tab in (tx, tc, tb))
        names.append(t)
        num.append(mx - mc)
        den.append(mb - mc)
    if not names:
        return {'tasks': 0, 'estimate': None}
    num_a, den_a = np.asarray(num), np.asarray(den)
    rng = np.random.default_rng(seed)
    bn, bd = bootstrap_means([num_a, den_a], names, difficulty, boot=boot, rng=rng)
    ok = bd > 1e-12
    ratio = np.where(ok, bn / np.where(ok, bd, 1.0), np.nan)
    point = float(num_a.mean() / den_a.mean()) if den_a.mean() > 1e-12 else None
    lo, hi = percentile_ci(ratio)
    return {'tasks': len(names), 'estimate': point, 'ci95': [lo, hi], 'undefined_resamples': int((~ok).sum()),
            'note': 'percentile CI over resamples with B > C; undefined when B - C <= 0'}


# ============================================================================================ attempt-level tables
def discordance(cells: list[dict], x: str, c: str, *, tasks: set[str] | None = None) -> dict:
    cx = {(r['task'], r['seed']): r for r in cells if r['label'] == x and r.get('passed') is not None}
    cc = {(r['task'], r['seed']): r for r in cells if r['label'] == c and r.get('passed') is not None}
    keys = sorted(k for k in set(cx) & set(cc) if tasks is None or k[0] in tasks)
    resc = [k for k in keys if cx[k]['passed'] and not cc[k]['passed']]
    regr = [k for k in keys if cc[k]['passed'] and not cx[k]['passed']]
    c_fail = [k for k in keys if not cc[k]['passed']]
    c_pass = [k for k in keys if cc[k]['passed']]
    trig = [k for k in keys if cx[k].get('triggered')]
    deliv = [k for k in keys if cx[k].get('delivered')]
    trig_cfail = [k for k in trig if not cc[k]['passed']]
    trig_cpass = [k for k in trig if cc[k]['passed']]
    return {
        'attempts': len(keys), 'rescues': len(resc), 'rescue_den_c_fail': len(c_fail),
        'regressions': len(regr), 'regression_den_c_pass': len(c_pass),
        'rescue_tasks': len({k[0] for k in resc}), 'regression_tasks': len({k[0] for k in regr}),
        'reach_triggered': len(trig), 'reach_rate': round(len(trig) / len(keys), 4) if keys else None,
        'delivered': len(deliv),
        'abstained': sum(1 for k in trig if cx[k].get('abstained')),
        'conversion': f"{sum(1 for k in trig_cfail if cx[k]['passed'])}/{len(trig_cfail)}",
        'harm': f"{sum(1 for k in trig_cpass if not cx[k]['passed'])}/{len(trig_cpass)}",
        'rescued_states': [f'{t}@{s}' for t, s in resc], 'regressed_states': [f'{t}@{s}' for t, s in regr],
        'carried_forward': sum(1 for k in keys if cx[k].get('carried_forward')),
    }


# ============================================================================================ economics
def _q(vals, q):
    vals = sorted(float(v) for v in vals if v is not None)
    if not vals:
        return None
    return float(np.percentile(vals, q))


def economics(cells: list[dict], label: str, *, seeds_per_task: int = 3) -> dict:
    rs = [r for r in cells if r['label'] == label and not r.get('carried_forward')]
    n = len(rs)
    if not n:
        return {'attempts': 0}
    passes = sum(1 for r in rs if r.get('passed'))
    by_task = defaultdict(list)
    for r in rs:
        by_task[r['task']].append(r)
    plan_total = sum(max(float(x.get('plan_cost_usd') or 0.0) for x in v) for v in by_task.values())
    spec_total = sum(max(float(x.get('spec_cold_usd') or 0.0) for x in v) for v in by_task.values())
    own_actual = sum(float(r.get('actual_new_usd') or 0.0) for r in rs)
    cons = sum(float(r.get('ledger_cons_usd') or 0.0) for r in rs)
    cold = sum(float(r.get('cold_usd') or 0.0) for r in rs)
    amort = own_actual + plan_total + spec_total
    gross = [r.get('gross_s') for r in rs]
    net = [r.get('net_s') for r in rs]
    out = {
        'attempts': n, 'passes': passes, 'tasks': len(by_task),
        'requests_paid': sum(int(r.get('ledger_requests') or 0) for r in rs),
        'requests_failed': sum(int(r.get('ledger_failed') or 0) for r in rs),
        'requests_fresh_record': sum(int(r.get('fresh_requests') or 0) for r in rs),
        'cache_hits': sum(int(r.get('cache_hits') or 0) for r in rs),
        'tokens_in': sum(int(r.get('ledger_tokens_in') or 0) for r in rs),
        'tokens_out': sum(int(r.get('ledger_tokens_out') or 0) for r in rs),
        'usd_own_actual': round(own_actual, 6), 'usd_plan_shared': round(plan_total, 6),
        'usd_spec_per_task': round(spec_total, 6), 'usd_conservative_own': round(cons, 6),
        'cold_usd_per_attempt': round(cold / n, 6),
        'cold_usd_per_success': round(cold / passes, 6) if passes else None,
        'actual_amortized_usd_per_attempt': round(amort / n, 6),
        'actual_amortized_usd_per_success': round(amort / passes, 6) if passes else None,
        'actual_excl_plan_usd_per_attempt': round((own_actual + spec_total) / n, 6),
        'local_net_s_total': round(sum(float(v) for v in net if v is not None), 1),
        'local_decode_tokens': sum(int(r.get('local_decode_tokens') or 0) for r in rs),
        'gross_s_median': _q(gross, 50), 'gross_s_q1': _q(gross, 25), 'gross_s_q3': _q(gross, 75),
        'gross_s_p95': _q(gross, 95), 'net_s_median': _q(net, 50),
        'frontier_wait_s_median': _q([r.get('frontier_wait_s') for r in rs], 50),
        'cold_latency_s_median': _q([(r.get('gross_s') or 0.0) + float(r.get('plan_latency_s') or 0.0)
                                     for r in rs if r.get('gross_s') is not None], 50),
        'by_difficulty': {},
    }
    for diff in sorted({r.get('difficulty') or 'unknown' for r in rs}):
        sub = [r for r in rs if (r.get('difficulty') or 'unknown') == diff]
        out['by_difficulty'][diff] = {'attempts': len(sub), 'passes': sum(1 for r in sub if r.get('passed')),
                                      'gross_s_median': _q([r.get('gross_s') for r in sub], 50)}
    return out


def per_task_metric(cells: list[dict], label: str, key: str) -> dict[str, float]:
    acc = defaultdict(list)
    for r in cells:
        if r['label'] == label and not r.get('carried_forward') and r.get(key) is not None:
            acc[r['task']].append(float(r[key]))
    return {t: float(np.mean(v)) for t, v in acc.items()}


def metric_contrast(cells, x, y, key, difficulty, *, boot, seed=RNG_SEED) -> dict:
    """Mean over tasks of per-task mean(key) difference X - Y, with the same stratified task bootstrap."""
    mx, my = per_task_metric(cells, x, key), per_task_metric(cells, y, key)
    names = sorted(set(mx) & set(my))
    if not names:
        return {'tasks': 0, 'estimate': None, 'ci95': [None, None]}
    d = np.asarray([mx[t] - my[t] for t in names])
    (bd,) = bootstrap_means([d], names, difficulty, boot=boot, rng=np.random.default_rng(seed))
    return {'tasks': len(names), 'estimate': float(d.mean()), 'ci95': list(percentile_ci(bd))}


# ============================================================================================ Pareto statements
def _axis_verdict(ci, *, higher_is_better: bool, p: float | None = None, alpha: float = 0.05) -> str:
    """'better'/'worse' only when the CI excludes 0 *and* (if a test p is given) p <= alpha. With few discordant
    tasks the percentile bootstrap can exclude 0 while the exact sign-flip test cannot reject (protocol fix, ANA.md)."""
    lo, hi = ci if ci else (None, None)
    if lo is None or hi is None:
        return 'unknown'
    if lo == 0 and hi == 0:
        return 'equal'
    test_ok = p is None or p <= alpha
    if higher_is_better:
        v = 'better' if lo > 0 else ('worse' if hi < 0 else 'inconclusive')
    else:
        v = 'better' if hi < 0 else ('worse' if lo > 0 else 'inconclusive')
    return v if (v == 'inconclusive' or test_ok) else 'inconclusive'


def pareto_statement(x: str, y: str, acc: dict, cost: dict, latency: dict) -> dict:
    """Never claims dominance unless every axis is CI-supported better (or exactly equal) and at least one is better."""
    axes = {'accuracy': _axis_verdict(acc.get('ci95'), higher_is_better=True, p=acc.get('p_signflip')),
            'cost_usd': _axis_verdict(cost.get('ci95'), higher_is_better=False),
            'latency_s': _axis_verdict(latency.get('ci95'), higher_is_better=False)}
    vals = set(axes.values())
    if vals <= {'better', 'equal'} and 'better' in vals:
        verdict = f'{x} Pareto-dominates {y} (all axes CI-supported)'
    elif vals <= {'worse', 'equal'} and 'worse' in vals:
        verdict = f'{y} Pareto-dominates {x} (all axes CI-supported)'
    elif 'better' in vals and 'worse' in vals:
        good = [k for k, v in axes.items() if v == 'better']
        bad = [k for k, v in axes.items() if v == 'worse']
        verdict = f'trade-off: {x} better on {", ".join(good)} but worse on {", ".join(bad)} (CI-supported)'
    elif 'better' in vals or 'worse' in vals:
        sup = [f'{k} {v}' for k, v in axes.items() if v in ('better', 'worse')]
        unk = [k for k, v in axes.items() if v in ('inconclusive', 'unknown')]
        verdict = f'no dominance claim: {x} vs {y} supported only on {", ".join(sup)}; inconclusive on {", ".join(unk)}'
    else:
        verdict = f'no CI-supported difference between {x} and {y} on any axis'
    return {'x': x, 'y': y, 'axes': axes, 'statement': verdict,
            'accuracy': acc, 'cost_usd_per_attempt': cost, 'gross_latency_s': latency}


# ============================================================================================ loading
def load_difficulty(paths: list[Path]) -> dict[str, str]:
    out = {}
    for p in paths:
        if not p or not Path(p).is_file():
            continue
        data = json.loads(Path(p).read_text(encoding='utf-8'))
        tasks = data.get('tasks') if isinstance(data, dict) else data
        items = tasks.values() if isinstance(tasks, dict) else (tasks or [])
        for t in items:
            if isinstance(t, dict) and t.get('task_id') and t.get('difficulty'):
                out.setdefault(t['task_id'], t['difficulty'])
    return out


def duplicate_cells(cells: list[dict]) -> list[tuple]:
    """(label, task, seed) keys that occur more than once among real cells."""
    seen = defaultdict(list)
    for c in cells:
        if c.get('label') != '__dropped_draws__':
            seen[(c['label'], c['task'], int(c['seed']))].append(c.get('run_id'))
    return sorted((k, v) for k, v in seen.items() if len(v) > 1)


def load_carry_forward(path: Path | str) -> dict:
    """Explicit carry-forward manifest: {"source_label": "C", "reason": "...", "cells": [{"label", "task", "seed",
    "reason"?}, ...]}. Tasks may be given short (abc001_a) or full (lcb-atcoder-abc001_a)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not data.get('source_label') or not isinstance(data.get('cells'), list) or not data['cells'] \
            or not str(data.get('reason') or '').strip():
        raise ValueError(f'{path}: carry-forward manifest needs source_label, a non-empty reason and cells')
    cells = []
    for c in data['cells']:
        task = str(c['task'])
        cells.append({'label': str(c['label']), 'task': task if task.startswith('lcb-') else f'lcb-atcoder-{task}',
                      'seed': int(c['seed']), 'reason': c.get('reason') or data['reason']})
    return {'source_label': str(data['source_label']), 'reason': data['reason'], 'cells': cells,
            'path': str(path)}


def cells_from_rows(rows: list[dict], *, mapping: dict[str, str], difficulty: dict[str, str],
                    carry_forward: dict | None = None) -> list[dict]:
    cells = []
    for r in rows:
        label = r.get('bench_label') or mapping.get(r['arm']) or r['arm']
        flags = list(r.get('flags') or [])
        cells.append({
            'label': label, 'arm': r['arm'], 'task': r['task_id'], 'seed': int(r['seed']), 'run_id': r['run_id'],
            'batch': r['batch'], 'draw_index': r.get('draw_index', 1),
            'passed': (r['hidden'] == 'pass') if r.get('evaluated') else None,
            'hidden_frac': r.get('hidden_frac'), 'infra': bool(r.get('infra')),
            'ledger_refused': bool(r.get('ledger_refused')),
            'integrity_flags': flags, 'integrity_ok': not flags and r.get('pairing_ok') is not False,
            'difficulty': difficulty.get(r['task_id']) or r.get('difficulty'),
            'triggered': bool(r.get('triggered')), 'delivered': bool(r.get('delivered')),
            'abstained': bool(r.get('abstained')),
            **{k: r.get(k) for k in ('plan_cost_usd', 'spec_cold_usd', 'actual_new_usd', 'ledger_cons_usd', 'cold_usd',
                                     'ledger_requests', 'ledger_failed', 'fresh_requests', 'cache_hits',
                                     'ledger_tokens_in', 'ledger_tokens_out', 'gross_s', 'net_s', 'frontier_wait_s',
                                     'plan_latency_s', 'local_decode_tokens', 'c_hidden')},
        })
    # repeated draws (-d2/-d3) are not benchmark attempts: keep draw 1 only
    dropped = [c for c in cells if (c.get('draw_index') or 1) != 1]
    cells = [c for c in cells if (c.get('draw_index') or 1) == 1]
    dups = duplicate_cells(cells)
    if dups:
        raise ValueError(f'duplicate (label, task, seed) cells (never overwritten): {dups[:5]}'
                         + (f' (+{len(dups) - 5} more)' if len(dups) > 5 else ''))
    if carry_forward:
        src = carry_forward['source_label']
        base = {(c['task'], c['seed']): c for c in cells if c['label'] == src}
        have = {(c['label'], c['task'], c['seed']) for c in cells}
        problems = []
        for want in carry_forward['cells']:
            key = (want['label'], want['task'], want['seed'])
            if key in have:
                problems.append(f'{key} exists live (never replaced by a carried cell)')
            elif (want['task'], want['seed']) not in base:
                problems.append(f'{key}: no {src} source cell')
            else:
                b = base[(want['task'], want['seed'])]
                cells.append(b | {'label': want['label'], 'arm': f'{b["arm"]}->carried', 'carried_forward': True,
                                  'carry_reason': want['reason'], 'run_id': f"{b.get('run_id')}->carried",
                                  'triggered': False, 'delivered': False, 'abstained': False,
                                  'actual_new_usd': 0.0, 'ledger_requests': 0})
                have.add(key)
        if problems:
            raise ValueError(f"carry-forward manifest {carry_forward.get('path')}: " + '; '.join(problems[:5]))
    for c in cells:
        c.setdefault('carried_forward', False)
    if dropped:
        cells.append({'label': '__dropped_draws__', 'task': '', 'seed': 0, 'passed': None, 'n': len(dropped)})
    return cells


# ============================================================================================ analysis
def analyze(cells: list[dict], *, difficulty: dict[str, str], primary: list[str], baseline: str = 'C',
            flagged: set[str] = frozenset(), boot: int = DEFAULT_BOOT, flips: int = DEFAULT_FLIPS,
            alpha: float = 0.05) -> dict:
    cells = [c for c in cells if c['label'] != '__dropped_draws__']
    dups = duplicate_cells(cells)
    if dups:
        raise ValueError(f'duplicate (label, task, seed) cells: {dups[:5]}')
    labels = sorted({c['label'] for c in cells})
    missing_primary = [x for x in list(primary) + [baseline] if x not in labels]
    if missing_primary:
        raise ValueError(f'pre-declared primary family {[f"{x}-{baseline}" for x in primary]} cannot be shrunk: '
                         f'no cells for {missing_primary}')
    all_tasks = {c['task'] for c in cells}
    sens_tasks = all_tasks - set(flagged)
    grid = {(c['task'], int(c['seed'])) for c in cells}
    integrity_failed = [c for c in cells if c.get('integrity_ok') is False]
    rep: dict[str, Any] = {
        'labels': labels, 'tasks': len(all_tasks), 'baseline': baseline, 'primary_family': [f'{x}-{baseline}' for x in primary],
        'completeness': {}, 'rates': {}, 'pass_at_k': {}, 'primary': {}, 'secondary': {}, 'sensitivity': {},
        'discordance': {}, 'economics': {}, 'pareto': [], 'flagged_tasks': sorted(flagged),
        'carried_forward_cells': sum(1 for c in cells if c.get('carried_forward')),
        'integrity': {'policy': 'primary = all cells (ITT); integrity-failed (task, seed) pairs excluded from both arms '
                                'in the sensitivity excluding_integrity_failures',
                      'failed_cells': len(integrity_failed),
                      'by_label': {lab: sorted(f"{c['task']}@{c['seed']}: {','.join(c.get('integrity_flags') or [])}"
                                               for c in integrity_failed if c['label'] == lab)
                                   for lab in sorted({c['label'] for c in integrity_failed})}},
        'settings': {'boot': boot, 'flips': flips, 'alpha': alpha, 'rng_seed': RNG_SEED,
                     'exact_max_nonzero': EXACT_MAX_NONZERO, 'bootstrap': 'stratified by difficulty, percentile'},
    }
    for lab in labels:
        cs = [c for c in cells if c['label'] == lab]
        ev = [c for c in cs if c.get('passed') is not None]
        have = {(c['task'], int(c['seed'])) for c in cs}
        rep['completeness'][lab] = {'cells': len(cs), 'evaluated': len(ev), 'infra': sum(1 for c in cs if c['infra']),
                                    'ledger_refused': sum(1 for c in cs if c.get('ledger_refused')),
                                    'integrity_failed': sum(1 for c in cs if c.get('integrity_ok') is False),
                                    'missing_vs_grid': len(grid - have), 'tasks': len({c['task'] for c in cs})}
        tt = task_table(cells, lab)
        rep['rates'][lab] = {'attempt_pass_rate': (sum(1 for c in ev if c['passed']) / len(ev)) if ev else None,
                             'task_mean_pass_rate': float(np.mean([np.mean(list(v.values())) for v in tt.values()]))
                             if tt else None}
        pk = {}
        for k in (1, 2, 3):
            vals = [pass_at_k(len(v), int(sum(v.values())), k) for v in tt.values()]
            vals = [x for x in vals if x is not None]
            pk[f'pass@{k}'] = float(np.mean(vals)) if vals else None
        rep['pass_at_k'][lab] = pk

    # primary family (Holm)
    pvals = {}
    for x in primary:
        key = f'{x}-{baseline}'
        rep['primary'][key] = contrast(cells, x, baseline, difficulty, boot=boot, flips=flips, mde_z=Z_9875)
        if rep['primary'][key].get('estimate') is None:
            raise ValueError(f'primary contrast {key} has no paired evaluated task: the Holm family is never shrunk')
        pvals[key] = rep['primary'][key]['p_signflip']
    for key, h in holm(pvals, alpha).items():
        rep['primary'][key]['holm'] = h

    # secondary (descriptive)
    sec_pairs = []
    for x in labels:
        if x == baseline:
            continue
        if x not in primary:
            sec_pairs.append((x, baseline))
        if 'A' in labels and x != 'A':
            sec_pairs.append((x, 'A'))
    if 'B' in labels:
        sec_pairs += [('B', x) for x in primary if x in labels]
    if len([x for x in primary if x in labels]) == 2:
        sec_pairs.append(tuple(x for x in primary))
    if baseline in labels and 'A' in labels:
        sec_pairs.append((baseline, 'A'))
    for x, y in dict.fromkeys(sec_pairs):
        rep['secondary'][f'{x}-{y}'] = contrast(cells, x, y, difficulty, boot=boot, flips=flips)
    if 'B' in labels and baseline in labels:
        for x in primary:
            if x in labels:
                rep['secondary'][f'gap_closed_{x}'] = gap_closed(cells, x, baseline, 'B', difficulty, boot=boot)

    # sensitivity: judge-defect exclusion (all arms identically) and infra-as-excluded
    sens = {}
    for x in primary:
        if x in labels and baseline in labels:
            key = f'{x}-{baseline}'
            sens[key] = {
                'excluding_flagged_tasks': contrast(cells, x, baseline, difficulty, boot=boot, flips=flips,
                                                    tasks=sens_tasks) if flagged else None,
                'excluding_infra_attempts': contrast(cells, x, baseline, difficulty, boot=boot, flips=flips,
                                                     exclude_infra=True),
                'excluding_integrity_failures': contrast(
                    cells, x, baseline, difficulty, boot=boot, flips=flips,
                    drop={(c['task'], int(c['seed'])) for c in integrity_failed if c['label'] in (x, baseline)}),
            }
            pa = rep['primary'].get(key, {})
            sb = sens[key]['excluding_flagged_tasks']
            if sb and pa.get('ci95') and sb.get('ci95') and None not in pa['ci95'] and None not in sb['ci95']:
                sig_a = pa['ci95'][0] > 0 or pa['ci95'][1] < 0
                sig_b = sb['ci95'][0] > 0 or sb['ci95'][1] < 0
                sens[key]['conclusion_differs'] = sig_a != sig_b or (pa['estimate'] > 0) != (sb['estimate'] > 0)
    rep['sensitivity'] = sens

    for x in labels:
        if x != baseline and baseline in labels:
            rep['discordance'][f'{x}-vs-{baseline}'] = discordance(cells, x, baseline)
    for lab in labels:
        rep['economics'][lab] = economics(cells, lab)

    # Pareto / trade-off statements vs C and vs B
    for x in labels:
        for y in ([baseline] if baseline in labels else []) + (['B'] if 'B' in labels else []):
            if x == y:
                continue
            acc = contrast(cells, x, y, difficulty, boot=boot, flips=min(flips, 20_000))
            cost = metric_contrast(cells, x, y, 'cold_usd', difficulty, boot=boot)
            lat = metric_contrast(cells, x, y, 'gross_s', difficulty, boot=boot)
            rep['pareto'].append(pareto_statement(x, y, {'estimate': acc.get('estimate'), 'ci95': acc.get('ci95'),
                                                         'p_signflip': acc.get('p_signflip')},
                                                  cost, lat))
    return rep


# ============================================================================================ markdown
def _p(v, fmt='{:+.3f}'):
    return '-' if v is None else fmt.format(v)


def _ci(ci, fmt='{:+.3f}'):
    if not ci or ci[0] is None:
        return '-'
    return f'[{fmt.format(ci[0])}, {fmt.format(ci[1])}]'


def render(rep: dict, *, title: str) -> str:
    L = [f'# {title}', '',
         'Unit of inference = task (per-task mean over paired seeds). CIs: stratified task-cluster percentile bootstrap '
         f"({rep['settings']['boot']} resamples); p: sign-flip permutation on per-task differences; Holm over the "
         f"primary family {rep['primary_family']} at α = {rep['settings']['alpha']}. Secondary contrasts are "
         'descriptive (unadjusted).', '']
    if rep['carried_forward_cells']:
        L += [f"**{rep['carried_forward_cells']} cells carried forward from matched C (historical smoke only; not "
              'allowed by the FG3 protocol).**', '']
    L += ['## Completeness and rates', '', '| arm | cells | evaluated | infra (ledger-refused) | integrity failed | '
          'missing vs grid | tasks | attempt pass | task-mean pass | pass@1 | pass@2 | pass@3 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for lab in rep['labels']:
        c, r, pk = rep['completeness'][lab], rep['rates'][lab], rep['pass_at_k'][lab]
        L.append(f"| {lab} | {c['cells']} | {c['evaluated']} | {c['infra']} ({c.get('ledger_refused', 0)}) | "
                 f"{c.get('integrity_failed', 0)} | {c.get('missing_vs_grid', 0)} | {c['tasks']} | "
                 f"{_p(r['attempt_pass_rate'], '{:.3f}')} | {_p(r['task_mean_pass_rate'], '{:.3f}')} | "
                 f"{_p(pk['pass@1'], '{:.3f}')} | {_p(pk['pass@2'], '{:.3f}')} | {_p(pk['pass@3'], '{:.3f}')} |")
    L += ['', '## Primary contrasts (Holm)', '', '| contrast | tasks | estimate | 95% CI | p (sign-flip) | method | '
          'p Holm | reject | X>Y / Y>X tasks | MDE (80%, Holm step 1) | CI & test agree |',
          '|---|---:|---:|---|---:|---|---:|---|---|---:|---|']
    for k, c in rep['primary'].items():
        h = c.get('holm') or {}
        L.append(f"| {k} | {c['tasks']} | {_p(c.get('estimate'))} | {_ci(c.get('ci95'))} | {_p(c.get('p_signflip'), '{:.4f}')} | "
                 f"{c.get('p_method', '-')} | {_p(h.get('p_holm'), '{:.4f}')} | {h.get('reject', '-')} | "
                 f"{c.get('x_better_tasks', '-')}/{c.get('y_better_tasks', '-')} | {_p(c.get('mde_80'), '{:.3f}')} | "
                 f"{c.get('ci_test_agree', '-')} |")
    L += ['', 'A primary claim needs the Holm-adjusted sign-flip rejection; when the bootstrap CI and the test disagree '
          '(few discordant tasks), the result is reported as not demonstrated.']
    L += ['', '### By difficulty (primary)', '']
    for k, c in rep['primary'].items():
        L.append(f'* {k}: ' + '; '.join(f"{s}: {_p(v['estimate'])} ({v['tasks']} tasks; X {v['x_rate']:.3f} vs "
                                        f"Y {v['y_rate']:.3f})" for s, v in (c.get('by_difficulty') or {}).items()))
    L += ['', '## Secondary contrasts (descriptive)', '', '| contrast | tasks | estimate | 95% CI | p (unadjusted) |',
          '|---|---:|---:|---|---:|']
    for k, c in rep['secondary'].items():
        if k.startswith('gap_closed_'):
            L.append(f"| {k} = (X−C)/(B−C) | {c['tasks']} | {_p(c.get('estimate'), '{:.3f}')} | "
                     f"{_ci(c.get('ci95'), '{:.3f}')} | undefined resamples {c.get('undefined_resamples', '-')} |")
        else:
            L.append(f"| {k} | {c['tasks']} | {_p(c.get('estimate'))} | {_ci(c.get('ci95'))} | "
                     f"{_p(c.get('p_signflip'), '{:.4f}')} |")
    L += ['', '## Sensitivity', '']
    for k, s in rep['sensitivity'].items():
        a, b = s.get('excluding_flagged_tasks'), s.get('excluding_infra_attempts')
        if a:
            L.append(f"* {k} excluding judge-flagged tasks {rep['flagged_tasks']} (all arms): {_p(a.get('estimate'))} "
                     f"{_ci(a.get('ci95'))}, p {_p(a.get('p_signflip'), '{:.4f}')}; conclusion differs from primary: "
                     f"{s.get('conclusion_differs')}")
        else:
            L.append(f'* {k}: no judge-flagged tasks supplied (sensitivity = primary)')
        L.append(f"* {k} excluding infra attempts: {_p(b.get('estimate'))} {_ci(b.get('ci95'))}")
        i = s.get('excluding_integrity_failures') or {}
        L.append(f"* {k} excluding integrity-failed (task, seed) pairs: {_p(i.get('estimate'))} {_ci(i.get('ci95'))}, "
                 f"p {_p(i.get('p_signflip'), '{:.4f}')} ({i.get('tasks', 0)} tasks)")
    integ = rep.get('integrity') or {}
    L += ['', '## Integrity (matched-state pairing, eval binding, ledger refusals)', '',
          f"Policy: {integ.get('policy', '-')}. Integrity-failed cells: {integ.get('failed_cells', 0)}.", '']
    for lab, items in (integ.get('by_label') or {}).items():
        L.append(f"* {lab}: " + '; '.join(f'`{x}`' for x in items[:30]) + (' …' if len(items) > 30 else ''))
    L += ['', '## Rescues / regressions / reach vs matched C (attempt level)', '',
          '| arm | attempts | rescues / C-fail | regressions / C-pass | rescue tasks | regression tasks | reach | '
          'delivered | abstained | conversion (trig C-fail) | harm (trig C-pass) | carried fwd |',
          '|---|---:|---|---|---:|---:|---|---:|---:|---|---|---:|']
    for k, d in rep['discordance'].items():
        L.append(f"| {k} | {d['attempts']} | {d['rescues']}/{d['rescue_den_c_fail']} | {d['regressions']}/"
                 f"{d['regression_den_c_pass']} | {d['rescue_tasks']} | {d['regression_tasks']} | {d['reach_triggered']} "
                 f"({_p(d['reach_rate'], '{:.3f}')}) | {d['delivered']} | {d['abstained']} | {d['conversion']} | "
                 f"{d['harm']} | {d['carried_forward']} |")
    L += ['', '## Economics and latency (failed calls included; carried-forward cells excluded)', '',
          '| arm | attempts | paid req (failed) | cache hits | tokens in/out | own actual $ | plan $ (shared) | spec $ | '
          'cold $/att | cold $/success | amortized $/att | amortized $/success | local net s | decode tok | '
          'gross med [IQR] s | p95 s | cold-latency med s |',
          '|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|']
    for lab, e in rep['economics'].items():
        if not e.get('attempts'):
            continue
        L.append(f"| {lab} | {e['attempts']} | {e['requests_paid']} ({e['requests_failed']}) | {e['cache_hits']} | "
                 f"{e['tokens_in']}/{e['tokens_out']} | {e['usd_own_actual']:.4f} | {e['usd_plan_shared']:.4f} | "
                 f"{e['usd_spec_per_task']:.4f} | {e['cold_usd_per_attempt']:.5f} | {_p(e['cold_usd_per_success'], '{:.5f}')} | "
                 f"{e['actual_amortized_usd_per_attempt']:.5f} | {_p(e['actual_amortized_usd_per_success'], '{:.5f}')} | "
                 f"{e['local_net_s_total']:.0f} | {e['local_decode_tokens']} | {_p(e['gross_s_median'], '{:.1f}')} "
                 f"[{_p(e['gross_s_q1'], '{:.1f}')}, {_p(e['gross_s_q3'], '{:.1f}')}] | {_p(e['gross_s_p95'], '{:.1f}')} | "
                 f"{_p(e['cold_latency_s_median'], '{:.1f}')} |")
    L += ['', 'USD is token-derived at standard list prices (not invoices). Amortized = own fresh spend + per-task '
          'plan-v1 (shared by C/F/G, charged to each arm and shown separately) + per-task spec artifacts, over attempts. '
          'Local compute is not free: GPU seconds and decode tokens are reported; energy is not modelled here.', '',
          '## Pareto / trade-off statements', '',
          'A dominance claim requires every axis (accuracy, cold $/attempt, gross latency) to be CI-supported better '
          '(or exactly equal) for one arm; otherwise the statement is a trade-off or "no claim".', '']
    for p in rep['pareto']:
        L.append(f"* **{p['x']} vs {p['y']}**: {p['statement']} — accuracy {_p(p['accuracy'].get('estimate'))} "
                 f"{_ci(p['accuracy'].get('ci95'))}; cold $/att {_p(p['cost_usd_per_attempt'].get('estimate'), '{:+.5f}')} "
                 f"{_ci(p['cost_usd_per_attempt'].get('ci95'), '{:+.5f}')}; gross s "
                 f"{_p(p['gross_latency_s'].get('estimate'), '{:+.1f}')} {_ci(p['gross_latency_s'].get('ci95'), '{:+.1f}')}")
    return '\n'.join(L) + '\n'


# ============================================================================================ CLI
def main(argv: list[str] | None = None) -> int:
    from . import analyze_fg3
    ap = argparse.ArgumentParser(description='FG3 benchmark statistical analysis (task-clustered).')
    ap.add_argument('batches', nargs='+')
    ap.add_argument('--study', default=None, help='study root holding runs/ (default fg3-study)')
    ap.add_argument('--fg2-study', default=None)
    ap.add_argument('--fg1-study', default=None)
    ap.add_argument('--ledger', default=None)
    ap.add_argument('--map', action='append', default=[], help='ARM=LABEL (repeatable)')
    ap.add_argument('--primary', default='F,G')
    ap.add_argument('--baseline', default='C')
    ap.add_argument('--flagged-tasks', default='')
    ap.add_argument('--flagged-file', default=None)
    ap.add_argument('--task-manifest', action='append', default=[])
    ap.add_argument('--boot', type=int, default=DEFAULT_BOOT)
    ap.add_argument('--flips', type=int, default=DEFAULT_FLIPS)
    ap.add_argument('--alpha', type=float, default=0.05)
    ap.add_argument('--carry-forward-manifest', default=None,
                    help='historical smoke only: JSON listing the exact cells that may be carried from a source arm')
    ap.add_argument('--out')
    ap.add_argument('--json', dest='json_out')
    ap.add_argument('--title', default='FG3 benchmark analysis')
    args = ap.parse_args(argv)
    s3 = Path(args.study) if args.study else analyze_fg3.FG3_STUDY
    s2 = Path(args.fg2_study) if args.fg2_study else analyze_fg3.FG2_STUDY
    s1 = Path(args.fg1_study) if args.fg1_study else analyze_fg3.FG1_STUDY
    rows, inv, _ = analyze_fg3.collect(args.batches, fg3_study=s3, fg2_study=s2, fg1_study=s1,
                                       ledger_path=Path(args.ledger) if args.ledger else None)
    mapping = dict(DEFAULT_MAP)
    for m in args.map:
        k, v = m.split('=', 1)
        mapping[k] = v
    manifests = [Path(p) for p in args.task_manifest] or [s3 / 'tasks-manifest.json', s2 / 'tasks-manifest.json']
    difficulty = load_difficulty(manifests)
    flagged = {t.strip() for t in args.flagged_tasks.split(',') if t.strip()}
    if args.flagged_file:
        flagged |= {t.strip() for t in Path(args.flagged_file).read_text(encoding='utf-8').split() if t.strip()}
    flagged = {t if t.startswith('lcb-') else f'lcb-atcoder-{t}' for t in flagged}
    carry = load_carry_forward(args.carry_forward_manifest) if args.carry_forward_manifest else None
    cells = cells_from_rows(rows, mapping=mapping, difficulty=difficulty, carry_forward=carry)
    rep = analyze(cells, difficulty=difficulty, primary=[x.strip() for x in args.primary.split(',') if x.strip()],
                  baseline=args.baseline, flagged=flagged, boot=args.boot, flips=args.flips, alpha=args.alpha)
    rep['inventory'] = inv
    rep['batches'] = args.batches
    md = render(rep, title=args.title + ': ' + ', '.join(args.batches))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(md, encoding='utf-8')
        print('wrote', args.out)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(rep, indent=1, default=str) + '\n', encoding='utf-8')
        print('wrote', args.json_out)
    for k, c in rep['primary'].items():
        print(f"{k}: est {_p(c.get('estimate'))} CI {_ci(c.get('ci95'))} p {_p(c.get('p_signflip'), '{:.4f}')} "
              f"holm {(c.get('holm') or {}).get('p_holm')}")
    for p in rep['pareto']:
        print(p['statement'])
    return 0


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    raise SystemExit(main())
