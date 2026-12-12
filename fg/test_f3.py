"""Unit + mocked integration tests for Condition F3 (no Docker, no network, no API)."""

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from guided_agent.common import sha256_bytes, sha256_text

from fg import f3_augment as fa
from fg import f3_gate as fgate
from fg import f3_specs as fs


# ---------------------------------------------------------------------------------------------- fake sandbox
def fake_runner(script, payload, *, timeout=None, memory=None):
    """In-process stand-in for the throwaway Docker dispatchers (tests only; code here is trusted)."""
    if 'calls' in payload:
        ns = {'__name__': 'f3_test'}
        exec(compile(payload['module_code'], '<test-module>', 'exec'), ns)
        out = []
        for call in payload['calls']:
            try:
                val = ns[call['f']](*call['a'])
                if isinstance(val, tuple):
                    val = list(val)
                out.append({'status': 'ok', 'value': json.loads(json.dumps(val))})
            except Exception as exc:  # noqa: BLE001 - mirrors the worker
                out.append({'status': 'error', 'error': type(exc).__name__})
        return out
    if 'sources_b64' in payload:
        res = []
        for src in payload['sources_b64']:
            code = base64.b64decode(src)
            rows = []
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / 'solution.py'
                p.write_bytes(code)
                for case in payload['cases']:
                    try:
                        cp = subprocess.run([sys.executable, '-I', str(p)], input=case['input'].encode(),
                                            capture_output=True, timeout=min(case['timeout'], 5))
                        status = 'ok' if cp.returncode == 0 else 'error'
                        rows.append({'status': status, 'elapsed': 0.01, 'output': cp.stdout.decode(),
                                     'output_bytes': len(cp.stdout), 'stderr': cp.stderr.decode()[-300:]})
                    except subprocess.TimeoutExpired:
                        rows.append({'status': 'timeout', 'elapsed': case['timeout'], 'output': '',
                                     'output_bytes': 0, 'stderr': ''})
            res.append(rows)
        return res
    raise AssertionError('unexpected dispatcher payload')


# Toy task (cf. abc383_d): count integers <= N with exactly 9 divisors.
STATEMENT = 'Count the positive integers not greater than N that have exactly 9 divisors. 1 <= N <= 4*10^12.'
PUBLIC = [{'input': '200\n', 'output': '3\n'}, {'input': '36\n', 'output': '1\n'}]

GOOD_MODULE = '''import re


def validate_input(inp: str) -> bool:
    m = re.fullmatch(r"\\s*([0-9]+)\\s*", inp)
    return m is not None and 1 <= int(m.group(1)) <= 4 * 10 ** 12


def gen_small(seed: int, n: int) -> list[str]:
    vals = [1, 35, 36, 100, 196, 225, 255, 256, 300]
    return [f"{v}\\n" for v in vals[:n]]


def check_postconditions(inp: str, out: str) -> list[tuple[str, str]]:
    m = re.fullmatch(r"\\s*([0-9]+)\\s*", out)
    if m is None:
        return [("POST-1", "not one integer")]
    n = int(inp)
    errs = []
    if int(m.group(1)) > n:
        errs.append(("POST-2", "count exceeds N"))
    if n <= 256 and int(m.group(1)) != sum(v <= n for v in (36, 100, 196, 256)):
        errs.append(("POST-3", "hand-computed literal answer"))
    return errs


def reference_small(inp: str) -> str | None:
    n = int(inp)
    if n > 400:
        return None
    cnt = 0
    for x in range(1, n + 1):
        if sum(1 for d in range(1, x + 1) if x % d == 0) == 9:
            cnt += 1
    return f"{cnt}\\n"
'''

GOOD_RESPONSE = ('## Properties\nPOST-1: one integer\nPOST-2: count at most N\nPOST-3: small N literal (bad)\n\n'
                 '## Module\n```python\n' + GOOD_MODULE + '```\n')

CORRECT_SOLUTION = b'''n = int(input())
cnt = 0
for x in range(1, min(n, 400) + 1):
    if sum(1 for d in range(1, x + 1) if x % d == 0) == 9:
        cnt += 1
print(cnt)
'''
# Misses 225 = 3^2 * 5^2 (only counts p^8 and p^2 q^2 with p=2): wrong on N in [225, 255]
WRONG_SOLUTION = b'''n = int(input())
print(sum(v <= n for v in (36, 100, 196, 256)))
'''
CRASH_SOLUTION = b'''n = int(input())
print([0, 0][n])
'''

REPAIR_TEXT = """## Verdict
REPAIR
## Diagnosis
L002 only counts squares of the form 4q^2; it misses 225 = 3^2*5^2 (high confidence).
## Defect class
IMPLEMENTATION
## Decision
RETAIN
## Plan to implement now
1. (FIX) Count every n = p^2 q^2 with distinct primes p < q and n <= N, and every p^8 <= N.
2. Print the total.
## Check
N = 255 gives 4. O(sqrt(N) log log N).
"""
KEEP_TEXT = """## Verdict
KEEP
## Diagnosis
The program is right; POST-3 assumes 225 has fewer divisors.
## Defect class
SPEC_BUG
## Decision
NONE
## Plan to implement now
None.
## Check
None.
"""


def make_bundle(module=GOOD_MODULE, props=None):
    props_md = props or 'POST-1: one integer\nPOST-2: count at most N\nPOST-3: small N literal (bad)'
    b = fs._bundle_core(task_id='t1', statement=STATEMENT, properties_md=props_md,
                        module_code=fs.normalize_module(module), source_prompt_id=fs.F3_SPEC_PROMPT_ID,
                        raw_text='x')
    return b


class TestSpecParsingAndAst(unittest.TestCase):
    def test_parse_valid_response_injects_stress_stub(self):
        props, code = fs.parse_f3_spec_response(GOOD_RESPONSE)
        self.assertEqual(sorted(fs.parse_properties(props)), ['POST-1', 'POST-2', 'POST-3'])
        self.assertIn('def gen_stress', code)

    def test_parse_rejects_missing_sections_and_two_blocks(self):
        with self.assertRaises(ValueError):
            fs.parse_f3_spec_response('## Module\n```python\npass\n```')
        two = GOOD_RESPONSE + '\n```python\nx = 1\n```\n'
        with self.assertRaises(ValueError):
            fs.parse_f3_spec_response(two)

    def _mod(self, body):
        return (body + '\ndef gen_small(s, n):\n    return []\ndef check_postconditions(i, o):\n    return []\n'
                'def reference_small(i):\n    return None\n')

    def test_getitem_walrus_and_inf_constants_allowed(self):
        code = self._mod('import math\nINF = float("inf")\nNEG = -float("inf")\nBIG = math.inf\n'
                         'def validate_input(inp):\n    a = list(map(int, inp.split()))\n'
                         '    i = max(range(len(a)), key=a.__getitem__)\n    if (n := len(a)) > 3:\n'
                         '        return False\n    return i >= 0 and a.__contains__(a[0]) and a.__len__() == n\n')
        fs.check_f3_module(code)

    def test_dangerous_attributes_still_rejected(self):
        for body in ('def validate_input(x):\n    return x.__getitem__.__self__\n',
                     'def validate_input(x):\n    return x.__class__\n',
                     'def validate_input(x):\n    return "{}".format(x)\n',
                     'import os\ndef validate_input(x):\n    return True\n',
                     'def validate_input(x):\n    return open(x)\n',
                     'class A:\n    pass\ndef validate_input(x):\n    return True\n',
                     'X = len("a")\ndef validate_input(x):\n    return True\n'):
            with self.assertRaises(ValueError, msg=body):
                fs.check_f3_module(self._mod(body))

    def test_missing_required_function_rejected(self):
        with self.assertRaises(ValueError):
            fs.check_f3_module('def validate_input(x):\n    return True\n')


class TestAdmission(unittest.TestCase):
    def test_literal_property_quarantined_by_reference(self):
        bank = fs.compile_f3_bank(make_bundle(), PUBLIC, docker_runner=fake_runner)
        self.assertTrue(bank['validator_ok'])
        self.assertEqual(bank['reference_status'], 'admitted')
        q = {x['id']: x['reason'] for x in bank['quarantined_properties']}
        self.assertEqual(q, {'POST-3': 'rejects_reference_output'})
        self.assertEqual(sorted(bank['admitted_properties']), ['POST-1', 'POST-2'])
        self.assertTrue(bank['usable'])
        self.assertTrue(any(c['input'] == '255\n' and c['ref_output'] == '4\n' for c in bank['small_cases']))

    def test_reference_mismatching_public_is_quarantined(self):
        mod = GOOD_MODULE.replace('return f"{cnt}\\n"', 'return f"{cnt + 1}\\n"')
        bank = fs.compile_f3_bank(make_bundle(mod), PUBLIC, docker_runner=fake_runner)
        self.assertEqual(bank['reference_status'], 'quarantined')
        self.assertTrue(all(c['ref_output'] is None for c in bank['small_cases']))
        # without an admitted reference, the literal property cannot be cross-validated (kept, documented)
        self.assertIn('POST-3', bank['admitted_properties'])

    def test_property_rejecting_public_is_quarantined(self):
        mod = GOOD_MODULE.replace('if int(m.group(1)) > n:', 'if int(m.group(1)) >= 1:')
        bank = fs.compile_f3_bank(make_bundle(mod), PUBLIC, docker_runner=fake_runner)
        q = {x['id']: x['reason'] for x in bank['quarantined_properties']}
        self.assertEqual(q.get('POST-2'), 'rejects_public_example')

    def test_validator_rejecting_public_disables_gate(self):
        mod = GOOD_MODULE.replace('1 <= int(m.group(1))', '201 <= int(m.group(1))')
        bank = fs.compile_f3_bank(make_bundle(mod), PUBLIC, docker_runner=fake_runner)
        self.assertFalse(bank['validator_ok'])
        self.assertFalse(bank['usable'])
        self.assertEqual(bank['small_cases'], [])
        res = fgate.gate_one(CORRECT_SOLUTION, bank, docker_runner=fake_runner)
        self.assertEqual(res['label'], 'NO_ADMITTED_CHECKS')

    def test_check_raising_on_public_quarantines_all(self):
        mod = GOOD_MODULE.replace('n = int(inp)\n    errs', 'n = int(inp) // (int(inp) - 200)\n    errs')
        bank = fs.compile_f3_bank(make_bundle(mod), PUBLIC, docker_runner=fake_runner)
        self.assertEqual(bank['admitted_properties'], {})
        self.assertEqual({q['id'] for q in bank['quarantined_properties']}, {'POST-1', 'POST-2', 'POST-3'})
        self.assertTrue(any(b.get('reason') == 'check_error_on_public_example' for b in bank['spec_bugs']))

    def test_reference_conflicting_with_majority_is_quarantined(self):
        # Reference off by one on N >= 225 only (passes public: 200->3, 36->1) and both POST-2/POST-4 disagree.
        mod = GOOD_MODULE.replace('return f"{cnt}\\n"', 'return f"{cnt + (1 if n >= 225 else 0)}\\n"')
        mod = mod.replace('    if n <= 256 and', '    if int(m.group(1)) > 4 and n < 300:\n'
                          '        errs.append(("POST-4", "at most four below 300"))\n    if n <= 256 and')
        mod = mod.replace('if int(m.group(1)) > n:', 'if int(m.group(1)) > n or (225 <= n <= 255 and '
                          'int(m.group(1)) != 4):')
        props = 'POST-1: one integer\nPOST-2: bounded\nPOST-3: literal\nPOST-4: at most four'
        bank = fs.compile_f3_bank(make_bundle(mod, props), PUBLIC, docker_runner=fake_runner)
        self.assertEqual(bank['reference_status'], 'quarantined')
        self.assertTrue(any(b.get('reason') == 'conflicts_with_majority_of_properties' for b in bank['spec_bugs']))

    def test_bank_digest_binding(self):
        bank = fs.compile_f3_bank(make_bundle(), PUBLIC, docker_runner=fake_runner)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'b.json'
            p.write_text(json.dumps(bank), encoding='utf-8')
            fs.load_f3_bank(p, task_id='t1', statement=STATEMENT)
            bad = dict(bank, admitted_properties={'POST-9': 'x'})
            p.write_text(json.dumps(bad), encoding='utf-8')
            with self.assertRaises(ValueError):
                fs.load_f3_bank(p, task_id='t1', statement=STATEMENT)
            with self.assertRaises(ValueError):
                fs.load_f3_bank(Path(d) / 'b.json', task_id='t1', statement=STATEMENT + ' ')


class TestGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = fs.compile_f3_bank(make_bundle(), PUBLIC, docker_runner=fake_runner)

    def test_correct_candidate_passes(self):
        res = fgate.gate_one(CORRECT_SOLUTION, self.bank, docker_runner=fake_runner)
        self.assertEqual(res['label'], 'PASS')
        self.assertFalse(res['triggering'])

    def test_wrong_candidate_oracle_mismatch_minimal_witness(self):
        res = fgate.gate_one(WRONG_SOLUTION, self.bank, docker_runner=fake_runner)
        self.assertEqual(res['label'], 'BOUNDED_ORACLE_MISMATCH')
        self.assertTrue(res['triggering'])
        self.assertEqual(res['witness']['input'], '225\n')  # smallest failing input
        self.assertEqual(res['witness']['expected_output'], '4\n')

    def test_crash_on_tiny_input_is_property_violation(self):
        res = fgate.gate_one(CRASH_SOLUTION, self.bank, docker_runner=fake_runner)
        self.assertEqual(res['label'], 'VERIFIED_PROPERTY_VIOLATION')
        self.assertEqual(res['witness']['violations'][0][0], fgate.EXIT_PROPERTY_ID)

    def test_classify_stress_policy_and_verifier_error(self):
        small = [{'input': '1\n', 'ref_output': None}]
        stress = ['9' * 10]
        rows = [{'status': 'ok', 'output': '0\n'}, {'status': 'timeout', 'output': ''}]
        r = fgate.classify(rows=rows, small=small, stress=stress, admitted={'POST-1': 'x'},
                           checks={0: {'status': 'ok', 'value': []}}, module_error=None)
        self.assertEqual((r['label'], r['triggering']), ('STRESS_FAILURE', False))
        r = fgate.classify(rows=rows, small=small, stress=stress, admitted={'POST-1': 'x'},
                           checks={0: {'status': 'ok', 'value': []}}, module_error=None, stress_policy='trigger')
        self.assertTrue(r['triggering'])
        rows_ok = [{'status': 'ok', 'output': '0\n'}, {'status': 'ok', 'output': '0\n'}]
        r = fgate.classify(rows=rows_ok, small=small, stress=stress, admitted={'POST-1': 'x'},
                           checks={0: {'status': 'error'}, 1: {'status': 'ok', 'value': []}}, module_error=None)
        self.assertEqual((r['label'], r['triggering']), ('VERIFIER_ERROR', False))
        # an id that was quarantined/undeclared never fires
        r = fgate.classify(rows=rows_ok, small=small, stress=stress, admitted={'POST-1': 'x'},
                           checks={0: {'status': 'ok', 'value': [['POST-3', 'literal']]},
                                   1: {'status': 'ok', 'value': []}}, module_error=None)
        self.assertEqual(r['label'], 'PASS')
        self.assertEqual(r['counts']['unadmitted_ids'], 1)

    def test_no_bank(self):
        self.assertEqual(fgate.gate_one(b'print(1)', None)['label'], 'NO_ADMITTED_CHECKS')


class TestReviewInterpretation(unittest.TestCase):
    def test_keep_variants_always_accepted(self):
        for text in (KEEP_TEXT, '## Verdict\nKEEP\n', '## Defect class\nNONE\n', 'NO_DEFECT - the program is right.',
                     '## Verdict\nKEEP\n## Defect class\nIMPLEMENTATION\n'):
            it = fa.interpret(text)
            self.assertTrue(it['abstained'], text)
            self.assertEqual(it['problems'], [])

    def test_repair_with_abstain_class_resolves_to_keep(self):
        it = fa.interpret(REPAIR_TEXT.replace('IMPLEMENTATION', 'SPEC_BUG'))
        self.assertTrue(it['abstained'])
        self.assertIn('repair_with_abstain_class', it['flags'])

    def test_valid_repair_and_code_rejection(self):
        it = fa.interpret(REPAIR_TEXT)
        self.assertEqual((it['verdict'], it['problems']), ('REPAIR', []))
        bad = fa.interpret(REPAIR_TEXT.replace('2. Print the total.', '2. Use:\n```python\nprint(1)\n```'))
        self.assertTrue(bad['problems'])
        self.assertTrue(fa.interpret('')['problems'])

    def test_prompts_share_g2_blocks(self):
        import fg.g2_replan as g2
        for pid, text in fa.F3_PROMPTS.items():
            self.assertIn(g2.RECIPE_RULES_G2, text)
            self.assertIn(g2.LOCAL_MODEL_NOTE_G2, text)
            self.assertIn('KEEP', text)
            self.assertEqual(fa.F3_PROMPT_SHA256[pid], sha256_text(text))
        self.assertEqual(len(set(fa.F3_PROMPT_SHA256.values())), 3)


class _Budget:
    actions, action_limit = 5, 20


class _Agent:
    def __init__(self):
        self.messages = []
        self.env = type('E', (), {'deadline': 100.0})()
        self._start_time = 0.0

    def add_messages(self, *msgs):
        self.messages.extend(msgs)
        return list(msgs)


def _pass(source):
    return {'status': 'pass', 'code_sha256': sha256_bytes(source)}


class TestController(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bank = fs.compile_f3_bank(make_bundle(), PUBLIC, docker_runner=fake_runner)

    def tearDown(self):
        self.tmp.cleanup()

    def ctrl(self, arm, text, **kw):
        prov = fa.F3FixedProvider(text)
        c = fa.F3Controller(arm=arm, provider=prov, statement=STATEMENT, plan_text='plan-v1 text', task_id='t1',
                            out_dir=Path(self.tmp.name) / arm, bank=self.bank, docker_runner=fake_runner, **kw)
        return c, prov

    def first_pass(self, c, source):
        return c.on_public_result(result=_pass(source), source=source, digest=sha256_bytes(source),
                                  budget=_Budget(), deadline=None)

    def test_verify_repair_delivers_with_evidence_then_recheck_once(self):
        c, prov = self.ctrl('F3-verify', REPAIR_TEXT)
        pending = self.first_pass(c, WRONG_SOLUTION)
        self.assertEqual(prov.calls, 1)
        user = prov.packets[0]['user_message']
        self.assertIn('SPECIFICATION CHECK RESULT', user)
        self.assertIn('225', user)
        self.assertIn('Brute-force reference output', user)
        self.assertIn('L001:', user)
        self.assertEqual(pending['workspace_files'], {'f3_witness.in': b'225\n'})
        agent = _Agent()
        written = {}
        c.deliver(agent, write_files_fn=written.update)
        self.assertEqual(len(agent.messages), 1)
        self.assertIn('f3_witness.in', written)
        self.assertTrue(c.record['delivered'])
        self.assertEqual(c.preserved_candidate, WRONG_SOLUTION)
        # next authoritative public pass, still wrong -> one local recheck note, no frontier call
        still = WRONG_SOLUTION + b'\n'
        note = c.on_public_result(result=_pass(still), source=still, digest=sha256_bytes(still), budget=_Budget())
        self.assertEqual(note['kind'], 'f3_recheck')
        self.assertEqual(prov.calls, 1)
        again = still + b'\n'
        self.assertIsNone(c.on_public_result(result=_pass(again), source=again, digest=sha256_bytes(again)))
        self.assertEqual(c.record['recheck_notes_delivered'], 1)
        # fixed candidate passes recheck silently
        self.assertIsNone(c.on_public_result(result=_pass(CORRECT_SOLUTION), source=CORRECT_SOLUTION,
                                             digest=sha256_bytes(CORRECT_SOLUTION)))
        self.assertEqual(c.record['rechecks'][-1]['label'], 'PASS')

    def test_keep_delivers_nothing_and_never_rolls_back(self):
        c, prov = self.ctrl('F3-verify', KEEP_TEXT)
        self.assertIsNone(self.first_pass(c, WRONG_SOLUTION))
        agent = _Agent()
        self.assertIsNone(c.deliver(agent))
        self.assertEqual(agent.messages, [])
        self.assertTrue(c.record['abstained'])
        self.assertFalse(c.record['delivered'])
        self.assertEqual(c.record['defect_class'], 'SPEC_BUG')
        self.assertIsNone(self.first_pass(c, WRONG_SOLUTION + b' '))  # closed: no second review
        self.assertEqual(prov.calls, 1)
        chosen, rb = c.choose_submission(b'anything')
        self.assertEqual(chosen, b'anything')
        self.assertFalse(rb['rolled_back'])

    def test_pass_and_stress_do_not_trigger(self):
        c, prov = self.ctrl('F3-verify', REPAIR_TEXT)
        self.assertIsNone(self.first_pass(c, CORRECT_SOLUTION))
        self.assertEqual(prov.calls, 0)
        self.assertEqual(c.record['gate_label'], 'PASS')
        self.assertFalse(c.record['triggered'])

    def test_blind_gate_same_trigger_no_evidence(self):
        c, prov = self.ctrl('F3-blind-gate', REPAIR_TEXT)
        pending = self.first_pass(c, WRONG_SOLUTION)
        user = prov.packets[0]['user_message']
        self.assertNotIn('225', user)
        self.assertNotIn('POST-', user)
        self.assertNotIn('SPECIFICATION', user)
        self.assertEqual(pending['workspace_files'], {})
        self.assertNotIn('check', pending['text'].split('\n')[0].lower().replace('checkpoint', ''))
        c2, prov2 = self.ctrl('F3-blind-gate', REPAIR_TEXT)
        self.assertIsNone(self.first_pass(c2, CORRECT_SOLUTION))  # same trigger as verify
        self.assertEqual(prov2.calls, 0)
        still = WRONG_SOLUTION + b'\n'
        self.assertIsNone(c.on_public_result(result=_pass(still), source=still, digest=sha256_bytes(still)))

    def test_example_shows_witness_and_output_only(self):
        c, prov = self.ctrl('F3-example', REPAIR_TEXT)
        self.first_pass(c, WRONG_SOLUTION)
        user = prov.packets[0]['user_message']
        self.assertIn('225', user)
        self.assertIn('Program output', user)
        self.assertNotIn('POST-', user)
        self.assertNotIn('reference', user.lower())
        self.assertNotIn('4\n', user.split('ADDITIONAL INPUT')[1].split('Program output:')[0])

    def test_audit_pass_reviews_every_first_pass_without_spec(self):
        prov = fa.F3FixedProvider(KEEP_TEXT)
        spec = fs.F3LazySpec(task_id='t1', statement=STATEMENT, task_bundle_dir=self.tmp.name,
                             spec_dir=self.tmp.name, allow_author=True)
        c = fa.F3Controller(arm='F3-audit-pass', provider=prov, statement=STATEMENT, plan_text='p', task_id='t1',
                            out_dir=Path(self.tmp.name) / 'a', spec=spec)
        self.assertIsNone(self.first_pass(c, CORRECT_SOLUTION))
        self.assertEqual(prov.calls, 1)
        self.assertFalse(spec._resolved)
        self.assertNotIn('ADDITIONAL INPUT', prov.packets[0]['user_message'])
        self.assertTrue(c.record['abstained'])

    def test_byte_binding_and_failures(self):
        c, prov = self.ctrl('F3-verify', REPAIR_TEXT)
        res = {'status': 'pass', 'code_sha256': 'f' * 64}
        self.assertIsNone(c.on_public_result(result=res, source=WRONG_SOLUTION, digest=sha256_bytes(WRONG_SOLUTION)))
        self.assertEqual(c.record['skipped_public_passes'][0]['skipped'], 'candidate_hash_mismatch')
        self.assertEqual(c.phase, 'pre')
        c2 = fa.F3Controller(arm='F3-verify', provider=fa.F3FixedProvider(error=('api_error', 'boom')),
                             statement=STATEMENT, plan_text='p', task_id='t1', out_dir=Path(self.tmp.name) / 'e',
                             bank=self.bank, docker_runner=fake_runner)
        self.assertIsNone(self.first_pass(c2, WRONG_SOLUTION))
        self.assertEqual(c2.record['error_category'], 'api_error')
        c3, _ = self.ctrl('F3-verify', REPAIR_TEXT.replace('## Plan to implement now\n1.', '## Plan\n1.'))
        self.assertIsNone(self.first_pass(c3, WRONG_SOLUTION))
        self.assertEqual(c3.record['error_category'], 'validation_failed')
        with self.assertRaises(ValueError):
            self.ctrl('F3-verify', REPAIR_TEXT, max_reviews=2)

    def test_rollback_public_only(self):
        c, _ = self.ctrl('F3-verify', REPAIR_TEXT)
        self.first_pass(c, WRONG_SOLUTION)
        broken = b'print(\n'
        c.on_public_result(result={'status': 'candidate_failure', 'code_sha256': sha256_bytes(broken)},
                           source=broken, digest=sha256_bytes(broken))
        chosen, rb = c.choose_submission(broken)
        self.assertEqual((chosen, rb['rolled_back'], rb['reason']), (WRONG_SOLUTION, True, 'final_fails_public'))
        chosen, rb = c.choose_submission(None)
        self.assertEqual((chosen, rb['reason']), (WRONG_SOLUTION, 'no_final_candidate'))
        c.on_public_result(result=_pass(CORRECT_SOLUTION), source=CORRECT_SOLUTION,
                           digest=sha256_bytes(CORRECT_SOLUTION))
        chosen, rb = c.choose_submission(CORRECT_SOLUTION)
        self.assertEqual((chosen, rb['rolled_back']), (CORRECT_SOLUTION, False))
        calls = []
        unjudged = CORRECT_SOLUTION + b'# x\n'
        chosen, rb = c.choose_submission(unjudged, public_judge=lambda b: calls.append(b) or
                                         {'status': 'candidate_failure', 'code_sha256': sha256_bytes(b)})
        self.assertEqual((chosen, rb['judged_after_run'], len(calls)), (WRONG_SOLUTION, True, 1))


class TestProvidersAndLazySpec(unittest.TestCase):
    def test_cache_binding(self):
        with tempfile.TemporaryDirectory() as d:
            inner = fa.F3FixedProvider(REPAIR_TEXT)
            cp = fa.F3CachedProvider(inner, d)
            gate = {'label': 'BOUNDED_ORACLE_MISMATCH', 'witness': {'input': '225\n', 'kind': 'oracle_mismatch',
                                                                    'candidate_output': '3\n', 'violations': [],
                                                                    'expected_output': '4\n'}}
            pkt = fa.build_packet(mode='verify', statement=STATEMENT, plan_text='p', task_id='t1',
                                  source=WRONG_SOLUTION, gate_result=gate, budget_state={'actions_left': 3})
            r1 = cp('F3-review-v1', pkt, Path(d))
            r2 = cp('F3-review-v1', pkt, Path(d))
            self.assertFalse(r1.get('cache_hit'))
            self.assertTrue(r2['cache_hit'])
            self.assertEqual(inner.calls, 1)
            pkt2 = fa.build_packet(mode='verify', statement=STATEMENT, plan_text='p', task_id='t1',
                                   source=WRONG_SOLUTION, gate_result=gate, budget_state={'actions_left': 2})
            self.assertNotEqual(pkt['messages_sha256'], pkt2['messages_sha256'])
            cp('F3-review-v1', pkt2, Path(d))
            self.assertEqual(inner.calls, 2)
            f = next(Path(d).glob('*.json'))
            data = json.loads(f.read_text(encoding='utf-8'))
            data['reply']['text'] += ' tampered'
            f.write_text(json.dumps(data), encoding='utf-8')
            only = fa.F3CachedProvider(None, d, allow_new=False, provider_config=inner.config)
            with self.assertRaises(fa.F3Failure):
                for p in (pkt, pkt2):
                    only('F3-review-v1', p, Path(d))

    def test_lazy_spec_counts_failures_and_reuses(self):
        with tempfile.TemporaryDirectory() as d:
            tdir = Path(d) / 'bundles' / 't1'
            tdir.mkdir(parents=True)
            (tdir / 'public_tests.json').write_text(json.dumps(PUBLIC), encoding='utf-8')
            bad = GOOD_RESPONSE.replace('import re', 'import os')
            spec = fs.F3LazySpec(task_id='t1', statement=STATEMENT, task_bundle_dir=tdir, spec_dir=Path(d) / 's',
                                 allow_author=True, fixed_responses=[bad, GOOD_RESPONSE], docker_runner=fake_runner)
            bank, tel = spec.resolve()
            self.assertEqual(tel['status'], 'authored')
            self.assertEqual(tel['author_attempts'], 2)
            self.assertEqual(len(tel['author_failures']), 1)
            self.assertIn('Unsafe import', tel['author_failures'][0]['error'])
            self.assertEqual(sorted(bank['admitted_properties']), ['POST-1', 'POST-2'])
            spec2 = fs.F3LazySpec(task_id='t1', statement=STATEMENT, task_bundle_dir=tdir, spec_dir=Path(d) / 's',
                                  allow_author=True, fixed_responses=['never used'], docker_runner=fake_runner)
            _, tel2 = spec2.resolve()
            self.assertEqual((tel2['status'], tel2['author_attempts']), ('reused_bank', 0))
            # all attempts fail -> persisted; a later seed never re-pays
            spec3 = fs.F3LazySpec(task_id='t2', statement=STATEMENT, task_bundle_dir=tdir, spec_dir=Path(d) / 's',
                                  allow_author=True, fixed_responses=[bad], docker_runner=fake_runner)
            self.assertEqual(spec3.resolve()[1]['status'], 'author_failed')
            spec4 = fs.F3LazySpec(task_id='t2', statement=STATEMENT, task_bundle_dir=tdir, spec_dir=Path(d) / 's',
                                  allow_author=True, fixed_responses=[GOOD_RESPONSE], docker_runner=fake_runner)
            _, tel4 = spec4.resolve()
            self.assertEqual((tel4['status'], tel4['author_attempts']), ('author_failed_previously', 0))

    def test_legacy_bank_refused_unless_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            tdir = Path(d)
            (tdir / 'public_tests.json').write_text(json.dumps(PUBLIC), encoding='utf-8')
            legacy = fs.bundle_from_legacy({'contract_md': 'POST-1: one integer', 'module_code': GOOD_MODULE,
                                            'prompt_id': 'F2-spec-prop-v1'}, task_id='t1', statement=STATEMENT)
            (tdir / 's' / 'banks').mkdir(parents=True)
            bank = fs.compile_f3_bank(legacy, PUBLIC, docker_runner=fake_runner)
            (tdir / 's' / 'banks' / 't1.f3.bank.json').write_text(json.dumps(bank), encoding='utf-8')
            spec = fs.F3LazySpec(task_id='t1', statement=STATEMENT, task_bundle_dir=tdir, spec_dir=tdir / 's')
            self.assertEqual(spec.resolve()[1]['status'], 'source_not_allowed')
            spec = fs.F3LazySpec(task_id='t1', statement=STATEMENT, task_bundle_dir=tdir, spec_dir=tdir / 's',
                                 allowed_sources=('F2-spec-prop-v1',))
            self.assertEqual(spec.resolve()[1]['status'], 'reused_bank')

    def test_lazy_spec_statement_binding(self):
        with tempfile.TemporaryDirectory() as d:
            tdir = Path(d)
            (tdir / 'public_tests.json').write_text(json.dumps(PUBLIC), encoding='utf-8')
            spec = fs.F3LazySpec(task_id='t1', statement=STATEMENT, task_bundle_dir=tdir, spec_dir=tdir / 's',
                                 allow_author=True, fixed_responses=[GOOD_RESPONSE], docker_runner=fake_runner)
            spec.resolve()
            other = fs.F3LazySpec(task_id='t1', statement=STATEMENT + ' changed', task_bundle_dir=tdir,
                                  spec_dir=tdir / 's', allow_author=False, docker_runner=fake_runner)
            self.assertEqual(other.resolve()[1]['status'], 'error')  # fail closed, never reuses a foreign bank


class TestRunnerAndPlanner(unittest.TestCase):
    def test_arms_registered_and_isolated(self):
        from fg import runner_fg
        for arm in fa.F3_ARMS:
            self.assertIn(arm, runner_fg.ARMS)
            self.assertEqual(runner_fg.F3_ARMS[arm], fa.F3_ARMS[arm])
        self.assertIsNone(runner_fg._build_f3_hook({'arm': 'C'}, Path('.'), Path('.'), '', '', 't'))

    def test_build_specs_and_prompt_pinning(self):
        from fg import plan_f3
        with tempfile.TemporaryDirectory() as d:
            plan = Path(d) / 'p.json'
            plan.write_text(json.dumps({'kind': 'plan', 'task_id': 'lcb-atcoder-x1', 'prompt_id': 'plan-v1'}),
                            encoding='utf-8')
            states = plan_f3.load_states(None, 'x1@2108')
            states[0]['plan'] = str(plan)
            specs = plan_f3.build_f3_specs('b1', states, study=d)
            self.assertEqual([s['arm'] for s in specs], list(plan_f3.DEFAULT_ARMS))
            v = specs[0]['f3']
            self.assertEqual(v['prompt_sha256'], fa.F3_PROMPT_SHA256['F3-review-v1'])
            self.assertEqual(v['spec_prompt_sha256'], fs.SPEC_PROMPT_SHA256['F3-spec-v1'])
            self.assertNotIn('spec_prompt_sha256', specs[3]['f3'])  # audit-pass: no spec
            bad = dict(specs[0], f3=dict(v, prompt_sha256='0' * 64))
            with self.assertRaises(ValueError):
                fa.build_controller_from_spec(arm='F3-verify', spec=bad, study=Path(d), out_dir=Path(d) / 'o',
                                              statement=STATEMENT, plan_text='p', task_id='lcb-atcoder-x1')
            ctrl = fa.build_controller_from_spec(arm='F3-verify', spec=dict(specs[0], f3=dict(
                v, provider={'provider': 'fixed', 'text': KEEP_TEXT})), study=Path(d), out_dir=Path(d) / 'o',
                statement=STATEMENT, plan_text='p', task_id='lcb-atcoder-x1')
            self.assertTrue(ctrl.spec.allow_author)

    def test_f3_finish_rollback_writes_preserved_candidate(self):
        from fg import runner_fg
        with tempfile.TemporaryDirectory() as d:
            c = fa.F3Controller(arm='F3-verify', provider=fa.F3FixedProvider(REPAIR_TEXT), statement=STATEMENT,
                                plan_text='p', task_id='t1', out_dir=Path(d) / 'f3',
                                bank=fs.compile_f3_bank(make_bundle(), PUBLIC, docker_runner=fake_runner),
                                docker_runner=fake_runner)
            c.on_public_result(result=_pass(WRONG_SOLUTION), source=WRONG_SOLUTION,
                               digest=sha256_bytes(WRONG_SOLUTION), budget=_Budget())
            agent_dir = Path(d) / 'agent'
            agent_dir.mkdir()
            (agent_dir / 'solution.py').write_bytes(b'print(\n')

            class Judge:
                def run(self, task_id, b, timeout=0):
                    return {'status': 'candidate_failure', 'code_sha256': sha256_bytes(b)}
            record = {'f2': {'trajectory_message_count': 7}, 'guidance': {}}
            runner_fg._f3_finish(record, c, agent_dir, Judge(), 't1')
            self.assertEqual((agent_dir / 'solution.py').read_bytes(), WRONG_SOLUTION)
            self.assertEqual((agent_dir / 'solution.pre_f3_rollback.py').read_bytes(), b'print(\n')
            self.assertTrue(record['f3']['rollback']['rolled_back'])
            self.assertEqual(record['guidance']['kind'], 'f3:F3-verify')
            self.assertNotIn('f2', record)


if __name__ == '__main__':
    unittest.main()
