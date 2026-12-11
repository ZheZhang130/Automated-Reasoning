"""FG5 tests use toy public tasks, fake API transport and fake sandbox runners."""

import contextlib
import io
import json
import re
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from guided_agent import guidance
from guided_agent.common import read_json, sha256_bytes, sha256_file, sha256_text, write_json

from fg import analyze_f5, f3_augment, f3_specs, f5_plan, ledger_fg, plan_f5, runner_fg
from fg.test_f3 import fake_runner

TASK = 'lcb-atcoder-toy_f5'
STATEMENT = 'Read a non-negative integer N and print N + 1.\n'
PUBLIC = [{'input': '1\n', 'output': '2\n'}, {'input': '2\n', 'output': '3\n'}]
PLAN = '## Observations\n1. The answer is N + 1.\n\n## Solution sketch\n1. Read N and print N.\n'
REVISED = '## Observations\n1. The answer is N + 1.\n\n## Solution sketch\n1. Read N and print N + 1.'
REVISE_REPLY = '## Verdict\nReViSe.\n## Findings\n1. The sketch omits the increment.\n## Revised plan\n' + REVISED
KEEP_REPLY = '## Verdict\nkeep\n## Findings\nNone.'
MODEL_REPLY = '```python\n# PLAN-GAP: The sketch conflicts with the observation.\nprint(int(input()))\n```'
SPEC_REPLY = '''## Properties
POST-1: The output is one non-negative integer.
POST-2: The answer is larger than the input.
POST-3: The output has at least one character.

## Module
```python
def validate_input(inp):
    return inp.strip().isdecimal()

def gen_small(seed, n):
    return ['0\\n', '1\\n', '2\\n']

def gen_stress(seed):
    return ['99999\\n']

def check_postconditions(inp, out):
    if not out.strip().isdecimal():
        return [('POST-1', 'not an integer')]
    if int(out) <= int(inp):
        return [('POST-2', 'output is no larger than input')]
    return []

def reference_small(inp):
    return str(len(list(range(int(inp) + 1)))) + '\\n'
```
'''


class Transport:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def __call__(self, body, timeout):
        self.calls.append(body)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return ({'choices': [{'message': {'content': response}}], 'model': 'fake',
                 'usage': {'prompt_tokens': 100, 'completion_tokens': 30}}, f'fake-{len(self.calls)}', 200)


def result(status, output):
    return {'status': status, 'output': output.decode('utf-8', 'replace'), 'output_bytes': len(output),
            'output_sha256': sha256_bytes(output), 'elapsed': 0.125, 'stderr': ''}


class Sandbox:
    def __init__(self, candidate=None):
        self.candidate = candidate or (lambda inp, _: result('ok', inp.encode()))
        self.batches = []

    def __call__(self, script, payload, **options):
        if 'calls' in payload:
            return fake_runner(script, payload, **options)
        assert script == f5_plan._BYTE_DISPATCHER
        assert "'output_sha256': hashlib.sha256(out).hexdigest()" in script
        cases = [row['input'] for row in payload['cases']]
        self.batches.append(cases)
        return [[self.candidate(inp, len(self.batches)) for inp in cases]]


class PromptAndParsingTests(unittest.TestCase):
    def test_frozen_templates_and_evidence_only_difference(self):
        doc = Path(__file__).with_name('docs') / 'fg5' / 'F5_PROMPTS.md'
        base, spec, extra, model = re.findall(r'^```text\n(.*?)\n```$', doc.read_text(encoding='utf-8'), re.M | re.S)
        self.assertEqual((f5_plan.REVIEW_BASE, f5_plan.SPEC_CLAUSE, f5_plan.EXEC_CLAUSE, f5_plan.MODEL_PROMPT),
                         (base, spec, spec + extra, model))
        self.assertEqual(f5_plan.PROMPT_SHA256, {
            'C-refined-v2': '13418c6fc018fea0e673829e59b5b85929cef00116f4d4cdd1f9f65561f08d48',
            'F5-spec-v2': 'c66154b4f1f35d2b838eaa1a4ef78ad8468b6468d89bc0915e29a7cdee881fc5',
            'F5-exec-v2': '12ee5ea6509536495af93ee6f9962a543ce18877cc6ef68663816cf1b27dfc5c',
            'F5-model-v1': '1a2c4332637afa9083f3bdd93280e74b285212148317f340c00d8582e88f6090',
        })
        control = f5_plan.REVIEW_BASE.replace('{E}\n', '')
        self.assertEqual(f5_plan.REVIEW_PROMPTS['C-refined'], control)
        for arm, clause in [('F5-spec', f5_plan.SPEC_CLAUSE), ('F5-exec', f5_plan.EXEC_CLAUSE)]:
            self.assertEqual(f5_plan.REVIEW_PROMPTS[arm].replace(clause + '\n', ''), control)

    def test_examples_sort_sample_and_preserve_bytes(self):
        candidates = [{'input': str(i) + '\n', 'ref_output': f' {i+1}\n'} for i in range(11)]
        candidates += [{'input': 'a' * 301, 'ref_output': 'excluded'}, {'input': '', 'ref_output': None}]
        expected = '\n\n'.join(f'Example {i} input:\n{n}\n\nExample {i} expected output:\n {n+1}\n'
                               for i, n in enumerate((0, 2, 4, 6, 8, 10), 1))
        for cases in (candidates, list(reversed(candidates))):
            self.assertEqual(f5_plan.validated_examples({'small_cases': cases}), expected)
        self.assertEqual(f5_plan.validated_examples({'small_cases': candidates[-2:]}), '')
        self.assertIn('Example 2', f5_plan.validated_examples({'small_cases': candidates[:2]}))

    def test_word_cap_includes_plain_worked_examples(self):
        self.assertEqual(f5_plan.plan_word_cap(PLAN), len(PLAN.split()) + 120)
        self.assertEqual(f5_plan.plan_word_cap('x ' * 881), 1000)
        reply = REVISE_REPLY + '\n\nExample input:\n1\nExample output:\n2'
        words = len((reply.split('## Revised plan\n')[1]).split())
        self.assertEqual(f5_plan.parse_review(reply, PLAN, words)['status'], 'revise')
        self.assertEqual(f5_plan.parse_review(reply, PLAN, words - 1)['status'], 'invalid_revision')

    def test_revision_validation_and_fallback(self):
        parse = f5_plan.parse_review
        self.assertEqual(parse(REVISE_REPLY, PLAN, 100)['revised_plan_text'], REVISED)
        self.assertEqual(parse(KEEP_REPLY, PLAN, 100)['status'], 'keep')
        self.assertEqual(parse('## Verdict\nKEEPING', PLAN, 100)['status'], 'unparseable')
        self.assertEqual(parse(KEEP_REPLY, PLAN, 100)['delivered_plan_text'], PLAN)
        for reply in [REVISE_REPLY.replace('## Solution sketch', '## Algorithm'),
                      REVISE_REPLY.replace('1. Read N and print N + 1.', ''), REVISE_REPLY + '\n```',
                      REVISE_REPLY.replace('## Observations', '## Extra')]:
            with self.subTest(reply=reply):
                parsed = parse(reply, PLAN, 100)
                self.assertEqual(parsed['status'], 'invalid_revision')
                self.assertEqual(parsed['delivered_plan_text'], PLAN)
        self.assertEqual(parse(REVISE_REPLY, PLAN, len(REVISED.split()) - 1)['status'], 'invalid_revision')

    def test_model_fence_extraction(self):
        self.assertEqual(f5_plan.parse_model(MODEL_REPLY), MODEL_REPLY[len('```python\n'):-3])
        for bad in ('print(1)', MODEL_REPLY + '\n' + MODEL_REPLY, '```python\n\n```', MODEL_REPLY + '\ntext'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                f5_plan.parse_model(bad)

    def test_evidence_is_deterministic_clipped_and_retains_public_and_gap_sections(self):
        witness = {'source': 'small', 'kind': 'property', 'input': 'I' * 900, 'candidate_output': 'O' * 900,
                   'expected_output': 'E' * 900, 'violations': [('POST-2', 'V' * 4000)],
                   'properties': {'POST-2': 'property text'}}
        summary = {'public_examples': {'passed': 2, 'total': 3}, 'reproduced': True,
                   'discrepancy': witness, 'plan_gaps': [f'# PLAN-GAP: {n} ' + 'G' * 500 for n in range(8)]}
        rendered = f5_plan.render_evidence(summary)
        self.assertEqual(rendered, f5_plan.render_evidence(json.loads(json.dumps(summary))))
        self.assertLessEqual(len(rendered), 2500)
        self.assertIn('I' * 599 + '…', rendered)
        self.assertIn('POST-2: property text', rendered)
        self.assertIn('Public examples passed: 2/3.', rendered)
        self.assertEqual(rendered.count('# PLAN-GAP:'), 5)
        self.assertNotIn('stress', rendered.lower())


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.study = Path(temporary.name)
        bundle = self.study / 'bundles' / TASK
        write_json(bundle / 'task.json', {'statement': STATEMENT})
        write_json(bundle / 'public_tests.json', PUBLIC)
        self.plan_path = self.study / 'guidance' / 'pilot-plans-fg3' / f'{TASK}.plan-v1.api.json'
        guidance.save_artifact(self.plan_path, guidance.artifact(
            kind='plan', prompt_id='plan-v1', statement=STATEMENT, text=PLAN, task_id=TASK, provider='test',
            requested_model='test', observed_model='test', reasoning_effort='medium', generation={}, label='test'))
        self.ledger = ledger_fg.init_ledger(self.study / 'test-ledger.json', max_requests=16, max_usd=5)

    def workflow(self, *responses, sandbox=None, sizes=None):
        transport = Transport(*responses)
        run = f5_plan.PlanReview(TASK, study=self.study, transport=transport, ledger_path=self.ledger,
                                 docker_runner=sandbox or Sandbox(), model_input_sizes=sizes)
        return run, transport

    def store_spec(self, run, response=SPEC_REPLY):
        return f3_specs.author_f3_spec(statement=STATEMENT, task_id=TASK,
                                       out_dir=run.study / 'f3' / 'specs' / 'bundles', fixed_response=response)

    def test_calls_artifacts_messages_and_idempotence(self):
        sandbox = Sandbox()
        run, api = self.workflow(MODEL_REPLY, REVISE_REPLY, SPEC_REPLY, KEEP_REPLY, REVISE_REPLY, sandbox=sandbox)
        model = run.author_model()
        self.assertEqual(model, run.author_model())
        self.assertEqual(model['model_sha256'], sha256_text(model['code']))
        self.assertEqual(run.review('C-refined')['status'], 'revise')
        checked = run.check_model()
        self.assertEqual(checked, run.check_model())
        self.assertGreater(checked['spec']['new_cost_usd'], 0)
        self.assertEqual(checked['summary']['label'], 'VERIFIED_PROPERTY_VIOLATION')
        self.assertEqual(checked['summary']['discrepancy']['expected_output'], '1\n')
        self.assertTrue(checked['summary']['reproduced'])
        self.assertEqual(sandbox.batches, [['0\n', '1\n', '2\n'], ['1\n', '2\n'], ['0\n']])
        self.assertEqual(run.review('F5-spec')['status'], 'keep')
        revised = run.review('F5-exec')
        self.assertEqual(revised, run.review('F5-exec', retry_failed=True))
        self.assertEqual(revised['status'], 'revise')
        self.assertEqual(revised['model_sha256'], model['model_sha256'])
        self.assertEqual(revised['evidence_sha256'], checked['evidence_sha256'])
        self.assertEqual(revised['plan_v1_sha256'], sha256_file(self.plan_path))
        self.assertEqual(revised['cap_words'], len(PLAN.split()) + 120)
        requests = read_json(self.ledger)['requests']
        self.assertEqual([r['kind'] for r in requests], ['f5-model', 'f5-review-C-refined', 'f3-spec',
                                                        'f5-review-F5-spec', 'f5-review-F5-exec'])
        self.assertEqual([call['reasoning_effort'] for call in api.calls], ['low', 'medium', 'low', 'medium', 'medium'])
        for request, call in zip(requests, api.calls, strict=True):
            self.assertEqual(request['task_id'], TASK)
            self.assertEqual(request['statement_sha256'], sha256_text(STATEMENT))
            self.assertEqual(request['max_completion_tokens'], 6000)
            if request['kind'] != 'f3-spec':
                self.assertEqual(request['purpose'], request['kind'])
                self.assertEqual(request['prompt_sha256'], f5_plan.PROMPT_SHA256[request['prompt_id']])
                self.assertEqual(request['messages_sha256'], f5_plan._json_sha(call['messages']))
        self.assertEqual(api.calls[0]['messages'][1]['content'], f'Problem statement:\n\n{STATEMENT}\n\nPlan to review:\n\n{PLAN}')
        params = api.calls[-1]['messages']
        self.assertEqual(revised['system_message_sha256'], sha256_text(params[0]['content']))
        packet = params[1]['content']
        self.assertLess(packet.index('Plan to review:'), packet.index('Executable specification - properties:'))
        self.assertLess(packet.index('Executable specification - module'), packet.index('Validated examples ('))
        section = 'Validated examples (expected outputs computed by the brute-force reference):\n\n'
        examples = packet.split(section)[1].split('\n\nMachine-checked discrepancy:')[0]
        self.assertEqual(revised['validated_examples_sha256'], sha256_text(examples))
        self.assertLess(packet.index('Validated examples ('), packet.index('Machine-checked discrepancy:'))
        self.assertIn('# PLAN-GAP:', packet)
        self.assertNotIn('print(int(input()))', packet)
        self.assertNotIn('Machine-checked discrepancy:', api.calls[-2]['messages'][1]['content'])
        preview, = run.preview('review', ['F5-exec'])
        self.assertEqual(preview['messages'], params)
        self.assertEqual(preview['messages_sha256'], revised['messages_sha256'])
        self.assertLess(sum(preview['message_chars']), 60_000)

    def test_api_failure_only_one_opt_in_retry_per_artifact(self):
        run, api = self.workflow(OSError('offline'), OSError('still offline'), OSError('offline again'), REVISE_REPLY)
        model = run.author_model()
        self.assertEqual(model['status'], 'api_error')
        self.assertEqual(run.author_model(), model)
        retry = run.author_model(retry_failed=True)
        self.assertEqual(retry['status'], 'api_error')
        self.assertEqual(retry['attempt'], 2)
        self.assertEqual(run.author_model(retry_failed=True), retry)
        first = run.review('C-refined')
        self.assertEqual(first['status'], 'api_error')
        self.assertEqual(first['delivered_plan_text'], PLAN)
        recovered = run.review('C-refined', retry_failed=True)
        self.assertEqual(recovered['status'], 'revise')
        self.assertEqual(recovered['prior_attempts'][0]['status'], 'api_error')
        entries = read_json(self.ledger)['requests']
        self.assertEqual(recovered['prior_attempts'][0]['f5_call_id'], entries[-2]['f5_call_id'])
        self.assertEqual(recovered['f5_call_id'], entries[-1]['f5_call_id'])
        self.assertEqual(len(api.calls), 4)

    def test_missing_admitted_bank_inherits_control_and_records_spec_attempts(self):
        run, api = self.workflow(REVISE_REPLY, MODEL_REPLY, 'bad spec', 'still bad spec')
        run.review('C-refined')
        run.author_model()
        run.check_model()
        self.assertEqual(len(api.calls), 3)
        run.check_model(retry_failed=True)
        for arm in ('F5-spec', 'F5-exec'):
            inherited = run.review(arm)
            self.assertEqual(inherited['status'], 'inherited')
            self.assertEqual(inherited['inherited_from'], sha256_file(f5_plan.review_path(self.study, TASK, 'C-refined')))
            self.assertEqual(inherited['delivered_plan_text'], REVISED)
            self.assertEqual(inherited['cost_usd'], 0.0)
        self.assertEqual(len(api.calls), 4)

    def test_no_reproduction_inherits_spec_decision_using_raw_bytes(self):
        def changed_utf8(inp, batch):
            return result('ok', b'\xff' if batch == 1 else b'\xfe')

        run, api = self.workflow(MODEL_REPLY, REVISE_REPLY, sandbox=Sandbox(changed_utf8))
        self.store_spec(run)
        run.author_model()
        run.review('F5-spec')
        record = run.review('F5-exec')
        self.assertEqual(record['status'], 'inherited')
        self.assertEqual(record['inherited_from'], sha256_file(f5_plan.review_path(self.study, TASK, 'F5-spec')))
        self.assertEqual(record['delivered_plan_text'], REVISED)
        self.assertGreater(record['model_cost_usd'], 0)
        summary = read_json(run.check_path)['summary']
        self.assertFalse(summary['reproduced'])
        self.assertEqual(summary['discrepancy']['candidate_output'], '\ufffd')
        self.assertEqual(len(api.calls), 2)
        cohort = {'tasks': [{'task_id': TASK, 'seeds': [2108], 'plan': str(self.plan_path),
                             'c_runs': {'2108': {'batch': 'c', 'run_id': 'c-2108'}}}]}
        specs, carry = plan_f5.build_f5_specs('f5-toy', cohort, arms=['F5-exec'], study=self.study)
        self.assertEqual(carry, [])
        self.assertEqual(runner_fg._load_plan(specs[0], STATEMENT, TASK)[0], REVISED)

    def test_tiny_timeout_needs_size_confirmation_and_other_small_failures_still_fire(self):
        sandbox = Sandbox(lambda inp, _: result('timeout', b'') if inp == '0\n' else result('error', b''))
        bank = {'usable': True, 'small_cases': [{'input': '0\n'}, {'input': '1\n'}], 'stress_inputs': ['99999\n']}
        for sizes, expected in [({}, '1\n'), ({'0\n': 9}, '1\n'), ({'0\n': 8}, '0\n')]:
            with self.subTest(sizes=sizes):
                summary = f5_plan._check_code('print(1)\n', bank, PUBLIC, sizes, sandbox)
                self.assertEqual(summary['discrepancy']['input'], expected)
                self.assertTrue(summary['reproduced'])
                self.assertEqual(bool(summary['small_not_checkable']), expected != '0\n')

    def test_public_uses_judge_normalisation_and_never_triggers_without_bank(self):
        bank = {'usable': True, 'small_cases': []}
        for outcome, expected in [('error', 'runtime_error'), ('ok', 'wrong_answer'), ('timeout', None)]:
            with self.subTest(outcome=outcome):
                sandbox = Sandbox(lambda inp, _: result('ok', b'\n 2.0 \r\n') if inp == '1\n' else result(outcome, b'0'))
                summary = f5_plan._check_code('pass\n', bank, PUBLIC, {}, sandbox)
                self.assertEqual(summary['public_examples']['passed'], 1)
                self.assertEqual((summary['discrepancy'] or {}).get('kind'), expected)
                self.assertEqual(summary['reproduced'], expected is not None)
                no_bank = f5_plan._check_code('pass\n', None, PUBLIC, {}, sandbox)
                self.assertIsNone(no_bank['discrepancy'])
                self.assertFalse(no_bank['reproduced'])

    def test_dry_run_and_status_do_not_author_or_write(self):
        args = ['--tasks', TASK, '--study', str(self.study), '--dry-run']
        with patch.object(ledger_fg, 'api_chat', side_effect=AssertionError('dry-run called the API')):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                f5_plan.main(['review', *args, '--arms', 'C-refined'])
            record = json.loads(output.getvalue())
            self.assertEqual(record['messages_sha256'], f5_plan._json_sha(record['messages']))
            self.assertIn(str(len(PLAN.split()) + 120) + ' words', record['messages'][0]['content'])
            with contextlib.redirect_stdout(io.StringIO()):
                f5_plan.main(['status', *args])
            self.assertFalse(f5_plan.artifact_dir(self.study, TASK).exists())
            self.assertFalse((self.study / 'f3').exists())

    def test_runner_pins_revision_and_refuses_bad_bindings(self):
        run, _ = self.workflow(REVISE_REPLY)
        self.assertEqual(run.review('C-refined')['status'], 'revise')
        path = f5_plan.review_path(self.study, TASK, 'C-refined')
        original = read_json(path)
        spec = {'arm': 'C-refined', 'plan': str(self.plan_path), 'f5_review': str(path),
                'f5_review_sha256': sha256_file(path)}
        text, template, provenance = runner_fg._load_plan(spec, STATEMENT, TASK)
        self.assertEqual(text, REVISED)
        self.assertEqual(template, guidance.INJECTION['inject-v1']['plan'])
        self.assertEqual(provenance['artifact_sha256'], sha256_file(self.plan_path))
        self.assertEqual(provenance['f5_review_sha256'], spec['f5_review_sha256'])
        self.assertRaisesRegex(ValueError, 'sha256', runner_fg._load_plan,
                               spec | {'f5_review_sha256': '0' * 64}, STATEMENT, TASK)
        for fields in [{'task_id': 'wrong'}, {'arm': 'F5-exec'}, {'plan_v1_sha256': 'wrong'},
                       {'status': 'keep'}, {'revised_plan_text': 'tampered'}]:
            with self.subTest(fields=fields):
                write_json(path, original | fields)
                with self.assertRaises(ValueError):
                    runner_fg._load_plan(spec | {'f5_review_sha256': sha256_file(path)}, STATEMENT, TASK)

    def test_existing_arms_match_base_and_integrated_reuses_f3_controller(self):
        baseline = types.ModuleType('fg._before_f5')
        baseline.__package__ = 'fg'
        source = subprocess.check_output(['git', 'show', 'e5b2e82:fg/runner_fg.py'], cwd=Path(__file__).resolve().parents[1])
        exec(compile(source, '<runner-before-FG5>', 'exec'), baseline.__dict__)
        self.assertEqual({arm: runner_fg.ARMS[arm] for arm in baseline.ARMS}, baseline.ARMS)
        for arm in ('C', 'F3-verify'):
            spec = {'arm': arm, 'plan': str(self.plan_path), 'seed': 2108,
                    'f3': {'stress_policy': 'trigger', 'provider': {'provider': 'fixed', 'text': KEEP_REPLY}}}
            with self.subTest(arm=arm):
                current = runner_fg._load_plan(spec, STATEMENT, TASK)
                self.assertEqual(current, baseline._load_plan(spec, STATEMENT, TASK))
                self.assertEqual(current[:2], (PLAN, guidance.INJECTION['inject-v1']['plan']))
                self.assertEqual(current[2]['artifact_sha256'], sha256_file(self.plan_path))
                args = (spec, self.study, self.study / 'out', STATEMENT, current[0], TASK)
                self.assertEqual(runner_fg._build_hooks(*args), baseline._build_hooks(*args))
                self.assertEqual(runner_fg._build_hooks(*args), (None, None, None))
                old = baseline._build_f3_hook(*args)
                new = runner_fg._build_f3_hook(*args)
                self.assertIs(type(old), type(new))
                if arm == 'F3-verify':
                    self.assertIsInstance(new, f3_augment.F3Controller)
                    self.assertEqual(new.record, old.record)
                    integrated = spec | {'arm': 'F5-exec+F3'}
                    args = (integrated, self.study, self.study / 'out', STATEMENT, REVISED, TASK)
                    hook = runner_fg._build_f3_hook(*args)
                    self.assertIsInstance(hook, f3_augment.F3Controller)
                    self.assertEqual(hook.arm, 'F3-verify')
                    self.assertEqual(hook.stress_policy, 'trigger')
                    self.assertEqual(hook.plan_text, REVISED)
                    self.assertEqual(hook.max_wait_seconds, new.max_wait_seconds)

    def test_run_specs_carry_forward_and_integrated_states(self):
        run, _ = self.workflow(REVISE_REPLY, KEEP_REPLY, MODEL_REPLY, REVISE_REPLY)
        self.store_spec(run)
        run.review('C-refined')
        run.review('F5-spec')
        run.author_model()
        run.review('F5-exec')
        cohort = {'cohort': 'toy', 'tasks': [{'task_id': TASK, 'seeds': [2108, 2109], 'plan': str(self.plan_path),
                                             'c_runs': {str(seed): {'batch': 'c', 'run_id': f'c-{seed}'}
                                                        for seed in (2108, 2109)}}]}
        specs, carry = plan_f5.build_f5_specs('f5-toy', cohort, study=self.study, integrated=['toy_f5@2109'])
        self.assertEqual(len(specs), 3)
        self.assertEqual(len(carry), 4)
        self.assertEqual(carry[0], {'task_id': TASK, 'seed': 2108, 'arm': 'F5-spec', 'status': 'keep',
                                    'carried_from': {'batch': 'c', 'run_id': 'c-2108'}})
        integrated, = [spec for spec in specs if spec['arm'] == 'F5-exec+F3']
        self.assertEqual(integrated['state_id'], 'toy_f5@2109')
        self.assertEqual(integrated['f3']['stress_policy'], 'trigger')
        self.assertEqual(runner_fg._load_plan(integrated, STATEMENT, TASK)[0], REVISED)
        exec_specs = [spec for spec in specs if spec['arm'] == 'F5-exec']
        self.assertEqual(exec_specs, [])
        self.assertEqual(carry[1]['carried_from'], {'batch': 'f5-toy', 'run_id': 'f5-toy-toy_f5-C-refined-s2108'})
        self.assertEqual(runner_fg._build_hooks(specs[0], self.study, self.study, STATEMENT, REVISED, TASK),
                         (None, None, None))
        self.assertRaisesRegex(ValueError, 'absent from cohort', plan_f5.build_f5_specs, 'f5-toy', cohort,
                               study=self.study, integrated=['toy_f5@1'])
        cohort_path = self.study / 'cohort.json'
        write_json(cohort_path, cohort)
        prefix = self.study / 'plans' / 'f5-toy'
        with contextlib.redirect_stdout(io.StringIO()):
            plan_f5.main(['f5-toy', '--cohort', str(cohort_path), '--study', str(self.study),
                          '--out', str(prefix), '--integrated', f'{TASK}@2109'])
        self.assertEqual(read_json(f'{prefix}.specs.json'), specs)
        self.assertEqual(read_json(f'{prefix}.carry.json'), carry)

    def test_analysis_pairs_shared_runs_unknown_scores_and_ledger_costs(self):
        plan = read_json(self.plan_path)
        write_json(self.plan_path, plan | {'cost_usd': .05, 'generation': {'request_id': 'archived-plan'}})
        run, _ = self.workflow(OSError('offline'), REVISE_REPLY, SPEC_REPLY, REVISE_REPLY,
                               '```python\nprint(int(input())+1)\n```',
                               sandbox=Sandbox(lambda inp, _: result('ok', f'{int(inp)+1}\n'.encode())))
        run.review('C-refined')
        run.review('C-refined', retry_failed=True)
        run.review('F5-spec')
        run.author_model()
        self.assertEqual(run.review('F5-exec')['status'], 'inherited')

        baseline_specs = [{'arm': 'C', 'batch': 'base', 'task_id': TASK, 'seed': seed, 'plan': str(self.plan_path),
                           'run_id': f'c-{seed}'} for seed in (2108, 2109, 2110)]
        raw_cohort = {'seeds': [2108, 2109, 2110], 'tasks': [{'task_id': TASK, 'stratum': 'I'}]}
        cohort = plan_f5.c_run_cohort(raw_cohort, baseline_specs)
        for seed in (2108, 2109, 2110):
            for batch, run_id, status in [('base', f'c-{seed}', 'fail'),
                                          ('dev', f'dev-toy_f5-C-refined-s{seed}', 'pass')]:
                root = self.study / 'runs' / batch
                exit_status = 'infra_error' if seed == 2110 and batch == 'dev' else 'finished'
                write_json(root / run_id / 'result.json', {
                    'run_id': run_id, 'exit_status': exit_status, 'n_actions': 2, 'submission_sha256': 's',
                    'plan_provenance': {'f5_review_sha256': sha256_file(f5_plan.review_path(self.study, TASK, 'C-refined'))},
                    'public_trace': [{'action': 2, 'status': 'pass'}], 'inference': {'done_reasons': ['length']}})
                if seed != 2109:
                    write_json(root / 'eval' / f'{run_id}.json', {'status': status, 'run_id': run_id})
        ledger = read_json(self.ledger)['requests'] + [{'task_id': TASK, 'request_id': 'archived-plan',
                                                        'cost_usd_standard': .06, 'state': 'completed'}]
        report = analyze_f5.analyze(cohort, study=self.study, batches={'C-refined': 'dev'}, ledger=ledger,
                                    f3={'toy_f5@2108': 'pass'})
        first, second, third = report['cells']
        self.assertEqual(first['arms']['F5-exec']['run_id'], 'dev-toy_f5-C-refined-s2108')
        self.assertEqual(first['arms']['F5-exec']['length_truncations'], 1)
        self.assertEqual(first['arms']['F3-A4']['status'], 'pass')
        self.assertEqual(second['arms']['F5-exec']['status'], 'unscored')
        self.assertEqual(third['arms']['F5-exec']['status'], 'infra_error')
        self.assertEqual((report['paired'][2]['rescue'], report['paired'][2]['pairs']), (1, 1))
        self.assertEqual(report['totals']['C']['known_usd_per_attempt'], .06)
        self.assertEqual(report['totals']['C-refined']['unknown_standard_costs'], 1)
        self.assertEqual(report['totals']['F5-exec']['matched_ledger_calls'], 4)
        self.assertGreater(report['totals']['F5-exec']['known_cold_usd'], report['totals']['F5-spec']['known_cold_usd'])
        self.assertIn('## Paired results by task', analyze_f5.markdown(report))

        cohort_path = self.study / 'plans' / 'cohort.json'
        write_json(cohort_path, raw_cohort)
        write_json(self.study / 'plans' / 'base.specs.json', baseline_specs)
        output = self.study / 'report'
        with patch.object(analyze_f5, 'read_json', side_effect=self._read_other_than_eval):
            analyze_f5.main(['--cohort', str(cohort_path), '--batch', 'C=base', '--batch', 'C-refined=dev',
                             '--study', str(self.study), '--ledger', str(self.ledger), '--sealed', '--out', str(output)])
        self.assertTrue(read_json(output.with_suffix('.json'))['sealed'])
        self.assertTrue(output.with_suffix('.md').is_file())

    def _read_other_than_eval(self, path):
        self.assertNotEqual(Path(path).parent.name, 'eval')
        return read_json(path)


if __name__ == '__main__':
    unittest.main()
