"""Condition F4 (FG4): statement-only executable specification feedback inside the local agent's check loop.

Arms (``fg/docs/fg4/01_DESIGN_PREREG.md`` section 2; implementation notes ``02_F4_IMPLEMENTATION.md``):

* ``F4-tdd``     - on every recognized public check, after the public judge, the frozen F3 gate runs on the same bytes
  (memoized by sha256).  Public PASS + gate label VERIFIED_PROPERTY_VIOLATION / BOUNDED_ORACLE_MISMATCH /
  STRESS_FAILURE -> ONE compact witness section is appended and the agent-visible check fails (returncode 1).
  Public FAIL -> one tiny semantic witness is appended only if the gate has one (returncode stays 1).
* ``F4-stress``  - same hook and caps, but only stress timeout/crash feedback and only after a public pass; the
  stress result is read from the gate's own ``stress_failure`` field, so a tiny-input failure never hides it.
* ``F4-tdd-esc`` - ``F4-tdd`` until a public-passing candidate still fails the gate after the agent already received
  >= 1 spec report on a public-passing candidate; then ONE ``F3-review-v1`` review (F3 machinery, KEEP delivers
  nothing) replaces that report and is delivered as a pending message on the next turn (as in F3).

Invariants: the spec is the shared ``F3-spec-v1`` bundle/bank (``f3_specs.F3LazySpec``, lazily resolved at the first
check with runnable bytes); ``Budget.tested`` always receives the PUBLIC returncode (the runner keeps it); with no
report the check output is byte-identical to C's; <= 3 spec reports per run; no repeated (candidate, witness) report;
stress inputs are never shown in full; spec code, references and banks never enter the workspace (only the tiny
witness input under ``/workspace/.verify/``); hidden data is never read.  Spec, gate and review wall time is excluded
from the local clock by the runner (deadline and agent start move forward by the hook's wall time).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from guided_agent.common import sha256_bytes, sha256_text, utc_now, write_json

from . import f3_augment
from . import f3_gate
from . import f3_specs

F4_ARMS = {'F4-tdd': 'tdd', 'F4-stress': 'stress', 'F4-tdd-esc': 'tdd-esc'}
F4_MODES = tuple(F4_ARMS.values())
MAX_SPEC_REPORTS = 3
MAX_GATE_RUNS = 12            # bounds excluded wall time per run (distinct candidates gated)
OBS_LIMIT = 6000              # the frozen observation template shows output[:6000]
SEMANTIC_LABELS = frozenset({'VERIFIED_PROPERTY_VIOLATION', 'BOUNDED_ORACLE_MISMATCH'})
TDD_PASS_LABELS = SEMANTIC_LABELS | {'STRESS_FAILURE'}
ESC_PROMPT_ID = 'F3-review-v1'
ESC_MODE = 'verify'
WITNESS_FILE = 'f4_witness.in'
RANK = {'clean': 0, 'unchecked': 0, 'stress': 1, 'semantic': 2}
DEFAULT_MAX_WAIT_SECONDS = (2 * f3_specs.DEFAULT_F3_SPEC_TIMEOUT + MAX_GATE_RUNS * 45)

# ---------------------------------------------------------------------------------------------- templates (frozen)
HEADER = '[Extra check generated from the problem statement: NOT PASSED]'
INTRO_PASS = ('The public tests passed, but one extra test generated from the problem statement alone (not a hidden '
              'test) failed, so this check is reported as not passed.')
INTRO_FAIL = 'One extra test generated from the problem statement alone (not a hidden test) also fails:'
TAIL = ('These generated tests may themselves be wrong; compare with the statement. Fix the program, then run '
        'python -I /public/check.py again.')
TEMPLATES = {'header': HEADER, 'intro_pass': INTRO_PASS, 'intro_fail': INTRO_FAIL, 'tail': TAIL}
TEMPLATES_SHA256 = sha256_text(json.dumps(TEMPLATES, sort_keys=True))

MAX_INPUT_LINES, MAX_INPUT_CHARS = 8, 400
MAX_OUT_LINES, MAX_OUT_CHARS = 6, 300
MAX_HEAD_CHARS = 120


def _clip_block(text: str | None, max_lines: int, max_chars: int) -> str:
    s = '' if text is None else str(text)
    s = s.replace('\r\n', '\n').rstrip('\n')
    lines = s.split('\n')
    cut = len(lines) > max_lines or len(s) > max_chars
    s = '\n'.join(lines[:max_lines])
    if len(s) > max_chars:
        s = s[:max_chars]
    if cut:
        s += f'\n[... shortened: {len(lines)} lines, {len((text or ""))} chars in total ...]'
    return s if s.strip() else '(empty)'


def _observed(w: dict) -> str:
    kind = w.get('kind')
    if kind == 'timeout':
        return '(no output: the program did not finish within the time limit)'
    if kind == 'runtime_error':
        tail = [x for x in (w.get('stderr_tail') or '').strip().splitlines() if x.strip()]
        return '(runtime error) ' + (tail[-1][:200] if tail else 'no stderr')
    return _clip_block(w.get('candidate_output'), MAX_OUT_LINES, MAX_OUT_CHARS)


def _head(text: str | None) -> str:
    first = (text or '').split('\n', 1)[0]
    return first[:MAX_HEAD_CHARS] + (' ...' if len(first) > MAX_HEAD_CHARS else '')


def witness_from_gate(gate: dict, *, mode: str, public_status: str) -> dict | None:
    """The single witness the arm may show for this gate result (or None).  Pure (unit-tested)."""
    label = gate.get('label')
    if mode == 'stress':
        if public_status != 'pass':
            return None
        sf = gate.get('stress_failure')
        return {'kind': 'stress', 'stress': sf} if sf else None
    if public_status == 'pass':
        if label in SEMANTIC_LABELS and gate.get('witness'):
            w = gate['witness']
            return {'kind': 'semantic' if w.get('input') is not None else 'stress_property', 'w': w,
                    'label': label}
        if label == 'STRESS_FAILURE' and gate.get('witness'):
            return {'kind': 'stress', 'stress': gate['witness']}
        return None
    w = gate.get('witness') or {}
    if label in SEMANTIC_LABELS and isinstance(w.get('input'), str):
        return {'kind': 'semantic', 'w': w, 'label': label}
    return None


def witness_key(wit: dict) -> str:
    if wit['kind'] == 'semantic':
        blob = ['small', wit['w'].get('input')]
    else:
        s = wit.get('stress') or wit.get('w') or {}
        blob = [wit['kind'], s.get('input_bytes'), s.get('input_head'), s.get('kind')]
    return sha256_text(json.dumps(blob))


def component(wit: dict) -> str:
    if wit['kind'] == 'stress':
        return 'stress:' + str((wit.get('stress') or {}).get('kind'))
    w = wit['w']
    ids = [pid for pid, _ in w.get('violations') or []]
    if wit['kind'] == 'stress_property':
        return 'stress:' + (ids[0] if ids else 'property')
    if w.get('kind') == 'oracle_mismatch':
        return 'reference'
    return ids[0] if ids else str(w.get('kind'))


def render_report(wit: dict, *, public_status: str, judge_time_limit_s: float = f3_gate.DEFAULT_JUDGE_TIME_LIMIT
                  ) -> tuple[str, dict[str, bytes]]:
    """Agent-visible section (<= ~25 lines) + workspace files (tiny witness input only)."""
    lines = [HEADER, INTRO_PASS if public_status == 'pass' else INTRO_FAIL]
    files: dict[str, bytes] = {}
    if wit['kind'] == 'semantic':
        w = wit['w']
        inp = w.get('input') or ''
        if len(inp) <= f3_specs.SMALL_INPUT_LIMIT:
            files[WITNESS_FILE] = inp.encode('utf-8')
        lines.append(f'Input (also saved as /workspace/.verify/{WITNESS_FILE}):')
        lines.append(_clip_block(inp, MAX_INPUT_LINES, MAX_INPUT_CHARS))
        lines.append("Your program's output:")
        lines.append(_observed(w))
        viols = list(w.get('violations') or [])[:1]
        for pid, why in viols:
            text = f3_gate.EXIT_PROPERTY_TEXT if pid == f3_gate.EXIT_PROPERTY_ID else (w.get('properties') or {}).get(
                pid, '')
            lines.append(f'Violated property {pid}: {text}'.rstrip())
            if why and pid != f3_gate.EXIT_PROPERTY_ID:
                lines.append(f'Checker message: {str(why)[:200]}')
        if w.get('expected_output') is not None and w.get('kind') == 'oracle_mismatch':
            lines.append('Expected output (from a brute-force reference written from the statement; may be wrong):')
            lines.append(_clip_block(w['expected_output'], MAX_OUT_LINES, MAX_OUT_CHARS))
    elif wit['kind'] == 'stress_property':
        w = wit['w']
        lines.append(f"Large valid input generated from the statement: {w.get('input_bytes')} bytes; "
                     f"first line: {_head(w.get('input_head'))}")
        lines.append("Your program's output (start): " + _head(w.get('candidate_output')))
        for pid, why in list(w.get('violations') or [])[:1]:
            lines.append(f"Violated property {pid}: {(w.get('properties') or {}).get(pid, '')}".rstrip())
            if why:
                lines.append(f'Checker message: {str(why)[:200]}')
    else:
        s = wit.get('stress') or {}
        lines.append(f"Large valid input generated from the statement: {s.get('input_bytes')} bytes; "
                     f"first line: {_head(s.get('input_head'))}")
        if s.get('kind') == 'timeout':
            limit = round(float(judge_time_limit_s) * f3_gate.TLE_MARGIN, 1)
            lines.append(f'Your program did not finish within about {limit} s on this input. Check the running time '
                         'against the constraints.')
        else:
            tail = [x for x in (s.get('stderr_tail') or '').strip().splitlines() if x.strip()]
            lines.append('Your program crashed on this input (runtime error): ' + (tail[-1][:200] if tail else
                                                                                      'no stderr'))
    lines.append(TAIL)
    return '\n'.join(lines), files


def compose_output(report: str, extra: str) -> str:
    """Public report + F4 section, keeping the section inside the agent-visible observation window."""
    if not extra:
        return report
    section = extra.strip()
    base = (report or '').rstrip()
    room = OBS_LIMIT - len(section) - 3
    if len(base) > room:
        marker = '\n[... public test report shortened to fit ...]'
        base = base[:max(0, room - len(marker))] + marker
    return base + '\n\n' + section + '\n'


def category(gate: dict | None, mode: str) -> str:
    if not gate:
        return 'unchecked'
    label = gate.get('label')
    if mode == 'stress':
        if gate.get('stress_failure'):
            return 'stress'
        return 'clean' if label in ('PASS',) or label in SEMANTIC_LABELS or label == 'STRESS_FAILURE' else 'unchecked'
    if label in SEMANTIC_LABELS:
        return 'semantic'
    if label == 'STRESS_FAILURE':
        return 'stress'
    return 'clean' if label == 'PASS' else 'unchecked'


# ---------------------------------------------------------------------------------------------- controller
class F4Controller:
    """Rides the runner's F2 hook points (deliver / on_public_result / finalize) plus one F4 call in _public_judge."""

    is_f4 = True
    is_f3 = False

    def __init__(self, *, arm: str, statement: str, plan_text: str, task_id: str, out_dir, spec=None,
                 bank: dict | None = None, provider=None, judge_time_limit_s: float = f3_gate.DEFAULT_JUDGE_TIME_LIMIT,
                 max_reports: int = MAX_SPEC_REPORTS, max_wait_seconds: int | None = None, docker_runner=None,
                 review_timeout: int = f3_augment.DEFAULT_F3_TIMEOUT):
        if arm not in F4_ARMS:
            raise ValueError(f'unknown F4 arm {arm!r}')
        if int(max_reports) != MAX_SPEC_REPORTS:
            raise ValueError('F4 allows exactly 3 spec reports per run (another cap needs a new labelled arm)')
        self.arm, self.mode = arm, F4_ARMS[arm]
        self.statement, self.plan_text, self.task_id = statement, plan_text or '', task_id
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.spec, self.bank = spec, bank
        self._bank_resolved = bank is not None or spec is None
        self.provider = provider if self.mode == 'tdd-esc' else None
        self.judge_time_limit_s = float(judge_time_limit_s)
        self.max_reports = int(max_reports)
        self.docker_runner = docker_runner
        base_wait = DEFAULT_MAX_WAIT_SECONDS if max_wait_seconds is None else int(max_wait_seconds)
        self.max_wait_seconds = base_wait + (int(review_timeout) if self.mode == 'tdd-esc' else 0)
        self.gates: dict[str, dict] = {}
        self.public_status: dict[str, str] = {}
        self.candidates: dict[str, bytes] = {}
        self.categories: dict[str, str] = {}
        self.labels: dict[str, str | None] = {}
        self.pass_order: list[str] = []
        self.reported: set[tuple[str, str]] = set()
        self.pass_reports = 0
        self.spec_closed = False
        self._pending: dict | None = None
        self._seq = 0
        self.observations: list[dict] = []
        self.hook_seconds = 0.0
        self.gate_seconds = 0.0
        self.spec_author_seconds = 0.0
        self.frontier_wait_seconds = 0.0
        self.post_run_seconds = 0.0
        self.usage_guidance: list[dict] = []
        self.record: dict = {
            'schema': 'csc2108-f4-record-v1', 'version': 'f4-v1', 'arm': arm, 'mode': self.mode, 'task_id': task_id,
            'spec_prompt_id': f3_specs.F3_SPEC_PROMPT_ID,
            'spec_prompt_sha256': f3_specs.SPEC_PROMPT_SHA256[f3_specs.F3_SPEC_PROMPT_ID],
            'templates_sha256': TEMPLATES_SHA256, 'max_reports': self.max_reports,
            'judge_time_limit_s': self.judge_time_limit_s,
            'esc_prompt_id': ESC_PROMPT_ID if self.mode == 'tdd-esc' else None,
            'esc_prompt_sha256': f3_augment.F3_PROMPT_SHA256[ESC_PROMPT_ID] if self.mode == 'tdd-esc' else None,
            'spec_telemetry': None, 'checks': [], 'reports': [], 'reports_delivered': 0, 'pass_reports': 0,
            'gate_runs': 0, 'escalation_point': None, 'escalation': None, 'acceptance': None, 'errors': [],
            'gate_seconds': 0.0, 'spec_author_seconds': 0.0, 'frontier_wait_seconds': 0.0, 'hook_seconds': 0.0,
            'cost_usd': 0.0, 'fresh_requests': 0, 'cache_hits': 0,
        }

    # -------------------------------------------------------------------------------- spec + gate
    def _resolve_bank(self):
        if self._bank_resolved:
            return self.bank
        self._bank_resolved = True
        t0 = time.monotonic()
        bank, tel = self.spec.resolve()
        self.record['spec_telemetry'] = tel
        self.spec_author_seconds = round(self.spec_author_seconds + (time.monotonic() - t0), 3)
        for u in tel.get('usage') or []:
            self.usage_guidance.append({'kind': 'f3-spec', **u})
        self.bank = bank
        return bank

    def _gate(self, source: bytes, sha: str) -> dict:
        if sha in self.gates:
            return self.gates[sha]
        if len(self.gates) >= MAX_GATE_RUNS:
            return {'label': None, 'reason': 'gate_cap', 'witness': None, 'stress_failure': None}
        bank = self._resolve_bank()
        g0 = time.monotonic()
        try:
            res = f3_gate.gate_one(source, bank, judge_time_limit_s=self.judge_time_limit_s, stress_policy='record',
                                   docker_runner=self.docker_runner)
        except Exception as exc:  # never break the run
            res = {'label': 'VERIFIER_ERROR', 'triggering': False, 'reason': f'{type(exc).__name__}: {exc}'[:300],
                   'witness': None, 'counts': {}, 'stress_failure': None}
        if bank is None and res.get('label') == 'NO_ADMITTED_CHECKS':
            res['reason'] = f"spec_{(self.record.get('spec_telemetry') or {}).get('status', 'missing')}"
        el = time.monotonic() - g0
        self.gate_seconds = round(self.gate_seconds + el, 3)
        res['wall_seconds'] = round(el, 3)
        self.gates[sha] = res
        self.record['gate_runs'] = len(self.gates)
        return res

    def _can_report(self) -> bool:
        return len(self.record['reports']) < self.max_reports and not self.spec_closed

    @staticmethod
    def _budget(budget, deadline) -> dict:
        if budget is None:
            return {}
        used, limit = getattr(budget, 'actions', None), getattr(budget, 'action_limit', None)
        left = max(0, int(limit) - int(used)) if used is not None and limit is not None else None
        secs = round(max(0.0, deadline - time.monotonic()), 1) if isinstance(deadline, (int, float)) else None
        return {'actions_used': used, 'action_limit': limit, 'actions_left': left, 'seconds_left': secs}

    # -------------------------------------------------------------------------------- the one runner call
    def on_public_check(self, *, result: dict, source: bytes | None, digest: str | None, budget=None, deadline=None,
                        write_files_fn=None) -> tuple[str, int]:
        """Called inside ``_public_judge`` after the public judge; returns ``(extra_text, agent_returncode)``.

        ``extra_text == ''`` means the agent sees exactly C's output with the public returncode.
        """
        t0 = time.monotonic()
        status = result.get('status')
        public_rc = 0 if status == 'pass' else 1
        src = source or b''
        cand = sha256_bytes(src)
        self._seq += 1
        entry = {'seq': self._seq, 'action': getattr(budget, 'actions', None), 'public_status': status,
                 'candidate_sha256': cand, 'judged_sha256': result.get('code_sha256'), 'gate_label': None,
                 'stress_failure': None, 'report': None, 'skipped': None}
        self.record['checks'].append(entry)
        self.observations.append({'action': entry['action'], 'status': status, 'candidate_sha256': cand})
        try:
            return self._check(entry, result, status, public_rc, src, cand, digest, budget, deadline, write_files_fn)
        except Exception as exc:  # the hook must never break the run: silent + logged
            entry['skipped'] = 'error'
            self.record['errors'].append(f'{type(exc).__name__}: {exc}'[:300])
            return '', public_rc
        finally:
            el = time.monotonic() - t0
            entry['hook_seconds'] = round(el, 3)
            self.hook_seconds = round(self.hook_seconds + el, 3)

    def _check(self, entry, result, status, public_rc, src, cand, digest, budget, deadline, write_files_fn):
        judged = result.get('code_sha256')
        if isinstance(judged, str) and judged:
            self.public_status[judged] = status
        if not src.strip():
            entry['skipped'] = 'empty_candidate'
            return '', public_rc
        if not isinstance(judged, str) or not judged:
            entry['skipped'] = 'judge_hash_missing'
            return '', public_rc
        if judged != cand or (digest and digest != cand):
            entry['skipped'] = 'candidate_hash_mismatch'
            return '', public_rc
        if status == 'pass':
            self.candidates[cand] = bytes(src)
            if cand in self.pass_order:
                self.pass_order.remove(cand)
            self.pass_order.append(cand)
        elif cand in self.pass_order:
            self.pass_order.remove(cand)
        self._resolve_bank()  # lazy spec at the first check with runnable bytes (all arms, shared F3 store)
        if status != 'pass' and (self.mode == 'stress' or not self._can_report()):
            entry['skipped'] = 'no_feedback_possible'
            return '', public_rc
        gate = self._gate(src, cand)
        entry['gate_label'] = gate.get('label')
        entry['stress_failure'] = (gate.get('stress_failure') or {}).get('kind')
        if status == 'pass':
            self.categories[cand] = category(gate, self.mode)
            self.labels[cand] = gate.get('label')
            entry['category'] = self.categories[cand]
        # escalation point: a public pass still failing the gate after >= 1 report on a public-passing candidate
        if (status == 'pass' and self.mode in ('tdd', 'tdd-esc') and gate.get('label') in TDD_PASS_LABELS
                and self.pass_reports >= 1 and self.record['escalation_point'] is None):
            self.record['escalation_point'] = {
                'reached': True, 'seq': entry['seq'], 'action': entry['action'], 'candidate_sha256': cand,
                'gate_label': gate.get('label'), 'prior_pass_reports': self.pass_reports,
                'prior_reports': len(self.record['reports']), 'at': utc_now()}
            if self.mode == 'tdd-esc':
                out = self._escalate(entry, src, cand, gate, budget, deadline, public_rc)
                if out is not None:
                    return out
        if self.spec_closed:
            entry['skipped'] = 'closed_after_keep'
            return '', public_rc
        if not self._can_report():
            entry['skipped'] = 'report_cap'
            return '', public_rc
        wit = witness_from_gate(gate, mode=self.mode, public_status=status)
        if wit is None:
            return '', public_rc
        key = (cand, witness_key(wit))
        if key in self.reported:
            entry['skipped'] = 'repeat'
            return '', public_rc
        text, files = render_report(wit, public_status=status, judge_time_limit_s=self.judge_time_limit_s)
        written = []
        if files and write_files_fn is not None:
            try:
                written = list(write_files_fn(files) or [])
            except Exception as exc:  # the witness file is a convenience; the report proceeds
                self.record['errors'].append(f'workspace_write: {type(exc).__name__}: {exc}'[:300])
        self.reported.add(key)
        rep = {'index': len(self.record['reports']) + 1, 'seq': entry['seq'], 'action': entry['action'],
               'public_status': status, 'kind': wit['kind'], 'component': component(wit),
               'gate_label': gate.get('label'), 'candidate_sha256': cand, 'witness_key': key[1],
               'action_taken': 'check_reported_failed' if status == 'pass' else 'witness_appended',
               'text_sha256': sha256_text(text), 'lines': text.count('\n') + 1, 'chars': len(text),
               'workspace_files': written or sorted(files)}
        self.record['reports'].append(rep)
        self.record['reports_delivered'] = len(self.record['reports'])
        if status == 'pass':
            self.pass_reports += 1
            self.record['pass_reports'] = self.pass_reports
        entry['report'] = rep['index']
        return text, 1

    # -------------------------------------------------------------------------------- escalation (F4-tdd-esc)
    def _escalate(self, entry, src, cand, gate, budget, deadline, public_rc):
        """One F3-review-v1 call.  Returns ``(extra, rc)`` when the escalation replaced the report, else None
        (provider failure before any reply -> fall back to the F4-tdd report)."""
        esc = {'requested': False, 'seq': entry['seq'], 'action': entry['action'], 'candidate_sha256': cand,
               'gate_label': gate.get('label'), 'verdict': None, 'abstained': None, 'defect_class': None,
               'decision': None, 'delivered': False, 'error_category': None, 'error_message': None,
               'messages_sha256': None, 'response_sha256': None, 'message_sha256': None, 'fallback': None,
               'review_flags': [], 'validation_problems': []}
        self.record['escalation'] = esc
        entry['escalation'] = True
        bstate = self._budget(budget, deadline)
        if self.provider is None:
            esc.update(error_category='no_provider', fallback='tdd_report')
            return None
        if bstate.get('actions_left') is not None and bstate['actions_left'] <= 0:
            esc['error_category'] = 'no_local_budget'
            return '', public_rc
        packet = f3_augment.build_packet(mode=ESC_MODE, statement=self.statement, plan_text=self.plan_text,
                                         task_id=self.task_id, source=src, gate_result=gate, budget_state=bstate)
        write_json(self.out_dir / 'esc_packet.json', packet)
        esc.update(requested=True, messages_sha256=packet['messages_sha256'])
        t0 = time.monotonic()
        try:
            reply = self.provider(ESC_PROMPT_ID, packet, self.out_dir)
        except Exception as exc:
            self._wait(t0)
            esc.update(error_category=getattr(exc, 'category', 'unexpected_provider_error'),
                       error_message=f'{type(exc).__name__}: {exc}'[:300], fallback='tdd_report')
            return None
        self._wait(t0)
        if reply.get('cache_hit'):
            self.record['cache_hits'] += 1
        else:
            self.record['fresh_requests'] += 1
            self.record['cost_usd'] = round(self.record['cost_usd'] + float(reply.get('cost_usd') or 0.0), 6)
            if reply.get('usage'):
                self.usage_guidance.append({'kind': ESC_PROMPT_ID, 'usage': reply['usage'],
                                            'cost_usd': reply.get('cost_usd'), 'request_id': reply.get('request_id')})
        text = (reply.get('text') or '').strip()
        interp = f3_augment.interpret(text)
        esc.update(response_sha256=sha256_text(text), verdict=interp['verdict'], abstained=interp['abstained'],
                   defect_class=interp['defect_class'], decision=interp['decision'], review_flags=interp['flags'],
                   validation_problems=interp['problems'])
        artifact = {'prompt_id': ESC_PROMPT_ID, 'prompt_sha256': f3_augment.F3_PROMPT_SHA256[ESC_PROMPT_ID],
                    'messages_sha256': packet['messages_sha256'], 'packet_hashes': packet['hashes'], 'reply': reply,
                    'interpretation': interp}
        if interp['abstained']:
            self.spec_closed = True  # KEEP: nothing delivered, and no further spec reports in this run
            write_json(self.out_dir / 'esc_review.json', artifact | {'delivered': False})
            return '', public_rc
        if interp['problems']:
            esc.update(error_category='validation_failed', error_message='; '.join(interp['problems'])[:500])
            write_json(self.out_dir / 'esc_review.json', artifact | {'delivered': False})
            return '', public_rc
        msg = f3_augment.render_delivery(ESC_MODE, text, interp, gate_result=gate,
                                         actions_left=bstate.get('actions_left'))
        files = f3_gate.witness_files(gate)
        write_json(self.out_dir / 'esc_review.json', artifact | {'delivered': True, 'delivered_message': msg,
                                                                 'workspace_files': sorted(files)})
        esc.update(delivered=True, message_sha256=sha256_text(msg), message_words=len(msg.split()))
        self._pending = {'kind': 'f4_escalation', 'text': msg, 'workspace_files': files}
        return '', public_rc

    def _wait(self, t0):
        el = time.monotonic() - t0
        self.frontier_wait_seconds = round(self.frontier_wait_seconds + el, 3)

    # -------------------------------------------------------------------------------- F2-compatible hook points
    def on_public_result(self, **_kwargs):
        return None  # everything happens in on_public_check (before the output is built)

    def deliver(self, agent, *, write_files_fn=None):
        pending, self._pending = self._pending, None
        if pending is None:
            return None
        if pending.get('workspace_files') and write_files_fn is not None:
            try:
                write_files_fn(pending['workspace_files'])
            except Exception as exc:
                self.record['errors'].append(f'workspace_write: {type(exc).__name__}: {exc}'[:300])
        return agent.add_messages({'role': 'user', 'content': pending['text']})

    @property
    def pending(self):
        return self._pending

    def observe_infrastructure_error(self, *, action, error) -> None:
        self.observations.append({'action': action, 'status': 'infrastructure_error', 'error': error})

    @property
    def verification_seconds(self) -> float:
        """Hook wall time other than spec authoring and frontier waits (gate runs + witness writes + overhead)."""
        return round(max(0.0, self.hook_seconds - self.spec_author_seconds - self.frontier_wait_seconds), 3)

    # -------------------------------------------------------------------------------- acceptance
    def choose_submission(self, final_bytes: bytes | None, public_judge=None) -> tuple[bytes | None, dict]:
        """Public + spec evidence only: among public-passing candidates gate-clean > stress-only > semantic, ties ->
        latest; no public-passing candidate -> C's rule (the final bytes).  Also records public-only acceptance."""
        t0 = time.monotonic()
        final_sha = sha256_bytes(final_bytes) if final_bytes else None
        rec = {'final_sha256': final_sha, 'final_public_status': self.public_status.get(final_sha),
               'judged_after_run': False, 'gated_after_run': False}
        if final_bytes and final_bytes.strip() and final_sha not in self.public_status and public_judge is not None:
            try:
                res = public_judge(final_bytes)
                status = res.get('status') if res.get('code_sha256') == final_sha else 'hash_mismatch'
            except Exception as exc:
                status = f'judge_error:{type(exc).__name__}'
            rec['judged_after_run'] = True
            rec['final_public_status'] = status
            self.public_status[final_sha] = status
            if status == 'pass':
                self.candidates[final_sha] = bytes(final_bytes)
                if final_sha in self.pass_order:
                    self.pass_order.remove(final_sha)
                self.pass_order.append(final_sha)
                if self._bank_resolved or self.spec is not None:
                    gate = self._gate(final_bytes, final_sha)
                    self.categories[final_sha] = category(gate, self.mode)
                    self.labels[final_sha] = gate.get('label')
                    rec['gated_after_run'] = True
        passing = list(self.pass_order)
        pos = {sha: i for i, sha in enumerate(passing)}
        public_only = passing[-1] if passing else final_sha
        if passing:
            chosen_sha = min(passing, key=lambda s: (RANK[self.categories.get(s, 'unchecked')], -pos[s]))
            rule = 'spec_rank_among_public_passing'
            chosen = self.candidates[chosen_sha]
        else:
            chosen_sha, rule, chosen = final_sha, 'c_rule_no_public_pass', final_bytes
        rec.update(rule=rule, chosen_sha256=chosen_sha, chosen_category=self.categories.get(chosen_sha),
                   chosen_label=self.labels.get(chosen_sha), public_only_sha256=public_only,
                   public_only_category=self.categories.get(public_only) if passing else None,
                   public_only_label=self.labels.get(public_only) if passing else None,
                   replaced=bool(chosen_sha != final_sha), differs_from_public_only=bool(chosen_sha != public_only),
                   public_passing=[{'sha256': s, 'category': self.categories.get(s, 'unchecked'),
                                    'label': self.labels.get(s)} for s in passing])
        self.post_run_seconds = round(time.monotonic() - t0, 3)
        rec['post_run_seconds'] = self.post_run_seconds
        self.record['acceptance'] = rec
        return chosen, rec

    # -------------------------------------------------------------------------------- summary
    def summary(self) -> dict:
        out = dict(self.record)
        esc = self.record.get('escalation') or {}
        out.update(gate_seconds=self.gate_seconds, spec_author_seconds=self.spec_author_seconds,
                   frontier_wait_seconds=self.frontier_wait_seconds, hook_seconds=self.hook_seconds,
                   verification_seconds=self.verification_seconds,
                   # F2-compatible keys read by the runner's F2 block (relabelled by _f4_finish)
                   triggered=bool(self.record['reports'] or esc.get('requested')),
                   frontier_requested=bool(esc.get('requested')),
                   delivered=bool(self.record['reports'] or esc.get('delivered')),
                   decision=esc.get('verdict'), defect_class=esc.get('defect_class'),
                   error_category=esc.get('error_category'),
                   components=sorted({r['component'] for r in self.record['reports']}),
                   escalation_reached=bool((self.record.get('escalation_point') or {}).get('reached')))
        return out

    def finalize(self, messages=None, events=None) -> dict:
        out = self.summary()
        out['observations'] = list(self.observations)
        out['trajectory_message_count'] = len(messages or [])
        out['event_count'] = len(events or [])
        write_json(self.out_dir / 'summary.json', out)
        return out


# ---------------------------------------------------------------------------------------------- runner glue
def build_controller_from_spec(*, arm: str, spec: dict, study: Path, out_dir: Path, statement: str, plan_text: str,
                               task_id: str, docker_runner=None) -> F4Controller:
    cfg = dict(spec.get('f4') or {})
    if arm not in F4_ARMS:
        raise ValueError(f'not an F4 arm: {arm!r}')
    if cfg.get('spec_prompt_id') not in (None, f3_specs.F3_SPEC_PROMPT_ID):
        raise ValueError('F4 requires the F3-spec-v1 specification')
    if cfg.get('spec_prompt_sha256') not in (None, f3_specs.SPEC_PROMPT_SHA256[f3_specs.F3_SPEC_PROMPT_ID]):
        raise ValueError('F4 spec prompt sha256 mismatch')
    if cfg.get('templates_sha256') not in (None, TEMPLATES_SHA256):
        raise ValueError('F4 feedback templates sha256 mismatch')
    provider = None
    if F4_ARMS[arm] == 'tdd-esc':
        if cfg.get('prompt_id') not in (None, ESC_PROMPT_ID):
            raise ValueError(f'arm {arm} requires prompt {ESC_PROMPT_ID}')
        if cfg.get('prompt_sha256') not in (None, f3_augment.F3_PROMPT_SHA256[ESC_PROMPT_ID]):
            raise ValueError(f'F4 escalation prompt_sha256 mismatch for {ESC_PROMPT_ID}')
        prov = dict(cfg.get('provider') or {})
        name = prov.get('provider', 'api')
        cache_dir = None
        if prov.get('cache', True) and name != 'fixed':
            cache_dir = (Path(prov.get('cache_dir') or study / 'f4' / 'artifacts' / 'review' / name)
                         / f"{arm}-s{spec.get('seed')}-d{int(spec.get('draw_index') or 1)}")
        provider = f3_augment.make_provider(
            name, cache_dir=cache_dir, allow_new=prov.get('allow_new', True),
            model=prov.get('model', f3_augment.DEFAULT_F3_MODEL), effort=prov.get('effort', f3_augment.DEFAULT_F3_EFFORT),
            max_completion_tokens=prov.get('max_completion_tokens', f3_augment.DEFAULT_F3_MAX_TOKENS),
            ledger_path=prov.get('ledger_path'), fixed_text=prov.get('text'))
    lazy = f3_specs.F3LazySpec(
        task_id=task_id, statement=statement, task_bundle_dir=study / 'bundles' / task_id,
        spec_dir=Path(cfg.get('spec_dir') or study / 'f3' / 'specs'), allow_author=bool(cfg.get('lazy_author')),
        model=cfg.get('spec_model', f3_specs.DEFAULT_F3_SPEC_MODEL),
        effort=cfg.get('spec_effort', f3_specs.DEFAULT_F3_SPEC_EFFORT),
        max_completion_tokens=int(cfg.get('spec_max_completion_tokens', f3_specs.DEFAULT_F3_SPEC_MAX_TOKENS)),
        max_author_attempts=int(cfg.get('max_author_attempts', f3_specs.DEFAULT_MAX_AUTHOR_ATTEMPTS)),
        ledger_path=cfg.get('spec_ledger_path'), docker_runner=docker_runner,
        allowed_sources=tuple(cfg.get('allowed_spec_sources') or (f3_specs.F3_SPEC_PROMPT_ID,)))
    return F4Controller(arm=arm, statement=statement, plan_text=plan_text, task_id=task_id, out_dir=out_dir,
                        spec=lazy, provider=provider, judge_time_limit_s=float(cfg.get('judge_time_limit_s', 6.0)),
                        max_reports=int(cfg.get('max_reports', MAX_SPEC_REPORTS)), docker_runner=docker_runner,
                        review_timeout=int((cfg.get('provider') or {}).get('timeout', f3_augment.DEFAULT_F3_TIMEOUT)))
