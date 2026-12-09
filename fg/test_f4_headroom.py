"""Offline tests for fg.f4_headroom (no Docker, no API)."""

import unittest

from guided_agent.common import sha256_bytes

from fg import f4_headroom as h


def _gate(label, reason=None):
    return {'label': label, 'reason': reason, 'primary': h.primary_component(label, reason), 'components': []}


class HeredocParse(unittest.TestCase):
    def test_quoted_heredoc_bytes(self):
        cmd = "cat > /workspace/solution.py << 'PY'\nprint(1)\n  x = '$HOME'\nPY"
        (op, body, quoted), = h.parse_solution_writes(cmd)
        self.assertEqual(op, '>')
        self.assertTrue(quoted)
        self.assertEqual(body, b"print(1)\n  x = '$HOME'\n")

    def test_redirect_after_heredoc_and_append(self):
        cmd = "cat <<'EOF' >> /workspace/solution.py\na\nEOF\npython -I /public/check.py"
        (op, body, _), = h.parse_solution_writes(cmd)
        self.assertEqual((op, body), ('>>', b'a\n'))

    def test_other_files_and_dash_ignored_or_stripped(self):
        self.assertEqual(h.parse_solution_writes("cat > /tmp/in.txt <<'X'\n1 2\nX"), [])
        (op, body, _), = h.parse_solution_writes("cat > solution.py <<-PY\n\tline\n\tPY")
        self.assertEqual(body, b'line\n')

    def test_unterminated_heredoc_takes_rest(self):
        (_, body, _), = h.parse_solution_writes("cat > /workspace/solution.py <<'PY'\nx=1")
        self.assertEqual(body, b'x=1\n')


class RunAnalysis(unittest.TestCase):
    def _cand(self, seq, action, sha, public_pass, repairs_used=0):
        return {'seq': seq, 'action': action, 'sha256': sha, 'public_pass': public_pass,
                'public_verdict': None if public_pass else 'WA', 'repairs_used': repairs_used,
                'actions_left': 20 - action, 'repairs_left': 3 - repairs_used, 'elapsed_s': 10.0 * seq}

    def test_novel_flag_and_reactive(self):
        cands = [self._cand(1, 2, 'a', False), self._cand(2, 4, 'b', True, 1), self._cand(3, 6, 'c', True, 1)]
        gates = {'a': _gate('BOUNDED_ORACLE_MISMATCH'), 'b': _gate('PASS'), 'c': _gate('STRESS_FAILURE', 'timeout')}
        a = h.analyze_run({'candidates': cands, 'final': {'sha256': 'c', 'present': True},
                           'hidden': {'status': 'candidate_failure', 'passed': 3, 'total': 9}}, gates)
        self.assertEqual(a['first_flag']['action'], 2)
        self.assertFalse(a['first_flag']['public_pass'])
        self.assertEqual(a['first_novel_flag']['action'], 6)
        self.assertEqual(a['first_novel_flag']['primary'], 'stress')
        self.assertTrue(a['first_novel_flag']['can_act'])
        self.assertIsNone(a['first_novel_semantic_flag'])
        self.assertFalse(a['reactive_f3_flag'])  # first public pass ('b') gates PASS
        self.assertFalse(a['hidden_pass'])

    def test_exit_component_and_budget(self):
        self.assertEqual(h.primary_component('VERIFIED_PROPERTY_VIOLATION', 'runtime_error'), 'exit')
        self.assertEqual(h.primary_component('VERIFIED_PROPERTY_VIOLATION', 'property'), 'property')
        c = self._cand(1, 19, 'x', True, 3)
        a = h.analyze_run({'candidates': [c], 'final': {'sha256': 'x', 'present': True}, 'hidden': {'status': 'pass'}},
                          {'x': _gate('VERIFIED_PROPERTY_VIOLATION', 'property')})
        self.assertFalse(a['first_novel_flag']['can_act'])  # 1 action and 0 repair groups left
        self.assertTrue(a['reactive_f3_flag'])

    def test_summary_dedup_and_safety(self):
        def row(rid, task, seed, hidden_pass, final_label, cands, dup=None):
            gates = {c['sha256']: _gate(lbl) for c, lbl in cands}
            fsha = cands[-1][0]['sha256']
            gates.setdefault(fsha, _gate(final_label))
            run = {'candidates': [c for c, _ in cands], 'final': {'sha256': fsha, 'present': True},
                   'hidden': {'status': 'pass' if hidden_pass else 'candidate_failure', 'passed': 1, 'total': 2}}
            a = h.analyze_run(run, gates)
            return {'run_id': rid, 'task': task, 'seed': seed, 'state': f'{task}@{seed}', 'batch': 'b',
                    'exit_status': 'submitted', 'candidates': run['candidates'], 'final': run['final'], 'a': a,
                    'duplicate_of': dup}
        r1 = row('r1', 't1', 1, False, 'BOUNDED_ORACLE_MISMATCH', [(self._cand(1, 2, 'p', True), 'BOUNDED_ORACLE_MISMATCH')])
        r1dup = row('r1d', 't1', 1, False, 'BOUNDED_ORACLE_MISMATCH',
                    [(self._cand(1, 2, 'p', True), 'BOUNDED_ORACLE_MISMATCH')], dup='r1')
        r2 = row('r2', 't1', 2, True, 'PASS', [(self._cand(1, 2, 'q', False), 'PASS'),
                                               (self._cand(2, 4, 'r', True, 1), 'VERIFIED_PROPERTY_VIOLATION'),
                                               (self._cand(3, 6, 's', True, 1), 'PASS')])
        s = h.summarize([r1, r1dup, r2])
        self.assertEqual((s['unique_states'], s['hidden_fail'], s['hidden_pass']), (2, 1, 1))
        self.assertEqual(s['reach']['all_hidden_fail']['final_semantic'], 1)
        self.assertEqual(len(s['plausible_changes']), 1)
        self.assertEqual(s['redundancy']['public_failing_candidates'], {'pass': 1, 'total': 1})
        self.assertEqual(s['safety']['final_flagged'], 0)
        self.assertEqual(s['safety']['intermediate']['public_pass_semantic_final_clean'], 1)

    def test_sha_helper_consistency(self):
        body = h.parse_solution_writes("cat > /workspace/solution.py <<'PY'\nprint(2)\nPY")[0][1]
        self.assertEqual(sha256_bytes(body), sha256_bytes(b'print(2)\n'))


if __name__ == '__main__':
    unittest.main()
