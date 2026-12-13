"""Unit and runner-integration tests for H2 local executable verification (V1, V2, and AST ablation)."""
import contextlib
import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from guided_agent import backend
from guided_agent.common import REPO, read_json, sha256_bytes, write_json

from . import ledger_h, policies, runner_h, verify_local as vl
from .firewall import Firewall
from .test_h import CHECK, FrontierScript, LocalScript, MemoryEnvironment, MockJudge, RESERVED, SUBMIT, TASK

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

STMT_ABC388_B = """Problem Statement
There are N snakes. For k = 1..D find the heaviest snake.

Constraints
- 1 \\leq N, D \\leq 100
- 1 \\leq T_i, L_i \\leq 100
- All input values are integers.

Input
The input is given from Standard Input in the following format:
N D
T_1 L_1
T_2 L_2
\\vdots
T_N L_N

Output
Print D lines.

Sample Input 1
4 3
3 3
5 1
2 4
1 10

Sample Output 1
10400
10400
10400
"""

STMT_N_ARRAY = """Problem Statement
Compute the sum over pairs of A.

Constraints
- 2 \\leq N \\leq 2 \\times 10^5
- 1 \\leq A_i \\leq 10^6
- All input values are integers.

Input
The input is given from Standard Input in the following format:
N
A_1 A_2 \\dots A_N

Output
Print the answer.

Sample Input 1
3
3 1 4

Sample Output 1
8
"""

STMT_SINGLE_INT = """Problem Statement
Given an integer N, compute V_N mod 998244353.

Constraints
- 1 \\leq N \\leq 10^{18}
- N is an integer.

Input
The input is given from Standard Input in the following format:
N

Output
Print the answer.

Sample Input 1
5

Sample Output 1
55555
"""

STMT_TWO_ARRAYS = """Problem Statement
Move items between N boxes.

Constraints
- 1 \\leq N \\leq 10^{5}
- 1 \\leq A_i \\leq N (1 \\leq i \\leq N)
- 1 \\leq W_i \\leq 10^{4} (1 \\leq i \\leq N)
- All input values are integers.

Input
The input is given from Standard Input in the following format:
N
A_1 A_2 \\dots A_N
W_1 W_2 \\dots W_N

Output
Print the minimum cost.

Sample Input 1
4
2 2 3 3
33 40 2 12

Sample Output 1
35
"""

STMT_DISTINCT_PAIRS = """Problem Statement
Count safe squares on an N by N board with M knights.

Constraints
- 1 \\leq N \\leq 10^9
- 1 \\leq M \\leq 2 \\times 10^5
- 1 \\leq a_k \\leq N, 1 \\leq b_k \\leq N (1 \\leq k \\leq M)
- (a_k, b_k) \\neq (a_l, b_l) (1 \\leq k < l \\leq M)
- All input values are integers.

Input
The input is given from Standard Input in the following format:
N M
a_1 b_1
a_2 b_2
\\vdots
a_M b_M

Output
Print the answer.

Sample Input 1
8 2
1 1
2 2

Sample Output 1
58
"""

STMT_DISJOINT_INTERVALS = """Problem Statement
Determine if you can reach square N avoiding M disjoint intervals.

Constraints
- 2 \\leq N \\leq 10^{12}
- 0 \\leq M \\leq 2 \\times 10^4
- 1 \\leq A \\leq B \\leq 20
- 1 < L_i \\leq R_i < N (1 \\leq i \\leq M)
- R_i < L_{i+1} (1 \\leq i \\leq M - 1)
- All input values are integers.

Input
The input is given from Standard Input in the following format:
N M A B
L_1 R_1
L_2 R_2
\\vdots
L_M R_M

Output
Print Yes or No.

Sample Input 1
10 2 2 3
3 4
7 7

Sample Output 1
Yes
"""

STMT_GRID = """Problem Statement
Check a grid of characters.

Constraints
- 1 \\leq H, W \\leq 100
- S_{i,j} is # or .
- All input values are integers.

Input
The input is given from Standard Input in the following format:
H W
S_{1,1}S_{1,2}\\dots S_{1,W}
\\vdots
S_{H,1}S_{H,2}\\dots S_{H,W}

Output
Print Yes or No.

Sample Input 1
2 3
#.#
...

Sample Output 1
Yes
"""

STMT_MULTI_TESTCASE = """Problem Statement
Solve T independent test cases.

Constraints
- 1 \\leq T \\leq 10^4
- 1 \\leq N \\leq 2 \\times 10^5
- 1 \\leq A_i \\leq 10^9
- The sum of N over all test cases is at most 2 \\times 10^5.
- All input values are integers.

Input
The input is given from Standard Input in the following format:
T
case_1
case_2
\\vdots
case_T

Each test case is given in the following format:
N
A_1 A_2 \\dots A_N

Output
Print T lines.

Sample Input 1
2
3
1 2 3
2
4 5

Sample Output 1
6
9
"""

STMT_GRAPH = """Problem Statement
Count edges to remove to make a forest.

Constraints
- 1 \\leq N \\leq 2 \\times 10^5
- 0 \\leq M \\leq \\min \\left( \\frac{N(N-1)}{2}, 2 \\times 10^5 \\right)
- 1 \\leq u_i < v_i \\leq N
- The given graph is simple.
- All input values are integers.

Input
The input is given from Standard Input in the following format:
N M
u_1 v_1
u_2 v_2
\\vdots
u_M v_M

Output
Print the answer.

Sample Input 1
4 3
1 2
2 3
1 3

Sample Output 1
1
"""

STMT_MULTI_ANSWER = STMT_N_ARRAY.replace('Print the answer.', 'If there are multiple solutions, print any of them.')
STMT_FLOAT = STMT_SINGLE_INT.replace('Print the answer.', 'Your answer will be accepted if the relative error is at most 10^{-6}.')
STMT_INTERACTIVE = STMT_SINGLE_INT.replace('Print the answer.', 'This is an interactive task. Flush stdout after each query.')
STMT_UNSUPPORTED_PROSE = STMT_N_ARRAY.replace(
    '- All input values are integers.',
    '- The array A forms a valid Dyck parenthesis encoding of a balanced tree.\n- All input values are integers.',
)

CODE_LINEAR = "n = int(input())\nprint(n * 2)\n"
CODE_NESTED = "n = int(input())\nfor i in range(n):\n    for j in range(n):\n        pass\nprint(n)\n"
CODE_SINGLE_LARGE_LOOP = "n = int(input())\ns = 0\nfor i in range(1, n + 1):\n    s += i\nprint(s)\n"
CODE_POP_IN_LOOP = "n = int(input())\na = list(range(n))\nfor i in range(n):\n    a.pop(0)\nprint(0)\n"
CODE_UNMEMO_REC = "def f(x):\n    return 1 if x <= 1 else f(x - 1) + f(x - 2)\nprint(f(int(input())))\n"
CODE_MEMO_REC = "from functools import lru_cache\n@lru_cache(None)\ndef f(x):\n    return 1 if x <= 1 else f(x - 1) + f(x - 2)\nprint(f(int(input())))\n"


def _clean_stage(tokens=600, source=b'print(1)\n', **overrides):
    digest = sha256_bytes(source)
    check = {
        'status': 'passed', 'authoritative': True, 'passed': 2, 'total': 2,
        'action_index': 2, 'source_sha256': digest, 'code_lines': 1, 'snapshot': 'snapshots/a2.py',
    }
    return {
        'exit_status': 'Submitted', 'submission_sha256': digest, 'actions': 3, 'repairs': 0,
        'elapsed_seconds': 11.0, 'first_reply_tokens': tokens, 'truncations': 0, 'format_errors': 0,
        'public_failures': 0, 'public_hash_mismatches': 0, 'public_checks': [check], 'turns': [{}],
    } | overrides


class ConstraintsAndGrammarTest(unittest.TestCase):
    def test_constraints_only_ignores_sample_output_abc388_b_regression(self):
        info = vl.parse_constraints(STMT_ABC388_B)
        self.assertEqual(info.max_constraint, 100)
        self.assertEqual(info.max_constraint_log10, 2.0)
        self.assertEqual(info.var_upper['N'], 100)
        self.assertEqual(info.var_upper['D'], 100)
        ast_veto = vl.ast_nested_loop_veto(CODE_NESTED, STMT_ABC388_B)
        self.assertFalse(ast_veto['veto'])
        self.assertEqual(ast_veto['max_constraint_log10'], 2.0)

    def test_latex_bounds_parsing(self):
        info = vl.parse_constraints(STMT_N_ARRAY)
        self.assertEqual(info.max_constraint, 10 ** 6)
        self.assertEqual(info.var_upper['N'], 200_000)
        self.assertEqual(info.var_upper['A'], 1_000_000)
        info_big = vl.parse_constraints(STMT_SINGLE_INT)
        self.assertEqual(info_big.max_constraint, 10 ** 18)
        self.assertEqual(info_big.max_constraint_log10, 18.0)

    def test_unsupported_statement_detection(self):
        self.assertIn('multi_answer', vl.detect_unsupported_statement(STMT_MULTI_ANSWER))
        self.assertIn('float_tolerance', vl.detect_unsupported_statement(STMT_FLOAT))
        self.assertIn('interactive', vl.detect_unsupported_statement(STMT_INTERACTIVE))
        self.assertIsNone(vl.detect_unsupported_statement(STMT_N_ARRAY))
        self.assertIsNone(vl.detect_unsupported_statement(STMT_MULTI_ANSWER, allow_multi_answer=True))
        self.assertIn('interactive', vl.detect_unsupported_statement(STMT_INTERACTIVE, allow_multi_answer=True))

    def test_grammar_inference_across_supported_families(self):
        cases = [
            (STMT_SINGLE_INT, 'single_int'),
            (STMT_ABC388_B, 'n_pairs'),
            (STMT_N_ARRAY, 'n_and_array'),
            (STMT_TWO_ARRAYS, 'n_and_two_arrays'),
            (STMT_DISTINCT_PAIRS, 'n_pairs'),
            (STMT_DISJOINT_INTERVALS, 'n_pairs'),
            (STMT_GRID, 'grid'),
            (STMT_MULTI_TESTCASE, 'multi_testcase'),
            (STMT_GRAPH, 'tree_or_graph_edges'),
        ]
        for stmt, expected_kind in cases:
            with self.subTest(expected_kind=expected_kind):
                gram = vl.infer_grammar(stmt, require_deterministic=True)
                self.assertTrue(gram.supported, gram.reason)
                self.assertEqual(gram.kind, expected_kind)
                stress = vl.build_stress_inputs(gram.model)
                self.assertGreaterEqual(len(stress), 1)
                diffs = vl.build_diff_inputs(gram.model, 8)
                self.assertEqual(len(diffs), 8)

    def test_grammar_abstains_fail_closed_on_unknown_prose_or_bad_sample(self):
        gram_prose = vl.infer_grammar(STMT_UNSUPPORTED_PROSE, require_deterministic=True)
        self.assertFalse(gram_prose.supported)
        self.assertIn('unrecognized_constraint', gram_prose.reason)
        bad_sample = STMT_SINGLE_INT.replace('Sample Input 1\n5', 'Sample Input 1\n0')
        gram_bad = vl.infer_grammar(bad_sample, require_deterministic=True)
        self.assertFalse(gram_bad.supported)
        self.assertIn('violates_the_constraint_model', gram_bad.reason)
        gram_multi = vl.infer_grammar(STMT_MULTI_ANSWER, require_deterministic=True)
        self.assertFalse(gram_multi.supported)
        self.assertIn('unsupported_statement', gram_multi.reason)


class StaticTriggerTest(unittest.TestCase):
    def test_broad_trigger_catches_risky_patterns_and_skips_safe_code(self):
        self.assertFalse(vl.evaluate_static_complexity_risk(CODE_NESTED, STMT_ABC388_B).triggered)
        self.assertFalse(vl.evaluate_static_complexity_risk(CODE_LINEAR, STMT_N_ARRAY).triggered)
        self.assertFalse(vl.evaluate_static_complexity_risk(CODE_MEMO_REC, STMT_N_ARRAY).triggered)

        cases = [
            (CODE_NESTED, STMT_N_ARRAY, 'nested_loop'),
            (CODE_POP_IN_LOOP, STMT_N_ARRAY, 'indexed_pop_in_loop'),
            (CODE_SINGLE_LARGE_LOOP, STMT_SINGLE_INT, 'single_loop_over_large_bound'),
            (CODE_UNMEMO_REC, STMT_N_ARRAY, 'unmemoized_recursion'),
            ("n=int(input())\na=list(range(n))\nfor x in a:\n    if x in a:\n        pass\n", STMT_N_ARRAY, 'membership_in_loop'),
            ("n=int(input())\na=[]\nfor i in range(n):\n    a = a + [i]\n", STMT_N_ARRAY, 'list_rebuild_in_loop'),
            ("n=int(input())\na=[1]*n\nfor i in range(n):\n    c = a.count(1)\n", STMT_N_ARRAY, 'list_scan_or_insert_in_loop'),
            ("n=int(input())\na=[1]*n\nfor i in range(n):\n    b = [x for x in a]\n", STMT_N_ARRAY, 'comprehension_in_loop'),
        ]
        for code, stmt, expected_reason in cases:
            with self.subTest(expected_reason=expected_reason):
                risk = vl.evaluate_static_complexity_risk(code, stmt)
                self.assertTrue(risk.triggered)
                self.assertIn(expected_reason, risk.reasons)

        safe_hashed = "n=int(input())\ns=set(range(n))\nfor i in range(n):\n    if i in s:\n        pass\n"
        self.assertFalse(vl.evaluate_static_complexity_risk(safe_hashed, STMT_N_ARRAY).triggered)
        safe_pop_end = "n=int(input())\na=list(range(n))\nfor i in range(n):\n    a.pop()\n"
        self.assertFalse(vl.evaluate_static_complexity_risk(safe_pop_end, STMT_N_ARRAY).triggered)


class V1TimingVerificationTest(unittest.TestCase):
    def test_v1_skips_sandbox_when_not_triggered(self):
        called = []
        res = vl.run_timing_verification(CODE_LINEAR, STMT_N_ARRAY, sandbox_runner=lambda *a, **k: called.append(1))
        self.assertEqual(res['decision'], 'accept')
        self.assertFalse(res['triggered'])
        self.assertFalse(res['sandbox_ran'])
        self.assertEqual(called, [])

    def test_v1_accepts_fast_and_escalates_tle_re_and_unsupported(self):
        fast_box = lambda cands, inps, **kw: {
            'ok': True, 'status': 'passed', 'exec_seconds': 0.12, 'max_case_exec_seconds': 0.07,
            'container_overhead_seconds': 0.31, 'outer_wall_seconds': 0.43, 'runs': [{'status': 'ok'}], 'error': None,
        }
        res_ok = vl.run_timing_verification(CODE_NESTED, STMT_N_ARRAY, sandbox_runner=fast_box)
        self.assertEqual(res_ok['decision'], 'accept')
        self.assertTrue(res_ok['sandbox_ran'])
        self.assertAlmostEqual(res_ok['exec_seconds'], 0.12)
        self.assertAlmostEqual(res_ok['container_overhead_seconds'], 0.31)

        for status in ('timeout', 'runtime_error', 'sandbox_error'):
            with self.subTest(status=status):
                bad_box = lambda cands, inps, st=status, **kw: {
                    'ok': False, 'status': st, 'exec_seconds': 2.01 if st == 'timeout' else 0.05,
                    'max_case_exec_seconds': 2.01 if st == 'timeout' else 0.05,
                    'container_overhead_seconds': 0.3, 'outer_wall_seconds': 2.31, 'runs': [{'status': st}], 'error': None,
                }
                res = vl.run_timing_verification(CODE_NESTED, STMT_N_ARRAY, sandbox_runner=bad_box)
                self.assertEqual(res['decision'], 'escalate')
                self.assertEqual(res['reason'], f'timing_{status}')

        called = []
        res_unsup = vl.run_timing_verification(
            CODE_NESTED, STMT_UNSUPPORTED_PROSE, sandbox_runner=lambda *a, **k: called.append(1),
        )
        self.assertEqual(res_unsup['decision'], 'escalate')
        self.assertEqual(res_unsup['reason'], 'unsupported_grammar')
        self.assertIsNotNone(res_unsup['abstention_reason'])
        self.assertEqual(called, [])


class V2Tier2DiffVerificationTest(unittest.TestCase):
    def test_output_normalization_and_matching(self):
        self.assertTrue(vl.outputs_match(' 12 \r\n 34 \n\n', '12\n34'))
        self.assertTrue(vl.outputs_match('1.50\n', '1.5'))
        self.assertFalse(vl.outputs_match('12\n34', '12\n35'))

    def test_unsupported_grammar_zero_gpu_short_circuit(self):
        gpu_calls = []
        for stmt in (STMT_MULTI_ANSWER, STMT_FLOAT, STMT_INTERACTIVE, STMT_UNSUPPORTED_PROSE):
            with self.subTest(stmt=stmt[:30]):
                res = vl.run_tier2_diff_verification(
                    CODE_LINEAR, stmt,
                    attempt2_runner=lambda s: gpu_calls.append(s),
                    stage=_clean_stage(tokens=650, source=CODE_LINEAR.encode()),
                )
                self.assertEqual(res['decision'], 'escalate')
                self.assertEqual(res['reason'], 'unsupported_grammar')
                self.assertFalse(res['attempt2_ran'])
                self.assertEqual(res['attempt2_gpu_s'], 0.0)
                self.assertIsNotNone(res['abstention_reason'])
        self.assertEqual(gpu_calls, [])

    def test_v2_accept_8_of_8_mismatch_attempt2_fail_and_v1_fail(self):
        # 1. Accept 8/8 match + V1 clear
        seen_seeds = []

        def ok_a2(a2_seed):
            seen_seeds.append(a2_seed)
            return {
                'accepted': True, 'reason': 'accepted', 'source': b'print(int(input()) * 2)\n',
                'source_sha256': sha256_bytes(b'print(int(input()) * 2)\n'),
                'gpu_seconds': 4.2, 'wall_seconds': 5.1, 'first_reply_tokens': 410,
                'actions': 2, 'repairs': 0, 'stage': {'turns': [{'prompt_tokens': 500, 'completion_tokens': 410}]},
            }

        def match_box(cands, inps, **kw):
            self.assertEqual(len(cands), 2)
            self.assertEqual(len(inps), 8)
            self.assertTrue(kw['compare_outputs'])
            self.assertEqual(kw['batch_cap_s'], 5.0)
            return {
                'ok': True, 'status': 'passed', 'exec_seconds': 0.25, 'max_case_exec_seconds': 0.04,
                'container_overhead_seconds': 0.28, 'outer_wall_seconds': 0.53,
                'diff_matches': 8, 'diff_total': 8, 'runs': [], 'error': None,
            }

        res = vl.run_tier2_diff_verification(
            CODE_LINEAR, STMT_SINGLE_INT, attempt2_runner=ok_a2,
            stage=_clean_stage(tokens=529, source=CODE_LINEAR.encode()), seed=2108, sandbox_runner=match_box,
        )
        self.assertEqual(res['decision'], 'accept')
        self.assertEqual(seen_seeds, [2108 + vl.ATTEMPT2_SEED_OFFSET])
        self.assertEqual(res['diff_matches'], 8)
        self.assertFalse(res['hash_identical'])
        self.assertAlmostEqual(res['attempt2_gpu_s'], 4.2)
        self.assertAlmostEqual(res['attempt2_wall_s'], 5.1)
        self.assertEqual(res['attempt2_tokens'], 410)

        # 2. Mismatch on diff -> escalate
        mismatch_box = lambda cands, inps, **kw: {
            'ok': False, 'status': 'mismatch', 'exec_seconds': 0.10, 'max_case_exec_seconds': 0.03,
            'container_overhead_seconds': 0.25, 'outer_wall_seconds': 0.35,
            'diff_matches': 3, 'diff_total': 8, 'runs': [], 'error': None,
        }
        res_mis = vl.run_tier2_diff_verification(
            CODE_LINEAR, STMT_SINGLE_INT, attempt2_runner=ok_a2,
            stage=_clean_stage(tokens=600, source=CODE_LINEAR.encode()), seed=2108, sandbox_runner=mismatch_box,
        )
        self.assertEqual(res_mis['decision'], 'escalate')
        self.assertEqual(res_mis['reason'], 'diff_mismatch')
        self.assertEqual(res_mis['diff_matches'], 3)

        # 3. Attempt 2 fails -> escalate, telemetry retained
        fail_a2 = lambda s: {
            'accepted': False, 'reason': 'local_deadline', 'source': None, 'source_sha256': None,
            'gpu_seconds': 14.9, 'wall_seconds': 15.1, 'first_reply_tokens': 890, 'actions': 1, 'repairs': 0,
        }
        res_a2fail = vl.run_tier2_diff_verification(
            CODE_LINEAR, STMT_SINGLE_INT, attempt2_runner=fail_a2,
            stage=_clean_stage(tokens=600, source=CODE_LINEAR.encode()), seed=2108, sandbox_runner=match_box,
        )
        self.assertEqual(res_a2fail['decision'], 'escalate')
        self.assertIn('attempt2_rejected', res_a2fail['reason'])
        self.assertAlmostEqual(res_a2fail['attempt2_gpu_s'], 14.9)

        # 4. V1 timing fails on Candidate 1 -> escalate with 0 Attempt 2 calls
        a2_called = []
        tle_box = lambda cands, inps, **kw: {
            'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
            'container_overhead_seconds': 0.3, 'outer_wall_seconds': 2.31, 'runs': [], 'error': None,
        }
        res_v1fail = vl.run_tier2_diff_verification(
            CODE_NESTED, STMT_N_ARRAY, attempt2_runner=lambda s: a2_called.append(s),
            stage=_clean_stage(tokens=600, source=CODE_NESTED.encode()), seed=2108, sandbox_runner=tle_box,
        )
        self.assertEqual(res_v1fail['decision'], 'escalate')
        self.assertEqual(res_v1fail['reason'], 'v1_failed:timing_timeout')
        self.assertFalse(res_v1fail['attempt2_ran'])
        self.assertEqual(a2_called, [])


class PolicyInvarianceTest(unittest.TestCase):
    def test_frozen_h1_policy_hashes_unchanged_and_h2_registered(self):
        self.assertEqual(len(policies.POLICY_DEFINITIONS), 8)
        for name, expected in FROZEN_H1_SHAS.items():
            with self.subTest(policy=name):
                self.assertEqual(policies.policy_sha256(name), expected)

        h2_shas = {name: policies.policy_sha256(name) for name in policies.H2_MODES}
        self.assertEqual(set(h2_shas), {'H-P-Stress', 'H-P-Verify', 'H-P-AST'})
        self.assertEqual(len(set(h2_shas.values())), 3)
        self.assertTrue(set(h2_shas.values()).isdisjoint(FROZEN_H1_SHAS.values()))
        with self.assertRaises(TypeError):
            policies.H2_POLICY_DEFINITIONS['H-P-Verify']['verification']['v1_timing']['cap_seconds'] = 99


class RunnerH2IntegrationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.study = self.root / 'h1-study'
        self.source = self.root / 'old-study'
        self.allowlist, self.reservation = self.root / 'allowlist.json', self.root / 'reservation.json'
        self._stage_statement(STMT_N_ARRAY)
        self._patch(patch.dict(os.environ, {'CSC2108_STUDY_ROOT': str(self.study),
                                           'LITELLM_LOCAL_MODEL_COST_MAP': 'True'}))
        self.ledger = ledger_h.H1Ledger(self.study)
        self.ledger.initialize()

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
        self.public, self.hidden = MockJudge('public'), MockJudge('hidden')
        self._patch(patch.object(runner_h, '_open_runtime', return_value=(None, fake_runtime, base, 'mock', {})))
        self._patch(patch.object(runner_h, '_judge',
                                 side_effect=lambda staged, suite, task: getattr(self, suite)))
        self._patch(patch('local_agent.platform_support.model_lock', return_value=contextlib.nullcontext()))

    def _stage_statement(self, statement_text, task_id=TASK):
        import shutil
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

    def test_h_p_ast_veto_escalates_and_clean_constraints_accepts(self):
        # Nested loops on N <= 2e5 -> AST vetoes and escalates to frontier with active guard
        local = LocalScript(f'WRITE:{CODE_NESTED}', CHECK, SUBMIT)
        frontier = FrontierScript('WRITE:good', CHECK)
        rec = runner_h.run_task(TASK, 'H-P-AST', study=self.study, firewall=self.firewall,
                                local_transport=local, frontier_transport=frontier)
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(rec['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(rec['local']['verification']['verifier'], 'ast_veto')
        self.assertEqual(rec['local']['verification']['decision'], 'escalate')
        self.assertEqual(len(frontier.calls), 2)

        # Clean constraints-only abc388_b (N, D <= 100 despite 10400 in Sample Output) -> AST accepts locally!
        self._stage_statement(STMT_ABC388_B)
        rec2 = runner_h.run_task(TASK, 'H-P-AST', batch='h2b', study=self.study, firewall=self.firewall,
                                 local_transport=LocalScript(f'WRITE:{CODE_NESTED}', CHECK, SUBMIT),
                                 frontier_transport=FrontierScript())
        self.assertEqual(rec2['accepted_stage'], 'local')
        self.assertEqual(rec2['local']['verification']['decision'], 'accept')
        self.assertEqual(rec2['accounting']['standard_usd'], 0.0)

    def test_h_p_stress_accepts_fast_and_escalates_tle(self):
        fast = lambda *a, **k: {
            'ok': True, 'status': 'passed', 'exec_seconds': 0.08, 'max_case_exec_seconds': 0.04,
            'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.28, 'runs': [], 'error': None,
        }
        with patch.object(vl, 'run_sandbox_batch', side_effect=fast):
            rec = runner_h.run_task(TASK, 'H-P-Stress', batch='s_ok', study=self.study, firewall=self.firewall,
                                    local_transport=LocalScript(f'WRITE:{CODE_NESTED}', CHECK, SUBMIT),
                                    frontier_transport=FrontierScript())
        self.assertEqual(rec['accepted_stage'], 'local')
        self.assertEqual(rec['local']['verification']['decision'], 'accept')
        self.assertAlmostEqual(rec['accounting']['verification_exec_seconds'], 0.08)

        tle = lambda *a, **k: {
            'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
            'container_overhead_seconds': 0.2, 'outer_wall_seconds': 2.21, 'runs': [], 'error': None,
        }
        frontier = FrontierScript('WRITE:good', CHECK)
        with patch.object(vl, 'run_sandbox_batch', side_effect=tle):
            rec_tle = runner_h.run_task(TASK, 'H-P-Stress', batch='s_tle', study=self.study, firewall=self.firewall,
                                        local_transport=LocalScript(f'WRITE:{CODE_NESTED}', CHECK, SUBMIT),
                                        frontier_transport=frontier)
        self.assertEqual(rec_tle['accepted_stage'], 'frontier')
        self.assertEqual(rec_tle['exit_status'], 'GuardedEarlyStop')
        self.assertEqual(rec_tle['local']['verification']['decision'], 'escalate')

    def test_h_p_verify_tier2_accept_and_compute_accounting_rollup(self):
        # Tier 2 (650 tokens) clean pass -> Attempt 2 runs on seed+10007 -> 8/8 match -> local accept!
        # Attempt 1 takes 3 turns (650, 40, 20 tokens); Attempt 2 stops on Action 2 public pass (410, 30 tokens).
        local = LocalScript(
            (f'WRITE:{CODE_LINEAR}', 650, 'stop'), (CHECK, 40, 'stop'), (SUBMIT, 20, 'stop'),
            ('WRITE:print(int(input())*2)\n', 410, 'stop'), (CHECK, 30, 'stop'),
        )
        diff_ok = lambda cands, inps, **kw: {
            'ok': True, 'status': 'passed', 'exec_seconds': 0.19, 'max_case_exec_seconds': 0.03,
            'container_overhead_seconds': 0.22, 'outer_wall_seconds': 0.41,
            'diff_matches': 8, 'diff_total': 8, 'runs': [], 'error': None,
        }
        with patch.object(vl, 'run_sandbox_batch', side_effect=diff_ok):
            rec = runner_h.run_task(TASK, 'H-P-Verify', batch='v2_ok', study=self.study, firewall=self.firewall,
                                    local_transport=local, frontier_transport=FrontierScript())
        self.assertEqual(rec['accepted_stage'], 'local')
        verif = rec['local']['verification']
        self.assertEqual(verif['verifier'], 'v2_tier2_diff')
        self.assertEqual(verif['tier'], 2)
        self.assertEqual(verif['decision'], 'accept')
        self.assertEqual(verif['diff_matches'], 8)
        self.assertEqual(verif['attempt2_seed'], 2108 + vl.ATTEMPT2_SEED_OFFSET)
        self.assertEqual(verif['attempt2_tokens'], 410)
        # Verify Attempt 2 tokens & GPU time rolled into cell's total local compute accounting!
        self.assertEqual(rec['accounting']['local_completion_tokens'], 650 + 40 + 20 + 410 + 30)
        self.assertEqual(rec['accounting']['verification_attempt2_completion_tokens'], 410 + 30)
        self.assertGreater(rec['accounting']['verification_attempt2_inference_seconds'], 0.0)
        self.assertAlmostEqual(
            rec['accounting']['local_inference_seconds'],
            rec['local']['inference_seconds'] + verif['attempt2_gpu_s'],
        )
        self.assertEqual(rec['accounting']['standard_usd'], 0.0)
        # Verify fresh no-history Attempt 2 used 2nd seed
        self.assertEqual(len(local.calls), 5)
        self.assertEqual(local.calls[3][0]['options']['seed'], 2108 + vl.ATTEMPT2_SEED_OFFSET)

    def test_h_p_verify_tier2_unsupported_skips_attempt2_and_escalates(self):
        self._stage_statement(STMT_MULTI_ANSWER)
        local = LocalScript((f'WRITE:{CODE_LINEAR}', 650, 'stop'), (CHECK, 40, 'stop'), (SUBMIT, 20, 'stop'))
        frontier = FrontierScript('WRITE:good', CHECK)
        rec = runner_h.run_task(TASK, 'H-P-Verify', batch='v2_unsup', study=self.study, firewall=self.firewall,
                                local_transport=local, frontier_transport=frontier)
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(rec['exit_status'], 'GuardedEarlyStop')
        self.assertFalse(rec['local']['verification']['attempt2_ran'])
        self.assertEqual(rec['local']['verification']['reason'], 'unsupported_grammar')
        self.assertEqual(len(local.calls), 3)  # Zero Attempt 2 Ollama calls!

    def test_h_p_verify_over_1024_early_escalates_on_turn1(self):
        local = LocalScript((f'WRITE:{CODE_LINEAR}', 1025, 'stop'))
        frontier = FrontierScript('WRITE:good', CHECK)
        rec = runner_h.run_task(TASK, 'H-P-Verify', batch='v2_over', study=self.study, firewall=self.firewall,
                                local_transport=local, frontier_transport=frontier)
        self.assertEqual(rec['accepted_stage'], 'frontier')
        self.assertEqual(rec['local']['decision']['reason'], 'first_completion_tokens')
        self.assertEqual(len(local.calls), 1)


    # ------------------------------------------------------------------ R0 / H-AR checkpoint parity, coding clock
    def _fail_judge(self):
        class FailJudge(MockJudge):
            def run(self, task_id, source, timeout=None):
                result = super().run(task_id, source, timeout)
                if result['status'] != 'pass':
                    result['first_failure'] = {'verdict': 'WA', 'input': '3\n', 'expected': '6\n', 'actual': '9\n',
                                               'stderr_tail': ''}
                return result

        self.public = FailJudge('public')
        return self.public

    def _diff_ok(self):
        return lambda cands, inps, **kw: {
            'ok': True, 'status': 'passed', 'exec_seconds': 0.1, 'max_case_exec_seconds': 0.02,
            'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.3, 'inner_wall_seconds': 0.1,
            'diff_matches': 8, 'diff_total': 8, 'runs': [], 'error': None}

    def test_r0_repairs_a_t2_stall_at_zero_api_and_shares_semantics_with_h_ar(self):
        self._stage_statement(STMT_SINGLE_INT)
        self._fail_judge()
        local = LocalScript('WRITE:bad1', CHECK, 'WRITE:bad2', CHECK,          # Stage 1: two failures -> T2 stall
                            'WRITE:good', CHECK, SUBMIT,                        # R0 repair (reopened from the checkpoint)
                            'WRITE:print(int(input()) * 2)', CHECK)             # G3 assisted differential attempt
        with patch.object(vl, 'run_sandbox_batch', side_effect=self._diff_ok()):
            rec = runner_h.run_task(TASK, 'R0', batch='r0', study=self.study, firewall=self.firewall,
                                    local_transport=local)
        self.assertTrue(rec['zero_api'])
        self.assertEqual(self.ledger.summary()['requests'], 0)
        self.assertIsNone(rec['frontier'])
        self.assertEqual(rec['accepted_stage'], 'local')
        self.assertEqual(rec['accounting']['standard_usd'], 0.0)
        self.assertEqual(rec['accounting']['new_spend_usd'], 0.0)
        har = rec['har']
        self.assertEqual(har['arm'], 'R0')
        self.assertEqual(har['trigger']['kind'], 'T2')
        self.assertEqual(har['trigger']['stall'], 'second_failure')
        self.assertFalse(har['assist']['called'])
        self.assertEqual(har['outcome'], {'local_accept': True, 'escalated': False, 'reason': 'G1-G4'})
        self.assertEqual(har['repair_semantics'], runner_h.REPAIR_SEMANTICS['id'])
        self.assertEqual(har['local']['repair_actions'], 3)
        self.assertLessEqual(har['local']['coding_seconds'], 45.0)
        self.assertGreaterEqual(har['local']['outer_wall_seconds'], har['local']['coding_seconds'])
        self.assertEqual(har['verification']['v2']['outcome'], 'agree')
        self.assertIn('coding_seconds', har['verification']['v2'])
        # the repair prompt reopens from the exact Stage-1 checkpoint: statement + candidate + observable evidence
        repair_payload = json.dumps(local.calls[4][0]['messages'])
        self.assertIn('bad2', repair_payload)
        self.assertIn('Concrete evidence from your last program', repair_payload)
        self.assertIn('verdict: WA', repair_payload)
        self.assertEqual(local.calls[4][0]['options']['seed'], 2108)
        self.assertEqual(local.calls[7][0]['options']['seed'], 2108 + 20011)
        self.assertEqual(len(local.calls), 9)

        # H-AR and R0 branch identically from the same saved Stage-1 checkpoint
        out = runner_h.cell_path(self.study, 'r0', 'R0', TASK, 2108)
        stage, source = runner_h.load_stage1_checkpoint(out)
        statement = STMT_SINGLE_INT
        derived = {mode: runner_h.derive_stage1_trigger(mode=mode, local=stage, source=source, statement=statement,
                                                        value_gate_enabled=False)
                   for mode in ('R0', 'H-AR-Verify', 'H-AR-Verify-Gated')}
        base = derived['R0']
        self.assertEqual(base['trigger_kind'], 'T2')
        self.assertEqual(base['cand_bytes'], b'bad2\r\n')
        for mode, other in derived.items():
            with self.subTest(mode=mode):
                for key in ('trigger_kind', 'prompt_evidence', 'elig_evidence', 'stall', 'cand_sha', 'cand_code'):
                    self.assertEqual(other[key], base[key])
                self.assertEqual(other['eligibility'].trigger_row(), base['eligibility'].trigger_row())
        state = runner_h.stage1_checkpoint_state(mode='R0', local=stage, source=source, statement=statement)
        self.assertEqual(state['trigger_kind'], 'T2')
        self.assertEqual(state['candidate_code'], 'bad2\r\n')
        self.assertEqual(state['evidence']['expected'], '6\n')
        self.assertEqual(state['repair_semantics'], 'checkpoint-reopen-v1')
        self.assertEqual([row['public']['status'] for row in state['transcript'] if row['public']], ['failed', 'failed'])
        self.assertEqual(json.loads(json.dumps(state)), state)

        # R0 runs again straight from the saved checkpoint without re-running Stage 1
        staged = self.firewall.stage_task(TASK, study=self.study, include_hidden=False)
        replay_work = out / 'r0-replay'
        replay_work.mkdir(parents=True, exist_ok=True)
        replay_local = LocalScript('WRITE:good', CHECK, SUBMIT, 'WRITE:print(int(input()) * 2)', CHECK)
        with patch.object(vl, 'run_sandbox_batch', side_effect=self._diff_ok()):
            ok, repaired, row = runner_h.run_r0_from_stage1(
                task_id=TASK, staged=staged, out=out, work=replay_work,
                cell={'batch': 'r0', 'mode': 'R0', 'task_id': TASK, 'seed': 2108}, local=stage, source=source,
                local_transport=replay_local)
        self.assertTrue(ok)
        self.assertEqual(repaired, b'good\r\n')
        self.assertEqual(row['arm'], 'R0')
        self.assertEqual(len(replay_local.calls), 5)
        self.assertEqual(self.ledger.summary()['requests'], 0)

    def test_r0_skips_cells_without_a_trigger_and_escalates_nothing(self):
        self._stage_statement(STMT_SINGLE_INT)
        local = LocalScript((f'WRITE:{CODE_LINEAR}', 1700, 'stop'))
        rec = runner_h.run_task(TASK, 'R0', batch='r0skip', study=self.study, firewall=self.firewall,
                                local_transport=local)
        self.assertIsNone(rec['accepted_stage'])
        self.assertEqual(rec['har']['outcome']['reason'], 'skip:class_D')
        self.assertEqual(len(local.calls), 1)
        self.assertEqual(self.ledger.summary()['requests'], 0)

    def test_secondary_attempt_clock_excludes_container_startup_but_outer_cap_still_binds(self):
        import time

        out = self.study / 'runs' / 'clock' / 'cell'
        out.mkdir(parents=True, exist_ok=True)
        staged = self.firewall.stage_task(TASK, study=self.study, include_hidden=False)
        real_up = self.public.up

        def slow_up():
            time.sleep(1.2)  # Docker/judge start-up latency, outside the coding clock
            return real_up()

        self.public.up = slow_up
        result = runner_h._run_attempt2(TASK, staged, out, out / 'a2', 2108 + vl.ATTEMPT2_SEED_OFFSET,
                                        local_transport=LocalScript(('WRITE:good', 400, 'stop'), CHECK),
                                        max_seconds=0.9, outer_wall_cap=30.0)
        self.assertTrue(result['accepted'], result['reason'])
        self.assertLess(result['coding_seconds'], 0.9)
        self.assertGreaterEqual(result['outer_wall_seconds'], 1.2)
        self.assertEqual(result['wall_seconds'], result['outer_wall_seconds'])
        self.assertEqual((result['coding_limit_seconds'], result['outer_wall_cap_seconds']), (0.9, 30.0))
        clocks = result['stage']['clocks']
        self.assertEqual(clocks['coding_clock_limit_seconds'], 0.9)
        self.assertEqual(clocks['outer_wall_cap_seconds'], 30.0)
        self.assertGreaterEqual(result['stage']['outer_wall_seconds'], 1.2)
        self.assertEqual(result['stage']['limits']['seconds'], 0.9)
        # the same latency under a tight OUTER cap is rejected as a timeout (safety net, not the quality limit)
        out2 = self.study / 'runs' / 'clock' / 'cell2'
        out2.mkdir(parents=True, exist_ok=True)
        capped = runner_h._run_attempt2(TASK, staged, out2, out2 / 'a2', 2108 + vl.ATTEMPT2_SEED_OFFSET,
                                        local_transport=LocalScript(('WRITE:good', 400, 'stop'), CHECK),
                                        max_seconds=0.9, outer_wall_cap=0.3)
        self.assertFalse(capped['accepted'])
        self.assertEqual(capped['reason'], 'attempt2_timeout')
        # default caps follow the plan: 15 s coding / 45 s outer
        self.assertEqual(vl.ATTEMPT2_LIMITS['max_seconds'], 15.0)
        self.assertEqual(policies.OUTER_WALL_CAPS['attempt2']['outer_wall_seconds'], 45.0)


JUDGE_SOURCE = REPO / 'judge/container/judge.py'


def _load_judge_comparison():
    """Execute the real judge.py comparison block (the module itself needs fcntl/resource and cannot import on Windows)."""
    from decimal import Decimal, InvalidOperation

    text = JUDGE_SOURCE.read_text(encoding='utf-8')
    block = text[text.index('def _stripped_lines'):text.index('# ---------------------------------------------------------------- tests on disk')]
    namespace = {'Decimal': Decimal, 'InvalidOperation': InvalidOperation}
    exec(compile(block, str(JUDGE_SOURCE), 'exec'), namespace)
    return namespace['outputs_match']


class JudgeOutputContractTest(unittest.TestCase):
    """V2 comparison must be the judge's own contract (csc2108-judge 0.2.1), never exact-only and never IEEE float."""

    PAIRS = (
        ('1.50', '1.5'), ('1.5\n', '1.50'), ('007', '7'), ('7', '007'), ('1  2', '1 2'), ('1 2', '1\t2'),
        ('1e3', '1000'), ('0.10', '0.1'), ('-0', '0'), ('1_0', '10'),
        ('12\n34', ' 12 \n 34 \n\n'), ('\n\n5\n\n', '5'), ('abc', 'abc'), ('abc', 'abd'), ('Yes', 'yes'),
        ('1\n2', '1'), ('1', '1\n2'), ('', ''), ('', '0'), (' ', ''),
        ('0.30000000000000004', '0.3'), ('9007199254740993', '9007199254740992'),
        ('0.1000000000000000055511151231257827', '0.1'), ('1e-400', '0'),
        ('1 2 3', '1 2'), ('1 2', '1 x'), ('x 1', 'x 1'),
        ('NaN', 'NaN'), ('NaN', 'nan'), ('sNaN', 'sNaN'), ('sNaN', '1'), ('1', 'sNaN'), ('Infinity', 'Infinity'),
        ('1 NaN', '1 NaN'), ('1 NaN', '1 nan'),
    )

    def test_parity_with_judge_py_on_finite_and_identical_cases(self):
        judge_match = _load_judge_comparison()
        for a, b in self.PAIRS:
            with self.subTest(a=a, b=b):
                self.assertEqual(vl.outputs_match(a, b), judge_match(a, b))
                self.assertEqual(vl.outputs_match(b, a), judge_match(b, a))
                self.assertEqual(vl.outputs_match(a.encode(), b.encode()), judge_match(a, b))

    def test_equivalent_decimal_spellings_are_accepted_like_the_judge(self):
        for a, b in (('1.50', '1.5'), ('007', '7'), ('1e3', '1000'), ('0.10\n2.00', '0.1\n2'), ('1  2', '1 2')):
            with self.subTest(a=a, b=b):
                self.assertTrue(vl.outputs_match(a, b))
        self.assertFalse(vl.outputs_match(' 12\n', 'x12\n'))

    def test_never_lossy_float(self):
        self.assertFalse(vl.outputs_match('9007199254740993', '9007199254740992'))  # float(2**53 + 1) == float(2**53)
        self.assertFalse(vl.outputs_match('0.30000000000000004', '0.3'))
        self.assertTrue(vl.outputs_match('0.3', '0.30'))

    def test_line_counts_and_whitespace_rules(self):
        self.assertFalse(vl.outputs_match('1\n2', '1\n2\n3'))
        self.assertFalse(vl.outputs_match('1\n\n2', '1\n2'))  # an interior blank line is a line
        self.assertTrue(vl.outputs_match('  1  \n  2  \n', '1\n2'))
        self.assertTrue(vl.outputs_match('1 \r\n2\r\n', '1\n2'))  # per-line strip removes the CR
        self.assertEqual(vl.normalize_output(b' a \n b \n\n'), 'a\nb')

    def test_non_finite_numbers_fail_closed_unless_identical_text(self):
        for a, b in (('NaN', 'nan'), ('NaN', 'NaN '), ('sNaN', '1'), ('Infinity', 'inf'), ('-Infinity', '-inf'),
                     ('1 NaN', '1 nan'), ('Infinity', '1')):
            with self.subTest(a=a, b=b):
                if a.strip() == b.strip():
                    continue
                self.assertFalse(vl.outputs_match(a, b))
        self.assertTrue(vl.outputs_match('NaN', 'NaN'))  # identical stripped text: the judge's exact-match branch
        self.assertTrue(vl.outputs_match('sNaN\n', 'sNaN'))
        self.assertFalse(vl.outputs_match('sNaN', 'sNaN2'))
        self.assertIsNone(vl._line_decimals('1 NaN'))
        self.assertIsNone(vl._line_decimals('Infinity'))
        self.assertIsNone(vl._line_decimals('sNaN'))
        from decimal import Decimal
        self.assertEqual(vl._line_decimals('1.50 007'), [Decimal('1.5'), Decimal('7')])

    def test_leading_zero_digit_strings_follow_the_judge(self):
        # A digit-string answer "007" and "7" are the same Decimal, hence AC in the judge; V2 must agree with the judge.
        self.assertTrue(vl.outputs_match('007', '7'))
        self.assertTrue(vl.outputs_match('0007\n0010', '7\n10'))
        # A non-numeric token on the line disables the fallback entirely.
        self.assertFalse(vl.outputs_match('007 a', '7 a'))
        self.assertTrue(vl.outputs_match('a007', 'a007'))

    def test_sandbox_driver_comparison_matches_host_comparison(self):
        from decimal import Decimal, InvalidOperation

        driver = vl._SANDBOX_DRIVER
        block = driver[driver.index('def norm_out'):driver.index('def run_one')]
        namespace = {'Decimal': Decimal, 'InvalidOperation': InvalidOperation}
        exec(compile(block, '<sandbox-driver>', 'exec'), namespace)
        for a, b in self.PAIRS:
            with self.subTest(a=a, b=b):
                self.assertEqual(namespace['out_match'](a.encode(), b.encode()), vl.outputs_match(a, b))


class V1LargeLiteralAndArrayValueTest(unittest.TestCase):
    def test_large_literal_array_value_range_and_while_shrink(self):
        cases = (
            ("for i in range(10**7):\n    pass\n", True),
            ("for i in range(10000000):\n    pass\n", True),
            ("a = list(map(int, input().split()))\nmax_val = max(a)\nfor i in range(max_val):\n    pass\n", True),
            ("n = int(input())\nwhile n:\n    n -= 1\n", True),
            ("n = int(input())\nwhile n:\n    n //= 2\n", False),
            ("n = int(input())\nwhile n > 0:\n    n >>= 1\n", False),
            ("s = set()\ns = list(input())\nfor x in s:\n    print(x in s)\n", True),
            ("d = {}\nfor x in input().split():\n    print(x in d)\n", False),
            ("from collections import deque\nq = deque()\nfor x in input().split():\n    print(x in q)\n", True),
        )
        for code, expected in cases:
            with self.subTest(code=code):
                self.assertEqual(vl.evaluate_static_complexity_risk(code, STMT_N_ARRAY).should_trigger, expected)

    def test_large_range_pattern_and_parsed_constraints_are_reported(self):
        risk = vl.evaluate_static_complexity_risk("for i in range(10**7):\n    pass\n", STMT_N_ARRAY)
        self.assertIn('large_range', risk.patterns)
        self.assertIn('single_loop_over_large_bound', risk.reasons)
        self.assertIsInstance(risk.parsed_constraints, dict)
        self.assertGreaterEqual(max(risk.parsed_constraints.values()), 10 ** 5)

    def test_small_scale_statements_do_not_trigger_on_literal_loops(self):
        self.assertFalse(vl.evaluate_static_complexity_risk("for i in range(10**7):\n    pass\n", STMT_ABC388_B).triggered)

    def test_constraints_only_parsing_never_reads_sample_output(self):
        # abc388_b's Sample Output contains 10400; the trigger scale must come from Constraints only (N, D <= 100).
        risk = vl.evaluate_static_complexity_risk(CODE_NESTED, STMT_ABC388_B)
        self.assertFalse(risk.scale_large)
        self.assertFalse(risk.triggered)
        self.assertLess(risk.max_constraint, 10 ** 4)

    def test_memo_table_recursion_is_not_flagged_but_naive_recursion_is(self):
        memo = ("m = {}\ndef f(x):\n    if x in m:\n        return m[x]\n    r = 1 if x <= 1 else f(x - 1) + f(x - 2)\n"
                "    m[x] = r\n    return r\nprint(f(int(input())))\n")
        self.assertNotIn('unmemoized_recursion', vl.evaluate_static_complexity_risk(memo, STMT_N_ARRAY).patterns)
        self.assertIn('unmemoized_recursion', vl.evaluate_static_complexity_risk(CODE_UNMEMO_REC, STMT_N_ARRAY).patterns)


class Tier2OrderAndClockTest(unittest.TestCase):
    TLE = staticmethod(lambda cands, inps, **kw: {
        'ok': False, 'status': 'timeout', 'exec_seconds': 2.01, 'max_case_exec_seconds': 2.01,
        'container_overhead_seconds': 0.3, 'outer_wall_seconds': 2.31,
        'runs': [{'name': 'stress_dense', 'status': 'timeout', 'exec_seconds': 2.01}], 'error': None})
    FAST = staticmethod(lambda cands, inps, **kw: {
        'ok': True, 'status': 'passed', 'exec_seconds': 0.05, 'max_case_exec_seconds': 0.02,
        'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.25, 'runs': [], 'error': None})

    def test_v1_runs_before_v2_grammar_rejection(self):
        calls = []
        for stmt, label, sandboxed in ((STMT_MULTI_ANSWER, 'v1_failed:timing_timeout', True),
                                       (STMT_UNSUPPORTED_PROSE, 'v1_failed:unsupported_grammar', False)):
            with self.subTest(stmt=stmt[:30], v1='tle'):
                res = vl.run_tier2_diff_verification(
                    CODE_NESTED, stmt, attempt2_runner=lambda seed: calls.append(seed),
                    stage=_clean_stage(tokens=700, source=CODE_NESTED.encode()), sandbox_runner=self.TLE)
                self.assertEqual(res['decision'], 'escalate')
                self.assertEqual(res['reason'], label)  # V1 labels it; never a bare V2 `unsupported_grammar`
                self.assertTrue(res['reason'].startswith('v1_failed:'))
                self.assertEqual(res['v1']['sandbox_ran'], sandboxed)
                self.assertFalse(res['attempt2_ran'])
                if sandboxed:
                    self.assertEqual(res['v1']['reason'], 'timing_timeout')
                    self.assertGreater(res['exec_seconds'], 2.0)
        self.assertEqual(calls, [])

    def test_unsupported_grammar_after_v1_pass_is_zero_gpu(self):
        calls = []
        res = vl.run_tier2_diff_verification(
            CODE_NESTED, STMT_MULTI_ANSWER, attempt2_runner=lambda seed: calls.append(seed),
            stage=_clean_stage(tokens=700, source=CODE_NESTED.encode()), sandbox_runner=self.FAST)
        self.assertEqual(res['reason'], 'unsupported_grammar')
        self.assertEqual(res['v1']['decision'], 'accept')
        self.assertTrue(res['v1']['sandbox_ran'])
        self.assertEqual(res['grammar_supported'], False)
        self.assertEqual(calls, [])

    def test_untriggered_v1_still_gets_grammar_rejection_without_sandbox(self):
        def boom(*a, **k):
            raise AssertionError('sandbox must not run for a clean candidate')

        res = vl.run_tier2_diff_verification(
            CODE_LINEAR, STMT_MULTI_ANSWER, attempt2_runner=lambda s: self.fail('no attempt 2'),
            stage=_clean_stage(tokens=700, source=CODE_LINEAR.encode()), sandbox_runner=boom)
        self.assertEqual(res['reason'], 'unsupported_grammar')
        self.assertEqual(res['v1']['reason'], 'not_triggered')

    def test_primary_caps_and_exact_submitted_bytes_precede_ollama(self):
        for overrides, reason in (({'actions': 4}, 'action_limit'), ({'elapsed_seconds': 45.01}, 'local_deadline'),
                                  ({'truncated': True}, 'truncation'), ({'error_category': 'x'}, 'local_error')):
            with self.subTest(reason=reason):
                source = CODE_LINEAR.encode()
                with patch.object(vl, 'run_sandbox_batch') as sandbox:
                    res = vl.run_tier2_diff_verification(
                        source, STMT_SINGLE_INT, stage=_clean_stage(source=source, **overrides),
                        attempt2_runner=lambda _: self.fail('unexpected Attempt 2'))
                self.assertEqual(res['reason'], f'not_tier2_eligible:{reason}')
                sandbox.assert_not_called()
        with patch.object(vl, 'run_sandbox_batch') as sandbox:
            res = vl.run_tier2_diff_verification(
                CODE_LINEAR.encode(), STMT_SINGLE_INT, stage=_clean_stage(source=b'print(1)\n'),
                attempt2_runner=lambda _: self.fail('unexpected Attempt 2'))
        self.assertEqual(res['reason'], 'not_tier2_eligible:submission_hash_mismatch')
        sandbox.assert_not_called()

    def _a2(self, **overrides):
        source = b'print(int(input()) * 2)\n'
        return {'accepted': True, 'source': source, 'source_sha256': sha256_bytes(source), 'gpu_seconds': 4.7,
                'wall_seconds': 31.0, 'coding_seconds': 4.9, 'outer_wall_seconds': 31.0, 'actions': 2,
                'repairs': 0, 'first_reply_tokens': 410} | overrides

    def _match8(self):
        return lambda cands, inps, **kw: {
            'ok': True, 'status': 'passed', 'exec_seconds': 0.2, 'max_case_exec_seconds': 0.03,
            'container_overhead_seconds': 0.2, 'outer_wall_seconds': 0.4, 'inner_wall_seconds': 0.2,
            'diff_matches': 8, 'diff_total': 8, 'runs': [], 'error': None}

    def test_fast_attempt2_survives_container_latency_under_the_coding_clock(self):
        # abc357_d shape: 4.7 s of GPU work, 4.9 s coding clock, but 31 s outer wall because of Docker start-up.
        res = vl.run_tier2_diff_verification(
            CODE_LINEAR, STMT_SINGLE_INT, attempt2_runner=lambda s: self._a2(),
            stage=_clean_stage(tokens=600, source=CODE_LINEAR.encode()), sandbox_runner=self._match8())
        self.assertEqual(res['decision'], 'accept')
        self.assertAlmostEqual(res['attempt2_coding_s'], 4.9)
        self.assertAlmostEqual(res['attempt2_outer_wall_s'], 31.0)
        self.assertAlmostEqual(res['attempt2_gpu_s'], 4.7)

    def test_coding_clock_and_outer_cap_are_enforced_separately(self):
        for override, reason in (({'coding_seconds': 15.01}, 'coding_clock_limit'),
                                 ({'outer_wall_seconds': 45.01, 'wall_seconds': 45.01}, 'outer_wall_limit'),
                                 ({'first_reply_tokens': 1025}, 'attempt_limits'), ({'actions': 4}, 'attempt_limits'),
                                 ({'source_sha256': 'f' * 64}, 'submission_hash_mismatch')):
            with self.subTest(reason=reason):
                res = vl.run_tier2_diff_verification(
                    CODE_LINEAR, STMT_SINGLE_INT, attempt2_runner=lambda s: self._a2(**override),
                    stage=_clean_stage(tokens=600, source=CODE_LINEAR.encode()), sandbox_runner=self._match8())
                self.assertEqual(res['reason'], f'attempt2_rejected:{reason}')
                self.assertEqual(res['decision'], 'escalate')
        self.assertEqual(vl.ATTEMPT2_LIMITS['max_seconds'], 15.0)
        self.assertEqual(vl.ATTEMPT2_LIMITS['outer_wall_seconds'], 45.0)
        res = vl.run_tier2_diff_verification(
            CODE_LINEAR, STMT_SINGLE_INT, attempt2_runner=lambda s: self._a2(coding_seconds=15.0, outer_wall_seconds=45.0),
            stage=_clean_stage(tokens=600, source=CODE_LINEAR.encode()), sandbox_runner=self._match8())
        self.assertEqual(res['decision'], 'accept')  # inclusive limits


def _policy_caps_documented():
    return policies.OUTER_WALL_CAPS


class CodingClockPolicyConstantsTest(unittest.TestCase):
    def test_outer_caps_match_the_plan_and_sit_outside_hashed_definitions(self):
        caps = policies.OUTER_WALL_CAPS
        self.assertEqual((caps['attempt2']['coding_seconds'], caps['attempt2']['outer_wall_seconds']), (15.0, 45.0))
        self.assertEqual((caps['g3_assisted']['coding_seconds'], caps['g3_assisted']['outer_wall_seconds']), (30.0, 60.0))
        self.assertEqual((caps['repair']['coding_seconds'], caps['repair']['outer_wall_seconds']), (45.0, 75.0))
        d = policies.H2_POLICY_DEFINITIONS['H-AR-Verify-Gated']
        self.assertEqual(d['verification']['v2_tier2_diff']['attempt2_max_seconds'], 15.0)
        self.assertEqual(d['reasoning_assist']['g3_assisted_max_seconds'], 30.0)
        self.assertEqual(d['reasoning_assist']['repair_max_seconds'], 45.0)


if __name__ == '__main__':
    unittest.main()
