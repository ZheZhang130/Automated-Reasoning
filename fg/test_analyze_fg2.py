"""Offline unit tests for FG2 analysis, reporting, economics, and sanitized export tooling.

Uses small synthetic fixtures in temporary directories: zero GPU, zero Docker, zero paid API.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from guided_agent.common import sha256_file, sha256_text, write_json

from . import analyze_fg2, economics_fg2, export_fg2, report_fg2


def _make_run(
    batch_dir: Path,
    *,
    run_id: str,
    task_id: str,
    seed: int,
    arm: str,
    state_id: str,
    cohort: str = 'fg2-dev-v1',
    exit_status: str = 'submitted',
    submission_sha: str | None = 'sub_default',
    responses: list[str] | None = None,
    trajectory_messages: list[dict] | None = None,
    attempts: list[dict] | None = None,
    eval_data: dict | None = None,
    g: dict | None = None,
    f2: dict | None = None,
    f_gate: dict | None = None,
    plan_provenance: dict | None = None,
    wall_seconds: float = 50.0,
    local_coding_seconds: float | None = 50.0,
    local_coding_seconds_net: float | None = None,
    frontier_wait_seconds: float = 0.0,
    verification_seconds: float = 0.0,
    spec_author_seconds: float = 0.0,
    n_actions: int = 5,
    n_repairs: int = 1,
    g2_message: dict | None = None,
    f2_artifact: dict | None = None,
    host_identity: dict | None = None,
) -> Path:
    run_dir = batch_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    agent_dir = run_dir / f'agent-{run_id}'
    agent_dir.mkdir(parents=True, exist_ok=True)

    resps = responses if responses is not None else ['resp0', 'resp1', 'resp2']
    ollama_rows = [
        {'message': {'role': 'assistant', 'content': txt}, 'done_reason': 'stop',
         'prompt_eval_count': 1000, 'eval_count': 200, 'eval_duration': 1_000_000_000}
        for txt in resps
    ]
    write_json(agent_dir / 'ollama-responses.json', ollama_rows)

    if trajectory_messages is None:
        trajectory_messages = [{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'start'}]
        for txt in resps:
            trajectory_messages.append({'role': 'assistant', 'content': txt})
            trajectory_messages.append({'role': 'user', 'content': 'obs'})
    write_json(agent_dir / 'trajectory.json', {'messages': trajectory_messages})

    atts = attempts or []
    (run_dir / 'attempts.jsonl').write_text(''.join(json.dumps(a) + '\n' for a in atts), encoding='utf-8')
    if submission_sha:
        (run_dir / 'submission.py').write_text('print("secret_candidate_code")\n', encoding='utf-8')

    if local_coding_seconds_net is None and local_coding_seconds is not None:
        local_coding_seconds_net = round(
            local_coding_seconds - frontier_wait_seconds - verification_seconds - spec_author_seconds, 2
        )

    rec = {
        'run_id': run_id,
        'task_id': task_id,
        'arm': arm,
        'condition': arm.split('-')[0],
        'state_id': state_id,
        'cohort': cohort,
        'batch': batch_dir.name,
        'seed': seed,
        'exit_status': exit_status,
        'raw_exit_status': exit_status,
        'submission_sha256': submission_sha,
        'n_actions': n_actions,
        'n_repairs': n_repairs,
        'wall_seconds': wall_seconds,
        'local_coding_seconds': local_coding_seconds,
        'local_coding_seconds_net': local_coding_seconds_net,
        'frontier_wait_seconds': frontier_wait_seconds,
        'verification_seconds': verification_seconds,
        'spec_author_seconds': spec_author_seconds,
        'format_errors': 0,
        'model_calls': len(resps),
        'public_trace': [
            {
                'action': a.get('action'),
                'status': (a.get('result') or {}).get('status'),
                'verdict': ((a.get('result') or {}).get('first_failure') or {}).get('verdict'),
                'passed': (a.get('result') or {}).get('passed'),
                'total': (a.get('result') or {}).get('total'),
                'sha': (a.get('source_sha256') or '')[:12],
            }
            for a in atts
        ],
        'plan_provenance': plan_provenance or {
            'prompt_id': 'plan-v1', 'cost_usd': 0.01, 'latency_seconds': 15.0,
        },
        'host_identity': host_identity or {'hostname': 'SYNTHETIC-HOST-SECRET', 'user': 'tester'},
    }
    if g is not None:
        rec['g'] = g
    if f2 is not None:
        rec['f2'] = f2
    if f_gate is not None:
        rec['f_gate'] = f_gate
    write_json(run_dir / 'result.json', rec)

    if eval_data is not None:
        ev_dir = batch_dir / 'eval'
        ev_dir.mkdir(parents=True, exist_ok=True)
        write_json(ev_dir / f'{run_id}.json', {
            'run_id': run_id, 'task_id': task_id, 'arm': arm, 'seed': seed,
            'submission_sha256': submission_sha, **eval_data,
        })

    if g2_message is not None:
        g2_dir = run_dir / 'g2'
        g2_dir.mkdir(parents=True, exist_ok=True)
        write_json(g2_dir / 'g2.json', g2_message)

    if f2_artifact is not None:
        f2_dir = run_dir / 'f2'
        f2_dir.mkdir(parents=True, exist_ok=True)
        write_json(f2_dir / 'f2_1.json', f2_artifact)

    return run_dir


def _build_synthetic_studies(tmp: Path) -> tuple[Path, Path]:
    fg1 = tmp / 'fg-study'
    fg2 = tmp / 'fg2-study'
    for d in (fg1, fg2):
        (d / 'runs').mkdir(parents=True, exist_ok=True)

    # Plan-v1 artifacts
    for root, sub, tid, cost, lat, rid in [
        (fg2, 'final-plans', 'lcb-atcoder-t_gfail', 0.012, 18.0, None),
        (fg2, 'final-plans', 'lcb-atcoder-t_gsafe', 0.010, 12.0, None),
        (fg2, 'final-plans', 'lcb-atcoder-t_pphf', 0.011, 14.0, None),
        (fg2, 'final-plans', 'lcb-atcoder-t_fsafe', 0.009, 10.0, None),
        (fg2, 'pilot-plans', 'lcb-atcoder-t_pilot', 0.008, 11.0, 'req_plan_pilot'),
    ]:
        p = root / 'guidance' / sub / f'{tid}.plan-v1.api.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        write_json(p, {'task_id': tid, 'kind': 'plan', 'prompt_id': 'plan-v1',
                       'cost_usd': cost, 'latency_seconds': lat, 'request_id': rid})

    # C2 artifacts
    c2_dir = fg2 / 'artifacts' / 'c2' / 'api'
    c2_dir.mkdir(parents=True, exist_ok=True)
    write_json(c2_dir / 'lcb-atcoder-t_gfail.C2-direct-v1.api.json', {
        'task_id': 'lcb-atcoder-t_gfail', 'mode': 'direct', 'prompt_id': 'C2-direct-v1',
        'cost_usd': 0.013, 'latency_seconds': 25.0, 'request_id': 'req_c2_direct',
    })
    write_json(c2_dir / 'lcb-atcoder-t_gfail.C2-refined-v1.api.json', {
        'task_id': 'lcb-atcoder-t_gfail', 'mode': 'refined', 'prompt_id': 'C2-refined-v1',
        'cost_usd': 0.015, 'latency_seconds': 28.0, 'request_id': 'req_c2_refined',
    })

    # G2 & F2 frontier cache artifacts + lean F2 spec bundle + forbidden compiled bank
    write_json(fg2 / 'artifacts' / 'g2' / 'api' / 'G2-replan-v1-abc.json', {
        'prompt_id': 'G2-replan-v1', 'response': {'text': 'plan body', 'cost_usd': 0.016},
    })
    write_json(fg2 / 'artifacts' / 'f2' / 'api' / 'F2-replan-v2-abc.json', {
        'prompt_id': 'F2-replan-v2', 'response': {'text': 'f2 body', 'cost_usd': 0.014},
    })
    f2_bundle_dir = fg2 / 'banks' / 'f2' / 'property' / 'bundles'
    f2_bundle_dir.mkdir(parents=True, exist_ok=True)
    write_json(f2_bundle_dir / 'lcb-atcoder-t_pphf.bundle.json', {
        'task_id': 'lcb-atcoder-t_pphf', 'spec_kind': 'property', 'prompt_id': 'F2_SPEC_PROP_V1',
        'cost_usd': 0.012, 'historical_cost_usd': 0.012, 'seconds': 20.0, 'request_id': 'req_f2_spec',
    })
    # Compiled bank that MUST NEVER be exported
    write_json(fg2 / 'banks' / 'f2' / 'property' / 'lcb-atcoder-t_pphf.bank.json', {
        'task_id': 'lcb-atcoder-t_pphf', 'small_pools': [['materialized_secret_input']],
    })

    # D2 overnight bundle for fg1
    d2_dir = fg1 / 'banks' / 'd2-api-bundles'
    d2_dir.mkdir(parents=True, exist_ok=True)
    write_json(d2_dir / 'lcb-atcoder-t_pphf.bundle.json', {
        'task_id': 'lcb-atcoder-t_pphf', 'cost_usd': 0.030, 'latency_seconds': 39.0,
    })

    # FG2 ledger with completed rows AND one unsuccessful http_error row
    write_json(fg2 / 'api-ledger-fg2.json', {
        'schema': 'csc2108-fg-ledger-v1',
        'max_requests': 150,
        'max_usd': 15.0,
        'requests': [
            {'task_id': 'lcb-atcoder-t_pilot', 'kind': 'plan', 'prompt_id': 'plan-v1', 'purpose': 'fg2-pilot-plan-v1',
             'state': 'completed', 'request_id': 'req_plan_pilot', 'latency_seconds': 11.0,
             'usage': {'prompt_tokens': 800, 'completion_tokens': 500}, 'cost_usd_standard': 0.008, 'bound_usd_conservative': 0.45},
            {'task_id': 'lcb-atcoder-t_gfail', 'kind': 'c2-direct', 'arm': 'C2-direct', 'prompt_id': 'C2-direct-v1',
             'purpose': 'fg2-c2-dev', 'state': 'completed', 'request_id': 'req_c2_direct', 'latency_seconds': 25.0,
             'usage': {'prompt_tokens': 1000, 'completion_tokens': 1100}, 'cost_usd_standard': 0.013, 'bound_usd_conservative': 0.40},
            {'task_id': 'lcb-atcoder-t_gfail', 'kind': 'c2-refined', 'arm': 'C2-refined', 'prompt_id': 'C2-refined-v1',
             'purpose': 'fg2-c2-dev', 'state': 'completed', 'request_id': 'req_c2_refined', 'latency_seconds': 28.0,
             'usage': {'prompt_tokens': 2000, 'completion_tokens': 1100}, 'cost_usd_standard': 0.015, 'bound_usd_conservative': 0.42},
            {'task_id': 'lcb-atcoder-t_gfail', 'kind': 'g2-replan', 'arm': 'G2-replan', 'prompt_id': 'G2-replan-v1',
             'purpose': 'fg2-g2a', 'state': 'completed', 'request_id': 'req_g2_replan_1', 'latency_seconds': 9.5,
             'usage': {'prompt_tokens': 4000, 'completion_tokens': 800}, 'cost_usd_standard': 0.016, 'bound_usd_conservative': 0.46},
            {'task_id': 'lcb-atcoder-t_gfail', 'kind': 'g2-refresh', 'arm': 'G2-refresh', 'prompt_id': 'G2-refresh-v1',
             'purpose': 'fg2-g2a', 'state': 'completed', 'request_id': 'req_g2_refresh_1', 'latency_seconds': 12.0,
             'usage': {'prompt_tokens': 2000, 'completion_tokens': 800}, 'cost_usd_standard': 0.012, 'bound_usd_conservative': 0.42},
            {'task_id': 'lcb-atcoder-t_pphf', 'kind': 'f2-spec-property', 'prompt_id': 'F2_SPEC_PROP_V1',
             'purpose': 'fg2-f2s1', 'state': 'completed', 'request_id': 'req_f2_spec', 'latency_seconds': 20.0,
             'usage': {'prompt_tokens': 950, 'completion_tokens': 1100}, 'cost_usd_standard': 0.012, 'bound_usd_conservative': 0.30},
            {'task_id': 'lcb-atcoder-t_pphf', 'kind': 'F2-replan-v2', 'arm': 'F2-replan', 'prompt_id': 'F2-replan-v2',
             'purpose': 'fg2-f2s1', 'state': 'completed', 'request_id': 'req_f2_aug_1', 'latency_seconds': 10.0,
             'usage': {'prompt_tokens': 3500, 'completion_tokens': 700}, 'cost_usd_standard': 0.014, 'bound_usd_conservative': 0.44},
            {'task_id': 'lcb-atcoder-t_gfail', 'kind': 'g2-replan', 'arm': 'G2-replan', 'prompt_id': 'G2-replan-v1',
             'purpose': 'fg2-g2a', 'state': 'http_error', 'http_status': 500, 'error': 'server error',
             'bound_usd_conservative': 0.46},
        ],
    })

    # === Live C baselines in fg1-study/runs/census ===
    census = fg1 / 'runs' / 'census'
    _make_run(
        census, run_id='census-t_gfail-C-s2108', task_id='lcb-atcoder-t_gfail', seed=2108, arm='C',
        state_id='G:t_gfail@2108', exit_status='action_limit', submission_sha='sub_c_gfail',
        responses=['c_r0', 'c_r1', 'c_r2_fail', 'c_r3_fail'],
        attempts=[
            {'action': 2, 'source_sha256': 'hash_gfail_1',
             'result': {'suite': 'public', 'status': 'candidate_failure', 'code_sha256': 'hash_gfail_1',
                        'first_failure': {'verdict': 'WA'}, 'passed': 1, 'total': 3}},
            {'action': 4, 'source_sha256': 'hash_gfail_2',
             'result': {'suite': 'public', 'status': 'candidate_failure', 'code_sha256': 'hash_gfail_2',
                        'first_failure': {'verdict': 'WA'}, 'passed': 1, 'total': 3}},
        ],
        eval_data={'status': 'candidate_failure', 'passed': 10, 'total': 40},
        n_actions=20, n_repairs=3,
    )
    _make_run(
        census, run_id='census-t_gsafe-C-s2108', task_id='lcb-atcoder-t_gsafe', seed=2108, arm='C',
        state_id='Gs:t_gsafe@2108', exit_status='submitted', submission_sha='sub_c_gsafe',
        responses=['s_r0', 's_r1', 's_r2_pass'],
        attempts=[
            {'action': 2, 'source_sha256': 'hash_gsafe_1',
             'result': {'suite': 'public', 'status': 'candidate_failure', 'code_sha256': 'hash_gsafe_1',
                        'first_failure': {'verdict': 'RE'}, 'passed': 0, 'total': 2}},
            {'action': 4, 'source_sha256': 'hash_gsafe_pass',
             'result': {'suite': 'public', 'status': 'pass', 'code_sha256': 'hash_gsafe_pass',
                        'passed': 2, 'total': 2}},
        ],
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
        n_actions=5, n_repairs=1,
    )
    _make_run(
        census, run_id='census-t_pphf-C-s2108', task_id='lcb-atcoder-t_pphf', seed=2108, arm='C',
        state_id='F:t_pphf@2108', exit_status='submitted', submission_sha='sub_c_pphf',
        responses=['p_r0', 'p_r1', 'p_r2'],
        attempts=[
            {'action': 2, 'source_sha256': 'hash_pphf_pass',
             'result': {'suite': 'public', 'status': 'pass', 'code_sha256': 'hash_pphf_pass',
                        'passed': 2, 'total': 2}},
        ],
        eval_data={'status': 'candidate_failure', 'passed': 30, 'total': 40},
        n_actions=3, n_repairs=0,
    )
    _make_run(
        census, run_id='census-t_fsafe-C-s2108', task_id='lcb-atcoder-t_fsafe', seed=2108, arm='C',
        state_id='Fs:t_fsafe@2108', exit_status='submitted', submission_sha='sub_c_fsafe',
        responses=['fs_r0', 'fs_r1'],
        attempts=[
            {'action': 2, 'source_sha256': 'hash_fsafe_pass',
             'result': {'suite': 'public', 'status': 'pass', 'code_sha256': 'hash_fsafe_pass',
                        'passed': 2, 'total': 2}},
        ],
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
        n_actions=3, n_repairs=0,
    )

    # Overnight reference G1 + F1 in fg1
    _make_run(
        fg1 / 'runs' / 'g1', run_id='g1-t_gfail-G-replan-s2108', task_id='lcb-atcoder-t_gfail', seed=2108,
        arm='G-replan', state_id='G:t_gfail@2108', submission_sha='sub_g1_fail',
        responses=['c_r0', 'c_r1', 'g1_r2'],
        trajectory_messages=[
            {'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'u'},
            {'role': 'assistant', 'content': 'c_r0'}, {'role': 'user', 'content': 'o0'},
            {'role': 'assistant', 'content': 'c_r1'}, {'role': 'user', 'content': 'o1'},
            {'role': 'user', 'content': '[Plan review]'},
            {'role': 'assistant', 'content': 'g1_r2'},
        ],
        g={'trigger_observed': True, 'frontier_requested': True, 'delivered': True, 'decision': 'RETAIN',
           'trigger_action': 2, 'trigger_candidate_sha256': 'hash_gfail_1', 'delivered_message_index': 6,
           'frontier_wait_seconds': 10.0, 'response': {'provider': 'openai-api', 'cost_usd': 0.0137}},
        frontier_wait_seconds=10.0, local_coding_seconds=55.0,
        eval_data={'status': 'candidate_failure', 'passed': 20, 'total': 40},
    )
    _make_run(
        fg1 / 'runs' / 'f1', run_id='f1-t_pphf-F-property-s2108', task_id='lcb-atcoder-t_pphf', seed=2108,
        arm='F-property', state_id='F:t_pphf@2108', submission_sha='sub_f1_pphf',
        responses=['p_r0', 'p_r1', 'f1_r2'],
        trajectory_messages=[
            {'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'u'},
            {'role': 'assistant', 'content': 'p_r0'}, {'role': 'user', 'content': 'o0'},
            {'role': 'assistant', 'content': 'p_r1'}, {'role': 'user', 'content': '[Verification check] fail'},
            {'role': 'assistant', 'content': 'f1_r2'},
        ],
        attempts=[{'action': 2, 'source_sha256': 'hash_pphf_pass', 'result': {'status': 'pass', 'passed': 2, 'total': 2}}],
        f_gate={'checks': 1, 'failed': 1, 'deliveries': 1,
                'runs': [{'fired': True, 'reason': 'postcondition', 'violation_kind': 'semantic',
                          'first_failure': {'post_id': 'POST-1', 'reason': 'postcondition', 'violation_kind': 'semantic'}}]},
        verification_seconds=8.0, local_coding_seconds=70.0,
        eval_data={'status': 'candidate_failure', 'passed': 30, 'total': 40},
    )

    # === Pilot Live C in fg2-study/runs/pc ===
    pc = fg2 / 'runs' / 'pc'
    _make_run(
        pc, run_id='pc-t_pilot-C-s2108', task_id='lcb-atcoder-t_pilot', seed=2108, arm='C',
        state_id='P:t_pilot@2108', cohort='fg2-pilot-v1', exit_status='action_limit',
        submission_sha='sub_pc_fail', responses=['pc0', 'pc1', 'pc2'],
        attempts=[
            {'action': 2, 'source_sha256': 'hash_pilot_fail',
             'result': {'suite': 'public', 'status': 'candidate_failure', 'code_sha256': 'hash_pilot_fail',
                        'first_failure': {'verdict': 'WA'}, 'passed': 0, 'total': 2}},
        ],
        plan_provenance={'prompt_id': 'plan-v1', 'cost_usd': 0.008, 'latency_seconds': 11.0,
                         'request_id': 'req_plan_pilot',
                         'artifact': str(fg2 / 'guidance' / 'pilot-plans' / 'lcb-atcoder-t_pilot.plan-v1.api.json')},
        eval_data={'status': 'candidate_failure', 'passed': 5, 'total': 20},
    )

    # === FG2 batches ===
    # 1. det3 reproducing census t_fsafe@2108
    _make_run(
        fg2 / 'runs' / 'det3', run_id='det3-t_fsafe-C-s2108', task_id='lcb-atcoder-t_fsafe', seed=2108,
        arm='C', state_id='Fs:t_fsafe@2108', exit_status='submitted', submission_sha='sub_c_fsafe',
        responses=['fs_r0', 'fs_r1'],
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
    )

    # 2. g2a: G2-replan (valid rescue), G2-refresh (cache replay), G2-defer-replan (non-triggered exact repro AND bad repro),
    #         G2x-replan (2 interventions), C2-direct, C2-refined, plus one unevaluated pre-cache-fix G2-replan
    g2a = fg2 / 'runs' / 'g2a'
    _make_run(
        g2a, run_id='g2a-t_gfail-G2-replan-s2108', task_id='lcb-atcoder-t_gfail', seed=2108, arm='G2-replan',
        state_id='G:t_gfail@2108', submission_sha='sub_g2_rescue',
        responses=['c_r0', 'c_r1', 'g2_fixed'],
        g={
            'version': 'g2-v1', 'mode': 'replan', 'trigger_policy': 'strict',
            'prompt_id': 'G2-replan-v1', 'prompt_sha256': 'sha_g2rep',
            'trigger_observed': True, 'trigger_reason': 'qualifying:WA', 'trigger_action': 2, 'trigger_verdict': 'WA',
            'trigger_candidate_sha256': 'hash_gfail_1', 'trigger_model_call_index': 2, 'trigger_model_call_indices': [2],
            'frontier_requested': True, 'frontier_returned': True, 'delivered': True, 'delivered_count': 1,
            'cache_hits': 0, 'fresh_requests': 1, 'new_spend_usd': 0.016, 'replayed_historical_cost_usd': 0.0,
            'frontier_wait_seconds': 9.5, 'decision': 'REVISE', 'defect_class': 'INCOMPLETE_GUIDANCE',
            'observations': [{'secret_obs': 'should_be_dropped'}],
            'interventions': [{
                'index': 1, 'trigger_action': 2, 'trigger_candidate_sha256': 'hash_gfail_1',
                'last_judged_sha256': 'hash_gfail_1', 'trigger_model_call_index': 2,
                'frontier_requested': True, 'delivered': True, 'cache_hit': False, 'fresh_request': True,
                'new_spend_usd': 0.016, 'replayed_historical_cost_usd': 0.0, 'frontier_wait_seconds': 9.5,
                'decision': 'REVISE', 'defect_class': 'INCOMPLETE_GUIDANCE',
                'packet': {'messages_sha256': 'msg_sha_1'},
                'response': {'provider': 'openai-api', 'model': 'gpt-6.2-sol', 'cost_usd': 0.016,
                             'request_id': 'req_g2_replan_1', 'ledger_index': 3, 'response_sha256': 'resp_sha_1'},
            }],
        },
        frontier_wait_seconds=9.5, local_coding_seconds=49.5,
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
        g2_message={'delivered_message': 'G2 delivered text', 'body': 'body text', 'raw': 'raw text',
                    'entry': {'decision': 'REVISE', 'defect_class': 'INCOMPLETE_GUIDANCE'}},
    )
    # G2-refresh cache hit (replay: $0 new spend, $0.012 historical)
    _make_run(
        g2a, run_id='g2a-t_gfail-G2-refresh-s2108', task_id='lcb-atcoder-t_gfail', seed=2108, arm='G2-refresh',
        state_id='G:t_gfail@2108', submission_sha='sub_g2_ref',
        responses=['c_r0', 'c_r1', 'g2_ref_pass'],
        g={
            'version': 'g2-v1', 'mode': 'refresh', 'trigger_policy': 'strict',
            'prompt_id': 'G2-refresh-v1', 'prompt_sha256': 'sha_g2ref',
            'trigger_observed': True, 'trigger_reason': 'qualifying:WA', 'trigger_action': 2, 'trigger_verdict': 'WA',
            'trigger_candidate_sha256': 'hash_gfail_1', 'trigger_model_call_index': 2, 'trigger_model_call_indices': [2],
            'frontier_requested': True, 'frontier_returned': True, 'delivered': True, 'delivered_count': 1,
            'cache_hits': 1, 'fresh_requests': 0, 'new_spend_usd': 0.0, 'replayed_historical_cost_usd': 0.012,
            'frontier_wait_seconds': 0.02, 'decision': 'REVISE', 'defect_class': 'INCOMPLETE_GUIDANCE',
            'interventions': [{
                'index': 1, 'trigger_action': 2, 'trigger_candidate_sha256': 'hash_gfail_1',
                'last_judged_sha256': 'hash_gfail_1', 'trigger_model_call_index': 2,
                'frontier_requested': True, 'delivered': True, 'cache_hit': True, 'fresh_request': False,
                'new_spend_usd': 0.0, 'replayed_historical_cost_usd': 0.012, 'frontier_wait_seconds': 0.02,
                'decision': 'REVISE', 'defect_class': 'INCOMPLETE_GUIDANCE',
                'response': {'provider': 'replay:openai-api', 'model': 'gpt-6.2-sol', 'cost_usd': 0.0,
                             'original_cost_usd': 0.012, 'cache_hit': True, 'request_id': 'req_g2_refresh_1'},
            }],
        },
        frontier_wait_seconds=0.02, local_coding_seconds=40.02,
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
    )
    # G2-defer-replan on gsafe: self-recovers without triggering -> exact C reproduction!
    _make_run(
        g2a, run_id='g2a-t_gsafe-G2-defer-replan-s2108', task_id='lcb-atcoder-t_gsafe', seed=2108,
        arm='G2-defer-replan', state_id='Gs:t_gsafe@2108', submission_sha='sub_c_gsafe',
        responses=['s_r0', 's_r1', 's_r2_pass'],
        g={
            'version': 'g2-v1', 'mode': 'replan', 'trigger_policy': 'defer',
            'prompt_id': 'G2-replan-v1', 'prompt_sha256': 'sha_g2rep',
            'trigger_observed': False, 'frontier_requested': False, 'delivered': False, 'delivered_count': 0,
            'deferred_first_failure_action': 2, 'deferred_passed_without_trigger': True,
            'cache_hits': 0, 'fresh_requests': 0, 'new_spend_usd': 0.0, 'replayed_historical_cost_usd': 0.0,
            'frontier_wait_seconds': 0.0, 'interventions': [],
        },
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
    )
    # G2-defer-sham on gsafe: INTENTIONALLY broken non-triggered run (diverged from C!) -> must be flagged!
    _make_run(
        g2a, run_id='g2a-t_gsafe-G2-defer-sham-s2108', task_id='lcb-atcoder-t_gsafe', seed=2108,
        arm='G2-defer-sham', state_id='Gs:t_gsafe@2108', submission_sha='sub_wrong_diverged',
        responses=['s_r0', 's_r1_CORRUPTED', 's_r2_fail'],
        g={
            'version': 'g2-v1', 'mode': 'sham', 'trigger_policy': 'defer',
            'trigger_observed': False, 'frontier_requested': False, 'delivered': False, 'delivered_count': 0,
            'frontier_wait_seconds': 0.0, 'interventions': [],
        },
        eval_data={'status': 'candidate_failure', 'passed': 12, 'total': 40},
    )
    # G2x-replan with 2 interventions
    _make_run(
        g2a, run_id='g2a-t_gfail-G2x-replan-s2108', task_id='lcb-atcoder-t_gfail', seed=2108, arm='G2x-replan',
        state_id='G:t_gfail@2108', submission_sha='sub_g2x',
        responses=['c_r0', 'c_r1', 'g2x_mid', 'g2x_end'],
        g={
            'version': 'g2-v1', 'mode': 'replan', 'trigger_policy': 'multi2',
            'prompt_id': 'G2-replan-v1', 'prompt_sha256': 'sha_g2rep',
            'trigger_observed': True, 'trigger_action': 2, 'trigger_candidate_sha256': 'hash_gfail_1',
            'trigger_model_call_index': 2, 'trigger_model_call_indices': [2, 3],
            'frontier_requested': True, 'delivered': True, 'delivered_count': 2,
            'cache_hits': 1, 'fresh_requests': 1, 'new_spend_usd': 0.015, 'replayed_historical_cost_usd': 0.016,
            'frontier_wait_seconds': 10.05, 'decision': 'REVISE', 'defect_class': 'INCOMPLETE_GUIDANCE',
            'interventions': [
                {'index': 1, 'trigger_action': 2, 'trigger_candidate_sha256': 'hash_gfail_1',
                 'last_judged_sha256': 'hash_gfail_1', 'trigger_model_call_index': 2,
                 'frontier_requested': True, 'delivered': True, 'cache_hit': True, 'fresh_request': False,
                 'new_spend_usd': 0.0, 'replayed_historical_cost_usd': 0.016, 'frontier_wait_seconds': 0.05,
                 'decision': 'REVISE', 'defect_class': 'INCOMPLETE_GUIDANCE',
                 'response': {'provider': 'replay:openai-api', 'cost_usd': 0.0, 'original_cost_usd': 0.016}},
                {'index': 2, 'trigger_action': 5, 'trigger_candidate_sha256': 'hash_gfail_v2',
                 'last_judged_sha256': 'hash_gfail_v2', 'trigger_model_call_index': 3,
                 'frontier_requested': True, 'delivered': True, 'cache_hit': False, 'fresh_request': True,
                 'new_spend_usd': 0.015, 'replayed_historical_cost_usd': 0.0, 'frontier_wait_seconds': 10.0,
                 'decision': 'RETAIN', 'defect_class': 'IMPLEMENTATION',
                 'response': {'provider': 'openai-api', 'cost_usd': 0.015}},
            ],
        },
        frontier_wait_seconds=10.05, local_coding_seconds=60.05,
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
    )
    # C2-direct & C2-refined
    _make_run(
        g2a, run_id='g2a-t_gfail-C2-direct-s2108', task_id='lcb-atcoder-t_gfail', seed=2108, arm='C2-direct',
        state_id='G:t_gfail@2108', submission_sha='sub_c2d', responses=['c2d_0'],
        plan_provenance={'prompt_id': 'C2-direct-v1', 'cost_usd': 0.013, 'latency_seconds': 25.0,
                         'request_id': 'req_c2_direct', 'cache_hit': True},
        local_coding_seconds=20.0, eval_data={'status': 'pass', 'passed': 40, 'total': 40},
    )
    _make_run(
        g2a, run_id='g2a-t_gfail-C2-refined-s2108', task_id='lcb-atcoder-t_gfail', seed=2108, arm='C2-refined',
        state_id='G:t_gfail@2108', submission_sha='sub_c2r', responses=['c2r_0'],
        plan_provenance={'prompt_id': 'C2-refined-v1', 'cost_usd': 0.015, 'latency_seconds': 28.0,
                         'request_id': 'req_c2_refined', 'cache_hit': True,
                         'plan_v1_artifact': str(fg2 / 'guidance' / 'final-plans' / 'lcb-atcoder-t_gfail.plan-v1.api.json')},
        local_coding_seconds=22.0, eval_data={'status': 'pass', 'passed': 40, 'total': 40},
    )

    # 3. f2s1: F2-replan on PPHF (rescued) + F2-replan on safety (silent, exact C repro)
    f2s1 = fg2 / 'runs' / 'f2s1'
    f2_deliv_msg = '[Plan review #1 after verification check] Fix POST-2'
    _make_run(
        f2s1, run_id='f2s1-t_pphf-F2-replan-s2108', task_id='lcb-atcoder-t_pphf', seed=2108, arm='F2-replan',
        state_id='t_pphf@2108', submission_sha='sub_f2_rescue',
        responses=['p_r0', 'p_r1', 'f2_fixed'],
        trajectory_messages=[
            {'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'u'},
            {'role': 'assistant', 'content': 'p_r0'}, {'role': 'user', 'content': 'o0'},
            {'role': 'assistant', 'content': 'p_r1'}, {'role': 'user', 'content': 'public pass'},
            {'role': 'user', 'content': f2_deliv_msg},
            {'role': 'assistant', 'content': 'f2_fixed'},
        ],
        f2={
            'schema': 'csc2108-f2-record-v2', 'mode': 'replan', 'prompt_id': 'F2-replan-v2', 'prompt_sha256': 'sha_f2v2',
            'triggered': True, 'trigger_source': 'public_pass_gate_fail',
            'candidate_sha256': 'hash_pphf_pass', 'judged_sha256': 'hash_pphf_pass',
            'frontier_requested': True, 'cache_hits': 0, 'fresh_requests': 1, 'augmentations_done': 1,
            'delivered': True, 'decision': 'REPLACE', 'defect_class': 'ALGORITHMIC',
            'message_sha256': sha256_text(f2_deliv_msg),
            'cost_usd': 0.014, 'replay_historical_cost_usd': 0.0,
            'verification_seconds': 2.5, 'spec_author_seconds': 20.0, 'frontier_wait_seconds': 10.0,
            'single_intervention': True,
            'bank_telemetry': {'status': 'authored', 'kind': 'property', 'authored_lazily': True,
                               'fresh_request': True, 'cache_hit': False, 'cost_usd': 0.012,
                               'author_seconds': 20.0, 'request_id': 'req_f2_spec'},
            'observations': [{'action': 2, 'status': 'pass', 'candidate_sha256': 'hash_pphf_pass', 'skipped': False}],
            'gate_runs': [{
                'seq': 1, 'fired': True, 'reason': 'postcondition', 'violation_kind': 'semantic',
                'candidate_sha256': 'hash_pphf_pass', 'judged_sha256': 'hash_pphf_pass',
                'first_failure': {'reason': 'postcondition', 'violation_kind': 'semantic', 'post_id': 'POST-2',
                                  'input_preview': '3\n1 2 3\n'},
                'distinct_failures': [{'reason': 'postcondition', 'post_id': 'POST-2'}],
                'seconds': 2.5,
            }],
            'deliveries': [{'kind': 'f2_augmentation', 'index': 1, 'decision': 'REPLACE', 'defect_class': 'ALGORITHMIC'}],
        },
        verification_seconds=2.5, spec_author_seconds=20.0, frontier_wait_seconds=10.0, local_coding_seconds=72.5,
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
        f2_artifact={'prompt_id': 'F2-replan-v2', 'prompt_sha256': 'sha_f2v2', 'decision': 'REPLACE',
                     'defect_class': 'ALGORITHMIC', 'delivered_message': f2_deliv_msg, 'delivered_body': 'body',
                     'reply': {'text': 'raw f2 text', 'request_id': 'req_f2_aug_1', 'cost_usd': 0.014}},
    )
    _make_run(
        f2s1, run_id='f2s1-t_fsafe-F2-replan-s2108', task_id='lcb-atcoder-t_fsafe', seed=2108, arm='F2-replan',
        state_id='t_fsafe@2108', submission_sha='sub_c_fsafe',
        responses=['fs_r0', 'fs_r1'],
        f2={
            'schema': 'csc2108-f2-record-v2', 'mode': 'replan', 'prompt_id': 'F2-replan-v2', 'prompt_sha256': 'sha_f2v2',
            'triggered': False, 'frontier_requested': False, 'cache_hits': 0, 'fresh_requests': 0,
            'augmentations_done': 0, 'delivered': False, 'decision': None, 'defect_class': None,
            'cost_usd': 0.0, 'replay_historical_cost_usd': 0.0,
            'verification_seconds': 2.0, 'spec_author_seconds': 0.0, 'frontier_wait_seconds': 0.0,
            'gate_runs': [{'seq': 1, 'fired': False, 'reason': 'passed', 'passed': True, 'seconds': 2.0}],
            'deliveries': [],
        },
        verification_seconds=2.0, local_coding_seconds=32.0,
        eval_data={'status': 'pass', 'passed': 40, 'total': 40},
    )

    # 4. f2af: F2-at-fail vs F2-at-fail-public on matched G state t_gfail@2108
    f2af = fg2 / 'runs' / 'f2af'
    af_msg = '[Plan review #1 after failed public test] at-fail'
    for arm, mode, fired in [('F2-at-fail', 'at-fail', True), ('F2-at-fail-public', 'at-fail-public', False)]:
        _make_run(
            f2af, run_id=f'f2af-t_gfail-{arm}-s2108', task_id='lcb-atcoder-t_gfail', seed=2108, arm=arm,
            state_id='G:t_gfail@2108', submission_sha=f'sub_{mode}',
            responses=['c_r0', 'c_r1', f'{mode}_r2'],
            trajectory_messages=[
                {'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'u'},
                {'role': 'assistant', 'content': 'c_r0'}, {'role': 'user', 'content': 'o0'},
                {'role': 'assistant', 'content': 'c_r1'}, {'role': 'user', 'content': 'fail obs'},
                {'role': 'user', 'content': af_msg},
                {'role': 'assistant', 'content': f'{mode}_r2'},
            ],
            f2={
                'schema': 'csc2108-f2-record-v2', 'mode': mode, 'prompt_id': f'F2-{mode}-v2',
                'triggered': True, 'trigger_source': 'public_fail',
                'candidate_sha256': 'hash_gfail_1', 'judged_sha256': 'hash_gfail_1',
                'frontier_requested': True, 'cache_hits': 0, 'fresh_requests': 1, 'augmentations_done': 1,
                'delivered': True, 'decision': 'REVISE', 'defect_class': 'IMPLEMENTATION',
                'message_sha256': sha256_text(af_msg), 'cost_usd': 0.015, 'replay_historical_cost_usd': 0.0,
                'verification_seconds': 2.0 if fired else 0.0, 'spec_author_seconds': 0.0, 'frontier_wait_seconds': 8.0,
                'observations': [{'action': 2, 'status': 'candidate_failure', 'candidate_sha256': 'hash_gfail_1'}],
                'gate_runs': ([{'seq': 1, 'fired': True, 'reason': 'postcondition', 'violation_kind': 'semantic',
                                'first_failure': {'reason': 'postcondition', 'post_id': 'POST-1'}}] if fired else []),
                'deliveries': [{'kind': 'f2_augmentation', 'index': 1, 'decision': 'REVISE', 'defect_class': 'IMPLEMENTATION'}],
            },
            frontier_wait_seconds=8.0, verification_seconds=2.0 if fired else 0.0, local_coding_seconds=45.0,
            eval_data={'status': 'pass' if fired else 'candidate_failure', 'passed': 40 if fired else 15, 'total': 40},
        )

    # 5. Pilot intervention batch paired against fg2-study/runs/pc
    pg2 = fg2 / 'runs' / 'pg2'
    _make_run(
        pg2, run_id='pg2-t_pilot-G2-replan-s2108', task_id='lcb-atcoder-t_pilot', seed=2108, arm='G2-replan',
        state_id='pilot:t_pilot@2108', cohort='fg2-pilot-v1', submission_sha='sub_pilot_rescue',
        responses=['pc0', 'pc1', 'pc_fixed'],
        g={
            'version': 'g2-v1', 'mode': 'replan', 'trigger_policy': 'strict',
            'prompt_id': 'G2-replan-v1', 'trigger_observed': True, 'trigger_action': 2,
            'trigger_candidate_sha256': 'hash_pilot_fail', 'trigger_model_call_index': 2,
            'frontier_requested': True, 'delivered': True, 'delivered_count': 1,
            'cache_hits': 0, 'fresh_requests': 1, 'new_spend_usd': 0.014, 'replayed_historical_cost_usd': 0.0,
            'frontier_wait_seconds': 7.0, 'decision': 'RETAIN', 'defect_class': 'IMPLEMENTATION',
            'interventions': [{
                'index': 1, 'trigger_action': 2, 'trigger_candidate_sha256': 'hash_pilot_fail',
                'last_judged_sha256': 'hash_pilot_fail', 'trigger_model_call_index': 2,
                'frontier_requested': True, 'delivered': True, 'cache_hit': False, 'fresh_request': True,
                'new_spend_usd': 0.014, 'replayed_historical_cost_usd': 0.0, 'frontier_wait_seconds': 7.0,
                'decision': 'RETAIN', 'defect_class': 'IMPLEMENTATION',
                'response': {'provider': 'openai-api', 'cost_usd': 0.014},
            }],
        },
        frontier_wait_seconds=7.0, local_coding_seconds=37.0,
        eval_data={'status': 'pass', 'passed': 20, 'total': 20},
    )

    return fg2, fg1


class TestAnalyzeFG2(unittest.TestCase):
    def test_pairing_checks_and_all_arm_families(self):
        with tempfile.TemporaryDirectory() as td:
            fg2, fg1 = _build_synthetic_studies(Path(td))
            rows = analyze_fg2.collect(
                ['det3', 'pc', 'g2a', 'f2s1', 'f2af', 'pg2', 'fg1:g1', 'fg1:f1'],
                fg2_study=fg2, fg1_study=fg1,
            )
            by_id = {r['run_id']: r for r in rows}

            # det3 matches fg1 census C identically
            det = by_id['det3-t_fsafe-C-s2108']
            self.assertEqual(det['pairing_mode'], 'baseline_C')
            self.assertTrue(det['pairing_ok'])

            # G2-replan valid pairing + rescue
            g2r = by_id['g2a-t_gfail-G2-replan-s2108']
            self.assertTrue(g2r['prefix_identical_to_live_C'])
            self.assertTrue(g2r['trigger_hash_equals_live_C'])
            self.assertTrue(g2r['pairing_ok'])
            self.assertEqual(g2r['outcome_vs_live_C'], 'rescue')
            self.assertEqual(g2r['partial_credit_delta'], 30)
            self.assertEqual(g2r['decision'], 'REVISE')
            self.assertEqual(g2r['defect_class'], 'INCOMPLETE_GUIDANCE')
            self.assertEqual(g2r['cache_hits'], 0)
            self.assertEqual(g2r['fresh_requests'], 1)
            self.assertAlmostEqual(g2r['new_spend_usd'], 0.016)
            self.assertAlmostEqual(g2r['frontier_wait_live_s'], 9.5)
            self.assertAlmostEqual(g2r['frontier_wait_replay_s'], 0.0)

            # G2-refresh replay: 0 new spend, historical preserved, replay wait separated
            g2ref = by_id['g2a-t_gfail-G2-refresh-s2108']
            self.assertEqual(g2ref['cache_hits'], 1)
            self.assertEqual(g2ref['fresh_requests'], 0)
            self.assertAlmostEqual(g2ref['new_spend_usd'], 0.0)
            self.assertAlmostEqual(g2ref['replayed_historical_cost_usd'], 0.012)
            self.assertAlmostEqual(g2ref['frontier_wait_live_s'], 0.0)
            self.assertAlmostEqual(g2ref['frontier_wait_replay_s'], 0.02)

            # Non-triggered defer exact repro vs diverged repro
            defer_ok = by_id['g2a-t_gsafe-G2-defer-replan-s2108']
            self.assertEqual(defer_ok['pairing_mode'], 'midrun_not_triggered')
            self.assertTrue(defer_ok['nontriggered_repro_ok'])
            self.assertTrue(defer_ok['pairing_ok'])

            defer_bad = by_id['g2a-t_gsafe-G2-defer-sham-s2108']
            self.assertEqual(defer_bad['pairing_mode'], 'midrun_not_triggered')
            self.assertFalse(defer_bad['nontriggered_repro_ok'])
            self.assertFalse(defer_bad['pairing_ok'])
            self.assertEqual(defer_bad['outcome_vs_live_C'], 'regression')

            # G2x multi2 interventions
            g2x = by_id['g2a-t_gfail-G2x-replan-s2108']
            self.assertEqual(g2x['interventions_count'], 2)
            self.assertEqual(g2x['decisions'], ['REVISE', 'RETAIN'])
            self.assertEqual(g2x['defect_classes'], ['INCOMPLETE_GUIDANCE', 'IMPLEMENTATION'])
            self.assertEqual(g2x['cache_hits'], 1)
            self.assertEqual(g2x['fresh_requests'], 1)

            # Upfront C2 arms
            self.assertEqual(by_id['g2a-t_gfail-C2-direct-s2108']['pairing_mode'], 'upfront_different_prefix')
            self.assertIsNone(by_id['g2a-t_gfail-C2-direct-s2108']['prefix_identical_to_live_C'])

            # F2-replan gate outcome, witness, post_id, lazy spec, pairing
            f2r = by_id['f2s1-t_pphf-F2-replan-s2108']
            self.assertTrue(f2r['f_gate_fired'])
            self.assertEqual(f2r['f_witness_kind'], 'semantic')
            self.assertEqual(f2r['f_violated_post_id'], 'POST-2')
            self.assertEqual(f2r['interventions_count'], 1)
            self.assertEqual(f2r['decision'], 'REPLACE')
            self.assertEqual(f2r['defect_class'], 'ALGORITHMIC')
            self.assertTrue(f2r['pairing_ok'])
            self.assertAlmostEqual(f2r['gate_seconds'], 2.5)
            self.assertAlmostEqual(f2r['spec_author_seconds'], 20.0)
            self.assertAlmostEqual(f2r['local_net_s'], 40.0)

            # F2 safety state exact repro
            f2s = by_id['f2s1-t_fsafe-F2-replan-s2108']
            self.assertFalse(f2s['f_gate_fired'])
            self.assertTrue(f2s['nontriggered_repro_ok'])

            # F2-at-fail vs F2-at-fail-public matched to G state
            self.assertTrue(by_id['f2af-t_gfail-F2-at-fail-s2108']['pairing_ok'])
            self.assertTrue(by_id['f2af-t_gfail-F2-at-fail-public-s2108']['pairing_ok'])

            # Pilot arm paired with fg2-study/runs/pc
            pg = by_id['pg2-t_pilot-G2-replan-s2108']
            self.assertEqual(pg['live_C_batch'], 'pc')
            self.assertTrue(pg['pairing_ok'])
            self.assertEqual(pg['outcome_vs_live_C'], 'rescue')

    def test_pairing_failure_detection_prefix_and_hash_and_legacy_g2a(self):
        with tempfile.TemporaryDirectory() as td:
            fg2, fg1 = _build_synthetic_studies(Path(td))
            bad_batch = fg2 / 'runs' / 'bad'
            # Prefix diverges before trigger_model_call_index=2
            _make_run(
                bad_batch, run_id='bad-prefix', task_id='lcb-atcoder-t_gfail', seed=2108, arm='G2-replan',
                state_id='G:t_gfail@2108', responses=['c_r0', 'DIFFERENT_R1', 'x'],
                g={'version': 'g2-v1', 'mode': 'replan', 'trigger_policy': 'strict',
                   'trigger_observed': True, 'trigger_action': 2, 'trigger_candidate_sha256': 'hash_gfail_1',
                   'trigger_model_call_index': 2, 'frontier_requested': True, 'delivered': True, 'delivered_count': 1,
                   'interventions': [{'index': 1, 'trigger_action': 2, 'trigger_candidate_sha256': 'hash_gfail_1',
                                      'trigger_model_call_index': 2, 'frontier_requested': True, 'delivered': True,
                                      'frontier_wait_seconds': 5.0,
                                      'response': {'provider': 'openai-api', 'cost_usd': 0.015}}]},
                # Omit eval_data to also test unevaluated + pre-cache-fix fallback
                eval_data=None,
            )
            # Trigger hash mismatches live C
            _make_run(
                bad_batch, run_id='bad-hash', task_id='lcb-atcoder-t_gfail', seed=2108, arm='G2-replan',
                state_id='G:t_gfail@2108', responses=['c_r0', 'c_r1', 'x'],
                g={'version': 'g2-v1', 'mode': 'replan', 'trigger_policy': 'strict',
                   'trigger_observed': True, 'trigger_action': 2, 'trigger_candidate_sha256': 'WRONG_HASH',
                   'trigger_model_call_index': 2, 'frontier_requested': True, 'delivered': True, 'delivered_count': 1,
                   'interventions': [{'index': 1, 'trigger_action': 2, 'trigger_candidate_sha256': 'WRONG_HASH',
                                      'trigger_model_call_index': 2, 'frontier_requested': True, 'delivered': True,
                                      'frontier_wait_seconds': 5.0,
                                      'response': {'provider': 'openai-api', 'cost_usd': 0.015}}]},
            )
            rows = {r['run_id']: r for r in analyze_fg2.collect(['bad'], fg2_study=fg2, fg1_study=fg1)}

            bp = rows['bad-prefix']
            self.assertFalse(bp['prefix_identical_to_live_C'])
            self.assertFalse(bp['pairing_ok'])
            self.assertFalse(bp['evaluated'])
            self.assertEqual(bp['fresh_requests'], 1)
            self.assertAlmostEqual(bp['new_spend_usd'], 0.015)

            bh = rows['bad-hash']
            self.assertTrue(bh['prefix_identical_to_live_C'])
            self.assertFalse(bh['trigger_hash_equals_live_C'])
            self.assertFalse(bh['pairing_ok'])


class TestReportFG2(unittest.TestCase):
    def test_report_contains_all_sections_and_flags_nontrig_divergence(self):
        with tempfile.TemporaryDirectory() as td:
            fg2, fg1 = _build_synthetic_studies(Path(td))
            rows = analyze_fg2.collect(
                ['det3', 'pc', 'g2a', 'f2s1', 'f2af', 'pg2', 'fg1:g1', 'fg1:f1'],
                fg2_study=fg2, fg1_study=fg1,
            )
            md = report_fg2.build_report(rows)
            self.assertIn('## Live C Baseline Census & Determinism Checks', md)
            self.assertIn('## G2 Family vs Live C & Overnight G Reference (Dev States)', md)
            self.assertIn('## C2 Upfront Controls vs Live C (Dev States)', md)
            self.assertIn('## F2 Family vs Live C & Overnight F Reference (Dev States)', md)
            self.assertIn('## Matched Cross-Source Contrast: F2-at-fail vs F2-at-fail-public vs G2-replan', md)
            self.assertIn('## Pilot Cohort Matched Results (Paired with fg2-study/runs/pc)', md)
            self.assertIn('## Pairing & Non-Triggered C-Reproduction Audit', md)
            # Non-triggered divergence in G2-defer-sham MUST be flagged
            self.assertIn('NONTRIG!=C:1', md)
            self.assertIn('g2a-t_gsafe-G2-defer-sham-s2108', md)
            self.assertIn('REPRO!=C!', md)
            # F2 violated POST-2 appears in gate summary
            self.assertIn('POST-2', md)


class TestEconomicsFG2(unittest.TestCase):
    def test_cold_amortized_replays_ledger_and_per_run_median(self):
        with tempfile.TemporaryDirectory() as td:
            fg2, fg1 = _build_synthetic_studies(Path(td))
            summary = economics_fg2.summarize(['pc', 'g2a', 'f2s1'], fg2_study=fg2, fg1_study=fg1, seeds=3)
            by_arm = {a['arm']: a for a in summary['arms']}

            # C2-direct pays ONLY C2-direct-v1 ($0.013, 1 req)
            c2d = by_arm['C2-direct']
            self.assertAlmostEqual(c2d['cold_usd_per_attempt'], 0.013, places=5)
            self.assertAlmostEqual(c2d['amortized_usd_per_attempt'], round(0.013 / 3, 5), places=5)
            self.assertAlmostEqual(c2d['cold_requests_per_attempt'], 1.0)

            # C2-refined pays parent plan-v1 ($0.012) + C2-refined-v1 ($0.015) = $0.027 (2 reqs)
            c2r = by_arm['C2-refined']
            self.assertAlmostEqual(c2r['cold_usd_per_attempt'], 0.027, places=5)
            self.assertAlmostEqual(c2r['amortized_usd_per_attempt'], round(0.027 / 3, 5), places=5)
            self.assertAlmostEqual(c2r['cold_requests_per_attempt'], 2.0)

            # G2-refresh replayed call: $0 new spend, $0.012 replay hist, cold includes plan-v1 ($0.012) + $0.012 = $0.024
            g2ref = by_arm['G2-refresh']
            self.assertAlmostEqual(g2ref['new_spend_usd_total'], 0.0, places=5)
            self.assertAlmostEqual(g2ref['replayed_historical_usd_total'], 0.012, places=5)
            self.assertAlmostEqual(g2ref['cold_usd_per_attempt'], 0.024, places=5)
            self.assertAlmostEqual(g2ref['amortized_usd_per_attempt'], round(0.012 / 3 + 0.012, 5), places=5)

            # G2-replan sees the 1 unsuccessful http_error ledger row
            g2rep = by_arm['G2-replan']
            self.assertEqual(g2rep['unsuccessful_ledger_calls'], 1)
            self.assertAlmostEqual(g2rep['unsuccessful_conservative_usd'], 0.46, places=4)
            self.assertEqual(summary['ledgers']['fg2']['unsuccessful'], 1)

            # F2-replan across 2 runs: pphf ($0.011 plan + $0.012 spec + $0.014 aug = $0.037)
            # and fsafe ($0.009 plan + $0 spec + $0 aug = $0.009) -> mean cold = $0.023
            f2r = by_arm['F2-replan']
            self.assertAlmostEqual(f2r['cold_usd_per_attempt'], 0.023, places=5)

            md = economics_fg2.render_markdown(summary)
            self.assertIn('Historical Context Only (Unmatched Cohort', md)
            self.assertIn('Official B (final-main, historical/unmatched)', md)

    def test_gross_latency_computed_per_run_not_summed_medians(self):
        with tempfile.TemporaryDirectory() as td:
            fg2 = Path(td) / 'fg2'
            fg1 = Path(td) / 'fg1'
            (fg2 / 'runs').mkdir(parents=True)
            (fg1 / 'runs').mkdir(parents=True)
            b = fg2 / 'runs' / 'timing'
            # 3 runs where (net, wait) = (10, 50), (30, 5), (40, 10)
            # per-run gross = [60, 35, 50] -> median(gross) = 50.0
            # summed medians = median([10, 30, 40]) + median([50, 5, 10]) = 30 + 10 = 40.0 != 50.0!
            for idx, (net, wait) in enumerate([(10.0, 50.0), (30.0, 5.0), (40.0, 10.0)], 1):
                _make_run(
                    b, run_id=f't{idx}', task_id=f'lcb-atcoder-tx{idx}', seed=2108, arm='G2-replan',
                    state_id=f'G:tx{idx}@2108',
                    local_coding_seconds=net + wait, local_coding_seconds_net=net, frontier_wait_seconds=wait,
                    g={'version': 'g2-v1', 'mode': 'replan', 'trigger_policy': 'strict',
                       'trigger_observed': True, 'frontier_requested': True, 'delivered': True, 'delivered_count': 1,
                       'frontier_wait_seconds': wait,
                       'interventions': [{'index': 1, 'frontier_requested': True, 'delivered': True,
                                          'cache_hit': False, 'fresh_request': True, 'new_spend_usd': 0.01,
                                          'frontier_wait_seconds': wait, 'response': {'cost_usd': 0.01}}]},
                )
            summary = economics_fg2.summarize(['timing'], fg2_study=fg2, fg1_study=fg1)
            a = summary['arms'][0]
            self.assertAlmostEqual(a['median_gross_run_s'], 50.0)
            self.assertAlmostEqual(a['median_local_net_s'], 30.0)
            self.assertAlmostEqual(a['median_frontier_wait_live_s'], 10.0)


class TestExportFG2(unittest.TestCase):
    def test_sanitized_export_manifest_and_exclusions(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            fg2, fg1 = _build_synthetic_studies(tmp)
            out_dir = tmp / 'export-out'
            manifest = export_fg2.export_all(
                fg2_study=fg2, fg1_study=fg1, out_dir=out_dir, scan_docs=False,
            )
            self.assertEqual(manifest['schema'], 'csc2108-fg2-export-v1')
            self.assertTrue((out_dir / 'MANIFEST.json').is_file())
            files = manifest['files']
            self.assertIn('runs.analysis.json', files)
            self.assertIn('economics.json', files)
            self.assertIn('api-ledger-fg2.sanitized.json', files)
            self.assertIn('g2_messages/g2a/g2a-t_gfail-G2-replan-s2108.json', files)
            self.assertIn('f2_messages/f2s1/f2s1-t_pphf-F2-replan-s2108.json', files)
            self.assertIn('c2_artifacts/api/lcb-atcoder-t_gfail.C2-direct-v1.api.json', files)
            self.assertIn('g2_artifacts/api/G2-replan-v1-abc.json', files)
            self.assertIn('f2_artifacts/api/F2-replan-v2-abc.json', files)
            self.assertIn('f2_spec_bundles/property/lcb-atcoder-t_pphf.bundle.json', files)
            self.assertIn('pilot_plans/lcb-atcoder-t_pilot.plan-v1.api.json', files)

            # Verify every manifest sha256 and ensure zero forbidden artifacts/keys/strings
            for rel, expected_sha in files.items():
                fp = out_dir / rel
                self.assertTrue(fp.is_file(), f'Missing exported file {rel}')
                self.assertEqual(sha256_file(fp), expected_sha)
                self.assertFalse(rel.endswith('.bank.json'))
                self.assertNotIn('trajectory.json', rel)
                self.assertNotIn('ollama-responses.json', rel)
                self.assertNotIn('submission.py', rel)
                text = fp.read_text(encoding='utf-8')
                self.assertNotIn('SYNTHETIC-HOST-SECRET', text)
                self.assertNotIn('materialized_secret_input', text)
                self.assertNotIn('secret_candidate_code', text)
                self.assertNotIn('should_be_dropped', text)
                if fp.suffix == '.json':
                    self.assertIsNone(export_fg2._contains_forbidden_key(json.loads(text)))

    def test_privacy_scan_blocks_secret_leak(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            fg2, fg1 = _build_synthetic_studies(tmp)
            # Plant a secret inside an exported file directly and verify _verify_exports catches it
            bad_file = tmp / 'leak.md'
            bad_file.write_text('leaked token: sk-proj-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456\n', encoding='utf-8')
            with self.assertRaises(RuntimeError):
                export_fg2._verify_exports([bad_file], tmp, scan_docs=False)

    def test_cross_source_separates_series_excludes_missing_bank_and_no_at_fail_fa(self):
        with tempfile.TemporaryDirectory() as td:
            fg2, fg1 = _build_synthetic_studies(Path(td))
            # Add an invalid missing_bank F2-at-fail run on t_gsafe@2108 in f2af, plus a valid D2 bank on t_gfail@2108
            # First give f2af's existing F2-at-fail explicit D2 bank provenance
            f2af_d2 = fg2 / 'runs' / 'f2af' / 'f2af-t_gfail-F2-at-fail-s2108' / 'result.json'
            d = json.loads(f2af_d2.read_text(encoding='utf-8'))
            d['f2']['bank_telemetry'] = {'status': 'reused', 'kind': 'property', 'bank_path': str(fg1 / 'banks' / 'd2-api' / 'lcb-atcoder-t_gfail.bank.json')}
            d['f2']['bank_provenance'] = {'prompt_name': 'D2_BUNDLE_V1', 'reused_d2_bank': True}
            write_json(f2af_d2, d)

            # Add missing_bank invalid run in f2af (must be excluded from efficacy aggregates)
            _make_run(
                fg2 / 'runs' / 'f2af', run_id='f2af-t_gsafe-F2-at-fail-s2108', task_id='lcb-atcoder-t_gsafe',
                seed=2108, arm='F2-at-fail', state_id='Gs:t_gsafe@2108', submission_sha='sub_mb',
                responses=['s_r0', 's_r1', 'mb_r2'],
                f2={'schema': 'csc2108-f2-record-v2', 'mode': 'at-fail', 'prompt_id': 'F2-at-fail-v2',
                    'triggered': True, 'frontier_requested': True, 'fresh_requests': 1, 'delivered': True,
                    'decision': 'RETAIN', 'defect_class': 'IMPLEMENTATION', 'cost_usd': 0.011,
                    'bank_telemetry': {'status': 'missing_bank', 'kind': 'property', 'error': 'No compiled bank'},
                    'gate_runs': [], 'deliveries': [{'kind': 'f2_augmentation', 'decision': 'RETAIN'}]},
                eval_data={'status': 'pass', 'passed': 40, 'total': 40},
            )

            # Add f2afl batch with lean lazy F2-at-fail: 1 AST error (ITT valid) + 1 safe state where gate fires on public-failing snapshot
            f2afl = fg2 / 'runs' / 'f2afl'
            _make_run(
                f2afl, run_id='f2afl-t_gfail-F2-at-fail-s2108', task_id='lcb-atcoder-t_gfail',
                seed=2108, arm='F2-at-fail', state_id='G:t_gfail@2108', submission_sha='sub_lean_ast',
                responses=['c_r0', 'c_r1', 'lean_ast_r2'],
                f2={'schema': 'csc2108-f2-record-v2', 'mode': 'at-fail', 'prompt_id': 'F2-at-fail-v2',
                    'triggered': True, 'frontier_requested': True, 'fresh_requests': 1, 'delivered': True,
                    'decision': 'RETAIN', 'defect_class': 'IMPLEMENTATION', 'cost_usd': 0.014,
                    'bank_telemetry': {'status': 'error', 'kind': 'property', 'prompt_id': 'F2-spec-prop-v1',
                                       'error': 'ValueError: Unsafe attribute: __getitem__', 'total_seconds': 15.0},
                    'gate_runs': [], 'deliveries': [{'kind': 'f2_augmentation', 'decision': 'RETAIN'}]},
                spec_author_seconds=15.0,
                eval_data={'status': 'pass', 'passed': 40, 'total': 40},
            )
            _make_run(
                f2afl, run_id='f2afl-t_gsafe-F2-at-fail-s2108', task_id='lcb-atcoder-t_gsafe',
                seed=2108, arm='F2-at-fail', state_id='Gs:t_gsafe@2108', submission_sha='sub_lean_safe',
                responses=['s_r0', 's_r1', 'lean_safe_r2'],
                f2={'schema': 'csc2108-f2-record-v2', 'mode': 'at-fail', 'prompt_id': 'F2-at-fail-v2',
                    'triggered': True, 'frontier_requested': True, 'fresh_requests': 1, 'delivered': True,
                    'decision': 'RETAIN', 'defect_class': 'IMPLEMENTATION', 'cost_usd': 0.013,
                    'bank_telemetry': {'status': 'authored_lazy', 'kind': 'property', 'authored_lazily': True,
                                       'fresh_request': True, 'cost_usd': 0.012, 'prompt_id': 'F2-spec-prop-v1'},
                    'bank_provenance': {'prompt_name': 'F2-spec-prop-v1', 'reused_d2_bank': False},
                    'gate_runs': [{'seq': 1, 'fired': True, 'reason': 'postcondition', 'violation_kind': 'semantic',
                                   'first_failure': {'reason': 'postcondition', 'post_id': 'POST-2'}}],
                    'deliveries': [{'kind': 'f2_augmentation', 'decision': 'RETAIN'}]},
                eval_data={'status': 'pass', 'passed': 40, 'total': 40},
            )

            rows = analyze_fg2.collect(['g2a', 'f2af', 'f2afl'], fg2_study=fg2, fg1_study=fg1)
            by_id = {r['run_id']: r for r in rows}
            # Missing-bank run is flagged invalid; AST-error lean run stays valid in ITT
            self.assertFalse(by_id['f2af-t_gsafe-F2-at-fail-s2108']['efficacy_valid'])
            self.assertEqual(by_id['f2af-t_gsafe-F2-at-fail-s2108']['exclusion_reason'], 'A6_missing_bank_defect')
            self.assertEqual(by_id['f2af-t_gfail-F2-at-fail-s2108']['spec_source'], 'd2_bank')
            self.assertTrue(by_id['f2af-t_gfail-F2-at-fail-s2108']['efficacy_valid'])
            self.assertTrue(by_id['f2afl-t_gfail-F2-at-fail-s2108']['efficacy_valid'])
            self.assertEqual(by_id['f2afl-t_gfail-F2-at-fail-s2108']['spec_source'], 'lean_f2')

            md = report_fg2.build_report(rows)
            # Three separate series + G2 overlap + Excluded section + NO Safety FA on public-fail snapshots
            self.assertIn('| F2-at-fail-public (f2af) |', md)
            self.assertIn('| F2-at-fail (f2afl, lean lazy) |', md)
            self.assertIn('| F2-at-fail (f2af, D2 bank) |', md)
            self.assertIn('| G2-replan (g2a, overlap) |', md)
            self.assertIn('### Matched Overlap Summary', md)
            self.assertIn('## Excluded / Invalid Runs (Omitted from Efficacy Aggregates)', md)
            self.assertIn('f2af-t_gsafe-F2-at-fail-s2108', md)
            self.assertIn('| F2-at-fail (f2afl, lean lazy) | 1 | 1/2 | N/A (public-fail) |', md)

            # Economics filters invalid run out of arms and separates D2 vs lean
            econ = economics_fg2.summarize(['f2af', 'f2afl'], fg2_study=fg2, fg1_study=fg1)
            arm_names = {a['arm']: a for a in econ['arms']}
            self.assertIn('F2-at-fail [f2af, D2 bank]', arm_names)
            self.assertIn('F2-at-fail [f2afl, lean lazy]', arm_names)
            self.assertEqual(arm_names['F2-at-fail [f2af, D2 bank]']['runs'], 1)
            self.assertEqual(arm_names['F2-at-fail [f2afl, lean lazy]']['runs'], 2)
            self.assertEqual(len(econ['excluded_runs']), 1)
            self.assertEqual(econ['excluded_runs'][0]['run_id'], 'f2af-t_gsafe-F2-at-fail-s2108')

    def test_failed_ast_spec_attribution_and_pilot_f2_population_economics(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            fg2, fg1 = _build_synthetic_studies(tmp)
            # Add 2 more pilot C seeds for t_pilot (2109 passes public, 2110 passes public; 2108 failed public)
            pc = fg2 / 'runs' / 'pc'
            for seed in (2109, 2110):
                _make_run(
                    pc, run_id=f'pc-t_pilot-C-s{seed}', task_id='lcb-atcoder-t_pilot', seed=seed, arm='C',
                    state_id=f'P:t_pilot@{seed}', cohort='fg2-pilot-v1', submission_sha=f'sub_pc_{seed}',
                    plan_provenance={'prompt_id': 'plan-v1', 'cost_usd': 0.008, 'latency_seconds': 11.0,
                                     'request_id': 'req_plan_pilot'},
                    eval_data={'status': 'pass', 'passed': 20, 'total': 20},
                )
            # Add 2 F2-spec-prop-v1 ledger calls for t_pilot: 1 failed AST ($0.015), 1 compiled replacement ($0.013)
            # plus 1 F2-replan-v2 augmentation call ($0.011)
            led_path = fg2 / 'api-ledger-fg2.json'
            led = json.loads(led_path.read_text(encoding='utf-8'))
            led['requests'].extend([
                {'task_id': 'lcb-atcoder-t_pilot', 'kind': 'f2-spec-property', 'prompt_id': 'F2-spec-prop-v1',
                 'state': 'completed', 'request_id': 'req_pilot_spec_ast_fail', 'latency_seconds': 15.9,
                 'cost_usd_standard': 0.015, 'bound_usd_conservative': 0.30},
                {'task_id': 'lcb-atcoder-t_pilot', 'kind': 'f2-spec-property', 'prompt_id': 'F2-spec-prop-v1',
                 'state': 'completed', 'request_id': 'req_pilot_spec_ok', 'latency_seconds': 14.2,
                 'cost_usd_standard': 0.013, 'bound_usd_conservative': 0.30},
                {'task_id': 'lcb-atcoder-t_pilot', 'kind': 'F2-replan-v2', 'arm': 'F2-replan', 'prompt_id': 'F2-replan-v2',
                 'state': 'completed', 'request_id': 'req_pilot_aug_2110', 'latency_seconds': 9.0,
                 'cost_usd_standard': 0.011, 'bound_usd_conservative': 0.40},
            ])
            write_json(led_path, led)
            write_json(fg2 / 'banks' / 'f2' / 'property' / 'bundles' / 'lcb-atcoder-t_pilot.property.bundle.json', {
                'task_id': 'lcb-atcoder-t_pilot', 'spec_kind': 'property', 'prompt_id': 'F2-spec-prop-v1',
                'cost_usd': 0.013, 'seconds': 14.2, 'request_id': 'req_pilot_spec_ok',
            })

            pf = fg2 / 'runs' / 'pf'
            # Seed 2109: failed AST spec authoring (status='error', cost_usd=0.0 in telemetry, 15.95s)
            _make_run(
                pf, run_id='pf-t_pilot-F2-replan-s2109', task_id='lcb-atcoder-t_pilot', seed=2109, arm='F2-replan',
                state_id='P:t_pilot@2109', cohort='fg2-pilot-v1', submission_sha='sub_pc_2109',
                f2={'schema': 'csc2108-f2-record-v2', 'mode': 'replan', 'prompt_id': 'F2-replan-v2',
                    'triggered': False, 'frontier_requested': False, 'delivered': False,
                    'bank_telemetry': {'status': 'error', 'kind': 'property', 'prompt_id': 'F2-spec-prop-v1',
                                       'total_seconds': 15.95, 'cost_usd': 0.0, 'error': 'Unsafe attribute: __getitem__'},
                    'gate_runs': [], 'deliveries': []},
                spec_author_seconds=15.95,
                eval_data={'status': 'pass', 'passed': 20, 'total': 20},
            )
            # Seed 2110: compiled replacement spec ($0.013) + false-alarm aug ($0.011)
            _make_run(
                pf, run_id='pf-t_pilot-F2-replan-s2110', task_id='lcb-atcoder-t_pilot', seed=2110, arm='F2-replan',
                state_id='P:t_pilot@2110', cohort='fg2-pilot-v1', submission_sha='sub_pc_2110',
                f2={'schema': 'csc2108-f2-record-v2', 'mode': 'replan', 'prompt_id': 'F2-replan-v2',
                    'triggered': True, 'frontier_requested': True, 'fresh_requests': 1, 'delivered': True,
                    'cost_usd': 0.011,
                    'bank_telemetry': {'status': 'authored_lazy', 'kind': 'property', 'authored_lazily': True,
                                       'fresh_request': True, 'cost_usd': 0.013, 'request_id': 'req_pilot_spec_ok',
                                       'prompt_id': 'F2-spec-prop-v1'},
                    'bank_provenance': {'prompt_name': 'F2-spec-prop-v1', 'reused_d2_bank': False},
                    'gate_runs': [{'seq': 1, 'fired': True, 'reason': 'postcondition'}],
                    'deliveries': [{'kind': 'f2_augmentation', 'decision': 'REVISE'}]},
                f2_artifact={'prompt_id': 'F2-replan-v2', 'reply': {'request_id': 'req_pilot_aug_2110', 'cost_usd': 0.011}},
                eval_data={'status': 'pass', 'passed': 20, 'total': 20},
            )

            summary = economics_fg2.summarize(['pc', 'pf'], fg2_study=fg2, fg1_study=fg1, seeds=3)
            by_run = {r['run_id']: r for r in summary['per_run']}
            self.assertAlmostEqual(by_run['pf-t_pilot-F2-replan-s2109']['failed_spec_usd'], 0.015, places=6)
            self.assertAlmostEqual(by_run['pf-t_pilot-F2-replan-s2109']['spec_usd'], 0.015, places=6)

            pop = summary['pilot_population']
            self.assertIsNotNone(pop)
            self.assertEqual(len(pop['f2_replan_per_state']), 3)
            pol = pop['f2_replan_policies']
            # Actual 3-seed spend: 1 plan ($0.008) + 1 ok spec ($0.013) + 1 failed spec ($0.015) + 1 aug ($0.011) = $0.047
            self.assertAlmostEqual(pol['actual_3seed_spend_incl_ast_error']['total_usd'], 0.047, places=6)
            self.assertAlmostEqual(pol['actual_3seed_spend_excl_ast_error']['total_usd'], 0.032, places=6)
            md = economics_fg2.render_markdown(summary)
            self.assertIn('### Pilot `F2-replan` Per-State Cost Calculation & Amortization Policy Comparison', md)

    def test_export_normalizes_paths_writes_provenance_and_blocks_raw_path_leak(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            fg2, fg1 = _build_synthetic_studies(tmp)
            # Plant absolute paths in plans, reports (including superseded r-full.md + r-full-v2.md), and ops-logs/chains.log
            write_json(fg2 / 'plans' / 'pc.specs.json', {
                'study_root': str(fg2),
                'fg1_ref': str(fg1 / 'banks' / 'd2-api'),
                'repo_path': r'E:\VS Code Projects\CSC2108Project\ar-fg2-run',
            })
            (fg2 / 'reports').mkdir(parents=True, exist_ok=True)
            (fg2 / 'reports' / 'r-full.md').write_text('OLD SUPERSEDED\n', encoding='utf-8')
            (fg2 / 'reports' / 'r-full-v2.md').write_text(f'Report under {fg2}\\runs\n', encoding='utf-8')
            (fg2 / 'ops-logs').mkdir(parents=True, exist_ok=True)
            (fg2 / 'ops-logs' / 'chains.log').write_text(
                '2026-12-02T13:35:19 chain1 start commit=41296b5cf9189abcd37165835cfce8d31ba4afaa\n',
                encoding='utf-8',
            )

            out_dir = tmp / 'export-out'
            manifest = export_fg2.export_all(fg2_study=fg2, fg1_study=fg1, out_dir=out_dir, scan_docs=False)
            files = manifest['files']
            self.assertIn('batch_provenance.json', files)
            self.assertIn('reports/r-full-v2.md', files)
            self.assertNotIn('reports/r-full.md', files)
            self.assertIn('export_policy', manifest)
            self.assertIn('included_derived_payloads', manifest)

            pc_spec_text = (out_dir / 'plans' / 'pc.specs.json').read_text(encoding='utf-8')
            self.assertIn('<STUDY>', pc_spec_text)
            self.assertIn('<FG1_STUDY>', pc_spec_text)
            self.assertIn('<REPO>', pc_spec_text)
            self.assertNotIn(str(fg2), pc_spec_text)
            self.assertNotIn(str(fg1), pc_spec_text)

            prov = json.loads((out_dir / 'batch_provenance.json').read_text(encoding='utf-8'))
            self.assertEqual(prov['schema'], 'csc2108-fg2-batch-provenance-v1')
            self.assertTrue(len(prov['batches']) >= 1)

            # Verify raw path leak detection fails _verify_exports
            leak_file = tmp / 'raw_path.json'
            leak_file.write_text(json.dumps({'path': str(fg2 / 'runs')}), encoding='utf-8')
            rules = export_fg2._build_path_rules(fg2_study=fg2, fg1_study=fg1)
            with self.assertRaises(RuntimeError):
                export_fg2._verify_exports([leak_file], tmp, scan_docs=False, path_rules=rules)


if __name__ == '__main__':
    unittest.main()
