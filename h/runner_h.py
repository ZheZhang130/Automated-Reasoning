"""Run H1 with the frozen A/B agent, or score recorded bytes offline."""
import asyncio
import contextlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from evaluation.pricing import request_cost
from guided_agent import backend
from guided_agent.common import (MODEL, PROFILE, SEED, read_json, settings, sha256_bytes, sha256_text, utc_now, write_json)

from . import ledger_h, policies, reasoning_assist, verify_local
from .firewall import Firewall, FirewallError

RECORD_SCHEMA = 'csc2108-h1-run-v1'
OLLAMA_ENDPOINT = 'http://127.0.0.1:11435'
OLLAMA_VERSION = '0.40.19'
JUDGE_IMAGE = 'csc2108-judge:0.2.1'
JUDGE_VERSION = '0.2.1'
RETRYABLE = frozenset({'ollama_connection_reset', 'docker_transport'})
DOCKER_TRANSPORT = re.compile(
    r'error during connect|cannot connect to the docker daemon|docker engine is not running|'
    r'dockerdesktoplinuxengine|error response from daemon: (?:rpc error|.*connection reset)|'
    r'judge (?:load|info|docker run) failed.*(?:unexpected eof|connection reset|broken pipe)|'
    r'connection to (?:the )?docker.*(?:reset|closed)', re.I | re.S)


# Probe-stop rule shared by every H2 policy: a first reply over 1,024 tokens (or a truncated Turn 1) is rejected by H-P,
# H-P-Strict, H-P-AST, H-P-Stress-EA, H-P-Verify-EA, H-AR-Verify-Gated and R0 alike, so the probe stops after Turn 1.
H2_PROBE_STOP_MODES = ('h2-probe',)
H2_PROBE_FIRST_REPLY_STOP_TOKENS = 1024
PROBE_STOP_REASON_FIRST_REPLY = 'first_reply_over_1024'

_SOLUTION_PATH = r'(?:["\']?)(?:[\w.~$/{}-]*/)?solution\.py(?![\w.])'
_WRITE_TO_SOLUTION = (
    re.compile(r'>{1,2}\s*' + _SOLUTION_PATH),                                          # > solution.py, >> /workspace/solution.py
    re.compile(r'\btee\b[^|;&\n]*?(?<![\w.])' + _SOLUTION_PATH),                         # tee [-a] solution.py
    re.compile(r'\bsed\s+(?:-[A-Za-z]*i\w*|--in-place)\b[^|;&\n]*?(?<![\w.])' + _SOLUTION_PATH),
    re.compile(r'\b(?:cp|mv|install)\b[^|;&\n]*?\s' + _SOLUTION_PATH + r'["\']?\s*(?=$|[;&|])', re.M),  # target = last arg
    re.compile(r'\bof=' + _SOLUTION_PATH),                                               # dd of=solution.py
    re.compile(r'\bopen\(\s*["\'][^"\']*solution\.py["\']\s*,\s*["\'][wax+]'),            # open('solution.py', 'w')
    re.compile(r'(?<![\w.])solution\.py(?![\w.])[^\n]*\b(?:write_text|write_bytes)\(|\b(?:write_text|write_bytes)\([^\n]*solution\.py'),
    re.compile(r'\b(?:patch|truncate)\b[^|;&\n]*(?<![\w.])' + _SOLUTION_PATH),
)


def command_writes_solution(command):
    """True when the shell command syntactically writes or rewrites ``solution.py`` (redirect, tee, sed -i, cp/mv onto it,
    ``open(..., 'w')`` ...). Reading it (``cat``) or running it (``python solution.py < sample``) is NOT a write."""
    if not isinstance(command, str) or 'solution.py' not in command:
        return False
    return any(pattern.search(command) for pattern in _WRITE_TO_SOLUTION)


class FrontierFailure(RuntimeError):
    pass


class JudgeIntegrityError(RuntimeError):
    pass


class ZeroApiViolationError(RuntimeError):
    """A `$0` API mode (or a `--zero-api` run) tried to reach a frontier transport or a paid ledger."""


def _blocked_api_chat(*args, **kwargs):
    raise ZeroApiViolationError('zero-API scope: frontier/ledger transport blocked before any network or ledger call')


@contextlib.contextmanager
def zero_api_scope(active=True):
    """While active, `ledger_h.api_chat` (the only paid-request path) raises before touching network or ledger."""
    if not active:
        yield
        return
    original = ledger_h.api_chat
    ledger_h.api_chat = _blocked_api_chat
    try:
        yield
    finally:
        ledger_h.api_chat = original


def require_api_allowed(zero_api, what):
    if zero_api:
        raise ZeroApiViolationError(f'zero-API run refused {what}')


class HApiCoder:
    """Frozen B request interface with one durable ledger slot per cell and turn."""
    model_label = ledger_h.MODEL

    def __init__(self, *, study, cell, log_path, transport=None, zero_api=False):
        require_api_allowed(zero_api, 'a frontier coder')
        self.study, self.cell, self.log_path, self.transport = study, cell, log_path, transport
        self.calls = []
        self.error_category = None

    def __call__(self, messages, timeout):
        from minisweagent.exceptions import LimitsExceeded

        config = policies.FRONTIER
        if len(self.calls) >= config['max_requests']:
            raise LimitsExceeded({'role': 'exit', 'content': 'FrontierRequestLimit',
                                  'extra': {'exit_status': 'FrontierRequestLimit', 'submission': ''}})
        clean = [{'role': message['role'], 'content': message.get('content') or ''} for message in messages]
        slot = self.cell | {'stage': 'frontier', 'turn': len(self.calls) + 1}
        identity = slot | {'policy_sha256': policies.policy_sha256(self.cell['mode'])}
        entry = identity | {'kind': 'coder', 'condition': 'B', 'purpose': 'h1', 'request_slot': slot}
        started = time.monotonic()
        try:
            receipt = ledger_h.api_chat(messages=clean, entry=entry, identity=identity, study=self.study,
                                        effort=config['effort'], max_completion_tokens=config['max_completion_tokens'],
                                        timeout=config['timeout'], remaining_timeout=timeout, transport=self.transport)
        except Exception as error:
            self.error_category = 'ledger_refusal' if isinstance(error, ledger_h.LedgerRefusal) else 'provider_failure'
            self._log({'turn': slot['turn'], 'state': 'refused', 'error': str(error),
                       'error_category': self.error_category, 'wait_seconds': time.monotonic() - started})
            raise

        tokens = receipt.get('token_usage') or {}
        replay = receipt['cache_hit']
        state = receipt['state']
        self._log({'turn': slot['turn'], 'state': state, 'ledger_index': receipt['ledger_index'],
                   'resume_key': receipt['resume_key'], 'cache_hit': replay, 'finish_reason': receipt.get('finish_reason'),
                   'request_id': receipt.get('request_id'), 'usage': receipt.get('usage'), 'token_usage': tokens,
                   'standard_usd': receipt.get('cost_usd_standard'),
                   'cached_discounted_usd': request_cost(tokens.get('input_tokens'), tokens.get('output_tokens'),
                                                          tokens.get('cached_input_tokens')),
                   'conservative_usd': receipt.get('cost_usd_conservative', receipt['bound_usd_conservative']),
                   'new_spend_usd': receipt['new_spend_usd'], 'api_wait_seconds': receipt.get('latency_seconds'),
                   'wait_seconds': time.monotonic() - started, 'error': receipt.get('error')})
        if state != 'completed':
            self.error_category = 'provider_request_pending' if state == 'pending' else 'provider_failure'
            raise FrontierFailure(f'H1 ledger request {receipt["ledger_index"]}: {state}')
        # Match frozen B's rendering of all non-length finish reasons. The guard sees the raw reason above.
        finish = 'length' if receipt.get('finish_reason') == 'length' else 'stop'
        return receipt['text'], finish, receipt.get('usage')

    def _log(self, call):
        self.calls.append(call)
        write_json(self.log_path, self.calls)


def _accounting(local, frontier, har=None):
    calls = (frontier or {}).get('calls', ())
    billed = [call for call in calls if call.get('ledger_index') is not None]
    tokens = ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_tokens')
    prices = ('standard_usd', 'cached_discounted_usd', 'conservative_usd', 'new_spend_usd')
    verif = (local or {}).get('verification') or {}
    a2_gpu_s = float(verif.get('attempt2_gpu_s') or 0.0)
    a2_turns = list(((verif.get('attempt2') or {}).get('stage') or {}).get('turns') or ())
    local_turns = list((local or {}).get('turns') or ()) + a2_turns
    base = {
        'frontier_requests': len(billed), 'frontier_fresh_requests': sum(not call['cache_hit'] for call in billed),
        'frontier_cache_hits': sum(call['cache_hit'] for call in billed),
        'frontier_api_wait_seconds': math.fsum(call.get('api_wait_seconds') or 0 for call in billed),
        'frontier_new_api_wait_seconds': math.fsum(call.get('api_wait_seconds') or 0 for call in billed
                                                   if not call['cache_hit']),
        'frontier_missing_usage_requests': sum(call.get('standard_usd') is None for call in billed),
        'local_inference_seconds': (local or {}).get('inference_seconds', 0.0) + a2_gpu_s,
        'local_prompt_tokens': sum(t.get('prompt_tokens') or 0 for t in local_turns),
        'local_completion_tokens': sum(t.get('completion_tokens') or 0 for t in local_turns),
        'verification_attempt2_inference_seconds': a2_gpu_s,
        'verification_attempt2_completion_tokens': sum(t.get('completion_tokens') or 0 for t in a2_turns),
        'verification_exec_seconds': float(verif.get('exec_seconds') or 0.0),
        'verification_container_overhead_seconds': float(verif.get('container_overhead_seconds') or 0.0),
        **{key: math.fsum(call.get(key) or 0 for call in billed) for key in prices},
        **{key: sum(call['token_usage'].get(key) or 0 for call in billed) for key in tokens},
    }
    if har is not None:
        assist = har.get('assist') or {}
        har_local = har.get('local') or {}
        har_verif = har.get('verification') or {}
        called = bool(assist.get('called'))
        assist_std = float(assist.get('usd_std') or 0.0)
        assist_cached = float(assist.get('usd_cached') or 0.0)
        assist_cons = float(assist.get('usd_conservative') or 0.0)
        assist_new = float(assist.get('new_spend_usd') or 0.0)
        har_gpu = float(har_local.get('gpu_seconds') or 0.0) + float((har_verif.get('v2') or {}).get('gpu_s') or 0.0)
        har_comp = int(har_local.get('completion_tokens') or 0)
        base['standard_usd'] = math.fsum((base['standard_usd'], assist_std))
        base['cached_discounted_usd'] = math.fsum((base['cached_discounted_usd'], assist_cached))
        base['conservative_usd'] = math.fsum((base['conservative_usd'], assist_cons))
        base['new_spend_usd'] = math.fsum((base['new_spend_usd'], assist_new))
        base['local_inference_seconds'] = base['local_inference_seconds'] + har_gpu
        base['local_completion_tokens'] = base['local_completion_tokens'] + har_comp
        base['har_assist_requests'] = int(called)
        base['har_assist_standard_usd'] = assist_std
        base['har_assist_cached_usd'] = assist_cached
        base['har_assist_conservative_usd'] = assist_cons
        base['har_repair_inference_seconds'] = har_gpu
        base['har_repair_completion_tokens'] = har_comp
    return base


def _write_bytes(path, content, *, immutable=False):
    if path.resolve() != path.absolute():
        raise FirewallError(f'Candidate output redirects: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    if immutable and path.exists():
        if _read_bytes(path) != content:
            raise RuntimeError(f'Immutable snapshot differs: {path}')
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(content)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _read_bytes(path):
    path = Path(path)
    if path.is_symlink() or path.resolve() != path.absolute():
        raise FirewallError(f'Candidate file redirects: {path}')
    return path.read_bytes()


def _sizes(source):
    return {'source_sha256': sha256_bytes(source), 'code_lines': len(source.splitlines()), 'code_bytes': len(source)} \
        if source is not None else {'source_sha256': None, 'code_lines': None, 'code_bytes': None}


def _error_category(error, *, ollama=False):
    for item in _causes(error):
        message = str(item)
        if ollama and (isinstance(item, ConnectionResetError) or getattr(item, 'winerror', None) == 10054
                       or re.search(r'\b(?:winerror 10054|connection reset by peer|server disconnected without sending a response)\b',
                                    message, re.I)):
            return 'ollama_connection_reset'
        details = (getattr(item, 'stderr', None) or getattr(item, 'stdout', None) or '')
        if isinstance(details, bytes):
            details = details.decode('utf-8', errors='replace')
        if DOCKER_TRANSPORT.search(message + ' ' + details):
            return 'docker_transport'
    return 'ollama_error' if ollama else 'infrastructure_error'


def _causes(error):
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        yield error
        error = error.__cause__ or error.__context__


async def _ollama_post(payload, timeout, remaining):
    import httpx

    # HTTP phase timeouts alone are inactivity timeouts. The outer deadline cancels
    # the request and closes the HTTP connection even if response bytes keep arriving.
    async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
        async with asyncio.timeout(min(timeout, remaining)):
            response = await client.post(OLLAMA_ENDPOINT + '/api/chat', json=payload)
            response.raise_for_status()
            return response.json()


def ollama_timeout(remaining_seconds):
    return min(180, max(1.0, remaining_seconds))


def _local_model(runtime, session, transport):
    from litellm import ModelResponse
    from litellm.llms.ollama.chat.transformation import OllamaChatConfig
    from litellm.litellm_core_utils.prompt_templates.common_utils import _parse_content_for_reasoning
    from minisweagent.exceptions import InterruptAgentFlow

    class HLocalModel(runtime.LitellmTextbasedModel):
        abort_exceptions = [*runtime.LitellmTextbasedModel.abort_exceptions, InterruptAgentFlow, Exception]

        def _query(self, messages, **kwargs):
            config = self.config.model_kwargs
            remaining = session.remaining()
            if remaining <= 0:
                raise runtime.v3.limits('Deadline')
            timeout = ollama_timeout(remaining)
            config['timeout'] = timeout
            options = dict(config['extra_body']['options'])
            if session.turn1_num_predict is not None and len(session.turns) == 0:
                options['num_predict'] = session.turn1_num_predict
            payload = OllamaChatConfig().transform_request(
                MODEL, messages, options | {'think': config['think'],
                                            'keep_alive': config['keep_alive']}, {}, {})
            capture = self.capture
            capture.requests.append(payload)
            runtime.save(capture.path.with_name('ollama-requests.json'), capture.requests)
            started = time.perf_counter()
            metrics = {}
            ollama_eval_seconds = None
            try:
                raw = (transport(payload, timeout, remaining) if transport is not None
                       else asyncio.run(_ollama_post(payload, timeout, session.remaining())))
                capture.responses.append(raw)
                runtime.save(capture.path, capture.responses)
                metrics = {'prompt_tokens': policies.token_count(raw.get('prompt_eval_count')),
                           'completion_tokens': policies.token_count(raw.get('eval_count')),
                           'finish_reason': raw.get('done_reason')}
                durations = raw.get('prompt_eval_duration'), raw.get('eval_duration')
                if all(type(value) is int and value >= 0 for value in durations):
                    ollama_eval_seconds = sum(durations) / 10 ** 9
                message = dict(raw['message'])
                if 'thinking' in message:
                    message['reasoning_content'] = message.pop('thinking')
                elif isinstance(message.get('content'), str):
                    message['reasoning_content'], message['content'] = _parse_content_for_reasoning(message['content'])
                return ModelResponse(model=self.config.model_name, choices=[{
                    'index': 0, 'finish_reason': 'length' if metrics['finish_reason'] == 'length' else 'stop',
                    'message': message}], usage={key: value or 0 for key, value in metrics.items() if key.endswith('_tokens')})
            except TimeoutError:
                metrics['canceled'] = True
                raise runtime.v3.limits('Deadline') from None
            except Exception as error:
                session.error_category = _error_category(error, ollama=True)
                raise
            finally:
                elapsed = time.perf_counter() - started
                session.inference_seconds += elapsed
                gpu = elapsed if ollama_eval_seconds is None else ollama_eval_seconds
                session.gpu_seconds += gpu
                metrics['gpu_seconds'] = gpu
                metrics['inference_seconds'] = elapsed
                session.metrics = metrics

    return HLocalModel


def _extract_public_failure_evidence(result):
    """Extract deployable PUBLIC_FAIL evidence dict from a public judge result, or None."""
    ff = result.get('first_failure')
    if isinstance(ff, dict) and ff.get('verdict') in reasoning_assist.T2_VERDICTS:
        ev = {'verdict': ff['verdict'], 'input': ff.get('input') or ''}
        if ff['verdict'] == 'WA':
            ev['expected'] = ff.get('expected') if isinstance(ff.get('expected'), str) else ''
            ev['actual'] = ff.get('actual') if isinstance(ff.get('actual'), str) else ''
        ev['stderr_tail'] = ff.get('stderr_tail') or ''
        return ev
    report = result.get('report') or ''
    m = re.search(r'First failure:\s*case\s*\S+:\s*(WA|RE|TLE)\b', report)
    if not m:
        return None
    verdict = m.group(1)
    sections = {}
    cur = None
    for line in report.replace('\r\n', '\n').split('\n'):
        hdr = re.fullmatch(r'---\s*(input|expected|actual|stderr[^-]*)\s*---', line.strip())
        if hdr:
            key = 'stderr_tail' if hdr.group(1).startswith('stderr') else hdr.group(1)
            cur = key
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    ev = {'verdict': verdict, 'input': '\n'.join(sections.get('input', ())).strip('\n'),
          'stderr_tail': '\n'.join(sections.get('stderr_tail', ())).strip('\n')}
    if verdict == 'WA':
        ev['expected'] = '\n'.join(sections.get('expected', ())).strip('\n')
        ev['actual'] = '\n'.join(sections.get('actual', ())).strip('\n')
    return ev


class _Session:
    def __init__(self, out, work, mode, coder, seconds, *, attempt2=False, turn1_num_predict=None,
                 har_mode=False, har_repair=False, task_override=None, initial_source=None, max_actions=None,
                 wall_deadline=None, statement_chars=None):
        self.out, self.work, self.mode, self.coder, self.seconds = out, work, mode, coder, seconds
        self.statement_chars = statement_chars
        # `seconds` is the local CODING clock (first model query -> last turn; excludes runtime open and judge
        # up/down); `wall_deadline` is the separate outer wall-clock safety cap on the whole attempt.
        self.wall_deadline = wall_deadline
        self.gpu_seconds = 0.0
        self.attempt2 = attempt2
        self.turn1_num_predict = turn1_num_predict
        self.har_mode = har_mode
        self.har_repair = har_repair
        self.task_override = task_override
        self.initial_source = initial_source
        self.max_actions = max_actions
        self.started = self.deadline = None
        self.actions = self.repairs = self.format_errors = self.truncations = 0
        self.inference_seconds = self.replayed_wait_seconds = self.elapsed = 0.0
        self.turns, self.checks = [], []
        self.metrics = {}
        self.shadow = self.guard_source = self.error_category = self.escalation_reason = None
        # `write_sha256s`: hash after every *write attempt* on solution.py (never after cat / python solution.py).
        self.write_sha256s = []
        self.command_writes = []
        self.first_failure_evidence = None
        self.first_failure_source = None
        self.first_failure_snapshot = None
        # Latest authoritative public failure (bytes + evidence + snapshot), aligned to the judged source.
        self.latest_failure_evidence = None
        self.latest_failure_source = None
        self.latest_failure_snapshot = None
        self.judged_sources = []
        self.solution_after_turn = []
        self.probe_stopped_reason = None
        self.har_t2_gate_skipped = False
        self.har_t2_window = False
        self.har_t2_stall = 'none'
        self.har_t2_passed = False

    def remaining(self):
        return min(self.deadline - time.monotonic(),
                   self.seconds - (time.perf_counter() - self.started) - self.replayed_wait_seconds)

    def stage(self, *, exit_status=None, digest=None):
        t1 = self.turns[0] if self.turns else None
        t1_tok = t1['completion_tokens'] if t1 else None
        t1_fin = t1['finish_reason'] if t1 else None
        early_aborted = bool(
            self.turn1_num_predict is not None and t1 is not None
            and ((t1_tok is not None and t1_tok >= self.turn1_num_predict) or t1_fin == 'length')
        )
        out = {'exit_status': exit_status, 'submission_sha256': digest, 'actions': self.actions,
               'repairs': self.repairs, 'elapsed_seconds': self.elapsed, 'inference_seconds': self.inference_seconds,
               'coding_seconds': self.elapsed, 'gpu_seconds': self.gpu_seconds,
               'replayed_wait_seconds': self.replayed_wait_seconds,
               'turns': self.turns, 'first_reply_tokens': t1_tok,
               'stage1_turn1_num_predict': self.turn1_num_predict, 'early_aborted': early_aborted,
               'public_checks': self.checks, 'truncations': self.truncations, 'format_errors': self.format_errors,
               'public_failures': sum(not policies.public_pass(check) for check in self.checks if check['authoritative']),
               'public_hash_mismatches': sum(not check['authoritative'] for check in self.checks),
               'error_category': self.error_category, 'escalation_reason': self.escalation_reason}
        if self.har_mode:
            out.update(har_t2_stall=self.har_t2_stall, har_t2_passed=self.har_t2_passed,
                       first_failure_evidence=self.first_failure_evidence,
                       first_failure_snapshot=self.first_failure_snapshot,
                       first_failure_source_sha256=(sha256_bytes(self.first_failure_source)
                                                    if self.first_failure_source else None),
                       write_sha256s=list(self.write_sha256s),
                       command_writes=list(self.command_writes),
                       latest_failure_evidence=self.latest_failure_evidence,
                       latest_failure_snapshot=self.latest_failure_snapshot,
                       latest_failure_source_sha256=(sha256_bytes(self.latest_failure_source)
                                                     if self.latest_failure_source is not None else None),
                       judged_sources=list(self.judged_sources),
                       solution_after_turn=list(self.solution_after_turn),
                       probe_stopped_reason=self.probe_stopped_reason,
                       har_t2_gate_skipped=self.har_t2_gate_skipped)
        return out

    def record_command(self, action_index, command, before, after, declared_write=None):
        """Log `(sha_before, sha_after, is_write)` for a non-test command and extend `write_sha256s` only on a write.

        A command is a write when the bytes of ``solution.py`` changed OR it syntactically writes the file (so a rewrite of
        identical bytes is still a write attempt). `cat` and `python solution.py < sample` leave the bytes unchanged and
        match no write syntax, hence never enter `write_sha256s` and can never produce `identical_rewrite`.
        """
        sha_before = sha256_bytes(before) if before is not None else None
        sha_after = sha256_bytes(after) if after is not None else None
        by_hash = sha_before != sha_after
        by_syntax = bool(command_writes_solution(command) if declared_write is None else declared_write)
        is_write = by_hash or by_syntax
        self.command_writes.append({'action_index': action_index, 'sha_before': sha_before, 'sha_after': sha_after,
                                    'is_write': is_write, 'by_hash': by_hash, 'by_syntax': by_syntax,
                                    'command_sha256': sha256_text(command)})
        if is_write and sha_after is not None:
            self.write_sha256s.append(sha_after)
        return is_write

    def _persist_snapshot(self, name, source):
        relative = Path('snapshots') / name
        _write_bytes(self.out / relative, source, immutable=True)
        return relative.as_posix()

    def public_check(self, action, result, source):
        binding = _sizes(source)
        digest = binding['source_sha256']
        status = ('passed' if result['status'] == 'pass' else 'failed')
        judged_digest = result.get('code_sha256')
        authoritative = judged_digest == sha256_bytes(source or b'')
        check = {'action_index': action, 'status': status, 'authoritative': authoritative,
                 'judge_source_sha256': judged_digest,
                 'passed': result.get('passed'), 'total': result.get('total'), **binding}
        if status == 'passed' and authoritative and not policies.public_pass(check):
            raise JudgeIntegrityError('Public PASS lacks an all-cases verdict for a candidate')
        failing = self.coder is None and authoritative and not policies.public_pass(check)
        telemetry = self.har_mode and self.coder is None
        ev = _extract_public_failure_evidence(result) if failing and (telemetry or self.first_failure_evidence is None) else None
        if self.coder is None and policies.public_pass(check):
            relative = Path('snapshots') / f'action-{action:02d}-{digest[:12]}.py'
            _write_bytes(self.out / relative, source, immutable=True)
            check['snapshot'] = relative.as_posix()
        elif failing and self.first_failure_evidence is None and ev is not None:
            self.first_failure_evidence = ev
            self.first_failure_source = source
            if self.har_mode:
                relative = Path('snapshots') / f'first-failure-{digest[:12]}.py'
                _write_bytes(self.out / relative, source, immutable=True)
                self.first_failure_snapshot = relative.as_posix()
        if telemetry and source is not None:
            # G-03: every judged source (pass AND fail, authoritative or not) is persisted as an immutable snapshot.
            if 'snapshot' not in check:
                check['snapshot'] = self._persist_snapshot(f'action-{action:02d}-{digest[:12]}.py', source)
            self.judged_sources.append({'action_index': action, 'source_sha256': digest, 'snapshot': check['snapshot'],
                                        'status': status, 'authoritative': authoritative,
                                        'passed': check.get('passed'), 'total': check.get('total')})
            if failing:
                check['failure_evidence'] = ev
                self.latest_failure_evidence = None if ev is None else dict(ev) | {'source_sha256': digest,
                                                                                   'action_index': action}
                self.latest_failure_source = source
                self.latest_failure_snapshot = check['snapshot']
        self.checks.append(check)
        return check

    def _solution_after_turn(self, turn_index, solution):
        """Hash + immutable snapshot of `solution.py` as it stands after this turn (None when no file exists yet)."""
        if solution is None:
            entry = {'turn_index': turn_index, 'sha256': None, 'snapshot': None, 'code_bytes': None, 'code_lines': None}
        else:
            digest = sha256_bytes(solution)
            entry = {'turn_index': turn_index, 'sha256': digest,
                     'snapshot': self._persist_snapshot(f'turn-{turn_index:02d}-{digest[:12]}.py', solution),
                     'code_bytes': len(solution), 'code_lines': len(solution.splitlines())}
        self.solution_after_turn.append(entry)
        return entry

    def turn(self, agent, started, actions_before, checks_before, format_error, status):
        env = agent.env
        self.elapsed = time.perf_counter() - self.started + self.replayed_wait_seconds
        self.actions = env.budget.actions
        self.repairs = min(env.budget.repairs, env.budget.repair_limit)
        action = self.actions if self.actions > actions_before else None
        check = self.checks[-1] if len(self.checks) > checks_before else None
        call = self.coder.calls[-1] if self.coder and len(self.coder.calls) > len(self.turns) else None
        metrics = self.metrics if self.coder is None else (call or {})
        usage = (call or {}).get('usage') or {}
        source = env.last_candidate if action is not None else None
        turn = {'turn_index': len(self.turns) + 1, 'action_index': action, 'actions_used': self.actions,
                'repairs': self.repairs, 'elapsed_seconds_start': started - self.started,
                'elapsed_seconds_end': self.elapsed, 'prompt_tokens': metrics.get('prompt_tokens', usage.get('prompt_tokens')),
                'completion_tokens': metrics.get('completion_tokens', usage.get('completion_tokens')),
                'finish_reason': metrics.get('finish_reason'), 'is_format_error': format_error,
                'public_check_result': check, 'exit_status': status, 'canceled': metrics.get('canceled', False),
                **_sizes(source)}
        if self.coder is None:
            wall = self.elapsed - (started - self.started)
            gpu, inference = metrics.get('gpu_seconds'), metrics.get('inference_seconds')
            turn.update(gpu_seconds=gpu, inference_seconds=inference, wall_seconds=wall,
                        cpu_seconds=None if inference is None else max(0.0, wall - inference))
            if self.har_mode:
                turn['writes_so_far'] = len(self.write_sha256s)
                turn['solution_after_turn'] = self._solution_after_turn(len(self.turns) + 1, env.last_candidate)
        self.format_errors += format_error
        self.truncations += turn['finish_reason'] == 'length'
        self.turns.append(turn)
        write_json(self.work / 'turns.json', self.turns)
        return source, check


def _session_classes(runtime, judge, task_id, session):
    from minisweagent.exceptions import FormatError, InterruptAgentFlow

    class HEnvironment(runtime.Environment):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if session.initial_source is not None and hasattr(self, 'source') and self.source is None:
                self.source = session.initial_source
                self.last_candidate = session.initial_source

        def execute(self, action, cwd='', *, timeout=None):
            command = action.get('command', '')
            if isinstance(command, str) and runtime.TEST_PATTERN.fullmatch(command):
                return self._public_judge(command)
            before = self.last_candidate
            result = super().execute(action, cwd, timeout=timeout)
            if session.har_mode and isinstance(command, str):
                # G-04: only a write attempt on solution.py extends write_sha256s (cat / python solution.py never do).
                hook = getattr(self, 'declares_candidate_write', None)
                session.record_command(self.budget.actions, command, before, self.last_candidate,
                                       declared_write=None if hook is None else bool(hook(command)))
            return result

        def _public_judge(self, command):
            remaining = session.remaining()
            if remaining <= 0:
                raise runtime.v3.limits('Deadline')
            self.budget.before()
            started = time.monotonic()
            source = self.snapshot()
            digest = sha256_bytes(source or b'')
            remaining = session.remaining()
            if remaining <= 0:
                raise runtime.v3.limits('Deadline')
            if session.coder is None:
                try:
                    result = _bounded_public_run(judge, task_id, source or b'', min(120.0, remaining))
                except subprocess.TimeoutExpired:
                    raise runtime.v3.limits('Deadline') from None
            else:
                result = judge.run(task_id, source or b'', timeout=max(10.0, min(120.0, remaining)))
            self.last_candidate = source
            if result.get('status') == 'infrastructure_error':
                session.error_category = _error_category(RuntimeError(result.get('error') or 'Judge failure'))
                raise runtime.v3.limits('InfrastructureError')
            if (result.get('task_id') != task_id or result.get('suite') != 'public'
                    or result.get('status') not in ('pass', 'candidate_failure')):
                raise JudgeIntegrityError('Public verdict does not bind to the task and suite')
            check = session.public_check(self.budget.actions, result, source)
            output = {'output': result.get('report', ''), 'returncode': 0 if result['status'] == 'pass' else 1,
                      'exception_info': ''}
            self.evidence.append({'command': command, 'action': self.budget.actions,
                                  'elapsed_seconds': time.monotonic() - started, 'source_sha256': digest,
                                  'recognized_public_test': True, 'public_status': result['status'], **output})
            self.budget.tested(check['source_sha256'], output['returncode'])
            return output

    class HAgent(runtime.Agent):
        def run(self, task='', **kwargs):
            session.started = time.perf_counter()
            if session.coder is None:
                self.env.deadline = time.monotonic() + session.seconds
                if session.wall_deadline is not None:
                    self.env.deadline = min(self.env.deadline, session.wall_deadline)
            else:
                self.env.deadline -= math.ceil(session.seconds) - session.seconds
            session.deadline = self.env.deadline
            if session.task_override is not None:
                task = session.task_override
            return super().run(task, **kwargs)

        def step(self):
            started = time.perf_counter() + session.replayed_wait_seconds
            actions_before, checks_before = self.env.budget.actions, len(session.checks)
            session.metrics = {}
            status, format_error = None, False
            try:
                result = super().step()
            except FormatError as error:
                format_error, interrupt = True, error
            except InterruptAgentFlow as error:
                status = error.messages[-1].get('extra', {}).get('exit_status')
                interrupt = error
            except Exception:
                session.turn(self, started, actions_before, checks_before, False, None)
                raise
            else:
                interrupt = None
            if self.n_calls > len(session.turns):
                source, check = session.turn(self, started, actions_before, checks_before, format_error, status)
                self._apply_policy(check, source, status, interrupt)
            if interrupt is not None:
                raise interrupt
            return result

        def query(self):
            coder = session.coder
            before = len(coder.calls) if coder else 0
            try:
                return super().query()
            finally:
                if coder and len(coder.calls) > before:
                    call = coder.calls[-1]
                    if call.get('cache_hit'):
                        elapsed = max(0, (call.get('api_wait_seconds') or 0) - call['wait_seconds'])
                        session.replayed_wait_seconds += elapsed
                        session.deadline -= elapsed
                        self.env.deadline -= elapsed

        def _apply_policy(self, check, source, status, interrupt):
            if (session.coder is None and session.mode in H2_PROBE_STOP_MODES and len(session.turns) == 1
                    and session.probe_stopped_reason is None and status not in ('Deadline', 'InfrastructureError')):
                first = session.turns[0]
                tokens = first.get('completion_tokens')
                if ((type(tokens) is int and tokens > H2_PROBE_FIRST_REPLY_STOP_TOKENS)
                        or first.get('finish_reason') == 'length'):
                    # Every H2 policy rejects this cell at Turn 1; further probe turns cannot change any decision.
                    session.probe_stopped_reason = PROBE_STOP_REASON_FIRST_REPLY
                    session.escalation_reason = PROBE_STOP_REASON_FIRST_REPLY
                    if isinstance(interrupt, FormatError):
                        self.add_messages(*interrupt.messages)
                    self.env.last_candidate = source
                    raise runtime.v3.limits('Escalated')
            if session.coder is None and session.mode not in policies.PROBE_MODES:
                if session.har_repair:
                    if status in ('Deadline', 'TimeExceeded', 'InfrastructureError'):
                        return
                    max_act = (session.max_actions
                               or (reasoning_assist.G3_ASSISTED_MAX_ACTIONS if session.attempt2
                                   else reasoning_assist.REPAIR_MAX_ACTIONS))
                    if session.attempt2 and check and policies.public_pass(check):
                        session.guard_source = source
                        raise runtime.v3.limits('Attempt2PublicPass')
                    if check and policies.public_pass(check) and session.actions >= max_act:
                        session.guard_source = source
                        raise runtime.v3.limits('RepairPublicPass')
                    if status == 'Submitted':
                        return
                    if (session.truncations or session.format_errors
                            or session.elapsed > session.seconds
                            or session.actions >= max_act):
                        session.escalation_reason = 'har_attempt2_limit' if session.attempt2 else 'har_repair_limit'
                        self.env.last_candidate = source
                        raise runtime.v3.limits('Escalated')
                    return
                cut_name = 'H2-Attempt2' if session.attempt2 else session.mode
                stage = session.stage(exit_status=status, digest=_sizes(source)['source_sha256'])
                if session.har_t2_window:
                    if status in ('Deadline', 'TimeExceeded', 'InfrastructureError'):
                        if session.elapsed >= 30.0 or session.actions >= 6:
                            session.har_t2_stall = 'six_actions'
                        session.escalation_reason = f'har_t2_stall:{session.har_t2_stall}' if session.har_t2_stall != 'none' else 'local_deadline'
                        return
                    if check and policies.public_pass(check):
                        session.har_t2_passed = True
                        session.har_t2_stall = 'none'
                        session.escalation_reason = 'har_t2_self_repaired'
                        self.env.last_candidate = source
                        raise runtime.v3.limits('Escalated')
                    stall = reasoning_assist.detect_stall(
                        write_sha256s=session.write_sha256s,
                        public_failures=stage['public_failures'],
                        actions=session.actions, seconds=session.elapsed, passed=False)
                    if stall != 'none':
                        session.har_t2_stall = stall
                        session.escalation_reason = f'har_t2_stall:{stall}'
                        self.env.last_candidate = source
                        raise runtime.v3.limits('Escalated')
                    if session.truncations or session.format_errors or status == 'Submitted':
                        session.escalation_reason = 'har_t2_aborted'
                        self.env.last_candidate = source
                        raise runtime.v3.limits('Escalated')
                    return
                reason = ('local_deadline' if status in ('Deadline', 'TimeExceeded')
                          else policies.local_early_escalation(stage, cut_name))
                if (reason == 'public_failure' and session.har_mode and not session.attempt2
                        and session.first_failure_evidence is not None):
                    t1_tok = stage.get('first_reply_tokens')
                    t1_fin = session.turns[0]['finish_reason'] if session.turns else None
                    cand_bytes = session.first_failure_source or source
                    if (type(t1_tok) is int and 1 <= t1_tok <= reasoning_assist.E0_MAX_FIRST_REPLY_TOKENS
                            and t1_fin == 'stop' and session.format_errors == 0
                            and cand_bytes and len(cand_bytes) < reasoning_assist.E0_MAX_CHARS_EXCLUSIVE
                            and len(session.write_sha256s) >= 1):
                        if (policies.har_value_gate_enabled(session.mode) and session.statement_chars is not None
                                and session.statement_chars < reasoning_assist.VALUE_GATE_MIN_STATEMENT_CHARS):
                            # G-05: a gated arm would skip the assist for this statement anyway, so do not keep Stage 1
                            # open: escalate at the first public failure exactly like H-P-Verify-EA (zero extra GPU).
                            session.har_t2_gate_skipped = True
                        else:
                            session.har_t2_window = True
                            stall = reasoning_assist.detect_stall(
                                write_sha256s=session.write_sha256s,
                                public_failures=stage['public_failures'],
                                actions=session.actions, seconds=session.elapsed, passed=False)
                            if stall == 'none':
                                return
                            session.har_t2_stall = stall
                            reason = f'har_t2_stall:{stall}'
                if reason:
                    session.escalation_reason = reason
                    if status in ('Deadline', 'InfrastructureError'):
                        return
                    stop = runtime.v3.limits('Escalated')
                    if isinstance(interrupt, FormatError):
                        # Preserve the billed malformed assistant response in the frozen trajectory.
                        self.add_messages(*interrupt.messages)
                    self.env.last_candidate = source
                    raise stop
                if session.attempt2 and check and policies.public_pass(check):
                    session.guard_source = source
                    raise runtime.v3.limits('Attempt2PublicPass')
            if session.coder and policies.has_frontier_guard(session.mode) and check and policies.frontier_guard(
                    session.coder.calls, session.actions, session.checks, source):
                digest = check['source_sha256']
                prefix = 'b-guard' if session.mode == 'B-live' else 'h-p-guard'
                relative = Path('snapshots') / f'{prefix}-action02-{digest[:12]}.py'
                _write_bytes(session.out / relative, source, immutable=True)
                session.shadow = {'action_index': 2, 'snapshot': relative.as_posix(), 'source_sha256': digest,
                                  'elapsed_seconds': session.elapsed, 'public_check_result': check}
                if session.mode != 'B-live':
                    session.guard_source = source
                    raise runtime.v3.limits('GuardedEarlyStop')

    return HAgent, HEnvironment


def _bounded_public_run(judge, task_id, source, timeout):
    # A single Docker call keeps local judging within the remaining time. Judge.run
    # grants a second full timeout on a transport failure, which B keeps for parity.
    code, result = judge._json('run', '--task', task_id, stdin=source, timeout=timeout)
    if code == 0 and result:
        return result
    return {'status': 'infrastructure_error', 'error': (result or {}).get('error', 'Docker judge produced no result')}


def _judge(staged, suite, task_id):
    judge = backend.judge_client(staged.root, suite)
    judge.tasks = [task_id]
    judge.image = JUDGE_IMAGE
    return judge


def _open_runtime(*, local):
    from local_agent.cli import verify

    host = settings()
    provenance = verify(settings=host, services=local)
    if local and (host.endpoint != OLLAMA_ENDPOINT or provenance['ollama'].get('version') != OLLAMA_VERSION):
        raise RuntimeError(f'H1 requires Ollama {OLLAMA_VERSION} at {OLLAMA_ENDPOINT}')
    if not local and host.backend == 'windows':
        for image, expected in provenance['image_ids'].items():
            actual = subprocess.check_output(['docker', 'image', 'inspect', image, '--format', '{{.Id}}'], text=True)
            if actual.strip() != expected:
                raise RuntimeError('Frozen Docker image changed: ' + image)
    runtime = backend.frozen_runtime(host)
    base, adapter = backend.host_base_function(runtime, host)
    return host, runtime, base, adapter, provenance


def _run_session(task_id, staged, out, work, mode, seed, *, actions, repairs, seconds, coder=None,
                 local_transport=None, attempt2=False, turn1_num_predict=None, har_mode=False,
                 har_repair=False, task_override=None, initial_source=None, bundle_override=None,
                 outer_wall_cap=None, zero_api=False, statement_chars=None):
    from guided_agent import frontier_coder
    from local_agent.platform_support import model_lock

    require_api_allowed(zero_api and coder is not None, 'a frontier session')
    outer_started = time.perf_counter()
    wall_deadline = None if outer_wall_cap is None else time.monotonic() + outer_wall_cap
    session = _Session(out, work, mode, coder, seconds, attempt2=attempt2,
                       turn1_num_predict=turn1_num_predict, har_mode=har_mode, har_repair=har_repair,
                       task_override=task_override, initial_source=initial_source, max_actions=actions,
                       wall_deadline=wall_deadline, statement_chars=statement_chars)
    frozen, source, provenance, adapter = {}, None, {}, None
    judge = None
    try:
        local = coder is None
        host, runtime, base, adapter, provenance = _open_runtime(local=local)
        judge = _judge(staged, 'public', task_id)
        info = judge.up()
        if (info.get('suite') != 'public' or info.get('judge_version') != JUDGE_VERSION
                or task_id not in info.get('tasks', ())):
            raise JudgeIntegrityError('Judge did not load the allowlisted public task')
        agent_cls, env_cls = _session_classes(runtime, judge, task_id, session)
        if local:
            model_name, globals_extra = MODEL, {'TextModel': _local_model(runtime, session, local_transport)}
        else:
            model_name = 'frontier:' + coder.model_label
            globals_extra = frontier_coder.non_ollama_globals(
                base.__globals__, frontier_coder.make_coder_class(runtime, coder), model_name)
        run = backend.bound_run(base, agent_cls, env_cls, globals_extra)
        with (model_lock(host) if local else contextlib.nullcontext()):
            frozen = run(bundle_override or staged.bundle, work / 'agent', model_name, PROFILE, seed=seed,
                         actions=actions, repairs=repairs, seconds=math.ceil(seconds))
        candidate = work / 'agent/solution.py'
        if session.guard_source is not None:
            source = session.guard_source
        elif candidate.is_file():
            source = _read_bytes(candidate)
    except Exception as error:
        frozen = {'status': 'InfrastructureError', 'error_type': type(error).__name__, 'error': str(error)}
    finally:
        if judge is not None:
            try:
                judge.down()
            except Exception as error:
                frozen['judge_cleanup_error'] = str(error)
    if frozen.get('error_type') == 'ZeroApiViolationError':
        raise ZeroApiViolationError(frozen.get('error'))
    status = frozen.get('status', 'InfrastructureError')
    error = frozen.get('error')
    category = (coder.error_category if coder else None) or session.error_category
    if category is None and (status == 'InfrastructureError' or frozen.get('error_type')):
        docker_errors = [event.get('output', '') for event in frozen.get('events', ())]
        category = ('judge_integrity' if frozen.get('error_type') == 'JudgeIntegrityError'
                    else _error_category(RuntimeError(error or '\n'.join(docker_errors))))
    if status == 'CommandExecutionError' and any(DOCKER_TRANSPORT.search(event.get('output', ''))
                                                  for event in frozen.get('events', ())):
        category = 'docker_transport'
    if coder is None and status in ('Deadline', 'TimeExceeded') and mode not in policies.PROBE_MODES:
        session.escalation_reason = session.escalation_reason or 'local_deadline'
    stage = session.stage(exit_status=status, digest=_sizes(source)['source_sha256'])
    stage.update(outer_wall_seconds=time.perf_counter() - outer_started,
                 outer_wall_capped=bool(wall_deadline is not None and time.monotonic() >= wall_deadline))
    stage.update(clocks={'coding_clock_limit_seconds': seconds, 'outer_wall_cap_seconds': outer_wall_cap,
                         'coding_seconds': stage.get('coding_seconds'),
                         'outer_wall_seconds': stage.get('outer_wall_seconds')})
    stage.update(error_category=category, error=error, limits={'actions': actions, 'repairs': repairs, 'seconds': seconds},
                 agent=str((work / 'agent').relative_to(out)), frontier_guard=session.shadow,
                 host_adapter=adapter, frozen_verification=provenance,
                 judge_cleanup_error=frozen.get('judge_cleanup_error'))
    if coder:
        stage['calls'] = coder.calls
    return stage, source


def cell_path(study, batch, mode, task_id, seed):
    if (mode not in policies.MODES or not isinstance(batch, str)
            or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', batch)
            or type(seed) is not int or not 0 <= seed < 2**32):
        raise ValueError('Invalid H1 mode, batch name or seed')
    path = study / 'runs' / batch / mode / f'{task_id}-s{seed}'
    if path.resolve() != path:
        raise FirewallError(f'H1 output path redirects: {path}')
    return path


@contextlib.contextmanager
def exclusive_run_lock(path):
    """Use a process-owned lock whose file can remain after interruption."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.resolve() != path:
        raise FirewallError(f'H1 lock path redirects: {path}')
    with path.open('a+b') as stream:
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _prior_record(path, identity):
    if not path.exists():
        return None
    if path.resolve() != path:
        raise FirewallError(f'H1 record path redirects: {path}')
    prior = read_json(path)
    if (prior.get('schema') != RECORD_SCHEMA or prior.get('completed') is not True
            or any(prior.get(key) != value for key, value in identity.items())):
        raise ValueError(f'H1 resume record does not bind this run: {path}')
    return prior


def _new_workspace(out):
    attempts = out / 'attempts'
    if attempts.resolve() != attempts:
        raise FirewallError(f'H1 attempts path redirects: {attempts}')
    attempts.mkdir(exist_ok=True)
    return Path(tempfile.mkdtemp(prefix='run-', dir=attempts))


def _resume_local(out, cell_binding):
    path = out / 'local-stage.json'
    if not path.is_file():
        return None, None
    if path.resolve() != path:
        raise FirewallError(f'H1 local checkpoint path redirects: {path}')
    saved = read_json(path)
    if saved['binding'] != cell_binding:
        raise ValueError('H1 local checkpoint does not bind this run')
    stage = saved['stage']
    digest = stage['submission_sha256']
    source = _candidate(out, saved['candidate'], digest) if digest is not None else None
    return stage, source


def _candidate(out, relative, digest):
    if not isinstance(relative, str) or not isinstance(digest, str):
        raise ValueError('Missing H1 candidate binding')
    path = out / relative
    if not path.resolve().is_relative_to(out) or path.resolve() != path.absolute():
        raise FirewallError('Candidate path leaves its H1 cell')
    source = _read_bytes(path)
    if sha256_bytes(source) != digest:
        raise ValueError(f'H1 candidate hash mismatch: {path}')
    return source


def run_task(task_id, mode, *, study=None, batch='h1', seed=SEED, firewall=None, probe_actions=None,
             local_transport=None, frontier_transport=None, assist_transport=None, retry_infrastructure=False,
             har_g3_mode=None, zero_api=False):
    """Run or resume one cell. Only an explicitly retryable infrastructure error can be retried.

    `zero_api` (forced on for local-probe, h2-probe and R0) is fail-closed: a frontier/assist transport argument or any
    paid-ledger call raises `ZeroApiViolationError` before network or ledger contact.
    """
    started = time.perf_counter()
    zero_api = bool(zero_api or policies.zero_api(mode))
    if zero_api and (frontier_transport is not None or assist_transport is not None):
        raise ZeroApiViolationError(f'{mode}: a frontier or assist transport was supplied to a zero-API run')
    firewall = firewall or Firewall()
    firewall.require(task_id)
    study = ledger_h.study_root(study)
    out = cell_path(study, batch, mode, task_id, seed)
    probe_actions = policies.PROBE['max_actions'] if probe_actions is None else probe_actions
    if type(probe_actions) is not int or not 1 <= probe_actions <= policies.AGGREGATE['actions']:
        raise ValueError('Invalid local-probe action cap')
    if har_g3_mode is not None and har_g3_mode not in reasoning_assist.G3_MODES:
        raise ValueError(f'Invalid har_g3_mode: {har_g3_mode!r}')
    cell = {'batch': batch, 'mode': mode, 'task_id': task_id, 'seed': seed}
    identity = cell | {'policy_sha256': policies.policy_sha256(mode),
                       'test_device': (local_transport is not None or frontier_transport is not None
                                       or assist_transport is not None),
                       'probe_actions': probe_actions if mode in policies.PROBE_MODES else None}
    if policies.is_har_mode(mode) and har_g3_mode is not None and har_g3_mode != policies.har_g3_mode(mode):
        identity['har_g3_mode'] = har_g3_mode
    with exclusive_run_lock(out / '.run.lock'):
        prior = _prior_record(out / 'record.json', identity)
        retry = (prior is not None and retry_infrastructure and prior.get('error_category') in RETRYABLE
                 and prior.get('infra_retries', 0) < 2)
        if prior is not None and not retry:
            return prior
        with zero_api_scope(zero_api):
            result = _execute_cell(task_id, staged=firewall.stage_task(task_id, study=study, include_hidden=False),
                                   study=study, out=out, cell=cell, identity=identity, probe_actions=probe_actions,
                                   local_transport=local_transport, frontier_transport=frontier_transport,
                                   assist_transport=assist_transport, har_g3_mode=har_g3_mode, zero_api=zero_api)
        result['zero_api'] = zero_api
        result.update(identity, schema=RECORD_SCHEMA, completed=True, finished_utc=utc_now(),
                      infra_retries=prior['infra_retries'] + 1 if retry else 0,
                      outer_wall_seconds=time.perf_counter() - started)
        result['accounting'] = accounting = _accounting(result['local'], result['frontier'], result.get('har'))
        operational = {'outer_wall_seconds': result['outer_wall_seconds'],
                       'local_inference_seconds': 0.0 if result['local_checkpoint_replayed']
                       else accounting['local_inference_seconds'],
                       'frontier_api_wait_seconds': accounting['frontier_new_api_wait_seconds'],
                       'new_standard_usd': accounting['new_spend_usd']}
        if retry:
            result['retry_history'] = prior.get('retry_history', []) + [
                {key: prior[key] for key in ('error_category', 'outer_wall_seconds', 'accounting', 'work_dir')}]
            operational = {key: value + prior['operational'][key] for key, value in operational.items()}
        result['operational'] = operational
        write_json(out / 'record.json', result)
        return result


def _attempt2_reject_reason(stage, reason):
    """Translate raw cut failure labels on Attempt 2 so timeouts never misreport missing_first_completion_tokens."""
    turns = stage.get('turns') or ()
    timed_out = (
        stage.get('exit_status') in ('Deadline', 'TimeExceeded')
        or stage.get('escalation_reason') == 'local_deadline'
        or any(t.get('canceled') for t in turns)
    )
    if reason in ('missing_first_completion_tokens', 'local_deadline', 'not_submitted', 'no_exact_public_pass') and timed_out:
        return 'attempt2_timeout'
    if reason == 'local_deadline':
        return 'attempt2_timeout'
    if reason == 'missing_first_completion_tokens':
        return 'attempt2_no_completion'
    return reason


def _run_attempt2(task_id, staged, out, work, attempt2_seed, *, local_transport=None,
                  assisted_task_text=None, initial_source=None, max_actions=None,
                  max_seconds=None, max_repairs=None, outer_wall_cap=None):
    """Run an independent fresh no-history 2nd-seed local Qwen solve for V2/G3 differential verification.

    Two clocks are kept apart and both are returned: `coding_seconds` (agent-session clock, the quantity the 15 s / 30 s
    limits bind; excludes runtime open and judge container start/stop) and `outer_wall_seconds` (everything, bound only
    by the 45 s / 60 s safety caps). A fast GPU attempt can therefore never be killed by Docker start-up latency.
    """
    assisted = assisted_task_text is not None
    started = time.perf_counter()
    if assisted:
        act_limit = max_actions if max_actions is not None else reasoning_assist.G3_ASSISTED_MAX_ACTIONS
        sec_limit = max_seconds if max_seconds is not None else reasoning_assist.G3_ASSISTED_MAX_SECONDS
        rep_limit = max_repairs if max_repairs is not None else reasoning_assist.REPAIR_MAX_REPAIR_GROUPS
        cap = outer_wall_cap if outer_wall_cap is not None else policies.OUTER_WALL_CAPS['g3_assisted']['outer_wall_seconds']
        a2_bundle = _make_repair_bundle(staged, work, assisted_task_text, initial_source or b'')
        stage, source = _run_session(
            task_id, staged, out, work, 'H-AR-Verify', attempt2_seed,
            actions=act_limit, repairs=rep_limit, seconds=sec_limit,
            local_transport=local_transport, attempt2=True, har_repair=True,
            task_override=assisted_task_text, initial_source=initial_source,
            bundle_override=a2_bundle, outer_wall_cap=cap,
        )
        cut_name = 'H-AR-Attempt2-Assisted'
    else:
        limits = verify_local.ATTEMPT2_LIMITS
        sec_limit = max_seconds if max_seconds is not None else limits['max_seconds']
        cap = outer_wall_cap if outer_wall_cap is not None else limits['outer_wall_seconds']
        stage, source = _run_session(
            task_id, staged, out, work, 'H-P-Verify', attempt2_seed,
            actions=max_actions if max_actions is not None else limits['max_actions'],
            repairs=max_repairs if max_repairs is not None else limits['repairs'],
            seconds=sec_limit, local_transport=local_transport, attempt2=True,
            turn1_num_predict=limits['max_first_tokens'], outer_wall_cap=cap,
        )
        cut_name = 'H2-Attempt2'
    wall_s = time.perf_counter() - started
    gpu_s = float(stage.get('gpu_seconds', stage.get('inference_seconds')) or 0.0)
    clocks = {'coding_seconds': float(stage.get('coding_seconds', stage.get('elapsed_seconds')) or 0.0),
              'outer_wall_seconds': wall_s, 'coding_limit_seconds': sec_limit, 'outer_wall_cap_seconds': cap}
    if stage.get('error_category') is not None:
        return {
            'accepted': False, 'reason': f"error:{stage['error_category']}", 'source': None,
            'source_sha256': None, 'gpu_seconds': gpu_s,
            'wall_seconds': wall_s, 'first_reply_tokens': stage.get('first_reply_tokens'),
            'actions': stage.get('actions'), 'repairs': stage.get('repairs'),
            'assisted': assisted, 'stage': stage, **clocks,
        }
    ok, reason = policies.local_acceptance(stage, cut_name)
    if not ok:
        reason = _attempt2_reject_reason(stage, reason)
    passing = next((check for check in reversed(stage.get('public_checks', ()))
                    if policies.public_pass(check)), None)
    bound_source = None
    bound_sha = None
    if ok and passing is not None:
        if source is not None and sha256_bytes(source) == passing['source_sha256']:
            bound_source, bound_sha = source, passing['source_sha256']
        elif passing.get('snapshot'):
            bound_source = _candidate(out, passing['snapshot'], passing['source_sha256'])
            bound_sha = passing['source_sha256']
        else:
            ok, reason = False, 'missing_attempt2_snapshot'
    return {
        'accepted': bool(ok and bound_source is not None), 'reason': reason,
        'source': bound_source, 'source_sha256': bound_sha,
        'gpu_seconds': gpu_s,
        'wall_seconds': wall_s, 'first_reply_tokens': stage.get('first_reply_tokens'),
        'actions': stage.get('actions'), 'repairs': stage.get('repairs'),
        'assisted': assisted, 'stage': stage, **clocks,
    }


def _run_h2_verification(mode, task_id, staged, out, work, seed, local, source, *, local_transport=None):
    statement = read_json(staged.bundle / 'task.json')['statement']
    code = source.decode('utf-8', errors='replace')
    vkind = policies.verification_kind(mode)
    if vkind == 'ast_veto':
        ast_res = verify_local.ast_nested_loop_veto(code, statement)
        verif = {
            'schema': verify_local.SCHEMA, 'mode': mode, 'verifier': 'ast_veto',
            'decision': 'escalate' if ast_res['veto'] else 'accept',
            'reason': ast_res['reason'], 'ast': ast_res,
            'exec_seconds': 0.0, 'container_overhead_seconds': 0.0, 'outer_wall_seconds': 0.0,
        }
    elif vkind == 'v1_timing':
        verif = verify_local.run_timing_verification(code, statement) | {'mode': mode}
    elif vkind == 'v2_verify':
        tokens = policies.token_count(local.get('first_reply_tokens'))
        if tokens is not None and tokens <= policies.LOCAL_CUTS['H-R'].max_first_tokens:
            verif = verify_local.run_timing_verification(code, statement) | {'mode': mode, 'tier': 1}
        else:
            # Tier 2 runs V1 first, then rejects an unsupported V2 grammar (see verify_local), and binds the exact bytes.
            verif = verify_local.run_tier2_diff_verification(
                source, statement,
                attempt2_runner=lambda a2_seed: _run_attempt2(
                    task_id, staged, out, work / 'verify-attempt2', a2_seed, local_transport=local_transport
                ),
                stage=local, seed=seed,
            ) | {'mode': mode, 'tier': 2}
    else:
        raise ValueError(f'Unsupported H2 verification mode: {mode}')
    write_json(work / 'verification.json', verif)
    return verif


def _v1_outcome_label(v1_res):
    if not v1_res:
        return None
    if v1_res.get('decision') == 'accept':
        return 'ok'
    reason = str(v1_res.get('reason') or '')
    if 'timeout' in reason:
        return 'timeout'
    if 'unsupported' in reason or 'generation_failed' in reason:
        return 'unsupported'
    return 'error'


def _v2_outcome_label(v2_res):
    if not v2_res:
        return None
    if v2_res.get('decision') == 'accept':
        return 'agree'
    reason = str(v2_res.get('reason') or '')
    if 'mismatch' in reason:
        return 'disagree'
    if 'unsupported' in reason or 'generation_failed' in reason:
        return 'unsupported'
    if 'attempt2_rejected' in reason or 'attempt2_error' in reason:
        return 'second_failed'
    if 'timeout' in reason:
        return 'cap'
    return 'invalid'


def _make_repair_bundle(staged, work, task_text, candidate_bytes):
    bundle = work / 'har-bundle'
    bundle.mkdir(parents=True, exist_ok=True)
    task = read_json(staged.bundle / 'task.json')
    write_json(bundle / 'task.json', task | {'statement': task_text})
    for name in ('public_tests.json', 'check.py'):
        shutil.copyfile(staged.bundle / name, bundle / name)
    _write_bytes(bundle / 'solution.py', candidate_bytes)
    return bundle


# --------------------------------------------------------------------------------------------------
# Stage-1 checkpoint state: the single, observable input shared by R0 and H-AR repair branches
# --------------------------------------------------------------------------------------------------

CHECKPOINT_SCHEMA = 'csc2108-h2-stage1-checkpoint-v1'
REPAIR_SEMANTICS = {
    'id': 'checkpoint-reopen-v1',
    'description': ('Fresh local session (new Ollama conversation, cell seed) reopened from the Stage-1 checkpoint: '
                    'statement + exact candidate bytes preloaded in solution.py + one delivery message; '
                    '<=4 actions, 1 repair group, 45 s coding clock (75 s outer wall cap); then gates G1-G4. '
                    'Applied identically to R0 and H-AR for ALL triggers, including T2 stalls (the T2 "in_session" '
                    'label in reasoning_assist.delivery_mode is nominal: the Stage-1 session is closed at escalation).'),
    'max_actions': 4, 'max_repair_groups': 1, 'coding_seconds': 45.0, 'outer_wall_seconds': 75.0,
}
R0_DELIVERY_TEMPLATE = ('Concrete evidence from your last program (no outside analysis is available):\n'
                        '{evidence}\n'
                        'Diagnose the failure yourself, revise /workspace/solution.py, then run the public check again.')


def failure_summary(local):
    """Compact per-turn transcript summary of a Stage-1 stage (no source text)."""
    rows = []
    for turn in (local or {}).get('turns') or ():
        check = turn.get('public_check_result') or {}
        rows.append({
            'turn': turn.get('turn_index'), 'action': turn.get('action_index'),
            'completion_tokens': turn.get('completion_tokens'), 'finish_reason': turn.get('finish_reason'),
            'format_error': turn.get('is_format_error'),
            'public': ({'status': check.get('status'), 'authoritative': check.get('authoritative'),
                        'passed': check.get('passed'), 'total': check.get('total'),
                        'source_sha256': check.get('source_sha256')} if check else None),
            'source_sha256': turn.get('source_sha256'), 'elapsed_end': turn.get('elapsed_seconds_end'),
            'gpu_seconds': turn.get('gpu_seconds'), 'cpu_seconds': turn.get('cpu_seconds'),
            'wall_seconds': turn.get('wall_seconds'),
        })
    return rows


def load_latest_failure_source(out, local):
    """Exact, hash-verified bytes of the latest authoritative public failure recorded in `local` (None if absent)."""
    relative = (local or {}).get('latest_failure_snapshot')
    digest = (local or {}).get('latest_failure_source_sha256')
    if out is None or not relative or not digest:
        return None
    return _candidate(Path(out), relative, digest)


def derive_stage1_trigger(*, mode, local, source, statement, value_gate_enabled=False, latest_failure_source=None,
                          out=None):
    """Derive trigger kind, evidence and eligibility from observable Stage-1 state only.

    R0 and H-AR both call this on the same stage, so they branch identically from one Stage-1 probe.

    T2 binds the checkpoint candidate to the exact bytes of the LATEST authoritative public failure (`latest_failure_source`,
    or loaded from `out`), so `candidate_sha256 == evidence['source_sha256']` holds by construction. If the evidence and the
    candidate ever disagree, the cell is skipped and logged as `evidence_candidate_mismatch` (never silently repaired).
    """
    if latest_failure_source is None and out is not None:
        latest_failure_source = load_latest_failure_source(out, local)
    cand_bytes = source or b''
    cand_code = cand_bytes.decode('utf-8', errors='replace') if cand_bytes else ''
    cand_sha = sha256_text(cand_code) if cand_bytes else None
    t1 = (local.get('turns') or [None])[0]
    t1_tok = local.get('first_reply_tokens')
    t1_fin = t1.get('finish_reason') if isinstance(t1, dict) else None
    fmt_errors = int(local.get('format_errors') or 0)
    verif = local.get('verification') or {}

    trigger_kind = 'none'
    elig_evidence = {}
    prompt_evidence = {}
    stall = 'none'
    evidence_sha = None
    mismatch = False

    pre_ok, _ = policies.local_acceptance(local, mode)
    if pre_ok and verif and verif.get('decision') != 'accept':
        v1_sub = verif.get('v1') if verif.get('verifier') == 'v2_tier2_diff' else verif
        v1_reason = str((v1_sub or {}).get('reason') or '')
        if v1_reason in ('timing_timeout', 'timing_runtime_error'):
            trigger_kind = 'T1-V1'
            outcome = 'timeout' if v1_reason == 'timing_timeout' else 'error'
            runs = (v1_sub or {}).get('runs') or []
            bad = next((r for r in runs if r.get('status') != 'ok'), None)
            traceback = (bad or {}).get('stderr') or ''
            shape = ((v1_sub or {}).get('failed_input_shape')
                     or ((v1_sub or {}).get('grammar') or {}).get('kind') or 'max_scale')
            elig_evidence = {'public_pass_clean': True, 'v1_flagged': bool((v1_sub or {}).get('triggered')),
                             'v1_outcome': outcome, 'input_shape': shape, 'traceback': traceback}
            prompt_evidence = {'input_shape': shape, 'outcome': outcome, 'traceback': traceback}
        elif verif.get('verifier') == 'v2_tier2_diff' and isinstance(verif.get('disagreement'), dict):
            dis = verif['disagreement']
            trigger_kind = 'T1-V2'
            elig_evidence = {'public_pass_clean': True, 'v1_flagged': bool((v1_sub or {}).get('triggered')),
                             'second_sample_public_pass': bool((verif.get('attempt2') or {}).get('accepted')),
                             'disagreement': dis}
            prompt_evidence = {'input': dis.get('input', ''), 'first_output': dis.get('first_output', ''),
                               'second_output': dis.get('second_output', '')}
    elif not pre_ok:
        stall = local.get('har_t2_stall') or 'none'
        if 'latest_failure_source_sha256' in local:
            ev, evidence_sha = local.get('latest_failure_evidence'), local.get('latest_failure_source_sha256')
        else:  # legacy stage record: first failure only
            ev, evidence_sha = local.get('first_failure_evidence'), local.get('first_failure_source_sha256')
        if stall != 'none' and not local.get('har_t2_passed') and isinstance(ev, dict):
            trigger_kind = 'T2'
            if latest_failure_source is not None and evidence_sha == sha256_bytes(latest_failure_source):
                cand_bytes = latest_failure_source
                cand_code = cand_bytes.decode('utf-8', errors='replace')
                cand_sha = sha256_text(cand_code)
            mismatch = not (evidence_sha and cand_bytes and sha256_bytes(cand_bytes) == evidence_sha)
            elig_evidence = dict(ev) | {'local_pass_reached': False}
            prompt_evidence = {k: ev[k] for k in ('verdict', 'input', 'expected', 'actual', 'stderr_tail') if k in ev}

    eligibility = reasoning_assist.evaluate_assist_eligibility(
        statement_text=statement, candidate_code=cand_code, candidate_sha256=cand_sha,
        first_reply_tokens=t1_tok, finish_reason=t1_fin, solution_written=bool(cand_bytes),
        format_errors=fmt_errors, first_reply_chars=len(cand_code), trigger_kind=trigger_kind,
        evidence=elig_evidence, stall=stall, value_gate_enabled=value_gate_enabled,
        frontier_started=False, assist_slot_used=False,
    )
    log = []
    if trigger_kind == 'T2' and mismatch:
        eligibility.eligible = False
        eligibility.skip_reason = 'evidence_candidate_mismatch'
        eligibility.reasons.append('evidence_candidate_mismatch')
        log.append('evidence_candidate_mismatch')
    elif local.get('har_t2_gate_skipped') and not eligibility.eligible and eligibility.skip_reason != 'class_D':
        # G-05: Stage 1 was cut at the first public failure because the value gate would skip this statement anyway.
        eligibility.skip_reason = 'value_gate'
        eligibility.would_skip_by_gate = True
        log.append('stage1_cut_by_value_gate')
    return {'cand_bytes': cand_bytes, 'cand_code': cand_code, 'cand_sha': cand_sha, 'trigger_kind': trigger_kind,
            'elig_evidence': elig_evidence, 'prompt_evidence': prompt_evidence, 'stall': stall,
            'eligibility': eligibility, 'evidence_source_sha256': evidence_sha,
            'evidence_candidate_mismatch': bool(trigger_kind == 'T2' and mismatch), 'log': log}


def stage1_checkpoint_state(*, mode, local, source, statement, value_gate_enabled=False, latest_failure_source=None,
                            out=None):
    """JSON-safe observable checkpoint: candidate, trigger kind, evidence and transcript/failure summary."""
    derived = derive_stage1_trigger(mode=mode, local=local, source=source, statement=statement,
                                    value_gate_enabled=value_gate_enabled, latest_failure_source=latest_failure_source,
                                    out=out)
    return {
        'schema': CHECKPOINT_SCHEMA, 'mode': mode,
        'candidate_code': derived['cand_code'], 'candidate_sha256': derived['cand_sha'],
        'trigger_kind': derived['trigger_kind'], 'evidence': derived['prompt_evidence'],
        'eligibility_evidence': derived['elig_evidence'], 'stall': derived['stall'],
        'eligibility': derived['eligibility'].trigger_row(),
        'skip_reason': derived['eligibility'].skip_reason,
        'evidence_source_sha256': derived['evidence_source_sha256'],
        'evidence_candidate_mismatch': derived['evidence_candidate_mismatch'],
        'transcript': failure_summary(local),
        'first_reply_tokens': local.get('first_reply_tokens'), 'early_aborted': local.get('early_aborted'),
        'turn1_num_predict': local.get('stage1_turn1_num_predict'),
        'repair_semantics': REPAIR_SEMANTICS['id'],
    }


def _r0_delivery(trigger_kind, prompt_evidence):
    """Zero-API delivery: the same observable evidence block H-AR would send, with no outside analysis."""
    block = reasoning_assist.format_evidence(reasoning_assist.EVIDENCE_KIND[trigger_kind], prompt_evidence)
    message = R0_DELIVERY_TEMPLATE.format(evidence=block)
    return {'message': message, 'message_sha256': sha256_text(message), 'words': len(message.split()),
            'witness_included': False}


def _repair_and_gates(*, task_id, staged, out, work, mode, seed, statement, cand_bytes, cand_code, delivery,
                      trigger_kind, witness_text, har_g3_mode, local_transport, zero_api_run=False):
    """Shared by H-AR and R0: checkpoint-reopen repair session (REPAIR_SEMANTICS) then gates G1-G4.

    Returns (ok, repaired_source, parts) where parts feed `build_har_accounting_row`.
    """
    g3_mode = har_g3_mode or policies.har_g3_mode(mode) or reasoning_assist.DEFAULT_G3_MODE
    if g3_mode not in reasoning_assist.G3_MODES:
        raise ValueError(f'Invalid har_g3_mode: {g3_mode!r}')
    reopen = reasoning_assist.format_reopen_payload(statement=statement, candidate_code=cand_code, delivery=delivery)
    repair_bundle = _make_repair_bundle(staged, work, reopen['task_text'], cand_bytes)
    repair_stage, repaired_source = _run_session(
        task_id, staged, out, work / 'har-repair', mode, seed,
        actions=reasoning_assist.REPAIR_MAX_ACTIONS,
        repairs=reasoning_assist.REPAIR_MAX_REPAIR_GROUPS,
        seconds=reasoning_assist.REPAIR_MAX_SECONDS,
        local_transport=local_transport, har_repair=True,
        task_override=reopen['task_text'], initial_source=cand_bytes,
        bundle_override=repair_bundle,
        outer_wall_cap=policies.OUTER_WALL_CAPS['repair']['outer_wall_seconds'], zero_api=zero_api_run,
    )
    repair_comp_tokens = sum((t.get('completion_tokens') or 0) for t in (repair_stage.get('turns') or ()))
    repair_gpu_s = float(repair_stage.get('gpu_seconds', repair_stage.get('inference_seconds')) or 0.0)
    repair_elapsed_s = float(repair_stage.get('coding_seconds', repair_stage.get('elapsed_seconds')) or 0.0)
    repair_outer_s = float(repair_stage.get('outer_wall_seconds') or 0.0)

    # G1: exact-hash authoritative public pass of repaired candidate
    passing = next((chk for chk in reversed(repair_stage.get('public_checks', ()))
                    if policies.public_pass(chk)), None)
    g1_source = None
    g1_sha = None
    if repair_stage.get('error_category') is None and passing is not None:
        if repaired_source is not None and sha256_bytes(repaired_source) == passing['source_sha256']:
            g1_source, g1_sha = repaired_source, passing['source_sha256']
        elif passing.get('snapshot') and repair_stage.get('exit_status') in ('Submitted', 'RepairPublicPass'):
            g1_source = _candidate(out, passing['snapshot'], passing['source_sha256'])
            g1_sha = passing['source_sha256']
    g1_ok = g1_source is not None

    local_row = {
        'repair_actions': int(repair_stage.get('actions') or 0),
        'repairs': int(repair_stage.get('repairs') or 0),
        'seconds': round(repair_elapsed_s, 3),
        'gpu_seconds': round(repair_gpu_s, 3),
        'completion_tokens': int(repair_comp_tokens),
        'final_sha256': g1_sha,
        'public_exact_pass': g1_ok,
        'coding_seconds': round(repair_elapsed_s, 3),
        'outer_wall_seconds': round(repair_outer_s, 3),
    }
    delivery_row = {'delivered': True, 'message_sha256': delivery['message_sha256'], 'words': delivery['words']}
    v1_row = {'ran': False, 'outcome': None, 'cpu_s': 0.0}
    v2_row = {'ran': False, 'outcome': None, 'gpu_s': 0.0, 'inputs': 0}

    def parts(reason, accepted=False, cpu=0.0):
        return {'delivery': delivery_row, 'local': local_row, 'verification': {'v1': v1_row, 'v2': v2_row},
                'outcome': {'local_accept': accepted, 'escalated': not accepted, 'reason': reason},
                'cpu_seconds': cpu}

    if not g1_ok:
        return False, None, parts('G1_failed')

    # G2: V1 timing verification (always run if trigger was T1-V1, WITNESS validated, or static risk triggers)
    repaired_code = g1_source.decode('utf-8', errors='replace')
    extra_inputs = [('har_witness', witness_text)] if witness_text else None
    force_v1 = (trigger_kind == 'T1-V1')
    v1_post = verify_local.run_timing_verification(
        repaired_code, statement, force_run=force_v1, extra_inputs=extra_inputs,
    )
    v1_cpu_s = float(v1_post.get('exec_seconds') or 0.0)
    v1_row.update({'ran': bool(v1_post.get('sandbox_ran') or force_v1),
                   'outcome': _v1_outcome_label(v1_post), 'cpu_s': round(v1_cpu_s, 4)})
    if v1_post.get('decision') != 'accept':
        return False, None, parts(f"G2_failed:{v1_post.get('reason')}", cpu=v1_cpu_s)

    # G3: mandatory post-repair differential verification on a distinct seed (seed + 20011)
    g3_seed_offset = 20011
    if g3_mode == 'assisted_diff':
        g3_runner = lambda a2_seed: _run_attempt2(
            task_id, staged, out, work / 'har-g3-attempt2', a2_seed,
            local_transport=local_transport,
            assisted_task_text=reopen['task_text'], initial_source=cand_bytes,
            max_actions=reasoning_assist.G3_ASSISTED_MAX_ACTIONS,
            max_seconds=reasoning_assist.G3_ASSISTED_MAX_SECONDS,
            max_repairs=reasoning_assist.REPAIR_MAX_REPAIR_GROUPS,
        )
        g3_budget_s = reasoning_assist.G3_ASSISTED_MAX_SECONDS
    else:
        g3_runner = lambda a2_seed: _run_attempt2(
            task_id, staged, out, work / 'har-g3-attempt2', a2_seed,
            local_transport=local_transport,
        )
        g3_budget_s = reasoning_assist.V2_SAMPLE_MAX_SECONDS
    v2_post = verify_local.run_tier2_diff_verification(
        repaired_code, statement,
        attempt2_runner=g3_runner,
        stage=None, seed=seed, seed_offset=g3_seed_offset, extra_inputs=extra_inputs, skip_v1=True,
    )
    v2_gpu_s = float(v2_post.get('attempt2_gpu_s') or 0.0)
    # G4 counts the local CODING clock of the secondary attempt, not container start-up (outer wall is only a cap).
    v2_coding_s = float(v2_post.get('attempt2_coding_s') or v2_post.get('attempt2_wall_s') or 0.0)
    v2_exec_s = float(v2_post.get('exec_seconds') or 0.0)
    v2_row.update({'ran': True, 'outcome': _v2_outcome_label(v2_post), 'gpu_s': round(v2_gpu_s, 3),
                   'inputs': int(v2_post.get('diff_total') or 0),
                   'coding_seconds': round(v2_coding_s, 3),
                   'outer_wall_seconds': round(float(v2_post.get('attempt2_outer_wall_s') or 0.0), 3)})
    total_cpu_s = v1_cpu_s + v2_exec_s
    if v2_post.get('decision') != 'accept':
        return False, None, parts(f"G3_failed:{v2_post.get('reason')}", cpu=total_cpu_s)

    # G4: total added local budget <= 45 + 30 + 5 = 80s (assisted_diff) or 45 + 15 + 5 = 65s (unassisted_diff)
    budget_s = reasoning_assist.REPAIR_MAX_SECONDS + g3_budget_s + reasoning_assist.HOST_TEST_MAX_SECONDS
    added_local_s = repair_elapsed_s + v2_coding_s + v1_cpu_s + v2_exec_s
    if repair_elapsed_s > reasoning_assist.REPAIR_MAX_SECONDS or added_local_s > budget_s:
        return False, None, parts('G4_budget_exceeded', cpu=total_cpu_s)
    return True, g1_source, parts('G1-G4', accepted=True, cpu=total_cpu_s)


def _branch_row(*, binding_sha256, seed, eligibility, assist, parts, wall_started, arm=None):
    kwargs = {key: parts[key] for key in ('delivery', 'local', 'verification', 'outcome', 'cpu_seconds')}
    row = reasoning_assist.build_har_accounting_row(
        binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist,
        wall_seconds=round(time.perf_counter() - wall_started, 3), **kwargs)
    row['repair_semantics'] = REPAIR_SEMANTICS['id']
    if arm is not None:
        row['arm'] = arm
    return row


def _public_binding_sha(staged):
    return sha256_text(json.dumps(read_json(staged.root / 'public-binding.json'), sort_keys=True))


def run_r0_from_stage1(*, task_id, staged, out, work, cell, local, source, local_transport=None, har_g3_mode=None,
                       statement=None):
    """R0: `$0`-API local repair comparator branching from a saved Stage-1 stage (no Stage 1 re-run).

    Same Stage-1 trigger/evidence derivation as H-AR (`derive_stage1_trigger`, value gate off), same checkpoint-reopen
    repair semantics, same <=4 actions / 1 repair group / 45 s coding clock and G1-G4; the only difference is that the
    delivery is the host-built evidence block instead of a paid frontier analysis. Returns (ok, source, row).
    """
    wall_started = time.perf_counter()
    mode, seed = cell['mode'], cell['seed']
    statement = statement if statement is not None else read_json(staged.bundle / 'task.json')['statement']
    binding = _public_binding_sha(staged)
    with zero_api_scope():
        derived = derive_stage1_trigger(mode=mode, local=local, source=source, statement=statement,
                                        value_gate_enabled=False, out=out)
        eligibility = derived['eligibility']
        if not eligibility.eligible:
            blank = {'delivery': {}, 'local': {}, 'verification': {},
                     'outcome': {'local_accept': False, 'escalated': True, 'reason': f'skip:{eligibility.skip_reason}'},
                     'cpu_seconds': 0.0}
            return False, None, _branch_row(binding_sha256=binding, seed=seed, eligibility=eligibility, assist=None,
                                            parts=blank, wall_started=wall_started, arm='R0')
        delivery = _r0_delivery(derived['trigger_kind'], derived['prompt_evidence'])
        ok, repaired, parts = _repair_and_gates(
            task_id=task_id, staged=staged, out=out, work=work, mode=mode, seed=seed, statement=statement,
            cand_bytes=derived['cand_bytes'], cand_code=derived['cand_code'], delivery=delivery,
            trigger_kind=derived['trigger_kind'], witness_text=None, har_g3_mode=har_g3_mode,
            local_transport=local_transport, zero_api_run=True)
        return ok, repaired, _branch_row(binding_sha256=binding, seed=seed, eligibility=eligibility, assist=None,
                                         parts=parts, wall_started=wall_started, arm='R0')


def _run_har_branch(*, task_id, staged, study, out, work, cell, local, source, local_transport,
                    assist_transport, value_gate_enabled, har_g3_mode=None):
    """Run H-AR eligibility, single-slot assist call, bounded repair and mandatory G1-G4 gates."""
    wall_started = time.perf_counter()
    mode, seed = cell['mode'], cell['seed']
    g3_mode = har_g3_mode or policies.har_g3_mode(mode) or reasoning_assist.DEFAULT_G3_MODE
    if g3_mode not in reasoning_assist.G3_MODES:
        raise ValueError(f'Invalid har_g3_mode: {g3_mode!r}')
    statement = read_json(staged.bundle / 'task.json')['statement']
    binding_sha256 = _public_binding_sha(staged)

    derived = derive_stage1_trigger(mode=mode, local=local, source=source, statement=statement,
                                    value_gate_enabled=value_gate_enabled, out=out)
    eligibility = derived['eligibility']
    blank = {'delivery': {}, 'local': {}, 'verification': {}, 'cpu_seconds': 0.0}

    if not eligibility.eligible:
        return False, None, _branch_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=None, wall_started=wall_started,
            parts=blank | {'outcome': {'local_accept': False, 'escalated': True,
                                      'reason': f'skip:{eligibility.skip_reason}'}})

    assist_res = reasoning_assist.request_reasoning_assist(
        binding_sha256=binding_sha256, seed=seed, statement=statement, candidate_code=derived['cand_code'],
        trigger_kind=eligibility.trigger_kind, evidence=derived['prompt_evidence'], study=study,
        eligibility=eligibility, transport=assist_transport,
    )
    if assist_res.decision != 'ASSIST' or assist_res.payload is None:
        reason = 'assist_refused' if assist_res.refused else f'assist_{assist_res.decision.lower()}'
        return False, None, _branch_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
            wall_started=wall_started,
            parts=blank | {'outcome': {'local_accept': False, 'escalated': True, 'reason': reason}})

    delivery = reasoning_assist.format_delivery_message(assist_res.payload)
    ok, repaired, parts = _repair_and_gates(
        task_id=task_id, staged=staged, out=out, work=work, mode=mode, seed=seed, statement=statement,
        cand_bytes=derived['cand_bytes'], cand_code=derived['cand_code'], delivery=delivery,
        trigger_kind=eligibility.trigger_kind, witness_text=assist_res.payload.get('witness'),
        har_g3_mode=g3_mode, local_transport=local_transport)
    return ok, repaired, _branch_row(
        binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
        parts=parts, wall_started=wall_started)


def replay_t2_window(local):
    """Offline replay of the Stage-1 T2 stall window from a (probe) trajectory prefix; no model or sandbox calls.

    Mirrors `_apply_policy`: the window opens on the first authoritative public failure of a clean <=1024-token first
    reply that already wrote a candidate; stall = identical rewrite / second failure / >=6 actions or >=30 s.
    """
    turns = list(local.get('turns') or ())
    t1_tok = local.get('first_reply_tokens')
    t1_fin = turns[0].get('finish_reason') if turns else None
    failures, opened, passed, stall = 0, False, False, 'none'
    seen_turn = None
    latest_failure = None
    writes_all = list(local.get('write_sha256s') or ())
    for turn in turns:
        check = turn.get('public_check_result')
        if check and check.get('authoritative') and not policies.public_pass(check):
            failures += 1
            if 'failure_evidence' in check:
                evidence = check.get('failure_evidence')
            elif check.get('source_sha256') == local.get('first_failure_source_sha256'):
                evidence = local.get('first_failure_evidence')  # legacy probe: only the first failure was recorded
            else:
                evidence = None
            latest_failure = {'turn_index': turn.get('turn_index'), 'action_index': check.get('action_index'),
                              'source_sha256': check.get('source_sha256'), 'snapshot': check.get('snapshot'),
                              'evidence': evidence}
        if opened and check and policies.public_pass(check):
            passed, stall, seen_turn = True, 'none', turn.get('turn_index')
            break
        writes = turn.get('writes_so_far')
        if not opened and failures >= 1 and local.get('first_failure_evidence') is not None:
            clean = not any(t.get('is_format_error') for t in turns[:turn.get('turn_index', 0)])
            if (type(t1_tok) is int and 1 <= t1_tok <= reasoning_assist.E0_MAX_FIRST_REPLY_TOKENS and t1_fin == 'stop'
                    and clean and (writes or 0) >= 1):
                opened = True
        if opened:
            found = reasoning_assist.detect_stall(
                write_sha256s=writes_all[:writes] if writes is not None else writes_all, public_failures=failures,
                actions=turn.get('actions_used') or 0, seconds=turn.get('elapsed_seconds_end') or 0.0, passed=False)
            if found != 'none':
                stall, seen_turn = found, turn.get('turn_index')
                break
    return {'window_opened': opened, 'stall': stall, 'passed': passed, 'turn_index': seen_turn,
            'latest_failure': latest_failure}


def latest_failure_view(replay):
    """Stage-record fields describing the latest authoritative failure AT the replayed stall turn."""
    found = (replay or {}).get('latest_failure')
    if not found or not found.get('source_sha256'):
        return {}
    evidence = found.get('evidence')
    return {'latest_failure_evidence': None if evidence is None else dict(evidence) | {
                'source_sha256': found['source_sha256'], 'action_index': found.get('action_index')},
            'latest_failure_snapshot': found.get('snapshot'), 'latest_failure_source_sha256': found['source_sha256']}


STAGE_SUMMARY_FIELDS = ('exit_status', 'submission_sha256', 'actions', 'repairs', 'elapsed_seconds', 'truncations',
                        'format_errors', 'public_failures', 'public_hash_mismatches', 'first_reply_tokens',
                        'early_aborted', 'stage1_turn1_num_predict', 'error_category', 'escalation_reason',
                        'probe_stopped_reason', 'limits', 'coding_seconds', 'gpu_seconds', 'inference_seconds')
OLLAMA_NUMERIC_FIELDS = ('prompt_eval_count', 'prompt_eval_duration', 'eval_count', 'eval_duration', 'load_duration',
                         'total_duration', 'done_reason')


def _ollama_telemetry(out, local):
    """Numeric Ollama duration fields (never text) of every raw response, plus SHA-256 of the raw capture files."""
    folder = Path(out) / local['agent'] if out is not None and local.get('agent') else None
    telemetry = {'responses': [], 'raw_files': {}}
    if folder is None:
        return telemetry
    for name in ('ollama-requests.json', 'ollama-responses.json'):
        path = folder / name
        if path.is_file() and not path.is_symlink():
            telemetry['raw_files'][name] = sha256_bytes(path.read_bytes())
    path = folder / 'ollama-responses.json'
    if path.is_file():
        for raw in read_json(path):
            telemetry['responses'].append({key: raw.get(key) for key in OLLAMA_NUMERIC_FIELDS})
    return telemetry


def seal_checkpoint_root(checkpoint):
    """Root hash of a checkpoint body (every field except `root_sha256`)."""
    body = {key: value for key, value in checkpoint.items() if key != 'root_sha256'}
    return sha256_text(json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False))


def build_probe_checkpoint(*, record, local, source, statement, out=None, public_binding_sha256=None):
    """Complete h2-probe checkpoint (schema `stage1-checkpoint-v1`, root-hashed).

    Trajectory, early-abort/probe-stop telemetry, every judged source (pass and fail), `solution.py` after every turn,
    per-command `(sha_before, sha_after, is_write)`, first and latest failure evidence bound to its judged bytes, and the
    Ollama duration fields. Everything V1, V2, AST, R0 and H-AR need is re-derivable offline from this payload plus the
    saved snapshots, so none of them require re-running Stage 1.
    """
    snapshots = []
    for check in (local.get('public_checks') or ()):
        if policies.public_pass(check) and check.get('snapshot'):
            snapshots.append({'action_index': check.get('action_index'), 'snapshot': check['snapshot'],
                              'source_sha256': check['source_sha256'], 'code_lines': check.get('code_lines')})
    replay = replay_t2_window(local)
    view = dict(local) | {'har_t2_stall': replay['stall'], 'har_t2_passed': replay['passed']} | latest_failure_view(replay)
    latest_source = load_latest_failure_source(out, view) if out is not None else None
    state = stage1_checkpoint_state(mode='H-P-Verify-EA', local=view, source=source, statement=statement,
                                    latest_failure_source=latest_source, out=out)
    checkpoint = {
        'schema': CHECKPOINT_SCHEMA + '+probe', 'mode': record['mode'], 'task_id': record['task_id'],
        'seed': record['seed'], 'policy_sha256': record['policy_sha256'],
        'public_binding_sha256': public_binding_sha256, 'statement_sha256': sha256_text(statement),
        'stage_summary': {key: local.get(key) for key in STAGE_SUMMARY_FIELDS},
        'trajectory': {'turns': local.get('turns'), 'public_checks': local.get('public_checks'),
                       'exit_status': local.get('exit_status'), 'actions': local.get('actions'),
                       'elapsed_seconds': local.get('elapsed_seconds'),
                       'gpu_seconds': local.get('gpu_seconds'), 'inference_seconds': local.get('inference_seconds')},
        'early_abort': {'turn1_num_predict': local.get('stage1_turn1_num_predict'),
                        'early_aborted': local.get('early_aborted'), 'first_reply_tokens': local.get('first_reply_tokens'),
                        'truncations': local.get('truncations')},
        'probe_stopped_reason': local.get('probe_stopped_reason'),
        'public_pass_snapshots': snapshots,
        'judged_sources': local.get('judged_sources'),
        'solution_after_turn': local.get('solution_after_turn'),
        'command_writes': local.get('command_writes'),
        'first_failure': {'evidence': local.get('first_failure_evidence'),
                          'snapshot': local.get('first_failure_snapshot'),
                          'source_sha256': local.get('first_failure_source_sha256')},
        'latest_failure': {'evidence': local.get('latest_failure_evidence'),
                           'snapshot': local.get('latest_failure_snapshot'),
                           'source_sha256': local.get('latest_failure_source_sha256')},
        'write_sha256s': local.get('write_sha256s'),
        't2_replay': replay,
        'candidate': state,
        'ollama': _ollama_telemetry(out, local),
        'timing': {'per_turn': [{key: turn.get(key) for key in ('turn_index', 'gpu_seconds', 'cpu_seconds',
                                                                  'wall_seconds', 'inference_seconds')}
                                for turn in (local.get('turns') or ())],
                   'gpu_seconds': local.get('gpu_seconds'), 'wall_seconds': local.get('elapsed_seconds')},
        'zero_api': True,
    }
    checkpoint['root_sha256'] = seal_checkpoint_root(checkpoint)
    return checkpoint


def load_stage1_checkpoint(out):
    """Load a saved Stage-1 stage and its exact candidate bytes from a cell directory (`local-stage.json`)."""
    out = Path(out)
    saved = read_json(out / 'local-stage.json')
    stage = saved['stage']
    digest = stage.get('submission_sha256')
    source = _candidate(out, saved['candidate'], digest) if digest is not None and saved.get('candidate') else None
    return stage, source


def _probe_limits(mode, probe_actions):
    """Probe action/second limits come from the mode's OWN definition (h2-probe: 6 actions / 60 s; G-06)."""
    if mode in policies.H2_POLICY_DEFINITIONS and policies.H2_POLICY_DEFINITIONS[mode].get('local', {}).get('max_seconds'):
        local = policies.H2_POLICY_DEFINITIONS[mode]['local']
        return min(probe_actions, int(local['max_actions'])), float(local['max_seconds'])
    return probe_actions, policies.PROBE['max_seconds']


def _execute_cell(task_id, *, staged, study, out, cell, identity, probe_actions, local_transport,
                  frontier_transport, assist_transport=None, har_g3_mode=None, zero_api=False):
    mode, seed = cell['mode'], cell['seed']
    aggregate = policies.AGGREGATE
    work = _new_workspace(out)
    local = frontier = accepted = fallback = har_row = None
    exit_status, error_category = 'InfrastructureError', None
    final_source = None
    local_checkpoint_replayed = False
    local_binding = identity | {'public_artifacts': read_json(staged.root / 'public-binding.json')}
    vkind = policies.verification_kind(mode)
    har_mode = policies.is_har_mode(mode)
    r0_mode = policies.is_r0_mode(mode)
    telemetry = policies.stage1_telemetry(mode)
    turn1_cap = policies.stage1_turn1_num_predict(mode)
    probe = mode in policies.PROBE_MODES
    statement_chars = None
    if policies.har_value_gate_enabled(mode):
        statement_chars = reasoning_assist.statement_chars_without_samples(
            read_json(staged.bundle / 'task.json')['statement'])
    if mode != 'B-live':
        local, source = _resume_local(out, local_binding)
        local_checkpoint_replayed = local is not None
        if local is None:
            cut = policies.local_cut(mode)
            probe_cap, probe_seconds = _probe_limits(mode, probe_actions)
            stage1_actions = probe_cap if probe else (max(cut.max_actions, 6) if telemetry else cut.max_actions)
            local, source = _run_session(task_id, staged, out, work / 'local', mode, seed,
                                         actions=stage1_actions,
                                         repairs=aggregate['repairs'],
                                         seconds=probe_seconds if probe else cut.max_seconds,
                                         local_transport=local_transport,
                                         turn1_num_predict=turn1_cap, har_mode=telemetry, zero_api=zero_api,
                                         statement_chars=statement_chars)
            if local['error_category'] not in RETRYABLE:
                if vkind is not None and local['error_category'] is None and source is not None:
                    pre_ok, _ = policies.local_acceptance(local, mode)
                    if pre_ok:
                        local['verification'] = _run_h2_verification(
                            mode, task_id, staged, out, work, seed, local, source, local_transport=local_transport
                        )
                relative = str((work / 'local-candidate.py').relative_to(out)) if source is not None else None
                if source is not None:
                    _write_bytes(out / relative, source, immutable=True)
                write_json(out / 'local-stage.json', {'binding': local_binding, 'stage': local, 'candidate': relative})
                if mode == 'h2-probe':
                    statement = read_json(staged.bundle / 'task.json')['statement']
                    write_json(out / 'stage1-checkpoint.json', build_probe_checkpoint(
                        record=identity, local=local, source=source, statement=statement, out=out,
                        public_binding_sha256=_public_binding_sha(staged)))
        exit_status, error_category = local['exit_status'], local['error_category']
        if probe:
            final_source = source
        elif error_category is None:
            is_accepted, reason = policies.local_acceptance(local, mode)
            if is_accepted and vkind is not None:
                verif = local.get('verification')
                if not verif or verif.get('decision') != 'accept':
                    is_accepted = False
                    reason = (f"{verif.get('verifier', 'verification')}:{verif.get('reason', 'rejected')}"
                              if verif else 'verification_missing')
            local['decision'] = {'accepted': is_accepted, 'reason': local['escalation_reason'] or reason}
            if is_accepted:
                accepted, final_source = 'local', source
                if har_mode or r0_mode:
                    har_row = reasoning_assist.build_har_accounting_row(
                        binding_sha256=_public_binding_sha(staged), seed=seed, eligibility=None,
                        outcome={'local_accept': True, 'escalated': False, 'reason': 'stage1_accepted'},
                    )
                    if r0_mode:
                        har_row['arm'] = 'R0'
            elif har_mode:
                har_ok, har_source, har_row = _run_har_branch(
                    task_id=task_id, staged=staged, study=study, out=out, work=work, cell=cell,
                    local=local, source=source, local_transport=local_transport,
                    assist_transport=assist_transport,
                    value_gate_enabled=policies.har_value_gate_enabled(mode),
                    har_g3_mode=har_g3_mode,
                )
                if har_ok and har_source is not None:
                    accepted, final_source = 'local', har_source
                    exit_status = 'Submitted'
                    local['decision'] = {'accepted': True, 'reason': 'har_G1-G4'}
            elif r0_mode:
                r0_ok, r0_source, har_row = run_r0_from_stage1(
                    task_id=task_id, staged=staged, out=out, work=work, cell=cell, local=local, source=source,
                    local_transport=local_transport, har_g3_mode=har_g3_mode)
                if r0_ok and r0_source is not None:
                    accepted, final_source = 'local', r0_source
                    exit_status = 'Submitted'
                    local['decision'] = {'accepted': True, 'reason': 'r0_G1-G4'}

    if zero_api and mode == 'B-live':
        raise ZeroApiViolationError('B-live is a paid mode and cannot run under --zero-api')
    fallback_mode = mode == 'B-live' or (mode in ('H-R', 'H-P', *policies.H2_ALL_MODES) and not policies.zero_api(mode))
    if fallback_mode and (mode == 'B-live' or (not accepted and error_category is None)):
        require_api_allowed(zero_api, 'a frontier fallback')
        spent = local or {'actions': 0, 'repairs': 0, 'elapsed_seconds': 0}
        verif = (local or {}).get('verification') or {}
        a2_stage = (verif.get('attempt2') or {}).get('stage') or {}
        extra_actions = int(a2_stage.get('actions') or 0)
        extra_seconds = float(verif.get('attempt2_wall_s') or 0.0) + float(verif.get('outer_wall_seconds') or 0.0)
        coder = HApiCoder(study=study, cell=cell, log_path=work / 'frontier/coder-calls.json',
                          transport=frontier_transport, zero_api=zero_api)
        frontier, source = _run_session(
            task_id, staged, out, work / 'frontier', mode, seed, coder=coder,
            actions=max(0, aggregate['actions'] - spent['actions'] - extra_actions),
            repairs=max(0, aggregate['repairs'] - spent['repairs']),
            seconds=max(0, aggregate['coding_seconds'] - spent['elapsed_seconds'] - extra_seconds))
        exit_status, error_category = frontier['exit_status'], frontier['error_category']
        if error_category is None:
            final_source = source
            if exit_status in ('Submitted', 'GuardedEarlyStop') and final_source is not None:
                accepted = 'frontier'
        elif local:
            passing = [check for check in local['public_checks'] if policies.public_pass(check)]
            if passing:
                checkpoint = passing[-1]
                fallback = {'snapshot': checkpoint['snapshot'], 'source_sha256': checkpoint['source_sha256'],
                            'action_index': checkpoint['action_index'], 'flagged': True,
                            'reason': error_category}
        if har_row is not None and frontier is not None:
            f_calls = [c for c in (frontier.get('calls') or ()) if c.get('ledger_index') is not None]
            fall_row = {
                'guard_fired': bool(frontier.get('frontier_guard')),
                'requests': len(f_calls),
                'usd_std': math.fsum(c.get('standard_usd') or 0.0 for c in f_calls),
                'usd_cached': math.fsum(c.get('cached_discounted_usd') or 0.0 for c in f_calls),
                'usd_conservative': math.fsum(c.get('conservative_usd') or 0.0 for c in f_calls),
            }
            har_row['fallback'] = fall_row
            assist_part = har_row['assist']
            har_row['totals']['api_usd_std'] = float(assist_part.get('usd_std') or 0.0) + fall_row['usd_std']
            har_row['totals']['api_usd_cached'] = float(assist_part.get('usd_cached') or 0.0) + fall_row['usd_cached']
            har_row['totals']['api_usd_conservative'] = float(assist_part.get('usd_conservative') or 0.0) + fall_row['usd_conservative']
            har_row['totals']['requests'] = int(bool(assist_part.get('called'))) + fall_row['requests']

    if har_row is not None:
        write_json(work / 'har_accounting.json', har_row)
        write_json(out / 'har_accounting.json', har_row)
        write_json(work / 'attempt.json', {'cell': cell, 'mode': mode, 'accepted_stage': accepted,
                                           'exit_status': exit_status, 'har': har_row})

    final_sha = None
    if final_source is not None:
        _write_bytes(out / 'submission.py', final_source)
        final_sha = sha256_bytes(final_source)
    out_rec = {'work_dir': work.relative_to(out).as_posix(), 'local': local, 'frontier': frontier,
               'local_checkpoint_replayed': local_checkpoint_replayed,
               'exit_status': exit_status, 'error_category': error_category, 'accepted_stage': accepted,
               'submission_sha256': final_sha, 'fallback': fallback,
               'b_guard_shadow': frontier['frontier_guard'] if mode == 'B-live' else None}
    if har_row is not None:
        out_rec['har'] = har_row
    return out_rec


def _score_record(out, firewall, study):
    if not out.resolve().is_relative_to(study / 'runs') or out.resolve() != out:
        raise FirewallError('Scoring requires a canonical H1 run directory')
    path = out / 'record.json'
    if path.resolve() != path:
        raise FirewallError('H1 run record redirects')
    record = read_json(path)
    firewall.require(record.get('task_id'))
    if record.get('schema') != RECORD_SCHEMA or record.get('completed') is not True:
        raise ValueError(f'Incomplete or unrecognized H1 cell: {out}')
    if out != cell_path(study, record['batch'], record['mode'], record['task_id'], record['seed']):
        raise ValueError('H1 run record does not bind its cell directory')
    return record


def score_run(run_dir, *, study=None, firewall=None, cuts=None):
    """Score the exact final, shadow, fallback and selected probe-cut bytes in the hidden judge."""
    firewall = firewall or Firewall()
    study = ledger_h.study_root(study)
    out = Path(run_dir).absolute()
    record = _score_record(out, firewall, study)
    task_id = record['task_id']
    targets = {}
    if record.get('submission_sha256'):
        targets['submission'] = ('submission.py', record['submission_sha256'])
    for label in ('b_guard_shadow', 'fallback'):
        item = record.get(label)
        if item:
            targets[label] = (item['snapshot'], item['source_sha256'])
    if record['mode'] in policies.PROBE_MODES:
        default_cuts = (tuple(policies.LOCAL_CUTS) if record['mode'] == 'local-probe'
                        else (*policies.LOCAL_CUTS, 'H-P-Verify', 'H-P-Strict'))
        for cut_name in default_cuts if cuts is None else cuts:
            cut = policies.evaluate_local_policy_cut(record, cut_name)
            if cut['accepted']:
                targets[cut_name] = (cut['snapshot'], cut['source_sha256'])
    candidates = {label: (digest, _candidate(out, path, digest)) for label, (path, digest) in targets.items()}
    result_path = out / 'hidden-score.json'
    if result_path.resolve() != result_path:
        raise FirewallError('H1 hidden score path redirects')
    if result_path.is_file():
        prior = read_json(result_path)
        old = prior.get('scores', {})
        if (prior.get('task_id') == task_id and prior.get('mode') == record['mode']
                and prior.get('seed') == record['seed'] and set(old) == set(candidates)
                and all(old[label].get('submission_sha256') == digest
                        and old[label]['verdict'].get('code_sha256') == digest
                        and old[label]['verdict'].get('suite') == 'hidden'
                        and old[label]['verdict'].get('task_id') == task_id
                        and old[label]['verdict'].get('status') in ('pass', 'candidate_failure')
                        for label, (digest, _) in candidates.items())):
            return prior
    scores = {}
    if candidates:
        staged = firewall.stage_task(task_id, study=study, include_hidden=True)
        judge = _judge(staged, 'hidden', task_id)
        try:
            info = judge.up()
            if (info.get('suite') != 'hidden' or info.get('judge_version') != JUDGE_VERSION
                    or task_id not in info.get('tasks', ())):
                raise JudgeIntegrityError('Judge did not load the allowlisted hidden task')
            verdicts = {}
            for label, (digest, source) in candidates.items():
                if digest not in verdicts:
                    verdict = judge.run(task_id, source)
                    if (verdict.get('suite') != 'hidden' or verdict.get('task_id') != task_id
                            or verdict.get('code_sha256') != digest):
                        raise JudgeIntegrityError('Hidden verdict does not bind the exact candidate bytes')
                    verdicts[digest] = verdict
                scores[label] = {'submission_sha256': digest, 'verdict': verdicts[digest]}
        finally:
            judge.down()
    result = {'task_id': task_id, 'mode': record['mode'], 'seed': record['seed'], 'scores': scores}
    write_json(result_path, result)
    return result


def score_batch(run_dirs, *, study=None, firewall=None, cuts=None):
    """Validate every task before loading any hidden suite."""
    firewall = firewall or Firewall()
    study = ledger_h.study_root(study)
    run_dirs = tuple(Path(path).absolute() for path in run_dirs)
    for out in run_dirs:
        _score_record(out, firewall, study)
    return [score_run(out, study=study, firewall=firewall, cuts=cuts) for out in run_dirs]
