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


class FrontierFailure(RuntimeError):
    pass


class JudgeIntegrityError(RuntimeError):
    pass


class HApiCoder:
    """Frozen B request interface with one durable ledger slot per cell and turn."""
    model_label = ledger_h.MODEL

    def __init__(self, *, study, cell, log_path, transport=None):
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
            try:
                raw = (transport(payload, timeout, remaining) if transport is not None
                       else asyncio.run(_ollama_post(payload, timeout, session.remaining())))
                capture.responses.append(raw)
                runtime.save(capture.path, capture.responses)
                metrics = {'prompt_tokens': policies.token_count(raw.get('prompt_eval_count')),
                           'completion_tokens': policies.token_count(raw.get('eval_count')),
                           'finish_reason': raw.get('done_reason')}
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
                session.inference_seconds += time.perf_counter() - started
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
                 har_mode=False, har_repair=False, task_override=None, initial_source=None, max_actions=None):
        self.out, self.work, self.mode, self.coder, self.seconds = out, work, mode, coder, seconds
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
        self.write_sha256s = []
        self.first_failure_evidence = None
        self.first_failure_source = None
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
                       write_sha256s=list(self.write_sha256s))
        return out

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
        if self.coder is None and policies.public_pass(check):
            relative = Path('snapshots') / f'action-{action:02d}-{digest[:12]}.py'
            _write_bytes(self.out / relative, source, immutable=True)
            check['snapshot'] = relative.as_posix()
        elif self.coder is None and authoritative and not policies.public_pass(check):
            if self.first_failure_evidence is None:
                ev = _extract_public_failure_evidence(result)
                if ev is not None:
                    self.first_failure_evidence = ev
                    self.first_failure_source = source
        self.checks.append(check)
        return check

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
            result = super().execute(action, cwd, timeout=timeout)
            if session.har_mode and self.last_candidate is not None:
                session.write_sha256s.append(sha256_bytes(self.last_candidate))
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
            if session.coder is None and session.mode != 'local-probe':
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
                 har_repair=False, task_override=None, initial_source=None, bundle_override=None):
    from guided_agent import frontier_coder
    from local_agent.platform_support import model_lock

    session = _Session(out, work, mode, coder, seconds, attempt2=attempt2,
                       turn1_num_predict=turn1_num_predict, har_mode=har_mode, har_repair=har_repair,
                       task_override=task_override, initial_source=initial_source, max_actions=actions)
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
    if coder is None and status in ('Deadline', 'TimeExceeded') and mode != 'local-probe':
        session.escalation_reason = session.escalation_reason or 'local_deadline'
    stage = session.stage(exit_status=status, digest=_sizes(source)['source_sha256'])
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
             har_g3_mode=None):
    """Run or resume one cell. Only an explicitly retryable infrastructure error can be retried."""
    started = time.perf_counter()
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
                       'probe_actions': probe_actions if mode == 'local-probe' else None}
    if policies.is_har_mode(mode) and har_g3_mode is not None and har_g3_mode != policies.har_g3_mode(mode):
        identity['har_g3_mode'] = har_g3_mode
    with exclusive_run_lock(out / '.run.lock'):
        prior = _prior_record(out / 'record.json', identity)
        retry = (prior is not None and retry_infrastructure and prior.get('error_category') in RETRYABLE
                 and prior.get('infra_retries', 0) < 2)
        if prior is not None and not retry:
            return prior
        result = _execute_cell(task_id, staged=firewall.stage_task(task_id, study=study, include_hidden=False),
                               study=study, out=out, cell=cell, identity=identity, probe_actions=probe_actions,
                               local_transport=local_transport, frontier_transport=frontier_transport,
                               assist_transport=assist_transport, har_g3_mode=har_g3_mode)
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
                  max_seconds=None, max_repairs=None):
    """Run an independent fresh no-history 2nd-seed local Qwen solve for V2/G3 differential verification."""
    assisted = assisted_task_text is not None
    started = time.perf_counter()
    if assisted:
        act_limit = max_actions if max_actions is not None else reasoning_assist.G3_ASSISTED_MAX_ACTIONS
        sec_limit = max_seconds if max_seconds is not None else reasoning_assist.G3_ASSISTED_MAX_SECONDS
        rep_limit = max_repairs if max_repairs is not None else reasoning_assist.REPAIR_MAX_REPAIR_GROUPS
        a2_bundle = _make_repair_bundle(staged, work, assisted_task_text, initial_source or b'')
        stage, source = _run_session(
            task_id, staged, out, work, 'H-AR-Verify', attempt2_seed,
            actions=act_limit, repairs=rep_limit, seconds=sec_limit,
            local_transport=local_transport, attempt2=True, har_repair=True,
            task_override=assisted_task_text, initial_source=initial_source,
            bundle_override=a2_bundle,
        )
        cut_name = 'H-AR-Attempt2-Assisted'
    else:
        limits = verify_local.ATTEMPT2_LIMITS
        stage, source = _run_session(
            task_id, staged, out, work, 'H-P-Verify', attempt2_seed,
            actions=max_actions if max_actions is not None else limits['max_actions'],
            repairs=max_repairs if max_repairs is not None else limits['repairs'],
            seconds=max_seconds if max_seconds is not None else limits['max_seconds'],
            local_transport=local_transport, attempt2=True,
        )
        cut_name = 'H2-Attempt2'
    wall_s = time.perf_counter() - started
    if stage.get('error_category') is not None:
        return {
            'accepted': False, 'reason': f"error:{stage['error_category']}", 'source': None,
            'source_sha256': None, 'gpu_seconds': float(stage.get('inference_seconds') or 0.0),
            'wall_seconds': wall_s, 'first_reply_tokens': stage.get('first_reply_tokens'),
            'actions': stage.get('actions'), 'repairs': stage.get('repairs'),
            'assisted': assisted, 'stage': stage,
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
        'gpu_seconds': float(stage.get('inference_seconds') or 0.0),
        'wall_seconds': wall_s, 'first_reply_tokens': stage.get('first_reply_tokens'),
        'actions': stage.get('actions'), 'repairs': stage.get('repairs'),
        'assisted': assisted, 'stage': stage,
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
            verif = verify_local.run_tier2_diff_verification(
                code, statement,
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


def _run_har_branch(*, task_id, staged, study, out, work, cell, local, source, local_transport,
                    assist_transport, value_gate_enabled, har_g3_mode=None):
    """Run H-AR eligibility, single-slot assist call, bounded repair and mandatory G1-G4 gates."""
    wall_started = time.perf_counter()
    mode, seed = cell['mode'], cell['seed']
    g3_mode = har_g3_mode or policies.har_g3_mode(mode) or reasoning_assist.DEFAULT_G3_MODE
    if g3_mode not in reasoning_assist.G3_MODES:
        raise ValueError(f'Invalid har_g3_mode: {g3_mode!r}')
    statement = read_json(staged.bundle / 'task.json')['statement']
    binding_sha256 = sha256_text(json.dumps(read_json(staged.root / 'public-binding.json'), sort_keys=True))

    cand_bytes = source or b''
    cand_code = cand_bytes.decode('utf-8', errors='replace') if cand_bytes else ''
    cand_sha = sha256_text(cand_code) if cand_bytes else None
    t1 = (local.get('turns') or [None])[0]
    t1_tok = local.get('first_reply_tokens')
    t1_fin = t1.get('finish_reason') if isinstance(t1, dict) else None
    fmt_errors = int(local.get('format_errors') or 0)
    sol_written = bool(cand_bytes)
    verif = local.get('verification') or {}

    trigger_kind = 'none'
    elig_evidence = {}
    prompt_evidence = {}
    stall = 'none'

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
        ev = local.get('first_failure_evidence')
        if stall != 'none' and not local.get('har_t2_passed') and isinstance(ev, dict):
            trigger_kind = 'T2'
            elig_evidence = dict(ev) | {'local_pass_reached': False}
            prompt_evidence = {k: ev[k] for k in ('verdict', 'input', 'expected', 'actual', 'stderr_tail') if k in ev}

    eligibility = reasoning_assist.evaluate_assist_eligibility(
        statement_text=statement, candidate_code=cand_code, candidate_sha256=cand_sha,
        first_reply_tokens=t1_tok, finish_reason=t1_fin, solution_written=sol_written,
        format_errors=fmt_errors, first_reply_chars=len(cand_code), trigger_kind=trigger_kind,
        evidence=elig_evidence, stall=stall, value_gate_enabled=value_gate_enabled,
        frontier_started=False, assist_slot_used=False,
    )

    if not eligibility.eligible:
        har_row = reasoning_assist.build_har_accounting_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility,
            outcome={'local_accept': False, 'escalated': True, 'reason': f'skip:{eligibility.skip_reason}'},
            wall_seconds=round(time.perf_counter() - wall_started, 3),
        )
        return False, None, har_row

    assist_res = reasoning_assist.request_reasoning_assist(
        binding_sha256=binding_sha256, seed=seed, statement=statement, candidate_code=cand_code,
        trigger_kind=eligibility.trigger_kind, evidence=prompt_evidence, study=study,
        eligibility=eligibility, transport=assist_transport,
    )
    if assist_res.decision != 'ASSIST' or assist_res.payload is None:
        reason = 'assist_refused' if assist_res.refused else f'assist_{assist_res.decision.lower()}'
        har_row = reasoning_assist.build_har_accounting_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
            outcome={'local_accept': False, 'escalated': True, 'reason': reason},
            wall_seconds=round(time.perf_counter() - wall_started, 3),
        )
        return False, None, har_row

    delivery = reasoning_assist.format_delivery_message(assist_res.payload)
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
    )
    repair_comp_tokens = sum((t.get('completion_tokens') or 0) for t in (repair_stage.get('turns') or ()))
    repair_gpu_s = float(repair_stage.get('inference_seconds') or 0.0)
    repair_elapsed_s = float(repair_stage.get('elapsed_seconds') or 0.0)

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
    }
    delivery_row = {'delivered': True, 'message_sha256': delivery['message_sha256'], 'words': delivery['words']}
    v1_row = {'ran': False, 'outcome': None, 'cpu_s': 0.0}
    v2_row = {'ran': False, 'outcome': None, 'gpu_s': 0.0, 'inputs': 0}

    if not g1_ok:
        har_row = reasoning_assist.build_har_accounting_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
            delivery=delivery_row, local=local_row, verification={'v1': v1_row, 'v2': v2_row},
            outcome={'local_accept': False, 'escalated': True, 'reason': 'G1_failed'},
            wall_seconds=round(time.perf_counter() - wall_started, 3),
        )
        return False, None, har_row

    # G2: V1 timing verification (always run if trigger was T1-V1, WITNESS validated, or static risk triggers)
    repaired_code = g1_source.decode('utf-8', errors='replace')
    witness_text = assist_res.payload.get('witness')
    extra_inputs = [('har_witness', witness_text)] if witness_text else None
    force_v1 = (eligibility.trigger_kind == 'T1-V1')
    v1_post = verify_local.run_timing_verification(
        repaired_code, statement, force_run=force_v1, extra_inputs=extra_inputs,
    )
    v1_cpu_s = float(v1_post.get('exec_seconds') or 0.0)
    v1_row = {'ran': bool(v1_post.get('sandbox_ran') or force_v1),
              'outcome': _v1_outcome_label(v1_post), 'cpu_s': round(v1_cpu_s, 4)}
    if v1_post.get('decision') != 'accept':
        har_row = reasoning_assist.build_har_accounting_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
            delivery=delivery_row, local=local_row, verification={'v1': v1_row, 'v2': v2_row},
            outcome={'local_accept': False, 'escalated': True, 'reason': f"G2_failed:{v1_post.get('reason')}"},
            wall_seconds=round(time.perf_counter() - wall_started, 3), cpu_seconds=v1_cpu_s,
        )
        return False, None, har_row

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
    v2_wall_s = float(v2_post.get('attempt2_wall_s') or 0.0)
    v2_exec_s = float(v2_post.get('exec_seconds') or 0.0)
    v2_row = {'ran': True, 'outcome': _v2_outcome_label(v2_post), 'gpu_s': round(v2_gpu_s, 3),
              'inputs': int(v2_post.get('diff_total') or 0)}
    total_cpu_s = v1_cpu_s + v2_exec_s
    if v2_post.get('decision') != 'accept':
        har_row = reasoning_assist.build_har_accounting_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
            delivery=delivery_row, local=local_row, verification={'v1': v1_row, 'v2': v2_row},
            outcome={'local_accept': False, 'escalated': True, 'reason': f"G3_failed:{v2_post.get('reason')}"},
            wall_seconds=round(time.perf_counter() - wall_started, 3), cpu_seconds=total_cpu_s,
        )
        return False, None, har_row

    # G4: total added local budget <= 45 + 30 + 5 = 80s (assisted_diff) or 45 + 15 + 5 = 65s (unassisted_diff)
    budget_s = reasoning_assist.REPAIR_MAX_SECONDS + g3_budget_s + reasoning_assist.HOST_TEST_MAX_SECONDS
    added_local_s = repair_elapsed_s + v2_wall_s + v1_cpu_s + v2_exec_s
    if repair_elapsed_s > reasoning_assist.REPAIR_MAX_SECONDS or added_local_s > budget_s:
        har_row = reasoning_assist.build_har_accounting_row(
            binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
            delivery=delivery_row, local=local_row, verification={'v1': v1_row, 'v2': v2_row},
            outcome={'local_accept': False, 'escalated': True, 'reason': 'G4_budget_exceeded'},
            wall_seconds=round(time.perf_counter() - wall_started, 3), cpu_seconds=total_cpu_s,
        )
        return False, None, har_row

    har_row = reasoning_assist.build_har_accounting_row(
        binding_sha256=binding_sha256, seed=seed, eligibility=eligibility, assist=assist_res.assist,
        delivery=delivery_row, local=local_row, verification={'v1': v1_row, 'v2': v2_row},
        outcome={'local_accept': True, 'escalated': False, 'reason': 'G1-G4'},
        wall_seconds=round(time.perf_counter() - wall_started, 3), cpu_seconds=total_cpu_s,
    )
    return True, g1_source, har_row


def _execute_cell(task_id, *, staged, study, out, cell, identity, probe_actions, local_transport,
                  frontier_transport, assist_transport=None, har_g3_mode=None):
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
    turn1_cap = policies.stage1_turn1_num_predict(mode)
    if mode != 'B-live':
        local, source = _resume_local(out, local_binding)
        local_checkpoint_replayed = local is not None
        if local is None:
            cut = policies.local_cut(mode)
            probe = mode == 'local-probe'
            stage1_actions = probe_actions if probe else (max(cut.max_actions, 6) if har_mode else cut.max_actions)
            local, source = _run_session(task_id, staged, out, work / 'local', mode, seed,
                                         actions=stage1_actions,
                                         repairs=aggregate['repairs'],
                                         seconds=policies.PROBE['max_seconds'] if probe else cut.max_seconds,
                                         local_transport=local_transport,
                                         turn1_num_predict=turn1_cap, har_mode=har_mode)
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
        exit_status, error_category = local['exit_status'], local['error_category']
        if mode == 'local-probe':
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
                if har_mode:
                    binding_sha256 = sha256_text(json.dumps(read_json(staged.root / 'public-binding.json'), sort_keys=True))
                    har_row = reasoning_assist.build_har_accounting_row(
                        binding_sha256=binding_sha256, seed=seed, eligibility=None,
                        outcome={'local_accept': True, 'escalated': False, 'reason': 'stage1_accepted'},
                    )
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

    if mode == 'B-live' or (mode in ('H-R', 'H-P', *policies.H2_ALL_MODES) and not accepted and error_category is None):
        spent = local or {'actions': 0, 'repairs': 0, 'elapsed_seconds': 0}
        verif = (local or {}).get('verification') or {}
        a2_stage = (verif.get('attempt2') or {}).get('stage') or {}
        extra_actions = int(a2_stage.get('actions') or 0)
        extra_seconds = float(verif.get('attempt2_wall_s') or 0.0) + float(verif.get('outer_wall_seconds') or 0.0)
        coder = HApiCoder(study=study, cell=cell, log_path=work / 'frontier/coder-calls.json',
                          transport=frontier_transport)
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
    if record['mode'] == 'local-probe':
        for cut_name in policies.LOCAL_CUTS if cuts is None else cuts:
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
