"""Pre-registered H1 definitions and outcome-blind decision functions."""
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from guided_agent.common import ACTIONS, MODEL, PROFILE, REPAIRS, SECONDS
from local_agent.cli import prompt_hash


@dataclass(frozen=True)
class LocalCut:
    max_seconds: float
    max_actions: int | None = None
    max_first_tokens: int | None = None
    max_code_lines: int | None = None
    clean_first_pass: bool = False
    require_submission: bool = False


LOCAL_CUTS = MappingProxyType({
    'H-R': LocalCut(45.0, 3, 512, clean_first_pass=True, require_submission=True),
    'H-R-Strict': LocalCut(30.0, 3, 320, 45, clean_first_pass=True, require_submission=True),
    'H-R30': LocalCut(30.0),
    'H-R-Clean30': LocalCut(30.0, 3, clean_first_pass=True),
})
FRONTIER = MappingProxyType({
    'engine': 'frozen-v6', 'prompt': 'A', 'system_prompt_sha256': prompt_hash(),
    'model': 'gpt-6.2-sol', 'effort': 'medium', 'max_completion_tokens': 8000,
    'timeout': 180, 'max_requests': 28, 'workspace': 'fresh', 'history': 'empty',
})
AGGREGATE = MappingProxyType({'actions': ACTIONS, 'repairs': REPAIRS, 'coding_seconds': SECONDS})
GUARD = MappingProxyType({
    'action': 2, 'calls': 2, 'finish_reason': 'stop', 'max_first_completion_tokens': 1024,
    'first_authoritative_check': True, 'all_cases_passed': True, 'exact_judged_bytes': True,
})
PROBE = MappingProxyType({'max_actions': 6, 'max_seconds': 90.0})
SKIP = MappingProxyType({'max_chars': 600, 'sample_marker': 'Sample Input', 'strip_title_line': True})
H2_MODES = ('H-P-Stress', 'H-P-Verify', 'H-P-AST')
H2_EA_MODES = ('H-P-EA', 'H-P-Stress-EA', 'H-P-Verify-EA')
H2_HAR_MODES = ('H-AR-Verify', 'H-AR-Verify-Gated')
H2_STRICT_MODES = ('H-P-Strict',)
H2_ZERO_API_MODES = ('h2-probe', 'R0')
H2_ALL_MODES = (*H2_MODES, *H2_EA_MODES, *H2_HAR_MODES, *H2_STRICT_MODES, *H2_ZERO_API_MODES)
MODES = ('local-probe', 'H-R', 'H-P', 'B-live', *H2_ALL_MODES)
PROBE_MODES = ('local-probe', 'h2-probe')
# Modes that must never touch a frontier transport or a paid ledger (enforced fail-closed in runner_h).
ZERO_API_MODES = ('local-probe', *H2_ZERO_API_MODES)

# Local coding clock (Ollama/agent time, excludes Docker startup) vs. outer wall-clock safety cap per secondary
# attempt. These constants sit outside the hashed policy definitions so frozen policy digests stay invariant.
OUTER_WALL_CAPS = MappingProxyType({
    'attempt2': {'coding_seconds': 15.0, 'outer_wall_seconds': 45.0},
    'g3_assisted': {'coding_seconds': 30.0, 'outer_wall_seconds': 60.0},
    'repair': {'coding_seconds': 45.0, 'outer_wall_seconds': 75.0},
})


def _freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    return value


def _plain(value):
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    return value


_LOCAL = {'engine': 'frozen-v6', 'model': MODEL, 'profile': PROFILE, 'prompt': 'A',
          'system_prompt_sha256': FRONTIER['system_prompt_sha256'], 'upfront_plan': False}
_CASCADE = {'local': _LOCAL | vars(LOCAL_CUTS['H-R']), 'frontier': FRONTIER, 'aggregate': AGGREGATE,
            'early_escalation': ('first_completion_over_limit_or_missing', 'truncation', 'format_error',
                                 'public_failure', 'public_hash_mismatch', 'repair_started', 'deadline', 'action_limit'),
            'local_acceptance': 'Submitted with an exact authoritative public pass'}
POLICY_DEFINITIONS = MappingProxyType({name: _freeze({'schema': 'csc2108-h1-policy-v1', 'name': name} | data)
    for name, data in {
        'H-R': _CASCADE,
        'H-P': _CASCADE | {'frontier_guard': GUARD, 'frontier_guard_mode': 'active'},
        'B-live': {'frontier': FRONTIER, 'aggregate': AGGREGATE, 'frontier_guard': GUARD,
                   'frontier_guard_mode': 'passive'},
        'local-probe': {'local': _LOCAL | dict(PROBE), 'save_every_public_pass': True},
        'H-R-Strict': {'cut': vars(LOCAL_CUTS['H-R-Strict']), 'parent': 'H-R'},
        'H-R30': {'cut': vars(LOCAL_CUTS['H-R30'])},
        'H-R-Clean30': {'cut': vars(LOCAL_CUTS['H-R-Clean30'])},
        'H-P-Skip': {'skip_local_statement': SKIP},
    }.items()})

_H2_VERIFY_CUT = LocalCut(45.0, 3, 1024, clean_first_pass=True, require_submission=True)
H2_LOCAL_CUTS = MappingProxyType({
    'H-P-Stress': LOCAL_CUTS['H-R'],
    'H-P-AST': LOCAL_CUTS['H-R'],
    'H-P-Verify': _H2_VERIFY_CUT,
    'H2-Attempt2': LocalCut(15.0, 3, 1024, clean_first_pass=True, require_submission=False),
    'H-P-EA': LOCAL_CUTS['H-R'],
    'H-P-Stress-EA': LOCAL_CUTS['H-R'],
    'H-P-Verify-EA': _H2_VERIFY_CUT,
    'H-AR-Verify': _H2_VERIFY_CUT,
    'H-AR-Verify-Gated': _H2_VERIFY_CUT,
    'H-AR-Repair': LocalCut(45.0, 4, None, clean_first_pass=False, require_submission=True),
    'H-AR-Attempt2-Assisted': LocalCut(30.0, 4, None, clean_first_pass=False, require_submission=False),
    'H-P-Strict': LOCAL_CUTS['H-R-Strict'],
    'h2-probe': LocalCut(60.0, 6),
    'R0': _H2_VERIFY_CUT,
})
_H2_V1 = {
    'kind': 'conditional_sandboxed_timing', 'image': 'python:3.11-slim-bookworm', 'memory': '1g',
    'network': 'none', 'cap_seconds': 2.0, 'exclude_container_startup': True,
    'trigger': 'broad_static_complexity_risk', 'fail_closed': True,
}
_H2_V2 = {
    'kind': 'bounded_tier2_differential', 'token_range': (513, 1024), 'require_clean': True,
    'check_grammar_before_ollama': True, 'attempt2_seed_offset': 10007,
    'attempt2_max_actions': 3, 'attempt2_max_seconds': 15.0, 'attempt2_max_first_tokens': 1024,
    'attempt2_max_repairs': 0, 'diff_inputs': 8, 'diff_cap_seconds': 5.0,
    'exclude_container_startup': True, 'require_v1_pass': True, 'fail_closed': True,
}
_H2_R0 = {
    'arm': 'R0', 'comparator_for': 'H-AR-Verify-Gated', 'zero_api': True, 'frontier_assist': False,
    'triggers': ('T1-V1', 'T1-V2', 'T2'), 'repair_semantics': 'checkpoint_reopen',
    'repair_max_actions': 4, 'repair_max_repair_groups': 1, 'repair_max_seconds': 45.0,
    'post_repair_gates': ('G1', 'G2', 'G3', 'G4'), 'har_g3_mode': 'assisted_diff',
    'g3_seed_offset': 20011, 'g3_assisted_max_actions': 4, 'g3_assisted_max_seconds': 30.0,
    'total_added_local_budget_s': 80.0, 'fail_closed': True,
}
_H2_AST = {
    'kind': 'unconditional_ast_nested_loop_veto', 'min_loop_depth': 2,
    'min_constraint_log10': 4.0, 'constraints_only': True, 'fail_closed': True,
}
_H2_HAR = {
    'arm': 'H-AR', 'prompt_id': 'h-ar-v2', 'validator_version': 'h-ar-v2', 'effort': 'low',
    'max_completion_tokens': 400, 'timeout_s': 60, 'input_cap_chars': 9000, 'one_call_per_cell': True,
    'no_retry': True, 'triggers': ('T1-V1', 'T1-V2', 'T2'), 'value_gate_min_statement_chars': 950,
    'repair_max_actions': 4, 'repair_max_repair_groups': 1, 'repair_max_seconds': 45.0,
    'post_repair_gates': ('G1', 'G2', 'G3', 'G4'), 'har_g3_mode': 'assisted_diff',
    'g3_seed_offset': 20011, 'g3_assisted_max_actions': 4, 'g3_assisted_max_seconds': 30.0,
    'total_added_local_budget_s': 80.0, 'fail_closed': True,
}
H2_POLICY_DEFINITIONS = MappingProxyType({name: _freeze({'schema': 'csc2108-h2-policy-v1', 'name': name} | data)
    for name, data in {
        'H-P-Stress': _CASCADE | {'parent': 'H-P', 'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                                  'verification': {'v1_timing': _H2_V1}},
        'H-P-Verify': _CASCADE | {'parent': 'H-P', 'local': _LOCAL | vars(_H2_VERIFY_CUT),
                                  'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                                  'verification': {'v1_timing': _H2_V1, 'v2_tier2_diff': _H2_V2}},
        'H-P-AST': _CASCADE | {'parent': 'H-P', 'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                               'verification': {'ast_veto': _H2_AST}},
        'H-P-EA': _CASCADE | {'parent': 'H-P', 'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                              'stage1_early_abort': True, 'stage1_turn1_num_predict': 513},
        'H-P-Stress-EA': _CASCADE | {'parent': 'H-P-Stress', 'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                                     'verification': {'v1_timing': _H2_V1},
                                     'stage1_early_abort': True, 'stage1_turn1_num_predict': 513},
        'H-P-Verify-EA': _CASCADE | {'parent': 'H-P-Verify', 'local': _LOCAL | vars(_H2_VERIFY_CUT),
                                     'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                                     'verification': {'v1_timing': _H2_V1, 'v2_tier2_diff': _H2_V2},
                                     'stage1_early_abort': True, 'stage1_turn1_num_predict': 1025},
        'H-AR-Verify': _CASCADE | {'parent': 'H-P-Verify-EA', 'local': _LOCAL | vars(_H2_VERIFY_CUT),
                                   'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                                   'verification': {'v1_timing': _H2_V1, 'v2_tier2_diff': _H2_V2},
                                   'stage1_early_abort': True, 'stage1_turn1_num_predict': 1025,
                                   'enable_reasoning_assist': True, 'har_value_gate_enabled': False,
                                   'reasoning_assist': _H2_HAR},
        'H-AR-Verify-Gated': _CASCADE | {'parent': 'H-P-Verify-EA', 'local': _LOCAL | vars(_H2_VERIFY_CUT),
                                         'frontier_guard': GUARD, 'frontier_guard_mode': 'active',
                                         'verification': {'v1_timing': _H2_V1, 'v2_tier2_diff': _H2_V2},
                                         'stage1_early_abort': True, 'stage1_turn1_num_predict': 1025,
                                         'enable_reasoning_assist': True, 'har_value_gate_enabled': True,
                                         'reasoning_assist': _H2_HAR},
        'H-P-Strict': _CASCADE | {'parent': 'H-P', 'local': _LOCAL | vars(LOCAL_CUTS['H-R-Strict']),
                                  'frontier_guard': GUARD, 'frontier_guard_mode': 'active'},
        'h2-probe': {'local': _LOCAL | {'max_actions': 6, 'max_seconds': 60.0},
                     'save_every_public_pass': True, 'zero_api': True, 'stage1_early_abort': True,
                     'stage1_turn1_num_predict': 1025, 'parent': 'local-probe',
                     'checkpoint': 'stage1-checkpoint-v1'},
        'R0': {'local': _LOCAL | vars(_H2_VERIFY_CUT), 'parent': 'H-P-Verify-EA', 'zero_api': True,
               'verification': {'v1_timing': _H2_V1, 'v2_tier2_diff': _H2_V2},
               'stage1_early_abort': True, 'stage1_turn1_num_predict': 1025,
               'stage1_telemetry': True, 'enable_reasoning_assist': False, 'r0_repair': _H2_R0},
    }.items()})


def stage1_turn1_num_predict(mode):
    """Return the Turn-1 Ollama num_predict cap when stage1_early_abort is enabled, else None."""
    if mode not in POLICY_DEFINITIONS and mode not in H2_POLICY_DEFINITIONS:
        return None
    defn = policy_definition(mode)
    return defn.get('stage1_turn1_num_predict') if defn.get('stage1_early_abort') else None


def verification_kind(mode):
    """Return the H2 Stage-1 verifier kind ('ast_veto' | 'v1_timing' | 'v2_verify') or None."""
    if mode not in H2_POLICY_DEFINITIONS:
        return None
    verif = H2_POLICY_DEFINITIONS[mode].get('verification') or {}
    if 'ast_veto' in verif:
        return 'ast_veto'
    if 'v2_tier2_diff' in verif:
        return 'v2_verify'
    if 'v1_timing' in verif:
        return 'v1_timing'
    return None


def is_har_mode(mode):
    return mode in H2_POLICY_DEFINITIONS and bool(H2_POLICY_DEFINITIONS[mode].get('enable_reasoning_assist'))


def har_value_gate_enabled(mode):
    return mode in H2_POLICY_DEFINITIONS and bool(H2_POLICY_DEFINITIONS[mode].get('har_value_gate_enabled'))


def har_g3_mode(mode):
    if mode not in H2_POLICY_DEFINITIONS:
        return None
    har = H2_POLICY_DEFINITIONS[mode].get('reasoning_assist') or {}
    return har.get('har_g3_mode')


def is_r0_mode(mode):
    return mode in H2_POLICY_DEFINITIONS and bool(H2_POLICY_DEFINITIONS[mode].get('r0_repair'))


def stage1_telemetry(mode):
    """Whether Stage 1 records the T2/H-AR checkpoint telemetry (writes, first-failure evidence)."""
    if mode in H2_POLICY_DEFINITIONS:
        definition = H2_POLICY_DEFINITIONS[mode]
        return bool(definition.get('enable_reasoning_assist') or definition.get('stage1_telemetry')
                    or mode in PROBE_MODES)
    return False


def zero_api(mode):
    """True when the mode is a `$0` API mode that must fail closed on any frontier or ledger contact."""
    if mode in ZERO_API_MODES:
        return True
    store = POLICY_DEFINITIONS if mode in POLICY_DEFINITIONS else H2_POLICY_DEFINITIONS
    definition = store.get(mode)
    return bool(definition and (definition.get('zero_api') or (definition.get('local') or {}).get('zero_api')))


def has_frontier_guard(mode):
    """Active or passive frontier guard, read from the definition rather than mode-list membership."""
    store = POLICY_DEFINITIONS if mode in POLICY_DEFINITIONS else H2_POLICY_DEFINITIONS
    definition = store.get(mode)
    return bool(definition and definition.get('frontier_guard'))


def policy_definition(name):
    """Return a serializable copy of the immutable definition."""
    store = POLICY_DEFINITIONS if name in POLICY_DEFINITIONS else H2_POLICY_DEFINITIONS
    return _plain(store[name])


def policy_sha256(name):
    canonical = json.dumps(policy_definition(name), sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def token_count(value):
    return value if type(value) is int and value >= 0 else None


def _within(value, limit):
    return value is not None and 0 <= value <= limit


def public_pass(check):
    return bool(check and check.get('authoritative') is True and check.get('status') == 'passed'
                and type(check.get('total')) is int and check['total'] > 0
                and type(check.get('passed')) is int and check['passed'] == check['total']
                and check.get('source_sha256'))


def _cut_failure(stage, cut):
    tokens = token_count(stage.get('first_reply_tokens'))
    if cut.max_first_tokens is not None:
        if tokens is None and (stage.get('turns') or stage.get('exit_status')):
            return 'missing_first_completion_tokens'
        if tokens is not None and tokens > cut.max_first_tokens:
            return 'first_completion_tokens'
    if stage.get('truncations', 0):
        return 'truncation'
    if cut.clean_first_pass:
        for field, reason in (('format_errors', 'format_error'), ('public_failures', 'public_failure'),
                              ('public_hash_mismatches', 'public_hash_mismatch'),
                              ('repairs', 'repair_started')):
            if stage.get(field, 0):
                return reason
    if not _within(stage.get('elapsed_seconds'), cut.max_seconds):
        return 'local_deadline'
    if cut.max_actions is not None and stage.get('actions', 0) > cut.max_actions:
        return 'action_limit'
    return None


def local_cut(policy_name='H-R'):
    if policy_name in LOCAL_CUTS:
        return LOCAL_CUTS[policy_name]
    if policy_name in H2_LOCAL_CUTS:
        return H2_LOCAL_CUTS[policy_name]
    return LOCAL_CUTS['H-R']


def local_acceptance(stage, policy_name='H-R'):
    """Return (accepted, reason), using only observed local coding evidence."""
    cut = local_cut(policy_name)
    reason = _cut_failure(stage, cut)
    if reason:
        return False, reason
    if cut.require_submission and stage.get('exit_status') != 'Submitted':
        return False, 'not_submitted'
    if cut.require_submission:
        digest = stage.get('submission_sha256')
        matched = next((check for check in stage.get('public_checks', ())
                        if public_pass(check) and digest == check['source_sha256']), None)
    else:
        matched = next((check for check in reversed(stage.get('public_checks', ()))
                        if public_pass(check)), None)
    if matched is None:
        return False, 'no_exact_public_pass'
    if cut.max_code_lines is not None and not _within(matched.get('code_lines'), cut.max_code_lines):
        return False, 'code_lines'
    return True, 'accepted'


def local_early_escalation(stage, policy_name='H-R'):
    """Return the H-R/H-P/H2 reason immediately after a local turn, if any."""
    cut = local_cut(policy_name)
    reason = _cut_failure(stage, cut)
    if reason:
        return reason
    if stage.get('exit_status') == 'Submitted':
        accepted, reason = local_acceptance(stage, policy_name)
        return None if accepted else reason
    if stage.get('actions', 0) >= cut.max_actions:
        return 'action_limit'
    return None


def frontier_guard(frontier_calls, frontier_actions, public_checks, snapshot):
    """Whether action 2 is the first authoritative pass of the exact judged bytes."""
    if not (len(frontier_calls) == GUARD['calls'] == frontier_actions == GUARD['action']):
        return False
    if any(call.get('state') != 'completed' or call.get('finish_reason') != GUARD['finish_reason']
           for call in frontier_calls):
        return False
    first_tokens = token_count((frontier_calls[0].get('usage') or {}).get('completion_tokens'))
    if not _within(first_tokens, GUARD['max_first_completion_tokens']):
        return False
    first_check = next((check for check in public_checks if check.get('authoritative') is True), None)
    return bool(public_pass(first_check) and first_check.get('action_index') == GUARD['action']
                and snapshot and hashlib.sha256(snapshot).hexdigest() == first_check['source_sha256'])


def evaluate_local_policy_cut(probe_record, policy_name):
    """Apply a registered cut to the recorded trajectory and return its exact snapshot binding."""
    cut = LOCAL_CUTS[policy_name] if policy_name in LOCAL_CUTS else H2_LOCAL_CUTS[policy_name]
    stage = probe_record.get('local', probe_record)
    if cut.require_submission:
        accepted, reason = local_acceptance(stage, policy_name)
        check = next((item for item in stage.get('public_checks', ())
                      if public_pass(item) and item['source_sha256'] == stage.get('submission_sha256')), None)
        return _cut_result(check if accepted else None, reason)

    prefix = {'truncations': 0, 'format_errors': 0, 'public_failures': 0, 'public_hash_mismatches': 0}
    turns = list(stage.get('turns', ()))
    first = turns[0] if turns else {}
    first_tokens = token_count(stage.get('first_reply_tokens'))
    if first_tokens is None:
        first_tokens = token_count(first.get('completion_tokens'))
    for index, turn in enumerate(turns):
        check = turn.get('public_check_result')
        # `first_reply_tokens`/`turns` let the first-completion cap bind on prefixes (None only if truly missing).
        prefix.update(actions=turn.get('actions_used', 0), repairs=turn.get('repairs', 0),
                      elapsed_seconds=turn.get('elapsed_seconds_end'), first_reply_tokens=first_tokens,
                      turns=turns[:index + 1])
        prefix['truncations'] += turn.get('finish_reason') == 'length'
        prefix['format_errors'] += bool(turn.get('is_format_error'))
        prefix['public_failures'] += bool(check and check.get('authoritative') and not public_pass(check))
        prefix['public_hash_mismatches'] += bool(check and not check.get('authoritative'))
        reason = _cut_failure(prefix, cut)
        if reason:
            return _cut_result(None, reason)
        if public_pass(check):
            return _cut_result(check, 'accepted')
    return _cut_result(None, 'no_public_pass')


def _cut_result(check, reason):
    return {'accepted': check is not None, 'reason': reason,
            'snapshot': check.get('snapshot') if check else None,
            'source_sha256': check.get('source_sha256') if check else None}


def should_skip_local_statement(statement_text, max_chars=SKIP['max_chars']):
    """Count Unicode characters between the title line and the first sample input."""
    body = statement_text.split('\n', 1)[-1] if '\n' in statement_text else ''
    text, marker, _ = body.partition(SKIP['sample_marker'])
    return not marker or len(text.strip()) > max_chars
