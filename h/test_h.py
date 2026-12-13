"""Offline H1 tests using the real frozen loop with an in-memory workspace and judges."""
import asyncio
import contextlib
import importlib
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from guided_agent import backend
from guided_agent.common import REPO, read_json, sha256_bytes, write_json

from . import ledger_h, policies, queue_h, runner_h
from .firewall import Firewall, FirewallError

TASK = 'lcb-atcoder-consumed'
RESERVED = 'lcb-atcoder-reserved'
STATEMENT = '# Task\nWrite a program.\n## Sample Input\n0'
CHECK = 'python -I /public/check.py'
SUBMIT = 'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'
GOOD = b'good\r\n'


def reply(command):
    return f'```mswea_bash_command\n{command}\n```'


def passing(source=GOOD, action=2, lines=1):
    return {'status': 'passed', 'authoritative': True, 'passed': 2, 'total': 2, 'action_index': action,
            'source_sha256': sha256_bytes(source), 'code_lines': lines, 'snapshot': 'snapshots/example.py'}


def clean_stage(**overrides):
    return {'exit_status': 'Submitted', 'submission_sha256': sha256_bytes(GOOD), 'actions': 3, 'repairs': 0,
            'elapsed_seconds': 25.0, 'first_reply_tokens': 300, 'truncations': 0, 'format_errors': 0,
            'public_failures': 0, 'public_checks': [passing()], 'turns': [{}]} | overrides


def frontier_calls(tokens=100):
    return [{'state': 'completed', 'finish_reason': 'stop', 'usage': {'completion_tokens': tokens}},
            {'state': 'completed', 'finish_reason': 'stop', 'usage': {'completion_tokens': 20}}]


class PolicyTest(unittest.TestCase):
    def test_reference_accepts_inclusive_limits(self):
        stage = clean_stage(elapsed_seconds=45.0, first_reply_tokens=512)
        self.assertEqual(policies.local_acceptance(stage), (True, 'accepted'))
        self.assertIsNone(policies.local_early_escalation(stage))

    def test_first_completion_over_limit(self):
        stage = clean_stage(first_reply_tokens=513)
        self.assertEqual(policies.local_early_escalation(stage), 'first_completion_tokens')
        self.assertFalse(policies.local_acceptance(stage)[0])

    def test_missing_or_invalid_first_completion(self):
        for missing in (None, -1, False, '15'):
            with self.subTest(missing=missing):
                stage = clean_stage(first_reply_tokens=missing)
                self.assertEqual(policies.local_early_escalation(stage), 'missing_first_completion_tokens')
                self.assertFalse(policies.local_acceptance(stage)[0])

    def test_truncation(self):
        self.assertEqual(policies.local_early_escalation(clean_stage(truncations=1)), 'truncation')

    def test_format_error(self):
        self.assertEqual(policies.local_early_escalation(clean_stage(format_errors=1)), 'format_error')

    def test_public_failure(self):
        self.assertEqual(policies.local_early_escalation(clean_stage(public_failures=1)), 'public_failure')

    def test_repair_group(self):
        self.assertEqual(policies.local_early_escalation(clean_stage(repairs=1)), 'repair_started')

    def test_deadline(self):
        self.assertEqual(policies.local_early_escalation(clean_stage(elapsed_seconds=45.01)), 'local_deadline')

    def test_action_cap_requires_submission(self):
        self.assertEqual(policies.local_early_escalation(clean_stage(exit_status=None)), 'action_limit')
        self.assertIsNone(policies.local_early_escalation(clean_stage(actions=2, exit_status=None)))
        self.assertFalse(policies.local_acceptance(clean_stage(actions=4))[0])

    def test_submission_must_match_authoritative_all_cases_pass(self):
        for override in ({'submission_sha256': sha256_bytes(b'changed')}, {'public_checks': []},
                         {'public_checks': [passing() | {'authoritative': False}]},
                         {'public_checks': [passing() | {'passed': 1}]}):
            with self.subTest(override=override):
                self.assertEqual(policies.local_early_escalation(clean_stage(**override)), 'no_exact_public_pass')

    def test_guard_accepts_exact_action_two(self):
        self.assertTrue(policies.frontier_guard(frontier_calls(1024), 2, [passing()], GOOD))

    def test_guard_rejects_long_or_missing_first_usage(self):
        for tokens in (1025, None):
            with self.subTest(tokens=tokens):
                self.assertFalse(policies.frontier_guard(frontier_calls(tokens), 2, [passing()], GOOD))

    def test_guard_rejects_altered_file(self):
        self.assertFalse(policies.frontier_guard(frontier_calls(), 2, [passing()], GOOD + b'\n'))

    def test_guard_requires_two_normal_calls_and_two_actions(self):
        calls = frontier_calls()
        self.assertFalse(policies.frontier_guard(calls + calls[:1], 2, [passing()], GOOD))
        self.assertFalse(policies.frontier_guard(calls, 1, [passing()], GOOD))
        for key, value in (('finish_reason', 'length'), ('state', 'provider_error'), ('finish_reason', None)):
            self.assertFalse(policies.frontier_guard([calls[0], calls[1] | {key: value}], 2, [passing()], GOOD))

    def test_guard_requires_first_authoritative_check_at_action_two(self):
        for checks in ([passing(action=1)], [passing(action=3)], [passing() | {'authoritative': False}],
                       [passing(action=1) | {'status': 'failed'}, passing()]):
            with self.subTest(checks=checks):
                self.assertFalse(policies.frontier_guard(frontier_calls(), 2, checks, GOOD))

    def test_strict_cut_limits(self):
        self.assertTrue(policies.evaluate_local_policy_cut(clean_stage(first_reply_tokens=320), 'H-R-Strict')['accepted'])
        for stage, reason in ((clean_stage(first_reply_tokens=321), 'first_completion_tokens'),
                              (clean_stage(elapsed_seconds=30.1), 'local_deadline'),
                              (clean_stage(public_checks=[passing(lines=46)]), 'code_lines')):
            self.assertEqual(policies.evaluate_local_policy_cut(stage, 'H-R-Strict')['reason'], reason)

    def test_r30_and_clean30_use_prefix_at_passing_action(self):
        check = passing()
        turn = {'actions_used': 2, 'repairs': 0, 'elapsed_seconds_end': 30.0, 'finish_reason': 'stop',
                'is_format_error': False, 'public_check_result': check}
        probe = clean_stage(first_reply_tokens=900, repairs=2, elapsed_seconds=55.0, turns=[turn])
        for cut in ('H-R30', 'H-R-Clean30'):
            self.assertEqual(policies.evaluate_local_policy_cut(probe, cut)['source_sha256'], check['source_sha256'])
        repaired = probe | {'turns': [turn | {'repairs': 1}]}
        self.assertTrue(policies.evaluate_local_policy_cut(repaired, 'H-R30')['accepted'])
        self.assertFalse(policies.evaluate_local_policy_cut(repaired, 'H-R-Clean30')['accepted'])
        for changes in ({'finish_reason': 'length'}, {'elapsed_seconds_end': 30.0001}):
            self.assertFalse(policies.evaluate_local_policy_cut(probe | {'turns': [turn | changes]}, 'H-R30')['accepted'])

    def test_skip_statement_counts_unicode_without_title_or_sample(self):
        self.assertFalse(policies.should_skip_local_statement('Title' * 200 + '\n  ' + 'é' * 600 + ' Sample Input\nrest'))
        self.assertTrue(policies.should_skip_local_statement('Title\n' + 'é' * 601 + ' Sample Input'))
        self.assertTrue(policies.should_skip_local_statement('Title\nNo sample'))
        self.assertTrue(policies.should_skip_local_statement('Sample Input'))

    def test_policy_definitions_are_immutable_and_fingerprinted(self):
        with self.assertRaises(TypeError):
            policies.POLICY_DEFINITIONS['H-R']['local']['max_actions'] = 100
        definition = policies.policy_definition('H-P')
        baseline = policies.policy_sha256('H-P')
        definition['frontier_guard']['action'] = 99
        self.assertEqual(policies.policy_sha256('H-P'), baseline)
        self.assertEqual(len({policies.policy_sha256(name) for name in policies.POLICY_DEFINITIONS}), 8)


class MockJudge:
    def __init__(self, suite):
        self.suite, self.calls, self.hash_override = suite, [], None

    def up(self):
        return {'tasks': [TASK], 'suite': self.suite, 'judge_version': runner_h.JUDGE_VERSION}

    def down(self):
        pass

    def run(self, task_id, source, timeout=None):
        self.calls.append((task_id, source, timeout))
        ok = bool(source) and b'bad' not in source
        return {'suite': self.suite, 'task_id': task_id, 'code_sha256': self.hash_override or sha256_bytes(source),
                'status': 'pass' if ok else 'candidate_failure', 'total': 2, 'passed': 2 if ok else 0,
                'report': f'{self.suite.upper()} TESTS: {2 if ok else 0}/2 passed'}

    def _json(self, *args, stdin, timeout):
        return 0, self.run(args[-1], stdin, timeout)


class MemoryEnvironment:
    instances = []

    def __init__(self, *, budget, deadline, evidence, **kwargs):
        self.budget, self.deadline, self.evidence = budget, deadline, evidence
        self.container_id = f'memory-{len(self.instances)}'
        self.source = self.last_candidate = None
        self.instances.append(self)

    def snapshot(self):
        return self.source

    def execute(self, action, cwd='', *, timeout=None):
        from minisweagent.exceptions import Submitted

        self.budget.before()
        command = action['command']
        before = self.source
        if command.startswith(('WRITE:', 'WRITE_SUBMIT:')):
            self.source = command.split(':', 1)[1].encode() + b'\r\n'
        self.last_candidate = self.source
        self.budget.changed(before, self.source)
        self.evidence.append({'command': command, 'action': self.budget.actions, 'output': ''})
        if command == SUBMIT or command.startswith('WRITE_SUBMIT:'):
            raise Submitted({'role': 'exit', 'content': '', 'extra': {'exit_status': 'Submitted', 'submission': ''}})
        return {'output': '', 'returncode': 0, 'exception_info': ''}

    def get_template_vars(self):
        return {}

    def serialize(self):
        return {}

    def cleanup(self):
        self.container_id = None


class LocalScript:
    def __init__(self, *steps):
        self.steps, self.calls = iter(steps), []

    def __call__(self, payload, timeout, remaining):
        self.calls.append((payload, timeout, remaining))
        step = next(self.steps)
        if isinstance(step, BaseException):
            raise step
        command, tokens, finish = (step, 100, 'stop') if isinstance(step, str) else step
        result = {'message': {'role': 'assistant', 'content': reply(command) if command is not None else 'broken'},
                  'prompt_eval_count': 50, 'done_reason': finish}
        if tokens is not None:
            result['eval_count'] = tokens
        return result


class FrontierScript:
    def __init__(self, *steps):
        self.steps, self.calls = iter(steps), []

    def __call__(self, body, timeout):
        self.calls.append((body, timeout))
        step = next(self.steps)
        if isinstance(step, BaseException):
            raise step
        command, tokens, finish = (step, 100, 'stop') if isinstance(step, str) else step
        choice = {'finish_reason': finish, 'message': {'content': reply(command)}}
        return {'model': ledger_h.MODEL, 'choices': [choice],
                'usage': {'prompt_tokens': 1000, 'completion_tokens': tokens,
                          'prompt_tokens_details': {'cached_tokens': 500},
                          'completion_tokens_details': {'reasoning_tokens': 20}}}, 'fixture', 200


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.study = self.root / 'h1-study'
        self.source = self.root / 'old-study'
        self.allowlist, self.reservation = self.root / 'allowlist.json', self.root / 'reservation.json'
        bundle = self.source / 'bundles' / TASK
        judge = self.source / 'judge/tasks' / TASK
        public, hidden = judge / 'tests/public', self.source / 'judge/hidden' / TASK
        write_json(bundle / 'task.json', {'task_id': TASK, 'version': '1', 'statement': STATEMENT,
                                         'submission_path': 'solution.py'})
        write_json(bundle / 'public_tests.json', [])
        (bundle / 'check.py').write_text('# public stub\n', encoding='utf-8')
        write_json(judge / 'task.json', {'task_id': TASK, 'time_limit_s': 6.0, 'difficulty': 'hard', 'n_hidden': 99})
        for suite in (public, hidden):
            suite.mkdir(parents=True)
            (suite / '01.in').write_bytes(b'0\n')
            (suite / '01.out').write_bytes(b'0\n')
        artifacts = {name: {'exists': True, 'path': str(path)} for name, path in
                     (('bundle', bundle), ('judge_task', judge), ('public_suite', public), ('hidden_suite', hidden))}
        self.entries = [{'task_id': TASK, 'difficulty': 'hard', 'judge_defective': True,
                         'prepared_artifacts': {'old-study': artifacts}}, {'task_id': RESERVED}]
        write_json(self.allowlist, {'tasks': self.entries})
        write_json(self.reservation, {'reserved_task_ids': [RESERVED]})
        self.firewall = Firewall(self.allowlist, self.reservation)
        self._patch(patch.dict(os.environ, {'CSC2108_STUDY_ROOT': str(self.study),
                                           'LITELLM_LOCAL_MODEL_COST_MAP': 'True'}))
        self.ledger = ledger_h.H1Ledger(self.study)

    def _patch(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()


class FirewallTest(Fixture):
    def test_consumed_allowlist_and_reserved_rejection(self):
        self.firewall.require(TASK)
        with self.assertRaisesRegex(FirewallError, 'Reserved holdout'):
            self.firewall.stage_task(RESERVED, study=self.study)
        with self.assertRaisesRegex(FirewallError, 'missing from the consumed allowlist'):
            self.firewall.require('lcb-atcoder-unconsumed')
        with self.assertRaisesRegex(FirewallError, 'Invalid task ID'):
            self.firewall.require('../other')
        self.assertFalse((self.study / 'staged').exists())

    def test_stage_copies_without_writing_to_source(self):
        before = {p: p.read_bytes() for p in self.source.rglob('*') if p.is_file()}
        staged = self.firewall.stage_task(TASK, study=self.study, include_hidden=False)
        self.assertFalse((staged.judge_root / 'hidden').exists())
        self.assertEqual(set(p.name for p in staged.bundle.iterdir()), {'task.json', 'public_tests.json', 'check.py'})
        self.assertEqual(read_json(staged.judge_root / 'tasks' / TASK / 'task.json'),
                         {'task_id': TASK, 'time_limit_s': 6.0})
        self.assertEqual(self.firewall.stage_task(TASK, study=self.study), staged)
        self.assertEqual((staged.judge_root / 'hidden' / TASK / '01.in').read_bytes(), b'0\n')
        self.assertEqual({p: p.read_bytes() for p in self.source.rglob('*') if p.is_file()}, before)

    def test_staged_mutation_fails_closed(self):
        staged = self.firewall.stage_task(TASK, study=self.study)
        (staged.bundle / 'check.py').write_bytes(b'changed')
        with self.assertRaisesRegex(FirewallError, 'modified'):
            self.firewall.stage_task(TASK, study=self.study)

    def test_mismatched_artifact_path_fails_closed(self):
        assets = self.entries[0]['prepared_artifacts']['old-study']
        assets['public_suite']['path'] = assets['hidden_suite']['path']
        write_json(self.allowlist, {'tasks': self.entries})
        with self.assertRaisesRegex(FirewallError, 'study layout'):
            Firewall(self.allowlist, self.reservation).stage_task(TASK, study=self.study)


class RunnerTest(Fixture):
    def setUp(self):
        super().setUp()
        self._patch(patch.object(sys, 'path', [str(REPO / 'local_eval_v2'), *sys.path]))
        runtime = importlib.import_module('runtime')
        MemoryEnvironment.instances = []
        fake_runtime = SimpleNamespace(**(vars(runtime) | {'Environment': MemoryEnvironment}))
        log = self.root / 'ollama.log'
        log.touch()

        def runtime_path(value):
            return log if value == 'E:/CSC2108Local/logs/ollama-project.stderr.log' else Path(value)

        fake_v3 = SimpleNamespace(**(vars(runtime.v3) | {'isolation_preflight': lambda *_: {'image_id': 'fake'}}))
        base = backend.bound_run(runtime.run, runtime.Agent, MemoryEnvironment, {
            'Path': runtime_path, 'v3': fake_v3, 'on_e': Path, 'exclusive_gpu': lambda: None,
            'api': lambda *args: {}, 'subprocess': SimpleNamespace(run=lambda *args, **kw: SimpleNamespace(stdout=''))})
        self.public, self.hidden = MockJudge('public'), MockJudge('hidden')
        self._patch(patch.object(runner_h, '_open_runtime', return_value=(None, fake_runtime, base, 'mock', {})))
        self.judge = self._patch(patch.object(runner_h, '_judge',
                                             side_effect=lambda staged, suite, task: getattr(self, suite)))
        self._patch(patch('local_agent.platform_support.model_lock', return_value=contextlib.nullcontext()))
        self.ledger.initialize()

    def run_cell(self, mode, local=None, frontier=None, **kwargs):
        return runner_h.run_task(TASK, mode, study=self.study, firewall=self.firewall,
                                 local_transport=local, frontier_transport=frontier, **kwargs)

    def out(self, mode):
        return runner_h.cell_path(self.study, 'h1', mode, TASK, 2108)

    def test_local_probe_records_all_pass_snapshots_and_never_bills(self):
        local = LocalScript('WRITE:good', CHECK, 'WRITE:better', CHECK, SUBMIT)
        record = self.run_cell('local-probe', local)
        stage = record['local']
        self.assertEqual(stage['exit_status'], 'Submitted')
        self.assertEqual(stage['limits'], {'actions': 6, 'repairs': 3, 'seconds': 90.0})
        self.assertEqual([turn['action_index'] for turn in stage['turns']], [1, 2, 3, 4, 5])
        self.assertEqual([turn['turn_index'] for turn in stage['turns']], [1, 2, 3, 4, 5])
        self.assertTrue(all(turn['elapsed_seconds_end'] >= turn['elapsed_seconds_start'] for turn in stage['turns']))
        self.assertEqual(stage['turns'][1]['completion_tokens'], 100)
        self.assertEqual(stage['turns'][1]['code_bytes'], len(GOOD))
        self.assertEqual(stage['turns'][1]['code_lines'], 1)
        self.assertEqual([self.out('local-probe').joinpath(check['snapshot']).read_bytes() for check in stage['public_checks']],
                         [GOOD, b'better\r\n'])
        self.assertEqual(self.ledger.summary()['requests'], 0)
        self.assertFalse((self.study / 'staged' / TASK / 'judge/hidden').exists())
        scores = runner_h.score_run(self.out('local-probe'), study=self.study, firewall=self.firewall)['scores']
        self.assertEqual(scores['H-R30']['submission_sha256'], sha256_bytes(GOOD))
        self.assertEqual(scores['submission']['submission_sha256'], sha256_bytes(b'better\r\n'))

    def test_probe_records_unexecuted_format_error_turn(self):
        stage = self.run_cell('local-probe', LocalScript((None, 35, 'length'), 'WRITE:good', CHECK, SUBMIT))['local']
        turn = stage['turns'][0]
        self.assertEqual((turn['turn_index'], turn['action_index'], turn['actions_used']), (1, None, 0))
        self.assertEqual((turn['is_format_error'], turn['finish_reason'], turn['completion_tokens']), (True, 'length', 35))

    def test_probe_timeout_is_bounded_and_accounts_for_canceled_call(self):
        local = LocalScript(TimeoutError())
        record = self.run_cell('local-probe', local)
        self.assertEqual(record['exit_status'], 'Deadline')
        self.assertIsNone(record['error_category'])
        self.assertGreater(record['accounting']['local_inference_seconds'], 0.0)
        self.assertTrue(record['local']['turns'][0]['canceled'])
        self.assertGreater(local.calls[0][1], 89)
        self.assertLessEqual(local.calls[0][1], 90.0)
        self.assertEqual(runner_h.ollama_timeout(0.05), 1.0)
        self.assertEqual(runner_h.ollama_timeout(200), 180)

    def test_async_deadline_cancels_in_flight_ollama_transport(self):
        import httpx

        canceled = []
        client = httpx.AsyncClient

        async def hang(request):
            self.assertEqual(str(request.url), runner_h.OLLAMA_ENDPOINT + '/api/chat')
            try:
                await asyncio.sleep(60)
            finally:
                canceled.append(True)

        def make_client(**kwargs):
            return client(transport=httpx.MockTransport(hang), **kwargs)

        with patch.object(httpx, 'AsyncClient', side_effect=make_client), self.assertRaises(TimeoutError):
            asyncio.run(runner_h._ollama_post({}, timeout=1.0, remaining=0.02))
        self.assertEqual(canceled, [True])

    def test_h_r_accepts_local_exact_submission_at_zero_cost(self):
        local = LocalScript('WRITE:good', CHECK, SUBMIT)
        frontier = FrontierScript()
        record = self.run_cell('H-R', local, frontier)
        self.assertEqual(record['accepted_stage'], 'local')
        self.assertEqual(record['submission_sha256'], sha256_bytes(GOOD))
        self.assertTrue(policies.evaluate_local_policy_cut(record, 'H-R')['accepted'])
        self.assertEqual(frontier.calls, [])
        self.assertEqual(record['accounting']['standard_usd'], 0.0)
        self.assertEqual(local.calls[0][0]['messages'][0]['content'], importlib.import_module('runtime').PROMPT.rstrip('\n'))
        self.assertEqual(local.calls[0][0]['messages'][1]['content'], STATEMENT)
        self.assertEqual(local.calls[0][0]['options']['num_predict'], 4096)
        self.assertFalse(local.calls[0][0]['think'])

    def test_h_r_clean_b_takeover_does_not_inherit_weak_code_or_history(self):
        local = LocalScript(('WRITE:WEAK_SENTINEL', 513, 'stop'))
        frontier = FrontierScript('WRITE:good', CHECK, SUBMIT)
        record = self.run_cell('H-R', local, frontier)
        self.assertEqual(record['accepted_stage'], 'frontier')
        self.assertEqual(record['local']['decision']['reason'], 'first_completion_tokens')
        self.assertEqual(record['frontier']['limits']['actions'], 19)
        self.assertLess(record['frontier']['limits']['seconds'], 600)
        self.assertEqual(len(MemoryEnvironment.instances), 2)
        self.assertEqual(MemoryEnvironment.instances[0].source, b'WEAK_SENTINEL\r\n')
        self.assertTrue(all('WEAK_SENTINEL' not in str(body) for body, _ in frontier.calls))
        first = frontier.calls[0][0]
        self.assertEqual(first['messages'], [{'role': 'system', 'content': importlib.import_module('runtime').PROMPT.rstrip('\n')},
                                              {'role': 'user', 'content': STATEMENT}])
        self.assertEqual((first['model'], first['reasoning_effort'], first['max_completion_tokens']),
                         ('gpt-6.2-sol', 'medium', 8000))
        self.assertEqual(record['accounting']['cached_input_tokens'], 1500)
        self.assertEqual(record['accounting']['output_tokens'], 300)
        self.assertEqual(record['accounting']['reasoning_tokens'], 60)
        self.assertAlmostEqual(record['accounting']['standard_usd'], 0.009)
        self.assertAlmostEqual(record['accounting']['cached_discounted_usd'], 0.00615)
        self.assertAlmostEqual(record['accounting']['conservative_usd'], 0.054)

    def test_h_r_stops_immediately_on_public_failure(self):
        record = self.run_cell('H-R', LocalScript('WRITE:bad', CHECK), FrontierScript('WRITE:good', CHECK, SUBMIT))
        self.assertEqual(record['local']['decision']['reason'], 'public_failure')
        self.assertEqual(len(record['local']['turns']), 2)
        self.assertEqual(record['accepted_stage'], 'frontier')

    def test_h_r_rejects_submission_modified_after_public_pass(self):
        # The third action changes the bytes independently of the public verdict.
        local = LocalScript('WRITE:good', CHECK, 'WRITE_SUBMIT:changed')
        record = self.run_cell('H-R', local, FrontierScript('WRITE:good', CHECK, SUBMIT))
        self.assertEqual(record['local']['decision']['reason'], 'no_exact_public_pass')
        self.assertEqual(record['accepted_stage'], 'frontier')
        self.assertEqual(record['local']['public_checks'][0]['source_sha256'], sha256_bytes(GOOD))

    def test_unbound_local_public_verdict_escalates(self):
        self.public.hash_override = sha256_bytes(b'other')
        frontier = FrontierScript('WRITE:good', CHECK, SUBMIT)
        record = self.run_cell('H-R', LocalScript('WRITE:good', CHECK), frontier)
        self.assertEqual(record['local']['decision']['reason'], 'public_hash_mismatch')
        self.assertFalse(record['local']['public_checks'][0]['authoritative'])
        self.assertEqual(record['accepted_stage'], 'frontier')

    def test_h_p_ends_after_action_two_with_exact_bytes(self):
        frontier = FrontierScript('WRITE:good', CHECK)
        record = self.run_cell('H-P', LocalScript((None, 40, 'stop')), frontier)
        self.assertEqual(record['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(record['local']['decision']['reason'], 'format_error')
        self.assertEqual(len(frontier.calls), 2)
        shadow = record['frontier']['frontier_guard']
        self.assertEqual((self.out('H-P') / shadow['snapshot']).read_bytes(), GOOD)
        self.assertEqual((self.out('H-P') / 'submission.py').read_bytes(), GOOD)

    def test_h_p_guard_failure_leaves_b_running_to_normal_exit(self):
        frontier = FrontierScript(('WRITE:good', 1025, 'stop'), CHECK, SUBMIT)
        record = self.run_cell('H-P', LocalScript(('WRITE:weak', None, 'stop')), frontier)
        self.assertEqual(record['exit_status'], 'Submitted')
        self.assertEqual(record['local']['decision']['reason'], 'missing_first_completion_tokens')
        self.assertIsNone(record['frontier']['frontier_guard'])
        self.assertEqual(len(frontier.calls), 3)

    def test_h_p_unbound_frontier_verdict_never_triggers_guard(self):
        self.public.hash_override = sha256_bytes(b'other')
        frontier = FrontierScript('WRITE:good', CHECK, SUBMIT)
        record = self.run_cell('H-P', LocalScript(('WRITE:weak', 513, 'stop')), frontier)
        self.assertEqual(record['exit_status'], 'Submitted')
        self.assertIsNone(record['frontier']['frontier_guard'])
        self.assertEqual(len(frontier.calls), 3)

    def test_b_live_captures_shadow_and_scores_different_final_bytes(self):
        frontier = FrontierScript('WRITE:good', CHECK, 'WRITE:final', SUBMIT)
        record = self.run_cell('B-live', frontier=frontier)
        self.assertEqual(record['exit_status'], 'Submitted')
        self.assertIsNone(record['local'])
        self.assertEqual(record['frontier']['limits'], {'actions': 20, 'repairs': 3, 'seconds': 600})
        self.assertEqual(len(frontier.calls), 4)
        shadow = record['b_guard_shadow']
        self.assertEqual(shadow['snapshot'], f'snapshots/b-guard-action02-{sha256_bytes(GOOD)[:12]}.py')
        scores = runner_h.score_run(self.out('B-live'), study=self.study, firewall=self.firewall)['scores']
        self.assertEqual(scores['b_guard_shadow']['submission_sha256'], sha256_bytes(GOOD))
        self.assertEqual(scores['submission']['submission_sha256'], sha256_bytes(b'final\r\n'))
        self.assertEqual([source for _, source, _ in self.hidden.calls], [b'final\r\n', GOOD])
        runner_h.score_run(self.out('B-live'), study=self.study, firewall=self.firewall)
        self.assertEqual(len(self.hidden.calls), 2)

    def test_frontier_provider_failure_preserves_flagged_local_checkpoint(self):
        record = self.run_cell('H-R', LocalScript('WRITE:good', CHECK, 'WRITE:changed'),
                               FrontierScript(RuntimeError('scripted failure')))
        self.assertEqual(record['error_category'], 'provider_failure')
        self.assertTrue(record['fallback']['flagged'])
        self.assertIsNone(record['accepted_stage'])
        self.assertIsNone(record['submission_sha256'])
        self.assertEqual(record['fallback']['source_sha256'], sha256_bytes(GOOD))
        self.assertGreater(record['accounting']['conservative_usd'], 0.0)

    def test_ledger_cap_refusal_is_distinct_and_does_not_retry(self):
        with self.ledger._locked():
            self.ledger.data['max_requests'] = 1
            write_json(self.ledger.path, self.ledger.data)
        frontier = FrontierScript('WRITE:good')
        local = LocalScript('WRITE:good', CHECK, 'WRITE:changed')
        record = self.run_cell('H-P', local, frontier)
        self.assertEqual(record['error_category'], 'ledger_refusal')
        self.assertTrue(record['fallback']['flagged'])
        self.assertEqual(self.ledger.summary()['requests'], 1)
        self.assertEqual(self.run_cell('H-P', local, frontier, retry_infrastructure=True), record)
        self.assertEqual(len(frontier.calls), 1)

    def test_interrupted_persist_replays_frontier_without_new_billing_or_local_call(self):
        local = LocalScript(('WRITE:weak', 513, 'stop'))
        frontier = FrontierScript('WRITE:good', CHECK)
        original = runner_h.write_json

        def interrupted_record(path, data):
            if Path(path).name == 'record.json':
                raise KeyboardInterrupt
            original(path, data)

        with patch.object(runner_h, 'write_json', side_effect=interrupted_record), self.assertRaises(KeyboardInterrupt):
            self.run_cell('H-P', local, frontier)
        record = self.run_cell('H-P', local, frontier)
        self.assertEqual(record['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(record['accounting']['frontier_cache_hits'], 2)
        self.assertEqual(record['accounting']['new_spend_usd'], 0.0)
        self.assertGreater(record['accounting']['standard_usd'], 0.0)
        self.assertEqual((len(local.calls), len(frontier.calls), self.ledger.summary()['requests']), (1, 2, 2))

    def test_docker_transport_retry_reuses_both_frontier_receipts(self):
        local = LocalScript(('WRITE:weak', 513, 'stop'))
        frontier = FrontierScript('WRITE:good', CHECK)
        run = self.public.run
        calls = iter(({'status': 'infrastructure_error', 'error': 'Cannot connect to the Docker daemon'}, None))

        def unreliable_judge(*args, **kwargs):
            return next(calls) or run(*args, **kwargs)

        with patch.object(self.public, 'run', side_effect=unreliable_judge):
            first = self.run_cell('H-P', local, frontier)
            self.assertEqual(first['error_category'], 'docker_transport')
            retry = self.run_cell('H-P', local, frontier, retry_infrastructure=True)
        self.assertEqual(retry['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(retry['infra_retries'], 1)
        self.assertEqual(retry['accounting']['frontier_cache_hits'], 2)
        self.assertEqual(retry['operational']['new_standard_usd'], first['accounting']['standard_usd'])
        self.assertEqual(len(frontier.calls), 2)
        self.assertEqual(len(local.calls), 1)

    def test_pending_reservation_never_resends(self):
        frontier = FrontierScript(KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            self.run_cell('B-live', frontier=frontier)
        record = self.run_cell('B-live', frontier=frontier)
        self.assertEqual(record['error_category'], 'provider_request_pending')
        self.assertEqual(record['accounting']['frontier_cache_hits'], 1)
        self.assertEqual(len(frontier.calls), 1)

    def test_divergent_replay_cannot_rebill_a_frontier_turn(self):
        opts = {'study': self.study, 'cell': {'mode': 'B-live', 'task_id': TASK, 'seed': 2108, 'batch': 'slot'},
                'log_path': self.root / 'calls.json', 'transport': FrontierScript('WRITE:good')}
        runner_h.HApiCoder(**opts)([{'role': 'user', 'content': 'first'}], 180)
        with self.assertRaisesRegex(ledger_h.LedgerRefusal, 'different request'):
            runner_h.HApiCoder(**opts)([{'role': 'user', 'content': 'different'}], 180)
        self.assertEqual(self.ledger.summary()['requests'], 1)

    def test_score_rejects_modified_bytes_and_reserved_record(self):
        self.run_cell('B-live', frontier=FrontierScript('WRITE:good', CHECK, SUBMIT))
        out = self.out('B-live')
        (out / 'submission.py').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            runner_h.score_run(out, study=self.study, firewall=self.firewall)
        record = read_json(out / 'record.json')
        write_json(out / 'record.json', record | {'task_id': RESERVED})
        with self.assertRaises(FirewallError):
            runner_h.score_batch([out], study=self.study, firewall=self.firewall)
        self.assertEqual(self.hidden.calls, [])

    def test_queue_retries_only_transport_and_resumes_without_duplicate_progress(self):
        manifest = self.root / 'manifest.json'
        write_json(manifest, {'tasks': [{'task_id': TASK, 'difficulty': 'easy'}]})
        local = LocalScript(ConnectionResetError('fixture'), 'WRITE:good', CHECK, SUBMIT)
        real_run = runner_h.run_task
        options = {'study': self.study, 'firewall': self.firewall}
        with patch.object(runner_h, 'run_task', side_effect=lambda *a, **k: real_run(*a, **k, local_transport=local)):
            summary = queue_h.run_batch(manifest, 'H-R', **options)
            self.assertEqual(summary['infra_retries'], 1)
            self.assertEqual(summary['accepted'], 1)
            progress = self.out('H-R').parent / 'progress.jsonl'
            self.assertEqual(len(progress.read_text().splitlines()), 2)
            with progress.open('ab') as stream:
                stream.write(b'{"incomplete":"partial')
            queue_h.run_batch(manifest, 'H-R', **options)
            self.assertEqual(len(progress.read_text().splitlines()), 2)
        self.assertEqual(len(local.calls), 4)

    def test_queue_limits_resets_to_two_retries(self):
        manifest = self.root / 'manifest.json'
        write_json(manifest, [TASK])
        local = LocalScript(*(ConnectionResetError('fixture') for _ in range(3)))
        real_run = runner_h.run_task
        with patch.object(runner_h, 'run_task', side_effect=lambda *a, **k: real_run(*a, **k, local_transport=local)):
            summary = queue_h.run_batch(manifest, 'local-probe', study=self.study, firewall=self.firewall)
        self.assertEqual(summary['infra_retries'], 2)
        self.assertEqual(summary['errors'], 1)
        self.assertEqual(len(local.calls), 3)


if __name__ == '__main__':
    unittest.main()
