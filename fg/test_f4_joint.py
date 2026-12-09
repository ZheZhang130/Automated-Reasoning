"""Mocked unit tests for FG4 joint plan+spec authoring and offline evaluation (no Docker, no network, no API)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from guided_agent.common import sha256_bytes, sha256_text, write_json

from fg import f3_specs
from fg import f4_joint as fj
from fg import ledger_fg
from fg.test_f3 import CORRECT_SOLUTION, GOOD_MODULE, PUBLIC, STATEMENT, WRONG_SOLUTION, fake_runner

GOOD_PLAN = """## Observations
1. An integer with exactly 9 divisors is either p^8 or p^2 * q^2 for distinct primes p < q.
2. Since N <= 4*10^12, every relevant prime satisfies p <= sqrt(N) <= 2*10^6.

## Solution sketch
1. "An integer with exactly 9 divisors is either p^8 or p^2 * q^2 for distinct primes p < q."
   Sieve all primes up to floor(sqrt(N)). Count primes p with p^8 <= N.
2. "Since N <= 4*10^12, every relevant prime satisfies p <= sqrt(N) <= 2*10^6."
   Use two pointers over the prime list to count pairs p < q with p * q <= floor(sqrt(N)).
   Edge cases: N < 36 returns 0. Time O(sqrt(N) log log sqrt(N)), space O(sqrt(N)).
"""

GOOD_JOINT_RESPONSE = (
    GOOD_PLAN
    + '\n## Properties\n'
    + 'POST-1: Output is a single non-negative integer.\n'
    + 'POST-2: Count is at most N.\n'
    + 'POST-3: Small N hand-computed literal (bad, quarantined against reference_small).\n\n'
    + '## Module\n```python\n'
    + GOOD_MODULE
    + '```\n'
)


class FakeTransport:
    def __init__(self, responses: list[str | Exception]):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def __call__(self, body, timeout):
        self.calls.append(body)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return (
            {
                'model': 'gpt-6.2-sol',
                'choices': [{'message': {'content': item}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 900, 'completion_tokens': 1200, 'total_tokens': 2100},
            },
            f'req_fake_{len(self.calls)}',
            200,
        )


class TestF4Joint(unittest.TestCase):
    def test_parse_good_joint_response(self):
        plan, props, mod = fj.parse_f4_joint_response(GOOD_JOINT_RESPONSE)
        self.assertIn('## Observations', plan)
        self.assertIn('## Solution sketch', plan)
        self.assertNotIn('## Properties', plan)
        self.assertIn('POST-1', f3_specs.parse_properties(props))
        self.assertIn('def gen_stress', mod)  # stub injected by normalize_module

    def test_parse_rejects_bad_order_or_missing_sections(self):
        with self.assertRaises(ValueError):
            fj.parse_f4_joint_response('## Properties\nPOST-1: ok\n## Module\n```python\n' + GOOD_MODULE + '```\n')
        swapped = (
            '## Solution sketch\n1. step\n## Observations\n1. obs\n'
            '## Properties\nPOST-1: ok\n## Module\n```python\n' + GOOD_MODULE + '```\n'
        )
        with self.assertRaises(ValueError):
            fj.parse_f4_joint_response(swapped)

    def test_parse_rejects_code_block_in_plan(self):
        bad_plan = GOOD_PLAN + '\n```python\nprint(1)\n```\n'
        resp = bad_plan + '\n## Properties\nPOST-1: ok\n## Module\n```python\n' + GOOD_MODULE + '```\n'
        with self.assertRaises(ValueError):
            fj.parse_f4_joint_response(resp)

    def test_bundle_verify_and_compile_unchanged_f3_bank(self):
        with tempfile.TemporaryDirectory() as td:
            res = fj.author_f4_joint(
                statement=STATEMENT,
                task_id='lcb-atcoder-toy_a',
                out_dir=Path(td) / 'bundles',
                fixed_response=GOOD_JOINT_RESPONSE,
            )
            self.assertEqual(res['status'], 'ok')
            self.assertEqual(res['schema'], f3_specs.SCHEMA_BUNDLE_F3)
            self.assertEqual(res['source_prompt_id'], fj.F4_JOINT_PROMPT_ID)
            self.assertEqual(res['prompt_sha256'], fj.JOINT_PROMPT_SHA256[fj.F4_JOINT_PROMPT_ID])
            self.assertEqual(res['messages_sha256'], fj.joint_messages_sha256(STATEMENT))
            self.assertTrue((Path(td) / 'bundles' / 'lcb-atcoder-toy_a.f4joint.plan.json').exists())

            verified = fj.verify_joint_bundle(res, task_id='lcb-atcoder-toy_a', statement=STATEMENT)
            self.assertEqual(verified['plan_sha256'], sha256_text(res['plan_text']))

            # Tamper checks fail closed.
            tampered = dict(res, plan_text=res['plan_text'] + 'extra\n')
            with self.assertRaises(ValueError):
                fj.verify_joint_bundle(tampered, task_id='lcb-atcoder-toy_a', statement=STATEMENT)
            tampered_msg = dict(res, messages_sha256='0' * 64)
            with self.assertRaises(ValueError):
                fj.verify_joint_bundle(tampered_msg, task_id='lcb-atcoder-toy_a', statement=STATEMENT)

            # compile_f3_bank admits the joint bundle unchanged (and quarantines bad POST-3 against reference_small).
            bank = f3_specs.compile_f3_bank(res, PUBLIC, docker_runner=fake_runner)
            self.assertTrue(bank['usable'])
            self.assertEqual(bank['source_prompt_id'], fj.F4_JOINT_PROMPT_ID)
            self.assertEqual(bank['reference_status'], 'admitted')
            self.assertEqual(sorted(bank['admitted_properties']), ['POST-1', 'POST-2'])
            self.assertEqual([q['id'] for q in bank['quarantined_properties']], ['POST-3'])

    def test_safety_rails_budget_marker_forbidden_path_and_cap(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = ledger_fg.init_ledger(root / 'ledger.json', max_requests=20, max_usd=5.0)
            marker = root / 'BUDGET_APPROVED'

            # 1. Missing BUDGET_APPROVED must refuse.
            with self.assertRaises(SystemExit) as cm:
                fj.author_batch(
                    ['toy_a'], out_root=root / 'joint', budget_marker=marker,
                    ledger_path=ledger, allow_noncanonical=True,
                    transport=FakeTransport([GOOD_JOINT_RESPONSE]),
                    meta_loader=lambda tid: (STATEMENT, PUBLIC),
                )
            self.assertIn('BUDGET_APPROVED', str(cm.exception))

            marker.write_text('approved\n', encoding='utf-8')

            # 2. Cap > 12 must refuse.
            with self.assertRaises(SystemExit):
                fj.author_batch(
                    ['toy_a'], out_root=root / 'joint', budget_marker=marker, cap=13,
                    ledger_path=ledger, allow_noncanonical=True,
                    transport=FakeTransport([GOOD_JOINT_RESPONSE]),
                    meta_loader=lambda tid: (STATEMENT, PUBLIC),
                )

            # 3. Writing into f3/specs must refuse.
            with self.assertRaises(ValueError):
                fj.author_batch(
                    ['toy_a'], out_root=fj.FORBIDDEN_F3_SPECS / 'sub', budget_marker=marker,
                    ledger_path=ledger, allow_noncanonical=True,
                    transport=FakeTransport([GOOD_JOINT_RESPONSE]),
                    meta_loader=lambda tid: (STATEMENT, PUBLIC),
                )

            # 4. Failures count toward cap (cap=2: 1 rejected + 1 ok => 3rd task refused).
            transport = FakeTransport(['not valid response', GOOD_JOINT_RESPONSE, GOOD_JOINT_RESPONSE])
            with self.assertRaises(SystemExit) as cm_cap:
                fj.author_batch(
                    ['toy_1', 'toy_2', 'toy_3'], out_root=root / 'joint', budget_marker=marker, cap=2,
                    ledger_path=ledger, allow_noncanonical=True, transport=transport,
                    meta_loader=lambda tid: (STATEMENT, PUBLIC), log=lambda *_: None,
                )
            self.assertIn('cap reached (2/2)', str(cm_cap.exception))
            self.assertEqual(len(transport.calls), 2)
            self.assertEqual(transport.calls[0]['reasoning_effort'], 'low')
            counter = json.loads((root / 'joint' / 'joint_author_calls.json').read_text(encoding='utf-8'))
            self.assertEqual(counter['calls'], 2)
            self.assertTrue((root / 'joint' / 'bundles' / 'lcb-atcoder-toy_1.f4joint.fail1.json').exists())
            self.assertTrue((root / 'joint' / 'bundles' / 'lcb-atcoder-toy_2.f4joint.bundle.json').exists())
            self.assertFalse((root / 'joint' / 'bundles' / 'lcb-atcoder-toy_3.f4joint.bundle.json').exists())

            # Ledger recorded both paid calls.
            led_data = json.loads(ledger.read_text(encoding='utf-8'))
            self.assertEqual(len(led_data['requests']), 2)
            self.assertEqual(led_data['requests'][0]['kind'], 'f4-joint')
            self.assertEqual(led_data['requests'][0]['prompt_id'], fj.F4_JOINT_PROMPT_ID)

    def test_evaluate_joint_offline_detects_pphf_with_zero_fa(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            joint_root = root / 'joint'
            fj.author_f4_joint(
                statement=STATEMENT,
                task_id='lcb-atcoder-toy_a',
                out_dir=joint_root / 'bundles',
                fixed_response=GOOD_JOINT_RESPONSE,
            )
            good_sub = root / 'good.py'
            good_sub.write_bytes(CORRECT_SOLUTION)
            bad_sub = root / 'bad.py'
            bad_sub.write_bytes(WRONG_SOLUTION)
            cands = [
                {
                    'task_id': 'lcb-atcoder-toy_a', 'sha256': sha256_bytes(CORRECT_SOLUTION),
                    'path': str(good_sub), 'arm': 'C', 'study': 'fg3', 'run_id': 'r1',
                    'hidden_pass': True, 'hidden_passed': 40, 'hidden_total': 40, 'sources': ['fg3:r1'],
                },
                {
                    'task_id': 'lcb-atcoder-toy_a', 'sha256': sha256_bytes(WRONG_SOLUTION),
                    'path': str(bad_sub), 'arm': 'C', 'study': 'fg3', 'run_id': 'r2',
                    'hidden_pass': False, 'hidden_passed': 20, 'hidden_total': 40, 'sources': ['fg3:r2'],
                },
            ]
            res = fj.evaluate_joint(
                ['toy_a'],
                out_root=joint_root,
                docker_runner=fake_runner,
                meta_loader=lambda tid: (STATEMENT, PUBLIC),
                candidates_override=cands,
                log=lambda *_: None,
            )
            s = res['summary'][fj.F4_JOINT_PROMPT_ID]
            self.assertEqual(s['compiled'], 1)
            self.assertEqual(s['usable'], 1)
            self.assertEqual(s['reference_admitted'], 1)
            self.assertEqual(s['properties_admitted'], 2)
            self.assertEqual(s['properties_quarantined'], 1)
            self.assertEqual(s['safe_states'], 1)
            self.assertEqual(s['false_alarms'], 0)
            self.assertEqual(s['pphf_states'], 1)
            self.assertEqual(s['detected'], 1)
            self.assertTrue((joint_root / 'offline' / 'f4_joint_offline.json').exists())
            self.assertTrue((joint_root / 'offline' / 'f4_joint_offline.md').exists())


if __name__ == '__main__':
    unittest.main()
