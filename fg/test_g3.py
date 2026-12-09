"""Unit and mocked end-to-end integration tests for Condition G3 (``fg.g3_replan``, ``fg.g3_defer_sim``,
``fg.plan_g3``, and ``fg.runner_fg`` G3 hooks).

Zero paid API calls, zero GPU inference, zero Docker required. Covers:
  1. Prompt registry, SHA-256 hashes, task-genericity, frozen G2 v1 immutability, and matched delivery framing.
  2. Exact nested packet field differences across ``refresh`` ⊂ ``codeonly`` ⊂ ``replan``.
  3. Fixed ``mini-swe-agent`` ``FormatError`` / ``length``-stop telemetry extraction.
  4. First-class ``NO_DEFECT`` / ``KEEP`` parsing, validation, consistency checks, and zero-delivery behavior.
  5. Draw-index, seed, and arm cache separation (``g3-cache-v1``) + fail-closed tamper checks + ledger enforcement.
  6. Runner arm-to-trigger binding (``G3-replan``, ``G3-defer``, ``G3-refresh``, ``G3-codeonly``).
  7. Mocked end-to-end ``runner_fg.make_classes`` integration fixtures (strict, KEEP abstention, defer 1-retry
     self-recovery, 2nd failure, identical-rewrite stall, repeated/non-test stall, inline FormatError length-stop
     stall, RepeatedFormatError exit, stale-snapshot skip, no-action exit, action-budget & repair-budget exhaustion).
  8. Offline defer simulator (``fg.g3_defer_sim``) & dev-screen batch builder (``fg.plan_g3``).
"""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
import time
import unittest
from pathlib import Path

from guided_agent.common import sha256_bytes, sha256_text, write_json

from fg import g2_replan, g3_defer_sim, g3_replan, ledger_fg, plan_g3, runner_fg
from fg.test_g2_and_c2 import FakeAgent, FakeBudget, FakeEnv, make_fake_transport, make_result

GOOD_G3_RETAIN = """## Diagnosis
Case 01 fails with WA (expected `Aoki`, got `Takahashi`). Lines L012-L014 contain a leftover rescan loop
that double-counts components; the program otherwise followed the original plan. Confidence: high.

## Defect class
IMPLEMENTATION

## Decision
RETAIN

## Plan to implement now
1. Read n, m and build the undirected adjacency list for 1..n.
2. Traverse each unvisited vertex with iterative BFS to compute component size and color counts (c0, c1).
3. (FIX) DELETE L012-L014; count singletons (size == 1) and odd components (size > 1 and size % 2 == 1) directly inside the BFS loop.
4. (FIX) Use exact comparison bounds `1 <= k <= 2` instead of prose when selecting the winner branch.
5. Print the winner.

## Check
Case 01 must print Aoki; a single edge (`2 1`, edge `1 2`) must print Takahashi. Target complexity: O(n + m).
"""

GOOD_G3_REPLACE = """## Diagnosis
Case 01 fails with WA (expected `3`, got `0`). The original plan used floor(N**(1/4)) for the pair bound,
which misses all valid pairs; lines L005-L009 follow that flawed bound. Confidence: high.

## Defect class
ALGORITHMIC

## Decision
REPLACE

## Plan to implement now
1. Read N.
2. (FIX) Sieve primes up to isqrt(N) instead of the fourth root, and discard the old L005-L009 loop.
3. (FIX) Count primes p with p**8 <= N plus pairs (p, q) with p < q and p * q <= isqrt(N) using two pointers.
4. Print the total count.

## Check
Case 01 (N = 200) yields 3; N = 255 yields 4. Target complexity: O(sqrt(N) log log N).
"""

GOOD_G3_KEEP = """## Diagnosis
The failing report shows no localizable code or plan defect in lines L001-L020 against the statement and
original plan; the reported failure cannot be attributed to a concrete bug without guessing. Confidence: medium.

## Defect class
NO_DEFECT

## Decision
KEEP

## Plan to implement now
No changes required; keep the current plan and program.

## Check
Re-run the public test suite and verify the candidate directly against the statement examples. Target complexity: O(n).
"""


# ----------------------------------------------------------------------------- lightweight runtime mock for make_classes
class _MockInterrupt(Exception):
    def __init__(self, msg):
        super().__init__(str(msg))
        self.messages = [msg]


class _MockFormatError(Exception):
    def __init__(self, msg):
        super().__init__(str(msg))
        self.messages = [msg]


class _MockBudget:
    """Exact mirror of local_baseline.runner.Budget for mocked runner_fg.make_classes integration tests."""

    def __init__(self, actions=20, repairs=3):
        self.action_limit = actions
        self.repair_limit = repairs
        self.actions = 0
        self.repairs = 0
        self.failed_hash = None
        self.repairing = False
        self.events = []

    def before(self):
        if self.actions >= self.action_limit:
            raise _MockInterrupt({'role': 'exit', 'content': 'ActionLimit',
                                  'extra': {'exit_status': 'ActionLimit', 'submission': ''}})
        self.actions += 1

    def changed(self, before, after):
        if self.failed_hash is not None and not self.repairing and after != before:
            self.repairs += 1
            self.repairing = True
            self.events.append({'event': 'repair_start', 'repair': self.repairs, 'action': self.actions})
            if self.repairs > self.repair_limit:
                raise _MockInterrupt({'role': 'exit', 'content': 'RepairLimit',
                                      'extra': {'exit_status': 'RepairLimit', 'submission': ''}})

    def tested(self, digest, returncode):
        if digest != self.failed_hash:
            self.repairing = False
        self.failed_hash = digest if returncode else None


class _MockV3:
    @staticmethod
    def limits(reason):
        return _MockInterrupt({'role': 'exit', 'content': reason,
                               'extra': {'exit_status': reason, 'submission': ''}})


class _MockBaseEnv:
    def __init__(self, *, budget, deadline, evidence=None, container_timeout='660s'):
        self.budget = budget
        self.deadline = deadline
        self.evidence = list(evidence or [])
        self.container_timeout = container_timeout
        self.container_id = 'mock-container'
        self.last_candidate = None
        self._file_bytes = None

    def snapshot(self):
        return self._file_bytes

    def execute(self, action, cwd='', *, timeout=None):
        self.budget.before()
        before = self.snapshot()
        cmd = action.get('command', '')
        if 'COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT' in cmd:
            self.last_candidate = before
            self.evidence.append({'command': cmd, 'submitted': True, 'action': self.budget.actions})
            raise _MockInterrupt({'role': 'exit', 'content': 'Submitted',
                                  'extra': {'exit_status': 'Submitted', 'submission': ''}})
        if cmd.startswith('WRITE:'):
            self._file_bytes = cmd[len('WRITE:'):].encode('utf-8')
            # Normalize command into a real solution-write shell form so is_solution_write(cmd) sees it!
            logged_cmd = "cat > /workspace/solution.py <<'PY'\n" + cmd[len('WRITE:'):] + "\nPY"
            out = {'output': '', 'returncode': 0, 'exception_info': ''}
        elif cmd == 'NOOP':
            logged_cmd = 'echo noop'
            out = {'output': 'noop\n', 'returncode': 0, 'exception_info': ''}
        else:
            logged_cmd = cmd
            out = {'output': 'ok\n', 'returncode': 0, 'exception_info': ''}
        after = self.snapshot()
        self.last_candidate = after
        digest = hashlib.sha256(after).hexdigest() if after is not None else None
        ev = {'command': logged_cmd, 'action': self.budget.actions, 'elapsed_seconds': 0.01,
              'source_sha256': digest, **out}
        self.evidence.append(ev)
        try:
            self.budget.changed(before, after)
        except _MockInterrupt:
            self.last_candidate = before
            raise
        return out


class _MockBaseAgent:
    """Mimics minisweagent.agents.default.DefaultAgent.run / step / execute_actions / add_messages."""

    def __init__(self, script, env, *, instance_template='{{task}}', max_consecutive_format_errors=3):
        self._script = list(script)
        self._turn = 0
        self.env = env
        self.instance_template = instance_template
        self.max_consecutive_format_errors = max_consecutive_format_errors
        self.n_consecutive_format_errors = 0
        self.messages = []
        self._start_time = time.time()

    def add_messages(self, *messages):
        self.messages.extend(messages)
        return list(messages)

    def query(self):
        if self.env.budget.actions >= self.env.budget.action_limit:
            raise _MockV3.limits('ActionLimit')
        if self._turn >= len(self._script):
            raise _MockInterrupt({'role': 'exit', 'content': 'ScriptDone',
                                  'extra': {'exit_status': 'ScriptDone', 'submission': ''}})
        item = self._script[self._turn]
        self._turn += 1
        if isinstance(item, dict) and item.get('format_error'):
            fr = item.get('finish_reason', 'length')
            raise _MockFormatError({
                'role': 'user',
                'content': 'Rejected: Expected exactly 1 action, found 0.',
                'extra': {
                    'interrupt_type': 'FormatError',
                    'n_actions': 0,
                    'response': {
                        'choices': [{'finish_reason': fr}],
                        'usage': {'prompt_tokens': 3200, 'completion_tokens': 4096 if fr == 'length' else 50},
                    },
                },
            })
        if isinstance(item, dict) and item.get('no_action'):
            # Assistant emits a message with empty action list (pure no-action step)
            msg = {'role': 'assistant', 'content': item.get('content', 'thinking...'), 'extra': {'actions': []}}
            self.add_messages(msg)
            return msg
        cmd = item
        msg = {'role': 'assistant', 'content': cmd, 'extra': {'actions': [{'command': cmd}]}}
        self.add_messages(msg)
        return msg

    def execute_actions(self, message):
        actions = (message.get('extra') or {}).get('actions') or []
        observations = []
        for act in actions:
            out = self.env.execute(act)
            obs = {'role': 'user', 'content': f"<returncode>{out['returncode']}</returncode>\n{out['output']}"}
            self.add_messages(obs)
            observations.append(obs)
        return observations

    def step(self):
        return self.execute_actions(self.query())

    def run(self, task='', **kwargs):
        self.messages = [
            {'role': 'system', 'content': 'sys'},
            {'role': 'user', 'content': f'{task}\n{kwargs.get("guide", "")}'},
        ]
        while True:
            try:
                self.step()
                self.n_consecutive_format_errors = 0
            except _MockFormatError as e:
                self.n_consecutive_format_errors += 1
                if self.n_consecutive_format_errors >= self.max_consecutive_format_errors:
                    self.add_messages(
                        *e.messages,
                        {'role': 'exit', 'content': 'RepeatedFormatError',
                         'extra': {'exit_status': 'RepeatedFormatError', 'submission': ''}},
                    )
                else:
                    self.add_messages(*e.messages)
            except _MockInterrupt as e:
                self.add_messages(*e.messages)
            if self.messages and self.messages[-1].get('role') == 'exit':
                break
        return self.messages[-1].get('extra', {})


class _MockRuntime:
    v3 = _MockV3
    Agent = _MockBaseAgent
    Environment = _MockBaseEnv
    TEST_PATTERN = re.compile(r'\s*python(?:3)?\s+-I\s+/public/check\.py\s*')


class _MockJudge:
    def __init__(self, passing_sources, *, task_id='lcb-atcoder-test'):
        self.passing = {s.encode('utf-8') if isinstance(s, str) else s for s in passing_sources}
        self.task_id = task_id

    def run(self, task_id, source, timeout=60.0):
        if source in self.passing:
            return make_result(status='pass', source=source, passed=2, total=2) | {'task_id': self.task_id}
        verdict = 'RE' if b'1 / 0' in source else 'WA'
        return make_result(status='candidate_failure', verdict=verdict, source=source, passed=0, total=2) | {
            'task_id': self.task_id,
        }


# ----------------------------------------------------------------------------- unit tests
class TestG3PromptsPacketsValidation(unittest.TestCase):
    def test_prompt_and_delivery_registry_hashes_and_g2_immutability(self):
        # G3 registry
        ph = g3_replan.prompt_sha256()
        self.assertEqual(set(ph.keys()), {'G3-replan-v1', 'G3-codeonly-v1', 'G3-refresh-v1'})
        for h in ph.values():
            self.assertEqual(len(h), 64)
        self.assertEqual(len(set(ph.values())), 3)

        # Matched delivery framing across ALL G3 arms (identical SHA-256 + PROCEDURE_TAIL_V2)
        dh = g3_replan.delivery_sha256()
        self.assertEqual(set(dh.keys()), {'replan', 'codeonly', 'refresh'})
        self.assertEqual(len(set(dh.values())), 1, 'G3 matched ablation must share one identical delivery wrapper')
        self.assertIn(g3_replan.PROCEDURE_TAIL_V2, g3_replan.DELIVERY_G3_MATCHED)

        # Frozen G2 v1 prompt & delivery SHA-256 hashes MUST remain byte-identical to FG2 freeze!
        g2_ph = g2_replan.prompt_sha256()
        self.assertEqual(g2_ph['G2-replan-v1'], '0a4bc7c3e8b6a7cf3d5021f414306e0014207f8c35b748db52c49ba1674d1cae')
        self.assertEqual(g2_ph['G2-refresh-v1'], '50a03a9546de53f03c9090acad531d150c4cad3b9b197e069f0ddd042abe6eee')
        self.assertEqual(g2_ph['G2-diagnosis-v1'], '356a093d82f3e6a3f14ddebd094717de5cb90340654234171bd1a03f31db1653')

    def test_prompts_contain_v2_refinements_and_are_task_generic(self):
        task_id_re = re.compile(r'\b(?:abc|arc|agc)\d{3}_[a-z]\b|lcb-atcoder', re.I)
        for name, text in list(g3_replan.PROMPTS.items()) + list(g3_replan.DELIVERY.items()):
            self.assertIsNone(task_id_re.search(text), f'task-specific ID found in {name}')
        # Verify v2 refinements in G3-replan-v1
        p = g3_replan.G3_REPLAN_V1
        self.assertIn('Anti-anchoring', p)
        self.assertIn('Never force an algorithm change', p)
        self.assertIn('NO_DEFECT', p)
        self.assertIn('KEEP', p)
        self.assertIn('Exact operators and bounds', p)
        self.assertIn('RETAIN', p)
        self.assertIn('REVISE', p)
        self.assertIn('REPLACE', p)
        # All 3 prompts share identical 5-heading schema and defect/decision criteria
        for pid, prompt in g3_replan.PROMPTS.items():
            self.assertIn(g3_replan.DEFECT_CRITERIA_G3, prompt, pid)
            self.assertIn(g3_replan.DECISION_CRITERIA_G3, prompt, pid)
            self.assertIn('Exact operators and bounds', prompt, pid)
            for h in g3_replan.RECIPE_HEADINGS:
                self.assertIn(h, prompt, f'{pid} missing {h}')

    def test_packet_field_differences_across_refresh_codeonly_replan(self):
        src = b'# candidate sentinel comment\nx = int(input())\nprint(x - 1)\n'
        res = make_result(source=src, inp='42\n', exp='43\n', act='41\n', stderr='sample stderr trace')
        budget = {'actions_used': 2, 'action_limit': 20, 'repairs_used': 0, 'repair_limit': 3, 'seconds_left': 480}
        history = [{'action': 2, 'sha256_short': 'cafebabe', 'status': 'candidate_failure',
                    'verdict': 'WA', 'passed': 0, 'total': 2, 'identical_to_prev': False}]
        tel = {'length_stops': 1, 'format_errors': 1, 'approx_prompt_tokens': 11500}

        common = dict(
            statement='Given x, print x + 1.',
            plan_text='1. Read x.\n2. Print x + 1.',
            task_id='lcb-atcoder-test',
            source=src, result=res, budget_state=budget,
            attempts_history=history, telemetry=tel,
            seed=2109, draw_index=2,
        )
        pkt_ref = g3_replan.build_packet(mode='refresh', arm='G3-refresh', **common)
        pkt_code = g3_replan.build_packet(mode='codeonly', arm='G3-codeonly', **common)
        pkt_rep = g3_replan.build_packet(mode='replan', arm='G3-replan', **common)

        # 1) refresh: statement + contract + plan ONLY
        um_ref = pkt_ref['user_message']
        self.assertIn('PROBLEM STATEMENT', um_ref)
        self.assertIn('SUBMISSION CONTRACT', um_ref)
        self.assertIn('ORIGINAL IMPLEMENTATION PLAN', um_ref)
        for forbidden in ('L001:', 'candidate sentinel comment', 'CURRENT PROGRAM', 'STRUCTURED PUBLIC FAILURE',
                          'FAILING PUBLIC INPUT', 'PER-CASE PUBLIC RESULTS', 'ATTEMPT HISTORY',
                          'STATIC FACTS', 'LOCAL BUDGET', 'cafebabe', '2109'):
            self.assertNotIn(forbidden, um_ref, f'refresh leaked {forbidden!r}')
        self.assertNotIn('candidate_sha256', pkt_ref)
        self.assertNotIn('report_sha256', pkt_ref)

        # 2) codeonly: statement + contract + plan + L## candidate code ONLY (NO failure/execution evidence!)
        um_code = pkt_code['user_message']
        self.assertIn('PROBLEM STATEMENT', um_code)
        self.assertIn('SUBMISSION CONTRACT', um_code)
        self.assertIn('ORIGINAL IMPLEMENTATION PLAN', um_code)
        self.assertIn('CURRENT PROGRAM (sha256', um_code)
        self.assertIn('L001: # candidate sentinel comment', um_code)
        self.assertIn('L003: print(x - 1)', um_code)
        for forbidden in ('STRUCTURED PUBLIC FAILURE', 'FAILING PUBLIC INPUT', 'EXPECTED PUBLIC OUTPUT',
                          'ACTUAL PROGRAM OUTPUT', 'sample stderr trace', 'PER-CASE PUBLIC RESULTS',
                          'ATTEMPT HISTORY', 'STATIC FACTS', 'LOCAL BUDGET', 'cafebabe', '2109'):
            self.assertNotIn(forbidden, um_code, f'codeonly leaked {forbidden!r}')
        self.assertEqual(pkt_code['candidate_sha256'], sha256_bytes(src))
        self.assertNotIn('report_sha256', pkt_code)
        self.assertNotIn('verdict', pkt_code)

        # 3) replan: full structured execution packet
        um_rep = pkt_rep['user_message']
        for required in ('PROBLEM STATEMENT', 'SUBMISSION CONTRACT', 'ORIGINAL IMPLEMENTATION PLAN',
                         'CURRENT TESTED PROGRAM (sha256', 'L001: # candidate sentinel comment',
                         'STRUCTURED PUBLIC FAILURE EVIDENCE', 'FAILING PUBLIC INPUT',
                         'EXPECTED PUBLIC OUTPUT', 'ACTUAL PROGRAM OUTPUT', 'STDERR / ERROR TRACEBACK',
                         'PER-CASE PUBLIC RESULTS', 'ATTEMPT HISTORY IN THIS SESSION',
                         'STATIC FACTS & TRAJECTORY TELEMETRY', 'HIGH CONTEXT PRESSURE',
                         'prior 4096-token length-stop truncations: 1', 'LOCAL BUDGET'):
            self.assertIn(required, um_rep, f'replan missing {required!r}')
        # seed/draw_index must stay in metadata ONLY, never in model-visible prompt!
        self.assertNotIn('2109', um_rep)
        self.assertNotIn('draw_index', um_rep)

    def test_fixed_minisweagent_telemetry_extraction(self):
        msgs = [
            {'role': 'system', 'content': 'sys'},
            {'role': 'user', 'content': 'task'},
            {
                'role': 'user',
                'content': 'Rejected: Expected exactly 1 action, found 0.',
                'extra': {
                    'interrupt_type': 'FormatError',
                    'response': {
                        'choices': [{'finish_reason': 'length'}],
                        'usage': {'prompt_tokens': 2151, 'completion_tokens': 4096},
                    },
                },
            },
            {
                'role': 'user',
                'content': 'Rejected: Expected exactly 1 action, found 0.',
                'extra': {
                    'interrupt_type': 'FormatError',
                    'response': {
                        'choices': [{'finish_reason': 'stop'}],
                        'usage': {'prompt_tokens': 2225, 'completion_tokens': 80},
                    },
                },
            },
            {
                'role': 'assistant',
                'content': 'write code',
                'extra': {
                    'response': {
                        'choices': [{'finish_reason': 'stop'}],
                        'usage': {'prompt_tokens': 2400, 'completion_tokens': 500},
                    },
                },
            },
        ]
        tel = g3_replan.inspect_messages_telemetry(msgs)
        self.assertEqual(tel['format_errors'], 2)
        self.assertEqual(tel['length_stops'], 1)
        self.assertEqual(tel['approx_prompt_tokens'], 2400)

    def test_keep_parsing_validation_and_consistency(self):
        for pid in g3_replan.PROMPTS:
            self.assertEqual(g3_replan.validate(pid, GOOD_G3_RETAIN), [])
            self.assertEqual(g3_replan.validate(pid, GOOD_G3_REPLACE), [])
            self.assertEqual(g3_replan.validate(pid, GOOD_G3_KEEP), [])
            self.assertEqual(g3_replan.parse_defect_class(GOOD_G3_KEEP, pid), 'NO_DEFECT')
            self.assertEqual(g3_replan.parse_decision(GOOD_G3_KEEP, pid), 'KEEP')
            self.assertIsNone(g3_replan.render_body(pid, GOOD_G3_KEEP))

        # Active rendering still works cleanly
        body = g3_replan.render_body('G3-replan-v1', GOOD_G3_RETAIN)
        self.assertIn('Decision: RETAIN (defect: IMPLEMENTATION).', body)
        self.assertNotIn('## Decision', body)

        # Inconsistency rejections
        keep_with_impl = GOOD_G3_KEEP.replace('NO_DEFECT', 'IMPLEMENTATION')
        self.assertTrue(any('requires NO_DEFECT' in p for p in g3_replan.validate('G3-replan-v1', keep_with_impl)))

        nodefect_with_retain = GOOD_G3_RETAIN.replace('IMPLEMENTATION', 'NO_DEFECT')
        self.assertTrue(any('requires KEEP' in p for p in g3_replan.validate('G3-replan-v1', nodefect_with_retain)))

        keep_with_fix = GOOD_G3_KEEP.replace('No changes required', '1. (FIX) Rewrite loop')
        self.assertTrue(any('(FIX)' in p for p in g3_replan.validate('G3-replan-v1', keep_with_fix)))

        ambiguous_decision = GOOD_G3_KEEP.replace('\nKEEP\n', '\nNot RETAIN, choose KEEP\n')
        self.assertIsNone(g3_replan.parse_decision(ambiguous_decision))
        self.assertTrue(any('no valid decision' in p for p in g3_replan.validate('G3-replan-v1', ambiguous_decision)))

        # Code block still rejected even on KEEP
        keep_with_code = GOOD_G3_KEEP + '\n```python\nprint(1)\n```\n'
        self.assertTrue(any('fenced code block' in p for p in g3_replan.validate('G3-replan-v1', keep_with_code)))

    def test_draw_index_seed_and_arm_cache_separation_and_tamper_checks(self):
        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td) / 'g3-cache'
            inner = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN, model='gpt-6.2-sol', cost_usd=0.015)
            cp = g3_replan.CachedProvider3(inner, cache_dir)

            # 1) G3-refresh on seed 2108 vs seed 2109 -> IDENTICAL user_message, ZERO cross-seed cache reuse!
            p_s1 = g3_replan.build_packet(mode='refresh', arm='G3-refresh', statement='S', plan_text='P',
                                          task_id='t1', seed=2108, draw_index=1)
            p_s2 = g3_replan.build_packet(mode='refresh', arm='G3-refresh', statement='S', plan_text='P',
                                          task_id='t1', seed=2109, draw_index=1)
            self.assertEqual(p_s1['user_message'], p_s2['user_message'])
            self.assertEqual(p_s1['messages_sha256'], p_s2['messages_sha256'])
            r1 = cp('G3-refresh-v1', p_s1, Path(td) / 'e1')
            r2 = cp('G3-refresh-v1', p_s2, Path(td) / 'e2')
            self.assertEqual(inner.calls, 2)
            self.assertTrue(r1['fresh_request'] and r2['fresh_request'])

            # 2) Same seed, draw_index=1 vs draw_index=2 -> distinct cache keys, independent draw!
            p_d2 = g3_replan.build_packet(mode='refresh', arm='G3-refresh', statement='S', plan_text='P',
                                          task_id='t1', seed=2108, draw_index=2)
            self.assertEqual(p_s1['messages_sha256'], p_d2['messages_sha256'])
            r3 = cp('G3-refresh-v1', p_d2, Path(td) / 'e3')
            self.assertEqual(inner.calls, 3)
            self.assertTrue(r3['fresh_request'])

            # 3) Exact same (seed=2108, draw_index=1, arm='G3-refresh') replays cleanly from cache!
            r1_replay = cp('G3-refresh-v1', p_s1, Path(td) / 'e1_replay')
            self.assertEqual(inner.calls, 3)
            self.assertTrue(r1_replay['cache_hit'])
            self.assertEqual(r1_replay['new_spend_usd'], 0.0)
            self.assertAlmostEqual(r1_replay['original_cost_usd'], 0.015)

            # 4) Different arms (G3-replan vs G3-defer) with identical packet -> separate draws!
            src = b'print(0)\n'
            res = make_result(source=src)
            bud = {'actions_used': 2, 'action_limit': 20, 'repairs_used': 0, 'repair_limit': 3, 'seconds_left': 500}
            p_strict = g3_replan.build_packet(mode='replan', arm='G3-replan', statement='S', plan_text='P',
                                              task_id='t1', source=src, result=res, budget_state=bud,
                                              seed=2108, draw_index=1)
            p_defer = g3_replan.build_packet(mode='replan', arm='G3-defer', statement='S', plan_text='P',
                                             task_id='t1', source=src, result=res, budget_state=bud,
                                             seed=2108, draw_index=1)
            cp('G3-replan-v1', p_strict, Path(td) / 'es')
            cp('G3-replan-v1', p_defer, Path(td) / 'ed')
            self.assertEqual(inner.calls, 5)

            # 5) Tampering triggers fail-closed replay_mismatch
            cpath = cp.path_for(g3_replan.binding_key(p_s1, 'G3-refresh-v1', cp.config()))
            raw = json.loads(cpath.read_text(encoding='utf-8'))
            raw['binding']['draw_index'] = 99
            write_json(cpath, raw)
            with self.assertRaises(g3_replan.G3Failure) as ctx:
                cp('G3-refresh-v1', p_s1, Path(td) / 'etamper')
            self.assertEqual(ctx.exception.category, 'replay_mismatch')

    def test_api_provider3_ledger_entry_and_purpose(self):
        with tempfile.TemporaryDirectory() as td:
            lp = Path(td) / 'ledger.json'
            ledger_fg.init_ledger(lp, max_requests=2, max_usd=5.0)
            transport, calls = make_fake_transport(GOOD_G3_KEEP)
            prov = g3_replan.ApiProvider3(
                purpose='fg3-g3dev-G3-codeonly', ledger_path=lp, transport=transport, allow_noncanonical=True,
            )
            pkt = g3_replan.build_packet(
                mode='codeonly', arm='G3-codeonly', statement='S', plan_text='P',
                task_id='lcb-atcoder-abc398_g', source=b'print(1)\n', seed=2109, draw_index=2,
            )
            out = prov('G3-codeonly-v1', pkt, Path(td) / 'ev')
            self.assertEqual(len(calls), 1)
            self.assertEqual(out['model'], 'test-model')
            ldata = json.loads(lp.read_text(encoding='utf-8'))
            row = ldata['requests'][0]
            self.assertEqual(row['purpose'], 'fg3-g3dev-G3-codeonly')
            self.assertEqual(row['kind'], 'g3-codeonly')
            self.assertEqual(row['arm'], 'G3-codeonly')
            self.assertEqual(row['seed'], 2109)
            self.assertEqual(row['draw_index'], 2)

    def test_runner_arm_to_trigger_binding(self):
        for arm, expected in (
            ('G3-replan', ('replan', 'strict')),
            ('G3-defer', ('replan', 'defer')),
            ('G3-refresh', ('refresh', 'strict')),
            ('G3-codeonly', ('codeonly', 'strict')),
        ):
            self.assertIn(arm, runner_fg.ARMS)
            self.assertEqual(runner_fg.G3_ARMS[arm], expected)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            for arm, (mode, policy) in runner_fg.G3_ARMS.items():
                good_spec = {
                    'arm': arm, 'seed': 2108,
                    'g3': {'trigger_policy': policy, 'draw_index': 2,
                           'provider': {'provider': 'fixed', 'text': GOOD_G3_RETAIN}},
                }
                gate, ctrl, lb = runner_fg._build_hooks(good_spec, td, td / arm, 'S', 'P', 'lcb-atcoder-t1')
                self.assertIsNone(gate)
                self.assertIsNone(lb)
                self.assertIsInstance(ctrl, g3_replan.GController3)
                self.assertEqual(ctrl.mode, mode)
                self.assertEqual(ctrl.trigger_policy, policy)
                self.assertEqual(ctrl.arm, arm)
                self.assertEqual(ctrl.seed, 2108)
                self.assertEqual(ctrl.draw_index, 2)

                # Mismatched trigger_policy MUST raise ValueError
                wrong_policy = 'defer' if policy == 'strict' else 'strict'
                bad_spec = good_spec | {'g3': {'trigger_policy': wrong_policy,
                                               'provider': {'provider': 'fixed', 'text': GOOD_G3_RETAIN}}}
                with self.assertRaises(ValueError):
                    runner_fg._build_hooks(bad_spec, td, td / (arm + '_bad'), 'S', 'P', 'lcb-atcoder-t1')


# ----------------------------------------------------------------------------- mocked end-to-end integration fixtures
class TestG3MockedIntegrationFixtures(unittest.TestCase):
    """End-to-end runner_fg.make_classes fixtures covering KEEP, defer, stalls, no-action exits, and budgets."""

    def _run_mocked(self, *, arm, script, provider, actions=20, repairs=3, passing_sources=('GOOD\n',)):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            mode, policy = runner_fg.G3_ARMS[arm]
            ctrl = g3_replan.GController3(
                mode=mode, provider=provider, statement='Given x, output GOOD.',
                plan_text='1. Print GOOD.', task_id='lcb-atcoder-test',
                out_dir=td_path / 'g3', trigger_policy=policy, arm=arm, seed=2108, draw_index=1,
            )
            attempts = []
            judge = _MockJudge(passing_sources)
            AgentCls, EnvCls = runner_fg.make_classes(
                _MockRuntime, judge=judge, task_id='lcb-atcoder-test', attempts=attempts,
                guidance_text='1. Print GOOD.', template='{{task}}\n{{guide}}', controller=ctrl,
            )
            budget = _MockBudget(actions=actions, repairs=repairs)
            env = EnvCls(budget=budget, deadline=time.monotonic() + 300.0)
            agent = AgentCls(script, env, instance_template='{{task}}')
            exit_info = agent.run('task')
            rec = ctrl.finalize(agent.messages, env.evidence)
            g3_json_path = td_path / 'g3' / 'g3.json'
            g3_artifact = json.loads(g3_json_path.read_text(encoding='utf-8')) if g3_json_path.is_file() else None
            return exit_info, rec, agent, env, g3_artifact

    def test_fixture_strict_active_and_keep_no_delivery(self):
        # 1) Active RETAIN delivers matched wrapper right after failing public test
        prov_ok = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN, cost_usd=0.014)
        exit_info, rec, agent, _, art = self._run_mocked(
            arm='G3-replan',
            script=['WRITE:BAD1\n', 'python -I /public/check.py',
                    'WRITE:GOOD\n', 'python -I /public/check.py',
                    'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'],
            provider=prov_ok,
        )
        self.assertEqual(exit_info['exit_status'], 'Submitted')
        self.assertTrue(rec['delivered'])
        self.assertFalse(rec['abstained'])
        self.assertEqual(rec['decision'], 'RETAIN')
        self.assertEqual(rec['defect_class'], 'IMPLEMENTATION')
        self.assertEqual(prov_ok.calls, 1)
        self.assertIn('[Plan review #1 after failed public test]', art['delivered_message'])
        self.assertTrue(any((m.get('extra') or {}).get('interrupt_type') == 'FG3-replan' for m in agent.messages))

        # 2) KEEP abstention delivers NOTHING (zero FG3 messages, no error, no retry on 2nd failure!)
        prov_keep = g3_replan.FixedProvider3(text=GOOD_G3_KEEP, cost_usd=0.012)
        exit_k, rec_k, agent_k, _, art_k = self._run_mocked(
            arm='G3-replan',
            script=['WRITE:BAD1\n', 'python -I /public/check.py',
                    'WRITE:BAD2\n', 'python -I /public/check.py',
                    'WRITE:GOOD\n', 'python -I /public/check.py',
                    'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'],
            provider=prov_keep,
        )
        self.assertEqual(exit_k['exit_status'], 'Submitted')
        self.assertEqual(prov_keep.calls, 1)
        self.assertTrue(rec_k['trigger_observed'])
        self.assertTrue(rec_k['frontier_requested'])
        self.assertTrue(rec_k['frontier_returned'])
        self.assertTrue(rec_k['abstained'])
        self.assertEqual(rec_k['abstention_reason'], 'keep_no_defect')
        self.assertFalse(rec_k['delivered'])
        self.assertEqual(rec_k['delivered_count'], 0)
        self.assertEqual(rec_k['decision'], 'KEEP')
        self.assertEqual(rec_k['defect_class'], 'NO_DEFECT')
        self.assertIsNone(rec_k['error'])
        self.assertIsNone(rec_k['error_category'])
        self.assertEqual(rec_k['later_public_failures'], 1)
        self.assertIsNone(art_k['delivered_message'])
        self.assertFalse(any((m.get('extra') or {}).get('interrupt_type', '').startswith('FG3') for m in agent_k.messages))

    def test_fixture_matched_delivery_across_replan_codeonly_refresh(self):
        # All 3 arms must deliver byte-identical local messages given the same frontier output,
        # while persisting strictly nested packets (refresh ⊂ codeonly ⊂ replan).
        delivered_msgs = {}
        packets = {}
        for arm in ('G3-replan', 'G3-codeonly', 'G3-refresh'):
            prov = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN, cost_usd=0.013)
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                mode, policy = runner_fg.G3_ARMS[arm]
                ctrl = g3_replan.GController3(
                    mode=mode, provider=prov, statement='Given x, output GOOD.',
                    plan_text='1. Print GOOD.', task_id='lcb-atcoder-test',
                    out_dir=td_path / 'g3', trigger_policy=policy, arm=arm, seed=2108, draw_index=1,
                )
                judge = _MockJudge(('GOOD\n',))
                AgentCls, EnvCls = runner_fg.make_classes(
                    _MockRuntime, judge=judge, task_id='lcb-atcoder-test', attempts=[],
                    guidance_text='1. Print GOOD.', template='{{task}}\n{{guide}}', controller=ctrl,
                )
                env = EnvCls(budget=_MockBudget(actions=20, repairs=3), deadline=time.monotonic() + 300.0)
                agent = AgentCls(
                    ['WRITE:BAD1\n', 'python -I /public/check.py',
                     'WRITE:GOOD\n', 'python -I /public/check.py',
                     'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'],
                    env, instance_template='{{task}}',
                )
                agent.run('task')
                art = json.loads((td_path / 'g3' / 'g3.json').read_text(encoding='utf-8'))
                pkt = json.loads((td_path / 'g3' / 'packet.json').read_text(encoding='utf-8'))
                delivered_msgs[arm] = art['delivered_message']
                packets[arm] = pkt['user_message']

        self.assertEqual(delivered_msgs['G3-replan'], delivered_msgs['G3-codeonly'])
        self.assertEqual(delivered_msgs['G3-replan'], delivered_msgs['G3-refresh'])
        self.assertNotIn('L001: BAD1', packets['G3-refresh'])
        self.assertIn('L001: BAD1', packets['G3-codeonly'])
        self.assertNotIn('STRUCTURED PUBLIC FAILURE EVIDENCE', packets['G3-codeonly'])
        self.assertIn('STRUCTURED PUBLIC FAILURE EVIDENCE', packets['G3-replan'])

    def test_fixture_defer_ignores_prefailure_format_error(self):
        # Pre-failure live-shape FormatError MUST NOT falsely fire defer on a normal post-failure read!
        prov = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        exit_info, rec, _, _, _ = self._run_mocked(
            arm='G3-defer',
            script=[
                {'format_error': True, 'finish_reason': 'length'},
                'WRITE:BAD1\n',
                'python -I /public/check.py',
                'cat /workspace/solution.py',  # 1st non-test read after failure #1 -> must NOT fire!
                'WRITE:GOOD\n',                # untested edit (2nd non-test action -> hash mismatch skips stall!)
                'python -I /public/check.py',  # public pass -> 0 frontier calls!
                'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT',
            ],
            provider=prov,
        )
        self.assertEqual(exit_info['exit_status'], 'Submitted')
        self.assertEqual(prov.calls, 0)
        self.assertFalse(rec['trigger_observed'])
        self.assertTrue(rec['deferred_passed_without_trigger'])

    def test_fixture_defer_self_recovery_and_second_failure(self):
        # 1) 1-retry self-recovery: 0 frontier calls!
        prov1 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        exit1, rec1, _, _, _ = self._run_mocked(
            arm='G3-defer',
            script=['WRITE:BAD1\n', 'python -I /public/check.py',
                    'WRITE:GOOD\n', 'python -I /public/check.py',
                    'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'],
            provider=prov1,
        )
        self.assertEqual(exit1['exit_status'], 'Submitted')
        self.assertEqual(prov1.calls, 0)
        self.assertFalse(rec1['trigger_observed'])
        self.assertTrue(rec1['deferred_passed_without_trigger'])

        # 2) Second failure fires with fresh candidate BAD2
        prov2 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        exit2, rec2, _, _, _ = self._run_mocked(
            arm='G3-defer',
            script=['WRITE:BAD1\n', 'python -I /public/check.py',
                    'WRITE:BAD2\n', 'python -I /public/check.py',
                    'WRITE:GOOD\n', 'python -I /public/check.py',
                    'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'],
            provider=prov2,
        )
        self.assertEqual(exit2['exit_status'], 'Submitted')
        self.assertEqual(prov2.calls, 1)
        self.assertIn('deferred_second_failure', rec2['trigger_reason'])
        self.assertEqual(rec2['trigger_action'], 4)
        self.assertEqual(rec2['trigger_candidate_sha256'], sha256_bytes(b'BAD2\n'))

    def test_fixture_defer_stall_exits_and_inline_format_error(self):
        # 1) Identical rewrite stall at action 3
        prov1 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        _, rec1, _, _, _ = self._run_mocked(
            arm='G3-defer',
            script=['WRITE:BAD1\n', 'python -I /public/check.py',
                    'WRITE:BAD1\n',
                    'WRITE:GOOD\n', 'python -I /public/check.py',
                    'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'],
            provider=prov1,
        )
        self.assertEqual(prov1.calls, 1)
        self.assertEqual(rec1['trigger_reason'], 'deferred_identical_rewrite_stall')
        self.assertEqual(rec1['trigger_action'], 3)

        # 2) Inline post-failure FormatError (length stop) caught via FGAgent.add_messages BEFORE RepeatedFormatError!
        prov2 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        exit2, rec2, agent2, _, _ = self._run_mocked(
            arm='G3-defer',
            script=[
                'WRITE:BAD1\n',
                'python -I /public/check.py',
                {'format_error': True, 'finish_reason': 'length'},
                'WRITE:GOOD\n',
                'python -I /public/check.py',
                'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT',
            ],
            provider=prov2,
        )
        self.assertEqual(exit2['exit_status'], 'Submitted')
        self.assertEqual(prov2.calls, 1)
        self.assertEqual(rec2['trigger_reason'], 'deferred_length_stop_stall')
        self.assertTrue(rec2['delivered'])
        # Delivered immediately after the FormatError message
        idx = rec2['delivered_message_index']
        self.assertEqual((agent2.messages[idx - 1].get('extra') or {}).get('interrupt_type'), 'FormatError')

        # 3) If FormatError immediately terminates with RepeatedFormatError (3rd consecutive FormatError),
        #    MUST NOT fire or spend a paid call after exit!
        prov3 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        exit3, rec3, _, _, _ = self._run_mocked(
            arm='G3-defer',
            script=[
                'WRITE:BAD1\n',
                'python -I /public/check.py',
                'WRITE:BAD2\n',  # untested edit -> skips stall on first two FormatErrors
                {'format_error': True, 'finish_reason': 'length'},
                {'format_error': True, 'finish_reason': 'length'},
                {'format_error': True, 'finish_reason': 'length'},  # triggers RepeatedFormatError exit
            ],
            provider=prov3,
        )
        self.assertEqual(exit3['exit_status'], 'RepeatedFormatError')
        self.assertEqual(prov3.calls, 0)
        self.assertFalse(rec3['delivered'])
        self.assertEqual(len(rec3['deferred_stall_skips']), 2)

        # 4) Two non-test read commands with unchanged candidate -> deferred_repeated_command_stall
        prov4 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        _, rec4, _, _, _ = self._run_mocked(
            arm='G3-defer',
            script=['WRITE:BAD1\n', 'python -I /public/check.py',
                    'cat /workspace/solution.py', 'cat /workspace/solution.py',
                    'WRITE:GOOD\n', 'python -I /public/check.py',
                    'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'],
            provider=prov4,
        )
        self.assertEqual(prov4.calls, 1)
        self.assertEqual(rec4['trigger_reason'], 'deferred_repeated_command_stall')

    def test_fixture_defer_no_action_exit(self):
        # Pure no-action steps + exit after failure #1 MUST NOT fire or read stale evidence!
        prov = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        exit_info, rec, _, _, _ = self._run_mocked(
            arm='G3-defer',
            script=[
                'WRITE:BAD1\n',
                'python -I /public/check.py',
                {'no_action': True, 'content': 'thinking step 1'},
                {'no_action': True, 'content': 'thinking step 2'},
            ],
            provider=prov,
        )
        self.assertEqual(exit_info['exit_status'], 'ScriptDone')
        self.assertEqual(prov.calls, 0)
        self.assertFalse(rec['trigger_observed'])
        self.assertTrue(rec['deferred_exited_without_trigger'])
        self.assertFalse(rec['deferred_passed_without_trigger'])

    def test_fixture_action_and_repair_budget_exhaustion(self):
        # 1) Action budget exhausted: only 1 action left (actions=3 of 4) -> blocked with no_local_budget, 0 API calls!
        prov1 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        _, rec1, _, _, _ = self._run_mocked(
            arm='G3-replan',
            actions=4,
            script=['NOOP', 'WRITE:BAD1\n', 'python -I /public/check.py', 'WRITE:GOOD\n'],
            provider=prov1,
        )
        self.assertEqual(prov1.calls, 0)
        self.assertTrue(rec1['trigger_observed'])
        self.assertEqual(rec1['error_category'], 'no_local_budget')
        self.assertFalse(rec1['delivered'])

        # 2) Exactly 2 actions left (actions=2 of 4) -> enough for write + check.py -> fires and passes!
        prov2 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        _, rec2, _, env2, _ = self._run_mocked(
            arm='G3-replan',
            actions=4,
            script=['WRITE:BAD1\n', 'python -I /public/check.py', 'WRITE:GOOD\n', 'python -I /public/check.py'],
            provider=prov2,
        )
        self.assertEqual(prov2.calls, 1)
        self.assertTrue(rec2['delivered'])
        self.assertTrue(rec2['public_pass_after'])
        self.assertEqual(env2.last_candidate, b'GOOD\n')

        # 3) Repair budget exhausted (3/3 repairs used, not currently repairing) -> blocked with no_repair_budget!
        prov3 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        ctrl3 = g3_replan.GController3(
            mode='replan', provider=prov3, statement='S', plan_text='P',
            task_id='t1', out_dir=Path(tempfile.mkdtemp(prefix='g3-rep-')), trigger_policy='strict',
        )
        b3 = _MockBudget(actions=20, repairs=3)
        b3.actions = 8
        b3.repairs = 3
        b3.repairing = False
        b3.failed_hash = sha256_bytes(b'BAD4\n')
        e3 = FakeEnv(b3, source=b'BAD4\n')
        a3 = FakeAgent(e3)
        self.assertTrue(ctrl3.on_public_result(
            result=make_result(source=b'BAD4\n'), source=b'BAD4\n',
            digest=sha256_bytes(b'BAD4\n'), budget=b3, deadline=e3.deadline,
        ))
        self.assertIsNone(ctrl3.deliver(a3))
        self.assertEqual(prov3.calls, 0)
        self.assertEqual(ctrl3.record['error_category'], 'no_repair_budget')

        # 4) Inside active 3rd repair group (repairs==3, repairing==True) -> edits still permitted -> fires!
        b3.repairing = True
        ok, cat, _ = g3_replan.check_local_budget_guard(b3, deadline=e3.deadline)
        self.assertTrue(ok)
        self.assertIsNone(cat)

        # 5) End-to-end RepairLimit exit with defer (repair_limit=1): fail #1 -> edit #1 (repair 1) -> fail #2 fires
        #    -> edit #2 raises RepairLimit because repair_limit=1 was already spent before fail #2!
        #    Budget guard MUST block before spending an API call!
        prov5 = g3_replan.FixedProvider3(text=GOOD_G3_RETAIN)
        exit5, rec5, _, _, _ = self._run_mocked(
            arm='G3-defer',
            actions=20,
            repairs=1,
            script=['WRITE:BAD1\n', 'python -I /public/check.py',
                    'WRITE:BAD2\n', 'python -I /public/check.py',
                    'WRITE:GOOD\n'],
            provider=prov5,
        )
        self.assertEqual(exit5['exit_status'], 'RepairLimit')
        self.assertEqual(prov5.calls, 0)
        self.assertEqual(rec5['error_category'], 'no_repair_budget')


# ----------------------------------------------------------------------------- defer simulator & plan_g3 tests
class TestG3DeferSimAndPlanG3(unittest.TestCase):
    def _write_fake_c_run(self, batch_dir: Path, *, run_id: str, task_id: str, seed: int,
                          events: list[dict], messages: list[dict], attempts: list[dict],
                          exit_status='submitted', n_repairs=0, hidden_status='pass'):
        rdir = batch_dir / run_id
        ag = rdir / f'agent-{run_id}'
        ag.mkdir(parents=True, exist_ok=True)
        write_json(rdir / 'result.json', {
            'run_id': run_id, 'task_id': task_id, 'arm': 'C', 'seed': seed, 'batch': batch_dir.name,
            'exit_status': exit_status, 'raw_exit_status': exit_status,
            'n_actions': len(events), 'n_repairs': n_repairs,
            'budgets': {'actions': 20, 'repairs': 3, 'seconds': 600},
        })
        (rdir / 'attempts.jsonl').write_text('\n'.join(json.dumps(a) for a in attempts) + ('\n' if attempts else ''),
                                             encoding='utf-8')
        write_json(ag / 'result.json', {'events': events, 'repairs': n_repairs})
        write_json(ag / 'trajectory.json', {'messages': messages})
        eval_dir = batch_dir / 'eval'
        eval_dir.mkdir(exist_ok=True)
        write_json(eval_dir / f'{run_id}.json', {'status': hidden_status, 'passed': 40 if hidden_status == 'pass' else 0, 'total': 40})

    def test_defer_sim_public_only_and_hidden_summary(self):
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / 'simbatch'
            h1, h2 = sha256_bytes(b'v1\n'), sha256_bytes(b'v2\n')

            # Run 1: 1-retry self-recovery -> strict fires at a2, defer saves call!
            att_fail1 = {'action': 2, 'source_sha256': h1, 'result': make_result(source=b'v1\n')}
            att_pass2 = {'action': 4, 'source_sha256': h2, 'result': make_result(status='pass', source=b'v2\n', passed=2, total=2)}
            self._write_fake_c_run(
                bdir, run_id='sim-abc100_a-C-s2108', task_id='lcb-atcoder-abc100_a', seed=2108,
                events=[
                    {'action': 1, 'command': "cat > /workspace/solution.py <<'PY'\nv1\nPY", 'source_sha256': h1},
                    {'action': 2, 'command': 'python -I /public/check.py', 'source_sha256': h1,
                     'recognized_public_test': True, 'public_status': 'candidate_failure'},
                    {'action': 3, 'command': "cat > /workspace/solution.py <<'PY'\nv2\nPY", 'source_sha256': h2},
                    {'action': 4, 'command': 'python -I /public/check.py', 'source_sha256': h2,
                     'recognized_public_test': True, 'public_status': 'pass'},
                    {'action': 5, 'command': 'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT', 'submitted': True},
                ],
                messages=[
                    {'role': 'system', 'content': 'sys'},
                    {'role': 'user', 'content': 'task'},
                    {'role': 'assistant', 'content': 'w1'}, {'role': 'user', 'content': 'ok'},
                    {'role': 'assistant', 'content': 'c1'}, {'role': 'user', 'content': att_fail1['result']['report']},
                    {'role': 'assistant', 'content': 'w2'}, {'role': 'user', 'content': 'ok'},
                    {'role': 'assistant', 'content': 'c2'}, {'role': 'user', 'content': 'PUBLIC TESTS: 2/2 passed'},
                    {'role': 'assistant', 'content': 'sub'}, {'role': 'exit', 'content': 'Submitted'},
                ],
                attempts=[att_fail1, att_pass2],
                n_repairs=1, hidden_status='pass',
            )

            # Run 2: Post-failure FormatError length-stop stall -> defer catches it at FormatError!
            self._write_fake_c_run(
                bdir, run_id='sim-abc100_b-C-s2108', task_id='lcb-atcoder-abc100_b', seed=2108,
                events=[
                    {'action': 1, 'command': "cat > /workspace/solution.py <<'PY'\nv1\nPY", 'source_sha256': h1},
                    {'action': 2, 'command': 'python -I /public/check.py', 'source_sha256': h1,
                     'recognized_public_test': True, 'public_status': 'candidate_failure'},
                ],
                messages=[
                    {'role': 'system', 'content': 'sys'},
                    {'role': 'user', 'content': 'task'},
                    {'role': 'assistant', 'content': 'w1'}, {'role': 'user', 'content': 'ok'},
                    {'role': 'assistant', 'content': 'c1'}, {'role': 'user', 'content': att_fail1['result']['report']},
                    {'role': 'user', 'content': 'Rejected: Expected exactly 1 action',
                     'extra': {'interrupt_type': 'FormatError',
                               'response': {'choices': [{'finish_reason': 'length'}]}}},
                    {'role': 'user', 'content': 'Rejected: Expected exactly 1 action',
                     'extra': {'interrupt_type': 'FormatError',
                               'response': {'choices': [{'finish_reason': 'length'}]}}},
                    {'role': 'exit', 'content': 'RepeatedFormatError'},
                ],
                attempts=[att_fail1],
                exit_status='agent_error', n_repairs=0, hidden_status='candidate_failure',
            )

            # Public-only run (join_hidden=False)
            rep_pub = g3_defer_sim.simulate_directories([bdir], join_hidden=False)
            self.assertNotIn('research_summary_only', rep_pub['unique_states'][0])
            u = rep_pub['unique_states_summary']
            self.assertEqual(u['total_runs'], 2)
            self.assertEqual(u['strict_fires'], 2)
            self.assertEqual(u['defer_fires'], 1)
            self.assertEqual(u['calls_saved_by_defer'], 1)
            self.assertEqual(u['calls_saved_pct_of_strict'], 50.0)
            self.assertEqual(u['budget_replay_parity_mismatches'], 0)
            by_key = {r['state_key']: r for r in rep_pub['unique_states']}
            self.assertTrue(by_key['abc100_a@2108']['call_saved_by_defer'])
            self.assertFalse(by_key['abc100_a@2108']['needs_live_defer_run'])
            self.assertTrue(by_key['abc100_b@2108']['needs_live_defer_run'])
            self.assertEqual(by_key['abc100_b@2108']['defer']['trigger_kind'], 'length_stop_stall')

            # Hidden-joined research summary + markdown rendering
            rep_hid = g3_defer_sim.simulate_directories([bdir], join_hidden=True)
            md = g3_defer_sim.render_markdown(rep_hid)
            self.assertIn('abc100_a@2108', md)
            self.assertIn('abc100_b@2108', md)
            self.assertIn('length_stop_stall', md)

    def test_plan_g3_emits_arms_distinct_purposes_and_repeated_draws(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            p1 = td_path / 'p1.json'
            p2 = td_path / 'p2.json'
            p1.write_text('{}', encoding='utf-8')
            p2.write_text('{}', encoding='utf-8')
            states_path = td_path / 'states.json'
            write_json(states_path, [
                {'task_id': 'lcb-atcoder-abc394_e', 'seed': 2109, 'plan': str(p1), 'role': 'C-fail'},
                {'task_id': 'abc397_b', 'seed': 2108, 'plan': str(p2), 'role': 'self-recover'},
            ])
            states = plan_g3.load_states(states_path, study=td_path)
            specs = plan_g3.build(
                'g3dev',
                states,
                plan_g3.DEFAULT_ARMS,
                study=td_path,
                repeat_states={'abc394_e@2109'},
                repeat_draws=3,
                require_plan_exists=True,
            )
            # abc394_e@2109: 5 frontier arms * 3 draws + 1 G2-sham = 16 specs
            # abc397_b@2108: 6 arms * 1 draw = 6 specs -> total 22 specs
            self.assertEqual(len(specs), 22)

            # Distinct per-arm provider purposes; NO hardcoded ledger_path
            purposes_by_arm = {}
            for s in specs:
                cfg = s.get('g3') or s.get('g2') or {}
                prov = cfg.get('provider')
                if prov is not None:
                    self.assertNotIn('ledger_path', prov)
                    purposes_by_arm.setdefault(s['arm'], set()).add(prov['purpose'])
            self.assertEqual(set(purposes_by_arm.keys()),
                             {'G3-replan', 'G3-defer', 'G3-refresh', 'G3-codeonly', 'G2-replan'})
            all_purposes = [next(iter(v)) for v in purposes_by_arm.values()]
            self.assertEqual(len(set(all_purposes)), 5, 'Each frontier arm must have a distinct purpose string')

            # Repeated draws have -d1/-d2/-d3 in run_id AND draw_index in g3 config
            rep_g3 = [s for s in specs if s['task_id'] == 'lcb-atcoder-abc394_e' and s['arm'] == 'G3-replan']
            self.assertEqual([s['run_id'] for s in rep_g3], [
                'g3dev-abc394_e-G3-replan-s2109-d1',
                'g3dev-abc394_e-G3-replan-s2109-d2',
                'g3dev-abc394_e-G3-replan-s2109-d3',
            ])
            self.assertEqual([s['g3']['draw_index'] for s in rep_g3], [1, 2, 3])

            # G2-replan repeated draws get separate cache_dir for draw > 1
            rep_g2 = [s for s in specs if s['task_id'] == 'lcb-atcoder-abc394_e' and s['arm'] == 'G2-replan']
            self.assertNotIn('cache_dir', rep_g2[0]['g2']['provider'])
            self.assertIn('api-d2', rep_g2[1]['g2']['provider']['cache_dir'])
            self.assertIn('api-d3', rep_g2[2]['g2']['provider']['cache_dir'])

            # Single-draw state uses clean run_id without -d1 suffix
            single_g3 = [s for s in specs if s['task_id'] == 'lcb-atcoder-abc397_b' and s['arm'] == 'G3-codeonly']
            self.assertEqual(len(single_g3), 1)
            self.assertEqual(single_g3[0]['run_id'], 'g3dev-abc397_b-G3-codeonly-s2108')
            self.assertEqual(single_g3[0]['g3']['draw_index'], 1)
            self.assertEqual(single_g3[0]['role'], 'self-recover')

            # Every emitted spec cleanly passes runner_fg._build_hooks with fixed provider override!
            for s in specs:
                test_s = json.loads(json.dumps(s))
                if 'g3' in test_s:
                    test_s['g3']['provider'] = {'provider': 'fixed', 'text': GOOD_G3_RETAIN}
                elif 'g2' in test_s and 'provider' in test_s['g2']:
                    test_s['g2']['provider'] = {'provider': 'fixed', 'text': GOOD_G3_RETAIN}
                _, ctrl, _ = runner_fg._build_hooks(test_s, td_path, td_path / 'out' / s['run_id'], 'S', 'P', s['task_id'])
                self.assertIsNotNone(ctrl)


if __name__ == '__main__':
    unittest.main()
