"""FG3 unified benchmark launcher: one pinned runner path (``fg.runner_fg``) for A, B, C, F, G and controls.

    python -m fg.bench build CONFIG.json [--out-dir DIR]        # config -> <batch>.specs.json per lane/chunk
    python -m fg.bench run SPECS.json [--stop FILE]             # sequential, resumable, provenance-bound
    python -m fg.bench evaluate BATCH_DIR                       # hidden scoring after the batch (never mid-run)
    python -m fg.bench status SPECS.json                        # done / infra / quarantined / remaining
    python -m fg.bench pilot-specs --arm A|B|C --cohort COHORT.json --out OUT.json [--batch NAME] ...

Design (see ``fg/docs/fg3/04_BENCHMARK_PROTOCOL.md``):

* Arms come from the config (``arms: {label: {arm, lane, plan, extra, ...}}``), so the final F/G arm names and their
  per-task artifacts plug in at freeze time without code changes. Every arm must exist in the pinned
  ``runner_fg.ARMS``; specs are plain ``runner_fg`` specs.
* Run id ``{batch}-{short}-{label}-s{seed}``; output ``<study>/runs/<batch>/<run_id>``; identical judge-public during
  the run and the same ``runner_fg.evaluate`` hidden scoring for every arm.
* Order: seed-major; inside each (task, seed) block the GPU arms follow a Williams-balanced row (as official final-main).
  B runs in its own API lane batch (no GPU lock; separate judge container name) or in the GPU queue.
* Resume: a finished run (``result.json`` with the identical spec) is skipped; a directory without ``result.json``
  is moved to ``<batch>/_quarantine/`` and rerun; an ``infra_error`` record (setup error, outer timeout, judge
  infrastructure error, B provider fault) is quarantined and rerun at most ``max_infra_reruns`` times, always
  before any hidden scoring of that batch (outcome-blind). B replays already-paid turns from its cache.
* Ledger refusal / budget exhaustion is a distinct status (``ledger_refused``, written to result.json as
  ``bench_status``): the batch stops at once; on resume after an approved raise the run is quarantined and rerun.
* Exit codes of ``run``: 0 only when every scheduled run finished ``done``; 3 deferred, 4 provenance refused,
  6 Ollama unhealthy, 7 STOP file, 8 incomplete (a run missing or still infra after the rerun cap), 9 ledger refusal.
  ``evaluate`` exits 10 when a run lacks a hidden verdict or a verdict is a judge infrastructure error.
* Provenance: ``<batch>/bench-provenance.json`` binds commit, dirty state, fg/guided_agent file hashes, the freeze
  manifest (prompt/config hashes), the specs sha256, the ledger profile and Ollama version/model digest; a resumed
  batch with different bindings is refused.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

os.environ.setdefault('PYTHONUTF8', '1')

REPO = Path(__file__).resolve().parents[1]
CONFIG_SCHEMA = 'fg3-bench-config-v1'
PROV_SCHEMA = 'fg3-bench-provenance-v1'
SEEDS = (2108, 2109, 2110)
EXPECTED_OLLAMA = '0.40.19'
EXPECTED_DIGEST = '56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90'
OFFICIAL_OUTER_TIMEOUT = 1000
# Williams 10-row design for 5 treatments (as official final-main); rows index into the GPU-lane labels.
WILLIAMS5 = [[0, 1, 4, 2, 3], [1, 2, 0, 3, 4], [2, 3, 1, 4, 0], [3, 4, 2, 0, 1], [4, 0, 3, 1, 2],
             [3, 2, 4, 1, 0], [4, 3, 0, 2, 1], [0, 4, 1, 3, 2], [1, 0, 2, 4, 3], [2, 1, 3, 0, 4]]


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, path)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def canonical_sha(obj):
    return sha256_bytes(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8'))


def short(task_id):
    return task_id.replace('lcb-atcoder-', '')


def utc_now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


# ----------------------------------------------------------------------------------------------- task manifests
def load_tasks(path):
    """Accepts a cohort/manifest JSON: {'tasks': [{'task_id': ...}, ...]} | {'tasks': {id: {...}}} | [ids]."""
    data = read_json(path)
    tasks = data.get('tasks') if isinstance(data, dict) else data
    if isinstance(tasks, dict):
        ids = list(tasks)
    else:
        ids = [t['task_id'] if isinstance(t, dict) else t for t in tasks or []]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError(f'{path}: empty or duplicated task list')
    return ids


def ordered_labels(labels, task_index, seed_index):
    """Williams-balanced order of up to 5 labels for one (task, seed) block; other sizes rotate (Latin square)."""
    n = len(labels)
    if n == 5:
        row = WILLIAMS5[(task_index * len(SEEDS) + seed_index) % len(WILLIAMS5)]
        return [labels[i] for i in row]
    k = (task_index + seed_index) % max(n, 1)
    return labels[k:] + labels[:k]


def _subst(value, ctx):
    if isinstance(value, str):
        return value.format(**ctx)
    if isinstance(value, list):
        return [_subst(v, ctx) for v in value]
    if isinstance(value, dict):
        return {k: _subst(v, ctx) for k, v in value.items()}
    return value


def make_spec(*, label, acfg, task_id, seed, batch, study, cohort, plan_dir, ledger_profile, state_prefix,
              config_sha=None, order_index=None, role='primary'):
    study = Path(study)
    run_id = f'{batch}-{short(task_id)}-{label}-s{seed}'
    ctx = {'task': task_id, 'short': short(task_id), 'seed': seed, 'study': str(study), 'batch': batch,
           'plan_dir': str(plan_dir) if plan_dir else ''}
    spec = {'run_id': run_id, 'task_id': task_id, 'arm': acfg.get('arm', label), 'seed': seed,
            'state_id': f'{state_prefix}:{short(task_id)}@{seed}', 'batch': batch, 'study': str(study),
            'cohort': cohort, 'agent': 'frozen-v6', 'ledger_profile': ledger_profile,
            'output': str(study / 'runs' / batch / run_id),
            'bench': {'label': label, 'role': acfg.get('role', role), 'lane': acfg.get('lane', 'gpu'),
                      'config_sha256': config_sha, 'order_index': order_index}}
    if acfg.get('plan'):
        if not plan_dir:
            raise ValueError(f'arm {label} needs plan_dir')
        spec['plan'] = str(Path(plan_dir) / f'{task_id}.plan-v1.api.json')
    if acfg.get('coder'):
        spec['coder'] = _subst(acfg['coder'], ctx)
    if acfg.get('outer_timeout_extra'):
        spec['bench']['outer_timeout_extra'] = int(acfg['outer_timeout_extra'])
    for key, value in (acfg.get('extra') or {}).items():
        spec[key] = _subst(value, ctx)
    if spec['arm'] in ('A', 'B') and spec.get('plan'):
        raise ValueError(f'arm {label} ({spec["arm"]}) must not carry a plan')
    return spec


def build(config, *, config_sha=None):
    """Config -> {batch_name: [specs]}: GPU lane chunked per seed (balanced order), API lane one batch per seed."""
    if config.get('schema') != CONFIG_SCHEMA:
        raise ValueError(f'config schema must be {CONFIG_SCHEMA}')
    tasks = load_tasks(config['task_manifest'])
    seeds = config.get('seeds') or list(SEEDS)
    study, prefix = Path(config['study']), config['batch_prefix']
    arms = config['arms']
    include = config.get('include') or list(arms)
    unknown = [a for a in include if a not in arms]
    if unknown:
        raise ValueError(f'include lists unknown arm labels {unknown}')
    gpu = [a for a in include if arms[a].get('lane', 'gpu') == 'gpu']
    api = [a for a in include if arms[a].get('lane', 'gpu') == 'api']
    batches = {}
    common = dict(study=study, cohort=config['cohort'], plan_dir=config.get('plan_dir'),
                  ledger_profile=config['ledger_profile'], state_prefix=config.get('state_prefix', 'bench'),
                  config_sha=config_sha)
    for si, seed in enumerate(seeds):
        if gpu:
            name = f'{prefix}-gpu-s{seed}'
            specs = []
            for ti, task in enumerate(tasks):
                for oi, label in enumerate(ordered_labels(gpu, ti, si)):
                    specs.append(make_spec(label=label, acfg=arms[label], task_id=task, seed=seed, batch=name,
                                           order_index=oi, **common))
            batches[name] = specs
        if api:
            name = f'{prefix}-api-s{seed}'
            batches[name] = [make_spec(label=label, acfg=arms[label], task_id=task, seed=seed, batch=name,
                                       order_index=0, **common) for task in tasks for label in api]
    validate_specs([s for b in batches.values() for s in b])
    return batches


def validate_specs(specs, *, check_arms=True):
    problems = []
    ids = [s['run_id'] for s in specs]
    if len(set(ids)) != len(ids):
        problems.append('duplicate run ids')
    if check_arms:
        from .runner_fg import ARMS
        problems += [f"{s['run_id']}: arm {s['arm']!r} not in the pinned runner" for s in specs if s['arm'] not in ARMS]
    for s in specs:
        out = Path(s['output'])
        if out.parent.name != s['batch'] or out.name != s['run_id']:
            problems.append(f"{s['run_id']}: output must be <study>/runs/<batch>/<run_id>")
        if s.get('plan') and not Path(s['plan']).is_file():
            problems.append(f"{s['run_id']}: plan artifact missing ({s['plan']})")
        if s['arm'] == 'B' and (s.get('coder') or {}).get('provider') != 'api' and not s.get('test_device'):
            problems.append(f"{s['run_id']}: B needs coder.provider == 'api'")
    if problems:
        raise ValueError('; '.join(problems[:10]) + (f' (+{len(problems) - 10} more)' if len(problems) > 10 else ''))
    return True


# ----------------------------------------------------------------------------------------------- provenance
def git_state(repo=REPO):
    def git(*args):
        return subprocess.run(['git', *args], cwd=repo, capture_output=True, text=True).stdout.strip()
    paths = ['fg', 'guided_agent', 'enhanced_de', 'local_eval_v2', 'local_baseline', 'local_agent', 'judge',
             'planning_frontier']
    dirty = git('status', '--porcelain', '--', *paths)
    files = {}
    for sub in ('fg', 'guided_agent'):
        for p in sorted((repo / sub).glob('*.py')):
            files[f'{sub}/{p.name}'] = sha256_file(p)
    return {'commit': git('rev-parse', 'HEAD'), 'dirty': bool(dirty), 'dirty_paths': dirty.splitlines()[:20],
            'code_sha256': canonical_sha(files)}


def ollama_identity(endpoint='http://127.0.0.1:11435', timeout=10):
    """Version + qwen3.5:9b digest of the project Ollama (read-only GETs)."""
    out = {}
    try:
        with urllib.request.urlopen(endpoint + '/api/version', timeout=timeout) as r:
            out['version'] = json.load(r).get('version')
        with urllib.request.urlopen(endpoint + '/api/tags', timeout=timeout) as r:
            model = next((m for m in json.load(r).get('models', []) if m.get('name') == 'qwen3.5:9b'), None)
        out['model_digest'] = (model or {}).get('digest')
        out['quantization'] = ((model or {}).get('details') or {}).get('quantization_level')
    except Exception as error:
        out['error'] = f'{type(error).__name__}: {error}'
    return out


def provenance(specs_path, specs, *, freeze_manifest=None, ollama=None, repo=REPO):
    from . import ledger_fg
    lanes = sorted({(s.get('bench') or {}).get('lane', 'gpu') for s in specs})
    record = {'schema': PROV_SCHEMA, 'specs_path': str(specs_path), 'specs_sha256': canonical_sha(specs),
              'git': git_state(repo), 'ledger_profile': ledger_fg.PROFILE, 'lanes': lanes,
              'arms': sorted({s['arm'] for s in specs}), 'n_specs': len(specs)}
    if freeze_manifest:
        record['freeze_manifest'] = str(freeze_manifest)
        record['freeze_manifest_sha256'] = sha256_file(freeze_manifest)
    if 'gpu' in lanes:
        record['ollama'] = ollama if ollama is not None else ollama_identity()
    return record


BINDING_KEYS = ('specs_sha256', 'ledger_profile', 'freeze_manifest_sha256')


def binding(record):
    git = record.get('git') or {}
    ol = record.get('ollama') or {}
    return {k: record.get(k) for k in BINDING_KEYS} | {
        'commit': git.get('commit'), 'code_sha256': git.get('code_sha256'),
        'ollama_version': ol.get('version'), 'model_digest': ol.get('model_digest')}


def bind_provenance(batch_dir, record, *, allow_dirty=False):
    """First start writes bench-provenance.json; a resume must match it exactly. Returns problems."""
    problems = []
    git = record['git']
    if git['dirty'] and not allow_dirty:
        problems.append(f"runner checkout has uncommitted execution-path changes: {git['dirty_paths'][:3]}")
    ol = record.get('ollama')
    if ol is not None:
        if ol.get('version') != EXPECTED_OLLAMA:
            problems.append(f"Ollama version {ol.get('version')!r} != pinned {EXPECTED_OLLAMA} ({ol.get('error', '')})")
        if ol.get('model_digest') != EXPECTED_DIGEST:
            problems.append(f"qwen3.5:9b digest {ol.get('model_digest')!r} != pinned {EXPECTED_DIGEST[:12]}...")
    path = Path(batch_dir) / 'bench-provenance.json'
    if path.exists():
        stored = read_json(path)
        diff = [k for k, v in binding(stored).items() if binding(record).get(k) != v]
        if diff:
            problems.append(f'{path} was bound with another configuration ({", ".join(diff)}): start a new batch')
    if problems:
        return problems
    if not path.exists():
        write_json(path, record | {'bound_utc': utc_now()})
    sessions = Path(batch_dir) / 'bench-sessions.jsonl'
    with sessions.open('a', encoding='utf-8') as f:
        f.write(json.dumps({'utc': utc_now(), 'binding': binding(record), 'pid': os.getpid()}) + '\n')
    return []


# ----------------------------------------------------------------------------------------------- execution
def foreign_models(url='http://127.0.0.1:11434/api/ps'):
    """Models loaded by the user's own Ollama app endpoint (never unloaded by us)."""
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return [m.get('name') for m in json.load(response).get('models', [])]
    except Exception:
        return []


def wait_for_gpu(*, max_wait=1800, poll=30, probe=foreign_models, sleep=time.sleep, log=print):
    waited = 0
    while (loaded := probe()):
        if waited >= max_wait:
            return None
        if waited % 300 == 0:
            log(json.dumps({'waiting_for_foreign_models': loaded, 'waited_seconds': waited, 'utc': utc_now()}))
        sleep(poll)
        waited += poll
    return waited


LEDGER_ERROR_CATEGORIES = ('budget_exhausted', 'ledger_refusal')


def ledger_refusal(rec):
    """Reason string when the run met a ledger refusal / exhausted budget, else None (outcome-blind).

    Sources: B's last coder call failed with ``LedgerRefusal``; a G/G2/G3 or F2/F3 controller ended with
    ``error_category`` ``budget_exhausted`` / ``ledger_refusal``; an F3 spec authoring attempt was refused before
    sending. Such a run did not receive its treatment for a budget reason, so it is neither an ordinary abstention nor
    a plain infrastructure failure: ``classify`` returns ``'ledger_refused'``."""
    if rec.get('bench_status') == 'ledger_refused':
        return rec.get('ledger_refusal') or 'ledger_refused'
    calls = (rec.get('coder') or {}).get('calls') or []
    if calls and str(calls[-1].get('error') or '').startswith('LedgerRefusal'):
        return 'B coder: ' + str(calls[-1]['error'])[:200]
    for key in ('g', 'f2', 'f3'):
        block = rec.get(key) or {}
        if block.get('error_category') in LEDGER_ERROR_CATEGORIES:
            return f"{key}: {block['error_category']}"
    tel = (rec.get('f3') or {}).get('spec_telemetry') or {}
    for failure in tel.get('author_failures') or []:
        if str(failure.get('error') or '').startswith('LedgerRefusal'):
            return 'f3 spec authoring: ' + str(failure['error'])[:200]
    return None


def classify(rec):
    """'done' | 'infra' | 'ledger_refused' for a finished record (outcome-blind: only exit/setup/provider/ledger
    fields, no hidden data). A ledger refusal is checked first: B's refusal also sets ``provider_fault``."""
    if ledger_refusal(rec):
        return 'ledger_refused'
    if rec.get('setup_error') or rec.get('raw_exit_status') == 'OuterTimeout' or rec.get('provider_fault'):
        return 'infra'
    if rec.get('exit_status') == 'infra_error':
        return 'infra'
    if rec.get('cohort') == 'fg3-final-main-extension-v1':
        f = rec.get('f3') or {}
        g = rec.get('g') or {}
        errors = [f.get('error_message') if f.get('error_category') == 'api_error' else None,
                  g.get('error') if g.get('error_category') == 'transport_error' else None]
        if any(re.match(r'^(?:ApiRequestError: )?API (?:transport error:|HTTP (?:408|429|5\d\d):)', error or '')
               for error in errors):
            return 'infra'
    return 'done'


def mark_ledger_refused(out, rec):
    """Record the distinct status in the run's result.json (``bench_status``/``ledger_refusal``) and return it."""
    reason = ledger_refusal(rec)
    rec = dict(rec) | {'bench_status': 'ledger_refused', 'ledger_refusal': reason}
    if (Path(out) / 'result.json').is_file():
        write_json(Path(out) / 'result.json', rec)
    return rec


def quarantine(out, reason, now=None):
    out = Path(out)
    qdir = out.parent / '_quarantine'
    qdir.mkdir(exist_ok=True)
    target = qdir / f'{out.name}.{reason}-{now or int(time.time())}'
    out.rename(target)
    for side in (out.parent / (out.name + '.spec.json'), out.parent / (out.name + '.log')):
        if side.exists():
            side.rename(qdir / f'{side.name}.{reason}-{now or int(time.time())}')
    with (qdir / 'QUARANTINE_LOG.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps({'utc': utc_now(), 'run': out.name, 'reason': reason, 'moved_to': target.name}) + '\n')
    return target


def quarantined_count(out, *, exclude=('ledger-refused',)):
    """Quarantined attempts of one run that count toward the infra rerun cap (a run set aside after a ledger
    refusal is rerun after an approved raise and does not consume the cap)."""
    qdir = Path(out).parent / '_quarantine'
    if not qdir.is_dir():
        return 0
    prefix = Path(out).name + '.'
    return sum(1 for p in qdir.glob(Path(out).name + '.*') if p.is_dir()
               and not any(p.name[len(prefix):].startswith(reason + '-') for reason in exclude))


def ollama_health(endpoint='http://127.0.0.1:11435'):
    """None when the project Ollama answers the pinned version, else the problem (GET /api/version only)."""
    try:
        with urllib.request.urlopen(endpoint + '/api/version', timeout=15) as r:
            version = json.load(r).get('version')
    except Exception as error:
        return f'project Ollama unreachable: {type(error).__name__}: {error}'
    return None if version == EXPECTED_OLLAMA else f'project Ollama reports {version!r}, pinned {EXPECTED_OLLAMA}'


def run_specs(specs, *, stop_file=None, outer_timeout=OFFICIAL_OUTER_TIMEOUT, max_infra_reruns=1,
              run_child=None, gpu_wait=wait_for_gpu, health=None, log=print):
    """Sequential resumable execution; returns {'ran', 'skipped', 'infra', 'ledger_refused', 'stopped', 'deferred',
    'unhealthy'}.

    ``health`` (GPU lane): checked before every GPU run; a failure stops the batch (exit 6) so the queue can restart
    the vendored Ollama and resume, instead of burning attempts as infrastructure errors.

    Ledger refusal / budget exhaustion (``classify == 'ledger_refused'``): the run is marked with the distinct status
    in its result.json and the batch stops at once (exit 9; never continues spending GPU time on undeliverable
    treatments). On a later resume (after an approved raise) that run is quarantined as ``ledger-refused`` and rerun;
    that rerun does not count toward ``max_infra_reruns``."""
    if run_child is None:
        from .runner_fg import run_child
    summary = {'ran': 0, 'skipped': 0, 'infra': [], 'ledger_refused': [], 'stopped': False, 'deferred': None,
               'unhealthy': None}
    for idx, spec in enumerate(specs, 1):
        if stop_file and Path(stop_file).exists():
            log(f'STOP file present ({stop_file}); stopping before {spec["run_id"]}')
            summary['stopped'] = True
            break
        out = Path(spec['output'])
        while True:
            if (out / 'result.json').is_file():
                rec = read_json(out / 'result.json')
                same = (out / 'spec.json').is_file() and read_json(out / 'spec.json') == spec
                if not same:
                    log(f"[{idx}/{len(specs)}] spec changed for {spec['run_id']}; quarantining the old run")
                    quarantine(out, 'spec-changed')
                    continue
                kind = classify(rec)
                if kind == 'done':
                    log(f"[{idx}/{len(specs)}] SKIP {spec['run_id']} ({rec.get('exit_status')})")
                    summary['skipped'] += 1
                    break
                if kind == 'ledger_refused':
                    log(f"[{idx}/{len(specs)}] LEDGER-REFUSED earlier ({ledger_refusal(rec)}); quarantining and "
                        f"rerunning {spec['run_id']}")
                    quarantine(out, 'ledger-refused')
                    continue
                if quarantined_count(out) >= max_infra_reruns:
                    log(f"[{idx}/{len(specs)}] INFRA (rerun cap reached) {spec['run_id']}: "
                        f"{rec.get('setup_error') or rec.get('raw_exit_status')}")
                    summary['infra'].append(spec['run_id'])
                    break
                quarantine(out, 'infra')
                continue
            if out.exists():
                quarantine(out, 'partial')
            lane = (spec.get('bench') or {}).get('lane', 'gpu')
            if lane == 'gpu' and health is not None and (problem := health()):
                log(json.dumps({'unhealthy': problem, 'stopped_before': spec['run_id'], 'utc': utc_now()}))
                summary['unhealthy'] = problem
                return summary
            if lane == 'gpu' and gpu_wait is not None:
                if gpu_wait() is None:
                    log(json.dumps({'resource_unavailable': 'foreign models still loaded on 11434',
                                    'deferred_from': spec['run_id'], 'utc': utc_now()}))
                    summary['deferred'] = spec['run_id']
                    return summary
            timeout = outer_timeout + int((spec.get('bench') or {}).get('outer_timeout_extra') or 0)
            log(f"[{idx}/{len(specs)}] RUN  {spec['run_id']}")
            rec = run_child(spec, timeout=timeout)
            summary['ran'] += 1
            log(f"         DONE exit={rec.get('exit_status')} act={rec.get('n_actions')} wall={rec.get('wall_seconds')} "
                f"sub={'yes' if rec.get('submission_sha256') else 'no'} guidance={rec.get('guidance')} "
                f"coder_requests={(rec.get('coder') or {}).get('requests')} setup_error={rec.get('setup_error')}")
            kind = classify(rec)
            if kind == 'ledger_refused':
                mark_ledger_refused(out, rec)
                summary['ledger_refused'].append(spec['run_id'])
                log(json.dumps({'ledger_refused': spec['run_id'], 'reason': ledger_refusal(rec),
                                'action': 'batch stopped; rerun after an approved raise', 'utc': utc_now()}))
                return summary
            if kind == 'infra' and quarantined_count(out) < max_infra_reruns:
                continue  # outcome-blind rerun of an infrastructure failure (loop re-checks and quarantines)
            if kind == 'infra':
                summary['infra'].append(spec['run_id'])
            break
    return summary


def completion(specs):
    """Every scheduled run must have a result.json for the identical spec and classify 'done'.
    Returns {'missing': [...], 'infra': [...], 'ledger_refused': [...]} (all empty = complete)."""
    out = {'missing': [], 'infra': [], 'ledger_refused': []}
    for spec in specs:
        run = Path(spec['output'])
        if not (run / 'result.json').is_file() or not (run / 'spec.json').is_file() \
                or read_json(run / 'spec.json') != spec:
            out['missing'].append(spec['run_id'])
            continue
        kind = classify(read_json(run / 'result.json'))
        if kind != 'done':
            out[kind].append(spec['run_id'])
    return out


def exit_code(summary, done):
    """Process exit code of ``bench run`` (0 only when every scheduled run finished as 'done')."""
    if summary.get('unhealthy'):
        return 6
    if summary.get('deferred'):
        return 3
    if summary.get('ledger_refused'):
        return 9
    if summary.get('stopped'):
        return 7
    if (done or {}).get('ledger_refused'):
        return 9
    if done is None or done['missing'] or done['infra']:
        return 8
    return 0


def evaluation_problems(batch_dir, results):
    """Exit code (0 ok, 10 failed/incomplete hidden scoring) and a report for ``bench evaluate``: every run with a
    result.json must have a hidden verdict, and none may be an infrastructure error (a judge fault is never scored
    as a candidate failure; rerun ``evaluate`` after fixing the judge, which re-scores only those records)."""
    counts = {}
    for v in results.values():
        counts[v.get('status')] = counts.get(v.get('status'), 0) + 1
    runs = sorted(p.parent.name for p in Path(batch_dir).glob('*/result.json') if '.incomplete-' not in p.parent.name)
    unscored = [r for r in runs if r not in results]
    infra = sorted(r for r, v in results.items() if v.get('status') in (None, 'infrastructure_error'))
    report = {'scored': len(results), 'status': counts, 'unscored': unscored[:20], 'infrastructure_error': infra[:20]}
    return (10 if unscored or infra else 0), report


def status(specs):
    counts = {}
    for spec in specs:
        out = Path(spec['output'])
        label = (spec.get('bench') or {}).get('label', spec['arm'])
        c = counts.setdefault(label, {'done': 0, 'infra': 0, 'ledger_refused': 0, 'partial': 0, 'remaining': 0,
                                      'quarantined': 0})
        c['quarantined'] += quarantined_count(out)
        if (out / 'result.json').is_file():
            c[classify(read_json(out / 'result.json'))] += 1
        elif out.exists():
            c['partial'] += 1
        else:
            c['remaining'] += 1
    return counts


# ----------------------------------------------------------------------------------------------- pilot builders
def pilot_specs(*, arm, cohort, study, batch, seeds=SEEDS, plan_dir=None, ledger_profile='fg3', b_purpose=None,
                state_prefix='P3', cohort_label='fg3-pilot-v1'):
    """Specs for tonight's pilot: ``arm`` in A/B/C over the cohort's tasks x seeds (seed-major)."""
    tasks = load_tasks(cohort)
    if arm == 'A':
        acfg = {'arm': 'A', 'lane': 'gpu'}
    elif arm == 'B':
        acfg = {'arm': 'B', 'lane': 'api', 'coder': {'provider': 'api', 'max_requests': 28,
                                                     'purpose': b_purpose or f'{batch} B'}}
    elif arm == 'C':
        acfg = {'arm': 'C', 'lane': 'gpu', 'plan': True}
    else:
        raise ValueError('pilot builder supports A, B and C (F/G builders live with their arms)')
    specs = [make_spec(label=arm, acfg=acfg, task_id=t, seed=s, batch=batch, study=study, cohort=cohort_label,
                       plan_dir=plan_dir, ledger_profile=ledger_profile, state_prefix=state_prefix, order_index=0)
             for s in seeds for t in tasks]
    validate_specs(specs)
    return specs


# ----------------------------------------------------------------------------------------------- CLI
def main(argv=None):
    p = argparse.ArgumentParser(prog='fg.bench')
    sub = p.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('config')
    b.add_argument('--out-dir')
    r = sub.add_parser('run')
    r.add_argument('specs')
    r.add_argument('--stop')
    r.add_argument('--outer-timeout', type=int, default=OFFICIAL_OUTER_TIMEOUT)
    r.add_argument('--max-infra-reruns', type=int, default=2)
    r.add_argument('--freeze-manifest')
    r.add_argument('--allow-dirty', action='store_true', help='development only; never for the benchmark')
    e = sub.add_parser('evaluate')
    e.add_argument('batch_dir')
    s = sub.add_parser('status')
    s.add_argument('specs')
    ps = sub.add_parser('pilot-specs')
    ps.add_argument('--arm', required=True, choices=['A', 'B', 'C'])
    ps.add_argument('--cohort', required=True)
    ps.add_argument('--out', required=True)
    ps.add_argument('--batch', required=True)
    ps.add_argument('--study', default=r'E:\CSC2108Local\fg3-study')
    ps.add_argument('--plan-dir')
    ps.add_argument('--ledger-profile', default='fg3')
    ps.add_argument('--seeds', type=int, nargs='+', default=list(SEEDS))
    args = p.parse_args(argv)

    if args.cmd == 'build':
        config_path = Path(args.config)
        config = read_json(config_path)
        batches = build(config, config_sha=sha256_file(config_path))
        out_dir = Path(args.out_dir or Path(config['study']) / 'plans')
        for name, specs in batches.items():
            write_json(out_dir / f'{name}.specs.json', specs)
            print(json.dumps({'batch': name, 'specs': len(specs), 'path': str(out_dir / f'{name}.specs.json')}))
    elif args.cmd == 'run':
        specs = read_json(args.specs)
        validate_specs(specs)
        batches = {s['batch'] for s in specs}
        if len(batches) != 1:
            raise SystemExit(f'one batch per specs file, got {sorted(batches)}')
        batch_dir = Path(specs[0]['output']).parent
        batch_dir.mkdir(parents=True, exist_ok=True)
        record = provenance(args.specs, specs, freeze_manifest=args.freeze_manifest)
        problems = bind_provenance(batch_dir, record, allow_dirty=args.allow_dirty)
        if problems:
            print(json.dumps({'refused': problems}, indent=1), flush=True)
            raise SystemExit(4)
        summary = run_specs(specs, stop_file=args.stop, outer_timeout=args.outer_timeout,
                            max_infra_reruns=args.max_infra_reruns, health=ollama_health,
                            log=lambda m: print(m, flush=True))
        done = completion(specs)
        code = exit_code(summary, done)
        print(json.dumps({'summary': summary, 'completion': {k: len(v) for k, v in done.items()},
                          'incomplete_runs': {k: v[:20] for k, v in done.items() if v}, 'exit': code}), flush=True)
        if code:
            raise SystemExit(code)
    elif args.cmd == 'evaluate':
        from .runner_fg import evaluate
        batch_dir = Path(args.batch_dir)
        study = Path(read_json(next(batch_dir.glob('*/spec.json')))['study'])
        res = evaluate(batch_dir, study)
        code, report = evaluation_problems(batch_dir, res)
        print(json.dumps(report))
        if code:
            raise SystemExit(code)
    elif args.cmd == 'status':
        print(json.dumps(status(read_json(args.specs)), indent=1))
    elif args.cmd == 'pilot-specs':
        specs = pilot_specs(arm=args.arm, cohort=args.cohort, study=args.study, batch=args.batch, seeds=args.seeds,
                            plan_dir=args.plan_dir, ledger_profile=args.ledger_profile)
        write_json(args.out, specs)
        print(json.dumps({'specs': len(specs), 'out': args.out, 'batch': args.batch}))


if __name__ == '__main__':
    sys.exit(main())
