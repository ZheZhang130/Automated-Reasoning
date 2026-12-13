"""Offline H-AR tests: zero network, Ollama or Docker. Every ledger call uses a scripted transport."""
import contextlib
import importlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from guided_agent import backend
from guided_agent.common import REPO, read_json, sha256_bytes, sha256_text, write_json

from . import ledger_h, policies, reasoning_assist as ra, runner_h, verify_local as vl
from .firewall import Firewall
from .test_h import CHECK, FrontierScript, LocalScript, MemoryEnvironment, MockJudge, RESERVED, SUBMIT, TASK

AUDIT = Path(r'E:\CSC2108Local\h1-study\work\h2_prep\nearmiss_pool_audit.json')
GATE = Path(r'E:\CSC2108Local\h1-study\work\h2_prep\h_ar_gate_analysis.json')

CANDIDATE = ('n = int(sys.stdin.readline())\n'
             'values = list(map(int, sys.stdin.readline().split()))\n'
             'best = sum(sorted(values)[::2]) + extra_offset_value\n'
             'for i in range(n):\n    for j in range(i):\n        best += values[i] * values[j]\n'
             'sys.stdout.write(str(best))\n')
STATEMENT = ('# SENTINEL_TITLE_Q9\n'
             'Given N integers, compute the weighted sum of all pairs.\n\n'
             'Constraints\n- 1 <= N <= 200000\n\n'
             'Sample Input 1\n3\n1 2 3\n\nSample Output 1\n11\n\n'
             '## Submission\nSENTINEL_SUBMISSION_TAIL\n')
DIAG = 'The program compares every pair of elements, so it is quadratic and exceeds the limit on the largest case.'
INV = 'Total work must be O(N log N) because N can reach 2*10^5.'
STEPS = ['Sort the values once and remember their original positions.',
         'Sweep left to right keeping a running total of earlier values.',
         'Add the qualifying total at each position and output the sum.']
T2_EVIDENCE = {'verdict': 'WA', 'input': '3\n1 2 3', 'expected': '11', 'actual': '9', 'stderr_tail': ''}
V1_EVIDENCE = {'input_shape': 'all-distinct maximum length', 'outcome': 'timeout'}
V2_EVIDENCE = {'input': '3\n1 2 3', 'first_output': '11', 'second_output': '12'}


def reply(diag=DIAG, inv=INV, steps=STEPS, witness='NONE'):
    lines = ['DECISION: ASSIST', f'DIAGNOSIS: {diag}', f'INVARIANT: {inv}', 'PLAN:']
    lines += [f'{number}. {step}' for number, step in enumerate(steps, 1)]
    if witness is not None:
        lines.append(f'WITNESS: {witness}')
    return '\n'.join(lines)


def words(count, word='alpha'):
    return ' '.join([word] * count)


GOOD = reply()
ESCALATE = 'DECISION: ESCALATE\nREASON: The whole approach is wrong for these constraints.'

# (name, text, expected decision, expected tag or None, finish_reason, candidate)
CASES = []


def case(name, text, decision='UNUSABLE', tag=None, finish='stop', candidate=''):
    CASES.append((name, text, decision, tag, finish, candidate))


# ---- valid
case('assist_three_steps', GOOD, 'ASSIST')
case('assist_four_steps', reply(steps=STEPS + ['Double check the boundary of the smallest case.']), 'ASSIST')
case('assist_five_steps', reply(steps=STEPS + ['Double check the boundary.', 'Confirm the answer fits in 64 bits.']), 'ASSIST')
case('assist_witness_none', reply(witness='NONE'), 'ASSIST')
case('assist_witness_concrete', reply(witness='5 3 1 4 1 5'), 'ASSIST')
case('assist_no_witness_line', reply(witness=None), 'ASSIST')
case('assist_math_big_o_and_bound', reply(inv='Need O(N log N) overall and A_i <= 10^6 for every i.'), 'ASSIST')
case('assist_math_double_inequality', reply(inv='Keep 1 <= N <= 2*10^5 and O(N^2) is too slow.'), 'ASSIST')
case('assist_math_interval', reply(steps=['Treat each index in [1, N] once.'] + STEPS[1:]), 'ASSIST')
case('assist_unicode_math_whitelist', reply(inv='Keep A_i \u2264 10^6 and N \u2264 2\u00d710^5.'), 'ASSIST')
case('assist_trailing_newline', GOOD + '\n', 'ASSIST')
case('assist_candidate_no_copy', GOOD, 'ASSIST', candidate=CANDIDATE)
case('assist_prose_input_print_return_while',
     reply(steps=['Check the input constraints and print the minimum count while scanning left to right.',
                  'While scanning each component, return to node 1 only when no unvisited edge remains.',
                  'Track the prefix frequency table and print the answer once finished.']), 'ASSIST')
case('escalate_basic', ESCALATE, 'ESCALATE')
case('escalate_twenty_words', 'DECISION: ESCALATE\nREASON: ' + words(20), 'ESCALATE')
case('escalate_twenty_five_words', 'DECISION: ESCALATE\nREASON: ' + words(25), 'ESCALATE')
case('assist_unicode_extended_math',
     reply(diag='Keep 1 \u2264 N \u2264 10\u207f and skip values \u2209 [0, \u221e).',
           inv='Total work is \u0398(\u221aN) + \u03a9(B\u00b2) \u2248 O(B\u00b3) using \u230aN / 2\u230b and \u2308N / 2\u2309.',
           steps=['Map i \u2192 j and j \u2190 k with bidirectional link u \u2194 v and tolerance \u00b11.',
                  'Track \u2211 counts and \u220f factors using A\u00b9 \u00b7 B\u2070 \u22c5 C\u00b2 whenever x \u2208 S.',
                  'Output the final count without extra spaces \u2014 exact integer only.']), 'ASSIST')
# ---- rejections, one per tag / rule
case('fence_backticks', GOOD.replace('3. Add', '```\n3. Add'), tag='fence')
case('fence_tildes', GOOD.replace('3. Add', '~~~\n3. Add'), tag='fence')
case('fence_code_tag', reply(steps=['Use <code> blocks here.'] + STEPS[1:]), tag='fence')
case('fence_four_space_indent', GOOD.replace('3. Add', '    3. Add'), tag='fence')
case('fence_tab_indent', GOOD.replace('3. Add', '\t3. Add'), tag='format')
case('control_header_for', reply(steps=['Sort once.', 'for each element:', 'Output.']), tag='keyword')
case('keyword_def', reply(steps=['def solve():'] + STEPS[1:]), tag='keyword')
case('keyword_class', reply(steps=['class Node:'] + STEPS[1:]), tag='keyword')
case('keyword_import', reply(steps=['import math for gcd calculation.'] + STEPS[1:]), tag='keyword')
case('keyword_from_import', reply(steps=['Use from collections import deque here.'] + STEPS[1:]), tag='keyword')
case('keyword_return', reply(steps=STEPS[:2] + ['return ans']), tag='keyword')
case('keyword_print', reply(steps=STEPS[:2] + ['Then print(ans) after finishing the sweep over all indices.']), tag='keyword')
case('keyword_lambda', reply(steps=['Sort with a lambda key.'] + STEPS[1:]), tag='keyword')
case('keyword_for_x_in', reply(steps=['Loop for x in the sorted list.'] + STEPS[1:]), tag='keyword')
case('keyword_while_n', reply(steps=['while n > 0:'] + STEPS[1:]), tag='keyword')
case('keyword_while_not', reply(steps=['Repeat while not done to finish.'] + STEPS[1:]), tag='keyword')
case('keyword_input', reply(steps=['Use input() to read the values from the stream carefully.'] + STEPS[1:]), tag='keyword')
case('keyword_yield', reply(steps=['Then yield each value.'] + STEPS[1:]), tag='keyword')
case('keyword_elif', reply(steps=['Use elif for the second case.'] + STEPS[1:]), tag='keyword')
case('keyword_sys_stdin', reply(steps=['Read from sys.stdin directly.'] + STEPS[1:]), tag='keyword')
case('keyword_stmt_except', reply(steps=['except ValueError:'] + STEPS[1:]), tag='keyword')
case('heredoc_cat_workspace', reply(steps=['Write it with cat > /workspace/solution.py first.'] + STEPS[1:]), tag='heredoc_or_path')
case('heredoc_py_marker', reply(steps=["Store it using << 'PY' markers."] + STEPS[1:]), tag='heredoc_or_path')
case('heredoc_eof_marker', reply(steps=['Store it using <<EOF markers.'] + STEPS[1:]), tag='heredoc_or_path')
case('path_solution_py', reply(steps=['Edit solution.py accordingly.'] + STEPS[1:]), tag='heredoc_or_path')
case('path_workspace', reply(steps=['Look inside the /workspace folder.'] + STEPS[1:]), tag='heredoc_or_path')
case('assign_three_lines', reply(diag='Set a = 1 first.', inv='Then b = 2 holds.', steps=['Then c = 3 follows.'] + STEPS[1:]), tag='assign_lines')
case('bracket_pairs_three', reply(steps=['Compare the groups labelled [a] and [b] and [c] across the whole sorted sequence after '
                                         'merging every duplicate bucket carefully.'] + STEPS[1:]), tag='bracket_pairs')
case('symbol_density_calls', reply(steps=['Use f(x) and g(y).'] + STEPS[1:]), tag='symbol_density')
case('symbol_density_recurrence', reply(steps=['Set dp[i][j]=dp[i-1][j]+dp[i][j-1] for every cell.'] + STEPS[1:]), tag='symbol_density')
case('copy_through_candidate', reply(steps=['Keep sum(sorted(values)[::2]) + extra_offset_value as is.'] + STEPS[1:]),
     tag='copy_through', candidate=CANDIDATE)
case('ast_span_call_block', reply(steps=['solve(a)', 'solve(b)', 'solve(c)']), tag='ast_span')
case('ast_span_augassign_block', reply(steps=['a += 1', 'b -= 1', 'c *= 2']), tag='ast_span')
case('word_budget_total_251', reply(diag=words(55), inv=words(40), steps=[words(32)] * 5) + '\nWITNESS: NONE extra', tag='word_budget')
case('word_budget_diagnosis_61', reply(diag=words(61)), tag='word_budget')
case('word_budget_invariant_46', reply(inv=words(46)), tag='word_budget')
case('word_budget_step_51', reply(steps=[words(51)] + STEPS[1:]), tag='word_budget')
case('word_budget_reason_26', 'DECISION: ESCALATE\nREASON: ' + words(26), tag='word_budget')
case('word_budget_total_over_250', reply(diag=words(60), inv=words(45), steps=[words(50)] * 3 + [words(50)] * 2), tag='word_budget')
case('format_two_steps', reply(steps=STEPS[:2]), tag='format')
case('format_six_steps', reply(steps=STEPS + ['Four.', 'Five.', 'Six.']), tag='format')
case('format_non_consecutive_numbering', GOOD.replace('2. Sweep', '3. Sweep'), tag='format')
case('format_trailing_after_escalate', ESCALATE + '\nPlease reconsider.', tag='format')
case('format_escalate_missing_reason', 'DECISION: ESCALATE', tag='format')
case('format_escalate_with_assist_fields', ESCALATE + '\nDIAGNOSIS: x', tag='format')
case('format_preamble_before_decision', 'Sure.\n' + GOOD, tag='format')
case('format_out_of_order', GOOD.replace('DIAGNOSIS', 'TEMP').replace('INVARIANT', 'DIAGNOSIS').replace('TEMP', 'INVARIANT'), tag='format')
case('format_trailing_text_after_witness', GOOD + '\nThanks.', tag='format')
case('format_unknown_decision', GOOD.replace('ASSIST', 'MAYBE', 1), tag='format')
case('format_lowercase_decision', GOOD.replace('DECISION', 'decision', 1), tag='format')
case('format_blank_line', GOOD.replace('PLAN:', '\nPLAN:'), tag='format')
case('format_cr', GOOD.replace('\n', '\r\n'), tag='format')
case('format_nul', GOOD.replace('Sort', 'So\x00rt'), tag='format')
case('format_tab_inside', GOOD.replace('Sort the', 'Sort\tthe'), tag='format')
case('format_homoglyph_def', reply(steps=['Define d\u0435f helpers.'] + STEPS[1:]), tag='format')
case('format_non_ascii_witness', reply(witness='caf\u00e9'), tag='format')
case('format_witness_semicolon', reply(witness='1;2'), tag='format')
case('format_witness_braces', reply(witness='{1}'), tag='format')
case('format_witness_121_chars', reply(witness='1 ' * 60 + '1'), tag='format')
case('format_empty_text', '', tag='format')
case('format_none_text', None, tag='format')
case('finish_reason_length', GOOD, tag='finish_reason', finish='length')
case('finish_reason_missing', GOOD, tag='finish_reason', finish=None)


def _make_case(text, decision, tag, finish, candidate):
    def run(self):
        result = ra.parse_assist(text, finish, candidate)
        self.assertEqual(result.decision, decision, result.violations)
        if decision == 'UNUSABLE':
            self.assertIsNone(result.payload)
            self.assertIn(tag, result.violations)
            self.assertTrue(set(result.violations) <= set(ra.VIOLATION_TAGS))
        else:
            self.assertEqual(result.violations, [])
            self.assertIsNotNone(result.payload)
    return run


class ParserFuzz(unittest.TestCase):
    def test_case_count_and_tag_coverage(self):
        self.assertGreaterEqual(len(CASES), 40)
        self.assertEqual(len({case[0] for case in CASES}), len(CASES))
        self.assertEqual({case[3] for case in CASES if case[3]}, set(ra.VIOLATION_TAGS))

    def test_assist_payload_fields(self):
        result = ra.parse_assist(reply(witness='5 3 1'), 'stop')
        self.assertEqual(result.payload, {'diagnosis': DIAG, 'invariant': INV, 'plan': STEPS, 'witness': '5 3 1'})
        self.assertEqual(ra.parse_assist(GOOD, 'stop').payload['witness'], None)
        self.assertEqual(ra.parse_assist(ESCALATE, 'stop').payload, {'reason': 'The whole approach is wrong for these constraints.'})

    def test_unicode_whitelist_is_delivered_as_ascii(self):
        payload = ra.parse_assist(reply(inv='Keep A_i \u2264 10^6.'), 'stop').payload
        self.assertEqual(payload['invariant'], 'Keep A_i <= 10^6.')

    def test_isolated_single_tag_rules(self):
        self.assertEqual(ra.parse_assist(reply(steps=['Use f(x) and g(y).'] + STEPS[1:]), 'stop').violations, ['symbol_density'])
        self.assertEqual(ra.parse_assist(reply(diag=words(61)), 'stop').violations, ['word_budget'])
        self.assertEqual(ra.parse_assist(GOOD, 'length').violations, ['finish_reason'])

    def test_wave2b_smoke_regressions_parse_cleanly_in_v2(self):
        # Exact 3 previously-failing real frontier replies from Wave 2B (#3, #4, #6)
        reply_3 = (
            "DECISION: ASSIST\n"
            "DIAGNOSIS: The nested loops visit every pair of distinct values, so frequency compression still leaves nearly 20 billion iterations when all 200,000 values are distinct.\n"
            "INVARIANT: For a fixed smaller value, the floor quotient is constant between consecutive multiples of that value, and the total number of such intervals is O(M log M) for maximum value M.\n"
            "PLAN:\n"
            "1. Build a frequency table and its prefix sums up to the maximum input value.\n"
            "2. Keep the existing equal-value pair count. For each present smaller value, visit quotient intervals starting at its multiples, excluding the smaller value itself and clipping the last interval to the maximum.\n"
            "3. Use two prefix sums to count larger occurrences in each interval, then multiply that count by the smaller value's frequency and the interval's quotient.\n"
            "WITNESS: NONE"
        )
        reply_4 = (
            "DECISION: ASSIST\n"
            "DIAGNOSIS: BFS enumerates reachable squares across enormous gaps, and each attempted move scans the bad intervals. In the timeout case, the fixed jump length makes the route deterministic, so enumerating it is unnecessary.\n"
            "INVARIANT: Reachability at each square depends only on the previous B flags, and a window of B reachable squares stays fully reachable throughout an obstacle-free gap.\n"
            "PLAN:\n"
            "1. If A equals B, check whether N is congruent to 1 modulo A and whether any bad interval contains a square in that residue class.\n"
            "2. Otherwise, sweep through good gaps and bad intervals, keeping the last B reachability flags and a rolling count of reachable predecessors at allowed jump distances.\n"
            "3. For bad intervals, append unreachable flags; stop with No if the window becomes entirely unreachable, since no later square can restart movement.\n"
            "4. In good gaps, stop scanning once all B flags are reachable and skip to the gap\u2019s end. This happens within O(B\u00b2) squares of the first reachable square, since sums of k jumps fill intervals that eventually overlap.\n"
            "WITNESS: 1000000000000 0 20 20"
        )
        reply_6 = (
            "DECISION: ASSIST\n"
            "DIAGNOSIS: The program counts representations rather than distinct integers: both 8 and 16 are counted twice at N = 20. Iterating over square bases also takes \u0398(\u221aN) time.\n"
            "INVARIANT: Every good integer belongs to exactly one of two families: twice a positive square or four times a positive square, distinguished by the parity of its exponent of 2.\n"
            "PLAN:\n"
            "1. Absorb pairs of factors of 2 into the square base until the remaining exponent is 1 or 2.\n"
            "2. Use an exact integer square root to count the positive bases in each family after dividing N by its multiplier and rounding down.\n"
            "3. Add the two counts; the families cannot overlap because their exponents of 2 have opposite parity.\n"
            "WITNESS: 20"
        )
        r3 = ra.parse_assist(reply_3, 'stop')
        self.assertEqual((r3.decision, r3.violations), ('ASSIST', []))
        self.assertEqual(len(r3.payload['invariant'].split()), 31)
        r4 = ra.parse_assist(reply_4, 'stop')
        self.assertEqual((r4.decision, r4.violations), ('ASSIST', []))
        self.assertIn("gap's end", r4.payload['plan'][3])
        self.assertIn('O(B^2)', r4.payload['plan'][3])
        self.assertEqual(r4.payload['witness'], '1000000000000 0 20 20')
        r6 = ra.parse_assist(reply_6, 'stop')
        self.assertEqual((r6.decision, r6.violations), ('ASSIST', []))
        self.assertIn('Theta(sqrtN)', r6.payload['diagnosis'])
        self.assertEqual(r6.payload['witness'], '20')

    def test_multiple_violations_are_all_logged(self):
        result = ra.parse_assist('```\nprint(1)\n```', 'length')
        self.assertEqual(result.decision, 'UNUSABLE')
        for tag in ('finish_reason', 'fence', 'keyword', 'format'):
            self.assertIn(tag, result.violations)


for _index, (_name, _text, _decision, _tag, _finish, _candidate) in enumerate(CASES):
    setattr(ParserFuzz, f'test_case_{_index:02d}_{_name}', _make_case(_text, _decision, _tag, _finish, _candidate))


class MathVersusCode(unittest.TestCase):
    def test_legitimate_math_has_zero_density(self):
        for line in ('O(N log N)', 'Total work O(N log N) is required', 'A_i <= 10^6', '1 <= N <= 2*10^5', 'O(N^2) is too slow',
                     'Need O(N log(N)) and Theta(N)', 'every index in [1, N]', 'Keep N >= 2 and a < b'):
            with self.subTest(line=line):
                self.assertEqual(ra.symbol_density(line), 0.0)

    def test_real_code_lines_exceed_the_limit(self):
        for line in ('a[i]=b[j]', 'dp[i][j]=dp[i-1][j]+dp[i][j-1]', 'x=(a+b);y=(c+d)', 'total+=arr[i]*arr[j]', 'f(g(h(x)))', 'a[i,j]=0'):
            with self.subTest(line=line):
                self.assertGreater(ra.symbol_density(line), ra.SYMBOL_DENSITY_LIMIT)

    def test_math_invariants_pass_the_full_validator(self):
        for invariant in ('Need O(N log N) overall.', 'Every A_i <= 10^6 and N <= 2*10^5.', 'Work is O(N + Q log N) in total.'):
            with self.subTest(invariant=invariant):
                self.assertEqual(ra.parse_assist(reply(inv=invariant), 'stop').decision, 'ASSIST')

    def test_code_dump_is_rejected_even_without_keywords(self):
        dump = reply(steps=['a[i]=b[j]', 'c[i]=d[j]', 'e[i]=f[j]'])
        result = ra.parse_assist(dump, 'stop')
        self.assertEqual(result.decision, 'UNUSABLE')
        for tag in ('assign_lines', 'symbol_density', 'ast_span'):
            self.assertIn(tag, result.violations)


class Definition(unittest.TestCase):
    def test_constants_are_frozen(self):
        self.assertEqual((ra.ARM, ra.PROMPT_ID, ra.VALIDATOR_VERSION, ra.EFFORT), ('H-AR', 'h-ar-v2', 'h-ar-v2', 'low'))
        self.assertEqual((ra.ASSIST_MAX_COMPLETION_TOKENS, ra.ASSIST_TIMEOUT_S, ra.INPUT_CAP_CHARS), (400, 60, 9000))
        self.assertEqual((ra.REPAIR_MAX_ACTIONS, ra.REPAIR_MAX_REPAIR_GROUPS, ra.REPAIR_MAX_SECONDS), (4, 1, 45.0))
        self.assertEqual((ra.G3_ASSISTED_MAX_ACTIONS, ra.G3_ASSISTED_MAX_SECONDS, ra.DEFAULT_G3_MODE), (4, 30.0, 'assisted_diff'))
        self.assertEqual((ra.MAX_REPLY_WORDS, ra.MAX_DIAGNOSIS_WORDS, ra.MAX_INVARIANT_WORDS, ra.MAX_STEP_WORDS, ra.MAX_REASON_WORDS),
                         (250, 60, 45, 50, 25))
        self.assertTrue(ra.ONE_ASSIST_CALL_PER_CELL and ra.NO_RETRY)
        self.assertEqual(ra.VALUE_GATE_MIN_STATEMENT_CHARS, 950)
        self.assertEqual(ra.LEDGER_STUDY, r'E:\CSC2108Local\h2-prep-study')

    def test_hashes_are_deterministic_and_cover_the_pieces(self):
        first, second = ra.definition(), ra.definition()
        self.assertEqual(first, second)
        self.assertEqual(first['prompt_sha256'], ra.prompt_sha256())
        self.assertEqual(ra.prompt_sha256(), sha256_text(ra.SYSTEM_PROMPT))
        body = {key: value for key, value in first.items() if key not in ('definition_sha256', 'prompt_sha256')}
        self.assertEqual(first['definition_sha256'], sha256_text(json.dumps(body, sort_keys=True, ensure_ascii=False)))
        for key in ('system_prompt', 'user_template', 'delivery_template', 'constants', 'validator_version', 'parser_rules'):
            self.assertIn(key, first)
        with patch.object(ra, 'DELIVERY_TEMPLATE', ra.DELIVERY_TEMPLATE + ' x'):
            self.assertNotEqual(ra.definition()['definition_sha256'], first['definition_sha256'])
        with patch.object(ra, 'SYMBOL_DENSITY_LIMIT', 0.2):
            self.assertNotEqual(ra.definition()['definition_sha256'], first['definition_sha256'])

    def test_system_prompt_is_the_exact_spec_text(self):
        for line in ('DECISION: ASSIST', 'DECISION: ESCALATE', 'REASON: <at most 20 words>', 'PLAN:',
                     '(three to five numbered steps)'):
            self.assertIn(line, ra.SYSTEM_PROMPT.splitlines())
        self.assertIn('Use plain ASCII math such as O(B^2), sqrt(N), <=.', ra.SYSTEM_PROMPT)
        self.assertTrue(ra.SYSTEM_PROMPT.endswith('Keep the whole reply under 240 words.'))
        self.assertTrue(ra.SYSTEM_PROMPT.startswith('You are a senior competitive-programming reviewer.'))


def _eligibility_kwargs(**overrides):
    options = dict(statement_text=STATEMENT, candidate_code=CANDIDATE, candidate_sha256=sha256_text(CANDIDATE),
                   first_reply_tokens=400, finish_reason='stop', solution_written=True, format_errors=0,
                   trigger_kind='T2', evidence=dict(T2_EVIDENCE), stall='identical_rewrite')
    return options | overrides


class Eligibility(unittest.TestCase):
    def test_t2_fires_with_witness_and_stall(self):
        result = ra.evaluate_assist_eligibility(**_eligibility_kwargs())
        self.assertTrue(result.eligible)
        self.assertEqual((result.trigger_kind, result.evidence_kind), ('T2', 'PUBLIC_FAIL'))
        self.assertEqual(result.predicates, {'E0': True, 'T1V1': False, 'T1V2': False, 'T2': True,
                                             'value_gate': False, 'gate_enabled': False})
        self.assertEqual(result.trigger_row()['stall'], 'identical_rewrite')

    def test_e0_failures_are_class_d_and_never_trigger(self):
        bad = {'tokens_zero': dict(first_reply_tokens=0), 'tokens_1025': dict(first_reply_tokens=1025),
               'truncated': dict(finish_reason='length'), 'no_write': dict(solution_written=False),
               'format_error': dict(format_errors=1), 'frontier_started': dict(frontier_started=True),
               'slot_used': dict(assist_slot_used=True), 'hash_mismatch': dict(candidate_sha256='0' * 64),
               'no_hash': dict(candidate_sha256=None), 'empty_candidate': dict(candidate_code='', candidate_sha256=sha256_text('')),
               'long_candidate': dict(candidate_code='x' * 3500, candidate_sha256=sha256_text('x' * 3500)),
               'long_reply': dict(first_reply_chars=3500)}
        for name, override in bad.items():
            with self.subTest(name):
                result = ra.evaluate_assist_eligibility(**_eligibility_kwargs(**override))
                self.assertFalse(result.eligible)
                self.assertFalse(result.predicates['E0'])
                self.assertEqual(result.skip_reason, 'class_D')
                self.assertEqual(result.trigger_kind, 'none')
                self.assertFalse(any(result.predicates[key] for key in ('T1V1', 'T1V2', 'T2')))

    def test_e0_boundaries_accept(self):
        for override in (dict(first_reply_tokens=1), dict(first_reply_tokens=1024), dict(first_reply_chars=3499)):
            self.assertTrue(ra.evaluate_assist_eligibility(**_eligibility_kwargs(**override)).eligible)

    def test_t2_needs_stall_witness_and_no_local_pass(self):
        cases = {'no_stall': dict(stall='none'), 'bad_verdict': dict(evidence=T2_EVIDENCE | {'verdict': 'AC'}),
                 'no_input': dict(evidence=T2_EVIDENCE | {'input': ''}), 'wa_missing_actual': dict(evidence={'verdict': 'WA', 'input': '1', 'expected': '1'}),
                 're_without_stderr': dict(evidence={'verdict': 'RE', 'input': '1', 'stderr_tail': ''}),
                 'local_pass_first': dict(evidence=T2_EVIDENCE | {'local_pass_reached': True})}
        for name, override in cases.items():
            with self.subTest(name):
                result = ra.evaluate_assist_eligibility(**_eligibility_kwargs(**override))
                self.assertFalse(result.predicates['T2'])
                self.assertEqual(result.skip_reason, 'no_trigger')
        for stall in ('identical_rewrite', 'second_failure', 'six_actions', 'six_actions_or_30s'):
            self.assertTrue(ra.evaluate_assist_eligibility(**_eligibility_kwargs(stall=stall)).predicates['T2'])
        re_ok = {'verdict': 'RE', 'input': '1', 'stderr_tail': 'IndexError'}
        self.assertTrue(ra.evaluate_assist_eligibility(**_eligibility_kwargs(evidence=re_ok)).predicates['T2'])
        self.assertTrue(ra.evaluate_assist_eligibility(**_eligibility_kwargs(evidence={'verdict': 'TLE', 'input': '1'})).predicates['T2'])

    def test_t1_v1(self):
        evidence = V1_EVIDENCE | {'public_pass_clean': True, 'v1_flagged': True, 'v1_outcome': 'timeout'}
        fire = ra.evaluate_assist_eligibility(**_eligibility_kwargs(trigger_kind='T1-V1', evidence=evidence, stall='none'))
        self.assertEqual((fire.eligible, fire.trigger_kind, fire.evidence_kind), (True, 'T1-V1', 'V1_TIMEOUT'))
        for override in ({'v1_outcome': 'ok'}, {'v1_outcome': 'unsupported'}, {'v1_flagged': False}, {'public_pass_clean': False}):
            with self.subTest(override):
                result = ra.evaluate_assist_eligibility(**_eligibility_kwargs(trigger_kind='T1-V1', evidence=evidence | override, stall='none'))
                self.assertFalse(result.predicates['T1V1'])
        self.assertTrue(ra.evaluate_assist_eligibility(**_eligibility_kwargs(
            trigger_kind='T1-V1', evidence=evidence | {'v1_outcome': 'error'}, stall='none')).predicates['T1V1'])

    def test_t1_v2_fires_only_on_a_real_disagreement(self):
        base = {'public_pass_clean': True, 'v1_flagged': False, 'second_sample_public_pass': True,
                'disagreement': {'input': '3\n1 2 3', 'first_output': '11', 'second_output': '12', 'both_terminated': True}}

        def run(evidence, tokens=700):
            return ra.evaluate_assist_eligibility(**_eligibility_kwargs(
                trigger_kind='T1-V2', evidence=evidence, first_reply_tokens=tokens, stall='none'))
        self.assertTrue(run(base).eligible)
        self.assertTrue(run(base, tokens=300).predicates['T1V2'] is False)          # tier-1, not V1 flagged
        self.assertTrue(run(base | {'v1_flagged': True}, tokens=300).predicates['T1V2'])
        agreement = base | {'disagreement': base['disagreement'] | {'second_output': '11'}}
        self.assertFalse(run(agreement).predicates['T1V2'])                         # agreement never fires
        self.assertFalse(run(base | {'disagreement': base['disagreement'] | {'both_terminated': False}}).predicates['T1V2'])
        self.assertFalse(run(base | {'second_sample_public_pass': False}).predicates['T1V2'])
        self.assertFalse(run({k: v for k, v in base.items() if k != 'disagreement'}).predicates['T1V2'])

    def test_value_gate_is_always_logged_and_only_blocks_when_enabled(self):
        short = _eligibility_kwargs(statement_text='x' * 948 + '\n\nSample Input 1\n' + 'y' * 5000)
        long = _eligibility_kwargs(statement_text='x' * 949 + '\n\nSample Input 1\n1\n')
        for enabled in (False, True):
            lo = ra.evaluate_assist_eligibility(**short, value_gate_enabled=enabled)
            hi = ra.evaluate_assist_eligibility(**long, value_gate_enabled=enabled)
            self.assertEqual((lo.statement_chars, hi.statement_chars), (949, 950))
            self.assertEqual((lo.predicates['value_gate'], hi.predicates['value_gate']), (False, True))
            self.assertTrue(hi.eligible)
            self.assertEqual(lo.eligible, not enabled)
            self.assertTrue(lo.would_skip_by_gate)
            self.assertEqual(lo.skip_reason, 'value_gate' if enabled else None)
            self.assertEqual(lo.predicates['gate_enabled'], enabled)

    def test_statement_chars_helper(self):
        # Same regex as the audit: the blank line before "Sample Input" belongs to the sample section.
        self.assertEqual(ra.statement_chars_without_samples('# Title\nabc\n\nSample Input 1\nzzz'), len('abc\n'))
        self.assertEqual(ra.statement_chars_without_samples('abc\n## Submission\nzzz'), len('abc\n'))
        self.assertEqual(ra.statement_chars_without_samples('no samples at all'), 17)

    def test_zero_leakage_fields_are_rejected(self):
        for name in ('task_id', 'difficulty', 'hidden_verdict', 'hidden_pass', 'archive_path', 'archive_state'):
            with self.subTest(name), self.assertRaises(ra.ForbiddenFieldError):
                ra.evaluate_assist_eligibility(**_eligibility_kwargs(), **{name: 'SENTINEL'})
        with self.assertRaises(ra.ForbiddenFieldError):
            ra.evaluate_assist_eligibility(**_eligibility_kwargs(evidence=T2_EVIDENCE | {'task_id': 'SENTINEL'}))
        with self.assertRaises(TypeError):
            ra.evaluate_assist_eligibility(**_eligibility_kwargs(), surprise=1)

    def test_detect_stall(self):
        self.assertEqual(ra.detect_stall(write_sha256s=['a', 'b', 'a']), 'identical_rewrite')
        self.assertEqual(ra.detect_stall(write_sha256s=['a', 'b'], public_failures=2), 'second_failure')
        self.assertEqual(ra.detect_stall(write_sha256s=['a'], actions=6), 'six_actions')
        self.assertEqual(ra.detect_stall(write_sha256s=['a'], seconds=30.0), 'six_actions')
        self.assertEqual(ra.detect_stall(write_sha256s=['a'], actions=5, seconds=29.9), 'none')
        self.assertEqual(ra.detect_stall(write_sha256s=['a', 'a'], actions=9, passed=True), 'none')

    def test_first_reply_class(self):
        self.assertEqual(ra.first_reply_class(tokens=4096, chars=900, finish_reason='length'), 'D')
        self.assertEqual(ra.first_reply_class(tokens=1500, chars=900), 'D')
        self.assertEqual(ra.first_reply_class(tokens=500, chars=3500, public_status='pass'), 'D')
        self.assertEqual(ra.first_reply_class(tokens=500, chars=900, solution_written=False), 'D')
        self.assertEqual(ra.first_reply_class(tokens=500, chars=900), 'E')
        self.assertEqual(ra.first_reply_class(tokens=500, chars=900, public_status='fail'), 'B')
        self.assertEqual(ra.first_reply_class(tokens=512, chars=900, public_status='pass'), 'A')
        self.assertEqual(ra.first_reply_class(tokens=513, chars=900, public_status='pass'), 'C')


class PromptAndSentinels(unittest.TestCase):
    def build(self, **overrides):
        options = dict(statement=STATEMENT, candidate_code=CANDIDATE, evidence_kind='PUBLIC_FAIL', evidence=T2_EVIDENCE)
        return ra.build_assist_messages(**(options | overrides))

    def test_exact_structure_and_fences(self):
        built = self.build()
        system, user = built.messages
        self.assertEqual((system['role'], system['content']), ('system', ra.SYSTEM_PROMPT))
        self.assertEqual(user['role'], 'user')
        nonce = built.nonce
        self.assertRegex(nonce, r'^[0-9a-f]{16}$')
        for block in ('statement', 'candidate', 'evidence'):
            self.assertEqual(user['content'].count(f'<<<DATA {block} {nonce}>>>'), 1)
            self.assertEqual(user['content'].count(f'<<<END {block} {nonce}>>>'), 1)
        self.assertIn('Local program (unverified, <= 3,500 chars):', user['content'])
        self.assertIn('Execution evidence (PUBLIC_FAIL):', user['content'])
        self.assertEqual(built.prompt_sha256, ra.prompt_sha256())

    def test_deterministic_hashes_and_nonce_follow_the_data(self):
        first, second = self.build(), self.build()
        self.assertEqual((first.nonce, first.payload_sha256, first.messages_sha256),
                         (second.nonce, second.payload_sha256, second.messages_sha256))
        changed = self.build(evidence=T2_EVIDENCE | {'actual': '10'})
        self.assertNotEqual(first.nonce, changed.nonce)
        self.assertNotEqual(first.payload_sha256, changed.payload_sha256)
        self.assertEqual(set(first.block_sha256), {'statement', 'candidate', 'evidence'})
        self.assertEqual(self.build(nonce='0123456789abcdef').nonce, '0123456789abcdef')
        with self.assertRaises(ra.AssistInputRefusal):
            self.build(nonce='xyz')
        with self.assertRaises(ra.AssistInputRefusal):
            self.build(candidate_code=CANDIDATE + '# 0123456789abcdef', nonce='0123456789abcdef')

    def test_title_and_submission_section_never_leave_the_machine(self):
        content = self.build().messages[1]['content']
        self.assertNotIn('SENTINEL_TITLE_Q9', content)
        self.assertNotIn('SENTINEL_SUBMISSION_TAIL', content)
        self.assertIn('Sample Input 1', content)

    def test_sentinel_fields_never_reach_the_payload(self):
        sentinels = ('SENTINEL_TASK_ID_7731', 'SENTINEL_DIFFICULTY_hard', 'SENTINEL_HIDDEN_AC', 'SENTINEL_ARCHIVE_PATH')
        for name, value in zip(('task_id', 'difficulty', 'hidden_verdict', 'archive_path'), sentinels):
            with self.subTest(name), self.assertRaises(ra.ForbiddenFieldError):
                self.build(evidence=T2_EVIDENCE | {name: value})
        with self.assertRaises(TypeError):
            ra.build_assist_messages(statement=STATEMENT, candidate_code=CANDIDATE, evidence_kind='PUBLIC_FAIL',
                                     evidence=T2_EVIDENCE, task_id=sentinels[0])
        dumped = json.dumps(self.build().messages)
        for value in sentinels:
            self.assertNotIn(value, dumped)

    def test_evidence_truncation_and_stderr_tail(self):
        long = {'verdict': 'WA', 'input': 'i' * 1000, 'expected': 'e' * 401, 'actual': 'a' * 400,
                'stderr_tail': '\n'.join(f'line{n}' for n in range(1, 9))}
        block = ra.format_evidence('PUBLIC_FAIL', long)
        self.assertIn('i' * 397 + '...', block)
        self.assertNotIn('i' * 398, block)
        self.assertIn('e' * 397 + '...', block)
        self.assertIn('a' * 400, block)
        self.assertNotIn('line3', block)
        self.assertIn('line4\nline5\nline6\nline7\nline8', block)

    def test_evidence_kinds_and_unknown_fields(self):
        v1 = ra.format_evidence('V1_TIMEOUT', V1_EVIDENCE | {'traceback': 'Traceback\nTimeError'})
        self.assertIn('input shape: all-distinct maximum length', v1)
        self.assertIn('limit: 2 s', v1)
        self.assertIn('outcome: timeout', v1)
        v2 = ra.format_evidence('V2_DISAGREE', V2_EVIDENCE)
        for text in ('first program output:\n11', 'second program output:\n12'):
            self.assertIn(text, v2)
        for kind, bad in (('PUBLIC_FAIL', {'verdict': 'WA', 'surprise': 1}), ('V1_TIMEOUT', {'outcome': 'ok'}),
                          ('PUBLIC_FAIL', {'verdict': 'AC'}), ('NOPE', {})):
            with self.subTest(kind=kind, bad=bad), self.assertRaises(ra.AssistInputRefusal):
                ra.format_evidence(kind, bad)

    def test_input_cap_fails_closed_before_any_ledger_contact(self):
        big = 'x' * (ra.INPUT_CAP_CHARS - len(CANDIDATE) - 1500)
        with self.assertRaises(ra.AssistInputRefusal):
            self.build(statement=big + 'y' * 3000)
        self.assertEqual(self.build(statement='x' * 4000).payload_chars <= ra.INPUT_CAP_CHARS, True)
        self.assertLessEqual(ra.INPUT_CAP_CHARS, ledger_h.MAX_INPUT_CHARS)


class Delivery(unittest.TestCase):
    def test_exact_message_and_hash(self):
        payload = ra.parse_assist(reply(witness='5 3 1'), 'stop').payload
        delivery = ra.format_delivery_message(payload)
        expected = ('A reviewer analysed your last program and the failing evidence. The analysis is unverified and may be wrong.\n'
                    f'Diagnosis: {DIAG}\nInvariant / bound: {INV}\nPlan:\n1. {STEPS[0]}\n2. {STEPS[1]}\n3. {STEPS[2]}\n'
                    'Witness input: 5 3 1\n'
                    'Revise /workspace/solution.py using this analysis, then run the public check again.')
        self.assertEqual(delivery['message'], expected)
        self.assertEqual(delivery['message_sha256'], sha256_text(expected))
        self.assertEqual(delivery['words'], len(expected.split()))
        self.assertTrue(delivery['witness_included'])

    def test_no_witness_line_when_none_or_withheld(self):
        payload = ra.parse_assist(GOOD, 'stop').payload
        self.assertNotIn('Witness', ra.format_delivery_message(payload)['message'])
        with_w = ra.parse_assist(reply(witness='5 3 1'), 'stop').payload
        self.assertNotIn('Witness', ra.format_delivery_message(with_w, include_witness=False)['message'])

    def test_modes_and_reopen_payload(self):
        self.assertEqual(ra.delivery_mode('T2'), 'in_session')
        self.assertEqual({ra.delivery_mode('T1-V1'), ra.delivery_mode('T1-V2')}, {'reopen'})
        with self.assertRaises(ValueError):
            ra.delivery_mode('none')
        delivery = ra.format_delivery_message(ra.parse_assist(GOOD, 'stop').payload)
        reopen = ra.format_reopen_payload(statement=STATEMENT, candidate_code=CANDIDATE, delivery=delivery)
        self.assertIn(CANDIDATE.strip('\n'), reopen['task_text'])
        self.assertTrue(reopen['task_text'].endswith(delivery['message']))
        self.assertNotIn('SENTINEL_TITLE_Q9', reopen['task_text'])
        self.assertEqual(reopen['repair_budget'], {'max_actions': 4, 'max_repair_groups': 1, 'max_seconds': 45.0})
        self.assertEqual(reopen['message_sha256'], delivery['message_sha256'])


class ScriptedTransport:
    def __init__(self, content, finish_reason='stop', usage=None, error=None):
        self.content, self.finish_reason, self.error = content, finish_reason, error
        self.usage = usage if usage is not None else {
            'prompt_tokens': 1000, 'completion_tokens': 150, 'prompt_tokens_details': {'cached_tokens': 200},
            'completion_tokens_details': {'reasoning_tokens': 30}}
        self.calls = []

    def __call__(self, body, timeout):
        self.calls.append((body, timeout))
        if self.error:
            raise self.error
        return ({'id': 'chatcmpl-HAR', 'model': 'gpt-6.2-sol', 'reasoning_effort': 'low',
                 'choices': [{'finish_reason': self.finish_reason, 'message': {'content': self.content}}],
                 'usage': self.usage}, 'req-HAR-1', 200)


class LedgerFixture(unittest.TestCase):
    max_usd = 3.0

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.study = Path(temp.name).resolve()
        env = patch.dict(os.environ, {'CSC2108_STUDY_ROOT': str(self.study), 'CSC2108_LEDGER_PROFILE': 'h1'})
        env.start()
        self.addCleanup(env.stop)
        live = patch.object(ledger_h, '_live_transport', side_effect=AssertionError('live API forbidden in tests'))
        live.start()
        self.addCleanup(live.stop)
        self.ledger = ledger_h.H1Ledger(self.study)
        self.ledger.initialize(max_requests=40, max_conservative_usd=self.max_usd)

    def rows(self):
        return read_json(self.ledger.path)['requests']

    def request(self, transport, **overrides):
        options = dict(binding_sha256='b' * 64, seed=2108, statement=STATEMENT, candidate_code=CANDIDATE,
                       trigger_kind='T2', evidence=T2_EVIDENCE, study=self.study, transport=transport)
        return ra.request_reasoning_assist(**(options | overrides))


class LedgerCalls(LedgerFixture):
    USD_STD = (1000 * 2 + 150 * 10) / 1e6
    USD_CACHED = (800 * 2 + 200 * 0.10 + 150 * 10) / 1e6
    USD_CONS = (1000 * 12 + 150 * 60) / 1e6

    def test_assist_is_billed_once_with_full_accounting(self):
        transport = ScriptedTransport(GOOD)
        result = self.request(transport)
        self.assertEqual((result.decision, result.violations, result.refused), ('ASSIST', [], False))
        self.assertEqual(result.payload['plan'], STEPS)
        a = result.assist
        self.assertEqual(len(transport.calls), 1)
        body, timeout = transport.calls[0]
        self.assertEqual((body['max_completion_tokens'], body['reasoning_effort'], timeout), (400, 'low', 60))
        self.assertEqual(body['messages'], result.messages.messages)
        self.assertEqual((a['called'], a['decision'], a['cache_hit'], a['ledger_index'], a['request_id']), (True, 'ASSIST', False, 0, 'req-HAR-1'))
        self.assertEqual((a['input_tokens'], a['cached_tokens'], a['output_tokens'], a['reasoning_tokens']), (1000, 200, 150, 30))
        self.assertAlmostEqual(a['usd_std'], self.USD_STD)
        self.assertAlmostEqual(a['usd_cached'], self.USD_CACHED)
        self.assertAlmostEqual(a['usd_conservative'], self.USD_CONS)
        self.assertAlmostEqual(a['new_spend_usd'], self.USD_STD)
        self.assertEqual((a['prompt_sha256'], a['nonce'], a['finish_reason']), (ra.prompt_sha256(), result.messages.nonce, 'stop'))
        self.assertEqual(a['request_slot'], f'h-ar:{"b" * 64}:s2108:v2')
        self.assertEqual(len(self.rows()), 1)
        row = self.rows()[0]
        self.assertEqual((row['request_slot'], row['condition'], row['reasoning_effort']), (a['request_slot'], 'H-AR', 'low'))
        self.assertNotIn('SENTINEL_TITLE_Q9', json.dumps(row))
        self.assertAlmostEqual(self.ledger.summary()['standard_usd'], self.USD_STD)

    def test_repeat_call_replays_with_zero_new_charge(self):
        transport = ScriptedTransport(GOOD)
        first = self.request(transport)
        second = self.request(transport)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(len(self.rows()), 1)
        self.assertTrue(second.assist['cache_hit'])
        self.assertEqual(second.assist['new_spend_usd'], 0.0)
        for key in ('usd_std', 'usd_cached', 'usd_conservative', 'ledger_index', 'request_id', 'decision', 'nonce'):
            self.assertEqual(first.assist[key], second.assist[key], key)
        self.assertEqual(second.payload, first.payload)
        self.assertAlmostEqual(self.ledger.summary()['standard_usd'], self.USD_STD)

    def test_escalate_is_billed(self):
        result = self.request(ScriptedTransport(ESCALATE))
        self.assertEqual((result.decision, result.payload['reason']), ('ESCALATE', 'The whole approach is wrong for these constraints.'))
        self.assertTrue(result.assist['called'])
        self.assertAlmostEqual(result.assist['usd_std'], self.USD_STD)
        self.assertAlmostEqual(result.assist['usd_cached'], self.USD_CACHED)
        self.assertAlmostEqual(result.assist['usd_conservative'], self.USD_CONS)
        self.assertEqual(len(self.rows()), 1)

    def test_unusable_is_billed_and_tagged(self):
        result = self.request(ScriptedTransport('```python\nprint(1)\n```'))
        self.assertEqual(result.decision, 'UNUSABLE')
        self.assertIsNone(result.payload)
        self.assertIn('fence', result.violations)
        self.assertEqual(result.assist['violations'], result.violations)
        self.assertAlmostEqual(result.assist['usd_std'], self.USD_STD)
        self.assertAlmostEqual(result.assist['usd_conservative'], self.USD_CONS)

    def test_length_finish_is_unusable_and_charged(self):
        result = self.request(ScriptedTransport(GOOD, finish_reason='length'))
        self.assertEqual((result.decision, result.violations), ('UNUSABLE', ['finish_reason']))
        self.assertAlmostEqual(result.assist['usd_std'], self.USD_STD)

    def test_copy_through_uses_the_candidate(self):
        text = reply(steps=['Keep sum(sorted(values)[::2]) + extra_offset_value as is.'] + STEPS[1:])
        self.assertIn('copy_through', self.request(ScriptedTransport(text)).violations)

    def test_one_call_per_cell_blocks_a_different_second_request(self):
        transport = ScriptedTransport(GOOD)
        self.request(transport)
        second = self.request(transport, evidence=T2_EVIDENCE | {'actual': '10'})
        self.assertTrue(second.refused)
        self.assertEqual(second.decision, 'ESCALATE')
        self.assertFalse(second.assist['called'])
        self.assertIn('slot', second.assist['refusal'])
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(len(self.rows()), 1)
        other_seed = self.request(transport, seed=2109)
        self.assertTrue(other_seed.assist['called'])
        self.assertEqual(len(self.rows()), 2)

    def test_provider_failure_is_charged_conservatively_and_never_retried(self):
        transport = ScriptedTransport('', error=TimeoutError('slow'))
        first = self.request(transport)
        second = self.request(transport)
        self.assertEqual((first.decision, first.violations), ('UNUSABLE', ['provider_failure']))
        self.assertTrue(first.assist['called'])
        self.assertIsNone(first.assist['usd_std'])
        self.assertGreater(first.assist['usd_conservative'], 0)
        self.assertEqual(len(transport.calls), 1)
        self.assertTrue(second.assist['cache_hit'])
        self.assertEqual(second.assist['usd_conservative'], first.assist['usd_conservative'])
        self.assertEqual(len(self.rows()), 1)

    def test_missing_usage_keeps_conservative_charge(self):
        transport = ScriptedTransport(GOOD, usage={})
        result = self.request(transport)
        self.assertEqual(result.decision, 'ASSIST')
        self.assertIsNone(result.assist['usd_std'])
        self.assertIsNone(result.assist['usd_cached'])
        self.assertGreater(result.assist['usd_conservative'], 0)

    def test_input_cap_refusal_never_touches_ledger_or_transport(self):
        transport = ScriptedTransport(GOOD)
        result = self.request(transport, statement='x' * (ra.INPUT_CAP_CHARS + 1))
        self.assertTrue(result.refused)
        self.assertEqual(result.decision, 'ESCALATE')
        self.assertFalse(result.assist['called'])
        self.assertIn('INPUT_CAP_CHARS', result.assist['refusal'])
        self.assertEqual((transport.calls, self.rows()), ([], []))

    def test_forbidden_field_refusal_never_touches_ledger(self):
        transport = ScriptedTransport(GOOD)
        result = self.request(transport, evidence=T2_EVIDENCE | {'task_id': 'SENTINEL'})
        self.assertTrue(result.refused)
        self.assertEqual((transport.calls, self.rows()), ([], []))

    def test_ineligible_cell_makes_no_call(self):
        transport = ScriptedTransport(GOOD)
        class_d = ra.evaluate_assist_eligibility(**_eligibility_kwargs(first_reply_tokens=4096, finish_reason='length'))
        result = self.request(transport, eligibility=class_d)
        self.assertTrue(result.refused)
        self.assertIn('class_D', result.assist['refusal'])
        self.assertEqual((transport.calls, self.rows()), ([], []))
        ok = ra.evaluate_assist_eligibility(**_eligibility_kwargs())
        self.assertTrue(self.request(transport, eligibility=ok).assist['called'])

    def test_unknown_trigger_kind_refused(self):
        transport = ScriptedTransport(GOOD)
        self.assertTrue(self.request(transport, trigger_kind='T9').refused)
        self.assertEqual(transport.calls, [])

    def test_all_three_evidence_kinds_round_trip(self):
        transport = ScriptedTransport(GOOD)
        for seed, (kind, evidence) in enumerate((('T2', T2_EVIDENCE), ('T1-V1', V1_EVIDENCE), ('T1-V2', V2_EVIDENCE))):
            result = self.request(transport, seed=3000 + seed, trigger_kind=kind, evidence=evidence)
            self.assertEqual(result.decision, 'ASSIST')
            self.assertIn(f'Execution evidence ({ra.EVIDENCE_KIND[kind]}):', result.messages.messages[1]['content'])
        self.assertEqual(len(self.rows()), 3)

    def test_default_study_is_the_isolated_h2_prep_ledger(self):
        import inspect
        default = inspect.signature(ra.request_reasoning_assist).parameters['study'].default
        self.assertEqual(default, r'E:\CSC2108Local\h2-prep-study')

    def test_nonce_and_slot_stable_across_a_resume(self):
        first = self.request(ScriptedTransport(GOOD))
        resumed = self.request(ScriptedTransport('SHOULD NOT BE USED'))
        self.assertEqual(first.messages.nonce, resumed.messages.nonce)
        self.assertEqual(resumed.decision, 'ASSIST')


class LedgerCeiling(LedgerFixture):
    max_usd = 0.001

    def test_ceiling_refusal_fails_closed_to_escalation_without_spend(self):
        transport = ScriptedTransport(GOOD)
        result = self.request(transport)
        self.assertTrue(result.refused)
        self.assertEqual((result.decision, result.assist['called']), ('ESCALATE', False))
        self.assertIn('ceiling', result.assist['refusal'])
        self.assertEqual((transport.calls, self.rows()), ([], []))
        self.assertEqual(result.assist['usd_std'], 0.0)


class AccountingRow(LedgerFixture):
    def test_schema_matches_section_4_7_and_totals(self):
        eligibility = ra.evaluate_assist_eligibility(**_eligibility_kwargs())
        result = self.request(ScriptedTransport(GOOD), eligibility=eligibility)
        delivery = ra.format_delivery_message(result.payload)
        row = ra.build_har_accounting_row(
            binding_sha256='b' * 64, seed=2108, eligibility=eligibility, assist=result.assist,
            delivery={'delivered': True, 'message_sha256': delivery['message_sha256'], 'words': delivery['words']},
            local={'repair_actions': 3, 'repairs': 1, 'seconds': 21.5, 'gpu_seconds': 19.0, 'completion_tokens': 700,
                   'final_sha256': 'f' * 64, 'public_exact_pass': True},
            verification={'v1': {'ran': True, 'outcome': 'ok', 'cpu_s': 0.5},
                          'v2': {'ran': True, 'outcome': 'agree', 'gpu_s': 8.0, 'inputs': 8}},
            outcome={'local_accept': True, 'escalated': False, 'reason': 'G1-G4'},
            fallback={'guard_fired': False, 'requests': 0, 'usd_std': 0.0, 'usd_cached': 0.0, 'usd_conservative': 0.0},
            wall_seconds=60.0, cpu_seconds=1.5)
        self.assertEqual(list(row), ['arm', 'cell', 'trigger', 'assist', 'delivery', 'local', 'verification', 'outcome',
                                     'fallback', 'totals', 'offline_after_seal'])
        self.assertEqual(row['arm'], 'H-AR')
        self.assertEqual(row['cell'], {'binding_sha256': 'b' * 64, 'seed': 2108})
        self.assertEqual(list(row['trigger']), ['kind', 'predicates', 'statement_chars', 'first_reply_tokens', 'stall'])
        self.assertEqual(row['trigger']['kind'], 'T2')
        spec_assist_keys = {'called', 'decision', 'violations', 'prompt_sha256', 'nonce', 'ledger_index', 'request_id',
                            'finish_reason', 'latency_s', 'input_tokens', 'cached_tokens', 'output_tokens',
                            'reasoning_tokens', 'usd_std', 'usd_cached', 'usd_conservative', 'cache_hit'}
        self.assertTrue(spec_assist_keys <= set(row['assist']))
        self.assertEqual(list(row['delivery']), ['delivered', 'message_sha256', 'words'])
        self.assertEqual(list(row['local']), ['repair_actions', 'repairs', 'seconds', 'gpu_seconds', 'completion_tokens',
                                              'final_sha256', 'public_exact_pass'])
        self.assertEqual(list(row['verification']['v2']), ['ran', 'outcome', 'gpu_s', 'inputs'])
        self.assertEqual(list(row['totals']), ['api_usd_std', 'api_usd_cached', 'api_usd_conservative', 'requests',
                                               'local_gpu_seconds', 'cpu_seconds', 'wall_seconds'])
        self.assertAlmostEqual(row['totals']['api_usd_std'], LedgerCalls.USD_STD)
        self.assertEqual(row['totals']['requests'], 1)
        self.assertEqual(row['totals']['local_gpu_seconds'], 27.0)
        self.assertEqual(row['totals']['cpu_seconds'], 2.0)
        self.assertEqual(row['offline_after_seal'],
                         {'hidden_pass': None, 'paired_G_std': None, 'paired_G_cached': None, 'net_vs_escalate_std': None})
        json.dumps(row)

    def test_non_triggered_row_and_leak_guard(self):
        row = ra.build_har_accounting_row(binding_sha256='c' * 64, seed=1, eligibility=None)
        self.assertEqual((row['assist']['called'], row['totals']['requests'], row['trigger']['kind']), (False, 0, 'none'))
        self.assertIsNone(row['offline_after_seal']['hidden_pass'])
        for part in ('assist', 'local', 'outcome'):
            with self.subTest(part), self.assertRaises(ra.ForbiddenFieldError):
                ra.build_har_accounting_row(binding_sha256='c' * 64, seed=1, eligibility=None,
                                            **{part: {'difficulty': 'hard'}})
        refused = ra.build_har_accounting_row(binding_sha256='c' * 64, seed=1, eligibility=None,
                                              assist=self.request(ScriptedTransport(GOOD), statement='x' * 9500).assist)
        self.assertFalse(refused['assist']['called'])
        self.assertEqual(refused['totals']['api_usd_std'], 0.0)


@unittest.skipUnless(AUDIT.exists() and GATE.exists(), 'exposed-task audit artifacts are not on this machine')
class AuditPoolReproduction(unittest.TestCase):
    """Replays the 232 exposed audit cells through the deployable predicates (no statements or hidden data read)."""

    @classmethod
    def setUpClass(cls):
        audit = json.loads(AUDIT.read_text(encoding='utf-8'))
        gate = json.loads(GATE.read_text(encoding='utf-8'))
        cls.audit, cls.gate = audit, gate
        cls.dist = audit['class_distribution']['all_distinct_cells']
        near = {row['cell']: row for row in audit['near_miss_rows']}
        b_cells = audit['pool_b_compact_public_failure']['strict_le1024tok_lt3500chars']['cells']
        stalls = {row['cell']: row['stall'] for row in gate['B_pool_rows']}
        chars = {row['cell']: row['statement_chars'] for row in gate['B_pool_rows']}
        chars |= {row['cell']: row['statement_chars'] for row in gate['extra_execution_witness_rows']}
        cls.cells = []   # (class, cell, kwargs)
        for cell in b_cells:
            name = cell['cell']
            code = f'# cell {name}\nprint(0)\n'
            verdict = cell['first_public'].split()[-1]
            stall = (stalls.get(name) or {}).get('kind', 'none')
            evidence = {'verdict': verdict, 'input': '1', 'expected': '1', 'actual': '2', 'stderr_tail': 'Traceback'}
            cls.cells.append(('B', name, dict(
                candidate_code=code, first_reply_tokens=cell['tok1'], first_reply_chars=cell['chars1'], trigger_kind='T2',
                evidence=evidence, stall=stall, statement_text='s' * (int(chars[name]) - 1) + '\n\nSample Input 1\n1\n')))
        extra = {row['cell']: row for row in gate['extra_execution_witness_rows']}
        for name, row in near.items():
            if row['class'] == 'B':
                continue
            code = f'# cell {name}\nprint(0)\n'
            kwargs = dict(candidate_code=code, first_reply_tokens=row['tok1'], first_reply_chars=900,
                          statement_text='s' * (int(chars.get(name, 400)) - 1) + '\n\nSample Input 1\n1\n')
            if name in extra and name.startswith(('abc356_e', 'abc388_f')):
                kwargs |= dict(trigger_kind='T1-V1', evidence=V1_EVIDENCE | {'public_pass_clean': True, 'v1_flagged': True,
                                                                              'v1_outcome': 'timeout'})
            elif name in extra:
                kwargs |= dict(trigger_kind='T1-V2', evidence={
                    'public_pass_clean': True, 'v1_flagged': True, 'second_sample_public_pass': True,
                    'disagreement': {'input': '1', 'first_output': '1', 'second_output': '2', 'both_terminated': True}})
            elif name == 'abc357_d@2108':   # smoke negative control: Tier-2 correct, V2 agrees
                kwargs |= dict(trigger_kind='T1-V2', evidence={
                    'public_pass_clean': True, 'v1_flagged': False, 'second_sample_public_pass': True,
                    'disagreement': {'input': '1', 'first_output': '1', 'second_output': '1', 'both_terminated': True}})
            cls.cells.append((row['class'], name, kwargs))
        counts = {'A': cls.dist['A'], 'B': cls.dist['B'], 'C': cls.dist['C'], 'D': cls.dist['D'], 'E': cls.dist['E']}
        have = {k: sum(1 for c in cls.cells if c[0] == k) for k in counts}
        for n in range(counts['A'] - have['A']):
            cls.cells.append(('A', f'clean-a-{n}', dict(candidate_code=f'# a{n}\nprint({n})\n', first_reply_tokens=300,
                                                        first_reply_chars=800, statement_text='s' * 600)))
        d_sub = audit['pool_d_hopeless_immediate_escalation']['by_sub']
        for n in range(d_sub['truncated']):
            cls.cells.append(('D', f'trunc-{n}', dict(candidate_code='x=1\n', first_reply_tokens=4096, finish_reason='length',
                                                      first_reply_chars=2000, trigger_kind='T2',
                                                      evidence={'verdict': 'WA', 'input': '1', 'expected': '1', 'actual': '2'},
                                                      stall='identical_rewrite', statement_text='s' * 1500)))
        for n in range(d_sub['bloated_tokens']):
            cls.cells.append(('D', f'bloat-{n}', dict(candidate_code='x=1\n', first_reply_tokens=1500 + n,
                                                      first_reply_chars=2000, trigger_kind='T2',
                                                      evidence={'verdict': 'WA', 'input': '1', 'expected': '1', 'actual': '2'},
                                                      stall='identical_rewrite', statement_text='s' * 1500)))
        for name in audit['class_E_no_public_evidence']['cells']:
            cls.cells.append(('E', name, dict(candidate_code='x=1\n', first_reply_tokens=400, first_reply_chars=900,
                                              statement_text='s' * 500)))
        cls.results = {}
        for klass, name, kwargs in cls.cells:
            options = dict(solution_written=True, format_errors=0, finish_reason='stop') | kwargs
            options['candidate_sha256'] = sha256_text(options['candidate_code'])
            cls.results[name] = (klass, ra.evaluate_assist_eligibility(**options), ra.evaluate_assist_eligibility(
                **options, value_gate_enabled=True))

    def test_population_and_class_counts_match_the_audit(self):
        self.assertEqual(len(self.cells), 232)
        self.assertEqual(self.dist, {'A': 83, 'B': 15, 'C': 9, 'D': 124, 'E': 1})
        for klass, count in self.dist.items():
            self.assertEqual(sum(1 for c in self.cells if c[0] == klass), count, klass)
        for klass, name, kwargs in self.cells:
            if klass == 'D':
                status = None
            elif klass == 'B':
                status = 'fail'
            elif klass == 'E':
                status = None
            else:
                status = 'pass'
            got = ra.first_reply_class(tokens=kwargs['first_reply_tokens'], chars=kwargs.get('first_reply_chars'),
                                       finish_reason=kwargs.get('finish_reason', 'stop'), public_status=status)
            self.assertEqual(got, klass, name)

    def test_class_d_makes_zero_false_triggers_and_124_immediate_escalations(self):
        d = [(name, off) for name, (klass, off, _) in self.results.items() if klass == 'D']
        self.assertEqual(len(d), 124)
        for name, result in d:
            self.assertFalse(result.eligible, name)
            self.assertEqual((result.skip_reason, result.trigger_kind), ('class_D', 'none'), name)
            self.assertFalse(any(result.predicates[k] for k in ('T1V1', 'T1V2', 'T2')), name)

    def test_t2_observable_failures_and_stall_pool(self):
        b = [(name, off) for name, (klass, off, _) in self.results.items() if klass == 'B']
        self.assertEqual(len(b), 15)
        stalled = {row['cell'] for row in self.gate['B_pool_rows'] if row['stall']}
        fired = {name for name, result in b if result.predicates['T2']}
        self.assertEqual(fired, stalled)
        self.assertEqual((len(fired), len(b) - len(fired)), (12, 3))
        for name, result in b:
            self.assertTrue(result.predicates['E0'], name)
            options = dict(solution_written=True, format_errors=0, finish_reason='stop') | next(
                k for c, n, k in self.cells if n == name) | {'stall': 'identical_rewrite'}
            options['candidate_sha256'] = sha256_text(options['candidate_code'])
            with_stall = ra.evaluate_assist_eligibility(**options)
            self.assertTrue(with_stall.predicates['T2'], name)        # all 15 are T2-observable with a stall signal

    def test_exactly_one_v1_cell_and_agreement_never_fires(self):
        v1 = [name for name, (klass, off, _) in self.results.items() if off.predicates['T1V1'] and klass == 'A']
        self.assertEqual(v1, ['abc356_e@2109'])
        self.assertFalse(self.results['abc357_d@2108'][1].predicates['T1V2'])
        self.assertEqual(self.results['abc357_d@2108'][1].skip_reason, 'no_trigger')
        self.assertTrue(self.results['abc398_g@2109'][1].predicates['T1V2'])
        self.assertTrue(self.results['abc388_f@2108'][1].predicates['T1V1'])

    def test_only_trigger_pools_are_eligible_and_clean_cells_are_not(self):
        eligible = {name for name, (klass, off, _) in self.results.items() if off.eligible}
        stalled = {row['cell'] for row in self.gate['B_pool_rows'] if row['stall']}
        expected = stalled | {'abc356_e@2109', 'abc388_f@2108', 'abc398_g@2109', 'abc398_g@2110'}
        self.assertEqual(eligible, expected)
        for name, (klass, off, _) in self.results.items():
            if klass in ('A', 'E') and name != 'abc356_e@2109':
                self.assertFalse(off.eligible, name)
            self.assertTrue(off.predicates['E0'] or klass == 'D', name)

    def test_value_gate_reproduces_the_gate_analysis_pool(self):
        long_cells = set(self.gate['gate_scenarios']['chars>=950_only']['cells'])
        logged = {name for name, (klass, off, _) in self.results.items() if off.predicates['value_gate'] and klass in ('B', 'C', 'A')
                  and name in {r['cell'] for r in self.gate['B_pool_rows'] + self.gate['extra_execution_witness_rows']}}
        self.assertEqual(logged, long_cells)
        gate_on = {name for name, (klass, off, on) in self.results.items() if on.eligible}
        gate_off = {name for name, (klass, off, on) in self.results.items() if off.eligible}
        self.assertEqual(gate_on, long_cells & gate_off)
        self.assertEqual(len(gate_on), 6)
        for name, (klass, off, on) in self.results.items():
            self.assertEqual(off.predicates['value_gate'], on.predicates['value_gate'])        # logged even when off
            self.assertEqual(off.would_skip_by_gate, on.would_skip_by_gate)
        skipped = {name for name, (klass, off, on) in self.results.items() if on.skip_reason == 'value_gate'}
        self.assertEqual(skipped, gate_off - gate_on)


FROZEN_H1_SHAS = {
    'H-R': 'a2e1c666549f76db924bd11532bdae4267f15b9ede84c27ba2a894b1795b25cc',
    'H-P': '23411ad1c4e8d2348073b59d7f374ce7f5279b46db67b8b5618aad0300851768',
    'B-live': '5dc7a0bfba9c1fd85a7e00e42221c2857b122838a88dfc8ddb7dd305cfc8e9f0',
    'local-probe': '7768abcf967eca95d2a8a737f81db45faade75324b52f7a509965a26c6d0911b',
    'H-R-Strict': 'f7fc742668adbd52aed8578f54ff0b6811afec64cc97b87c5336e99ab82c272f',
    'H-R30': 'df2ef6d302308b338097b02987d0f90e2cb7df7438ec4c4349f89831a9eec68d',
    'H-R-Clean30': '2438e710d93dfbbc4b7c5d010da171149de91f854763b33da858262e4b4b724b',
    'H-P-Skip': '12906694590aa1c71ae51421be1097c7844b81c2dee49cc9dca48a25d64e7081',
}
FROZEN_H2_BASE_SHAS = {
    'H-P-Stress': 'bd920e6751755acbcd794338279c3dba155c4b3a5f74c702702f204f2c257826',
    'H-P-Verify': '02fb4e9af68c754d5f5d4136ec68bfd524b5b009d8cb2cd1cc7656ece1489b5d',
    'H-P-AST': 'c091c07fa3c959685d4bbbaf4c5b91229553acf1e8790bff5ba1a1a13fcc1d05',
    'H-P-EA': 'ccb77bab7159f7ea4f2219d2cf3d47217d8195892b62275b5a896654228d43c0',
    'H-P-Stress-EA': '896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d',
    'H-P-Verify-EA': 'fd68696697b5185e8496e3b7b55f37240379b8c473d0b95f0aad6f96881ef273',
}

STMT_ARRAY_SHORT = (
    '# Short Array Task\n'
    'Problem Statement\nGiven N integers, output their sum.\n\n'
    'Constraints\n- 1 \\leq N \\leq 2 \\times 10^5\n- 1 \\leq A_i \\leq 10^6\n- All input values are integers.\n\n'
    'Input\nThe input is given from Standard Input in the following format:\nN\nA_1 A_2 \\ldots A_N\n\n'
    'Output\nPrint the answer.\n\n'
    'Sample Input 1\n3\n1 2 3\n\nSample Output 1\n6\n'
)
CODE_NESTED_SLOW = 'n=int(input())\na=list(map(int,input().split()))\ns=0\nfor i in range(n):\n for j in range(n): s+=a[i]\nprint(s)'
CODE_FAST = 'n=int(input())\na=list(map(int,input().split()))\nprint(sum(a))'


class WitnessMockJudge(MockJudge):
    def run(self, task_id, source, timeout=None):
        res = super().run(task_id, source, timeout=timeout)
        if res['status'] != 'pass':
            res['first_failure'] = {'name': '01', 'verdict': 'WA', 'input': '3\n1 2 3',
                                    'expected': '6', 'actual': '0', 'stderr_tail': ''}
            res['report'] = ('PUBLIC TESTS: 0/2 passed\nFirst failure: case 01: WA (wrong answer)\n'
                             '--- input ---\n3\n1 2 3\n--- expected ---\n6\n--- actual ---\n0')
        return res


class H2PolicyInvariance(unittest.TestCase):
    def test_frozen_h1_and_h2_base_hashes_are_unchanged_and_new_policies_registered(self):
        self.assertEqual(len(policies.POLICY_DEFINITIONS), 8)
        for name, expected in FROZEN_H1_SHAS.items():
            with self.subTest(h1=name):
                self.assertEqual(policies.policy_sha256(name), expected)
        for name, expected in FROZEN_H2_BASE_SHAS.items():
            with self.subTest(h2=name):
                self.assertEqual(policies.policy_sha256(name), expected)
        har_modes = ('H-AR-Verify', 'H-AR-Verify-Gated')
        har_shas = {m: policies.policy_sha256(m) for m in har_modes}
        self.assertEqual(len(set(har_shas.values())), 2)
        self.assertTrue(set(har_shas.values()).isdisjoint(set(FROZEN_H1_SHAS.values()) | set(FROZEN_H2_BASE_SHAS.values())))
        for m in (*FROZEN_H2_BASE_SHAS, *har_modes):
            self.assertIn(m, policies.MODES)
            self.assertIn(m, policies.H2_POLICY_DEFINITIONS)
        self.assertEqual(policies.stage1_turn1_num_predict('H-P'), None)
        self.assertEqual(policies.stage1_turn1_num_predict('H-P-EA'), 513)
        self.assertEqual(policies.stage1_turn1_num_predict('H-P-Stress-EA'), 513)
        self.assertEqual(policies.stage1_turn1_num_predict('H-P-Verify-EA'), 1025)
        self.assertEqual(policies.stage1_turn1_num_predict('H-AR-Verify'), 1025)
        self.assertTrue(policies.is_har_mode('H-AR-Verify') and policies.is_har_mode('H-AR-Verify-Gated'))
        self.assertFalse(policies.is_har_mode('H-P-Verify-EA'))
        self.assertFalse(policies.har_value_gate_enabled('H-AR-Verify'))
        self.assertTrue(policies.har_value_gate_enabled('H-AR-Verify-Gated'))
        self.assertEqual(policies.har_g3_mode('H-AR-Verify'), 'assisted_diff')
        self.assertEqual(policies.har_g3_mode('H-AR-Verify-Gated'), 'assisted_diff')
        self.assertIsNone(policies.har_g3_mode('H-P-Verify-EA'))


class RunnerEAHARIntegration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.study = self.root / 'h2-study'
        self.source = self.root / 'old-study'
        self.allowlist, self.reservation = self.root / 'allowlist.json', self.root / 'reservation.json'
        self._stage_statement(STMT_ARRAY_SHORT)
        self._patch(patch.dict(os.environ, {'CSC2108_STUDY_ROOT': str(self.study),
                                            'LITELLM_LOCAL_MODEL_COST_MAP': 'True'}))
        self._patch(patch.object(ledger_h, '_live_transport', side_effect=AssertionError('live API forbidden')))
        self.ledger = ledger_h.H1Ledger(self.study)
        self.ledger.initialize(max_requests=40, max_conservative_usd=3.0)

        self._patch(patch.object(sys, 'path', [str(REPO / 'local_eval_v2'), *sys.path]))
        runtime = importlib.import_module('runtime')
        MemoryEnvironment.instances = []
        fake_runtime = SimpleNamespace(**(vars(runtime) | {'Environment': MemoryEnvironment}))
        log = self.root / 'ollama.log'
        log.touch()

        def runtime_path(value):
            return log if value == 'E:/CSC2108Local/logs/ollama-project.stderr.log' else Path(value)

        fake_v3 = SimpleNamespace(**(vars(runtime.v3) | {'isolation_preflight': lambda *_: {'image_id': 'fake'},
                                                         'docker': lambda *a, **k: ''}))
        base = backend.bound_run(runtime.run, runtime.Agent, MemoryEnvironment, {
            'Path': runtime_path, 'v3': fake_v3, 'on_e': Path, 'exclusive_gpu': lambda: None,
            'api': lambda *args: {}, 'subprocess': SimpleNamespace(run=lambda *args, **kw: SimpleNamespace(stdout=''))})
        self.public, self.hidden = WitnessMockJudge('public'), WitnessMockJudge('hidden')
        self._patch(patch.object(runner_h, '_open_runtime', return_value=(None, fake_runtime, base, 'mock', {})))
        self._patch(patch.object(runner_h, '_judge',
                                 side_effect=lambda staged, suite, task: getattr(self, suite)))
        self._patch(patch('local_agent.platform_support.model_lock', return_value=contextlib.nullcontext()))

    def _stage_statement(self, statement_text, task_id=TASK):
        staged_dir = self.study / 'staged' / task_id
        if staged_dir.exists():
            shutil.rmtree(staged_dir)
        bundle = self.source / 'bundles' / task_id
        judge = self.source / 'judge/tasks' / task_id
        public, hidden = judge / 'tests/public', self.source / 'judge/hidden' / task_id
        write_json(bundle / 'task.json', {'task_id': task_id, 'version': '1', 'statement': statement_text,
                                          'submission_path': 'solution.py'})
        write_json(bundle / 'public_tests.json', [])
        (bundle / 'check.py').write_text('# public stub\n', encoding='utf-8')
        write_json(judge / 'task.json', {'task_id': task_id, 'time_limit_s': 6.0})
        for suite in (public, hidden):
            suite.mkdir(parents=True, exist_ok=True)
            (suite / '01.in').write_bytes(b'0\n')
            (suite / '01.out').write_bytes(b'0\n')
        artifacts = {name: {'exists': True, 'path': str(path)} for name, path in
                     (('bundle', bundle), ('judge_task', judge), ('public_suite', public), ('hidden_suite', hidden))}
        entries = [{'task_id': task_id, 'prepared_artifacts': {'old-study': artifacts}}, {'task_id': RESERVED}]
        write_json(self.allowlist, {'tasks': entries})
        write_json(self.reservation, {'reserved_task_ids': [RESERVED]})
        self.firewall = Firewall(self.allowlist, self.reservation)

    def _patch(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_h_p_ea_passes_num_predict_513_turn1_only_accept_and_early_abort(self):
        # 1. Clean <=512 accept: num_predict=513 on Turn 1 only, 4096 on Turn 2-3, accepted identically.
        local_ok = LocalScript((f'WRITE:{CODE_FAST}', 250, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'))
        rec_ok = runner_h.run_task(TASK, 'H-P-EA', batch='ea_ok', study=self.study, firewall=self.firewall,
                                   local_transport=local_ok, frontier_transport=FrontierScript())
        self.assertEqual(rec_ok['accepted_stage'], 'local')
        self.assertEqual(rec_ok['local']['stage1_turn1_num_predict'], 513)
        self.assertFalse(rec_ok['local']['early_aborted'])
        self.assertEqual(local_ok.calls[0][0]['options']['num_predict'], 513)
        self.assertEqual(local_ok.calls[1][0]['options']['num_predict'], 4096)
        self.assertEqual(local_ok.calls[2][0]['options']['num_predict'], 4096)
        self.assertEqual(rec_ok['accounting']['standard_usd'], 0.0)

        # 2. Early abort at 513 tokens: cuts cleanly after Turn 1, escalates to B-Guard.
        local_cut = LocalScript((f'WRITE:{CODE_FAST}', 513, 'length'))
        frontier = FrontierScript('WRITE:good', CHECK)
        rec_cut = runner_h.run_task(TASK, 'H-P-EA', batch='ea_cut', study=self.study, firewall=self.firewall,
                                    local_transport=local_cut, frontier_transport=frontier)
        self.assertEqual(rec_cut['accepted_stage'], 'frontier')
        self.assertEqual(rec_cut['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(rec_cut['local']['stage1_turn1_num_predict'], 513)
        self.assertTrue(rec_cut['local']['early_aborted'])
        self.assertEqual(rec_cut['local']['decision']['reason'], 'first_completion_tokens')
        self.assertEqual(len(local_cut.calls), 1)
        self.assertEqual(local_cut.calls[0][0]['options']['num_predict'], 513)

        # 3. H-P-Verify-EA passes num_predict=1025 on Turn 1 only.
        local_v = LocalScript((f'WRITE:{CODE_FAST}', 400, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'))
        rec_v = runner_h.run_task(TASK, 'H-P-Verify-EA', batch='vea_ok', study=self.study, firewall=self.firewall,
                                  local_transport=local_v, frontier_transport=FrontierScript())
        self.assertEqual(rec_v['accepted_stage'], 'local')
        self.assertEqual(local_v.calls[0][0]['options']['num_predict'], 1025)
        self.assertEqual(local_v.calls[1][0]['options']['num_predict'], 4096)

    def test_h_ar_verify_t1_v1_assist_and_g1_g4_accept(self):
        # Stage 1: clean Tier-1 nested-loop pass -> V1 times out -> T1-V1 triggers H-AR -> ASSIST ->
        # local repair writes fast code -> G1 pass -> G2 V1 pass -> G3 V2 diff agrees -> local accept!
        local = LocalScript(
            (f'WRITE:{CODE_NESTED_SLOW}', 350, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 200, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 210, 'stop'), (CHECK, 30, 'stop'),
        )
        assist = ScriptedTransport(GOOD)
        frontier = FrontierScript()
        sandbox_calls = iter([
            {'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 2.21,
             'runs': [{'name': 'stress_dense', 'status': 'timeout', 'exec_seconds': 2.01}], 'error': None},
            {'ok': True, 'status': 'passed', 'exec_seconds': 0.05, 'max_case_exec_seconds': 0.03,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.25,
             'runs': [{'name': 'stress_dense', 'status': 'ok', 'exec_seconds': 0.03}], 'error': None},
            {'ok': True, 'status': 'passed', 'exec_seconds': 0.12, 'max_case_exec_seconds': 0.02,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.32,
             'diff_matches': 8, 'diff_total': 8, 'runs': [], 'error': None},
        ])
        with patch.object(vl, 'run_sandbox_batch', side_effect=lambda *a, **k: next(sandbox_calls)):
            rec = runner_h.run_task(TASK, 'H-AR-Verify', batch='har_ok', study=self.study, firewall=self.firewall,
                                    local_transport=local, frontier_transport=frontier, assist_transport=assist)
        self.assertEqual(rec['accepted_stage'], 'local')
        self.assertEqual(len(assist.calls), 1)
        self.assertEqual(frontier.calls, [])
        har = rec['har']
        self.assertEqual(har['trigger']['kind'], 'T1-V1')
        self.assertEqual(har['assist']['decision'], 'ASSIST')
        self.assertTrue(har['delivery']['delivered'])
        self.assertTrue(har['local']['public_exact_pass'])
        self.assertEqual(har['verification']['v1']['outcome'], 'ok')
        self.assertEqual(har['verification']['v2']['outcome'], 'agree')
        self.assertEqual(har['outcome'], {'local_accept': True, 'escalated': False, 'reason': 'G1-G4'})
        self.assertEqual(har['totals']['requests'], 1)
        out_dir = runner_h.cell_path(self.study, 'har_ok', 'H-AR-Verify', TASK, 2108)
        self.assertTrue((out_dir / 'har_accounting.json').is_file())
        self.assertTrue((out_dir / rec['work_dir'] / 'attempt.json').is_file())
        self.assertEqual(self.ledger.summary()['requests'], 1)

    def test_h_ar_verify_t2_stall_escalate_and_unusable_fallbacks(self):
        # 1. T2 identical_rewrite stall -> assist returns ESCALATE -> charged + B-Guard fallback
        local_esc = LocalScript(('WRITE:bad', 340, 'stop'), (CHECK, 30, 'stop'), ('WRITE:bad', 340, 'stop'))
        assist_esc = ScriptedTransport(ESCALATE)
        frontier_esc = FrontierScript('WRITE:good', CHECK)
        rec = runner_h.run_task(TASK, 'H-AR-Verify', batch='har_esc', study=self.study, firewall=self.firewall,
                                local_transport=local_esc, frontier_transport=frontier_esc, assist_transport=assist_esc)
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(rec['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(rec['har']['trigger']['kind'], 'T2')
        self.assertEqual(rec['har']['trigger']['stall'], 'identical_rewrite')
        self.assertEqual(rec['har']['assist']['decision'], 'ESCALATE')
        self.assertTrue(rec['har']['assist']['called'])
        self.assertEqual(rec['har']['fallback']['requests'], 2)
        self.assertEqual(rec['har']['totals']['requests'], 3)
        self.assertEqual(self.ledger.summary()['requests'], 3)

        # 2. T2 stall -> assist returns UNUSABLE code dump -> charged + B-Guard fallback
        local_bad = LocalScript(('WRITE:bad', 340, 'stop'), (CHECK, 30, 'stop'), ('WRITE:bad', 340, 'stop'))
        assist_bad = ScriptedTransport('```python\nprint(1)\n```')
        frontier_bad = FrontierScript('WRITE:good', CHECK)
        rec2 = runner_h.run_task(TASK, 'H-AR-Verify', batch='har_unusable', study=self.study, firewall=self.firewall,
                                 seed=2109, local_transport=local_bad, frontier_transport=frontier_bad,
                                 assist_transport=assist_bad)
        self.assertEqual(rec2['accepted_stage'], 'frontier')
        self.assertEqual(rec2['har']['assist']['decision'], 'UNUSABLE')
        self.assertIn('fence', rec2['har']['assist']['violations'])
        self.assertEqual(rec2['har']['totals']['requests'], 3)

    def test_h_ar_verify_g3_disagree_fallback(self):
        local = LocalScript(
            (f'WRITE:{CODE_NESTED_SLOW}', 350, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 200, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 210, 'stop'), (CHECK, 30, 'stop'),
        )
        assist = ScriptedTransport(GOOD)
        frontier = FrontierScript('WRITE:good', CHECK)
        sandbox_calls = iter([
            {'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 2.21,
             'runs': [{'name': 'stress_dense', 'status': 'timeout', 'exec_seconds': 2.01}], 'error': None},
            {'ok': True, 'status': 'passed', 'exec_seconds': 0.05, 'max_case_exec_seconds': 0.03,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.25,
             'runs': [{'name': 'stress_dense', 'status': 'ok', 'exec_seconds': 0.03}], 'error': None},
            {'ok': False, 'status': 'mismatch', 'exec_seconds': 0.10, 'max_case_exec_seconds': 0.02,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.30,
             'diff_matches': 2, 'diff_total': 8, 'runs': [], 'error': None},
        ])
        with patch.object(vl, 'run_sandbox_batch', side_effect=lambda *a, **k: next(sandbox_calls)):
            rec = runner_h.run_task(TASK, 'H-AR-Verify', batch='har_g3', study=self.study, firewall=self.firewall,
                                    seed=2110, local_transport=local, frontier_transport=frontier, assist_transport=assist)
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(rec['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(rec['har']['verification']['v2']['outcome'], 'disagree')
        self.assertEqual(rec['har']['outcome']['reason'], 'G3_failed:diff_mismatch')
        self.assertEqual(rec['har']['totals']['requests'], 3)

    def test_h_ar_verify_gated_skips_short_statement_with_zero_assist_api(self):
        local = LocalScript(('WRITE:bad', 340, 'stop'), (CHECK, 30, 'stop'), ('WRITE:bad', 340, 'stop'))
        assist = ScriptedTransport(GOOD)
        frontier = FrontierScript('WRITE:good', CHECK)
        rec = runner_h.run_task(TASK, 'H-AR-Verify-Gated', batch='har_gate', study=self.study, firewall=self.firewall,
                                local_transport=local, frontier_transport=frontier, assist_transport=assist)
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(assist.calls, [])
        self.assertFalse(rec['har']['assist']['called'])
        self.assertEqual(rec['har']['outcome']['reason'], 'skip:value_gate')
        self.assertTrue(rec['har']['trigger']['predicates']['gate_enabled'])
        self.assertFalse(rec['har']['trigger']['predicates']['value_gate'])

    def test_h_ar_verify_negative_controls_issue_zero_assist_calls(self):
        # 1. Clean Tier-2 correct pass where V2 agrees -> local accept, 0 assist calls, 0 frontier calls
        local_clean = LocalScript(
            (f'WRITE:{CODE_FAST}', 600, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 400, 'stop'), (CHECK, 30, 'stop'),
        )
        assist_neg = ScriptedTransport(GOOD)
        diff_ok = lambda *a, **k: {
            'ok': True, 'status': 'passed', 'exec_seconds': 0.10, 'max_case_exec_seconds': 0.02,
            'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.30,
            'diff_matches': 8, 'diff_total': 8, 'runs': [], 'error': None,
        }
        with patch.object(vl, 'run_sandbox_batch', side_effect=diff_ok):
            rec_clean = runner_h.run_task(TASK, 'H-AR-Verify', batch='neg_clean', study=self.study,
                                          firewall=self.firewall, local_transport=local_clean,
                                          frontier_transport=FrontierScript(), assist_transport=assist_neg)
        self.assertEqual(rec_clean['accepted_stage'], 'local')
        self.assertEqual(assist_neg.calls, [])
        self.assertFalse(rec_clean['har']['assist']['called'])
        self.assertEqual(self.ledger.summary()['requests'], 0)

        # 2. Class D truncation at 1025 tokens -> immediate escalation, 0 assist calls
        local_d = LocalScript((f'WRITE:{CODE_FAST}', 1025, 'length'))
        frontier_d = FrontierScript('WRITE:good', CHECK)
        rec_d = runner_h.run_task(TASK, 'H-AR-Verify', batch='neg_d', study=self.study, firewall=self.firewall,
                                  seed=2111, local_transport=local_d, frontier_transport=frontier_d,
                                  assist_transport=assist_neg)
        self.assertEqual(rec_d['accepted_stage'], 'frontier')
        self.assertTrue(rec_d['local']['early_aborted'])
        self.assertEqual(assist_neg.calls, [])
        self.assertFalse(rec_d['har']['assist']['called'])
        self.assertEqual(rec_d['har']['outcome']['reason'], 'skip:class_D')

    def test_h_ar_g3_assisted_diff_accepts_with_witness_and_delivers_hint_to_seed2(self):
        # 8 deterministic boundary inputs + 1 validated frontier witness = 9 inputs.
        local = LocalScript(
            (f'WRITE:{CODE_NESTED_SLOW}', 350, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 1100, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 1150, 'stop'), (CHECK, 30, 'stop'),
        )
        assist = ScriptedTransport(reply(witness='3\\n1 2 3'))
        frontier = FrontierScript()
        seen_inputs = []
        responses = iter([
            {'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 2.21,
             'runs': [{'name': 'stress_dense', 'status': 'timeout', 'exec_seconds': 2.01}], 'error': None},
            {'ok': True, 'status': 'passed', 'exec_seconds': 0.06, 'max_case_exec_seconds': 0.03,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.26,
             'runs': [{'name': 'stress_dense', 'status': 'ok', 'exec_seconds': 0.03},
                      {'name': 'har_witness', 'status': 'ok', 'exec_seconds': 0.01}], 'error': None},
            {'ok': True, 'status': 'passed', 'exec_seconds': 0.14, 'max_case_exec_seconds': 0.02,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.34,
             'diff_matches': 9, 'diff_total': 9, 'runs': [], 'error': None},
        ])

        def fake_sandbox(candidates, inputs, **kw):
            seen_inputs.append([name for name, _ in inputs])
            return next(responses)

        with patch.object(vl, 'run_sandbox_batch', side_effect=fake_sandbox):
            rec = runner_h.run_task(TASK, 'H-AR-Verify', batch='har_g3_assisted_ok', study=self.study,
                                    firewall=self.firewall, seed=2112, local_transport=local,
                                    frontier_transport=frontier, assist_transport=assist,
                                    har_g3_mode='assisted_diff')
        self.assertEqual(rec['accepted_stage'], 'local')
        self.assertEqual(frontier.calls, [])
        self.assertEqual(rec['har']['outcome'], {'local_accept': True, 'escalated': False, 'reason': 'G1-G4'})
        self.assertEqual(rec['har']['verification']['v2']['inputs'], 9)
        self.assertEqual(rec['har']['verification']['v2']['outcome'], 'agree')
        # Witness validated and ran in BOTH G2 (timing) and G3 (diff)
        self.assertIn('har_witness', seen_inputs[1])
        self.assertEqual(len(seen_inputs[2]), 9)
        self.assertIn('har_witness', seen_inputs[2])
        # Assisted Attempt 2 (call index 6) received the validated reasoning hint in its fresh prompt & distinct seed
        a2_payload = local.calls[6][0]
        self.assertEqual(a2_payload['options']['seed'], 2112 + 20011)
        a2_user = json.dumps(a2_payload['messages'])
        self.assertIn('A reviewer analysed your last program', a2_user)
        self.assertIn('Witness input: 3\\\\n1 2 3', a2_user)

    def test_h_ar_g3_assisted_diff_1_of_8_disagreement_escalates(self):
        local = LocalScript(
            (f'WRITE:{CODE_NESTED_SLOW}', 350, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 220, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 230, 'stop'), (CHECK, 30, 'stop'),
        )
        assist = ScriptedTransport(GOOD)
        frontier = FrontierScript('WRITE:good', CHECK)
        sandbox_calls = iter([
            {'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 2.21,
             'runs': [{'name': 'stress_dense', 'status': 'timeout', 'exec_seconds': 2.01}], 'error': None},
            {'ok': True, 'status': 'passed', 'exec_seconds': 0.05, 'max_case_exec_seconds': 0.03,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.25,
             'runs': [{'name': 'stress_dense', 'status': 'ok', 'exec_seconds': 0.03}], 'error': None},
            {'ok': False, 'status': 'mismatch', 'exec_seconds': 0.11, 'max_case_exec_seconds': 0.02,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.31,
             'diff_matches': 7, 'diff_total': 8, 'runs': [], 'error': None},
        ])
        with patch.object(vl, 'run_sandbox_batch', side_effect=lambda *a, **k: next(sandbox_calls)):
            rec = runner_h.run_task(TASK, 'H-AR-Verify', batch='har_g3_assisted_disagree', study=self.study,
                                    firewall=self.firewall, seed=2113, local_transport=local,
                                    frontier_transport=frontier, assist_transport=assist,
                                    har_g3_mode='assisted_diff')
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(rec['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(rec['har']['verification']['v2']['outcome'], 'disagree')
        self.assertEqual(rec['har']['outcome']['reason'], 'G3_failed:diff_mismatch')
        self.assertEqual(rec['har']['totals']['requests'], 3)

    def test_h_ar_g3_attempt2_timeout_reports_attempt2_timeout_not_missing_tokens(self):
        # Simulate Attempt 2 timing out on Turn 1 before producing completion tokens
        base_local = LocalScript(
            (f'WRITE:{CODE_NESTED_SLOW}', 350, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
            (f'WRITE:{CODE_FAST}', 200, 'stop'), (CHECK, 30, 'stop'), (SUBMIT, 20, 'stop'),
        )

        def timeout_on_a2(payload, timeout, remaining):
            if len(base_local.calls) >= 6:
                raise TimeoutError('simulated attempt2 turn-1 timeout')
            return base_local(payload, timeout, remaining)

        assist = ScriptedTransport(GOOD)
        frontier = FrontierScript('WRITE:good', CHECK)
        sandbox_calls = iter([
            {'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 2.21,
             'runs': [{'name': 'stress_dense', 'status': 'timeout', 'exec_seconds': 2.01}], 'error': None},
            {'ok': True, 'status': 'passed', 'exec_seconds': 0.05, 'max_case_exec_seconds': 0.03,
             'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.25,
             'runs': [{'name': 'stress_dense', 'status': 'ok', 'exec_seconds': 0.03}], 'error': None},
        ])
        with patch.object(vl, 'run_sandbox_batch', side_effect=lambda *a, **k: next(sandbox_calls)):
            rec = runner_h.run_task(TASK, 'H-AR-Verify', batch='har_g3_timeout', study=self.study,
                                    firewall=self.firewall, seed=2114, local_transport=timeout_on_a2,
                                    frontier_transport=frontier, assist_transport=assist,
                                    har_g3_mode='unassisted_diff')
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(rec['har']['outcome']['reason'], 'G3_failed:attempt2_rejected:attempt2_timeout')
        self.assertNotIn('missing_first_completion_tokens', rec['har']['outcome']['reason'])
        # Also test _attempt2_reject_reason directly for non-timeout missing tokens
        self.assertEqual(runner_h._attempt2_reject_reason({'exit_status': 'Escalated', 'turns': []}, 'missing_first_completion_tokens'),
                         'attempt2_no_completion')
        self.assertEqual(runner_h._attempt2_reject_reason({'exit_status': 'Deadline', 'turns': [{'canceled': True}]}, 'missing_first_completion_tokens'),
                         'attempt2_timeout')


if __name__ == '__main__':
    unittest.main()
