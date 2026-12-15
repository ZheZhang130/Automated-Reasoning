"""Author, cross-validate, and bind exactly 20 shared Monday plan-v1 artifacts (M02)."""

from pathlib import Path

from fg import g3_replan, runner_fg
from guided_agent import guidance
from guided_agent.common import read_json, sha256_file, sha256_text, utc_now, write_json
from h import c_plus, runner_c_plus

from . import SEEDS, MondayIntegrityError, canonical_path, cell_key, digest, file_lease, is_sha
from .ledger_bridge import MODEL, MondayBudgetCoordinator, request_costs
from .staging import MondayCohort

BINDINGS_SCHEMA = 'csc2108-monday-plan-bindings-v1'
PLAN_PROMPT_ID = 'plan-v1'
PLAN_PROMPT_SHA256 = 'f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6'
PLAN_EFFORT = 'medium'
PLAN_CAP = 8000
PLAN_TIMEOUT = 600
PLAN_ARMS = ('C+', 'G')


def plan_v1_prompt():
    try:
        system = c_plus.plan_v1_prompt()
    except Exception as error:
        raise MondayIntegrityError(f'Frozen plan-v1 prompt check failed: {error}') from error
    if sha256_text(system) != PLAN_PROMPT_SHA256:
        raise MondayIntegrityError('Frozen plan-v1 prompt SHA-256 mismatch')
    return system


def g3_replan_contract():
    prompt_hashes = g3_replan.prompt_sha256()
    return {
        'arm': 'G3-replan',
        'trigger_policy': 'strict',
        'prompt_id': 'G3-replan-v1',
        'prompt_sha256': prompt_hashes['G3-replan-v1'],
        'delivery_sha256': sha256_text(g3_replan.DELIVERY_G3_MATCHED),
        'provider': 'api',
        'model': MODEL,
        'effort': 'medium',
        'max_completion_tokens': 6000,
        'timeout_seconds': 300,
        'allow_auxiliary_hooks': False,
        'allow_archived_cache': False,
    }


def c_plus_contract():
    return {
        'arm': c_plus.ARM,
        'trigger_policy': 'strict',
        'prompt_id': c_plus.PROMPT_ID,
        'prompt_sha256': c_plus.PROMPT_SHA256,
        'user_template_sha256': sha256_text(c_plus.USER_TEMPLATE),
        'delivery_sha256': c_plus.DELIVERY_SHA256,
        'provider': 'api',
        'model': MODEL,
        'effort': c_plus.EFFORT,
        'max_completion_tokens': c_plus.REPLAN_CAP,
        'timeout_seconds': c_plus.REPLAN_TIMEOUT,
        'allow_auxiliary_hooks': False,
        'allow_archived_cache': False,
    }


def validate_plan_cross_loaders(plan_path, cohort, task_id, *, expected_slot=None):
    """Cross-validate one plan-v1 file through BOTH real fg (G3-replan) and C+ loaders."""
    if not isinstance(cohort, MondayCohort):
        raise MondayIntegrityError('Plan validation requires a verified MondayCohort')
    plan_path = canonical_path(plan_path)
    if not plan_path.is_file():
        raise MondayIntegrityError(f'Missing Monday plan-v1 artifact for {task_id}: {plan_path}')
    stmt_g = cohort.statement('G', task_id)
    stmt_cp = cohort.statement('C+', task_id)
    if stmt_g != stmt_cp:
        raise MondayIntegrityError(f'G and C+ statements diverge for {task_id}')
    statement = stmt_g
    expected_stmt_sha = sha256_text(statement)
    expected_template = guidance.INJECTION['inject-v1']['plan']
    artifact_sha = sha256_file(plan_path)
    try:
        fg_text, fg_template, fg_prov = runner_fg._load_plan(
            {'arm': 'G3-replan', 'plan': str(plan_path)}, statement, task_id
        )
    except Exception as error:
        raise MondayIntegrityError(f'FG G3-replan loader rejected plan for {task_id}: {error}') from error
    try:
        cp_text, cp_template, cp_prov = runner_c_plus.load_plan(plan_path, statement, task_id)
    except Exception as error:
        raise MondayIntegrityError(f'C+ loader rejected plan for {task_id}: {error}') from error
    if fg_text != cp_text:
        raise MondayIntegrityError(f'FG and C+ loaders returned different plan text for {task_id}')
    if fg_template != expected_template or cp_template != expected_template:
        raise MondayIntegrityError(f'Plan injection template differs from frozen inject-v1/plan for {task_id}')
    if (fg_prov.get('artifact_sha256') != artifact_sha or cp_prov.get('artifact_sha256') != artifact_sha
            or fg_prov.get('statement_sha256') != expected_stmt_sha
            or cp_prov.get('statement_sha256') != expected_stmt_sha
            or fg_prov.get('system_prompt_sha256') != PLAN_PROMPT_SHA256
            or cp_prov.get('system_prompt_sha256') != PLAN_PROMPT_SHA256):
        raise MondayIntegrityError(f'Cross-loader provenance mismatch for {task_id}')

    raw = read_json(plan_path)
    gen = raw.get('generation') if isinstance(raw, dict) else None
    if (not isinstance(raw, dict) or not isinstance(gen, dict)
            or raw.get('task_id') != task_id
            or raw.get('prompt_id') != PLAN_PROMPT_ID
            or raw.get('requested_model') != MODEL
            or raw.get('reasoning_effort') != PLAN_EFFORT
            or raw.get('statement_sha256') != expected_stmt_sha
            or raw.get('system_prompt_sha256') != PLAN_PROMPT_SHA256
            or raw.get('validation_problems')
            or gen.get('max_completion_tokens') != PLAN_CAP
            or gen.get('timeout_seconds') != PLAN_TIMEOUT
            or gen.get('finish_reason') != 'stop'
            or gen.get('cohort_sha256') != cohort.binding_sha256):
        raise MondayIntegrityError(f'Monday plan-v1 metadata violates frozen contract for {task_id}')
    if expected_slot is not None and gen.get('request_slot') != expected_slot:
        raise MondayIntegrityError(f'Plan-v1 request slot mismatch for {task_id}')

    return {
        'task_id': task_id,
        'path': str(plan_path),
        'artifact_sha256': artifact_sha,
        'plan_text_sha256': sha256_text(fg_text),
        'statement_sha256': expected_stmt_sha,
        'prompt_sha256': PLAN_PROMPT_SHA256,
        'text': fg_text,
        'fg_provenance': fg_prov,
        'c_plus_provenance': cp_prov,
        'raw': raw,
    }


def _ledger_plan_rows(coordinator):
    books = coordinator.rows()
    h_plan = [row for row in books['H'] if row.get('arm') == 'plan-v1']
    if h_plan:
        raise MondayIntegrityError('Shared plan-v1 calls must not be billed on the H ledger')
    by_slot = {}
    for row in books['FG']:
        if row.get('arm') == 'plan-v1':
            slot = row['request_slot']
            if slot in by_slot:
                raise MondayIntegrityError(f'Duplicate plan-v1 ledger slot: {slot}')
            by_slot[slot] = row
    return by_slot


def bindings_file(cohort):
    return canonical_path(cohort.root / 'plans' / 'monday_plan_bindings.json')


def author_or_load_monday_plans(cohort, coordinator, *, purpose='monday-plan-v1'):
    """Author (once per task) or load all 20 shared Monday plan-v1 artifacts and emit bindings."""
    if not isinstance(cohort, MondayCohort) or not isinstance(coordinator, MondayBudgetCoordinator):
        raise MondayIntegrityError('Monday plan authoring requires a verified cohort and budget coordinator')
    cohort.verify()
    coordinator.verify()
    system = plan_v1_prompt()
    plans_dir = canonical_path(cohort.root / 'plans')
    plans_dir.mkdir(parents=True, exist_ok=True)
    out_bindings = bindings_file(cohort)

    with file_lease(plans_dir / 'plans.lock'):
        plan_entries = {}
        for task_id in cohort.task_ids:
            statement = cohort.statement('G', task_id)
            if cohort.statement('C+', task_id) != statement:
                raise MondayIntegrityError(f'G and C+ statements diverge for {task_id}')
            plan_path = plans_dir / f'{task_id}.plan-v1.api.json'
            slot = coordinator._slot('plan-v1', task_id, None, 1)
            if not plan_path.exists():
                receipt = coordinator.request(
                    arm='plan-v1',
                    task=task_id,
                    seed=None,
                    turn=1,
                    attempt=0,
                    campaign=cohort.binding_sha256,
                    messages=[
                        {'role': 'system', 'content': system},
                        {'role': 'user', 'content': statement},
                    ],
                    effort=PLAN_EFFORT,
                    cap=PLAN_CAP,
                    timeout=PLAN_TIMEOUT,
                    entry={
                        'kind': 'plan',
                        'prompt_id': PLAN_PROMPT_ID,
                        'purpose': purpose,
                        'prompt_sha256': PLAN_PROMPT_SHA256,
                        'statement_sha256': sha256_text(statement),
                    },
                )
                if receipt['state'] != 'completed' or receipt.get('finish_reason') != 'stop':
                    raise MondayIntegrityError(
                        f"Monday plan-v1 failed for {task_id}: {receipt['state']} / {receipt.get('finish_reason')}"
                    )
                text = receipt['text'].strip() + '\n'
                problems = guidance.validate('plan', text)
                if problems:
                    raise MondayIntegrityError(f'Invalid Monday plan-v1 for {task_id}: ' + ', '.join(problems))
                record = guidance.artifact(
                    kind='plan',
                    prompt_id=PLAN_PROMPT_ID,
                    statement=statement,
                    text=text,
                    task_id=task_id,
                    provider='scripted' if coordinator.transport is not None else 'openai-api',
                    requested_model=MODEL,
                    observed_model=receipt.get('observed_model'),
                    reasoning_effort=PLAN_EFFORT,
                    generation={
                        'interface': 'POST /v1/chat/completions',
                        'max_completion_tokens': PLAN_CAP,
                        'timeout_seconds': PLAN_TIMEOUT,
                        'finish_reason': receipt['finish_reason'],
                        'started_utc': receipt.get('started_utc'),
                        'request_id': receipt.get('request_id'),
                        'retries': 0,
                        'ledger_lane': 'FG',
                        'ledger_index': receipt['ledger_index'],
                        'ledger_profile': 'monday-fg',
                        'request_slot': slot,
                        'resume_key': receipt['resume_key'],
                        'cohort_sha256': cohort.binding_sha256,
                    },
                    usage=receipt.get('usage'),
                    latency_seconds=receipt.get('latency_seconds'),
                    cost_usd=receipt.get('cost_usd_standard'),
                    isolation={'mechanism': 'direct HTTPS request; statement-only input'},
                    label='monday-plan-v1',
                )
                guidance.save_artifact(plan_path, record)

            validated = validate_plan_cross_loaders(plan_path, cohort, task_id, expected_slot=slot)
            ledger_rows = _ledger_plan_rows(coordinator)
            row = ledger_rows.get(slot)
            if row is None or row.get('state') != 'completed':
                raise MondayIntegrityError(f'Missing completed FG ledger receipt for plan-v1 {task_id}')
            gen = validated['raw']['generation']
            if (row['ledger_index'] != gen.get('ledger_index')
                    or row['resume_key'] != gen.get('resume_key')
                    or sha256_text(row['text'].strip() + '\n') != validated['plan_text_sha256']):
                raise MondayIntegrityError(f'Plan artifact does not match FG ledger receipt for {task_id}')
            costs = request_costs(row)
            plan_entries[task_id] = {
                'task_id': task_id,
                'path': validated['path'],
                'artifact_sha256': validated['artifact_sha256'],
                'plan_text_sha256': validated['plan_text_sha256'],
                'statement_sha256': validated['statement_sha256'],
                'prompt_sha256': validated['prompt_sha256'],
                'request_slot': slot,
                'ledger_lane': 'FG',
                'ledger_index': row['ledger_index'],
                'request_id': row.get('request_id'),
                'resume_key': row['resume_key'],
                'usage': row.get('usage'),
                'token_usage': row.get('token_usage'),
                'cost_usd_standard': costs['cold_usd'],
                'cost_usd_project_cached': costs['project_cached_usd'],
                'cost_usd_conservative': costs['conservative_usd'],
                'latency_seconds': row.get('latency_seconds'),
            }

        cell_bindings = {}
        for task_id in cohort.task_ids:
            entry = plan_entries[task_id]
            for arm in PLAN_ARMS:
                for seed in SEEDS:
                    key = cell_key(arm, task_id, seed)
                    cell_bindings[key] = {
                        'cell_key': key,
                        'arm': arm,
                        'task_id': task_id,
                        'seed': seed,
                        'path': entry['path'],
                        'artifact_sha256': entry['artifact_sha256'],
                        'plan_text_sha256': entry['plan_text_sha256'],
                        'statement_sha256': entry['statement_sha256'],
                        'prompt_sha256': entry['prompt_sha256'],
                        'request_slot': entry['request_slot'],
                    }

        payload = {
            'schema': BINDINGS_SCHEMA,
            'cohort_sha256': cohort.binding_sha256,
            'prompt_id': PLAN_PROMPT_ID,
            'prompt_sha256': PLAN_PROMPT_SHA256,
            'model': MODEL,
            'effort': PLAN_EFFORT,
            'max_completion_tokens': PLAN_CAP,
            'timeout_seconds': PLAN_TIMEOUT,
            'injection': 'inject-v1/plan',
            'injection_sha256': sha256_text(guidance.INJECTION['inject-v1']['plan']),
            'g3_replan_contract': g3_replan_contract(),
            'c_plus_contract': c_plus_contract(),
            'plan_count': len(plan_entries),
            'cell_binding_count': len(cell_bindings),
            'plans': plan_entries,
            'cell_bindings': cell_bindings,
            'created_utc': utc_now(),
        }
        payload['bindings_sha256'] = digest({k: v for k, v in payload.items() if k != 'created_utc'})
        write_json(out_bindings, payload)

    verified = verify_plan_bindings(cohort, coordinator, out_bindings)
    return out_bindings, verified


def verify_plan_bindings(cohort, coordinator, bindings_path=None):
    """Fail-closed verification of all 20 shared plans, 120 C+/G cell bindings, and FG ledger receipts."""
    if not isinstance(cohort, MondayCohort) or not isinstance(coordinator, MondayBudgetCoordinator):
        raise MondayIntegrityError('Plan binding verification requires a verified cohort and budget coordinator')
    path = canonical_path(bindings_path or bindings_file(cohort))
    if not path.is_file():
        raise MondayIntegrityError(f'Missing Monday plan bindings file: {path}')
    data = read_json(path)
    if (not isinstance(data, dict)
            or data.get('schema') != BINDINGS_SCHEMA
            or data.get('cohort_sha256') != cohort.binding_sha256
            or data.get('prompt_id') != PLAN_PROMPT_ID
            or data.get('prompt_sha256') != PLAN_PROMPT_SHA256
            or data.get('model') != MODEL
            or data.get('effort') != PLAN_EFFORT
            or data.get('max_completion_tokens') != PLAN_CAP
            or data.get('timeout_seconds') != PLAN_TIMEOUT
            or data.get('injection_sha256') != sha256_text(guidance.INJECTION['inject-v1']['plan'])
            or data.get('g3_replan_contract') != g3_replan_contract()
            or data.get('c_plus_contract') != c_plus_contract()):
        raise MondayIntegrityError('Monday plan bindings header or contract mismatch')

    recomputed_sha = digest({k: v for k, v in data.items() if k not in ('created_utc', 'bindings_sha256')})
    if not is_sha(data.get('bindings_sha256')) or data['bindings_sha256'] != recomputed_sha:
        raise MondayIntegrityError('Monday plan bindings digest mismatch')

    plans = data.get('plans')
    cells = data.get('cell_bindings')
    if (not isinstance(plans, dict) or not isinstance(cells, dict)
            or set(plans) != set(cohort.task_ids) or len(plans) != 20
            or data.get('plan_count') != 20 or data.get('cell_binding_count') != 120):
        raise MondayIntegrityError('Monday plan bindings must cover exactly 20 tasks and 120 C+/G cells')

    expected_cell_keys = {cell_key(arm, t, s) for arm in PLAN_ARMS for t in cohort.task_ids for s in SEEDS}
    if set(cells) != expected_cell_keys:
        raise MondayIntegrityError('Monday plan cell bindings do not match the exact 120 C+/G cell matrix')

    ledger_rows = _ledger_plan_rows(coordinator)
    if len(ledger_rows) != 20:
        raise MondayIntegrityError(f'Expected exactly 20 plan-v1 ledger calls, found {len(ledger_rows)}')

    for task_id in cohort.task_ids:
        entry = plans[task_id]
        slot = coordinator._slot('plan-v1', task_id, None, 1)
        validated = validate_plan_cross_loaders(entry['path'], cohort, task_id, expected_slot=slot)
        if (entry.get('artifact_sha256') != validated['artifact_sha256']
                or entry.get('plan_text_sha256') != validated['plan_text_sha256']
                or entry.get('statement_sha256') != validated['statement_sha256']
                or entry.get('prompt_sha256') != PLAN_PROMPT_SHA256
                or entry.get('request_slot') != slot
                or entry.get('ledger_lane') != 'FG'):
            raise MondayIntegrityError(f'Monday plan binding hash drift for {task_id}')
        row = ledger_rows.get(slot)
        if (row is None or row.get('state') != 'completed'
                or row.get('ledger_index') != entry.get('ledger_index')
                or row.get('resume_key') != entry.get('resume_key')
                or sha256_text(row['text'].strip() + '\n') != validated['plan_text_sha256']):
            raise MondayIntegrityError(f'Monday plan ledger reconciliation failed for {task_id}')
        for arm in PLAN_ARMS:
            for seed in SEEDS:
                key = cell_key(arm, task_id, seed)
                cb = cells[key]
                if (cb.get('arm') != arm or cb.get('task_id') != task_id or cb.get('seed') != seed
                        or cb.get('path') != entry['path']
                        or cb.get('artifact_sha256') != entry['artifact_sha256']
                        or cb.get('plan_text_sha256') != entry['plan_text_sha256']
                        or cb.get('statement_sha256') != entry['statement_sha256']
                        or cb.get('prompt_sha256') != PLAN_PROMPT_SHA256
                        or cb.get('request_slot') != slot):
                    raise MondayIntegrityError(f'Cell plan binding mismatch for {key}')

    return data
