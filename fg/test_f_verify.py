"""Offline unit tests and one Docker integration test for Condition F (fg.f_verify)."""

from __future__ import annotations

import base64
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent
from unittest.mock import patch

from enhanced_de import d2_contract as d2
from guided_agent.common import sha256_bytes, sha256_text, write_json

from fg import f_lean as fl
from fg import f_offline as fo
from fg import f_verify as fv


STATEMENT = 'Given N and N non-negative integers, print their sum.'
CONTRACT = dedent('''\
    - **POST-1** Output must be a single integer equal to the sum of the input values, in [0, 9*N].
    - **POST-2** Permuting the input sequence must not change the output value.
    - **POST-3** Must finish within the judge time limit for N up to 200000.
''').strip()

MODULE = dedent('''\
    from random import Random

    def validate_input(inp: str) -> bool:
        try:
            tokens = inp.split()
            n = int(tokens[0])
            vals = [int(x) for x in tokens[1:]]
            return 1 <= n <= 200000 and len(vals) == n and all(0 <= x <= 9 for x in vals)
        except (ValueError, IndexError):
            return False

    def gen_small(seed: int, n: int) -> list[str]:
        return ['1\\n1\\n', '2\\n1 2\\n'][:n]

    def gen_stress(seed: int) -> list[str]:
        return ['100\\n' + '1 ' * 100 + '\\n']

    def check_postconditions(inp: str, out: str) -> list[tuple[str, str]]:
        try:
            v = int(out.strip())
            n = int(inp.split()[0])
            if 0 <= v <= 9 * n:
                return []
        except ValueError:
            pass
        return [('POST-1', 'Output is not an integer in [0, 9*N]')]

    def metamorphic_pairs(seed: int, n: int) -> list[tuple[str, str, str, str]]:
        return [('POST-2', 'equal', '2\\n1 2\\n', '2\\n2 1\\n')][:n]

    def reference_small(inp: str) -> str | None:
        toks = [int(x) for x in inp.split()]
        if toks[0] > 6:
            return None
        return str(sum(toks[1:])) + '\\n'
''')


def make_bank(**overrides) -> dict:
    bank = {
        'schema': 'csc2108-d2-bank-v1',
        'task_id': 'lcb-atcoder-sum_fixture',
        'statement_sha256': sha256_text(STATEMENT),
        'prompt_sha256': sha256_text('prompt'),
        'contract_md': CONTRACT,
        'module_code': MODULE,
        'validator_public_ok': True,
        'property_enabled': True,
        'oracle_enabled': True,
        'stress_enabled': True,
        'pool_seeds': [101, 202, 303],
        'small_pools': [
            [{'input': '1\n1\n', 'ref_output': '1\n'}, {'input': '2\n1 2\n', 'ref_output': '3\n'}],
            [{'input': '3\n4 5 6\n', 'ref_output': '15\n'}],
            [{'input': '2\n9 9\n', 'ref_output': '18\n'}],
        ],
        'metamorphic_pairs': [
            {'post_id': 'POST-2', 'relation': 'equal', 'input1': '2\n1 2\n', 'input2': '2\n2 1\n'},
        ],
        'stress_inputs': ['100\n' + '1 ' * 100 + '\n'],
        'compilation_stats': {'stress': {'seed': 909, 'generated': 1, 'accepted': 1, 'generator_status': 'ok'}},
    }
    bank.update(overrides)
    return bank


class FakeRunner:
    """Deterministic fake docker_runner supporting candidate, properties, stress, and validate_batch."""

    def __init__(
        self,
        *,
        outputs=None,
        statuses=None,
        returncodes=None,
        stderrs=None,
        elapseds=None,
        properties=None,
        stress_cases=None,
        stress_meta=None,
        valid_inputs=None,
        ref_outputs=None,
    ):
        self.outputs = outputs or {}
        self.statuses = statuses or {}
        self.returncodes = returncodes or {}
        self.stderrs = stderrs or {}
        self.elapseds = elapseds or {}
        self.properties = properties or {}
        self.stress_cases = stress_cases if stress_cases is not None else [
            {
                'index': 0, 'bytes': 204, 'sha256': sha256_text('stress0'),
                'preview': '100\n1 1 1 ...', 'truncated': False,
                'status': 'ok', 'returncode': 0, 'elapsed_s': 0.05,
                'output_bytes': 4, 'output_preview': '100\n', 'stderr': '',
                'post_outcome': {'status': 'ok', 'value': []}, 'input_b64': None,
            }
        ]
        self.stress_meta = stress_meta or {'generator_status': 'ok', 'generated': len(self.stress_cases),
                                           'accepted': len(self.stress_cases), 'dropped_too_large': 0,
                                           'dropped_invalid': 0}
        self.valid_inputs = valid_inputs
        self.ref_outputs = ref_outputs or {}
        self.calls = []

    def __call__(self, script, payload, *, timeout):
        self.calls.append((script, payload, timeout))
        op = payload['operation']
        if op == 'candidate':
            res = []
            for case in payload['cases']:
                inp = case['input']
                st = self.statuses.get(inp, 'ok')
                rc = self.returncodes.get(inp, 0 if st == 'ok' else (1 if st == 'error' else -9))
                res.append({
                    'status': st,
                    'returncode': rc,
                    'elapsed_s': self.elapseds.get(inp, 0.01),
                    'output': self.outputs.get(inp, '0\n'),
                    'stderr': self.stderrs.get(inp, ''),
                    'output_overflow': False,
                })
            return res
        if op == 'properties':
            return [self.properties.get(c['input'], {'status': 'ok', 'value': []}) for c in payload['cases']]
        if op == 'stress':
            return dict(self.stress_meta) | {'cases': list(self.stress_cases)}
        if op == 'validate_batch':
            out = []
            for inp in payload['inputs']:
                ok = True if self.valid_inputs is None else (inp in self.valid_inputs)
                out.append({'valid': ok, 'ref_output': self.ref_outputs.get(inp)})
            return out
        raise AssertionError(f'Unexpected operation: {op}')


def _docker_available() -> bool:
    try:
        r = subprocess.run(['docker', 'image', 'inspect', d2._IMAGE], capture_output=True, timeout=10)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


class LoadBankTests(unittest.TestCase):
    def test_load_bank_verifies_task_statement_hash_and_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sum.bank.json'
            write_json(path, make_bank())
            loaded = fv.load_bank(path, STATEMENT)
            self.assertEqual(loaded['task_id'], 'lcb-atcoder-sum_fixture')

            # Dict statement form with matching task_id succeeds.
            loaded2 = fv.load_bank(path, {'task_id': 'lcb-atcoder-sum_fixture', 'statement': STATEMENT})
            self.assertEqual(loaded2['task_id'], 'lcb-atcoder-sum_fixture')

            # Wrong statement fails sha256 check.
            with self.assertRaisesRegex(ValueError, 'statement_sha256 mismatch'):
                fv.load_bank(path, STATEMENT + ' tampered')

            # Wrong task_id fails.
            with self.assertRaisesRegex(ValueError, 'task_id'):
                fv.load_bank(path, {'task_id': 'other_task', 'statement': STATEMENT})

            # Unsafe module_code is rejected at load time.
            bad_path = Path(tmp) / 'bad.bank.json'
            write_json(bad_path, make_bank(module_code=MODULE + '\nimport os\n'))
            with self.assertRaisesRegex(ValueError, 'Unsafe import'):
                fv.load_bank(bad_path, STATEMENT)


class FixRegressionsTests(unittest.TestCase):
    def test_fix1_calibrated_stress_timeout_prevents_4s_false_alarm_and_separates_near_limit(self):
        # Regression for abc378_e: a 4.5s passing candidate must pass under a 6.0s judge limit.
        runner_ok = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            stress_cases=[{
                'index': 0, 'bytes': 2_000_000, 'sha256': 'abc', 'preview': '200000 100\n...',
                'truncated': True, 'status': 'ok', 'returncode': 0, 'elapsed_s': 4.5,
                'output_bytes': 10, 'output_preview': '12345\n', 'stderr': '',
                'post_outcome': {'status': 'ok', 'value': []}, 'input_b64': None,
            }],
        )
        gate = fv.FGate(make_bank(), mode='property', judge_time_limit_s=6.0, docker_runner=runner_ok)
        entry, text, files = gate.on_public_pass(b'pass_4_5s', 'h1')
        self.assertFalse(entry['fired'])
        self.assertTrue(entry['passed'])
        self.assertEqual(text, '')
        self.assertEqual(files, {})
        # Verify the stress dispatcher received judge-calibrated timeout (> 6.0s), NOT 4.0s.
        stress_call = [p for _, p, _ in runner_ok.calls if p['operation'] == 'stress'][0]
        self.assertEqual(stress_call['judge_time_limit_s'], 6.0)
        self.assertGreaterEqual(stress_call['stress_timeout'], 6.0)

        # Borderline 6.3s run (between 6.0s judge limit and 6.9s hard kill): classified separately as near_limit.
        runner_near = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            stress_cases=[{
                'index': 0, 'bytes': 500, 'sha256': 'def', 'preview': '100\n1 1...',
                'truncated': False, 'status': 'ok', 'returncode': 0, 'elapsed_s': 6.3,
                'output_bytes': 4, 'output_preview': '100\n', 'stderr': '',
                'post_outcome': None, 'input_b64': base64.b64encode(b'100\n1\n').decode(),
            }],
        )
        # Default fire_on_near_limit=False: logged in near_limit_cases, silent (no false alarm).
        gate_quiet = fv.FGate(make_bank(), mode='property', judge_time_limit_s=6.0, docker_runner=runner_near)
        e_q, t_q, _ = gate_quiet.on_public_pass(b'near_6_3s', 'h2')
        self.assertFalse(e_q['fired'])
        self.assertEqual(e_q['counts']['tle_near_limit'], 1)
        self.assertEqual(e_q['counts']['tle'], 0)
        self.assertEqual(len(e_q['near_limit_cases']), 1)
        self.assertEqual(e_q['near_limit_cases'][0]['violation_kind'], 'timeout_near_limit')
        self.assertEqual(t_q, '')

        # With fire_on_near_limit=True: fires with distinct performance warning, NOT semantic violation.
        gate_warn = fv.FGate(make_bank(), mode='property', judge_time_limit_s=6.0,
                             docker_runner=runner_near, fire_on_near_limit=True)
        e_w, t_w, _ = gate_warn.on_public_pass(b'near_6_3s', 'h2')
        self.assertTrue(e_w['fired'])
        self.assertEqual(e_w['reason'], 'TLE_NEAR_LIMIT')
        self.assertEqual(e_w['violation_kind'], 'timeout_near_limit')
        self.assertIn('near time limit', t_w)
        self.assertIn('not a semantic check failure', t_w)

        # Hard TLE is classified as timeout (not semantic) and cites judge_time_limit_s.
        runner_tle = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            stress_cases=[{
                'index': 0, 'bytes': 500, 'sha256': 'ghi', 'preview': '200000\n...',
                'truncated': True, 'status': 'timeout', 'returncode': -9, 'elapsed_s': 6.91,
                'output_bytes': 0, 'output_preview': '', 'stderr': '',
                'post_outcome': None, 'input_b64': base64.b64encode(b'200000\n1\n').decode(),
            }],
        )
        gate_tle = fv.FGate(make_bank(), mode='property', judge_time_limit_s=6.0, docker_runner=runner_tle)
        e_t, t_t, f_t = gate_tle.on_public_pass(b'slow', 'h3')
        self.assertTrue(e_t['fired'])
        self.assertEqual(e_t['reason'], 'TLE')
        self.assertEqual(e_t['violation_kind'], 'timeout')
        self.assertIn('judge limit 6s', t_t)
        self.assertIn('not a semantic check failure', t_t)
        self.assertIn('case1.in', f_t)

    def test_fix2_in_sandbox_stress_recovers_dropped_large_bank_without_host_materialization(self):
        # Regression for abc375_c: bank has stress_enabled=False and stress_inputs=[] because old
        # host materialization failed on >8 MB. FGate must still run gen_stress inside the sandbox.
        dropped_bank = make_bank(
            stress_enabled=False,
            stress_inputs=[],
            compilation_stats={'stress': {'seed': 909, 'generated': 0, 'accepted': 0, 'generator_status': 'error'}},
        )
        huge_bytes = b'3000\n' + b'.' * (9_000_000)
        runner = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            stress_cases=[{
                'index': 0, 'bytes': len(huge_bytes), 'sha256': sha256_bytes(huge_bytes),
                'preview': '3000\n' + '.' * 1995, 'truncated': True,
                'status': 'timeout', 'returncode': -9, 'elapsed_s': 6.9,
                'output_bytes': 0, 'output_preview': '', 'stderr': '',
                'post_outcome': None, 'input_b64': base64.b64encode(huge_bytes).decode('ascii'),
            }],
        )
        gate = fv.FGate(dropped_bank, mode='property', judge_time_limit_s=6.0, docker_runner=runner)
        entry, text, files = gate.on_public_pass(b'slow_grid', 'grid_sha')
        self.assertTrue(entry['fired'])
        self.assertEqual(entry['reason'], 'TLE')
        self.assertEqual(entry['first_failure']['input_bytes'], len(huge_bytes))
        self.assertEqual(entry['counts']['stress_ran'], 1)
        # Stress ran in its own 'stress' operation, NOT materialized inside 'candidate' payload.
        ops = [p['operation'] for _, p, _ in runner.calls]
        self.assertIn('stress', ops)
        cand_call = [p for _, p, _ in runner.calls if p['operation'] == 'candidate'][0]
        self.assertTrue(all(c['suite'] != 'stress' for c in cand_call['cases']))
        # Stress cap allows >8 MB inputs (default 32 MiB).
        stress_call = [p for _, p, _ in runner.calls if p['operation'] == 'stress'][0]
        self.assertGreater(stress_call['stress_input_cap_bytes'], 8_000_000)
        # Full 9 MB file is returned in workspace_files, while entry JSON stays compact!
        self.assertEqual(files, {'case1.in': huge_bytes})
        entry_json = json.dumps(entry)
        self.assertLess(len(entry_json), 20_000)
        self.assertIn('/workspace/.verify/case1.in', text)

    def test_fix3_re_preserves_bounded_stderr_traceback_and_exit_code_and_signal(self):
        tb = 'Traceback (most recent call last):\n' + ''.join(f'  File "solution.py", line {i}\n' for i in range(1, 35)) + 'RecursionError: maximum recursion depth exceeded\n'
        runner = FakeRunner(
            statuses={'1\n1\n': 'error'},
            returncodes={'1\n1\n': 1},
            stderrs={'1\n1\n': tb},
        )
        gate = fv.FGate(make_bank(), mode='property', docker_runner=runner)
        entry, text, files = gate.on_public_pass(b'bad_rec', 're_sha_1')
        self.assertTrue(entry['fired'])
        self.assertEqual(entry['reason'], 'RE')
        self.assertEqual(entry['violation_kind'], 'runtime_error')
        self.assertEqual(entry['first_failure']['returncode'], 1)
        self.assertIn('RecursionError: maximum recursion depth exceeded', entry['first_failure']['stderr_tail'])
        self.assertIn('exit code 1', text)
        self.assertIn('RecursionError: maximum recursion depth exceeded', text)
        self.assertIn('earlier stderr omitted', text)
        self.assertEqual(files, {'case1.in': b'1\n1\n'})

        # Empty stderr + SIGKILL (-9): must report signal diagnostic instead of empty "RE: ''".
        runner_oom = FakeRunner(
            statuses={'1\n1\n': 'error'},
            returncodes={'1\n1\n': -9},
            stderrs={'1\n1\n': ''},
        )
        gate_oom = fv.FGate(make_bank(), mode='stress', docker_runner=runner_oom)
        e2, t2, _ = gate_oom.on_public_pass(b'oom_code', 're_sha_2')
        self.assertEqual(e2['first_failure']['returncode'], -9)
        self.assertIn('SIGKILL', e2['first_failure']['signal_note'])
        self.assertIn('exit code -9', t2)
        self.assertIn('SIGKILL (possibly out of memory)', t2)
        self.assertNotIn("RE: ''", t2)

    def test_fix4_neutral_provenance_post_quote_and_workspace_repro(self):
        runner = FakeRunner(
            outputs={'1\n1\n': '-5\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            properties={'1\n1\n': {'status': 'ok', 'value': [['POST-1', 'Sum -5 is negative']]}},
        )
        gate = fv.FGate(make_bank(), mode='property', docker_runner=runner)
        digest = 'abcdef0123456789' * 4
        entry, text, files = gate.on_public_pass(b'wrong_sum', digest)
        self.assertTrue(entry['fired'])
        self.assertEqual(entry['reason'], 'postcondition')
        self.assertEqual(entry['violation_kind'], 'semantic')
        # Dismissive D2 header must be completely gone.
        self.assertNotIn('NOT verified', text)
        self.assertNotIn('authoritative', text)
        # Neutral provenance + sha prefix + POST ID + quoted contract text + repro command.
        self.assertIn('abcdef012345', text)
        self.assertIn('POST-1', text)
        self.assertIn('Output must be a single integer equal to the sum', text)
        self.assertIn('Sum -5 is negative', text)
        self.assertIn('python -I /workspace/solution.py < /workspace/.verify/case1.in', text)
        # Never reveals expected output in property mode.
        self.assertNotIn('Expected output', text)
        self.assertNotIn('expected output', text)
        # Workspace files contain ONLY input data, never check code.
        self.assertEqual(files, {'case1.in': b'1\n1\n'})
        self.assertNotIn(b'check_postconditions', files['case1.in'])


class ModeBoundsAndCachingTests(unittest.TestCase):
    def test_modes_property_stress_sham_oracle_semantics(self):
        # Program has a semantic postcondition + oracle bug, NO crash/TLE.
        def make_runner():
            return FakeRunner(
                outputs={'1\n1\n': '-1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                         '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
                properties={'1\n1\n': {'status': 'ok', 'value': [['POST-1', 'negative']]}},
            )

        # property: fires on postcondition, never leaks expected_output.
        g_prop = fv.FGate(make_bank(), mode='property', docker_runner=make_runner())
        e_p, t_p, f_p = g_prop.on_public_pass(b'buggy', 'd1')
        self.assertTrue(e_p['fired'])
        self.assertEqual(e_p['reason'], 'postcondition')
        self.assertEqual(f_p, {'case1.in': b'1\n1\n'})

        # stress: silent because there is no RE or TLE.
        g_stress = fv.FGate(make_bank(), mode='stress', docker_runner=make_runner())
        e_s, t_s, f_s = g_stress.on_public_pass(b'buggy', 'd1')
        self.assertFalse(e_s['fired'])
        self.assertTrue(e_s['passed'])
        self.assertEqual(t_s, '')
        self.assertEqual(f_s, {})

        # sham: fires iff property fires, similar length, ZERO content leak, NO workspace files.
        g_sham = fv.FGate(make_bank(), mode='sham', docker_runner=make_runner())
        e_sh, t_sh, f_sh = g_sham.on_public_pass(b'buggy', 'd1')
        self.assertTrue(e_sh['fired'])
        self.assertEqual(e_sh['reason'], 'sham')
        self.assertEqual(e_sh['underlying_reason'], 'postcondition')
        self.assertEqual(f_sh, {})
        self.assertGreater(len(t_sh), 250)
        self.assertLess(abs(len(t_sh) - len(t_p)), 500)
        for forbidden in ('POST-1', 'negative', '-1', 'case1.in', '.verify'):
            self.assertNotIn(forbidden, t_sh)

        # sham is silent when property passes!
        runner_clean = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
        )
        g_sham_ok = fv.FGate(make_bank(), mode='sham', docker_runner=runner_clean)
        e_ok, t_ok, f_ok = g_sham_ok.on_public_pass(b'good', 'd_ok')
        self.assertFalse(e_ok['fired'])
        self.assertEqual(t_ok, '')
        self.assertEqual(f_ok, {})

        # oracle: fires on oracle_mismatch and labels itself explicitly as bounded differential oracle.
        g_orac = fv.FGate(make_bank(), mode='oracle', docker_runner=make_runner())
        e_o, t_o, f_o = g_orac.on_public_pass(b'buggy', 'd1')
        self.assertTrue(e_o['fired'])
        self.assertEqual(e_o['reason'], 'oracle_mismatch')
        self.assertIn('bounded differential oracle', t_o)
        self.assertIn('expected output (bounded small-input oracle)', t_o)
        self.assertEqual(f_o, {'case1.in': b'1\n1\n'})

    def test_all_pools_evaluated_on_first_gate_catches_pool2_bug(self):
        # Bug ONLY triggers on pool index 2 ('2\n9 9\n').
        runner = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '999\n'},
            properties={'2\n9 9\n': {'status': 'ok', 'value': [['POST-1', 'exceeds 9*N']]}},
        )
        gate = fv.FGate(make_bank(), mode='property', docker_runner=runner)
        entry, text, files = gate.on_public_pass(b'pool2_bug', 'p2_sha')
        self.assertTrue(entry['fired'])
        self.assertEqual(entry['counts']['small_ran'], 4)
        self.assertEqual(files, {'case1.in': b'2\n9 9\n'})
        self.assertIn('9 9', text)

    def test_metamorphic_writes_two_data_files_and_repro_commands(self):
        runner = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '4\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
        )
        gate = fv.FGate(make_bank(), mode='property', docker_runner=runner)
        entry, text, files = gate.on_public_pass(b'order_dep', 'meta_sha')
        self.assertTrue(entry['fired'])
        self.assertEqual(entry['reason'], 'metamorphic')
        self.assertEqual(files, {'case1_a.in': b'2\n1 2\n', 'case1_b.in': b'2\n2 1\n'})
        self.assertIn('POST-2', text)
        self.assertIn('Permuting the input sequence', text)
        self.assertIn('/workspace/.verify/case1_a.in', text)
        self.assertIn('/workspace/.verify/case1_b.in', text)

    def test_caching_same_hash_recheck_changed_and_max_deliveries_bound(self):
        runner = FakeRunner(
            outputs={'1\n1\n': '-1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            properties={'1\n1\n': {'status': 'ok', 'value': [['POST-1', 'bad']]}},
        )
        gate = fv.FGate(make_bank(), mode='property', max_deliveries=3, docker_runner=runner)

        # Call 1 (hash A): fresh check -> fires (delivery 1).
        e1, t1, f1 = gate.on_public_pass(b'v1', 'hash_a')
        calls_after_1 = len(runner.calls)
        self.assertTrue(e1['fired'])
        self.assertFalse(e1['cached'])
        self.assertEqual(e1['delivery_index'], 1)
        self.assertEqual(f1, {'case1.in': b'1\n1\n'})

        # Call 2 (same hash A): cached -> 0 new docker calls, short unchanged note (delivery 2).
        e2, t2, f2 = gate.on_public_pass(b'v1', 'hash_a')
        self.assertEqual(len(runner.calls), calls_after_1)
        self.assertTrue(e2['fired'])
        self.assertTrue(e2['cached'])
        self.assertEqual(e2['delivery_index'], 2)
        self.assertEqual(f2, {})
        self.assertIn('unchanged', t2.lower())
        self.assertIn('/workspace/.verify/case1.in', t2)

        # Call 3 (changed hash B): fresh check -> fires (delivery 3).
        e3, t3, f3 = gate.on_public_pass(b'v2', 'hash_b')
        self.assertGreater(len(runner.calls), calls_after_1)
        self.assertTrue(e3['fired'])
        self.assertFalse(e3['cached'])
        self.assertEqual(e3['delivery_index'], 3)
        self.assertEqual(f3, {'case3.in': b'1\n1\n'})
        calls_after_3 = len(runner.calls)

        # Call 4 (hash C, after max_deliveries=3): completely silent, 0 docker calls!
        e4, t4, f4 = gate.on_public_pass(b'v3', 'hash_c')
        self.assertEqual(len(runner.calls), calls_after_3)
        self.assertFalse(e4['fired'])
        self.assertTrue(e4['suppressed_by_cap'])
        self.assertEqual(t4, '')
        self.assertEqual(f4, {})

        summary = gate.summary()
        self.assertEqual(summary['checks'], 4)
        self.assertEqual(summary['fresh_checks'], 2)
        self.assertEqual(summary['cached_checks'], 1)
        self.assertEqual(summary['suppressed_by_cap'], 1)
        self.assertEqual(summary['deliveries'], 3)
        json.dumps(summary)  # strictly JSON-serializable

    def test_deterministic_shrinking_reduces_valid_reproducing_witness(self):
        big_small = '20\n' + ' '.join(['5'] * 20) + '\n'  # > 40 bytes
        shrunk_1 = '1\n5\n'
        bank = make_bank(
            small_pools=[[{'input': big_small, 'ref_output': '100\n'}]],
            metamorphic_pairs=[],
            stress_enabled=False,
            stress_inputs=[],
            compilation_stats={},
        )
        runner = FakeRunner(
            outputs={big_small: '-1\n', shrunk_1: '-1\n'},
            properties={
                big_small: {'status': 'ok', 'value': [['POST-1', 'negative']]},
                shrunk_1: {'status': 'ok', 'value': [['POST-1', 'negative']]},
            },
            valid_inputs={shrunk_1},
        )
        gate = fv.FGate(bank, mode='property', docker_runner=runner, shrink_witness=True)
        entry, text, files = gate.on_public_pass(b'neg_prog', 'shrink_sha')
        self.assertTrue(entry['fired'])
        self.assertTrue(entry['first_failure']['shrunk'])
        self.assertEqual(files, {'case1.in': shrunk_1.encode()})
        self.assertIn('1\n5', text)

    def test_error_containment_never_raises_and_does_not_poison_cache(self):
        errors = [
            d2.D2SandboxError('docker daemon unavailable'),
            subprocess.TimeoutExpired('docker', 30),
            RuntimeError('unexpected failure'),
        ]
        for err in errors:
            with self.subTest(err=type(err).__name__):
                def boom(script, payload, *, timeout):
                    raise err

                gate = fv.FGate(make_bank(), mode='property', docker_runner=boom)
                entry, text, files = gate.on_public_pass(b'code', 'same_sha')
                self.assertFalse(entry['fired'])
                self.assertIsNone(entry['passed'])
                self.assertEqual(entry['reason'], 'sandbox_error')
                self.assertTrue(entry['sandbox_error'])
                self.assertEqual(text, '')
                self.assertEqual(files, {})
                self.assertEqual(gate.summary()['unavailable'], 1)
                json.dumps(entry)

        # Transient error followed by recovery on same hash must re-run (not cached).
        state = {'n': 0}
        ok_runner = FakeRunner(
            outputs={'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
        )

        def flaky(script, payload, *, timeout):
            state['n'] += 1
            if state['n'] == 1:
                raise d2.D2SandboxError('transient glitch')
            return ok_runner(script, payload, timeout=timeout)

        gate = fv.FGate(make_bank(), mode='property', docker_runner=flaky)
        e1, _, _ = gate.on_public_pass(b'code', 'retry_sha')
        self.assertIsNotNone(e1['sandbox_error'])
        e2, _, _ = gate.on_public_pass(b'code', 'retry_sha')
        self.assertIsNone(e2['sandbox_error'])
        self.assertTrue(e2['passed'])
        self.assertFalse(e2['cached'])

    def test_sandbox_docker_flags_enforce_isolation(self):
        with patch.object(fv.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0, stdout=b'{"ok": true}', stderr=b'')) as run:
            out = fv._run_sandbox('trusted', {'a': 1}, timeout=15, memory='1024m', tmpfs_mb=128)
        self.assertEqual(out, {'ok': True})
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[:4], ['docker', 'run', '--rm', '-i'])
        self.assertEqual(cmd[cmd.index('--network') + 1], 'none')
        self.assertEqual(cmd[cmd.index('--user') + 1], '65534:65534')
        self.assertEqual(cmd[cmd.index('--memory') + 1], '1024m')
        self.assertEqual(cmd[cmd.index('--tmpfs') + 1], '/tmp:rw,noexec,nosuid,size=128m')
        self.assertIn('--read-only', cmd)
        self.assertTrue({'-v', '--mount', '--privileged'}.isdisjoint(cmd))

    def test_extract_post_clauses_handles_varied_markdown_formats(self):
        md = dedent('''\
            - **POST-1** — First line of rule one.
              Continuation of rule one.
            - `POST-2`: Rule two text.
            3. POST-3. Rule three text.

            - Unrelated bullet.
            * **POST-12** — Double-digit post ID.
        ''')
        clauses = fv.extract_post_clauses(md)
        self.assertEqual(clauses['POST-1'], 'First line of rule one. Continuation of rule one.')
        self.assertEqual(clauses['POST-2'], 'Rule two text.')
        self.assertEqual(clauses['POST-3'], 'Rule three text.')
        self.assertEqual(clauses['POST-12'], 'Double-digit post ID.')

    def test_sham_matches_property_firing_exactly_across_sequence_and_cap(self):
        def make_seq_runner():
            return FakeRunner(
                outputs={'1\n1\n': '-5\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                         '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
                properties={'1\n1\n': {'status': 'ok', 'value': [['POST-1', 'negative']]}},
            )

        r_prop, r_sham = make_seq_runner(), make_seq_runner()
        g_prop = fv.FGate(make_bank(), mode='property', max_deliveries=2, docker_runner=r_prop)
        g_sham = fv.FGate(make_bank(), mode='sham', max_deliveries=2, docker_runner=r_sham)

        # Sequence: fail(h1), cached fail(h1), capped(h2)
        seq = [(b'v1', 'h1'), (b'v1', 'h1'), (b'v2', 'h2')]
        for src, dig in seq:
            ep, tp, fp = g_prop.on_public_pass(src, dig)
            es, ts, fs = g_sham.on_public_pass(src, dig)
            self.assertEqual(ep['fired'], es['fired'])
            self.assertEqual(ep['cached'], es['cached'])
            self.assertEqual(ep['suppressed_by_cap'], es['suppressed_by_cap'])
            self.assertEqual(bool(tp), bool(ts))
            self.assertEqual(fs, {})
            if ts:
                self.assertNotIn('POST-1', ts)
                self.assertNotIn('negative', ts)

    def test_witness_priority_prefers_small_actionable_re_and_postcond_over_huge_tle(self):
        runner = FakeRunner(
            outputs={'1\n1\n': '-1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '4\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            properties={'1\n1\n': {'status': 'ok', 'value': [['POST-1', 'bad sum']]}},
            stress_cases=[{
                'index': 0, 'bytes': 500_000, 'sha256': 'huge', 'preview': '200000\n...',
                'truncated': True, 'status': 'timeout', 'returncode': -9, 'elapsed_s': 6.9,
                'output_bytes': 0, 'output_preview': '', 'stderr': '',
                'post_outcome': None, 'input_b64': None,
            }],
        )
        gate = fv.FGate(make_bank(), mode='property', docker_runner=runner)
        entry, _, _ = gate.on_public_pass(b'both_bad', 'prio_sha')
        self.assertEqual(entry['reason'], 'postcondition')
        self.assertEqual(entry['counts']['post_fail'], 1)
        self.assertEqual(entry['counts']['meta_fail'], 1)
        self.assertEqual(entry['counts']['tle'], 1)

    def test_invalid_gate_configuration_rejected_eagerly(self):
        with self.assertRaises(ValueError):
            fv.FGate(make_bank(), mode='unknown')
        with self.assertRaises(ValueError):
            fv.FGate(make_bank(), mode='property', judge_time_limit_s=0)
        with self.assertRaises(ValueError):
            fv.FGate(make_bank(), mode='property', max_deliveries=-1)
        # max_deliveries=0 is valid and always silent without invoking docker.
        runner = FakeRunner()
        gate = fv.FGate(make_bank(), mode='property', max_deliveries=0, docker_runner=runner)
        e, t, f = gate.on_public_pass(b'x', 'h')
        self.assertFalse(e['fired'])
        self.assertTrue(e['suppressed_by_cap'])
        self.assertEqual((t, f, runner.calls), ('', {}, []))


class DeliveryPolicyV2Tests(unittest.TestCase):
    def _failing_runner(self):
        return FakeRunner(
            outputs={'1\n1\n': '-5\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                     '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'},
            properties={'1\n1\n': {'status': 'ok', 'value': [['POST-1', 'Sum -5 is negative']]}},
        )

    def _source_aware_runner(self, passing_sources: set[bytes]):
        """FakeRunner where sources in ``passing_sources`` pass and all others fail POST-1."""
        base_ok = {'1\n1\n': '1\n', '2\n1 2\n': '3\n', '2\n2 1\n': '3\n',
                   '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'}
        calls = []

        def run(script, payload, *, timeout):
            calls.append((script, payload, timeout))
            op = payload['operation']
            if op == 'candidate':
                src = base64.b64decode(payload['source_b64'])
                is_ok = src in passing_sources
                out = []
                for c in payload['cases']:
                    val = base_ok.get(c['input'], '0\n')
                    if not is_ok and c['input'] == '1\n1\n':
                        val = '-5\n'
                    out.append({
                        'status': 'ok', 'returncode': 0, 'elapsed_s': 0.01,
                        'output': val, 'stderr': '', 'output_overflow': False,
                    })
                return out
            if op == 'properties':
                return [
                    {'status': 'ok', 'value': [['POST-1', 'Sum -5 is negative']]}
                    if c['output'].strip() == '-5'
                    else {'status': 'ok', 'value': []}
                    for c in payload['cases']
                ]
            if op == 'stress':
                return {
                    'generator_status': 'ok', 'generated': 1, 'accepted': 1,
                    'dropped_too_large': 0, 'dropped_invalid': 0,
                    'cases': [{
                        'index': 0, 'bytes': 204, 'sha256': 's0', 'preview': '100\n1 1...',
                        'truncated': False, 'status': 'ok', 'returncode': 0, 'elapsed_s': 0.02,
                        'output_bytes': 4, 'output_preview': '100\n', 'stderr': '',
                        'post_outcome': {'status': 'ok', 'value': []}, 'input_b64': None,
                    }],
                }
            raise AssertionError(op)

        return run, calls

    def test_v2_cap_counts_only_distinct_failing_hashes_not_reminders_or_passes(self):
        # Regression for abc391_d@2109: reminders and passing candidates must not consume max_fresh_deliveries=3.
        runner, calls = self._source_aware_runner({b'good_pass'})
        gate = fv.FGate(make_bank(), mode='property', delivery_policy='v2', docker_runner=runner)
        self.assertEqual(gate.delivery_policy, 'v2')
        self.assertEqual(gate.max_fresh_deliveries, 3)

        # Passing candidate does not consume the cap.
        e0, t0, f0 = gate.on_public_pass(b'good_pass', 'h_pass')
        self.assertFalse(e0['fired'])
        self.assertTrue(e0['passed'])
        self.assertEqual((t0, f0), ('', {}))
        self.assertEqual(e0['fresh_deliveries'], 0)

        # Distinct failing hash 1 + two repeats -> 1 fresh delivery, 1 reminder, 1 silent repeat.
        e1, t1, f1 = gate.on_public_pass(b'bad1', 'hash_1_aaaaaa')
        calls_1 = len(calls)
        self.assertTrue(e1['fired'])
        self.assertEqual(e1['delivery_kind'], 'fresh')
        self.assertEqual(e1['fresh_deliveries'], 1)
        self.assertEqual(f1, {'case1.in': b'1\n1\n'})

        e1_r1, t1_r1, f1_r1 = gate.on_public_pass(b'bad1', 'hash_1_aaaaaa')
        self.assertEqual(len(calls), calls_1)  # 0 docker calls
        self.assertTrue(e1_r1['fired'])
        self.assertTrue(e1_r1['cached'])
        self.assertEqual(e1_r1['delivery_kind'], 'reminder')
        self.assertEqual(e1_r1['fresh_deliveries'], 1)  # reminder did NOT consume fresh cap!
        self.assertEqual(f1_r1, {})
        self.assertTrue(t1_r1)

        e1_r2, t1_r2, f1_r2 = gate.on_public_pass(b'bad1', 'hash_1_aaaaaa')
        self.assertEqual(len(calls), calls_1)
        self.assertFalse(e1_r2['fired'])
        self.assertTrue(e1_r2['suppressed_reminder'])
        self.assertEqual(e1_r2['fresh_deliveries'], 1)
        self.assertEqual((t1_r2, f1_r2), ('', {}))

        # Distinct failing hash 2 + repeat -> fresh delivery #2 (case2.in, NOT case3.in).
        e2, t2, f2 = gate.on_public_pass(b'bad2', 'hash_2_bbbbbb')
        self.assertGreater(len(calls), calls_1)
        self.assertTrue(e2['fired'])
        self.assertEqual(e2['delivery_kind'], 'fresh')
        self.assertEqual(e2['fresh_deliveries'], 2)
        self.assertEqual(f2, {'case2.in': b'1\n1\n'})

        e2_r1, t2_r1, f2_r1 = gate.on_public_pass(b'bad2', 'hash_2_bbbbbb')
        self.assertTrue(e2_r1['fired'])
        self.assertEqual(e2_r1['delivery_kind'], 'reminder')
        self.assertEqual(e2_r1['fresh_deliveries'], 2)
        self.assertIn('/workspace/.verify/case2.in', t2_r1)
        self.assertEqual(f2_r1, {})

        # Distinct failing hash 3 STILL gets checked (not dropped by earlier reminders!).
        e3, t3, f3 = gate.on_public_pass(b'bad3', 'hash_3_cccccc')
        self.assertTrue(e3['fired'])
        self.assertEqual(e3['delivery_kind'], 'fresh')
        self.assertEqual(e3['fresh_deliveries'], 3)
        self.assertEqual(f3, {'case3.in': b'1\n1\n'})
        calls_3 = len(calls)

        # Distinct failing hash 4 hits exhausted fresh cap -> 0 docker calls, 1-line cap notice.
        e4, t4, f4 = gate.on_public_pass(b'bad4', 'hash_4_dddddd')
        self.assertEqual(len(calls), calls_3)
        self.assertFalse(e4['fired'])
        self.assertTrue(e4['suppressed_by_cap'])
        self.assertTrue(e4['cap_notice'])
        self.assertEqual(t4, fv.V2_CAP_EXHAUSTED_NOTE)
        self.assertEqual(f4, {})

        summary = gate.summary()
        self.assertEqual(summary['delivery_policy'], 'v2')
        self.assertEqual(summary['max_fresh_deliveries'], 3)
        self.assertEqual(summary['fresh_deliveries'], 3)
        self.assertEqual(summary['reminder_deliveries'], 2)
        self.assertEqual(summary['suppressed_reminders'], 1)
        self.assertEqual(summary['suppressed_by_cap'], 1)
        self.assertTrue(summary['cap_notice_delivered'])
        json.dumps(summary)

    def test_v2_one_neutral_reminder_per_hash_without_word_cached(self):
        # Regression for abc394_f@2110: reminder must be neutral, never contain "cached", and fire at most once per hash.
        runner = self._failing_runner()
        gate = fv.FGate(make_bank(), mode='property', delivery_policy='v2', docker_runner=runner)

        e1, t1, _ = gate.on_public_pass(b'bad1', 'abcdef1234567890')
        self.assertTrue(e1['fired'])

        # 1st repeat of hash 1: neutral reminder, no "cached", cites sha, POST-1 one-liner, and repro command.
        er1, tr1, fr1 = gate.on_public_pass(b'bad1', 'abcdef1234567890')
        self.assertTrue(er1['fired'])
        self.assertEqual(er1['delivery_kind'], 'reminder')
        self.assertEqual(fr1, {})
        self.assertNotIn('cached', tr1.lower())
        self.assertIn('This is the same program as the last check (sha abcdef123456)', tr1)
        self.assertIn('the earlier finding still applies: POST-1', tr1)
        self.assertIn('Reproduce: python -I /workspace/solution.py < /workspace/.verify/case1.in', tr1)

        # 2nd and 3rd repeats of hash 1: completely silent.
        for _ in range(2):
            es, ts, fs = gate.on_public_pass(b'bad1', 'abcdef1234567890')
            self.assertFalse(es['fired'])
            self.assertTrue(es['cached'])
            self.assertTrue(es['suppressed_reminder'])
            self.assertEqual((ts, fs), ('', {}))

        # Hash 2 gets its own single reminder, then goes silent too.
        e2, _, _ = gate.on_public_pass(b'bad2', '9999888877776666')
        self.assertTrue(e2['fired'])
        er2, tr2, _ = gate.on_public_pass(b'bad2', '9999888877776666')
        self.assertTrue(er2['fired'])
        self.assertNotIn('cached', tr2.lower())
        self.assertIn('999988887777', tr2)
        self.assertIn('/workspace/.verify/case2.in', tr2)

        es2, ts2, _ = gate.on_public_pass(b'bad2', '9999888877776666')
        self.assertFalse(es2['fired'])
        self.assertEqual(ts2, '')

        # Non-consecutive repeat of an unreminded hash uses "an earlier check" without "cached".
        gate_nc = fv.FGate(make_bank(), mode='oracle', delivery_policy='v2', docker_runner=self._failing_runner())
        gate_nc.on_public_pass(b'o1', '1111222233334444')
        gate_nc.on_public_pass(b'o2', '5555666677778888')
        enc, tnc, _ = gate_nc.on_public_pass(b'o1', '1111222233334444')
        self.assertTrue(enc['fired'])
        self.assertNotIn('cached', tnc.lower())
        self.assertIn('an earlier check (sha 111122223333)', tnc)
        self.assertIn('oracle mismatch', tnc)

    def test_v2_cap_exhausted_notice_appended_once_and_never_mimics_bare_pass_silently(self):
        # Regression for abc398_g@2110 & abc391_d@2109 oracle: explicit one-time notice after fresh cap.
        expected_line = (
            '[Verification check] No further checks will be run in this attempt; '
            'the public tests remain authoritative.'
        )
        self.assertEqual(fv.V2_CAP_EXHAUSTED_NOTE, expected_line)

        runner = self._failing_runner()
        gate = fv.FGate(make_bank(), mode='property', delivery_policy='v2', max_fresh_deliveries=2, docker_runner=runner)

        gate.on_public_pass(b'b1', 'h1')
        gate.on_public_pass(b'b2', 'h2')
        calls_after_cap = len(runner.calls)

        # First post-cap pass (even on the SAME hash h2, as in abc398_g@2110): emits explicit line once, 0 docker calls.
        ec1, tc1, fc1 = gate.on_public_pass(b'b2', 'h2')
        self.assertEqual(len(runner.calls), calls_after_cap)
        self.assertFalse(ec1['fired'])
        self.assertTrue(ec1['suppressed_by_cap'])
        self.assertTrue(ec1['cap_notice'])
        self.assertEqual(ec1['delivery_kind'], 'cap_notice')
        self.assertEqual(tc1, expected_line)
        self.assertEqual(fc1, {})

        # Subsequent post-cap passes (new or repeated hashes): silent, 0 docker calls.
        for src, dig in [(b'b2', 'h2'), (b'b3', 'h3'), (b'b4', 'h4')]:
            ec_n, tc_n, fc_n = gate.on_public_pass(src, dig)
            self.assertEqual(len(runner.calls), calls_after_cap)
            self.assertFalse(ec_n['fired'])
            self.assertTrue(ec_n['suppressed_by_cap'])
            self.assertFalse(ec_n['cap_notice'])
            self.assertEqual(ec_n['delivery_kind'], 'silent_cap')
            self.assertEqual((tc_n, fc_n), ('', {}))

    def test_v2_sham_parity_matches_property_across_passes_reminders_silences_and_cap(self):
        r_prop, _ = self._source_aware_runner({b'ok'})
        r_sham, _ = self._source_aware_runner({b'ok'})
        g_prop = fv.FGate(make_bank(), mode='property', delivery_policy='v2', max_fresh_deliveries=2, docker_runner=r_prop)
        g_sham = fv.FGate(make_bank(), mode='sham', delivery_policy='v2', max_fresh_deliveries=2, docker_runner=r_sham)

        # Sequence: pass, repeat pass, fail1, rem1, silent1, fail2, cap_notice(h2), silent_cap(h3)
        seq = [
            (b'ok', 'h_ok'),
            (b'ok', 'h_ok'),
            (b'b1', 'h1_aaaaaaaaaa'),
            (b'b1', 'h1_aaaaaaaaaa'),
            (b'b1', 'h1_aaaaaaaaaa'),
            (b'b2', 'h2_bbbbbbbbbb'),
            (b'b2', 'h2_bbbbbbbbbb'),
            (b'b3', 'h3_cccccccccc'),
        ]
        for idx, (src, dig) in enumerate(seq):
            ep, tp, _fp = g_prop.on_public_pass(src, dig)
            es, ts, fs = g_sham.on_public_pass(src, dig)
            with self.subTest(step=idx, digest=dig):
                self.assertEqual(ep['fired'], es['fired'])
                self.assertEqual(ep['cached'], es['cached'])
                self.assertEqual(ep['suppressed_by_cap'], es['suppressed_by_cap'])
                self.assertEqual(ep.get('suppressed_reminder', False), es.get('suppressed_reminder', False))
                self.assertEqual(ep.get('cap_notice', False), es.get('cap_notice', False))
                self.assertEqual(ep.get('delivery_kind'), es.get('delivery_kind'))
                self.assertEqual(ep['fresh_deliveries'], es['fresh_deliveries'])
                self.assertEqual(bool(tp), bool(ts))
                self.assertEqual(fs, {})
                if ts:
                    self.assertNotIn('cached', ts.lower())
                    for forbidden in ('POST-1', 'Sum -5', 'negative', 'case1.in', '.verify'):
                        self.assertNotIn(forbidden, ts)
                if ep.get('delivery_kind') == 'reminder':
                    # Neutral reminder has comparable length to property v2 reminder.
                    self.assertLess(abs(len(ts) - len(tp)), 200)
                if ep.get('delivery_kind') == 'cap_notice':
                    self.assertEqual(ts, fv.V2_CAP_EXHAUSTED_NOTE)

        sp, ss = g_prop.summary(), g_sham.summary()
        for key in ('delivery_policy', 'checks', 'fresh_deliveries', 'reminder_deliveries',
                    'suppressed_reminders', 'suppressed_by_cap', 'cap_notice_delivered', 'deliveries'):
            self.assertEqual(sp[key], ss[key], key)

    def test_v1_default_behavior_unchanged_byte_for_byte(self):
        runner = self._failing_runner()
        gate = fv.FGate(make_bank(), mode='property', max_deliveries=3, docker_runner=runner)
        self.assertEqual(gate.delivery_policy, 'v1')

        # 1st check: fresh
        e1, t1, f1 = gate.on_public_pass(b'v1', 'hash_a')
        self.assertEqual(e1['delivery_index'], 1)
        self.assertEqual(f1, {'case1.in': b'1\n1\n'})
        # 2nd check (same hash): v1 cached note still says "cached result" and consumes slot 2.
        e2, t2, f2 = gate.on_public_pass(b'v1', 'hash_a')
        self.assertEqual(e2['delivery_index'], 2)
        self.assertIn('cached result', t2)
        self.assertEqual(f2, {})
        # 3rd check (same hash again): v1 delivers cached note again and consumes slot 3!
        e3, t3, _ = gate.on_public_pass(b'v1', 'hash_a')
        self.assertEqual(e3['delivery_index'], 3)
        self.assertIn('cached result', t3)
        # 4th check (new hash): v1 hits cap and is completely silent (no cap notice).
        e4, t4, f4 = gate.on_public_pass(b'v2', 'hash_b')
        self.assertTrue(e4['suppressed_by_cap'])
        self.assertFalse(e4['cap_notice'])
        self.assertEqual((t4, f4), ('', {}))
        self.assertFalse(gate.summary()['cap_notice_delivered'])

    def test_invalid_delivery_policy_and_runner_arm_wiring(self):
        from fg import runner_fg

        with self.assertRaises(ValueError):
            fv.FGate(make_bank(), mode='property', delivery_policy='v3')
        with self.assertRaises(ValueError):
            fv.FGate(make_bank(), mode='property', delivery_policy='v2', max_fresh_deliveries=-1)

        # Exact arm names in runner_fg.ARMS (F-stress has no v2).
        self.assertEqual(runner_fg.ARMS['F-property-v2'], ('property', None, False))
        self.assertEqual(runner_fg.ARMS['F-sham-v2'], ('sham', None, False))
        self.assertEqual(runner_fg.ARMS['F-oracle-v2'], ('oracle', None, False))
        self.assertNotIn('F-stress-v2', runner_fg.ARMS)

        with tempfile.TemporaryDirectory() as tmp:
            bank_path = Path(tmp) / 'sum.bank.json'
            write_json(bank_path, make_bank())
            for arm, expected_mode, expected_policy in [
                ('F-property', 'property', 'v1'),
                ('F-sham', 'sham', 'v1'),
                ('F-oracle', 'oracle', 'v1'),
                ('F-stress', 'stress', 'v1'),
                ('F-property-v2', 'property', 'v2'),
                ('F-sham-v2', 'sham', 'v2'),
                ('F-oracle-v2', 'oracle', 'v2'),
            ]:
                gate, ctrl, lb = runner_fg._build_hooks(
                    {'arm': arm, 'f': {'bank_path': str(bank_path), 'options': {}}},
                    Path(tmp), Path(tmp) / arm, STATEMENT, 'plan', 'lcb-atcoder-sum_fixture',
                )
                self.assertIsNone(ctrl)
                self.assertIsNone(lb)
                self.assertEqual(gate.mode, expected_mode)
                self.assertEqual(gate.delivery_policy, expected_policy)

            # Conflicting delivery_policy option on a v2 arm is rejected.
            with self.assertRaises(ValueError):
                runner_fg._build_hooks(
                    {'arm': 'F-property-v2', 'f': {'bank_path': str(bank_path), 'options': {'delivery_policy': 'v1'}}},
                    Path(tmp), Path(tmp) / 'bad', STATEMENT, 'plan', 'lcb-atcoder-sum_fixture',
                )


class OfflineEvaluationHarnessTests(unittest.TestCase):
    def test_gpu_lock_blocks_real_docker_offline_run_and_mock_run_produces_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            banks_dir = root / 'banks'
            bundles_dir = root / 'bundles'
            final_dir = root / 'final-main'
            eval_dir = final_dir / 'eval'
            out_dir = root / 'out'
            lock_file = root / 'GPU_BATCH_ACTIVE'
            lock_file.write_text('active', encoding='utf-8')

            tid = 'lcb-atcoder-sum_fixture'
            write_json(banks_dir / f'{tid}.bank.json', make_bank())
            write_json(bundles_dir / tid / 'task.json', {'task_id': tid, 'statement': STATEMENT})

            # Create 1 PPHF run (banked) and 1 hidden_pass run (banked) + 1 bankless PPHF run.
            def make_run(dir_name, task_id, src_bytes, hidden_status, passed, verdicts):
                rdir = final_dir / dir_name
                rdir.mkdir(parents=True, exist_ok=True)
                (rdir / 'submission.py').write_bytes(src_bytes)
                sha = sha256_bytes(src_bytes)
                rid = f'final-main-{dir_name}-aaaa'
                write_json(rdir / 'result.json', {
                    'run_id': rid, 'task_id': task_id, 'seed': 2108, 'submission_sha256': sha,
                })
                (rdir / 'attempts.jsonl').write_text(
                    json.dumps({'source_sha256': sha, 'result': {'status': 'pass', 'time_limit_s': 6.0}}) + '\n',
                    encoding='utf-8',
                )
                write_json(eval_dir / f'{rid}.json', {
                    'status': hidden_status, 'passed': passed, 'total': 40, 'verdict_counts': verdicts,
                })

            bad_src = b'print(-1)\n'
            good_src = b'print(sum)\n'
            make_run(f'{tid}-C-s2108', tid, bad_src, 'candidate_failure', 30, {'AC': 30, 'WA': 10})
            make_run(f'{tid}-C-s2109', tid, good_src, 'pass', 40, {'AC': 40})
            make_run('lcb-atcoder-nobank-C-s2108', 'lcb-atcoder-nobank', bad_src, 'candidate_failure', 38, {'AC': 38, 'WA': 2})

            # Real-docker path (docker_runner=None) must refuse while GPU_BATCH_ACTIVE exists.
            with self.assertRaisesRegex(RuntimeError, 'GPU_BATCH_ACTIVE'):
                fo.run_offline_evaluation(
                    banks_dir=banks_dir, bundles_dir=bundles_dir, final_main_dir=final_dir,
                    out_dir=out_dir, docker_runner=None, gpu_lock_path=lock_file, verbose=False,
                )

            # Fake runner exercises both old D2GateChecker and fixed FGate cleanly.
            def dual_fake_runner(script, payload, *, timeout):
                op = payload['operation']
                if op == 'candidate':
                    src = base64.b64decode(payload['source_b64'])
                    is_bad = (src == bad_src)
                    out_map = {'1\n1\n': '-1\n' if is_bad else '1\n', '2\n1 2\n': '3\n',
                               '2\n2 1\n': '3\n', '3\n4 5 6\n': '15\n', '2\n9 9\n': '18\n'}
                    return [{
                        'status': 'ok', 'returncode': 0, 'elapsed_s': 0.02,
                        'output': out_map.get(c['input'], '100\n'), 'stderr': '', 'output_overflow': False,
                    } for c in payload['cases']]
                if op == 'properties':
                    return [
                        {'status': 'ok', 'value': [['POST-1', 'negative']]} if c['output'].strip() == '-1'
                        else {'status': 'ok', 'value': []}
                        for c in payload['cases']
                    ]
                if op == 'stress':
                    return {
                        'generator_status': 'ok', 'generated': 1, 'accepted': 1,
                        'dropped_too_large': 0, 'dropped_invalid': 0,
                        'cases': [{
                            'index': 0, 'bytes': 204, 'sha256': 's0', 'preview': '100\n1 1...',
                            'truncated': False, 'status': 'ok', 'returncode': 0, 'elapsed_s': 0.1,
                            'output_bytes': 4, 'output_preview': '100\n', 'stderr': '',
                            'post_outcome': {'status': 'ok', 'value': []}, 'input_b64': None,
                        }],
                    }
                raise AssertionError(op)

            report = fo.run_offline_evaluation(
                banks_dir=banks_dir, bundles_dir=bundles_dir, final_main_dir=final_dir,
                out_dir=out_dir, docker_runner=dual_fake_runner, gpu_lock_path=lock_file, verbose=False,
            )
            self.assertEqual(report['census']['all_c_pphf'], 2)
            self.assertEqual(report['census']['banked_pphf'], 1)
            self.assertEqual(report['census']['bankless_pphf'], 1)
            self.assertEqual(report['census']['banked_hidden_pass'], 1)
            self.assertEqual(report['summary']['fixed_gate']['property']['pphf']['fired'], 1)
            self.assertEqual(report['summary']['fixed_gate']['property']['hidden_pass']['fired'], 0)
            self.assertEqual(report['summary']['fixed_gate']['stress']['pphf']['fired'], 0)
            self.assertTrue(report['summary']['sham_parity']['exact_match'])
            self.assertTrue((out_dir / 'report.md').is_file())
            self.assertTrue((out_dir / 'offline_results.json').is_file())
            self.assertTrue((out_dir / 'delivered_notes' / f'{tid}-C-s2108.property.txt').is_file())


class LeanPromptParserTests(unittest.TestCase):
    def test_parse_lean_bundle_injects_reference_stub_and_validates_ast(self):
        five_fn_code = MODULE.split('def reference_small')[0].strip()
        raw = f'## Contract\n{CONTRACT}\n\n## Verification Module\n```python\n{five_fn_code}\n```\n'
        contract, code = fl.parse_lean_bundle_response(raw)
        self.assertEqual(contract, CONTRACT)
        self.assertIn('def reference_small', code)
        self.assertIn('return None', code)
        d2._check_module(code)

        # Unsafe import still rejected.
        bad = f'## Contract\n{CONTRACT}\n\n## Verification Module\n```python\nimport os\n{five_fn_code}\n```\n'
        with self.assertRaisesRegex(ValueError, 'Unsafe import'):
            fl.parse_lean_bundle_response(bad)


@unittest.skipUnless(_docker_available(), f'Docker or image {d2._IMAGE} unavailable')
class DockerIntegrationTests(unittest.TestCase):
    def test_end_to_end_large_stress_re_stderr_and_postcondition_in_real_docker(self):
        # Bank with a >8 MB in-sandbox stress input (~9.0 MB, like abc375_c) and old stress_enabled=False.
        large_module = dedent('''\
            def validate_input(inp: str) -> bool:
                parts = inp.split()
                if len(parts) != 2:
                    return False
                try:
                    n = int(parts[0])
                except ValueError:
                    return False
                return 1 <= n <= 10_000_000 and len(parts[1]) == n

            def gen_small(seed: int, n: int) -> list[str]:
                return ['3\\nabc\\n', '1\\nz\\n'][:n]

            def gen_stress(seed: int) -> list[str]:
                n = 9_100_000
                return [f'{n}\\n' + ('a' * n) + '\\n']

            def check_postconditions(inp: str, out: str) -> list[tuple[str, str]]:
                n = int(inp.split()[0])
                seen = bytearray(min(n + 1, 16))
                seen[0] = 1
                try:
                    val = int(out.strip())
                except ValueError:
                    return [('POST-1', 'Output must be an integer')]
                if val != n:
                    return [('POST-1', f'Expected length {n}, got {val}')]
                return []

            def metamorphic_pairs(seed: int, n: int) -> list[tuple[str, str, str, str]]:
                return []

            def reference_small(inp: str) -> str | None:
                return None
        ''')
        bank = make_bank(
            task_id='docker-e2e-large',
            contract_md='- **POST-1** Output the exact length of the input string.',
            module_code=large_module,
            small_pools=[[{'input': '3\nabc\n', 'ref_output': None}, {'input': '1\nz\n', 'ref_output': None}]],
            metamorphic_pairs=[],
            stress_enabled=False,
            stress_inputs=[],
            compilation_stats={'stress': {'seed': 909, 'generated': 0, 'accepted': 0, 'generator_status': 'error'}},
        )

        # 1. Passing candidate handles the 9.1 MB in-sandbox stress input cleanly!
        good_src = b'import sys\nparts = sys.stdin.read().split()\nprint(len(parts[1]))\n'
        gate_ok = fv.FGate(bank, mode='property', judge_time_limit_s=6.0)
        e_ok, t_ok, f_ok = gate_ok.on_public_pass(good_src, sha256_bytes(good_src))
        self.assertTrue(e_ok['passed'], e_ok)
        self.assertFalse(e_ok['fired'])
        self.assertEqual(e_ok['counts']['stress_ran'], 1)
        self.assertEqual(t_ok, '')
        self.assertEqual(f_ok, {})

        # 2. Candidate that crashes ONLY on >8 MB stress input -> Fix 2 + Fix 3 verified together!
        re_stress_src = dedent('''\
            import sys
            parts = sys.stdin.read().split()
            if len(parts[1]) > 8_000_000:
                raise ValueError("too huge for naive buffer")
            print(len(parts[1]))
        ''').encode()
        gate_re = fv.FGate(bank, mode='property', judge_time_limit_s=6.0)
        e_re, t_re, f_re = gate_re.on_public_pass(re_stress_src, sha256_bytes(re_stress_src))
        self.assertTrue(e_re['fired'], e_re)
        self.assertEqual(e_re['reason'], 'RE')
        self.assertEqual(e_re['first_failure']['suite'], 'stress')
        self.assertGreater(e_re['first_failure']['input_bytes'], 9_000_000)
        self.assertEqual(e_re['first_failure']['returncode'], 1)
        self.assertIn('ValueError: too huge for naive buffer', t_re)
        self.assertIn('case1.in', f_re)
        self.assertGreater(len(f_re['case1.in']), 9_000_000)
        self.assertLess(len(json.dumps(e_re)), 20_000)

        # 3. Candidate violating POST-1 on small input -> Fix 4 quoted POST text + repro file!
        bad_post_src = b'import sys\nparts = sys.stdin.read().split()\nprint(len(parts[1]) + 1)\n'
        gate_post = fv.FGate(bank, mode='property', judge_time_limit_s=6.0)
        e_p, t_p, f_p = gate_post.on_public_pass(bad_post_src, sha256_bytes(bad_post_src))
        self.assertTrue(e_p['fired'], e_p)
        self.assertEqual(e_p['reason'], 'postcondition')
        self.assertIn('Output the exact length of the input string.', t_p)
        self.assertEqual(f_p, {'case1.in': b'1\nz\n'})


class LegacyDispatcherParityTests(unittest.TestCase):
    """Verify frozen overnight F arms use the exact c8361f5 per-case dispatchers by default."""

    _C8361F5_PROPERTIES_DISPATCHER_SHA256 = '96c22a0ac53602c47f68ea9997717b8f557777d5e5b1eff12dd698725530c987'
    _C8361F5_VALIDATE_DISPATCHER_SHA256 = '90ab81d422d82db8e2eace26bb3a2ec11403d09bb03b638dcf2b14c54ef5302c'

    def test_legacy_dispatchers_match_c8361f5_byte_for_byte(self):
        self.assertEqual(sha256_text(fv._F_PROPERTIES_DISPATCHER), self._C8361F5_PROPERTIES_DISPATCHER_SHA256)
        self.assertEqual(sha256_text(fv._F_VALIDATE_DISPATCHER), self._C8361F5_VALIDATE_DISPATCHER_SHA256)
        self.assertNotEqual(fv._F_PROPERTIES_DISPATCHER, fv._F_PROPERTIES_BATCH_DISPATCHER)
        self.assertNotEqual(fv._F_VALIDATE_DISPATCHER, fv._F_VALIDATE_BATCH_DISPATCHER)

        # When git history is present, also directly compare against c8361f5:fg/f_verify.py.
        repo_root = Path(__file__).resolve().parent.parent
        proc = subprocess.run(
            ['git', 'show', 'c8361f5:fg/f_verify.py'],
            cwd=repo_root, capture_output=True, text=True, encoding='utf-8',
        )
        if proc.returncode == 0:
            ns = {}
            exec(compile(proc.stdout, 'c8361f5:fg/f_verify.py', 'exec'), ns)
            self.assertEqual(fv._F_PROPERTIES_DISPATCHER, ns['_F_PROPERTIES_DISPATCHER'])
            self.assertEqual(fv._F_VALIDATE_DISPATCHER, ns['_F_VALIDATE_DISPATCHER'])

    def test_default_fgate_uses_legacy_dispatcher_and_batched_is_opt_in(self):
        long_inp = '20\n' + ' '.join(['1'] * 20) + '\n'
        bank = make_bank(
            small_pools=[[{'input': long_inp, 'ref_output': '20\n'}]],
            metamorphic_pairs=[],
            stress_enabled=False,
            stress_inputs=[],
        )
        seen_scripts: list[tuple[str, str]] = []

        def recording_runner(script, payload, *, timeout=30.0):
            op = payload.get('operation')
            seen_scripts.append((op, script))
            if op == 'candidate':
                return [{'status': 'ok', 'output': '999\n', 'returncode': 0, 'stderr': '', 'elapsed_s': 0.01}
                        for _ in payload['cases']]
            if op == 'properties':
                return [{'status': 'ok', 'value': [['POST-1', 'bad']]} for _ in payload['cases']]
            if op == 'validate_batch':
                return [{'valid': True, 'ref_output': None} for _ in payload['inputs']]
            raise AssertionError(f'unexpected op {op}')

        # Default (frozen F arms): use_batched_worker=False -> exact c8361f5 legacy dispatchers.
        gate_legacy = fv.FGate(bank, mode='property', use_in_sandbox_stress=False, docker_runner=recording_runner)
        gate_legacy.on_public_pass(b'print(999)\n', sha256_bytes(b'print(999)\n'))
        prop_scripts = [s for op, s in seen_scripts if op == 'properties']
        val_scripts = [s for op, s in seen_scripts if op == 'validate_batch']
        self.assertTrue(prop_scripts)
        self.assertTrue(val_scripts)
        for s in prop_scripts:
            self.assertEqual(s, fv._F_PROPERTIES_DISPATCHER)
        for s in val_scripts:
            self.assertEqual(s, fv._F_VALIDATE_DISPATCHER)

        # Opt-in (F2 arms): use_batched_worker=True -> batched dispatchers.
        seen_scripts.clear()
        gate_batch = fv.FGate(
            bank, mode='property', use_in_sandbox_stress=False,
            use_batched_worker=True, docker_runner=recording_runner,
        )
        gate_batch.on_public_pass(b'print(999)\n', sha256_bytes(b'print(999)\n'))
        prop_scripts_b = [s for op, s in seen_scripts if op == 'properties']
        val_scripts_b = [s for op, s in seen_scripts if op == 'validate_batch']
        self.assertTrue(prop_scripts_b)
        self.assertTrue(val_scripts_b)
        for s in prop_scripts_b:
            self.assertEqual(s, fv._F_PROPERTIES_BATCH_DISPATCHER)
        for s in val_scripts_b:
            self.assertEqual(s, fv._F_VALIDATE_BATCH_DISPATCHER)


if __name__ == '__main__':
    unittest.main()
