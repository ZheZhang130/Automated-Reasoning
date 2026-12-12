"""Offline strict-vs-defer trigger simulator over recorded live-C trajectories (Condition G3).

Replays recorded live-C trajectories (from ``fg-study`` census/det batches, ``fg2-study`` ``pc``/``det3``,
and future ``fg3-study`` live-C batches) through the exact ``GController3`` state machine and live ``Budget``
rules using **ONLY public trajectory information** (``result.json``, ``attempts.jsonl``,
``agent-*/result.json`` events, ``agent-*/trajectory.json`` messages).

Because deterministic local execution (pinned Ollama + fixed seed + temp=0) makes any non-firing G trajectory
byte-identical to live C, offline simulation identifies:
  1. Whether and at which action/call ``strict`` (``G3-replan``) and ``defer`` (``G3-defer``) would fire.
  2. Exact frontier calls saved by ``defer`` (where ``strict`` fires and ``defer`` does not).
  3. Which states are guaranteed identical to live C under ``defer`` vs. which states **require live defer runs**
     (any state where ``defer`` fires, since its intervention point differs from both C and strict).
  4. Local budget headroom (``actions_left``, ``repairs_used``) and any budget-guard blocks or stall skips.

Hidden evaluation verdicts (``eval/<run_id>.json``) are NEVER read during simulation; they may optionally be
joined afterward strictly to label offline research cohorts (``self_recover`` vs. ``fail_public`` vs. ``pphf``).

Usage:
    python -m fg.g3_defer_sim DIR [DIR ...] [--json-out FILE.json] [--md-out FILE.md] [--no-hidden]
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any

from guided_agent.common import sha256_bytes, utc_now, write_json

from . import g3_replan

EMPTY_SHA256 = sha256_bytes(b'')


class _RepairLimitReached(Exception):
    """Mirror of ``local_baseline.runner.Budget`` raising ``RepairLimit``."""


class _ReplayBudget:
    """Exact mirror of ``local_baseline.runner.Budget`` (lines 63–90) without importing Docker/probe."""

    def __init__(self, actions: int = 20, repairs: int = 3):
        self.action_limit = int(actions)
        self.repair_limit = int(repairs)
        self.actions = 0
        self.repairs = 0
        self.failed_hash: str | None = None
        self.repairing = False
        self.events: list[dict] = []

    def changed(self, before: str | None, after: str | None) -> None:
        if self.failed_hash is not None and not self.repairing and after != before:
            self.repairs += 1
            self.repairing = True
            self.events.append({'event': 'repair_start', 'repair': self.repairs, 'action': self.actions})
            if self.repairs > self.repair_limit:
                raise _RepairLimitReached()

    def tested(self, digest: str | None, returncode: int) -> None:
        if digest != self.failed_hash:
            self.repairing = False
        self.failed_hash = digest if returncode else None

_DUMMY_VALID_G3_REPLY = """## Diagnosis
Offline simulator probe. Confidence: high.

## Defect class
IMPLEMENTATION

## Decision
RETAIN

## Plan to implement now
1. (FIX) Simulator placeholder step.

## Check
Simulator placeholder check. O(1).
"""


class _SimEnv:
    def __init__(self, budget: _ReplayBudget, deadline: float):
        self.budget = budget
        self.deadline = deadline
        self.evidence: list[dict] = []
        self.source: bytes | None = None

    def snapshot(self) -> bytes | None:
        return self.source


class _SimAgent:
    def __init__(self, env: _SimEnv):
        self.env = env
        self.messages: list[dict] = []
        self._start_time = time.time()

    def add_messages(self, *msgs: dict) -> list[dict]:
        self.messages.extend(msgs)
        return list(msgs)


class _SynthSourceMap:
    """Bijective map from recorded real source sha256 hashes to synthetic bytes for exact GController3 replay."""

    def __init__(self):
        self._by_real: dict[str, tuple[bytes, str]] = {}

    def bytes_and_digest(self, real_sha: str | None) -> tuple[bytes | None, str | None]:
        if not real_sha:
            return None, None
        if real_sha == EMPTY_SHA256:
            return b'', EMPTY_SHA256
        hit = self._by_real.get(real_sha)
        if hit is not None:
            return hit
        raw = f'# sim-candidate:{real_sha}\n'.encode('ascii')
        dig = sha256_bytes(raw)
        self._by_real[real_sha] = (raw, dig)
        return raw, dig


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8'))


def _read_attempts(run_dir: Path) -> list[dict]:
    p = run_dir / 'attempts.jsonl'
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text(encoding='utf-8').splitlines() if line.strip()]


def _load_agent_artifacts(run_dir: Path) -> tuple[list[dict], list[dict], dict]:
    agent_dirs = sorted(p for p in run_dir.glob('agent-*') if p.is_dir())
    if not agent_dirs:
        return [], [], {}
    ag = agent_dirs[0]
    ag_res = _read_json(ag / 'result.json') if (ag / 'result.json').is_file() else {}
    traj = _read_json(ag / 'trajectory.json') if (ag / 'trajectory.json').is_file() else {}
    return list(ag_res.get('events') or []), list(traj.get('messages') or []), ag_res


def _discover_c_run_dirs(inputs: list[Path]) -> list[tuple[str, Path]]:
    """Expand batch directories or direct run directories into sorted ``(batch_label, run_dir)`` pairs for arm C."""
    found: list[tuple[str, Path]] = []
    seen_paths: set[Path] = set()
    for raw in inputs:
        p = Path(raw)
        if not p.exists():
            raise FileNotFoundError(f'Input directory not found: {p}')
        if (p / 'result.json').is_file():
            rec = _read_json(p / 'result.json')
            if rec.get('arm') == 'C':
                rp = p.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    found.append((rec.get('batch') or p.parent.name, p))
            continue
        for res_path in sorted(p.glob('*/result.json')):
            run_dir = res_path.parent
            if '.incomplete-' in run_dir.name or run_dir.name.startswith('_'):
                continue
            rec = _read_json(res_path)
            if rec.get('arm') != 'C':
                continue
            rp = run_dir.resolve()
            if rp not in seen_paths:
                seen_paths.add(rp)
                found.append((rec.get('batch') or p.name, run_dir))
    return found


def _classify_trigger_kind(would_fire: bool, reason: str | None, blocked_reason: str | None) -> str:
    if blocked_reason:
        return f'blocked:{blocked_reason}'
    if not would_fire or not reason:
        return 'none'
    if reason.startswith('deferred_second_failure'):
        return 'second_failure'
    if reason.startswith('deferred_'):
        return reason.removeprefix('deferred_')
    if reason.startswith('qualifying:'):
        return 'first_failure'
    return reason


def _replay_policy(
    *,
    policy: str,
    rec: dict,
    events: list[dict],
    messages: list[dict],
    attempts: list[dict],
    tmp_root: Path,
) -> dict[str, Any]:
    """Replay one live-C trajectory through ``GController3(trigger_policy=policy)`` using ONLY public data."""
    budgets_cfg = rec.get('budgets') or {}
    action_limit = int(budgets_cfg.get('actions') or 20)
    repair_limit = int(budgets_cfg.get('repairs') or 3)
    seconds_limit = float(budgets_cfg.get('seconds') or 600.0)

    budget = _ReplayBudget(actions=action_limit, repairs=repair_limit)
    env = _SimEnv(budget=budget, deadline=time.monotonic() + seconds_limit)
    agent = _SimAgent(env)
    synth = _SynthSourceMap()
    prov = g3_replan.FixedProvider3(text=_DUMMY_VALID_G3_REPLY)

    ctrl = g3_replan.GController3(
        mode='replan',
        provider=prov,
        statement=f'offline-sim:{rec["task_id"]}',
        plan_text='offline-sim-plan',
        task_id=rec['task_id'],
        out_dir=tmp_root / policy,
        trigger_policy=policy,
        arm='G3-defer' if policy == 'defer' else 'G3-replan',
        seed=rec.get('seed'),
        draw_index=1,
    )

    ev_idx = 0
    att_idx = 0
    prev_real_sha: str | None = None
    fired_real_sha: str | None = None
    stopped_on_delivery = False
    repair_limit_hit = False

    i = 0
    n_msgs = len(messages)
    while i < n_msgs:
        m = messages[i]
        role = m.get('role')
        if role == 'exit':
            agent.add_messages(m)
            break

        if role == 'assistant':
            agent.add_messages(m)
            if ev_idx >= len(events):
                i += 1
                continue
            ev = events[ev_idx]
            ev_idx += 1

            # Check whether the next message is this step's user observation (not exit / FormatError)
            obs_msg = None
            if i + 1 < n_msgs:
                nxt = messages[i + 1]
                if nxt.get('role') == 'user' and not g3_replan.is_format_error_message(nxt):
                    obs_msg = nxt

            if ev.get('submitted'):
                budget.actions = int(ev.get('action') or (budget.actions + 1))
                env.evidence.append(ev)
                if obs_msg is not None:
                    agent.add_messages(obs_msg)
                    i += 2
                else:
                    i += 1
                break

            real_sha = ev.get('source_sha256')
            raw_bytes, synth_sha = synth.bytes_and_digest(real_sha)
            env.source = raw_bytes
            budget.actions = int(ev.get('action') or (budget.actions + 1))

            if ev.get('recognized_public_test'):
                env.evidence.append(ev)
                att = attempts[att_idx] if att_idx < len(attempts) else None
                att_idx += 1
                rc = 0 if ev.get('public_status') == 'pass' else 1
                budget.tested(real_sha, rc)
                prev_real_sha = real_sha

                if att is not None:
                    att_res = dict(att.get('result') or {})
                    att_real_sha = att.get('source_sha256')
                    att_bytes, att_synth_sha = synth.bytes_and_digest(att_real_sha)
                    if att_res.get('code_sha256'):
                        if att_real_sha and att_res['code_sha256'] == att_real_sha:
                            att_res['code_sha256'] = att_synth_sha
                        else:
                            att_res['code_sha256'] = '0' * 64  # preserve recorded mismatch
                    ctrl.on_public_result(
                        result=att_res,
                        source=att_bytes,
                        digest=att_synth_sha,
                        budget=budget,
                        deadline=env.deadline,
                    )
                if obs_msg is not None:
                    agent.add_messages(obs_msg)
                    i += 2
                else:
                    i += 1
                if ctrl.pending is not None:
                    fired_real_sha = real_sha
                    ctrl.deliver(agent)
                    stopped_on_delivery = True
                    break
            else:
                env.evidence.append(ev)
                try:
                    budget.changed(prev_real_sha, real_sha)
                except _RepairLimitReached:
                    # Live TaskEnvironment.execute raises RepairLimit before execute_actions returns.
                    repair_limit_hit = True
                    prev_real_sha = real_sha
                    i += 1
                    break
                prev_real_sha = real_sha
                if obs_msg is not None:
                    agent.add_messages(obs_msg)
                    i += 2
                else:
                    i += 1
                if ctrl.observe_non_test_step(agent) and ctrl.pending is not None:
                    fired_real_sha = ctrl.record.get('deferred_first_failure_sha256')
                    # Map synth back to real sha for stall trigger (equals real_sha since snapshot matched)
                    fired_real_sha = real_sha
                    ctrl.deliver(agent)
                    stopped_on_delivery = True
                    break
        else:
            agent.add_messages(m)
            next_is_exit = (i + 1 < n_msgs and messages[i + 1].get('role') == 'exit')
            if g3_replan.is_format_error_message(m) and not next_is_exit:
                if ctrl.observe_format_error(agent) and ctrl.pending is not None:
                    fired_real_sha = prev_real_sha
                    ctrl.deliver(agent)
                    stopped_on_delivery = True
                    break
            i += 1

    ctrl.finalize(agent.messages, env.evidence)
    rec_g = ctrl.record
    would_fire = bool(rec_g['frontier_requested'])
    blocked_reason = rec_g['error_category'] if (rec_g['trigger_observed'] and not would_fire) else None
    trigger_reason = rec_g.get('trigger_reason')
    iv0 = rec_g['interventions'][0] if rec_g.get('interventions') else None

    out = {
        'would_fire': would_fire,
        'trigger_observed': bool(rec_g['trigger_observed']),
        'blocked_reason': blocked_reason,
        'trigger_kind': _classify_trigger_kind(would_fire, trigger_reason, blocked_reason),
        'trigger_reason': trigger_reason,
        'action': rec_g.get('trigger_action') if rec_g['trigger_observed'] else None,
        'model_call_index': iv0.get('trigger_model_call_index') if iv0 else rec_g.get('trigger_model_call_index'),
        'actions_left': rec_g.get('actions_left_at_trigger') if rec_g['trigger_observed'] else None,
        'repairs_used': rec_g.get('repairs_used_at_trigger') if rec_g['trigger_observed'] else None,
        'verdict': rec_g.get('trigger_verdict') if rec_g['trigger_observed'] else None,
        'candidate_sha256': fired_real_sha if rec_g['trigger_observed'] else None,
        'sim_repairs_at_stop': min(budget.repairs, budget.repair_limit),
        'sim_stopped_on_repair_limit': repair_limit_hit,
        'sim_stopped_on_delivery': stopped_on_delivery,
    }
    if policy == 'defer':
        out['deferred_first_failure_action'] = rec_g.get('deferred_first_failure_action')
        out['deferred_passed_without_trigger'] = bool(rec_g.get('deferred_passed_without_trigger', False))
        out['deferred_exited_without_trigger'] = bool(rec_g.get('deferred_exited_without_trigger', False))
        out['deferred_stall_skips'] = list(rec_g.get('deferred_stall_skips') or [])
    return out


def simulate_run(run_dir: Path, *, batch_label: str | None = None, join_hidden: bool = True) -> dict[str, Any]:
    """Simulate strict and defer policies on a single live-C run directory."""
    run_dir = Path(run_dir)
    rec = _read_json(run_dir / 'result.json')
    if rec.get('arm') != 'C':
        raise ValueError(f'Expected arm=="C" in {run_dir}, got {rec.get("arm")!r}')
    attempts = _read_attempts(run_dir)
    events, messages, ag_res = _load_agent_artifacts(run_dir)

    with tempfile.TemporaryDirectory(prefix='g3-sim-') as td:
        td_path = Path(td)
        strict_res = _replay_policy(
            policy='strict', rec=rec, events=events, messages=messages, attempts=attempts, tmp_root=td_path,
        )
        defer_res = _replay_policy(
            policy='defer', rec=rec, events=events, messages=messages, attempts=attempts, tmp_root=td_path,
        )

    pub_failed_any = any(
        (a.get('result') or {}).get('status') == 'candidate_failure'
        and ((a.get('result') or {}).get('first_failure') or {}).get('verdict') in ('WA', 'RE', 'TLE', 'CE')
        and bool(a.get('source_sha256'))
        for a in attempts
    )
    pub_passed_any = any((a.get('result') or {}).get('status') == 'pass' and bool(a.get('source_sha256')) for a in attempts)
    short = rec['task_id'].replace('lcb-atcoder-', '')
    state_key = f"{short}@{int(rec['seed'])}"

    # Verify budget replay parity on non-firing defer runs (full trajectory walked to the end)
    recorded_repairs = rec.get('n_repairs')
    budget_parity_ok = None
    if not defer_res['sim_stopped_on_delivery'] and recorded_repairs is not None:
        budget_parity_ok = (defer_res['sim_repairs_at_stop'] == int(recorded_repairs))

    row: dict[str, Any] = {
        'run_id': rec['run_id'],
        'batch': batch_label or rec.get('batch') or run_dir.parent.name,
        'run_dir': str(run_dir),
        'task_id': rec['task_id'],
        'seed': int(rec['seed']),
        'state_key': state_key,
        'state_id': rec.get('state_id') or state_key,
        'c_exit_status': rec.get('exit_status'),
        'c_raw_exit_status': rec.get('raw_exit_status'),
        'c_n_actions': rec.get('n_actions'),
        'c_n_repairs': recorded_repairs,
        'c_format_errors': rec.get('format_errors'),
        'c_public_attempts': len(attempts),
        'c_public_failed_any': pub_failed_any,
        'c_public_passed_any': pub_passed_any,
        'strict': strict_res,
        'defer': defer_res,
        'call_saved_by_defer': bool(strict_res['would_fire'] and not defer_res['would_fire']),
        'same_outcome_as_c_under_defer': bool(not defer_res['would_fire']),
        'needs_live_defer_run': bool(defer_res['would_fire']),
        'needs_live_strict_run': bool(strict_res['would_fire']),
        'budget_replay_parity_ok': budget_parity_ok,
    }

    if join_hidden:
        ev_path = run_dir.parent / 'eval' / f"{rec['run_id']}.json"
        if ev_path.is_file():
            ev = _read_json(ev_path)
            h_status = ev.get('status')
            if h_status == 'pass':
                c_class = 'self_recover' if pub_failed_any else 'pass_direct'
            elif h_status is None:
                c_class = 'unevaluated'
            elif pub_passed_any:
                c_class = 'pphf'
            elif pub_failed_any:
                c_class = 'fail_public'
            else:
                c_class = 'other_fail'
            row['research_summary_only'] = {
                'hidden_status': h_status,
                'hidden_passed': ev.get('passed'),
                'hidden_total': ev.get('total'),
                'c_trajectory_class': c_class,
            }
        else:
            row['research_summary_only'] = {
                'hidden_status': None,
                'hidden_passed': None,
                'hidden_total': None,
                'c_trajectory_class': 'unevaluated',
            }

    return row


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute public and optional hidden-labeled cohort summaries over a list of simulated rows."""
    n = len(rows)
    strict_fires = [r for r in rows if r['strict']['would_fire']]
    defer_fires = [r for r in rows if r['defer']['would_fire']]
    saved = [r for r in rows if r['call_saved_by_defer']]
    strict_blocked = [r for r in rows if r['strict']['blocked_reason']]
    defer_blocked = [r for r in rows if r['defer']['blocked_reason']]
    defer_exited_no_trig = [
        r for r in rows
        if r['strict']['would_fire'] and not r['defer']['would_fire']
        and not r['defer']['deferred_passed_without_trigger']
    ]

    defer_kinds = Counter(r['defer']['trigger_kind'] for r in rows if r['defer']['trigger_observed'])
    strict_actions_left = [r['strict']['actions_left'] for r in strict_fires if r['strict']['actions_left'] is not None]
    defer_actions_left = [r['defer']['actions_left'] for r in defer_fires if r['defer']['actions_left'] is not None]
    defer_repairs_used = [r['defer']['repairs_used'] for r in defer_fires if r['defer']['repairs_used'] is not None]

    parity_checks = [r['budget_replay_parity_ok'] for r in rows if r['budget_replay_parity_ok'] is not None]
    summary: dict[str, Any] = {
        'total_runs': n,
        'strict_fires': len(strict_fires),
        'strict_blocked': len(strict_blocked),
        'defer_fires': len(defer_fires),
        'defer_blocked': len(defer_blocked),
        'calls_saved_by_defer': len(saved),
        'calls_saved_pct_of_strict': round(100.0 * len(saved) / len(strict_fires), 1) if strict_fires else 0.0,
        'same_outcome_as_c_under_defer': sum(1 for r in rows if r['same_outcome_as_c_under_defer']),
        'needs_live_defer_run': len(defer_fires),
        'defer_passed_without_trigger': sum(1 for r in rows if r['defer']['deferred_passed_without_trigger']),
        'defer_exited_without_trigger_no_pass': len(defer_exited_no_trig),
        'defer_trigger_kinds': dict(sorted(defer_kinds.items())),
        'strict_min_actions_left': min(strict_actions_left) if strict_actions_left else None,
        'defer_min_actions_left': min(defer_actions_left) if defer_actions_left else None,
        'defer_max_repairs_used': max(defer_repairs_used) if defer_repairs_used else None,
        'budget_replay_parity_checked': len(parity_checks),
        'budget_replay_parity_mismatches': sum(1 for ok in parity_checks if not ok),
        'states_needing_live_defer': [
            {
                'state_key': r['state_key'],
                'task_id': r['task_id'],
                'seed': r['seed'],
                'batch': r['batch'],
                'strict_action': r['strict']['action'],
                'defer_action': r['defer']['action'],
                'defer_kind': r['defer']['trigger_kind'],
                'defer_actions_left': r['defer']['actions_left'],
                'defer_repairs_used': r['defer']['repairs_used'],
            }
            for r in defer_fires
        ],
    }

    if rows and 'research_summary_only' in rows[0]:
        by_class: dict[str, dict[str, int]] = {}
        for r in rows:
            cls = r['research_summary_only']['c_trajectory_class']
            bucket = by_class.setdefault(cls, {
                'total': 0, 'strict_fires': 0, 'defer_fires': 0, 'calls_saved': 0,
                'defer_blocked': 0, 'defer_missed_nonpass': 0,
            })
            bucket['total'] += 1
            if r['strict']['would_fire']:
                bucket['strict_fires'] += 1
            if r['defer']['would_fire']:
                bucket['defer_fires'] += 1
            if r['call_saved_by_defer']:
                bucket['calls_saved'] += 1
            if r['defer']['blocked_reason']:
                bucket['defer_blocked'] += 1
            if cls in ('fail_public', 'pphf', 'other_fail') and r['strict']['would_fire'] and not r['defer']['would_fire']:
                bucket['defer_missed_nonpass'] += 1
        summary['research_summary_by_c_class'] = dict(sorted(by_class.items()))
    return summary


def simulate_directories(inputs: list[Path], *, join_hidden: bool = True) -> dict[str, Any]:
    """Run offline strict-vs-defer simulation across all live-C runs found in ``inputs``."""
    discovered = _discover_c_run_dirs(inputs)
    rows = [simulate_run(run_dir, batch_label=batch_label, join_hidden=join_hidden) for batch_label, run_dir in discovered]

    # Group by batch
    by_batch: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_batch.setdefault(r['batch'], []).append(r)

    # Deduplicated unique (task_id, seed) view preserving input directory order
    dedup_rows: list[dict[str, Any]] = []
    seen_states: set[tuple[str, int]] = set()
    duplicates: list[dict[str, Any]] = []
    for r in rows:
        key = (r['task_id'], r['seed'])
        if key in seen_states:
            duplicates.append({'state_key': r['state_key'], 'batch': r['batch'], 'run_id': r['run_id']})
            continue
        seen_states.add(key)
        dedup_rows.append(r)

    return {
        'generated_utc': utc_now(),
        'inputs': [str(p) for p in inputs],
        'join_hidden_for_research_summary': join_hidden,
        'all_runs_summary': summarize_rows(rows),
        'unique_states_summary': summarize_rows(dedup_rows),
        'by_batch_summary': {b: summarize_rows(brows) for b, brows in by_batch.items()},
        'duplicate_runs_omitted_from_unique': duplicates,
        'unique_states': dedup_rows,
        'all_runs': rows,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = [
        '# Offline Strict vs. Defer Trigger Simulation (`fg/g3_defer_sim.py`)',
        '',
        f"**Generated (UTC):** `{report['generated_utc']}`  ",
        '**Trigger decision basis:** Public trajectory information ONLY (`result.json`, `attempts.jsonl`, '
        '`agent-*/result.json`, `agent-*/trajectory.json`) replayed through `GController3` + live `Budget`.  ',
        '**Hidden-outcome note:** Hidden verdicts (where shown) label offline research cohorts ONLY and never '
        'enter trigger logic.',
        '',
        '## 1. Per-Batch Summary',
        '',
        '| Batch | C Runs | Strict Fires | Defer Fires | Calls Saved (`/Strict`) | Defer Blocked | '
        'Defer Trigger Kinds | Needs Live Defer | Budget Parity Mismatches |',
        '|---|---:|---:|---:|---:|---:|---|---:|---:|',
    ]
    for batch, s in report['by_batch_summary'].items():
        kinds = ', '.join(f'`{k}`:{v}' for k, v in s['defer_trigger_kinds'].items()) or '—'
        lines.append(
            f"| `{batch}` | {s['total_runs']} | {s['strict_fires']} | {s['defer_fires']} | "
            f"{s['calls_saved_by_defer']} ({s['calls_saved_pct_of_strict']}%) | {s['defer_blocked']} | "
            f"{kinds} | {s['needs_live_defer_run']} | {s['budget_replay_parity_mismatches']} |"
        )

    u = report['unique_states_summary']
    lines += [
        '',
        '## 2. Deduplicated Unique Live-C States Summary',
        '',
        f"- **Unique `(task_id, seed)` C states:** {u['total_runs']} "
        f"(omitted {len(report['duplicate_runs_omitted_from_unique'])} determinism-check duplicates from unique totals)",
        f"- **Strict (`G3-replan`) would fire:** {u['strict_fires']} / {u['total_runs']} "
        f"(blocked by budget guard: {u['strict_blocked']}; min `actions_left`: {u['strict_min_actions_left']})",
        f"- **Defer (`G3-defer`) would fire:** {u['defer_fires']} / {u['total_runs']} "
        f"(blocked by budget guard: {u['defer_blocked']}; min `actions_left`: {u['defer_min_actions_left']}; "
        f"max `repairs_used`: {u['defer_max_repairs_used']})",
        f"- **Frontier calls saved by defer:** **{u['calls_saved_by_defer']} / {u['strict_fires']} "
        f"({u['calls_saved_pct_of_strict']}%)**",
        f"- **Non-firing states identical to live C under defer:** {u['same_outcome_as_c_under_defer']} / {u['total_runs']}",
        f"- **States requiring live defer runs:** {u['needs_live_defer_run']}",
        f"- **Defer trigger breakdown:** " + (
            ', '.join(f'`{k}`={v}' for k, v in u['defer_trigger_kinds'].items()) or 'none'
        ),
        f"- **Budget replay parity:** {u['budget_replay_parity_checked']} full-trajectory runs checked, "
        f"{u['budget_replay_parity_mismatches']} mismatches",
    ]

    if 'research_summary_by_c_class' in u:
        lines += [
            '',
            '### Offline Research Cohort Breakdown (Hidden Outcomes Joined for Analysis Only)',
            '',
            '| Live-C Trajectory Class | Unique States | Strict Fires | Defer Fires | Calls Saved | Defer Blocked | '
            'Strict-Fire Non-Passes Not Fired by Defer |',
            '|---|---:|---:|---:|---:|---:|---:|',
        ]
        for cls, b in u['research_summary_by_c_class'].items():
            lines.append(
                f"| `{cls}` | {b['total']} | {b['strict_fires']} | {b['defer_fires']} | "
                f"{b['calls_saved']} | {b['defer_blocked']} | {b['defer_missed_nonpass']} |"
            )

    # List states saved by defer (where strict fired and defer did not)
    saved_rows = [r for r in report['unique_states'] if r['call_saved_by_defer']]
    lines += [
        '',
        f'## 3. States Where Defer Saves a Call (Strict Fires, Defer Does Not: n={len(saved_rows)})',
        '',
        'Under deterministic local execution, these states are **identical to live C** under `G3-defer` (0 frontier calls).',
        '',
        '| State | Batch | Strict Act | Defer Outcome | Stall Skips | C Exit (`act`, `rep`) | Hidden Class (Research Only) |',
        '|---|---|---:|---|---:|---|---|',
    ]
    for r in saved_rows:
        d = r['defer']
        if d['blocked_reason']:
            outcome = f"blocked:`{d['blocked_reason']}` (at a{d['action']})"
        elif d['deferred_passed_without_trigger']:
            outcome = '1-retry public pass (no trigger)'
        else:
            outcome = 'exited without 2nd fail/stall'
        hcls = (r.get('research_summary_only') or {}).get('c_trajectory_class', '—')
        lines.append(
            f"| `{r['state_key']}` | `{r['batch']}` | a{r['strict']['action']} | {outcome} | "
            f"{len(d['deferred_stall_skips'])} | `{r['c_exit_status']}` ({r['c_n_actions']}, {r['c_n_repairs']}) | `{hcls}` |"
        )

    # List states requiring live defer runs
    live_rows = [r for r in report['unique_states'] if r['needs_live_defer_run']]
    lines += [
        '',
        f'## 4. States Requiring Live Defer Runs (Defer Fires: n={len(live_rows)})',
        '',
        'Each state below triggers `G3-defer` at a post-failure-1 action and therefore diverges from live C '
        '(and from strict `G3-replan`), so its outcome requires a live `G3-defer` run.',
        '',
        '| State | Batch | Strict Act | Defer Act | Defer Trigger Kind | `actions_left` | `repairs_used` | '
        'C Exit | Hidden Class (Research Only) |',
        '|---|---|---:|---:|---|---:|---:|---|---|',
    ]
    for r in live_rows:
        d = r['defer']
        hcls = (r.get('research_summary_only') or {}).get('c_trajectory_class', '—')
        lines.append(
            f"| `{r['state_key']}` | `{r['batch']}` | a{r['strict']['action']} | a{d['action']} | "
            f"`{d['trigger_kind']}` | {d['actions_left']} | {d['repairs_used']} | "
            f"`{r['c_exit_status']}` | `{hcls}` |"
        )

    lines.append('')
    return '\n'.join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description='Offline strict-vs-defer trigger simulator over live-C trajectories.')
    p.add_argument('dirs', nargs='+', help='Batch directories or individual live-C run directories.')
    p.add_argument('--json-out', default=None, help='Write full JSON report here.')
    p.add_argument('--md-out', default=None, help='Write Markdown summary report here.')
    p.add_argument('--no-hidden', action='store_true', help='Do not join sibling eval/*.json hidden outcomes.')
    args = p.parse_args(argv)

    report = simulate_directories([Path(d) for d in args.dirs], join_hidden=not args.no_hidden)
    md = render_markdown(report)

    if args.json_out:
        out_j = Path(args.json_out)
        out_j.parent.mkdir(parents=True, exist_ok=True)
        write_json(out_j, report)
        print(f'JSON: {out_j}')
    if args.md_out:
        out_m = Path(args.md_out)
        out_m.parent.mkdir(parents=True, exist_ok=True)
        out_m.write_text(md, encoding='utf-8')
        print(f'MD:   {out_m}')
    if not args.md_out:
        print(md)
    else:
        u = report['unique_states_summary']
        print(
            f"Unique C states: {u['total_runs']} | strict fires: {u['strict_fires']} | "
            f"defer fires: {u['defer_fires']} | calls saved: {u['calls_saved_by_defer']} "
            f"({u['calls_saved_pct_of_strict']}%) | budget parity mismatches: {u['budget_replay_parity_mismatches']}"
        )


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    main()
