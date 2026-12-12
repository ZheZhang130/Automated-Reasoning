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


    def test_f_property_note_and_workspace_file(self):
        """F gate fires on a known host-C public-pass/hidden-fail candidate; note follows the public report; the
        reproduction input is written to /workspace/.verify/ without spending an agent action."""
        from fg.runner_fg import run_attempt
        task = 'lcb-atcoder-abc397_b'
        cand_path = STUDY / 'runs' / 'census' / 'census-abc397_b-C-s2109' / 'submission.py'
        bank = STUDY / 'banks' / 'd2-api' / f'{task}.bank.json'
        if not cand_path.exists() or not bank.exists():
            self.skipTest('needs the census candidate and the API bank')
        cand = cand_path.read_text(encoding='utf-8')
        plan = str(STUDY / 'guidance' / 'final-plans' / f'{task}.plan-v1.api.json')
        rid = f'int-F-property-{len(list(self.root.iterdir()))}'
        spec = {'run_id': rid, 'task_id': task, 'arm': 'F-property', 'seed': 2109, 'study': str(STUDY), 'plan': plan,
                'output': str(self.root / rid), 'f': {'bank_path': str(bank), 'options': {}},
                'coder': {'provider': 'scripted', 'responses': [
                    write(cand), fence('python -I /public/check.py'), fence('ls /workspace/.verify'),
                    fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')]}}
        rec = run_attempt(spec)
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertTrue(rec['guidance']['delivered'], rec.get('f_gate'))
        self.assertGreater(rec['verification_seconds'], 0)
        self.assertEqual(rec['n_actions'], 4)  # the gate and its file write spend no agent action
        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        users = [m['content'] for m in traj['messages'] if m['role'] == 'user']
        obs = next(c for c in users if 'PUBLIC TESTS' in c)
        self.assertLess(obs.index('PUBLIC TESTS'), obs.index('[Verification check'))
        ls_obs = next(c for c in users if 'case' in c and '.in' in c and 'PUBLIC' not in c)
        self.assertIn('.in', ls_obs)

    def test_f_property_v2_reminder_cap_and_notice(self):
        """F-property-v2 counts only distinct failing hashes toward max_fresh_deliveries=3, gives one neutral
        non-'cached' reminder per hash, and appends the explicit cap-exhausted notice once."""
        from fg import f_verify
        from fg.runner_fg import run_attempt
        task = 'lcb-atcoder-abc397_b'
        cand_path = STUDY / 'runs' / 'census' / 'census-abc397_b-C-s2109' / 'submission.py'
        bank = STUDY / 'banks' / 'd2-api' / f'{task}.bank.json'
        if not cand_path.exists() or not bank.exists():
            self.skipTest('needs the census candidate and the API bank')
        cand = cand_path.read_text(encoding='utf-8')
        plan = str(STUDY / 'guidance' / 'final-plans' / f'{task}.plan-v1.api.json')
        rid = f'int-F-property-v2-{len(list(self.root.iterdir()))}'
        spec = {
            'run_id': rid, 'task_id': task, 'arm': 'F-property-v2', 'seed': 2109, 'study': str(STUDY), 'plan': plan,
            'output': str(self.root / rid), 'f': {'bank_path': str(bank), 'options': {}},
            'coder': {'provider': 'scripted', 'responses': [
                write(cand),
                fence('python -I /public/check.py'),  # 1: fresh #1 (case1.in)
                fence('python -I /public/check.py'),  # 2: 1st repeat of h1 -> neutral reminder
                fence('python -I /public/check.py'),  # 3: 2nd repeat of h1 -> silent
                write(cand.rstrip() + '\n# v2\n'),
                fence('python -I /public/check.py'),  # 4: fresh #2 (case2.in)
                write(cand.rstrip() + '\n# v3\n'),
                fence('python -I /public/check.py'),  # 5: fresh #3 (case3.in)
                fence('python -I /public/check.py'),  # 6: post-cap #1 -> explicit cap notice
                fence('python -I /public/check.py'),  # 7: post-cap #2 -> silent
                fence('ls /workspace/.verify'),
                fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'),
            ]},
        }
        rec = run_attempt(spec)
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        self.assertEqual(rec['n_actions'], 12)
        fg_sum = rec['f_gate']
        self.assertEqual(fg_sum['delivery_policy'], 'v2')
        self.assertEqual(fg_sum['fresh_deliveries'], 3)
        self.assertEqual(fg_sum['reminder_deliveries'], 1)
        self.assertEqual(fg_sum['suppressed_reminders'], 1)
        self.assertEqual(fg_sum['suppressed_by_cap'], 2)
        self.assertTrue(fg_sum['cap_notice_delivered'])

        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        users = [m['content'] for m in traj['messages'] if m['role'] == 'user']
        pub_obs = [c for c in users if 'PUBLIC TESTS' in c]
        self.assertEqual(len(pub_obs), 7)
        # 1: fresh #1
        self.assertIn('[Verification check: potential defect detected', pub_obs[0])
        self.assertIn('/workspace/.verify/case1.in', pub_obs[0])
        # 2: neutral reminder without "cached"
        self.assertIn('This is the same program as the last check', pub_obs[1])
        self.assertIn('/workspace/.verify/case1.in', pub_obs[1])
        self.assertNotIn('cached', pub_obs[1].lower())
        # 3: 2nd repeat silent
        self.assertNotIn('[Verification check', pub_obs[2])
        # 4 & 5: fresh #2 and #3 (reminder did not consume cap!)
        self.assertIn('/workspace/.verify/case2.in', pub_obs[3])
        self.assertIn('/workspace/.verify/case3.in', pub_obs[4])
        # 6: explicit cap notice once
        self.assertIn(f_verify.V2_CAP_EXHAUSTED_NOTE, pub_obs[5])
        # 7: silent after notice
        self.assertNotIn('[Verification check', pub_obs[6])
        # Workspace has case1.in, case2.in, case3.in
        ls_obs = next(c for c in users if 'case1.in' in c and 'PUBLIC' not in c)
        for fname in ('case1.in', 'case2.in', 'case3.in'):
            self.assertIn(fname, ls_obs)

    def test_c_plus_lb_failed_hash_rewrite_and_submit(self):
        from fg import interface_lb
        from fg.runner_fg import run_attempt
        rec = run_attempt(self.spec('C+LB', [
            write(self.bad),
            fence('python -I /public/check.py'),
            'Trying a different approach.\n' + write(self.bad),
            write(self.good),
            fence('python -I /public/check.py'),
            fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'),
        ]))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        self.assertEqual(rec['interface'], 'lb-v1')
        self.assertEqual(rec['n_actions'], 6)  # harness note spends no agent action
        self.assertEqual(rec['format_errors'], 0)
        lb = rec['lb']
        self.assertEqual(lb['interface'], 'lb-v1')
        self.assertEqual(lb['events_detected'], 1)
        self.assertEqual(lb['deliveries_count'], 1)
        self.assertTrue(lb['delivered'])
        self.assertEqual(lb['first_event_kind'], 'failed_hash_rewrite')
        self.assertEqual(lb['first_delivery_action'], 3)
        traj = json.loads((Path(rec['frozen_result']).parent / 'trajectory.json').read_text(encoding='utf-8'))
        msgs = traj['messages']
        idx = lb['first_delivery_message_index']
        self.assertIsNotNone(idx)
        self.assertEqual(msgs[idx]['role'], 'user')
        self.assertEqual(msgs[idx]['content'], interface_lb.NOTE_TEXT)
        self.assertEqual(msgs[idx]['extra']['interrupt_type'], 'FG-lb')
        # Delivered right after action 3's observation, before action 4's assistant message.
        self.assertEqual(msgs[idx - 1]['role'], 'user')
        self.assertIn('<returncode>0</returncode>', msgs[idx - 1]['content'])
        self.assertEqual(msgs[idx - 2]['role'], 'assistant')
        self.assertIn('Trying a different approach.', msgs[idx - 2]['content'])
        self.assertEqual(msgs[idx + 1]['role'], 'assistant')
        # Nothing injected before the first loop event.
        self.assertFalse(any('[Harness note]' in str(m.get('content')) for m in msgs[:idx]))

    def test_g_sham_plus_lb_both_deliver(self):
        from fg.runner_fg import run_attempt
        rec = run_attempt(self.spec('G-sham+LB', [
            write(self.bad),
            fence('python -I /public/check.py'),
            'Retrying.\n' + write(self.bad),
            write(self.good),
            fence('python -I /public/check.py'),
            fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'),
        ]))
        self.assertIsNone(rec.get('setup_error'), rec.get('setup_error'))
        self.assertEqual(rec['exit_status'], 'submitted')
        self.assertEqual(rec['interface'], 'lb-v1')
        self.assertEqual(rec['n_actions'], 6)
        self.assertTrue(rec['g']['delivered'])
        self.assertTrue(rec['lb']['delivered'])
        self.assertEqual(rec['lb']['deliveries_count'], 1)
        self.assertEqual(rec['lb']['first_delivery_action'], 3)


if __name__ == '__main__':
    unittest.main()


@unittest.skipUnless(os.environ.get('FG_INTEGRATION') == '1', 'set FG_INTEGRATION=1 (study root with cached artifacts)')
class RecipeUpfront(unittest.TestCase):
    """C-R0 assembles plan-v1 + a cached, statement/plan-bound G-refresh-v2 recipe, and refuses a mismatched one."""

    def _artifact_for(self, task):
        from fg.g_replan import section  # noqa: F401  (import check)
        from guided_agent.common import sha256_text
        from guided_agent.tasks import load_statement
        from guided_agent import guidance
        statement = load_statement(STUDY, task)
        plan = guidance.load_for_run(STUDY / 'guidance' / 'final-plans' / f'{task}.plan-v1.api.json', statement)[0]['text']
        for p in (STUDY / 'artifacts' / 'g' / 'api').glob('G-refresh-v2-*.json'):
            b = json.loads(p.read_text(encoding='utf-8'))['binding']
            if b['statement_sha256'] == sha256_text(statement) and b['plan_sha256'] == sha256_text(plan):
                return p
        self.skipTest('no cached refresh artifact for ' + task)

    def test_assembly_and_binding(self):
        from fg.runner_fg import _load_plan
        from guided_agent.tasks import load_statement
        task = 'lcb-atcoder-abc399_b'
        art = self._artifact_for(task)
        spec = {'arm': 'C-R0', 'plan': str(STUDY / 'guidance' / 'final-plans' / f'{task}.plan-v1.api.json'),
                'recipe_upfront': str(art)}
        text, template, prov = _load_plan(spec, load_statement(STUDY, task), task)
        self.assertIn('## Solution sketch', text)
        self.assertIn('## Refined recipe from a second review', text)
        self.assertIn('### Plan to implement now', text)
        self.assertNotIn('Decision:', text)
        self.assertEqual(prov['recipe_artifact'], str(art))
        other = 'lcb-atcoder-arc192_e'
        with self.assertRaises(ValueError):
            _load_plan(dict(spec, plan=str(STUDY / 'guidance' / 'final-plans' / f'{other}.plan-v1.api.json')),
                       load_statement(STUDY, other), other)
        with self.assertRaises(ValueError):
            _load_plan({'arm': 'C-R0', 'plan': spec['plan']}, load_statement(STUDY, task), task)
