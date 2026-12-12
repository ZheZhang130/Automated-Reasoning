"""Synthetic-fixture tests for fg.analyze_fg3 (no GPU, no API, no real study roots)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import tempfile
import unittest

from fg import analyze_fg3 as A

TASK = 'lcb-atcoder-abc999_x'


def _w(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding='utf-8')


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def make_run(batch_dir: Path, run_id: str, arm: str, *, seed=2120, state_id=None, replies=(), requests=None,
             attempts=(), submission='s-final', exit_status='submitted', hidden=None, extra=None, spec=None,
             trace=None, inject_at=None):
    d = batch_dir / run_id
    rec = {'run_id': run_id, 'task_id': TASK, 'arm': arm, 'seed': seed,
           'state_id': state_id or f'cen3:abc999_x@{seed}', 'exit_status': exit_status,
           'submission_sha256': _sha(submission), 'n_actions': 10, 'n_repairs': 1,
           'local_coding_seconds': 100.0, 'local_coding_seconds_net': 80.0, 'wall_seconds': 101.0,
           'plan_provenance': {'cost_usd': 0.003}, 'public_trace': trace or [], 'usage': {}}
    rec |= extra or {}
    _w(d / 'result.json', rec)
    agent = d / f'agent-{run_id}'
    _w(agent / 'ollama-responses.json', [{'message': {'content': r}} for r in replies])
    reqs = requests if requests is not None else [[{'role': 'user', 'content': 'task'}] + [
        {'role': 'assistant', 'content': r} for r in replies[:i]] for i in range(len(replies))]
    if requests is None and inject_at is not None:
        reqs = [m if i < inject_at else m[:inject_at + 1] + [{'role': 'user', 'content': '[G3 plan]'}] + m[inject_at + 1:]
                for i, m in enumerate(reqs)]
    _w(agent / 'ollama-requests.json', [{'messages': m} for m in reqs])
    (d / 'attempts.jsonl').write_text(''.join(json.dumps(a) + '\n' for a in attempts), encoding='utf-8')
    _w(d / 'spec.json', spec or {'run_id': run_id})
    (batch_dir / f'{run_id}.spec.json').write_text('{}', encoding='utf-8')
    (d / 'submission.py').write_bytes(submission.encode())
    if hidden is not None:
        status, passed = hidden
        _w(batch_dir / 'eval' / f'{run_id}.json', {'status': status, 'passed': passed, 'total': 10, 'run_id': run_id,
                                                   'task_id': TASK, 'suite': 'hidden',
                                                   'submission_sha256': _sha(submission)})
    return d


def fail_attempt(action, code):
    return {'action': action, 'source_sha256': _sha(code),
            'result': {'suite': 'public', 'status': 'candidate_failure', 'code_sha256': _sha(code),
                       'first_failure': {'verdict': 'WA'}}}


def pass_attempt(action, code):
    return {'action': action, 'source_sha256': _sha(code),
            'result': {'suite': 'public', 'status': 'pass', 'code_sha256': _sha(code)}}


def g3_record(*, delivered=True, abstained=False, trig_sha=None, decision='REVISE', call_index=3, error=None,
              request_id='req_g1', trigger_action=4):
    iv = {'index': 1, 'trigger_candidate_sha256': trig_sha, 'last_judged_sha256': trig_sha,
          'frontier_requested': True, 'cache_hit': False, 'new_spend_usd': 0.01, 'delivered': delivered,
          'decision': decision, 'response': {'request_id': request_id, 'cost_usd': 0.01, 'provider': 'openai-api'}}
    return {'g': {'version': 'g3-v1', 'arm': 'G3-replan', 'mode': 'replan', 'trigger_policy': 'strict',
                  'draw_index': 1, 'trigger_observed': True, 'trigger_reason': 'first_qualifying_failure',
                  'trigger_action': trigger_action, 'repairs_used_at_trigger': 0, 'trigger_candidate_sha256': trig_sha,
                  'trigger_model_call_index': call_index, 'trigger_model_call_indices': [call_index],
                  'frontier_requested': True, 'delivered': delivered, 'abstained': abstained,
                  'abstention_reason': 'keep_no_defect' if abstained else None, 'decision': decision,
                  'defect_class': 'ALGORITHM' if not abstained else 'NO_DEFECT', 'error_category': error,
                  'cache_hits': 0, 'fresh_requests': 1, 'new_spend_usd': 0.01, 'replayed_historical_cost_usd': 0.0,
                  'frontier_wait_seconds': 12.0, 'interventions': [iv], 'delivered_count': int(delivered),
                  'message_sha256': _sha('[G3 plan]') if delivered else None},
            'frontier_wait_seconds': 12.0}


def make_study(tmp_path):
    s3, s2, s1 = tmp_path / 'fg3', tmp_path / 'fg2', tmp_path / 'fg1'
    for s in (s2, s1):
        (s / 'runs').mkdir(parents=True)
    c_replies = ['r0', 'r1', 'r2', 'r3', 'r4', 'r5']
    c_att = [fail_attempt(4, 'bad1'), fail_attempt(6, 'bad2'), pass_attempt(8, 'final')]
    make_run(s3 / 'runs' / 'cen3', 'cen3-abc999_x-C-s2120', 'C', replies=c_replies, attempts=c_att,
             submission='final', hidden=('candidate_failure', 6))
    # a C-pass state with a public pass first (safety / PPHF-free) on seed 2121
    make_run(s3 / 'runs' / 'cen3', 'cen3-abc999_x-C-s2121', 'C', seed=2121, replies=c_replies,
             attempts=[pass_attempt(5, 'okcode')], submission='okcode', hidden=('pass', 10))
    ledger = {'max_requests': 550, 'max_usd': 45.0, 'requests': [
        {'kind': 'g3-replan', 'purpose': 'fg3-g3t-G3-replan', 'task_id': TASK, 'arm': 'G3-replan', 'seed': 2120,
         'draw_index': 1, 'state': 'completed', 'request_id': 'req_g1', 'cost_usd_standard': 0.01,
         'usage': {'prompt_tokens': 1000, 'completion_tokens': 500}},
        {'kind': 'g3-replan', 'purpose': 'fg3-g3t-G3-replan', 'task_id': TASK, 'arm': 'G3-replan', 'seed': 2120,
         'draw_index': 2, 'state': 'failed', 'bound_usd_conservative': 0.4},
        {'kind': 'f3-spec', 'task_id': TASK, 'state': 'completed', 'request_id': 'req_s1', 'cost_usd_standard': 0.013,
         'usage': {'prompt_tokens': 1000, 'completion_tokens': 1100}},
        {'kind': 'F3-review-v1', 'task_id': TASK, 'messages_sha256': 'm' * 64, 'state': 'completed',
         'request_id': 'req_f1', 'cost_usd_standard': 0.02, 'usage': {'prompt_tokens': 2000, 'completion_tokens': 300}},
    ]}
    _w(s3 / 'api-ledger-fg3.json', ledger)
    return {'s3': s3, 's2': s2, 's1': s1, 'c_replies': c_replies}


def _collect(study, *batches):
    rows, inv, led = A.collect(list(batches), fg3_study=study['s3'], fg2_study=study['s2'], fg1_study=study['s1'])
    return {r['run_id']: r for r in rows}, inv, led



def close(a, b, tol=1e-9):
    return abs(float(a) - float(b)) < tol


class AnalyzeFG3Test(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        self.study = make_study(self.tmp)

    def tearDown(self):
        self._td.cleanup()

    def test_g3_triggered_pairing_and_rescue(self):
        study, tmp_path = self.study, self.tmp
        b = study['s3'] / 'runs' / 'g3t'
        replies = study['c_replies'][:3] + ['new3', 'new4']
        spec = {'role': 'C-fail', 'g3': {'provider': {'purpose': 'fg3-g3t-G3-replan'}}}
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=replies, attempts=[], submission='fixed',
                 hidden=('pass', 10), extra=g3_record(trig_sha=_sha('bad1')), spec=spec, inject_at=3)
        rows, inv, _ = _collect(study, 'g3t')
        r = rows['g3t-abc999_x-G3-replan-s2120']
        assert r['c_run'] == 'cen3-abc999_x-C-s2120' and r['c_source'] == 'fg3:cen3'
        assert r['pairing_mode'] == 'triggered' and r['prefix_ok'] and r['request_prefix_ok']
        assert r['trigger_equals_c'] and r['judged_equals_trigger'] and r['pairing_ok']
        assert r['outcome_vs_c'] == 'rescue' and r['partial_delta'] == 4
        assert r['c_role'] == 'PPHF' or r['c_role'] == 'C-fail'
        assert r['review_status'] == 'delivered' and r['decision'] == 'REVISE'
        assert r['actions_after_trigger'] == 6
        assert r['ledger_requests'] == 1 and close(r['ledger_std_usd'], 0.01)
        assert close(r['cold_usd'], 0.013)
        assert r['flags'] == [] and r['trigger_request_index'] == 3


    def test_g3_trigger_hash_mismatch_and_prefix_divergence_flagged(self):
        study, tmp_path = self.study, self.tmp
        b = study['s3'] / 'runs' / 'g3t'
        replies = ['r0', 'XX', 'r2', 'n3']
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=replies, submission='fixed',
                 hidden=('pass', 10), extra=g3_record(trig_sha=_sha('other')))
        r = _collect(study, 'g3t')[0]['g3t-abc999_x-G3-replan-s2120']
        assert r['pairing_ok'] is False
        assert any(f.startswith('reply_prefix_diverges') for f in r['flags'])
        assert 'trigger_hash!=C_candidate' in r['flags']
        assert 'request_prefix_bytes_differ' in r['flags']


    def test_g3_keep_must_equal_c(self):
        study, tmp_path = self.study, self.tmp
        b = study['s3'] / 'runs' / 'g3t'
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=study['c_replies'], submission='final',
                 hidden=('candidate_failure', 6), extra=g3_record(delivered=False, abstained=True, decision='KEEP',
                                                                  trig_sha=_sha('bad1')))
        r = _collect(study, 'g3t')[0]['g3t-abc999_x-G3-replan-s2120']
        assert r['review_status'] == 'keep_abstained' and r['pairing_mode'] == 'not_delivered'
        assert r['nondelivered_identical'] and r['pairing_ok'] and r['outcome_vs_c'] == 'both_fail'
        # a KEEP run that differs from C is flagged
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=study['c_replies'][:5] + ['zz'],
                 submission='other', hidden=('pass', 10),
                 extra=g3_record(delivered=False, abstained=True, decision='KEEP', trig_sha=_sha('bad1')))
        r = _collect(study, 'g3t')[0]['g3t-abc999_x-G3-replan-s2120']
        assert r['pairing_ok'] is False and any(f.startswith('nondelivered_differs_from_C') for f in r['flags'])


    def test_f3_delivered_and_alerts(self):
        study, tmp_path = self.study, self.tmp
        b = study['s3'] / 'runs' / 'f3t'
        msg = '[F3 review] fix it'
        c_replies = study['c_replies']
        replies = c_replies[:3] + ['f3', 'f4']
        reqs = [[{'role': 'user', 'content': 'task'}] + [{'role': 'assistant', 'content': x} for x in replies[:i]]
                for i in range(3)]
        reqs += [reqs[-1] + [{'role': 'assistant', 'content': 'r2'}, {'role': 'user', 'content': msg}],
                 reqs[-1] + [{'role': 'user', 'content': msg}, {'role': 'assistant', 'content': 'f3'}]]
        f3 = {'version': 'f3-v1', 'mode': 'verify', 'gate_label': 'VERIFIED_PROPERTY_VIOLATION', 'triggered': True,
              'trigger_source': 'gate:VERIFIED_PROPERTY_VIOLATION', 'candidate_sha256': _sha('final'),
              'judged_sha256': _sha('final'), 'frontier_requested': True, 'fresh_requests': 1, 'cache_hits': 0,
              'verdict': 'REPAIR', 'abstained': False, 'delivered': True, 'messages_sha256': 'm' * 64,
              'message_sha256': A.hashlib.sha256(msg.encode()).hexdigest(), 'cost_usd': 0.02,
              'gate': {'label': 'VERIFIED_PROPERTY_VIOLATION', 'witness': {'kind': 'property'}},
              'spec_telemetry': {'status': 'reused', 'admitted_properties': ['p1', 'p2'], 'quarantined_properties': ['p3'],
                                 'reference_status': 'admitted', 'usage': [{'request_id': 'req_s1'}]},
              'observations': [{'action': 8, 'status': 'pass', 'candidate_sha256': _sha('final')}],
              'rechecks': [{'candidate_sha256': 'x', 'label': 'PASS'}], 'rollback': {'applies': True, 'rolled_back': False}}
        # trajectory with the delivered message after 3 assistant turns
        traj = [{'role': 'user', 'content': 'task'}] + [{'role': 'assistant', 'content': x} for x in c_replies[:3]] + [
            {'role': 'user', 'content': msg}]
        d = make_run(b, 'f3t-abc999_x-F3-verify-s2120', 'F3-verify', replies=replies, requests=reqs, submission='fixed',
                     hidden=('pass', 10), extra={'f3': f3, 'usage': {'guidance': [{'request_id': 'req_f1'}]}})
        _w(d / 'agent-x' / 'trajectory.json', {'messages': traj})
        rows, _, led = _collect(study, 'f3t')
        r = rows['f3t-abc999_x-F3-verify-s2120']
        assert r['trigger_model_call_index'] == 3
        assert r['trigger_equals_c'] and r['prefix_ok'] and r['pairing_ok'], r['flags']
        assert r['gate_fired'] and r['spec_admitted'] == 2 and r['spec_quarantined'] == 1
        assert r['ledger_requests'] == 1 and close(r['spec_cold_usd'], 0.013)
        assert close(r['cold_usd'], 0.003 + 0.013 + 0.02)
        alerts = A.f3_alerts(list(rows.values()))['F3-verify']
        assert alerts['alerts_states'] == 1 and alerts['pphf_detected'] == 1 and alerts['converted_among_firings'] == 1


    def test_keep_timestamp_leak_is_note_not_flag(self):
        study = self.study
        b = study['s3'] / 'runs' / 'g3t'
        c_replies = study['c_replies']
        base = [[{'role': 'user', 'content': 'task'}] + [{'role': 'assistant', 'content': x} for x in c_replies[:i]]
                for i in range(len(c_replies))]
        # C's request 4 gets an `ls -la` observation dated Dec  2; the re-run sees Dec  9 and replies differently
        c_dir = study['s3'] / 'runs' / 'cen3' / 'cen3-abc999_x-C-s2120'
        c_reqs = [m if i < 4 else m + [{'role': 'user', 'content': '-rw 308 Dec  2 03:53 check.py'}]
                  for i, m in enumerate(base)]
        _w(next(c_dir.glob('agent-*')) / 'ollama-requests.json', [{'messages': m} for m in c_reqs])
        reqs = [m if i < 4 else m + [{'role': 'user', 'content': '-rw 308 Dec  9 04:00 check.py'}]
                for i, m in enumerate(base)]
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=c_replies[:4] + ['other', 'r5'],
                 requests=reqs, submission='final', hidden=('candidate_failure', 6),
                 extra=g3_record(delivered=False, abstained=True, decision='KEEP', trig_sha=_sha('bad1')))
        r = _collect(study, 'g3t')[0]['g3t-abc999_x-G3-replan-s2120']
        assert r['nondelivered_identical'] == 'timestamp_leak' and r['pairing_ok'] is True
        assert r['flags'] == [] and r['notes'] == ['env_timestamp_leak_at_request_4']
        # a genuine content difference stays a flag
        reqs[4] = reqs[4][:-1] + [{'role': 'user', 'content': '-rw 999 Dec  9 04:00 other.py'}]
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=c_replies[:4] + ['other', 'r5'],
                 requests=reqs, submission='final', hidden=('candidate_failure', 6),
                 extra=g3_record(delivered=False, abstained=True, decision='KEEP', trig_sha=_sha('bad1')))
        r = _collect(study, 'g3t')[0]['g3t-abc999_x-G3-replan-s2120']
        assert r['pairing_ok'] is False and any(f.startswith('nondelivered_differs_from_C') for f in r['flags'])

    def test_inventory_pending_and_awaiting(self):
        study, tmp_path = self.study, self.tmp
        b = study['s3'] / 'runs' / 'g3t'
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=study['c_replies'], submission='final',
                 extra=g3_record(delivered=False, abstained=True, decision='KEEP', trig_sha=_sha('bad1')))
        (b / 'g3t-abc999_x-G3-replan-s2121.spec.json').write_text('{}', encoding='utf-8')
        rows, inv, _ = _collect(study, 'g3t')
        assert inv['g3t']['pending'] == ['g3t-abc999_x-G3-replan-s2121']
        assert inv['g3t']['awaiting_eval'] == ['g3t-abc999_x-G3-replan-s2120']
        assert rows['g3t-abc999_x-G3-replan-s2120']['outcome_vs_c'] == 'unevaluated'


    def test_draws_and_report_render(self):
        study, tmp_path = self.study, self.tmp
        b = study['s3'] / 'runs' / 'g3x'
        for d, (hid, sub) in {2: (('pass', 10), 'fixed'), 3: (('candidate_failure', 6), 'final')}.items():
            rec = g3_record(trig_sha=_sha('bad1'))
            rec['g']['draw_index'] = d
            make_run(b, f'g3x-abc999_x-G3-replan-s2120-d{d}', 'G3-replan', replies=study['c_replies'][:3] + ['n'],
                     submission=sub, hidden=hid, extra=rec, inject_at=3)
        rows, inv, led = A.collect(['g3x'], fg3_study=study['s3'], fg2_study=study['s2'], fg1_study=study['s1'])
        summ = A.summarize(rows, inv, led, fg2_ref={})
        dr = summ['draws']['G3-replan']
        assert dr['draws'] == [2, 3] and dr['pooled']['rescues'] == 1
        md = A.render_markdown(rows, summ, fg2_ref={}, title='t')
        assert 'Repeated draws' in md and 'FG2 v1' in md
        out = tmp_path / 'r.md'
        assert A.main(['g3x', '--fg3-study', str(study['s3']), '--fg2-study', str(study['s2']), '--fg1-study',
                       str(study['s1']), '--out', str(out), '--json', str(tmp_path / 'r.json')]) == 0
        assert out.is_file()


    def test_eval_must_bind_to_run_and_submission(self):
        """Audit #3: a verdict counts only for this run's exact submission bytes, hidden suite, and never infra."""
        b = self.study['s3'] / 'runs' / 'g3t'
        rid = 'g3t-abc999_x-G3-replan-s2120'
        d = make_run(b, rid, 'G3-replan', replies=self.study['c_replies'], submission='final',
                     hidden=('candidate_failure', 6),
                     extra=g3_record(delivered=False, abstained=True, decision='KEEP', trig_sha=_sha('bad1')))
        ev = b / 'eval' / f'{rid}.json'
        good = json.loads(ev.read_text(encoding='utf-8'))
        r = _collect(self.study, 'g3t')[0][rid]
        assert r['evaluated'] and r['flags'] == [] and r['pairing_ok'] is True
        cases = [(good | {'submission_sha256': _sha('other')}, b'final', 'eval_unbound:submission_digest'),
                 (good, b'tampered after scoring', 'eval_unbound:submission_file'),
                 (good | {'status': 'infrastructure_error'}, b'final', 'eval_unbound:infrastructure_error'),
                 (good | {'suite': 'public'}, b'final', 'eval_unbound:suite'),
                 (good | {'run_id': 'someone-else'}, b'final', 'eval_unbound:run_or_task'),
                 (good | {'code_sha256': _sha('x')}, b'final', 'eval_unbound:submission_file')]
        for verdict, sub_bytes, flag in cases:
            _w(ev, verdict)
            (d / 'submission.py').write_bytes(sub_bytes)
            r = _collect(self.study, 'g3t')[0][rid]
            assert not r['evaluated'] and r['hidden'] is None and r['outcome_vs_c'] == 'unevaluated', flag
            assert flag in r['flags'], (flag, r['flags'])

    def test_triggered_missing_evidence_is_integrity_failure(self):
        """Audit #3: missing request logs or judged-hash evidence on a triggered run fails pairing (never a pass)."""
        b = self.study['s3'] / 'runs' / 'g3t'
        rid = 'g3t-abc999_x-G3-replan-s2120'
        replies = self.study['c_replies'][:3] + ['new3', 'new4']
        d = make_run(b, rid, 'G3-replan', replies=replies, submission='fixed', hidden=('pass', 10),
                     extra=g3_record(trig_sha=_sha('bad1')), inject_at=3)
        (next(d.glob('agent-*')) / 'ollama-requests.json').unlink()
        r = _collect(self.study, 'g3t')[0][rid]
        assert r['pairing_ok'] is False and r['prefix_ok'] is False and 'request_log_missing' in r['flags']
        rec = g3_record(trig_sha=_sha('bad1'))
        rec['g']['interventions'][0]['last_judged_sha256'] = None
        make_run(b, rid, 'G3-replan', replies=replies, submission='fixed', hidden=('pass', 10), extra=rec, inject_at=3)
        r = _collect(self.study, 'g3t')[0][rid]
        assert r['judged_equals_trigger'] is None and r['pairing_ok'] is False
        assert 'trigger_or_judged_hash_missing' in r['flags']
        # a triggered KEEP (not delivered) without a trigger hash is an integrity failure too
        rec = g3_record(delivered=False, abstained=True, decision='KEEP', trig_sha=None)
        make_run(b, rid, 'G3-replan', replies=self.study['c_replies'], submission='final',
                 hidden=('candidate_failure', 6), extra=rec)
        r = _collect(self.study, 'g3t')[0][rid]
        assert r['pairing_ok'] is False and 'trigger_or_judged_hash_missing' in r['flags']

    def test_gross_latency_is_outer_wall_time(self):
        """Audit #5: gross = runner wall_seconds (includes post-run rollback judging), not local coding time."""
        assert A.gross_seconds({'wall_seconds': 130.5, 'local_coding_seconds': 100.0}) == 130.5
        assert A.gross_seconds({'raw_exit_status': 'OuterTimeout', 'outer_timeout_seconds': 1000}) == 1000.0
        assert A.gross_seconds({'local_coding_seconds': 99.0}) == 99.0
        b = self.study['s3'] / 'runs' / 'g3t'
        make_run(b, 'g3t-abc999_x-G3-replan-s2120', 'G3-replan', replies=self.study['c_replies'], submission='final',
                 hidden=('candidate_failure', 6),
                 extra=g3_record(delivered=False, abstained=True, decision='KEEP', trig_sha=_sha('bad1')))
        r = _collect(self.study, 'g3t')[0]['g3t-abc999_x-G3-replan-s2120']
        assert r['gross_s'] == 101.0 and r['net_s'] == 80.0

    def test_ledger_refusal_is_distinct_not_abstention(self):
        """Audit #2: budget exhaustion is flagged and counted as infra, not as an ordinary non-delivery."""
        b = self.study['s3'] / 'runs' / 'g3t'
        rid = 'g3t-abc999_x-G3-replan-s2120'
        make_run(b, rid, 'G3-replan', replies=self.study['c_replies'], submission='final',
                 hidden=('candidate_failure', 6),
                 extra=g3_record(delivered=False, decision=None, error='budget_exhausted', trig_sha=_sha('bad1')))
        r = _collect(self.study, 'g3t')[0][rid]
        assert r['ledger_refused'] == 'g: budget_exhausted' and r['infra'] and 'ledger_refused' in r['flags']

    def test_state_source_and_p95(self):
        assert A.state_source('cen3:abc@1') == 'fg3:cen3'
        assert A.state_source('pg:abc@1') == 'fg2:pc'
        assert A.state_source('g2a:abc@1') == 'fg1'
        assert A._p95([1, 2, 3, 4, 100]) == 100
        assert A._median([1, None, 3]) == 2


if __name__ == '__main__':
    unittest.main()
