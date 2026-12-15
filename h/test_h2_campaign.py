"""Offline, `$0` tests for the H2 campaign engine (slicing, replay, shared verification, R0 batch, seals).

Synthetic fixtures only: no reserve manifest, validation task, Docker, Ollama or API is touched.
"""
import contextlib
import copy
import importlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from guided_agent import backend
from guided_agent.common import REPO, read_json, sha256_bytes, write_json

from . import h2_campaign as hc
from . import ledger_h, policies, queue_h, runner_h, test_h, verify_local as vl
from .firewall import Firewall
from .test_verify_local import CODE_LINEAR, CODE_NESTED, STMT_SINGLE_INT

CHECK, SUBMIT, TASK = test_h.CHECK, test_h.SUBMIT, test_h.TASK
LONG_STATEMENT = STMT_SINGLE_INT.replace('Problem Statement\n', 'Problem Statement\n' + 'Pad this statement out. ' * 60, 1)

TIMEOUT = {'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
           'container_overhead_seconds': 0.2, 'outer_wall_seconds': 2.21,
           'runs': [{'name': 'stress_dense', 'status': 'timeout', 'exec_seconds': 2.01}], 'error': None}
PASSED = {'ok': True, 'status': 'passed', 'exec_seconds': 0.05, 'max_case_exec_seconds': 0.03,
          'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.25,
          'runs': [{'name': 'stress_dense', 'status': 'ok', 'exec_seconds': 0.03}], 'error': None}
DIFF_OK = {'ok': True, 'status': 'passed', 'exec_seconds': 0.1, 'max_case_exec_seconds': 0.02,
           'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.3, 'diff_matches': 8, 'diff_total': 8,
           'runs': [], 'error': None}


def fake_sandbox(candidates, inputs, **kwargs):
    """Deterministic stand-in for the Docker sandbox: nested loops time out, everything else passes."""
    if kwargs.get('compare_outputs'):
        return dict(DIFF_OK)
    return dict(TIMEOUT if 'for j in range' in candidates[0] else PASSED)


class TimedScript(test_h.LocalScript):
    """LocalScript that also reports Ollama duration fields (0.2 s prefill, 10 ms/token)."""

    def __call__(self, payload, timeout, remaining):
        raw = super().__call__(payload, timeout, remaining)
        raw['prompt_eval_duration'] = 200_000_000
        raw['eval_duration'] = (raw.get('eval_count') or 0) * 10_000_000
        return raw


class FakeFirewall:
    def __init__(self, reserved=()):
        self._reserved = frozenset(reserved)


def write_manifest(path, *, drop=None, counts=None, field='stratum', extra=None):
    counts = counts or hc.STRATUM_COUNTS
    rows = []
    for stratum, count in counts.items():
        for index in range(count):
            rows.append({'task_id': f'task-{stratum.lower()}{index:02d}', field: stratum})
    rows = [row for row in rows if row['task_id'] != drop] + list(extra or [])
    write_json(path, {'tasks': rows})
    return sha256_bytes(Path(path).read_bytes())


class SlicingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.manifest = self.dir / 'manifest.json'
        self.sha = write_manifest(self.manifest)
        self.firewall = FakeFirewall({'reserved-one', 'reserved-two'})

    def slice(self, **kwargs):
        return hc.slice_h2_reserve(self.manifest, firewall=self.firewall, expected_sha256=self.sha, **kwargs)

    def test_known_answer_vectors_of_the_preregistration(self):
        self.assertEqual(hc.task_key('csc2108-h2-seed2109', 'synthetic-A'),
                         'c65884794193efa583c396f38c2345304e6887a492a56e3ca702bbbd8c6b4aa2')
        self.assertEqual(hc.task_key('csc2108-h2-live12', 'synthetic-A'),
                         '4256d61e9af74f9e327eacf6313fe94764e20480b660734ec4b83206116e83e2')
        ids = [f'synthetic-{letter}' for letter in 'ABCDEFGH']
        self.assertEqual([task[-1] for task in hc.ordered(ids, 'csc2108-h2-seed2109')], list('EHBDAGCF'))
        self.assertEqual([task[-1] for task in hc.ordered(ids, 'csc2108-h2-live12')], list('EBHADFCG'))
        self.assertEqual(hc.task_key('x', 'y'), __import__('hashlib').sha256(b'x:y').hexdigest())
        # cell keys hash "<task>:<seed>" under the branch / shadow / explore prefixes
        self.assertEqual(hc.cell_key('csc2108-h2-branch', 'a', 2108), hc.task_key('csc2108-h2-branch', 'a:2108'))
        self.assertEqual({hc.PREFIX_BRANCH, hc.PREFIX_SHADOW, hc.PREFIX_EXPLORE},
                         {'csc2108-h2-branch', 'csc2108-h2-shadow', 'csc2108-h2-explore'})

    def test_sets_follow_the_registered_formulas(self):
        result = self.slice()
        strata = result['strata']
        self.assertEqual({s: len(v) for s, v in strata.items()}, {'E': 3, 'M': 7, 'H': 33})
        hard = hc.ordered(strata['H'], hc.PREFIX_SEED2109)[:10]
        self.assertEqual(result['seed2109_set'], strata['E'] + strata['M'] + hard)
        self.assertEqual(len(result['seed2109_set']), 20)
        live = (hc.ordered(strata['E'], hc.PREFIX_LIVE12)[:3] + hc.ordered(strata['M'], hc.PREFIX_LIVE12)[:4]
                + hc.ordered(strata['H'], hc.PREFIX_LIVE12)[:5])
        self.assertEqual(result['live12'], live)
        self.assertEqual(len(result['live12']), 12)
        stratum_of = {task: s for s, tasks in strata.items() for task in tasks}
        self.assertEqual(''.join(stratum_of[task] for task in result['live12_run_order']), 'EMHMHEMHEMHH')
        self.assertEqual(sorted(result['live12_run_order']), sorted(live))
        for stratum in 'EMH':  # ascending key order inside each stratum
            run = [t for t in result['live12_run_order'] if stratum_of[t] == stratum]
            self.assertEqual(run, hc.ordered(strata[stratum], hc.PREFIX_LIVE12)[:len(run)])
        probes = [(row['task_id'], row['seed']) for row in result['probes']]
        self.assertEqual(len(probes), 63)
        self.assertEqual(len(set(probes)), 63)
        self.assertEqual(sum(seed == 2108 for _, seed in probes), 43)
        self.assertEqual({task for task, seed in probes if seed == 2109}, set(result['seed2109_set']))
        self.assertEqual(hc.probe_cells(result), probes)
        self.assertEqual(len(queue_h.manifest_cells(self._write(hc.probe_manifest(result)))), 63)

    def _write(self, payload):
        path = self.dir / 'probe-manifest.json'
        write_json(path, payload)
        return path

    def test_slicing_is_reproducible_and_independent_of_manifest_order(self):
        first = self.slice()
        rows = read_json(self.manifest)['tasks']
        write_json(self.manifest, {'tasks': list(reversed(rows))})
        self.sha = sha256_bytes(self.manifest.read_bytes())
        second = self.slice()
        for key in ('strata', 'seed2109_set', 'live12', 'live12_run_order', 'probes', 'set_hashes'):
            self.assertEqual(first[key], second[key])
        self.assertNotEqual(first['manifest_sha256'], second['manifest_sha256'])  # only the file digest differs
        self.assertEqual(self.slice()['slicing_sha256'], second['slicing_sha256'])

    def test_stratum_labels_may_be_words_and_fields_are_configurable(self):
        write_manifest(self.manifest, field='difficulty')
        rows = read_json(self.manifest)
        for row in rows['tasks']:
            row['difficulty'] = {'E': 'easy', 'M': 'Medium', 'H': 'HARD'}[row['difficulty']]
        write_json(self.manifest, rows)
        self.sha = sha256_bytes(self.manifest.read_bytes())
        self.assertEqual(self.slice(stratum_field='difficulty')['counts'], {'E': 3, 'M': 7, 'H': 33})
        self.assertEqual(self.slice()['counts'], {'E': 3, 'M': 7, 'H': 33})  # auto-detected

    def test_slicing_fails_closed(self):
        with self.assertRaisesRegex(hc.SliceError, 'SHA-256 mismatch'):
            hc.slice_h2_reserve(self.manifest, firewall=self.firewall)  # the real attested digest
        self.manifest.write_bytes(b'{not json')
        with self.assertRaisesRegex(hc.SliceError, 'SHA-256 mismatch'):  # digest is checked before parsing
            hc.slice_h2_reserve(self.manifest, firewall=self.firewall, expected_sha256=self.sha)
        self.sha = write_manifest(self.manifest, drop='task-h00')
        with self.assertRaisesRegex(hc.SliceError, 'stratum counts'):
            self.slice()
        self.sha = write_manifest(self.manifest, extra=[{'task_id': 'task-e00', 'stratum': 'E'}])
        with self.assertRaisesRegex(hc.SliceError, 'duplicate'):
            self.slice()
        self.sha = write_manifest(self.manifest, drop='task-m00', extra=[{'task_id': 'reserved-one', 'stratum': 'M'}])
        with self.assertRaisesRegex(hc.SliceError, 'overlap the 103-task reservation'):
            self.slice()
        self.sha = write_manifest(self.manifest, drop='task-m00', extra=[{'task_id': 'Bad ID', 'stratum': 'M'}])
        with self.assertRaisesRegex(hc.SliceError, 'valid task_id'):
            self.slice()
        self.sha = write_manifest(self.manifest, drop='task-m00', extra=[{'task_id': 'task-mxx', 'stratum': 'weird'}])
        with self.assertRaisesRegex(hc.SliceError, 'stratum'):
            self.slice()
        self.sha = write_manifest(self.manifest)
        with self.assertRaisesRegex(hc.SliceError, 'no reservation list'):
            hc.slice_h2_reserve(self.manifest, firewall=SimpleNamespace(), expected_sha256=self.sha)

    def test_attested_digest_constant(self):
        self.assertEqual(hc.MANIFEST_SHA256, '11395333dca58f63ff5f1949882119de452ca42e6a3e4fac3a1577006a1df23e')
        self.assertEqual((hc.CAP_BRANCH, hc.CAP_SHADOW, hc.CAP_EXPLORE), (12, 10, 6))
        self.assertEqual(hc.LIVE12_RUN_PATTERN, tuple('EMHMHEMHEMHH'))


class CampaignFixture(test_h.Fixture):
    """Real frozen loop with an in-memory workspace (same doubles as `test_h.RunnerTest`)."""

    def setUp(self):
        super().setUp()
        self._patch(patch.object(sys, 'path', [str(REPO / 'local_eval_v2'), *sys.path]))
        runtime = importlib.import_module('runtime')
        test_h.MemoryEnvironment.instances = []
        fake_runtime = SimpleNamespace(**(vars(runtime) | {'Environment': test_h.MemoryEnvironment}))
        log = self.root / 'ollama.log'
        log.touch()

        def runtime_path(value):
            path = Path(value)
            return log if path.name == 'ollama-project.stderr.log' else path

        def preload_in_memory(command, container_id, *args):
            self.assertEqual((command, args), ('exec', ('cp', '/public/solution.py', '/workspace/solution.py')))
            environment = test_h.MemoryEnvironment.instances[-1]
            self.assertEqual(environment.container_id, container_id)
            # HEnvironment has already preloaded the exact checkpoint bytes into this test double.
            self.assertIsNotNone(environment.source)
            return ''

        fake_v3 = SimpleNamespace(**(vars(runtime.v3) | {
            'isolation_preflight': lambda *_: {'image_id': 'fake'}, 'docker': preload_in_memory,
        }))
        base = backend.bound_run(runtime.run, runtime.Agent, test_h.MemoryEnvironment, {
            'Path': runtime_path, 'v3': fake_v3, 'on_e': Path, 'exclusive_gpu': lambda: None,
            'api': lambda *args: {}, 'subprocess': SimpleNamespace(run=lambda *args, **kw: SimpleNamespace(stdout=''))})
        self.public, self.hidden = test_h.EvidenceJudge('public'), test_h.EvidenceJudge('hidden')
        self._patch(patch.object(runner_h, '_open_runtime', return_value=(None, fake_runtime, base, 'mock', {})))
        self._patch(patch.object(runner_h, '_judge', side_effect=lambda staged, suite, task: getattr(self, suite)))
        self._patch(patch('local_agent.platform_support.model_lock', return_value=contextlib.nullcontext()))
        self._patch(patch.object(vl, 'run_sandbox_batch', side_effect=fake_sandbox))
        self.ledger.initialize()
        self.campaign = hc.Campaign.open(self.study, 'h2')
        self.stage_statement(STMT_SINGLE_INT)

    def stage_statement(self, statement_text):
        staged_dir = self.study / 'staged' / TASK
        if staged_dir.exists():
            shutil.rmtree(staged_dir)
        bundle = self.source / 'bundles' / TASK
        write_json(bundle / 'task.json', {'task_id': TASK, 'version': '1', 'statement': statement_text,
                                         'submission_path': 'solution.py'})
        self.firewall = Firewall(self.allowlist, self.reservation)

    def probe(self, script, seed=2108):
        runner_h.run_task(TASK, 'h2-probe', batch=self.campaign.batch, study=self.study, firewall=self.firewall,
                          seed=seed, local_transport=script)
        cell_dir = self.campaign.cell_dir(TASK, seed)
        return cell_dir, hc.load_probe_checkpoint(cell_dir, task_id=TASK, seed=seed)

    def replay(self, checkpoint, cell_dir, cache=None):
        statement, binding = hc.load_statement(self.firewall, self.study, TASK)
        return hc.replay_probe_policies(checkpoint, cell_dir=cell_dir, statement=statement, verification_cache=cache,
                                        binding_sha256=binding)

    def cache(self):
        return hc.VerificationCache(self.campaign.cache_path)

    def verify(self, replays, cache, *, attempt2=None, pause=()):
        items = hc.collect_verification_items(self.campaign, self.firewall, replays, cache=cache)
        live = hc.LiveVerifier(self.campaign, self.firewall, local_transport=attempt2)
        return hc.run_shared_verifications(items, cache, lock_path=self.campaign.lock_path, pause_paths=pause,
                                           v1_runner=live.v1, v2_runner=live.v2)


def scenarios():
    linear = f'WRITE:{CODE_LINEAR}'
    return {
        'clean300': (2108, lambda: TimedScript((linear, 300, 'stop'), CHECK, SUBMIT)),
        'tokens400': (2109, lambda: TimedScript((linear, 400, 'stop'), CHECK, SUBMIT)),
        'tier2_600': (2110, lambda: TimedScript((linear, 600, 'stop'), CHECK, SUBMIT,
                                                (linear, 400, 'stop'), CHECK)),
        'over1024': (2111, lambda: TimedScript((linear, 1025, 'length'), CHECK, SUBMIT)),
        'two_failures': (2112, lambda: TimedScript(('WRITE:bad1', 300, 'stop'), CHECK, 'WRITE:bad2', CHECK, SUBMIT)),
        'nested350': (2113, lambda: TimedScript((f'WRITE:{CODE_NESTED}', 350, 'stop'), CHECK, SUBMIT)),
        'four_actions': (2114, lambda: TimedScript((linear, 300, 'stop'), CHECK, 'cat solution.py', SUBMIT)),
    }


class ReplayTest(CampaignFixture):
    def live(self, mode, name):
        seed, script = scenarios()[name]
        record = runner_h.run_task(TASK, mode, batch=f'{name}-{mode}'.lower(), study=self.study, firewall=self.firewall,
                                   seed=seed, local_transport=script(),
                                   frontier_transport=test_h.FrontierScript('WRITE:good', CHECK))
        return record['accepted_stage'] == 'local', record['submission_sha256'] if record['accepted_stage'] == 'local' else None

    def test_replay_reproduces_every_live_policy_decision_and_accepted_hash(self):
        expected_accepts = {
            'clean300': {'H-P', 'H-P-Strict', 'H-P-AST', 'H-P-Stress-EA', 'H-P-Verify-EA'},
            'tokens400': {'H-P', 'H-P-AST', 'H-P-Stress-EA', 'H-P-Verify-EA'},           # Strict: 400 > 320 tokens
            'tier2_600': {'H-P-Verify-EA'},                                             # only the Tier-2 path
            'over1024': set(), 'two_failures': set(),
            'nested350': {'H-P'},                                                       # AST veto, V1 timeout, Strict 350
            'four_actions': set(),
        }
        probes, replays = {}, {}
        for name, (seed, script) in scenarios().items():
            probes[name] = self.probe(script(), seed)
        cache = self.cache()
        for name, (cell_dir, checkpoint) in probes.items():
            replays[(TASK, checkpoint['seed'])] = self.replay(checkpoint, cell_dir, cache)
        for name in ('clean300', 'tier2_600', 'nested350'):  # verification-dependent policies stay pending until run
            self.assertTrue(replays[(TASK, scenarios()[name][0])]['pending'], name)
        self.verify(replays, cache, attempt2=test_h.LocalScript((f'WRITE:{CODE_LINEAR}', 400, 'stop'), CHECK))
        for name, (seed, script) in scenarios().items():
            cell_dir, checkpoint = probes[name]
            replay = self.replay(checkpoint, cell_dir, cache)
            self.assertEqual(replay['pending'], [], name)
            accepts = {policy for policy, row in replay['policies'].items() if row['decision'] == 'accept'}
            self.assertEqual(accepts, expected_accepts[name], name)
            for policy in hc.REPLAY_POLICIES:
                with self.subTest(scenario=name, policy=policy):
                    row = replay['policies'][policy]
                    live_mode = 'H-P' if policy == 'H-P' else policy
                    if name == 'tier2_600' and policy == 'H-P-Verify-EA':
                        script_live = test_h.LocalScript((f'WRITE:{CODE_LINEAR}', 600, 'stop'), CHECK, SUBMIT,
                                                         (f'WRITE:{CODE_LINEAR}', 400, 'stop'), CHECK)
                        record = runner_h.run_task(TASK, live_mode, batch='tier2-live', study=self.study, seed=seed,
                                                   firewall=self.firewall, local_transport=script_live,
                                                   frontier_transport=test_h.FrontierScript('WRITE:good', CHECK))
                        accepted, digest = record['accepted_stage'] == 'local', record['submission_sha256']
                    else:
                        accepted, digest = self.live(live_mode, name)
                    self.assertEqual(row['decision'] == 'accept', accepted)
                    if accepted:
                        self.assertEqual(row['candidate_sha256'], digest)
                    self.assertFalse(row['boundary'])
        # an over-1024 first reply stops the probe after Turn 1, yet every policy still replays to `escalate`
        self.assertEqual(probes['over1024'][1]['probe_stopped_reason'], 'first_reply_over_1024')
        self.assertEqual(len(probes['over1024'][1]['trajectory']['turns']), 1)

    def test_reasons_mirror_the_live_cut_and_verification_labels(self):
        cell_dir, checkpoint = self.probe(scenarios()['nested350'][1](), 2113)
        cache = self.cache()
        replays = {(TASK, 2113): self.replay(checkpoint, cell_dir, cache)}
        self.verify(replays, cache)
        replay = self.replay(checkpoint, cell_dir, cache)
        rows = replay['policies']
        self.assertEqual(rows['H-P-Strict']['reason'], 'first_completion_tokens')
        self.assertEqual(rows['H-P-AST']['reason'], 'ast_veto:nested_loops_with_large_constraint')
        self.assertEqual(rows['H-P-Stress-EA']['reason'], 'v1_timing:timing_timeout')
        self.assertEqual(rows['H-P-Verify-EA']['reason'], 'v1_timing:timing_timeout')
        self.assertEqual(rows['H-P']['decision'], 'accept')
        entry = cache.get(rows['H-P']['candidate_sha256'], replay['public_binding_sha256'])
        self.assertEqual(entry['v1']['reason'], 'timing_timeout')
        self.assertTrue(entry['ast']['veto'])
        self.assertTrue(entry['borderline'])  # 2.01 s is inside [1.5, 2.5]: two sensitivity repeats, decision unchanged
        self.assertEqual(len(entry['v1_repeats']), 2)
        self.assertEqual(entry['v1']['decision'], 'escalate')

    def test_latency_labels_measured_vs_modeled_and_censoring(self):
        cell_dir, checkpoint = self.probe(scenarios()['over1024'][1](), 2111)
        replay = self.replay(checkpoint, cell_dir)
        self.assertTrue(replay['censored'])
        rows = replay['policies']
        self.assertTrue(all(row['censored'] for row in rows.values()))
        self.assertEqual(rows['H-P-Verify-EA']['latency']['label'], 'measured_probe')  # payload-identical Turn 1
        point = rows['H-P-Stress-EA']['latency']
        self.assertEqual(point['label'], 'modeled')
        self.assertAlmostEqual(point['modeled_turn1_gpu_seconds']['point'], 0.2 + 513 * 0.01)
        for name in ('H-P', 'H-P-Strict', 'H-P-AST'):
            modeled = rows[name]['latency']['modeled_turn1_gpu_seconds']
            self.assertEqual(rows[name]['latency']['label'], 'modeled')
            self.assertAlmostEqual(modeled['lower'], 0.2 + 1025 * 0.01)
            self.assertAlmostEqual(modeled['upper'], 0.2 + 4096 * 0.01)
            mixture = 0.2 + 0.01 * (0.847 * 4096 + 0.153 * 1025)
            self.assertAlmostEqual(modeled['h1_mixture_point'], mixture)
            self.assertLess(modeled['lower'], modeled['h1_mixture_point'])
            self.assertLess(modeled['h1_mixture_point'], modeled['upper'])
        self.assertAlmostEqual(rows['H-P-Verify-EA']['latency']['turn1_gpu_seconds'], 0.2 + 1025 * 0.01)
        self.assertEqual(checkpoint['ollama']['responses'][0]['eval_count'], 1025)
        # a compact reply is measured for every policy, never modeled
        cell_dir, checkpoint = self.probe(scenarios()['tokens400'][1](), 2109)
        for row in self.replay(checkpoint, cell_dir)['policies'].values():
            self.assertEqual(row['latency']['label'], 'measured_probe')
            self.assertFalse(row['censored'])
        # 513-1024 tokens: Stress-EA's live Turn 1 is cut at 513, so it is modeled; the other caps are measured
        cell_dir, checkpoint = self.probe(scenarios()['tier2_600'][1](), 2110)
        rows = self.replay(checkpoint, cell_dir)['policies']
        self.assertEqual(rows['H-P-Stress-EA']['latency']['label'], 'modeled')
        self.assertEqual(rows['H-P']['latency']['label'], 'measured_probe')
        self.assertEqual(rows['H-P-Verify-EA']['latency']['label'], 'measured_probe')

    def test_boundary_band_flags_near_limit_and_straddling_calls(self):
        cell_dir, checkpoint = self.probe(scenarios()['clean300'][1](), 2108)
        base = self.replay(checkpoint, cell_dir)['policies']
        self.assertFalse(any(row['boundary'] for row in base.values()))

        def retimed(end, start=None):
            changed = copy.deepcopy(checkpoint)
            changed['trajectory']['turns'][-1]['elapsed_seconds_end'] = end
            if start is not None:
                changed['trajectory']['turns'][-1]['elapsed_seconds_start'] = start
            changed['trajectory']['elapsed_seconds'] = end
            changed['stage_summary']['elapsed_seconds'] = end
            return self.replay(changed, cell_dir)['policies']

        rows = retimed(43.0)  # within 3 s of the 45 s limit; far from Strict's 30 s but the call straddles it
        for name in ('H-P', 'H-P-AST', 'H-P-Stress-EA', 'H-P-Verify-EA'):
            self.assertTrue(rows[name]['boundary'], name)
            self.assertEqual(rows[name]['limit_seconds'], 45.0)
        self.assertEqual(rows['H-P-Strict']['limit_seconds'], 30.0)
        self.assertEqual(rows['H-P-Strict']['decision'], 'escalate')  # 43 s > 30 s
        self.assertEqual(rows['H-P-Strict']['reason'], 'local_deadline')
        self.assertTrue(rows['H-P-Strict']['boundary'])  # straddles Strict's live deadline
        rows = retimed(28.0, start=27.0)  # inside Strict's +-3 s band
        self.assertTrue(rows['H-P-Strict']['boundary'])
        self.assertFalse(rows['H-P']['boundary'])
        self.assertEqual(rows['H-P']['decision'], 'accept')
        rows = retimed(33.5, start=33.0)  # >3 s past 30 s and >3 s short of 45 s
        self.assertFalse(rows['H-P-Strict']['boundary'])
        self.assertFalse(rows['H-P']['boundary'])
        rows = retimed(48.0, start=44.0)  # straddles 45 s
        self.assertTrue(rows['H-P']['boundary'])
        self.assertEqual(rows['H-P']['reason'], 'local_deadline')

    def test_tampered_or_foreign_checkpoints_are_refused(self):
        cell_dir, checkpoint = self.probe(scenarios()['clean300'][1](), 2108)
        path = cell_dir / 'stage1-checkpoint.json'
        original = path.read_bytes()
        for mutate in (lambda c: c.update(seed=2999), lambda c: c['early_abort'].update(first_reply_tokens=1),
                       lambda c: c.update(zero_api=False), lambda c: c.update(policy_sha256='0' * 64),
                       lambda c: c.update(schema='other')):
            changed = json.loads(original)
            mutate(changed)
            path.write_text(json.dumps(changed), encoding='utf-8')
            with self.assertRaises(hc.CheckpointError):
                hc.load_probe_checkpoint(cell_dir)
        path.write_bytes(original)
        hc.load_probe_checkpoint(cell_dir, task_id=TASK, seed=2108)
        with self.assertRaises(hc.CheckpointError):
            hc.load_probe_checkpoint(cell_dir, task_id='someone-else')
        with self.assertRaises(hc.CheckpointError):
            hc.load_probe_checkpoint(cell_dir / 'nowhere')

    def test_replay_never_executes_anything(self):
        cell_dir, checkpoint = self.probe(scenarios()['nested350'][1](), 2113)
        with patch.object(vl, 'run_sandbox_batch', side_effect=AssertionError('executed')), \
                patch.object(vl, 'run_timing_verification', side_effect=AssertionError('executed')), \
                patch.object(runner_h, '_run_session', side_effect=AssertionError('executed')):
            replay = self.replay(checkpoint, cell_dir)  # empty cache: verification stays pending, nothing runs
        self.assertEqual(replay['policies']['H-P-Stress-EA']['decision'], 'pending')
        self.assertEqual(replay['policies']['H-P-AST']['decision'], 'escalate')  # static, exact
        self.assertEqual({need['kind'] for need in replay['pending']}, {'v1'})

    def test_h_ar_and_r0_eligibility_rows_use_the_live_trigger_derivation(self):
        self.stage_statement(LONG_STATEMENT)
        cell_dir, checkpoint = self.probe(scenarios()['two_failures'][1](), 2112)
        replay = self.replay(checkpoint, cell_dir)
        gated = replay['branches']['H-AR-Verify-Gated']
        self.assertEqual((gated['eligible'], gated['trigger_kind'], gated['stall']), (True, 'T2', 'second_failure'))
        self.assertEqual(replay['branches']['r0_class'], 'primary')
        self.assertEqual(gated['candidate_sha256'], gated['evidence_source_sha256'])
        self.assertEqual(gated['candidate_sha256'], sha256_bytes(b'bad2\r\n'))  # the latest failure, bound to its evidence
        self.assertFalse(gated['evidence_candidate_mismatch'])
        self.assertEqual(replay['branches']['R0']['trigger_kind'], 'T2')
        self.assertEqual(replay['t2_replay']['turn_index'], 4)
        # a short statement: the gated arm skips (value gate) but the cell is an exploratory R0 candidate
        self.stage_statement(STMT_SINGLE_INT)
        replay = self.replay(checkpoint, cell_dir)
        gated = replay['branches']['H-AR-Verify-Gated']
        self.assertEqual((gated['eligible'], gated['skip_reason'], gated['would_skip_by_gate']), (False, 'value_gate', True))
        self.assertTrue(replay['branches']['R0']['eligible'])
        self.assertEqual(replay['branches']['r0_class'], 'exploratory')
        # no trigger on a clean cell
        cell_dir, checkpoint = self.probe(scenarios()['clean300'][1](), 2108)
        cache = self.cache()
        self.verify({(TASK, 2108): self.replay(checkpoint, cell_dir, cache)}, cache)
        replay = self.replay(checkpoint, cell_dir, cache)
        self.assertIsNone(replay['branches']['r0_class'])
        self.assertEqual(replay['branches']['H-AR-Verify-Gated']['skip_reason'], 'no_trigger')

    def test_t1_v1_trigger_comes_from_the_cached_verification(self):
        self.stage_statement(STMT_SINGLE_INT.replace('Problem Statement\n', 'Problem Statement\n' + 'x ' * 600, 1))
        cell_dir, checkpoint = self.probe(scenarios()['nested350'][1](), 2113)
        cache = self.cache()
        self.assertEqual(self.replay(checkpoint, cell_dir, cache)['branches']['H-AR-Verify-Gated']['status'], 'pending')
        self.verify({(TASK, 2113): self.replay(checkpoint, cell_dir, cache)}, cache)
        branch = self.replay(checkpoint, cell_dir, cache)['branches']
        self.assertEqual((branch['H-AR-Verify-Gated']['trigger_kind'], branch['H-AR-Verify-Gated']['eligible']), ('T1-V1', True))
        self.assertEqual(branch['r0_class'], 'primary')


class ExecutorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name).resolve()
        self.cache_path = self.dir / 'cache.json'
        self.cache = hc.VerificationCache(self.cache_path, 'vl' * 32)
        self.calls = []

    def items(self, *codes, tier=1, seed=2108):
        return [{'task_id': 't', 'seed': seed, 'candidate_sha256': sha256_bytes(code), 'candidate_bytes': code,
                 'statement': STMT_SINGLE_INT, 'binding_sha256': 'b' * 64, 'tier': tier, 'stage': {}, 'cell_dir': self.dir}
                for code in codes]

    def v1(self, **overrides):
        def run(code, statement):
            self.calls.append(('v1', code))
            return {'decision': 'accept', 'reason': 'timing_passed', 'sandbox_ran': False, 'max_case_exec_seconds': 0.0,
                    'exec_seconds': 0.0} | overrides
        return run

    def v2(self):
        def run(item, v1):
            self.calls.append(('v2', item['candidate_sha256'], item['seed']))
            return {'decision': 'accept', 'reason': 'tier2_diff_and_v1_passed', 'attempt2_coding_s': 11.0, 'v1': v1}
        return run

    def go(self, items, **kwargs):
        kwargs.setdefault('v1_runner', self.v1())
        kwargs.setdefault('v2_runner', self.v2())
        return hc.run_shared_verifications(items, self.cache, lock_path=self.dir / 'lock', **kwargs)

    def test_order_ast_then_v1_then_v2_and_dedup_by_candidate(self):
        items = self.items(b'a = 1\n', b'b = 2\n', tier=2) + self.items(b'a = 1\n', tier=2)  # duplicate candidate
        summary = self.go(items)
        self.assertEqual(summary['status'], 'complete')
        self.assertEqual([call[0] for call in self.calls], ['v1', 'v2', 'v1', 'v2'])
        self.assertEqual(summary['v1_run'], 2)
        self.assertEqual(summary['v2_run'], 2)
        self.assertEqual(summary['cached'], 1)
        entry = self.cache.get(sha256_bytes(b'a = 1\n'), 'b' * 64)
        self.assertFalse(entry['ast']['veto'])
        self.assertEqual(entry['v2']['2108']['reason'], 'tier2_diff_and_v1_passed')
        self.assertTrue(entry['v2']['2108']['attempt2_clock_flag'] is False)  # 11 s < 12 s

    def test_v2_only_after_a_passing_v1_and_only_for_tier_two(self):
        self.go(self.items(b'x = 1\n', tier=1))
        self.assertEqual([c[0] for c in self.calls], ['v1'])
        self.calls.clear()
        self.go(self.items(b'y = 1\n', tier=2), v1_runner=self.v1(decision='escalate', reason='timing_timeout'))
        self.assertEqual([c[0] for c in self.calls], ['v1'])  # a failed V1 spends no Attempt-2
        self.assertEqual(self.cache.get(sha256_bytes(b'y = 1\n'), 'b' * 64)['v1']['reason'], 'timing_timeout')

    def test_pause_sentinel_is_checked_before_every_item_and_resume_repeats_nothing(self):
        sentinel = self.dir / 'PAUSE_REQUESTED'
        items = self.items(b'a=1\n', b'b=2\n', b'c=3\n')
        persisted = []

        def v1(code, statement):
            on_disk = read_json(self.cache_path)['entries'] if self.cache_path.exists() else {}
            persisted.append(sum(entry['v1'] is not None for entry in on_disk.values()))
            self.calls.append(('v1', code))
            if len(self.calls) == 2:
                sentinel.write_text('pause')
            return {'decision': 'accept', 'reason': 'timing_passed', 'sandbox_ran': False, 'max_case_exec_seconds': 0.0}

        summary = self.go(items, v1_runner=v1, pause_paths=(sentinel,))
        self.assertEqual((summary['status'], summary['v1_run'], summary['pending']), ('paused', 2, 1))
        self.assertEqual(persisted, [0, 1])  # every completed item was already atomically on disk
        self.assertEqual(sum(e['v1'] is not None for e in read_json(self.cache_path)['entries'].values()), 2)
        before = len(self.calls)
        self.assertEqual(self.go(items, pause_paths=(sentinel,))['status'], 'paused')  # still paused: nothing runs
        self.assertEqual(len(self.calls), before)
        sentinel.unlink()
        self.cache = hc.VerificationCache(self.cache_path, 'vl' * 32)  # a fresh process reloads from disk
        summary = self.go(items)
        self.assertEqual((summary['status'], summary['v1_run'], summary['cached']), ('complete', 1, 2))
        self.assertEqual(sorted(c[1] for c in self.calls), ['a=1\n', 'b=2\n', 'c=3\n'])  # each exactly once

    def test_borderline_v1_gets_two_sensitivity_repeats_without_changing_the_decision(self):
        for value, repeats in ((2.0, 2), (1.5, 2), (2.5, 2), (1.49, 0), (2.51, 0), (0.1, 0)):
            with self.subTest(value=value):
                self.calls.clear()
                code = f'v = {value}\n'.encode()
                self.go(self.items(code), v1_runner=self.v1(sandbox_ran=True, max_case_exec_seconds=value))
                entry = self.cache.get(sha256_bytes(code), 'b' * 64)
                self.assertEqual(len(self.calls), 1 + repeats)
                self.assertEqual(len(entry['v1_repeats']), repeats)
                self.assertEqual(entry['borderline'], bool(repeats))
                self.assertEqual(entry['v1']['decision'], 'accept')  # the first measurement decides
        # an interrupted repeat series resumes without repeating finished measurements
        self.calls.clear()
        sentinel = self.dir / 'PAUSE_REQUESTED'
        code = b'w = 1\n'

        def v1(code_, statement):
            self.calls.append(('v1', code_))
            if len(self.calls) == 2:
                sentinel.write_text('x')
            return {'decision': 'accept', 'reason': 'timing_passed', 'sandbox_ran': True, 'max_case_exec_seconds': 2.0}

        self.go(self.items(code), v1_runner=v1, pause_paths=(sentinel,))
        sentinel.unlink()
        self.go(self.items(code), v1_runner=v1)
        self.assertEqual(len(self.calls), 3)  # 1 decision + 2 repeats in total

    def test_cache_is_keyed_by_the_verify_local_digest_and_binding(self):
        code = b'k = 1\n'
        self.go(self.items(code))
        self.assertEqual(len(self.calls), 1)
        other = hc.VerificationCache(self.cache_path, 'zz' * 32)  # code changed -> stale entry must not be reused
        self.assertIsNone(other.get(sha256_bytes(code), 'b' * 64))
        self.assertIsNotNone(self.cache.get(sha256_bytes(code), 'b' * 64))
        self.assertIsNone(self.cache.get(sha256_bytes(code), 'c' * 64))
        self.assertNotEqual(hc.VerificationCache(self.cache_path, 'zz' * 32).digest(), '')

    def test_v2_is_keyed_per_cell_seed(self):
        code = b's = 1\n'
        self.go(self.items(code, tier=2, seed=2108))
        self.go(self.items(code, tier=2, seed=2109))
        self.go(self.items(code, tier=2, seed=2108))
        self.assertEqual([c for c in self.calls if c[0] == 'v2'],
                         [('v2', sha256_bytes(code), 2108), ('v2', sha256_bytes(code), 2109)])

    def test_lane_is_exclusive_and_zero_api(self):
        with runner_h.exclusive_run_lock(self.dir / 'lock'):
            with self.assertRaises(OSError):
                self.go(self.items(b'z = 1\n'))
        with self.assertRaises(runner_h.ZeroApiViolationError):
            hc.run_shared_verifications(self.items(b'z = 1\n'), self.cache, v1_runner=self.v1(), v2_runner=self.v2(),
                                        zero_api=False)
        with self.assertRaises(hc.CampaignError):
            hc.run_shared_verifications(self.items(b'z = 1\n'), self.cache)
        called = []

        def probing(code, statement):
            with self.assertRaises(runner_h.ZeroApiViolationError):  # paid transport is blocked inside the lane
                ledger_h.api_chat(messages=[], entry={}, identity={}, study=self.dir)
            called.append(1)
            return {'decision': 'accept', 'reason': 'x'}

        self.go(self.items(b'q = 1\n'), v1_runner=probing)
        self.assertEqual(called, [1])


class SelectionAndSealTest(CampaignFixture):
    def fake_replays(self, primary, exploratory=(), tier2=()):
        replays = {}
        for task_id, seed in [*primary, *exploratory, *tier2]:
            klass = 'primary' if (task_id, seed) in primary else 'exploratory' if (task_id, seed) in exploratory else None
            replays[(task_id, seed)] = {'branches': {'r0_class': klass},
                                        'policies': {'H-P-Verify-EA': {'decision': 'accept' if (task_id, seed) in tier2 else 'escalate',
                                                                        'tier': 2}}}
        return replays

    def test_branch_explore_and_shadow_caps_are_deterministic_and_outcome_blind(self):
        primary = [(f'p{i:02d}', 2108) for i in range(15)]
        exploratory = [(f'x{i:02d}', 2109) for i in range(8)]
        tier2 = [(f't{i:02d}', 2108) for i in range(6)]
        live12 = ['p00', 'p01', 'x00', 't00']
        sets = hc.select_branch_sets(self.fake_replays(primary, exploratory, tier2), live12)
        ranked = hc.ordered_cells(primary, hc.PREFIX_BRANCH)
        self.assertEqual(sets['branch_run'], ranked[:12])
        self.assertEqual(sets['eligible_unrun'], ranked[12:])
        self.assertEqual(len(sets['eligible_unrun']), 3)
        ranked_explore = hc.ordered_cells(exploratory, hc.PREFIX_EXPLORE)
        self.assertEqual((sets['explore_run'], sets['explore_unrun']), (ranked_explore[:6], ranked_explore[6:]))
        pool = [c for c in [*sets['branch_run'], *tier2] if c not in {(t, 2108) for t in live12}]
        shadow = hc.ordered_cells(pool, hc.PREFIX_SHADOW)
        self.assertEqual(sets['shadow_run'], shadow[:10])
        self.assertEqual(len(sets['shadow_run']), 10)
        self.assertEqual(sets['shadow_unmatched'], shadow[10:])
        for cell in sets['shadow_run']:
            self.assertNotIn(cell, {(t, 2108) for t in live12})
        # insertion order never matters
        reversed_replays = dict(reversed(list(self.fake_replays(primary, exploratory, tier2).items())))
        self.assertEqual(hc.select_branch_sets(reversed_replays, live12), sets)
        self.assertEqual(len(hc.r0_selection(sets)), 12 + 6)
        self.assertEqual([i['class'] for i in hc.r0_selection(sets)], ['primary'] * 12 + ['exploratory'] * 6)
        # a live pair at seed 2109 is NOT a live pair, so it stays in the shadow pool
        sets2 = hc.select_branch_sets(self.fake_replays([('p00', 2109)]), ['p00'])
        self.assertEqual(sets2['shadow_run'], [('p00', 2109)])

    def build_mini_campaign(self):
        """Two real probes (a clean cell and a T2 cell) -> verification -> replay -> sets -> R0 -> ready to seal."""
        self.stage_statement(LONG_STATEMENT)
        clean_dir, clean = self.probe(scenarios()['clean300'][1](), 2108)
        t2_dir, t2 = self.probe(scenarios()['two_failures'][1](), 2112)
        cache = self.cache()
        replays = {(TASK, 2108): self.replay(clean, clean_dir, cache), (TASK, 2112): self.replay(t2, t2_dir, cache)}
        self.verify(replays, cache)
        replays = {(TASK, 2108): self.replay(clean, clean_dir, cache), (TASK, 2112): self.replay(t2, t2_dir, cache)}
        slicing = {'probes': [{'task_id': TASK, 'seed': 2108}, {'task_id': TASK, 'seed': 2112}],
                   'manifest_sha256': 'm' * 64, 'set_hashes': {'probes': 'p' * 64}, 'slicing_sha256': 's' * 64,
                   'counts': {'E': 3, 'M': 7, 'H': 33}, 'live12': []}
        sets = hc.select_branch_sets(replays, slicing['live12'])
        return cache, replays, slicing, sets

    def r0_script(self):
        return test_h.LocalScript('WRITE:good', CHECK, SUBMIT, 'WRITE:print(int(input()) * 2)', CHECK)

    def test_r0_batch_runs_from_sealed_checkpoints_is_zero_api_pausable_and_idempotent(self):
        cache, replays, slicing, sets = self.build_mini_campaign()
        self.assertEqual(sets['branch_run'], [(TASK, 2112)])
        selection = hc.r0_selection(sets)
        with self.assertRaises(runner_h.ZeroApiViolationError):
            hc.run_r0_branches(self.campaign, self.firewall, selection, cache, zero_api=False)
        sentinel = self.campaign.root / 'PAUSE_REQUESTED'
        sentinel.write_text('pause')
        paused = hc.run_r0_branches(self.campaign, self.firewall, selection, cache, local_transport=self.r0_script(),
                                    pause_paths=self.campaign.pause_paths())
        self.assertEqual((paused['status'], paused['ran']), ('paused', 0))
        self.assertFalse(hc.r0_result_path(self.campaign, TASK, 2112).exists())
        sentinel.unlink()
        transport = self.r0_script()
        before = self.ledger.summary()['requests']
        done = hc.run_r0_branches(self.campaign, self.firewall, selection, cache, local_transport=transport,
                                  pause_paths=self.campaign.pause_paths())
        self.assertEqual((done['status'], done['ran']), ('complete', 1))
        result = read_json(hc.r0_result_path(self.campaign, TASK, 2112))
        self.assertTrue(result['ok'], result['row']['outcome'])
        self.assertEqual(result['trigger_kind'], 'T2')
        self.assertEqual(result['class'], 'primary')
        self.assertEqual(result['repaired_sha256'], sha256_bytes(b'good\r\n'))
        self.assertEqual(result['row']['arm'], 'R0')
        self.assertTrue(result['zero_api'])
        self.assertEqual(self.ledger.summary()['requests'], before)  # $0
        self.assertEqual(len(transport.calls), 5)
        self.assertEqual(transport.calls[0][0]['options']['seed'], 2112)
        self.assertIn('Concrete evidence from your last program', json.dumps(transport.calls[0][0]['messages']))
        self.assertIn('bad2', json.dumps(transport.calls[0][0]['messages']))  # the latest failure, not the first
        again = hc.run_r0_branches(self.campaign, self.firewall, selection, cache,
                                   local_transport=test_h.LocalScript())  # an empty script would raise if it ran
        self.assertEqual((again['ran'], again['skipped_done']), (0, 1))
        # a stale result cannot bind a different checkpoint
        path = hc.r0_result_path(self.campaign, TASK, 2112)
        stale = read_json(path)
        stale['checkpoint_root_sha256'] = '0' * 64
        write_json(path, stale)
        with self.assertRaisesRegex(hc.CampaignError, 'stale or tampered'):
            hc.run_r0_branches(self.campaign, self.firewall, selection, cache)

    def test_r0_requires_completed_verification(self):
        self.stage_statement(LONG_STATEMENT)
        cell_dir, checkpoint = self.probe(scenarios()['nested350'][1](), 2113)
        with self.assertRaisesRegex(hc.CampaignError, 'not cached'):
            hc.run_r0_branches(self.campaign, self.firewall, [{'task_id': TASK, 'seed': 2113, 'class': 'primary'}],
                               self.cache())

    def seal_everything(self):
        cache, replays, slicing, sets = self.build_mini_campaign()
        hc.run_r0_branches(self.campaign, self.firewall, hc.r0_selection(sets), cache, local_transport=self.r0_script())
        results = hc._load_results(self.campaign, sets)
        return slicing, replays, cache, sets, results

    def test_two_stage_seals_chain_and_gate_hidden_scoring(self):
        slicing, replays, cache, sets, results = self.seal_everything()
        self.assertFalse(hc.verify_seal(self.campaign)['ready'])
        with self.assertRaises(hc.SealGateError):
            hc.assert_ready_for_hidden_scoring(self.campaign)
        with self.assertRaisesRegex(hc.SealError, 'expected 63 probe cells'):
            hc.seal_local(self.campaign, slicing, replays, cache, sets, results)  # the registered campaign has 63 probes
        seal1 = hc.seal_local(self.campaign, slicing, replays, cache, sets, results, expected_probes=2)
        body = seal1['body']
        self.assertEqual(seal1['seal_sha256'], hc.canonical_sha256(body))
        self.assertEqual([(p['task_id'], p['seed']) for p in body['probes']], sorted([(TASK, 2108), (TASK, 2112)]))
        for probe in body['probes']:
            self.assertEqual(set(probe['policies']), set(hc.REPLAY_POLICIES))
            self.assertEqual(len(probe['checkpoint_root_sha256']), 64)
        self.assertEqual(body['verification_cache_sha256'], cache.digest())
        self.assertEqual(body['r0'][0]['repaired_sha256'], sha256_bytes(b'good\r\n'))
        self.assertEqual(body['sets']['branch_run'], [{'task_id': TASK, 'seed': 2112}])
        self.assertEqual(body['slicing']['slicing_sha256'], 's' * 64)
        self.assertEqual(set(body['code']['policy_sha256']), set(policies.MODES))
        self.assertEqual(body['code']['policy_sha256']['h2-probe'], policies.policy_sha256('h2-probe'))
        self.assertEqual(body['code']['assist']['prompt_sha256'], '3b3985d915a783065d7ccddeeef3e1797562030b387eaaf3d8a3043e69ce9a7e')
        self.assertIn('h2_campaign.py', body['code']['files'])
        self.assertEqual(hc.seal_local(self.campaign, slicing, replays, cache, sets, results, expected_probes=2)['seal_sha256'],
                         seal1['seal_sha256'])  # idempotent re-run
        state = hc.verify_seal(self.campaign)
        self.assertTrue(state['seal1']['valid'])
        self.assertFalse(state['ready'])  # Seal-2 still missing
        with self.assertRaises(hc.SealGateError):
            hc.assert_ready_for_hidden_scoring(self.campaign)
        seal2 = hc.seal_paid(self.campaign, {'b_live_final_sha256': ['a' * 64], 'ledger_reconciliation_digest': 'd' * 64})
        self.assertEqual(seal2['body']['seal1_sha256'], seal1['seal_sha256'])
        self.assertEqual(seal2['seal_sha256'], hc.canonical_sha256(seal2['body']))
        self.assertTrue(hc.assert_ready_for_hidden_scoring(self.campaign)['ready'])
        with self.assertRaisesRegex(hc.SealError, 'different digest'):
            hc.seal_paid(self.campaign, {'other': 'payload'})  # a sealed lane is never re-opened
        entries = [json.loads(line) for line in self.campaign.seal_log_path.read_text().splitlines()]
        self.assertEqual([e['kind'] for e in entries], ['seal1_local', 'seal2_paid'])
        self.assertEqual(entries[1]['prev_entry_sha256'], entries[0]['entry_sha256'])

    def test_seals_detect_tampering_and_refuse_to_open_without_seal_one(self):
        slicing, replays, cache, sets, results = self.seal_everything()
        with self.assertRaisesRegex(hc.SealError, 'Seal-1 is missing'):
            hc.seal_paid(self.campaign, {'x': 'y'})
        hc.seal_local(self.campaign, slicing, replays, cache, sets, results, expected_probes=2)
        with self.assertRaisesRegex(hc.SealError, 'hidden'):  # hidden-suite fields are never part of a seal
            hc.seal_paid(self.campaign, {'hidden_pass': True})
        with self.assertRaisesRegex(hc.SealError, 'non-empty'):
            hc.seal_paid(self.campaign, {})
        hc.seal_paid(self.campaign, {'x': 'y'})
        good = self.campaign.seal1_path.read_bytes()
        seal = json.loads(good)
        seal['body']['probes'][0]['policies']['H-P']['decision'] = 'escalate'  # flip a sealed decision
        write_json(self.campaign.seal1_path, seal)
        state = hc.verify_seal(self.campaign)
        self.assertFalse(state['seal1']['valid'])
        self.assertFalse(state['ready'])
        with self.assertRaises(hc.SealGateError):
            hc.assert_ready_for_hidden_scoring(self.campaign)
        self.campaign.seal1_path.write_bytes(good)
        self.assertTrue(hc.verify_seal(self.campaign)['ready'])
        # re-hashed but replaced Seal-1: SEAL2 no longer chains to it
        seal = json.loads(good)
        seal['body']['verification_cache_sha256'] = 'f' * 64
        seal['seal_sha256'] = hc.canonical_sha256(seal['body'])
        write_json(self.campaign.seal1_path, seal)
        state = hc.verify_seal(self.campaign)
        self.assertTrue(state['seal1']['valid'])
        self.assertFalse(state['chained'])
        self.assertFalse(state['ready'])
        self.campaign.seal1_path.write_bytes(good)
        # a broken append-only log also closes the gate
        log = self.campaign.seal_log_path
        original = log.read_text()
        log.write_text(original.replace('seal1_local', 'seal1_locaL'))
        self.assertFalse(hc.verify_seal(self.campaign)['log_valid'])
        with self.assertRaises(hc.SealGateError):
            hc.assert_ready_for_hidden_scoring(self.campaign)
        log.write_text(original)
        self.assertTrue(hc.assert_ready_for_hidden_scoring(self.campaign)['ready'])

    def test_seal_one_refuses_an_incomplete_campaign(self):
        cache, replays, slicing, sets = self.build_mini_campaign()
        with self.assertRaisesRegex(hc.SealError, 'every R0 cell'):
            hc.seal_local(self.campaign, slicing, replays, cache, sets, {}, expected_probes=2)
        partial = {k: v for k, v in replays.items() if k[1] == 2108}
        with self.assertRaisesRegex(hc.SealError, 'no checkpoint'):
            hc.seal_local(self.campaign, slicing, partial, cache, sets, {}, expected_probes=2)
        pending = copy.deepcopy(replays)
        pending[(TASK, 2108)]['pending'] = [{'kind': 'v1'}]
        with self.assertRaisesRegex(hc.SealError, 'pending verification'):
            hc.seal_local(self.campaign, slicing, pending, cache, sets, {}, expected_probes=2)


class GuardAndCliTest(CampaignFixture):
    def test_daytime_modules_have_no_hidden_or_scoring_path(self):
        text = Path(hc.__file__).read_text(encoding='utf-8')
        self.assertNotIn('include_hidden=True', text)
        self.assertNotRegex(text, r'\bscore_(?:run|batch)\b')
        self.assertNotRegex(text, r'(?m)^\s*(?:from|import)\s.*\bscore')
        self.assertNotIn('hidden-score', text)
        calls = re.findall(r'stage_task\((?:[^()]|\([^()]*\))*\)', text)
        self.assertGreaterEqual(len(calls), 3)
        for call in calls:
            self.assertIn('include_hidden=False', call)
        self.assertNotIn('HApiCoder', text)
        self.assertNotIn('api_chat', text.replace('ledger_h.api_chat', ''))

    def test_cli_requires_zero_api_and_fails_closed_on_a_wrong_manifest_digest(self):
        for command in ('slice', 'verify', 'replay', 'r0', 'seal-local', 'status'):
            extra = ['--manifest', 'x.json'] if command == 'slice' else []
            with self.subTest(command=command), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    hc.main([command, '--study', str(self.study), *extra])
        manifest = self.root / 'manifest.json'
        write_manifest(manifest)
        with self.assertRaisesRegex(hc.SliceError, 'SHA-256 mismatch'):
            hc.main(['slice', '--zero-api', '--study', str(self.study), '--manifest', str(manifest),
                     '--allowlist', str(self.allowlist), '--reservation', str(self.reservation)])

    def test_cli_status_reports_progress_without_any_probe(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            hc.main(['status', '--zero-api', '--study', str(self.study),
                     '--allowlist', str(self.allowlist), '--reservation', str(self.reservation)])
        report = json.loads(out.getvalue())
        self.assertFalse(report['sliced'])
        self.assertEqual(report['seals'], {'seal1': False, 'seal2': False, 'ready_for_scoring': False})
        self.assertFalse(report['pause_requested'])
        (self.campaign.root / 'PAUSE_REQUESTED').write_text('x')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            hc.main(['status', '--zero-api', '--study', str(self.study),
                     '--allowlist', str(self.allowlist), '--reservation', str(self.reservation)])
        self.assertTrue(json.loads(out.getvalue())['pause_requested'])

    def test_cli_end_to_end_slice_replay_verify_with_a_synthetic_two_probe_campaign(self):
        slicing = {'probes': [{'task_id': TASK, 'seed': 2108}], 'live12': [], 'manifest_sha256': 'm' * 64,
                   'set_hashes': {}, 'counts': {}}
        slicing['slicing_sha256'] = hc.canonical_sha256({k: v for k, v in slicing.items() if k != 'slicing_sha256'})
        hc.atomic_write_json(self.campaign.slicing_path, slicing)
        self.probe(scenarios()['clean300'][1](), 2108)
        base = ['--zero-api', '--study', str(self.study), '--allowlist', str(self.allowlist),
                '--reservation', str(self.reservation)]

        def run(command):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                hc.main([command, *base])
            return json.loads(out.getvalue())

        replay = run('replay')
        self.assertEqual((replay['replayed'], replay['missing'], replay['pending']), (1, 0, 1))
        verify = run('verify')
        self.assertEqual(verify['status'], 'complete')
        self.assertEqual(verify['items'], 1)
        replay = run('replay')
        self.assertEqual(replay['pending'], 0)
        self.assertTrue(self.campaign.replay_path.is_file())
        status = run('status')
        self.assertEqual((status['probes_total'], status['probes_complete'], status['pending_verification']), (1, 1, 0))
        self.assertEqual(self.ledger.summary()['requests'], 0)


class FingerprintTest(unittest.TestCase):
    def test_blob_ids_are_line_ending_independent(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'f.txt'
            path.write_bytes(b'hello\r\n')
            crlf = hc.file_fingerprint(path)
            path.write_bytes(b'hello\n')
            self.assertEqual(crlf, hc.file_fingerprint(path))
            self.assertEqual(crlf['git_blob'], 'ce013625030ba8dba906f756967f9e9ca394464a')  # git hash-object of "hello\n"
            self.assertEqual(crlf['lf_sha256'], sha256_bytes(b'hello\n'))
        pins = hc.code_pins()
        self.assertEqual(set(pins), set(hc.PINNED_FILES))
        self.assertEqual(hc.verify_local_lf_sha(), pins['verify_local.py']['lf_sha256'])


if __name__ == '__main__':
    unittest.main()
