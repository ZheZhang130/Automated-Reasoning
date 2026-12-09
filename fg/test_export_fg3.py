"""Synthetic-study tests for fg.export_fg3 (no GPU, no API, no real study roots)."""
from __future__ import annotations

import json
import platform
import tempfile
import unittest
from pathlib import Path

from guided_agent.common import sha256_file

from fg import export_fg3 as X

TASK = 'lcb-atcoder-abc999_x'
HIDDEN = 'HIDDEN_SENTINEL_7f3a'      # hidden test input/output content
BANK = 'BANK_SENTINEL_91c2'          # compiled bank content
TRAJ = 'TRAJ_SENTINEL_55d0'          # trajectory / Ollama log / submission content
NOISE = 'NOISE_LINE_SENTINEL_0b8e'   # non-DONE batch log line
REQ = 'req_0123456789abcdef0123456789abcdef'
RESP = 'chatcmpl-AbCdEfGhIjKlMnOp'
FG2_RAW = r'E:\CSC2108Local\fg2-study\runs\det3\x'
WT_RAW = r'E:\VS Code Projects\CSC2108Project\ar-fg3-run'
MAIN_RAW = r'E:\VS Code Projects\CSC2108Project\Automated-Reasoning\fg\x.py'
ROOT_RAW = r'E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe'


def _w(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1), encoding='utf-8')


def _t(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _base_rec(run_id: str, batch: str, arm: str, study: Path) -> dict:
    return {
        'run_id': run_id, 'task_id': TASK, 'arm': arm, 'condition': arm.split('-')[0], 'seed': 2108,
        'state_id': f'P3:abc999_x@2108', 'cohort': 'fg3-pilot-v1', 'batch': batch,
        'exit_status': 'submitted', 'n_actions': 5, 'n_repairs': 1, 'wall_seconds': 50.0,
        'local_coding_seconds': 40.0, 'local_coding_seconds_net': 30.0, 'submission_sha256': 'ab' * 32,
        'host_identity': {'node': platform.node(), 'system': 'Windows'},
        'frozen_result': str(study / 'runs' / batch / run_id / 'agent-x' / 'result.json'),
        'source': {'commit': 'c0ffee', 'dirty': False, 'fg_sha256': {'a.py': '1' * 64, 'b.py': '2' * 64}},
        'plan_provenance': {'artifact': str(study / 'guidance' / 'pilot-plans-fg3' / f'{TASK}.plan-v1.api.json'),
                            'cost_usd': 0.003},
        'usage': {'coding': [{'prompt_tokens': 10, 'completion_tokens': 5, 'cost_usd': None}],
                  'guidance': [{'request_id': REQ, 'cost_usd': 0.01}]},
        'inference': {'calls_captured': 1, 'eval_count': 5, 'done_reasons': ['stop']},
        'public_trace': [{'action': 2, 'status': 'candidate_failure', 'verdict': 'WA', 'passed': 0, 'total': 2}],
    }


def _agent_junk(run_dir: Path) -> None:
    _w(run_dir / 'agent-x' / 'trajectory.json', {'messages': [TRAJ]})
    _w(run_dir / 'agent-x' / 'ollama-responses.json', [TRAJ])
    _w(run_dir / 'agent-x' / 'ollama-requests.json', [TRAJ])
    _t(run_dir / 'submission.py', f'print("{TRAJ}")\n')
    _t(run_dir / 'attempts.jsonl', json.dumps({'x': TRAJ}) + '\n')


def build_study(root: Path) -> Path:
    s = root / 'fg3-study'
    # hidden judge data, task bundles, compiled banks, B-coder cache: must never be exported
    _t(s / 'judge' / 'hidden' / TASK / '01.in', HIDDEN)
    _t(s / 'judge' / 'hidden' / TASK / '01.out', HIDDEN)
    _t(s / 'bundles' / TASK / 'check.py', HIDDEN)
    _w(s / 'bundles' / TASK / 'public_tests.json', [HIDDEN])
    _w(s / 'f3' / 'specs' / 'banks' / f'{TASK}.f3.bank.json', {'inputs': [BANK]})
    _w(s / 'f3' / 'offline-f3-low' / 'banks' / f'{TASK}.F3-spec-v1.bank.json', {'inputs': [BANK]})
    _w(s / 'cache' / 'b-coder' / 'bx' / 'k' / 'turn-01.json', {'text': TRAJ})

    # --- G3 run (with eval)
    b = s / 'runs' / 'g3x'
    rid = 'g3x-abc999_x-G3-replan-s2108'
    rd = b / rid
    packet = {'mode': 'replan', 'task_id': TASK, 'user_message': f'PROBLEM STATEMENT\nplan at {s}\\plans\\p.json',
              'messages_sha256': 'm' * 64}
    response = {'model': 'gpt-6.2-sol', 'usage': {'prompt_tokens': 100}, 'cost_usd': 0.01, 'request_id': REQ,
                'cache_path': str(s / 'artifacts' / 'g3' / 'api' / 'G3-replan-v1-abc.json')}
    iv = {'index': 1, 'trigger_action': 2, 'decision': 'RETAIN', 'packet': packet, 'response': response}
    rec = _base_rec(rid, 'g3x', 'G3-replan', s) | {
        'g': {'version': 'g3-v1', 'trigger_policy': 'strict', 'delivered': True, 'decision': 'RETAIN',
              'defect_class': 'IMPLEMENTATION', 'cache_hits': 0, 'packet': packet, 'response': response,
              'interventions': [iv], 'observations': [{'action': 2, 'status': 'candidate_failure'}]}}
    _w(rd / 'result.json', rec)
    _agent_junk(rd)
    _w(rd / 'g3' / 'g3.json', {'record': rec['g'], 'entry': iv, 'delivered_message': 'Follow the plan.',
                                'body': 'Decision: RETAIN', 'raw': '## Diagnosis\nbug at L3'})
    _w(rd / 'g3' / 'packet.json', packet)
    _w(rd / 'g3' / 'provider' / 'response.json', {'id': RESP, 'model': 'gpt-6.2-sol', 'system_fingerprint': 'fp',
                                                   'choices': [{'finish_reason': 'stop', 'message': {'content': 'x'}}],
                                                   'usage': {'prompt_tokens': 100}})
    _w(b / 'eval' / f'{rid}.json', {'status': 'pass', 'passed': 7, 'total': 7, 'verdict_counts': {'AC': 7},
                                    'cases': [{'expected_output': HIDDEN}], 'submission_sha256': 'ab' * 32})
    _t(b / f'{rid}.spec.json', '{}')
    _t(b / f'{rid}.log', TRAJ)
    # a scheduled run without result (pending) and a half-written result
    _t(b / 'g3x-abc999_x-G3-replan-s2109.spec.json', '{}')
    _t(b / 'g3x-abc999_x-G3-replan-s2110' / 'result.json', '{"run_id": "g3x-abc')

    # --- F3 run
    b = s / 'runs' / 'f3x'
    rid = 'f3x-abc999_x-F3-verify-s2108'
    rd = b / rid
    f3 = {'version': 'f3-v1', 'gate_label': 'VERIFIED_PROPERTY_VIOLATION', 'verdict': 'REPAIR', 'delivered': True,
          'cache_hits': 1, 'rollback': {'applies': True, 'rolled_back': False, 'reason': 'final_passes_public'},
          'spec_telemetry': {'status': 'cached', 'bank_path': str(s / 'f3' / 'specs' / 'banks' / 'x.bank.json'),
                             'usage': [{'request_id': REQ}], 'admitted_properties': ['POST-1', 'POST-2']},
          'gate': {'label': 'VERIFIED_PROPERTY_VIOLATION', 'counts': {'small_ran': 3},
                   'witness': {'kind': 'property', 'input': '1 2', 'expected_output': '3', 'violations': [1]}},
          'observations': [{'action': 2}], 'skipped_public_passes': [1, 2]}
    _w(rd / 'result.json', _base_rec(rid, 'f3x', 'F3-verify', s) | {'f3': f3, 'verification_seconds': 3.0})
    _agent_junk(rd)
    _w(rd / 'f3' / 'gate_first_pass.json', f3['gate'])
    _w(rd / 'f3' / 'packet_1.json', {'user_message': '### PROBLEM STATEMENT\n...', 'messages_sha256': 'e' * 64})
    _w(rd / 'f3' / 'review_1.json', {'reply': {'text': '## Verdict\nREPAIR', 'request_id': REQ},
                                     'delivered_message': '[Verification review #1]', 'workspace_files': ['w.in']})
    _w(rd / 'f3' / 'summary.json', f3)

    # --- B run (bench) with coder calls
    b = s / 'runs' / 'bx'
    rid = 'bx-abc999_x-B-s2108'
    rd = b / rid
    _w(rd / 'result.json', _base_rec(rid, 'bx', 'B', s) | {
        'coder': {'model': 'gpt-6.2-sol', 'cache_dir': str(s / 'cache' / 'b-coder' / 'bx' / 'k'),
                  'calls': [{'turn': 1, 'cache_hit': False, 'cost_usd': 0.002, 'request_id': REQ, 'ledger_index': 3}]},
        'bench': {'label': 'B', 'lane': 'api'}})
    _agent_junk(rd)
    _w(rd / 'coder' / 'coder-calls.json', [{'turn': 1, 'request_id': REQ}])
    _w(b / 'bench-provenance.json', {'schema': 'fg3-bench-provenance-v1', 'specs_path': str(s / 'plans' / 'bx.json'),
                                     'git': {'commit': 'e9ab5da'}})

    # --- caches, spec bundles, pilot plans
    _w(s / 'artifacts' / 'g3' / 'api' / 'G3-replan-v1-abc.json',
       {'binding': {'seed': 2108}, 'response': {'text': '## Diagnosis', 'request_id': REQ}})
    _w(s / 'artifacts' / 'g2' / 'api' / 'G2-replan-v1-abc.json', {'response': {'text': 'g2', 'request_id': REQ}})
    _w(s / 'f3' / 'artifacts' / 'review' / 'api' / 'k1.json', {'reply': {'text': 'REPAIR', 'request_id': REQ}})
    _w(s / 'f3' / 'specs' / 'bundles' / f'{TASK}.f3.bundle.json',
       {'module_code': 'def reference_small(inp):\n    return inp\n', 'request_id': REQ, 'properties': {'POST-1': 'x'}})
    _w(s / 'f3' / 'specs' / 'bundles' / f'{TASK}.f3.fail1.json', {'status': 'rejected', 'request_id': REQ})
    _w(s / 'f3' / 'specs' / 'bundles' / f'{TASK}.f3.bank.json', {'inputs': [BANK]})
    _w(s / 'guidance' / 'pilot-plans-fg3' / f'{TASK}.plan-v1.api.json',
       {'text': '## Observations', 'generation': {'request_id': REQ}})
    _w(s / 'guidance' / 'pilot-plans-fg3' / f'{TASK}.plan-v1.api.json.response.json', {'id': RESP})
    _w(s / 'f3' / 'states-dev.json', {'states': [{'plan': str(s / 'guidance' / 'final-plans' / 'p.json')}]})

    # --- plans / reports
    _w(s / 'plans' / 'g3x.specs.json', [{'study': str(s), 'output': str(s / 'runs' / 'g3x' / 'r'),
                                         'fg2_ref': FG2_RAW, 'repo': WT_RAW, 'main': MAIN_RAW,
                                         'ollama': ROOT_RAW, 'bash': '/e/CSC2108Local/fg3-study/plans'}])
    _w(s / 'plans' / 'holdout-reservation.json', {'schema': 'h', 'reserved_task_ids': [TASK]})
    _w(s / 'plans' / 'pilot-cohort-fg3.json', {'schema': 'c', 'tasks': [{'task_id': TASK, 'n_hidden': 7}]})
    _w(s / 'f3' / 'offline-f3-low' / 'f3_offline.json', {'rows': [{'hidden_pass': True}]})
    _t(s / 'f3' / 'offline-f3-low' / 'f3_offline.md', '# F3 offline\n')
    _w(s / 'g3' / 'defer-sim-fg3.json', {'all_runs': [{'run_dir': str(s / 'runs' / 'g3x' / 'r')}]})
    _t(s / 'g3' / 'defer-sim-fg3.md', '# defer sim\n')
    _w(s / 'reports' / 'ana.json', {'rows': [{'run_id': 'r', 'request_ids': [REQ], 'path': str(s)}]})
    (s / 'reports' / 'perstate.md').write_bytes('# per state \xb7 cp1252\n'.encode('cp1252'))

    # --- ledger
    _w(s / 'api-ledger-fg3.json', {
        'schema': 'csc2108-fg-ledger-v1', 'max_requests': 550, 'max_usd': 45.0,
        'requests': [{'kind': 'g3-replan', 'prompt_id': 'G3-replan-v1', 'request_id': REQ,
                      'request_body_sha256': 'f' * 64, 'api_model': 'gpt-6.2-sol', 'usage': {'prompt_tokens': 9},
                      'cost_usd_standard': 0.01, 'state': 'completed', 'reserved_utc': 't0', 'completed_utc': 't1'}]})

    # --- ops logs
    ops = s / 'ops-logs'
    _t(ops / 'chains.log', '\ufeff2026-12-09T09:07:35 [chain pid=1] chain start queue='
       f'{s}\\ops-logs\\q.txt repo={WT_RAW} head=abc\n')
    _t(ops / 'batch-g3x.log', f'Loading global config from {s}\\config\\.env\n{NOISE}\n'
       '[1/2] RUN  g3x-abc999_x-G3-replan-s2108\n         DONE exit=submitted act=5 wall=50.0\n'
       '[2/2] RUN  g3x-abc999_x-G3-replan-s2110\n')
    _t(ops / 'bench-bx.python.log', f'{NOISE}\n[1/1] RUN  bx-abc999_x-B-s2108\n   DONE exit=submitted act=3\n')
    _t(ops / 'batch-g3xx.log', '[1/1] RUN  other\n   DONE exit=submitted\n')
    _t(ops / 'ollama-serve.stderr.log', TRAJ)
    return s


class ExportFG3Test(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.study = build_study(self.tmp)
        self.fg2 = self.tmp / 'fg2-study'
        self.fg1 = self.tmp / 'fg-study'
        self.docs = self.tmp / 'docs'
        _t(self.docs / 'README.md', r'Study root: E:\CSC2108Local\fg3-study' + '\n')
        self.out = self.tmp / 'out'

    def tearDown(self):
        self._tmp.cleanup()

    def export(self, batches=('g3x', 'f3x', 'bx', 'nope'), **kw):
        return X.export_all(batches=list(batches), fg3_study=self.study, fg2_study=self.fg2, fg1_study=self.fg1,
                            out_dir=self.out, docs_dir=self.docs, **kw)

    def _all_text(self) -> str:
        return '\n'.join(p.read_text(encoding='utf-8') for p in self.out.rglob('*') if p.is_file())

    def test_export_contents_and_exclusions(self):
        m = self.export()
        self.assertEqual(m['batches_present'], ['g3x', 'f3x', 'bx'])
        self.assertEqual(m['batches_missing'], ['nope'])
        self.assertEqual(len(m['unreadable_runs']), 1)  # the half-written result.json
        files = set(m['files'])
        for rel in ('runs/g3x/g3x-abc999_x-G3-replan-s2108.json', 'runs/f3x/f3x-abc999_x-F3-verify-s2108.json',
                    'runs/bx/bx-abc999_x-B-s2108.json', 'runs/bx/_bench-provenance.json', 'batches.json',
                    'g3_messages/g3x/g3x-abc999_x-G3-replan-s2108.json',
                    'f3_messages/f3x/f3x-abc999_x-F3-verify-s2108.json',
                    'g3_artifacts/api/G3-replan-v1-abc.json', 'g2_artifacts/api/G2-replan-v1-abc.json',
                    'f3_artifacts/review/api/k1.json', f'f3_spec_bundles/{TASK}.f3.bundle.json',
                    f'f3_spec_bundles/{TASK}.f3.fail1.json', f'pilot_plans/{TASK}.plan-v1.api.json',
                    'plans/g3x.specs.json', 'plans/holdout-reservation.json', 'plans/pilot-cohort-fg3.json',
                    'plans/f3/states-dev.json', 'reports/f3/offline-f3-low/f3_offline.json',
                    'reports/f3/offline-f3-low/f3_offline.md', 'reports/g3/defer-sim-fg3.json',
                    'reports/g3/defer-sim-fg3.md', 'reports/ana.json', 'reports/perstate.md',
                    'api-ledger-fg3.sanitized.json', 'ops_logs/chains.log', 'ops_logs/batch_done_lines.json'):
            self.assertIn(rel, files)
        # nothing forbidden by name, every file listed with a correct checksum
        for p in self.out.rglob('*'):
            if p.is_file():
                self.assertFalse(X.forbidden_name(p), p)
                rel = str(p.relative_to(self.out)).replace('\\', '/')
                if rel != 'MANIFEST.json':
                    self.assertEqual(m['files'][rel], sha256_file(p))
        self.assertFalse(any('bank' in f and f.endswith('.bank.json') for f in files))
        self.assertFalse(any(f.endswith('.response.json') for f in files))
        self.assertEqual(m['unlisted_files'], [])
        self.assertEqual(m['counts']['runs'], 4)

        text = self._all_text()
        for sentinel in (HIDDEN, BANK, TRAJ, NOISE, REQ, RESP, str(self.study), platform.node()):
            self.assertNotIn(sentinel, text, sentinel)
        self.assertNotIn('"host_identity":', text)
        self.assertNotIn('"request_id":', text)
        self.assertNotIn('"request_ids":', text)

    def test_compact_records(self):
        self.export()
        g = json.loads((self.out / 'runs/g3x/g3x-abc999_x-G3-replan-s2108.json').read_text(encoding='utf-8'))
        self.assertEqual(g['hidden'], {'status': 'pass', 'passed': 7, 'total': 7, 'verdict_counts': {'AC': 7},
                                       'submission_sha256': 'ab' * 32, 'judge_version': None, 'evaluated_utc': None})
        self.assertNotIn('packet', g['g'])
        self.assertNotIn('observations', g['g'])
        self.assertNotIn('packet', g['g']['interventions'][0])
        self.assertEqual(g['g']['interventions'][0]['response']['cost_usd'], 0.01)
        self.assertNotIn('frozen_result', g)
        self.assertEqual(g['source']['fg_sha256_files'], 2)
        self.assertEqual(g['plan_provenance']['artifact'],
                         '<STUDY>\\guidance\\pilot-plans-fg3\\' + f'{TASK}.plan-v1.api.json')
        self.assertEqual(g['usage_summary']['guidance']['cost_usd'], 0.01)

        f = json.loads((self.out / 'runs/f3x/f3x-abc999_x-F3-verify-s2108.json').read_text(encoding='utf-8'))
        self.assertIsNone(f['hidden'])
        self.assertEqual(f['f3']['gate_label'], 'VERIFIED_PROPERTY_VIOLATION')
        self.assertEqual(f['f3']['rollback']['reason'], 'final_passes_public')
        self.assertEqual(f['f3']['gate']['witness'], {'kind': 'property', 'input_chars': None, 'has_expected': None,
                                                      'n_violations': 1})
        self.assertEqual(f['f3']['spec_telemetry']['admitted_properties'], ['POST-1', 'POST-2'])
        self.assertNotIn('bank_path', f['f3']['spec_telemetry'])
        self.assertEqual(f['f3']['n_skipped_public_passes'], 2)

        b = json.loads((self.out / 'runs/bx/bx-abc999_x-B-s2108.json').read_text(encoding='utf-8'))
        self.assertNotIn('cache_dir', b['coder'])
        self.assertEqual(b['coder']['calls'][0], {'turn': 1, 'cache_hit': False, 'ledger_index': 3, 'cost_usd': 0.002})

        msg = json.loads((self.out / 'g3_messages/g3x/g3x-abc999_x-G3-replan-s2108.json').read_text(encoding='utf-8'))
        self.assertIn('PROBLEM STATEMENT', msg['packet']['user_message'])
        self.assertIn('<STUDY>', msg['packet']['user_message'])
        self.assertEqual(msg['provider_response']['finish_reason'], 'stop')
        self.assertEqual(msg['raw'], '## Diagnosis\nbug at L3')

        led = json.loads((self.out / 'api-ledger-fg3.sanitized.json').read_text(encoding='utf-8'))
        self.assertEqual(set(led['requests'][0]), {'kind', 'prompt_id', 'api_model', 'usage', 'cost_usd_standard',
                                                   'state', 'reserved_utc', 'completed_utc'})

        done = json.loads((self.out / 'ops_logs/batch_done_lines.json').read_text(encoding='utf-8'))['logs']
        self.assertEqual(sorted(done), ['batch-g3x.log', 'bench-bx.python.log'])
        self.assertEqual(done['batch-g3x.log'][0]['done'], 'exit=submitted act=5 wall=50.0')
        self.assertIsNone(done['batch-g3x.log'][1]['done'])  # crashed run: RUN line kept, no DONE

        batches = json.loads((self.out / 'batches.json').read_text(encoding='utf-8'))
        self.assertEqual(batches['inventory']['g3x']['pending'], ['g3x-abc999_x-G3-replan-s2109'])
        self.assertTrue(batches['inventory']['nope']['missing'])

    def test_path_placeholders(self):
        self.export()
        spec = json.loads((self.out / 'plans/g3x.specs.json').read_text(encoding='utf-8'))[0]
        self.assertEqual(spec['study'], '<STUDY>')
        self.assertEqual(spec['output'], '<STUDY>\\runs\\g3x\\r')
        self.assertEqual(spec['fg2_ref'], '<FG2_STUDY>\\runs\\det3\\x')
        self.assertEqual(spec['repo'], '<REPO>')
        self.assertEqual(spec['main'], '<REPO>\\fg\\x.py')
        self.assertEqual(spec['ollama'], '<STUDY_ROOT>\\vendor\\ollama-0.40.19\\ollama.exe')
        self.assertEqual(spec['bash'], '<STUDY>/plans')
        chains = (self.out / 'ops_logs/chains.log').read_text(encoding='utf-8')
        self.assertIn('queue=<STUDY>\\ops-logs\\q.txt repo=<REPO> head=abc', chains)
        self.assertIn('\xb7', (self.out / 'reports/perstate.md').read_text(encoding='utf-8'))

    def test_verify_fails_loudly(self):
        rules = X.build_path_rules(fg3_study=self.study, fg2_study=self.fg2, fg1_study=self.fg1)
        self.out.mkdir()
        cases = {
            'home.json': {'p': 'C:\\Users\\someone\\x.txt'},
            'study.json': {'p': str(self.study / 'runs')},
            'drive.json': {'p': 'D:\\data\\file'},
            'reqid.md': f'see {REQ}\n',
            'key.json': {'host_identity': {'node': 'n'}},
            'secret.md': 'api_key = sk-proj-abcdefghijklmnopqrstuvwxyz012345\n',
        }
        for name, content in cases.items():
            p = self.out / name
            if isinstance(content, str):
                _t(p, content)
            else:
                _w(p, content)
            with self.assertRaises(RuntimeError, msg=name):
                X.verify_exports([p], rules=rules, scan_docs=False)
        bad = self.out / 'x.bank.json'
        _w(bad, {})
        with self.assertRaises(RuntimeError):
            X.verify_exports([bad], rules=rules, scan_docs=False)
        # clean JSON with a statement containing "Q:" + newline is not a drive path
        ok = self.out / 'ok.json'
        _w(ok, {'text': 'Q:\nA: 3\n<STUDY>\\runs'})
        self.assertEqual(X.verify_exports([ok], rules=rules, scan_docs=False), {})

    def test_docs_scan(self):
        notes = X.verify_exports([], rules=X.build_path_rules(fg3_study=self.study, fg2_study=self.fg2,
                                                               fg1_study=self.fg1), docs_dir=self.docs)
        self.assertEqual(list(notes), ['README.md'])  # study paths in docs are reported, not fatal
        _t(self.docs / 'leak.md', 'brief at C:/Users/someone/notes.md\n')
        with self.assertRaises(RuntimeError):
            self.export()

    def test_rerun_removes_stale_and_guards_out_dir(self):
        self.export()
        self.assertTrue((self.out / 'runs/bx/bx-abc999_x-B-s2108.json').is_file())
        m = self.export(batches=('g3x',))
        self.assertFalse((self.out / 'runs/bx/bx-abc999_x-B-s2108.json').exists())
        self.assertFalse((self.out / 'runs/f3x').exists() and any((self.out / 'runs/f3x').iterdir()))
        self.assertEqual(m['batches'], ['g3x'])
        with self.assertRaises(ValueError):
            X.export_all(batches=['g3x'], fg3_study=self.study, fg2_study=self.fg2, fg1_study=self.fg1,
                         out_dir=self.study / 'export', scan_docs=False)
        with self.assertRaises(ValueError):
            self.export(batches=('../runs',))


if __name__ == '__main__':
    unittest.main()
