"""Offline tests (no GPU, no network, no Docker) for the F/G ledger and the G controller."""
import hashlib
import json
import math
import tempfile
import time
import unittest
from pathlib import Path

from fg import g_replan, ledger_fg

STATEMENT = 'Given N, print N+1.\n\nConstraints: 1 <= N <= 10^5'
PLAN = '## Observations\n1. Add one.\n## Solution sketch\n1. "Add one." Read N, print N+1. O(1).'
SOURCE = b'n=int(input())\nprint(n)\n'
RESULT = {'suite': 'public', 'status': 'candidate_failure', 'passed': 0, 'total': 2,
          'code_sha256': hashlib.sha256(SOURCE).hexdigest(),
          'time_limit_s': 6.0, 'cases': [{'name': '01', 'verdict': 'WA', 'time_s': 0.02},
                                         {'name': '02', 'verdict': 'WA', 'time_s': 0.02}],
          'first_failure': {'name': '01', 'verdict': 'WA'},
          'report': 'PUBLIC TESTS: 0/2 passed\nFirst failure: case 01: WA\n--- input ---\n3\n--- expected ---\n4\n'
                    '--- actual ---\n3\n'}
GOOD_REPLAN = ('## Diagnosis\nThe program prints N instead of N+1 (line 2). High confidence.\n## Decision\nRETAIN\n'
               '## Plan to implement now\n1. Read N.\n2. Print N+1 (FIX): the program prints n; print n+1.\n'
               '## Check\nInput 3 gives 4. O(1).\n')
GOOD_DIAG = ('## Observed failure\nCase 01 expected 4, got 3.\n## Likely cause\nprint(n) omits +1.\n'
             '## Repair direction\nPrint n+1.\n## Verification target\nRerun the public tests.\n')


class FakeBudget:
    def __init__(self, actions=2, action_limit=20, repairs=0, repair_limit=3):
        self.actions, self.action_limit, self.repairs, self.repair_limit = actions, action_limit, repairs, repair_limit


class FakeEnv:
    def __init__(self):
        self.budget, self.deadline = FakeBudget(), time.monotonic() + 500


class FakeAgent:
    def __init__(self):
        self.env, self.messages, self._start_time = FakeEnv(), [], time.time()

    def add_messages(self, *messages):
        self.messages.extend(messages)
        return list(messages)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.path = self.dir / 'ledger.json'
        ledger_fg.init_ledger(self.path, max_requests=2, max_usd=1.0)

    def fake(self, body, timeout):
        return ({'model': 'gpt-x', 'usage': {'prompt_tokens': 100, 'completion_tokens': 50},
                 'choices': [{'message': {'content': 'ok'}, 'finish_reason': 'stop'}]}, 'req-1', 200)

    def call(self, **kw):
        return ledger_fg.api_chat(messages=[{'role': 'user', 'content': 'hi'}], entry={'kind': 't'},
                                  ledger_path=self.path, allow_noncanonical=True, transport=self.fake,
                                  max_completion_tokens=kw.get('mct', 1000))

    def test_caps_and_counting(self):
        self.call()
        self.call()
        with self.assertRaises(ledger_fg.LedgerRefusal):
            self.call()
        data = json.loads(self.path.read_text())
        self.assertEqual([r['state'] for r in data['requests']], ['completed', 'completed'])

    def test_failed_request_stays_counted(self):
        def boom(body, timeout):
            raise OSError('down')
        with self.assertRaises(Exception):
            ledger_fg.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={}, ledger_path=self.path,
                               allow_noncanonical=True, transport=boom)
        data = json.loads(self.path.read_text())
        self.assertEqual(data['requests'][0]['state'], 'transport_error')
        self.call()
        with self.assertRaises(ledger_fg.LedgerRefusal):
            self.call()

    def test_missing_ledger_never_defaults(self):
        with self.assertRaises(ledger_fg.LedgerRefusal):
            ledger_fg.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={},
                               ledger_path=self.dir / 'absent.json', allow_noncanonical=True, transport=self.fake)

    def test_tampered_caps_rejected_under_lock(self):
        data = json.loads(self.path.read_text())
        for bad in (float('nan'), 1e9, True):
            data['max_usd'] = bad
            self.path.write_text(json.dumps(data))
            with self.assertRaises(ledger_fg.LedgerRefusal):
                self.call()
        data['max_usd'] = 1.0
        data['max_requests'] = 41
        self.path.write_text(json.dumps(data))
        with self.assertRaises(ledger_fg.LedgerRefusal):
            self.call()

    def test_noncanonical_requires_fake_transport_and_init_caps(self):
        with self.assertRaises(ledger_fg.LedgerRefusal):
            ledger_fg.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={}, ledger_path=self.path,
                               allow_noncanonical=True)
        with self.assertRaises(ledger_fg.LedgerRefusal):
            ledger_fg.FGLedger(self.path)  # not canonical
        with self.assertRaises(ledger_fg.LedgerRefusal):
            ledger_fg.init_ledger(self.dir / 'x.json', max_requests=41)
        with self.assertRaises(ledger_fg.LedgerRefusal):
            ledger_fg.init_ledger(self.dir / 'y.json', max_usd=math.inf)

    def test_malformed_rows_fail_closed(self):
        self.call()
        data = json.loads(self.path.read_text())
        data['requests'][0]['usage'] = {'prompt_tokens': float('nan'), 'completion_tokens': 'x'}
        self.path.write_text(json.dumps(data))
        self.call()  # malformed usage -> charged at its bound, still allowed under $1
        data = json.loads(self.path.read_text())
        data['max_requests'] = 3
        data['requests'][0]['bound_usd_conservative'] = float('nan')
        self.path.write_text(json.dumps(data))
        with self.assertRaises(ledger_fg.LedgerRefusal):
            self.call()

    def test_dollar_bound(self):
        small = self.dir / 'small.json'
        ledger_fg.init_ledger(small, max_requests=5, max_usd=0.1)
        with self.assertRaises(ledger_fg.LedgerRefusal):  # 8000 completion tokens x $60/M = $0.48 > $0.10
            ledger_fg.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={}, ledger_path=small,
                               allow_noncanonical=True, transport=self.fake, max_completion_tokens=8000)
        self.assertEqual(json.loads(small.read_text())['requests'], [])


class GTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def controller(self, mode, provider):
        return g_replan.GController(mode=mode, provider=provider, statement=STATEMENT, plan_text=PLAN,
                                    task_id='t', out_dir=self.dir / mode)

    def trigger(self, ctrl, result=RESULT, source=SOURCE):
        return ctrl.on_public_result(result=result, source=source, digest='d', budget=FakeBudget(),
                                     deadline=time.monotonic() + 500)

    def test_packet_contents_by_mode(self):
        full = g_replan.build_packet(mode='replan', statement=STATEMENT, plan_text=PLAN, task_id='t', source=SOURCE,
                                     result=RESULT, budget_state={'actions_used': 2, 'action_limit': 20})
        for needle in ('IMPLEMENTATION PLAN', 'TESTED PROGRAM', 'PUBLIC TEST REPORT', 'PER-CASE RESULTS',
                       'STATIC FACTS', 'LOCAL STATE', 'print(n)'):
            self.assertIn(needle, full['user_message'])
        refresh = g_replan.build_packet(mode='refresh', statement=STATEMENT, plan_text=PLAN, task_id='t')
        for needle in ('TESTED PROGRAM', 'PUBLIC TEST REPORT', 'print(n)', '--- expected ---'):
            self.assertNotIn(needle, refresh['user_message'])
        self.assertIn('IMPLEMENTATION PLAN', refresh['user_message'])

    def test_validation_and_decision(self):
        self.assertEqual(g_replan.validate('G-replan-v2', GOOD_REPLAN), [])
        self.assertEqual(g_replan.parse_decision(GOOD_REPLAN), 'RETAIN')
        bad = GOOD_REPLAN.replace('RETAIN', 'KEEP')
        self.assertIn('no RETAIN/REVISE/REPLACE decision', g_replan.validate('G-replan-v2', bad))
        code = GOOD_REPLAN + '\n```python\nprint(1)\n```\n'
        self.assertTrue(any('fenced' in p for p in g_replan.validate('G-replan-v2', code)))
        self.assertEqual(g_replan.validate('G-diagnosis-v2', GOOD_DIAG), [])
        swapped = GOOD_REPLAN.replace('## Diagnosis', '## Tmp').replace('## Decision', '## Diagnosis').replace(
            '## Tmp', '## Decision')
        self.assertIn('headings out of order', g_replan.validate('G-replan-v2', swapped))

    def test_trigger_once_and_qualification(self):
        ctrl = self.controller('replan', g_replan.FixedProvider(GOOD_REPLAN))
        passing = dict(RESULT, status='pass')
        self.assertFalse(self.trigger(ctrl, result=passing))
        self.assertFalse(self.trigger(ctrl, source=b'  '))
        infra = dict(RESULT, status='infrastructure_error')
        self.assertFalse(self.trigger(ctrl, result=infra))
        self.assertFalse(self.trigger(ctrl, result=dict(RESULT, code_sha256=None)))   # judged hash required
        self.assertFalse(self.trigger(ctrl, result=dict(RESULT, code_sha256='0' * 64)))  # and must match
        self.assertTrue(self.trigger(ctrl))
        self.assertFalse(self.trigger(ctrl))
        self.assertEqual(ctrl.record['later_public_failures'], 1)

    def test_deliver_replan_suspends_clock_and_records(self):
        ctrl = self.controller('replan', g_replan.FixedProvider(GOOD_REPLAN, delay=0.2))
        self.trigger(ctrl)
        agent = FakeAgent()
        deadline, start = agent.env.deadline, agent._start_time
        added = ctrl.deliver(agent)
        self.assertEqual(len(added), 1)
        msg = agent.messages[0]['content']
        self.assertIn('[Plan review after the failed test]', msg)
        self.assertIn(g_replan.PROCEDURE_TAIL, msg)
        self.assertIn('18 actions left', msg)
        self.assertGreaterEqual(agent.env.deadline - deadline, 0.19)
        self.assertGreaterEqual(agent._start_time - start, 0.19)
        self.assertEqual(ctrl.record['decision'], 'RETAIN')
        self.assertIn(g_replan.DECISION_LINE['RETAIN'], msg)       # one harness-rendered instruction line
        self.assertNotIn('## Decision', msg)                        # the decision word is metadata
        self.assertIn('## Plan to implement now', msg)
        self.assertTrue(ctrl.record['delivered'])
        self.assertIsNone(ctrl.pending)
        self.assertIsNone(ctrl.deliver(agent))  # at most once

    def test_invalid_or_failed_provider_falls_back_silently(self):
        for provider in (g_replan.FixedProvider('no headings'), g_replan.FixedProvider(error=('timeout', 'x'))):
            ctrl = self.controller('replan', provider)
            self.trigger(ctrl)
            agent = FakeAgent()
            self.assertIsNone(ctrl.deliver(agent))
            self.assertEqual(agent.messages, [])
            self.assertFalse(ctrl.record['delivered'])
            self.assertIsNotNone(ctrl.record['error_category'])

    def test_sham_needs_no_provider(self):
        ctrl = self.controller('sham', None)
        self.trigger(ctrl)
        agent = FakeAgent()
        ctrl.deliver(agent)
        self.assertIn('[Review checkpoint]', agent.messages[0]['content'])
        self.assertFalse(ctrl.record['frontier_requested'])

    def test_no_action_left(self):
        ctrl = self.controller('replan', g_replan.FixedProvider(GOOD_REPLAN))
        self.trigger(ctrl)
        agent = FakeAgent()
        agent.env.budget.actions = 20
        self.assertIsNone(ctrl.deliver(agent))
        self.assertEqual(ctrl.record['error_category'], 'no_local_budget')

    def test_cache_binds_evidence(self):
        inner = g_replan.FixedProvider(GOOD_REPLAN)
        cached = g_replan.CachedProvider(inner, self.dir / 'cache')
        packet = g_replan.build_packet(mode='replan', statement=STATEMENT, plan_text=PLAN, task_id='t', source=SOURCE,
                                       result=RESULT, budget_state={})
        first = cached('G-replan-v2', packet, self.dir / 'e1')
        again = cached('G-replan-v2', g_replan.build_packet(mode='replan', statement=STATEMENT, plan_text=PLAN,
                                                            task_id='t', source=SOURCE, result=RESULT,
                                                            budget_state={}), self.dir / 'e2')
        self.assertEqual(inner.calls, 1)
        self.assertTrue(again['provider'].startswith('replay:'))
        self.assertEqual(first['text'], again['text'])
        other = g_replan.build_packet(mode='replan', statement=STATEMENT, plan_text=PLAN, task_id='t',
                                      source=SOURCE + b'#', result=RESULT, budget_state={})
        cached('G-replan-v2', other, self.dir / 'e3')
        self.assertEqual(inner.calls, 2)
        frozen = g_replan.CachedProvider(inner, self.dir / 'cache', allow_new=False)
        with self.assertRaises(g_replan.GFailure):
            frozen('G-replan-v2', g_replan.build_packet(mode='replan', statement=STATEMENT + '!', plan_text=PLAN,
                                                        task_id='t', source=SOURCE, result=RESULT, budget_state={}),
                   self.dir / 'e4')

    def test_refresh_cache_ignores_candidate(self):
        inner = g_replan.FixedProvider(GOOD_REPLAN)
        cached = g_replan.CachedProvider(inner, self.dir / 'cache2')
        p1 = g_replan.build_packet(mode='refresh', statement=STATEMENT, plan_text=PLAN, task_id='t')
        p2 = g_replan.build_packet(mode='refresh', statement=STATEMENT, plan_text=PLAN, task_id='t')
        cached('G-refresh-v2', p1, self.dir / 'r1')
        cached('G-refresh-v2', p2, self.dir / 'r2')
        self.assertEqual(inner.calls, 1)

    def test_prompts_forbid_code_and_keep_headings(self):
        for pid, text in g_replan.PROMPTS.items():
            for heading in g_replan.HEADINGS[pid]:
                self.assertIn(heading, text)
            self.assertIn('no complete program', text)


if __name__ == '__main__':
    unittest.main()
