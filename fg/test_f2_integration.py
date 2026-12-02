"""End-to-end integration tests for Condition F2 with the SCRIPTED test coder.

Exercises the real frozen runtime, Docker sandbox, batched FGate, workspace `.verify`
file delivery, F2Controller plan augmentation delivery, and judge-public — NO GPU,
NO paid API calls.

Skipped unless ``FG_INTEGRATION=1`` is set (and refuses to run if GPU_BATCH_ACTIVE
is present in the study root).
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from fg.test_f2 import GOOD_F2_PLAN

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')
OVERNIGHT = Path(r'E:\CSC2108Local\fg-study')
TASK = 'lcb-atcoder-abc397_b'


def fence(cmd: str) -> str:
    return f'```mswea_bash_command\n{cmd}\n```'


def write_sol(src: str) -> str:
    return fence(f"cat > /workspace/solution.py <<'PY'\n{src.rstrip()}\nPY")


@unittest.skipUnless(os.environ.get('FG_INTEGRATION') == '1', 'set FG_INTEGRATION=1 (Docker + study root)')
class F2RunnerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (STUDY / 'ops-logs' / 'GPU_BATCH_ACTIVE').exists():
            raise unittest.SkipTest('GPU_BATCH_ACTIVE lock file present; skipping Docker integration test')
        cls.cand_path = OVERNIGHT / 'runs' / 'census' / 'census-abc397_b-C-s2109' / 'submission.py'
        cls.bank_path = OVERNIGHT / 'banks' / 'd2-api' / f'{TASK}.bank.json'
        if not cls.cand_path.exists() or not cls.bank_path.exists():
            raise unittest.SkipTest(f'Requires read-only overnight candidate {cls.cand_path} and bank {cls.bank_path}')
        cls.buggy = cls.cand_path.read_text(encoding='utf-8')
        # Standard clean O(N) passing solution for abc397_b (only used in this offline test harness
        # to verify re-verification passes silently after an edit — never shipped in any prompt/bank).
        cls.fixed = (
            's = input().strip()\n'
            'ans = 0\n'
            'need = "i"\n'
            'for ch in s:\n'
            '    if ch == need:\n'
            '        need = "o" if need == "i" else "i"\n'
            '    else:\n'
            '        ans += 1\n'
            'if need == "o":\n'
            '    ans += 1\n'
            'print(ans)\n'
        )
        cls.plan = str(STUDY / 'guidance' / 'final-plans' / f'{TASK}.plan-v1.api.json')
        cls.root = Path(tempfile.mkdtemp(prefix='fg2-f2-int-', dir=STUDY / 'runs'))

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'root') and cls.root.exists():
            shutil.rmtree(cls.root, ignore_errors=True)

    def _spec(self, arm: str, responses: list[str], f2_cfg: dict) -> dict:
        rid = f'int-{arm}-{len(list(self.root.iterdir()))}'
        return {
            'run_id': rid,
            'task_id': TASK,
            'arm': arm,
            'seed': 2109,
            'study': str(STUDY),
            'plan': self.plan,
            'output': str(self.root / rid),
            'f2': f2_cfg,
            'coder': {'provider': 'scripted', 'responses': responses},
        }

    def test_f2_replan_end_to_end_triggers_delivers_and_reverifies_silently(self):
        from fg.runner_fg import run_attempt

        spec = self._spec(
            'F2-replan',
            [
                write_sol(self.buggy),
                fence('python -I /public/check.py'),
                fence('ls /workspace/.verify'),
                write_sol(self.fixed),
                fence('python -I /public/check.py'),
                fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'),
            ],
            {
                'bank_path': str(self.bank_path),
                'include_metamorphic': False,
                'provider': {'provider': 'fixed', 'text': GOOD_F2_PLAN},
            },
        )
        rec = run_attempt(spec)
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        f2 = rec['f2']
        self.assertTrue(f2['triggered'])
        self.assertTrue(f2['delivered'])
        self.assertEqual(f2['augmentations_done'], 1)
        self.assertEqual(f2['prompt_id'], 'F2-replan-v2')
        self.assertEqual(f2['decision'], 'REVISE')
        self.assertEqual(f2['defect_class'], 'INCOMPLETE_GUIDANCE')
        self.assertGreater(rec['verification_seconds'], 0.0)
        # Two gate runs: first fired on buggy candidate, second passed silently on fixed candidate.
        self.assertEqual(len(f2['gate_runs']), 2)
        self.assertTrue(f2['gate_runs'][0]['fired'])
        self.assertFalse(f2['gate_runs'][1]['fired'])
        self.assertTrue(f2['gate_runs'][1]['passed'])

        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        users = [m['content'] for m in traj['messages'] if m['role'] == 'user']
        f2_msgs = [c for c in users if c.startswith('[Specification-grounded plan review')]
        self.assertEqual(len(f2_msgs), 1)
        self.assertIn('/workspace/.verify/case1.in', f2_msgs[0])
        ls_obs = next(c for c in users if 'case1.in' in c and 'PUBLIC TESTS' not in c and '[Specification-grounded' not in c)
        self.assertIn('case1.in', ls_obs)

    def test_f2_sham_delivers_without_files_or_frontier_call(self):
        from fg.runner_fg import run_attempt

        spec = self._spec(
            'F2-sham',
            [
                write_sol(self.buggy),
                fence('python -I /public/check.py'),
                fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'),
            ],
            {'bank_path': str(self.bank_path), 'include_metamorphic': False},
        )
        rec = run_attempt(spec)
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        f2 = rec['f2']
        self.assertTrue(f2['triggered'])
        self.assertTrue(f2['delivered'])
        self.assertFalse(f2['frontier_requested'])


if __name__ == '__main__':
    unittest.main()
