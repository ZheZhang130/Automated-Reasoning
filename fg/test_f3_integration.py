"""End-to-end F3 runner tests with the SCRIPTED test coder (real frozen runtime, Docker sandbox, judge-public).

NO GPU and NO paid API: the review provider is ``fixed`` and the bank is compiled from the FG1 statement-only
``D2_BUNDLE_V1`` bundle under the F3 admission rules (allowed here ONLY via the labelled ``allowed_spec_sources``
test switch; frozen F3 runs accept F3-spec-v1 banks only).  Skipped unless ``FG_INTEGRATION=1``; refuses to run
while a GPU batch holds ``ops-logs/GPU_BATCH_ACTIVE``.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from guided_agent.common import sha256_bytes

from fg.test_f3 import KEEP_TEXT

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg3-study')
OVERNIGHT = Path(r'E:\CSC2108Local\fg-study')
TASK = 'lcb-atcoder-abc397_b'

REPAIR_TEXT = """## Verdict
REPAIR
## Diagnosis
On a mismatch the program inserts the expected letter AND then re-checks the same character (L013-L019), so
"oo" style runs are double counted (high confidence).
## Defect class
IMPLEMENTATION
## Decision
RETAIN
## Plan to implement now
1. (FIX) DELETE L017-L019: after one insertion the current character always matches the new expected letter.
2. Keep the final check that adds one insertion when the string ends expecting 'o'.
## Check
Input "oo" needs 3 insertions (ioio). O(N).
"""


def fence(cmd: str) -> str:
    return f'```mswea_bash_command\n{cmd}\n```'


def write_sol(src: str) -> str:
    return fence(f"cat > /workspace/solution.py <<'PY'\n{src.rstrip()}\nPY")


@unittest.skipUnless(os.environ.get('FG_INTEGRATION') == '1', 'set FG_INTEGRATION=1 (Docker + study root)')
class F3RunnerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (STUDY / 'ops-logs' / 'GPU_BATCH_ACTIVE').exists():
            raise unittest.SkipTest('GPU_BATCH_ACTIVE present; skipping Docker integration test')
        from fg import f3_specs
        cand = OVERNIGHT / 'runs' / 'census' / 'census-abc397_b-C-s2109' / 'submission.py'
        legacy = OVERNIGHT / 'banks' / 'd2-api-bundles' / f'{TASK}.bundle.json'
        if not cand.exists() or not legacy.exists():
            raise unittest.SkipTest('requires read-only FG1 candidate and D2 bundle')
        cls.buggy = cand.read_text(encoding='utf-8')
        # Clean O(N) solution used only inside this harness to show a silent recheck (never in any prompt/bank).
        cls.fixed = ('s = input().strip()\nans = 0\nneed = "i"\nfor ch in s:\n    if ch == need:\n'
                     '        need = "o" if need == "i" else "i"\n    else:\n        ans += 1\n'
                     'if need == "o":\n    ans += 1\nprint(ans)\n')
        cls.root = Path(tempfile.mkdtemp(prefix='fg3-f3-int-', dir=STUDY / 'runs'))
        cls.spec_dir = cls.root / 'specs'
        task = json.loads((STUDY / 'bundles' / TASK / 'task.json').read_text(encoding='utf-8'))
        public = json.loads((STUDY / 'bundles' / TASK / 'public_tests.json').read_text(encoding='utf-8'))
        bundle = f3_specs.bundle_from_legacy(json.loads(legacy.read_text(encoding='utf-8')), task_id=TASK,
                                             statement=task['statement'])
        bank = f3_specs.compile_f3_bank(bundle, public)
        (cls.spec_dir / 'banks').mkdir(parents=True)
        (cls.spec_dir / 'banks' / f'{TASK}.f3.bank.json').write_text(json.dumps(bank), encoding='utf-8')
        cls.plan = str(STUDY / 'guidance' / 'final-plans' / f'{TASK}.plan-v1.api.json')

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'root') and cls.root.exists():
            shutil.rmtree(cls.root, ignore_errors=True)

    def _spec(self, arm, responses, review_text):
        rid = f'int-{arm}-{len(list(self.root.iterdir()))}'
        return {'run_id': rid, 'task_id': TASK, 'arm': arm, 'seed': 2109, 'study': str(STUDY), 'plan': self.plan,
                'output': str(self.root / rid), 'coder': {'provider': 'scripted', 'responses': responses},
                'f3': {'spec_dir': str(self.spec_dir), 'lazy_author': False,
                       'allowed_spec_sources': ['D2_BUNDLE_V1'],  # labelled test-only switch
                       'provider': {'provider': 'fixed', 'text': review_text}}}

    def test_verify_repair_recheck_silent(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self._spec('F3-verify', [
            write_sol(self.buggy), fence('python -I /public/check.py'), fence('cat /workspace/.verify/f3_witness.in'),
            write_sol(self.fixed), fence('python -I /public/check.py'),
            fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')], REPAIR_TEXT))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        f3 = rec['f3']
        self.assertIn(f3['gate_label'], ('VERIFIED_PROPERTY_VIOLATION', 'BOUNDED_ORACLE_MISMATCH'))
        self.assertTrue(f3['delivered'])
        self.assertEqual(f3['verdict'], 'REPAIR')
        self.assertEqual(f3['rechecks'][-1]['label'], 'PASS')
        self.assertFalse(f3['rollback']['rolled_back'])
        self.assertEqual(rec['guidance']['kind'], 'f3:F3-verify')
        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        users = [m['content'] for m in traj['messages'] if m['role'] == 'user']
        self.assertEqual(sum(c.startswith('[Verification review #1') for c in users), 1)

    def test_keep_leaves_candidate_untouched(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self._spec('F3-verify', [
            write_sol(self.buggy), fence('python -I /public/check.py'),
            fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')], KEEP_TEXT))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertTrue(rec['f3']['abstained'])
        self.assertFalse(rec['f3']['delivered'])
        self.assertEqual(rec['exit_status'], 'submitted')

    def test_rollback_to_preserved_candidate(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self._spec('F3-verify', [
            write_sol(self.buggy), fence('python -I /public/check.py'), write_sol('print(1/0)'),
            fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')], REPAIR_TEXT))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        rb = rec['f3']['rollback']
        self.assertTrue(rb['rolled_back'], rb)
        self.assertTrue(rb['judged_after_run'])
        self.assertEqual(rec['submission_sha256'], sha256_bytes(self.buggy.rstrip().encode() + b'\n'))


if __name__ == '__main__':
    unittest.main()
