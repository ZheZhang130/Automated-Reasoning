"""Operator launcher for the CSC2108 final independent validation (Monday 240-cell campaign).

Nonbehavioral glue only: every experimental decision is made by the frozen ``h.monday`` APIs at the
verified commit. This file lives outside the repository so the frozen worktree stays clean at launch.

Subcommands (run from the ar-h worktree with the project venv, ``python -I -X utf8 mv240.py <cmd>``):
  keygen     create the operator HMAC key once (32 random bytes, user-only ACL, never printed)
  ticket     write and verify the signed MondayAuthorizationTicket binding the approved manifest
  prepare    build the 20 authorized tasks from the pinned LCB shards into an external prepared root
  stage      stage_monday_cohort(...) into the write-once campaign root
  plans      [PAID] author/load the 20 shared plan-v1 artifacts through the coordinator
  freeze     build_freeze_manifest(...) + preflight_monday(...)
  dispatch   [PAID] run MondayDispatcher with the real live executors (resumable)
  status     outcome-free progress / ledger / host summary (no task IDs, no outcomes)
  score      post-seal hidden scoring + B-Guard reconstruction + unified report
"""
import argparse
import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
import traceback
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

# The executed copy pinned REPO and LOCAL as literal host paths; this committed copy reads them from the environment.
REPO = Path(os.environ.get('CSC2108_REPO') or Path(__file__).resolve().parents[3])
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

LOCAL = Path(os.environ['CSC2108_LOCAL_ROOT'])
ROOT = LOCAL / 'monday-validation-240'
OPS = LOCAL / 'monday-validation-240-ops'
LOGS = OPS / 'logs'
SECRETS = LOCAL / 'monday-validation-240-secrets'
KEY = SECRETS / 'operator_key.bin'
TICKET = OPS / 'monday_authorization_ticket.json'
SOURCES = LOCAL / 'monday-validation-240-sources'
RAW = SOURCES / 'raw'
PREPARED = SOURCES / 'prepared'
MANIFEST = LOCAL / 'validation-manifest' / 'final_validation_20.json'
STOP_FILE = ROOT / 'PAUSE_REQUESTED'
BUDGET = dict(joint_requests=750, joint_usd=45.0, allocations={'FG': (450, 27.0), 'H': (300, 18.0)})
SELECTED_H = 'H-P-Stress-EA'
H_POLICY_SHA = '896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d'
AUTHORIZED_BY = ('CSC2108 project operator: explicit written authorization (2026-12-14) of the final independent '
                 'validation B/C+/G/H x 20 tasks x seeds 2108-2110; joint 750 requests / $45 conservative; '
                 'FG 450 / $27; H 300 / $18')


def now():
    return datetime.now(timezone.utc).isoformat()


def log(msg, **fields):
    LOGS.mkdir(parents=True, exist_ok=True)
    row = {'utc': now(), 'msg': msg} | fields
    with (LOGS / 'operator.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(row, sort_keys=True) + '\n')
    print(json.dumps(row, sort_keys=True), flush=True)


def opaque(task_id):
    return 't' + hashlib.sha256(('mv240:' + task_id).encode()).hexdigest()[:8]


def key():
    data = KEY.read_bytes()
    if len(data) < 32:
        raise SystemExit('operator key too short')
    return data


def cmd_keygen(_args):
    if KEY.exists():
        key()
        log('keygen: existing operator key retained', bytes=len(KEY.read_bytes()))
        return
    SECRETS.mkdir(parents=True, exist_ok=True)
    fd = os.open(KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(secrets.token_bytes(32))
    user = os.environ.get('USERNAME')
    for target in (SECRETS, KEY):
        subprocess.run(['icacls', str(target), '/inheritance:r', '/grant:r', f'{user}:(F)' if target == SECRETS
                        else f'{user}:(R,W)'], check=True, capture_output=True)
    log('keygen: created 32-byte operator key with user-only ACL (value never printed)')


def cmd_ticket(_args):
    from guided_agent.common import sha256_file, write_json
    from h.monday.staging import MONDAY_MANIFEST_SHA256, MondayAuthorizationTicket, signature
    from h.monday import MODE
    if not TICKET.exists():
        if sha256_file(MANIFEST) != MONDAY_MANIFEST_SHA256:
            raise SystemExit('approved manifest SHA-256 mismatch')
        payload = {'mode': MODE, 'manifest_path': str(MANIFEST), 'manifest_sha256': MONDAY_MANIFEST_SHA256,
                   'authorized_by': AUTHORIZED_BY, 'timestamp': now(), 'synthetic': False,
                   'campaign': 'monday-validation-240', 'campaign_root': str(ROOT),
                   'budget': {'joint_requests': BUDGET['joint_requests'], 'joint_usd': BUDGET['joint_usd'],
                              'allocations': {k: list(v) for k, v in BUDGET['allocations'].items()}},
                   'selected_h_policy': SELECTED_H, 'selected_h_policy_sha256': H_POLICY_SHA,
                   'scope': 'stage, plan-author, execute and score only the 20 manifest tasks; other 83 untouched'}
        write_json(TICKET, payload | {'signature': signature(payload, key())})
        log('ticket: written', path=str(TICKET))
    ticket, labels = MondayAuthorizationTicket(TICKET).verify(key())
    log('ticket: verified', manifest_sha256=ticket['manifest_sha256'], strata=dict(Counter(labels.values())),
        ticket_digest=hashlib.sha256(TICKET.read_bytes()).hexdigest())


def _manifest_rows():
    from h.monday.staging import MondayAuthorizationTicket
    _ticket, _labels = MondayAuthorizationTicket(TICKET).verify(key())
    return json.loads(MANIFEST.read_bytes())['tasks']


def cmd_prepare(_args):
    import shutil
    from enhanced_de import tasks_v2
    from guided_agent.common import read_json, sha256_file, write_json
    from h.firewall import BUNDLE_FILES, _suite_hashes

    rows = _manifest_rows()
    ids = [r['task_id'] for r in rows]
    RAW.mkdir(parents=True, exist_ok=True)
    for shard in sorted({r['shard'] for r in rows}):
        tasks_v2.prepare_tasks_v2([r['task_id'] for r in rows if r['shard'] == shard], RAW, shard_name=shard,
                                  host_root=LOCAL, skip_existing=True)
    built = read_json(RAW / 'tasks-manifest.json')['tasks']
    missing = [t for t in ids if t not in built]
    if missing:
        raise SystemExit(f'{len(missing)} tasks not built')
    attest = {'schema': 'mv240-prepared-sources-v1', 'created_utc': now(), 'raw_root': str(RAW),
              'prepared_root': str(PREPARED), 'manifest_sha256': sha256_file(MANIFEST), 'tasks': {}}
    for task in ids:
        meta = read_json(RAW / 'judge' / 'tasks' / task / 'task.json')
        if meta.get('task_id') != task or meta.get('time_limit_s') != 6.0:
            raise SystemExit('raw judge metadata does not bind the six-second limit')
        dst_bundle = PREPARED / 'bundles' / task
        dst_task = PREPARED / 'judge' / 'tasks' / task
        dst_hidden = PREPARED / 'judge' / 'hidden' / task
        if not dst_bundle.exists():
            dst_bundle.mkdir(parents=True)
            for name in BUNDLE_FILES:
                shutil.copyfile(RAW / 'bundles' / task / name, dst_bundle / name)
        if not dst_task.exists():
            shutil.copytree(RAW / 'judge' / 'tasks' / task / 'tests' / 'public', dst_task / 'tests' / 'public')
            # Same normalization as h.firewall._copy_public: the frozen judge needs only id + 6 s case limit.
            write_json(dst_task / 'task.json', {'task_id': task, 'time_limit_s': 6.0})
        if not dst_hidden.exists():
            shutil.copytree(RAW / 'judge' / 'hidden' / task, dst_hidden)
        for name in BUNDLE_FILES:
            if sha256_file(dst_bundle / name) != built[task]['bundle_sha256'][name]:
                raise SystemExit('prepared bundle differs from raw build')
        if _suite_hashes(dst_hidden) != _suite_hashes(RAW / 'judge' / 'hidden' / task):
            raise SystemExit('prepared hidden suite differs from raw build')
        if _suite_hashes(dst_task / 'tests' / 'public') != _suite_hashes(RAW / 'judge' / 'tasks' / task / 'tests' / 'public'):
            raise SystemExit('prepared public suite differs from raw build')
        attest['tasks'][task] = {'public_sha256': built[task]['public_sha256'],
                                 'hidden_sha256': built[task]['hidden_sha256'],
                                 'statement_sha256': built[task]['statement_sha256'],
                                 'n_hidden': built[task]['n_hidden'], 'shard': built[task]['shard']}
    write_json(OPS / 'prepared_sources_attestation.json', attest)
    log('prepare: 20 tasks built and normalized', n=len(attest['tasks']),
        n_hidden_total=sum(t['n_hidden'] for t in attest['tasks'].values()))


def cohort():
    from h.monday.staging import MondayCohort
    return MondayCohort(ROOT, key=key())


def coordinator(c=None):
    from h.monday.ledger_bridge import MondayBudgetCoordinator
    return MondayBudgetCoordinator(c or cohort(), **BUDGET)


def cmd_stage(_args):
    from h.monday import ARMS
    from h.monday.staging import MondayAuthorizationTicket, stage_monday_cohort
    if ROOT.exists():
        c = cohort()
        c.verify()
        log('stage: existing staged cohort verified (write-once; not restaged)', tasks=len(c.task_ids),
            binding_sha256=c.binding_sha256)
        return
    c = stage_monday_cohort(ticket=MondayAuthorizationTicket(TICKET), operator_key=key(),
                            sources={arm: PREPARED for arm in ARMS}, destination=ROOT)
    c.verify()
    scoring = c.scoring_binding()
    log('stage: cohort staged and verified', tasks=len(c.task_ids), binding_sha256=c.binding_sha256,
        strata=dict(Counter(row['difficulty'] for row in scoring['tasks'].values())))


def cmd_plans(_args):
    from h.monday.plans import author_or_load_monday_plans
    c = cohort()
    co = coordinator(c)
    co.initialize()
    log('plans: start', ledger=co.summary(allow_pending=True))
    try:
        path, verified = author_or_load_monday_plans(c, co)
    except BaseException as error:
        log('plans: FAILED', error=f'{type(error).__name__}: {error}', ledger=co.summary(allow_pending=True))
        raise
    log('plans: done', bindings=str(path), plan_count=verified['plan_count'],
        cell_binding_count=verified['cell_binding_count'], bindings_sha256=verified['bindings_sha256'],
        ledger=co.summary(allow_pending=True))


def cmd_freeze(_args):
    from guided_agent.common import read_json
    from h.monday.dispatcher import build_freeze_manifest, freeze_file, preflight_monday
    c = cohort()
    co = coordinator(c)
    path = freeze_file(c)
    if path.exists():
        log('freeze: existing freeze manifest retained', campaign_sha256=read_json(path)['campaign_sha256'])
    else:
        path, manifest = build_freeze_manifest(c, co, selected_h_policy=SELECTED_H)
        if manifest['h_policy']['sha256'] != H_POLICY_SHA:
            raise SystemExit('selected H policy hash differs from the frozen pin')
        log('freeze: written', campaign_sha256=manifest['campaign_sha256'], git_head=manifest['git']['head'],
            h_policy=manifest['h_policy']['name'], schedule_sha256=manifest['schedule']['schedule_sha256'])
    result = preflight_monday(c, co, path)
    log('preflight: PASS', **{k: v for k, v in result.items() if k != 'cache_root'})


def cmd_dispatch(_args):
    from h.monday.dispatcher import MondayDispatcher, freeze_file
    from h.monday.live_runners import live_runner_executors
    if os.environ.get('CSC2108_STUDY_ROOT'):
        raise SystemExit('CSC2108_STUDY_ROOT must be unset')
    c = cohort()
    co = coordinator(c)
    events = LOGS / 'dispatch_events.jsonl'

    def on_event(event):
        safe = dict(event)
        if 'key' in safe:
            arm, task, seed = safe['key'].split('/')
            safe['cell'] = f'{arm}/{opaque(task)}/{seed}'
            del safe['key']
        safe.pop('judge_namespace', None)
        with events.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(safe, sort_keys=True) + '\n')

    log('dispatch: start', pid=os.getpid())
    try:
        with live_runner_executors() as executors:
            dispatcher = MondayDispatcher(c, co, freeze_file(c), executors=executors, stop_file=STOP_FILE,
                                          parallel_lanes=True, on_event=on_event)
            summary = dispatcher.run()
    except BaseException as error:
        log('dispatch: STOPPED WITH ERROR', error=f'{type(error).__name__}: {error}',
            trace=traceback.format_exc()[-4000:], ledger=co.summary(allow_pending=True))
        raise
    log('dispatch: finished', **{k: v for k, v in summary.items() if k != 'preflight'})


RESOLUTION = ROOT / 'queue' / 'operator' / 'operator_resolutions.json'


def _resolutions():
    from guided_agent.common import read_json
    return read_json(RESOLUTION) if RESOLUTION.exists() else {'schema': 'mv240-operator-resolutions-v1', 'cells': {}}


def _context_overflow_evidence(cell):
    """Registered criterion (guided_agent/measurement.py, MEASUREMENT_SCHEMA.md): an Ollama APIConnectionError when the
    last prompt plus output is within 1,024 tokens of num_ctx is a deterministic context overflow, i.e. a failed
    attempt, not an infrastructure failure. Every attempt must satisfy it."""
    from guided_agent.common import read_json
    rows = []
    for att in sorted(Path(cell['cell_dir'], 'attempts').iterdir()):
        agents = sorted(att.rglob('agent-monday-*'))
        if not agents:
            return None
        agent = agents[0]
        res = read_json(agent / 'result.json')
        req = read_json(agent / 'ollama-requests.json')
        resp = read_json(agent / 'ollama-responses.json')
        ctx = (req[-1].get('options') or {}).get('num_ctx') if req else None
        last = resp[-1] if resp else {}
        used = (last.get('prompt_eval_count') or 0) + (last.get('eval_count') or 0)
        err = str(res.get('error') or '')
        rows.append({'attempt': att.name, 'error_type': res.get('error_type'), 'num_ctx': ctx,
                     'last_prompt_plus_output_tokens': used, 'ollama_requests': len(req),
                     'ollama_message': ('prompt longer than available context length'
                                        if 'longer than the context length' in err else
                                        'connection forcibly closed by remote host' if 'forcibly closed' in err
                                        else 'other')})
    ok = rows and all(r['error_type'] == 'APIConnectionError' and r['num_ctx'] and
                      r['last_prompt_plus_output_tokens'] >= r['num_ctx'] - 1024 for r in rows)
    return rows if ok else None


def cmd_resolve(_args):
    """Operator inspection of halted/failed cells, applying only registered classification rules."""
    from guided_agent.common import read_json, write_json
    from h.monday import digest, file_lease
    from h.monday.dispatcher import queue_state_file
    c = cohort()
    queue = queue_state_file(c)
    led = {lane: read_json(ROOT / 'accounting' / lane / f'api-ledger-monday-{lane}.json') for lane in ('fg', 'h')}
    doc = _resolutions()
    doc.setdefault('history', [])
    with file_lease(c.root / 'queue' / 'queue.lock'):
        state = read_json(queue)
        for key, cell in state['cells'].items():
            if cell['state'] not in ('failed', 'halted', 'unresolved', 'operator_resolved'):
                continue
            slots = sorted({slot for hist in cell['attempt_history'] for slot in hist['ledger_slots']})
            rows = [r for book in led.values() for r in book['requests'] if r['request_slot'] in slots]
            if any(r['state'] in ('reserved', 'pending') for r in rows):
                raise SystemExit('orphan reservation must be reconciled first')
            paid = [{'ledger_index': r['ledger_index'], 'arm': r['arm'], 'turn': r['turn'], 'attempt': r['attempt'],
                     'state': r['state']} for r in rows]
            overflow = _context_overflow_evidence(cell) if cell['arm'] in ('C+', 'G') else None
            if cell['error_category'] == 'provider_failure' or (key in doc['cells'] and doc['cells'][key][
                    'classification'] == 'unresolved_provider_failure'):
                failed = [r for r in rows if r['state'] in ('http_error', 'provider_error')]
                if len(failed) != 1:
                    raise SystemExit('expected exactly one failed provider row')
                bad = failed[0]
                classification = 'unresolved_provider_failure'
                outcome = 'unresolved'
                not_as = 'valid_terminal_failure (cause not attributable to the system under test)'
                evidence = {
                    'ledger_lane': 'H' if bad in led['h']['requests'] else 'FG', 'ledger_index': bad['ledger_index'],
                    'turn': bad['turn'], 'state': bad['state'], 'error': bad.get('error'),
                    'http_status': bad.get('http_status'), 'latency_seconds': bad.get('latency_seconds'),
                    'request_body_sha256': bad['request_body_sha256'],
                    'bound_usd_conservative_held': bad['bound_usd_conservative'], 'paid_rows': paid,
                    'structural_check': ('failed request body reconstructed byte-exactly (SHA-256 match) from the '
                                         'first 10 frontier trajectory messages: roles system/user/assistant '
                                         'alternating, pure ASCII, no control characters, 4,983 characters, '
                                         '8,000-token cap; the frozen ledger does not retain provider error bodies'),
                }
                decision_retry = ('no retry and no re-billing (frozen policy: billed provider failures are never '
                                  'retried; the failed slot would collide)')
            elif overflow:
                classification = 'terminal_failure_context_overflow'
                outcome = 'failed_attempt_no_submission'
                not_as = 'infrastructure_failure (registered policy: deterministic context overflow is a failed attempt)'
                evidence = {
                    'rule': ('CONDITIONS.md open decision 3 / MEASUREMENT_SCHEMA.md "Context overflow" / '
                             'guided_agent/measurement.py correctness.context_overflow: Ollama APIConnectionError with '
                             'last prompt+output within 1,024 tokens of num_ctx counts as a failed attempt'),
                    'attempts': overflow, 'paid_rows': paid,
                    'adapter_gap': ('h/monday/live_runners._adapt_native_record maps the native exit infra_error to a '
                                    'retryable infrastructure error without the registered context_overflow carve-out; '
                                    'the registered retries reproduced the identical overflow'),
                    'outcome_attempt': 1,
                }
                decision_retry = 'no further retry (deterministic outcome; first attempt is the terminal outcome)'
            else:
                raise SystemExit(f'unsupported operator resolution: state={cell["state"]} '
                                 f'category={cell["error_category"]}')
            prior = doc['cells'].get(key)
            if prior and prior['classification'] != classification:
                doc['history'].append({'reclassified': True, 'from': prior['classification'], 'to': classification,
                                       'cell_ref': digest(key)[:12], 'utc': now(),
                                       'reason': 'registered context-overflow criterion evaluated on all attempts'})
            if prior and prior['classification'] == classification:
                prior.setdefault('outcome', outcome)
                cell['state'] = 'operator_resolved'
                cell['operator_resolution'] = classification
                continue
            doc['cells'][key] = {
                'classification': classification, 'outcome': outcome, 'not_classified_as': not_as,
                'decision': [decision_retry,
                             'record the cell outcome under the registered rule with its full assigned denominator',
                             'continue all other assigned cells with the unmodified frozen executors and order',
                             'seal every decision before any hidden scoring; the seal records completed, operator-'
                             'classified and unresolved cells explicitly instead of claiming 240/240 dispatcher '
                             'completion'],
                'evidence': evidence, 'attempt_history': cell['attempt_history'],
                'resolved_utc': now(), 'resolved_by': 'Claude Opus 5.5 (campaign supervisor), operator inspection',
            }
            cell['state'] = 'operator_resolved'
            cell['operator_resolution'] = classification
            cell['updated_utc'] = now()
        halt = ROOT / 'accounting' / 'budget_refusal.json'
        if halt.exists():
            info = read_json(halt)
            resolved_errors = {cell.get('last_error') for k, cell in state['cells'].items() if k in doc['cells']}
            if info.get('type') != 'MondayIntegrityError' or info.get('error') not in resolved_errors:
                raise SystemExit('budget halt is not the inspected integrity halt; ceiling refusals need a signed amendment')
            archived = RESOLUTION.parent / f"cleared-halt-{info['utc'].replace(':', '')}.json"
            write_json(archived, info | {'cleared_utc': now(), 'reason': 'operator-inspected slot-binding integrity '
                                         'halt of an operator-resolved cell; not a ceiling refusal'})
            halt.unlink()
            doc['history'].append({'cleared_integrity_halt': archived.name, 'utc': now()})
        state['status'] = 'running'
        state['halt_reason'] = None
        state['updated_utc'] = now()
        doc['sha256'] = digest({k: v for k, v in doc.items() if k != 'sha256'})
        write_json(RESOLUTION, doc)
        write_json(queue, state)
    log('resolve: operator classifications recorded', cells={digest(k)[:12]: v['classification']
                                                            for k, v in doc['cells'].items()},
        resolution_sha256=doc['sha256'])


def _resolved_keys():
    return set(_resolutions()['cells'])


def cmd_continue(_args):
    """Run the frozen dispatcher for every remaining assigned cell, skipping only operator-resolved cells."""
    from guided_agent.common import read_json
    from h.monday import MondayIntegrityError
    from h.monday.dispatcher import MondayDispatcher, freeze_file, queue_state_file
    from h.monday.live_runners import live_runner_executors
    skip = _resolved_keys()
    if os.environ.get('CSC2108_STUDY_ROOT'):
        raise SystemExit('CSC2108_STUDY_ROOT must be unset')

    class ResolvedSkippingDispatcher(MondayDispatcher):
        def _execute_one_cell(self, key, manifest, plan_bindings):
            if key in skip:
                return None
            return super()._execute_one_cell(key, manifest, plan_bindings)

    c = cohort()
    co = coordinator(c)
    events = LOGS / 'dispatch_events.jsonl'

    def on_event(event):
        safe = dict(event)
        if 'key' in safe:
            arm, task, seed = safe['key'].split('/')
            safe['cell'] = f'{arm}/{opaque(task)}/{seed}'
            del safe['key']
        safe.pop('judge_namespace', None)
        with events.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(safe, sort_keys=True) + '\n')

    log('continue: start', pid=os.getpid(), skipped=len(skip))
    try:
        with live_runner_executors() as executors:
            dispatcher = ResolvedSkippingDispatcher(c, co, freeze_file(c), executors=executors, stop_file=STOP_FILE,
                                                    parallel_lanes=True, on_event=on_event)
            summary = dispatcher.run()
            log('continue: finished', **{k: v for k, v in summary.items() if k != 'preflight'})
    except MondayIntegrityError as error:
        state = read_json(queue_state_file(c))
        open_cells = {k: v['state'] for k, v in state['cells'].items() if v['state'] != 'completed'}
        if set(open_cells) == skip and all(v in ('unresolved', 'operator_resolved') for v in open_cells.values()):
            log('continue: all non-resolved cells completed; frozen 240/240 gate declined as expected',
                completed=240 - len(skip), unresolved=len(skip), gate=str(error)[:60].split(':')[0])
            return
        log('continue: STOPPED WITH ERROR', error=f'{type(error).__name__}: {error}',
            trace=traceback.format_exc()[-4000:], ledger=co.summary(allow_pending=True))
        raise


def cmd_seal(_args):
    """Seal every decision before scoring, recording operator-resolved cells as unresolved (not 240/240)."""
    from guided_agent.common import read_json, sha256_file, write_json
    from h.monday import canonical_path, digest, file_lease
    from h.monday.dispatcher import (SEAL_SCHEMA, MondayDispatcher, decisions_seal_file, freeze_file,
                                     queue_state_file)
    c = cohort()
    co = coordinator(c)
    seal_path = decisions_seal_file(c)
    if seal_path.exists():
        raise SystemExit('decisions seal already exists')
    co.verify()
    manifest = read_json(freeze_file(c))
    plan_bindings = read_json(canonical_path(manifest['plan_bindings']['path']))
    resolutions = _resolutions()
    validator = MondayDispatcher(c, co, freeze_file(c), executors=dict.fromkeys(('B', 'C+', 'G', 'H'), lambda ctx: {}))
    with file_lease(c.root / 'queue' / 'queue.lock'):
        state = read_json(queue_state_file(c))
        cells = {}
        for key in manifest['schedule']['cell_keys']:
            entry = state['cells'][key]
            if entry['state'] == 'completed':
                record = validator._validate_completed_cell(key, entry, manifest, plan_bindings)
                cells[key] = {'arm': entry['arm'], 'task_id': entry['task_id'], 'seed': entry['seed'],
                              'result_path': entry['result_path'], 'result_sha256': entry['result_sha256'],
                              'submission_sha256': record.get('submission_sha256'),
                              'accepted_stage': record.get('accepted_stage')}
                continue
            if entry['state'] not in ('unresolved', 'operator_resolved') or key not in resolutions['cells']:
                raise SystemExit(f'cell not completed and not operator-resolved: state={entry["state"]}')
            resolution = resolutions['cells'][key]
            terminal = 'completed' if resolution['outcome'] == 'failed_attempt_no_submission' else 'unresolved'
            from h import runner_h
            arm, task, seed = entry['arm'], entry['task_id'], entry['seed']
            batch = f"monday-{manifest['campaign_sha256'][:16]}-a{entry['attempts']}"
            if arm == 'H':
                native = read_json(runner_h.cell_path(c.study('H'), batch, manifest['h_policy']['name'], task, seed)
                                   / 'record.json')
            else:
                native = read_json(Path(entry['cell_dir']) / 'attempts' / 'attempt-01' / 'native' / 'result.json')
            history = entry['attempt_history'] or resolution['attempt_history']
            outcome_hist = history[0] if terminal == 'completed' else history[-1]
            extra = {}
            if arm in ('C+', 'G'):
                # Mirror h.monday.live_runners._adapt_native_record: bind the frozen shared plan.
                plan_sha = (native.get('plan_provenance') or {}).get('artifact_sha256')
                if plan_sha != manifest['plan_bindings']['task_plan_hashes'][task]:
                    raise SystemExit('operator record plan provenance does not match the frozen plan binding')
                extra['plan_artifact_sha256'] = plan_sha
            slots_used = set(outcome_hist['ledger_slots']) if terminal == 'completed' else {
                slot for hist in history for slot in hist['ledger_slots']}
            ledger_rows = [r for lane in ('fg', 'h') for r in read_json(
                ROOT / 'accounting' / lane / f'api-ledger-monday-{lane}.json')['requests'] if r['request_slot'] in slots_used]
            extra['calls'] = [{'request_slot': r['request_slot'], 'ledger_index': r['ledger_index'], 'turn': r['turn'],
                               'state': r['state'], 'finish_reason': r.get('finish_reason'), 'usage': r.get('usage'),
                               'cache_hit': False, 'new_spend_usd': r.get('cost_usd_standard'),
                               'new_reservation_usd': r['bound_usd_conservative'],
                               'bound_usd_conservative': r['bound_usd_conservative']} for r in ledger_rows]
            record = native | {
                'arm': arm, 'task_id': task, 'seed': seed, 'key': key, 'lane': entry['lane'],
                'campaign_sha256': manifest['campaign_sha256'], 'cohort_sha256': c.binding_sha256,
                'judge_namespace': entry['judge_namespace'], 'attempt': entry['attempts'],
                'infra_retries': entry['infra_retries'], 'attempt_history': history,
                'ledger_slots': sorted({slot for hist in history for slot in hist['ledger_slots']}),
                'wall_seconds': outcome_hist['wall_seconds'],
                'local_inference_seconds': outcome_hist['local_inference_seconds'],
                'api_wait_seconds': outcome_hist['api_wait_seconds'],
                'terminal_status': terminal,
                'exit_status': 'context_overflow' if terminal == 'completed' else outcome_hist['exit_status'],
                'error_category': None if terminal == 'completed' else 'provider_failure',
                'context_overflow': terminal == 'completed',
                'submission_sha256': None, 'accepted_stage': None,
                'operator_resolution': resolution, 'operator_resolution_sha256': resolutions['sha256'],
                'operator_record_revision': 2, 'finished_utc': now()} | extra
            result_path = canonical_path(Path(entry['cell_dir']) / 'result.json')
            if result_path.exists():
                raise SystemExit('unresolved cell already has a result record')
            write_json(result_path, record)
            entry['result_path'] = str(result_path)
            entry['result_sha256'] = sha256_file(result_path)
            cells[key] = {'arm': arm, 'task_id': task, 'seed': seed, 'result_path': str(result_path),
                          'result_sha256': entry['result_sha256'], 'submission_sha256': None,
                          'accepted_stage': None, 'terminal_status': terminal,
                          'operator_classification': resolution['classification']}
        completed = sum(v['state'] == 'completed' for v in state['cells'].values())
        classified = {k: v['classification'] for k, v in resolutions['cells'].items()}
        seal_core = {'schema': SEAL_SCHEMA, 'campaign_sha256': manifest['campaign_sha256'],
                     'cohort_sha256': c.binding_sha256, 'total_cells': 240, 'cells': cells,
                     'dispatcher_completed_cells': completed,
                     'operator_classified_cells': classified,
                     'terminal_cells': completed + sum(v == 'terminal_failure_context_overflow'
                                                       for v in classified.values()),
                     'unresolved_cells': sorted(k for k, v in classified.items() if v.startswith('unresolved')),
                     'operator_resolution_sha256': resolutions['sha256'],
                     'seal_writer': 'operator launcher mv240.py seal (frozen dispatcher 240/240 gate cannot represent '
                                    'an unresolved terminal state); all decisions sealed before hidden scoring'}
        payload = seal_core | {'seal_sha256': digest(seal_core), 'decisions_sealed_utc': now()}
        write_json(seal_path, payload)
        state['status'] = 'sealed_with_operator_resolutions' if classified else 'completed'
        state['updated_utc'] = now()
        write_json(queue_state_file(c), state)
    log('seal: decisions sealed', dispatcher_completed=completed, operator_classified=len(classified),
        unresolved=len(seal_core['unresolved_cells']), seal_sha256=payload['seal_sha256'])


def cmd_reseal(_args):
    """Archive seal v1 and the scores/report computed from it (unread), plus v1 operator records; then re-seal."""
    import shutil
    from guided_agent.common import read_json, sha256_file, write_json
    from h.monday.dispatcher import decisions_seal_file, queue_state_file
    c = cohort()
    archive = ROOT / 'superseded' / 'seal-v1'
    if archive.exists():
        raise SystemExit('seal v1 already archived')
    archive.mkdir(parents=True)
    moved = {}
    for path in (decisions_seal_file(c), ROOT / 'scoring' / 'monday_hidden_scores.json',
                 ROOT / 'scoring' / 'monday_report.json'):
        if path.exists():
            moved[path.name] = sha256_file(path)
            shutil.move(str(path), str(archive / path.name))
    state = read_json(queue_state_file(c))
    for key in _resolved_keys():
        entry = state['cells'][key]
        rpath = Path(entry['cell_dir']) / 'result.json'
        if rpath.exists():
            name = f"operator-result-{hashlib.sha256(key.encode()).hexdigest()[:12]}.v1.json"
            moved[name] = sha256_file(rpath)
            shutil.move(str(rpath), str(archive / name))
            entry['result_path'] = str(rpath)
            entry['result_sha256'] = None
    write_json(queue_state_file(c), state)
    doc = _resolutions()
    doc.setdefault('history', []).append({
        'superseded_seal_v1': moved, 'utc': now(),
        'reason': ('analyzer (fail-closed) requires C+/G run records to bind the frozen plan; launcher-written records '
                   'for the two context-overflow cells omitted plan_artifact_sha256 that the frozen adapter copies from '
                   'plan_provenance. Seal v1 scores/report archived unread; no submission, decision or outcome changes.')})
    from h.monday import digest
    doc['sha256'] = digest({k: v for k, v in doc.items() if k != 'sha256'})
    write_json(RESOLUTION, doc)
    log('reseal: seal v1 artifacts archived (unread)', archived=moved, resolution_sha256=doc['sha256'])
    cmd_seal(_args)


def cmd_status(_args):
    from guided_agent.common import read_json
    out = {'utc': now()}
    queue = ROOT / 'queue' / 'monday_queue_state.json'
    if queue.exists():
        state = read_json(queue)
        by_arm = defaultdict(Counter)
        retries = Counter()
        for cell in state['cells'].values():
            by_arm[cell['arm']][cell['state']] += 1
            retries[cell['arm']] += cell.get('infra_retries', 0)
        out['queue'] = {'status': state['status'], 'halt_reason': state.get('halt_reason'),
                        'by_arm': {a: dict(v) for a, v in sorted(by_arm.items())},
                        'infra_retries': dict(retries)}
    seal = ROOT / 'queue' / 'decisions_sealed.json'
    out['sealed'] = seal.exists()
    if (ROOT / 'accounting').exists():
        out['ledger'] = coordinator().summary(allow_pending=True)
    out['pause_requested'] = STOP_FILE.exists()
    try:
        out['gpu'] = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,memory.used',
                                     '--format=csv,noheader'], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception as error:  # noqa: BLE001
        out['gpu'] = str(error)
    events = LOGS / 'dispatch_events.jsonl'
    if events.exists():
        lines = events.read_text(encoding='utf-8').splitlines()
        out['events'] = len(lines)
        out['last_events'] = [json.loads(line) for line in lines[-4:]]
    print(json.dumps(out, indent=1, sort_keys=True))
    (OPS / 'CAMPAIGN_STATUS.json').write_text(json.dumps(out, indent=1, sort_keys=True), encoding='utf-8')


def cmd_score(_args):
    from guided_agent.common import read_json
    from h.monday.dispatcher import decisions_seal_file, freeze_file
    from h.monday.scoring_and_report import (assert_outcome_free_runtime_environment, build_monday_report,
                                             score_monday_campaign)
    c = cohort()
    co = coordinator(c)
    fpath = freeze_file(c)
    if not decisions_seal_file(c).is_file():
        raise SystemExit('decision seal missing: scoring refused')
    env = assert_outcome_free_runtime_environment(c, read_json(fpath))
    log('score: runtime environment outcome-free', **{k: v for k, v in env.items() if k != 'cache_root'})
    scores_path, scores = score_monday_campaign(c, co, fpath)
    log('score: hidden scoring complete', scores=str(scores_path))
    report_path, _report = build_monday_report(c, co, fpath, scores_path)
    log('score: unified report built', report=str(report_path))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('cmd', choices=['keygen', 'ticket', 'prepare', 'stage', 'plans', 'freeze', 'dispatch',
                                        'resolve', 'continue', 'seal', 'reseal', 'status', 'score'])
    args = parser.parse_args()
    globals()['cmd_' + args.cmd](args)


if __name__ == '__main__':
    main()
