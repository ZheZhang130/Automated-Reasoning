"""Run H1 with the frozen A/B agent, or score recorded bytes offline."""
import asyncio
import contextlib
import math
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from evaluation.pricing import request_cost
from guided_agent import backend
from guided_agent.common import (MODEL, PROFILE, SEED, read_json, settings, sha256_bytes, utc_now, write_json)

from . import ledger_h, policies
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


def _accounting(local, frontier):
    calls = (frontier or {}).get('calls', ())
    billed = [call for call in calls if call.get('ledger_index') is not None]
    tokens = ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_tokens')
    prices = ('standard_usd', 'cached_discounted_usd', 'conservative_usd', 'new_spend_usd')
    return {
        'frontier_requests': len(billed), 'frontier_fresh_requests': sum(not call['cache_hit'] for call in billed),
        'frontier_cache_hits': sum(call['cache_hit'] for call in billed),
        'frontier_api_wait_seconds': math.fsum(call.get('api_wait_seconds') or 0 for call in billed),
        'frontier_new_api_wait_seconds': math.fsum(call.get('api_wait_seconds') or 0 for call in billed
                                                   if not call['cache_hit']),
        'frontier_missing_usage_requests': sum(call.get('standard_usd') is None for call in billed),
        'local_inference_seconds': (local or {}).get('inference_seconds', 0.0),
        **{key: math.fsum(call.get(key) or 0 for call in billed) for key in prices},
        **{key: sum(call['token_usage'].get(key) or 0 for call in billed) for key in tokens},
    }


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
            payload = OllamaChatConfig().transform_request(
                MODEL, messages, config['extra_body']['options'] | {'think': config['think'],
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


class _Session:
    def __init__(self, out, work, mode, coder, seconds):
        self.out, self.work, self.mode, self.coder, self.seconds = out, work, mode, coder, seconds
        self.started = self.deadline = None
        self.actions = self.repairs = self.format_errors = self.truncations = 0
        self.inference_seconds = self.replayed_wait_seconds = self.elapsed = 0.0
        self.turns, self.checks = [], []
        self.metrics = {}
        self.shadow = self.guard_source = self.error_category = self.escalation_reason = None

    def remaining(self):
        return min(self.deadline - time.monotonic(),
                   self.seconds - (time.perf_counter() - self.started) - self.replayed_wait_seconds)

    def stage(self, *, exit_status=None, digest=None):
        return {'exit_status': exit_status, 'submission_sha256': digest, 'actions': self.actions,
                'repairs': self.repairs, 'elapsed_seconds': self.elapsed, 'inference_seconds': self.inference_seconds,
                'replayed_wait_seconds': self.replayed_wait_seconds,
                'turns': self.turns, 'first_reply_tokens': self.turns[0]['completion_tokens'] if self.turns else None,
                'public_checks': self.checks, 'truncations': self.truncations, 'format_errors': self.format_errors,
                'public_failures': sum(not policies.public_pass(check) for check in self.checks if check['authoritative']),
                'public_hash_mismatches': sum(not check['authoritative'] for check in self.checks),
                'error_category': self.error_category, 'escalation_reason': self.escalation_reason}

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
        def execute(self, action, cwd='', *, timeout=None):
            command = action.get('command', '')
            if isinstance(command, str) and runtime.TEST_PATTERN.fullmatch(command):
                return self._public_judge(command)
            return super().execute(action, cwd, timeout=timeout)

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
                stage = session.stage(exit_status=status, digest=_sizes(source)['source_sha256'])
                reason = 'local_deadline' if status in ('Deadline', 'TimeExceeded') else policies.local_early_escalation(stage)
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
            if session.coder and session.mode in ('H-P', 'B-live') and check and policies.frontier_guard(
                    session.coder.calls, session.actions, session.checks, source):
                digest = check['source_sha256']
                prefix = 'b-guard' if session.mode == 'B-live' else 'h-p-guard'
                relative = Path('snapshots') / f'{prefix}-action02-{digest[:12]}.py'
                _write_bytes(session.out / relative, source, immutable=True)
                session.shadow = {'action_index': 2, 'snapshot': relative.as_posix(), 'source_sha256': digest,
                                  'elapsed_seconds': session.elapsed, 'public_check_result': check}
                if session.mode == 'H-P':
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


def _run_session(task_id, staged, out, work, mode, seed, *, actions, repairs, seconds, coder=None, local_transport=None):
    from guided_agent import frontier_coder
    from local_agent.platform_support import model_lock

    session = _Session(out, work, mode, coder, seconds)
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
            frozen = run(staged.bundle, work / 'agent', model_name, PROFILE, seed=seed,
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
             local_transport=None, frontier_transport=None, retry_infrastructure=False):
    """Run or resume one cell. Only an explicitly retryable infrastructure error can be retried."""
    started = time.perf_counter()
    firewall = firewall or Firewall()
    firewall.require(task_id)
    study = ledger_h.study_root(study)
    out = cell_path(study, batch, mode, task_id, seed)
    probe_actions = policies.PROBE['max_actions'] if probe_actions is None else probe_actions
    if type(probe_actions) is not int or not 1 <= probe_actions <= policies.AGGREGATE['actions']:
        raise ValueError('Invalid local-probe action cap')
    cell = {'batch': batch, 'mode': mode, 'task_id': task_id, 'seed': seed}
    identity = cell | {'policy_sha256': policies.policy_sha256(mode),
                       'test_device': local_transport is not None or frontier_transport is not None,
                       'probe_actions': probe_actions if mode == 'local-probe' else None}
    with exclusive_run_lock(out / '.run.lock'):
        prior = _prior_record(out / 'record.json', identity)
        retry = (prior is not None and retry_infrastructure and prior.get('error_category') in RETRYABLE
                 and prior.get('infra_retries', 0) < 2)
        if prior is not None and not retry:
            return prior
        result = _execute_cell(task_id, staged=firewall.stage_task(task_id, study=study, include_hidden=False),
                               study=study, out=out, cell=cell, identity=identity, probe_actions=probe_actions,
                               local_transport=local_transport, frontier_transport=frontier_transport)
        result.update(identity, schema=RECORD_SCHEMA, completed=True, finished_utc=utc_now(),
                      infra_retries=prior['infra_retries'] + 1 if retry else 0,
                      outer_wall_seconds=time.perf_counter() - started)
        result['accounting'] = accounting = _accounting(result['local'], result['frontier'])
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


def _execute_cell(task_id, *, staged, study, out, cell, identity, probe_actions, local_transport, frontier_transport):
    mode, seed = cell['mode'], cell['seed']
    aggregate = policies.AGGREGATE
    work = _new_workspace(out)
    local = frontier = accepted = fallback = None
    exit_status, error_category = 'InfrastructureError', None
    final_source = None
    local_checkpoint_replayed = False
    local_binding = identity | {'public_artifacts': read_json(staged.root / 'public-binding.json')}
    if mode != 'B-live':
        local, source = _resume_local(out, local_binding)
        local_checkpoint_replayed = local is not None
        if local is None:
            cut = policies.LOCAL_CUTS['H-R']
            probe = mode == 'local-probe'
            local, source = _run_session(task_id, staged, out, work / 'local', mode, seed,
                                         actions=probe_actions if probe else cut.max_actions,
                                         repairs=aggregate['repairs'],
                                         seconds=policies.PROBE['max_seconds'] if probe else cut.max_seconds,
                                         local_transport=local_transport)
            if local['error_category'] not in RETRYABLE:
                relative = str((work / 'local-candidate.py').relative_to(out)) if source is not None else None
                if source is not None:
                    _write_bytes(out / relative, source, immutable=True)
                write_json(out / 'local-stage.json', {'binding': local_binding, 'stage': local, 'candidate': relative})
        exit_status, error_category = local['exit_status'], local['error_category']
        if mode == 'local-probe':
            final_source = source
        elif error_category is None:
            is_accepted, reason = policies.local_acceptance(local)
            local['decision'] = {'accepted': is_accepted, 'reason': local['escalation_reason'] or reason}
            if is_accepted:
                accepted, final_source = 'local', source

    if mode == 'B-live' or (mode in ('H-R', 'H-P') and not accepted and error_category is None):
        spent = local or {'actions': 0, 'repairs': 0, 'elapsed_seconds': 0}
        coder = HApiCoder(study=study, cell=cell, log_path=work / 'frontier/coder-calls.json',
                          transport=frontier_transport)
        frontier, source = _run_session(
            task_id, staged, out, work / 'frontier', mode, seed, coder=coder,
            actions=max(0, aggregate['actions'] - spent['actions']),
            repairs=max(0, aggregate['repairs'] - spent['repairs']),
            seconds=max(0, aggregate['coding_seconds'] - spent['elapsed_seconds']))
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
    final_sha = None
    if final_source is not None:
        _write_bytes(out / 'submission.py', final_source)
        final_sha = sha256_bytes(final_source)
    return {'work_dir': work.relative_to(out).as_posix(), 'local': local, 'frontier': frontier,
            'local_checkpoint_replayed': local_checkpoint_replayed,
            'exit_status': exit_status, 'error_category': error_category, 'accepted_stage': accepted,
            'submission_sha256': final_sha, 'fallback': fallback,
            'b_guard_shadow': frontier['frontier_guard'] if mode == 'B-live' else None}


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
