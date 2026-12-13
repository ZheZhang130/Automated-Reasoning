"""Unit and runner-integration tests for H2 local executable verification (V1, V2, and AST ablation)."""
import contextlib
import importlib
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

        fake_v3 = SimpleNamespace(**(vars(runtime.v3) | {'isolation_preflight': lambda *_: {'image_id': 'fake'}}))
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


if __name__ == '__main__':
    unittest.main()
