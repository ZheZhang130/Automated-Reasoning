"""Offline host fakes that let the REAL native runners execute inside tests.

Only the host edges are replaced: Docker/judge container, Ollama, the frozen agent loop (a scripted, deterministic
stand-in), GPU model lock and the HTTPS transport (the coordinator's scripted transport). Everything between those
edges is real: ``fg.runner_fg.run_attempt``, ``fg.ab_arms.FGApiCoder``, ``fg.g3_replan`` provider/controller,
``h.runner_c_plus.run_attempt``, ``h.c_plus.CPlusController``, ``h.runner_h.run_task``/``_execute_cell``/
``_run_session``/``HApiCoder``, ``h.reasoning_assist`` and the live ``policies.frontier_guard``.

Strictly offline: ZERO paid API calls, ZERO Ollama/GPU calls, ZERO Docker calls.
"""

import contextlib
import os
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")  # no remote cost-map fetch on import

from guided_agent.common import sha256_bytes

from h import policies
from h.monday.live_runners import judge_case_digest

GOOD_SOURCE = b'n = int(input())\nprint(2 * n)\n'
WRONG_SOURCE = b'n = int(input())\nprint(n + 1)  # WRONG\n'
HEREDOC = "cat <<'EOF' > solution.py\n" + GOOD_SOURCE.decode() + 'EOF\n'


class FakeJudge:
    """The ``judgekit.Judge`` surface used by the runners; never starts a container."""

    def __init__(self, study, suite, hub):
        self.hub = hub
        self.suite = suite
        self.root = hub.judge_overrides.get('root') or Path(study) / 'judge'
        self.name = f'fake-judge-{suite}-{len(hub.created)}'
        self.tasks = None
        self.image = None
        self.ups = self.downs = 0
        hub.created.append(self)

    def up(self, force=False):
        self.ups += 1
        self.hub.images.append(self.image)
        return {'tasks': list(self.tasks or []), 'judge_version': '0.2.1', 'suite': self.suite,
                'tests_sha256': 'x', 'fingerprint': 'f'}

    def down(self):
        self.downs += 1

    def _image_id(self):
        return 'sha256:' + 'a' * 64

    def _json(self, *args, stdin=None, timeout=120):
        assert args[0] == 'run'
        task = args[2]
        result = self.hub.judge_result(task, stdin)
        self.hub.queries.append((task, sha256_bytes(stdin), result['status']))
        return 0, result

    def run(self, task_id, code, time_limit=None, timeout=3600):
        return self._json('run', '--task', task_id, stdin=code, timeout=timeout)[1]


class Hub:
    """Shared recorder for one fake host: judges, GPU lock occupancy and per-arm scripts."""

    def __init__(self, cohort, *, overlap=None):
        self.cohort = cohort
        self.created, self.images, self.queries = [], [], []
        self.lock = threading.Lock()
        self.gpu_now = self.gpu_max = self.gpu_entries = 0
        self.api_now = 0
        self.overlap_seen = False
        self.extras = []
        self.tls = threading.local()
        self.scenarios = {}
        self.plan_fn = None
        self.local_tokens = 280
        self.judge_overrides = {}
        self.b_event, self.gpu_event = threading.Event(), threading.Event()
        self.overlap = overlap

    def plan(self, arm, task, seed, role='main'):
        """Scripted agent steps for one cell. ``plan_fn(arm, task, seed, role)`` may return a list or None."""
        if self.plan_fn is not None:
            steps = self.plan_fn(arm, task, seed, role)
            if steps is not None:
                return list(steps)
        configured = self.scenarios.get(arm)
        if isinstance(configured, dict):
            configured = configured.get(role)
        if configured is not None:
            return list(configured)
        if arm == 'B':
            return ['write', 'check']
        if arm in ('G', 'C+'):
            return ['write_wrong', 'check', 'write', 'check']
        return ['write', 'check'] if role == 'frontier' else ['write_wrong', 'check']

    def judge_result(self, task, source):
        hashes = self.cohort._payload['tasks'][task]['public']
        wrong = b'WRONG' in source
        base = {'task_id': task, 'suite': 'public', 'judge_version': '0.2.1',
                'tests_sha256': judge_case_digest(hashes), 'code_sha256': sha256_bytes(source),
                'passed': 0 if wrong else len(hashes) // 2, 'total': len(hashes) // 2} | self.judge_overrides.get('result', {})
        if wrong:
            return base | {'status': 'candidate_failure', 'verdict_counts': {'WA': 1},
                           'first_failure': {'verdict': 'WA', 'input': '3\n', 'expected': '6\n', 'actual': '4\n'},
                           'report': 'First failure: case 01: WA'}
        return base | {'status': 'pass', 'verdict_counts': {'AC': 1}, 'first_failure': None, 'report': 'ok'}


class Budget:
    def __init__(self, action_limit=20):
        self.actions, self.action_limit, self.repairs, self.repair_limit, self.repairing = 0, action_limit, 0, 3, False


@contextlib.contextmanager
def _gpu(hub):
    with hub.lock:
        hub.gpu_now += 1
        hub.gpu_entries += 1
        hub.gpu_max = max(hub.gpu_max, hub.gpu_now)
        if hub.api_now:
            hub.overlap_seen = True
    if hub.overlap:
        hub.gpu_event.set()
        hub.b_event.wait(timeout=10)
    try:
        yield
    finally:
        with hub.lock:
            hub.gpu_now -= 1


def _fg_run(hub, capture):
    """Scripted stand-in for the frozen agent loop of runner_fg/runner_c_plus cells (B, G, C+)."""
    controller = capture['controller']
    judge, attempts = capture['judge'], capture['attempts']
    extra = capture['extra']

    def run(bundle, agent_dir, model, profile, *, seed, actions, repairs, seconds):
        agent_dir = Path(agent_dir)
        agent_dir.mkdir(parents=True, exist_ok=True)
        task_id = capture['task_id']
        coder = extra.get('TextModel')
        budget, messages, events = Budget(), [], []
        env = SimpleNamespace(budget=budget, deadline=time.monotonic() + 300, snapshot=lambda: None)
        agent = SimpleNamespace(env=env, messages=messages, _start_time=time.time(),
                                add_messages=lambda *new: (messages.extend(new) or list(new)))
        is_b = controller is None
        arm = 'B' if is_b else ('C+' if controller.record.get('arm') == 'C+' else 'G')
        if is_b:
            with hub.lock:
                hub.api_now += 1
                if hub.gpu_now:
                    hub.overlap_seen = True
            if hub.overlap:
                hub.b_event.set()
                hub.gpu_event.wait(timeout=10)
        try:
            script = hub.plan(arm, task_id, seed)
            source, solution = None, agent_dir / 'solution.py'
            convo = [{'role': 'system', 'content': 'frozen system prompt'},
                     {'role': 'user', 'content': f'Task for {task_id}'}]
            for step in script:
                if step == 'boom':
                    raise RuntimeError('simulated docker_transport reset')
                if step == 'crash':
                    raise KeyboardInterrupt('simulated hard process crash')
                if step in ('write', 'write_wrong', 'write_opaque'):
                    if is_b:
                        text, finish, usage = coder(list(convo), 180.0)
                        convo += [{'role': 'assistant', 'content': text}]
                        messages.append({'role': 'assistant', 'content': text})
                    source = WRONG_SOURCE if step == 'write_wrong' else GOOD_SOURCE
                    solution.write_bytes(source)
                    env.snapshot = (lambda value=source: value)
                    budget.actions += 1
                    command = {'write': HEREDOC, 'write_wrong': HEREDOC.replace('2 *', 'n +'),
                               'write_opaque': 'python3 -c "write_dynamic()"'}[step]
                    events.append({'command': command,
                                   'action': budget.actions, 'source_sha256': sha256_bytes(source)})
                elif step == 'check':
                    if is_b:
                        text, finish, usage = coder(list(convo), 180.0)
                        convo += [{'role': 'assistant', 'content': text}]
                        messages.append({'role': 'assistant', 'content': text})
                    budget.actions += 1
                    digest = sha256_bytes(source)
                    result = judge.run(task_id, source)
                    attempts.append({'seq': len(attempts) + 1, 'time': 'now', 'result': result, 'delivered': True,
                                     'action': budget.actions, 'source_sha256': digest})
                    events.append({'command': 'python -I /public/check.py', 'action': budget.actions,
                                   'source_sha256': digest, 'recognized_public_test': True,
                                   'public_status': result['status']})
                    if controller is not None:
                        controller.on_public_result(result=result, source=source, digest=digest, budget=budget,
                                                    deadline=env.deadline)
                        if controller.pending is not None:
                            controller.deliver(agent)
                    if result['status'] == 'candidate_failure':
                        budget.repairs = 1
            (agent_dir / 'trajectory.json').write_text('{"messages": []}', encoding='utf-8')
            frozen = {'status': 'Submitted', 'actions': budget.actions, 'repairs': budget.repairs, 'events': events,
                      'model_calls': len(messages), 'format_errors': 0, 'elapsed_seconds': 1.0}
            (agent_dir / 'result.json').write_text(__import__('json').dumps(frozen), encoding='utf-8')
            return frozen
        finally:
            if is_b:
                with hub.lock:
                    hub.api_now -= 1
    return run


def _h_run(hub, capture):
    """Scripted stand-in for the frozen agent loop of an H session, driving the real _Session methods."""
    session, judge = capture['session'], capture['judge']
    extra, task_id = capture['extra'], capture['task_id']

    def run(bundle, agent_dir, model, profile, *, seed, actions, repairs, seconds):
        agent_dir = Path(agent_dir)
        agent_dir.mkdir(parents=True, exist_ok=True)
        coder = session.coder
        session.started = time.perf_counter()
        session.deadline = time.monotonic() + 600
        budget = Budget()
        env = SimpleNamespace(budget=budget, last_candidate=None)
        agent = SimpleNamespace(env=env)
        convo = [{'role': 'system', 'content': 'frozen system prompt'},
                 {'role': 'user', 'content': f'Task for {task_id}'}]
        plan = hub.plan('H', task_id, seed, 'frontier' if coder else 'local')
        status = 'Submitted'
        source = None
        for step in plan:
            started = time.perf_counter()
            before_actions, before_checks = budget.actions, len(session.checks)
            if step == 'boom':
                raise RuntimeError('simulated docker_transport reset')
            if step == 'crash':
                raise KeyboardInterrupt('simulated hard process crash')
            if coder:
                text, finish, usage = coder(list(convo), 180.0)
                convo += [{'role': 'assistant', 'content': text}]
            else:
                session.metrics = {'prompt_tokens': 300, 'completion_tokens': hub.local_tokens,
                                   'finish_reason': 'stop'}
            if step in ('write', 'write_wrong'):
                source = GOOD_SOURCE if step == 'write' else WRONG_SOURCE
                (agent_dir / 'solution.py').write_bytes(source)
                env.last_candidate = source
                budget.actions += 1
            elif step == 'check':
                budget.actions += 1
                result = judge.run(task_id, source)
                session.public_check(budget.actions, result, source)
                env.last_candidate = source
            source_out, check = session.turn(agent, started, before_actions, before_checks, False, None)
            stage = session.stage(exit_status=None, digest=sha256_bytes(source or b''))
            if coder is None:
                reason = policies.local_early_escalation(stage, session.mode)
                if reason:
                    session.escalation_reason = reason
                    status = 'Escalated'
                    break
            elif (policies.has_frontier_guard(session.mode) and check
                  and policies.frontier_guard(session.coder.calls, session.actions, session.checks, source_out)):
                from h.runner_h import _write_bytes
                digest = check['source_sha256']
                relative = Path('snapshots') / f'h-p-guard-action02-{digest[:12]}.py'
                _write_bytes(session.out / relative, source_out, immutable=True)
                session.shadow = {'action_index': 2, 'snapshot': relative.as_posix(), 'source_sha256': digest,
                                  'elapsed_seconds': session.elapsed, 'public_check_result': check}
                session.guard_source = source_out
                status = 'GuardedEarlyStop'
                break
        return {'status': status, 'actions': budget.actions, 'repairs': budget.repairs, 'events': []}
    return run


@contextlib.contextmanager
def fake_native_host(hub):
    """Patch only host edges so that the real runners execute fully offline. Enter BEFORE live_runner_executors()."""
    from fg import runner_fg
    from guided_agent import backend, frontier_coder
    from local_agent import cli, platform_support
    from h import runner_c_plus, runner_h

    host = SimpleNamespace(backend='stub', root=Path('.'), endpoint=runner_h.OLLAMA_ENDPOINT)
    runtime = SimpleNamespace(LitellmTextbasedModel=type('StubModel', (), {'abort_exceptions': []}),
                              v3=SimpleNamespace(limits=lambda name: RuntimeError(name)),
                              Agent=object, Environment=object, TEST_PATTERN=None, save=lambda *a, **k: None)
    verification = {'frozen_files_verified': True, 'model_digest': 'digest', 'selection_sha256': 's',
                    'system_prompt_sha256': 'p', 'packages': {}, 'ollama': {'version': runner_h.OLLAMA_VERSION},
                    'image_ids': {}}

    def stub_base(*args, **kwargs):  # carries __globals__ like the frozen function
        raise AssertionError('the frozen run is replaced by a scripted stand-in')

    @contextlib.contextmanager
    def model_lock(_host):
        with _gpu(hub):
            yield

    def make_classes(runtime_, *, judge, task_id, attempts, guidance_text, template, gate=None, controller=None,
                     loop_breaker=None, f2_controller=None):
        hub.tls.capture = {'kind': 'fg', 'judge': judge, 'task_id': task_id, 'attempts': attempts,
                           'controller': controller}
        return type('FGAgent', (), {}), type('FGEnv', (), {})

    def session_classes(runtime_, judge, task_id, session):
        hub.tls.capture = {'kind': 'h', 'judge': judge, 'task_id': task_id, 'session': session}
        return type('HAgent', (), {}), type('HEnv', (), {})

    def bound_run(base, agent_cls, env_cls, extra=None):
        capture = dict(hub.tls.capture, extra=extra or {})
        hub.extras.append(capture['extra'])
        return (_h_run if capture['kind'] == 'h' else _fg_run)(hub, capture)

    patches = [
        mock.patch.object(runner_fg, 'settings', lambda backend='auto': host),
        mock.patch.object(runner_c_plus, 'settings', lambda backend='auto': host),
        mock.patch.object(runner_h, 'settings', lambda: host),
        mock.patch.object(cli, 'verify', lambda settings=None, services=False: verification),
        mock.patch.object(runner_c_plus, 'verify', lambda settings=None, services=False: verification),
        mock.patch.object(backend, 'frozen_runtime', lambda _host: runtime),
        mock.patch.object(backend, 'host_base_function', lambda _runtime, _host: (stub_base, 'stub')),
        mock.patch.object(backend, 'judge_client', lambda study, suite: FakeJudge(study, suite, hub)),
        mock.patch.object(backend, 'bound_run', bound_run),
        mock.patch.object(platform_support, 'model_lock', model_lock),
        mock.patch.object(runner_c_plus, 'model_lock', model_lock),
        mock.patch.object(runner_fg, 'make_classes', make_classes),
        mock.patch.object(runner_h, '_session_classes', session_classes),
        mock.patch.object(runner_h, '_open_runtime',
                          lambda *, local: (host, runtime, stub_base, 'stub', verification)),
        mock.patch.object(frontier_coder, 'make_coder_class', lambda _runtime, coder: coder),
        mock.patch.object(frontier_coder, 'non_ollama_globals',
                          lambda base_globals, coder_cls, label: {'TextModel': coder_cls, 'MODELS': (label,)}),
    ]
    with contextlib.ExitStack() as stack:
        for patch in patches:
            stack.enter_context(patch)
        yield hub
