"""Separately versioned interface sensitivity probe ``lb-v1``: a content-free loop breaker.

Motivation
----------
In live host-C runs and in the G-sham control, the 9B coding model frequently enters
identical-rewrite loops (re-emitting a byte-identical assistant response, or rewriting
``/workspace/solution.py`` to bytes that already failed the public tests) until the action
limit is reached. Frontier arms (G-replan, G-refresh, G-diagnosis) escaped these loops.

``LoopBreaker`` isolates *pure, content-free loop breaking* at the agent-computer interface:
no task content, no frontier model, no extra Docker snapshots, and no budget or counter
resets.

Policy (``lb-v1``)
------------------
After each executed agent step, a loop event is recorded if either:

(a) ``identical_response``: the current assistant response text is byte-identical to the
    immediately previous executed assistant response (non-empty exact string match); or
(b) ``failed_hash_rewrite``: the step was a write to ``/workspace/solution.py`` (not a
    recognized public-test command), and the resulting snapshot sha256 from
    ``env.evidence[-1]['source_sha256']`` equals a candidate hash that has already failed
    the public tests in this attempt (from delivered ``candidate_failure`` entries in
    ``attempts``).

On a loop event, at most ``MAX_DELIVERIES`` (3) times per attempt (and only while at least
one local action remains and no other harness message was already delivered on the same
step), ONE fixed, content-free user message (``NOTE_TEXT``) is appended immediately after
the step's observation. Before the first loop event nothing is injected, so the trajectory
prefix is byte-identical to live C.
"""
import re

from guided_agent.common import sha256_text, utc_now

INTERFACE_ID = 'lb-v1'
MAX_DELIVERIES = 3
NOTE_TEXT = (
    '[Harness note] Your last action repeated an earlier one (an identical response, or a program '
    'identical to one that already failed the public tests). Repeating it cannot change the result. '
    'Make a concrete, different change to /workspace/solution.py, then run python -I /public/check.py '
    'as a separate command.'
)
NOTE_SHA256 = sha256_text(NOTE_TEXT)

_UNSET = object()
_SOL = r"""['"]?(?:/workspace/|\./)?solution\.py['"]?"""
_END = r'(?=$|[\s;&|<>)\]])'
_WRITE_PATTERNS = (
    # Shell redirections: > /workspace/solution.py, >> solution.py, 1> /workspace/solution.py, >| ...
    re.compile(rf'(?:^|[\s;&|(])(?:1?>>?\|?)\s*{_SOL}{_END}'),
    # tee targeting solution.py
    re.compile(rf'\btee\b[^\n;|&]*\s{_SOL}{_END}'),
    # cp / mv / install whose target argument is solution.py
    re.compile(rf'\b(?:cp|mv|install)\b[^\n;|&]*\s{_SOL}{_END}'),
    # In-place sed / perl edits of solution.py
    re.compile(rf'\b(?:sed|perl)\b[^\n;|&]*\s-[^\s]*i[^\n;|&]*\s{_SOL}{_END}'),
    # Inline Python file writes: open('/workspace/solution.py', 'w') or Path(...).write_text(...)
    re.compile(r"""open\s*\(\s*['"](?:/workspace/|\./)?solution\.py['"]\s*,\s*['"][wax]"""),
    re.compile(r"""['"](?:/workspace/|\./)?solution\.py['"]\s*\)\s*\.write_(?:text|bytes)\s*\("""),
)


def is_solution_write(command):
    """Return True iff ``command`` appears to write or modify ``/workspace/solution.py``."""
    if not isinstance(command, str) or not command.strip():
        return False
    return any(pattern.search(command) for pattern in _WRITE_PATTERNS)


def failed_public_hashes(attempts):
    """Extract known failed candidate sha256 hashes from delivered public-test attempts."""
    out = set()
    for attempt in attempts or ():
        if not attempt.get('delivered', True):
            continue
        status = (attempt.get('result') or {}).get('status')
        sha = attempt.get('source_sha256')
        if status == 'candidate_failure' and sha:
            out.add(sha)
    return out


class LoopBreaker:
    """Content-free, bounded loop-breaking harness note injector (``lb-v1``)."""

    def __init__(self, *, max_deliveries=MAX_DELIVERIES, note=NOTE_TEXT):
        if not isinstance(max_deliveries, int) or isinstance(max_deliveries, bool) or max_deliveries < 0:
            raise ValueError(f'max_deliveries must be a non-negative int, got {max_deliveries!r}')
        if not isinstance(note, str) or not note.strip():
            raise ValueError('note must be a non-empty string')
        self.interface = INTERFACE_ID
        self.max_deliveries = max_deliveries
        self.note = note
        self.note_sha256 = sha256_text(note)
        self._step = 0
        self._prev_response = None
        self._prev_response_sha256 = None
        self.events = []
        self.deliveries = []

    def observe_step(self, *, assistant_content, command=None, source_sha256=None, recognized_public_test=False,
                     failed_hashes=(), action=None, actions_used=None, action_limit=None, suppress_delivery=False):
        """Inspect one completed step. Returns ``self.note`` if a harness note should be delivered, else ``None``."""
        self._step += 1
        step = self._step
        content = assistant_content if isinstance(assistant_content, str) else ''
        resp_sha = sha256_text(content) if content else None

        ident_resp = bool(content) and self._prev_response is not None and content == self._prev_response
        wrote_solution = (not recognized_public_test) and is_solution_write(command)
        failed_rewrite = wrote_solution and bool(source_sha256) and (source_sha256 in failed_hashes)

        prev_resp_sha = self._prev_response_sha256
        self._prev_response = content
        self._prev_response_sha256 = resp_sha

        if not ident_resp and not failed_rewrite:
            return None

        triggers = []
        if ident_resp:
            triggers.append('identical_response')
        if failed_rewrite:
            triggers.append('failed_hash_rewrite')
        kind = 'both' if len(triggers) == 2 else triggers[0]

        suppressed_reason = None
        if suppress_delivery:
            suppressed_reason = 'coincident_controller_delivery'
        elif len(self.deliveries) >= self.max_deliveries:
            suppressed_reason = 'delivery_cap'
        elif actions_used is not None and action_limit is not None and actions_used >= action_limit:
            suppressed_reason = 'no_local_budget'
        should_deliver = suppressed_reason is None

        event = {
            'step': step,
            'action': action,
            'kind': kind,
            'triggers': triggers,
            'response_sha256': resp_sha,
            'prev_response_sha256': prev_resp_sha,
            'source_sha256': source_sha256,
            'matched_failed_hash': source_sha256 if failed_rewrite else None,
            'delivered': should_deliver,
            'suppressed_reason': suppressed_reason,
            'message_index': None,
        }
        self.events.append(event)

        if not should_deliver:
            return None

        delivery = {
            'delivery_index': len(self.deliveries) + 1,
            'step': step,
            'action': action,
            'kind': kind,
            'triggers': triggers,
            'response_sha256': resp_sha,
            'source_sha256': source_sha256,
            'note_sha256': self.note_sha256,
            'message_index': None,
            'delivered_utc': utc_now(),
        }
        self.deliveries.append(delivery)
        return self.note

    def after_step(self, agent, message, *, attempts=(), evidence_event=_UNSET, suppress_delivery=False):
        """Hook called by ``FGAgent.execute_actions`` right after the step's observation is recorded."""
        env = agent.env
        budget = env.budget
        if evidence_event is _UNSET:
            ev = env.evidence[-1] if getattr(env, 'evidence', None) else None
        else:
            ev = evidence_event
        command = (ev or {}).get('command')
        source_sha256 = (ev or {}).get('source_sha256')
        recognized_public_test = bool((ev or {}).get('recognized_public_test'))
        action = (ev or {}).get('action', budget.actions)

        note = self.observe_step(
            assistant_content=message.get('content', '') if isinstance(message, dict) else '',
            command=command,
            source_sha256=source_sha256,
            recognized_public_test=recognized_public_test,
            failed_hashes=failed_public_hashes(attempts),
            action=action,
            actions_used=budget.actions,
            action_limit=budget.action_limit,
            suppress_delivery=suppress_delivery,
        )
        if note is None:
            return None

        delivery = self.deliveries[-1]
        added = agent.add_messages({
            'role': 'user',
            'content': note,
            'extra': {
                'interrupt_type': 'FG-lb',
                'interface': self.interface,
                'lb_delivery': delivery['delivery_index'],
                'lb_kind': delivery['kind'],
                'source_sha256': source_sha256,
            },
        })
        msg_idx = len(agent.messages) - 1
        delivery['message_index'] = msg_idx
        self.events[-1]['message_index'] = msg_idx
        return added

    def summary(self):
        """JSON-serializable summary stored at ``result.json['lb']``."""
        first_event = self.events[0] if self.events else None
        first_delivery = self.deliveries[0] if self.deliveries else None
        return {
            'enabled': True,
            'interface': self.interface,
            'max_deliveries': self.max_deliveries,
            'note_sha256': self.note_sha256,
            'steps_observed': self._step,
            'events_detected': len(self.events),
            'deliveries_count': len(self.deliveries),
            'delivered': bool(self.deliveries),
            'first_event_step': first_event['step'] if first_event else None,
            'first_event_action': first_event['action'] if first_event else None,
            'first_event_kind': first_event['kind'] if first_event else None,
            'first_delivery_step': first_delivery['step'] if first_delivery else None,
            'first_delivery_action': first_delivery['action'] if first_delivery else None,
            'first_delivery_message_index': first_delivery['message_index'] if first_delivery else None,
            'events_by_kind': {
                k: sum(e['kind'] == k for e in self.events)
                for k in ('identical_response', 'failed_hash_rewrite', 'both')
            },
            'events': list(self.events),
            'deliveries': list(self.deliveries),
        }
