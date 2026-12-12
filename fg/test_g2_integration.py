"""End-to-end integration tests for G2, G2x, C2-refined, and C2-refined+G2-replan using the SCRIPTED test coder
(real frozen loop, Docker sandbox, and judge-public; zero GPU inference, zero paid API calls).

Skipped unless FG_INTEGRATION=1. Run only when E:\\CSC2108Local\\fg2-study\\ops-logs\\GPU_BATCH_ACTIVE does not exist.
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from guided_agent import guidance
from guided_agent.tasks import load_statement

from fg import c2_plans, ledger_fg
from fg.test_g2_and_c2 import GOOD_C2_PLAN, GOOD_G2_REPLAN, GOOD_G2_REVISE, make_fake_transport

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')
OFFICIAL = Path(r'E:\CSC2108Local\final-study\runs\final-main')
TASK = 'lcb-atcoder-abc387_a'


def fence(cmd):
    return f'```mswea_bash_command\n{cmd}\n```'


def write_sol(src):
    return fence(f"cat > /workspace/solution.py <<'PY'\n{src.rstrip()}\nPY")


@unittest.skipUnless(os.environ.get('FG_INTEGRATION') == '1', 'set FG_INTEGRATION=1 (Docker + study root)')
class G2C2IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        good_dir = next(OFFICIAL.glob(f'*{TASK}-C-s2108'))
        cls.good = (good_dir / 'submission.py').read_text(encoding='utf-8')
        cls.bad_wa = 'print(0)\n'
        cls.bad_re = 'print(1 // 0)\n'
        cls.plan = str(STUDY / 'guidance' / 'final-plans' / f'{TASK}.plan-v1.api.json')
        cls.root = Path(tempfile.mkdtemp(prefix='fg2-int-', dir=STUDY / 'runs'))

        # Author a local deterministic C2-refined artifact bound to real abc387_a statement + plan-v1 (fake transport)
        cls.statement = load_statement(STUDY, TASK)
        plan_v1_text = guidance.load_for_run(cls.plan, cls.statement)[0]['text']
        lp = cls.root / 'mock-ledger.json'
        ledger_fg.init_ledger(lp, max_requests=5, max_usd=5.0)
        transport, _ = make_fake_transport(GOOD_C2_PLAN)
        cls.c2_refined_path, _, _ = c2_plans.author_c2_plan(
            mode='refined',
            task_id=TASK,
            statement=cls.statement,
            out_dir=cls.root / 'c2',
            plan_v1_text=plan_v1_text,
            plan_v1_path=cls.plan,
            ledger_path=lp,
            transport=transport,
            allow_noncanonical=True,
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def spec(self, arm, responses, **extra):
        rid = f'int-{arm.replace("+", "_")}-{len(list(self.root.iterdir()))}'
        base = {
            'run_id': rid,
            'task_id': TASK,
            'arm': arm,
            'seed': 2108,
            'study': str(STUDY),
            'plan': self.plan,
            'output': str(self.root / rid),
            'coder': {'provider': 'scripted', 'responses': responses},
        }
        return base | extra

    def test_g2_replan_end_to_end(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self.spec(
            'G2-replan',
            [write_sol(self.bad_wa), fence('python -I /public/check.py'),
             write_sol(self.good), fence('python -I /public/check.py'),
             fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')],
            g2={'trigger_policy': 'strict', 'provider': {'provider': 'fixed', 'text': GOOD_G2_REPLAN}},
        ))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        g = rec['g']
        self.assertEqual(g['version'], 'g2-v1')
        self.assertTrue(g['trigger_observed'] and g['delivered'])
        self.assertEqual(g['decision'], 'RETAIN')
        self.assertEqual(g['defect_class'], 'IMPLEMENTATION')
        self.assertEqual(g['trigger_action'], 2)
        self.assertEqual(g['trigger_model_call_index'], 2)
        self.assertEqual(g['trigger_model_call_indices'], [2])
        self.assertTrue(g['candidate_changed_after'] and g['public_pass_after'])
        self.assertEqual(rec['guidance']['kind'], 'g2:replan')
        self.assertEqual(rec['guidance']['trigger_model_call_index'], 2)

        pkt = json.loads((Path(rec['frozen_result']).parent.parent / 'g2' / 'packet.json').read_text(encoding='utf-8'))
        self.assertIn('L001: print(0)', pkt['user_message'])
        self.assertIn('FAILING PUBLIC INPUT', pkt['user_message'])
        self.assertIn('ATTEMPT HISTORY IN THIS SESSION', pkt['user_message'])

    def test_g2x_replan_two_interventions_end_to_end(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self.spec(
            'G2x-replan',
            [write_sol(self.bad_re), fence('python -I /public/check.py'),
             write_sol(self.bad_wa), fence('python -I /public/check.py'),
             write_sol(self.good), fence('python -I /public/check.py'),
             fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')],
            g2={'trigger_policy': 'multi2',
                'provider': {'provider': 'fixed', 'texts': [GOOD_G2_REPLAN, GOOD_G2_REVISE]}},
        ))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        g = rec['g']
        self.assertEqual(g['delivered_count'], 2)
        self.assertEqual(g['trigger_model_call_indices'], [2, 4])
        pkt2 = json.loads((Path(rec['frozen_result']).parent.parent / 'g2' / 'rev2' / 'packet.json').read_text(encoding='utf-8'))
        self.assertEqual(pkt2['intervention_index'], 2)
        self.assertIn('Prior review #1', pkt2['user_message'])

    def test_c2_refined_and_c2_plus_g2_end_to_end(self):
        from fg.runner_fg import run_attempt
        # 1) Pure C2-refined passes on first program
        rec = run_attempt(self.spec(
            'C2-refined',
            [write_sol(self.good), fence('python -I /public/check.py'),
             fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')],
            c2_plan=str(self.c2_refined_path),
        ))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        self.assertEqual(rec['plan_provenance']['kind'], 'c2-refined')
        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        first_user = next(m for m in traj['messages'] if m['role'] == 'user')['content']
        self.assertIn('## Key observations', first_user)
        self.assertIn('## Plan to implement now', first_user)

        # 2) C2-refined+G2-replan passes the C2-refined plan into G2's packet!
        rec2 = run_attempt(self.spec(
            'C2-refined+G2-replan',
            [write_sol(self.bad_wa), fence('python -I /public/check.py'),
             write_sol(self.good), fence('python -I /public/check.py'),
             fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')],
            c2_plan=str(self.c2_refined_path),
            g2={'trigger_policy': 'strict', 'provider': {'provider': 'fixed', 'text': GOOD_G2_REPLAN}},
        ))
        self.assertIsNone(rec2.get('setup_error'), rec2.get('setup_error'))
        self.assertEqual(rec2['exit_status'], 'submitted')
        self.assertTrue(rec2['g']['delivered'])
        pkt = json.loads((Path(rec2['frozen_result']).parent.parent / 'g2' / 'packet.json').read_text(encoding='utf-8'))
        self.assertIn('## Key observations', pkt['user_message'])


if __name__ == '__main__':
    unittest.main()
