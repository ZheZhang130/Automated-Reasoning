"""FG3 benchmark preflight: every check that would make a batch invalid, run before (and between) batches.

    E:\\CSC2108Local\\.venv\\Scripts\\python.exe -m fg.ops.preflight_fg3 --specs SPECS.json [SPECS2.json ...]
        --freeze-manifest FREEZE.json --task-manifest TASKS.json [--repo PINNED_RUNNER] [--budget-marker PATH]
        [--json OUT.json] [--dev]

Read-only: nothing is started, unloaded, authored or sent. Ollama is queried with GET /api/version and /api/tags only,
the process serving 127.0.0.1:11435 with ``Get-NetTCPConnection``/``Get-Process`` (its executable is hashed), Docker
with ``info``/``image inspect``. Exit code 0 = ready, 1 = problems, 2 = usage error.

A freeze manifest (``fg.freeze_fg3``) is REQUIRED unless ``--dev`` (pilot/dev use only; then missing bindings are
warnings). Checks (``problems`` block a launch, ``warnings`` are reported):
 1. project Ollama ``127.0.0.1:11435`` answers version 0.40.19 and is served by the vendored binary
    ``E:\\CSC2108Local\\vendor\\ollama-0.40.19\\ollama.exe`` whose sha256 equals the frozen ``ollama_binary_sha256``;
    a serving process that cannot be determined is a problem. Required for BOTH lanes: B's runtime also runs the
    frozen ``local_agent.cli.verify`` against the project Ollama before the agent starts;
 2. qwen3.5:9b digest equals the pinned and the frozen ``model_digest``, Q4_K_M; no foreign model loaded on the
    user's app endpoint 11434 (warning);
 3. Docker daemon up; judge and sandbox images present with the frozen image IDs;
 4. pinned runner checkout clean in execution paths, HEAD == the frozen commit;
 5. freeze manifest: every required binding present; every listed file hash (code, prompts) matches the runner
    checkout; every arm in the specs is frozen; the task manifest file, every plan-v1 artifact and every given specs
    file hash to the frozen values (specs are matched by content, so a queued copy is accepted);
 6. tasks: each task is built (bundle + judge public/hidden) and its bundle/judge hashes match the study
    ``tasks-manifest.json`` and the benchmark task manifest; plan-v1 artifacts exist and bind to the statement;
 7. ledger: ``CSC2108_LEDGER_PROFILE`` equals every spec's ``ledger_profile``; the ledger exists; remaining requests and
    conservative USD cover the planned reservation for ALL outstanding work: the given specs plus every specs file
    still queued in ``<study>/queue-gpu`` and ``<study>/queue-api`` (both lanes share the ledger), counting runs with
    no result and runs whose result is a retryable infra error or a ledger refusal; a BUDGET_APPROVED marker exists
    for paid arms;
 8. disk space; no stale ``GPU_BATCH_ACTIVE`` marker (its pid is dead) and no live one held by another batch.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

os.environ.setdefault('PYTHONUTF8', '1')

VENDORED_OLLAMA = Path(r'E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe')
ENDPOINT = 'http://127.0.0.1:11435'
APP_ENDPOINT = 'http://127.0.0.1:11434'
EXPECTED_OLLAMA = '0.40.19'
EXPECTED_DIGEST = '56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90'
JUDGE_IMAGE = 'csc2108-judge:0.2.1'
MIN_FREE_GB, WARN_FREE_GB = 20, 50
EXEC_PATHS = ['fg', 'guided_agent', 'enhanced_de', 'local_eval_v2', 'local_baseline', 'local_agent', 'judge',
              'planning_frontier']
PAID_ARMS_FREE = {'A', 'C'}  # C's plan is authored before the run (counted in the plan budget, not per attempt)


def _get(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def _run(args, timeout=30, cwd=None):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return -1, '', f'{type(error).__name__}: {error}'


def listening_exe(port=11435):
    """Executable path of the process listening on 127.0.0.1:<port> (Get-NetTCPConnection -> OwningProcess -> Path),
    or None when it cannot be determined."""
    script = (f'$c = Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction Stop | Select-Object -First 1; '
              '(Get-Process -Id $c.OwningProcess -ErrorAction Stop).Path')
    code, out, _ = _run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], timeout=60)
    out = (out or '').strip().splitlines()
    return out[-1].strip() if code == 0 and out and out[-1].strip() else None


def pid_alive(pid):
    code, out, _ = _run(['tasklist', '/FI', f'PID eq {int(pid)}', '/NH'])
    return code == 0 and str(int(pid)) in out


class Probes:
    """Every external observation, injectable for tests."""
    def ollama_version(self):
        return _get(ENDPOINT + '/api/version').get('version')

    def ollama_tags(self):
        return _get(ENDPOINT + '/api/tags').get('models', [])

    def app_models(self):
        try:
            return [m.get('name') for m in _get(APP_ENDPOINT + '/api/ps', timeout=5).get('models', [])]
        except Exception:
            return []

    def server_exe(self):
        return listening_exe(11435)

    def file_sha256(self, path):
        return sha256_file(path)

    def docker_up(self):
        code, out, err = _run(['docker', 'info', '--format', '{{.ServerVersion}}'], timeout=60)
        return out if code == 0 else None

    def image_id(self, image):
        code, out, _ = _run(['docker', 'image', 'inspect', image, '--format', '{{.Id}}'])
        return out if code == 0 else None

    def git(self, repo, *args):
        return _run(['git', '-C', str(repo), *args])[1]

    def free_gb(self, path):
        return shutil.disk_usage(path).free / 2 ** 30

    def pid_alive(self, pid):
        return pid_alive(pid)


def sha256_file(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


REQUIRED_FREEZE_KEYS = ('commit', 'arms', 'files', 'task_manifest_sha256', 'specs', 'ollama_binary_sha256',
                        'model_digest', 'images')


def _norm(path):
    return os.path.normcase(os.path.normpath(str(path)))


def check(specs, *, repo, study, freeze=None, task_manifest=None, budget_marker=None, probes=None,
          ledger_profile_env=None, ledger_path=None, planned=None, dev=False, specs_paths=None):
    probes = probes or Probes()
    problems, warnings, info = [], [], {}
    lanes = {(s.get('bench') or {}).get('lane', 'gpu') for s in specs}
    arms = sorted({s['arm'] for s in specs})
    info['arms'], info['lanes'], info['n_specs'], info['mode'] = arms, sorted(lanes), len(specs), \
        ('dev' if dev else 'strict')
    fm = json.loads(Path(freeze).read_text(encoding='utf-8')) if freeze else None
    if fm is None:
        (warnings if dev else problems).append(
            'no freeze manifest given: a strict launch requires --freeze-manifest (use --dev for pilot/dev runs only)')
    fm = fm or {}
    missing_keys = [k for k in REQUIRED_FREEZE_KEYS if not fm.get(k)] + (['plans'] if 'plans' not in fm else [])
    if freeze and missing_keys:
        (warnings if dev else problems).append(f'freeze manifest lacks required bindings: {missing_keys}')

    # 1-2 Ollama (both lanes: B's runtime calls local_agent.cli.verify against the project Ollama too)
    try:
        version = probes.ollama_version()
        info['ollama_version'] = version
        if version != EXPECTED_OLLAMA:
            problems.append(f'Ollama at {ENDPOINT} reports {version!r}, pinned {EXPECTED_OLLAMA}')
        exe = probes.server_exe()
        info['ollama_exe'] = exe
        if not exe:
            problems.append('cannot determine the executable serving 127.0.0.1:11435 '
                            '(Get-NetTCPConnection -> OwningProcess -> Path): binary identity unverified')
        else:
            if Path(exe).resolve() != VENDORED_OLLAMA.resolve():
                problems.append(f'port 11435 is served by {exe!r}, not the vendored {VENDORED_OLLAMA}')
            try:
                exe_sha = probes.file_sha256(exe)
            except Exception as error:
                exe_sha = None
                problems.append(f'cannot hash the serving executable {exe}: {type(error).__name__}: {error}')
            info['ollama_binary_sha256'] = exe_sha
            if exe_sha and fm.get('ollama_binary_sha256') and exe_sha != fm['ollama_binary_sha256']:
                problems.append(f'serving Ollama binary sha256 {exe_sha[:12]}... != frozen '
                                f"{fm['ollama_binary_sha256'][:12]}...")
        model = next((m for m in probes.ollama_tags() if m.get('name') == 'qwen3.5:9b'), None)
        info['model_digest'] = (model or {}).get('digest')
        if not model or model.get('digest') != EXPECTED_DIGEST \
                or (model.get('details') or {}).get('quantization_level') != 'Q4_K_M':
            problems.append('qwen3.5:9b missing or not the pinned digest/quantization')
        elif fm.get('model_digest') and model.get('digest') != fm['model_digest']:
            problems.append('qwen3.5:9b digest differs from the frozen model_digest')
    except Exception as error:
        problems.append(f'project Ollama not reachable at {ENDPOINT} (required for both lanes): '
                        f'{type(error).__name__}: {error}')
    if 'gpu' in lanes:
        foreign = probes.app_models()
        if foreign:
            warnings.append(f'the user app endpoint 11434 has models loaded {foreign}: GPU runs will wait (bounded)')

    # 3 Docker
    if not probes.docker_up():
        problems.append('Docker daemon not reachable')
    else:
        frozen_images = fm.get('images') or {}
        for image in dict.fromkeys((JUDGE_IMAGE, 'python:3.11-slim-bookworm', *frozen_images)):
            iid = probes.image_id(image)
            info.setdefault('images', {})[image] = iid
            if not iid:
                problems.append(f'docker image {image} missing')
            elif image in frozen_images and iid != frozen_images[image]:
                problems.append(f'docker image {image} ID {iid[:19]} != frozen {str(frozen_images[image])[:19]}')

    # 4 pinned runner
    head = probes.git(repo, 'rev-parse', 'HEAD')
    dirty = probes.git(repo, 'status', '--porcelain', '--', *EXEC_PATHS)
    info['runner'] = {'repo': str(repo), 'commit': head, 'dirty': bool(dirty)}
    if dirty:
        problems.append(f'pinned runner {repo} has uncommitted execution-path changes')

    # 5 freeze manifest
    if freeze:
        info['freeze'] = {'path': str(freeze), 'sha256': sha256_file(freeze), 'commit': fm.get('commit')}
        if fm.get('commit') and fm['commit'] != head:
            problems.append(f"runner HEAD {str(head)[:12]} != frozen commit {fm['commit'][:12]}")
        for rel, digest in (fm.get('files') or {}).items():
            path = Path(repo) / rel
            if not path.is_file() or sha256_file(path) != digest:
                problems.append(f'frozen file changed or missing: {rel}')
        for rel, digest in (fm.get('prompts') or {}).items():
            path = Path(repo) / rel if not Path(rel).is_absolute() else Path(rel)
            if not path.is_file() or sha256_file(path) != digest:
                problems.append(f'frozen prompt/config changed or missing: {rel}')
        frozen_arms = set(fm.get('arms') or [])
        if frozen_arms and not set(arms) <= frozen_arms:
            problems.append(f'arms not in the freeze manifest: {sorted(set(arms) - frozen_arms)}')
        if fm.get('task_manifest_sha256'):
            if not task_manifest:
                problems.append('freeze binds task_manifest_sha256 but no --task-manifest was given')
            elif sha256_file(task_manifest) != fm['task_manifest_sha256']:
                problems.append(f'task manifest {task_manifest} differs from the frozen task_manifest_sha256')
        frozen_plans = {_norm(p): d for p, d in (fm.get('plans') or {}).items()}
        for plan, digest in (fm.get('plans') or {}).items():
            if not Path(plan).is_file() or sha256_file(plan) != digest:
                problems.append(f'frozen plan changed or missing: {plan}')
        if 'plans' in fm:
            unbound = sorted({s['plan'] for s in specs if s.get('plan') and _norm(s['plan']) not in frozen_plans})
            if unbound:
                problems.append(f'plan artifacts not bound by the freeze manifest: {unbound[:3]}'
                                + (f' (+{len(unbound) - 3})' if len(unbound) > 3 else ''))
        if fm.get('specs'):
            frozen_specs = set(fm['specs'].values())
            if not specs_paths:
                problems.append('specs file paths not given: cannot verify them against the frozen specs hashes')
            for path in specs_paths or []:
                if sha256_file(path) not in frozen_specs:
                    problems.append(f'specs file {path} is not one of the frozen specs files (sha256 mismatch)')

    # 6 tasks + plans
    problems += task_problems(specs, study, task_manifest)

    # 7 ledger + budget
    paid = [s for s in specs if s['arm'] not in PAID_ARMS_FREE]
    profiles = {s.get('ledger_profile') for s in specs}
    env_profile = ledger_profile_env if ledger_profile_env is not None else os.environ.get('CSC2108_LEDGER_PROFILE')
    info['ledger_profile'] = env_profile
    if len(profiles) != 1 or env_profile not in profiles:
        problems.append(f'CSC2108_LEDGER_PROFILE={env_profile!r} but specs require {sorted(map(str, profiles))}')
    if paid:
        try:
            room = ledger_room(env_profile, ledger_path)
            info['ledger'] = room
            if planned is not None:
                need = planned
            else:
                scope, queued = reservation_scope(specs, study)
                need = bench_budget(scope) | {'queued_specs_files': queued}
            info['planned'] = need
            if room['requests_left'] < need['requests'] or room['usd_left'] < need['usd_conservative']:
                problems.append(f"ledger headroom {room['requests_left']} req / ${room['usd_left']:.2f} < planned "
                                f"reservation {need['requests']} req / ${need['usd_conservative']:.2f}")
        except Exception as error:
            problems.append(f'ledger not usable for profile {env_profile!r}: {type(error).__name__}: {error}')
        marker = Path(budget_marker) if budget_marker else Path(study) / 'ops-logs' / 'BUDGET_APPROVED'
        info['budget_marker'] = str(marker)
        if not marker.is_file():
            problems.append(f'paid arms {sorted({s["arm"] for s in paid})} but no approval marker {marker}')

    # 8 disk + markers
    free = probes.free_gb(study)
    info['free_gb'] = round(free, 1)
    if free < MIN_FREE_GB:
        problems.append(f'only {free:.1f} GB free on the study drive')
    elif free < WARN_FREE_GB:
        warnings.append(f'{free:.1f} GB free on the study drive')
    marker = Path(study) / 'ops-logs' / 'GPU_BATCH_ACTIVE'
    if marker.exists():
        text = marker.read_text(encoding='utf-8-sig', errors='replace')
        m = re.search(r'pid=(\d+)', text)
        if m and probes.pid_alive(int(m.group(1))):
            (problems if 'gpu' in lanes else warnings).append(f'a GPU batch is running ({text.strip()})')
        else:
            problems.append(f'stale GPU_BATCH_ACTIVE marker ({text.strip()}): its process is gone; inspect, then delete')
    return {'ready': not problems, 'problems': problems, 'warnings': warnings, 'info': info}


def task_problems(specs, study, task_manifest=None):
    problems = []
    study = Path(study)
    record_path = study / 'tasks-manifest.json'
    built = json.loads(record_path.read_text(encoding='utf-8')).get('tasks', {}) if record_path.exists() else {}
    pinned = {}
    if task_manifest:
        data = json.loads(Path(task_manifest).read_text(encoding='utf-8'))
        tasks = data.get('tasks', data)
        pinned = tasks if isinstance(tasks, dict) else {t['task_id']: t for t in tasks if isinstance(t, dict)}
    for task_id in sorted({s['task_id'] for s in specs}):
        entry = built.get(task_id)
        if not entry:
            problems.append(f'{task_id}: not in {record_path}')
            continue
        for sub in (study / 'bundles' / task_id, study / 'judge' / 'tasks' / task_id, study / 'judge' / 'hidden' / task_id):
            if not sub.is_dir():
                problems.append(f'{task_id}: missing {sub}')
        for name, digest in (entry.get('bundle_sha256') or {}).items():
            path = study / 'bundles' / task_id / name
            if not path.is_file() or sha256_file(path) != digest:
                problems.append(f'{task_id}: bundle file {name} changed since the task was built')
        pin = pinned.get(task_id)
        if task_manifest and pin is None:
            problems.append(f'{task_id}: not in the benchmark task manifest')
        elif pin:
            for key in ('public_sha256', 'hidden_sha256'):
                if pin.get(key) and pin.get(key) != entry.get(key):
                    problems.append(f'{task_id}: {key} differs from the benchmark task manifest')
            # FG3 final audit: hash the live judge suites, not only the recorded digests
            try:
                from guided_agent.tasks import build_data_module
                bd = build_data_module()
                live = {'public_sha256': bd.sha256_dir(study / 'judge' / 'tasks' / task_id / 'tests' / 'public'),
                        'hidden_sha256': bd.sha256_dir(study / 'judge' / 'hidden' / task_id)}
                for key, digest in live.items():
                    want = pin.get(key) or entry.get(key)
                    if want and digest != want:
                        problems.append(f'{task_id}: live {key} {digest[:12]} != pinned {want[:12]}')
            except Exception as error:  # noqa: BLE001 - a failed hash is a problem, not a warning
                problems.append(f'{task_id}: could not hash live judge suites: {type(error).__name__}: {error}')
    if task_manifest and pinned:
        # FG3 final audit: every (arm, seed) in this specs file must cover exactly the manifest's tasks
        cover = {}
        for s in specs:
            cover.setdefault((s['arm'], int(s['seed'])), []).append(s['task_id'])
        want = set(pinned)
        for (arm, seed), ids in sorted(cover.items()):
            if len(ids) != len(set(ids)):
                problems.append(f'schedule: duplicate tasks for {arm} seed {seed}')
            if set(ids) != want:
                problems.append(f'schedule: {arm} seed {seed} covers {len(set(ids))} tasks, manifest has {len(want)}'
                                f' (missing {len(want - set(ids))}, extra {len(set(ids) - want)})')
    plans = {s['plan'] for s in specs if s.get('plan')}
    for plan in sorted(plans):
        if not Path(plan).is_file():
            problems.append(f'plan artifact missing: {plan}')
    if plans:
        problems += plan_binding_problems([s for s in specs if s.get('plan')], study)
    return problems


def plan_binding_problems(specs, study):
    problems = []
    try:
        from guided_agent import guidance
        from guided_agent.tasks import load_statement
    except Exception as error:  # pragma: no cover
        return [f'cannot import guided_agent for plan binding checks: {error}']
    seen = set()
    for s in specs:
        if s['plan'] in seen or not Path(s['plan']).is_file():
            continue
        seen.add(s['plan'])
        try:
            _, raw = guidance.load_for_run(s['plan'], load_statement(Path(study), s['task_id']))
            if raw.get('kind') != 'plan' or raw.get('task_id') != s['task_id'] or raw.get('prompt_id') != 'plan-v1':
                problems.append(f"{s['plan']}: not a plan-v1 artifact for {s['task_id']}")
        except Exception as error:
            problems.append(f"{s['plan']}: does not bind to the statement ({type(error).__name__}: {error})")
    return problems


def ledger_room(profile, ledger_path=None):
    """Remaining requests / conservative USD in a profile's canonical ledger (read-only, under the ledger lock)."""
    if profile is None:
        raise ValueError('no ledger profile')
    import importlib
    from fg import ledger_fg
    old = os.environ.get('CSC2108_LEDGER_PROFILE')
    os.environ['CSC2108_LEDGER_PROFILE'] = profile
    try:
        mod = importlib.reload(ledger_fg)
        path = Path(ledger_path) if ledger_path else mod.CANONICAL_LEDGER
        s = mod.ledger_summary(path)
        return {'path': str(path), 'requests_used': s['requests'], 'usd_used_conservative': s['conservative_usd'],
                'requests_left': min(s['max_requests'], mod.HARD_MAX_REQUESTS) - s['requests'],
                'usd_left': round(min(s['max_usd'], mod.HARD_MAX_USD) - s['conservative_usd'], 4),
                'states': s['states']}
    finally:  # never leak the profile into the caller's process (tests, other checks)
        if old is None:
            os.environ.pop('CSC2108_LEDGER_PROFILE', None)
        else:
            os.environ['CSC2108_LEDGER_PROFILE'] = old
        importlib.reload(ledger_fg)


def reservation_scope(specs, study):
    """The given specs plus every specs file still queued in either lane (they share one ledger), de-duplicated by
    run id. Returns (specs, [queued file names])."""
    scope = {s['run_id']: s for s in specs}
    queued = []
    for lane in ('gpu', 'api'):
        qdir = Path(study) / f'queue-{lane}'
        for path in sorted(qdir.glob('*.json')) if qdir.is_dir() else []:
            try:
                extra = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(extra, list):
                queued.append(f'queue-{lane}/{path.name}')
                for s in extra:
                    if isinstance(s, dict) and s.get('run_id') and s.get('output'):
                        scope.setdefault(s['run_id'], s)
    return list(scope.values()), queued


def bench_budget(specs):
    from fg import bench_estimates
    return bench_estimates.reservation_for_specs(specs)


def main(argv=None):
    p = argparse.ArgumentParser(prog='fg.ops.preflight_fg3')
    p.add_argument('--specs', nargs='+', required=True)
    p.add_argument('--repo', default=str(Path(__file__).resolve().parents[2]))
    p.add_argument('--study')
    p.add_argument('--freeze-manifest')
    p.add_argument('--task-manifest')
    p.add_argument('--budget-marker')
    p.add_argument('--json')
    p.add_argument('--dev', action='store_true',
                   help='pilot/dev only: a missing freeze manifest or binding is a warning, not a problem')
    args = p.parse_args(argv)
    specs = []
    for path in args.specs:
        specs += json.loads(Path(path).read_text(encoding='utf-8'))
    study = Path(args.study or specs[0]['study'])
    report = check(specs, repo=Path(args.repo), study=study, freeze=args.freeze_manifest,
                   task_manifest=args.task_manifest, budget_marker=args.budget_marker, dev=args.dev,
                   specs_paths=args.specs)
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.json:
        Path(args.json).write_text(text, encoding='utf-8')
    print(text)
    return 0 if report['ready'] else 1


if __name__ == '__main__':
    sys.exit(main())
