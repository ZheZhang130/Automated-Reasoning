"""Outcome-free provenance sentinel (M04), 4-arm hidden scorer + B-Guard shadow (M07), and full accounting report (M08)."""

import math
import re
from collections import defaultdict
from pathlib import Path

from guided_agent.common import read_json, sha256_bytes, sha256_file, utc_now, write_json
from h import c_plus, ledger_h, policies

from . import ARMS, SEEDS, MondayIntegrityError, canonical_path, cell_key, digest, is_sha
from . import dispatcher as monday_dispatcher
from .ledger_bridge import ARM_LEDGER, PENDING_STATES, MondayBudgetCoordinator, request_costs
from .plans import PLAN_ARMS
from .staging import MondayCohort

SCORES_SCHEMA = 'csc2108-monday-hidden-scores-v1'
REPORT_SCHEMA = 'csc2108-monday-report-v1'

# Student-t two-sided 95% critical values by df (exact for n=20 -> df=19).
_T_CRIT_95 = {
    1: 12.706205, 2: 4.302653, 3: 3.182446, 4: 2.776445, 5: 2.570582,
    6: 2.446912, 7: 2.364624, 8: 2.306004, 9: 2.262157, 10: 2.228139,
    11: 2.200985, 12: 2.178813, 13: 2.160369, 14: 2.144787, 15: 2.131450,
    16: 2.119905, 17: 2.109816, 18: 2.100922, 19: 2.093024, 20: 2.085963,
    24: 2.063899, 29: 2.045230, 59: 2.000995,
}

FORBIDDEN_RUNTIME_KEYS = frozenset({
    'difficulty', 'difficulty_label', 'difficulty_stratum', 'task_id', 'task_ids',
    'hidden_pass', 'hidden_status', 'hidden_passed', 'hidden_total', 'hidden_verdict',
    'hidden_suite_sha256', 'hidden_tests_sha256', 'archive_outcome', 'prior_hidden_pass',
    'historical_pass_rate', 'historical_outcome', 'b_live_verdict', 'b_guard_verdict',
    'scoring_binding', 'ground_truth', 'oracle_label',
})

ALLOWED_H_POLICY_KEYS = frozenset({
    'exit_status', 'submission_sha256', 'actions', 'repairs', 'elapsed_seconds',
    'inference_seconds', 'replayed_wait_seconds', 'turns', 'first_reply_tokens',
    'public_checks', 'truncations', 'format_errors', 'public_failures',
    'public_hash_mismatches', 'error_category', 'escalation_reason',
    'local_verify', 'ast_features', 'statement_features', 'code_lines', 'code_bytes',
    'remaining_seconds', 'frontier_calls', 'frontier_actions', 'snapshot_sha256',
    'v1_result', 'v2_result',
})

_HASH_VALUE_KEYS = frozenset({
    'submission_sha256', 'source_sha256', 'judge_source_sha256', 'snapshot_sha256',
    'code_sha256', 'tests_sha256', 'statement_sha256',
})


class MondayLeakageError(MondayIntegrityError):
    """A runtime policy input, prompt, or artifact violated outcome-free isolation (M04)."""


# --------------------------------------------------------------------------- M04: Leakage & Provenance Sentinel

def _scan_value(value, path, *, forbidden_values):
    if isinstance(value, dict):
        for key, item in value.items():
            key_str = str(key)
            key_low = key_str.casefold()
            if (key_low in FORBIDDEN_RUNTIME_KEYS
                    or 'hidden' in key_low
                    or 'difficulty' in key_low
                    or 'archive_outcome' in key_low):
                raise MondayLeakageError(f'Forbidden runtime key {key_str!r} at {path}')
            _scan_value(item, f'{path}.{key_str}', forbidden_values=forbidden_values)
    elif isinstance(value, (list, tuple, set)):
        for idx, item in enumerate(value):
            _scan_value(item, f'{path}[{idx}]', forbidden_values=forbidden_values)
    elif isinstance(value, str) and forbidden_values:
        leaf = path.rsplit('.', 1)[-1].split('[', 1)[0]
        if leaf in _HASH_VALUE_KEYS:
            return
        for sentinel in forbidden_values:
            if sentinel and sentinel in value:
                raise MondayLeakageError(f'Forbidden sentinel value {sentinel!r} leaked into runtime at {path}')


def assert_outcome_free_policy_input(policy_input, *, allowed_keys=None, forbidden_values=None):
    """Fail-closed check ensuring H policy/routing inputs contain zero difficulty/task_id/hidden signals."""
    if not isinstance(policy_input, dict):
        raise MondayLeakageError('H policy input must be a mapping')
    allow = ALLOWED_H_POLICY_KEYS if allowed_keys is None else frozenset(allowed_keys)
    unexpected = set(policy_input) - allow
    if unexpected:
        raise MondayLeakageError(f'Unexpected H policy input keys: {sorted(unexpected)}')
    _scan_value(policy_input, 'policy_input', forbidden_values=tuple(forbidden_values or ()))
    return True


def assert_c_plus_prompt_isolation(messages, *, statement, plan_text):
    """Verify C+ frontier wire payload carries ONLY statement, original plan, and generic notice."""
    expected = c_plus.frontier_messages(statement, plan_text)
    if messages != expected:
        raise MondayLeakageError('C+ frontier messages violate strict statement+plan-only isolation')
    return True


def assert_outcome_free_runtime_environment(
    cohort,
    freeze_manifest,
    *,
    policy_inputs=None,
    c_plus_messages=None,
    forbidden_values=None,
):
    """Comprehensive M04 runtime provenance, fresh cache, seal ordering, and policy-input sentinel check."""
    if not isinstance(cohort, MondayCohort):
        raise MondayLeakageError('Runtime provenance check requires a verified MondayCohort')
    cohort.verify()

    campaign_sha = freeze_manifest.get('campaign_sha256')
    if not is_sha(campaign_sha):
        raise MondayLeakageError('Freeze manifest missing valid campaign_sha256')

    cache_root = canonical_path(cohort.root / 'caches' / campaign_sha[:12])
    if (not cache_root.is_relative_to(cohort.root)
            or monday_dispatcher.PROTECTED_CACHE_ROOTS.intersection(p.casefold() for p in cache_root.parts)):
        raise MondayLeakageError(f'Monday cache path is not isolated: {cache_root}')

    # Confirm runtime modules do not import the retrospective offline analyzer.
    if 'analyze_h1' in vars(policies) or 'analyze_h1' in vars(monday_dispatcher):
        raise MondayLeakageError('Retrospective analyzer imported into runtime policy/dispatcher module')

    seal_path = monday_dispatcher.decisions_seal_file(cohort)
    scores_path = cohort.root / 'scoring' / 'monday_hidden_scores.json'
    if seal_path.is_file() and scores_path.is_file():
        seal = read_json(seal_path)
        scores = read_json(scores_path)
        if scores.get('scoring_started_utc', '') < seal.get('decisions_sealed_utc', ''):
            raise MondayLeakageError('Hidden scoring timestamp precedes route decision seal')

    sentinels = list(forbidden_values or ())
    checked_inputs = 0
    for item in policy_inputs or ():
        assert_outcome_free_policy_input(item, forbidden_values=sentinels)
        checked_inputs += 1

    checked_c_plus = 0
    for entry in c_plus_messages or ():
        assert_c_plus_prompt_isolation(
            entry['messages'], statement=entry['statement'], plan_text=entry['plan_text']
        )
        checked_c_plus += 1

    return {
        'ok': True,
        'campaign_sha256': campaign_sha,
        'cache_root': str(cache_root),
        'policy_inputs_checked': checked_inputs,
        'c_plus_payloads_checked': checked_c_plus,
        'runtime_hidden_dirs': 0,
        'runtime_difficulty_keys': 0,
    }


# --------------------------------------------------------------------------- M07: Normalization, Scorer & B-Guard Shadow

_HEREDOC_PATTERNS = (
    # cat <<'EOF' > /workspace/solution.py\n...\nEOF
    re.compile(
        r"""cat\s+<<-?\s*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\1\s*>\s*(?:/workspace/)?solution\.py[^\n]*\n(.*?)\n[ \t]*\2(?:[ \t]*(?:\n|$))""",
        re.S,
    ),
    # cat > /workspace/solution.py <<'EOF'\n...\nEOF
    re.compile(
        r"""cat\s+>\s*(?:/workspace/)?solution\.py\s+<<-?\s*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\1[^\n]*\n(.*?)\n[ \t]*\2(?:[ \t]*(?:\n|$))""",
        re.S,
    ),
)


def recover_action2_bytes_readonly(b_record, *, expected_sha256, cell_dir=None):
    """Pure read-only recovery of Action-2 solution.py bytes without executing any shell commands."""
    if not is_sha(expected_sha256):
        return None, None

    # 1. Check an explicitly archived read-only snapshot if recorded by the runner.
    snap_path = b_record.get('action2_snapshot_path')
    if isinstance(snap_path, str) and snap_path.strip():
        candidate_path = Path(snap_path)
        if not candidate_path.is_absolute() and cell_dir is not None:
            candidate_path = Path(cell_dir) / candidate_path
        if candidate_path.is_file():
            raw = candidate_path.read_bytes()
            if sha256_bytes(raw) == expected_sha256:
                return raw, 'readonly_snapshot_file'

    snap_text = b_record.get('action2_snapshot_text')
    if isinstance(snap_text, str):
        raw = snap_text.encode('utf-8')
        if sha256_bytes(raw) == expected_sha256:
            return raw, 'readonly_snapshot_text'

    # 2. Scan recorded Turn-1 / Turn-2 pre-check shell commands for literal heredoc writes.
    commands = []
    for event in b_record.get('trajectory_events') or b_record.get('events') or ():
        if isinstance(event, dict):
            action_idx = event.get('action')
            if action_idx is None or action_idx <= 2:
                cmd = event.get('command')
                if isinstance(cmd, str):
                    commands.append(cmd)
        elif isinstance(event, str):
            commands.append(event)
    for cmd in b_record.get('turn1_commands') or ():
        if isinstance(cmd, str):
            commands.append(cmd)

    for cmd in commands:
        for pattern in _HEREDOC_PATTERNS:
            for match in pattern.finditer(cmd):
                body = match.group(3)
                for candidate_str in (body + '\n', body):
                    raw = candidate_str.encode('utf-8')
                    if sha256_bytes(raw) == expected_sha256:
                        return raw, 'turn1_heredoc_recovery'
    return None, None


def _extract_calls(record):
    if isinstance(record.get('calls'), list):
        return record['calls']
    if isinstance((record.get('coder') or {}).get('calls'), list):
        return record['coder']['calls']
    if isinstance((record.get('frontier') or {}).get('calls'), list):
        return record['frontier']['calls']
    return []


def _extract_public_checks(record):
    if isinstance(record.get('public_checks'), list):
        return record['public_checks']
    if isinstance((record.get('frontier') or {}).get('public_checks'), list):
        return record['frontier']['public_checks']
    if isinstance(record.get('public_trace'), list):
        return record['public_trace']
    return []


def normalize_cell_result(record, *, cell_dir):
    """Normalize B, C+, G, and H runner records into one common Monday cell schema."""
    arm = record['arm']
    task_id = record['task_id']
    seed = record['seed']
    key = record.get('key') or cell_key(arm, task_id, seed)
    sub_sha = record.get('submission_sha256')
    sub_path = str(canonical_path(Path(cell_dir) / 'submission.py')) if sub_sha else None

    local = record.get('local') or {}
    frontier = record.get('frontier') or {}
    h_stages = record.get('h_stages') or {}

    stage2_entered = None
    frontier_guard_fired = False
    if arm == 'H':
        stage2_entered = bool(
            record.get('stage2_entered')
            if record.get('stage2_entered') is not None
            else bool(frontier)
        )
        frontier_guard_fired = bool(
            record.get('frontier_guard_fired')
            or frontier.get('exit_status') == 'GuardedEarlyStop'
            or record.get('exit_status') == 'GuardedEarlyStop'
        )

    local_inf = float(
        record.get('local_inference_seconds')
        if record.get('local_inference_seconds') is not None
        else (local.get('inference_seconds') or 0.0)
    )
    api_wait = float(
        record.get('api_wait_seconds')
        if record.get('api_wait_seconds') is not None
        else (record.get('coder_api_latency_seconds')
              or record.get('frontier_wait_seconds')
              or (record.get('accounting') or {}).get('frontier_api_wait_seconds')
              or 0.0)
    )

    return {
        'campaign_sha256': record['campaign_sha256'],
        'cohort_sha256': record['cohort_sha256'],
        'key': key,
        'arm': arm,
        'task_id': task_id,
        'seed': seed,
        'terminal_status': record.get('terminal_status'),
        'exit_status': record.get('exit_status'),
        'error_category': record.get('error_category'),
        'submission_sha256': sub_sha,
        'submission_path': sub_path,
        'has_submission': sub_sha is not None,
        'accepted_stage': record.get('accepted_stage'),
        'stage2_entered': stage2_entered,
        'frontier_guard_fired': frontier_guard_fired,
        'fallback_diagnostic': bool(record.get('fallback')),
        'wall_seconds': float(record.get('wall_seconds') or record.get('outer_wall_seconds') or 0.0),
        'local_inference_seconds': local_inf,
        'api_wait_seconds': api_wait,
        'v1_evaluated': bool(h_stages.get('v1_evaluated', h_stages.get('v1_triggered', False))),
        'v1_triggered': bool(h_stages.get('v1_triggered', False)),
        'v1_sandbox_ran': bool(h_stages.get('v1_sandbox_ran', False)),
        'v1_abstained': bool(h_stages.get('v1_abstained', False)),
        'v1_reason': h_stages.get('v1_reason'),
        'v1_verification_seconds': float(h_stages.get('v1_verification_seconds', 0.0) or 0.0),
        'v2_evaluated': bool(h_stages.get('v2_evaluated', h_stages.get('v2_triggered', False))),
        'v2_triggered': bool(h_stages.get('v2_triggered', False)),
        'v2_abstained': bool(h_stages.get('v2_abstained', False)),
        'v2_reason': h_stages.get('v2_reason'),
        'v2_verification_seconds': float(h_stages.get('v2_verification_seconds', 0.0) or 0.0),
        'reasoning_assist_calls': int(h_stages.get('reasoning_assist_calls', 0) or 0),
        'reasoning_assist_seconds': float(h_stages.get('reasoning_assist_seconds', 0.0) or 0.0),
        'reasoning_assist_cold_usd': float(h_stages.get('reasoning_assist_cold_usd', 0.0) or 0.0),
        'reasoning_assist_cached_usd': float(h_stages.get('reasoning_assist_cached_usd', 0.0) or 0.0),
        'infra_retries': int(record.get('infra_retries') or 0),
        'attempt_history': list(record.get('attempt_history') or []),
        'plan_artifact_sha256': record.get('plan_artifact_sha256'),
        'ledger_slots': list(record.get('ledger_slots') or []),
        'calls': _extract_calls(record),
        'public_checks': _extract_public_checks(record),
        'raw': record,
        'cell_dir': str(cell_dir),
    }


def _verify_verdict(verdict, *, task_id, expected_code_sha, expected_suite_sha):
    if (not isinstance(verdict, dict)
            or verdict.get('task_id') != task_id
            or verdict.get('suite') != 'hidden'
            or verdict.get('code_sha256') != expected_code_sha
            or verdict.get('tests_sha256') != expected_suite_sha
            or verdict.get('status') not in ('pass', 'candidate_failure')):
        raise MondayIntegrityError(
            f'Hidden verdict failed binding verification for {task_id} (code={expected_code_sha})'
        )
    return verdict


def _native_hidden_scorer(manifest):
    """Real frozen-judge hidden scorer: binds the judge's own case digest and the cohort's suite SHA-256."""
    from guided_agent import backend
    from h.firewall import _suite_hashes

    from .live_runners import judge_case_digest

    def score(task, source, *, hidden_suite_sha256, judge_root):
        hashes = _suite_hashes(judge_root / 'hidden' / task)
        if digest(hashes) != hidden_suite_sha256:
            raise MondayIntegrityError(f'Hidden input bytes changed for {task}')
        judge = backend.judge_client(judge_root.parent, 'hidden')
        if canonical_path(judge.root) != canonical_path(judge_root):
            raise MondayIntegrityError(f'Hidden judge root differs from authorized artifacts for {task}')
        judge.tasks = [task]
        judge.name = f"csc2108-mon-score-{manifest['campaign_sha256'][:12]}"
        environment = manifest['environment']
        judge.image = environment['docker_images'][f"csc2108-judge:{environment['judge_version']}"]
        try:
            judge.up()
            result = judge.run(task, source)
        finally:
            judge.down()
        if (result.get('judge_version') != environment['judge_version']
                or result.get('suite') != 'hidden'
                or result.get('task_id') != task
                or result.get('status') not in ('pass', 'candidate_failure')
                or result.get('code_sha256') != sha256_bytes(source)
                or result.get('tests_sha256') != judge_case_digest(hashes)):
            raise MondayIntegrityError(f'Native hidden judge returned an unbound suite for {task}')
        return result | {'native_tests_sha256': result['tests_sha256'], 'tests_sha256': hidden_suite_sha256}

    return score


def _calls_cost_bundle(rows):
    cold = cached = cons = 0.0
    in_tok = c_tok = out_tok = r_tok = 0
    missing_usage = 0
    for row in rows:
        costs = request_costs(row)
        u = ledger_h._usage(row.get('usage') or {})
        if costs['cold_usd'] is None:
            missing_usage += 1
        else:
            cold += costs['cold_usd']
            cached += costs['project_cached_usd']
        cons += costs['conservative_usd']
        in_tok += u['input_tokens'] or 0
        c_tok += u['cached_input_tokens'] or 0
        out_tok += u['output_tokens'] or 0
        r_tok += u['reasoning_tokens'] or 0
    return {
        'requests': len(rows),
        'input_tokens': in_tok,
        'cached_input_tokens': c_tok,
        'output_tokens': out_tok,
        'reasoning_tokens': r_tok,
        'cold_usd': round(cold, 8),
        'project_cached_usd': round(cached, 8),
        'conservative_usd': round(cons, 8),
        'missing_usage_requests': missing_usage,
    }


def _evaluate_b_guard_conditions(norm_b, b_ledger_rows):
    """Evaluate all 4 official B-Guard firing conditions read-only from official B logs + ledger rows."""
    raw = norm_b['raw']
    calls = b_ledger_rows if b_ledger_rows else norm_b['calls']
    turn1 = calls[0] if len(calls) >= 1 else None
    turn2 = calls[1] if len(calls) >= 2 else None

    turn1_tokens = None
    if turn1 is not None:
        usage = turn1.get('usage') or {}
        turn1_tokens = policies.token_count(usage.get('completion_tokens'))

    cond_turn1_tokens = turn1_tokens is not None and 0 <= turn1_tokens <= 1024
    cond_turn1_not_truncated = (
        turn1 is not None
        and turn2 is not None
        and turn1.get('state', 'completed') == 'completed'
        and turn2.get('state', 'completed') == 'completed'
        and turn1.get('finish_reason') == 'stop'
        and turn2.get('finish_reason') == 'stop'
    )

    checks = norm_b['public_checks']
    first_auth = next(
        (c for c in checks if c.get('authoritative', True) is True),
        None,
    )
    action_idx = None
    check_status = None
    action2_sha = None
    passed_cnt = total_cnt = None
    if first_auth is not None:
        action_idx = first_auth.get('action_index', first_auth.get('action'))
        check_status = first_auth.get('status')
        passed_cnt = first_auth.get('passed')
        total_cnt = first_auth.get('total')
        action2_sha = first_auth.get('source_sha256')

    # Live parity (``policies.frontier_guard``): the guard fires only when exactly two paid calls and two actions
    # have happened. ``model_calls_at_check`` is recorded by the Monday adapter; legacy records omit it.
    calls_at_check = first_auth.get('model_calls_at_check') if first_auth is not None else None
    cond_two_calls_at_check = calls_at_check is None or calls_at_check == 2

    cond_action2_public_passed = (
        first_auth is not None
        and action_idx == 2
        and check_status in ('pass', 'passed')
        and type(total_cnt) is int and total_cnt > 0
        and type(passed_cnt) is int and passed_cnt == total_cnt
        and is_sha(action2_sha)
        and action2_sha != sha256_bytes(b'')
        and cond_two_calls_at_check
    )

    # Repairs started by action 2. A repair group only opens after an authoritative failure, so when the record
    # does not state it, count authoritative failures at or before action 2 (never the final n_repairs, which also
    # includes repairs after the guard point and would wrongly suppress a live guard fire).
    if 'repairs_at_action2' in raw:
        repairs_at_2 = raw['repairs_at_action2']
    elif first_auth is not None and 'repairs' in first_auth:
        repairs_at_2 = first_auth['repairs']
    else:
        repairs_at_2 = sum(
            1 for c in checks
            if c.get('authoritative', True) is True
            and c.get('status') not in ('pass', 'passed')
            and (c.get('action_index', c.get('action')) or 0) <= 2
        )
    cond_repairs_zero = type(repairs_at_2) is int and repairs_at_2 == 0

    fired = bool(
        cond_turn1_tokens and cond_turn1_not_truncated and cond_action2_public_passed and cond_repairs_zero
    )
    return {
        'turn1_tokens': turn1_tokens,
        'turn1_tokens_le_1024': cond_turn1_tokens,
        'turn1_truncated': not cond_turn1_not_truncated,
        'action2_public_passed': cond_action2_public_passed,
        'repairs_at_action2': repairs_at_2,
        'repairs_eq_0': cond_repairs_zero,
        'two_calls_at_action2': cond_two_calls_at_check,
        'guard_fired': fired,
        'action2_source_sha256': action2_sha if cond_action2_public_passed else None,
    }


def reconstruct_b_guard_shadow(
    b_cells,
    b_hidden_scores,
    scoring_binding,
    b_ledger_rows_by_key,
    *,
    hidden_scorer,
    judge_root,
    verdict_cache=None,
):
    """Read-only B-Guard shadow postprocessor covering all 4 cases (M07)."""
    cache = {} if verdict_cache is None else verdict_cache
    shadow_cells = {}
    counts = {
        'total': 0,
        'guard_fired': 0,
        'non_fire': 0,
        'fire_exact_match': 0,
        'fire_recovered_rescored': 0,
        'unresolved_mismatch': 0,
        'resolved_passes': 0,
        'resolved_fails': 0,
    }

    for key, norm_b in sorted(b_cells.items()):
        counts['total'] += 1
        task_id = norm_b['task_id']
        seed = norm_b['seed']
        suite_sha = scoring_binding['tasks'][task_id]['hidden_suite_sha256']
        b_rows = sorted(b_ledger_rows_by_key.get(key, []), key=lambda r: r['turn'])
        cond = _evaluate_b_guard_conditions(norm_b, b_rows)
        final_score = b_hidden_scores[key]
        final_sha = norm_b['submission_sha256']
        final_verdict = final_score.get('verdict')

        if not cond['guard_fired']:
            counts['non_fire'] += 1
            shadow_costs = _calls_cost_bundle(b_rows)
            shadow_pass = final_score['hidden_pass']
            shadow_status = final_score['hidden_status']
            shadow_case = 'non_fire'
            verdict_source = 'non_fire_fallthrough'
            recovery_method = None
            shadow_verdict = final_verdict
        else:
            counts['guard_fired'] += 1
            shadow_costs = _calls_cost_bundle(b_rows[:2])
            a2_sha = cond['action2_source_sha256']
            if a2_sha == final_sha and final_verdict is not None:
                _verify_verdict(
                    final_verdict, task_id=task_id, expected_code_sha=a2_sha, expected_suite_sha=suite_sha
                )
                counts['fire_exact_match'] += 1
                shadow_case = 'fire_exact_match'
                shadow_pass = final_verdict['status'] == 'pass'
                shadow_status = final_verdict['status']
                verdict_source = 'exact_sha_reuse'
                recovery_method = None
                shadow_verdict = final_verdict
            else:
                recovered, method = recover_action2_bytes_readonly(
                    norm_b['raw'], expected_sha256=a2_sha, cell_dir=norm_b['cell_dir']
                )
                if recovered is not None:
                    cache_key = (task_id, suite_sha, a2_sha)
                    if cache_key not in cache:
                        verdict = hidden_scorer(
                            task_id, recovered, hidden_suite_sha256=suite_sha, judge_root=judge_root
                        )
                        cache[cache_key] = _verify_verdict(
                            verdict, task_id=task_id, expected_code_sha=a2_sha, expected_suite_sha=suite_sha
                        )
                    shadow_verdict = cache[cache_key]
                    counts['fire_recovered_rescored'] += 1
                    shadow_case = 'fire_recovered_rescored'
                    shadow_pass = shadow_verdict['status'] == 'pass'
                    shadow_status = shadow_verdict['status']
                    verdict_source = 'recovered_offline_rescored'
                    recovery_method = method
                else:
                    counts['unresolved_mismatch'] += 1
                    shadow_case = 'unresolved_mismatch'
                    shadow_pass = None
                    shadow_status = 'unresolved_mismatch'
                    verdict_source = 'unresolved_mismatch'
                    recovery_method = None
                    shadow_verdict = None

        if shadow_pass is True:
            counts['resolved_passes'] += 1
        elif shadow_pass is False:
            counts['resolved_fails'] += 1

        shadow_cells[key] = {
            'key': key,
            'task_id': task_id,
            'seed': seed,
            'conditions': cond,
            'guard_fired': cond['guard_fired'],
            'shadow_case': shadow_case,
            'action2_source_sha256': cond['action2_source_sha256'],
            'final_b_source_sha256': final_sha,
            'same_sha_as_final_b': bool(cond['action2_source_sha256'] and cond['action2_source_sha256'] == final_sha),
            'recovery_method': recovery_method,
            'verdict_source': verdict_source,
            'shadow_status': shadow_status,
            'shadow_pass': shadow_pass,
            'verdict': shadow_verdict,
            'costs': shadow_costs,
            'wall_seconds': None,
            'latency_available': False,
        }

    return {'summary': counts, 'cells': shadow_cells}


def _sealed_decisions(cohort, manifest):
    core = {key: value for key, value in manifest.items() if key not in ('campaign_sha256', 'created_utc')}
    if manifest.get('campaign_sha256') != digest(core):
        raise MondayIntegrityError('Monday freeze manifest changed after dispatch')
    seal_path = monday_dispatcher.decisions_seal_file(cohort)
    if not seal_path.is_file():
        raise MondayIntegrityError('Route decisions must be sealed before hidden scoring')
    seal = read_json(seal_path)
    seal_core = {k: v for k, v in seal.items() if k not in ('seal_sha256', 'decisions_sealed_utc')}
    if (seal.get('schema') != monday_dispatcher.SEAL_SCHEMA
            or seal.get('campaign_sha256') != manifest['campaign_sha256']
            or seal.get('cohort_sha256') != cohort.binding_sha256
            or seal.get('seal_sha256') != digest(seal_core)
            or len(seal.get('cells') or {}) != 240
            or set(seal['cells']) != set(manifest['schedule']['cell_keys'])):
        raise MondayIntegrityError('Sealed decision manifest failed integrity verification')
    return seal


def _sealed_result(key, sealed):
    rpath = canonical_path(sealed['result_path'])
    if not rpath.is_file() or sha256_file(rpath) != sealed['result_sha256']:
        raise MondayIntegrityError(f'Sealed cell result changed: {key}')
    norm = normalize_cell_result(read_json(rpath), cell_dir=rpath.parent)
    if norm['key'] != key or norm['submission_sha256'] != sealed['submission_sha256']:
        raise MondayIntegrityError(f'Sealed submission binding mismatch on {key}')
    return norm


def score_monday_campaign(cohort, coordinator, freeze_manifest_path=None, *, hidden_scorer=None):
    """Score all 240 sealed cells against manifest-bound hidden suites + reconstruct B-Guard shadow (M07).

    ``hidden_scorer=None`` selects the native frozen-judge scorer (live Monday only); synthetic cohorts must inject
    a scripted scorer so no judge container is ever started offline."""
    if not isinstance(cohort, MondayCohort) or not isinstance(coordinator, MondayBudgetCoordinator):
        raise MondayIntegrityError('Scoring requires a verified cohort and budget coordinator')
    if ((hidden_scorer is None and cohort._payload['synthetic'])
            or (hidden_scorer is not None and not callable(hidden_scorer))):
        raise MondayIntegrityError('A manifest-bound hidden_scorer callable is required')

    mpath = canonical_path(freeze_manifest_path or monday_dispatcher.freeze_file(cohort))
    manifest = read_json(mpath)
    seal = _sealed_decisions(cohort, manifest)

    scoring_started_utc = utc_now()
    scoring_binding = cohort.scoring_binding()
    judge_root = canonical_path(cohort.root / 'scoring' / 'judge')
    if hidden_scorer is None:
        hidden_scorer = _native_hidden_scorer(manifest)

    verdict_cache = {}
    normalized = {}
    hidden_scores = {}

    for key in manifest['schedule']['cell_keys']:
        norm = _sealed_result(key, seal['cells'][key])
        normalized[key] = norm

        task_id = norm['task_id']
        suite_sha = scoring_binding['tasks'][task_id]['hidden_suite_sha256']
        sub_sha = norm['submission_sha256']

        if sub_sha is None:
            hidden_scores[key] = {
                'key': key,
                'arm': norm['arm'],
                'task_id': task_id,
                'seed': norm['seed'],
                'submission_sha256': None,
                'hidden_suite_sha256': suite_sha,
                'hidden_status': 'no_submission',
                'hidden_pass': False if norm['terminal_status'] == 'completed' else None,
                'verdict': None,
            }
            continue

        sub_path = canonical_path(Path(norm['cell_dir']) / 'submission.py')
        if not sub_path.is_file():
            raise MondayIntegrityError(f'Missing submission.py for {key}')
        source_bytes = sub_path.read_bytes()
        if sha256_bytes(source_bytes) != sub_sha:
            raise MondayIntegrityError(f'submission.py SHA-256 mismatch for {key}')

        cache_key = (task_id, suite_sha, sub_sha)
        if cache_key not in verdict_cache:
            verdict = hidden_scorer(
                task_id, source_bytes, hidden_suite_sha256=suite_sha, judge_root=judge_root
            )
            verdict_cache[cache_key] = _verify_verdict(
                verdict, task_id=task_id, expected_code_sha=sub_sha, expected_suite_sha=suite_sha
            )
        verdict = verdict_cache[cache_key]
        hidden_scores[key] = {
            'key': key,
            'arm': norm['arm'],
            'task_id': task_id,
            'seed': norm['seed'],
            'submission_sha256': sub_sha,
            'hidden_suite_sha256': suite_sha,
            'hidden_status': verdict['status'],
            'hidden_pass': verdict['status'] == 'pass',
            'verdict': verdict,
        }

    # Group physical FG ledger rows for official B cells by cell key (selected attempt).
    books = coordinator.rows(allow_pending=True)
    b_ledger_by_key = defaultdict(list)
    for row in books['FG']:
        if row.get('arm') == 'B':
            k = cell_key('B', row['task_id'], row['seed'])
            b_ledger_by_key[k].append(row)

    b_cells = {k: v for k, v in normalized.items() if v['arm'] == 'B'}
    b_scores = {k: v for k, v in hidden_scores.items() if v['arm'] == 'B'}
    b_guard_shadow = reconstruct_b_guard_shadow(
        b_cells,
        b_scores,
        scoring_binding,
        b_ledger_by_key,
        hidden_scorer=hidden_scorer,
        judge_root=judge_root,
        verdict_cache=verdict_cache,
    )

    payload = {
        'schema': SCORES_SCHEMA,
        'campaign_sha256': manifest['campaign_sha256'],
        'cohort_sha256': cohort.binding_sha256,
        'decisions_seal_sha256': seal['seal_sha256'],
        'decisions_sealed_utc': seal['decisions_sealed_utc'],
        'scoring_started_utc': scoring_started_utc,
        'scoring_finished_utc': utc_now(),
        'total_cells': len(hidden_scores),
        'cells': hidden_scores,
        'b_guard_shadow': b_guard_shadow,
    }
    out = canonical_path(cohort.root / 'scoring' / 'monday_hidden_scores.json')
    write_json(out, payload)
    return out, payload


# --------------------------------------------------------------------------- M08: Reconciliation & Unified Report

def _percentile(values, pct):
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None
    if len(vals) == 1:
        return round(float(vals[0]), 4)
    idx = (len(vals) - 1) * (pct / 100.0)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return round(float(vals[lo]), 4)
    return round(float(vals[lo] + (vals[hi] - vals[lo]) * (idx - lo)), 4)


def _stats_vector(values):
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return {'total': None, 'mean': None, 'p50': None, 'p90': None, 'max': None}
    return {
        'total': round(math.fsum(vals), 4),
        'mean': round(math.fsum(vals) / len(vals), 4),
        'p50': _percentile(vals, 50),
        'p90': _percentile(vals, 90),
        'max': round(max(vals), 4),
    }


def _t_crit(df):
    if df <= 0:
        return None
    if df in _T_CRIT_95:
        return _T_CRIT_95[df]
    return 1.959964 if df >= 120 else 2.045230


def _clustered_delta(task_values_a, task_values_b):
    """Compute task-clustered paired mean delta, SE, and 95% CI across independent task clusters."""
    tasks = sorted(set(task_values_a) & set(task_values_b))
    diffs = [task_values_a[t] - task_values_b[t] for t in tasks]
    n = len(diffs)
    if n == 0:
        return {'n_tasks': 0, 'mean_delta': None, 'cluster_se': None, 'ci95': None}
    mean = math.fsum(diffs) / n
    if n < 2:
        return {'n_tasks': n, 'mean_delta': round(mean, 8), 'cluster_se': None, 'ci95': None}
    var = math.fsum((d - mean) ** 2 for d in diffs) / (n - 1)
    se = math.sqrt(var / n)
    t_val = _t_crit(n - 1)
    return {
        'n_tasks': n,
        'mean_delta': round(mean, 8),
        'cluster_se': round(se, 8),
        'ci95': [round(mean - t_val * se, 8), round(mean + t_val * se, 8)],
        'tasks_net_positive': sum(d > 1e-12 for d in diffs),
        'tasks_net_negative': sum(d < -1e-12 for d in diffs),
        'tasks_tied': sum(abs(d) <= 1e-12 for d in diffs),
    }


def _reconcile_ledgers(books, normalized_cells):
    """Account for 100% of physical FG + H ledger rows, retries, failures, orphans, and refusals (M08)."""
    selected_attempt_by_key = {
        key: int(cell['raw'].get('attempt') or 1) for key, cell in normalized_cells.items()
    }
    replay_count = 0
    refusal_count = 0
    operational_retries_total = 0
    for cell in normalized_cells.values():
        operational_retries_total += cell['infra_retries']
        for call in cell['calls']:
            if call.get('cache_hit'):
                replay_count += 1
            if call.get('error_category') == 'ledger_refusal' or call.get('state') == 'refused':
                refusal_count += 1
        for hist in cell['attempt_history']:
            if hist.get('error_category') == 'ledger_refusal':
                refusal_count += 1

    buckets = defaultdict(list)
    by_cell_selected = defaultdict(list)
    by_cell_all_attempts = defaultdict(list)
    plan_rows_by_task = {}
    unaccounted = []

    physical_rows = []
    for lane in ('FG', 'H'):
        for row in books[lane]:
            physical_rows.append((lane, row))
            arm = row.get('arm')
            task_id = row.get('task_id')
            seed = row.get('seed')
            state = row.get('state')

            if arm == 'plan-v1' and lane == 'FG':
                plan_rows_by_task[task_id] = row
                buckets['plan-v1'].append(row)
                continue

            if arm in ARMS and ARM_LEDGER[arm] == lane and seed in SEEDS:
                k = cell_key(arm, task_id, seed)
                if k in normalized_cells:
                    by_cell_all_attempts[k].append(row)
                    if state in PENDING_STATES:
                        buckets['pending_orphan'].append(row)
                    elif state in ('http_error', 'provider_error', 'aborted'):
                        buckets['failed_or_aborted'].append(row)
                    else:
                        # Completed row: attribute to selected attempt vs superseded operational retry.
                        sel_attempt = selected_attempt_by_key[k]
                        row_attempt = int(row.get('attempt') or 1)
                        if row_attempt == sel_attempt or row.get('request_slot') in normalized_cells[k]['ledger_slots']:
                            by_cell_selected[k].append(row)
                            buckets[arm].append(row)
                        else:
                            buckets['operational_retry'].append(row)
                    continue
            unaccounted.append({'lane': lane, 'request_slot': row.get('request_slot'), 'arm': arm})

    def _sum_rows(rows):
        b = _calls_cost_bundle(rows)
        b['completed_requests'] = sum(r.get('state') == 'completed' for r in rows)
        b['failed_requests'] = sum(r.get('state') in ('http_error', 'provider_error') for r in rows)
        b['aborted_requests'] = sum(r.get('state') == 'aborted' for r in rows)
        b['pending_orphan_requests'] = sum(r.get('state') in PENDING_STATES for r in rows)
        b['provider_cache_discount_usd'] = round(b['cold_usd'] - b['project_cached_usd'], 8)
        return b

    all_rows_flat = [row for _, row in physical_rows]
    physical_totals = _sum_rows(all_rows_flat)
    bucket_summaries = {name: _sum_rows(rows) for name, rows in sorted(buckets.items())}
    reconciled_count = sum(len(rows) for rows in buckets.values())
    dollar_fields = ('cold_usd', 'project_cached_usd', 'conservative_usd')
    costs_match = all(
        math.isclose(math.fsum(b[field] for b in bucket_summaries.values()),
                     physical_totals[field], abs_tol=1e-6, rel_tol=0)
        for field in dollar_fields
    )
    if unaccounted or reconciled_count != len(all_rows_flat) or not costs_match:
        raise MondayIntegrityError(
            f'Cross-ledger reconciliation failed: unaccounted={len(unaccounted)} '
            f'({reconciled_count}/{len(all_rows_flat)})'
        )

    return {
        'physical_totals': physical_totals,
        'by_lane': {lane: _sum_rows(books[lane]) for lane in ('FG', 'H')},
        'by_bucket': bucket_summaries,
        'plan_v1_by_task': {t: _sum_rows([r]) for t, r in sorted(plan_rows_by_task.items())},
        'by_cell_selected': by_cell_selected,
        'by_cell_all_attempts': by_cell_all_attempts,
        'replay_requests': replay_count,
        'refused_requests': refusal_count,
        'operational_retries_total': operational_retries_total,
        'unaccounted_ledger_rows': unaccounted,
        'reconciled_ok': True,
    }


def build_monday_report(cohort, coordinator, freeze_manifest_path=None, scores_path=None):
    """Build full M08 unified 4-arm + B-Guard accounting, matched-B attribution, and task-clustered report."""
    if not isinstance(cohort, MondayCohort) or not isinstance(coordinator, MondayBudgetCoordinator):
        raise MondayIntegrityError('Report generation requires a verified cohort and budget coordinator')

    mpath = canonical_path(freeze_manifest_path or monday_dispatcher.freeze_file(cohort))
    manifest = read_json(mpath)
    seal = _sealed_decisions(cohort, manifest)
    spath = canonical_path(scores_path or (cohort.root / 'scoring' / 'monday_hidden_scores.json'))
    scores_doc = read_json(spath)
    if (scores_doc.get('schema') != SCORES_SCHEMA
            or scores_doc.get('campaign_sha256') != manifest['campaign_sha256']
            or scores_doc.get('cohort_sha256') != cohort.binding_sha256
            or scores_doc.get('decisions_seal_sha256', seal['seal_sha256']) != seal['seal_sha256']
            or set(scores_doc.get('cells') or {}) != set(seal['cells'])):
        raise MondayIntegrityError('Hidden scores do not bind the sealed Monday campaign')
    scoring_binding = cohort.scoring_binding()
    diff_by_task = {t: row['difficulty'] for t, row in scoring_binding['tasks'].items()}

    normalized = {key: _sealed_result(key, sealed) for key, sealed in seal['cells'].items()}

    books = coordinator.rows(allow_pending=True)
    recon = _reconcile_ledgers(books, normalized)
    plan_cost_by_task = recon['plan_v1_by_task']

    # Build per-cell unified accounting table for all 4 live arms + derived B-Guard.
    per_arm_rows = {arm: [] for arm in (*ARMS, 'B-Guard')}
    shadow_cells = scores_doc['b_guard_shadow']['cells']

    for key in manifest['schedule']['cell_keys']:
        norm = normalized[key]
        arm = norm['arm']
        task_id = norm['task_id']
        seed = norm['seed']
        diff = diff_by_task[task_id]
        sc = scores_doc['cells'][key]
        suite_sha = scoring_binding['tasks'][task_id]['hidden_suite_sha256']
        sub_sha = norm['submission_sha256']
        if (sc.get('key') != key or sc.get('hidden_suite_sha256') != suite_sha
                or sc.get('submission_sha256') != sub_sha):
            raise MondayIntegrityError(f'Hidden score binding changed for {key}')
        if sub_sha is not None:
            verdict = _verify_verdict(sc.get('verdict'), task_id=task_id, expected_code_sha=sub_sha,
                                      expected_suite_sha=suite_sha)
            if sc.get('hidden_status') != verdict['status'] or sc.get('hidden_pass') is not (verdict['status'] == 'pass'):
                raise MondayIntegrityError(f'Hidden score differs from the bound verdict for {key}')
        sel_rows = recon['by_cell_selected'].get(key, [])
        all_rows = recon['by_cell_all_attempts'].get(key, [])
        recurring = _calls_cost_bundle(sel_rows)
        operational = _calls_cost_bundle(all_rows)

        upfront_full = plan_cost_by_task[task_id] if arm in PLAN_ARMS else {
            'cold_usd': 0.0, 'project_cached_usd': 0.0, 'conservative_usd': 0.0, 'requests': 0,
        }
        cold_with_plan = {
            'cold_usd': round(recurring['cold_usd'] + upfront_full['cold_usd'], 8),
            'project_cached_usd': round(recurring['project_cached_usd'] + upfront_full['project_cached_usd'], 8),
            'conservative_usd': round(recurring['conservative_usd'] + upfront_full['conservative_usd'], 8),
        }
        amort_3seed = {
            'cold_usd': round(recurring['cold_usd'] + upfront_full['cold_usd'] / 3.0, 8),
            'project_cached_usd': round(recurring['project_cached_usd'] + upfront_full['project_cached_usd'] / 3.0, 8),
            'conservative_usd': round(recurring['conservative_usd'] + upfront_full['conservative_usd'] / 3.0, 8),
        }

        row_obj = {
            'key': key,
            'arm': arm,
            'task_id': task_id,
            'seed': seed,
            'difficulty': diff,
            'terminal_status': norm['terminal_status'],
            'hidden_status': sc['hidden_status'],
            'hidden_pass': sc['hidden_pass'],
            'recurring': recurring,
            'operational': operational,
            'cold_with_plan': cold_with_plan,
            'amortized_3seed_with_plan': amort_3seed,
            'wall_seconds': norm['wall_seconds'],
            'local_inference_seconds': norm['local_inference_seconds'],
            'api_wait_seconds': norm['api_wait_seconds'],
            'norm': norm,
        }
        per_arm_rows[arm].append(row_obj)

        if arm == 'B':
            sh = shadow_cells[key]
            sh_cost = sh['costs']
            per_arm_rows['B-Guard'].append({
                'key': f'B-Guard/{task_id}/{seed}',
                'arm': 'B-Guard',
                'task_id': task_id,
                'seed': seed,
                'difficulty': diff,
                'terminal_status': norm['terminal_status'],
                'hidden_status': sh['shadow_status'],
                'hidden_pass': sh['shadow_pass'],
                'recurring': sh_cost,
                'operational': sh_cost,
                'cold_with_plan': {
                    'cold_usd': sh_cost['cold_usd'],
                    'project_cached_usd': sh_cost['project_cached_usd'],
                    'conservative_usd': sh_cost['conservative_usd'],
                },
                'amortized_3seed_with_plan': {
                    'cold_usd': sh_cost['cold_usd'],
                    'project_cached_usd': sh_cost['project_cached_usd'],
                    'conservative_usd': sh_cost['conservative_usd'],
                },
                'wall_seconds': None,
                'local_inference_seconds': 0.0,
                'api_wait_seconds': None,
                'shadow': sh,
            })

    # Arm-level summaries
    arm_summaries = {}
    for arm, rows in per_arm_rows.items():
        n = len(rows)
        passed = sum(r['hidden_pass'] is True for r in rows)
        failed = sum(r['hidden_pass'] is False and r['hidden_status'] == 'candidate_failure' for r in rows)
        no_sub = sum(r['hidden_status'] == 'no_submission' for r in rows)
        unresolved = sum(r['hidden_pass'] is None for r in rows)
        completed = sum(r['terminal_status'] == 'completed' for r in rows)

        def _cost_agg(field):
            c_tot = math.fsum(r[field]['cold_usd'] for r in rows)
            p_tot = math.fsum(r[field]['project_cached_usd'] for r in rows)
            k_tot = math.fsum(r[field]['conservative_usd'] for r in rows)
            return {
                'cold_usd_total': round(c_tot, 6),
                'cold_usd_per_att': round(c_tot / n, 6) if n else None,
                'project_cached_usd_total': round(p_tot, 6),
                'project_cached_usd_per_att': round(p_tot / n, 6) if n else None,
                'conservative_usd_total': round(k_tot, 6),
                'conservative_usd_per_att': round(k_tot / n, 6) if n else None,
            }

        by_diff = {}
        for d in ('E', 'M', 'H'):
            dr = [r for r in rows if r['difficulty'] == d]
            dn = len(dr)
            dp = sum(r['hidden_pass'] is True for r in dr)
            du = sum(r['hidden_pass'] is None for r in dr)
            by_diff[d] = {
                'n': dn,
                'passed': dp,
                'unresolved': du,
                'pass_rate': round(dp / dn, 4) if dn else None,
                'recurring_cold_usd_per_att': round(math.fsum(r['recurring']['cold_usd'] for r in dr) / dn, 6) if dn else None,
                'amortized_cold_usd_per_att': round(math.fsum(r['amortized_3seed_with_plan']['cold_usd'] for r in dr) / dn, 6) if dn else None,
            }

        arm_summaries[arm] = {
            'scheduled': n,
            'completed': completed,
            'candidate_passed': passed,
            'candidate_failed': failed,
            'no_submission': no_sub,
            'infra_or_shadow_unresolved': unresolved,
            'pass_rate': round(passed / n, 4) if n else None,
            'pass_rate_bounds': [round(passed / n, 4), round((passed + unresolved) / n, 4)] if n else None,
            'requests_recurring_total': sum(r['recurring']['requests'] for r in rows),
            'requests_per_att': round(sum(r['recurring']['requests'] for r in rows) / n, 4) if n else None,
            'costs': {
                'recurring': _cost_agg('recurring'),
                'cold_with_plan': _cost_agg('cold_with_plan'),
                'amortized_3seed_with_plan': _cost_agg('amortized_3seed_with_plan'),
                'operational': _cost_agg('operational'),
            },
            'wall_seconds': _stats_vector([r['wall_seconds'] for r in rows]),
            'local_inference_seconds': _stats_vector([r['local_inference_seconds'] for r in rows]),
            'by_difficulty': by_diff,
        }

    # Index per-arm rows by (task_id, seed) for paired comparisons and matched-B attribution.
    indexed = {arm: {(r['task_id'], r['seed']): r for r in rows} for arm, rows in per_arm_rows.items()}

    # Variance-reduced matched-B attribution for H (both undiscounted cold and project-cached).
    matched_b = {}
    for rate_key in ('cold_usd', 'project_cached_usd'):
        b_vals, g_vals, h_obs_vals, h_r_vals, h_p_vals = [], [], [], [], []
        local_save_vals, guard_save_vals, overlap_vals, combined_vals, marginal_vals = [], [], [], [], []
        for ts, h_row in sorted(indexed['H'].items()):
            b_cost = indexed['B'][ts]['recurring'][rate_key]
            g_cost = indexed['B-Guard'][ts]['recurring'][rate_key]
            h_obs = h_row['recurring'][rate_key]
            local_accepted = 1.0 if h_row['norm']['accepted_stage'] == 'local' else 0.0
            assist = (
                h_row['norm']['reasoning_assist_cold_usd']
                if rate_key == 'cold_usd'
                else h_row['norm']['reasoning_assist_cached_usd']
            )
            h_r = (1.0 - local_accepted) * b_cost + assist
            h_p = (1.0 - local_accepted) * g_cost + assist

            b_vals.append(b_cost)
            g_vals.append(g_cost)
            h_obs_vals.append(h_obs)
            h_r_vals.append(h_r)
            h_p_vals.append(h_p)
            local_save_vals.append(local_accepted * b_cost)
            guard_save_vals.append(b_cost - g_cost)
            overlap_vals.append(local_accepted * (b_cost - g_cost))
            combined_vals.append(b_cost - h_p)
            marginal_vals.append(g_cost - h_p)

        n = len(b_vals)
        mean = lambda xs: round(math.fsum(xs) / n, 8) if n else None
        b_m, g_m, h_obs_m, h_p_m = mean(b_vals), mean(g_vals), mean(h_obs_vals), mean(h_p_vals)
        matched_b[rate_key] = {
            'n_cells': n,
            'B_mean': b_m,
            'B_Guard_mean': g_m,
            'H_observed_mean': h_obs_m,
            'H_matched_R_mean': mean(h_r_vals),
            'H_matched_P_mean': h_p_m,
            'local_contribution_B_minus_R': mean(local_save_vals),
            'guard_contribution_B_minus_G': mean(guard_save_vals),
            'overlap_A_times_B_minus_G': mean(overlap_vals),
            'combined_B_minus_P': mean(combined_vals),
            'marginal_local_after_guard_G_minus_P': mean(marginal_vals),
            'observed_minus_matched_P_residual': round(h_obs_m - h_p_m, 8) if n else None,
            'matched_H_savings_vs_B_pct': round((b_m - h_p_m) / b_m * 100.0, 4) if b_m else None,
            'matched_H_savings_vs_BGuard_pct': round((g_m - h_p_m) / g_m * 100.0, 4) if g_m else None,
            'observed_H_savings_vs_B_pct': round((b_m - h_obs_m) / b_m * 100.0, 4) if b_m else None,
        }

    # Task-clustered paired comparisons across all required arm pairs.
    pairs_spec = (
        ('H-B', 'H', 'B', 'amortized_3seed_with_plan'),
        ('H-BGuard', 'H', 'B-Guard', 'amortized_3seed_with_plan'),
        ('H-G', 'H', 'G', 'amortized_3seed_with_plan'),
        ('H-C+', 'H', 'C+', 'amortized_3seed_with_plan'),
        ('G-C+', 'G', 'C+', 'amortized_3seed_with_plan'),
        ('BGuard-B', 'B-Guard', 'B', 'recurring'),
    )
    paired_comparisons = {}
    for label, arm_a, arm_b, cost_basis in pairs_spec:
        wins = losses = ties_pass = ties_fail = unresolved = 0
        task_pass_a = defaultdict(list)
        task_pass_b = defaultdict(list)
        task_cold_a = defaultdict(list)
        task_cold_b = defaultdict(list)
        task_cached_a = defaultdict(list)
        task_cached_b = defaultdict(list)

        for ts in sorted(indexed[arm_a]):
            ra = indexed[arm_a][ts]
            rb = indexed[arm_b][ts]
            pa, pb = ra['hidden_pass'], rb['hidden_pass']
            t = ts[0]
            task_cold_a[t].append(ra[cost_basis]['cold_usd'])
            task_cold_b[t].append(rb[cost_basis]['cold_usd'])
            task_cached_a[t].append(ra[cost_basis]['project_cached_usd'])
            task_cached_b[t].append(rb[cost_basis]['project_cached_usd'])
            if pa is None or pb is None:
                unresolved += 1
            else:
                task_pass_a[t].append(1.0 if pa else 0.0)
                task_pass_b[t].append(1.0 if pb else 0.0)
                if pa and not pb:
                    wins += 1
                elif pb and not pa:
                    losses += 1
                elif pa and pb:
                    ties_pass += 1
                else:
                    ties_fail += 1

        total_pairs = wins + losses + ties_pass + ties_fail + unresolved
        mean_map = lambda d: {t: math.fsum(v) / len(v) for t, v in d.items() if v}
        paired_comparisons[label] = {
            'arm_a': arm_a,
            'arm_b': arm_b,
            'cost_basis': cost_basis,
            'total_pairs': total_pairs,
            'wins': wins,
            'losses': losses,
            'ties_both_pass': ties_pass,
            'ties_both_fail': ties_fail,
            'unresolved_pairs': unresolved,
            'pass_rate_delta_bounds': [
                round((wins - losses - unresolved) / total_pairs, 4),
                round((wins - losses + unresolved) / total_pairs, 4),
            ] if total_pairs else None,
            'task_clustered_pass_rate': _clustered_delta(mean_map(task_pass_a), mean_map(task_pass_b)),
            'task_clustered_cold_usd': _clustered_delta(mean_map(task_cold_a), mean_map(task_cold_b)),
            'task_clustered_cached_usd': _clustered_delta(mean_map(task_cached_a), mean_map(task_cached_b)),
        }

    # Full H stage compute breakdown (M08)
    h_rows = per_arm_rows['H']
    h_norms = [r['norm'] for r in h_rows]
    h_stage_breakdown = {
        'total_cells': len(h_rows),
        'local_accepted': sum(n['accepted_stage'] == 'local' for n in h_norms),
        'local_accepted_hidden_pass': sum(
            r['norm']['accepted_stage'] == 'local' and r['hidden_pass'] is True for r in h_rows
        ),
        'local_accepted_wrong': sum(
            r['norm']['accepted_stage'] == 'local' and r['hidden_pass'] is False for r in h_rows
        ),
        'stage2_entered': sum(bool(n['stage2_entered']) for n in h_norms),
        'frontier_guard_fired': sum(bool(n['frontier_guard_fired']) for n in h_norms),
        'frontier_guard_hidden_pass': sum(
            bool(r['norm']['frontier_guard_fired']) and r['hidden_pass'] is True for r in h_rows
        ),
        'fallback_diagnostic_count': sum(bool(n['fallback_diagnostic']) for n in h_norms),
        'local_inference_seconds': _stats_vector([n['local_inference_seconds'] for n in h_norms]),
        'wall_seconds': _stats_vector([n['wall_seconds'] for n in h_norms]),
        'frontier_api_wait_seconds': _stats_vector([n['api_wait_seconds'] for n in h_norms]),
        'v1_verification': {
            'evaluated': sum(bool(n['v1_evaluated']) for n in h_norms),
            'triggers': sum(bool(n['v1_triggered']) for n in h_norms),
            'sandbox_runs': sum(bool(n['v1_sandbox_ran']) for n in h_norms),
            'abstentions': sum(bool(n['v1_abstained']) for n in h_norms),
            'seconds': _stats_vector([n['v1_verification_seconds'] for n in h_norms]),
        },
        'v2_verification': {
            'evaluated': sum(bool(n['v2_evaluated']) for n in h_norms),
            'triggers': sum(bool(n['v2_triggered']) for n in h_norms),
            'abstentions': sum(bool(n['v2_abstained']) for n in h_norms),
            'seconds': _stats_vector([n['v2_verification_seconds'] for n in h_norms]),
        },
        'reasoning_assist': {
            'calls': sum(n['reasoning_assist_calls'] for n in h_norms),
            'seconds': _stats_vector([n['reasoning_assist_seconds'] for n in h_norms]),
            'cold_usd_total': round(math.fsum(n['reasoning_assist_cold_usd'] for n in h_norms), 6),
            'cached_usd_total': round(math.fsum(n['reasoning_assist_cached_usd'] for n in h_norms), 6),
        },
        'operational_vs_selected': {
            'infra_retries': sum(n['infra_retries'] for n in h_norms),
            'selected_cold_usd': arm_summaries['H']['costs']['recurring']['cold_usd_total'],
            'operational_cold_usd': arm_summaries['H']['costs']['operational']['cold_usd_total'],
            'selected_conservative_usd': arm_summaries['H']['costs']['recurring']['conservative_usd_total'],
            'operational_conservative_usd': arm_summaries['H']['costs']['operational']['conservative_usd_total'],
        },
    }

    report = {
        'schema': REPORT_SCHEMA,
        'campaign_sha256': manifest['campaign_sha256'],
        'cohort_sha256': cohort.binding_sha256,
        'h_policy': manifest['h_policy']['name'],
        'created_utc': utc_now(),
        'ledger_disclosure': coordinator.disclosure(),
        'ledger_reconciliation': {
            'reconciled_ok': recon['reconciled_ok'],
            'physical_totals': recon['physical_totals'],
            'by_lane': recon['by_lane'],
            'by_bucket': recon['by_bucket'],
            'plan_v1_physical_calls': len(recon['plan_v1_by_task']),
            'replay_requests': recon['replay_requests'],
            'refused_requests': recon['refused_requests'],
            'operational_retries_total': recon['operational_retries_total'],
            'unaccounted_ledger_rows': recon['unaccounted_ledger_rows'],
        },
        'arms': arm_summaries,
        'b_guard_shadow_summary': scores_doc['b_guard_shadow']['summary'],
        'matched_b_attribution': matched_b,
        'paired_comparisons': paired_comparisons,
        'h_stage_breakdown': h_stage_breakdown,
    }
    out = canonical_path(cohort.root / 'scoring' / 'monday_report.json')
    write_json(out, report)
    return out, report
