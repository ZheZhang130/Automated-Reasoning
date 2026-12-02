"""Offline unit tests (no GPU, no network, no Docker) for interface ``lb-v1`` (``fg.interface_lb``)."""
import hashlib
import tempfile
import time
import unittest
from pathlib import Path

from fg import interface_lb, runner_fg


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _attempt(sha, status='candidate_failure', delivered=True):
    return {'seq': 1, 'delivered': delivered, 'source_sha256': sha, 'result': {'status': status}}


class FakeBudget:
    def __init__(self, actions=1, action_limit=20, repairs=0, repair_limit=3):
        self.actions, self.action_limit = actions, action_limit
        self.repairs, self.repair_limit = repairs, repair_limit


class FakeEnv:
    def __init__(self):
        self.budget = FakeBudget()
        self.deadline = time.monotonic() + 500
        self.evidence = []


class FakeAgent:
    def __init__(self):
        self.env = FakeEnv()
        self.messages = []
        self._start_time = time.time()

    def add_messages(self, *messages):
        self.messages.extend(messages)
        return list(messages)


class LoopBreakerTests(unittest.TestCase):
    def test_is_solution_write(self):
        positives = [
            "cat > /workspace/solution.py <<'PY'\nprint(0)\nPY",
            "cat >/workspace/solution.py << 'EOF'\nprint(0)\nEOF",
            "cat <<'PY' > /workspace/solution.py\nprint(0)\nPY",
            'cat >> solution.py <<PY\nprint(1)\nPY',
            'echo "print(0)" > ./solution.py',
            'tee /workspace/solution.py <<PY\nprint(0)\nPY',
            'cp /workspace/tmp.py /workspace/solution.py',
            'mv /tmp/draft.py solution.py',
            "sed -i 's/0/1/' /workspace/solution.py",
            "python3 -c \"open('/workspace/solution.py', 'w').write('print(1)\\n')\"",
            "python3 -c \"from pathlib import Path; Path('/workspace/solution.py').write_text('x')\"",
        ]
        for cmd in positives:
            self.assertTrue(interface_lb.is_solution_write(cmd), f'expected write: {cmd!r}')

        negatives = [
            'python -I /public/check.py',
            'cat /workspace/solution.py',
            'python -I /workspace/solution.py < /tmp/in.txt',
            'python3 /workspace/solution.py > /tmp/out.txt',
            "cat > /workspace/debug.py <<'PY'\nprint(0)\nPY",
            "cat > /workspace/solution.py.bak <<'PY'\nprint(0)\nPY",
            "cat > /workspace/my_solution.py <<'PY'\nprint(0)\nPY",
            'ls -la /workspace',
            'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT',
            '',
            None,
        ]
        for cmd in negatives:
            self.assertFalse(interface_lb.is_solution_write(cmd), f'expected non-write: {cmd!r}')

    def test_failed_public_hashes_filters_correctly(self):
        attempts = [
            _attempt('h_fail_1', status='candidate_failure', delivered=True),
            _attempt('h_pass', status='pass', delivered=True),
            _attempt('h_infra', status='infrastructure_error', delivered=False),
            _attempt('h_undelivered', status='candidate_failure', delivered=False),
            _attempt(None, status='candidate_failure', delivered=True),
            _attempt('h_fail_2', status='candidate_failure', delivered=True),
        ]
        self.assertEqual(interface_lb.failed_public_hashes(attempts), {'h_fail_1', 'h_fail_2'})

    def test_no_firing_before_first_loop(self):
        lb = interface_lb.LoopBreaker()
        h1, h2, h3 = _sha('bad1'), _sha('bad2'), _sha('good')
        failed = set()

        self.assertIsNone(lb.observe_step(
            assistant_content='write 1', command="cat > /workspace/solution.py <<'PY'\nbad1\nPY",
            source_sha256=h1, recognized_public_test=False, failed_hashes=failed, action=1))
        failed.add(h1)
        self.assertIsNone(lb.observe_step(
            assistant_content='test 1', command='python -I /public/check.py',
            source_sha256=h1, recognized_public_test=True, failed_hashes=failed, action=2))
        # Read-only inspection right after failure keeps source_sha256=h1, must NOT fire.
        self.assertIsNone(lb.observe_step(
            assistant_content='inspect', command='cat /public/check.py',
            source_sha256=h1, recognized_public_test=False, failed_hashes=failed, action=3))
        self.assertIsNone(lb.observe_step(
            assistant_content='write 2', command="cat > /workspace/solution.py <<'PY'\nbad2\nPY",
            source_sha256=h2, recognized_public_test=False, failed_hashes=failed, action=4))
        failed.add(h2)
        self.assertIsNone(lb.observe_step(
            assistant_content='test 2', command='python -I /public/check.py',
            source_sha256=h2, recognized_public_test=True, failed_hashes=failed, action=5))
        self.assertIsNone(lb.observe_step(
            assistant_content='write 3', command="cat > /workspace/solution.py <<'PY'\ngood\nPY",
            source_sha256=h3, recognized_public_test=False, failed_hashes=failed, action=6))

        s = lb.summary()
        self.assertEqual(s['steps_observed'], 6)
        self.assertEqual(s['events_detected'], 0)
        self.assertEqual(s['deliveries_count'], 0)
        self.assertFalse(s['delivered'])
        self.assertIsNone(s['first_event_step'])

    def test_detector_a_identical_consecutive_response(self):
        lb = interface_lb.LoopBreaker()
        h = _sha('untested')
        cmd = "cat > /workspace/solution.py <<'PY'\nuntested\nPY"
        resp = "Let me write it.\n```mswea_bash_command\n" + cmd + "\n```"

        # First emission never fires.
        self.assertIsNone(lb.observe_step(
            assistant_content=resp, command=cmd, source_sha256=h,
            recognized_public_test=False, failed_hashes=set(), action=1))
        # Single-byte difference (trailing space) does NOT fire detector (a).
        self.assertIsNone(lb.observe_step(
            assistant_content=resp + ' ', command=cmd, source_sha256=h,
            recognized_public_test=False, failed_hashes=set(), action=2))
        # Byte-identical to immediately previous response DOES fire detector (a).
        note = lb.observe_step(
            assistant_content=resp + ' ', command=cmd, source_sha256=h,
            recognized_public_test=False, failed_hashes=set(), action=3)
        self.assertEqual(note, interface_lb.NOTE_TEXT)
        self.assertEqual(len(lb.events), 1)
        self.assertEqual(lb.events[0]['kind'], 'identical_response')
        self.assertEqual(lb.events[0]['triggers'], ['identical_response'])
        self.assertEqual(lb.events[0]['step'], 3)
        self.assertIsNone(lb.events[0]['matched_failed_hash'])
        self.assertEqual(lb.events[0]['response_sha256'], lb.events[0]['prev_response_sha256'])

    def test_detector_b_failed_hash_rewrite_even_with_different_prose(self):
        lb = interface_lb.LoopBreaker()
        h_bad = _sha('print(0)\n')
        write_cmd = "cat > /workspace/solution.py <<'PY'\nprint(0)\nPY"

        # Step 1: initial write -> no failed hashes yet.
        self.assertIsNone(lb.observe_step(
            assistant_content='First try', command=write_cmd, source_sha256=h_bad,
            recognized_public_test=False, failed_hashes=set(), action=1))
        # Step 2: public test fails -> h_bad is now in failed_hashes. Must NOT fire on public test.
        self.assertIsNone(lb.observe_step(
            assistant_content='Run check', command='python -I /public/check.py', source_sha256=h_bad,
            recognized_public_test=True, failed_hashes={h_bad}, action=2))
        # Step 3: debug script write (not solution.py) -> must NOT fire.
        self.assertIsNone(lb.observe_step(
            assistant_content='Write debug', command="cat > /workspace/debug.py <<'PY'\nprint(1)\nPY",
            source_sha256=h_bad, recognized_public_test=False, failed_hashes={h_bad}, action=3))
        # Step 4: rewrite identical failed solution.py with completely different prose -> fires detector (b).
        note = lb.observe_step(
            assistant_content='I found the bug! Fixing it now.', command=write_cmd, source_sha256=h_bad,
            recognized_public_test=False, failed_hashes={h_bad}, action=4)
        self.assertEqual(note, interface_lb.NOTE_TEXT)
        self.assertEqual(len(lb.events), 1)
        ev = lb.events[0]
        self.assertEqual(ev['kind'], 'failed_hash_rewrite')
        self.assertEqual(ev['triggers'], ['failed_hash_rewrite'])
        self.assertEqual(ev['matched_failed_hash'], h_bad)
        self.assertEqual(ev['source_sha256'], h_bad)
        self.assertTrue(ev['delivered'])

    def test_no_firing_on_public_test_commands(self):
        lb = interface_lb.LoopBreaker()
        h_bad = _sha('print(0)\n')
        write_cmd = "cat > /workspace/solution.py <<'PY'\nprint(0)\nPY"

        self.assertIsNone(lb.observe_step(
            assistant_content='w1', command=write_cmd, source_sha256=h_bad,
            recognized_public_test=False, failed_hashes=set(), action=1))
        # Public test 1 fails; h_bad is already in failed_hashes when observe_step runs.
        self.assertIsNone(lb.observe_step(
            assistant_content='t1', command='python -I /public/check.py', source_sha256=h_bad,
            recognized_public_test=True, failed_hashes={h_bad}, action=2))
        # Rewrite h_bad -> fires detector (b).
        self.assertIsNotNone(lb.observe_step(
            assistant_content='w2', command=write_cmd, source_sha256=h_bad,
            recognized_public_test=False, failed_hashes={h_bad}, action=3))
        # Public test 2 on same failed hash -> must NOT fire.
        self.assertIsNone(lb.observe_step(
            assistant_content='t2', command='python -I /public/check.py', source_sha256=h_bad,
            recognized_public_test=True, failed_hashes={h_bad}, action=4))
        self.assertEqual(len(lb.events), 1)
        self.assertEqual(lb.events[0]['action'], 3)

    def test_both_detectors_produce_one_event_and_one_note(self):
        lb = interface_lb.LoopBreaker()
        h_bad = _sha('print(0)\n')
        write_cmd = "cat > /workspace/solution.py <<'PY'\nprint(0)\nPY"
        resp = 'Same rewrite response'

        self.assertIsNotNone(lb.observe_step(
            assistant_content=resp, command=write_cmd, source_sha256=h_bad,
            recognized_public_test=False, failed_hashes={h_bad}, action=3))
        note = lb.observe_step(
            assistant_content=resp, command=write_cmd, source_sha256=h_bad,
            recognized_public_test=False, failed_hashes={h_bad}, action=4)
        self.assertEqual(note, interface_lb.NOTE_TEXT)
        self.assertEqual(len(lb.events), 2)
        self.assertEqual(lb.events[1]['kind'], 'both')
        self.assertEqual(lb.events[1]['triggers'], ['identical_response', 'failed_hash_rewrite'])
        self.assertEqual(len(lb.deliveries), 2)

    def test_delivery_cap_of_three_records_all_events(self):
        lb = interface_lb.LoopBreaker(max_deliveries=3)
        cmd = 'ls'
        # Step 1 establishes baseline response.
        self.assertIsNone(lb.observe_step(assistant_content='repeat', command=cmd, action=1))
        delivered_flags = []
        for step_idx in range(2, 7):  # 5 loop events
            note = lb.observe_step(assistant_content='repeat', command=cmd, action=step_idx)
            delivered_flags.append(note is not None)
        self.assertEqual(delivered_flags, [True, True, True, False, False])
        s = lb.summary()
        self.assertEqual(s['events_detected'], 5)
        self.assertEqual(s['deliveries_count'], 3)
        self.assertEqual([e['suppressed_reason'] for e in s['events']],
                         [None, None, None, 'delivery_cap', 'delivery_cap'])

    def test_budget_exhausted_and_coincident_controller_suppress_delivery(self):
        lb = interface_lb.LoopBreaker()
        lb.observe_step(assistant_content='same', command='ls', action=1, actions_used=1, action_limit=20)
        # Coincident controller delivery suppresses LB delivery without consuming the cap.
        self.assertIsNone(lb.observe_step(
            assistant_content='same', command='ls', action=2, actions_used=2, action_limit=20,
            suppress_delivery=True))
        self.assertEqual(lb.events[-1]['suppressed_reason'], 'coincident_controller_delivery')
        self.assertEqual(len(lb.deliveries), 0)
        # No local action remaining suppresses LB delivery.
        self.assertIsNone(lb.observe_step(
            assistant_content='same', command='ls', action=20, actions_used=20, action_limit=20))
        self.assertEqual(lb.events[-1]['suppressed_reason'], 'no_local_budget')
        self.assertEqual(len(lb.deliveries), 0)
        self.assertEqual(len(lb.events), 2)

    def test_after_step_appends_message_and_preserves_counters(self):
        lb = interface_lb.LoopBreaker()
        agent = FakeAgent()
        h_bad = _sha('print(0)\n')
        write_cmd = "cat > /workspace/solution.py <<'PY'\nprint(0)\nPY"
        attempts = [_attempt(h_bad, status='candidate_failure', delivered=True)]

        agent.env.budget.actions = 3
        agent.env.budget.repairs = 1
        deadline_before = agent.env.deadline
        start_before = agent._start_time
        ev = {'command': write_cmd, 'action': 3, 'source_sha256': h_bad}
        agent.env.evidence.append(ev)
        agent.add_messages({'role': 'assistant', 'content': 'rewriting'}, {'role': 'user', 'content': '<returncode>0</returncode>'})

        added = lb.after_step(agent, {'role': 'assistant', 'content': 'rewriting'},
                              attempts=attempts, evidence_event=ev)
        self.assertEqual(len(added), 1)
        self.assertEqual(len(agent.messages), 3)
        msg = agent.messages[-1]
        self.assertEqual(msg['role'], 'user')
        self.assertEqual(msg['content'], interface_lb.NOTE_TEXT)
        self.assertEqual(msg['extra']['interrupt_type'], 'FG-lb')
        self.assertEqual(msg['extra']['interface'], 'lb-v1')
        self.assertEqual(lb.deliveries[0]['message_index'], 2)
        self.assertEqual(lb.events[0]['message_index'], 2)
        # Counters and clocks are untouched.
        self.assertEqual(agent.env.budget.actions, 3)
        self.assertEqual(agent.env.budget.repairs, 1)
        self.assertEqual(agent.env.deadline, deadline_before)
        self.assertEqual(agent._start_time, start_before)
        format_errors = sum(m.get('extra', {}).get('interrupt_type') == 'FormatError' for m in agent.messages)
        self.assertEqual(format_errors, 0)

    def test_runner_arms_and_build_hooks(self):
        self.assertEqual(runner_fg.ARMS['C'], (None, None, False))
        self.assertEqual(runner_fg.ARMS['C+LB'], (None, None, True))
        self.assertEqual(runner_fg.ARMS['G-sham+LB'], (None, 'sham', True))
        tmp = Path(tempfile.mkdtemp())
        g_c, ctrl_c, lb_c = runner_fg._build_hooks({'arm': 'C'}, tmp, tmp / 'c', 'stmt', 'plan', 't')
        self.assertEqual((g_c, ctrl_c, lb_c), (None, None, None))
        g_lb, ctrl_lb, lb_obj = runner_fg._build_hooks({'arm': 'C+LB'}, tmp, tmp / 'clb', 'stmt', 'plan', 't')
        self.assertIsNone(g_lb)
        self.assertIsNone(ctrl_lb)
        self.assertIsInstance(lb_obj, interface_lb.LoopBreaker)
        self.assertEqual(lb_obj.interface, 'lb-v1')
        g_gs, ctrl_gs, lb_gs = runner_fg._build_hooks({'arm': 'G-sham+LB'}, tmp, tmp / 'gslb', 'stmt', 'plan', 't')
        self.assertIsNone(g_gs)
        self.assertEqual(ctrl_gs.mode, 'sham')
        self.assertIsInstance(lb_gs, interface_lb.LoopBreaker)


if __name__ == '__main__':
    unittest.main()
