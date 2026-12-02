"""End-to-end runner tests with the SCRIPTED test coder (real frozen loop, sandbox and judge-public; no GPU, no API).

Skipped unless FG_INTEGRATION=1 (needs Docker, the fg-study root and the project Ollama for frozen verification).
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
OFFICIAL = Path(r'E:\CSC2108Local\final-study\runs\final-main')
TASK = 'lcb-atcoder-abc387_a'


def fence(cmd):
    return f'```mswea_bash_command\n{cmd}\n```'


def write(src):
    return fence(f"cat > /workspace/solution.py <<'PY'\n{src.rstrip()}\nPY")


@unittest.skipUnless(os.environ.get('FG_INTEGRATION') == '1', 'set FG_INTEGRATION=1 (Docker + study root)')
class RunnerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        good_dir = next(OFFICIAL.glob(f'*{TASK}-C-s2108'))
        cls.good = (good_dir / 'submission.py').read_text(encoding='utf-8')
        cls.bad = 'print(0)\n'
        cls.plan = str(STUDY / 'guidance' / 'final-plans' / f'{TASK}.plan-v1.api.json')
        cls.root = Path(tempfile.mkdtemp(prefix='fg-int-', dir=STUDY / 'runs'))

    def spec(self, arm, responses, **extra):
        rid = f'int-{arm}-{len(list(self.root.iterdir()))}'
        return {'run_id': rid, 'task_id': TASK, 'arm': arm, 'seed': 2108, 'study': str(STUDY), 'plan': self.plan,
                'output': str(self.root / rid), 'coder': {'provider': 'scripted', 'responses': responses}} | extra

    def test_c_arm_pass_and_submit(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self.spec('C', [write(self.good), fence('python -I /public/check.py'),
                                          fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')]))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        self.assertEqual(rec['public_trace'][0]['status'], 'pass')
        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        first_user = next(m for m in traj['messages'] if m['role'] == 'user')['content']
        self.assertIn('## Implementation plan from a stronger model', first_user)

    def test_g_replan_delivery_in_session(self):
        from fg.runner_fg import run_attempt
        from fg.test_g_and_ledger import GOOD_REPLAN
        rec = run_attempt(self.spec('G-replan', [write(self.bad), fence('python -I /public/check.py'),
                                                 write(self.good), fence('python -I /public/check.py'),
                                                 fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')],
                                    g={'provider': {'provider': 'fixed', 'text': GOOD_REPLAN}}))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        g = rec['g']
        self.assertTrue(g['trigger_observed'] and g['delivered'], g)
        self.assertEqual(g['decision'], 'RETAIN')
        self.assertEqual(g['trigger_action'], 2)
        self.assertTrue(g['candidate_changed_after'] and g['public_pass_after'])
        self.assertEqual(rec['exit_status'], 'submitted')
        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        contents = [m['content'] for m in traj['messages'] if m['role'] == 'user']
        idx = next(i for i, c in enumerate(contents) if c.startswith('[Plan review after the failed test]'))
        self.assertIn('PUBLIC TESTS: 0/', contents[idx - 1])  # delivered right after the failing observation

    def test_g_sham_and_provider_failure(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self.spec('G-sham', [write(self.bad), fence('python -I /public/check.py'),
                                               write(self.good), fence('python -I /public/check.py'),
                                               fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')]))
        self.assertTrue(rec['g']['delivered'])
        rec2 = run_attempt(self.spec('G-diagnosis', [write(self.bad), fence('python -I /public/check.py'),
                                                     write(self.good), fence('python -I /public/check.py'),
                                                     fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')],
                                     g={'provider': {'provider': 'fixed', 'error': ['timeout', 'x']}}))
        self.assertFalse(rec2['g']['delivered'])
        self.assertEqual(rec2['g']['error_category'], 'timeout')
        self.assertEqual(rec2['exit_status'], 'submitted')


if __name__ == '__main__':
    unittest.main()
