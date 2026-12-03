"""Per-run process, pairing, intervention, and outcome records for FG2 batches.

Usage:
    python -m fg.analyze_fg2 BATCH [BATCH ...] [--out FILE] [--fg2-study DIR] [--fg1-study DIR]

Batch arguments may be:
  - bare batch names (resolved under ``fg2-study/runs/<batch>`` first, then ``fg-study/runs/<batch>``),
  - explicit ``fg2:<batch>`` or ``fg1:<batch>`` prefixes, or
  - direct paths to batch directories.

Pairing to live host C (A1 established bit-identical determinism on this host):
  - Pilot runs pair with ``fg2-study/runs/pc`` (and any live C batch in ``fg2-study``).
  - Dev runs pair with overnight live-C runs in ``fg-study/runs/<batch>``
    (reusing ``fg.analyze_fg.C_REFERENCE_BATCHES``: census, det1, det2, census2, census3).
  - Mid-run arms check exact trigger-time model-call index, assistant response-prefix
    equality up to the intervention, and candidate sha256 equality at the matched trigger
    point. Non-triggered mid-run runs must reproduce live C identically; any divergence is
    explicitly flagged.
  - Upfront arms (C2-direct, C2-refined, C-R0, C2-*+G2-*) alter the turn-0 prompt by design
    and are labelled ``upfront_different_prefix``.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from guided_agent.common import sha256_text

from . import analyze_fg

FG2_STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')
FG1_STUDY = Path(os.environ.get('CSC2108_FG1_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')

FG2_C_REFERENCE_BATCHES = ('pc', 'det3')
QUALIFYING_VERDICTS = ('WA', 'RE', 'TLE', 'CE')

F2_DELIVERY_MARKERS = (
    '[Plan review #',
    '[Verification review #',
    '[Verification check',
    '[Additional input re-check',
)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8'))


def _read_attempts(run_dir: Path) -> list[dict]:
    p = run_dir / 'attempts.jsonl'
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text(encoding='utf-8').splitlines() if line.strip()]


def _is_qualifying_attempt(attempt: dict) -> bool:
    res = attempt.get('result') or {}
    if res.get('suite') not in (None, 'public'):
        return False
    if res.get('status') != 'candidate_failure':
        return False
    verdict = (res.get('first_failure') or {}).get('verdict')
    if verdict not in QUALIFYING_VERDICTS:
        return False
    sha = attempt.get('source_sha256')
    if not sha:
        return False
    jsha = res.get('code_sha256')
    if jsha and jsha != sha:
        return False
    return True


def _classify_c_trajectory(hidden_status: str | None, public_passed_any: bool, public_failed_any: bool) -> str:
    if hidden_status is None:
        return 'unevaluated'
    if hidden_status == 'pass':
        return 'self_recover' if public_failed_any else 'pass_direct'
    if public_passed_any:
        return 'pphf'
    if public_failed_any:
        return 'fail_public'
    return 'other_fail'


def arm_family(arm: str) -> str:
    if arm == 'C':
        return 'C'
    if arm in ('C2-direct', 'C2-refined'):
        return 'C2'
    if arm.startswith('C2-') and '+G2' in arm:
        return 'C2+G2'
    if arm.startswith('G2') or arm.startswith('G2x'):
        return 'G2'
    if arm.startswith('F2-'):
        return 'F2'
    if arm.startswith('G-'):
        return 'G'
    if arm.startswith('F-'):
        return 'F'
    return 'probe'


def is_upfront_arm(arm: str) -> bool:
    return arm == 'C-R0' or arm.startswith('C2-')


def resolve_batch_dir(
    batch_spec: str | Path,
    *,
    fg2_study: Path | None = None,
    fg1_study: Path | None = None,
) -> tuple[str, Path, str]:
    """Resolve a batch specifier to ``(batch_name, batch_dir, study_tag)``."""
    s2 = Path(fg2_study) if fg2_study is not None else FG2_STUDY
    s1 = Path(fg1_study) if fg1_study is not None else FG1_STUDY
    spec_str = str(batch_spec)
    if spec_str.startswith('fg2:'):
        name = spec_str[4:]
        return name, s2 / 'runs' / name, 'fg2'
    if spec_str.startswith('fg1:'):
        name = spec_str[4:]
        return name, s1 / 'runs' / name, 'fg1'
    direct = Path(spec_str)
    if direct.is_dir():
        tag = 'fg2' if str(direct.resolve()).lower().startswith(str(s2.resolve()).lower()) else (
            'fg1' if str(direct.resolve()).lower().startswith(str(s1.resolve()).lower()) else 'custom'
        )
        return direct.name, direct, tag
    cand2 = s2 / 'runs' / spec_str
    if cand2.is_dir():
        return spec_str, cand2, 'fg2'
    cand1 = s1 / 'runs' / spec_str
    if cand1.is_dir():
        return spec_str, cand1, 'fg1'
    raise FileNotFoundError(f'Batch {spec_str!r} not found under {s2 / "runs"} or {s1 / "runs"}')


def _index_c_batch(batch_dir: Path, batch_name: str, study_tag: str, idx: dict[tuple[str, int], dict]) -> None:
    if not batch_dir.is_dir():
        return
    for rp in sorted(batch_dir.glob('*/result.json')):
        if '.incomplete-' in rp.parent.name:
            continue
        rec = _read_json(rp)
        if rec.get('arm') != 'C':
            continue
        key = (rec['task_id'], int(rec['seed']))
        if key in idx:
            continue
        atts = _read_attempts(rp.parent)
        g_fails = [(a.get('action'), a.get('source_sha256')) for a in atts if _is_qualifying_attempt(a)]
        f_passes = [
            (a.get('action'), a.get('source_sha256'))
            for a in atts
            if (a.get('result') or {}).get('status') == 'pass' and a.get('source_sha256')
        ]
        ev_path = batch_dir / 'eval' / f"{rec['run_id']}.json"
        ev = _read_json(ev_path) if ev_path.is_file() else {}
        hidden_status = ev.get('status')
        idx[key] = {
            'study': study_tag,
            'batch': batch_name,
            'dir': rp.parent,
            'run_id': rec['run_id'],
            'task_id': rec['task_id'],
            'seed': int(rec['seed']),
            'state_id': rec.get('state_id'),
            'hidden': hidden_status,
            'hidden_passed': ev.get('passed'),
            'hidden_total': ev.get('total'),
            'exit': rec.get('exit_status'),
            'submission_sha256': rec.get('submission_sha256'),
            'actions': rec.get('n_actions'),
            'repairs': rec.get('n_repairs'),
            'wall_seconds': rec.get('wall_seconds'),
            'local_net_s': rec.get('local_coding_seconds_net'),
            'g_hash': g_fails[0][1] if g_fails else None,
            'g_fail_hashes': g_fails,
            'f_hash': f_passes[0][1] if f_passes else None,
            'f_pass_hashes': f_passes,
            'public_passed_any': bool(f_passes),
            'public_failed_any': bool(g_fails),
            'c_trajectory_class': _classify_c_trajectory(hidden_status, bool(f_passes), bool(g_fails)),
            'responses': analyze_fg._responses(rp.parent),
        }


def live_c_index(
    *,
    fg2_study: Path | None = None,
    fg1_study: Path | None = None,
    extra_batches: list[tuple[str, Path, str]] | tuple[tuple[str, Path, str], ...] = (),
) -> dict[tuple[str, int], dict]:
    """Index live host-C runs across fg2-study (pc) and fg-study (overnight C_REFERENCE_BATCHES).

    Lookup order:
      1. ``fg2-study/runs/pc`` (pilot live C)
      2. ``fg-study/runs/<batch>`` for ``analyze_fg.C_REFERENCE_BATCHES`` (overnight dev live C)
      3. ``fg2-study/runs/det3`` (determinism check fallback if not in fg-study)
      4. Any ``arm == 'C'`` rows in ``extra_batches`` not already indexed.
    """
    s2 = Path(fg2_study) if fg2_study is not None else FG2_STUDY
    s1 = Path(fg1_study) if fg1_study is not None else FG1_STUDY
    idx: dict[tuple[str, int], dict] = {}
    _index_c_batch(s2 / 'runs' / 'pc', 'pc', 'fg2', idx)
    for b in analyze_fg.C_REFERENCE_BATCHES:
        _index_c_batch(s1 / 'runs' / b, b, 'fg1', idx)
    _index_c_batch(s2 / 'runs' / 'det3', 'det3', 'fg2', idx)
    for bname, bdir, stag in extra_batches:
        _index_c_batch(bdir, bname, stag, idx)
    return idx


def _load_trajectory_messages(run_dir: Path) -> list[dict]:
    trajs = sorted(run_dir.glob('agent-*/trajectory.json'))
    if not trajs:
        return []
    try:
        data = _read_json(trajs[0])
    except (OSError, ValueError):
        return []
    return list(data.get('messages') or [])


def _f2_trigger_call_index(f2: dict, run_dir: Path) -> int | None:
    """Count assistant messages strictly before the first F2 intervention message."""
    if f2.get('trigger_model_call_index') is not None:
        return int(f2['trigger_model_call_index'])
    msgs = _load_trajectory_messages(run_dir)
    if not msgs:
        return None
    target_sha = f2.get('message_sha256')
    if target_sha:
        for i, m in enumerate(msgs):
            if m.get('role') == 'user' and sha256_text(str(m.get('content') or '')) == target_sha:
                return sum(mm.get('role') == 'assistant' for mm in msgs[:i])
    for i, m in enumerate(msgs):
        if m.get('role') == 'user':
            text = str(m.get('content') or '')
            if any(marker in text for marker in F2_DELIVERY_MARKERS):
                return sum(mm.get('role') == 'assistant' for mm in msgs[:i])
    return None


def _g_trigger_call_index(rec: dict, run_dir: Path) -> tuple[int | None, list[int]]:
    g = rec.get('g') or {}
    if g.get('trigger_model_call_index') is not None:
        idx = int(g['trigger_model_call_index'])
        indices = [int(x) for x in (g.get('trigger_model_call_indices') or [idx])]
        return idx, indices
    idx = analyze_fg._trigger_calls(rec, run_dir)
    return idx, ([idx] if idx is not None else [])


def _is_replay_response(resp: dict | None) -> bool:
    if not isinstance(resp, dict):
        return False
    if resp.get('cache_hit') is True:
        return True
    if resp.get('cache_hit') is False or resp.get('fresh_request') is True:
        return False
    return str(resp.get('provider') or '').startswith('replay:')


def _extract_g_metrics(rec: dict, run_dir: Path) -> dict:
    """Extract unified intervention, spend, cache, and wait metrics for G and G2 arms."""
    g = rec.get('g') or {}
    is_g2 = g.get('version') == 'g2-v1' or rec.get('arm', '').startswith(('G2', 'C2-'))
    interventions = list(g.get('interventions') or [])

    if interventions:
        cache_hits = 0
        fresh_requests = 0
        new_spend = 0.0
        hist_spend = 0.0
        live_wait = 0.0
        replay_wait = 0.0
        decisions: list[str] = []
        defect_classes: list[str] = []
        ledger_indices: list[int] = []
        request_ids: list[str] = []
        last_provider = None
        last_api_model = None
        last_msg_sha = None
        last_resp_sha = None
        for iv in interventions:
            if iv.get('decision'):
                decisions.append(iv['decision'])
            if iv.get('defect_class'):
                defect_classes.append(iv['defect_class'])
            resp = iv.get('response') or {}
            pkt = iv.get('packet') or {}
            if pkt.get('messages_sha256'):
                last_msg_sha = pkt['messages_sha256']
            if resp.get('response_sha256'):
                last_resp_sha = resp['response_sha256']
            if resp.get('provider'):
                last_provider = resp['provider']
            if resp.get('observed_model') or resp.get('model'):
                last_api_model = resp.get('observed_model') or resp.get('model')
            if resp.get('ledger_index') is not None:
                ledger_indices.append(int(resp['ledger_index']))
            if resp.get('request_id'):
                request_ids.append(resp['request_id'])

            requested = bool(iv.get('frontier_requested'))
            wait = float(iv.get('frontier_wait_seconds') or 0.0)
            if requested:
                # Handle both post-fix (explicit cache_hit/new_spend_usd) and pre-fix g2a runs
                if iv.get('cache_hit') is not None:
                    is_hit = bool(iv['cache_hit'])
                else:
                    is_hit = _is_replay_response(resp)
                if is_hit:
                    cache_hits += 1
                    replay_wait += wait
                    h = iv.get('replayed_historical_cost_usd')
                    if h is None:
                        h = resp.get('original_cost_usd') or resp.get('cost_usd') or 0.0
                    hist_spend += float(h or 0.0)
                else:
                    fresh_requests += 1
                    live_wait += wait
                    ns = iv.get('new_spend_usd')
                    if ns is None:
                        ns = resp.get('cost_usd') or 0.0
                    new_spend += float(ns or 0.0)
    else:
        # Overnight G or G2 with 0 interventions
        resp = g.get('response') or {}
        decisions = [g['decision']] if g.get('decision') else []
        defect_classes = [g['defect_class']] if g.get('defect_class') else []
        ledger_indices = [int(resp['ledger_index'])] if resp.get('ledger_index') is not None else []
        request_ids = [resp['request_id']] if resp.get('request_id') else []
        last_provider = resp.get('provider') or g.get('provider')
        last_api_model = resp.get('observed_model') or resp.get('model')
        last_msg_sha = (g.get('packet') or {}).get('messages_sha256')
        last_resp_sha = resp.get('response_sha256')
        wait = float(g.get('frontier_wait_seconds') or rec.get('frontier_wait_seconds') or 0.0)
        if g.get('frontier_requested'):
            is_hit = bool(g.get('cache_hits')) if g.get('cache_hits') is not None else _is_replay_response(resp)
            if is_hit:
                cache_hits, fresh_requests = 1, 0
                replay_wait, live_wait = wait, 0.0
                new_spend = 0.0
                hist_spend = float(
                    g.get('replayed_historical_cost_usd')
                    or resp.get('original_cost_usd')
                    or resp.get('cost_usd')
                    or 0.0
                )
            else:
                cache_hits, fresh_requests = 0, 1
                live_wait, replay_wait = wait, 0.0
                new_spend = float(g.get('new_spend_usd') if g.get('new_spend_usd') is not None else (resp.get('cost_usd') or 0.0))
                hist_spend = 0.0
        else:
            cache_hits = fresh_requests = 0
            new_spend = hist_spend = live_wait = replay_wait = 0.0

    trig_idx, trig_indices = _g_trigger_call_index(rec, run_dir)
    delivered_count = int(g.get('delivered_count') or (1 if g.get('delivered') else 0))
    first_iv = interventions[0] if interventions else {}
    trig_sha = g.get('trigger_candidate_sha256') or first_iv.get('trigger_candidate_sha256')
    judged_sha = first_iv.get('last_judged_sha256') or (g.get('packet') or {}).get('judge_code_sha256') or trig_sha

    return {
        'trigger_policy': g.get('trigger_policy') or ('strict' if not is_g2 else None),
        'triggered': bool(g.get('trigger_observed')),
        'requested': bool(g.get('frontier_requested')),
        'delivered': bool(g.get('delivered')),
        'interventions_count': delivered_count,
        'augmentations_count': sum(1 for iv in interventions if iv.get('delivered') and iv.get('frontier_requested'))
        if interventions else (1 if (g.get('delivered') and g.get('frontier_requested')) else 0),
        'trigger_reason': g.get('trigger_reason'),
        'trigger_action': g.get('trigger_action'),
        'trigger_verdict': g.get('trigger_verdict'),
        'trigger_candidate_sha256': trig_sha,
        'judged_candidate_sha256': judged_sha,
        'candidate_judged_hash_match': (trig_sha == judged_sha) if (trig_sha and judged_sha) else None,
        'trigger_model_call_index': trig_idx,
        'trigger_model_call_indices': trig_indices,
        'decision': g.get('decision') or (decisions[0] if decisions else None),
        'decisions': decisions,
        'defect_class': g.get('defect_class') or (defect_classes[0] if defect_classes else None),
        'defect_classes': defect_classes,
        'error_category': g.get('error_category'),
        'prompt_id': g.get('prompt_id'),
        'prompt_sha256': g.get('prompt_sha256'),
        'messages_sha256': last_msg_sha,
        'response_sha256': last_resp_sha,
        'provider': last_provider,
        'api_model': last_api_model,
        'cache_hits': cache_hits,
        'fresh_requests': fresh_requests,
        'new_spend_usd': round(new_spend, 6),
        'replayed_historical_cost_usd': round(hist_spend, 6),
        'frontier_wait_live_s': round(live_wait, 3),
        'frontier_wait_replay_s': round(replay_wait, 3),
        'ledger_indices': ledger_indices,
        'request_ids': request_ids,
        'deferred_first_failure_action': g.get('deferred_first_failure_action'),
        'deferred_passed_without_trigger': g.get('deferred_passed_without_trigger'),
        'deferred_exited_without_trigger': g.get('deferred_exited_without_trigger'),
        'deferred_stall_skips_count': len(g.get('deferred_stall_skips') or []),
        'distinct_after': g.get('distinct_candidates_after'),
        'public_pass_after': g.get('public_pass_after'),
    }


def _extract_f2_metrics(rec: dict, run_dir: Path) -> dict:
    """Extract unified gate, intervention, spend, cache, and wait metrics for F2 arms."""
    f2 = rec.get('f2') or {}
    mode = f2.get('mode')
    gate_runs = list(f2.get('gate_runs') or [])
    deliveries = list(f2.get('deliveries') or [])
    fired_runs = [gr for gr in gate_runs if gr.get('fired')]
    first_fired = fired_runs[0] if fired_runs else None
    first_failure = (first_fired.get('first_failure') or {}) if first_fired else {}

    violated_post_ids: list[str] = []
    for gr in fired_runs:
        ff = gr.get('first_failure') or {}
        if ff.get('post_id') and ff['post_id'] not in violated_post_ids:
            violated_post_ids.append(ff['post_id'])
        for df in gr.get('distinct_failures') or []:
            if df.get('post_id') and df['post_id'] not in violated_post_ids:
                violated_post_ids.append(df['post_id'])

    cache_hits = int(f2.get('cache_hits') or 0)
    fresh_requests = int(f2.get('fresh_requests') or 0)
    wait = float(f2.get('frontier_wait_seconds') or rec.get('frontier_wait_seconds') or 0.0)
    if cache_hits > 0 and fresh_requests == 0:
        live_wait, replay_wait = 0.0, wait
    elif fresh_requests > 0 and cache_hits == 0:
        live_wait, replay_wait = wait, 0.0
    elif fresh_requests > 0 and cache_hits > 0:
        # Rare mixed case: allocate wait conservatively to live unless per-call artifacts separate it
        live_wait, replay_wait = wait, 0.0
    else:
        live_wait = replay_wait = 0.0

    # Inspect f2_*.json for ledger_index / request_id / model if available
    ledger_indices: list[int] = []
    request_ids: list[str] = []
    api_model = None
    f2_dir = run_dir / 'f2'
    if f2_dir.is_dir():
        for ap in sorted(f2_dir.glob('f2_*.json')):
            try:
                art = _read_json(ap)
            except (OSError, ValueError):
                continue
            reply = art.get('reply') or {}
            if reply.get('ledger_index') is not None:
                ledger_indices.append(int(reply['ledger_index']))
            if reply.get('request_id'):
                request_ids.append(reply['request_id'])
            if reply.get('observed_model') or reply.get('model') or reply.get('api_model'):
                api_model = reply.get('observed_model') or reply.get('api_model') or reply.get('model')

    bt = f2.get('bank_telemetry') or {}
    spec_new = float(bt.get('cost_usd') or 0.0) if bt.get('authored_lazily') and bt.get('fresh_request') else 0.0
    spec_hist = float(bt.get('historical_cost_usd') or 0.0) if bt.get('cache_hit') else 0.0
    if bt.get('request_id'):
        request_ids.append(bt['request_id'])

    trig_sha = f2.get('candidate_sha256') or (first_fired.get('candidate_sha256') if first_fired else None) or (
        first_fired.get('source_sha256') if first_fired else None
    )
    judged_sha = f2.get('judged_sha256') or (first_fired.get('judged_sha256') if first_fired else None)
    # Trigger action from observations
    trig_action = None
    for obs in f2.get('observations') or []:
        if trig_sha and obs.get('candidate_sha256') == trig_sha and not obs.get('skipped'):
            trig_action = obs.get('action')
            break

    trig_idx = _f2_trigger_call_index(f2, run_dir) if f2.get('delivered') else None
    policy = 'at_fail' if mode in ('at-fail', 'at-fail-public') else (
        'first_public_pass' if f2.get('blind_trigger') == 'first_public_pass' else 'public_pass'
    )

    decisions = [d['decision'] for d in deliveries if d.get('decision')]
    if not decisions and f2.get('decision'):
        decisions = [f2['decision']]
    defect_classes = [d['defect_class'] for d in deliveries if d.get('defect_class')]
    if not defect_classes and f2.get('defect_class'):
        defect_classes = [f2['defect_class']]

    return {
        'trigger_policy': policy,
        'triggered': bool(f2.get('triggered')),
        'requested': bool(f2.get('frontier_requested')),
        'delivered': bool(f2.get('delivered')),
        'interventions_count': len(deliveries) if deliveries else (1 if f2.get('delivered') else 0),
        'augmentations_count': int(f2.get('augmentations_done') or 0),
        'trigger_reason': f2.get('trigger_source'),
        'trigger_action': trig_action,
        'trigger_verdict': first_failure.get('reason') if first_failure else None,
        'trigger_candidate_sha256': trig_sha,
        'judged_candidate_sha256': judged_sha,
        'candidate_judged_hash_match': (trig_sha == judged_sha) if (trig_sha and judged_sha) else None,
        'trigger_model_call_index': trig_idx,
        'trigger_model_call_indices': [trig_idx] if trig_idx is not None else [],
        'decision': f2.get('decision'),
        'decisions': decisions,
        'defect_class': f2.get('defect_class'),
        'defect_classes': defect_classes,
        'error_category': f2.get('error_category'),
        'prompt_id': f2.get('prompt_id'),
        'prompt_sha256': f2.get('prompt_sha256'),
        'messages_sha256': f2.get('messages_sha256'),
        'response_sha256': f2.get('response_sha256'),
        'provider': f2.get('provider'),
        'api_model': api_model,
        'cache_hits': cache_hits,
        'fresh_requests': fresh_requests,
        'new_spend_usd': round(float(f2.get('cost_usd') or 0.0), 6),
        'replayed_historical_cost_usd': round(float(f2.get('replay_historical_cost_usd') or 0.0), 6),
        'frontier_wait_live_s': round(live_wait, 3),
        'frontier_wait_replay_s': round(replay_wait, 3),
        'spec_cost_usd': round(spec_new, 6),
        'spec_historical_cost_usd': round(spec_hist, 6),
        'spec_cache_hit': bt.get('cache_hit') if bt else None,
        'spec_authored_lazily': bool(bt.get('authored_lazily')) if bt else False,
        'spec_bank_status': bt.get('status') if bt else ('preloaded' if f2.get('bank_provenance') else None),
        'ledger_indices': ledger_indices,
        'request_ids': request_ids,
        'f_gate_checks': len(gate_runs),
        'f_gate_fired': bool(fired_runs) if gate_runs else False,
        'f_gate_reason': first_fired.get('reason') if first_fired else (gate_runs[0].get('reason') if gate_runs else None),
        'f_witness_kind': (
            first_fired.get('violation_kind') or first_failure.get('violation_kind') or first_failure.get('reason')
        ) if first_fired else None,
        'f_violated_post_id': first_failure.get('post_id') if first_failure else None,
        'f_violated_post_ids': violated_post_ids,
        'f_deliveries': len(deliveries),
        'f_single_intervention': f2.get('single_intervention'),
    }


def _extract_legacy_f_metrics(rec: dict, run_dir: Path) -> dict:
    """Extract gate/intervention metrics for overnight frozen F arms."""
    gate = rec.get('f_gate') or {}
    gate_runs = list(gate.get('runs') or [])
    fired_runs = [gr for gr in gate_runs if gr.get('fired')]
    first_fired = fired_runs[0] if fired_runs else None
    first_failure = (first_fired.get('first_failure') or {}) if first_fired else {}
    violated_post_ids: list[str] = []
    for gr in fired_runs:
        ff = gr.get('first_failure') or {}
        if ff.get('post_id') and ff['post_id'] not in violated_post_ids:
            violated_post_ids.append(ff['post_id'])
    atts = _read_attempts(run_dir)
    f_hash = next((a.get('source_sha256') for a in atts if (a.get('result') or {}).get('status') == 'pass'), None)
    f_action = next((a.get('action') for a in atts if (a.get('result') or {}).get('status') == 'pass'), None)
    fired = bool(fired_runs) or bool(gate.get('fired') if 'fired' in gate else gate.get('failed'))
    deliveries = int(gate.get('deliveries') or 0)
    trig_idx = analyze_fg._trigger_calls(rec, run_dir) if deliveries > 0 else None
    by_kind = gate.get('by_violation_kind') or gate.get('by_kind') or {}
    kind = (
        (first_fired.get('violation_kind') or first_failure.get('violation_kind'))
        if first_fired else None
    ) or next((k for k, v in by_kind.items() if v), None)
    reason = first_fired.get('reason') if first_fired else (gate_runs[0].get('reason') if gate_runs else kind)
    return {
        'trigger_policy': 'public_pass',
        'triggered': fired,
        'requested': False,
        'delivered': deliveries > 0,
        'interventions_count': deliveries,
        'augmentations_count': 0,
        'trigger_reason': 'public_pass_gate_fail' if fired else None,
        'trigger_action': f_action if fired else None,
        'trigger_verdict': reason if fired else None,
        'trigger_candidate_sha256': f_hash if fired else None,
        'judged_candidate_sha256': f_hash if fired else None,
        'candidate_judged_hash_match': True if (fired and f_hash) else None,
        'trigger_model_call_index': trig_idx,
        'trigger_model_call_indices': [trig_idx] if trig_idx is not None else [],
        'decision': None,
        'decisions': [],
        'defect_class': None,
        'defect_classes': [],
        'error_category': None,
        'prompt_id': None,
        'prompt_sha256': None,
        'messages_sha256': None,
        'response_sha256': None,
        'provider': None,
        'api_model': None,
        'cache_hits': 0,
        'fresh_requests': 0,
        'new_spend_usd': 0.0,
        'replayed_historical_cost_usd': 0.0,
        'frontier_wait_live_s': 0.0,
        'frontier_wait_replay_s': 0.0,
        'ledger_indices': [],
        'request_ids': [],
        'f_gate_checks': int(gate.get('checks') or len(gate_runs)),
        'f_gate_fired': fired,
        'f_gate_reason': reason,
        'f_witness_kind': kind,
        'f_violated_post_id': first_failure.get('post_id') if first_failure else None,
        'f_violated_post_ids': violated_post_ids,
        'f_deliveries': deliveries,
        'f_single_intervention': False,
    }


def _expected_c_trigger_hash(arm: str, trigger_policy: str | None, trigger_reason: str | None,
                             trigger_action: int | None, c_entry: dict) -> str | None:
    """Resolve live C's candidate sha256 at the matched trigger point."""
    fam = arm_family(arm)
    if fam in ('G', 'G2') or arm in ('F2-at-fail', 'F2-at-fail-public'):
        g_fails = c_entry.get('g_fail_hashes') or []
        if trigger_policy == 'defer':
            if trigger_reason and trigger_reason.startswith('deferred_second_failure'):
                if trigger_action is not None:
                    for act, sha in g_fails:
                        if act == trigger_action:
                            return sha
                return g_fails[1][1] if len(g_fails) >= 2 else c_entry.get('g_hash')
            return c_entry.get('g_hash')
        if trigger_action is not None:
            for act, sha in g_fails:
                if act == trigger_action:
                    return sha
        return c_entry.get('g_hash')
    if fam in ('F', 'F2'):
        f_passes = c_entry.get('f_pass_hashes') or []
        if trigger_action is not None:
            for act, sha in f_passes:
                if act == trigger_action:
                    return sha
        return c_entry.get('f_hash')
    return None


def _classify_spec_source(rec: dict) -> str | None:
    """Classify the executable spec source used by a run (never conflate D2 vs lean vs public-only)."""
    arm = str(rec.get('arm') or '')
    if arm == 'F2-at-fail-public':
        return 'public_only'
    if arm == 'F2-blind-pass':
        return 'none'
    f2 = rec.get('f2')
    if isinstance(f2, dict) and f2:
        bt = f2.get('bank_telemetry') or {}
        bprov = f2.get('bank_provenance') or bt.get('bank_provenance') or {}
        bt_status = bt.get('status')
        if bt_status == 'missing_bank':
            return 'missing_bank'
        bpath = str(bt.get('bank_path') or '').replace('\\', '/')
        bp_prompt = str(bprov.get('prompt_name') or bprov.get('prompt_id') or '')
        bt_prompt = str(bt.get('prompt_id') or '')
        if bprov.get('reused_d2_bank') is True or bp_prompt.startswith('D2_') or '/d2-api/' in bpath or 'banks/d2' in bpath:
            return 'd2_bank'
        if (bp_prompt.startswith(('F2-spec', 'F2_SPEC'))
                or 'banks/f2' in bpath
                or bt_status in ('authored_lazy', 'authored', 'error')
                or (bt_status == 'reused' and bt_prompt.startswith(('F2-spec', 'F2_SPEC')))):
            return 'lean_f2'
        if bprov:
            return 'd2_bank'
        return None
    if arm.startswith('F-'):
        return 'd2_bank'
    return None


def _classify_efficacy_validity(rec: dict, spec_source: str | None) -> tuple[bool, str | None]:
    """Return ``(efficacy_valid, exclusion_reason)`` for efficacy and per-arm aggregates.

    Per A6, ``F2-at-fail`` runs with ``bank_telemetry.status == 'missing_bank'`` ran with no
    spec gate and no spec evidence and are invalid for efficacy aggregates (their API spend
    remains in canonical ledger totals). Lazy AST compilation errors (``status == 'error'``)
    remain valid under intention-to-treat (ITT).
    """
    if rec.get('setup_error') or rec.get('exit_status') == 'infra_error':
        return False, 'setup_or_infra_error'
    if rec.get('arm') == 'F2-at-fail' and spec_source == 'missing_bank':
        return False, 'A6_missing_bank_defect'
    return True, None


def extract_run_record(
    result_path: Path,
    *,
    batch: str,
    study_tag: str,
    live_c: dict[tuple[str, int], dict],
) -> dict:
    """Build one normalized analysis record from a run's ``result.json`` and sibling files."""
    run_dir = result_path.parent
    batch_dir = run_dir.parent
    rec = _read_json(result_path)
    run_id = rec['run_id']
    task_id = rec['task_id']
    short_task = task_id.replace('lcb-atcoder-', '')
    seed = int(rec['seed'])
    arm = rec['arm']
    fam = arm_family(arm)

    ev_path = batch_dir / 'eval' / f'{run_id}.json'
    ev = _read_json(ev_path) if ev_path.is_file() else {}
    evaluated = bool(ev)
    hidden_status = ev.get('status')
    hidden_passed = ev.get('passed')
    hidden_total = ev.get('total')
    hidden_pass_rate = (
        round(hidden_passed / hidden_total, 4)
        if (hidden_passed is not None and hidden_total and hidden_total > 0)
        else None
    )

    plan_prov = rec.get('plan_provenance') or {}
    plan_cost = float(plan_prov.get('cost_usd') or 0.0)
    plan_latency = float(plan_prov.get('latency_seconds') or 0.0)

    # Extract arm-specific intervention details
    if rec.get('f2'):
        ctrl = _extract_f2_metrics(rec, run_dir)
    elif rec.get('g'):
        ctrl = _extract_g_metrics(rec, run_dir)
    elif rec.get('f_gate'):
        ctrl = _extract_legacy_f_metrics(rec, run_dir)
    else:
        ctrl = {
            'trigger_policy': 'upfront' if is_upfront_arm(arm) else None,
            'triggered': False,
            'requested': False,
            'delivered': False,
            'interventions_count': 0,
            'augmentations_count': 0,
            'trigger_reason': None,
            'trigger_action': None,
            'trigger_verdict': None,
            'trigger_candidate_sha256': None,
            'judged_candidate_sha256': None,
            'candidate_judged_hash_match': None,
            'trigger_model_call_index': None,
            'trigger_model_call_indices': [],
            'decision': None,
            'decisions': [],
            'defect_class': None,
            'defect_classes': [],
            'error_category': None,
            'prompt_id': plan_prov.get('prompt_id'),
            'prompt_sha256': plan_prov.get('prompt_sha256') or plan_prov.get('system_prompt_sha256'),
            'messages_sha256': plan_prov.get('messages_sha256'),
            'response_sha256': plan_prov.get('response_sha256'),
            'provider': plan_prov.get('provider'),
            'api_model': plan_prov.get('observed_model') or plan_prov.get('api_model') or plan_prov.get('requested_model'),
            'cache_hits': 0,
            'fresh_requests': 0,
            'new_spend_usd': 0.0,
            'replayed_historical_cost_usd': 0.0,
            'frontier_wait_live_s': 0.0,
            'frontier_wait_replay_s': 0.0,
            'ledger_indices': [int(plan_prov['ledger_index'])] if plan_prov.get('ledger_index') is not None else [],
            'request_ids': [plan_prov['request_id']] if plan_prov.get('request_id') else [],
        }

    # Timings (per-run gross and net; keep identical denominator by excluding setup/infra failures without coding)
    wall_s = rec.get('wall_seconds')
    local_coding_s = rec.get('local_coding_seconds')
    frontier_wait_s = float(rec.get('frontier_wait_seconds') or 0.0)
    gate_s = float(rec.get('verification_seconds') or 0.0)
    spec_author_s = float(rec.get('spec_author_seconds') or 0.0)
    local_net_s = rec.get('local_coding_seconds_net')
    if local_net_s is None and local_coding_s is not None:
        local_net_s = round(float(local_coding_s) - frontier_wait_s - gate_s - spec_author_s, 2)
    if local_coding_s is not None:
        gross_attempt_s = float(local_coding_s)
    elif rec.get('setup_error') is None and rec.get('exit_status') != 'infra_error' and wall_s is not None:
        gross_attempt_s = float(wall_s)
    else:
        gross_attempt_s = None

    # Public-test summary (handy for unevaluated in-flight batches like partial g2a)
    trace = rec.get('public_trace') or []
    last_public = trace[-1] if trace else {}
    public_passed_any = any(t.get('status') == 'pass' for t in trace)
    public_passed_last = last_public.get('status') == 'pass' if last_public else False

    spec_source = _classify_spec_source(rec)
    efficacy_valid, exclusion_reason = _classify_efficacy_validity(rec, spec_source)

    row: dict[str, Any] = {
        'study': study_tag,
        'batch': batch,
        'run_id': run_id,
        'state_id': rec.get('state_id') or f'{short_task}@{seed}',
        'state_key': f'{short_task}@{seed}',
        'task_id': task_id,
        'task': short_task,
        'seed': seed,
        'arm': arm,
        'arm_family': fam,
        'cohort': rec.get('cohort'),
        'spec_source': spec_source,
        'efficacy_valid': efficacy_valid,
        'exclusion_reason': exclusion_reason,
        'exit': rec.get('exit_status'),
        'raw_exit': rec.get('raw_exit_status'),
        'setup_error': rec.get('setup_error'),
        'evaluated': evaluated,
        'hidden': hidden_status,
        'hidden_passed': hidden_passed,
        'hidden_total': hidden_total,
        'hidden_pass_rate': hidden_pass_rate,
        'submission_sha256': rec.get('submission_sha256'),
        'actions': rec.get('n_actions'),
        'repairs': rec.get('n_repairs'),
        'format_errors': rec.get('format_errors'),
        'public_passed_any': public_passed_any,
        'public_passed_last': public_passed_last,
        'last_public_passed': last_public.get('passed'),
        'last_public_total': last_public.get('total'),
        'last_public_verdict': last_public.get('verdict'),
        # Intervention & controller fields
        'trigger_policy': ctrl.get('trigger_policy'),
        'triggered': ctrl.get('triggered', False),
        'requested': ctrl.get('requested', False),
        'delivered': ctrl.get('delivered', False),
        'interventions_count': ctrl.get('interventions_count', 0),
        'augmentations_count': ctrl.get('augmentations_count', 0),
        'trigger_reason': ctrl.get('trigger_reason'),
        'trigger_action': ctrl.get('trigger_action'),
        'trigger_verdict': ctrl.get('trigger_verdict'),
        'trigger_candidate_sha256': ctrl.get('trigger_candidate_sha256'),
        'judged_candidate_sha256': ctrl.get('judged_candidate_sha256'),
        'candidate_judged_hash_match': ctrl.get('candidate_judged_hash_match'),
        'trigger_model_call_index': ctrl.get('trigger_model_call_index'),
        'trigger_model_call_indices': ctrl.get('trigger_model_call_indices') or [],
        'decision': ctrl.get('decision'),
        'decisions': ctrl.get('decisions') or [],
        'defect_class': ctrl.get('defect_class'),
        'defect_classes': ctrl.get('defect_classes') or [],
        'error_category': ctrl.get('error_category'),
        'prompt_id': ctrl.get('prompt_id'),
        'prompt_sha256': ctrl.get('prompt_sha256'),
        'messages_sha256': ctrl.get('messages_sha256'),
        'response_sha256': ctrl.get('response_sha256'),
        'provider': ctrl.get('provider'),
        'api_model': ctrl.get('api_model'),
        # Cache vs fresh & spend separation
        'cache_hits': ctrl.get('cache_hits', 0),
        'fresh_requests': ctrl.get('fresh_requests', 0),
        'new_spend_usd': ctrl.get('new_spend_usd', 0.0),
        'replayed_historical_cost_usd': ctrl.get('replayed_historical_cost_usd', 0.0),
        'plan_prompt_id': plan_prov.get('prompt_id'),
        'plan_cost_usd': round(plan_cost, 6),
        'plan_cache_hit': plan_prov.get('cache_hit'),
        'plan_latency_seconds': round(plan_latency, 3),
        'spec_cost_usd': ctrl.get('spec_cost_usd', 0.0),
        'spec_historical_cost_usd': ctrl.get('spec_historical_cost_usd', 0.0),
        'spec_cache_hit': ctrl.get('spec_cache_hit'),
        'spec_authored_lazily': ctrl.get('spec_authored_lazily', False),
        'spec_bank_status': ctrl.get('spec_bank_status'),
        'ledger_indices': ctrl.get('ledger_indices') or [],
        'request_ids': ctrl.get('request_ids') or [],
        # Timings (per-run gross and net)
        'wall_seconds': wall_s,
        'local_coding_seconds': local_coding_s,
        'gross_attempt_seconds': round(gross_attempt_s, 3) if gross_attempt_s is not None else None,
        'local_net_s': local_net_s,
        'frontier_wait_s': round(frontier_wait_s, 3),
        'frontier_wait_live_s': ctrl.get('frontier_wait_live_s', 0.0),
        'frontier_wait_replay_s': ctrl.get('frontier_wait_replay_s', 0.0),
        'gate_seconds': round(gate_s, 3),
        'spec_author_seconds': round(spec_author_s, 3),
        # F / F2 gate fields
        'f_gate_checks': ctrl.get('f_gate_checks'),
        'f_gate_fired': ctrl.get('f_gate_fired'),
        'f_gate_reason': ctrl.get('f_gate_reason'),
        'f_witness_kind': ctrl.get('f_witness_kind'),
        'f_violated_post_id': ctrl.get('f_violated_post_id'),
        'f_violated_post_ids': ctrl.get('f_violated_post_ids') or [],
        'f_deliveries': ctrl.get('f_deliveries'),
        'f_single_intervention': ctrl.get('f_single_intervention'),
        # G2 defer / post-delivery telemetry
        'deferred_first_failure_action': ctrl.get('deferred_first_failure_action'),
        'deferred_passed_without_trigger': ctrl.get('deferred_passed_without_trigger'),
        'deferred_exited_without_trigger': ctrl.get('deferred_exited_without_trigger'),
        'deferred_stall_skips_count': ctrl.get('deferred_stall_skips_count'),
        'distinct_after': ctrl.get('distinct_after'),
        'public_pass_after': ctrl.get('public_pass_after'),
    }

    # Process telemetry from agent-*/ollama-responses.json (reusing fg.analyze_fg.process)
    agent_dirs = sorted(run_dir.glob('agent-*'))
    if agent_dirs:
        row |= analyze_fg.process(rec, agent_dirs[0])

    # Pairing to live host C
    c = live_c.get((task_id, seed))
    row |= {
        'live_C_run': c['run_id'] if c else None,
        'live_C_batch': c['batch'] if c else None,
        'live_C_study': c['study'] if c else None,
        'live_C_hidden': c['hidden'] if c else None,
        'live_C_passed': c['hidden_passed'] if c else None,
        'live_C_total': c['hidden_total'] if c else None,
        'live_C_exit': c['exit'] if c else None,
        'live_C_trajectory_class': c['c_trajectory_class'] if c else None,
        'pairing_mode': 'unpaired',
        'responses_diverge_at': None,
        'prefix_identical_to_live_C': None,
        'c_trigger_candidate_sha256': None,
        'trigger_hash_equals_live_C': None,
        'responses_identical_to_live_C': None,
        'submission_equals_live_C': None,
        'nontriggered_repro_ok': None,
        'pairing_ok': None,
        'outcome_vs_live_C': 'unpaired',
        'partial_credit_delta': None,
        'partial_credit_frac_delta': None,
    }

    if c:
        mine = analyze_fg._responses(run_dir)
        c_resps = c['responses']
        diverge = next((i for i, (a, b) in enumerate(zip(mine, c_resps)) if a != b), min(len(mine), len(c_resps)))
        resps_equal = (mine == c_resps) if (mine or c_resps) else None
        sub_equal = (rec.get('submission_sha256') == c.get('submission_sha256'))

        row['responses_diverge_at'] = diverge
        row['responses_identical_to_live_C'] = resps_equal
        row['submission_equals_live_C'] = sub_equal

        # Outcome comparison vs live C
        if not evaluated or c['hidden'] is None:
            row['outcome_vs_live_C'] = 'unevaluated'
        else:
            c_pass = c['hidden'] == 'pass'
            a_pass = hidden_status == 'pass'
            if a_pass and not c_pass:
                row['outcome_vs_live_C'] = 'rescue'
            elif not a_pass and c_pass:
                row['outcome_vs_live_C'] = 'regression'
            elif a_pass and c_pass:
                row['outcome_vs_live_C'] = 'both_pass'
            else:
                row['outcome_vs_live_C'] = 'both_fail'

        if (evaluated and hidden_passed is not None and c['hidden_passed'] is not None
                and hidden_total and c['hidden_total'] == hidden_total):
            row['partial_credit_delta'] = int(hidden_passed) - int(c['hidden_passed'])
        if (evaluated and hidden_pass_rate is not None
                and c['hidden_passed'] is not None and c['hidden_total']):
            row['partial_credit_frac_delta'] = round(hidden_pass_rate - (c['hidden_passed'] / c['hidden_total']), 4)

        # Pairing mode & invariants
        if arm == 'C':
            row['pairing_mode'] = 'baseline_C'
            # Useful for determinism checks (e.g., det3 vs det2) when run_id differs
            if run_id != c['run_id']:
                eval_eq = True if (not evaluated or c['hidden'] is None) else (
                    hidden_status == c['hidden'] and hidden_passed == c['hidden_passed']
                )
                row['pairing_ok'] = bool(resps_equal and sub_equal and eval_eq)
        elif is_upfront_arm(arm):
            row['pairing_mode'] = 'upfront_different_prefix'
            # Prefix matching is N/A by design because turn-0 plan changed.
        else:
            # Mid-run arm (G, G2, F, F2, C+LB)
            intervened = bool(row['delivered'])
            if intervened:
                row['pairing_mode'] = 'midrun_triggered'
                t_calls = row['trigger_model_call_index']
                prefix_ok = (
                    (diverge >= t_calls and len(mine) >= t_calls and len(c_resps) >= t_calls)
                    if t_calls is not None else None
                )
                c_trig = _expected_c_trigger_hash(
                    arm, row['trigger_policy'], row['trigger_reason'], row['trigger_action'], c
                )
                t_hash = row['trigger_candidate_sha256']
                hash_ok = (t_hash == c_trig) if (t_hash and c_trig) else (
                    False if (t_hash and not c_trig) else None
                )
                row['prefix_identical_to_live_C'] = prefix_ok
                row['c_trigger_candidate_sha256'] = c_trig
                row['trigger_hash_equals_live_C'] = hash_ok
                if prefix_ok is not None and hash_ok is not None:
                    row['pairing_ok'] = bool(prefix_ok and hash_ok)
                elif prefix_ok is not None:
                    row['pairing_ok'] = bool(prefix_ok)
                elif hash_ok is not None:
                    row['pairing_ok'] = bool(hash_ok)
            else:
                row['pairing_mode'] = 'midrun_not_triggered'
                # Non-triggered (or triggered-but-undelivered) mid-run runs MUST reproduce live C exactly!
                eval_eq = True if (not evaluated or c['hidden'] is None) else (
                    hidden_status == c['hidden'] and hidden_passed == c['hidden_passed']
                )
                exit_eq = (rec.get('exit_status') == c.get('exit'))
                repro_ok = bool(resps_equal is True and sub_equal and exit_eq and eval_eq)
                row['prefix_identical_to_live_C'] = resps_equal
                row['nontriggered_repro_ok'] = repro_ok
                row['pairing_ok'] = repro_ok
                if row['triggered'] and row['trigger_candidate_sha256']:
                    c_trig = _expected_c_trigger_hash(
                        arm, row['trigger_policy'], row['trigger_reason'], row['trigger_action'], c
                    )
                    row['c_trigger_candidate_sha256'] = c_trig
                    row['trigger_hash_equals_live_C'] = (
                        row['trigger_candidate_sha256'] == c_trig if c_trig else False
                    )

    return row


def collect(
    batches: list[str] | tuple[str, ...],
    *,
    fg2_study: Path | None = None,
    fg1_study: Path | None = None,
) -> list[dict]:
    """Collect normalized per-run records across the requested batches from both study roots."""
    resolved = [resolve_batch_dir(b, fg2_study=fg2_study, fg1_study=fg1_study) for b in batches]
    live_c = live_c_index(fg2_study=fg2_study, fg1_study=fg1_study, extra_batches=resolved)
    rows: list[dict] = []
    for batch_name, batch_dir, study_tag in resolved:
        for rp in sorted(batch_dir.glob('*/result.json')):
            if '.incomplete-' in rp.parent.name:
                continue
            rows.append(extract_run_record(rp, batch=batch_name, study_tag=study_tag, live_c=live_c))
    return rows


def _format_row_line(r: dict) -> str:
    hid = f"{r['hidden']}:{r['hidden_passed']}/{r['hidden_total']}" if r['evaluated'] else (
        f"uneval(pub={'PASS' if r['public_passed_last'] else str(r['last_public_passed']) + '/' + str(r['last_public_total'])})"
    )
    lc = f"{r['live_C_hidden']}:{r['live_C_passed']}" if r['live_C_run'] else 'none'
    flag = ''
    if r['nontriggered_repro_ok'] is False:
        flag = ' [NONTRIG_REPRO!=C]'
    elif r['pairing_ok'] is False:
        flag = ' [PAIRING_FAIL]'
    return (
        f"{r['batch']:8s} {r['state_key']:16s} {r['arm']:18s} exit={str(r['exit']):12s} "
        f"hid={hid:20s} liveC={lc:12s} trig={int(bool(r['triggered']))}/{int(bool(r['delivered']))} "
        f"dec={str(r['decision'] or '-'):7s} def={str(r['defect_class'] or '-'):19s} "
        f"act={str(r['actions']):2s} gross={str(r['gross_attempt_seconds']):6s} net={str(r['local_net_s']):6s} "
        f"wait={r['frontier_wait_s']:5.1f}s new$={r['new_spend_usd']:.4f} hist$={r['replayed_historical_cost_usd']:.4f}{flag}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Collect normalized FG2/FG1 per-run analysis records.')
    parser.add_argument('batches', nargs='+', help='Batch names (e.g., det3 pc g2a fg1:g1) or batch directories.')
    parser.add_argument('--out', default=None, help='Optional JSON output path (omitted prints summary only).')
    parser.add_argument('--fg2-study', default=None, help='Override FG2 study root.')
    parser.add_argument('--fg1-study', default=None, help='Override FG1 overnight study root.')
    args = parser.parse_args(argv)

    fg2 = Path(args.fg2_study) if args.fg2_study else FG2_STUDY
    fg1 = Path(args.fg1_study) if args.fg1_study else FG1_STUDY
    rows = collect(args.batches, fg2_study=fg2, fg1_study=fg1)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(rows, indent=1) + '\n', encoding='utf-8')
        print(f'Wrote {len(rows)} records to {out_path}')
    for r in rows:
        print(_format_row_line(r))
    print('\nArm/Outcome counts:', dict(Counter((r['arm'], r['hidden'] or 'unevaluated') for r in rows)))
    flags = [r['run_id'] for r in rows if r['pairing_ok'] is False or r['nontriggered_repro_ok'] is False]
    if flags:
        print(f'PAIRING/REPRO FLAGS ({len(flags)}): {flags}')
    return 0


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    raise SystemExit(main())
