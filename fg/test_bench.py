"""Offline tests for the FG3 benchmark machinery (A/B arms, B coder cache + ledger, launcher, provenance).

No GPU, no Ollama, no Docker, no network: fake transports, temporary ledgers and a fake ``run_child``.
    E:\\CSC2108Local\\.venv\\Scripts\\python.exe -m unittest fg.test_bench -v
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('PYTHONUTF8', '1')

from fg import ab_arms, bench, ledger_fg  # noqa: E402


def fake_transport(texts, calls=None):
    state = {'i': 0}

    def transport(body, timeout):
        i = state['i']
        state['i'] += 1
        if calls is not None:
            calls.append(body)
        text = texts[i % len(texts)]
        if isinstance(text, Exception):
            raise text
        return ({'model': 'test-model', 'choices': [{'finish_reason': 'stop', 'message': {'content': text}}],
                 'usage': {'prompt_tokens': 50, 'completion_tokens': 10}}, f'req-{i}', 200)
    return transport


class Tmp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def ledger(self, n=10):
        path = self.tmp / 'ledger.json'
        ledger_fg.init_ledger(path, max_requests=n, max_usd=5.0)
        return path

    def coder(self, ledger, cache, texts, calls=None, max_requests=28):
        return ab_arms.FGApiCoder(log_dir=self.tmp / 'log', cache_dir=cache, run_key='b/t-s1', purpose='unit B',
                                  max_requests=max_requests, transport=fake_transport(texts, calls), ledger_path=ledger)


class BCoder(Tmp):
    MSG = [{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'statement'}]

    def test_call_ledgered_and_cached_then_replayed_without_spend(self):
        ledger, cache = self.ledger(), self.tmp / 'cache'
        sent = []
        c1 = self.coder(ledger, cache, ['```mswea_bash_command\necho hi\n```'], sent)
        text, finish, usage = c1(self.MSG, 180)
        self.assertIn('echo hi', text)
        self.assertEqual(finish, 'stop')
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]['max_completion_tokens'], 8000)
        self.assertEqual(sent[0]['reasoning_effort'], 'medium')
        data = json.loads(ledger.read_text(encoding='utf-8'))
        self.assertEqual(len(data['requests']), 1)
        self.assertEqual(data['requests'][0]['state'], 'completed')
        self.assertEqual(data['requests'][0]['condition'], 'B')
        # interrupted attempt rerun: identical first turn is replayed from the cache, nothing is sent or reserved
        sent2 = []
        c2 = self.coder(ledger, cache, ['never sent'], sent2)
        text2, _, _ = c2(self.MSG, 180)
        self.assertEqual(text2, text)
        self.assertEqual(sent2, [])
        self.assertTrue(c2.calls[0]['cache_hit'])
        self.assertEqual(c2.calls[0]['cost_usd'], 0.0)
        self.assertEqual(len(json.loads(ledger.read_text(encoding='utf-8'))['requests']), 1)

    def test_different_messages_are_fresh_calls(self):
        ledger, cache = self.ledger(), self.tmp / 'cache'
        self.coder(ledger, cache, ['a\n'])(self.MSG, 180)
        sent = []
        c2 = self.coder(ledger, cache, ['b\n'], sent)
        c2(self.MSG[:1] + [{'role': 'user', 'content': 'other'}], 180)
        self.assertEqual(len(sent), 1)
        self.assertFalse(c2.calls[0]['cache_hit'])

    def test_tampered_cache_refused(self):
        ledger, cache = self.ledger(), self.tmp / 'cache'
        self.coder(ledger, cache, ['a\n'])(self.MSG, 180)
        f = next(cache.glob('*.json'))
        d = json.loads(f.read_text(encoding='utf-8'))
        d['text'] = 'tampered\n'
        f.write_text(json.dumps(d), encoding='utf-8')
        with self.assertRaises(ab_arms.BCoderCacheError):
            self.coder(ledger, cache, ['x\n'])(self.MSG, 180)

    def test_request_cap_ends_run(self):
        from minisweagent.exceptions import LimitsExceeded
        ledger = self.ledger()
        c = self.coder(ledger, self.tmp / 'cache', ['a\n'], max_requests=1)
        c(self.MSG, 180)
        with self.assertRaises(LimitsExceeded):
            c(self.MSG + [{'role': 'user', 'content': 'more'}], 180)

    def test_failed_call_counted_and_logged(self):
        ledger = self.ledger()
        c = self.coder(ledger, self.tmp / 'cache', [RuntimeError('boom')])
        with self.assertRaises(Exception):
            c(self.MSG, 180)
        rows = json.loads(ledger.read_text(encoding='utf-8'))['requests']
        self.assertEqual(rows[0]['state'], 'transport_error')
        self.assertIn('error', c.calls[0])
        self.assertEqual(list((self.tmp / 'cache').glob('*.json')) if (self.tmp / 'cache').exists() else [], [])

    def test_ledger_ceiling_fail_closed(self):
        ledger = self.ledger(n=1)
        c = self.coder(ledger, self.tmp / 'cache', ['a\n', 'b\n'])
        c(self.MSG, 180)
        with self.assertRaises(ledger_fg.LedgerRefusal):
            c(self.MSG + [{'role': 'user', 'content': 'turn 2'}], 180)

    def test_b_input_cap(self):
        ledger = self.ledger()
        big = [{'role': 'user', 'content': 'x' * 70000}]
        c = self.coder(ledger, self.tmp / 'cache', ['ok\n'])
        c(big, 180)  # above the default 60k cap, within B's cap
        with self.assertRaises(ledger_fg.LedgerRefusal):
            self.coder(ledger, self.tmp / 'c2', ['ok\n'])([{'role': 'user', 'content': 'x' * 250000}], 180)
        for bad in (True, 0, ledger_fg.B_MAX_INPUT_CHARS + 1):
            with self.assertRaises(ledger_fg.LedgerRefusal):
                ledger_fg.api_chat(messages=big, entry={}, ledger_path=ledger, max_completion_tokens=100,
                                   transport=fake_transport(['x']), allow_noncanonical=True, max_input_chars=bad)


class ArmsAndRunner(Tmp):
    def test_runner_has_a_b(self):
        from fg import runner_fg
        self.assertIn('A', runner_fg.ARMS)
        self.assertIn('B', runner_fg.ARMS)
        self.assertEqual(runner_fg.ARMS['A'], (None, None, False))

    def test_load_plan_a_b_no_guidance(self):
        from fg.runner_fg import _load_plan
        text, template, prov = _load_plan({'arm': 'A', 'task_id': 't'}, 'statement', 't')
        self.assertIsNone(text)
        self.assertIsNone(template)
        for key in ('plan', 'g2', 'f'):
            with self.assertRaises(ValueError):
                ab_arms.load_plan({'arm': 'B', key: 'x'})

    def test_coder_guards(self):
        rec = {}
        with self.assertRaises(ValueError):
            ab_arms.coder_globals({'arm': 'A', 'coder': {'provider': 'api'}}, self.tmp, self.tmp, None, None, rec)
        with self.assertRaises(ValueError):
            ab_arms.coder_globals({'arm': 'B'}, self.tmp, self.tmp, None, None, rec)
        with self.assertRaises(ValueError):
            ab_arms.coder_globals({'arm': 'B', 'coder': {'provider': 'codex', 'purpose': 'x'}}, self.tmp, self.tmp,
                                  None, None, rec)
        with self.assertRaises(ValueError):
            ab_arms.coder_globals({'arm': 'B', 'coder': {'provider': 'api'}}, self.tmp, self.tmp, None, None, rec)
        with self.assertRaises(ValueError):  # test transport needs an explicit test ledger
            ab_arms.coder_globals({'arm': 'B', 'task_id': 't', 'seed': 1, 'run_id': 'r', 'batch': 'b',
                                   'coder': {'provider': 'api', 'purpose': 'x', 'test_transport': True}},
                                  self.tmp, self.tmp, None, None, rec)

    def test_b_coder_globals_official_seam(self):
        """B uses the official make_coder_class + non_ollama_globals (exclusive_gpu no-op, model allow-listed)."""
        import types

        class FakeBase:
            abort_exceptions = []

        runtime = types.SimpleNamespace(LitellmTextbasedModel=FakeBase)
        base = types.SimpleNamespace(__globals__={'api': lambda *a, **k: {}, 'MODELS': ('qwen3.5:9b',),
                                                  'exclusive_gpu': lambda: 1 / 0})
        rec = {}
        coder, extra, model, lock = ab_arms.coder_globals(
            {'arm': 'B', 'task_id': 't', 'seed': 2108, 'run_id': 'r', 'batch': 'b',
             'coder': {'provider': 'api', 'purpose': 'x', 'test_transport': True, 'test_ledger': str(self.ledger())}},
            self.tmp, self.tmp / 'out', base, runtime, rec)
        self.assertFalse(lock)
        self.assertIsNone(extra['exclusive_gpu']())
        self.assertIn(model, extra['MODELS'])
        self.assertFalse(rec['gpu_lock'])
        self.assertEqual(coder.max_requests, 28)
        self.assertEqual(rec['test_device'], 'fake-api-transport')

    def test_finalize_counts_cache_and_faults(self):
        rec = {'coder': {}, 'usage': {'coding': []}}
        coder = type('C', (), {'calls': [{'cache_hit': True, 'usage': {'prompt_tokens': 1, 'completion_tokens': 2},
                                          'cost_usd': 0.0, 'cost_usd_historical': 0.01},
                                         {'cache_hit': False, 'usage': {'prompt_tokens': 3, 'completion_tokens': 4},
                                          'cost_usd': 0.02, 'latency_seconds': 2.0},
                                         {'error': 'ApiRequestError: 503'}]})()
        ab_arms.finalize(rec, coder)
        self.assertEqual(rec['coder']['requests'], 3)
        self.assertEqual(rec['coder']['cache_hits'], 1)
        self.assertEqual(rec['coder']['fresh_requests'], 2)
        self.assertEqual(rec['coder']['failed_requests'], 1)
        self.assertTrue(rec['provider_fault'])
        self.assertEqual(len(rec['usage']['coding']), 2)
        self.assertEqual(bench.classify(rec | {'exit_status': 'agent_error'}), 'infra')


def make_config(tmp, arms=None, include=None):
    plan_dir = tmp / 'plans'
    plan_dir.mkdir(exist_ok=True)
    tasks = ['lcb-atcoder-abc001_a', 'lcb-atcoder-abc002_b']
    for t in tasks:
        (plan_dir / f'{t}.plan-v1.api.json').write_text('{}', encoding='utf-8')
    manifest = tmp / 'manifest.json'
    manifest.write_text(json.dumps({'tasks': [{'task_id': t} for t in tasks]}), encoding='utf-8')
    return {
        'schema': bench.CONFIG_SCHEMA, 'batch_prefix': 'bx', 'study': str(tmp / 'study'), 'cohort': 'unit',
        'task_manifest': str(manifest), 'seeds': [2108, 2109, 2110], 'ledger_profile': 'fg3-bench',
        'plan_dir': str(plan_dir), 'include': include,
        'arms': arms or {
            'A': {'arm': 'A'},
            'B': {'arm': 'B', 'lane': 'api', 'coder': {'provider': 'api', 'max_requests': 28, 'purpose': 'unit B'}},
            'C': {'arm': 'C', 'plan': True},
            'F': {'arm': 'F2-replan', 'plan': True, 'outer_timeout_extra': 600,
                  'extra': {'f2': {'bank': '{study}/banks/{task}.json'}}},
            'G': {'arm': 'G2-replan', 'plan': True, 'outer_timeout_extra': 330,
                  'extra': {'g2': {'provider': {'provider': 'api', 'purpose': 'unit G s{seed}'}}}},
            'G-sham': {'arm': 'G2-sham', 'plan': True, 'role': 'control'},
        }}


class Launcher(Tmp):
    def test_build_batches_order_and_ids(self):
        cfg = make_config(self.tmp, include=['A', 'B', 'C', 'F', 'G'])
        batches = bench.build(cfg, config_sha='abc')
        self.assertEqual(sorted(batches), ['bx-api-s2108', 'bx-api-s2109', 'bx-api-s2110',
                                           'bx-gpu-s2108', 'bx-gpu-s2109', 'bx-gpu-s2110'])
        gpu = batches['bx-gpu-s2108']
        self.assertEqual(len(gpu), 2 * 4)
        self.assertEqual(len(batches['bx-api-s2108']), 2)
        first = gpu[0]
        self.assertEqual(first['run_id'], f"bx-gpu-s2108-abc001_a-{first['bench']['label']}-s2108")
        self.assertTrue(first['output'].endswith(str(Path('runs') / 'bx-gpu-s2108' / first['run_id'])))
        for block in (gpu[:4], gpu[4:]):  # each GPU label once per (task, seed) block
            self.assertEqual(sorted(s['bench']['label'] for s in block), ['A', 'C', 'F', 'G'])
        f = next(s for s in gpu if s['bench']['label'] == 'F')
        self.assertEqual(f['f2']['bank'], str(Path(cfg['study'])) + '/banks/lcb-atcoder-abc001_a.json')
        self.assertEqual(f['bench']['outer_timeout_extra'], 600)
        g = next(s for s in batches['bx-gpu-s2109'] if s['bench']['label'] == 'G')
        self.assertEqual(g['g2']['provider']['purpose'], 'unit G s2109')
        b = batches['bx-api-s2108'][0]
        self.assertEqual(b['arm'], 'B')
        self.assertNotIn('plan', b)
        self.assertEqual(b['bench']['lane'], 'api')
        a = next(s for s in gpu if s['arm'] == 'A')
        self.assertNotIn('plan', a)
        self.assertEqual(a['ledger_profile'], 'fg3-bench')
        self.assertEqual(a['agent'], 'frozen-v6')

    def test_williams_balance_five_arms(self):
        labels = ['A', 'C', 'F', 'G', 'X']
        position = {l: [0] * 5 for l in labels}
        for ti in range(10):
            row = bench.ordered_labels(labels, ti, 0)
            for i, l in enumerate(row):
                position[l][i] += 1
        self.assertTrue(all(v == [2] * 5 for v in position.values()))

    def test_unknown_arm_and_missing_plan_refused(self):
        cfg = make_config(self.tmp, arms={'Z': {'arm': 'Z9-nope'}})
        with self.assertRaises(ValueError):
            bench.build(cfg)
        cfg = make_config(self.tmp, include=['C'])
        (Path(cfg['plan_dir']) / 'lcb-atcoder-abc001_a.plan-v1.api.json').unlink()
        with self.assertRaises(ValueError):
            bench.build(cfg)
        cfg = make_config(self.tmp, arms={'A': {'arm': 'A', 'plan': True}})
        with self.assertRaises(ValueError):
            bench.build(cfg)

    def _specs(self, n=3):
        cfg = make_config(self.tmp, include=['A', 'C'])
        return bench.build(cfg)['bx-gpu-s2108'][:n]

    def test_run_resume_quarantine_and_infra_cap(self):
        specs = self._specs(3)
        calls = []

        def fake_child(spec, timeout):
            calls.append((spec['run_id'], timeout))
            out = Path(spec['output'])
            out.mkdir(parents=True)
            (out / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
            rec = {'run_id': spec['run_id'], 'exit_status': 'submitted'}
            if spec is specs[2]:
                rec = {'run_id': spec['run_id'], 'exit_status': 'infra_error', 'setup_error': 'RuntimeError: judge'}
            (out / 'result.json').write_text(json.dumps(rec), encoding='utf-8')
            return rec

        # a partial directory from an interrupted earlier session
        Path(specs[1]['output']).mkdir(parents=True)
        s = bench.run_specs(specs, run_child=fake_child, gpu_wait=lambda: 0, log=lambda m: None)
        self.assertEqual(s['ran'], 4)  # 2 + infra run + 1 outcome-blind rerun
        self.assertEqual(s['infra'], [specs[2]['run_id']])
        self.assertEqual(calls[0][1], bench.OFFICIAL_OUTER_TIMEOUT)
        q = Path(specs[0]['output']).parent / '_quarantine'
        names = sorted(p.name.split('.')[1].split('-')[0] for p in q.iterdir() if p.is_dir())
        self.assertEqual(names, ['infra', 'partial'])
        # resume: everything is finished or at the infra cap -> nothing runs, nothing is re-spent
        calls.clear()
        s2 = bench.run_specs(specs, run_child=fake_child, gpu_wait=lambda: 0, log=lambda m: None)
        self.assertEqual((s2['ran'], s2['skipped'], calls), (0, 2, []))
        st = bench.status(specs)
        self.assertEqual(sum(v['done'] for v in st.values()), 2)
        self.assertEqual(sum(v['infra'] for v in st.values()), 1)

    def test_spec_change_quarantines_old_run(self):
        specs = self._specs(1)
        out = Path(specs[0]['output'])
        out.mkdir(parents=True)
        (out / 'spec.json').write_text(json.dumps(specs[0] | {'seed': 1}), encoding='utf-8')
        (out / 'result.json').write_text(json.dumps({'exit_status': 'submitted'}), encoding='utf-8')
        ran = []

        def child(spec, timeout):
            ran.append(spec['run_id'])
            out.mkdir(parents=True)
            (out / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
            (out / 'result.json').write_text(json.dumps({'exit_status': 'submitted'}), encoding='utf-8')
            return {}
        bench.run_specs(specs, run_child=child, gpu_wait=lambda: 0, log=lambda m: None)
        self.assertEqual(ran, [specs[0]['run_id']])

    def test_stop_file_and_gpu_deferral(self):
        specs = self._specs(2)
        stop = self.tmp / 'STOP'
        stop.write_text('x')
        s = bench.run_specs(specs, stop_file=stop, run_child=None, gpu_wait=lambda: 0, log=lambda m: None)
        self.assertTrue(s['stopped'])
        stop.unlink()
        s = bench.run_specs(specs, run_child=lambda *a, **k: 1 / 0, gpu_wait=lambda: None, log=lambda m: None)
        self.assertEqual(s['deferred'], specs[0]['run_id'])

    def test_unhealthy_ollama_stops_gpu_batch(self):
        specs = self._specs(2)
        s = bench.run_specs(specs, run_child=lambda *a, **k: 1 / 0, gpu_wait=lambda: 0,
                            health=lambda: 'project Ollama unreachable', log=lambda m: None)
        self.assertEqual((s['unhealthy'], s['ran']), ('project Ollama unreachable', 0))

    def test_api_lane_never_waits_for_gpu(self):
        cfg = make_config(self.tmp, include=['B'])
        specs = bench.build(cfg)['bx-api-s2108']

        def child(spec, timeout):
            out = Path(spec['output'])
            out.mkdir(parents=True)
            (out / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
            (out / 'result.json').write_text(json.dumps({'exit_status': 'submitted'}), encoding='utf-8')
            return {}
        s = bench.run_specs(specs, run_child=child, gpu_wait=lambda: 1 / 0, health=lambda: 1 / 0, log=lambda m: None)
        self.assertEqual(s['ran'], 2)

    def test_wait_for_gpu_bounded(self):
        slept = []
        self.assertIsNone(bench.wait_for_gpu(max_wait=60, poll=30, probe=lambda: ['m'], sleep=slept.append,
                                             log=lambda m: None))
        self.assertEqual(slept, [30, 30])
        self.assertEqual(bench.wait_for_gpu(probe=lambda: [], sleep=slept.append, log=lambda m: None), 0)


class Provenance(Tmp):
    def rec(self, **over):
        base = {'schema': bench.PROV_SCHEMA, 'specs_sha256': 's', 'ledger_profile': 'fg3-bench',
                'git': {'commit': 'c1', 'dirty': False, 'dirty_paths': [], 'code_sha256': 'h'},
                'ollama': {'version': bench.EXPECTED_OLLAMA, 'model_digest': bench.EXPECTED_DIGEST}}
        return base | over

    def test_bind_then_resume_and_mismatch(self):
        d = self.tmp / 'batch'
        d.mkdir()
        self.assertEqual(bench.bind_provenance(d, self.rec()), [])
        self.assertEqual(bench.bind_provenance(d, self.rec()), [])
        p = bench.bind_provenance(d, self.rec(git={'commit': 'c2', 'dirty': False, 'dirty_paths': [],
                                                   'code_sha256': 'h'}))
        self.assertTrue(p and 'commit' in p[0])
        self.assertTrue(bench.bind_provenance(d, self.rec(ledger_profile='fg3')))

    def test_dirty_and_wrong_ollama_refused(self):
        d = self.tmp / 'b2'
        d.mkdir()
        self.assertTrue(bench.bind_provenance(d, self.rec(git={'commit': 'c', 'dirty': True, 'dirty_paths': ['fg/x'],
                                                               'code_sha256': 'h'})))
        self.assertTrue(bench.bind_provenance(d, self.rec(ollama={'version': '0.40.21',
                                                                  'model_digest': bench.EXPECTED_DIGEST})))
        self.assertTrue(bench.bind_provenance(d, self.rec(ollama={'version': bench.EXPECTED_OLLAMA,
                                                                  'model_digest': 'x'})))
        self.assertFalse((d / 'bench-provenance.json').exists())

    def test_api_lane_needs_no_ollama(self):
        d = self.tmp / 'b3'
        d.mkdir()
        self.assertEqual(bench.bind_provenance(d, self.rec(ollama=None)), [])


class PilotBuilders(Tmp):
    def cohort(self):
        path = self.tmp / 'pilot-cohort-fg3.json'
        path.write_text(json.dumps({'schema': 'x', 'tasks': [{'task_id': 'lcb-atcoder-abc390_a', 'difficulty': 'easy'},
                                                              {'task_id': 'lcb-atcoder-arc190_b'}]}), encoding='utf-8')
        return path

    def test_a_b_c_specs(self):
        plans = self.tmp / 'pp'
        plans.mkdir()
        for t in ('lcb-atcoder-abc390_a', 'lcb-atcoder-arc190_b'):
            (plans / f'{t}.plan-v1.api.json').write_text('{}', encoding='utf-8')
        a = bench.pilot_specs(arm='A', cohort=self.cohort(), study=self.tmp, batch='pa')
        self.assertEqual(len(a), 6)
        self.assertEqual(a[0]['run_id'], 'pa-abc390_a-A-s2108')
        self.assertEqual([s['seed'] for s in a], [2108, 2108, 2109, 2109, 2110, 2110])
        b = bench.pilot_specs(arm='B', cohort=self.cohort(), study=self.tmp, batch='pb')
        self.assertEqual(b[0]['coder'], {'provider': 'api', 'max_requests': 28, 'purpose': 'pb B'})
        self.assertEqual(b[0]['bench']['lane'], 'api')
        self.assertEqual(b[0]['ledger_profile'], 'fg3')
        c = bench.pilot_specs(arm='C', cohort=self.cohort(), study=self.tmp, batch='pc3', plan_dir=plans)
        self.assertTrue(c[0]['plan'].endswith('lcb-atcoder-abc390_a.plan-v1.api.json'))
        with self.assertRaises(ValueError):
            bench.pilot_specs(arm='C', cohort=self.cohort(), study=self.tmp, batch='pc3', plan_dir=self.tmp)


if __name__ == '__main__':
    unittest.main()


class FakeProbes:
    def __init__(self, **over):
        self.v = {'version': '0.40.19', 'exe': r'E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe',
                  'tags': [{'name': 'qwen3.5:9b', 'digest': bench.EXPECTED_DIGEST,
                            'details': {'quantization_level': 'Q4_K_M'}}],
                  'app': [], 'docker': '29.0', 'images': True, 'head': 'c' * 40, 'dirty': '', 'free': 200.0,
                  'alive': False} | over

    def ollama_version(self):
        if isinstance(self.v['version'], Exception):
            raise self.v['version']
        return self.v['version']

    def ollama_tags(self):
        return self.v['tags']

    def app_models(self):
        return self.v['app']

    def server_exe(self):
        return self.v['exe']

    def docker_up(self):
        return self.v['docker']

    def image_id(self, image):
        return 'sha256:x' if self.v['images'] else None

    def git(self, repo, *args):
        return self.v['head'] if args[0] == 'rev-parse' else self.v['dirty']

    def free_gb(self, path):
        return self.v['free']

    def pid_alive(self, pid):
        return self.v['alive']


class Preflight(Tmp):
    def setUp(self):
        super().setUp()
        import hashlib
        self.study = self.tmp / 'study'
        task = 'lcb-atcoder-abc001_a'
        bundle = self.study / 'bundles' / task
        bundle.mkdir(parents=True)
        (bundle / 'task.json').write_text('{"x": 1}', encoding='utf-8')
        (self.study / 'judge' / 'tasks' / task).mkdir(parents=True)
        (self.study / 'judge' / 'hidden' / task).mkdir(parents=True)
        digest = hashlib.sha256((bundle / 'task.json').read_bytes()).hexdigest()
        (self.study / 'tasks-manifest.json').write_text(json.dumps({'tasks': {task: {
            'bundle_sha256': {'task.json': digest}, 'public_sha256': 'p', 'hidden_sha256': 'h'}}}), encoding='utf-8')
        self.specs = [{'run_id': 'r1', 'task_id': task, 'arm': 'A', 'seed': 2108, 'batch': 'b', 'study': str(self.study),
                       'ledger_profile': 'fg3', 'output': str(self.study / 'runs' / 'b' / 'r1'),
                       'bench': {'lane': 'gpu'}}]
        (self.study / 'ops-logs').mkdir()

    def run_check(self, specs=None, **kw):
        from fg.ops import preflight_fg3
        args = dict(repo=self.tmp, study=self.study, probes=FakeProbes(), ledger_profile_env='fg3')
        return preflight_fg3.check(specs or self.specs, **(args | kw))

    def test_ready_gpu_lane_without_paid_arms(self):
        r = self.run_check()
        self.assertTrue(r['ready'], r['problems'])
        self.assertTrue(any('freeze manifest' in w for w in r['warnings']))

    def test_wrong_ollama_build_and_exe_and_digest(self):
        r = self.run_check(probes=FakeProbes(version='0.40.21',
                                             exe=r'C:\Users\x\AppData\Local\Programs\Ollama\ollama.exe',
                                             tags=[{'name': 'qwen3.5:9b', 'digest': 'bad', 'details': {}}]))
        text = ' '.join(r['problems'])
        self.assertIn('0.40.21', text)
        self.assertIn('vendored', text)
        self.assertIn('digest', text)

    def test_dirty_runner_docker_disk_and_markers(self):
        (self.study / 'ops-logs' / 'GPU_BATCH_ACTIVE').write_text('\ufeffdet4 pid=999999 2026', encoding='utf-8')
        r = self.run_check(probes=FakeProbes(dirty=' M fg/runner_fg.py', docker=None, free=5.0))
        text = ' '.join(r['problems'])
        for needle in ('uncommitted', 'Docker', 'GB free', 'stale GPU_BATCH_ACTIVE'):
            self.assertIn(needle, text)
        r2 = self.run_check(probes=FakeProbes(alive=True))
        self.assertTrue(any('GPU batch is running' in p for p in r2['problems']))

    def test_freeze_manifest_commit_files_and_arms(self):
        (self.tmp / 'fg').mkdir()
        (self.tmp / 'fg' / 'prompt.txt').write_text('frozen', encoding='utf-8')
        import hashlib
        good = hashlib.sha256(b'frozen').hexdigest()
        fm = self.tmp / 'freeze.json'
        fm.write_text(json.dumps({'commit': 'c' * 40, 'files': {'fg/prompt.txt': good}, 'arms': ['A', 'C']}),
                      encoding='utf-8')
        self.assertTrue(self.run_check(freeze=fm)['ready'])
        fm.write_text(json.dumps({'commit': 'd' * 40, 'files': {'fg/prompt.txt': 'x'}, 'arms': ['C']}),
                      encoding='utf-8')
        text = ' '.join(self.run_check(freeze=fm)['problems'])
        self.assertIn('frozen commit', text)
        self.assertIn('frozen file changed', text)
        self.assertIn('arms not in the freeze manifest', text)

    def test_task_hashes_and_manifest(self):
        (self.study / 'bundles' / 'lcb-atcoder-abc001_a' / 'task.json').write_text('{"x": 2}', encoding='utf-8')
        tm = self.tmp / 'tm.json'
        tm.write_text(json.dumps({'tasks': [{'task_id': 'lcb-atcoder-abc001_a', 'hidden_sha256': 'other'}]}),
                      encoding='utf-8')
        text = ' '.join(self.run_check(task_manifest=tm)['problems'])
        self.assertIn('changed since the task was built', text)
        self.assertIn('hidden_sha256 differs', text)

    def test_paid_arm_ledger_profile_marker_and_headroom(self):
        from fg.ops import preflight_fg3
        specs = [self.specs[0] | {'arm': 'B', 'bench': {'lane': 'api'}}]
        r = self.run_check(specs, ledger_profile_env='fg2')
        self.assertTrue(any('CSC2108_LEDGER_PROFILE' in p for p in r['problems']))
        ledger = self.tmp / 'l.json'
        ledger_fg.init_ledger(ledger, max_requests=5, max_usd=1.0)
        old = os.environ.get('CSC2108_LEDGER_PROFILE')
        try:
            r = preflight_fg3.check(specs, repo=self.tmp, study=self.study, probes=FakeProbes(),
                                    ledger_profile_env='fg3', ledger_path=ledger,
                                    planned={'requests': 10, 'usd_conservative': 2.0})
        finally:
            if old is None:
                os.environ.pop('CSC2108_LEDGER_PROFILE', None)
            else:
                os.environ['CSC2108_LEDGER_PROFILE'] = old
            import importlib
            importlib.reload(ledger_fg)
        text = ' '.join(r['problems'])
        self.assertIn('ledger headroom', text)
        self.assertIn('approval marker', text)
        self.assertNotIn('Ollama', text)  # API lane: no Ollama checks

    def test_reservation_for_specs(self):
        from fg import bench_estimates
        specs = [{'arm': 'B', 'task_id': 't', 'output': str(self.tmp / 'x')},
                 {'arm': 'F3-verify', 'task_id': 't', 'output': str(self.tmp / 'y'), 'plan': str(self.tmp / 'nope')}]
        r = bench_estimates.reservation_for_specs(specs)
        self.assertEqual(r['plans_to_author'], 1)
        self.assertGreaterEqual(r['requests'], 5 + 1 + 1)
