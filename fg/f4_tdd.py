"""Statement-derived checks in the local agent loop (FG4 preregistration, section 2)."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from enhanced_de.d2_contract import run_in_throwaway_docker
from guided_agent.common import ACTIONS, sha256_bytes, sha256_text, write_json

from . import f3_augment, f3_gate, f3_specs

F4_ARMS = {'F4-tdd': 'tdd', 'F4-stress': 'stress', 'F4-tdd-esc': 'tdd-esc'}
MAX_SPEC_REPORTS = 3
# The full default candidate dispatch can take 36 tiny timeouts plus two stress timeouts.
GATE_TIMEOUT_SECONDS = 300.0
DOCKER_CLEANUP_SECONDS = 10.0  # the frozen Docker runner's cleanup after a timeout
OBS_LIMIT = 6000
FAILURE_LABELS = f3_gate.TRIGGER_LABELS | {'STRESS_FAILURE'}
EXIT_FAILURES = {'timeout', 'runtime_error'}
ESC_PROMPT_ID = 'F3-review-v1'
RANK = {'clean': 0, 'unchecked': 1, 'stress': 2, 'semantic': 3}
PUBLIC_STATUSES = {'pass', 'candidate_failure'}
WITNESS_PATH = '/workspace/.verify/f3_witness.in'

TEMPLATES = {
    'header': '[Statement-generated check]',
    'pass': 'The public tests passed. This check is reported as failed because an extra test failed.',
    'candidate_failure': 'An extra test also failed.',
    'input': 'Input:',
    'compact_input': 'Input ({mark} U+{code:04X} marks each line break):',
    'observed': "Your program's output:",
    'expected': 'Expected output from the brute-force reference:',
    'property': 'Violated property {id}: {text}',
    'reason': 'Checker message: {reason}',
    'large_input': 'Large input ({size} characters); first line: {head}',
    'large_output': "Your program's output (start): {head}",
    'timeout': 'Your program did not finish within about {seconds:g} s on this input.',
    'crash': 'Your program crashed on this input: {error}',
    'tiny_timeout': '(program timed out)',
    'tiny_crash': '(runtime error) {error}',
    'truncated': '(truncated)',
    'tail': 'This test was generated from the statement and may be wrong. Fix the program and re-run the check.',
}
TEMPLATES_SHA256 = sha256_text(json.dumps(TEMPLATES, sort_keys=True))


def wait_allowance(arm: str) -> int:
    """Wall-clock allowance outside the 600-second local budget."""
    return (ACTIONS * int(GATE_TIMEOUT_SECONDS) + 2 * f3_specs.DEFAULT_F3_SPEC_TIMEOUT
            + (f3_augment.DEFAULT_F3_TIMEOUT if arm == 'F4-tdd-esc' else 0))


def _head(text: str | None, limit: int = 140) -> str:
    lines = str(text or '').splitlines()
    line = lines[0] if lines else ''
    return line if len(line) <= limit else line[:limit] + ' …'


def _preview(value: str, *, lines: int, chars: int, tail: bool = False) -> str:
    parts = value.splitlines(keepends=True)
    if len(parts) <= lines and len(value) <= chars:
        return value
    marker = TEMPLATES['truncated']
    room = chars - len(marker) - 1
    if tail:
        end = ''.join(parts[-(lines - 1):])[-room:].lstrip()
        return marker + '\n' + end
    start = ''.join(parts[:lines - 1])[:room].rstrip()
    return start + '\n' + marker


def _output(value: str | None, *, chars: int = 800) -> str:
    if value is None:
        return '(output unavailable)'
    return _preview(value, lines=12, chars=chars) if value else '(empty)'


def _stderr(witness: dict) -> str:
    value = (witness.get('stderr_tail') or '').strip()
    return _preview(value, lines=5, chars=300, tail=True) if value else 'no stderr'


def _large_input(witness: dict) -> str:
    # F3 calls this field input_bytes but computes len(str).
    return TEMPLATES['large_input'].format(size=witness['input_bytes'], head=_head(witness['input_head']))


def _tiny_input(value: str) -> tuple[str, str]:
    if value.count('\n') <= 8:
        return TEMPLATES['input'], value
    # Preserve every character while keeping the report within the line limit.
    mark = '␊'
    if mark in value:
        used = set(value)
        mark = next(chr(code) for code in range(0xE000, 0xF900) if chr(code) not in used)
    return TEMPLATES['compact_input'].format(mark=mark, code=ord(mark)), value.replace('\n', mark)


def witness_from_gate(gate: dict, *, mode: str, public_status: str) -> dict | None:
    if mode == 'stress':
        witness = gate.get('stress_failure') or {}
        if public_status == 'pass' and witness.get('kind') in EXIT_FAILURES:
            return {'kind': 'stress', 'witness': witness}
        return None
    label, witness = gate.get('label'), gate.get('witness')
    if label not in FAILURE_LABELS or not witness:
        return None
    if 'input' in witness:
        return {'kind': 'semantic', 'witness': witness}
    if public_status == 'pass':
        return {'kind': 'stress' if label == 'STRESS_FAILURE' else 'stress_property', 'witness': witness}
    return None


def render_report(report: dict, *, public_status: str, judge_time_limit_s: float) -> str:
    kind, witness = report['kind'], report['witness']
    status = witness['kind']
    lines = [TEMPLATES['header'], TEMPLATES[public_status]]
    if kind == 'semantic':
        lines.extend(_tiny_input(witness['input']))
        # Reserve observation space for the full admitted input and the other report fields.
        output_chars = min(800, (OBS_LIMIT - len(witness['input']) - 800) // 2)
        if status == 'timeout':
            observed = TEMPLATES['tiny_timeout']
        elif status == 'runtime_error':
            observed = TEMPLATES['tiny_crash'].format(error=_stderr(witness))
        else:
            observed = _output(witness.get('candidate_output'), chars=output_chars)
        lines.extend((TEMPLATES['observed'], observed))
        if witness.get('expected_output') is not None:
            lines.extend((TEMPLATES['expected'], _output(witness['expected_output'], chars=output_chars)))
    else:
        lines.append(_large_input(witness))
        if kind == 'stress_property':
            lines.append(TEMPLATES['large_output'].format(head=_output(witness.get('candidate_output'), chars=300)))
        elif status == 'timeout':
            seconds = round(judge_time_limit_s * f3_gate.TLE_MARGIN, 3)
            lines.append(TEMPLATES['timeout'].format(seconds=seconds))
        else:
            lines.append(TEMPLATES['crash'].format(error=_stderr(witness)))
    violations = witness.get('violations') or []
    if violations:
        pid, reason = violations[0]
        lines.append(TEMPLATES['property'].format(id=pid, text=_head(witness['properties'].get(pid))).rstrip())
        if reason and pid != f3_gate.EXIT_PROPERTY_ID:
            lines.append(TEMPLATES['reason'].format(reason=_head(reason)))
    return '\n'.join([*lines, TEMPLATES['tail']])


def compose_output(public_report: str, extra: str) -> str:
    if not extra:
        return public_report
    # Keep the complete section in the frozen observation's 6000-character window.
    room = OBS_LIMIT - len(extra) - 3
    marker = '\n[… public test report shortened to fit …]'
    base = public_report.rstrip()
    if len(base) > room:
        base = base[:max(0, room - len(marker))] + marker
    return base + '\n\n' + extra + '\n'


def category(gate: dict, mode: str) -> str:
    label = gate.get('label')
    if label == 'PASS':
        return 'clean'
    if label == 'STRESS_FAILURE' or (mode == 'stress' and gate.get('stress_failure')):
        return 'stress'
    if label in f3_gate.TRIGGER_LABELS and mode != 'stress':
        return 'semantic'
    return 'unchecked'


def check_trajectory(checks: list[dict]) -> list[dict]:
    return [{key: check[key] for key in ('action', 'candidate_sha256')} for check in checks]


class F4Controller:
    def __init__(self, *, arm: str, statement: str, plan_text: str, task_id: str, out_dir,
                 spec=None, bank: dict | None = None, provider=None, docker_runner=None, fork_of=None,
                 judge_time_limit_s: float = f3_gate.DEFAULT_JUDGE_TIME_LIMIT):
        self.arm, self.mode = arm, F4_ARMS[arm]
        self.statement, self.plan_text, self.task_id = statement, plan_text, task_id
        self.out_dir = Path(out_dir)
        self.spec, self.bank = spec, bank
        self._bank_resolved = bank is not None or spec is None
        self.provider = provider
        self.docker_runner = docker_runner or run_in_throwaway_docker
        self.judge_time_limit_s = judge_time_limit_s
        self.gates: dict[str, dict] = {}
        self.gate_attempts: dict[str, int] = {}
        self.gate_timeouts = 0
        self.public_status: dict[str, str] = {}
        self.passing: dict[str, bytes] = {}  # ordered by latest public observation
        self.reported: set[tuple[str, str]] = set()
        self.pass_reports = 0
        self.pending: dict | None = None
        self.hook_seconds = self.gate_seconds = self.spec_author_seconds = self.frontier_wait_seconds = 0.0
        self.usage_guidance: list[dict] = []
        self.record = {
            'schema': 'csc2108-f4-record-v1', 'arm': arm, 'mode': self.mode,
            'spec_prompt_id': f3_specs.F3_SPEC_PROMPT_ID,
            'spec_prompt_sha256': f3_specs.SPEC_PROMPT_SHA256[f3_specs.F3_SPEC_PROMPT_ID],
            'templates_sha256': TEMPLATES_SHA256, 'max_reports': MAX_SPEC_REPORTS,
            'gate_timeout_seconds': GATE_TIMEOUT_SECONDS, 'fork_of': fork_of,
            'spec_telemetry': None, 'checks': [], 'reports': [], 'escalation_point': None, 'escalation': None,
            'acceptance': None, 'errors': [],
        }

    def _resolve_bank(self):
        if self._bank_resolved:
            return
        self._bank_resolved = True
        started = time.perf_counter()
        try:
            self.bank, telemetry = self.spec.resolve()
        except Exception as exc:
            telemetry = dict(getattr(self.spec, 'telemetry', {}))
            telemetry.update(status='error', error=f'{type(exc).__name__}: {exc}')
        finally:
            self.spec_author_seconds += time.perf_counter() - started
        self.record['spec_telemetry'] = telemetry
        self.usage_guidance.extend({'kind': 'f3-spec', **u} for u in telemetry.get('usage') or [])

    def _gate(self, source: bytes, digest: str) -> tuple[dict, bool]:
        previous = self.gates.get(digest)
        attempts = self.gate_attempts.get(digest, 0)
        if previous is not None:
            retryable = previous['timed_out'] or previous['label'] == 'VERIFIER_ERROR'
            if attempts >= 2 or not retryable:
                return previous, True

        started = time.perf_counter()
        deadline = started + GATE_TIMEOUT_SECONDS
        timed_out = False
        candidate_rows = []

        def bounded_runner(script, payload, *, timeout, **kwargs):
            nonlocal timed_out, candidate_rows
            remaining = deadline - time.perf_counter() - DOCKER_CLEANUP_SECONDS
            try:
                if remaining <= 0:
                    raise subprocess.TimeoutExpired('F4 gate', GATE_TIMEOUT_SECONDS)
                response = self.docker_runner(script, payload, timeout=min(remaining, timeout), **kwargs)
                if 'cases' in payload:
                    candidate_rows = response
                return response
            except subprocess.TimeoutExpired:
                timed_out = True
                raise

        bank = self.bank
        if self.mode == 'stress' and bank and bank.get('usable'):
            # Evaluate stress exits directly in the F3 gate. Tiny hangs and semantic checkers cannot use its clock.
            bank = bank | {'small_cases': [], 'admitted_properties': {}, 'usable': bool(bank.get('stress_inputs'))}
        try:
            result = f3_gate.gate_one(source, bank, judge_time_limit_s=self.judge_time_limit_s,
                                      docker_runner=bounded_runner)
        except Exception as exc:
            timed_out |= isinstance(exc, subprocess.TimeoutExpired)
            result = {'label': 'VERIFIER_ERROR', 'reason': f'{type(exc).__name__}: {exc}'[:300]}
        elapsed = time.perf_counter() - started
        self.gate_seconds += elapsed
        timed_out = timed_out or elapsed >= GATE_TIMEOUT_SECONDS
        self.gate_timeouts += int(timed_out)
        self.gate_attempts[digest] = attempts + 1
        if timed_out and result['label'] not in FAILURE_LABELS:
            result = result | {'label': 'VERIFIER_ERROR', 'reason': 'gate_timeout'}
        if previous is not None and previous['label'] in FAILURE_LABELS and result['label'] not in FAILURE_LABELS:
            result = previous
        if result.get('label') == 'NO_ADMITTED_CHECKS' and bank is None:
            result = result | {'reason': 'spec_' + (self.record['spec_telemetry'] or {}).get('status', 'missing')}
        small = (bank or {}).get('small_cases') or []
        if result['label'] == 'PASS' and candidate_rows:
            # A PASS can skip oracle and property checks when the dispatcher drops stdout.
            rows = candidate_rows[0]
            if not (bank or {}).get('admitted_properties'):
                rows = rows[:len(small)]
            if any(row['status'] == 'ok' and row.get('output') is None for row in rows):
                result = result | {'label': 'UNCHECKED', 'reason': 'missing_candidate_output'}
        witness = result.get('witness') or {}
        if 'input' in witness and witness.get('expected_output') is None:
            for case in small:
                if case['input'] == witness['input'] and case.get('ref_output') is not None:
                    result = result | {'witness': witness | {'expected_output': case['ref_output']}}
                    break
        result = result | {'wall_seconds': round(elapsed, 3), 'timed_out': timed_out}
        self.gates[digest] = result
        return result, False

    def on_public_check(self, *, result: dict, source: bytes | None, digest: str | None, budget, deadline
                        ) -> tuple[str, int]:
        return self._check(result, source, digest, budget, max(0.0, deadline - time.monotonic()))

    def _check(self, result, source, digest, budget, seconds_left):
        status = result.get('status')
        public_rc = int(status != 'pass')
        entry = {'action': budget.actions, 'public_status': status, 'candidate_sha256': digest,
                 'judged_sha256': result.get('code_sha256')}
        self.record['checks'].append(entry)
        if (status not in PUBLIC_STATUSES or not source or not source.strip() or digest != sha256_bytes(source)
                or result.get('code_sha256') != digest):
            entry['skipped'] = 'no_bound_runnable_candidate'
            return '', public_rc
        self._resolve_bank()
        gate, cached = self._gate(source, digest)
        entry.update(gate_label=gate['label'], gate_reason=gate.get('reason'), memoized=cached,
                     gate_attempt=self.gate_attempts[digest], gate_seconds=0.0 if cached else gate['wall_seconds'],
                     gate_timed_out=not cached and gate['timed_out'],
                     stress_failure=(gate.get('stress_failure') or {}).get('kind'))
        self.public_status[digest] = status
        self.passing.pop(digest, None)
        if status == 'pass':
            self.passing[digest] = source

        if (status == 'pass' and self.mode != 'stress' and gate['label'] in FAILURE_LABELS
                and self.pass_reports and self.record['escalation_point'] is None):
            point = {'reached': True, 'action': budget.actions, 'candidate_sha256': digest,
                     'gate_label': gate['label'], 'prior_pass_reports': self.pass_reports}
            self.record['escalation_point'] = point
            if self.mode == 'tdd-esc':
                try:
                    self._escalate(point, source, gate, budget, seconds_left)
                except Exception as exc:
                    self.record['escalation'].update(error_category=getattr(exc, 'category', 'review_error'),
                                                     error_message=f'{type(exc).__name__}: {exc}'[:300])

        report = witness_from_gate(gate, mode=self.mode, public_status=status)
        if report is None or len(self.record['reports']) >= MAX_SPEC_REPORTS:
            return '', public_rc
        kind, witness = report['kind'], report['witness']
        identity = witness.get('input') if kind == 'semantic' else [witness['input_bytes'], witness['input_head']]
        witness_hash = sha256_text(json.dumps(identity))
        key = digest, witness_hash
        if key in self.reported:
            return '', public_rc
        text = render_report(report, public_status=status, judge_time_limit_s=self.judge_time_limit_s)
        violations = witness.get('violations') or []
        tag = violations[0][0] if violations else 'reference'
        if kind == 'stress':
            tag = 'stress:' + witness['kind']
        elif kind == 'stress_property':
            tag = 'stress:' + tag
        self.reported.add(key)
        self.pass_reports += int(status == 'pass')
        self.record['reports'].append({'kind': kind, 'component': tag, 'candidate_sha256': digest,
                                       'witness_sha256': witness_hash, 'action': budget.actions,
                                       'public_status': status, 'gate_label': gate['label'],
                                       'text_sha256': sha256_text(text)})
        entry['report'] = len(self.record['reports'])
        return text, 1

    def _escalate(self, point, source, gate, budget, seconds_left):
        esc = self.record['escalation'] = dict(point, requested=False, delivered=False)
        fork = self.record['fork_of']
        if fork:
            esc['matches_source_point'] = all(point[k] == fork.get(k) for k in ('action', 'candidate_sha256'))
            prefix = fork.get('check_prefix')
            if prefix is not None:
                esc['matches_source_point'] &= check_trajectory(self.record['checks']) == prefix
            if not esc['matches_source_point']:
                esc['escalation_skipped'] = 'diverged'
                return
        if self.provider is None:
            esc['error_category'] = 'no_provider'
            return
        witness = gate.get('witness') or {}
        evidence = gate
        if witness:
            preview = dict(witness)
            for key in ('candidate_output', 'expected_output'):
                if witness.get(key) is not None:
                    preview[key] = _output(witness[key])
            if witness.get('stderr_tail'):
                preview['stderr_tail'] = _stderr(witness)
            if 'input' not in witness:
                preview['input'] = _large_input(witness)
            evidence = gate | {'witness': preview}
        budget_state = {'actions_left': max(0, budget.action_limit - budget.actions),
                        'seconds_left': round(seconds_left, 1)}
        packet = f3_augment.build_packet(mode='verify', statement=self.statement, plan_text=self.plan_text,
                                         task_id=self.task_id, source=source, gate_result=evidence,
                                         budget_state=budget_state)
        write_json(self.out_dir / 'esc_packet.json', packet)
        esc.update(requested=True, messages_sha256=packet['messages_sha256'])
        started = time.perf_counter()
        try:
            reply = self.provider(ESC_PROMPT_ID, packet, self.out_dir)
        finally:
            self.frontier_wait_seconds += time.perf_counter() - started
        esc.update(cache_hit=bool(reply.get('cache_hit')), cost_usd=reply.get('cost_usd'),
                   historical_cost_usd=reply.get('historical_cost_usd'), request_id=reply.get('request_id'))
        if not esc['cache_hit'] and reply.get('usage'):
            self.usage_guidance.append({'kind': ESC_PROMPT_ID, 'usage': reply['usage'],
                                        'cost_usd': reply.get('cost_usd'), 'request_id': reply.get('request_id')})
        text = (reply.get('text') or '').strip()
        interp = f3_augment.interpret(text)
        esc.update(response_sha256=sha256_text(text), **interp)
        artifact = {'prompt_id': ESC_PROMPT_ID, 'prompt_sha256': f3_augment.F3_PROMPT_SHA256[ESC_PROMPT_ID],
                    'messages_sha256': packet['messages_sha256'], 'packet_hashes': packet['hashes'],
                    'reply': reply, 'interpretation': interp}
        if not interp['abstained'] and interp['problems']:
            esc['error_category'] = 'validation_failed'
        elif not interp['abstained']:
            message = f3_augment.render_delivery('verify', text, interp, gate_result=gate,
                                                  actions_left=budget_state['actions_left'])
            files = f3_gate.witness_files(gate)
            without_file = message.replace(f'small valid input (saved as {WITNESS_PATH}; ', 'valid input (', 1)
            artifact.update(message=without_file, workspace_files=[])
            esc['message_sha256'] = sha256_text(without_file)
            self.pending = {'text_with_file': message, 'workspace_files': files, 'artifact': artifact}
        write_json(self.out_dir / 'esc_review.json', artifact)

    def deliver(self, agent, *, write_files_fn):
        pending, self.pending = self.pending, None
        if pending is None:
            return None
        artifact = pending['artifact']
        if pending['workspace_files']:
            try:
                written = write_files_fn(pending['workspace_files'])
            except Exception as exc:
                self.record['errors'].append(f'workspace_write: {type(exc).__name__}: {exc}'[:300])
            else:
                if written and WITNESS_PATH in written:
                    artifact.update(message=pending['text_with_file'], workspace_files=sorted(pending['workspace_files']))
                    self.record['escalation']['message_sha256'] = sha256_text(artifact['message'])
                    write_json(self.out_dir / 'esc_review.json', artifact)
        messages = agent.add_messages({'role': 'user', 'content': artifact['message']})
        self.record['escalation']['delivered'] = bool(messages)
        return messages

    def choose_submission(self, final: bytes | None, public_judge=None) -> tuple[bytes | None, dict]:
        started = time.perf_counter()
        final_sha = sha256_bytes(final) if final is not None else None
        status = self.public_status.get(final_sha)
        judged = bool(final and final.strip() and status is None and public_judge is not None)
        final_gate = None
        if judged:
            try:
                result = public_judge(final)
                if result.get('code_sha256') != final_sha:
                    status = 'hash_mismatch'
                elif result.get('suite') != 'public' or result.get('task_id') != self.task_id:
                    status = 'judge_binding_mismatch'
                else:
                    status = result.get('status')
            except Exception as exc:
                status = f'judge_error:{type(exc).__name__}'
            if status == 'pass':
                self.passing[final_sha] = final
                # Authoring is lazy at a check in the local loop, never at finish.
                gate, _ = self._gate(final, final_sha)
                final_gate = {k: gate.get(k) for k in ('label', 'reason', 'wall_seconds', 'timed_out')}
        passing = {sha: category(self.gates[sha], self.mode) for sha in self.passing}
        public_only = next(reversed(passing), final_sha)
        chosen_sha = min(reversed(passing), key=lambda sha: RANK[passing[sha]]) if passing else final_sha
        chosen = self.passing[chosen_sha] if passing else final
        rec = {'rule': 'spec_rank_among_public_passing' if passing else 'c_rule_no_public_pass',
               'final_sha256': final_sha, 'final_public_status': status, 'judged_after_run': judged,
               'final_gate': final_gate,
               'chosen_sha256': chosen_sha, 'chosen_category': passing.get(chosen_sha),
               'public_only_sha256': public_only, 'public_only_category': passing.get(public_only),
               'replaced': chosen_sha != final_sha, 'differs_from_public_only': chosen_sha != public_only,
               'public_passing': [{'sha256': sha, 'category': rank, 'label': self.gates[sha]['label']}
                                  for sha, rank in passing.items()],
               'post_run_seconds': round(time.perf_counter() - started, 3)}
        self.record['acceptance'] = rec
        return chosen, rec

    def finalize(self, *, gross=None, net=None) -> dict:
        fork = self.record['fork_of']
        if self.mode == 'tdd-esc' and fork and self.record['escalation'] is None and (
                fork.get('check_prefix') is not None or any(c['action'] >= fork['action'] for c in self.record['checks'])):
            self.record['escalation'] = {'requested': False, 'delivered': False, 'matches_source_point': False,
                                         'escalation_skipped': 'diverged'}
        reports = self.record['reports']
        out = self.record | {
            'reports_delivered': len(reports), 'pass_reports': self.pass_reports,
            'components': sorted({r['component'] for r in reports}), 'gate_runs': sum(self.gate_attempts.values()),
            'gate_timeouts': self.gate_timeouts,
            'gate_seconds': round(self.gate_seconds, 3), 'hook_seconds': round(self.hook_seconds, 3),
            'spec_author_seconds': round(self.spec_author_seconds, 3),
            'frontier_wait_seconds': round(self.frontier_wait_seconds, 3),
            'local_coding_seconds_gross': gross, 'local_coding_seconds_net': net,
        }
        write_json(self.out_dir / 'summary.json', out)
        return out


def build_controller_from_spec(*, arm, spec, study, out_dir, statement, plan_text, task_id, docker_runner=None):
    cfg = spec.get('f4') or {}
    prompt = f3_specs.F3_SPEC_PROMPT_ID
    pinned = {'spec_prompt_id': prompt, 'spec_prompt_sha256': f3_specs.SPEC_PROMPT_SHA256[prompt],
              'templates_sha256': TEMPLATES_SHA256, 'max_reports': MAX_SPEC_REPORTS,
              'max_author_attempts': f3_specs.DEFAULT_MAX_AUTHOR_ATTEMPTS}
    if arm == 'F4-tdd-esc':
        pinned.update(prompt_id=ESC_PROMPT_ID, prompt_sha256=f3_augment.F3_PROMPT_SHA256[ESC_PROMPT_ID])
    for key, expected in pinned.items():
        if cfg.get(key, expected) != expected:
            raise ValueError(f'F4 requires {key}={expected!r}')

    provider = None
    if arm == 'F4-tdd-esc':
        prov = cfg.get('provider') or {}
        name = prov.get('provider', 'api')
        cache_dir = None
        if prov.get('cache', True) and name != 'fixed':
            cache_dir = (Path(prov.get('cache_dir') or study / 'f4' / 'artifacts' / 'review')
                         / f"{arm}-s{spec.get('seed')}-d{int(spec.get('draw_index') or 1)}")
        provider = f3_augment.make_provider(
            name, cache_dir=cache_dir, allow_new=prov.get('allow_new', True),
            model=prov.get('model', f3_augment.DEFAULT_F3_MODEL), effort=prov.get('effort', f3_augment.DEFAULT_F3_EFFORT),
            max_completion_tokens=prov.get('max_completion_tokens', f3_augment.DEFAULT_F3_MAX_TOKENS),
            ledger_path=prov.get('ledger_path'), fixed_text=prov.get('text'))

    lazy = f3_specs.F3LazySpec(
        task_id=task_id, statement=statement, task_bundle_dir=study / 'bundles' / task_id,
        spec_dir=Path(cfg.get('spec_dir') or study / 'f3' / 'specs'), allow_author=bool(cfg.get('lazy_author', True)),
        model=cfg.get('spec_model', f3_specs.DEFAULT_F3_SPEC_MODEL),
        effort=cfg.get('spec_effort', f3_specs.DEFAULT_F3_SPEC_EFFORT),
        max_completion_tokens=int(cfg.get('spec_max_completion_tokens', f3_specs.DEFAULT_F3_SPEC_MAX_TOKENS)),
        ledger_path=cfg.get('spec_ledger_path'), docker_runner=docker_runner, allowed_sources=(prompt,))
    return F4Controller(arm=arm, statement=statement, plan_text=plan_text, task_id=task_id, out_dir=out_dir,
                        spec=lazy, provider=provider, docker_runner=docker_runner, fork_of=spec.get('fork_of'),
                        judge_time_limit_s=float(cfg.get('judge_time_limit_s', f3_gate.DEFAULT_JUDGE_TIME_LIMIT)))
