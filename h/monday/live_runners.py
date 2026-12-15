"""Real-runner live wiring for the four Monday arms (B, C+, G, H).

``live_runner_executors()`` returns one executor per arm for ``MondayDispatcher``. Each executor drives the *real*
native entry point and only re-routes its edges:

* B  -> ``fg.runner_fg.run_attempt`` (arm ``B``, API lane, unmodified frozen runner and prompt/effort/cap).
* G  -> ``fg.runner_fg.run_attempt`` (arm ``G3-replan``) consuming the exact shared plan-v1 artifact.
* C+ -> ``h.runner_c_plus.run_attempt`` consuming the byte-identical shared plan-v1 artifact.
* H  -> ``h.runner_h.run_task`` with the frozen selected H policy (H-P, H-P-Strict, H-P-Stress-EA, H-P-Verify-EA,
  H-AR-Verify-Gated, ...), the signed cohort acting as its firewall.

Nothing under ``fg/`` or ``guided_agent/`` is modified. Every paid request of every native runner is intercepted at
the two ledger entry points (``ledger_fg.api_chat`` and ``ledger_h.api_chat``) and re-issued through
``MondayBudgetCoordinator``. The default H1/FG ledgers, the official provider ledger and every raw network helper
are replaced by tripwires for the lifetime of the context, so no native code path can spend outside the
coordinated Monday ledgers. The public judge is bound to the staged cohort (root, task, public suite digest,
submitted bytes), and H policy functions receive an outcome-free sentinel check.
"""

import ast
import json
import os
import shutil
import threading
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from pathlib import Path
from types import SimpleNamespace

from guided_agent.common import REPO, read_json, sha256_bytes, sha256_file, sha256_text

from . import ARMS, MODE, MondayIntegrityError, canonical_path, digest
from .dispatcher import JUDGE_VERSION, CellExecutionContext, policy_known
from .ledger_bridge import H_ASSIST_TURN
from .plans import PLAN_ARMS
from .scoring_and_report import (
    MondayLeakageError,
    assert_c_plus_prompt_isolation,
    assert_outcome_free_policy_input,
)
from .staging import require_monday_authorization

FG_LANE = 'FG'
H_LANE = 'H'
ARM_NATIVE_LANE = {'B': FG_LANE, 'G': FG_LANE, 'C+': H_LANE, 'H': H_LANE}
UNAPPROVED_H_MODES = frozenset({'B-live', 'local-probe'})
# Modules whose paid traffic must reach the coordinator only through the two ledger entry points.
PAID_SURFACE_FILES = (
    'fg/runner_fg.py', 'fg/ab_arms.py', 'fg/g3_replan.py', 'h/runner_h.py', 'h/runner_c_plus.py', 'h/c_plus.py',
    'h/reasoning_assist.py',
)
FORBIDDEN_NAMES = frozenset({'api_chat', '_live_transport', '_transport', 'urlopen'})
_LIVE_PATCH_LOCK = threading.Lock()


def judge_case_digest(hashes):
    """The frozen judge's ordered per-task case digest (``judge.container.judge.tests_digest``)."""
    stems = sorted(name[:-3] for name in hashes if name.endswith('.in'))
    return sha256_text(''.join(f'{stem}{ext}\0{hashes[stem + ext]}\n' for stem in stems for ext in ('.in', '.out')))


def assert_no_paid_bypass(repo=REPO):
    """Static proof that the runner modules reach paid APIs only via the intercepted ledger entry points."""
    for relative in PAID_SURFACE_FILES:
        tree = ast.parse((Path(repo) / relative).read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and any(alias.name in FORBIDDEN_NAMES for alias in node.names):
                raise MondayIntegrityError(f'{relative} imports a paid entry point by name and would bypass Monday')
            if isinstance(node, ast.Attribute) and node.attr in ('urlopen', 'urlretrieve'):
                raise MondayIntegrityError(f'{relative} performs raw network access')
            if (isinstance(node, ast.Attribute) and node.attr == 'api_chat' and isinstance(node.value, ast.Name)
                    and node.value.id not in ('ledger_fg', 'ledger_h')):
                raise MondayIntegrityError(f'{relative} calls {node.value.id}.api_chat outside the coordinated ledgers')
    return True


@contextmanager
def _swapped(owner, name, value):
    original = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield original
    finally:
        setattr(owner, name, original)


def _native_spec(ctx, out):
    spec = {'task_id': ctx.task_id, 'seed': ctx.seed, 'arm': ctx.arm, 'study': str(ctx.study_root),
            'run_id': f'monday-{digest(ctx.key)[:16]}', 'output': str(out), 'batch': ctx.campaign_sha256[:16]}
    if ctx.arm in PLAN_ARMS:
        binding = ctx.plan_binding
        if binding is None:
            raise MondayIntegrityError(f'Missing shared plan-v1 binding for {ctx.key}')
        path = canonical_path(binding['path'])
        if not path.is_file() or sha256_file(path) != binding['artifact_sha256']:
            raise MondayIntegrityError(f'Plan artifact changed before native execution of {ctx.key}')
        spec['plan'] = str(path)
    if ctx.arm == 'B':
        spec.update(coder={'provider': 'api', 'purpose': MODE}, b_cache_root=str(ctx.cache_dir),
                    bench={'lane': 'api'})
    elif ctx.arm == 'G':
        spec.update(arm='G3-replan', g3={'trigger_policy': 'strict', 'timeout': 300,
                                        'provider': {'provider': 'api', 'cache': False}})
    return spec


def _h_policy_name(ctx):
    policy = ctx.h_policy or {}
    name = policy.get('name')
    if (policy.get('custom') or not isinstance(name, str) or name in UNAPPROVED_H_MODES or not policy_known(name)):
        raise MondayIntegrityError('The selected H policy is not a frozen live hybrid')
    from h import policies

    if name not in policies.MODES or getattr(policies, 'zero_api', lambda _mode: False)(name):
        raise MondayIntegrityError(f'H policy {name!r} is not a selectable paid frontier hybrid')
    if policies.policy_sha256(name) != policy.get('sha256'):
        raise MondayIntegrityError(f'Frozen H policy {name!r} no longer matches its freeze SHA-256')
    return name


def _b_public_checks(attempts, call_counts):
    """Official-B public checks with the live guard's authoritative-bytes rule and paid-call position."""
    if len(call_counts) != len(attempts):
        raise MondayIntegrityError('Official B public checks do not align with the judge transcript')
    checks = []
    for index, attempt in enumerate(attempts):
        result = attempt['result']
        authoritative = bool(attempt.get('delivered')) and result.get('code_sha256') == attempt.get('source_sha256')
        checks.append(result | {'action': attempt['action'], 'source_sha256': attempt['source_sha256'],
                                'authoritative': authoritative,
                                'model_calls_at_check': call_counts[index]})
    return checks


def _adapt_native_record(ctx, out, record, run):
    # ``calls`` is the uniform per-paid-request view (replays flagged) for every arm, including C+ and G whose
    # native records only carry controller summaries.
    record = record | {'arm': ctx.arm, 'task_id': ctx.task_id, 'seed': ctx.seed, 'ledger_slots': list(run.slots),
                       'calls': list(run.calls)}
    if ctx.arm in PLAN_ARMS:
        record['plan_artifact_sha256'] = (record.get('plan_provenance') or {}).get('artifact_sha256')
    error = record.get('error_category')
    if record.get('exit_status') == 'infra_error' or record.get('setup_error'):
        error = error or 'infra_error'
    g_error = (record.get('g') or {}).get('error_category')
    if g_error == 'budget_exhausted':
        error = 'ledger_refusal'
    elif g_error == 'model_mismatch':
        error = 'model_mismatch'
    elif g_error == 'transport_error':
        error = 'provider_failure'
    if record.get('provider_fault'):
        # A paid request that failed at the provider is billed and never retried, even when the runner surfaced it
        # as a generic setup error: retrying as "infrastructure" would only collide with the failed slot.
        error = 'provider_failure'
    record.update(error_category=error, terminal_status='infra_error' if error else 'completed')
    if record.get('submission_sha256') is not None and error is None:
        source = canonical_path(out / 'submission.py').read_bytes()
        if sha256_bytes(source) != record['submission_sha256']:
            raise MondayIntegrityError(f'Native submission hash differs for {ctx.key}')
        (ctx.cell_dir / 'submission.py').write_bytes(source)
    if ctx.arm == 'B':
        coder = record.get('coder') or {}
        if run.replays:
            projected = [call | {'cache_hit': True, 'cost_usd': 0.0, 'cost_usd_historical': call.get('cost_usd')}
                         if call.get('ledger_index') in run.replays else call for call in coder.get('calls', ())]
            record['coder'] = coder | {'calls': projected}
        if error is None:
            log = canonical_path(out / 'attempts.jsonl')
            attempts = [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines() if line.strip()]
            record['public_checks'] = _b_public_checks(attempts, run.judge_call_counts)
            frozen = read_json(canonical_path(record['frozen_result']))
            record['trajectory_events'] = frozen.get('events', [])
            # Repair groups open only after an authoritative failure, so this equals "repairs started by action 2".
            record['repairs_at_action2'] = sum(
                1 for check in record['public_checks']
                if check['authoritative'] and check.get('status') not in ('pass', 'passed') and check['action'] <= 2)
    if ctx.arm == 'H':
        mode = record.get('mode')
        if mode != ctx.h_policy['name'] or record.get('policy_sha256') != ctx.h_policy['sha256']:
            raise MondayIntegrityError(f'H record does not bind the frozen selected policy for {ctx.key}')
        local = record.get('local') or {}
        verification = local.get('verification') or {}
        har = record.get('har') or {}
        assist = har.get('assist') or {}
        har_verification = har.get('verification') or {}
        v1 = (har_verification.get('v1') or verification.get('v1')
              or (verification if verification.get('verifier') == 'v1_timing' else {}))
        v2 = har_verification.get('v2') or (verification if verification.get('verifier') == 'v2_tier2_diff' else {})
        frontier = record.get('frontier') or {}
        accounting = record.get('accounting') or {}
        record['frontier_guard_fired'] = bool(frontier.get('frontier_guard'))
        record['local_inference_seconds'] = accounting.get('local_inference_seconds', local.get('inference_seconds', 0.0))
        v1_evaluated = bool(v1)
        v1_triggered = (
            bool(v1['triggered']) if 'triggered' in v1
            else (v1_evaluated and v1.get('reason') not in (None, 'not_triggered', 'skipped'))
        )
        v1_sandbox_ran = (
            bool(v1['sandbox_ran']) if 'sandbox_ran' in v1
            else bool(
                v1_evaluated and (
                    bool(v1.get('sandbox'))
                    or bool(v1.get('runs'))
                    or v1.get('reason') in (
                        'timing_passed', 'timing_failed', 'timeout', 'runtime_error',
                        'output_limit', 'batch_timeout', 'sandbox_timeout',
                    )
                )
            )
        )
        v1_abstained = bool(
            v1_evaluated and (
                bool(v1.get('abstention_reason'))
                or 'unsupported_grammar' in str(v1.get('reason') or '')
            )
        )
        v2_evaluated = bool(v2)
        v2_reason = v2.get('reason')
        v2_abstained = bool(v2_evaluated and 'unsupported_grammar' in str(v2_reason or ''))
        v2_triggered = bool(v2_evaluated and not v2_abstained and v2_reason not in (None, 'not_triggered', 'skipped'))
        record['h_stages'] = {
            'stage1_wall_seconds': local.get('elapsed_seconds') or 0,
            'stage1_inference_seconds': local.get('inference_seconds') or 0,
            'v1_evaluated': v1_evaluated,
            'v1_triggered': v1_triggered,
            'v1_sandbox_ran': v1_sandbox_ran,
            'v1_abstained': v1_abstained,
            'v1_reason': v1.get('reason'),
            'v1_verification_seconds': v1.get('outer_wall_seconds') or v1.get('wall_s') or v1.get('cpu_s') or 0,
            'v2_evaluated': v2_evaluated,
            'v2_triggered': v2_triggered,
            'v2_abstained': v2_abstained,
            'v2_reason': v2_reason,
            'v2_verification_seconds': v2.get('outer_wall_seconds') or v2.get('wall_s') or v2.get('gpu_s') or 0,
            'reasoning_assist_calls': int(bool(assist.get('called'))),
            'reasoning_assist_seconds': assist.get('latency_s') or 0,
            'reasoning_assist_cold_usd': assist.get('usd_std') or 0,
            'reasoning_assist_cached_usd': assist.get('usd_cached') or 0,
            'stage2_frontier_requests': sum(call.get('ledger_index') is not None for call in frontier.get('calls', ())),
        }
    return record


@contextmanager
def live_runner_executors(*, check_static=True):
    """Bind the native paid/judge seams for one dispatcher invocation and yield the four executors.

    The patches are process-global; run one live dispatcher per process (``MondayDispatcher.run`` already takes a
    non-blocking lease). ``ContextVar`` keeps the API-lane thread and the GPU-lane thread apart.
    """
    from fg import ab_arms, ledger_fg, runner_fg
    from guided_agent import backend, providers
    from h import ledger_h, policies, runner_c_plus, runner_h, verify_local
    from h.firewall import BUNDLE_FILES

    if check_static:
        assert_no_paid_bypass()
    active = ContextVar('monday_native_cell', default=None)

    def tripwire(label):
        def blocked(*_args, **_kwargs):
            error = MondayIntegrityError(f'Monday forbids {label}: all paid traffic must use MondayBudgetCoordinator')
            run = active.get()
            if run is not None:
                run.integrity_error = run.integrity_error or error
            raise error
        return blocked

    def intercept(lane):
        def call(*, messages, entry, max_completion_tokens=None, effort='medium', timeout=300, **options):
            run = active.get()
            if run is None:
                raise MondayIntegrityError('Native paid runner requires an active Monday cell')
            ctx = run.context
            try:
                if lane != ARM_NATIVE_LANE[ctx.arm] or options.get('transport') is not None:
                    raise MondayIntegrityError('Native runner attempted an unapproved Monday provider route')
                if ctx.arm == 'C+':
                    assert_c_plus_prompt_isolation(
                        messages, statement=ctx.cohort.statement('C+', ctx.task_id),
                        plan_text=read_json(ctx.plan_binding['path'])['text'])
                turn = H_ASSIST_TURN if entry.get('kind') == 'reasoning_assist' else entry.get('turn', 1)
                # Official B passes min(180, time left in the frozen agent deadline).
                # Bind replays to the fixed cap and preserve the native timeout on the wire.
                remaining = options.get('remaining_timeout')
                if ctx.arm == 'B' and type(timeout) in (int, float) and 0 < timeout <= 180:
                    remaining, timeout = timeout, 180
                row = ctx.coordinator.request(
                    arm=ctx.arm, task=ctx.task_id, seed=ctx.seed, turn=turn, attempt=ctx.attempt,
                    campaign=ctx.campaign_sha256, messages=messages, effort=effort, cap=max_completion_tokens,
                    timeout=timeout, entry=entry, remaining_timeout=remaining)
                run.slots.append(row['request_slot'])
                run.calls.append({key: row.get(key) for key in (
                    'request_slot', 'ledger_index', 'turn', 'state', 'finish_reason', 'usage', 'cache_hit',
                    'new_spend_usd', 'new_reservation_usd', 'bound_usd_conservative', 'request_id')})
                if row['cache_hit']:
                    run.replays.add(row['ledger_index'])
                if lane == H_LANE:
                    return row
                if row['state'] != 'completed':
                    raise providers.ApiRequestError(row.get('error') or row['state'])
                return row | {'text': row['text'].strip() + '\n', 'cost_usd': row['cost_usd_standard'],
                              'api_model': row['api_model'], 'configured_model': row['api_model']}
            except MondayIntegrityError as error:
                run.integrity_error = run.integrity_error or error
                raise
        return call

    def bound_run(base, agent, environment, extra=None):
        run = active.get()
        if run is not None and run.context.arm == 'B':
            # B runs on the API lane beside the GPU lane in the same process. Give it a private stand-in for the
            # frozen run's litellm capture hook so it can never touch the callbacks of a concurrent local cell.
            extra = (extra or {}) | {'litellm': SimpleNamespace(callbacks=[])}
        return original_bind(base, agent, environment, extra)

    def public_judge(study, suite):
        run = active.get()
        if run is None or suite != 'public':
            raise MondayIntegrityError('Native judge requires an active Monday public cell')
        ctx = run.context
        public_hashes = ctx.cohort._payload['tasks'][ctx.task_id]['public']
        official = original_judge(study, suite)
        if ctx.arm == 'C+' and Path(study) == ctx.attempt_dir:
            official.root = ctx.public_judge_root
        if canonical_path(official.root) != ctx.public_judge_root:
            run.integrity_error = MondayIntegrityError('Native judge root differs from authorized public artifacts')
            raise run.integrity_error
        official.name = ctx.judge_namespace
        official.tasks = [ctx.task_id]
        run.judges.append(official)
        query = official._json
        expected = judge_case_digest(public_hashes)
        if ctx.environment is not None:
            image = ctx.environment['docker_images'][f'csc2108-judge:{JUDGE_VERSION}']
            up = official.up

            def up_pinned(*args, **options):
                official.image = image
                official.name = ctx.judge_namespace
                return up(*args, **options)

            official.up = up_pinned

        def check(*args, **options):
            code, result = query(*args, **options)
            if not (args and args[0] == 'run' and code == 0 and result and 'status' in result):
                return code, result
            if result['status'] != 'infrastructure_error':
                if (result.get('task_id') != ctx.task_id or result.get('suite') != 'public'
                        or result.get('judge_version') != JUDGE_VERSION or result.get('tests_sha256') != expected
                        or result.get('code_sha256') != sha256_bytes(options['stdin'])
                        or result.get('status') not in ('pass', 'candidate_failure')):
                    run.integrity_error = MondayIntegrityError(f'Public judge binding failed for {ctx.key}')
                    raise run.integrity_error
            return code, result

        official._json = check
        if ctx.arm == 'B':
            judge_run = official.run

            def count_public_check(*args, **options):
                result = judge_run(*args, **options)
                run.judge_call_counts.append(len(run.slots))
                return result

            official.run = count_public_check
        return official

    def guard_policy(original):
        def checked(stage, *args, **kwargs):
            run = active.get()
            if run is not None:
                try:
                    # Runner stages carry a growing set of telemetry keys (timing, GPU seconds, verification).
                    # Key names are therefore not allow-listed here; every key and value is still scanned for
                    # difficulty / hidden-outcome / task-identity signals.
                    assert_outcome_free_policy_input(
                        stage, allowed_keys=set(stage), forbidden_values=run.context.cohort.task_ids)
                except MondayLeakageError as error:
                    run.integrity_error = error
                    raise
            return original(stage, *args, **kwargs)
        return checked

    def execute(ctx: CellExecutionContext):
        require_monday_authorization(ctx.cohort, ctx.arm, ctx.task_id)
        if ctx.arm not in ARMS:
            raise MondayIntegrityError(f'Unknown Monday arm {ctx.arm!r}')
        if not ctx.cohort._payload['synthetic'] and os.environ.get('CSC2108_STUDY_ROOT'):
            raise MondayIntegrityError('Live Monday requires dedicated roots with CSC2108_STUDY_ROOT unset')
        run = SimpleNamespace(context=ctx, slots=[], calls=[], replays=set(), judges=[], integrity_error=None,
                              judge_call_counts=[])
        token = active.set(run)
        try:
            if ctx.arm == 'H':
                policy = _h_policy_name(ctx)
                batch = f'monday-{ctx.campaign_sha256[:16]}-a{ctx.attempt}'
                record = runner_h.run_task(ctx.task_id, policy, study=ctx.study_root, batch=batch, seed=ctx.seed,
                                           firewall=ctx.cohort)
                out = runner_h.cell_path(ctx.study_root, batch, policy, ctx.task_id, ctx.seed)
            else:
                out = ctx.attempt_dir / 'native'
                spec = _native_spec(ctx, out)
                if ctx.arm == 'C+':
                    # The runner needs its output under its own study root and a legacy bundles/ entry point.
                    # Publish the signed projection only for this attempt and withdraw it afterwards.
                    bundle = canonical_path(ctx.attempt_dir / 'bundles' / ctx.task_id)
                    bundle.mkdir(parents=True, exist_ok=False)
                    try:
                        for name in BUNDLE_FILES:
                            shutil.copyfile(ctx.bundle_dir / name, bundle / name)
                        record = runner_c_plus.run_attempt(spec | {'study': str(ctx.attempt_dir)})
                    finally:
                        for name in BUNDLE_FILES:
                            (bundle / name).unlink(missing_ok=True)
                        bundle.rmdir()
                else:
                    record = runner_fg.run_attempt(spec)
            if run.integrity_error is not None:
                raise run.integrity_error
            return _adapt_native_record(ctx, out, record, run)
        finally:
            active.reset(token)
            for judge in run.judges:
                try:
                    judge.down()
                except Exception:
                    pass

    def pinned_sandbox_batch(*args, **kwargs):
        run = active.get()
        if run is not None and run.context.environment is not None:
            docker_images = run.context.environment.get('docker_images') or {}
            pinned = docker_images.get(verify_local.SANDBOX_IMAGE)
            if pinned:
                kwargs = dict(kwargs)
                kwargs['image'] = pinned
        return original_sandbox_batch(*args, **kwargs)

    with ExitStack() as stack:
        if not _LIVE_PATCH_LOCK.acquire(blocking=False):
            raise MondayIntegrityError('A live Monday runner is already installed in this process')
        stack.callback(_LIVE_PATCH_LOCK.release)
        original_judge, original_bind = backend.judge_client, backend.bound_run
        original_sandbox_batch = verify_local.run_sandbox_batch
        stack.enter_context(_swapped(ledger_fg, 'api_chat', intercept(FG_LANE)))
        stack.enter_context(_swapped(ledger_h, 'api_chat', intercept(H_LANE)))
        stack.enter_context(_swapped(backend, 'judge_client', public_judge))
        stack.enter_context(_swapped(backend, 'bound_run', bound_run))
        stack.enter_context(_swapped(verify_local, 'run_sandbox_batch', pinned_sandbox_batch))
        stack.enter_context(_swapped(ab_arms.FGApiCoder, '_cached', lambda *args: None))
        for function in ('local_acceptance', 'local_early_escalation'):
            stack.enter_context(_swapped(policies, function, guard_policy(getattr(policies, function))))
        # Tripwires: the default FG/H1 ledgers, the official provider ledger and every raw network helper.
        stack.enter_context(_swapped(ledger_fg.FGLedger, '__init__', tripwire('the default FG ledger')))
        stack.enter_context(_swapped(ledger_h.H1Ledger, '__init__', tripwire('the default H1 ledger')))
        stack.enter_context(_swapped(ledger_fg, '_transport', tripwire('a raw FG HTTP transport')))
        stack.enter_context(_swapped(ledger_h, '_live_transport', tripwire('a raw H1 HTTP transport')))
        if hasattr(providers, 'api_chat'):
            stack.enter_context(_swapped(providers, 'api_chat', tripwire('the official provider ledger')))
        yield dict.fromkeys(ARMS, execute)
