"""Offline H1 tests using the real frozen loop with an in-memory workspace and judges."""
import asyncio
import contextlib
import importlib
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from guided_agent import backend
from guided_agent.common import REPO, read_json, sha256_bytes, sha256_text, write_json

from . import ledger_h, policies, queue_h, reasoning_assist, runner_h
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


FROZEN_H1_POLICY_SHAS = {
    'H-R': 'a2e1c666549f76db924bd11532bdae4267f15b9ede84c27ba2a894b1795b25cc',
    'H-P': '23411ad1c4e8d2348073b59d7f374ce7f5279b46db67b8b5618aad0300851768',
    'B-live': '5dc7a0bfba9c1fd85a7e00e42221c2857b122838a88dfc8ddb7dd305cfc8e9f0',
    'local-probe': '7768abcf967eca95d2a8a737f81db45faade75324b52f7a509965a26c6d0911b',
    'H-R-Strict': 'f7fc742668adbd52aed8578f54ff0b6811afec64cc97b87c5336e99ab82c272f',
    'H-R30': 'df2ef6d302308b338097b02987d0f90e2cb7df7438ec4c4349f89831a9eec68d',
    'H-R-Clean30': '2438e710d93dfbbc4b7c5d010da171149de91f854763b33da858262e4b4b724b',
    'H-P-Skip': '12906694590aa1c71ae51421be1097c7844b81c2dee49cc9dca48a25d64e7081',
}


class H2ModePolicyTest(unittest.TestCase):
    def test_all_eight_frozen_h1_hashes_are_invariant(self):
        for name, digest in FROZEN_H1_POLICY_SHAS.items():
            with self.subTest(policy=name):
                self.assertEqual(policies.policy_sha256(name), digest)
        self.assertEqual(set(policies.POLICY_DEFINITIONS), set(FROZEN_H1_POLICY_SHAS))

    def test_new_h2_modes_are_registered_everywhere(self):
        for mode in ('H-P-Strict', 'h2-probe', 'R0'):
            with self.subTest(mode=mode):
                self.assertIn(mode, policies.MODES)
                self.assertIn(mode, policies.H2_ALL_MODES)
                self.assertIn(mode, policies.H2_POLICY_DEFINITIONS)
                self.assertIn(mode, policies.H2_LOCAL_CUTS)
                self.assertEqual(len(policies.policy_sha256(mode)), 64)
        self.assertEqual(len(set(policies.policy_sha256(m) for m in policies.MODES)), len(policies.MODES))
        self.assertTrue(set(policies.MODES) >= {'local-probe', 'H-R', 'H-P', 'B-live'} | set(policies.H2_POLICY_DEFINITIONS))

    def test_h_p_strict_is_h_p_with_the_strict_cut(self):
        defn = policies.policy_definition('H-P-Strict')
        self.assertEqual(defn['parent'], 'H-P')
        self.assertEqual((defn['local']['max_first_tokens'], defn['local']['max_seconds'],
                          defn['local']['max_actions'], defn['local']['max_code_lines']), (320, 30.0, 3, 45))
        self.assertEqual(policies.H2_LOCAL_CUTS['H-P-Strict'], policies.LOCAL_CUTS['H-R-Strict'])
        self.assertEqual(defn['frontier_guard_mode'], 'active')
        self.assertTrue(policies.has_frontier_guard('H-P-Strict'))

    def test_h2_probe_definition_keeps_local_probe_untouched(self):
        defn = policies.policy_definition('h2-probe')
        self.assertEqual((defn['local']['max_actions'], defn['local']['max_seconds']), (6, 60.0))
        self.assertEqual(defn['stage1_turn1_num_predict'], 1025)
        self.assertTrue(defn['save_every_public_pass'])
        self.assertTrue(defn['zero_api'])
        self.assertEqual(policies.stage1_turn1_num_predict('h2-probe'), 1025)
        self.assertEqual(policies.policy_definition('local-probe')['local']['max_seconds'], 90.0)
        self.assertEqual(policies.policy_sha256('local-probe'), FROZEN_H1_POLICY_SHAS['local-probe'])
        self.assertIn('h2-probe', policies.PROBE_MODES)

    def test_r0_definition_matches_the_repair_comparator_contract(self):
        defn = policies.policy_definition('R0')
        repair = defn['r0_repair']
        self.assertTrue(defn['zero_api'])
        self.assertEqual((repair['repair_max_actions'], repair['repair_max_repair_groups'], repair['repair_max_seconds']),
                         (4, 1, 45.0))
        self.assertEqual(tuple(repair['post_repair_gates']), ('G1', 'G2', 'G3', 'G4'))
        self.assertEqual(defn['parent'], 'H-P-Verify-EA')
        self.assertEqual(defn['stage1_turn1_num_predict'], 1025)
        self.assertEqual(set(defn['verification']), {'v1_timing', 'v2_tier2_diff'})
        self.assertNotIn('frontier', defn)
        self.assertTrue(policies.is_r0_mode('R0'))
        self.assertFalse(policies.is_har_mode('R0'))
        self.assertTrue(policies.stage1_telemetry('R0'))
        self.assertEqual(policies.verification_kind('R0'), 'v2_verify')

    def test_has_frontier_guard_reads_the_definition_not_mode_membership(self):
        expected = {'H-P': True, 'B-live': True, 'H-P-Strict': True, 'H-P-Verify-EA': True, 'H-AR-Verify-Gated': True,
                    'H-R': False, 'local-probe': False, 'h2-probe': False, 'R0': False}
        for mode, value in expected.items():
            with self.subTest(mode=mode):
                self.assertEqual(policies.has_frontier_guard(mode), value)
        self.assertFalse(policies.has_frontier_guard('not-a-mode'))

    def test_zero_api_modes(self):
        for mode in policies.MODES:
            with self.subTest(mode=mode):
                self.assertEqual(policies.zero_api(mode), mode in ('local-probe', 'h2-probe', 'R0'))

    def test_h2_local_cuts_are_scored_with_first_reply_tokens_and_turns_in_the_prefix(self):
        def turn(index, tokens, actions, elapsed, check=None):
            return {'turn_index': index, 'actions_used': actions, 'repairs': 0, 'elapsed_seconds_end': elapsed,
                    'finish_reason': 'stop', 'is_format_error': False, 'public_check_result': check,
                    'completion_tokens': tokens}

        good = passing(GOOD, action=2) | {'snapshot': 'snapshots/x.py'}
        for first_tokens, expected in ((900, True), (1024, True), (1025, False), (2048, False)):
            with self.subTest(first_tokens=first_tokens):
                stage = {'turns': [turn(1, first_tokens, 1, 5.0), turn(2, 40, 2, 9.0, good)],
                         'first_reply_tokens': first_tokens}
                result = policies.evaluate_local_policy_cut({'local': stage}, 'H2-Attempt2')
                self.assertEqual(result['accepted'], expected)
                if not expected:
                    self.assertEqual(result['reason'], 'first_completion_tokens')
        # first_reply_tokens falls back to the first turn's completion tokens when the stage field is absent
        stage = {'turns': [turn(1, 1500, 1, 5.0), turn(2, 40, 2, 9.0, good)]}
        self.assertFalse(policies.evaluate_local_policy_cut({'local': stage}, 'H2-Attempt2')['accepted'])
        self.assertTrue(policies.evaluate_local_policy_cut(
            {'local': {'turns': [turn(1, 300, 1, 5.0), turn(2, 40, 2, 9.0, good)]}}, 'H2-Attempt2')['accepted'])
        # H1 prefix cuts are unaffected (no first-token cap)
        stage = {'turns': [turn(1, 3000, 1, 5.0), turn(2, 40, 2, 9.0, good)]}
        self.assertTrue(policies.evaluate_local_policy_cut({'local': stage}, 'H-R30')['accepted'])
        # a require_submission H2 cut routes through local_acceptance
        submitted = clean_stage(first_reply_tokens=900, public_checks=[passing(GOOD, 2)])
        self.assertTrue(policies.evaluate_local_policy_cut({'local': submitted}, 'H-P-Verify')['accepted'])
        self.assertFalse(policies.evaluate_local_policy_cut(
            {'local': clean_stage(first_reply_tokens=1025, public_checks=[passing(GOOD, 2)])}, 'H-P-Verify')['accepted'])

    def test_outer_wall_caps_are_separate_from_coding_clocks(self):
        for key, coding, outer in (('attempt2', 15.0, 45.0), ('g3_assisted', 30.0, 60.0), ('repair', 45.0, 75.0)):
            self.assertEqual(policies.OUTER_WALL_CAPS[key], {'coding_seconds': coding, 'outer_wall_seconds': outer})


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


HEREDOC_WRITE = re.compile(r"cat > (?:/workspace/)?solution\.py <<'EOF'\n(.*)\nEOF", re.S)


class EvidenceJudge(MockJudge):
    """MockJudge whose failures carry first-failure evidence bound to the judged bytes (needed for T2 telemetry)."""

    def run(self, task_id, source, timeout=None):
        result = super().run(task_id, source, timeout=timeout)
        if result['status'] != 'pass':
            result['first_failure'] = {'name': '01', 'verdict': 'WA', 'input': '0\n', 'expected': '0',
                                       'actual': sha256_bytes(source)[:8], 'stderr_tail': ''}
        return result


class MemoryEnvironment:
    instances = []

    def declares_candidate_write(self, command):
        """The simulated shell's own knowledge of which commands write solution.py (WRITE:x pseudo-commands, heredocs)."""
        return command.startswith(('WRITE:', 'WRITE_SUBMIT:')) or bool(HEREDOC_WRITE.fullmatch(command))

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
        elif HEREDOC_WRITE.fullmatch(command):
            self.source = HEREDOC_WRITE.fullmatch(command).group(1).encode() + b'\r\n'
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
            path = Path(value)
            return log if path.name == 'ollama-project.stderr.log' else path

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


    # ------------------------------------------------------------------ H2: h2-probe, zero-API guard, pause/resume
    def test_h2_probe_saves_complete_stage1_checkpoint_and_is_zero_api(self):
        local = LocalScript(('WRITE:good', 600, 'stop'), CHECK, 'WRITE:better', CHECK, SUBMIT)
        record = self.run_cell('h2-probe', local)
        self.assertTrue(record['zero_api'])
        self.assertEqual(self.ledger.summary()['requests'], 0)
        self.assertEqual(local.calls[0][0]['options']['num_predict'], 1025)  # Turn 1 only
        self.assertNotIn(1025, [call[0]['options'].get('num_predict') for call in local.calls[1:]])
        stage = record['local']
        self.assertEqual(stage['limits'], {'actions': 6, 'repairs': 3, 'seconds': 60.0})
        self.assertEqual(stage['stage1_turn1_num_predict'], 1025)
        self.assertFalse(stage['early_aborted'])
        self.assertIsNone(record['frontier'])
        out = self.out('h2-probe')
        checkpoint = read_json(out / 'stage1-checkpoint.json')
        self.assertEqual(checkpoint['schema'], runner_h.CHECKPOINT_SCHEMA + '+probe')
        self.assertTrue(checkpoint['zero_api'])
        self.assertEqual(checkpoint['policy_sha256'], policies.policy_sha256('h2-probe'))
        self.assertEqual(checkpoint['early_abort']['turn1_num_predict'], 1025)
        self.assertEqual(len(checkpoint['trajectory']['turns']), 5)
        self.assertEqual([item['source_sha256'] for item in checkpoint['public_pass_snapshots']],
                         [sha256_bytes(GOOD), sha256_bytes(b'better\r\n')])
        for item in checkpoint['public_pass_snapshots']:  # every public-pass snapshot exists and is hash-bound
            self.assertEqual(sha256_bytes((out / item['snapshot']).read_bytes()), item['source_sha256'])
        per_turn = checkpoint['timing']['per_turn']
        self.assertEqual(len(per_turn), 5)
        for row in per_turn:
            self.assertGreaterEqual(row['wall_seconds'], 0.0)
            self.assertGreaterEqual(row['gpu_seconds'], 0.0)  # falls back to inference time without Ollama durations
            self.assertGreaterEqual(row['cpu_seconds'], 0.0)
        self.assertEqual(checkpoint['candidate']['candidate_sha256'], sha256_text('better\r\n'))
        self.assertEqual(checkpoint['candidate']['trigger_kind'], 'none')
        loaded, source = runner_h.load_stage1_checkpoint(out)
        self.assertEqual(source, b'better\r\n')
        self.assertEqual(loaded['stage1_turn1_num_predict'], 1025)
        scores = runner_h.score_run(out, study=self.study, firewall=self.firewall)['scores']
        self.assertEqual(scores['H-R30']['submission_sha256'], sha256_bytes(GOOD))
        self.assertNotIn('H-P-Verify', scores)  # 5 actions: outside the 3-action cut

    def test_h2_probe_records_early_abort_telemetry(self):
        record = self.run_cell('h2-probe', LocalScript(('WRITE:good', 1025, 'length'), CHECK, SUBMIT))
        stage = record['local']
        self.assertTrue(stage['early_aborted'])
        self.assertEqual(stage['first_reply_tokens'], 1025)
        self.assertEqual(stage['truncations'], 1)
        checkpoint = read_json(self.out('h2-probe') / 'stage1-checkpoint.json')
        self.assertTrue(checkpoint['early_abort']['early_aborted'])
        self.assertEqual(checkpoint['early_abort']['first_reply_tokens'], 1025)
        self.assertEqual(checkpoint['early_abort']['truncations'], 1)

    def test_zero_api_guard_is_fail_closed_before_any_ledger_or_network_call(self):
        for mode in ('local-probe', 'h2-probe', 'R0'):
            with self.subTest(mode=mode, transport='frontier'):
                with self.assertRaises(runner_h.ZeroApiViolationError):
                    self.run_cell(mode, LocalScript(), FrontierScript())
            with self.subTest(mode=mode, transport='assist'):
                with self.assertRaises(runner_h.ZeroApiViolationError):
                    self.run_cell(mode, LocalScript(), assist_transport=lambda *a, **k: None)
        self.assertTrue(issubclass(runner_h.ZeroApiViolationError, RuntimeError))
        original = ledger_h.api_chat
        with runner_h.zero_api_scope():
            with self.assertRaises(runner_h.ZeroApiViolationError):
                ledger_h.api_chat(messages=[], entry={}, identity={}, study=self.study)
        self.assertIs(ledger_h.api_chat, original)  # restored
        with self.assertRaises(runner_h.ZeroApiViolationError):
            runner_h.HApiCoder(study=self.study, cell={}, log_path=self.root / 'x.json', zero_api=True)
        with self.assertRaises(runner_h.ZeroApiViolationError):
            runner_h._run_session(TASK, None, self.root, self.root, 'H-P', 2108, actions=1, repairs=0, seconds=1,
                                  coder=object(), zero_api=True)
        self.assertEqual(self.ledger.summary()['requests'], 0)

    def test_zero_api_flag_blocks_a_paid_fallback_before_it_starts(self):
        with self.assertRaises(runner_h.ZeroApiViolationError):  # 513 tokens: Stage 1 escalates, fallback is refused
            self.run_cell('H-P', LocalScript(('WRITE:good', 513, 'stop')), zero_api=True)
        self.assertEqual(self.ledger.summary()['requests'], 0)

    def test_zero_api_modes_never_enter_the_frontier_fallback(self):
        record = self.run_cell('R0', LocalScript(('WRITE:good', 513 + 600, 'stop'), CHECK, SUBMIT))
        self.assertIsNone(record['frontier'])
        self.assertEqual(record['accounting']['standard_usd'], 0.0)
        self.assertEqual(self.ledger.summary()['requests'], 0)

    def _pause_manifest(self, seeds=(2108, 2109)):
        manifest = self.root / 'pause-manifest.json'
        write_json(manifest, {'tasks': [{'task_id': TASK, 'seed': value} for value in seeds]})
        return manifest

    def _queue(self, manifest, local, mode='local-probe', **extra):
        real_run = runner_h.run_task
        seen = []

        def wrapper(*args, **kwargs):
            seen.append(kwargs['seed'])
            return real_run(*args, **kwargs, local_transport=local)

        with patch.object(runner_h, 'run_task', side_effect=wrapper):
            summary = queue_h.run_batch(manifest, mode, study=self.study, firewall=self.firewall, **extra)
        return summary, seen

    def test_queue_pause_sentinel_stops_before_new_work_and_resume_skips_completed_cells(self):
        manifest = self._pause_manifest()
        queue_dir = self.out('local-probe').parent
        sentinel = queue_dir / 'PAUSE_REQUESTED'
        queue_dir.mkdir(parents=True, exist_ok=True)
        sentinel.write_text('pause\n')
        local = LocalScript('WRITE:good', CHECK, SUBMIT, 'WRITE:good', CHECK, SUBMIT)
        summary, seen = self._queue(manifest, local)
        self.assertEqual(seen, [])
        self.assertEqual(local.calls, [])
        self.assertEqual((summary['status'], summary['paused'], summary['completed'], summary['pending']),
                         ('paused', True, 0, 2))
        self.assertEqual(summary['pause_file'], str(sentinel))
        self.assertTrue(summary['paused_utc'])
        self.assertEqual(read_json(queue_dir / 'summary.json')['status'], 'paused')
        sentinel.unlink()
        summary, seen = self._queue(manifest, local)
        self.assertEqual(seen, [2108, 2109])
        self.assertEqual((summary['status'], summary['paused'], summary['completed'], summary['pending']),
                         ('complete', False, 2, 0))
        self.assertIsNone(summary['pause_file'])
        calls_after = len(local.calls)
        summary, seen = self._queue(manifest, local)  # nothing left to do: completed cells are never re-run
        self.assertEqual(seen, [])
        self.assertEqual(len(local.calls), calls_after)
        self.assertEqual(summary['completed'], 2)

    def test_queue_pause_between_cells_is_clean_and_resumable(self):
        manifest = self._pause_manifest()
        queue_dir = self.out('local-probe').parent
        local = LocalScript('WRITE:good', CHECK, SUBMIT, 'WRITE:good', CHECK, SUBMIT)
        real_run = runner_h.run_task
        seen = []

        def wrapper(*args, **kwargs):
            seen.append(kwargs['seed'])
            record = real_run(*args, **kwargs, local_transport=local)
            (queue_dir / 'PAUSE_REQUESTED').write_text('stop after this cell\n')
            return record

        with patch.object(runner_h, 'run_task', side_effect=wrapper):
            summary = queue_h.run_batch(manifest, 'local-probe', study=self.study, firewall=self.firewall)
        self.assertEqual(seen, [2108])
        self.assertEqual((summary['status'], summary['paused'], summary['completed'], summary['pending']),
                         ('paused', True, 1, 1))
        self.assertEqual(summary['pending_cells'], [{'task_id': TASK, 'seed': 2109}])
        self.assertEqual(len((queue_dir / 'progress.jsonl').read_text().splitlines()), 1)
        (queue_dir / 'PAUSE_REQUESTED').unlink()
        summary, seen = self._queue(manifest, local)
        self.assertEqual(seen, [2109])  # the completed 2108 cell is skipped, not re-run
        self.assertEqual((summary['status'], summary['completed'], summary['pending']), ('complete', 2, 0))
        self.assertEqual(len((queue_dir / 'progress.jsonl').read_text().splitlines()), 2)

    def test_queue_honors_study_level_and_explicit_pause_files_and_checks_before_retries(self):
        manifest = self._pause_manifest((2108,))
        summary, seen = self._queue(manifest, LocalScript(), pause_file=self.root / 'elsewhere' / 'STOP')
        self.assertEqual(seen, [2108])  # the explicit file is absent and the default sentinel is replaced by it
        self.assertEqual(summary['status'], 'complete')
        shutil_path = self.study / 'PAUSE_REQUESTED'
        manifest2 = self._pause_manifest((2110,))
        shutil_path.parent.mkdir(parents=True, exist_ok=True)
        shutil_path.write_text('pause\n')
        summary, seen = self._queue(manifest2, LocalScript(), pause_file=self.root / 'elsewhere' / 'STOP')
        self.assertEqual((seen, summary['status'], summary['pause_file']), ([], 'paused', str(shutil_path)))
        shutil_path.unlink()
        explicit = self.root / 'elsewhere' / 'STOP'
        explicit.parent.mkdir(parents=True, exist_ok=True)
        explicit.write_text('x')
        summary, seen = self._queue(manifest2, LocalScript(), pause_file=explicit)
        self.assertEqual((seen, summary['status'], summary['pause_file']), ([], 'paused', str(explicit)))
        explicit.unlink()
        # pause requested while a transport error is pending: no infrastructure retry is launched
        manifest3 = self._pause_manifest((2111,))
        queue_dir = self.out('local-probe').parent
        local = LocalScript(ConnectionResetError('fixture'), 'WRITE:good', CHECK, SUBMIT)
        real_run = runner_h.run_task
        runs = []

        def wrapper(*args, **kwargs):
            runs.append(kwargs.get('retry_infrastructure', False))
            record = real_run(*args, **kwargs, local_transport=local)
            (queue_dir / 'PAUSE_REQUESTED').write_text('pause before retry\n')
            return record

        with patch.object(runner_h, 'run_task', side_effect=wrapper):
            summary = queue_h.run_batch(manifest3, 'local-probe', study=self.study, firewall=self.firewall)
        self.assertEqual(runs, [False])
        self.assertEqual((summary['status'], summary['completed'], summary['pending']), ('paused', 1, 1))
        (queue_dir / 'PAUSE_REQUESTED').unlink()
        summary, seen = self._queue(manifest3, local)
        self.assertEqual((summary['status'], summary['infra_retries']), ('complete', 1))

    def test_queue_zero_api_flag_is_fail_closed_and_modes_cover_h1_and_h2(self):
        manifest = self._pause_manifest((2108,))
        for mode in ('H-P', 'H-R', 'H-P-Strict', 'H-AR-Verify-Gated', 'B-live'):
            with self.subTest(mode=mode):
                with self.assertRaises(runner_h.ZeroApiViolationError):
                    queue_h.run_batch(manifest, mode, study=self.study, firewall=self.firewall, zero_api=True)
        parser_modes = set(policies.MODES)
        self.assertTrue({'local-probe', 'H-R', 'H-P', 'B-live', 'H-P-Strict', 'h2-probe', 'R0',
                         'H-P-Verify-EA', 'H-AR-Verify-Gated'} <= parser_modes)
        self.assertTrue(set(policies.H2_LOCAL_CUTS) <= set(queue_h.ALL_CUTS))
        self.assertTrue(set(policies.LOCAL_CUTS) <= set(queue_h.ALL_CUTS))
        self._patch(patch.object(queue_h, 'Firewall', side_effect=lambda *a, **k: self.firewall))
        with patch.object(queue_h, 'run_batch', return_value={'ok': True}) as run_batch:
            queue_h.main(['run', '--manifest', str(manifest), '--mode', 'R0', '--zero-api',
                          '--pause-file', str(self.root / 'P')])
        self.assertTrue(run_batch.call_args.kwargs['zero_api'])
        self.assertEqual(run_batch.call_args.kwargs['pause_file'], self.root / 'P')
        for mode in ('h2-probe', 'R0', 'H-P-Strict'):
            with patch.object(queue_h, 'run_batch', return_value={'ok': True}):
                queue_h.main(['run', '--manifest', str(manifest), '--mode', mode])
        with patch.object(queue_h, 'score_batch', return_value=[{'scores': {}}]) as score_batch:
            queue_h.main(['score', '--manifest', str(manifest), '--mode', 'h2-probe', '--cut', 'H-P-Verify',
                          '--cut', 'H-R-Strict'])
        self.assertEqual(score_batch.call_args.kwargs['cuts'], ['H-P-Verify', 'H-R-Strict'])

    # ------------------------------------------------------------------ Hour-0 polish: probe stop, G-03/G-04/G-05
    def _stage1(self, mode, local, *, statement_chars=None, name='s1'):
        staged = self.firewall.stage_task(TASK, study=self.study, include_hidden=False)
        out = self.study / 'runs' / name
        out.mkdir(parents=True, exist_ok=True)
        stage, source = runner_h._run_session(
            TASK, staged, out, out / 'work', mode, 2108, actions=6, repairs=3, seconds=45.0, local_transport=local,
            turn1_num_predict=1025, har_mode=True, statement_chars=statement_chars)
        return stage, source, out

    def test_h2_probe_stops_after_turn_one_when_the_first_reply_exceeds_1024_tokens(self):
        for name, step in (('over', ('WRITE:good', 1025, 'length')), ('plain', ('WRITE:good', 1030, 'stop')),
                           ('trunc', ('WRITE:good', 900, 'length'))):
            with self.subTest(name):
                local = LocalScript(step, CHECK, SUBMIT)
                record = runner_h.run_task(TASK, 'h2-probe', batch=name, study=self.study, firewall=self.firewall,
                                           local_transport=local)
                stage = record['local']
                self.assertEqual(len(local.calls), 1)  # nothing after Turn 1
                self.assertEqual(stage['probe_stopped_reason'], 'first_reply_over_1024')
                self.assertEqual(stage['exit_status'], 'Escalated')
                self.assertIsNone(stage['error_category'])
                self.assertTrue(stage['early_aborted'])
                self.assertEqual(record['exit_status'], 'Escalated')
                checkpoint = read_json(runner_h.cell_path(self.study, name, 'h2-probe', TASK, 2108) / 'stage1-checkpoint.json')
                self.assertEqual(checkpoint['probe_stopped_reason'], 'first_reply_over_1024')
                self.assertEqual(checkpoint['stage_summary']['exit_status'], 'Escalated')
                self.assertEqual(checkpoint['stage_summary']['probe_stopped_reason'], 'first_reply_over_1024')
        # a compact first reply (<=1024, finish stop) keeps the full 6-action probe; H1 local-probe never stops early
        compact = LocalScript(('WRITE:good', 1024, 'stop'), CHECK, SUBMIT)
        record = runner_h.run_task(TASK, 'h2-probe', batch='compact', study=self.study, firewall=self.firewall,
                                   local_transport=compact)
        self.assertEqual(len(compact.calls), 3)
        self.assertIsNone(record['local']['probe_stopped_reason'])
        legacy = runner_h.run_task(TASK, 'local-probe', batch='legacy', study=self.study, firewall=self.firewall,
                                   local_transport=LocalScript(('WRITE:good', 1025, 'length'), 'WRITE:good', CHECK, SUBMIT))
        self.assertNotIn('probe_stopped_reason', legacy['local'])
        self.assertNotIn('command_writes', legacy['local'])  # H1 record shape is untouched
        self.assertEqual(self.ledger.summary()['requests'], 0)

    def test_probe_limits_come_from_the_mode_definition(self):
        self.assertEqual(runner_h._probe_limits('h2-probe', 6), (6, 60.0))
        self.assertEqual(runner_h._probe_limits('h2-probe', 3), (3, 60.0))
        self.assertEqual(runner_h._probe_limits('local-probe', 6), (6, policies.PROBE['max_seconds']))
        definition = policies.policy_definition('h2-probe')['local']
        self.assertEqual((definition['max_actions'], definition['max_seconds']), (6, 60.0))

    def test_command_write_detection_separates_writes_from_reads_and_runs(self):
        writes = ["cat > solution.py <<'EOF'\nprint(1)\nEOF", 'cat >solution.py', 'echo hi >> /workspace/solution.py',
                  'tee -a solution.py < x', "sed -i 's/a/b/' solution.py", 'cp /tmp/a.py solution.py',
                  'mv a.py /workspace/solution.py', "python - <<'EOF'\nopen('solution.py', 'w').write('x')\nEOF",
                  "python3 -c \"from pathlib import Path; Path('solution.py').write_text('x')\"", 'dd if=a of=solution.py']
        reads = ['cat solution.py', 'python solution.py < sample.txt', 'python3 solution.py < in > out.txt',
                 'python -I /public/check.py', 'head -n 5 solution.py', 'cp solution.py backup.py',
                 'diff solution.py old.py', 'python solution.py > solution.py.out', 'ls -la', 'grep -n def solution.py',
                 'echo solution.py', None]
        for command in writes:
            with self.subTest(write=command):
                self.assertTrue(runner_h.command_writes_solution(command))
        for command in reads:
            with self.subTest(read=command):
                self.assertFalse(runner_h.command_writes_solution(command))

    def test_record_command_extends_write_hashes_only_on_a_real_write(self):
        session = runner_h._Session(self.root / 'o', self.root / 'w', 'h2-probe', None, 45.0, har_mode=True)
        source, other = b'a\r\n', b'b\r\n'
        write = "cat > solution.py <<'EOF'\na\nEOF"
        self.assertTrue(session.record_command(1, write, None, source))
        self.assertFalse(session.record_command(2, 'cat solution.py', source, source))
        self.assertFalse(session.record_command(3, 'python solution.py < sample.txt', source, source))
        self.assertEqual(session.write_sha256s, [sha256_bytes(source)])
        self.assertEqual(reasoning_assist.detect_stall(write_sha256s=session.write_sha256s), 'none')
        self.assertTrue(session.record_command(4, write, source, source))  # identical rewrite is still a write attempt
        self.assertEqual(reasoning_assist.detect_stall(write_sha256s=session.write_sha256s), 'identical_rewrite')
        self.assertTrue(session.record_command(5, 'python gen.py', source, other))  # opaque command that changed bytes
        rows = session.command_writes
        self.assertEqual([row['is_write'] for row in rows], [True, False, False, True, True])
        self.assertEqual((rows[0]['sha_before'], rows[0]['sha_after']), (None, sha256_bytes(source)))
        self.assertEqual((rows[4]['sha_before'], rows[4]['sha_after']), (sha256_bytes(source), sha256_bytes(other)))
        self.assertEqual([row['by_hash'] for row in rows], [True, False, False, False, True])
        self.assertEqual([row['by_syntax'] for row in rows], [True, False, False, True, False])

    def test_identical_rewrite_stall_fires_only_on_a_true_identical_rewrite(self):
        self.public = EvidenceJudge('public')
        harmless = LocalScript(('WRITE:bad1', 300, 'stop'), CHECK, 'cat solution.py', 'python solution.py < sample.txt',
                               'cat solution.py', 'python solution.py < sample.txt')
        stage, _, _ = self._stage1('H-AR-Verify', harmless, name='harmless')
        self.assertEqual(stage['har_t2_stall'], 'six_actions')  # write + run + cat NEVER trigger identical_rewrite
        self.assertEqual(len(stage['write_sha256s']), 1)
        self.assertEqual([row['is_write'] for row in stage['command_writes']], [True, False, False, False, False])
        cat_only = LocalScript(('WRITE:bad1', 300, 'stop'), CHECK, 'cat solution.py', 'cat solution.py', 'cat solution.py',
                               'cat solution.py')
        stage, _, _ = self._stage1('H-AR-Verify', cat_only, name='catonly')
        self.assertNotEqual(stage['har_t2_stall'], 'identical_rewrite')
        rewrite = LocalScript(('WRITE:bad1', 300, 'stop'), CHECK, 'WRITE:bad1')  # write A + fail + rewrite identical A
        stage, _, _ = self._stage1('H-AR-Verify', rewrite, name='rewrite')
        self.assertEqual(stage['har_t2_stall'], 'identical_rewrite')
        self.assertEqual(stage['write_sha256s'][0], stage['write_sha256s'][1])
        heredoc = "cat > solution.py <<'EOF'\nbad1\nEOF"
        syntax = LocalScript((heredoc, 300, 'stop'), CHECK, heredoc)  # same, through real redirect syntax
        stage, _, _ = self._stage1('H-AR-Verify', syntax, name='syntax')
        self.assertEqual(stage['har_t2_stall'], 'identical_rewrite')
        self.assertTrue(all(row['by_syntax'] for row in stage['command_writes']))

    def test_gated_arm_closes_stage_one_at_the_first_failure_when_the_value_gate_would_skip(self):
        self.public = EvidenceJudge('public')

        def script():
            return LocalScript(('WRITE:bad1', 300, 'stop'), CHECK, 'cat solution.py', 'python solution.py < s',
                               'cat solution.py', 'python solution.py < s')

        short = script()
        stage, _, _ = self._stage1('H-AR-Verify-Gated', short, statement_chars=300, name='gate-short')
        self.assertEqual(len(short.calls), 2)  # ZERO extra Stage-1 inference after the first public failure
        self.assertTrue(stage['har_t2_gate_skipped'])
        self.assertEqual(stage['escalation_reason'], 'public_failure')
        self.assertEqual((stage['exit_status'], stage['har_t2_stall']), ('Escalated', 'none'))
        long_statement = script()
        stage, _, _ = self._stage1('H-AR-Verify-Gated', long_statement, statement_chars=950, name='gate-long')
        self.assertEqual(len(long_statement.calls), 6)  # >=950 chars keeps the T2 window open
        self.assertFalse(stage['har_t2_gate_skipped'])
        self.assertEqual(stage['har_t2_stall'], 'six_actions')
        ungated = script()
        stage, _, _ = self._stage1('H-AR-Verify', ungated, statement_chars=300, name='gate-off')
        self.assertEqual(len(ungated.calls), 6)  # the ungated arm never reads the gate
        # an unknown statement length (None) fails open to the old behaviour (window stays open)
        unknown = script()
        self._stage1('H-AR-Verify-Gated', unknown, statement_chars=None, name='gate-none')
        self.assertEqual(len(unknown.calls), 6)
        # the eligibility row records that Stage 1 was cut by the gate
        statement = STATEMENT
        derived = runner_h.derive_stage1_trigger(mode='H-AR-Verify-Gated', local=stage | {'har_t2_gate_skipped': True,
                                                 'har_t2_stall': 'none'}, source=b'bad1\r\n', statement=statement,
                                                 value_gate_enabled=True)
        self.assertFalse(derived['eligibility'].eligible)
        self.assertEqual(derived['eligibility'].skip_reason, 'value_gate')

    def test_probe_checkpoint_persists_every_judged_source_and_binds_t2_candidate_to_latest_failure(self):
        self.public = EvidenceJudge('public')
        local = LocalScript(('WRITE:bad1', 300, 'stop'), CHECK, 'WRITE:bad2', CHECK, 'WRITE:bad3', CHECK, SUBMIT)
        record = self.run_cell('h2-probe', local)
        out = self.out('h2-probe')
        checkpoint = read_json(out / 'stage1-checkpoint.json')
        judged = checkpoint['judged_sources']
        self.assertEqual([item['status'] for item in judged], ['failed', 'failed', 'failed'])
        for item in judged:  # failing sources are snapshotted exactly like passing ones
            self.assertEqual(sha256_bytes((out / item['snapshot']).read_bytes()), item['source_sha256'])
        per_turn = checkpoint['solution_after_turn']
        self.assertGreaterEqual(len(per_turn), 6)
        self.assertEqual([item['sha256'] for item in per_turn[:6]],
                         [sha256_bytes(source) for source in (b'bad1\r\n', b'bad1\r\n', b'bad2\r\n', b'bad2\r\n',
                                                              b'bad3\r\n', b'bad3\r\n')])
        for item in per_turn:
            self.assertEqual(sha256_bytes((out / item['snapshot']).read_bytes()), item['sha256'])
        self.assertEqual([row['is_write'] for row in checkpoint['command_writes']][:3], [True, True, True])
        self.assertEqual((checkpoint['t2_replay']['stall'], checkpoint['t2_replay']['turn_index']), ('second_failure', 4))
        candidate = checkpoint['candidate']
        self.assertEqual(candidate['trigger_kind'], 'T2')
        # the stall-turn candidate is the latest failure AT the stall (bad2), not the final solution (bad3)
        self.assertEqual(candidate['candidate_sha256'], sha256_text('bad2\r\n'))
        self.assertEqual(candidate['evidence_source_sha256'], candidate['candidate_sha256'])
        self.assertFalse(candidate['evidence_candidate_mismatch'])
        self.assertEqual(candidate['evidence']['actual'], sha256_bytes(b'bad2\r\n')[:8])
        self.assertTrue(candidate['eligibility']['predicates']['T2'])
        self.assertEqual(checkpoint['latest_failure']['source_sha256'], sha256_bytes(b'bad3\r\n'))
        self.assertEqual(checkpoint['first_failure']['source_sha256'], sha256_bytes(b'bad1\r\n'))
        self.assertEqual(checkpoint['root_sha256'], runner_h.seal_checkpoint_root(checkpoint))
        self.assertEqual(checkpoint['ollama']['raw_files'].keys(), {'ollama-requests.json', 'ollama-responses.json'})
        self.assertEqual(checkpoint['public_binding_sha256'], runner_h._public_binding_sha(
            self.firewall.stage_task(TASK, study=self.study, include_hidden=False)))
        self.assertEqual(record['local']['latest_failure_source_sha256'], sha256_bytes(b'bad3\r\n'))

    def test_t2_candidate_is_the_latest_failure_and_a_mismatch_is_skipped_and_logged(self):
        self.public = EvidenceJudge('public')
        local = LocalScript(('WRITE:bad1', 300, 'stop'), CHECK, 'WRITE:bad2', CHECK)
        stage, source, out = self._stage1('H-AR-Verify', local, name='align')
        self.assertEqual(stage['har_t2_stall'], 'second_failure')
        self.assertEqual(stage['latest_failure_source_sha256'], sha256_bytes(b'bad2\r\n'))
        self.assertEqual(stage['latest_failure_evidence']['source_sha256'], sha256_bytes(b'bad2\r\n'))
        self.assertEqual(stage['first_failure_source_sha256'], sha256_bytes(b'bad1\r\n'))
        derive = runner_h.derive_stage1_trigger
        derived = derive(mode='H-AR-Verify', local=stage, source=b'bad2\r\n', statement=STATEMENT, out=out)
        self.assertEqual(derived['trigger_kind'], 'T2')
        self.assertTrue(derived['eligibility'].eligible)
        self.assertEqual(derived['cand_sha'], sha256_text('bad2\r\n'))
        self.assertEqual(derived['cand_sha'], derived['evidence_source_sha256'])
        # solution.py edited after the failure: the candidate is rebound to the judged failing bytes
        derived = derive(mode='H-AR-Verify', local=stage, source=b'edited\r\n', statement=STATEMENT, out=out)
        self.assertEqual(derived['cand_bytes'], b'bad2\r\n')
        self.assertTrue(derived['eligibility'].eligible)
        # evidence and candidate that cannot be aligned: fail closed, never silently repaired
        derived = derive(mode='H-AR-Verify', local=stage, source=b'edited\r\n', statement=STATEMENT)
        self.assertEqual(derived['trigger_kind'], 'T2')
        self.assertFalse(derived['eligibility'].eligible)
        self.assertEqual(derived['eligibility'].skip_reason, 'evidence_candidate_mismatch')
        self.assertTrue(derived['evidence_candidate_mismatch'])
        self.assertEqual(derived['log'], ['evidence_candidate_mismatch'])
        state = runner_h.stage1_checkpoint_state(mode='H-AR-Verify', local=stage, source=b'edited\r\n', statement=STATEMENT)
        self.assertEqual((state['skip_reason'], state['evidence_candidate_mismatch']),
                         ('evidence_candidate_mismatch', True))


if __name__ == '__main__':
    unittest.main()
