"""Offline unit tests and full synthetic 240-cell end-to-end campaign dry-run for Monday blockers M01-M09.

Strictly offline: ZERO paid API calls, ZERO Ollama calls, ZERO Docker calls, ZERO access to reserved manifests.
"""

import json
import math
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

from fg import bench as fg_bench
from fg import runner_fg
from guided_agent.common import read_json, sha256_bytes, sha256_file, sha256_text, write_json
from h import c_plus, firewall, runner_c_plus
from h.monday import ARMS, MODE, SEEDS, MondayIntegrityError, cell_key, digest, file_lease
from h.monday.dispatcher import (
    MondayDispatcher,
    build_freeze_manifest,
    decisions_seal_file,
    preflight_monday,
    queue_state_file,
)
from h.monday.ledger_bridge import (
    H_CODER_CAP,
    MODEL,
    MondayBudgetCoordinator,
    MondayBudgetRefusal,
)
from h.monday.plans import (
    PLAN_PROMPT_SHA256,
    author_or_load_monday_plans,
    verify_plan_bindings,
)
from h.monday.scoring_and_report import (
    MondayLeakageError,
    assert_c_plus_prompt_isolation,
    assert_outcome_free_policy_input,
    assert_outcome_free_runtime_environment,
    build_monday_report,
    reconstruct_b_guard_shadow,
    score_monday_campaign,
)
from h.monday.staging import (
    MondayAuthorizationTicket,
    MondayCohort,
    require_monday_authorization,
    signature,
    stage_monday_cohort,
)

OPERATOR_KEY = b'synthetic-monday-operator-key-32-bytes-minimum!'
SYNTHETIC_DOCKER_IMAGES = {
    'csc2108-judge:0.2.1': 'sha256:' + 'a' * 64,
    'python:3.11-slim-bookworm': 'sha256:' + 'b' * 64,
}
SYNTHETIC_OLLAMA_BIN_SHA = 'c' * 64
SYNTHETIC_GIT = {'head': '656ba4275267725f661a6beeb924e095fb016a39', 'dirty': False, 'dirty_paths': []}


def _synthetic_tasks():
    """20 wholly synthetic tasks matching the 4E / 8M / 8H Monday difficulty shape."""
    tasks = []
    for idx in range(1, 5):
        tasks.append({'task_id': f'syn-easy-{idx:02d}', 'difficulty': 'easy'})
    for idx in range(1, 9):
        tasks.append({'task_id': f'syn-med-{idx:02d}', 'difficulty': 'medium'})
    for idx in range(1, 9):
        tasks.append({'task_id': f'syn-hard-{idx:02d}', 'difficulty': 'hard'})
    return tasks


def _make_prepared_sources(base_dir, tasks):
    """Build four identical synthetic prepared-study roots (one per arm) in a temp directory."""
    sources = {}
    for arm in ARMS:
        root = (base_dir / f'src_{arm.replace("+", "plus").lower()}').resolve()
        for row in tasks:
            tid = row['task_id']
            bundle = root / 'bundles' / tid
            bundle.mkdir(parents=True, exist_ok=True)
            statement = f'Synthetic problem {tid}.\nRead integer n (1 <= n <= 10^5) and output n * 2.\n'
            write_json(bundle / 'task.json', {
                'task_id': tid,
                'version': '1',
                'statement': statement,
                'submission_path': 'solution.py',
            })
            write_json(bundle / 'public_tests.json', {'cases': [{'in': '3\n', 'out': '6\n'}]})
            (bundle / 'check.py').write_text('print("OK")\n', encoding='utf-8')

            judge_task = root / 'judge' / 'tasks' / tid
            pub = judge_task / 'tests' / 'public'
            pub.mkdir(parents=True, exist_ok=True)
            (pub / '01.in').write_text('3\n', encoding='utf-8')
            (pub / '01.out').write_text('6\n', encoding='utf-8')
            write_json(judge_task / 'task.json', {'task_id': tid, 'time_limit_s': 6.0})

            hid = root / 'judge' / 'hidden' / tid
            hid.mkdir(parents=True, exist_ok=True)
            (hid / '01.in').write_text('100\n', encoding='utf-8')
            (hid / '01.out').write_text('200\n', encoding='utf-8')
            (hid / '02.in').write_text('999\n', encoding='utf-8')
            (hid / '02.out').write_text('1998\n', encoding='utf-8')
        sources[arm] = root
    return sources


def _write_manifest_and_ticket(base_dir, tasks, *, key=OPERATOR_KEY, synthetic=True, manifest_sha_override=None):
    manifest_path = (base_dir / 'synthetic_manifest_20.json').resolve()
    write_json(manifest_path, {'schema': 'synthetic-monday-20', 'tasks': tasks})
    msha = manifest_sha_override or sha256_file(manifest_path)
    payload = {
        'mode': MODE,
        'manifest_path': str(manifest_path),
        'manifest_sha256': msha,
        'authorized_by': 'synthetic-test-operator',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'synthetic': synthetic,
    }
    ticket_path = (base_dir / 'monday_ticket.json').resolve()
    write_json(ticket_path, payload | {'signature': signature(payload, key)})
    return manifest_path, MondayAuthorizationTicket(ticket_path)


class ScriptedTransport:
    """Thread-safe deterministic offline transport for synthetic Monday API requests."""

    def __init__(self, *, fail_on_call=None, crash_on_call=None):
        self._lock = threading.Lock()
        self.calls = []
        self.fail_on_call = fail_on_call
        self.crash_on_call = crash_on_call

    def __call__(self, body, timeout):
        with self._lock:
            idx = len(self.calls) + 1
            self.calls.append({'index': idx, 'body': body, 'timeout': timeout})
        if self.crash_on_call == idx:
            raise KeyboardInterrupt('Simulated hard process crash mid-request')
        if self.fail_on_call == idx:
            raise RuntimeError('Simulated transient provider failure')

        system = body['messages'][0]['content']
        user = body['messages'][-1]['content']
        if body['max_completion_tokens'] == 8000 and '## Observations' in system:
            # plan-v1 authoring response (passes guidance.validate('plan', text))
            content = (
                '## Observations\n'
                '1. The input provides a single integer n within standard 64-bit bounds.\n'
                '2. Outputting twice n takes constant time and space.\n\n'
                '## Solution sketch\n'
                '1. Quote: "The input provides a single integer n" — parse n from standard input.\n'
                '2. Quote: "Outputting twice n" — compute and print 2 * n in O(1) time and O(1) space.\n'
            )
            usage = {
                'prompt_tokens': 420,
                'completion_tokens': 110,
                'prompt_tokens_details': {'cached_tokens': 0},
                'completion_tokens_details': {'reasoning_tokens': 30},
            }
        elif body['max_completion_tokens'] == 6000:
            # C+ or G3 replan response
            content = 'KEEP'
            usage = {
                'prompt_tokens': 950,
                'completion_tokens': 65,
                'prompt_tokens_details': {'cached_tokens': 250},
                'completion_tokens_details': {'reasoning_tokens': 40},
            }
        else:
            # Official B or H Stage-2 coder response
            is_later_turn = len(body['messages']) > 2
            content = f'echo turn-{idx} {len(user)}\n'
            usage = {
                'prompt_tokens': 1600 if is_later_turn else 900,
                'completion_tokens': 240 if not is_later_turn else 180,
                'prompt_tokens_details': {'cached_tokens': 700 if is_later_turn else 0},
                'completion_tokens_details': {'reasoning_tokens': 60},
            }

        payload = {
            'id': f'chatcmpl-syn-{idx:05d}',
            'model': MODEL,
            'choices': [{'finish_reason': 'stop', 'message': {'content': content}}],
            'usage': usage,
        }
        return payload, f'req-syn-{idx:05d}', 200


def _stage_fixture(base_dir, *, joint_requests=2500, joint_usd=500.0, allocations=None, transport=None):
    tasks = _synthetic_tasks()
    sources = _make_prepared_sources(base_dir, tasks)
    _, ticket = _write_manifest_and_ticket(base_dir, tasks)
    dest = (base_dir / 'monday_staged').resolve()
    cohort = stage_monday_cohort(
        ticket=ticket,
        operator_key=OPERATOR_KEY,
        sources=sources,
        destination=dest,
        synthetic=True,
    )
    tx = transport if transport is not None else ScriptedTransport()
    alloc = allocations or {'FG': (1300, 260.0), 'H': (1200, 240.0)}
    coord = MondayBudgetCoordinator(
        cohort,
        joint_requests=joint_requests,
        joint_usd=joint_usd,
        allocations=alloc,
        transport=tx,
    )
    coord.initialize()
    return tasks, sources, cohort, coord, tx


# =========================================================================== M01 Tests
class TestM01StagingAndFirewall(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()

    def test_valid_staging_isolates_runtime_from_hidden_and_difficulty(self):
        tasks, _, cohort, _, _ = _stage_fixture(self.base)
        cohort.verify()
        self.assertEqual(len(cohort.task_ids), 20)
        # Runtime binding must contain zero difficulty labels.
        binding_raw = read_json(cohort.binding_path)
        self.assertNotIn('difficulty', json.dumps(binding_raw))
        # Runtime tree must contain zero hidden test folders.
        self.assertFalse(any(p.name == 'hidden' for p in (cohort.root / 'runtime').rglob('*')))
        # Scoring binding must verify hidden suites and carry 4E/8M/8H labels.
        scoring = cohort.scoring_binding()
        self.assertEqual(len(scoring['tasks']), 20)
        self.assertEqual(
            {k: sum(v['difficulty'] == k for v in scoring['tasks'].values()) for k in ('E', 'M', 'H')},
            {'E': 4, 'M': 8, 'H': 8},
        )
        # Public statements match identically across all 4 arms.
        for tid in cohort.task_ids:
            stmts = {cohort.statement(arm, tid) for arm in ARMS}
            self.assertEqual(len(stmts), 1)
        # Direct unapproved entry blocked.
        with self.assertRaises(MondayIntegrityError):
            require_monday_authorization(None, 'C+', tasks[0]['task_id'])
        with self.assertRaises(MondayIntegrityError):
            require_monday_authorization(cohort, 'H', 'unapproved-reserved-99')

    def test_ticket_rejections_and_tamper_detection(self):
        tasks = _synthetic_tasks()
        sources = _make_prepared_sources(self.base, tasks)

        # 1. Wrong manifest SHA-256 rejected
        _, bad_sha_ticket = _write_manifest_and_ticket(
            self.base / 'bad_sha', tasks, manifest_sha_override='0' * 64
        )
        with self.assertRaises(MondayIntegrityError):
            stage_monday_cohort(
                ticket=bad_sha_ticket, operator_key=OPERATOR_KEY, sources=sources,
                destination=(self.base / 'out_bad_sha').resolve(), synthetic=True,
            )

        # 2. Wrong operator signing key rejected
        _, good_ticket = _write_manifest_and_ticket(self.base / 'bad_key', tasks)
        with self.assertRaises(MondayIntegrityError):
            stage_monday_cohort(
                ticket=good_ticket, operator_key=b'wrong-key-of-at-least-32-bytes-length!!', sources=sources,
                destination=(self.base / 'out_bad_key').resolve(), synthetic=True,
            )

        # 3. Non-synthetic ticket with non-approved manifest hash rejected
        _, non_syn_ticket = _write_manifest_and_ticket(self.base / 'non_syn', tasks, synthetic=False)
        with self.assertRaises(MondayIntegrityError):
            stage_monday_cohort(
                ticket=non_syn_ticket, operator_key=OPERATOR_KEY, sources=sources,
                destination=(self.base / 'out_non_syn').resolve(), synthetic=False,
            )

        # 4. Disagreement across prepared source arms rejected
        bad_sources = _make_prepared_sources(self.base / 'mismatch', tasks)
        tid0 = tasks[0]['task_id']
        (bad_sources['G'] / 'judge' / 'hidden' / tid0 / '01.out').write_text('TAMPERED\n', encoding='utf-8')
        _, mm_ticket = _write_manifest_and_ticket(self.base / 'mismatch', tasks)
        with self.assertRaises(MondayIntegrityError):
            stage_monday_cohort(
                ticket=mm_ticket, operator_key=OPERATOR_KEY, sources=bad_sources,
                destination=(self.base / 'out_mismatch').resolve(), synthetic=True,
            )

        # 5. Tampering with a staged runtime bundle fails cohort.verify()
        _, _, cohort, _, _ = _stage_fixture(self.base / 'tamper')
        target = cohort.study('C+') / 'bundles' / tid0 / 'check.py'
        target.write_text('print("TAMPERED")\n', encoding='utf-8')
        with self.assertRaises(MondayIntegrityError):
            cohort.verify()

    def test_dev_firewall_untouched_and_strictly_rejects_reserved_ids(self):
        # Strictly synthetic temporary allowlist & holdout reservation (never reads real reserved files).
        allow_path = self.base / 'dev_allow.json'
        res_path = self.base / 'dev_reserved.json'
        write_json(res_path, {'reserved_task_ids': ['syn-reserved-01', 'syn-reserved-02']})
        write_json(allow_path, {
            'count': 2,
            'tasks': [
                {'task_id': 'syn-consumed-01', 'prepared_artifacts': {}},
                {'task_id': 'syn-reserved-01', 'prepared_artifacts': {}},  # even if listed as consumed!
            ],
        })
        fw = firewall.Firewall(allowlist=allow_path, reservation=res_path)
        fw.require('syn-consumed-01')
        with self.assertRaises(firewall.FirewallError):
            fw.require('syn-reserved-01')
        with self.assertRaises(firewall.FirewallError):
            fw.require('syn-reserved-02')


# =========================================================================== M02 Tests
class TestM02SharedPlansAndCrossLoaders(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()

    def test_author_20_plans_once_cross_validated_by_both_real_loaders(self):
        _, _, cohort, coord, tx = _stage_fixture(self.base)
        bpath, bindings = author_or_load_monday_plans(cohort, coord)

        # Exactly 20 calls total (NOT 40!), all on FG ledger, 0 on H ledger.
        self.assertEqual(len(tx.calls), 20)
        books = coord.rows()
        self.assertEqual(len(books['FG']), 20)
        self.assertEqual(len(books['H']), 0)
        self.assertEqual(bindings['plan_count'], 20)
        self.assertEqual(bindings['cell_binding_count'], 120)
        self.assertEqual(bindings['prompt_sha256'], PLAN_PROMPT_SHA256)

        # All 6 C+/G cells per task bind identically to the same canonical plan & hashes.
        for tid in cohort.task_ids:
            p = bindings['plans'][tid]
            stmt = cohort.statement('G', tid)
            fg_text, fg_tpl, _ = runner_fg._load_plan({'arm': 'G3-replan', 'plan': p['path']}, stmt, tid)
            cp_text, cp_tpl, _ = runner_c_plus.load_plan(Path(p['path']), stmt, tid)
            self.assertEqual(fg_text, cp_text)
            self.assertEqual(fg_tpl, cp_tpl)
            for arm in ('C+', 'G'):
                for seed in SEEDS:
                    cb = bindings['cell_bindings'][cell_key(arm, tid, seed)]
                    self.assertEqual(cb['path'], p['path'])
                    self.assertEqual(cb['artifact_sha256'], p['artifact_sha256'])
                    self.assertEqual(cb['plan_text_sha256'], p['plan_text_sha256'])
                    self.assertEqual(cb['statement_sha256'], p['statement_sha256'])
                    self.assertEqual(cb['prompt_sha256'], PLAN_PROMPT_SHA256)

        # Re-invoking is idempotent: 0 additional transport calls.
        author_or_load_monday_plans(cohort, coord)
        self.assertEqual(len(tx.calls), 20)
        verify_plan_bindings(cohort, coord, bpath)

    def test_plan_hash_drift_rejected_fail_closed(self):
        _, _, cohort, coord, _ = _stage_fixture(self.base)
        bpath, bindings = author_or_load_monday_plans(cohort, coord)
        tid = cohort.task_ids[0]
        plan_file = Path(bindings['plans'][tid]['path'])
        raw = read_json(plan_file)
        raw['text'] = raw['text'] + '\nExtra drifted line.\n'
        write_json(plan_file, raw)
        with self.assertRaises(MondayIntegrityError):
            verify_plan_bindings(cohort, coord, bpath)


# =========================================================================== M03 & M09 Tests
class TestM03M09LedgerBridgeAndFailureIntegrity(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()

    def test_zero_double_billing_replay_and_aligned_input_caps(self):
        _, _, cohort, coord, tx = _stage_fixture(self.base)
        tid = cohort.task_ids[0]
        campaign = '1' * 64
        msgs = c_plus.frontier_messages(cohort.statement('C+', tid), '## Observations\n1. a\n\n## Solution sketch\n1. b\n')

        # First C+ call hits transport once.
        r1 = coord.request(
            arm='C+', task=tid, seed=2108, turn=1, attempt=1, campaign=campaign,
            messages=msgs, effort='medium', cap=6000, timeout=300,
        )
        self.assertFalse(r1['cache_hit'])
        self.assertEqual(len(tx.calls), 1)

        # Identical replay on resume does NOT re-bill or hit transport.
        r2 = coord.request(
            arm='C+', task=tid, seed=2108, turn=1, attempt=2, campaign=campaign,
            messages=msgs, effort='medium', cap=6000, timeout=300,
        )
        self.assertTrue(r2['cache_hit'])
        self.assertEqual(r2['new_spend_usd'], 0.0)
        self.assertEqual(r2['new_reservation_usd'], 0.0)
        self.assertEqual(len(tx.calls), 1)

        # Divergent body on the same C+ slot is refused fail-closed (never re-bills blindly).
        alt_msgs = [msgs[0], {'role': 'user', 'content': msgs[1]['content'] + ' EXTRA'}]
        with self.assertRaises(MondayIntegrityError):
            coord.request(
                arm='C+', task=tid, seed=2108, turn=1, attempt=2, campaign=campaign,
                messages=alt_msgs, effort='medium', cap=6000, timeout=300,
            )

        # Input safety cap alignment disclosure (H aligned to 240k chars like B; C+/G at 60k).
        disc = coord.disclosure()
        self.assertEqual(disc['input_char_caps']['B'], H_CODER_CAP)
        self.assertEqual(disc['input_char_caps']['H'], H_CODER_CAP)
        self.assertEqual(disc['input_char_caps']['C+'], 60000)
        self.assertEqual(disc['input_char_caps']['G'], 60000)

        # Fresh coordinator verifying H accepts 70k chars (> dev 60k, <= 240k) while C+ rejects 70k.
        _, _, cohort2, coord2, _ = _stage_fixture(self.base / 'cap_check')
        big_msg = [{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'x' * 70000}]
        h_ok = coord2.request(
            arm='H', task=tid, seed=2108, turn=1, attempt=1, campaign=campaign,
            messages=big_msg, effort='medium', cap=8000, timeout=180,
        )
        self.assertEqual(h_ok['state'], 'completed')
        with self.assertRaises(MondayBudgetRefusal):
            coord2.request(
                arm='C+', task=tid, seed=2108, turn=1, attempt=1, campaign=campaign,
                messages=big_msg, effort='medium', cap=6000, timeout=300,
            )

    def test_orphan_pending_reservation_detected_and_reconciled(self):
        crash_tx = ScriptedTransport(crash_on_call=1)
        _, _, cohort, coord, _ = _stage_fixture(self.base, transport=crash_tx)
        tid = cohort.task_ids[0]
        campaign = '2' * 64
        with self.assertRaises(KeyboardInterrupt):
            coord.request(
                arm='B', task=tid, seed=2108, turn=1, attempt=1, campaign=campaign,
                messages=[{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'go'}],
                effort='medium', cap=8000, timeout=180,
            )

        # Fresh coordinator detects the orphan 'reserved' slot fail-closed.
        fresh = MondayBudgetCoordinator(
            cohort, joint_requests=2500, joint_usd=500.0,
            allocations={'FG': (1300, 260.0), 'H': (1200, 240.0)},
            transport=ScriptedTransport(),
        )
        with self.assertRaises(MondayIntegrityError):
            fresh.verify()

        slot = fresh._slot('B', tid, 2108, 1)
        fresh.reconcile_aborted(slot, evidence='operator verified request never settled with provider')
        fresh.verify()
        summary = fresh.summary()
        self.assertEqual(summary['lanes']['FG']['aborted'], 1)
        self.assertGreater(summary['lanes']['FG']['conservative_usd'], 0.0)

    def test_forced_ledger_refusal_halts_dispatcher_cleanly(self):
        # Allow 20 plan calls on FG, but only 1 request on H so the second H/C+ API call refuses!
        _, _, cohort, coord, _ = _stage_fixture(
            self.base, joint_requests=30, joint_usd=50.0, allocations={'FG': (29, 45.0), 'H': (1, 5.0)}
        )
        bpath, _ = author_or_load_monday_plans(cohort, coord)
        fpath, _ = build_freeze_manifest(
            cohort, coord, plan_bindings_path=bpath,
            docker_images=SYNTHETIC_DOCKER_IMAGES,
            ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST,
            ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT,
        )

        def _exec_b(ctx):
            (ctx.cell_dir / 'submission.py').write_text('print(2)\n', encoding='utf-8')
            return {'terminal_status': 'completed', 'exit_status': 'Submitted',
                    'submission_sha256': sha256_file(ctx.cell_dir / 'submission.py'), 'wall_seconds': 0.5}

        def _exec_gpu(ctx):
            if ctx.arm in ('C+', 'H'):
                cap = 6000 if ctx.arm == 'C+' else 8000
                timeout = 300 if ctx.arm == 'C+' else 180
                ctx.coordinator.request(
                    arm=ctx.arm, task=ctx.task_id, seed=ctx.seed, turn=1, attempt=ctx.attempt,
                    campaign=ctx.campaign_sha256,
                    messages=[{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'go'}],
                    effort='medium', cap=cap, timeout=timeout,
                )
            (ctx.cell_dir / 'submission.py').write_text('print(2)\n', encoding='utf-8')
            res = {'terminal_status': 'completed', 'exit_status': 'Submitted',
                   'submission_sha256': sha256_file(ctx.cell_dir / 'submission.py'), 'wall_seconds': 0.5}
            if ctx.plan_binding:
                res['plan_artifact_sha256'] = ctx.plan_binding['artifact_sha256']
            return res

        disp = MondayDispatcher(
            cohort, coord, fpath,
            executors={'B': _exec_b, 'C+': _exec_gpu, 'G': _exec_gpu, 'H': _exec_gpu},
            parallel_lanes=False,
        )
        with self.assertRaises(MondayBudgetRefusal):
            disp.run()

        self.assertTrue(coord.halt_path.is_file())
        qstate = read_json(queue_state_file(cohort))
        self.assertEqual(qstate['status'], 'halted')
        self.assertFalse(decisions_seal_file(cohort).exists())


# =========================================================================== M04 Tests
class TestM04LeakageSentinel(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()

    def test_policy_input_sentinel_accepts_clean_and_blocks_leaks(self):
        clean_input = {
            'exit_status': 'Submitted',
            'submission_sha256': 'a' * 64,
            'actions': 2,
            'repairs': 0,
            'elapsed_seconds': 14.2,
            'inference_seconds': 11.8,
            'first_reply_tokens': 312,
            'public_checks': [{'action_index': 2, 'status': 'passed', 'passed': 2, 'total': 2, 'source_sha256': 'a' * 64}],
            'truncations': 0,
            'format_errors': 0,
            'public_failures': 0,
            'public_hash_mismatches': 0,
            'ast_features': {'max_loop_depth': 1, 'max_constraint_log10': 5.0},
        }
        self.assertTrue(assert_outcome_free_policy_input(clean_input, forbidden_values=['syn-hard-01', 'hard']))

        for bad in (
            clean_input | {'difficulty': 'hard'},
            clean_input | {'task_id': 'syn-hard-01'},
            clean_input | {'hidden_pass': True},
            clean_input | {'local_verify': {'hidden_verdict': 'pass'}},
            clean_input | {'escalation_reason': 'leaked syn-hard-01 token'},
        ):
            with self.assertRaises(MondayLeakageError):
                assert_outcome_free_policy_input(bad, forbidden_values=['syn-hard-01'])

    def test_c_plus_prompt_isolation_and_runtime_environment_check(self):
        _, _, cohort, coord, _ = _stage_fixture(self.base)
        bpath, _ = author_or_load_monday_plans(cohort, coord)
        _, manifest = build_freeze_manifest(
            cohort, coord, plan_bindings_path=bpath,
            docker_images=SYNTHETIC_DOCKER_IMAGES,
            ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST,
            ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT,
        )
        tid = cohort.task_ids[0]
        stmt = cohort.statement('C+', tid)
        plan = '## Observations\n1. Simple.\n\n## Solution sketch\n1. Print 2*n.\n'
        good_msgs = c_plus.frontier_messages(stmt, plan)
        self.assertTrue(assert_c_plus_prompt_isolation(good_msgs, statement=stmt, plan_text=plan))
        with self.assertRaises(MondayLeakageError):
            assert_c_plus_prompt_isolation(
                [good_msgs[0], {'role': 'user', 'content': good_msgs[1]['content'] + '\nTraceback: WA'}],
                statement=stmt, plan_text=plan,
            )

        audit = assert_outcome_free_runtime_environment(
            cohort, manifest,
            policy_inputs=[{'actions': 2, 'repairs': 0, 'elapsed_seconds': 10.0}],
            c_plus_messages=[{'messages': good_msgs, 'statement': stmt, 'plan_text': plan}],
            forbidden_values=list(cohort.task_ids),
        )
        self.assertTrue(audit['ok'])

        # Inject a forbidden hidden folder inside runtime -> caught fail-closed!
        (cohort.root / 'runtime' / 'h' / 'hidden').mkdir(parents=True)
        with self.assertRaises(MondayIntegrityError):
            assert_outcome_free_runtime_environment(cohort, manifest)


# =========================================================================== M07 B-Guard Shadow Tests
class TestM07BGuardShadowFourCases(unittest.TestCase):
    def test_all_four_b_guard_shadow_cases(self):
        suite_sha = 'f' * 64
        scoring_binding = {
            'tasks': {
                't_nonfire': {'difficulty': 'H', 'hidden_suite_sha256': suite_sha},
                't_exact': {'difficulty': 'E', 'hidden_suite_sha256': suite_sha},
                't_recover': {'difficulty': 'M', 'hidden_suite_sha256': suite_sha},
                't_unrec': {'difficulty': 'M', 'hidden_suite_sha256': suite_sha},
            }
        }

        def _row(task, turn, pt, ct, ot, rt=20, finish='stop'):
            return {
                'arm': 'B', 'task_id': task, 'seed': 2108, 'turn': turn, 'state': 'completed',
                'finish_reason': finish, 'bound_usd_conservative': 0.5,
                'usage': {
                    'prompt_tokens': pt, 'completion_tokens': ot,
                    'prompt_tokens_details': {'cached_tokens': ct},
                    'completion_tokens_details': {'reasoning_tokens': rt},
                },
            }

        code_exact = b'print(int(input()) * 2)\n'
        sha_exact = sha256_bytes(code_exact)

        code_a2_rec = b'n = int(input())\nprint(n + n)\n'
        sha_a2_rec = sha256_bytes(code_a2_rec)
        code_final_rec = b'n = int(input())\nprint(n * 3)\n'  # turn-3 edit broke it!
        sha_final_rec = sha256_bytes(code_final_rec)

        code_a2_unrec = b'print(42)\n'
        sha_a2_unrec = sha256_bytes(code_a2_unrec)
        code_final_unrec = b'print(99)\n'
        sha_final_unrec = sha256_bytes(code_final_unrec)

        b_cells = {
            # Case 1: Non-fire (turn1_tokens=1500 > 1024)
            cell_key('B', 't_nonfire', 2108): {
                'arm': 'B', 'task_id': 't_nonfire', 'seed': 2108, 'cell_dir': '.',
                'submission_sha256': sha_exact,
                'calls': [],
                'public_checks': [{'action_index': 2, 'authoritative': True, 'status': 'passed',
                                   'passed': 1, 'total': 1, 'source_sha256': sha_exact}],
                'raw': {'repairs_at_action2': 0},
            },
            # Case 2: Fire + exact Action-2 == final SHA
            cell_key('B', 't_exact', 2108): {
                'arm': 'B', 'task_id': 't_exact', 'seed': 2108, 'cell_dir': '.',
                'submission_sha256': sha_exact,
                'calls': [],
                'public_checks': [{'action_index': 2, 'authoritative': True, 'status': 'passed',
                                   'passed': 1, 'total': 1, 'source_sha256': sha_exact}],
                'raw': {'repairs_at_action2': 0},
            },
            # Case 3: Fire + mismatch + verified Turn-1 heredoc recovery + offline rescore
            cell_key('B', 't_recover', 2108): {
                'arm': 'B', 'task_id': 't_recover', 'seed': 2108, 'cell_dir': '.',
                'submission_sha256': sha_final_rec,
                'calls': [],
                'public_checks': [{'action_index': 2, 'authoritative': True, 'status': 'passed',
                                   'passed': 1, 'total': 1, 'source_sha256': sha_a2_rec}],
                'raw': {
                    'repairs_at_action2': 0,
                    'trajectory_events': [
                        {'action': 1, 'command': "cat <<'EOF' > /workspace/solution.py\nn = int(input())\nprint(n + n)\nEOF"},
                        {'action': 2, 'command': 'python -I /public/check.py'},
                    ],
                },
            },
            # Case 4: Fire + mismatch + unrecoverable dynamic command -> unresolved_mismatch
            cell_key('B', 't_unrec', 2108): {
                'arm': 'B', 'task_id': 't_unrec', 'seed': 2108, 'cell_dir': '.',
                'submission_sha256': sha_final_unrec,
                'calls': [],
                'public_checks': [{'action_index': 2, 'authoritative': True, 'status': 'passed',
                                   'passed': 1, 'total': 1, 'source_sha256': sha_a2_unrec}],
                'raw': {
                    'repairs_at_action2': 0,
                    'trajectory_events': [
                        {'action': 1, 'command': 'python3 -c "open(\'/workspace/solution.py\', \'w\').write(chr(120))"'},
                        {'action': 2, 'command': 'python -I /public/check.py'},
                    ],
                },
            },
        }

        b_scores = {
            cell_key('B', 't_nonfire', 2108): {
                'hidden_status': 'pass', 'hidden_pass': True,
                'verdict': {'task_id': 't_nonfire', 'suite': 'hidden', 'status': 'pass',
                            'code_sha256': sha_exact, 'tests_sha256': suite_sha},
            },
            cell_key('B', 't_exact', 2108): {
                'hidden_status': 'pass', 'hidden_pass': True,
                'verdict': {'task_id': 't_exact', 'suite': 'hidden', 'status': 'pass',
                            'code_sha256': sha_exact, 'tests_sha256': suite_sha},
            },
            cell_key('B', 't_recover', 2108): {
                'hidden_status': 'candidate_failure', 'hidden_pass': False,
                'verdict': {'task_id': 't_recover', 'suite': 'hidden', 'status': 'candidate_failure',
                            'code_sha256': sha_final_rec, 'tests_sha256': suite_sha},
            },
            cell_key('B', 't_unrec', 2108): {
                'hidden_status': 'pass', 'hidden_pass': True,
                'verdict': {'task_id': 't_unrec', 'suite': 'hidden', 'status': 'pass',
                            'code_sha256': sha_final_unrec, 'tests_sha256': suite_sha},
            },
        }

        b_ledger = {
            cell_key('B', 't_nonfire', 2108): [_row('t_nonfire', 1, 900, 0, 1500), _row('t_nonfire', 2, 1200, 500, 120), _row('t_nonfire', 3, 1500, 800, 100)],
            cell_key('B', 't_exact', 2108): [_row('t_exact', 1, 900, 0, 300), _row('t_exact', 2, 1200, 500, 100), _row('t_exact', 3, 1500, 900, 80)],
            cell_key('B', 't_recover', 2108): [_row('t_recover', 1, 900, 0, 400), _row('t_recover', 2, 1200, 500, 100), _row('t_recover', 3, 1500, 900, 200)],
            cell_key('B', 't_unrec', 2108): [_row('t_unrec', 1, 900, 0, 350), _row('t_unrec', 2, 1200, 500, 100), _row('t_unrec', 3, 1500, 900, 200)],
        }

        rescored_calls = []

        def _offline_scorer(task_id, source_bytes, *, hidden_suite_sha256, judge_root):
            rescored_calls.append((task_id, sha256_bytes(source_bytes)))
            return {
                'task_id': task_id,
                'suite': 'hidden',
                'status': 'pass' if source_bytes == code_a2_rec else 'candidate_failure',
                'code_sha256': sha256_bytes(source_bytes),
                'tests_sha256': hidden_suite_sha256,
            }

        out = reconstruct_b_guard_shadow(
            b_cells, b_scores, scoring_binding, b_ledger,
            hidden_scorer=_offline_scorer, judge_root=Path('.'),
        )
        summary = out['summary']
        cells = out['cells']

        self.assertEqual(summary['non_fire'], 1)
        self.assertEqual(summary['fire_exact_match'], 1)
        self.assertEqual(summary['fire_recovered_rescored'], 1)
        self.assertEqual(summary['unresolved_mismatch'], 1)
        # Only Case 3 invoked offline hidden rescoring!
        self.assertEqual(rescored_calls, [('t_recover', sha_a2_rec)])

        # Case 1: non-fire charges all 3 calls
        c1 = cells[cell_key('B', 't_nonfire', 2108)]
        self.assertEqual(c1['shadow_case'], 'non_fire')
        self.assertEqual(c1['costs']['requests'], 3)
        self.assertTrue(c1['shadow_pass'])

        # Case 2: fire + exact match charges first 2 calls & reuses verdict
        c2 = cells[cell_key('B', 't_exact', 2108)]
        self.assertEqual(c2['shadow_case'], 'fire_exact_match')
        self.assertEqual(c2['costs']['requests'], 2)
        self.assertEqual(c2['verdict_source'], 'exact_sha_reuse')
        self.assertTrue(c2['shadow_pass'])

        # Case 3: recovered Action-2 bytes PASSED even though final B FAILED!
        c3 = cells[cell_key('B', 't_recover', 2108)]
        self.assertEqual(c3['shadow_case'], 'fire_recovered_rescored')
        self.assertEqual(c3['recovery_method'], 'turn1_heredoc_recovery')
        self.assertEqual(c3['costs']['requests'], 2)
        self.assertTrue(c3['shadow_pass'])

        # Case 4: unrecoverable bytes -> explicitly unresolved_mismatch (NEVER imputes final B's True!)
        c4 = cells[cell_key('B', 't_unrec', 2108)]
        self.assertEqual(c4['shadow_case'], 'unresolved_mismatch')
        self.assertEqual(c4['shadow_status'], 'unresolved_mismatch')
        self.assertIsNone(c4['shadow_pass'])
        self.assertIsNone(c4['wall_seconds'])
        self.assertFalse(c4['latency_available'])


# =========================================================================== Full 240-Cell Synthetic Dry-Run
class TestM05M06M08Full240CellSyntheticDryRun(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()

    def test_full_240_cell_end_to_end_crash_resume_scoring_and_report(self):
        tasks, _, cohort, coord, tx = _stage_fixture(self.base)
        diff_map = {row['task_id']: row['difficulty'] for row in tasks}

        # 1. M02: Author 20 shared plan-v1 artifacts once (20 calls total).
        bpath, plan_bindings = author_or_load_monday_plans(cohort, coord)
        self.assertEqual(len(tx.calls), 20)

        # 2. M06: Build freeze manifest & pass strict preflight.
        fpath, manifest = build_freeze_manifest(
            cohort, coord, plan_bindings_path=bpath, selected_h_policy='H-P',
            docker_images=SYNTHETIC_DOCKER_IMAGES,
            ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST,
            ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT,
        )
        preflight = preflight_monday(cohort, coord, fpath)
        self.assertTrue(preflight['ok'])
        self.assertEqual(preflight['total_cells'], 240)
        self.assertEqual(preflight['api_lane_cells'], 60)
        self.assertEqual(preflight['gpu_lane_cells'], 180)

        # Shared synthetic state for Part 1 crash & Part 2 resume
        stop_file = self.base / 'STOP_MID_CAMPAIGN'
        completed_counter = {'n': 0}
        counter_lock = threading.Lock()
        injected_retries = {'c_plus_done': False, 'h_done': False}
        observed_h_policy_inputs = []
        observed_c_plus_messages = []
        io_lock = threading.Lock()

        code_pass_a = b'n = int(input())\nprint(n * 2)\n'
        code_pass_b = b'n = int(input())\nprint(n + n)\n'
        code_fail = b'n = int(input())\nprint(n * 3)\n'

        def _maybe_trigger_mid_crash():
            with counter_lock:
                completed_counter['n'] += 1
                if completed_counter['n'] == 115 and not stop_file.exists():
                    stop_file.write_text('crash at cell 115\n', encoding='utf-8')

        def _exec_b(ctx):
            time.sleep(0.002)
            diff = diff_map[ctx.task_id]
            slots = []
            calls = []
            # 3-turn official B run (with prompt-cache growth across turns)
            for turn in (1, 2, 3):
                msgs = [
                    {'role': 'system', 'content': 'frozen-v6 system'},
                    {'role': 'user', 'content': f'B {ctx.task_id} s{ctx.seed} turn {turn}'},
                ]
                if turn > 1:
                    msgs.append({'role': 'assistant', 'content': f'prev turn {turn - 1}'})
                receipt = ctx.coordinator.request(
                    arm='B', task=ctx.task_id, seed=ctx.seed, turn=turn, attempt=ctx.attempt,
                    campaign=ctx.campaign_sha256, messages=msgs, effort='medium', cap=8000, timeout=180,
                )
                slots.append(receipt['request_slot'])
                calls.append(receipt)

            # Cover all 4 B-Guard cases across the 60 B cells:
            # - syn-med-01@2108: fire + SHA mismatch + heredoc recoverable (Action-2 passes, final fails)
            # - syn-med-02@2108: fire + SHA mismatch + unrecoverable -> unresolved_mismatch
            # - hard tasks on seed 2110: non-fire (repairs_at_action2 = 1)
            # - all others: fire + exact Action-2 == final SHA match
            if ctx.task_id == 'syn-med-01' and ctx.seed == 2108:
                final_bytes = code_fail
                a2_sha = sha256_bytes(code_pass_b)
                repairs_a2 = 0
                events = [{'action': 1, 'command': "cat <<'EOF' > /workspace/solution.py\nn = int(input())\nprint(n + n)\nEOF"}]
            elif ctx.task_id == 'syn-med-02' and ctx.seed == 2108:
                final_bytes = code_pass_a
                a2_sha = sha256_bytes(code_pass_b)
                repairs_a2 = 0
                events = [{'action': 1, 'command': 'python3 -c "write_dynamic()"'}]
            elif diff == 'hard' and ctx.seed == 2110:
                final_bytes = code_pass_a if ctx.task_id != 'syn-hard-08' else code_fail
                a2_sha = sha256_bytes(final_bytes)
                repairs_a2 = 1
                events = []
            else:
                final_bytes = code_pass_a if ctx.task_id != 'syn-hard-08' else code_fail
                a2_sha = sha256_bytes(final_bytes)
                repairs_a2 = 0
                events = []

            sub_path = ctx.cell_dir / 'submission.py'
            sub_path.write_bytes(final_bytes)
            _maybe_trigger_mid_crash()
            return {
                'terminal_status': 'completed',
                'exit_status': 'Submitted',
                'submission_sha256': sha256_bytes(final_bytes),
                'wall_seconds': 14.0 if diff != 'hard' else 26.0,
                'local_inference_seconds': 0.0,
                'api_wait_seconds': 6.0,
                'repairs_at_action2': repairs_a2,
                'public_checks': [{
                    'action_index': 2, 'authoritative': True, 'status': 'passed',
                    'passed': 1, 'total': 1, 'source_sha256': a2_sha,
                }],
                'trajectory_events': events,
                'ledger_slots': slots,
                'calls': calls,
            }

        def _exec_c_plus(ctx):
            time.sleep(0.002)
            # Inject 1 retryable docker_transport fault on first attempt of syn-med-03@2108
            if ctx.task_id == 'syn-med-03' and ctx.seed == 2108 and not injected_retries['c_plus_done']:
                injected_retries['c_plus_done'] = True
                return {
                    'terminal_status': 'infra_error',
                    'exit_status': 'infra_error',
                    'error_category': 'docker_transport',
                    'error': 'Simulated transient docker transport reset',
                    'wall_seconds': 4.0,
                    'local_inference_seconds': 2.0,
                }
            diff = diff_map[ctx.task_id]
            stmt = ctx.cohort.statement('C+', ctx.task_id)
            plan_text = read_json(Path(ctx.plan_binding['path']))['text']
            slots = []
            calls = []
            if diff != 'easy':
                msgs = c_plus.frontier_messages(stmt, plan_text)
                with io_lock:
                    observed_c_plus_messages.append({'messages': msgs, 'statement': stmt, 'plan_text': plan_text})
                receipt = ctx.coordinator.request(
                    arm='C+', task=ctx.task_id, seed=ctx.seed, turn=1, attempt=ctx.attempt,
                    campaign=ctx.campaign_sha256, messages=msgs, effort='medium', cap=6000, timeout=300,
                )
                slots.append(receipt['request_slot'])
                calls.append(receipt)
            final_bytes = code_pass_a if diff != 'hard' else code_fail
            (ctx.cell_dir / 'submission.py').write_bytes(final_bytes)
            _maybe_trigger_mid_crash()
            return {
                'terminal_status': 'completed',
                'exit_status': 'Submitted',
                'submission_sha256': sha256_bytes(final_bytes),
                'plan_artifact_sha256': ctx.plan_binding['artifact_sha256'],
                'c_plus': {'decision': 'KEEP' if slots else None, 'error_category': None},
                'wall_seconds': 45.0 if diff != 'easy' else 18.0,
                'local_inference_seconds': 22.0 if diff != 'easy' else 9.0,
                'api_wait_seconds': 2.5 if slots else 0.0,
                'ledger_slots': slots,
                'calls': calls,
            }

        def _exec_g(ctx):
            time.sleep(0.002)
            diff = diff_map[ctx.task_id]
            slots = []
            calls = []
            if diff != 'easy':
                msgs = [
                    {'role': 'system', 'content': 'G3-replan-v1 system'},
                    {'role': 'user', 'content': f'G3 replan {ctx.task_id} s{ctx.seed}'},
                ]
                receipt = ctx.coordinator.request(
                    arm='G', task=ctx.task_id, seed=ctx.seed, turn=1, attempt=ctx.attempt,
                    campaign=ctx.campaign_sha256, messages=msgs, effort='medium', cap=6000, timeout=300,
                )
                slots.append(receipt['request_slot'])
                calls.append(receipt)
            final_bytes = code_pass_a if diff != 'hard' or ctx.seed == 2108 else code_fail
            (ctx.cell_dir / 'submission.py').write_bytes(final_bytes)
            _maybe_trigger_mid_crash()
            return {
                'terminal_status': 'completed',
                'exit_status': 'Submitted',
                'submission_sha256': sha256_bytes(final_bytes),
                'plan_artifact_sha256': ctx.plan_binding['artifact_sha256'],
                'wall_seconds': 52.0 if diff != 'easy' else 20.0,
                'local_inference_seconds': 26.0 if diff != 'easy' else 10.0,
                'api_wait_seconds': 3.0 if slots else 0.0,
                'ledger_slots': slots,
                'calls': calls,
            }

        def _exec_h(ctx):
            time.sleep(0.002)
            # Inject 1 retryable ollama_connection_reset on first attempt of syn-hard-01@2108
            if ctx.task_id == 'syn-hard-01' and ctx.seed == 2108 and not injected_retries['h_done']:
                injected_retries['h_done'] = True
                return {
                    'terminal_status': 'infra_error',
                    'exit_status': 'infra_error',
                    'error_category': 'ollama_connection_reset',
                    'error': 'Simulated Ollama WinError 10054 reset',
                    'wall_seconds': 5.0,
                    'local_inference_seconds': 3.5,
                }
            diff = diff_map[ctx.task_id]
            local_accept = diff == 'easy' or (diff == 'medium' and ctx.task_id in ('syn-med-01', 'syn-med-02'))
            policy_input = {
                'exit_status': 'Submitted' if local_accept else 'Escalated',
                'submission_sha256': sha256_bytes(code_pass_a) if local_accept else None,
                'actions': 2 if local_accept else 3,
                'repairs': 0,
                'elapsed_seconds': 16.0 if local_accept else 28.0,
                'inference_seconds': 13.0 if local_accept else 21.0,
                'first_reply_tokens': 280 if local_accept else 640,
                'public_checks': [{
                    'action_index': 2, 'authoritative': True,
                    'status': 'passed' if local_accept else 'failed',
                    'passed': 1 if local_accept else 0, 'total': 1,
                    'source_sha256': sha256_bytes(code_pass_a),
                }],
                'truncations': 0,
                'format_errors': 0,
                'public_failures': 0 if local_accept else 1,
                'public_hash_mismatches': 0,
            }
            assert_outcome_free_policy_input(policy_input, forbidden_values=list(cohort.task_ids))
            with io_lock:
                observed_h_policy_inputs.append(policy_input)

            slots = []
            calls = []
            guard_fired = False
            if local_accept:
                final_bytes = code_pass_a
                stage2_entered = False
                accepted_stage = 'local'
                exit_status = 'Submitted'
                wall_s = 16.0
                api_wait = 0.0
            else:
                stage2_entered = True
                accepted_stage = 'frontier'
                # Guarded early stop on 2 turns for medium; 3 turns for hard
                turns = (1, 2) if diff == 'medium' else (1, 2, 3)
                guard_fired = len(turns) == 2
                exit_status = 'GuardedEarlyStop' if guard_fired else 'Submitted'
                for turn in turns:
                    msgs = [
                        {'role': 'system', 'content': 'frozen-v6 system'},
                        {'role': 'user', 'content': f'H stage2 {ctx.task_id} s{ctx.seed} turn {turn}'},
                    ]
                    if turn > 1:
                        msgs.append({'role': 'assistant', 'content': f'prev {turn - 1}'})
                    receipt = ctx.coordinator.request(
                        arm='H', task=ctx.task_id, seed=ctx.seed, turn=turn, attempt=ctx.attempt,
                        campaign=ctx.campaign_sha256, messages=msgs, effort='medium', cap=8000, timeout=180,
                    )
                    slots.append(receipt['request_slot'])
                    calls.append(receipt)
                final_bytes = code_pass_a if ctx.task_id != 'syn-hard-08' else code_fail
                wall_s = 38.0 if guard_fired else 50.0
                api_wait = 3.5 if guard_fired else 6.0

            (ctx.cell_dir / 'submission.py').write_bytes(final_bytes)
            _maybe_trigger_mid_crash()
            return {
                'terminal_status': 'completed',
                'exit_status': exit_status,
                'accepted_stage': accepted_stage,
                'stage2_entered': stage2_entered,
                'frontier_guard_fired': guard_fired,
                'submission_sha256': sha256_bytes(final_bytes),
                'wall_seconds': wall_s,
                'local_inference_seconds': policy_input['inference_seconds'],
                'api_wait_seconds': api_wait,
                'h_stages': {
                    'v1_triggered': local_accept,
                    'v1_verification_seconds': 0.15 if local_accept else 0.0,
                    'v2_triggered': diff == 'medium' and not local_accept,
                    'v2_verification_seconds': 0.35 if (diff == 'medium' and not local_accept) else 0.0,
                    'reasoning_assist_calls': 0,
                    'reasoning_assist_seconds': 0.0,
                    'reasoning_assist_cold_usd': 0.0,
                    'reasoning_assist_cached_usd': 0.0,
                },
                'ledger_slots': slots,
                'calls': calls,
            }

        executors = {'B': _exec_b, 'C+': _exec_c_plus, 'G': _exec_g, 'H': _exec_h}

        # 3. Part 1: Run until mid-campaign stop around cell 115!
        disp1 = MondayDispatcher(cohort, coord, fpath, executors=executors, stop_file=stop_file, parallel_lanes=True)
        res1 = disp1.run()
        self.assertEqual(res1['status'], 'stopped')
        self.assertGreaterEqual(res1['completed_cells'], 110)
        self.assertLess(res1['completed_cells'], 240)
        self.assertEqual(res1['max_concurrent_gpu'], 1)
        self.assertFalse(decisions_seal_file(cohort).exists())

        # Also simulate an interrupted mid-cell B run that already paid Turn 1 in the ledger before crashing!
        qstate = read_json(queue_state_file(cohort))
        pending_b = next(k for k, v in qstate['cells'].items() if v['arm'] == 'B' and v['state'] == 'pending')
        _, pb_task, pb_seed = pending_b.split('/')
        pb_seed = int(pb_seed)
        prepaid = coord.request(
            arm='B', task=pb_task, seed=pb_seed, turn=1, attempt=1, campaign=manifest['campaign_sha256'],
            messages=[
                {'role': 'system', 'content': 'frozen-v6 system'},
                {'role': 'user', 'content': f'B {pb_task} s{pb_seed} turn 1'},
            ],
            effort='medium', cap=8000, timeout=180,
        )
        self.assertFalse(prepaid['cache_hit'])
        qstate['cells'][pending_b]['state'] = 'running'
        qstate['cells'][pending_b]['attempts'] = 1
        write_json(queue_state_file(cohort), qstate)
        calls_before_resume = len(tx.calls)

        # 4. Part 2: Remove STOP file and cleanly resume to 240/240!
        stop_file.unlink()
        disp2 = MondayDispatcher(cohort, coord, fpath, executors=executors, stop_file=stop_file, parallel_lanes=True)
        res2 = disp2.run()

        self.assertEqual(res2['status'], 'completed')
        self.assertEqual(res2['completed_cells'], 240)
        self.assertEqual(res2['total_cells'], 240)
        self.assertEqual(res2['max_concurrent_gpu'], 1)
        self.assertTrue(disp1.concurrent_api_and_gpu_observed or disp2.concurrent_api_and_gpu_observed)
        self.assertTrue(decisions_seal_file(cohort).is_file())

        # Verify all 240 judge namespaces are strictly unique in persisted queue state.
        final_q = read_json(queue_state_file(cohort))
        namespaces = {entry['judge_namespace'] for entry in final_q['cells'].values()}
        self.assertEqual(len(namespaces), 240)
        self.assertEqual(sum(e['infra_retries'] for e in final_q['cells'].values()), 2)

        # Verify ZERO duplicate API charges across the crash/resume boundary!
        books = coord.rows()
        all_slots = [r['request_slot'] for r in books['FG']] + [r['request_slot'] for r in books['H']]
        self.assertEqual(len(all_slots), len(set(all_slots)))
        self.assertEqual(len(tx.calls), len(all_slots))
        self.assertGreater(len(tx.calls), calls_before_resume)
        # Verify the interrupted B cell replayed Turn 1 at $0 (cache_hit=True)!
        pb_result = read_json(Path(final_q['cells'][pending_b]['result_path']))
        self.assertTrue(pb_result['calls'][0]['cache_hit'])
        self.assertEqual(pb_result['calls'][0]['new_spend_usd'], 0.0)

        # 5. M04: Full runtime provenance audit
        m04 = assert_outcome_free_runtime_environment(
            cohort, manifest,
            policy_inputs=observed_h_policy_inputs,
            c_plus_messages=observed_c_plus_messages,
            forbidden_values=list(cohort.task_ids),
        )
        self.assertTrue(m04['ok'])
        self.assertEqual(m04['policy_inputs_checked'], 60)

        # 6. M07: Offline manifest-bound hidden scoring + read-only B-Guard shadow
        def _offline_hidden_scorer(task_id, source_bytes, *, hidden_suite_sha256, judge_root):
            passed = source_bytes in (code_pass_a, code_pass_b)
            return {
                'task_id': task_id,
                'suite': 'hidden',
                'status': 'pass' if passed else 'candidate_failure',
                'passed': 2 if passed else 0,
                'total': 2,
                'code_sha256': sha256_bytes(source_bytes),
                'tests_sha256': hidden_suite_sha256,
            }

        scores_path, scores_doc = score_monday_campaign(cohort, coord, fpath, hidden_scorer=_offline_hidden_scorer)
        self.assertEqual(scores_doc['total_cells'], 240)
        sh_sum = scores_doc['b_guard_shadow']['summary']
        self.assertEqual(sh_sum['total'], 60)
        self.assertGreaterEqual(sh_sum['non_fire'], 1)
        self.assertGreaterEqual(sh_sum['fire_exact_match'], 1)
        self.assertEqual(sh_sum['fire_recovered_rescored'], 1)
        self.assertEqual(sh_sum['unresolved_mismatch'], 1)

        # 7. M08: Full cross-ledger reconciliation & unified report
        _, report = build_monday_report(cohort, coord, fpath, scores_path)
        recon = report['ledger_reconciliation']
        self.assertTrue(recon['reconciled_ok'])
        self.assertEqual(recon['unaccounted_ledger_rows'], [])
        self.assertEqual(recon['plan_v1_physical_calls'], 20)
        self.assertGreaterEqual(recon['replay_requests'], 1)
        self.assertEqual(recon['operational_retries_total'], 2)

        # Cold vs 3-seed amortized upfront plan sharing math:
        # C+ and G: cold_with_plan - recurring == 3 * (amortized_3seed - recurring) > 0
        for arm in ('C+', 'G'):
            c = report['arms'][arm]['costs']
            rec_cold = c['recurring']['cold_usd_total']
            full_cold = c['cold_with_plan']['cold_usd_total']
            amort_cold = c['amortized_3seed_with_plan']['cold_usd_total']
            self.assertGreater(full_cold, amort_cold)
            self.assertGreater(amort_cold, rec_cold)
            self.assertAlmostEqual(full_cold - rec_cold, 3.0 * (amort_cold - rec_cold), places=5)
        # B, B-Guard, H: zero upfront plan cost!
        for arm in ('B', 'B-Guard', 'H'):
            c = report['arms'][arm]['costs']
            self.assertAlmostEqual(c['recurring']['cold_usd_total'], c['cold_with_plan']['cold_usd_total'], places=6)
            self.assertAlmostEqual(c['recurring']['cold_usd_total'], c['amortized_3seed_with_plan']['cold_usd_total'], places=6)

        # Pricing views: project-cached < cold (since later turns have cached tokens), conservative == 6x cold
        ptot = recon['physical_totals']
        self.assertLess(ptot['project_cached_usd'], ptot['cold_usd'])
        self.assertAlmostEqual(ptot['conservative_usd'], ptot['cold_usd'] * 6.0, places=5)

        # Matched-B variance-reduced cost attribution identity: (B-R) + (B-G) - Overlap == (B-P)
        for rate in ('cold_usd', 'project_cached_usd'):
            mb = report['matched_b_attribution'][rate]
            lhs = mb['local_contribution_B_minus_R'] + mb['guard_contribution_B_minus_G'] - mb['overlap_A_times_B_minus_G']
            self.assertAlmostEqual(lhs, mb['combined_B_minus_P'], places=6)
            self.assertAlmostEqual(mb['B_Guard_mean'] - mb['H_matched_P_mean'], mb['marginal_local_after_guard_G_minus_P'], places=6)

        # Task-clustered paired comparisons across all required pairs
        for pair_key in ('H-B', 'H-BGuard', 'H-G', 'H-C+', 'G-C+'):
            pc = report['paired_comparisons'][pair_key]
            self.assertEqual(pc['total_pairs'], 60)
            self.assertEqual(pc['task_clustered_cold_usd']['n_tasks'], 20)
            self.assertIsNotNone(pc['task_clustered_cold_usd']['cluster_se'])
            self.assertEqual(len(pc['task_clustered_cold_usd']['ci95']), 2)
        # B-Guard unresolved mismatch produces explicit non-degenerate sensitivity bounds on H-BGuard
        h_bg = report['paired_comparisons']['H-BGuard']
        self.assertEqual(h_bg['unresolved_pairs'], 1)
        self.assertLess(h_bg['pass_rate_delta_bounds'][0], h_bg['pass_rate_delta_bounds'][1])

        # Full H stage compute breakdown
        hs = report['h_stage_breakdown']
        self.assertEqual(hs['total_cells'], 60)
        self.assertEqual(hs['local_accepted'] + hs['stage2_entered'], 60)
        self.assertGreater(hs['local_accepted'], 0)
        self.assertGreater(hs['stage2_entered'], 0)
        self.assertGreater(hs['frontier_guard_fired'], 0)
        self.assertGreater(hs['v1_verification']['triggers'], 0)
        self.assertGreater(hs['v2_verification']['triggers'], 0)
        self.assertEqual(hs['operational_vs_selected']['infra_retries'], 1)


class TestM05M06M07M08AdditionalEdgeCases(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()

    def test_exclusive_gpu_file_lease_prevents_concurrent_holders(self):
        lock_path = (self.base / 'gpu.lane.lock').resolve()
        active = {'now': 0, 'max': 0}
        guard = threading.Lock()

        def _worker():
            for _ in range(5):
                with file_lease(lock_path):
                    with guard:
                        active['now'] += 1
                        active['max'] = max(active['max'], active['now'])
                    time.sleep(0.004)
                    with guard:
                        active['now'] -= 1

        threads = [threading.Thread(target=_worker) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(active['now'], 0)
        self.assertEqual(active['max'], 1)

    def test_preflight_catches_tampered_freeze_manifest_and_schedule(self):
        _, _, cohort, coord, _ = _stage_fixture(self.base)
        bpath, _ = author_or_load_monday_plans(cohort, coord)
        fpath, _ = build_freeze_manifest(
            cohort, coord, plan_bindings_path=bpath,
            docker_images=SYNTHETIC_DOCKER_IMAGES,
            ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST,
            ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT,
        )
        # Tamper schedule (drop 1 cell) -> preflight rejects!
        raw = read_json(fpath)
        raw['schedule']['cell_keys'] = raw['schedule']['cell_keys'][:-1]
        write_json(fpath, raw)
        with self.assertRaises(MondayIntegrityError):
            preflight_monday(cohort, coord, fpath)

    def test_status_aware_c_plus_resume_rejects_faulted_result_file(self):
        _, _, cohort, coord, _ = _stage_fixture(self.base)
        bpath, plan_bindings = author_or_load_monday_plans(cohort, coord)
        fpath, manifest = build_freeze_manifest(
            cohort, coord, plan_bindings_path=bpath,
            docker_images=SYNTHETIC_DOCKER_IMAGES,
            ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST,
            ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT,
        )
        # Build a dummy dispatcher and inject a C+ cell marked completed in queue state,
        # but whose result.json records c_plus.error_category == 'provider_failure'.
        noop = lambda ctx: {'terminal_status': 'completed', 'exit_status': 'Submitted'}
        disp = MondayDispatcher(cohort, coord, fpath, executors={a: noop for a in ARMS})
        qstate = disp._load_or_init_queue(manifest, plan_bindings)
        cp_key = next(k for k in qstate['cells'] if k.startswith('C+/'))
        entry = qstate['cells'][cp_key]
        rpath = Path(entry['result_path'])
        bad_record = {
            'campaign_sha256': manifest['campaign_sha256'],
            'cohort_sha256': cohort.binding_sha256,
            'arm': 'C+',
            'task_id': entry['task_id'],
            'seed': entry['seed'],
            'terminal_status': 'completed',
            'exit_status': 'Submitted',
            'c_plus': {'decision': 'UNUSABLE', 'error_category': 'provider_failure'},
            'plan_artifact_sha256': plan_bindings['cell_bindings'][cp_key]['artifact_sha256'],
            'submission_sha256': None,
        }
        write_json(rpath, bad_record)
        entry['state'] = 'completed'
        entry['result_sha256'] = sha256_file(rpath)
        write_json(queue_state_file(cohort), qstate)
        # Resume must reject this C+ cell fail-closed (not silently accept file existence)!
        with self.assertRaises(MondayIntegrityError):
            disp._load_or_init_queue(manifest, plan_bindings)

    def test_hidden_scorer_rejects_unsealed_or_mismatched_verdict_hash(self):
        _, _, cohort, coord, _ = _stage_fixture(self.base)
        bpath, _ = author_or_load_monday_plans(cohort, coord)
        fpath, _ = build_freeze_manifest(
            cohort, coord, plan_bindings_path=bpath,
            docker_images=SYNTHETIC_DOCKER_IMAGES,
            ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST,
            ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT,
        )
        # Scoring before decisions are sealed fails closed!
        with self.assertRaises(MondayIntegrityError):
            score_monday_campaign(cohort, coord, fpath, hidden_scorer=lambda *a, **kw: {})

        # Run a quick minimal 240-cell completion with zero API calls, then feed a tampered hidden verdict.
        def _fast_exec(ctx):
            code = b'print(1)\n'
            (ctx.cell_dir / 'submission.py').write_bytes(code)
            res = {'terminal_status': 'completed', 'exit_status': 'Submitted',
                   'submission_sha256': sha256_bytes(code), 'wall_seconds': 1.0}
            if ctx.plan_binding:
                res['plan_artifact_sha256'] = ctx.plan_binding['artifact_sha256']
            return res

        disp = MondayDispatcher(
            cohort, coord, fpath, executors={a: _fast_exec for a in ARMS}, parallel_lanes=False
        )
        disp.run()

        def _bad_scorer(task_id, source_bytes, *, hidden_suite_sha256, judge_root):
            return {
                'task_id': task_id,
                'suite': 'hidden',
                'status': 'pass',
                'code_sha256': '0' * 64,  # wrong code hash!
                'tests_sha256': hidden_suite_sha256,
            }

        with self.assertRaises(MondayIntegrityError):
            score_monday_campaign(cohort, coord, fpath, hidden_scorer=_bad_scorer)

    def test_failed_and_aborted_ledger_rows_retain_conservative_bound_and_reconcile(self):
        fail_tx = ScriptedTransport(fail_on_call=21)  # calls 1..20 succeed (plan-v1), call 21 fails!
        _, _, cohort, coord, _ = _stage_fixture(self.base, transport=fail_tx)
        bpath, _ = author_or_load_monday_plans(cohort, coord)
        fpath, manifest = build_freeze_manifest(
            cohort, coord, plan_bindings_path=bpath,
            docker_images=SYNTHETIC_DOCKER_IMAGES,
            ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST,
            ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT,
        )
        # Issue 1 failing B call (recorded as provider_error in FG ledger with full conservative bound).
        tid0 = cohort.task_ids[0]
        rec = coord.request(
            arm='B', task=tid0, seed=2108, turn=1, attempt=1, campaign=manifest['campaign_sha256'],
            messages=[{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'go'}],
            effort='medium', cap=8000, timeout=180,
        )
        self.assertEqual(rec['state'], 'provider_error')
        self.assertIsNone(rec['cost_usd_standard'])
        self.assertGreater(rec['cost_usd_conservative'], 0.0)

        # Complete all 240 cells cleanly (skipping extra calls) and verify M08 reconciles the failed row!
        def _fast_exec(ctx):
            code = b'print(1)\n'
            (ctx.cell_dir / 'submission.py').write_bytes(code)
            res = {'terminal_status': 'completed', 'exit_status': 'Submitted',
                   'submission_sha256': sha256_bytes(code), 'wall_seconds': 1.0}
            if ctx.plan_binding:
                res['plan_artifact_sha256'] = ctx.plan_binding['artifact_sha256']
            return res

        MondayDispatcher(
            cohort, coord, fpath, executors={a: _fast_exec for a in ARMS}, parallel_lanes=False
        ).run()

        def _ok_scorer(task_id, source_bytes, *, hidden_suite_sha256, judge_root):
            return {
                'task_id': task_id, 'suite': 'hidden', 'status': 'pass',
                'code_sha256': sha256_bytes(source_bytes), 'tests_sha256': hidden_suite_sha256,
            }

        spath, _ = score_monday_campaign(cohort, coord, fpath, hidden_scorer=_ok_scorer)
        _, report = build_monday_report(cohort, coord, fpath, spath)
        recon = report['ledger_reconciliation']
        self.assertTrue(recon['reconciled_ok'])
        self.assertEqual(recon['unaccounted_ledger_rows'], [])
        self.assertEqual(recon['by_bucket']['failed_or_aborted']['failed_requests'], 1)
        self.assertAlmostEqual(
            recon['by_bucket']['failed_or_aborted']['conservative_usd'],
            rec['bound_usd_conservative'],
            places=6,
        )


if __name__ == '__main__':
    unittest.main()
