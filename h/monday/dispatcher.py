"""Staged campaign freeze, preflight gate, and resumable 240-cell dispatcher (M05, M06)."""

import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from fg import bench as fg_bench
from fg import freeze_fg3
from guided_agent.common import (
    ACTIONS, MODEL, PROFILE, REPAIRS, REPO, SECONDS, read_json, settings, sha256_file, utc_now, write_json,
)
from h import policies, runner_c_plus

from . import (
    ARMS, MODE, SEEDS, MondayIntegrityError, canonical_path, cell_key, digest, file_lease, is_sha, matrix,
)
from .ledger_bridge import MODEL as API_MODEL, MondayBudgetCoordinator, MondayBudgetRefusal
from .plans import PLAN_ARMS, bindings_file, c_plus_contract, g3_replan_contract, verify_plan_bindings
from .staging import STUDY_NAMES, MondayCohort, require_monday_authorization

FREEZE_SCHEMA = 'csc2108-monday-freeze-v1'
QUEUE_SCHEMA = 'csc2108-monday-queue-v1'
SEAL_SCHEMA = 'csc2108-monday-decisions-sealed-v1'
JUDGE_VERSION = '0.2.1'
REQUIRED_DOCKER_IMAGES = freeze_fg3.FROZEN_IMAGES
RETRYABLE_INFRA_ERRORS = frozenset({
    'ollama_connection_reset', 'docker_transport', 'judge_transient', 'infra_error', 'infrastructure_error',
})
C_PLUS_FATAL_ERRORS = frozenset({
    'ledger_refusal', 'provider_failure', 'provider_outcome_unknown', 'frontier_error',
})
HARD_HALT_ERRORS = frozenset({
    'ledger_refusal', 'plan_mismatch', 'score_integrity', 'leakage_detected', 'provider_outcome_unknown',
})
PROTECTED_CACHE_ROOTS = frozenset({
    'h1-study', 'final-study', 'fg-study', 'fg2-study', 'fg3-study', 'fg3-bench-study', 'fg3-historical-bench-study',
})


def freeze_file(cohort):
    return canonical_path(cohort.root / 'monday_freeze_manifest.json')


def queue_state_file(cohort):
    return canonical_path(cohort.root / 'queue' / 'monday_queue_state.json')


def decisions_seal_file(cohort):
    return canonical_path(cohort.root / 'queue' / 'decisions_sealed.json')


def _gpu_lane_lock_path(cohort, *, host=None):
    if cohort._payload['synthetic']:
        return canonical_path(cohort.root / 'locks' / 'gpu.lane.lock')
    host = host or settings()
    # The frozen model_lock independently coordinates with non-Monday runners.
    return canonical_path(host.root / 'eval-v2' / 'monday-gpu.lane.lock')


def _h_source_hashes(repo=REPO):
    out = {}
    for pattern in ('h/*.py', 'h/monday/*.py'):
        for path in sorted(repo.glob(pattern)):
            if path.name.startswith('test_'):
                continue
            out[path.relative_to(repo).as_posix()] = sha256_file(path)
    return out


def _git_state(repo=REPO):
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
    porcelain = subprocess.run(['git', 'status', '--porcelain'], cwd=repo, capture_output=True, text=True, check=True).stdout
    dirty_paths = [line[3:].strip() for line in porcelain.splitlines() if line.strip()]
    return {'head': head, 'dirty': bool(dirty_paths), 'dirty_paths': dirty_paths}


def _b_contract():
    return {
        'arm': 'B',
        'runner': 'fg.runner_fg',
        'agent': 'frozen-v6',
        'model': API_MODEL,
        'effort': 'medium',
        'max_completion_tokens': 8000,
        'timeout_seconds': 180,
        'max_requests': 28,
        'actions': ACTIONS,
        'repairs': REPAIRS,
        'coding_seconds': SECONDS,
        'upfront_plan': False,
        'gpu_lock': False,
    }


def _validate_240_schedule(cell_keys, task_ids):
    expected_tasks = set(task_ids)
    if len(expected_tasks) != 20:
        raise MondayIntegrityError('Monday schedule requires exactly 20 unique tasks')
    if not isinstance(cell_keys, list) or len(cell_keys) != 240 or len(set(cell_keys)) != 240:
        raise MondayIntegrityError('Monday schedule must contain exactly 240 unique cell keys')
    by_arm_seed = {(arm, seed): set() for arm in ARMS for seed in SEEDS}
    for key in cell_keys:
        parts = key.split('/')
        if len(parts) != 3:
            raise MondayIntegrityError(f'Malformed Monday cell key: {key!r}')
        arm, task_id, seed_str = parts
        try:
            seed = int(seed_str)
        except ValueError as error:
            raise MondayIntegrityError(f'Invalid seed in cell key: {key!r}') from error
        if arm not in ARMS or seed not in SEEDS or task_id not in expected_tasks:
            raise MondayIntegrityError(f'Out-of-scope cell key: {key!r}')
        by_arm_seed[(arm, seed)].add(task_id)
    for (arm, seed), seen in by_arm_seed.items():
        if seen != expected_tasks:
            raise MondayIntegrityError(f'Schedule mismatch for arm={arm} seed={seed}')


def parse_cell_key(key):
    parts = key.split('/')
    if len(parts) != 3:
        raise MondayIntegrityError(f'Malformed cell key: {key!r}')
    return parts[0], parts[1], int(parts[2])


def policy_known(name):
    """True for any frozen H1 or H2 policy resolvable through ``policies.policy_definition``."""
    if not isinstance(name, str):
        return False
    try:
        policies.policy_definition(name)
    except KeyError:
        return False
    return True


def _resolve_h_policy(selected_h_policy, h_policy_override=None):
    if h_policy_override is not None:
        if not isinstance(h_policy_override, dict) or not isinstance(h_policy_override.get('name'), str):
            raise MondayIntegrityError('Custom H policy override must be a named definition dict')
        return {
            'name': h_policy_override['name'],
            'definition': h_policy_override,
            'sha256': digest(h_policy_override),
            'custom': True,
        }
    if not policy_known(selected_h_policy):
        raise MondayIntegrityError(f'Unknown H policy: {selected_h_policy!r}')
    return {
        'name': selected_h_policy,
        'definition': policies.policy_definition(selected_h_policy),
        'sha256': policies.policy_sha256(selected_h_policy),
        'custom': False,
    }


def build_freeze_manifest(
    cohort,
    coordinator,
    *,
    plan_bindings_path=None,
    selected_h_policy='H-P',
    h_policy_override=None,
    docker_images=None,
    ollama_version=None,
    ollama_model_digest=None,
    ollama_binary_sha256=None,
    git_state=None,
    allow_dirty=False,
    output_path=None,
):
    """Build and persist monday_freeze_manifest.json binding code, policies, plans, env, and 240-cell schedule (M06)."""
    if not isinstance(cohort, MondayCohort) or not isinstance(coordinator, MondayBudgetCoordinator):
        raise MondayIntegrityError('Freeze manifest requires a verified cohort and budget coordinator')
    cohort.verify()
    coordinator.verify()
    bpath = canonical_path(plan_bindings_path or bindings_file(cohort))
    plan_bindings = verify_plan_bindings(cohort, coordinator, bpath)

    git = git_state if git_state is not None else _git_state(REPO)
    if not isinstance(git, dict) or not isinstance(git.get('head'), str) or not git['head'].strip():
        raise MondayIntegrityError('Invalid git HEAD metadata for freeze manifest')
    if git.get('dirty') and not (allow_dirty or cohort._payload['synthetic']):
        raise MondayIntegrityError('Refusing to freeze a dirty repository for Monday launch')

    if docker_images is None:
        docker_images = {img: freeze_fg3.docker_image_id(img) for img in REQUIRED_DOCKER_IMAGES}
    if not _valid_docker_pins(docker_images):
        raise MondayIntegrityError('Missing required Docker image IDs for Monday freeze manifest')

    ollama_ver = ollama_version or fg_bench.EXPECTED_OLLAMA
    model_digest = ollama_model_digest or fg_bench.EXPECTED_DIGEST
    if ollama_binary_sha256 is None:
        if not freeze_fg3.VENDORED_OLLAMA.is_file():
            raise MondayIntegrityError(f'Missing vendored Ollama executable: {freeze_fg3.VENDORED_OLLAMA}')
        ollama_binary_sha256 = sha256_file(freeze_fg3.VENDORED_OLLAMA)
    if not is_sha(ollama_binary_sha256) or not isinstance(model_digest, str) or not model_digest.strip():
        raise MondayIntegrityError('Invalid Ollama binary or model digest for Monday freeze manifest')

    c_plus_def = runner_c_plus.definition()
    h_policy = _resolve_h_policy(selected_h_policy, h_policy_override)
    cell_keys = matrix(cohort.task_ids)
    _validate_240_schedule(cell_keys, cohort.task_ids)
    api_lane_keys = [key for key in cell_keys if key.startswith('B/')]
    gpu_lane_keys = [key for key in cell_keys if not key.startswith('B/')]

    core = {
        'schema': FREEZE_SCHEMA,
        'mode': MODE,
        'git': {
            'head': git['head'],
            'dirty': bool(git.get('dirty', False)),
            'dirty_paths': list(git.get('dirty_paths') or []),
        },
        'cohort': {
            'root': str(cohort.root),
            'binding_sha256': cohort.binding_sha256,
            'manifest_sha256': cohort._payload['manifest_sha256'],
            'ticket_sha256': cohort._payload['ticket_sha256'],
            'synthetic': bool(cohort._payload['synthetic']),
            'task_count': len(cohort.task_ids),
            'task_ids': list(cohort.task_ids),
        },
        'fg_exec_files_sha256': freeze_fg3.exec_files(REPO),
        'h_source_sha256': _h_source_hashes(REPO),
        'c_plus_definition_sha256': digest(c_plus_def),
        'c_plus_definition': c_plus_def,
        'h_policy': h_policy,
        'contracts': {
            'B': _b_contract(),
            'G': g3_replan_contract(),
            'C+': c_plus_contract(),
        },
        'plan_bindings': {
            'path': str(bpath),
            'file_sha256': sha256_file(bpath),
            'bindings_sha256': plan_bindings['bindings_sha256'],
            'prompt_sha256': plan_bindings['prompt_sha256'],
            'plan_count': plan_bindings['plan_count'],
            'cell_binding_count': plan_bindings['cell_binding_count'],
            'task_plan_hashes': {task: row['artifact_sha256'] for task, row in plan_bindings['plans'].items()},
        },
        'environment': {
            'docker_images': {img: docker_images[img] for img in sorted(docker_images)},
            'ollama_version': ollama_ver,
            'ollama_model': MODEL,
            'ollama_model_digest': model_digest,
            'ollama_binary_sha256': ollama_binary_sha256,
            'judge_version': JUDGE_VERSION,
            'per_case_time_limit_s': 6.0,
            'python_version': sys.version.split()[0],
            'local_profile': PROFILE,
        },
        'budget': {
            'authority': coordinator.budget,
            'disclosure': coordinator.disclosure(),
        },
        'schedule': {
            'arms': list(ARMS),
            'seeds': list(SEEDS),
            'task_ids': list(cohort.task_ids),
            'total_cells': len(cell_keys),
            'api_lane_count': len(api_lane_keys),
            'gpu_lane_count': len(gpu_lane_keys),
            'cell_keys': cell_keys,
            'api_lane_keys': api_lane_keys,
            'gpu_lane_keys': gpu_lane_keys,
            'schedule_sha256': digest(cell_keys),
        },
    }
    manifest = core | {'campaign_sha256': digest(core), 'created_utc': utc_now()}
    out = canonical_path(output_path or freeze_file(cohort))
    write_json(out, manifest)
    return out, manifest


def preflight_monday(cohort, coordinator, freeze_manifest_path=None, *, allow_dirty=False):
    """Fail-closed preflight gate checking every M01-M06/M09 invariant before cell 1."""
    if not isinstance(cohort, MondayCohort) or not isinstance(coordinator, MondayBudgetCoordinator):
        raise MondayIntegrityError('Preflight requires a verified cohort and budget coordinator')
    cohort.verify()
    coordinator.verify()

    mpath = canonical_path(freeze_manifest_path or freeze_file(cohort))
    if not mpath.is_file():
        raise MondayIntegrityError(f'Missing Monday freeze manifest: {mpath}')
    manifest = read_json(mpath)
    if not isinstance(manifest, dict) or manifest.get('schema') != FREEZE_SCHEMA or manifest.get('mode') != MODE:
        raise MondayIntegrityError('Invalid Monday freeze manifest schema or mode')
    core = {k: v for k, v in manifest.items() if k not in ('campaign_sha256', 'created_utc')}
    campaign_sha = manifest.get('campaign_sha256')
    if not is_sha(campaign_sha) or digest(core) != campaign_sha:
        raise MondayIntegrityError('Monday freeze manifest campaign_sha256 mismatch')

    if manifest['cohort']['binding_sha256'] != cohort.binding_sha256 or manifest['cohort']['root'] != str(cohort.root):
        raise MondayIntegrityError('Freeze manifest does not bind the staged Monday cohort')
    if manifest['git'].get('dirty') and not (allow_dirty or cohort._payload['synthetic']):
        raise MondayIntegrityError('Preflight refuses a dirty repository on live Monday')

    if manifest.get('fg_exec_files_sha256') != freeze_fg3.exec_files(REPO):
        raise MondayIntegrityError('Frozen FG execution files changed since freeze')
    if manifest.get('h_source_sha256') != _h_source_hashes(REPO):
        raise MondayIntegrityError('H source files changed since freeze')
    if manifest.get('c_plus_definition_sha256') != digest(runner_c_plus.definition()):
        raise MondayIntegrityError('C+ definition changed since freeze')

    h_policy = manifest.get('h_policy') or {}
    if not h_policy.get('custom'):
        name = h_policy.get('name')
        if (not policy_known(name) or h_policy.get('sha256') != policies.policy_sha256(name)
                or digest(h_policy.get('definition')) != digest(policies.policy_definition(name))):
            raise MondayIntegrityError('Selected H policy definition changed since freeze')
    elif h_policy.get('sha256') != digest(h_policy.get('definition')):
        raise MondayIntegrityError('Custom H policy digest mismatch')

    pb_ref = manifest.get('plan_bindings') or {}
    bpath = canonical_path(pb_ref['path'])
    plan_bindings = verify_plan_bindings(cohort, coordinator, bpath)
    if (sha256_file(bpath) != pb_ref.get('file_sha256')
            or plan_bindings['bindings_sha256'] != pb_ref.get('bindings_sha256')
            or {t: r['artifact_sha256'] for t, r in plan_bindings['plans'].items()} != pb_ref.get('task_plan_hashes')):
        raise MondayIntegrityError('Plan bindings changed since freeze')

    sched = manifest.get('schedule') or {}
    cell_keys = sched.get('cell_keys')
    _validate_240_schedule(cell_keys, cohort.task_ids)
    api_keys = [k for k in cell_keys if k.startswith('B/')]
    gpu_keys = [k for k in cell_keys if not k.startswith('B/')]
    if (sched.get('schedule_sha256') != digest(cell_keys)
            or sched.get('api_lane_keys') != api_keys
            or sched.get('gpu_lane_keys') != gpu_keys
            or len(api_keys) != 60 or len(gpu_keys) != 180):
        raise MondayIntegrityError('Monday 240-cell schedule or lane split failed preflight')

    env = manifest.get('environment') or {}
    imgs = env.get('docker_images') or {}
    if (not _valid_docker_pins(imgs)
            or env.get('ollama_version') != fg_bench.EXPECTED_OLLAMA
            or env.get('ollama_model') != MODEL
            or env.get('ollama_model_digest') != fg_bench.EXPECTED_DIGEST
            or not is_sha(env.get('ollama_binary_sha256'))
            or env.get('judge_version') != JUDGE_VERSION
            or env.get('per_case_time_limit_s') != 6.0):
        raise MondayIntegrityError('Monday environment digest or runtime contract failed preflight')
    if not cohort._payload['synthetic']:
        _verify_live_host_pins(imgs, env['ollama_binary_sha256'])

    if (manifest.get('budget') or {}).get('authority') != coordinator.budget:
        raise MondayIntegrityError('Monday budget coordinator differs from frozen budget authority')

    cache_root = canonical_path(cohort.root / 'caches' / campaign_sha[:12])
    if (not cache_root.is_relative_to(cohort.root)
            or PROTECTED_CACHE_ROOTS.intersection(part.casefold() for part in cache_root.parts)):
        raise MondayIntegrityError(f'Unsafe Monday cache root: {cache_root}')
    cache_root.mkdir(parents=True, exist_ok=True)

    return {
        'ok': True,
        'campaign_sha256': campaign_sha,
        'cohort_sha256': cohort.binding_sha256,
        'total_cells': 240,
        'api_lane_cells': 60,
        'gpu_lane_cells': 180,
        'plan_count': 20,
        'plan_cell_bindings': 120,
        'h_policy': h_policy.get('name'),
        'cache_root': str(cache_root),
        'checked_utc': utc_now(),
    }


def _valid_docker_pins(images):
    return isinstance(images, dict) and all(
        isinstance(image := images.get(tag), str) and image.startswith('sha256:') and is_sha(image[7:])
        for tag in REQUIRED_DOCKER_IMAGES
    )


def _verify_live_host_pins(images, binary_sha256):
    for tag in REQUIRED_DOCKER_IMAGES:
        if freeze_fg3.docker_image_id(tag) != images[tag]:
            raise MondayIntegrityError(f'Live Docker image differs from its Monday freeze: {tag}')
    binary = freeze_fg3.VENDORED_OLLAMA
    if not binary.is_file() or sha256_file(binary) != binary_sha256:
        raise MondayIntegrityError('Vendored Ollama binary differs from its Monday freeze')


@dataclass(frozen=True)
class CellExecutionContext:
    campaign_sha256: str
    cohort_sha256: str
    key: str
    arm: str
    task_id: str
    seed: int
    lane: str
    attempt: int
    study_root: Path
    bundle_dir: Path
    public_judge_root: Path
    cell_dir: Path
    attempt_dir: Path
    cache_dir: Path
    judge_namespace: str
    plan_binding: dict | None
    h_policy: dict | None
    cohort: MondayCohort
    coordinator: MondayBudgetCoordinator
    environment: dict | None = None


class MondayDispatcher:
    """Unified resumable 240-cell dispatcher: API lane (B) + exclusive GPU lane (G/C+/H) (M05, M09)."""

    def __init__(
        self,
        cohort,
        coordinator,
        freeze_manifest_path=None,
        *,
        executors,
        max_infra_retries=2,
        stop_file=None,
        parallel_lanes=True,
        allow_dirty=False,
        on_event=None,
    ):
        if set(executors) != set(ARMS) or any(not callable(fn) for fn in executors.values()):
            raise MondayIntegrityError('Dispatcher requires callable executors for all four arms (B, C+, G, H)')
        if type(max_infra_retries) is not int or max_infra_retries < 0:
            raise MondayIntegrityError('max_infra_retries must be a non-negative integer')
        self.cohort = cohort
        self.coordinator = coordinator
        self.freeze_manifest_path = canonical_path(freeze_manifest_path or freeze_file(cohort))
        self.executors = dict(executors)
        self.max_infra_retries = max_infra_retries
        self.stop_file = Path(stop_file) if stop_file is not None else None
        self.parallel_lanes = parallel_lanes
        self.allow_dirty = allow_dirty
        self.on_event = on_event

        self.queue_path = queue_state_file(cohort)
        self.queue_lock = canonical_path(cohort.root / 'queue' / 'queue.lock')
        self.gpu_lock = _gpu_lane_lock_path(cohort)

        self._stop_event = threading.Event()
        self._state_guard = threading.Lock()
        self._active_gpu = 0
        self._active_api = 0
        self.max_concurrent_gpu = 0
        self.concurrent_api_and_gpu_observed = False
        self.judge_namespaces = {}

    def _emit(self, event, **fields):
        if self.on_event is not None:
            self.on_event({'event': event, 'utc': utc_now()} | fields)

    def _should_stop(self):
        if self._stop_event.is_set():
            return True
        if self.stop_file is not None and self.stop_file.exists():
            return True
        return False

    def _cell_paths(self, campaign_sha, arm, task_id, seed):
        tag = campaign_sha[:12]
        slug = STUDY_NAMES[arm]
        cell_dir = canonical_path(self.cohort.root / 'runs' / tag / slug / f'{task_id}-s{seed}')
        cache_dir = canonical_path(self.cohort.root / 'caches' / tag / slug / f'{task_id}-s{seed}')
        judge_ns = f"csc2108-mon-{campaign_sha[:8]}-{slug}-{task_id.replace('_', '-')}-s{seed}"
        return cell_dir, cache_dir, judge_ns

    def _load_or_init_queue(self, manifest, plan_bindings):
        campaign_sha = manifest['campaign_sha256']
        cell_keys = manifest['schedule']['cell_keys']
        expected_sha = manifest['schedule']['schedule_sha256']
        with file_lease(self.queue_lock):
            if self.queue_path.exists():
                state = read_json(self.queue_path)
                if (not isinstance(state, dict)
                        or state.get('schema') != QUEUE_SCHEMA
                        or state.get('campaign_sha256') != campaign_sha
                        or state.get('cohort_sha256') != self.cohort.binding_sha256
                        or state.get('expected_keys_sha256') != expected_sha
                        or set(state.get('cells') or {}) != set(cell_keys)
                        or len(state['cells']) != 240):
                    raise MondayIntegrityError('Monday queue state does not bind the frozen 240-cell campaign')
                if state['status'] == 'halted' or any(
                        cell['state'] in ('halted', 'failed') for cell in state['cells'].values()):
                    raise MondayIntegrityError(f"Monday queue requires operator resolution: {state.get('halt_reason')}")
                for key, entry in state['cells'].items():
                    if entry['state'] == 'completed':
                        self._validate_completed_cell(key, entry, manifest, plan_bindings)
                    elif entry['state'] == 'running':
                        # Interrupted mid-cell before atomic completion; resume cleanly (paid slots verified by ledger).
                        entry['state'] = 'interrupted'
                        entry['updated_utc'] = utc_now()
                state['status'] = 'running'
                state['halt_reason'] = None
                state['updated_utc'] = utc_now()
                write_json(self.queue_path, state)
                return state

            cells = {}
            for key in cell_keys:
                arm, task_id, seed = parse_cell_key(key)
                cell_dir, cache_dir, judge_ns = self._cell_paths(campaign_sha, arm, task_id, seed)
                cells[key] = {
                    'key': key,
                    'arm': arm,
                    'task_id': task_id,
                    'seed': seed,
                    'lane': 'api' if arm == 'B' else 'gpu',
                    'judge_namespace': judge_ns,
                    'cell_dir': str(cell_dir),
                    'cache_dir': str(cache_dir),
                    'state': 'pending',
                    'attempts': 0,
                    'infra_retries': 0,
                    'result_path': str(cell_dir / 'result.json'),
                    'result_sha256': None,
                    'submission_sha256': None,
                    'error_category': None,
                    'last_error': None,
                    'attempt_history': [],
                    'updated_utc': utc_now(),
                }
            state = {
                'schema': QUEUE_SCHEMA,
                'campaign_sha256': campaign_sha,
                'cohort_sha256': self.cohort.binding_sha256,
                'expected_keys_sha256': expected_sha,
                'total_cells': 240,
                'status': 'running',
                'halt_reason': None,
                'cells': cells,
                'created_utc': utc_now(),
                'updated_utc': utc_now(),
            }
            write_json(self.queue_path, state)
            return state

    def _validate_completed_cell(self, key, entry, manifest, plan_bindings):
        arm, task_id, seed = parse_cell_key(key)
        rpath = canonical_path(entry['result_path'])
        if not rpath.is_file():
            raise MondayIntegrityError(f'Completed cell missing result.json: {key}')
        actual_sha = sha256_file(rpath)
        if not is_sha(entry.get('result_sha256')) or actual_sha != entry['result_sha256']:
            raise MondayIntegrityError(f'Completed cell result.json hash mismatch: {key}')
        record = read_json(rpath)
        if (not isinstance(record, dict)
                or record.get('campaign_sha256') != manifest['campaign_sha256']
                or record.get('cohort_sha256') != self.cohort.binding_sha256
                or record.get('arm') != arm
                or record.get('task_id') != task_id
                or record.get('seed') != seed
                or record.get('terminal_status') != 'completed'):
            raise MondayIntegrityError(f'Completed cell record does not bind campaign/cell: {key}')
        if arm == 'C+':
            cp_err = (record.get('c_plus') or {}).get('error_category')
            if record.get('exit_status') == 'infra_error' or cp_err in C_PLUS_FATAL_ERRORS:
                raise MondayIntegrityError(f'C+ cell cannot resume as completed with fault {cp_err or "infra_error"}: {key}')
        if arm in PLAN_ARMS:
            expected_plan_sha = plan_bindings['cell_bindings'][key]['artifact_sha256']
            if record.get('plan_artifact_sha256') != expected_plan_sha:
                raise MondayIntegrityError(f'Completed {arm} cell plan hash mismatch: {key}')
        sub_sha = record.get('submission_sha256')
        if sub_sha is not None:
            sub_path = canonical_path(Path(entry['cell_dir']) / 'submission.py')
            if not sub_path.is_file() or sha256_file(sub_path) != sub_sha:
                raise MondayIntegrityError(f'Completed cell submission.py hash mismatch: {key}')
        return record

    def _update_cell(self, key, mutator):
        with file_lease(self.queue_lock):
            state = read_json(self.queue_path)
            entry = state['cells'][key]
            mutator(entry, state)
            entry['updated_utc'] = utc_now()
            state['updated_utc'] = utc_now()
            write_json(self.queue_path, state)
            return dict(entry)

    def _mark_queue_status(self, status, *, halt_reason=None):
        with file_lease(self.queue_lock):
            state = read_json(self.queue_path)
            state['status'] = status
            if halt_reason is not None:
                state['halt_reason'] = halt_reason
            state['updated_utc'] = utc_now()
            write_json(self.queue_path, state)
            return state

    def _execute_one_cell(self, key, manifest, plan_bindings):
        if self._should_stop():
            return
        arm, task_id, seed = parse_cell_key(key)
        lane = 'api' if arm == 'B' else 'gpu'

        # Check current status under queue lock
        with file_lease(self.queue_lock):
            state = read_json(self.queue_path)
            entry = state['cells'][key]
            if entry['state'] == 'completed':
                self._validate_completed_cell(key, entry, manifest, plan_bindings)
                return

        bundle_dir, public_judge_root = require_monday_authorization(self.cohort, arm, task_id)
        self.coordinator.verify()

        campaign_sha = manifest['campaign_sha256']
        cell_dir, cache_dir, judge_ns = self._cell_paths(campaign_sha, arm, task_id, seed)
        with self._state_guard:
            prior_key = self.judge_namespaces.get(judge_ns)
            if prior_key is not None and prior_key != key:
                raise MondayIntegrityError(f'Judge namespace collision between {prior_key} and {key}: {judge_ns}')
            self.judge_namespaces[judge_ns] = key

        plan_binding = plan_bindings['cell_bindings'][key] if arm in PLAN_ARMS else None
        h_policy = manifest['h_policy'] if arm == 'H' else None

        while not self._should_stop():
            self.coordinator.verify()
            with file_lease(self.queue_lock):
                state = read_json(self.queue_path)
                entry = state['cells'][key]
                attempt = entry['attempts'] + 1
                infra_retries = entry['infra_retries']
                entry['attempts'] = attempt
                entry['state'] = 'running'
                entry['updated_utc'] = utc_now()
                state['updated_utc'] = utc_now()
                write_json(self.queue_path, state)

            attempt_dir = canonical_path(cell_dir / 'attempts' / f'attempt-{attempt:02d}')
            attempt_dir.mkdir(parents=True, exist_ok=True)
            cache_dir.mkdir(parents=True, exist_ok=True)
            ctx = CellExecutionContext(
                campaign_sha256=campaign_sha,
                cohort_sha256=self.cohort.binding_sha256,
                key=key,
                arm=arm,
                task_id=task_id,
                seed=seed,
                lane=lane,
                attempt=attempt,
                study_root=self.cohort.study(arm),
                bundle_dir=bundle_dir,
                public_judge_root=public_judge_root,
                cell_dir=cell_dir,
                attempt_dir=attempt_dir,
                cache_dir=cache_dir,
                judge_namespace=judge_ns,
                plan_binding=plan_binding,
                h_policy=h_policy,
                cohort=self.cohort,
                coordinator=self.coordinator,
                environment=manifest.get('environment'),
            )

            started = time.monotonic()
            self._emit('cell_start', key=key, arm=arm, lane=lane, attempt=attempt, judge_namespace=judge_ns)
            try:
                if lane == 'gpu':
                    with file_lease(self.gpu_lock):
                        with self._state_guard:
                            self._active_gpu += 1
                            if self._active_gpu > self.max_concurrent_gpu:
                                self.max_concurrent_gpu = self._active_gpu
                            if self._active_gpu > 1:
                                raise MondayIntegrityError('Exclusive GPU lane violated: >1 concurrent GPU holder')
                            if self._active_api > 0:
                                self.concurrent_api_and_gpu_observed = True
                        try:
                            raw = self.executors[arm](ctx)
                        finally:
                            with self._state_guard:
                                self._active_gpu -= 1
                else:
                    with self._state_guard:
                        self._active_api += 1
                        if self._active_gpu > 0:
                            self.concurrent_api_and_gpu_observed = True
                    try:
                        raw = self.executors[arm](ctx)
                    finally:
                        with self._state_guard:
                            self._active_api -= 1
            except (MondayBudgetRefusal, MondayIntegrityError) as error:
                self._stop_event.set()
                self._update_cell(key, lambda e, s: (
                    e.update(state='halted', error_category=type(error).__name__, last_error=str(error)),
                    s.update(status='halted', halt_reason=str(error)),
                ))
                raise
            except Exception as error:
                raw = {
                    'terminal_status': 'infra_error',
                    'exit_status': 'infra_error',
                    'error_category': 'infra_error',
                    'error': f'{type(error).__name__}: {error}',
                    'wall_seconds': round(time.monotonic() - started, 4),
                }

            elapsed = round(time.monotonic() - started, 4)
            if not isinstance(raw, dict):
                raise MondayIntegrityError(f'Executor for {key} returned non-dict result')

            err_cat = raw.get('error_category')
            cp_err = (raw.get('c_plus') or {}).get('error_category') if arm == 'C+' else None
            if cp_err in C_PLUS_FATAL_ERRORS:
                err_cat = cp_err
            if err_cat in HARD_HALT_ERRORS or cp_err in ('ledger_refusal', 'provider_outcome_unknown'):
                reason = f'Fail-closed halt on {key}: {err_cat or cp_err}: {raw.get("error")}'
                self._stop_event.set()
                self._update_cell(key, lambda e, s: (
                    e.update(state='halted', error_category=err_cat or cp_err, last_error=reason),
                    s.update(status='halted', halt_reason=reason),
                ))
                raise MondayIntegrityError(reason)

            is_cp_fault = arm == 'C+' and (raw.get('exit_status') == 'infra_error' or cp_err in C_PLUS_FATAL_ERRORS)
            is_completed = (
                raw.get('terminal_status', 'completed') == 'completed'
                and err_cat is None
                and not is_cp_fault
            )

            attempt_record = {
                'attempt': attempt,
                'lane': lane,
                'judge_namespace': judge_ns,
                'attempt_dir': str(attempt_dir),
                'status': 'completed' if is_completed else 'failed',
                'exit_status': raw.get('exit_status'),
                'error_category': err_cat or cp_err,
                'error': raw.get('error'),
                'wall_seconds': raw.get('wall_seconds', elapsed),
                'local_inference_seconds': raw.get('local_inference_seconds', 0.0),
                'api_wait_seconds': raw.get('api_wait_seconds', 0.0),
                'ledger_slots': list(raw.get('ledger_slots') or []),
                'finished_utc': utc_now(),
            }

            if is_completed:
                if arm in PLAN_ARMS:
                    expected_plan_sha = plan_binding['artifact_sha256']
                    actual_plan_sha = raw.get('plan_artifact_sha256')
                    if actual_plan_sha != expected_plan_sha:
                        self._stop_event.set()
                        raise MondayIntegrityError(f'Plan artifact hash mismatch on {key}')
                sub_sha = raw.get('submission_sha256')
                if sub_sha is not None:
                    sub_path = canonical_path(cell_dir / 'submission.py')
                    if not sub_path.is_file() or sha256_file(sub_path) != sub_sha:
                        self._stop_event.set()
                        raise MondayIntegrityError(f'Submission bytes hash mismatch on {key}')

                with file_lease(self.queue_lock):
                    state = read_json(self.queue_path)
                    history = list(state['cells'][key]['attempt_history']) + [attempt_record]
                    final_record = raw | {
                        'campaign_sha256': campaign_sha,
                        'cohort_sha256': self.cohort.binding_sha256,
                        'key': key,
                        'arm': arm,
                        'task_id': task_id,
                        'seed': seed,
                        'lane': lane,
                        'judge_namespace': judge_ns,
                        'attempt': attempt,
                        'infra_retries': infra_retries,
                        'attempt_history': history,
                        'terminal_status': 'completed',
                        'finished_utc': utc_now(),
                    }
                    result_path = canonical_path(cell_dir / 'result.json')
                    write_json(result_path, final_record)
                    rsha = sha256_file(result_path)
                    entry = state['cells'][key]
                    entry.update(
                        state='completed',
                        result_path=str(result_path),
                        result_sha256=rsha,
                        submission_sha256=sub_sha,
                        error_category=None,
                        last_error=None,
                        attempt_history=history,
                        updated_utc=utc_now(),
                    )
                    state['updated_utc'] = utc_now()
                    write_json(self.queue_path, state)
                self._emit('cell_complete', key=key, arm=arm, attempt=attempt, infra_retries=infra_retries)
                return

            retry_cat = err_cat or cp_err or 'infra_error'
            if retry_cat in RETRYABLE_INFRA_ERRORS and infra_retries < self.max_infra_retries:
                self._update_cell(key, lambda e, _s: (
                    e['attempt_history'].append(attempt_record),
                    e.update(
                        state='infra_retry',
                        infra_retries=infra_retries + 1,
                        error_category=retry_cat,
                        last_error=raw.get('error'),
                    ),
                ))
                self._emit('cell_retry', key=key, arm=arm, attempt=attempt, retry=infra_retries + 1, reason=retry_cat)
                continue

            reason = f'Cell {key} failed after {attempt} attempt(s) ({retry_cat}): {raw.get("error")}'
            self._stop_event.set()
            self._update_cell(key, lambda e, s: (
                e['attempt_history'].append(attempt_record),
                e.update(state='failed', error_category=retry_cat, last_error=reason),
                s.update(status='incomplete', halt_reason=reason),
            ))
            raise MondayIntegrityError(reason)

    def _run_lane(self, keys, manifest, plan_bindings):
        try:
            for key in keys:
                if self._should_stop():
                    break
                self._execute_one_cell(key, manifest, plan_bindings)
        except BaseException:
            self._stop_event.set()
            raise

    def run(self):
        """Run preflight, dispatch API and GPU lanes to completion (240/240), and seal route decisions."""
        # One dispatcher per campaign: a second concurrent resume would race paid slots and the GPU lane.
        with file_lease(canonical_path(self.cohort.root / 'queue' / 'dispatcher.lock'), wait=False):
            return self._run()

    def _run(self):
        preflight = preflight_monday(
            self.cohort, self.coordinator, self.freeze_manifest_path, allow_dirty=self.allow_dirty
        )
        manifest = read_json(self.freeze_manifest_path)
        plan_bindings = read_json(canonical_path(manifest['plan_bindings']['path']))
        self._load_or_init_queue(manifest, plan_bindings)

        api_keys = manifest['schedule']['api_lane_keys']
        gpu_keys = manifest['schedule']['gpu_lane_keys']

        if self.parallel_lanes:
            with ThreadPoolExecutor(max_workers=2, thread_name_prefix='monday-lane') as pool:
                f_api = pool.submit(self._run_lane, api_keys, manifest, plan_bindings)
                f_gpu = pool.submit(self._run_lane, gpu_keys, manifest, plan_bindings)
                errors = []
                try:
                    for fut in as_completed((f_api, f_gpu)):
                        try:
                            fut.result()
                        except BaseException as exc:
                            self._stop_event.set()
                            errors.append(exc)
                except BaseException:
                    # Signal the workers before ThreadPoolExecutor waits for them on exit.
                    self._stop_event.set()
                    raise
                if errors:
                    raise errors[0]
        else:
            self._run_lane(api_keys, manifest, plan_bindings)
            self._run_lane(gpu_keys, manifest, plan_bindings)

        if self.stop_file is not None and self.stop_file.exists():
            state = self._mark_queue_status('stopped', halt_reason='STOP file detected')
            completed = sum(c['state'] == 'completed' for c in state['cells'].values())
            return {
                'status': 'stopped',
                'campaign_sha256': manifest['campaign_sha256'],
                'completed_cells': completed,
                'total_cells': 240,
                'max_concurrent_gpu': self.max_concurrent_gpu,
                'concurrent_api_and_gpu_observed': self.concurrent_api_and_gpu_observed,
                'unique_judge_namespaces': len(self.judge_namespaces),
                'preflight': preflight,
            }

        # Completion gate: ALL 240 cells must be verified completed and ledgers clean before DONE.
        self.coordinator.verify()
        with file_lease(self.queue_lock):
            state = read_json(self.queue_path)
            sealed_cells = {}
            for key in manifest['schedule']['cell_keys']:
                entry = state['cells'][key]
                if entry['state'] != 'completed':
                    state['status'] = 'incomplete'
                    write_json(self.queue_path, state)
                    raise MondayIntegrityError(f'Campaign incomplete: cell {key} is in state {entry["state"]!r}')
                record = self._validate_completed_cell(key, entry, manifest, plan_bindings)
                sealed_cells[key] = {
                    'arm': entry['arm'],
                    'task_id': entry['task_id'],
                    'seed': entry['seed'],
                    'result_path': entry['result_path'],
                    'result_sha256': entry['result_sha256'],
                    'submission_sha256': record.get('submission_sha256'),
                    'accepted_stage': record.get('accepted_stage'),
                }
            state['status'] = 'completed'
            state['halt_reason'] = None
            state['completed_utc'] = utc_now()
            state['updated_utc'] = state['completed_utc']
            write_json(self.queue_path, state)

        seal_path = decisions_seal_file(self.cohort)
        seal_core = {
            'schema': SEAL_SCHEMA,
            'campaign_sha256': manifest['campaign_sha256'],
            'cohort_sha256': self.cohort.binding_sha256,
            'total_cells': 240,
            'cells': sealed_cells,
        }
        seal_payload = seal_core | {'seal_sha256': digest(seal_core), 'decisions_sealed_utc': utc_now()}
        write_json(seal_path, seal_payload)

        return {
            'status': 'completed',
            'campaign_sha256': manifest['campaign_sha256'],
            'completed_cells': 240,
            'total_cells': 240,
            'max_concurrent_gpu': self.max_concurrent_gpu,
            'concurrent_api_and_gpu_observed': self.concurrent_api_and_gpu_observed,
            'unique_judge_namespaces': len(self.judge_namespaces),
            'decisions_sealed_path': str(seal_path),
            'decisions_sealed_sha256': seal_payload['seal_sha256'],
            'preflight': preflight,
        }
