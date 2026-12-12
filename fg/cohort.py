"""Trigger states from the official C runs and the pre-registered, outcome-blind-within-stratum selection rules.

Every official C run (60 tasks x 3 seeds) is scanned for:
* its first qualifying public failure (G trigger: WA/RE/TLE/CE on a non-empty judged candidate), and
* its first public pass (F trigger).
Final hidden outcomes are used ONLY to define development strata (failure vs safety), never inside inference.

Selection (frozen before any F/G run; see fg/docs/00_PLAN.md):
* G-fail: hidden-fail C runs with a G trigger; one state per task (lowest seed); all medium tasks, then hard tasks in
  sha256(task_id) order, up to ``G_FAIL_N``.
* G-safety: hidden-pass C runs with a G trigger (C recovered by itself); one state per task (lowest seed); tasks in
  sha256(task_id) order, ``G_SAFE_N``.
* F-fail: C public-pass/hidden-fail runs; the gate's offline screen decides which fire live (silent states equal C).
* F-safety: hidden-pass C runs with a public pass on tasks with a bank; one per task (lowest seed), sha256 order.
"""
import hashlib
import json
from pathlib import Path

from guided_agent.diagnosis import QUALIFYING_VERDICTS

OFFICIAL_RUNS = Path(r'E:\CSC2108Local\final-study\runs\final-main')
G_FAIL_N, G_SAFE_N, F_SAFE_N = 8, 3, 6


def _h(text):
    return hashlib.sha256(text.encode()).hexdigest()


def official_c_states(runs=OFFICIAL_RUNS, manifest=None):
    evals = {}
    for f in (runs / 'eval').glob('*.json'):
        d = json.loads(f.read_text(encoding='utf-8'))
        evals[d.get('run_id')] = d
    difficulty = {}
    if manifest:
        difficulty = {k: v.get('difficulty') for k, v in json.loads(Path(manifest).read_text(encoding='utf-8'))['tasks'].items()}
    states = []
    for d in sorted(runs.glob('*-C-s*')):
        if not d.is_dir():
            continue
        res = json.loads((d / 'result.json').read_text(encoding='utf-8'))
        ev = evals.get(res['run_id'], {})
        attempts = [json.loads(line) for line in (d / 'attempts.jsonl').read_text(encoding='utf-8').splitlines() if line]
        g = next((a for a in attempts if a['result'].get('status') == 'candidate_failure' and a.get('source_sha256')
                  and (a['result'].get('first_failure') or {}).get('verdict') in QUALIFYING_VERDICTS), None)
        f = next((a for a in attempts if a['result'].get('status') == 'pass'), None)
        states.append({
            'task_id': res['task_id'], 'seed': res['seed'], 'official_run_id': res['run_id'],
            'difficulty': difficulty.get(res['task_id']), 'hidden_status': ev.get('status'),
            'hidden_passed': ev.get('passed'), 'hidden_total': ev.get('total'), 'exit_status': res['exit_status'],
            'submission_sha256': res.get('submission_sha256'),
            'g_trigger': None if g is None else {'action': g['action'], 'seq': g['seq'], 'sha256': g['source_sha256'],
                                                 'verdict': g['result']['first_failure']['verdict']},
            'f_trigger': None if f is None else {'action': f['action'], 'seq': f['seq'], 'sha256': f['source_sha256']},
            'public_trace': [(a['action'], a['result'].get('status'), (a.get('source_sha256') or '')[:12])
                             for a in attempts],
        })
    return states


def _one_per_task(states):
    best = {}
    for s in sorted(states, key=lambda s: (s['task_id'], s['seed'])):
        best.setdefault(s['task_id'], s)
    return list(best.values())


def select(states, bank_tasks=()):
    g_fail_pool = [s for s in states if s['g_trigger'] and s['hidden_status'] != 'pass']
    g_safe_pool = [s for s in states if s['g_trigger'] and s['hidden_status'] == 'pass']
    f_fail_pool = [s for s in states if s['f_trigger'] and s['hidden_status'] != 'pass']
    f_safe_pool = [s for s in states if s['f_trigger'] and s['hidden_status'] == 'pass' and s['task_id'] in bank_tasks]
    per_task = _one_per_task(g_fail_pool)
    medium = sorted((s for s in per_task if s['difficulty'] != 'hard'), key=lambda s: _h(s['task_id']))
    hard = sorted((s for s in per_task if s['difficulty'] == 'hard'), key=lambda s: _h(s['task_id']))
    g_fail = (medium + hard)[:G_FAIL_N]
    g_safe = sorted(_one_per_task(g_safe_pool), key=lambda s: _h(s['task_id']))[:G_SAFE_N]
    f_safe = sorted(_one_per_task(f_safe_pool), key=lambda s: _h(s['task_id']))[:F_SAFE_N]
    sid = lambda s, kind: f"{kind}:{s['task_id'].replace('lcb-atcoder-', '')}@{s['seed']}"
    return {
        'rules': __doc__,
        'pools': {'g_fail': len(g_fail_pool), 'g_safe': len(g_safe_pool), 'f_fail': len(f_fail_pool),
                  'f_safe': len(f_safe_pool)},
        'g_fail': [s | {'state_id': sid(s, 'G')} for s in g_fail],
        'g_safe': [s | {'state_id': sid(s, 'Gs')} for s in g_safe],
        'g_fail_reserve': [s | {'state_id': sid(s, 'G')} for s in (medium + hard)[G_FAIL_N:]],
        'f_fail': [s | {'state_id': sid(s, 'F')} for s in f_fail_pool],
        'f_safe': [s | {'state_id': sid(s, 'Fs')} for s in f_safe],
    }
