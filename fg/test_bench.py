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
    def test_historical_review_transport_faults_are_retryable(self):
        rec = {'cohort': 'fg3-final-main-extension-v1', 'exit_status': 'submitted'}
        f3 = {'error_category': 'api_error', 'error_message': 'ApiRequestError: API HTTP 503: overloaded'}
        g3 = {'error_category': 'transport_error', 'error': 'API transport error: TimeoutError: timed out'}
        self.assertEqual(bench.classify(rec | {'f3': f3}), 'infra')
        self.assertEqual(bench.classify(rec | {'g': g3}), 'infra')
        self.assertEqual(bench.classify(rec | {'g': {'error_category': 'incomplete_response',
                                                    'error': 'finish_reason=length'}}), 'done')
        self.assertEqual(bench.classify(rec | {'cohort': 'fg3-pilot', 'f3': f3}), 'done')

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
        # audit #2: a run still infra after the cap makes `bench run` exit non-zero (8), never 0
        done = bench.completion(specs)
        self.assertEqual(done, {'missing': [], 'infra': [specs[2]['run_id']], 'ledger_refused': []})
        self.assertEqual(bench.exit_code(s2, done), 8)

    def test_exit_codes_and_missing_runs(self):
        specs = self._specs(2)
        empty = {'ran': 0, 'skipped': 0, 'infra': [], 'ledger_refused': [], 'stopped': False, 'deferred': None,
                 'unhealthy': None}
        self.assertEqual(bench.completion(specs)['missing'], [s['run_id'] for s in specs])
        self.assertEqual(bench.exit_code(empty, bench.completion(specs)), 8)
        for spec in specs:
            out = Path(spec['output'])
            out.mkdir(parents=True)
            (out / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
            (out / 'result.json').write_text(json.dumps({'exit_status': 'submitted'}), encoding='utf-8')
        self.assertEqual(bench.exit_code(empty, bench.completion(specs)), 0)
        self.assertEqual(bench.exit_code(empty | {'stopped': True}, bench.completion(specs)), 7)
        self.assertEqual(bench.exit_code(empty | {'unhealthy': 'x'}, None), 6)
        self.assertEqual(bench.exit_code(empty | {'deferred': 'r'}, None), 3)
        self.assertEqual(bench.exit_code(empty | {'ledger_refused': ['r']}, None), 9)
        # a changed spec counts as missing
        (Path(specs[0]['output']) / 'spec.json').write_text(json.dumps(specs[0] | {'seed': 1}), encoding='utf-8')
        self.assertEqual(bench.completion(specs)['missing'], [specs[0]['run_id']])

    def test_ledger_refusal_distinct_status_stops_batch_and_rerun_after_raise(self):
        specs = self._specs(3)
        refuse = {'on': True}
        ran = []

        def child(spec, timeout):
            ran.append(spec['run_id'])
            out = Path(spec['output'])
            out.mkdir(parents=True)
            (out / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
            rec = {'run_id': spec['run_id'], 'exit_status': 'submitted', 'g': {'error_category': None}}
            if spec is specs[1] and refuse['on']:
                rec['g'] = {'error_category': 'budget_exhausted', 'delivered': False}
            (out / 'result.json').write_text(json.dumps(rec), encoding='utf-8')
            return rec
        s = bench.run_specs(specs, run_child=child, gpu_wait=lambda: 0, log=lambda m: None, max_infra_reruns=1)
        self.assertEqual(s['ledger_refused'], [specs[1]['run_id']])
        self.assertEqual(ran, [specs[0]['run_id'], specs[1]['run_id']])   # stopped at once, specs[2] not started
        rec = json.loads((Path(specs[1]['output']) / 'result.json').read_text(encoding='utf-8'))
        self.assertEqual((rec['bench_status'], rec['ledger_refusal']), ('ledger_refused', 'g: budget_exhausted'))
        done = bench.completion(specs)
        self.assertEqual(done['ledger_refused'], [specs[1]['run_id']])
        self.assertEqual(bench.exit_code(s, done), 9)
        self.assertEqual(sum(v['ledger_refused'] for v in bench.status(specs).values()), 1)
        # resume after an approved raise: quarantined as ledger-refused, rerun, and the infra cap is not consumed
        refuse['on'] = False
        ran.clear()
        s2 = bench.run_specs(specs, run_child=child, gpu_wait=lambda: 0, log=lambda m: None, max_infra_reruns=1)
        self.assertEqual(ran, [specs[1]['run_id'], specs[2]['run_id']])
        self.assertEqual(bench.quarantined_count(specs[1]['output']), 0)
        self.assertEqual(bench.exit_code(s2, bench.completion(specs)), 0)

    def test_ledger_refusal_sources(self):
        self.assertEqual(bench.classify({'exit_status': 'submitted'}), 'done')
        b = {'provider_fault': True, 'coder': {'calls': [{'error': 'LedgerRefusal: request ceiling reached (550)'}]}}
        self.assertEqual(bench.classify(b), 'ledger_refused')   # not a plain provider fault
        self.assertEqual(bench.classify({'provider_fault': True, 'coder': {'calls': [{'error': 'HTTP 503'}]}}), 'infra')
        self.assertEqual(bench.classify({'f3': {'error_category': 'ledger_refusal'}}), 'ledger_refused')
        self.assertEqual(bench.classify({'f3': {'spec_telemetry': {'author_failures': [
            {'error': 'LedgerRefusal: conservative spending bound would exceed the ceiling'}]}}}), 'ledger_refused')
        self.assertEqual(bench.classify({'g': {'error_category': 'provider_error', 'abstained': False}}), 'done')

    def test_evaluation_problems_exit_code(self):
        d = self.tmp / 'evb'
        for r in ('r1', 'r2'):
            (d / r).mkdir(parents=True)
            (d / r / 'result.json').write_text('{}', encoding='utf-8')
        ok = {'r1': {'status': 'pass'}, 'r2': {'status': 'missing_submission'}}
        self.assertEqual(bench.evaluation_problems(d, ok)[0], 0)
        self.assertEqual(bench.evaluation_problems(d, {'r1': {'status': 'pass'}})[0], 10)
        code, rep = bench.evaluation_problems(d, ok | {'r2': {'status': 'infrastructure_error'}})
        self.assertEqual((code, rep['infrastructure_error']), (10, ['r2']))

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


class EvalReuse(Tmp):
    """Audit #3: hidden verdicts are reused only for verified bytes, suite, task, judge digest; never infra."""

    def setUp(self):
        super().setUp()
        import hashlib
        self.batch = self.tmp / 'runs' / 'b'
        self.run = self.batch / 'r1'
        self.run.mkdir(parents=True)
        self.code = b'print(1)\n'
        self.sha = hashlib.sha256(self.code).hexdigest()
        (self.run / 'submission.py').write_bytes(self.code)
        (self.run / 'result.json').write_text(json.dumps({'run_id': 'r1', 'task_id': 't', 'arm': 'C',
                                                          'submission_sha256': self.sha}), encoding='utf-8')

    def fake_judge(self, status='pass', tests='suite-1', code_sha=None):
        test = self

        class Judge:
            calls = []

            def up(self):
                return {'tests_sha256': tests}

            def run(self, task_id, code):
                Judge.calls.append(task_id)
                return {'status': status, 'passed': 3, 'total': 3, 'tests_sha256': tests,
                        'code_sha256': code_sha or test.sha}
        return Judge()

    def evaluate(self, judge):
        from unittest import mock
        from fg import runner_fg
        with mock.patch.object(runner_fg.backend, 'judge_client', lambda study, suite: judge):
            return runner_fg.evaluate(self.batch, self.tmp)

    def test_reuse_only_bound_verdicts(self):
        j = self.fake_judge()
        first = self.evaluate(j)['r1']
        self.assertEqual((first['status'], first['submission_file_sha256'], len(j.calls)), ('pass', self.sha, 1))
        self.evaluate(j)
        self.assertEqual(len(j.calls), 1)   # identical bytes + suite: reused
        self.evaluate(self.fake_judge(tests='suite-2'))   # another hidden suite digest: re-scored
        j2 = self.fake_judge(tests='suite-2')
        self.evaluate(j2)
        self.assertEqual(len(j2.calls), 0)
        # submission.py replaced on disk after scoring (record unchanged): never reused, scored as a hash mismatch
        (self.run / 'submission.py').write_bytes(b'print(2)\n')
        j3 = self.fake_judge(tests='suite-2')
        out = self.evaluate(j3)['r1']
        self.assertEqual((out['status'], len(j3.calls)), ('infrastructure_error', 0))
        # an infrastructure-error verdict is never reused, even for the right bytes
        (self.run / 'submission.py').write_bytes(self.code)
        j4 = self.fake_judge(tests='suite-2')
        self.assertEqual(self.evaluate(j4)['r1']['status'], 'pass')
        self.assertEqual(len(j4.calls), 1)

    def test_judge_code_hash_mismatch_is_infra(self):
        out = self.evaluate(self.fake_judge(code_sha='f' * 64))['r1']
        self.assertEqual(out['status'], 'infrastructure_error')

    def test_reusable_verdict_rules(self):
        from fg.runner_fg import reusable_verdict
        rec = {'task_id': 't', 'submission_sha256': self.sha}
        good = {'status': 'pass', 'run_id': 'r1', 'task_id': 't', 'suite': 'hidden', 'submission_sha256': self.sha,
                'code_sha256': self.sha, 'judge_tests_sha256': 'suite-1'}
        kw = dict(record=rec, run_id='r1', actual_sha=self.sha, judge_tests_sha256='suite-1')
        self.assertTrue(reusable_verdict(good, **kw))
        for bad in ({'status': 'infrastructure_error'}, {'suite': 'public'}, {'task_id': 'u'}, {'run_id': 'r2'},
                    {'submission_sha256': 'x'}, {'code_sha256': 'x'}, {'judge_tests_sha256': 'suite-0'}):
            self.assertFalse(reusable_verdict(good | bad, **kw), bad)
        self.assertFalse(reusable_verdict(good, **(kw | {'actual_sha': 'other'})))
        self.assertFalse(reusable_verdict(good, **(kw | {'judge_tests_sha256': None})))


class FakeProbes:
    def __init__(self, **over):
        self.v = {'version': '0.40.19', 'exe': r'E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe',
                  'exe_sha': 'e' * 64,
                  'tags': [{'name': 'qwen3.5:9b', 'digest': bench.EXPECTED_DIGEST,
                            'details': {'quantization_level': 'Q4_K_M'}}],
                  'app': [], 'docker': '29.0', 'images': True, 'image_ids': {}, 'head': 'c' * 40, 'dirty': '',
                  'free': 200.0, 'alive': False} | over

    def file_sha256(self, path):
        return self.v['exe_sha']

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
        return self.v['image_ids'].get(image, 'sha256:x') if self.v['images'] else None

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
        (self.study / 'judge' / 'tasks' / task / 'tests' / 'public').mkdir(parents=True)
        (self.study / 'judge' / 'tasks' / task / 'tests' / 'public' / '01.in').write_text('1\n', encoding='utf-8')
        (self.study / 'judge' / 'hidden' / task).mkdir(parents=True)
        (self.study / 'judge' / 'hidden' / task / '01.in').write_text('2\n', encoding='utf-8')
        from guided_agent.tasks import build_data_module
        bd = build_data_module()
        digest = hashlib.sha256((bundle / 'task.json').read_bytes()).hexdigest()
        (self.study / 'tasks-manifest.json').write_text(json.dumps({'tasks': {task: {
            'bundle_sha256': {'task.json': digest},
            'public_sha256': bd.sha256_dir(self.study / 'judge' / 'tasks' / task / 'tests' / 'public'),
            'hidden_sha256': bd.sha256_dir(self.study / 'judge' / 'hidden' / task)}}}), encoding='utf-8')
        self.specs = [{'run_id': 'r1', 'task_id': task, 'arm': 'A', 'seed': 2108, 'batch': 'b', 'study': str(self.study),
                       'ledger_profile': 'fg3', 'output': str(self.study / 'runs' / 'b' / 'r1'),
                       'bench': {'lane': 'gpu'}}]
        (self.study / 'ops-logs').mkdir()

    def run_check(self, specs=None, **kw):
        from fg.ops import preflight_fg3
        args = dict(repo=self.tmp, study=self.study, probes=FakeProbes(), ledger_profile_env='fg3')
        return preflight_fg3.check(specs or self.specs, **(args | kw))

    def test_ready_gpu_lane_without_paid_arms_dev_only(self):
        r = self.run_check(dev=True)
        self.assertTrue(r['ready'], r['problems'])
        self.assertTrue(any('freeze manifest' in w for w in r['warnings']))
        r = self.run_check()   # audit #1: strict (default) launch without a freeze manifest is refused
        self.assertFalse(r['ready'])
        self.assertTrue(any('requires --freeze-manifest' in p for p in r['problems']))

    def test_wrong_ollama_build_and_exe_and_digest(self):
        r = self.run_check(dev=True, probes=FakeProbes(version='0.40.21',
                                                       exe=r'C:\Users\x\AppData\Local\Programs\Ollama\ollama.exe',
                                                       tags=[{'name': 'qwen3.5:9b', 'digest': 'bad', 'details': {}}]))
        text = ' '.join(r['problems'])
        self.assertIn('0.40.21', text)
        self.assertIn('vendored', text)
        self.assertIn('digest', text)
        r = self.run_check(dev=True, probes=FakeProbes(exe=None))   # serving process unknown: a problem, not a warning
        self.assertTrue(any('cannot determine the executable' in p for p in r['problems']))

    def full_freeze(self, **over):
        import hashlib
        (self.tmp / 'fg').mkdir(exist_ok=True)
        (self.tmp / 'fg' / 'prompt.txt').write_text('frozen', encoding='utf-8')
        self.tm = self.tmp / 'task-manifest.json'
        built = json.loads((self.study / 'tasks-manifest.json').read_text(encoding='utf-8'))['tasks']
        self.tm.write_text(json.dumps({'tasks': [{'task_id': 'lcb-atcoder-abc001_a',
                                                  'hidden_sha256': built['lcb-atcoder-abc001_a']['hidden_sha256']}]}),
                           encoding='utf-8')
        self.specs_path = self.tmp / 'bench-gpu-s2108.specs.json'
        self.specs_path.write_text(json.dumps(self.specs), encoding='utf-8')
        doc = {'commit': 'c' * 40, 'arms': ['A', 'C'], 'files': {'fg/prompt.txt': hashlib.sha256(b'frozen').hexdigest()},
               'task_manifest_sha256': hashlib.sha256(self.tm.read_bytes()).hexdigest(), 'plans': {},
               'specs': {str(self.specs_path): hashlib.sha256(self.specs_path.read_bytes()).hexdigest()},
               'ollama_binary_sha256': 'e' * 64, 'model_digest': bench.EXPECTED_DIGEST,
               'images': {'csc2108-judge:0.2.1': 'sha256:judge'}} | over
        fm = self.tmp / 'freeze.json'
        fm.write_text(json.dumps(doc), encoding='utf-8')
        return fm

    def strict(self, fm, **kw):
        probes = kw.pop('probes', FakeProbes(image_ids={'csc2108-judge:0.2.1': 'sha256:judge'}))
        return self.run_check(freeze=fm, task_manifest=self.tm, specs_paths=[self.specs_path], probes=probes, **kw)

    def test_freeze_manifest_strict_bindings(self):
        r = self.strict(self.full_freeze())
        self.assertTrue(r['ready'], r['problems'])
        # a queued copy of the frozen specs (same bytes, other path) is accepted
        copy = self.tmp / 'queue-copy.json'
        copy.write_bytes(self.specs_path.read_bytes())
        self.assertTrue(self.run_check(freeze=self.tmp / 'freeze.json', task_manifest=self.tm, specs_paths=[copy],
                                       probes=FakeProbes(image_ids={'csc2108-judge:0.2.1': 'sha256:judge'}))['ready'])
        cases = [
            ({'commit': 'd' * 40}, {}, 'frozen commit'),
            ({'commit': None}, {}, 'lacks required bindings'),
            ({'files': {}}, {}, 'lacks required bindings'),
            ({'files': {'fg/prompt.txt': 'x'}}, {}, 'frozen file changed'),
            ({'arms': ['C']}, {}, 'arms not in the freeze manifest'),
            ({'task_manifest_sha256': 'x'}, {}, 'frozen task_manifest_sha256'),
            ({'ollama_binary_sha256': 'b' * 64}, {}, 'serving Ollama binary sha256'),
            ({'model_digest': 'f' * 64}, {}, 'frozen model_digest'),
            ({'images': {'csc2108-judge:0.2.1': 'sha256:other'}}, {}, 'csc2108-judge:0.2.1 ID'),
            ({'specs': {'x': 'y' * 64}}, {}, 'not one of the frozen specs files'),
            ({'plans': {str(self.tmp / 'gone.plan-v1.api.json'): 'p'}}, {}, 'frozen plan changed or missing'),
        ]
        for over, kw, needle in cases:
            r = self.strict(self.full_freeze(**over), **kw)
            self.assertFalse(r['ready'], over)
            self.assertIn(needle, ' '.join(r['problems']), over)
        r = self.run_check(freeze=self.full_freeze(), specs_paths=[self.specs_path],
                           probes=FakeProbes(image_ids={'csc2108-judge:0.2.1': 'sha256:judge'}))
        self.assertIn('no --task-manifest', ' '.join(r['problems']))

    def test_unbound_plan_refused(self):
        plan = self.tmp / 'lcb-atcoder-abc001_a.plan-v1.api.json'
        plan.write_text('{}', encoding='utf-8')
        fm = self.full_freeze()
        specs = [self.specs[0] | {'arm': 'C', 'plan': str(plan)}]
        r = self.strict(fm, specs=specs)
        self.assertIn('plan artifacts not bound by the freeze manifest', ' '.join(r['problems']))

    def test_freeze_builder_round_trip(self):
        """fg.freeze_fg3 output passes the strict preflight for the live identities it recorded."""
        import hashlib
        from fg import freeze_fg3
        plan = self.tmp / 'plans' / 'lcb-atcoder-abc001_a.plan-v1.api.json'
        plan.parent.mkdir()
        plan.write_text('{"plan": 1}', encoding='utf-8')
        specs = [self.specs[0] | {'arm': 'C', 'plan': str(plan)}]
        sp = self.tmp / 'bench-gpu-s2108.specs.json'
        sp.write_text(json.dumps(specs), encoding='utf-8')
        tm = self.tmp / 'tm.json'
        tm.write_text(json.dumps({'tasks': [{'task_id': 'lcb-atcoder-abc001_a'}]}), encoding='utf-8')
        exe = self.tmp / 'ollama.exe'
        exe.write_bytes(b'MZ fake binary')
        repo = self.tmp / 'repo'
        (repo / 'fg').mkdir(parents=True)
        (repo / 'fg' / 'runner_fg.py').write_text('x = 1\n', encoding='utf-8')
        doc = freeze_fg3.build_manifest(arms=['A', 'C'], specs_paths=[sp], task_manifest=tm, commit='c' * 40,
                                        ollama_exe=exe, image_ids={'csc2108-judge:0.2.1': 'sha256:judge'}, repo=repo,
                                        include_prompt_ids=False)
        self.assertEqual(doc['plans'], {str(plan): hashlib.sha256(plan.read_bytes()).hexdigest()})
        self.assertEqual(doc['specs'], {str(sp): hashlib.sha256(sp.read_bytes()).hexdigest()})
        self.assertEqual(doc['ollama_binary_sha256'], hashlib.sha256(b'MZ fake binary').hexdigest())
        self.assertEqual(doc['model_digest'], bench.EXPECTED_DIGEST)
        self.assertEqual(set(doc['files']), {'fg/runner_fg.py'})
        fm = self.tmp / 'fm.json'
        fm.write_text(json.dumps(doc), encoding='utf-8')
        from unittest import mock
        from fg.ops import preflight_fg3
        with mock.patch.object(preflight_fg3, 'plan_binding_problems', lambda specs, study: []):
            r = preflight_fg3.check(specs, repo=repo, study=self.study, freeze=fm, task_manifest=tm, specs_paths=[sp],
                                    probes=FakeProbes(exe_sha=doc['ollama_binary_sha256'],
                                                      image_ids={'csc2108-judge:0.2.1': 'sha256:judge'}),
                                    ledger_profile_env='fg3', planned={'requests': 0, 'usd_conservative': 0.0},
                                    ledger_path=self._ledger(), budget_marker=self._marker())
        self.assertTrue(r['ready'], r['problems'])
        plan.write_text('{"plan": 2}', encoding='utf-8')   # a plan edited after the freeze
        with mock.patch.object(preflight_fg3, 'plan_binding_problems', lambda specs, study: []):
            r = preflight_fg3.check(specs, repo=repo, study=self.study, freeze=fm, task_manifest=tm, specs_paths=[sp],
                                    probes=FakeProbes(exe_sha=doc['ollama_binary_sha256'],
                                                      image_ids={'csc2108-judge:0.2.1': 'sha256:judge'}),
                                    ledger_profile_env='fg3', planned={'requests': 0, 'usd_conservative': 0.0},
                                    ledger_path=self._ledger(), budget_marker=self._marker())
        self.assertIn('frozen plan changed', ' '.join(r['problems']))
        with self.assertRaises(SystemExit):   # every referenced plan must exist at freeze
            plan.unlink()
            freeze_fg3.build_manifest(arms=['C'], specs_paths=[sp], task_manifest=tm, commit='c' * 40, ollama_exe=exe,
                                      image_ids={'j': 'i'}, repo=repo, include_prompt_ids=False)

    def _ledger(self):
        path = self.tmp / 'rt-ledger.json'
        if not path.exists():
            ledger_fg.init_ledger(path, max_requests=5, max_usd=1.0)
        return path

    def _marker(self):
        m = self.tmp / 'BUDGET_APPROVED'
        m.write_text('ok', encoding='utf-8')
        return m

    def test_ledger_room_does_not_leak_profile(self):
        from fg.ops import preflight_fg3
        before = os.environ.get('CSC2108_LEDGER_PROFILE')
        with self.assertRaises(Exception):
            preflight_fg3.ledger_room('fg2', self.tmp / 'absent.json')
        self.assertEqual(os.environ.get('CSC2108_LEDGER_PROFILE'), before)
        self.assertEqual(ledger_fg.PROFILE, before or 'fg')

    def test_reservation_counts_retryable_infra_and_queued_specs(self):
        from fg import bench_estimates
        from fg.ops import preflight_fg3

        def spec(rid, arm='B'):
            return {'run_id': rid, 'arm': arm, 'task_id': 't', 'output': str(self.tmp / 'runs' / 'b' / rid)}
        specs = [spec('done'), spec('infra'), spec('refused'), spec('todo')]
        for rid, rec in (('done', {'exit_status': 'submitted'}), ('infra', {'setup_error': 'RuntimeError: judge'}),
                         ('refused', {'bench_status': 'ledger_refused'})):
            out = Path(specs[[s['run_id'] for s in specs].index(rid)]['output'])
            out.mkdir(parents=True)
            (out / 'result.json').write_text(json.dumps(rec), encoding='utf-8')
        self.assertEqual(bench_estimates.reservation_for_specs(specs)['attempts'], 3)
        # both lanes share the ledger: specs queued in either lane are reserved too (de-duplicated by run id)
        q = self.study / 'queue-api'
        q.mkdir()
        (q / '010-bench-api-s2108.json').write_text(json.dumps([spec('todo'), spec('other')]), encoding='utf-8')
        scope, queued = preflight_fg3.reservation_scope(specs, self.study)
        self.assertEqual(sorted(s['run_id'] for s in scope), ['done', 'infra', 'other', 'refused', 'todo'])
        self.assertEqual(queued, ['queue-api/010-bench-api-s2108.json'])

    def test_dirty_runner_docker_disk_and_markers(self):
        (self.study / 'ops-logs' / 'GPU_BATCH_ACTIVE').write_text('\ufeffdet4 pid=999999 2026', encoding='utf-8')
        r = self.run_check(probes=FakeProbes(dirty=' M fg/runner_fg.py', docker=None, free=5.0))
        text = ' '.join(r['problems'])
        for needle in ('uncommitted', 'Docker', 'GB free', 'stale GPU_BATCH_ACTIVE'):
            self.assertIn(needle, text)
        r2 = self.run_check(probes=FakeProbes(alive=True))
        self.assertTrue(any('GPU batch is running' in p for p in r2['problems']))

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
        self.assertNotIn('Ollama', text)  # healthy project Ollama
        # B's runtime runs the frozen verify() against the project Ollama: an API-only start needs it too
        r = self.run_check(specs, probes=FakeProbes(version=OSError('connection refused')), ledger_path=ledger)
        self.assertIn('required for both lanes', ' '.join(r['problems']))

    def test_reservation_for_specs(self):
        from fg import bench_estimates
        specs = [{'arm': 'B', 'task_id': 't', 'output': str(self.tmp / 'x')},
                 {'arm': 'F3-verify', 'task_id': 't', 'output': str(self.tmp / 'y'), 'plan': str(self.tmp / 'nope')}]
        r = bench_estimates.reservation_for_specs(specs)
        self.assertEqual(r['plans_to_author'], 1)
        self.assertGreaterEqual(r['requests'], 5 + 1 + 1)
