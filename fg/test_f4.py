"""Mocked FG4 checks, runner integration, fork planning and analysis."""

import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from guided_agent.common import read_json, sha256_bytes, write_json

from fg import f3_augment, f3_gate, f3_specs, f4_tdd as f4, g3_replan, plan_f4, runner_fg
from fg.test_analyze_fg3 import TASK, _collect, make_run, make_study
from fg.test_f3 import GOOD_RESPONSE, KEEP_TEXT, PUBLIC, REPAIR_TEXT, STATEMENT, fake_runner
from fg.test_g3 import _MockBudget, _MockRuntime

CHECK = 'python -I /public/check.py'
PASS = {'label': 'PASS'}
STRESS_WITNESS = {'kind': 'timeout', 'input_bytes': 800_000, 'input_head': '200000\nonly preview'}
STRESS = {'label': 'STRESS_FAILURE', 'witness': STRESS_WITNESS, 'stress_failure': STRESS_WITNESS}
ORACLE = {'label': 'BOUNDED_ORACLE_MISMATCH',
          'witness': {'input': '225\n', 'kind': 'oracle_mismatch', 'candidate_output': '3\n',
                      'expected_output': '4\n', 'violations': []}}
PROPERTY = {'label': 'VERIFIED_PROPERTY_VIOLATION',
            'witness': {'input': '36\n', 'kind': 'property', 'candidate_output': 'wrong\n',
                        'violations': [('POST-1', 'expected an integer')], 'properties': {'POST-1': 'One integer'}}}


def verdict(source, status='pass', report='Public report.  \r\n\n'):
    return {'task_id': TASK, 'suite': 'public', 'status': status, 'code_sha256': sha256_bytes(source), 'report': report}


class TestF4(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def controller(self, arm='F4-tdd', **kwargs):
        return f4.F4Controller(arm=arm, statement=STATEMENT, plan_text='Original plan.', task_id=TASK,
                               out_dir=self.root / arm, **kwargs)

    def check(self, controller, source=b'print(1)\n', status='pass', action=2, **kwargs):
        result = verdict(source, status) | kwargs
        return controller.on_public_check(result=result, source=source, digest=sha256_bytes(source),
                                          budget=SimpleNamespace(actions=action, action_limit=20),
                                          deadline=time.monotonic() + 30)

    def env(self, judge, *, controller=None, f3_controller=None, f4_controller=None, attempts=None):
        cls, env_cls = runner_fg.make_classes(
            _MockRuntime, judge=judge, task_id=TASK, attempts=attempts if attempts is not None else [],
            guidance_text='Original plan.', template='{{task}}\n{{guide}}', controller=controller,
            f2_controller=f3_controller, f4_controller=f4_controller)
        env = env_cls(budget=_MockBudget(), deadline=time.monotonic() + 60.0)
        env.budget.tested = Mock(wraps=env.budget.tested)
        env._file_bytes = b'print(1)\n'
        return cls([], env, instance_template='{{task}}'), env

    def test_single_compact_oracle_report_with_full_input_in_observation(self):
        controller = self.controller()
        inp = '17\n' + '1\n' * 15 + 'end\n'
        gate_result = ORACLE | {'witness': ORACLE['witness'] | {'input': inp}}
        with patch.object(f3_gate, 'gate_one', return_value=gate_result):
            extra, rc = self.check(controller)
        self.assertEqual(rc, 1)
        self.assertIn(inp.replace('\n', '␊'), extra)
        self.assertIn("Your program's output:\n3\n", extra)
        self.assertIn('Expected output from the brute-force reference:\n4\n', extra)
        self.assertIn(f4.TEMPLATES['tail'], extra)
        self.assertLessEqual(len(extra.splitlines()), 25)
        merged = f4.compose_output('x' * 12_000, extra)
        self.assertLessEqual(len(merged), 6000)
        self.assertEqual(merged.count(f4.TEMPLATES['header']), 1)
        self.assertTrue(merged.endswith(extra + '\n'))
        self.assertEqual(controller.record['reports'][0]['component'], 'reference')

    def test_public_failure_shows_only_tiny_semantics(self):
        controller = self.controller()
        with patch.object(f3_gate, 'gate_one', side_effect=[PROPERTY, STRESS]):
            semantic, rc = self.check(controller, status='candidate_failure')
            self.assertEqual(rc, 1)
            self.assertIn('An extra test also failed.', semantic)
            self.assertIn('Input:\n36\n', semantic)
            self.assertIn('Violated property POST-1: One integer', semantic)
            self.assertIn('Checker message: expected an integer', semantic)
            self.assertEqual(self.check(controller, b'print(2)', status='candidate_failure'), ('', 1))

    def test_dedup_and_report_cap_do_not_cap_gate_runs(self):
        controller = self.controller()
        with patch.object(f3_gate, 'gate_one', return_value=ORACLE) as gate:
            self.assertEqual(self.check(controller)[1], 1)
            self.assertEqual(self.check(controller), ('', 0))
            self.assertEqual(self.check(controller, b'print(2)')[1], 1)
            self.assertEqual(self.check(controller, b'print(3)', status='candidate_failure')[1], 1)
            for i in range(4, 16):
                self.assertEqual(self.check(controller, f'print({i})'.encode(), status='candidate_failure'), ('', 1))
        self.assertEqual(gate.call_count, 15)
        self.assertTrue(controller.record['checks'][1]['memoized'])
        self.assertEqual(len(controller.record['reports']), 3)
        self.assertEqual(controller.record['escalation_point']['action'], 2)

    def test_public_result_always_controls_budget(self):
        controller = self.controller()
        attempts = []
        judge = SimpleNamespace(run=Mock(side_effect=lambda task, source, **kw: verdict(source)))
        _, env = self.env(judge, f4_controller=controller, attempts=attempts)
        with patch.object(f3_gate, 'gate_one', return_value=ORACLE):
            out = env.execute({'command': CHECK})
        digest = sha256_bytes(env.snapshot())
        self.assertEqual(out['returncode'], 1)
        self.assertEqual(attempts[0]['result']['status'], 'pass')
        self.assertEqual(env.evidence[-1]['f4']['public_returncode'], 0)
        env.budget.tested.assert_called_once_with(digest, 0)
        env.execute({'command': 'WRITE:print(2)'})
        self.assertEqual(env.budget.repairs, 0)

    def test_output_identical_to_c_for_clean_or_unavailable_spec(self):
        for status, gate in [('pass', PASS), ('pass', {'label': 'NO_ADMITTED_CHECKS'}),
                             ('candidate_failure', {'label': 'VERIFIER_ERROR'})]:
            with self.subTest(status=status, gate=gate):
                judge = SimpleNamespace(run=lambda task, source, **kw: verdict(source, status))
                _, baseline = self.env(judge)
                _, treatment = self.env(judge, f4_controller=self.controller())
                with patch.object(f3_gate, 'gate_one', return_value=gate):
                    self.assertEqual(treatment.execute({'command': CHECK}), baseline.execute({'command': CHECK}))
                self.assertEqual(treatment.budget.tested.call_args, baseline.budget.tested.call_args)

    def test_stress_control_evaluates_stress_independently_of_tiny_failure(self):
        stress_input = '200000\n' + 'secret-tail\n' * 1000

        def docker(script, payload, **kwargs):
            return [[{'status': 'runtime_error', 'stderr': 'tiny crash'} if c['input'] == '1\n' else
                     {'status': 'timeout', 'elapsed': 6.9} for c in payload['cases']]]

        bank = {'usable': True, 'small_cases': [{'input': '1\n', 'ref_output': '1\n'}],
                'stress_inputs': [stress_input]}
        result = f3_gate.gate_one(b'print(1)', bank, docker_runner=docker)
        self.assertEqual(result['label'], 'VERIFIED_PROPERTY_VIOLATION')
        self.assertEqual(result['stress_failure']['kind'], 'timeout')
        runner = Mock(side_effect=docker)
        controller = self.controller('F4-stress', bank=bank, docker_runner=runner)
        extra, rc = self.check(controller)
        self.assertEqual(rc, 1)
        self.assertIn(f'Large input ({len(stress_input)} characters); first line: 200000', extra)
        self.assertIn('6.9 s', extra)
        self.assertNotIn('secret-tail', extra)
        self.assertNotIn('POST-EXIT', extra)
        self.assertEqual(self.check(controller, b'print(2)', status='candidate_failure'), ('', 1))
        self.assertEqual(runner.call_count, 2)
        self.assertTrue(all(call.args[1]['cases'][0]['input'] == stress_input for call in runner.call_args_list))
        self.assertEqual(controller.record['reports'][0]['component'], 'stress:timeout')

    def test_gate_deadline_bounds_and_logs_docker_timeout(self):
        runner = Mock(side_effect=subprocess.TimeoutExpired('mock dispatch', 20))
        controller = self.controller(bank={'usable': True, 'stress_inputs': ['1\n']}, docker_runner=runner)
        self.assertEqual(self.check(controller), ('', 0))
        self.assertEqual(self.check(controller), ('', 0))
        self.assertEqual(self.check(controller), ('', 0))
        self.assertEqual(runner.call_count, 2)
        self.assertGreater(runner.call_args.kwargs['timeout'], 0)
        self.assertLessEqual(runner.call_args.kwargs['timeout'], f4.GATE_TIMEOUT_SECONDS)
        first, second, cached = controller.record['checks']
        for check in (first, second):
            self.assertTrue(check['gate_timed_out'])
            self.assertFalse(check['memoized'])
            self.assertEqual((check['gate_label'], check['gate_reason']), ('VERIFIER_ERROR', 'gate_timeout'))
        self.assertTrue(cached['memoized'])
        self.assertFalse(cached['gate_timed_out'])
        self.assertEqual(cached['gate_seconds'], 0)
        self.assertEqual(controller.finalize()['gate_timeouts'], 2)

    def test_gate_retries_verifier_error_and_memoizes_recovery(self):
        controller = self.controller()
        with patch.object(f3_gate, 'gate_one', side_effect=[{'label': 'VERIFIER_ERROR'}, PASS]) as gate:
            for _ in range(3):
                self.assertEqual(self.check(controller), ('', 0))
        self.assertEqual(gate.call_count, 2)
        self.assertEqual([c['gate_label'] for c in controller.record['checks']], ['VERIFIER_ERROR', 'PASS', 'PASS'])
        self.assertEqual([c['gate_attempt'] for c in controller.record['checks']], [1, 2, 2])
        self.assertEqual(controller.choose_submission(b'print(1)\n')[1]['chosen_category'], 'clean')

    def test_gate_budget_admits_full_default_candidate_dispatch(self):
        bank = {'usable': True, 'small_cases': [{'input': f'{i}\n'} for i in range(f3_specs.MAX_SMALL_CASES)],
                'stress_inputs': ['large'] * f3_specs.MAX_STRESS_INPUTS}

        def docker(script, payload, *, timeout, **kwargs):
            self.assertAlmostEqual(timeout, 30 + sum(case['timeout'] + 0.3 for case in payload['cases']))
            return [[{'status': 'timeout'} for _ in payload['cases']]]

        controller = self.controller(bank=bank, docker_runner=docker)
        report, rc = self.check(controller)
        self.assertEqual(rc, 1)
        self.assertIn('POST-EXIT', report)
        self.assertFalse(controller.record['checks'][0]['gate_timed_out'])

    def test_later_checker_timeout_preserves_classified_witness_and_retry(self):
        bank = {'usable': True, 'small_cases': [{'input': '1\n', 'ref_output': '1\n'}, {'input': '2\n'}],
                'stress_inputs': ['large'], 'module_code': 'checker', 'admitted_properties': {'POST-1': 'Integer'}}
        ok = {'status': 'ok', 'output': '1\n'}
        for first, stress, label, detail in [
            ({'status': 'runtime_error', 'stderr': 'crash'}, ok, 'VERIFIED_PROPERTY_VIOLATION', 'POST-EXIT'),
            (ok | {'output': 'wrong'}, ok, 'BOUNDED_ORACLE_MISMATCH', 'Expected output'),
            (ok, {'status': 'timeout'}, 'STRESS_FAILURE', 'did not finish'),
        ]:
            with self.subTest(label=label):
                timeout = subprocess.TimeoutExpired('mock dispatch', 20)
                runner = Mock(side_effect=[[[first, ok, stress]], timeout, timeout])
                controller = self.controller(bank=bank, docker_runner=runner)
                report, rc = self.check(controller)
                self.assertEqual(rc, 1)
                self.assertIn(detail, report)
                self.assertEqual(self.check(controller), ('', 0))
                self.assertEqual(self.check(controller), ('', 0))
                checks = controller.record['checks']
                self.assertEqual([check['gate_label'] for check in checks], [label] * 3)
                self.assertTrue(checks[0]['gate_timed_out'])
                self.assertTrue(checks[1]['gate_timed_out'])
                self.assertTrue(checks[2]['memoized'])

    def test_missing_tiny_output_is_unchecked_and_receives_no_report(self):
        bank = {'usable': True, 'small_cases': [{'input': '1\n', 'ref_output': ''}], 'stress_inputs': ['large']}
        ok = {'status': 'ok', 'output': ''}
        dropped = {'status': 'ok', 'output': None, 'output_bytes': 200_001}
        missing = {'status': 'ok'}
        cases = [[ok, ok], [dropped, ok], [missing, ok], [ok, {'status': 'timeout'}],
                 [ok | {'output': 'wrong'}, ok]]
        controller = self.controller(bank=bank, docker_runner=Mock(side_effect=[[rows] for rows in cases]))
        sources = [f'print({i})'.encode() for i in range(len(cases))]
        for i, source in enumerate(sources):
            _, rc = self.check(controller, source)
            self.assertEqual(rc, int(i >= 3))
        self.assertEqual([c['gate_label'] for c in controller.record['checks']],
                         ['PASS', 'UNCHECKED', 'UNCHECKED', 'STRESS_FAILURE', 'BOUNDED_ORACLE_MISMATCH'])
        chosen, acceptance = controller.choose_submission(sources[-1])
        self.assertEqual(chosen, sources[0])
        self.assertEqual([c['category'] for c in acceptance['public_passing']],
                         ['clean', 'unchecked', 'unchecked', 'stress', 'semantic'])

    def test_property_report_shows_matching_reference_and_clips_outputs(self):
        inp = '36\n'
        for value in ('a\n' * 20, 'x' * 1200):
            with self.subTest(line_length=len(value.splitlines()[0])):
                bank = {'usable': True, 'small_cases': [{'input': inp, 'ref_output': value}], 'module_code': 'checker',
                        'admitted_properties': {'POST-1': 'One integer'}}
                runner = Mock(side_effect=[[[{'status': 'ok', 'output': value}]],
                                           [{'status': 'ok', 'value': [['POST-1', 'expected an integer']]}]])
                controller = self.controller(bank=bank, docker_runner=runner)
                report, rc = self.check(controller)
                self.assertEqual(rc, 1)
                output_section = report.split(f4.TEMPLATES['observed'] + '\n', 1)[1]
                observed, remainder = output_section.split('\n' + f4.TEMPLATES['expected'] + '\n', 1)
                expected = remainder.split('\nViolated property')[0]
                for output in (observed, expected):
                    self.assertLessEqual(len(output), 800)
                    self.assertLessEqual(len(output.splitlines()), 12)
                    self.assertTrue(output.endswith('(truncated)'))

    def test_crash_witness_limits_stderr_and_shows_reference(self):
        stderr = 'secret\n' * 6 + 'z' * 360 + 'last error'
        tiny = {'kind': 'semantic', 'witness': {'input': '1\n', 'kind': 'runtime_error',
                                               'expected_output': '42', 'stderr_tail': stderr}}
        large = {'kind': 'stress', 'witness': STRESS_WITNESS | {'kind': 'runtime_error', 'stderr_tail': stderr,
                                                              'input_head': '200000\ronly preview'}}
        tiny_report = f4.render_report(tiny, public_status='pass', judge_time_limit_s=6)
        large_report = f4.render_report(large, public_status='pass', judge_time_limit_s=6)
        self.assertIn('Expected output from the brute-force reference:\n42', tiny_report)
        self.assertNotIn('only preview', large_report)
        for message, prefix, next_section in ((tiny_report, '(runtime error) ', f4.TEMPLATES['expected']),
                                              (large_report, 'crashed on this input: ', f4.TEMPLATES['tail'])):
            rendered = message.split(prefix, 1)[1].split('\n' + next_section, 1)[0]
            self.assertLessEqual(len(rendered), 300)
            self.assertLessEqual(len(rendered.splitlines()), 5)
            self.assertTrue(rendered.startswith('(truncated)'))
            self.assertTrue(rendered.endswith('last error'))
            self.assertNotIn('secret', rendered)

    def test_hook_exclusion_extends_both_local_clocks(self):
        controller = self.controller()
        judge = SimpleNamespace(run=lambda task, source, **kw: verdict(source))
        agent, env = self.env(judge, f4_controller=controller)
        deadline, start = env.deadline, agent._start_time
        with patch.object(f3_gate, 'gate_one', return_value=PASS):
            env.execute({'command': CHECK})
        self.assertGreater(controller.hook_seconds, 0)
        self.assertGreaterEqual(env.deadline - deadline + 1e-7, controller.hook_seconds)
        self.assertAlmostEqual(env.deadline - deadline, agent._start_time - start, places=5)

    def test_acceptance_order_and_public_only_counterfactual(self):
        controller = self.controller()
        sources = [f'print({i})'.encode() for i in range(5)]
        with patch.object(f3_gate, 'gate_one', side_effect=[PASS, PASS, ORACLE, STRESS, ORACLE]):
            for src in sources[:4]:
                self.check(controller, src)
            chosen, acc = controller.choose_submission(sources[4], public_judge=verdict)
        self.assertEqual(chosen, sources[1])
        self.assertEqual(acc['chosen_category'], 'clean')
        self.assertEqual(acc['public_only_sha256'], sha256_bytes(sources[4]))
        self.assertEqual(acc['public_only_category'], 'semantic')
        self.assertTrue(acc['judged_after_run'])
        self.assertTrue(acc['differs_from_public_only'])
        controller = self.controller()
        with patch.object(f3_gate, 'gate_one', side_effect=[STRESS, ORACLE]):
            self.check(controller, sources[0])
            self.check(controller, sources[1])
            self.assertEqual(controller.choose_submission(sources[1])[0], sources[0])

    def test_finish_preserves_final_and_never_selects_public_failure(self):
        controller = self.controller()
        first, final = b'print(1)', b'print(2)'
        with patch.object(f3_gate, 'gate_one', return_value=PASS):
            self.check(controller, first)
            self.check(controller, final, status='candidate_failure')
        (self.root / 'solution.py').write_bytes(final)
        judge = SimpleNamespace(run=Mock())
        run = {'local_coding_seconds': 15, 'local_coding_seconds_net': 12, 'usage': {}}
        runner_fg._f4_finish(run, controller, self.root, judge, TASK)
        judge.run.assert_not_called()
        self.assertEqual((self.root / 'solution.py').read_bytes(), first)
        self.assertEqual((self.root / 'solution.pre_f4_select.py').read_bytes(), final)
        self.assertEqual(run['f4']['local_coding_seconds_net'], 12)
        self.assertEqual(read_json(controller.out_dir / 'summary.json'), run['f4'])
        only_fail = self.controller()
        with patch.object(f3_gate, 'gate_one', return_value=PASS):
            self.check(only_fail, final, status='candidate_failure')
        self.assertEqual(only_fail.choose_submission(final)[0], final)

    def test_escalation_requires_earlier_report_on_public_pass_and_delivers_once(self):
        provider = f3_augment.F3FixedProvider(REPAIR_TEXT)
        controller = self.controller('F4-tdd-esc', provider=provider)
        with patch.object(f3_gate, 'gate_one', side_effect=[ORACLE, PROPERTY, ORACLE, STRESS]):
            self.check(controller, b'print(0)', status='candidate_failure', action=2)
            self.check(controller, b'print(1)', action=4)
            self.assertEqual(provider.calls, 0)
            judge = SimpleNamespace(run=lambda task, source, **kw: verdict(source))
            agent, env = self.env(judge, f4_controller=controller)
            env._file_bytes = b'print(2)'
            with patch.object(runner_fg, 'write_workspace_files', return_value=[f4.WITNESS_PATH]) as files:
                observations = agent.execute_actions({'extra': {'actions': [{'command': CHECK}]}})
                self.assertEqual(len(observations), 2)
                self.assertIn(f4.TEMPLATES['header'], observations[0]['content'])
                self.assertIn(f4.WITNESS_PATH, observations[1]['content'])
                files.assert_called_once_with(env.container_id, {'f3_witness.in': b'225\n'})
                self.check(controller, b'print(3)', action=8)
                self.assertIsNone(controller.deliver(agent, write_files_fn=files))
        self.assertEqual(provider.calls, 1)
        self.assertEqual(provider.packets[0]['prompt_id'], 'F3-review-v1')
        self.assertEqual(controller.record['escalation_point']['candidate_sha256'], sha256_bytes(b'print(2)'))
        self.assertTrue(controller.record['escalation']['delivered'])
        self.assertEqual(len(controller.record['reports']), 3)

    def test_escalation_mentions_witness_only_after_confirmed_write(self):
        for gate, write_error in [(ORACLE, OSError('docker write failed')), (ORACLE, None), (STRESS, None)]:
            with self.subTest(label=gate['label'], error=write_error):
                controller = self.controller('F4-tdd-esc', provider=f3_augment.F3FixedProvider(REPAIR_TEXT))
                with patch.object(f3_gate, 'gate_one', return_value=gate):
                    self.check(controller, action=4)
                    self.check(controller, action=5)
                agent = Mock()
                writer = Mock(return_value=[], side_effect=write_error)
                controller.deliver(agent, write_files_fn=writer)
                message = agent.add_messages.call_args.args[0]['content']
                self.assertNotIn(f4.WITNESS_PATH, message)
                artifact = read_json(controller.out_dir / 'esc_review.json')
                self.assertEqual(artifact['workspace_files'], [])
                self.assertEqual(artifact['message'], message)
                self.assertEqual(writer.call_count, int(gate is ORACLE))
                self.assertEqual(bool(controller.record['errors']), bool(write_error))

    def test_escalation_packet_uses_bounded_witness_previews(self):
        provider = f3_augment.F3FixedProvider(KEEP_TEXT)
        controller = self.controller('F4-tdd-esc', provider=provider)
        gate = ORACLE | {'witness': ORACLE['witness'] | {
            'candidate_output': 'a\n' * 15 + 'END ACTUAL', 'expected_output': 'b' * 1000 + 'END EXPECTED'}}
        with patch.object(f3_gate, 'gate_one', return_value=gate):
            self.check(controller, action=4)
            self.check(controller, action=5)
        packet = provider.packets[0]['user_message']
        self.assertEqual(packet.count('(truncated)'), 2)
        self.assertNotIn('END ACTUAL', packet)
        self.assertNotIn('END EXPECTED', packet)

    def test_fork_escalates_only_when_checks_match_source_through_point(self):
        first, at_point, different = b'print(1)', b'print(2)', b'print(3)'
        point = {'action': 5, 'candidate_sha256': sha256_bytes(at_point)}
        fork = point | {'check_prefix': [{'action': 2, 'candidate_sha256': sha256_bytes(first)}, point]}
        for initial, last, action, last_gate, should_review in [
            (first, at_point, 5, ORACLE, True),
            (first, at_point, 4, ORACLE, False),
            (first, different, 5, ORACLE, False),
            (different, at_point, 5, ORACLE, False),
            (first, at_point, 5, PASS, False),
        ]:
            with self.subTest(initial=initial, last=last, action=action, gate=last_gate):
                provider = f3_augment.F3FixedProvider(KEEP_TEXT)
                controller = self.controller('F4-tdd-esc', provider=provider, fork_of=fork)
                with patch.object(f3_gate, 'gate_one', side_effect=[ORACLE, last_gate]):
                    self.check(controller, initial, action=2)
                    self.check(controller, last, action=action)
                escalation = controller.finalize()['escalation']
                self.assertEqual(escalation['requested'], should_review)
                self.assertEqual(escalation['matches_source_point'], should_review)
                self.assertEqual(escalation.get('escalation_skipped'), None if should_review else 'diverged')
                self.assertEqual(provider.calls, int(should_review))

    def test_keep_delivers_no_review_and_does_not_stop_tdd_reports(self):
        provider = f3_augment.F3FixedProvider(KEEP_TEXT)
        controller = self.controller('F4-tdd-esc', provider=provider)
        with patch.object(f3_gate, 'gate_one', return_value=STRESS):
            self.check(controller, action=2)
            self.assertEqual(self.check(controller, action=3), ('', 0))
            self.assertIsNone(controller.pending)
            self.assertEqual(self.check(controller, b'print(2)', action=4)[1], 1)
        self.assertEqual(provider.calls, 1)
        self.assertIn('Large input (800000 characters); first line: 200000', provider.packets[0]['user_message'])
        self.assertNotIn('only preview', provider.packets[0]['user_message'])
        self.assertFalse(controller.record['escalation']['delivered'])
        self.assertTrue(controller.record['escalation']['abstained'])

    def test_lazy_authoring_counts_failures_on_first_bound_public_failure(self):
        task_dir = self.root / 'bundles' / TASK
        spec_dir = self.root / 'f3' / 'specs'
        write_json(task_dir / 'public_tests.json', PUBLIC)
        bad = GOOD_RESPONSE.replace('import re', 'import os')
        lazy = f3_specs.F3LazySpec(task_id=TASK, statement=STATEMENT, task_bundle_dir=task_dir, spec_dir=spec_dir,
                                   allow_author=True, fixed_responses=[bad], docker_runner=fake_runner)
        controller = self.controller(spec=lazy)
        self.check(controller, b'', status='candidate_failure')
        self.check(controller, code_sha256='wrong digest')
        self.assertEqual(lazy.telemetry['author_attempts'], 0)
        self.check(controller, status='candidate_failure')
        self.check(controller, b'print(2)')
        telemetry = controller.record['spec_telemetry']
        self.assertEqual(telemetry['author_attempts'], 2)
        self.assertEqual(len(telemetry['author_failures']), 2)
        self.assertEqual(len(list((spec_dir / 'bundles').glob('*.fail*.json'))), 2)
        self.assertGreater(controller.spec_author_seconds, 0)
        next_seed = f3_specs.F3LazySpec(task_id=TASK, statement=STATEMENT, task_bundle_dir=task_dir,
                                        spec_dir=spec_dir, allow_author=True, fixed_responses=[GOOD_RESPONSE])
        other = self.controller(spec=next_seed)
        self.check(other)
        self.assertEqual(other.record['spec_telemetry']['status'], 'author_failed_previously')
        self.assertEqual(other.record['spec_telemetry']['author_attempts'], 0)

    def test_f4_hook_strict_noop_for_c_g3_and_f3(self):
        g3c = g3_replan.GController3(mode='replan', provider=g3_replan.FixedProvider3(text=''),
                                     statement=STATEMENT, plan_text='plan', task_id=TASK, out_dir=self.root / 'g3',
                                     trigger_policy='strict', arm='G3-replan', seed=2108, draw_index=1)
        f3c = f3_augment.F3Controller(arm='F3-verify', provider=f3_augment.F3FixedProvider(KEEP_TEXT),
                                      statement=STATEMENT, plan_text='plan', task_id=TASK, out_dir=self.root / 'f3')
        judge = SimpleNamespace(run=lambda task, source, **kw: verdict(source))
        _, control = self.env(judge)
        expected = control.execute({'command': CHECK})
        with patch.object(f4, 'build_controller_from_spec') as build, patch.object(f4.F4Controller, 'on_public_check') as hook:
            for arm, g, f3 in [('C', None, None), ('G3-replan', g3c, None), ('F3-verify', None, f3c)]:
                with self.subTest(arm=arm):
                    new_hook = runner_fg._build_f4_hook({'arm': arm, 'f4': {'templates_sha256': 'invalid'}},
                                                        self.root, self.root, STATEMENT, 'plan', TASK)
                    self.assertIsNone(new_hook)
                    _, env = self.env(judge, controller=g, f3_controller=f3, f4_controller=new_hook)
                    self.assertEqual(env.execute({'command': CHECK}), expected)
                    self.assertNotIn('f4', env.evidence[-1])
            build.assert_not_called()
            hook.assert_not_called()

    def test_planner_preserves_state_and_forks_only_matching_source(self):
        plan = self.root / 'plan.json'
        write_json(plan, {'kind': 'plan', 'prompt_id': 'plan-v1', 'task_id': TASK})
        state = {'task_id': TASK, 'seed': 2108, 'state_id': 'P3:abc999_x@2108', 'plan': str(plan), 'cohort': 'saved'}
        others = [dict(state, state_id='cen3:abc999_x@2108'), dict(state, seed=2109, state_id='P3:abc999_x@2109')]
        specs = plan_f4.build_f4_specs('dev', [state], study=self.root, lazy_author=False)
        self.assertEqual([s['arm'] for s in specs], ['F4-tdd', 'F4-stress'])
        self.assertTrue(all((s['batch'], s['cohort'], s['state_id']) == ('dev', 'saved', state['state_id'])
                            for s in specs))
        source = self.root / 'runs' / 'dev'
        point = {'reached': True, 'action': 5, 'candidate_sha256': sha256_bytes(b'print(2)')}
        earlier = {'action': 3, 'candidate_sha256': sha256_bytes(b'print(1)')}
        write_json(source / 'qualifying' / 'result.json', state | {
            'arm': 'F4-tdd', 'run_id': 'qualifying', 'f4': {'escalation_point': point,
                'checks': [earlier | {'public_status': 'pass'}, point, {'action': 7, 'candidate_sha256': None}]}})
        write_json(source / 'no-point' / 'result.json', others[1] | {'arm': 'F4-tdd', 'f4': {}})
        fork, = plan_f4.build_f4_specs('fork', [state, *others], [plan_f4.ESC_ARM], study=self.root,
                                      escalation_from=source, provider='fixed')
        self.assertEqual(fork['state_id'], state['state_id'])
        self.assertEqual(fork['fork_of']['candidate_sha256'], point['candidate_sha256'])
        self.assertEqual(fork['fork_of']['check_prefix'], [earlier, {k: point[k] for k in earlier}])
        self.assertEqual(fork['f4']['prompt_id'], 'F3-review-v1')
        with self.assertRaises(ValueError):
            plan_f4.build_f4_specs('fork', [state], [plan_f4.ESC_ARM], study=self.root)

    def test_runner_refuses_f4_plan_digest_mismatch(self):
        path = self.root / 'plan.json'
        raw = {'kind': 'plan', 'prompt_id': 'plan-v1', 'task_id': TASK}
        write_json(path, raw)
        state = {'task_id': TASK, 'seed': 2108, 'plan': str(path)}
        spec, _ = plan_f4.build_f4_specs('dev', [state], study=self.root, lazy_author=False)
        with patch.object(runner_fg.guidance, 'load_for_run', return_value=({'text': 'Original plan.'}, raw)):
            self.assertEqual(runner_fg._load_plan(spec, STATEMENT, TASK)[0], 'Original plan.')
            write_json(path, raw | {'text': 'Changed plan.'})
            for arm in f4.F4_ARMS:
                with self.subTest(arm=arm), self.assertRaisesRegex(ValueError, 'F4 plan_sha256'):
                    runner_fg._load_plan(spec | {'arm': arm}, STATEMENT, TASK)
            self.assertEqual(runner_fg._load_plan(spec | {'arm': 'C'}, STATEMENT, TASK)[0], 'Original plan.')

    def test_child_honors_configured_outer_timeout(self):
        spec = {'run_id': 'f4-outer', 'arm': 'F4-tdd', 'output': str(self.root / 'f4-outer')}
        with patch.object(runner_fg.subprocess, 'run', return_value=SimpleNamespace(stdout='', stderr='')) as run:
            runner_fg.run_child(spec, timeout=1600)
        self.assertEqual(run.call_args.kwargs['timeout'], 1600)

    def test_analyzer_prefers_state_source_and_exposes_acceptance(self):
        study = make_study(self.root)
        runs = study['s3'] / 'runs'
        make_run(runs / 'f4v-c', 'correct-c', 'C', state_id='f4v:abc999_x@2120', hidden=('pass', 10))
        acceptance = {'chosen_sha256': 'chosen', 'public_only_sha256': 'public', 'differs_from_public_only': True}
        make_run(runs / 'f4v', 'f4-variant', 'F4-tdd-esc', state_id='f4v:abc999_x@2120',
                 hidden=('candidate_failure', 7), extra={'f4': {
                     'reports': [{'component': 'reference'}, {'component': 'reference'}, {'component': 'POST-EXIT'}],
                     'escalation_point': {'action': 5}, 'escalation': {'requested': True, 'verdict': 'KEEP'},
                     'acceptance': acceptance}})
        rows, _, _ = _collect(study, 'f4v')
        row = rows['f4-variant']
        self.assertEqual((row['c_run'], row['outcome_vs_c']), ('correct-c', 'regression'))
        self.assertEqual(row['report_components'], {'reference': 2, 'POST-EXIT': 1})
        self.assertEqual(row['reports_delivered'], 3)
        self.assertEqual(row['acceptance'], acceptance)
        self.assertTrue(row['requested'])
        self.assertFalse(row['escalation_delivered'])


if __name__ == '__main__':
    unittest.main()
