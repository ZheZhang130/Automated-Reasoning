"""Offline C+ tests. The scripted smoke uses the production runner and its real FG hooks."""
import concurrent.futures
import json
import os
import tempfile
import threading
import time
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fg import g3_replan
from fg.test_g3 import _MockBudget, _MockJudge, _MockRuntime, make_result
from guided_agent import guidance, providers
from guided_agent.common import read_json, sha256_bytes, sha256_text, write_json

from . import c_plus, ledger_h, runner_c_plus

TASK = 'lcb-atcoder-test'
STATEMENT = 'Read an integer and print its square.\n'
ORIGINAL = '## Observations\nMultiplication yields the square.\n\n## Solution sketch\n1. Read n and print n*n.\n'
REVISION = 'REVISE\n1. Read the integer n.\n2. Output its product with itself, including for n = 0.'
SOURCE = b'CANDIDATE_SENTINEL'
CHECK = 'python -I /public/check.py'


def _scripted_run(bundle, agent_dir, model, profile, *, seed, actions, repairs, seconds):
    # backend.bound_run binds these two names exactly as it does for the frozen bytecode.
    env = globals()['Environment'](budget=_MockBudget(actions, repairs), deadline=time.monotonic() + seconds)
    script = ['WRITE:bad', CHECK, 'WRITE:also bad', CHECK, 'WRITE:good', CHECK,
              'COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT']
    agent = globals()['Agent'](script, env, instance_template='{{task}}')
    status = agent.run(task=read_json(bundle / 'task.json')['statement'])
    write_json(agent_dir / 'trajectory.json', {'messages': agent.messages, 'template': agent.instance_template_used,
                                               'model': model, 'profile': profile, 'seed': seed})
    (agent_dir / 'solution.py').write_bytes(env.last_candidate)
    frozen = {'status': status['exit_status'], 'actions': env.budget.actions, 'repairs': env.budget.repairs,
              'events': env.evidence}
    write_json(agent_dir / 'result.json', frozen)
    return frozen


class FakeTransport:
    def __init__(self, content='KEEP', finish_reason='stop'):
        self.content = content
        self.finish_reason = finish_reason
        self.calls = []

    def __call__(self, body, timeout):
        self.calls.append((body, timeout))
        return ({
            'model': 'gpt-6.2-sol-observed', 'reasoning_effort': 'medium', 'id': 'chatcmpl-H1-fixture',
            'choices': [{'finish_reason': self.finish_reason, 'message': {'content': self.content}}],
            'usage': {'prompt_tokens': 100, 'completion_tokens': 20,
                      'prompt_tokens_details': {'cached_tokens': 12},
                      'completion_tokens_details': {'reasoning_tokens': 7}},
        }, 'req-H1-fixture', 200)


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.study = Path(temp.name).resolve()
        env = patch.dict(os.environ, {'CSC2108_STUDY_ROOT': str(self.study), 'CSC2108_LEDGER_PROFILE': 'h1'})
        env.start()
        self.addCleanup(env.stop)
        self.ledger = ledger_h.H1Ledger()
        self.ledger.initialize()
        self.transport = FakeTransport()

    def controller(self, transport=None, **overrides):
        opts = dict(statement=STATEMENT, plan_text=ORIGINAL, task_id=TASK, seed=2108, study=self.study,
                    purpose='fixture', transport=self.transport if transport is None else transport)
        return c_plus.CPlusController(**(opts | overrides))

    def agent(self, *, actions=2, repairs=0, repairing=False, deadline=None):
        budget = _MockBudget()
        budget.actions, budget.repairs, budget.repairing = actions, repairs, repairing
        end = time.monotonic() + 60 if deadline is None else deadline
        return _MockRuntime.Agent([], _MockRuntime.Environment(budget=budget, deadline=end))

    def arm(self, controller, agent, *, source=SOURCE, status='candidate_failure', verdict='WA', **fields):
        result = make_result(status=status, source=source, verdict=verdict, passed=0, total=2)
        return controller.on_public_result(result=result | fields, source=source, digest=sha256_bytes(source),
                                           budget=agent.env.budget, deadline=agent.env.deadline)

    def ledger_rows(self):
        return read_json(self.ledger.path)['requests']

    def api_chat(self, task, **overrides):
        options = dict(messages=c_plus.frontier_messages(STATEMENT, ORIGINAL),
                       entry={'stage': 'post_public_failure', 'purpose': 'fixture'},
                       identity={'task': task}, max_completion_tokens=c_plus.REPLAN_CAP,
                       timeout=c_plus.REPLAN_TIMEOUT, transport=self.transport)
        return ledger_h.api_chat(**(options | overrides))


class TriggerAndDelivery(Fixture):
    def test_first_qualifying_failure_matches_g3_and_pass_does_not_trigger(self):
        for status, verdict, fields, expected in (
            ('pass', None, {}, False),
            ('infrastructure_error', None, {}, False),
            ('candidate_failure', 'WA', {'suite': 'hidden'}, False),
            ('candidate_failure', 'WA', {'code_sha256': 'wrong'}, False),
            ('candidate_failure', 'WA', {'code_sha256': None}, False),
            ('candidate_failure', 'WA', {}, True),
            ('candidate_failure', 'RE', {}, True),
            ('candidate_failure', 'TLE', {}, True),
            ('candidate_failure', 'CE', {}, True),
        ):
            with self.subTest(status=status, verdict=verdict, fields=fields):
                agent, ctrl = self.agent(), self.controller()
                reference = g3_replan.GController3(
                    mode='replan', provider=None, statement=STATEMENT, plan_text=ORIGINAL,
                    task_id=TASK, out_dir=self.study,
                )
                self.assertEqual(self.arm(ctrl, agent, status=status, verdict=verdict, **fields), expected)
                self.assertEqual(self.arm(reference, agent, status=status, verdict=verdict, **fields), expected)
                if not expected:
                    self.assertIsNone(ctrl.deliver(agent))
                    self.assertFalse(ctrl.record['frontier_requested'])
        self.assertEqual(self.transport.calls, [])

    def test_budget_guards_consume_the_first_slot_and_allow_open_repair(self):
        for options, category in (
            ({'actions': 19}, 'no_local_budget'),
            ({'repairs': 3}, 'no_repair_budget'),
            ({'deadline': time.monotonic() - 1}, 'no_time_budget'),
        ):
            with self.subTest(category=category):
                ctrl, agent = self.controller(), self.agent(**options)
                self.assertTrue(self.arm(ctrl, agent))
                self.assertIsNone(ctrl.deliver(agent))
                self.assertEqual(ctrl.record['decision'], 'GUARD_SKIPPED')
                self.assertEqual(ctrl.record['error_category'], category)
                self.assertFalse(self.arm(ctrl, self.agent()))
        self.assertEqual(self.ledger_rows(), [])
        ctrl, agent = self.controller(), self.agent(repairs=3, repairing=True)
        self.assertTrue(self.arm(ctrl, agent))
        ctrl.deliver(agent)
        self.assertEqual(ctrl.record['decision'], 'KEEP')
        self.assertEqual(len(self.transport.calls), 1)

    def test_prompt_contains_only_original_inputs_and_generic_notice(self):
        ctrl, agent = self.controller(), self.agent()
        agent.add_messages({'role': 'user', 'content': 'TRANSCRIPT_SENTINEL'})
        markers = {
            'report': 'REPORT_SENTINEL', 'expected': 'EXPECTED_SENTINEL', 'actual': 'ACTUAL_SENTINEL',
            'stderr': 'Traceback STDERR_SENTINEL', 'input': 'INPUT_SENTINEL', 'spec': 'SPEC_SENTINEL',
            'hidden': 'HIDDEN_SENTINEL', 'line_numbered': 'L01: NUMBERED_SENTINEL',
            'verifier': 'VERIFIER_SENTINEL',
        }
        self.assertTrue(self.arm(ctrl, agent, **markers, first_failure={'verdict': 'WA', **markers}))
        ctrl.deliver(agent)
        body, timeout = self.transport.calls[0]
        self.assertEqual(body, {'model': 'gpt-6.2-sol', 'max_completion_tokens': 6000, 'reasoning_effort': 'medium',
                                'messages': c_plus.frontier_messages(STATEMENT, ORIGINAL)})
        self.assertEqual(timeout, 300)
        serialized = json.dumps(body)
        self.assertIn('encountered a failure on public tests', serialized)
        self.assertIn(STATEMENT, body['messages'][1]['content'])
        self.assertIn(ORIGINAL, body['messages'][1]['content'])
        for marker in [*markers.values(), SOURCE.decode(), 'TRANSCRIPT_SENTINEL']:
            self.assertNotIn(marker, serialized)

    def test_clock_wait_excluded_and_action_and_repair_counters_preserved(self):
        transport = FakeTransport(REVISION)
        ctrl, agent = self.controller(transport), self.agent()
        self.arm(ctrl, agent)
        deadline, start = agent.env.deadline, agent._start_time
        with patch.object(c_plus, 'time', SimpleNamespace(
            monotonic=iter([100.0, 107.0]).__next__, time=iter([200.0, 207.0]).__next__,
        )):
            ctrl.deliver(agent)
        self.assertEqual(agent.env.deadline, deadline + 7)
        self.assertEqual(agent._start_time, start + 7)
        self.assertEqual(ctrl.record['frontier_wait_seconds'], 7)
        self.assertEqual((agent.env.budget.actions, agent.env.budget.repairs), (2, 0))
        self.assertEqual(ctrl.record['decision'], 'REVISED')
        self.assertEqual(agent.messages[0]['content'], g3_replan.DELIVERY_G3_MATCHED.format(
            index=1, actions_left=18, body=REVISION.split('\n', 1)[1],
        ))

    def test_keep_unusable_and_revisions(self):
        for i, (text, finish, decision) in enumerate((
            (' KEEP\n', 'stop', 'KEEP'), ('', 'stop', 'UNUSABLE'), (None, 'stop', 'UNUSABLE'),
            ('Maybe revise', 'stop', 'UNUSABLE'), ('KEEP\n1. Something else.', 'stop', 'UNUSABLE'),
            ('REVISE', 'stop', 'UNUSABLE'), ('REVISE\nPlan without numbered steps', 'stop', 'UNUSABLE'),
            (REVISION, 'length', 'UNUSABLE'), (REVISION, 'stop', 'REVISED'),
            (REVISION.replace('REVISE', 'REPLACE'), 'stop', 'REVISED'),
        )):
            with self.subTest(text=text, finish=finish):
                ctrl, agent = self.controller(FakeTransport(text, finish), seed=i), self.agent()
                self.arm(ctrl, agent)
                ctrl.deliver(agent)
                self.assertEqual(ctrl.record['decision'], decision)
                self.assertEqual(len(agent.messages), int(decision == 'REVISED'))
                self.assertEqual(ctrl.record['delivered'], decision == 'REVISED')
                self.assertFalse(self.arm(ctrl, agent, source=b'later candidate'))
                self.assertIsNone(ctrl.deliver(agent))
        self.assertEqual(len(self.ledger_rows()), 10)


class LedgerAndResume(Fixture):
    def test_metering_rates_stage_and_exact_request_id(self):
        ctrl, agent = self.controller(), self.agent()
        self.arm(ctrl, agent)
        ctrl.deliver(agent)
        row, = self.ledger_rows()
        self.assertEqual(row['request_id'], 'req-H1-fixture')
        self.assertEqual(row['response_id'], 'chatcmpl-H1-fixture')
        self.assertEqual(row['observed_model'], 'gpt-6.2-sol-observed')
        self.assertEqual(row['observed_reasoning_effort'], 'medium')
        self.assertEqual(row['token_usage'], {'input_tokens': 100, 'cached_input_tokens': 12,
                                            'output_tokens': 20, 'reasoning_tokens': 7})
        self.assertEqual(row['stage'], 'post_public_failure')
        self.assertEqual(row['purpose'], 'fixture')
        self.assertEqual(row['cost_usd_standard'], (100 * providers.PRICE_STANDARD['input']
                                                   + 20 * providers.PRICE_STANDARD['output']) / 1e6)
        self.assertEqual(row['cost_usd_conservative'], (100 * providers.PRICE_CONSERVATIVE['input']
                                                       + 20 * providers.PRICE_CONSERVATIVE['output']) / 1e6)
        self.assertGreater(row['bound_usd_conservative'], row['cost_usd_conservative'])
        self.assertEqual(ctrl.record['raw_response_sha256'], sha256_text('KEEP'))
        self.assertEqual(ctrl.record['prompt_sha256'], c_plus.PROMPT_SHA256)

    def test_request_ceiling_and_dollar_ceiling(self):
        doc = read_json(self.ledger.path)
        self.assertEqual((doc['max_requests'], doc['max_conservative_usd']), (350, 60.0))
        rows = [{'state': 'pending', 'bound_usd_conservative': 0.001} for _ in range(349)]
        write_json(self.ledger.path, doc | {'requests': rows})
        self.api_chat('request-350')
        with self.assertRaisesRegex(ledger_h.LedgerRefusal, '350'):
            self.api_chat('request-351')
        self.assertEqual(len(self.ledger_rows()), 350)

        write_json(self.ledger.path, doc | {'requests': [{'state': 'pending', 'bound_usd_conservative': 59.65}]})
        with self.assertRaisesRegex(ledger_h.LedgerRefusal, 'spending ceiling'):
            self.api_chat('dollar-denied')
        self.assertEqual(len(self.transport.calls), 1)
        for caps in ({'max_requests': 351}, {'max_conservative_usd': 60.01},
                     {'max_conservative_usd': float('nan')}, {'max_requests': True}):
            write_json(self.ledger.path, doc | caps)
            with self.assertRaises(ledger_h.LedgerRefusal):
                self.api_chat('invalid-cap')
        self.assertFalse(self.ledger.path.with_name(self.ledger.path.name + '.lock').exists())

    def test_distinguishes_refusal_provider_failure_and_unusable_output(self):
        def broken(body, timeout):
            raise TimeoutError('offline fixture')
        ctrl, agent = self.controller(broken), self.agent()
        self.arm(ctrl, agent)
        ctrl.deliver(agent)
        self.assertEqual(ctrl.record['error_category'], 'provider_failure')
        row, = self.ledger_rows()
        self.assertEqual(row['state'], 'provider_error')
        self.assertEqual(ctrl.record['cost_usd_conservative'], row['bound_usd_conservative'])

        doc = read_json(self.ledger.path)
        write_json(self.ledger.path, doc | {'max_requests': 1})
        ctrl = self.controller(seed=2109)
        self.arm(ctrl, agent)
        ctrl.deliver(agent)
        self.assertEqual(ctrl.record['error_category'], 'ledger_refusal')
        self.assertFalse(ctrl.record['delivered'])
        self.assertEqual(self.transport.calls, [])
        self.assertEqual(len(self.ledger_rows()), 1)

    def test_resume_uses_exact_binding_after_restart_and_detects_tampering(self):
        outcomes = []
        for _ in range(2):
            ctrl, agent = self.controller(), self.agent()
            self.arm(ctrl, agent)
            ctrl.deliver(agent)
            outcomes.append(ctrl.record)
        first, second = outcomes
        self.assertEqual(first['resume_key'], second['resume_key'])
        self.assertEqual(first['request_id'], second['request_id'])
        self.assertFalse(first['cache_hit'])
        self.assertTrue(second['cache_hit'])
        self.assertEqual(second['new_spend_usd'], 0.0)
        self.assertEqual(second['new_reservation_usd'], 0.0)
        self.assertEqual(len(self.transport.calls), 1)
        self.assertEqual(len(self.ledger_rows()), 1)

        for seed, plan, action in ((2109, ORIGINAL, 2), (2108, ORIGINAL + '\n', 2), (2108, ORIGINAL, 3)):
            ctrl, agent = self.controller(seed=seed, plan_text=plan), self.agent(actions=action)
            self.arm(ctrl, agent)
            ctrl.deliver(agent)
            self.assertFalse(ctrl.record['cache_hit'])
        self.assertEqual(len(self.transport.calls), 4)

        doc = read_json(self.ledger.path)
        doc['requests'][0]['text'] = 'tampered'
        write_json(self.ledger.path, doc)
        ctrl, agent = self.controller(), self.agent()
        self.arm(ctrl, agent)
        ctrl.deliver(agent)
        self.assertEqual(ctrl.record['error_category'], 'ledger_refusal')
        self.assertEqual(len(self.transport.calls), 4)

    def test_concurrent_pending_claim_prevents_a_duplicate(self):
        started, release = threading.Event(), threading.Event()

        def slow(body, timeout):
            started.set()
            if not release.wait(10):
                raise TimeoutError('fixture wait expired')
            return self.transport(body, timeout)

        with concurrent.futures.ThreadPoolExecutor() as pool:
            first = pool.submit(self.api_chat, 'same', transport=slow)
            try:
                self.assertTrue(started.wait(10))
                replay = self.api_chat('same', transport=slow)
                self.assertEqual(replay['state'], 'pending')
                self.assertTrue(replay['cache_hit'])
                self.assertEqual(replay['new_reservation_usd'], 0.0)
            finally:
                release.set()
            self.assertEqual(first.result(timeout=10)['state'], 'completed')
        self.assertEqual(len(self.transport.calls), 1)
        self.assertEqual(len(self.ledger_rows()), 1)

    def test_no_retry_after_uncertain_transport_outcome(self):
        def interrupted(body, timeout):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.api_chat('pending', transport=interrupted)
        replay = self.api_chat('pending')
        self.assertEqual(replay['state'], 'pending')
        self.assertTrue(replay['cache_hit'])
        self.assertEqual(self.transport.calls, [])

    def test_protected_roots_and_missing_ledger_fail_closed(self):
        for name in ('final-study', 'fg3-study', 'fg3-historical-bench-study'):
            protected = self.study / name / 'nested'
            with patch.dict(os.environ, {'CSC2108_STUDY_ROOT': str(protected)}):
                with self.assertRaises(ledger_h.LedgerRefusal):
                    ledger_h.H1Ledger().initialize()
            self.assertFalse(protected.exists())
        self.ledger.path.unlink()
        with self.assertRaisesRegex(ledger_h.LedgerRefusal, 'Missing or invalid'):
            self.api_chat('missing')
        self.assertFalse(self.ledger.path.exists())
        self.assertEqual(self.transport.calls, [])


class ScriptedSmoke(Fixture):
    def make_plan(self):
        bundle = self.study / 'bundles' / TASK / 'task.json'
        write_json(bundle, {'statement': STATEMENT, 'task_id': TASK})
        path = self.study / 'shared-c-plan.json'
        guidance.save_artifact(path, guidance.artifact(
            kind='plan', prompt_id='plan-v1', statement=STATEMENT, text=ORIGINAL, task_id=TASK,
            provider='scripted', requested_model='gpt-6.2-sol', observed_model='gpt-6.2-sol',
            reasoning_effort='medium', generation={'max_completion_tokens': 8000}, label='fixture',
        ))
        return path

    def test_upfront_author_is_frozen_c_and_write_once(self):
        self.make_plan()
        transport = FakeTransport(ORIGINAL)
        artifact = runner_c_plus.author_plan(TASK, transport=transport)
        self.assertEqual(runner_c_plus.author_plan(TASK, transport=transport), artifact)
        self.assertEqual(len(transport.calls), 1)
        body, timeout = transport.calls[0]
        self.assertEqual((body['max_completion_tokens'], timeout), (8000, 600))
        self.assertEqual(body['messages'], [
            {'role': 'system', 'content': guidance.prompt('plan-v1')[1]},
            {'role': 'user', 'content': STATEMENT},
        ])
        self.assertEqual(runner_c_plus.load_plan(artifact, STATEMENT, TASK)[0], ORIGINAL)
        row, = self.ledger_rows()
        self.assertEqual(row['stage'], 'upfront_plan')

    def test_reused_plan_must_bind_statement_and_actual_frozen_prompt(self):
        plan = self.make_plan()
        with self.assertRaisesRegex(ValueError, 'different task statement'):
            runner_c_plus.load_plan(plan, STATEMENT + 'Different task.', TASK)
        artifact = read_json(plan)
        write_json(plan, artifact | {'planning_prompt': 'wrong system prompt'})
        with self.assertRaisesRegex(ValueError, 'different system prompt'):
            runner_c_plus.load_plan(plan, STATEMENT, TASK)

    def test_scripted_runner_keep_and_revised(self):
        plan = self.make_plan()
        judge = _MockJudge(['good'], task_id=TASK)
        judge.name = 'mock-public'
        judge.up = lambda: {'suite': 'public', 'tasks': [TASK]}
        with (patch.object(runner_c_plus, 'verify', return_value={}),
              patch.object(runner_c_plus, 'model_lock', side_effect=lambda host: nullcontext()),
              patch.object(runner_c_plus.backend, 'frozen_runtime', return_value=_MockRuntime),
              patch.object(runner_c_plus.backend, 'host_base_function', return_value=(_scripted_run, 'scripted')),
              patch.object(runner_c_plus.backend, 'judge_client', return_value=judge)):
            runs = []
            for name, text, seed in (('keep', 'KEEP', 2108), ('revise', REVISION, 2109)):
                transport = FakeTransport(text)
                out = self.study / name
                result = runner_c_plus.run_attempt({'arm': 'C+', 'run_id': name, 'task_id': TASK, 'seed': seed,
                                                    'plan': str(plan), 'output': str(out)}, transport=transport)
                self.assertNotIn('setup_error', result, result)
                self.assertEqual(result['exit_status'], 'submitted')
                self.assertEqual(result['c_plus']['decision'], 'KEEP' if name == 'keep' else 'REVISED')
                self.assertEqual(result['c_plus']['delivered'], name == 'revise')
                self.assertEqual((result['n_actions'], result['n_repairs']), (7, 2))
                self.assertEqual([attempt['status'] for attempt in result['public_trace']],
                                 ['candidate_failure', 'candidate_failure', 'pass'])
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual((out / 'submission.py').read_bytes(), b'good')
                trajectory = read_json(out / f'agent-{name}' / 'trajectory.json')
                self.assertEqual(trajectory['template'], guidance.INJECTION['inject-v1']['plan'])
                self.assertEqual(result['budgets'], {'actions': 20, 'repairs': 3, 'seconds': 600,
                                                     'request_seconds': 180})
                self.assertIn(ORIGINAL, trajectory['messages'][1]['content'])
                runs.append((result, trajectory['messages']))

        (keep, keep_messages), (revise, revise_messages) = runs
        index = revise['c_plus']['delivered_message_index']
        self.assertEqual(revise['c_plus']['delivered_after_action'], 2)
        self.assertEqual(keep['c_plus']['trigger_model_call_index'], 2)
        self.assertEqual(revise_messages[index]['extra']['interrupt_type'], c_plus.ARM)
        self.assertIn('<returncode>1</returncode>', revise_messages[index - 1]['content'])
        self.assertEqual(revise_messages[index + 1]['role'], 'assistant')
        self.assertEqual(keep_messages, revise_messages[:index] + revise_messages[index + 1:])
        self.assertEqual(len(self.ledger_rows()), 2)

    def test_definition_reports_frozen_c_and_g3_settings(self):
        definition = runner_c_plus.definition()
        self.assertEqual(definition['upfront_plan']['prompt_sha256'], c_plus.PLAN_V1_SHA256)
        self.assertEqual(definition['replan']['delivery_template_sha256'],
                         sha256_text(g3_replan.DELIVERY_G3_MATCHED))
        self.assertEqual(definition['replan']['max_completion_tokens'],
                         g3_replan.ApiProvider3.__init__.__kwdefaults__['max_completion_tokens'])


if __name__ == '__main__':
    unittest.main()
