"""Offline unit tests and full synthetic 240-cell end-to-end campaign dry-run for Monday blockers M01-M09.

Strictly offline: ZERO paid API calls, ZERO Ollama calls, ZERO Docker calls, ZERO access to reserved manifests.
"""

import json
import math
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault('LITELLM_LOCAL_MODEL_COST_MAP', 'True')  # no remote cost-map fetch on import

from fg import bench as fg_bench  # noqa: E402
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
    def test_unusable_usage_is_closed_and_charged_at_the_conservative_bound(self):
        def transport(body, timeout):
            return {
                'choices': [{'message': {'content': 'synthetic'}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'prompt_tokens_details': {'cached_tokens': 2}},
            }, 'bad-usage-receipt', 200

        with tempfile.TemporaryDirectory() as tmp:
            _, _, cohort, coordinator, _ = _stage_fixture(Path(tmp).resolve(), transport=transport)
            receipt = coordinator.request(
                arm='H', task=cohort.task_ids[0], seed=SEEDS[0], turn=1, attempt=1, campaign='c' * 64,
                messages=[{'role': 'user', 'content': 'synthetic'}], effort='medium', cap=8000, timeout=180,
            )
            coordinator.verify()
            self.assertEqual(receipt['state'], 'provider_error')
            self.assertEqual(receipt['request_id'], 'bad-usage-receipt')
            self.assertEqual(receipt['cost_usd_conservative'], receipt['bound_usd_conservative'])
            self.assertEqual(coordinator.summary()['lanes']['H']['pending_or_reserved'], 0)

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

        tampered_scores = json.loads(json.dumps(scores_doc))
        scored = next(row for row in tampered_scores['cells'].values() if row['verdict'])
        scored['verdict']['tests_sha256'] = '0' * 64
        tampered_path = scores_path.with_name('tampered_hidden_scores.json')
        write_json(tampered_path, tampered_scores)
        with self.assertRaises(MondayIntegrityError):
            build_monday_report(cohort, coord, fpath, tampered_path)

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
    def test_live_campaigns_share_the_host_gpu_lane_and_verify_host_image_ids(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from h.monday.dispatcher import _gpu_lane_lock_path, _verify_live_host_pins
        from local_agent.platform_support import Settings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            host = Settings('windows', root)
            campaigns = [SimpleNamespace(root=root / name, _payload={'synthetic': False})
                         for name in ('one', 'two')]
            self.assertEqual([_gpu_lane_lock_path(cohort, host=host) for cohort in campaigns],
                             [root / 'eval-v2' / 'monday-gpu.lane.lock'] * 2)
            binary = root / 'ollama-audit-fixture.exe'
            binary.write_bytes(b'synthetic')
            with (patch('fg.freeze_fg3.VENDORED_OLLAMA', binary),
                  patch('fg.freeze_fg3.docker_image_id', side_effect=SYNTHETIC_DOCKER_IMAGES.__getitem__) as inspect):
                _verify_live_host_pins(SYNTHETIC_DOCKER_IMAGES, sha256_file(binary))
                with self.assertRaisesRegex(MondayIntegrityError, 'Ollama binary'):
                    _verify_live_host_pins(SYNTHETIC_DOCKER_IMAGES, '0' * 64)
                inspect.side_effect = None
                inspect.return_value = 'sha256:' + '0' * 64
                with self.assertRaisesRegex(MondayIntegrityError, 'Live Docker image'):
                    _verify_live_host_pins(SYNTHETIC_DOCKER_IMAGES, sha256_file(binary))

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


# =========================================================================== Real-runner live wiring (offline)
# The native runners (fg.runner_fg, h.runner_c_plus, h.runner_h) execute for real. Only the host edges (judge
# container, Ollama, frozen agent loop, GPU lock, HTTPS) are scripted -- see h/monday/test_live_support.py.
from contextlib import ExitStack  # noqa: E402
from unittest import mock  # noqa: E402

from fg import freeze_fg3, g3_replan, ledger_fg  # noqa: E402
from guided_agent import providers  # noqa: E402
from guided_agent.common import REPO  # noqa: E402
from h import ledger_h, policies, reasoning_assist, runner_h  # noqa: E402
from h.monday import test_live_support as live_support  # noqa: E402
from h.monday.dispatcher import CellExecutionContext, policy_known  # noqa: E402
from h.monday.ledger_bridge import H_ASSIST_TURN  # noqa: E402
from h.monday.live_runners import (  # noqa: E402
    assert_no_paid_bypass,
    judge_case_digest,
    live_runner_executors,
)
from h.monday.scoring_and_report import _evaluate_b_guard_conditions  # noqa: E402
from h.monday.plans import PLAN_ARMS  # noqa: E402

G3_RESPONSE = (
    '## Diagnosis\nThe program prints the wrong quantity for the sample.\n\n'
    '## Defect class\nIMPLEMENTATION\n\n'
    '## Decision\nREVISE\n\n'
    '## Plan to implement now\n1. Read the single integer from standard input.\n'
    '2. Print the doubled value on one line.\n\n'
    '## Check\nRun the public check and confirm the printed value is twice the input.\n'
)


class LiveTransport(ScriptedTransport):
    """ScriptedTransport that answers a G3-replan review with a schema-valid REVISE response."""

    def __init__(self, *, provider_failure_for=None, **kwargs):
        super().__init__(**kwargs)
        self.provider_failure_for = provider_failure_for

    def __call__(self, body, timeout):
        payload, request_id, status = super().__call__(body, timeout)
        if body['messages'][0]['content'] == g3_replan.PROMPTS['G3-replan-v1']:
            payload['choices'][0]['message']['content'] = G3_RESPONSE
        return payload, request_id, status


class LiveBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()

    def build(self, *, plans=True, transport=None, **fixture_kwargs):
        tasks, _, cohort, coord, tx = _stage_fixture(self.base, transport=transport or LiveTransport(),
                                                     **fixture_kwargs)
        self.tasks, self.cohort, self.coord, self.tx = tasks, cohort, coord, tx
        self.bpath = self.bindings = None
        if plans:
            self.bpath, self.bindings = author_or_load_monday_plans(cohort, coord)
        self.hub = live_support.Hub(cohort)
        return cohort, coord, tx

    def ctx(self, arm, task=None, seed=SEEDS[0], *, attempt=1, policy='H-P', campaign=None, sha=None):
        task = task or self.cohort.task_ids[0]
        key = cell_key(arm, task, seed)
        bundle, judge_root = self.cohort.require_runtime_access(arm, task)
        slug = f"{arm.replace('+', 'plus')}-{task}-{seed}"
        cell_dir = self.base / 'cells' / slug
        attempt_dir = cell_dir / 'attempts' / f'attempt-{attempt:02d}'
        attempt_dir.mkdir(parents=True, exist_ok=True)
        binding = self.bindings['cell_bindings'][key] if arm in PLAN_ARMS else None
        h_policy = ({'name': policy, 'definition': policies.policy_definition(policy),
                     'sha256': sha or policies.policy_sha256(policy), 'custom': False} if arm == 'H' else None)
        environment = {'docker_images': dict(SYNTHETIC_DOCKER_IMAGES)}
        return CellExecutionContext(
            campaign or 'c' * 64, self.cohort.binding_sha256, key, arm, task, seed, 'api' if arm == 'B' else 'gpu',
            attempt, self.cohort.study(arm), bundle, judge_root, cell_dir, attempt_dir, self.base / 'caches' / slug,
            f'csc2108-mon-test-{slug}'[:60], binding, h_policy, self.cohort, self.coord, environment)

    def live(self):
        self._stack = ExitStack()
        self._stack.enter_context(live_support.fake_native_host(self.hub))
        executors = self._stack.enter_context(live_runner_executors())
        self.addCleanup(self._stack.close)
        return executors

    def unlive(self):
        self._stack.close()


class TestLiveInvariant1OfficialBUnchanged(LiveBase):
    def test_official_b_uses_frozen_runner_prompt_effort_cap_and_never_guards(self):
        cohort, coord, tx = self.build()
        task = cohort.task_ids[0]
        specs, guard_calls = [], []
        real_attempt, real_guard = runner_fg.run_attempt, policies.frontier_guard
        exec_before = freeze_fg3.exec_files(REPO)
        self.hub.scenarios['B'] = ['write', 'check', 'write']  # action 2 passes: B-Guard WOULD fire, official B must not

        def spy_attempt(spec):
            specs.append(spec)
            return real_attempt(spec)

        def spy_guard(*args):
            guard_calls.append(args)
            return real_guard(*args)

        with mock.patch.object(runner_fg, 'run_attempt', spy_attempt), \
                mock.patch.object(policies, 'frontier_guard', spy_guard):
            record = self.live()['B'](self.ctx('B', task))
        self.unlive()

        # Same runner path, API lane, no plan, official B coder spec; frozen FG sources untouched.
        self.assertEqual(len(specs), 1)
        spec = specs[0]
        self.assertEqual((spec['arm'], spec.get('plan'), spec['coder']['provider']), ('B', None, 'api'))
        self.assertEqual(spec['bench'], {'lane': 'api'})
        self.assertEqual(freeze_fg3.exec_files(REPO), exec_before)
        # Official B never early-stops: three paid turns, zero active/passive guard evaluations, no GuardedEarlyStop.
        self.assertEqual(guard_calls, [])
        self.assertEqual(record['coder']['requests'], 3)
        self.assertNotEqual(record['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(record['terminal_status'], 'completed')
        # Frozen request contract: model, medium effort, 8,000-token cap, 180 s timeout, identical wire body.
        self.assertEqual(len(tx.calls), 20 + 3)
        for call in tx.calls[20:]:
            body = call['body']
            self.assertEqual((body['model'], body['reasoning_effort'], body['max_completion_tokens'], call['timeout']),
                             (MODEL, 'medium', 8000, 180.0))
            self.assertEqual(set(body), {'model', 'messages', 'reasoning_effort', 'max_completion_tokens'})
        # The very same messages through the UNMODIFIED frozen FGApiCoder + FG ledger give the same wire body.
        seen = []

        def recorder(body, timeout):
            seen.append((body, timeout))
            return ScriptedTransport()(body, timeout)

        ledger_path = (self.base / 'frozen-b-test-ledger.json').resolve()
        ledger_fg.init_ledger(ledger_path, max_requests=40, max_usd=5.0, note='test')
        coder = ab_arms_fg_coder(self.base, ledger_path, recorder)
        first_body = tx.calls[20]['body']
        coder(first_body['messages'], 180.0)
        frozen_body = seen[0][0]
        for field in ('messages', 'reasoning_effort', 'max_completion_tokens'):
            self.assertEqual(frozen_body[field], first_body[field])
        # B-lane isolation: B's stand-in litellm global cannot touch concurrent local cells.
        self.assertEqual(self.hub.extras[-1]['litellm'].callbacks, [])
        rows = coord.rows()
        self.assertEqual([r['arm'] for r in rows['FG'] if r['arm'] != 'plan-v1'], ['B', 'B', 'B'])
        self.assertEqual(rows['H'], [])
        self.assertNotIn('plan_artifact_sha256', record)  # official B carries no upfront plan


def ab_arms_fg_coder(base, ledger_path, transport):
    from fg import ab_arms
    return ab_arms.FGApiCoder(log_dir=base / 'frozen-b-log', cache_dir=base / 'frozen-b-cache', run_key='frozen/x-s1',
                              purpose='frozen-parity', max_requests=28, transport=transport, ledger_path=ledger_path)


class TestLiveInvariant2SharedPlanAndBilling(LiveBase):
    def test_c_plus_and_g_consume_the_byte_identical_plan_with_single_slot_billing(self):
        cohort, coord, tx = self.build()
        task = cohort.task_ids[0]
        self.assertEqual(len(tx.calls), 20)
        plan_rows = [r for r in coord.rows()['FG'] if r['arm'] == 'plan-v1']
        self.assertEqual(len(plan_rows), 20)
        self.assertEqual(coord.rows()['H'], [])
        plan_path = Path(self.bindings['plans'][task]['path'])
        expected_sha = sha256_file(plan_path)
        fg_specs, cp_specs = [], []
        real_fg, real_cp = runner_fg.run_attempt, runner_c_plus.run_attempt

        def spy_fg(spec):
            fg_specs.append(spec)
            return real_fg(spec)

        def spy_cp(spec, **kwargs):
            cp_specs.append(spec)
            return real_cp(spec, **kwargs)

        results = {}
        with mock.patch.object(runner_fg, 'run_attempt', spy_fg), mock.patch.object(runner_c_plus, 'run_attempt', spy_cp):
            executors = self.live()
            for seed in SEEDS:
                for arm in ('G', 'C+'):
                    results[(arm, seed)] = executors[arm](self.ctx(arm, task, seed))
        # Both runners were handed the same artifact path; hashes recorded by the REAL runners match the binding.
        self.assertEqual({spec['plan'] for spec in fg_specs + cp_specs}, {str(plan_path)})
        self.assertEqual(fg_specs[0]['arm'], 'G3-replan')
        self.assertEqual(sha256_file(plan_path), expected_sha)
        for result in results.values():
            self.assertEqual(result['plan_artifact_sha256'], expected_sha)
            self.assertEqual(result['plan_provenance']['artifact_sha256'], expected_sha)
        # Dual real loaders agree byte-for-byte on text and template.
        statement = cohort.statement('G', task)
        fg_loaded = runner_fg._load_plan({'arm': 'G3-replan', 'plan': str(plan_path)}, statement, task)
        cp_loaded = runner_c_plus.load_plan(plan_path, statement, task)
        self.assertEqual(fg_loaded[:2], cp_loaded[:2])
        # Exactly one billed plan-v1 call per task (never one per seed/arm); replan calls are 1 slot per G / C+ cell.
        rows = coord.rows()
        self.assertEqual(len([r for r in rows['FG'] if r['arm'] == 'plan-v1']), 20)
        self.assertEqual(len([r for r in rows['FG'] if r['arm'] == 'G']), 3)
        self.assertEqual(len([r for r in rows['H'] if r['arm'] == 'C+']), 3)
        self.assertEqual(len(tx.calls), 20 + 6)
        # C+ sent only statement + original plan; G's review packet carried the same plan text.
        cp_row = next(r for r in rows['H'] if r['arm'] == 'C+')
        self.assertIn(read_json(plan_path)['text'], tx.calls[-1]['body']['messages'][1]['content']
                      if tx.calls[-1]['body']['max_completion_tokens'] == 6000 else '')
        self.assertEqual(cp_row['turn'], 1)

        # Any drift of the shared artifact is refused before a single paid call is made.
        calls_before = len(tx.calls)
        plan_path.write_bytes(plan_path.read_bytes() + b' ')
        with self.assertRaises(MondayIntegrityError):
            executors['C+'](self.ctx('C+', task, SEEDS[0], attempt=2))
        with self.assertRaises(MondayIntegrityError):
            executors['G'](self.ctx('G', task, SEEDS[0], attempt=2))
        self.assertEqual(len(tx.calls), calls_before)
        self.assertEqual(self.bindings['plans'][task]['artifact_sha256'], expected_sha)


class TestLiveInvariant3HPolicy(LiveBase):
    def test_h_runner_uses_selected_frozen_policy_configuration_and_sha(self):
        cohort, coord, tx = self.build(plans=False)
        executors = self.live()
        requested = ('H-P', 'H-P-Strict', 'H-P-Stress-EA', 'H-P-Verify-EA', 'H-AR-Verify-Gated')
        available = [name for name in requested if policy_known(name)]
        self.assertIn('H-P-Verify-EA', available)
        self.assertIn('H-AR-Verify-Gated', available)
        for index, name in enumerate(available):
            task = cohort.task_ids[index]
            record = executors['H'](self.ctx('H', task, SEEDS[0], policy=name))
            self.assertEqual(record['mode'], name)
            self.assertEqual(record['policy_sha256'], policies.policy_sha256(name))
            definition = policies.policy_definition(name)
            self.assertEqual(definition['name'], name)
            self.assertEqual(record['terminal_status'], 'completed')
            self.assertEqual(record['accepted_stage'], 'frontier')
            self.assertEqual(record['exit_status'], 'GuardedEarlyStop')
            self.assertTrue(record['frontier_guard_fired'])
        # A stale or tampered policy digest, an unapproved mode or a zero-API mode never reaches the runner.
        calls = len(tx.calls)
        with self.assertRaises(MondayIntegrityError):
            executors['H'](self.ctx('H', cohort.task_ids[10], SEEDS[0], policy='H-P', sha='0' * 64))
        for bad in ('B-live', 'local-probe'):
            with self.assertRaises(MondayIntegrityError):
                executors['H'](self.ctx('H', cohort.task_ids[10], SEEDS[0], policy=bad))
        self.assertEqual(len(tx.calls), calls)

    def test_freeze_and_preflight_accept_every_selectable_h2_policy(self):
        cohort, coord, _ = self.build()
        for name in ('H-P', 'H-P-Stress-EA', 'H-P-Verify-EA', 'H-AR-Verify-Gated'):
            fpath, manifest = build_freeze_manifest(
                cohort, coord, plan_bindings_path=self.bpath, selected_h_policy=name,
                docker_images=SYNTHETIC_DOCKER_IMAGES, ollama_version=fg_bench.EXPECTED_OLLAMA,
                ollama_model_digest=fg_bench.EXPECTED_DIGEST, ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
                git_state=SYNTHETIC_GIT, output_path=self.base / f'freeze-{name}.json')
            self.assertEqual(manifest['h_policy']['sha256'], policies.policy_sha256(name))
            self.assertEqual(manifest['h_policy']['definition'], policies.policy_definition(name))
            self.assertTrue(preflight_monday(cohort, coord, fpath)['ok'])
        with self.assertRaises(MondayIntegrityError):
            build_freeze_manifest(
                cohort, coord, plan_bindings_path=self.bpath, selected_h_policy='H-NOT-A-POLICY',
                docker_images=SYNTHETIC_DOCKER_IMAGES, ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
                git_state=SYNTHETIC_GIT, output_path=self.base / 'freeze-bad.json')


class TestLiveInvariant4AllPaidCallsViaCoordinator(LiveBase):
    def test_live_https_route_keeps_b_deadline_and_replays_under_the_fixed_cap(self):
        import io
        import urllib.request

        _, coord, _ = self.build(plans=False)
        executors = self.live()
        # Exercise live configuration and the real HTTPS helper without a network or a live cohort.
        coord.transport = None
        from fg import ab_arms

        wire_timeouts = []

        class Response(io.BytesIO):
            status = 200
            headers = {'x-request-id': 'mocked-receipt'}

        def urlopen(request, *, timeout):
            self.assertEqual(request.full_url, 'https://api.openai.com/v1/chat/completions')
            self.assertEqual(request.get_header('Authorization'), 'Bearer fake')
            wire_timeouts.append(timeout)
            return Response(json.dumps({
                'model': MODEL, 'choices': [{'message': {'content': 'scripted'}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 10, 'completion_tokens': 5},
            }).encode())

        def run_one_turn(spec):
            attempt_dir = Path(spec['output'])
            coder = ab_arms.FGApiCoder(log_dir=attempt_dir, cache_dir=attempt_dir / 'cache', run_key='synthetic',
                                      purpose=MODE, max_requests=28)
            self.assertEqual(coder([{'role': 'user', 'content': 'same bytes'}], deadline)[0], 'scripted\n')
            # A setup error gives the adapter a record without a candidate or judge logs.
            return {'setup_error': 'synthetic', 'exit_status': 'infra_error'}

        with (mock.patch.object(urllib.request, 'urlopen', urlopen),
              mock.patch.object(providers, 'api_config', return_value=({'OPENAI_API_KEY': 'fake'}, MODEL, MODEL)),
              mock.patch.object(runner_fg, 'run_attempt', run_one_turn)):
            deadline = 43.5
            first = executors['B'](self.ctx('B'))
            deadline = 32.0
            replay = executors['B'](self.ctx('B', attempt=2))
        self.assertEqual(wire_timeouts, [43.5])
        self.assertFalse(first['calls'][0]['cache_hit'])
        self.assertTrue(replay['calls'][0]['cache_hit'])
        rows = coord.rows()
        self.assertEqual(len(rows['FG']), 1)
        self.assertEqual(rows['FG'][0]['cache_binding']['timeout'], 180)
        self.assertEqual(rows['H'], [])

    def test_every_paid_request_of_every_arm_is_coordinated_and_nothing_can_bypass(self):
        cohort, coord, tx = self.build()
        default_ledgers = (ledger_fg.CANONICAL_LEDGER, ledger_h.DEFAULT_STUDY / ledger_h.FILENAME)
        stat_before = {path: (path.stat().st_mtime_ns, path.stat().st_size) if path.exists() else None
                       for path in default_ledgers}
        self.assertTrue(assert_no_paid_bypass())
        task_h = cohort.task_ids[3]
        statement = cohort.statement('H', task_h)
        real_run_task = runner_h.run_task

        def run_task_with_assist(*args, **kwargs):
            # A real H-AR assist request inside the real H cell (turn 29 slot, 400-token low-effort contract).
            result = reasoning_assist.request_reasoning_assist(
                binding_sha256='b' * 64, seed=kwargs['seed'], statement=statement, candidate_code='print(1)\n',
                trigger_kind='T1-V1', evidence={'input_shape': 'max_scale', 'outcome': 'timeout', 'traceback': ''},
                study=kwargs['study'], eligibility=None)
            self.assertTrue(result.assist['called'], result.assist)
            return real_run_task(*args, **kwargs)

        executors = self.live()
        with self.assertRaisesRegex(MondayIntegrityError, 'already installed'):
            with live_runner_executors():
                self.fail('Concurrent installation replaced the active runner patches')
        # Outside an active Monday cell every direct paid entry point and default ledger is a tripwire.
        for call in (
            lambda: ledger_fg.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={}),
            lambda: ledger_h.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={}, identity={},
                                      max_completion_tokens=100, timeout=10),
            lambda: ledger_fg.FGLedger(ledger_fg.CANONICAL_LEDGER),
            lambda: ledger_h.H1Ledger(ledger_h.DEFAULT_STUDY),
            lambda: ledger_fg._transport(None, 1),
            lambda: ledger_h._live_transport({}, 1, {}),
            lambda: providers.api_chat(),
        ):
            with self.assertRaises(MondayIntegrityError):
                call()

        with mock.patch.object(runner_h, 'run_task', run_task_with_assist):
            results = {arm: executors[arm](self.ctx(arm, cohort.task_ids[3], SEEDS[1]))
                       for arm in ('B', 'G', 'C+', 'H')}
        self.assertTrue(all(r['terminal_status'] == 'completed' for r in results.values()))

        rows = coord.rows()
        fg_rows, h_rows = rows['FG'], rows['H']
        by_arm = lambda book: sorted(r['arm'] for r in book if r['arm'] != 'plan-v1')  # noqa: E731
        self.assertEqual(by_arm(fg_rows), ['B', 'B', 'G'])
        self.assertEqual(by_arm(h_rows), ['C+', 'H', 'H', 'H'])
        self.assertEqual(len([r for r in fg_rows if r['arm'] == 'plan-v1']), 20)
        # One transport call per ledger row, all rows bound to this cohort/campaign, no default ledger activity.
        self.assertEqual(len(tx.calls), len(fg_rows) + len(h_rows))
        for row in fg_rows + h_rows:
            self.assertTrue(row['request_slot'].startswith(cohort.binding_sha256 + '/'))
            self.assertEqual(row['campaign_sha256'], cohort.binding_sha256 if row['arm'] == 'plan-v1' else 'c' * 64)
        self.assertEqual({path: (path.stat().st_mtime_ns, path.stat().st_size) if path.exists() else None
                          for path in default_ledgers}, stat_before)
        # H-AR assist: its own turn-29 slot, 400-token low-effort 60 s contract, kind recorded.
        assist = next(r for r in h_rows if r.get('kind') == 'reasoning_assist')
        self.assertEqual((assist['arm'], assist['turn'], assist['reasoning_effort'], assist['max_completion_tokens'],
                          assist['cache_binding']['timeout']), ('H', H_ASSIST_TURN, 'low', 400, 60))
        frontier_turns = sorted(r['turn'] for r in h_rows if r['arm'] == 'H' and r.get('kind') != 'reasoning_assist')
        self.assertEqual(frontier_turns, [1, 2])
        self.assertEqual(assist['request_slot'], coord._slot('H', cohort.task_ids[3], SEEDS[1], H_ASSIST_TURN))
        # C+ went to the H ledger, G/B to the FG ledger.
        self.assertTrue(all(r['arm'] in ('B', 'G', 'plan-v1') for r in fg_rows))

    def test_rogue_native_calls_are_refused_even_if_the_runner_swallows_the_error(self):
        cohort, coord, tx = self.build()
        task = cohort.task_ids[0]
        outcomes = []

        def rogue(spec, **kwargs):
            for attempt in (
                lambda: ledger_h.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={}, identity={},
                                          max_completion_tokens=8000, timeout=180),
                lambda: ledger_fg.api_chat(messages=[{'role': 'user', 'content': 'x'}], entry={}, transport=lambda *a: 1),
                lambda: ledger_h._live_transport({}, 1, {}),
            ):
                try:
                    attempt()
                except Exception as error:  # a buggy runner swallowing the refusal
                    outcomes.append(type(error).__name__)
            return {'exit_status': 'submitted', 'submission_sha256': None, 'plan_provenance': {}}

        executors = self.live()
        calls = len(tx.calls)
        with mock.patch.object(runner_fg, 'run_attempt', rogue):
            with self.assertRaises(MondayIntegrityError):
                executors['B'](self.ctx('B', task))  # B (FG lane) calling the H1 route
        self.assertEqual(outcomes, ['MondayIntegrityError'] * 3)
        self.assertEqual(len(tx.calls), calls)
        # Oversized or off-contract requests also refuse (frozen effort/cap/timeout and aligned input caps).
        with self.assertRaises(MondayBudgetRefusal):
            coord.request(arm='G', task=task, seed=SEEDS[0], turn=1, attempt=1, campaign='d' * 64,
                          messages=[{'role': 'user', 'content': 'x'}], effort='low', cap=6000, timeout=300)
        with self.assertRaises(MondayIntegrityError):
            coord.request(arm='B', task=task, seed=SEEDS[0], turn=1, attempt=1, campaign='d' * 64,
                          messages=[{'role': 'user', 'content': 'x'}], effort='low', cap=400, timeout=60,
                          entry={'kind': 'reasoning_assist'})


class TestLiveInvariant6HashBinding(LiveBase):
    def test_judge_case_digest_matches_the_frozen_judge_convention(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location('frozen_judge_module', REPO / 'judge' / 'container' / 'judge.py')
        module = importlib.util.module_from_spec(spec)
        try:
            # The judge module is container-only (fcntl/resource); stub those POSIX modules for an offline import.
            with mock.patch.dict('sys.modules', {'fcntl': mock.MagicMock(), 'resource': mock.MagicMock()}):
                spec.loader.exec_module(module)
        except Exception as error:
            self.skipTest(f'frozen judge module is not importable offline: {error}')
        suite = self.base / 'suite'
        suite.mkdir()
        for name, text in (('01.in', '3\n'), ('01.out', '6\n'), ('02.in', '5\n'), ('02.out', '10\n'),
                           ('10.in', '7\n'), ('10.out', '14\n')):
            (suite / name).write_text(text, encoding='utf-8')
        hashes = firewall._suite_hashes(suite)
        self.assertEqual(judge_case_digest(hashes), module.tests_digest(suite))

    def test_candidate_bytes_suite_digest_image_and_namespace_are_bound_end_to_end(self):
        cohort, coord, tx = self.build()
        task = cohort.task_ids[0]
        executors = self.live()
        ctx = self.ctx('H', task, SEEDS[0], policy='H-P')
        record = executors['H'](ctx)
        submission = ctx.cell_dir / 'submission.py'
        self.assertEqual(sha256_file(submission), record['submission_sha256'])
        judged = {entry[1] for entry in self.hub.queries}
        self.assertIn(record['submission_sha256'], judged)
        expected_suite = judge_case_digest(cohort._payload['tasks'][task]['public'])
        self.assertTrue(self.hub.created)
        for judge in self.hub.created:
            self.assertEqual(judge.name, ctx.judge_namespace)
            self.assertEqual(canonical_root(judge.root), ctx.public_judge_root)
        self.assertEqual(set(self.hub.images), {SYNTHETIC_DOCKER_IMAGES['csc2108-judge:0.2.1']})
        self.assertTrue(all(judge.downs >= judge.ups >= 1 for judge in self.hub.created))  # down() is idempotent
        self.assertNotEqual(expected_suite, cohort._payload['tasks'][task]['public'])  # a digest, not the raw map

        # Each divergence from the cohort's public binding is a hard integrity failure, never a silent pass.
        for number, (label, override) in enumerate((
            ('suite digest', {'tests_sha256': '0' * 64}),
            ('judged bytes', {'code_sha256': '1' * 64}),
            ('task', {'task_id': 'someone-else'}),
            ('suite name', {'suite': 'hidden'}),
            ('judge version', {'judge_version': '9.9.9'}),
        ), start=1):
            with self.subTest(label):
                self.hub.judge_overrides['result'] = override
                with self.assertRaises(MondayIntegrityError):
                    executors['B'](self.ctx('B', task, SEEDS[2], attempt=number))
                self.hub.judge_overrides.pop('result')
        with self.subTest('judge root'):
            self.hub.judge_overrides['root'] = self.base / 'elsewhere' / 'judge'
            with self.assertRaises(MondayIntegrityError):
                executors['G'](self.ctx('G', task, SEEDS[2], attempt=1))
            self.hub.judge_overrides.pop('root')

    def test_native_hidden_scorer_binds_judge_digest_candidate_bytes_and_suite_sha(self):
        cohort, coord, _ = self.build(plans=False)
        task = cohort.task_ids[0]
        binding = cohort.scoring_binding()
        suite_sha = binding['tasks'][task]['hidden_suite_sha256']
        judge_root = cohort.root / 'scoring' / 'judge'
        hashes = firewall._suite_hashes(judge_root / 'hidden' / task)
        manifest = {'campaign_sha256': 'e' * 64,
                    'environment': {'docker_images': dict(SYNTHETIC_DOCKER_IMAGES), 'judge_version': '0.2.1'}}
        source = b'n = int(input())\nprint(2 * n)\n'
        state = {'result': None, 'created': []}

        class HiddenFake:
            def __init__(self, study, suite):
                self.suite, self.root, self.image, self.tasks, self.name, self.ups, self.downs = suite, Path(study) / 'judge', None, None, None, 0, 0
                state['created'].append(self)

            def up(self):
                self.ups += 1

            def down(self):
                self.downs += 1

            def run(self, task_id, code):
                return {'task_id': task_id, 'suite': 'hidden', 'judge_version': '0.2.1', 'status': 'pass',
                        'code_sha256': sha256_bytes(code), 'tests_sha256': judge_case_digest(hashes)} | state['result']

        from guided_agent import backend
        from h.monday.scoring_and_report import _native_hidden_scorer

        score = _native_hidden_scorer(manifest)
        with mock.patch.object(backend, 'judge_client', lambda study, suite: HiddenFake(study, suite)):
            state['result'] = {}
            verdict = score(task, source, hidden_suite_sha256=suite_sha, judge_root=judge_root)
            self.assertEqual(verdict['tests_sha256'], suite_sha)
            self.assertEqual(verdict['native_tests_sha256'], judge_case_digest(hashes))
            self.assertEqual(verdict['code_sha256'], sha256_bytes(source))
            self.assertEqual(state['created'][0].image, SYNTHETIC_DOCKER_IMAGES['csc2108-judge:0.2.1'])
            self.assertEqual((state['created'][0].ups, state['created'][0].downs), (1, 1))
            for bad in ({'tests_sha256': '2' * 64}, {'code_sha256': '3' * 64}, {'judge_version': '0'},
                        {'suite': 'public'}, {'task_id': 'other'}, {'status': 'infrastructure_error'}):
                state['result'] = bad
                with self.assertRaises(MondayIntegrityError):
                    score(task, source, hidden_suite_sha256=suite_sha, judge_root=judge_root)
            with self.assertRaises(MondayIntegrityError):  # stale cohort suite digest
                state['result'] = {}
                score(task, source, hidden_suite_sha256='4' * 64, judge_root=judge_root)
        self.assertTrue(all(judge.ups == judge.downs for judge in state['created']))


def canonical_root(path):
    return Path(path).resolve()


class TestLiveInvariant7BGuardParityWithLiveGuard(unittest.TestCase):
    """The offline B-Guard shadow must reproduce policies.frontier_guard on identical logical evidence."""

    SRC = b'print(2)\n'
    SHA = sha256_bytes(SRC)

    @staticmethod
    def check(action, status='passed', authoritative=True, passed=1, total=1, sha=None, calls=None):
        return {'action_index': action, 'status': status, 'authoritative': authoritative, 'passed': passed,
                'total': total, 'source_sha256': sha or TestLiveInvariant7BGuardParityWithLiveGuard.SHA,
                'n_calls': calls if calls is not None else action}

    def evaluate(self, calls, checks, *, n_repairs=0, repairs_at_action2=None, adapter_format=True):
        """Return (live guard fired at any check, shadow guard_fired) for the same logical B trajectory."""
        live = False
        for index, check in enumerate(checks):
            visible = [{k: v for k, v in c.items() if k != 'n_calls'} for c in checks[:index + 1]]
            frontier_calls = [{'state': state, 'finish_reason': finish, 'usage': {'completion_tokens': tokens}}
                              for state, finish, tokens in calls[:check['n_calls']]]
            live = live or policies.frontier_guard(frontier_calls, check['action_index'], visible, self.SRC
                                                   if check['source_sha256'] == self.SHA else b'other')
        rows = [{'turn': i + 1, 'state': state, 'finish_reason': finish, 'usage': {'completion_tokens': tokens}}
                for i, (state, finish, tokens) in enumerate(calls)]
        recorded = [{'action': c['action_index'], 'status': 'pass' if c['status'] == 'passed' else 'candidate_failure',
                     'authoritative': c['authoritative'], 'passed': c['passed'], 'total': c['total'],
                     'source_sha256': c['source_sha256'], 'model_calls_at_check': c['n_calls']} for c in checks]
        raw = {'n_repairs': n_repairs}
        if repairs_at_action2 is not None:
            raw['repairs_at_action2'] = repairs_at_action2
        shadow = _evaluate_b_guard_conditions({'raw': raw, 'calls': [], 'public_checks': recorded}, rows)
        return live, shadow['guard_fired']

    def test_shadow_matches_live_guard_on_fire_nonfire_and_boundaries(self):
        ok = ('completed', 'stop', 300)
        cases = [
            ('fire', [ok, ok, ok], [self.check(2)], {}, True),
            ('1024 tokens fires', [('completed', 'stop', 1024), ok], [self.check(2)], {}, True),
            ('1025 tokens does not', [('completed', 'stop', 1025), ok], [self.check(2)], {}, False),
            ('zero tokens fires', [('completed', 'stop', 0), ok], [self.check(2)], {}, True),
            ('missing usage', [('completed', 'stop', None), ok], [self.check(2)], {}, False),
            ('turn 1 length', [('completed', 'length', 300), ok], [self.check(2)], {}, False),
            ('turn 2 non-stop', [ok, ('completed', 'content_filter', 300)], [self.check(2)], {}, False),
            ('turn 3 truncation is irrelevant', [ok, ok, ('completed', 'length', 300)], [self.check(2)], {}, True),
            ('call 2 not completed', [ok, ('http_error', None, None)], [self.check(2)], {}, False),
            ('repair: fail at 1, pass at 2', [ok, ok], [self.check(1, 'failed', passed=0), self.check(2)], {}, False),
            ('pass at action 1', [ok, ok], [self.check(1, calls=1)], {}, False),
            ('pass at action 3', [ok, ok, ok], [self.check(3)], {}, False),
            ('partial pass', [ok, ok], [self.check(2, passed=0, total=2)], {}, False),
            ('empty suite', [ok, ok], [self.check(2, passed=0, total=0)], {}, False),
            ('non-authoritative at 2', [ok, ok], [self.check(2, authoritative=False)], {}, False),
            ('non-authoritative at 1 then authoritative pass at 2', [ok, ok],
             [self.check(1, authoritative=False, calls=1), self.check(2)], {}, True),
            ('later final repairs do not suppress an action-2 guard', [ok, ok, ok, ok], [self.check(2)],
             {'n_repairs': 2}, True),
            ('format-error call before action 2 (3 calls at check)', [ok, ok, ok], [self.check(2, calls=3)], {}, False),
        ]
        for label, calls, checks, extra, expected in cases:
            with self.subTest(label):
                live, shadow = self.evaluate(calls, checks, **extra)
                self.assertEqual(live, expected, f'live guard: {label}')
                self.assertEqual(shadow, expected, f'shadow guard: {label}')
                self.assertEqual(live, shadow)

    def test_explicit_repairs_at_action2_suppress_only_the_shadow_without_a_live_equivalent(self):
        # The live guard has no repair input: an action-2 first pass means no authoritative failure came first, so
        # a recorded repair count > 0 at action 2 can only come from a non-live source; the shadow stays strict.
        ok = ('completed', 'stop', 300)
        live, shadow = self.evaluate([ok, ok], [self.check(2)], repairs_at_action2=1)
        self.assertTrue(live)
        self.assertFalse(shadow)

    def test_empty_candidate_cannot_fire_the_shadow(self):
        calls = [{'state': 'completed', 'finish_reason': 'stop', 'usage': {'completion_tokens': 1}}] * 2
        check = self.check(2, sha=sha256_bytes(b''))
        self.assertFalse(policies.frontier_guard(calls, 2, [check], b''))
        self.assertFalse(_evaluate_b_guard_conditions(
            {'raw': {}, 'calls': calls, 'public_checks': [check]}, [])['guard_fired'])


class LiveCampaignBase(LiveBase):
    """Shared plumbing: plans, freeze, a real-runner dispatcher with scripted per-difficulty agent behaviour."""

    def campaign(self, *, plan_fn=None, overlap=False, stop_after=None, transport=None,
                 selected_h_policy='H-P', **fixture_kwargs):
        cohort, coord, tx = self.build(transport=transport, **fixture_kwargs)
        self.hub.plan_fn = plan_fn or self.default_plan
        self.hub.overlap = overlap
        self.fpath, self.manifest = build_freeze_manifest(
            cohort, coord, plan_bindings_path=self.bpath, selected_h_policy=selected_h_policy,
            docker_images=SYNTHETIC_DOCKER_IMAGES, ollama_version=fg_bench.EXPECTED_OLLAMA,
            ollama_model_digest=fg_bench.EXPECTED_DIGEST, ollama_binary_sha256=SYNTHETIC_OLLAMA_BIN_SHA,
            git_state=SYNTHETIC_GIT)
        self.stop_file = self.base / 'PAUSE'
        self.completed = 0
        self.stop_after = stop_after
        self.events = []
        return cohort, coord, tx

    def on_event(self, event):
        self.events.append(event)
        if event['event'] == 'cell_complete':
            self.completed += 1
            if self.stop_after is not None and self.completed >= self.stop_after and not self.stop_file.exists():
                self.stop_file.write_text('pause\n', encoding='utf-8')

    def dispatcher(self, executors, **kwargs):
        return MondayDispatcher(self.cohort, self.coord, self.fpath, executors=executors, stop_file=self.stop_file,
                                on_event=self.on_event, **kwargs)

    @staticmethod
    def default_plan(arm, task, seed, role):
        easy, hard = 'easy' in task, 'hard' in task
        if arm == 'B':
            if task == 'syn-med-01' and seed == 2108:
                return ['write', 'check', 'write_wrong']        # guard fires; final bytes differ; heredoc recoverable
            if task == 'syn-med-02' and seed == 2108:
                return ['write_opaque', 'check', 'write_wrong']  # guard fires; final differs; NOT recoverable
            return ['write_wrong', 'check', 'write', 'check'] if hard else ['write', 'check']
        if arm in ('G', 'C+'):
            return ['write', 'check'] if easy else ['write_wrong', 'check', 'write', 'check']
        if role == 'local':
            return ['write', 'check'] if easy else ['write_wrong', 'check']
        return ['write_wrong', 'check', 'write', 'check'] if hard else ['write', 'check']


class TestLiveFull240RealRunners(LiveCampaignBase):
    def test_full_campaign_through_the_four_real_runners_pause_resume_retries_scoring_and_reports(self):
        fired = {'c_plus': False, 'h': False}

        def plan_fn(arm, task, seed, role):
            if arm == 'C+' and task == 'syn-med-03' and seed == 2108 and not fired['c_plus']:
                fired['c_plus'] = True
                return ['write_wrong', 'check', 'boom']  # replan is paid, then an infra fault: retry replays the slot
            if arm == 'H' and task == 'syn-hard-01' and seed == 2108 and role == 'frontier' and not fired['h']:
                fired['h'] = True
                return ['write_wrong', 'boom']           # first frontier turn paid, then an infra fault
            return self.default_plan(arm, task, seed, role)

        cohort, coord, tx = self.campaign(plan_fn=plan_fn, overlap=True, stop_after=100)
        self.assertTrue(preflight_monday(cohort, coord, self.fpath)['ok'])
        plan_calls = len(tx.calls)
        self.assertEqual(plan_calls, 20)
        with ExitStack() as stack:
            stack.enter_context(live_support.fake_native_host(self.hub))
            executors = stack.enter_context(live_runner_executors())
            first = self.dispatcher(executors)
            res1 = first.run()
            self.assertEqual(res1['status'], 'stopped')                       # PAUSE sentinel honoured
            self.assertGreaterEqual(res1['completed_cells'], 100)
            self.assertLess(res1['completed_cells'], 240)
            self.assertFalse(decisions_seal_file(cohort).exists())
            calls_at_pause = len(tx.calls)
            rows_at_pause = {lane: len(rows) for lane, rows in coord.rows().items()}
            done_before = {key: cell['result_sha256'] for key, cell in read_json(queue_state_file(cohort))['cells'].items()
                           if cell['state'] == 'completed'}
            self.stop_file.unlink()
            self.stop_after = None
            second = self.dispatcher(executors)
            res2 = second.run()
        self.assertEqual((res2['status'], res2['completed_cells']), ('completed', 240))

        # (5) GPU exclusivity across real G/C+/H adapters while B ran concurrently on the API lane.
        self.assertEqual(res1['max_concurrent_gpu'], 1)
        self.assertEqual(res2['max_concurrent_gpu'], 1)
        self.assertEqual(self.hub.gpu_max, 1)
        self.assertGreater(self.hub.gpu_entries, 100)
        self.assertTrue(self.hub.overlap_seen)
        self.assertTrue(first.concurrent_api_and_gpu_observed or second.concurrent_api_and_gpu_observed)
        # (8) Verified-complete cells were not re-run on resume and nothing was billed twice.
        state = read_json(queue_state_file(cohort))
        for key, result_sha in done_before.items():
            self.assertEqual(state['cells'][key]['result_sha256'], result_sha)
            self.assertEqual(state['cells'][key]['attempts'], len(state['cells'][key]['attempt_history']))
        self.assertGreater(len(tx.calls), calls_at_pause)
        books = coord.rows()
        slots = [r['request_slot'] for r in books['FG'] + books['H']]
        self.assertEqual(len(slots), len(set(slots)))
        self.assertEqual(len(tx.calls), len(slots))
        self.assertTrue(all(r['state'] == 'completed' for r in books['FG'] + books['H']))
        self.assertGreater(len(books['FG']), rows_at_pause['FG'])
        self.assertGreater(len(books['H']), rows_at_pause['H'])
        # Infra retries replayed the already-paid slot at $0 instead of paying again.
        self.assertEqual(sum(cell['infra_retries'] for cell in state['cells'].values()), 2)
        retried = {key: cell for key, cell in state['cells'].items() if cell['infra_retries']}
        self.assertEqual(set(retried), {cell_key('C+', 'syn-med-03', 2108), cell_key('H', 'syn-hard-01', 2108)})
        for key in retried:
            result = read_json(Path(state['cells'][key]['result_path']))
            self.assertEqual(result['attempt'], 2)
            self.assertTrue(any(slot in result['ledger_slots'] for slot in result['attempt_history'][0]['ledger_slots']))
        # Every cell used distinct judge namespaces; every plan arm consumed its exact shared artifact.
        self.assertEqual(len({entry['judge_namespace'] for entry in state['cells'].values()}), 240)
        self.assertEqual(len({judge.name for judge in self.hub.created}), 240)
        bindings = read_json(self.bpath)['cell_bindings']
        for key, entry in state['cells'].items():
            record = read_json(Path(entry['result_path']))
            self.assertEqual(record['terminal_status'], 'completed')
            if record['arm'] in PLAN_ARMS:
                self.assertEqual(record['plan_artifact_sha256'], bindings[key]['artifact_sha256'])
            if record['submission_sha256'] is not None:
                self.assertEqual(sha256_file(Path(entry['cell_dir']) / 'submission.py'), record['submission_sha256'])
        self.assertEqual(len([r for r in books['FG'] if r['arm'] == 'plan-v1']), 20)
        self.assertEqual(len(tx.calls) - plan_calls, len(books['FG']) + len(books['H']) - 20)

        # (6)/(7)/(9) Hidden scoring, B-Guard shadow vs the live guard on real B data, and ledger reconciliation.
        def scorer(task_id, source, *, hidden_suite_sha256, judge_root):
            ok = source == live_support.GOOD_SOURCE
            return {'task_id': task_id, 'suite': 'hidden', 'status': 'pass' if ok else 'candidate_failure',
                    'code_sha256': sha256_bytes(source), 'tests_sha256': hidden_suite_sha256}

        scores_path, scores = score_monday_campaign(cohort, coord, self.fpath, hidden_scorer=scorer)
        shadow = scores['b_guard_shadow']
        self.assertEqual(shadow['summary']['total'], 60)
        self.assertEqual(shadow['summary']['fire_recovered_rescored'], 1)
        self.assertEqual(shadow['summary']['unresolved_mismatch'], 1)
        self.assertGreater(shadow['summary']['fire_exact_match'], 30)
        self.assertGreater(shadow['summary']['non_fire'], 0)
        rows_by_slot = {r['request_slot']: r for r in books['FG']}
        parity = 0
        for key, entry in shadow['cells'].items():
            record = read_json(Path(state['cells'][key]['result_path']))
            checks = record['public_checks']
            first = next(c for c in checks if c['authoritative'])
            calls = [rows_by_slot[slot] for slot in record['ledger_slots']]
            live = policies.frontier_guard(
                [{'state': c['state'], 'finish_reason': c['finish_reason'], 'usage': c['usage']}
                 for c in calls[:first['model_calls_at_check']]],
                first['action'],
                [{'action_index': c['action'], 'status': 'passed' if c['status'] == 'pass' else 'failed',
                  'authoritative': c['authoritative'], 'passed': c['passed'], 'total': c['total'],
                  'source_sha256': c['source_sha256']} for c in checks],
                live_support.GOOD_SOURCE if first['source_sha256'] == sha256_bytes(live_support.GOOD_SOURCE)
                else live_support.WRONG_SOURCE)
            self.assertEqual(entry['guard_fired'], live, key)
            parity += 1
        self.assertEqual(parity, 60)
        # (6) Every scored submission is bound to the hidden suite digest of the signed cohort.
        binding = cohort.scoring_binding()
        for key, cell in scores['cells'].items():
            self.assertEqual(cell['hidden_suite_sha256'], binding['tasks'][cell['task_id']]['hidden_suite_sha256'])
            if cell['verdict'] is not None:
                self.assertEqual(cell['verdict']['code_sha256'], cell['submission_sha256'])
        _, report = build_monday_report(cohort, coord, self.fpath, scores_path)
        recon = report['ledger_reconciliation']
        self.assertTrue(recon['reconciled_ok'])
        self.assertEqual(recon['unaccounted_ledger_rows'], [])
        self.assertEqual(recon['plan_v1_physical_calls'], 20)
        self.assertGreaterEqual(recon['replay_requests'], 2)
        self.assertEqual(recon['operational_retries_total'], 2)
        for arm in ('C+', 'G'):
            costs = report['arms'][arm]['costs']
            recurring = costs['recurring']['cold_usd_total']
            self.assertAlmostEqual(costs['cold_with_plan']['cold_usd_total'] - recurring,
                                   3.0 * (costs['amortized_3seed_with_plan']['cold_usd_total'] - recurring), places=5)
        for arm in ('B', 'B-Guard', 'H'):
            costs = report['arms'][arm]['costs']
            self.assertAlmostEqual(costs['recurring']['cold_usd_total'], costs['cold_with_plan']['cold_usd_total'], places=6)
        self.assertAlmostEqual(recon['physical_totals']['conservative_usd'], recon['physical_totals']['cold_usd'] * 6.0,
                               places=5)
        summary = coord.summary()
        self.assertEqual(summary['joint_requests'], len(slots))
        self.assertEqual(summary['lanes']['FG']['pending_or_reserved'] + summary['lanes']['H']['pending_or_reserved'], 0)


class TestLiveInvariant8InterruptionBudgetPauseResume(LiveCampaignBase):
    def test_main_thread_interrupt_signals_both_workers_before_waiting(self):
        from h.monday import dispatcher as dispatcher_module

        self.campaign()
        dispatch = self.dispatcher(dict.fromkeys(ARMS, lambda ctx: None))
        worker_signals = []

        def wait_for_stop(*args):
            worker_signals.append(dispatch._stop_event.wait(3))

        with (mock.patch.object(dispatch, '_run_lane', wait_for_stop),
              mock.patch.object(dispatcher_module, 'as_completed', side_effect=KeyboardInterrupt),
              self.assertRaises(KeyboardInterrupt)):
            dispatch.run()
        self.assertEqual(worker_signals, [True, True])

    def run_until(self, executors, **kwargs):
        return self.dispatcher(executors, parallel_lanes=False, **kwargs).run()

    def fresh_coordinator(self, tx, **kwargs):
        coord = MondayBudgetCoordinator(
            self.cohort, joint_requests=kwargs.get('joint_requests', 2500), joint_usd=kwargs.get('joint_usd', 500.0),
            allocations=kwargs.get('allocations', {'FG': (1300, 260.0), 'H': (1200, 240.0)}), transport=tx)
        if kwargs.get('initialize', True):
            coord.initialize()
        return coord

    def test_hard_crash_between_paid_turns_resumes_with_replay_and_no_rerun_of_verified_cells(self):
        crashed = {'done': False}

        def plan_fn(arm, task, seed, role):
            if arm == 'B' and not crashed['done']:
                crashed['done'] = True
                return ['write', 'crash']          # turn 1 is paid and settled, then the process dies
            return self.default_plan(arm, task, seed, role)

        cohort, coord, tx = self.campaign(plan_fn=plan_fn, stop_after=3)
        plan_calls = len(tx.calls)
        with live_support.fake_native_host(self.hub), live_runner_executors() as executors:
            with self.assertRaises(KeyboardInterrupt):
                self.run_until(executors)
            self.assertEqual(len(tx.calls), plan_calls + 1)
            state = read_json(queue_state_file(cohort))
            running = [k for k, c in state['cells'].items() if c['state'] == 'running']
            self.assertEqual(len(running), 1)
            crashed_key = running[0]
            self.assertEqual(coord.rows()['FG'][-1]['state'], 'completed')

            # "Restart": brand-new coordinator object over the same ledgers, new dispatcher, same artifacts.
            restarted = self.fresh_coordinator(tx)
            self.coord = restarted
            result = self.run_until(executors)
            self.assertEqual(result['status'], 'stopped')
        state = read_json(queue_state_file(cohort))
        cell = state['cells'][crashed_key]
        self.assertEqual((cell['state'], cell['attempts']), ('completed', 2))
        record = read_json(Path(cell['result_path']))
        self.assertEqual([call['cache_hit'] for call in record['calls']], [True, False])
        self.assertEqual(record['calls'][0]['new_spend_usd'], 0.0)
        # Paid exactly once per slot: transport calls == ledger rows, completed cells were not re-run.
        rows = restarted.rows()
        all_rows = rows['FG'] + rows['H']
        self.assertEqual(len(tx.calls), len(all_rows))
        self.assertEqual(len({r['request_slot'] for r in all_rows}), len(all_rows))
        completed = [k for k, c in state['cells'].items() if c['state'] == 'completed']
        self.assertGreaterEqual(len(completed), 3)
        self.assertTrue(all(state['cells'][k]['attempts'] == 1 for k in completed if k != crashed_key))

    def test_crash_during_a_request_leaves_an_orphan_that_blocks_until_reconciled_without_double_billing(self):
        tx = LiveTransport(crash_on_call=21)  # the first paid call after the 20 shared plans
        cohort, coord, tx = self.campaign(transport=tx)
        with live_support.fake_native_host(self.hub), live_runner_executors() as executors:
            with self.assertRaises(KeyboardInterrupt):
                self.run_until(executors)
            self.assertEqual(len(tx.calls), 21)
            restarted = self.fresh_coordinator(tx, initialize=False)
            with self.assertRaises(MondayIntegrityError):       # unreconciled in-flight reservation detected
                restarted.initialize()
            with self.assertRaises(MondayIntegrityError):
                restarted.verify()
            self.coord = restarted
            with self.assertRaises(MondayIntegrityError):       # resume refuses before any cell starts
                self.run_until(executors)
            self.assertEqual(len(tx.calls), 21)
            orphan = next(r for r in restarted.rows(allow_pending=True)['FG'] if r['state'] == 'reserved')
            self.assertEqual(orphan['arm'], 'B')
            restarted.reconcile_aborted(orphan['request_slot'], evidence='operator confirmed the call never settled')
            restarted.verify()
            summary = restarted.summary()
            self.assertEqual(summary['lanes']['FG']['aborted'], 1)
            self.assertGreaterEqual(summary['lanes']['FG']['conservative_usd'], orphan['bound_usd_conservative'])
            # An uncertain paid slot is never silently re-billed: the cell cannot resume, the campaign halts safe.
            with self.assertRaises(MondayIntegrityError):
                self.run_until(executors)
        self.assertEqual(len(tx.calls), 21)
        self.assertEqual(read_json(queue_state_file(cohort))['status'], 'halted')
        self.assertTrue(restarted.halt_path.is_file())
        self.assertFalse(decisions_seal_file(cohort).exists())

    def test_budget_refusal_halts_writes_budget_refusal_json_and_resume_is_refused_without_billing(self):
        cohort, coord, tx = self.campaign(joint_requests=30, joint_usd=50.0,
                                          allocations={'FG': (23, 45.0), 'H': (5, 5.0)})
        with live_support.fake_native_host(self.hub), live_runner_executors() as executors:
            with self.assertRaises(MondayBudgetRefusal):
                self.run_until(executors)
            self.assertTrue(coord.halt_path.is_file())
            self.assertIn('ceiling', read_json(coord.halt_path)['error'])
            state = read_json(queue_state_file(cohort))
            self.assertEqual(state['status'], 'halted')
            self.assertEqual(sum(c['state'] == 'completed' for c in state['cells'].values()), 1)
            self.assertEqual(sum(c['state'] == 'halted' for c in state['cells'].values()), 1)
            calls = len(tx.calls)
            rows = {lane: len(book) for lane, book in coord.rows().items()}
            # The refused request never reached the provider; every transport call has its ledger row.
            self.assertEqual(calls, rows['FG'] + rows['H'])
            with self.assertRaises(MondayBudgetRefusal):         # halt persists across a restart
                self.run_until(executors)
            self.assertEqual(len(tx.calls), calls)
            self.assertEqual({lane: len(book) for lane, book in coord.rows().items()}, rows)
        self.assertFalse(decisions_seal_file(cohort).exists())

    def test_pause_and_stop_sentinels_persist_and_resume_cleanly_with_real_runners(self):
        cohort, coord, tx = self.campaign(stop_after=2)
        with live_support.fake_native_host(self.hub), live_runner_executors() as executors:
            self.stop_file.write_text('pause before start\n', encoding='utf-8')
            first = self.run_until(executors)
            self.assertEqual((first['status'], first['completed_cells']), ('stopped', 0))
            self.assertEqual(len(tx.calls), 20)                  # only the shared plans were ever paid
            self.assertEqual(self.run_until(executors)['completed_cells'], 0)   # the sentinel persists
            self.stop_file.unlink()
            self.stop_file = self.base / 'STOP'                  # either sentinel name works
            second = self.run_until(executors)
            self.assertEqual(second['status'], 'stopped')
            self.assertGreaterEqual(second['completed_cells'], 2)
            calls = len(tx.calls)
            done = {k: c['result_sha256'] for k, c in read_json(queue_state_file(cohort))['cells'].items()
                    if c['state'] == 'completed'}
            self.stop_file.unlink()
            self.stop_after = 4
            third = self.run_until(executors)
        self.assertEqual(third['status'], 'stopped')
        state = read_json(queue_state_file(cohort))
        for key, result_sha in done.items():
            self.assertEqual(state['cells'][key]['result_sha256'], result_sha)
            self.assertEqual(state['cells'][key]['attempts'], 1)
        self.assertGreater(len(tx.calls), calls)


class TestLiveInvariant9FailedAttemptsReconcile(LiveCampaignBase):
    def test_c_plus_paid_failure_takes_precedence_over_retryable_infrastructure(self):
        cohort, _, _ = self.campaign()
        attempts = []

        def failed_replan(ctx):
            attempts.append(ctx.attempt)
            return {'exit_status': 'infra_error', 'error_category': 'infra_error',
                    'c_plus': {'error_category': 'provider_failure'}}

        dispatcher = self.dispatcher(dict.fromkeys(ARMS, failed_replan), parallel_lanes=False)
        dispatcher._load_or_init_queue(self.manifest, self.bindings)
        key = cell_key('C+', cohort.task_ids[0], SEEDS[0])
        with self.assertRaisesRegex(MondayIntegrityError, 'provider_failure'):
            dispatcher._execute_one_cell(key, self.manifest, self.bindings)
        self.assertEqual(attempts, [1])
        cell = read_json(queue_state_file(cohort))['cells'][key]
        self.assertEqual(cell['attempt_history'][0]['error_category'], 'provider_failure')

    def test_provider_failure_stays_billed_is_never_retried_and_reconciles_across_both_ledgers(self):
        tx = LiveTransport(fail_on_call=21)  # first paid call after the 20 shared plans fails at the provider
        cohort, coord, tx = self.campaign(transport=tx)
        with live_support.fake_native_host(self.hub), live_runner_executors() as executors:
            with self.assertRaises(MondayIntegrityError) as caught:
                self.dispatcher(executors, parallel_lanes=False).run()
            self.assertIn('provider_failure', str(caught.exception))
            calls = len(tx.calls)
            self.assertEqual(calls, 21)
            summary = coord.summary()
            self.assertEqual(summary['lanes']['FG']['failed'], 1)
            failed = next(r for r in coord.rows()['FG'] if r['state'] == 'provider_error')
            self.assertEqual(failed['arm'], 'B')
            # A failed paid attempt keeps its full conservative reservation in the joint total.
            expected = math.fsum(
                (r['bound_usd_conservative'] if r['state'] != 'completed' else 6 * r['cost_usd_standard'])
                for lane in coord.rows().values() for r in lane)
            self.assertAlmostEqual(summary['joint_conservative_usd'], expected, places=5)
            self.assertEqual(summary['joint_requests'], len(tx.calls))
            # Restarting never re-bills the failed slot: the queue stays failed and nothing reaches the transport.
            with self.assertRaises(MondayIntegrityError):
                self.dispatcher(executors, parallel_lanes=False).run()
            self.assertEqual(len(tx.calls), calls)
        state = read_json(queue_state_file(cohort))
        failed_cells = [c for c in state['cells'].values() if c['state'] in ('failed', 'halted')]
        self.assertEqual(len(failed_cells), 1)
        self.assertEqual(failed_cells[0]['arm'], 'B')
        self.assertEqual(failed_cells[0]['attempts'], 1)
        self.assertFalse(decisions_seal_file(cohort).exists())


class TestLiveFreezeBoundaryVerifications(LiveCampaignBase):
    def test_v1_v2_trigger_and_abstention_accounting_is_explicit(self):
        from types import SimpleNamespace
        from h import policies
        from h.monday.live_runners import _adapt_native_record

        cohort, _, _ = self.campaign(selected_h_policy='H-P-Stress-EA')
        ctx_dir = self.base / 'adapt_check'
        ctx_dir.mkdir(parents=True, exist_ok=True)
        out_dir = ctx_dir / 'out'
        out_dir.mkdir(parents=True, exist_ok=True)
        sub_bytes = b'print(1)\n'
        (out_dir / 'submission.py').write_bytes(sub_bytes)
        sub_sha = sha256_bytes(sub_bytes)

        ctx = SimpleNamespace(
            arm='H', task_id=cohort.task_ids[0], seed=SEEDS[0],
            key=cell_key('H', cohort.task_ids[0], SEEDS[0]),
            campaign_sha256=self.manifest['campaign_sha256'],
            cohort=cohort, attempt=1, cell_dir=ctx_dir,
            h_policy={'name': 'H-P-Stress-EA', 'sha256': policies.policy_sha256('H-P-Stress-EA')},
        )
        run = SimpleNamespace(slots=[], calls=[], replays=set(), judge_call_counts=[])

        rec_skip = {
            'mode': 'H-P-Stress-EA',
            'policy_sha256': policies.policy_sha256('H-P-Stress-EA'),
            'exit_status': 'Submitted',
            'accepted_stage': 'local',
            'submission_sha256': sub_sha,
            'local': {
                'elapsed_seconds': 5.0, 'inference_seconds': 2.0,
                'verification': {
                    'verifier': 'v1_timing', 'triggered': False, 'sandbox_ran': False,
                    'runs': [], 'abstention_reason': None, 'reason': 'not_triggered',
                },
            },
            'accounting': {'local_inference_seconds': 2.0},
        }
        adapted_skip = _adapt_native_record(ctx, out_dir, rec_skip, run)
        self.assertTrue(adapted_skip['h_stages']['v1_evaluated'])
        self.assertFalse(adapted_skip['h_stages']['v1_triggered'])
        self.assertFalse(adapted_skip['h_stages']['v1_sandbox_ran'])
        self.assertFalse(adapted_skip['h_stages']['v1_abstained'])
        self.assertEqual(adapted_skip['h_stages']['v1_reason'], 'not_triggered')

        rec_v1_abs = dict(rec_skip, local={
            'elapsed_seconds': 5.5, 'inference_seconds': 2.1,
            'verification': {
                'verifier': 'v1_timing', 'triggered': True, 'sandbox_ran': False,
                'runs': [], 'abstention_reason': 'unsupported_phrase', 'reason': 'unsupported_grammar',
            },
        })
        adapted_v1_abs = _adapt_native_record(ctx, out_dir, rec_v1_abs, run)
        self.assertTrue(adapted_v1_abs['h_stages']['v1_triggered'])
        self.assertFalse(adapted_v1_abs['h_stages']['v1_sandbox_ran'])
        self.assertTrue(adapted_v1_abs['h_stages']['v1_abstained'])

        rec_trig = dict(rec_skip, local={
            'elapsed_seconds': 6.0, 'inference_seconds': 2.5,
            'verification': {
                'verifier': 'v1_timing', 'triggered': True, 'reason': 'timing_passed',
                'sandbox': {'ok': True, 'exec_seconds': 0.12}, 'outer_wall_seconds': 0.45,
            },
        })
        adapted_trig = _adapt_native_record(ctx, out_dir, rec_trig, run)
        self.assertTrue(adapted_trig['h_stages']['v1_evaluated'])
        self.assertTrue(adapted_trig['h_stages']['v1_triggered'])
        self.assertTrue(adapted_trig['h_stages']['v1_sandbox_ran'])

        rec_v2_abs = dict(rec_skip, local={
            'elapsed_seconds': 7.0, 'inference_seconds': 3.0,
            'verification': {'verifier': 'v2_tier2_diff', 'reason': 'v1_failed:unsupported_grammar'},
        })
        adapted_v2 = _adapt_native_record(ctx, out_dir, rec_v2_abs, run)
        self.assertTrue(adapted_v2['h_stages']['v2_evaluated'])
        self.assertFalse(adapted_v2['h_stages']['v2_triggered'])
        self.assertTrue(adapted_v2['h_stages']['v2_abstained'])

    def test_monday_h_p_stress_ea_pins_verifier_sandbox_image_id(self):
        from h import verify_local
        from h.monday.live_runners import _swapped

        cohort, _, _ = self.campaign(selected_h_policy='H-P-Stress-EA')
        captured_images = []
        orig_run = verify_local.run_sandbox_batch

        def spy_run_sandbox_batch(*args, **kwargs):
            captured_images.append(kwargs.get('image'))
            return {
                'ok': True, 'status': 'passed', 'exec_seconds': 0.05,
                'max_case_exec_seconds': 0.05, 'inner_wall_seconds': 0.06,
                'outer_wall_seconds': 0.10, 'container_overhead_seconds': 0.04,
                'diff_matches': None, 'diff_total': None, 'runs': [],
            }

        # Verify pinned_sandbox_batch injects the exact preflight-verified Docker image ID.
        with _swapped(verify_local, 'run_sandbox_batch', spy_run_sandbox_batch):
            with live_support.fake_native_host(self.hub), live_runner_executors() as executors:
                dispatcher = self.dispatcher(executors, parallel_lanes=False)
                dispatcher._load_or_init_queue(self.manifest, self.bindings)
                key = cell_key('H', cohort.task_ids[0], SEEDS[0])
                # Force V1 to invoke run_sandbox_batch during this single H-P-Stress-EA cell
                orig_v1 = verify_local.run_timing_verification

                def force_v1(code, statement, **kw):
                    res = verify_local.run_sandbox_batch([code], [('synthetic', '1\n')], per_run_cap_s=2.0, batch_cap_s=2.0)
                    return {'verifier': 'v1_timing', 'triggered': True, 'passed': True, 'reason': 'timing_passed',
                            'sandbox': res, 'outer_wall_seconds': res['outer_wall_seconds']}

                with _swapped(verify_local, 'run_timing_verification', force_v1):
                    dispatcher._execute_one_cell(key, self.manifest, self.bindings)

        self.assertEqual(len(captured_images), 1)
        self.assertEqual(captured_images[0], SYNTHETIC_DOCKER_IMAGES['python:3.11-slim-bookworm'])
        self.assertIsNot(orig_run, spy_run_sandbox_batch)

