"""Run C+ on the frozen F/G local runtime, or emit its provisional definition."""
import argparse
import json
import shutil
import time
from pathlib import Path

from fg import g3_replan
from guided_agent import agent_config, backend, guidance
from guided_agent.common import (
    ACTIONS, MODEL, PROFILE, REPAIRS, REPO, SECONDS, SEED, host_identity, read_json, settings, sha256_file,
    sha256_text, utc_now, write_json,
)
from guided_agent.tasks import load_statement
from local_agent.cli import verify
from local_agent.platform_support import model_lock

from . import c_plus, ledger_h

BUDGETS = {'actions': ACTIONS, 'repairs': REPAIRS, 'seconds': SECONDS, 'request_seconds': 180}


def load_plan(path, statement, task_id):
    from fg import runner_fg

    frozen_prompt = c_plus.plan_v1_prompt()
    artifact = read_json(path)
    if artifact.get('planning_prompt') != frozen_prompt or artifact.get('system_prompt') != frozen_prompt:
        raise ValueError('The plan artifact contains a different system prompt from frozen C')
    text, template, provenance = runner_fg._load_plan({'arm': 'C', 'plan': path}, statement, task_id)
    if provenance['system_prompt_sha256'] != c_plus.PLAN_V1_SHA256:
        raise ValueError('The plan artifact does not record the frozen plan-v1 prompt')
    return text, template, provenance


def author_plan(task_id, *, study=None, purpose='h1-plan-v1', transport=None):
    """Author a shared exact-C artifact when the cohort has no reusable plan."""
    study = ledger_h.study_root(study)
    system = c_plus.plan_v1_prompt()
    statement = load_statement(study, task_id)
    out = study / 'guidance' / 'h1-plans' / f'{task_id}.plan-v1.api.json'
    if out.exists():
        load_plan(out, statement, task_id)
        return out
    identity = {'task_id': task_id, 'prompt_id': 'plan-v1', 'stage': 'upfront_plan'}
    result = ledger_h.api_chat(
        messages=[{'role': 'system', 'content': system}, {'role': 'user', 'content': statement}],
        entry=identity | {'kind': 'plan', 'purpose': purpose, 'prompt_sha256': c_plus.PLAN_V1_SHA256},
        identity=identity, study=study, effort=c_plus.EFFORT, max_completion_tokens=c_plus.PLAN_CAP,
        timeout=c_plus.PLAN_TIMEOUT, transport=transport,
    )
    if result['state'] != 'completed' or result.get('finish_reason') != 'stop':
        raise RuntimeError(f"plan-v1 failed: {result['state']} / {result.get('finish_reason')}"
                           f" (H1 ledger index {result['ledger_index']})")
    # Official API author normalizes whitespace before constructing the artifact.
    text = result['text'].strip() + '\n'
    problems = guidance.validate('plan', text)
    if problems:
        raise ValueError('Invalid plan-v1 response: ' + ', '.join(problems))
    record = guidance.artifact(
        kind='plan', prompt_id='plan-v1', statement=statement, text=text, task_id=task_id,
        provider='openai-api' if transport is None else 'scripted', requested_model=ledger_h.MODEL,
        observed_model=result.get('observed_model'), reasoning_effort=c_plus.EFFORT,
        generation={'interface': 'POST /v1/chat/completions', 'max_completion_tokens': c_plus.PLAN_CAP,
                    'finish_reason': result['finish_reason'], 'started_utc': result['started_utc'],
                    'request_id': result.get('request_id'), 'retries': 0, 'ledger_index': result['ledger_index'],
                    'ledger_profile': ledger_h.PROFILE, 'resume_key': result['resume_key']},
        usage=result['usage'], latency_seconds=result['latency_seconds'], cost_usd=result['cost_usd_standard'],
        isolation={'mechanism': 'direct HTTPS request; statement-only input'}, label='h1-plans',
    )
    # Concurrent authors share the same durable API receipt. Serialize artifact publication too.
    with ledger_h.H1Ledger(study)._locked():
        if out.exists():
            prior, _, _ = load_plan(out, statement, task_id)
            if prior != text:
                raise ValueError('Another author published a different plan-v1 artifact')
        else:
            guidance.save_artifact(out, record)
    return out


def definition():
    g_prompt = 'G3-replan-v1'
    g_model = {'model': ledger_h.MODEL, 'reasoning_effort': c_plus.EFFORT,
               'max_completion_tokens': c_plus.REPLAN_CAP, 'timeout_seconds': c_plus.REPLAN_TIMEOUT}
    return {
        'schema': 'csc2108-h1-c-plus-definition-v1', 'condition': c_plus.ARM, 'status': 'provisional',
        'source_sha256': {path.relative_to(REPO).as_posix(): sha256_file(path)
                          for path in sorted(Path(__file__).parent.glob('*.py'))},
        'frozen_dependency_sha256': {name: sha256_file(REPO / name) for name in (
            'fg/runner_fg.py', 'fg/g3_replan.py', 'fg/g2_replan.py', 'fg/ledger_fg.py',
            'guided_agent/providers.py', 'guided_agent/guidance.py', 'guided_agent/backend.py',
        )},
        'local': {'agent': 'frozen-v6', 'model': MODEL, 'profile': PROFILE, 'budgets': BUDGETS},
        'upfront_plan': (g_model | {'prompt_id': 'plan-v1', 'prompt_sha256': sha256_text(c_plus.plan_v1_prompt()),
                                   'injection': 'inject-v1/plan',
                                   'injection_sha256': sha256_text(guidance.INJECTION['inject-v1']['plan']),
                                   'max_completion_tokens': c_plus.PLAN_CAP, 'timeout_seconds': c_plus.PLAN_TIMEOUT}),
        'replan': (g_model | {'max_calls': 1, 'prompt_id': c_plus.PROMPT_ID,
                             'prompt_template_sha256': c_plus.PROMPT_SHA256,
                             'user_template_sha256': sha256_text(c_plus.USER_TEMPLATE),
                             'delivery_template_sha256': c_plus.DELIVERY_SHA256}),
        'ledger': {'profile': ledger_h.PROFILE, 'filename': ledger_h.FILENAME, 'max_requests': ledger_h.MAX_REQUESTS,
                   'max_conservative_usd': ledger_h.MAX_CONSERVATIVE_USD},
        'g3_reference': {'arm': 'G3-replan', 'prompt_id': g_prompt,
                         'prompt_sha256': g3_replan.prompt_sha256()[g_prompt],
                         'delivery_sha256': sha256_text(g3_replan.DELIVERY_G3_MATCHED)},
        'g3_match': {
            'upfront_plan': 'Same statement-bound plan-v1 for the cohort and same inject-v1 first message.',
            'local_runtime': 'Same frozen-v6 model, sampler, prompt, seed, judge routing and local budgets.',
            'trigger': 'First qualifying public failure, using g3_replan.is_qualifying_public_failure.',
            'guards': 'Same pre-delivery action, open-repair-group and deadline checks; first guarded slot is spent.',
            'timing': 'Same runner hook after the public observation and before the next query; frontier wait is '
                      'excluded from the local clocks, with the same container lifetime allowance.',
            'frontier_cap': 'At most one additional call at medium effort, 6000 completion tokens and 300 s timeout.',
            'delivery': 'Byte-identical DELIVERY_G3_MATCHED, including PROCEDURE_TAIL_V2. KEEP adds no message.',
        },
        'g3_nonmatch': {
            'frontier_input': {'C+': ['Raw statement', 'Original plan-v1', 'Generic public-failure notice'],
                               'G3-replan': list(g3_replan.PACKET_SECTIONS['replan'])},
            'output': 'KEEP or a standalone numbered algorithmic plan; G3 requests a diagnosis, defect class, '
                      'a decision and a grounded repair recipe with checks. C+ has no RETAIN-and-fix branch.',
            'accounting': 'Isolated H1 ledger, with an atomic ledger-row cache for completed and uncertain requests. '
                          'Cache keys bind task, seed, original plan, realized first failure and exact request.',
            'logging': 'Local C+ records omit the G3 diagnosis packet and separate defect class.',
        },
    }


def run_attempt(spec, *, transport=None):
    """Compose the frozen runner seams with only the C+ controller enabled."""
    from fg import runner_fg
    from guided_agent.runner import coding_usage, exit_status

    if spec.get('arm', c_plus.ARM) != c_plus.ARM or spec.get('ledger_profile', ledger_h.PROFILE) != ledger_h.PROFILE:
        raise ValueError('This runner accepts only C+ on the h1 profile')
    study = ledger_h.study_root(spec.get('study'))
    task_id, run_id = spec['task_id'], spec['run_id']
    out = Path(spec['output']).resolve()
    if not out.is_relative_to(study) or out == study:
        raise ValueError('C+ output must be under the active H1 study root')
    agent_dir = out / ('agent-' + run_id)
    if agent_dir.parent != out:
        raise ValueError('Invalid run_id')
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / 'spec.json', spec)
    seed = int(spec.get('seed', SEED))
    attempts = []
    controller = None
    start = time.monotonic()
    record = {'run_id': run_id, 'task_id': task_id, 'arm': c_plus.ARM, 'condition': c_plus.ARM, 'seed': seed,
              'batch': spec.get('batch'), 'cohort': spec.get('cohort'), 'state_id': spec.get('state_id'),
              'coding_model': MODEL, 'profile': PROFILE, 'budgets': BUDGETS, 'ledger_profile': ledger_h.PROFILE,
              'started_utc': utc_now(), 'injection': 'inject-v1', 'exit_status': 'infra_error',
              'submission_sha256': None, 'n_actions': 0, 'n_repairs': 0, 'usage': {'coding': [], 'guidance': []}}
    try:
        statement = load_statement(study, task_id)
        host = settings(spec.get('backend', 'auto'))
        record.update(host_identity=host_identity(), host_backend=host.backend, source=runner_fg.source_state())
        record['frozen_verification'] = {key: value for key, value in verify(settings=host).items()
                                         if key in ('frozen_files_verified', 'model_digest', 'selection_sha256',
                                                    'system_prompt_sha256', 'packages', 'ollama', 'image_ids')}
        plan_text, template, record['plan_provenance'] = load_plan(spec['plan'], statement, task_id)
        controller = c_plus.CPlusController(
            statement=statement, plan_text=plan_text, task_id=task_id, seed=seed, study=study,
            purpose=spec.get('purpose') or 'h1-c-plus-replan', transport=transport,
        )
        agent_id, agent_definition, agent_sha = agent_config.resolve('frozen-v6')
        record['agent_config'] = {'id': agent_id, 'definition': agent_definition, 'definition_sha256': agent_sha,
                                  'module_sha256': sha256_file(agent_config.__file__)}
        record['c_plus_definition'] = definition()
        runtime = backend.frozen_runtime(host)
        base, record['host_adapter'] = backend.host_base_function(runtime, host)
        judge = backend.judge_client(study, 'public')
        info = judge.up()
        if task_id not in info.get('tasks', []):
            raise RuntimeError('judge-public does not hold this task')
        record['judge_public'] = {key: info.get(key) for key in ('judge_version', 'suite', 'tests_sha256', 'fingerprint')}
        record['judge_public']['container'] = judge.name

        classes = runner_fg.make_classes(runtime, judge=judge, task_id=task_id, attempts=attempts,
                                         guidance_text=plan_text, template=template, controller=controller)
        run = backend.bound_run(base, *classes, {})
        coding_start = time.monotonic()
        with model_lock(host):
            frozen = run(study / 'bundles' / task_id, agent_dir, MODEL, PROFILE, seed=seed, actions=ACTIONS,
                         repairs=REPAIRS, seconds=SECONDS)
        record['local_coding_seconds'] = round(time.monotonic() - coding_start, 3)
        record['local_coding_seconds_net'] = round(record['local_coding_seconds']
                                                   - controller.record['frontier_wait_seconds'], 3)
        record['frozen_result'] = str(agent_dir / 'result.json')
        record.update(raw_exit_status=frozen.get('status'), exit_status=exit_status(frozen),
                      n_actions=frozen.get('actions', 0), n_repairs=frozen.get('repairs', 0),
                      frozen_error={key: frozen[key] for key in ('error_type', 'error') if frozen.get(key)})
        record['usage']['coding'] = coding_usage(agent_dir)
        for key in ('format_errors', 'model_calls', 'token_telemetry_complete', 'sampler_wire_verified', 'inference',
                    'context_events', 'elapsed_seconds', 'profile_config'):
            record[key] = frozen.get(key)
        record['model_digest'] = next((model.get('digest') for model in (frozen.get('tags') or {}).get('models', [])
                                       if model.get('name') == MODEL), None)
        solution = agent_dir / 'solution.py'
        if solution.exists():
            shutil.copyfile(solution, out / 'submission.py')
            record['submission_sha256'] = sha256_file(out / 'submission.py')
    except Exception as error:
        record['setup_error'] = f'{type(error).__name__}: {error}'
    finally:
        if controller is not None:
            result = controller.record
            record['c_plus'] = result | {'observations': controller.observations}
            record['frontier_wait_seconds'] = result['frontier_wait_seconds']
            record['guidance'] = {'kind': 'c-plus', 'triggered': result['trigger_observed'],
                                  'requested': result['frontier_requested'], 'delivered': result['delivered'],
                                  'decision': result['decision'], 'error': result['error_category']}
            if result['usage'] is not None:
                record['usage']['guidance'] = [{'usage': result['usage'], 'cost_usd': result['cost_usd_standard'],
                                                'cache_hit': result['cache_hit']}]
        (out / 'attempts.jsonl').write_text(''.join(json.dumps(a) + '\n' for a in attempts), encoding='utf-8')
        record['public_attempts'] = len(attempts)
        record['public_trace'] = [{'action': a['action'], 'status': a['result'].get('status'),
                                   'verdict': (a['result'].get('first_failure') or {}).get('verdict'),
                                   'passed': a['result'].get('passed'), 'total': a['result'].get('total'),
                                   'sha': (a['source_sha256'] or '')[:12]} for a in attempts]
        record.update(wall_seconds=round(time.monotonic() - start, 2), finished_utc=utc_now())
        write_json(out / 'result.json', record)
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('definition')
    run = sub.add_parser('run')
    run.add_argument('spec', type=Path)
    author = sub.add_parser('author-plan')
    author.add_argument('task_id')
    args = parser.parse_args(argv)
    if args.command == 'definition':
        print(json.dumps(definition(), indent=2))
    elif args.command == 'author-plan':
        print(author_plan(args.task_id))
    else:
        result = run_attempt(read_json(args.spec))
        print(json.dumps(result, indent=2))
        return int(result['exit_status'] == 'infra_error'
                   or (result.get('c_plus') or {}).get('error_category') in (
                       'ledger_refusal', 'provider_failure', 'provider_outcome_unknown', 'frontier_error'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
