"""Offline unit tests for Condition G2 (fg.g2_replan), stronger-planning controls C2 (fg.c2_plans),
spec builder (fg.plan_g2), and minimal runner integration (fg.runner_fg).

Zero paid API calls, zero GPU inference, zero Docker required.
"""
import json
import tempfile
import time
import unittest
from pathlib import Path

from guided_agent import guidance
from guided_agent.common import sha256_bytes, sha256_text, write_json

from fg import c2_plans, g2_replan, ledger_fg, plan_g2, runner_fg

GOOD_G2_REPLAN = """## Diagnosis
Case 01 fails with WA (expected `Aoki`, got `Takahashi`). Lines L012-L014 contain a leftover isolated-vertex rescan
loop that double-counts singletons; the program partially followed the original plan. Confidence: high.

## Defect class
IMPLEMENTATION

## Decision
RETAIN

## Plan to implement now
1. Read N, M and build the undirected adjacency list for 1..N.
2. BFS each unvisited vertex to two-color the component and compute its size and color counts (c0, c1).
3. (FIX) DELETE the post-BFS rescan loop at L012-L014; instead count singletons (size == 1) and non-singleton odd components (size > 1 and size odd) directly inside the BFS loop.
4. (FIX) Accumulate even-component parity as d ^= (c0 * c1) % 2, then XOR with M % 2 once after all components.
5. Apply the case split on N % 2, k, t, and d to print Aoki or Takahashi.

## Check
Case 01 (4 3 with path 1-2-3-4) must print Aoki; a single isolated edge (2 1, edge 1-2) must print Takahashi. Target complexity: O(N + M).
"""

GOOD_G2_REVISE = """## Diagnosis
Case 01 fails with WA (expected 4, got 2). The original plan omitted the p == 2 diagonal correction formula, so lines
L005-L006 applied the odd-prime formula to p == 2. Confidence: high.

## Defect class
INCOMPLETE_GUIDANCE

## Decision
REVISE

## Plan to implement now
1. Read N and prime p, and the N by N matrix A.
2. (FIX) Compute the sum over all completions: for odd prime p, add (p - 1) on diagonal entries; for p == 2, add A[i][i] on diagonal entries instead.
3. Print the resulting matrix modulo p row by row.

## Check
Case 01 with p = 2 must match expected output; check N = 1, p = 2, A = [[1]] gives 1. Target complexity: O(N^3).
"""

GOOD_G2_DIAGNOSIS = """## Observed failure
Case 01 fails with RE (TypeError: list indices must be integers or slices, not NoneType) on the first sample.

## Defect class
IMPLEMENTATION

## Likely cause
Line L019 unpacks `c` as None for completed states and line L024 indexes `adj[a][c]` directly. The program followed the
plan's BFS outline but conflated completed and pending state tuples. Confidence: high.

## Repair direction
Separate completed state handling (u, v) from pending state handling (a, v, label). In the completed branch, iterate
over incoming edges `(a, edge_ch)` to `u` using a distinct loop variable `edge_ch` and push pending `(a, v, edge_ch)`.

## Verification target
Rerun public tests (both samples should pass) and check a 2-vertex single edge 1->2 labeled `a` gives distance 1.
"""

GOOD_C2_PLAN = """## Key observations
- Every reachable state is bipartite, so terminal positions are complete bipartite graphs.
- Component capacity parity and odd-component counts determine the winner in O(1) after traversal.

## Plan to implement now
1. Read N, M and build adjacency lists for vertices 1..N.
2. If N is odd, print Aoki if M is odd else Takahashi and stop.
3. Traverse every component with iterative BFS, tracking color class sizes c0 and c1.
4. Count odd-sized components (2*k total) and non-singleton odd components (t), and XOR `(c0 * c1) % 2` into parity d for even-sized components.
5. Set d ^= (M % 2) and evaluate the k == 0, t == 0, t in (1, 2), and t >= 3 branches to print Aoki or Takahashi.

## Check
Sample 1 (4 3 path) has one even component of size 4 with c0=2, c1=2 so d = (4 - 3) % 2 = 1 -> Aoki. Complexity: O(N + M) time and space.
"""


class FakeBudget:
    def __init__(self, actions=0, action_limit=20, repairs=0, repair_limit=3):
        self.actions = actions
        self.action_limit = action_limit
        self.repairs = repairs
        self.repair_limit = repair_limit


class FakeEnv:
    def __init__(self, budget, source=b'print(1)\n', deadline=None):
        self.budget = budget
        self.source = source
        self.deadline = (time.monotonic() + 300.0) if deadline is None else deadline
        self.evidence = []

    def snapshot(self):
        return self.source


class FakeAgent:
    def __init__(self, env, messages=None):
        self.env = env
        self.messages = list(messages or [{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'task'}])
        self._start_time = time.time()

    def add_messages(self, *msgs):
        self.messages.extend(msgs)
        return list(msgs)


def make_result(status='candidate_failure', verdict='WA', source=b'print(0)\n', passed=0, total=2,
                inp='1 2\n', exp='3\n', act='0\n', stderr='', time_s=0.04):
    first = {'name': '01', 'verdict': verdict}
    if verdict == 'WA':
        first.update(input=inp, expected=exp, actual=act, stderr_tail=stderr)
    elif verdict in ('RE', 'CE'):
        first.update(input=inp, stderr_tail=stderr or 'Traceback...\nZeroDivisionError: division by zero')
    elif verdict == 'TLE':
        first.update(input=inp, stderr_tail='')
    report = f'PUBLIC TESTS: {passed}/{total} passed\nFirst failure: case 01: {verdict}\n--- input ---\n{inp}'
    if verdict == 'WA':
        report += f'\n--- expected ---\n{exp}\n--- actual ---\n{act}'
    if stderr:
        report += f'\n--- stderr (last lines) ---\n{stderr}'
    return {
        'status': status,
        'suite': 'public',
        'task_id': 'lcb-atcoder-test',
        'passed': passed,
        'total': total,
        'code_sha256': sha256_bytes(source),
        'tests_sha256': 't' * 64,
        'time_limit_s': 6.0,
        'cases': [{'name': '01', 'verdict': verdict if status != 'pass' else 'AC', 'time_s': time_s,
                   'exit_code': 1 if verdict == 'RE' else 0}],
        'first_failure': None if status == 'pass' else first,
        'report': 'PUBLIC TESTS: 2/2 passed' if status == 'pass' else report,
    }


def make_fake_transport(reply_text, finish_reason='stop'):
    calls = []

    def transport(body, timeout):
        calls.append(body)
        payload = {
            'id': 'cmpl-test',
            'model': 'gpt-6.2-sol-test',
            'choices': [{'message': {'content': reply_text}, 'finish_reason': finish_reason}],
            'usage': {'prompt_tokens': 500, 'completion_tokens': 250},
        }
        return payload, 'req-test-123', 200

    return transport, calls


class TestG2Replan(unittest.TestCase):
    def test_prompt_and_delivery_hashes_and_shared_procedure_tail(self):
        ph = g2_replan.prompt_sha256()
        self.assertEqual(set(ph.keys()), {'G2-replan-v1', 'G2-refresh-v1', 'G2-diagnosis-v1'})
        for h in ph.values():
            self.assertEqual(len(h), 64)
        dh = g2_replan.delivery_sha256()
        self.assertEqual(set(dh.keys()), {'replan', 'refresh', 'diagnosis', 'sham'})
        for mode, tmpl in g2_replan.DELIVERY.items():
            self.assertIn(g2_replan.PROCEDURE_TAIL_V2, tmpl, mode)

    def test_structured_failure_extraction_and_clipping(self):
        big_in = 'x' * 3000
        big_err = 'line\n' * 600 + 'ValueError: boom'
        res = make_result(verdict='WA', inp=big_in, exp='ok', act='bad', stderr=big_err)
        sf = g2_replan.extract_structured_failure(res)
        self.assertEqual(sf['case_name'], '01')
        self.assertEqual(sf['verdict'], 'WA')
        self.assertTrue(sf['clipped'])
        self.assertLess(len(sf['input']), len(big_in))
        self.assertTrue(sf['stderr'].endswith('ValueError: boom'))  # tail preserved

        # Fallback parsing from raw report when first_failure omits I/O fields
        raw_only = {
            'status': 'candidate_failure', 'passed': 0, 'total': 1,
            'first_failure': {'name': '01', 'verdict': 'WA'},
            'report': 'PUBLIC TESTS: 0/1 passed\n--- input ---\n5\n--- expected ---\n10\n--- actual ---\n9\n',
        }
        sf2 = g2_replan.extract_structured_failure(raw_only)
        self.assertEqual(sf2['input'], '5')
        self.assertEqual(sf2['expected'], '10')
        self.assertEqual(sf2['actual'], '9')

    def test_packet_line_numbers_telemetry_and_refresh_isolation(self):
        # Comment-bloated program (50 comments, 3 code lines)
        bloated = ('# derivation essay\n' * 50 + 'x = int(input())\nprint(x)\n').encode('utf-8')
        res = make_result(source=bloated)
        budget = {'actions_used': 2, 'action_limit': 20, 'repairs_used': 0, 'repair_limit': 3, 'seconds_left': 500}
        pkt = g2_replan.build_packet(
            mode='replan', statement='Read x, print x+1', plan_text='1. Add 1.', task_id='lcb-atcoder-test',
            source=bloated, result=res, budget_state=budget,
            attempts_history=[{'action': 2, 'sha256_short': 'deadbeef', 'status': 'candidate_failure',
                               'verdict': 'WA', 'passed': 0, 'total': 2, 'identical_to_prev': False}],
            telemetry={'length_stops': 2, 'format_errors': 2, 'approx_prompt_tokens': 12000},
        )
        self.assertIn('L001: # derivation essay', pkt['user_message'])
        self.assertIn('HIGH COMMENT BLOAT', pkt['user_message'])
        self.assertIn('prior 4096-token length-stop truncations: 2', pkt['user_message'])
        self.assertIn('HIGH CONTEXT PRESSURE', pkt['user_message'])
        self.assertIn('FAILING PUBLIC INPUT', pkt['user_message'])
        self.assertIn('ATTEMPT HISTORY IN THIS SESSION', pkt['user_message'])
        self.assertTrue(pkt['telemetry_summary']['high_comment_bloat'])

        # Refresh packet MUST NOT leak candidate, report, or attempt history
        ref_pkt = g2_replan.build_packet(
            mode='refresh', statement='Read x, print x+1', plan_text='1. Add 1.', task_id='lcb-atcoder-test',
            source=bloated, result=res, budget_state=budget,
            attempts_history=[{'action': 2, 'sha256_short': 'deadbeef'}],
        )
        self.assertNotIn('derivation essay', ref_pkt['user_message'])
        self.assertNotIn('FAILING PUBLIC INPUT', ref_pkt['user_message'])
        self.assertNotIn('deadbeef', ref_pkt['user_message'])
        self.assertNotIn('candidate_sha256', ref_pkt)

    def test_validation_parsing_and_rendering(self):
        self.assertEqual(g2_replan.validate('G2-replan-v1', GOOD_G2_REPLAN), [])
        self.assertEqual(g2_replan.validate('G2-refresh-v1', GOOD_G2_REVISE), [])
        self.assertEqual(g2_replan.validate('G2-diagnosis-v1', GOOD_G2_DIAGNOSIS), [])

        self.assertEqual(g2_replan.parse_defect_class(GOOD_G2_REPLAN, 'G2-replan-v1'), 'IMPLEMENTATION')
        self.assertEqual(g2_replan.parse_decision(GOOD_G2_REPLAN), 'RETAIN')
        self.assertEqual(g2_replan.parse_defect_class(GOOD_G2_REVISE, 'G2-refresh-v1'), 'INCOMPLETE_GUIDANCE')
        self.assertEqual(g2_replan.parse_decision(GOOD_G2_REVISE), 'REVISE')

        rendered = g2_replan.render_body('G2-replan-v1', GOOD_G2_REPLAN)
        self.assertIn('Decision: RETAIN (defect: IMPLEMENTATION).', rendered)
        self.assertNotIn('Your overall approach is right', rendered)
        self.assertNotIn('## Decision', rendered)
        self.assertNotIn('## Defect class', rendered)

        rendered_diag = g2_replan.render_body('G2-diagnosis-v1', GOOD_G2_DIAGNOSIS)
        self.assertTrue(rendered_diag.startswith('Defect classification: IMPLEMENTATION.'))

        # Rejection cases
        bad_code = GOOD_G2_REPLAN + '\n```python\nprint(1)\n```\n'
        self.assertTrue(any('fenced code block' in p for p in g2_replan.validate('G2-replan-v1', bad_code)))
        bad_shell = GOOD_G2_REPLAN + '\ncat > /workspace/solution.py <<\'PY\'\nprint(1)\nPY\n'
        self.assertTrue(any('code-like' in p for p in g2_replan.validate('G2-replan-v1', bad_shell)))
        bad_def = GOOD_G2_REPLAN + '\ndef solve():\n    return 1\n'
        self.assertTrue(any('multi-line function' in p for p in g2_replan.validate('G2-replan-v1', bad_def)))
        bad_defect = GOOD_G2_REPLAN.replace('IMPLEMENTATION', 'UNKNOWN_THING')
        self.assertTrue(any('defect class' in p for p in g2_replan.validate('G2-replan-v1', bad_defect)))
        bad_long = GOOD_G2_REPLAN + (' word' * 900)
        self.assertTrue(any('too long' in p for p in g2_replan.validate('G2-replan-v1', bad_long)))

    def test_prompts_are_task_generic(self):
        import re
        task_id_re = re.compile(r'\b(?:abc|arc|agc)\d{3}_[a-z]\b|lcb-atcoder', re.I)
        for name, text in list(g2_replan.PROMPTS.items()) + list(g2_replan.DELIVERY.items()) + list(c2_plans.PROMPTS.items()):
            self.assertIsNone(task_id_re.search(text), f'task-specific ID found in {name}')

    def test_cached_provider_binding_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td) / 'cache'
            inner = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN, model='gpt-6.2-sol', cost_usd=0.015)
            cp = g2_replan.CachedProvider2(inner, cache_dir)
            src = b'print(0)\n'
            res = make_result(source=src, time_s=0.04)
            budget = {'actions_used': 2, 'action_limit': 20, 'repairs_used': 0, 'repair_limit': 3, 'seconds_left': 500}
            tel = {'length_stops': 0, 'format_errors': 0, 'approx_prompt_tokens': 3000}
            pkt1 = g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                          source=src, result=res, budget_state=budget, telemetry=tel)
            pkt1_same = g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                               source=src, result=res, budget_state=budget, telemetry=tel)
            # Identical model-visible content produces byte-identical messages and hits cache
            self.assertEqual(pkt1['user_message'], pkt1_same['user_message'])
            self.assertEqual(pkt1['messages_sha256'], pkt1_same['messages_sha256'])
            out1 = cp('G2-replan-v1', pkt1, Path(td) / 'ev1')
            out2 = cp('G2-replan-v1', pkt1_same, Path(td) / 'ev2')
            self.assertEqual(inner.calls, 1)
            self.assertFalse(out1['cache_hit'])
            self.assertTrue(out1['fresh_request'])
            self.assertAlmostEqual(out1['new_spend_usd'], 0.015)
            self.assertIsNone(out1['original_cost_usd'])
            self.assertTrue(out2['provider'].startswith('replay:'))
            self.assertTrue(out2['cache_hit'])
            self.assertFalse(out2['fresh_request'])
            self.assertEqual(out2['cost_usd'], 0.0)
            self.assertEqual(out2['new_spend_usd'], 0.0)
            self.assertAlmostEqual(out2['original_cost_usd'], 0.015)
            self.assertEqual(len(out2['replayed_response_sha256']), 64)

            # ANY model-visible difference MUST miss cache (seconds_left, telemetry, repair_limit, structured fields, model)
            cp_ro = g2_replan.CachedProvider2(inner, cache_dir, allow_new=False)
            variants = [
                g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                       source=src, result=res, budget_state=budget | {'seconds_left': 100}, telemetry=tel),
                g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                       source=src, result=res, budget_state=budget | {'repair_limit': 5}, telemetry=tel),
                g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                       source=src, result=res, budget_state=budget,
                                       telemetry=tel | {'length_stops': 1}),
                g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                       source=src, result=res, budget_state=budget,
                                       telemetry=tel | {'approx_prompt_tokens': 12000}),
                g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                       source=src, result=make_result(source=src, time_s=1.25),
                                       budget_state=budget, telemetry=tel),
                g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                       source=b'print(99)\n', result=make_result(source=b'print(99)\n'),
                                       budget_state=budget, telemetry=tel),
            ]
            for idx, v_pkt in enumerate(variants):
                with self.assertRaises(g2_replan.G2Failure, msg=f'variant {idx} should miss cache') as ctx:
                    cp_ro('G2-replan-v1', v_pkt, Path(td) / f'ev_miss_{idx}')
                self.assertEqual(ctx.exception.category, 'artifact_missing')

            # Different resolved model in provider config MUST miss cache
            other_model_cp = g2_replan.CachedProvider2(
                g2_replan.FixedProvider2(text=GOOD_G2_REPLAN, model='gpt-6.2-other'),
                cache_dir, allow_new=False,
            )
            with self.assertRaises(g2_replan.G2Failure) as ctx_m:
                other_model_cp('G2-replan-v1', pkt1, Path(td) / 'ev_model_miss')
            self.assertEqual(ctx_m.exception.category, 'artifact_missing')

            # Refresh packet is statement+plan ONLY, so its full-message hash is stable across seeds/candidates/budgets
            inner_ref = g2_replan.FixedProvider2(text=GOOD_G2_REVISE, model='gpt-6.2-sol', cost_usd=0.012)
            cp_ref = g2_replan.CachedProvider2(inner_ref, cache_dir)
            src2 = b'print(99)\n'
            rp1 = g2_replan.build_packet(mode='refresh', statement='S', plan_text='P', task_id='t1',
                                         source=src, result=res, budget_state=budget, telemetry=tel)
            rp2 = g2_replan.build_packet(mode='refresh', statement='S', plan_text='P', task_id='t1',
                                         source=src2, result=make_result(source=src2),
                                         budget_state=budget | {'seconds_left': 50},
                                         telemetry={'length_stops': 3, 'format_errors': 2})
            self.assertEqual(rp1['user_message'], rp2['user_message'])
            self.assertEqual(rp1['messages_sha256'], rp2['messages_sha256'])
            cp_ref('G2-refresh-v1', rp1, Path(td) / 'evr1')
            r2 = cp_ref('G2-refresh-v1', rp2, Path(td) / 'evr2')
            self.assertEqual(inner_ref.calls, 1)
            self.assertTrue(r2['cache_hit'])
            self.assertEqual(r2['new_spend_usd'], 0.0)
            self.assertAlmostEqual(r2['original_cost_usd'], 0.012)

            # Tamper checks: text, non-text response field (cost_usd), user_message_sha256, messages_sha256, response_sha256
            cached_path = next(cache_dir.glob('G2-replan-v1-*.json'))
            original_raw = json.loads(cached_path.read_text(encoding='utf-8'))
            tamper_cases = [
                lambda d: d['response'].__setitem__('text', d['response']['text'] + ' tampered'),
                lambda d: d['response'].__setitem__('cost_usd', 9.99),
                lambda d: d.__setitem__('packet_user_message_sha256', '0' * 64),
                lambda d: d.__setitem__('messages_sha256', '0' * 64),
                lambda d: d.__setitem__('response_sha256', '0' * 64),
                lambda d: d.__setitem__('schema', 'old-v1'),
            ]
            for idx, mutate in enumerate(tamper_cases):
                copy_raw = json.loads(json.dumps(original_raw))
                mutate(copy_raw)
                write_json(cached_path, copy_raw)
                with self.assertRaises(g2_replan.G2Failure, msg=f'tamper case {idx}') as ctx_t:
                    cp('G2-replan-v1', pkt1, Path(td) / f'ev_tamper_{idx}')
                self.assertEqual(ctx_t.exception.category, 'replay_mismatch')

    def test_controller_records_cache_hits_fresh_requests_and_spend_separation(self):
        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td) / 'cache'
            inner = g2_replan.FixedProvider2(text=GOOD_G2_REVISE, model='gpt-6.2-sol', cost_usd=0.014)
            cp = g2_replan.CachedProvider2(inner, cache_dir)
            src = b'print(0)\n'

            # Run 1: fresh request
            c1 = g2_replan.GController2(mode='refresh', provider=cp, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'run1', trigger_policy='strict')
            b1 = FakeBudget(actions=2)
            e1 = FakeEnv(b1, source=src)
            a1 = FakeAgent(e1)
            self.assertTrue(c1.on_public_result(result=make_result(source=src), source=src,
                                                digest=sha256_bytes(src), budget=b1, deadline=e1.deadline))
            self.assertEqual(len(c1.deliver(a1)), 1)
            self.assertEqual(c1.record['fresh_requests'], 1)
            self.assertEqual(c1.record['cache_hits'], 0)
            self.assertAlmostEqual(c1.record['new_spend_usd'], 0.014)
            self.assertEqual(c1.record['replayed_historical_cost_usd'], 0.0)
            self.assertTrue(c1.record['interventions'][0]['fresh_request'])
            self.assertFalse(c1.record['interventions'][0]['cache_hit'])

            # Run 2 (different seed/candidate): cache hit!
            src2 = b'print(42)\n'
            c2 = g2_replan.GController2(mode='refresh', provider=cp, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'run2', trigger_policy='strict')
            b2 = FakeBudget(actions=3)
            e2 = FakeEnv(b2, source=src2)
            a2 = FakeAgent(e2)
            self.assertTrue(c2.on_public_result(result=make_result(source=src2), source=src2,
                                                digest=sha256_bytes(src2), budget=b2, deadline=e2.deadline))
            self.assertEqual(len(c2.deliver(a2)), 1)
            self.assertEqual(inner.calls, 1)
            self.assertEqual(c2.record['fresh_requests'], 0)
            self.assertEqual(c2.record['cache_hits'], 1)
            self.assertEqual(c2.record['new_spend_usd'], 0.0)
            self.assertAlmostEqual(c2.record['replayed_historical_cost_usd'], 0.014)
            self.assertTrue(c2.record['interventions'][0]['cache_hit'])
            self.assertFalse(c2.record['interventions'][0]['fresh_request'])

    def test_api_provider_ledger_enforcement(self):
        with tempfile.TemporaryDirectory() as td:
            lp = Path(td) / 'ledger.json'
            ledger_fg.init_ledger(lp, max_requests=1, max_usd=5.0)
            transport, calls = make_fake_transport(GOOD_G2_REPLAN)
            prov = g2_replan.ApiProvider2(purpose='test-g2', ledger_path=lp, transport=transport,
                                          allow_noncanonical=True)
            self.assertEqual(prov.model, 'test-model')
            live_prov = g2_replan.ApiProvider2(purpose='test-g2', ledger_path=lp, allow_noncanonical=True)
            self.assertEqual(live_prov.model, ledger_fg.PINNED_API_MODEL)
            src = b'print(0)\n'
            pkt = g2_replan.build_packet(mode='replan', statement='S', plan_text='P', task_id='t1',
                                         source=src, result=make_result(source=src),
                                         budget_state={'actions_used': 2, 'action_limit': 20, 'repairs_used': 0,
                                                       'repair_limit': 3, 'seconds_left': 500})
            res = prov('G2-replan-v1', pkt, Path(td) / 'ev1')
            self.assertEqual(len(calls), 1)
            self.assertEqual(res['provider'], 'openai-api')
            self.assertEqual(res['model'], 'test-model')
            self.assertEqual(res['ledger_index'], 0)

            # Second request must refuse with budget_exhausted (max_requests=1)
            with self.assertRaises(g2_replan.G2Failure) as ctx:
                prov('G2-replan-v1', pkt, Path(td) / 'ev2')
            self.assertEqual(ctx.exception.category, 'budget_exhausted')

            # Missing ledger refuses
            prov_missing = g2_replan.ApiProvider2(purpose='test', ledger_path=Path(td) / 'nope.json',
                                                  transport=transport, allow_noncanonical=True)
            with self.assertRaises(g2_replan.G2Failure) as ctx2:
                prov_missing('G2-replan-v1', pkt, Path(td) / 'ev3')
            self.assertEqual(ctx2.exception.category, 'budget_exhausted')

    def test_controller_strict_clock_model_call_index_and_no_retry(self):
        with tempfile.TemporaryDirectory() as td:
            prov = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN, delay=0.05)
            ctrl = g2_replan.GController2(mode='replan', provider=prov, statement='S', plan_text='P',
                                          task_id='t1', out_dir=Path(td) / 'g2', trigger_policy='strict')
            budget = FakeBudget(actions=2, action_limit=20)
            src = b'print(0)\n'
            env = FakeEnv(budget, source=src)
            agent = FakeAgent(env, messages=[
                {'role': 'system', 'content': 'sys'},
                {'role': 'user', 'content': 'task'},
                {'role': 'assistant', 'content': 'write'},
                {'role': 'user', 'content': 'ok'},
                {'role': 'assistant', 'content': 'check'},
                {'role': 'user', 'content': 'PUBLIC TESTS: 0/2'},
            ])
            old_deadline = env.deadline
            old_start = agent._start_time
            armed = ctrl.on_public_result(result=make_result(source=src), source=src,
                                          digest=sha256_bytes(src), budget=budget, deadline=env.deadline)
            self.assertTrue(armed)
            added = ctrl.deliver(agent)
            self.assertEqual(len(added), 1)
            self.assertGreater(env.deadline, old_deadline)
            self.assertGreater(agent._start_time, old_start)
            self.assertEqual(ctrl.record['trigger_model_call_index'], 2)
            self.assertEqual(ctrl.record['trigger_model_call_indices'], [2])
            self.assertEqual(ctrl.record['decision'], 'RETAIN')
            self.assertEqual(ctrl.record['defect_class'], 'IMPLEMENTATION')
            self.assertEqual(ctrl.record['delivered_count'], 1)

            # Second public failure does NOT re-trigger strict controller
            src2 = b'print(1)\n'
            budget.actions = 4
            self.assertFalse(ctrl.on_public_result(result=make_result(source=src2), source=src2,
                                                   digest=sha256_bytes(src2), budget=budget, deadline=env.deadline))
            self.assertEqual(ctrl.record['later_public_failures'], 1)

            # Error on first attempt must NOT retry on failure #2
            err_prov = g2_replan.FixedProvider2(error=('timeout', '300 s'))
            ctrl_err = g2_replan.GController2(mode='replan', provider=err_prov, statement='S', plan_text='P',
                                              task_id='t1', out_dir=Path(td) / 'g2err', trigger_policy='strict')
            budget2 = FakeBudget(actions=2, action_limit=20)
            env2 = FakeEnv(budget2, source=src)
            agent2 = FakeAgent(env2)
            self.assertTrue(ctrl_err.on_public_result(result=make_result(source=src), source=src,
                                                      digest=sha256_bytes(src), budget=budget2, deadline=env2.deadline))
            self.assertIsNone(ctrl_err.deliver(agent2))
            self.assertEqual(ctrl_err.record['error_category'], 'timeout')
            budget2.actions = 4
            self.assertFalse(ctrl_err.on_public_result(result=make_result(source=src2), source=src2,
                                                       digest=sha256_bytes(src2), budget=budget2, deadline=env2.deadline))
            self.assertEqual(err_prov.calls, 1)

            # Budget guard skips when < 2 actions left
            ctrl_low = g2_replan.GController2(mode='replan', provider=prov, statement='S', plan_text='P',
                                              task_id='t1', out_dir=Path(td) / 'g2low', trigger_policy='strict')
            budget3 = FakeBudget(actions=19, action_limit=20)
            env3 = FakeEnv(budget3, source=src)
            agent3 = FakeAgent(env3)
            self.assertTrue(ctrl_low.on_public_result(result=make_result(source=src), source=src,
                                                      digest=sha256_bytes(src), budget=budget3, deadline=env3.deadline))
            self.assertIsNone(ctrl_low.deliver(agent3))
            self.assertEqual(ctrl_low.record['error_category'], 'no_local_budget')

    def test_controller_defer_policy_self_recovery_second_fail_and_stall_guard(self):
        with tempfile.TemporaryDirectory() as td:
            src1, src2 = b'print(0)\n', b'print(1)\n'
            # 1) Quick 1-retry self-recovery: never fires!
            prov1 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c1 = g2_replan.GController2(mode='replan', provider=prov1, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'd1', trigger_policy='defer')
            b1 = FakeBudget(actions=2)
            e1 = FakeEnv(b1, source=src1)
            self.assertFalse(c1.on_public_result(result=make_result(source=src1), source=src1,
                                                 digest=sha256_bytes(src1), budget=b1, deadline=e1.deadline))
            b1.actions = 4
            self.assertFalse(c1.on_public_result(result=make_result(status='pass', source=src2, passed=2, total=2),
                                                 source=src2, digest=sha256_bytes(src2), budget=b1, deadline=e1.deadline))
            self.assertFalse(c1.record['trigger_observed'])
            self.assertEqual(prov1.calls, 0)
            c1.finalize([], [])
            self.assertTrue(c1.record['deferred_passed_without_trigger'])

            # 2) Second failure fires!
            prov2 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c2 = g2_replan.GController2(mode='replan', provider=prov2, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'd2', trigger_policy='defer')
            b2 = FakeBudget(actions=2)
            e2 = FakeEnv(b2, source=src1)
            a2 = FakeAgent(e2)
            self.assertFalse(c2.on_public_result(result=make_result(source=src1), source=src1,
                                                 digest=sha256_bytes(src1), budget=b2, deadline=e2.deadline))
            b2.actions = 4
            self.assertTrue(c2.on_public_result(result=make_result(source=src2), source=src2,
                                                digest=sha256_bytes(src2), budget=b2, deadline=e2.deadline))
            self.assertIn('deferred_second_failure', c2.record['trigger_reason'])
            self.assertEqual(len(c2.deliver(a2)), 1)
            self.assertEqual(prov2.calls, 1)

            # 3) Identical rewrite stall after failure #1 fires stall guard (and tags both hashes)!
            prov3 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c3 = g2_replan.GController2(mode='replan', provider=prov3, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'd3', trigger_policy='defer')
            b3 = FakeBudget(actions=2)
            e3 = FakeEnv(b3, source=src1)
            a3 = FakeAgent(e3)
            self.assertFalse(c3.on_public_result(result=make_result(source=src1), source=src1,
                                                 digest=sha256_bytes(src1), budget=b3, deadline=e3.deadline))
            b3.actions = 3
            e3.evidence.append({'action': 3, 'command': 'cat > /workspace/solution.py', 'recognized_public_test': False})
            self.assertTrue(c3.observe_non_test_step(a3))
            self.assertEqual(c3.record['trigger_reason'], 'deferred_identical_rewrite_stall')
            self.assertEqual(len(c3.deliver(a3)), 1)
            iv3 = c3.record['interventions'][0]
            self.assertEqual(iv3['last_judged_sha256'], sha256_bytes(src1))
            self.assertEqual(iv3['current_sha256'], sha256_bytes(src1))

    def test_defer_read_only_solution_commands_and_untested_edit_skip(self):
        with tempfile.TemporaryDirectory() as td:
            src1, src2 = b'print(0)\n', b'print(1)\n'
            # Read-only command mentioning solution.py MUST NOT count as an identical rewrite;
            # editing to src2 and then running a non-test command MUST NOT deliver stale src1!
            prov = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            ctrl = g2_replan.GController2(mode='replan', provider=prov, statement='S', plan_text='P',
                                          task_id='t1', out_dir=Path(td) / 'ro', trigger_policy='defer')
            b = FakeBudget(actions=2)
            e = FakeEnv(b, source=src1)
            a = FakeAgent(e)
            e.evidence.append({'action': 2, 'command': 'python -I /public/check.py', 'recognized_public_test': True})
            self.assertFalse(ctrl.on_public_result(result=make_result(source=src1), source=src1,
                                                   digest=sha256_bytes(src1), budget=b, deadline=e.deadline))

            # Step 3: read-only cat of solution.py -> NOT a write, NOT a stall
            b.actions = 3
            e.evidence.append({'action': 3, 'command': 'cat /workspace/solution.py', 'recognized_public_test': False})
            self.assertFalse(ctrl.observe_non_test_step(a))
            self.assertIsNone(ctrl.pending)

            # Step 4: edit solution.py to untested src2 -> 2nd non-test action, but hash differs -> SKIP stale stall!
            b.actions = 4
            e.source = src2
            e.evidence.append({'action': 4, 'command': 'cat > /workspace/solution.py', 'recognized_public_test': False})
            self.assertFalse(ctrl.observe_non_test_step(a))
            self.assertIsNone(ctrl.pending)
            self.assertEqual(len(ctrl.record['deferred_stall_skips']), 1)
            skip = ctrl.record['deferred_stall_skips'][0]
            self.assertEqual(skip['reason'], 'untested_edit_hash_mismatch')
            self.assertEqual(skip['last_judged_sha256'], sha256_bytes(src1))
            self.assertEqual(skip['current_sha256'], sha256_bytes(src2))

            # Step 5: public pass on src2 -> zero frontier calls!
            b.actions = 5
            self.assertFalse(ctrl.on_public_result(result=make_result(status='pass', source=src2, passed=2, total=2),
                                                   source=src2, digest=sha256_bytes(src2), budget=b, deadline=e.deadline))
            self.assertEqual(prov.calls, 0)
            self.assertFalse(ctrl.record['trigger_observed'])

            # Also verify defense-in-depth inside deliver(): if file mutates after arming, refuse stale delivery
            prov2 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c2 = g2_replan.GController2(mode='replan', provider=prov2, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'ro2', trigger_policy='defer')
            b2 = FakeBudget(actions=2)
            e2 = FakeEnv(b2, source=src1)
            a2 = FakeAgent(e2)
            c2.on_public_result(result=make_result(source=src1), source=src1,
                                digest=sha256_bytes(src1), budget=b2, deadline=e2.deadline)
            b2.actions = 3
            e2.evidence.append({'action': 3, 'command': 'cat > /workspace/solution.py', 'recognized_public_test': False})
            self.assertTrue(c2.observe_non_test_step(a2))
            e2.source = src2  # mutated before deliver!
            self.assertIsNone(c2.deliver(a2))
            self.assertEqual(prov2.calls, 0)
            self.assertFalse(c2.record['trigger_observed'])
            self.assertEqual(c2.record['deferred_stall_skips'][-1]['reason'], 'deliver_stale_snapshot_mismatch')

    def test_defer_no_action_exits_and_repeated_identical_commands(self):
        with tempfile.TemporaryDirectory() as td:
            src1 = b'print(0)\n'
            # 1) Real no-action steps / exit: stale env.evidence[-1] MUST NOT be re-read or trigger a stall!
            prov1 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c1 = g2_replan.GController2(mode='replan', provider=prov1, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'na1', trigger_policy='defer')
            b1 = FakeBudget(actions=1)
            e1 = FakeEnv(b1, source=src1)
            a1 = FakeAgent(e1)
            # Action 1 (pre-failure): write solution.py
            e1.evidence.append({'action': 1, 'command': 'cat > /workspace/solution.py', 'recognized_public_test': False})
            self.assertFalse(c1.observe_non_test_step(a1))
            # Action 2: public failure #1
            b1.actions = 2
            e1.evidence.append({'action': 2, 'command': 'python -I /public/check.py', 'recognized_public_test': True})
            self.assertFalse(c1.on_public_result(result=make_result(source=src1), source=src1,
                                                 digest=sha256_bytes(src1), budget=b1, deadline=e1.deadline))
            # Two consecutive no-action steps (no new evidence, budget.actions stays 2) -> MUST NOT trigger!
            self.assertFalse(c1.observe_non_test_step(a1))
            self.assertFalse(c1.observe_non_test_step(a1))
            self.assertIsNone(c1.pending)
            self.assertEqual(c1._non_test_actions_since_first_failure, 0)
            # Agent exits without triggering -> finalize cleanly records deferred_exited_without_trigger
            rec1 = c1.finalize(a1.messages, e1.evidence)
            self.assertTrue(rec1['deferred_exited_without_trigger'])
            self.assertFalse(rec1['deferred_passed_without_trigger'])
            self.assertFalse(rec1['delivered'])
            self.assertEqual(prov1.calls, 0)

            # 2) Repeated identical read/debug command after failure #1 fires deferred_repeated_command_stall on 2nd run
            prov2 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c2 = g2_replan.GController2(mode='replan', provider=prov2, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'rc2', trigger_policy='defer')
            b2 = FakeBudget(actions=2)
            e2 = FakeEnv(b2, source=src1)
            a2 = FakeAgent(e2)
            e2.evidence.append({'action': 2, 'command': 'python -I /public/check.py', 'recognized_public_test': True})
            c2.on_public_result(result=make_result(source=src1), source=src1,
                                digest=sha256_bytes(src1), budget=b2, deadline=e2.deadline)
            b2.actions = 3
            e2.evidence.append({'action': 3, 'command': 'python /workspace/solution.py < in.txt', 'recognized_public_test': False})
            self.assertFalse(c2.observe_non_test_step(a2))  # 1st debug run allowed
            b2.actions = 4
            e2.evidence.append({'action': 4, 'command': 'python /workspace/solution.py < in.txt', 'recognized_public_test': False})
            self.assertTrue(c2.observe_non_test_step(a2))   # 2nd identical command -> stall!
            self.assertEqual(c2.record['trigger_reason'], 'deferred_repeated_command_stall')
            self.assertEqual(len(c2.deliver(a2)), 1)

    def test_defer_format_and_length_stop_invariants(self):
        with tempfile.TemporaryDirectory() as td:
            src1, src2 = b'print(0)\n', b'print(1)\n'
            res1 = make_result(source=src1)

            # 1) Pre-failure length-stop MUST NOT falsely fire after failure #1 on a normal read command
            prov1 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c1 = g2_replan.GController2(mode='replan', provider=prov1, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'fl1', trigger_policy='defer')
            b1 = FakeBudget(actions=2)
            e1 = FakeEnv(b1, source=src1)
            a1 = FakeAgent(e1, messages=[
                {'role': 'system', 'content': 'sys'},
                {'role': 'user', 'content': 'task'},
                {'role': 'assistant', 'content': 'long truncated...', 'extra': {'finish_reason': 'length'}},
                {'role': 'user', 'content': 'FormatError: unclosed fence', 'extra': {'exception_type': 'FormatError'}},
                {'role': 'assistant', 'content': 'check'},
                {'role': 'user', 'content': res1['report']},
            ])
            e1.evidence.append({'action': 2, 'command': 'python -I /public/check.py', 'recognized_public_test': True})
            c1.on_public_result(result=res1, source=src1, digest=sha256_bytes(src1), budget=b1, deadline=e1.deadline)
            b1.actions = 3
            e1.evidence.append({'action': 3, 'command': 'cat /workspace/solution.py', 'recognized_public_test': False})
            self.assertFalse(c1.observe_non_test_step(a1))  # pre-failure length stop ignored!

            # 2) Post-failure length stop caught immediately by observe_format_error when snapshot matches
            a1.messages.append({'role': 'assistant', 'content': 'truncated again', 'extra': {'finish_reason': 'length'}})
            a1.messages.append({'role': 'user', 'content': 'FormatError: length', 'extra': {'exception_type': 'FormatError'}})
            self.assertTrue(c1.observe_format_error(a1))
            self.assertEqual(c1.record['trigger_reason'], 'deferred_length_stop_stall')
            self.assertEqual(len(c1.deliver(a1)), 1)

            # 3) Post-failure FormatError (non-length) caught even on the NEXT normal command (where latest msg is 'stop')
            prov2 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c2 = g2_replan.GController2(mode='replan', provider=prov2, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'fl2', trigger_policy='defer')
            b2 = FakeBudget(actions=2)
            e2 = FakeEnv(b2, source=src1)
            a2 = FakeAgent(e2, messages=[
                {'role': 'system', 'content': 'sys'},
                {'role': 'user', 'content': res1['report']},
            ])
            e2.evidence.append({'action': 2, 'command': 'python -I /public/check.py', 'recognized_public_test': True})
            c2.on_public_result(result=res1, source=src1, digest=sha256_bytes(src1), budget=b2, deadline=e2.deadline)
            a2.messages.append({'role': 'assistant', 'content': 'oops no fence', 'extra': {'finish_reason': 'stop'}})
            a2.messages.append({'role': 'user', 'content': 'Rejected: format error', 'extra': {'exception_type': 'FormatError'}})
            # Subsequent valid read command arrives in execute_actions -> observe_non_test_step still catches post-failure FormatError!
            a2.messages.append({'role': 'assistant', 'content': 'cat /workspace/solution.py', 'extra': {'finish_reason': 'stop'}})
            b2.actions = 3
            e2.evidence.append({'action': 3, 'command': 'cat /workspace/solution.py', 'recognized_public_test': False})
            self.assertTrue(c2.observe_non_test_step(a2))
            self.assertEqual(c2.record['trigger_reason'], 'deferred_format_error_stall')
            self.assertEqual(len(c2.deliver(a2)), 1)

            # 4) Post-failure FormatError after an untested edit MUST NOT send stale snapshot!
            prov3 = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
            c3 = g2_replan.GController2(mode='replan', provider=prov3, statement='S', plan_text='P',
                                        task_id='t1', out_dir=Path(td) / 'fl3', trigger_policy='defer')
            b3 = FakeBudget(actions=2)
            e3 = FakeEnv(b3, source=src1)
            a3 = FakeAgent(e3, messages=[{'role': 'user', 'content': res1['report']}])
            c3.on_public_result(result=res1, source=src1, digest=sha256_bytes(src1), budget=b3, deadline=e3.deadline)
            e3.source = src2  # untested edit on disk
            a3.messages.append({'role': 'user', 'content': 'FormatError', 'extra': {'exception_type': 'FormatError'}})
            self.assertFalse(c3.observe_format_error(a3))
            self.assertEqual(c3.record['deferred_stall_skips'][-1]['reason'], 'untested_edit_hash_mismatch')
            self.assertEqual(prov3.calls, 0)

    def test_unqualified_verdicts_never_trigger_or_increment_multi2_counter(self):
        with tempfile.TemporaryDirectory() as td:
            src1, src2, src3 = b'print(1)\n', b'print(2)\n', b'print(3)\n'

            # 1) Unqualified results never trigger strict or defer
            for policy in ('strict', 'defer', 'multi2'):
                prov = g2_replan.FixedProvider2(text=GOOD_G2_REPLAN)
                ctrl = g2_replan.GController2(mode='replan', provider=prov, statement='S', plan_text='P',
                                              task_id='t1', out_dir=Path(td) / f'unq_{policy}', trigger_policy=policy)
                b = FakeBudget(actions=2)
                e = FakeEnv(b, source=src1)
                bad_results = [
                    (make_result(verdict='MLE', source=src1), src1),
                    (make_result(verdict='IE', source=src1), src1),
                    (make_result(verdict=None, source=src1), src1),
                    (make_result(verdict='WA', source=src1) | {'code_sha256': None}, src1),
                    (make_result(verdict='WA', source=src1) | {'code_sha256': '0' * 64}, src1),
                    (make_result(verdict='WA', source=src1) | {'suite': 'hidden'}, src1),
                    (make_result(verdict='WA', source=b''), b''),
                ]
                for res, src in bad_results:
                    b.actions += 1
                    self.assertFalse(ctrl.on_public_result(result=res, source=src,
                                                           digest=sha256_bytes(src) if src else None,
                                                           budget=b, deadline=e.deadline))
                self.assertFalse(ctrl.record['trigger_observed'])
                self.assertEqual(ctrl.record['later_public_failures'], 0)
                self.assertEqual(ctrl._post_review_failures, 0)

            # 2) Multi2: unqualified post-review failures & unchanged candidate failures MUST NOT advance counter!
            prov_m = g2_replan.FixedProvider2(texts=[GOOD_G2_REPLAN, GOOD_G2_REVISE])
            ctrl_m = g2_replan.GController2(mode='replan', provider=prov_m, statement='S', plan_text='P',
                                            task_id='t1', out_dir=Path(td) / 'm2_unq', trigger_policy='multi2')
            b = FakeBudget(actions=2, action_limit=20)
            e = FakeEnv(b, source=src1)
            a = FakeAgent(e)
            # Review #1 on WA (src1)
            self.assertTrue(ctrl_m.on_public_result(result=make_result(verdict='WA', source=src1), source=src1,
                                                    digest=sha256_bytes(src1), budget=b, deadline=e.deadline))
            self.assertEqual(len(ctrl_m.deliver(a)), 1)

            # Feed 2 unqualified post-review failures + 1 unchanged-candidate WA failure
            b.actions = 4
            self.assertFalse(ctrl_m.on_public_result(result=make_result(verdict='MLE', source=src2), source=src2,
                                                     digest=sha256_bytes(src2), budget=b, deadline=e.deadline))
            b.actions = 5
            self.assertFalse(ctrl_m.on_public_result(result=make_result(verdict='WA', source=src2) | {'code_sha256': None},
                                                     source=src2, digest=sha256_bytes(src2), budget=b, deadline=e.deadline))
            b.actions = 6
            self.assertFalse(ctrl_m.on_public_result(result=make_result(verdict='WA', source=src1), source=src1,
                                                     digest=sha256_bytes(src1), budget=b, deadline=e.deadline))
            # later_public_failures counted only the 1 qualifying failure (src1), and _post_review_failures is STILL 0!
            self.assertEqual(ctrl_m.record['later_public_failures'], 1)
            self.assertEqual(ctrl_m._post_review_failures, 0)

            # 1st qualifying same-verdict WA on changed src2 -> _post_review_failures == 1 (< 2) -> does NOT fire yet!
            b.actions = 8
            self.assertFalse(ctrl_m.on_public_result(result=make_result(verdict='WA', source=src2), source=src2,
                                                     digest=sha256_bytes(src2), budget=b, deadline=e.deadline))
            self.assertEqual(ctrl_m._post_review_failures, 1)

            # 2nd qualifying same-verdict WA on changed src3 -> _post_review_failures == 2 -> fires multi2_repeat_failure!
            b.actions = 10
            self.assertTrue(ctrl_m.on_public_result(result=make_result(verdict='WA', source=src3), source=src3,
                                                    digest=sha256_bytes(src3), budget=b, deadline=e.deadline))
            self.assertIn('multi2_repeat_failure', ctrl_m.pending['trigger_reason'])
            self.assertEqual(len(ctrl_m.deliver(a)), 1)
            self.assertEqual(ctrl_m.record['delivered_count'], 2)

    def test_controller_multi2_bounded_second_review(self):
        with tempfile.TemporaryDirectory() as td:
            prov = g2_replan.FixedProvider2(texts=[GOOD_G2_REPLAN, GOOD_G2_REVISE])
            ctrl = g2_replan.GController2(mode='replan', provider=prov, statement='S', plan_text='P',
                                          task_id='t1', out_dir=Path(td) / 'm2', trigger_policy='multi2')
            b = FakeBudget(actions=2, action_limit=20)
            src1, src2, src3 = b'print(1/0)\n', b'print(2)\n', b'print(3)\n'
            e = FakeEnv(b, source=src1)
            a = FakeAgent(e, messages=[{'role': 'assistant', 'content': 'c1'}, {'role': 'assistant', 'content': 'c2'}])

            # 1st failure (RE) -> fires review #1
            self.assertTrue(ctrl.on_public_result(result=make_result(verdict='RE', source=src1), source=src1,
                                                  digest=sha256_bytes(src1), budget=b, deadline=e.deadline))
            self.assertEqual(len(ctrl.deliver(a)), 1)
            self.assertEqual(ctrl.record['delivered_count'], 1)
            self.assertEqual(ctrl.record['trigger_model_call_indices'], [2])

            # Unchanged candidate -> MUST NOT fire review #2
            b.actions = 4
            a.messages.append({'role': 'assistant', 'content': 'c3'})
            self.assertFalse(ctrl.on_public_result(result=make_result(verdict='WA', source=src1), source=src1,
                                                   digest=sha256_bytes(src1), budget=b, deadline=e.deadline))

            # Distinct candidate with verdict shift (RE -> WA) -> fires review #2!
            b.actions = 6
            a.messages.append({'role': 'assistant', 'content': 'c4'})
            self.assertTrue(ctrl.on_public_result(result=make_result(verdict='WA', source=src2), source=src2,
                                                  digest=sha256_bytes(src2), budget=b, deadline=e.deadline))
            self.assertEqual(len(ctrl.deliver(a)), 1)
            self.assertEqual(ctrl.record['delivered_count'], 2)
            self.assertEqual(ctrl.record['trigger_model_call_indices'], [2, 4])
            # Packet #2 must include prior review summary!
            _, pkt2 = prov.seen_packets[1]
            self.assertEqual(pkt2['intervention_index'], 2)
            self.assertIn('Prior review #1', pkt2['user_message'])

            # 3rd failure on new candidate -> capped at 2!
            b.actions = 8
            self.assertFalse(ctrl.on_public_result(result=make_result(verdict='TLE', source=src3), source=src3,
                                                   digest=sha256_bytes(src3), budget=b, deadline=e.deadline))
            self.assertEqual(prov.calls, 2)


class TestC2PlansAndRunnerIntegration(unittest.TestCase):
    def test_c2_validation_and_hashes(self):
        ph = c2_plans.prompt_sha256()
        self.assertEqual(set(ph.keys()), {'C2-refined-v1', 'C2-direct-v1'})
        self.assertEqual(c2_plans.validate('C2-refined-v1', GOOD_C2_PLAN), [])
        self.assertEqual(c2_plans.validate('C2-direct-v1', GOOD_C2_PLAN), [])
        bad = GOOD_C2_PLAN + '\n```python\nx = 1\n```\n'
        self.assertTrue(c2_plans.validate('C2-direct-v1', bad))
        no_steps = GOOD_C2_PLAN.replace('1. Read N', '- Read N')
        self.assertTrue(any('numbered steps' in p for p in c2_plans.validate('C2-direct-v1', no_steps)))

    def test_c2_author_cache_and_strict_loading(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            lp = td / 'ledger.json'
            ledger_fg.init_ledger(lp, max_requests=5, max_usd=5.0)
            transport, calls = make_fake_transport(GOOD_C2_PLAN)
            stmt = 'Given N and M, determine who wins.'
            plan_v1 = '## Observations\n1. Bipartite.\n\n## Solution sketch\n1. BFS.'
            p1_path = td / 'lcb-atcoder-t1.plan-v1.api.json'
            write_json(p1_path, {
                'kind': 'plan', 'task_id': 'lcb-atcoder-t1', 'prompt_id': 'plan-v1',
                'statement_sha256': sha256_text(stmt), 'text': plan_v1,
                'text_sha256': sha256_text(plan_v1), 'cost_usd': 0.01, 'usage': {'prompt_tokens': 100},
            })

            # Author C2-refined
            out_path, rec, cached = c2_plans.author_c2_plan(
                mode='refined', task_id='lcb-atcoder-t1', statement=stmt, out_dir=td / 'c2',
                plan_v1_text=plan_v1, plan_v1_path=p1_path, ledger_path=lp,
                transport=transport, allow_noncanonical=True,
            )
            self.assertFalse(cached)
            self.assertEqual(len(calls), 1)
            self.assertTrue(out_path.is_file())
            self.assertEqual(len(rec['messages_sha256']), 64)
            self.assertEqual(len(rec['user_message_sha256']), 64)
            self.assertEqual(len(rec['response_sha256']), 64)
            self.assertEqual(rec['binding']['provider_config']['model'], 'test-model')

            # Second call hits cache with zero new API calls
            _, _, cached2 = c2_plans.author_c2_plan(
                mode='refined', task_id='lcb-atcoder-t1', statement=stmt, out_dir=td / 'c2',
                plan_v1_text=plan_v1, plan_v1_path=p1_path, ledger_path=lp,
                transport=transport, allow_noncanonical=True,
            )
            self.assertTrue(cached2)
            self.assertEqual(len(calls), 1)

            # Strict loading succeeds and records combined upfront cost + spend separation
            text, tmpl, prov = c2_plans.load_c2_plan(
                out_path, stmt, 'lcb-atcoder-t1', expected_mode='refined',
                plan_v1_text=plan_v1, plan_v1_raw={'cost_usd': 0.01, 'usage': {'prompt_tokens': 100}},
                plan_v1_path=p1_path,
            )
            self.assertEqual(text, GOOD_C2_PLAN.strip())
            self.assertEqual(tmpl, guidance.INJECTION['inject-v1']['plan'])
            self.assertGreater(prov['total_upfront_cost_usd'], 0.01)
            self.assertEqual(prov['messages_sha256'], rec['messages_sha256'])
            self.assertEqual(prov['response_sha256'], rec['response_sha256'])
            self.assertTrue(prov['cache_hit'])
            self.assertEqual(prov['new_spend_usd'], 0.0)
            self.assertEqual(prov['historical_cost_usd'], rec['cost_usd'])

            # Statement or plan_v1 mismatch fails loudly
            with self.assertRaises(ValueError):
                c2_plans.load_c2_plan(out_path, 'DIFFERENT STATEMENT', 'lcb-atcoder-t1',
                                      expected_mode='refined', plan_v1_text=plan_v1)
            with self.assertRaises(ValueError):
                c2_plans.load_c2_plan(out_path, stmt, 'lcb-atcoder-t1',
                                      expected_mode='refined', plan_v1_text='DIFFERENT PLAN')

            # Tampering with messages_sha256, response_sha256, cost_usd, api_model, or stripping v2 binding fails loudly
            orig = json.loads(out_path.read_text(encoding='utf-8'))
            for idx, mutate in enumerate([
                lambda d: d.__setitem__('messages_sha256', '0' * 64),
                lambda d: d.__setitem__('user_message_sha256', '0' * 64),
                lambda d: d.__setitem__('response_sha256', '0' * 64),
                lambda d: d.__setitem__('cost_usd', 99.0),
                lambda d: d.__setitem__('api_model', 'other-model'),
                lambda d: d['binding'].pop('schema', None),
            ]):
                tampered_path = td / f'tampered_{idx}.json'
                copy_d = json.loads(json.dumps(orig))
                mutate(copy_d)
                write_json(tampered_path, copy_d)
                with self.assertRaises(ValueError, msg=f'C2 tamper case {idx}'):
                    c2_plans.load_c2_plan(tampered_path, stmt, 'lcb-atcoder-t1',
                                          expected_mode='refined', plan_v1_text=plan_v1)

            # Author C2-direct (no plan_v1 required)
            d_path, d_rec, d_cached = c2_plans.author_c2_plan(
                mode='direct', task_id='lcb-atcoder-t1', statement=stmt, out_dir=td / 'c2',
                ledger_path=lp, transport=transport, allow_noncanonical=True,
            )
            self.assertFalse(d_cached)
            self.assertEqual(len(calls), 2)
            d_text, _, d_prov = c2_plans.load_c2_plan(d_path, stmt, 'lcb-atcoder-t1', expected_mode='direct')
            self.assertEqual(d_text, GOOD_C2_PLAN.strip())
            self.assertEqual(d_prov['mode'], 'direct')
            self.assertEqual(d_prov['messages_sha256'], d_rec['messages_sha256'])

    def test_runner_hooks_and_plan_g2_specs(self):
        # Frozen arms preserved + G2/C2 arms registered
        for arm in ('C', 'C-R0', 'G-replan', 'G-refresh', 'G-diagnosis', 'G-sham', 'F-property',
                    'G2-replan', 'G2-refresh', 'G2-diagnosis', 'G2-sham',
                    'G2-defer-replan', 'G2-defer-sham', 'G2x-replan',
                    'C2-refined', 'C2-direct', 'C2-refined+G2-replan', 'C2-direct+G2-replan'):
            self.assertIn(arm, runner_fg.ARMS)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            # Build specs for G2, C2, and C2+G2
            specs = plan_g2.build(
                'b1', ['abc398_g@2108'],
                ['G2-replan', 'G2-sham', 'G2-defer-replan', 'G2x-replan', 'C2-refined', 'C2-direct',
                 'C2-refined+G2-replan', 'C2-direct+G2-replan'],
                study=td, g_provider='api',
            )
            by_arm = {s['arm']: s for s in specs}
            self.assertEqual(by_arm['G2-replan']['g2']['trigger_policy'], 'strict')
            self.assertEqual(by_arm['G2-defer-replan']['g2']['trigger_policy'], 'defer')
            self.assertEqual(by_arm['G2x-replan']['g2']['trigger_policy'], 'multi2')
            self.assertNotIn('provider', by_arm['G2-sham']['g2'])
            self.assertIn('c2_plan', by_arm['C2-refined'])
            self.assertIn('plan', by_arm['C2-refined'])
            self.assertIn('c2_plan', by_arm['C2-direct'])
            self.assertNotIn('plan', by_arm['C2-direct'])
            self.assertIn('c2_plan', by_arm['C2-refined+G2-replan'])
            self.assertIn('g2', by_arm['C2-refined+G2-replan'])

            # require_c2_exists fails loudly when missing
            with self.assertRaises(FileNotFoundError):
                plan_g2.build('b1', ['abc398_g@2108'], ['C2-direct'], study=td, require_c2_exists=True)

            # _build_hooks enforces arm/policy parity (cannot silently run multi2 under G2-replan!)
            bad_spec = by_arm['G2-replan'] | {'g2': {'trigger_policy': 'multi2', 'provider': {'provider': 'fixed', 'text': GOOD_G2_REPLAN}}}
            with self.assertRaises(ValueError):
                runner_fg._build_hooks(bad_spec, td, td / 'out', 'S', 'P', 'lcb-atcoder-abc398_g')

            # _build_hooks instantiates GController2 with right mode and policy
            good_spec = by_arm['C2-refined+G2-replan'] | {'g2': {'trigger_policy': 'strict', 'provider': {'provider': 'fixed', 'text': GOOD_G2_REPLAN}}}
            gate, ctrl, lb = runner_fg._build_hooks(good_spec, td, td / 'out', 'S', 'P', 'lcb-atcoder-abc398_g')
            self.assertIsNone(gate)
            self.assertIsNone(lb)
            self.assertIsInstance(ctrl, g2_replan.GController2)
            self.assertEqual(ctrl.mode, 'replan')
            self.assertEqual(ctrl.trigger_policy, 'strict')


if __name__ == '__main__':
    unittest.main()
