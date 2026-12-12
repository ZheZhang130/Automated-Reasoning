"""Validate and export the single 60-task historical F/G benchmark extension.

The original export and private F/G study are read-only inputs. Exported rows
are constructed from allowlisted fields and scanned with the FG3 export policy.
"""
from __future__ import annotations

import argparse
import csv
import json
import io
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import analyze_fg, analyze_fg3, bench, bench_analysis, export_fg3
from .economics_fg2 import _row_conservative_cost, _row_standard_cost

ARCHIVE_COMMIT = 'b4d944ce78efd53c1b712275c1c713441aac36e4'
ARCHIVE_RUN_COMMIT = 'bf160d8958549e2c0957b4be1034fa6905201d0f'
ARCHIVE_REPORT = (
    f'https://github.com/ZheZhang130/Automated-Reasoning/blob/{ARCHIVE_COMMIT}'
    '/results/final-main/report/report.md'
)
ARCHIVE_PASSES = dict(zip('ABCDE', (96, 174, 129, 98, 99)))
ARMS = {'F': 'F3-verify', 'G': 'G3-replan'}
SEEDS = (2108, 2109, 2110)
LEVELS = ('easy', 'medium', 'hard')
JUDGE_ISSUES = {'lcb-atcoder-abc388_d', 'lcb-atcoder-abc392_f'}
PROCESS_KEYS = (
    'review_status', 'trigger_reason', 'trigger_verdict', 'decision', 'defect_class', 'trigger_policy',
    'gate_label', 'gate_counts', 'gate_witness_kind', 'spec_status', 'spec_reference_status', 'spec_admitted',
    'spec_quarantined', 'spec_bug', 'rechecks', 'recheck_labels', 'recheck_notes_delivered', 'rolled_back',
    'actions_after_trigger', 'trigger_action', 'local_actions_after_delivery', 'public_tests_after_delivery',
    'candidate_changed_after', 'prompt_id', 'prompt_sha256', 'messages_sha256', 'response_sha256',
    'cache_hits', 'trigger_candidate_sha256', 'judged_candidate_sha256', 'spec_bank_sha256',
    'triggered', 'requested', 'delivered', 'abstained',
)
TASK_KEYS = (
    'statement_sha256', 'public_sha256', 'hidden_sha256', 'hidden_judge_sha256', 'n_hidden', 'bundle_sha256',
)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def jsonl(path):
    with path.open(encoding='utf-8-sig') as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def take(obj, keys):
    return {key: obj[key] for key in keys if key in obj}


def get_sums(rows, keys):
    rows = list(rows)
    return {key: sum(row.get(key) or 0 for row in rows) for key in keys}


def archive_input(root):
    manifest = read_json(root / 'MANIFEST.json')
    digests = {entry['path']: entry['sha256'] for entry in manifest['entries']}

    def verified(rel):
        path = root / rel
        require(bench.sha256_file(path) == digests.get(rel), f'Archived SHA mismatch for {rel}')
        return path

    provenance = read_json(verified('batch/provenance.json'))
    require(provenance['git']['commit'] == ARCHIVE_RUN_COMMIT, 'Unexpected original A–E execution commit')
    tasks = read_json(verified('study/tasks-manifest.json'))['tasks']
    difficulty = {task: row['difficulty'] for task, row in tasks.items()}
    require(Counter(difficulty.values()) == dict.fromkeys(LEVELS, 20), 'Original cohort is not the 60 balanced tasks')

    with verified('report/runs.csv').open(newline='', encoding='utf-8-sig') as handle:
        csv_rows = list(csv.DictReader(handle))
    official = {row['run_id']: row for row in csv_rows}
    require(len(official) == len(csv_rows) == 900, 'Original report must have 900 unique runs')
    rows, plans = {}, {}
    for task in tasks:
        rel = f'guidance/final-plans/{task}.plan-v1.api.json'
        path = verified(rel)
        artifact = read_json(path)
        require(artifact['task_id'] == task and artifact['prompt_id'] == 'plan-v1'
                and artifact['statement_sha256'] == tasks[task]['statement_sha256'], f'Invalid original plan for {task}')
        plans[task] = take(artifact, ('cost_usd', 'latency_seconds', 'system_prompt_sha256', 'usage')) | {
            'sha256': digests[rel],
        }

    public_hashes, hidden_hashes = set(), set()
    for item in jsonl(verified('batch/measurements.jsonl')):
        identity, correctness = item['identity'], item['correctness']
        run_id = identity['run_id']
        task, seed, arm = identity['task_id'], int(identity['seed']), identity['condition']
        source = official[run_id]
        key = (task, seed, arm)
        outcome = read_json(verified(f'batch/eval/{run_id}.json'))
        require(key not in rows and (task, seed, arm) == (source['task_id'], int(source['seed']), source['condition'])
                and outcome['run_id'] == run_id and outcome['task_id'] == task and outcome['condition'] == arm
                and correctness['hidden_status'] == outcome['status'] == source['hidden_status']
                and source['state'] == 'scored' and identity['source_commit'] == ARCHIVE_RUN_COMMIT,
                f'Archived identity or verdict mismatch for {run_id}')
        public_hashes.add(identity['judge_public_tests_sha256'])
        hidden_hashes.add(outcome['judge_tests_sha256'])
        if outcome['submission_sha256'] is not None:
            rel = f"batch/runs/{source['run_dir']}/submission.py"
            require(bench.sha256_file(verified(rel)) == outcome['submission_sha256']
                    and outcome['tests_sha256'] == tasks[task]['hidden_judge_sha256'],
                    f'Archived submission or task suite mismatch for {run_id}')
        else:
            require(outcome['status'] == 'missing_submission', f'Archived missing submission mismatch for {run_id}')
        passed = outcome['status'] == 'pass'
        require(passed == (source['passed'] == 'True'), f'Archived pass disagrees for {run_id}')
        guidance = item['condition'].get('guidance') or {}
        diagnosis = item['condition'].get('diagnosis') or {}
        perf, local = item['time'], item['local_inference']
        requests = item['frontier']['requests']
        upfront = [row for row in requests if row.get('upfront')]
        recurring = [row for row in requests if not row.get('upfront')]
        rows[key] = {
            'task_id': task, 'seed': seed, 'condition': arm, 'batch': 'final-main', 'run_id': run_id,
            'difficulty': difficulty[task], 'study': 'original A–E', 'run_commit': ARCHIVE_RUN_COMMIT,
            'ollama_version': None if arm == 'B' else '0.40.17', 'local_model_digest': identity['coding_model_digest'],
            'status': 'scored', 'passed': passed, 'historical_exposure': source['exposure_subgroup'],
            'archive_run_directory': source['run_dir'], 'submission_sha256': outcome['submission_sha256'],
            'plan_sha256': plans[task]['sha256'] if arm == 'C' else None,
            'guidance_sha256': identity['guidance_artifact_sha256'], 'public_suite_sha256': identity[
                'judge_public_tests_sha256'],
            'hidden_suite_sha256': outcome['judge_tests_sha256'], 'task_hidden_sha256': outcome.get('tests_sha256'),
            'judge_image_id': provenance['judge']['image_id'],
            'hidden_status': outcome['status'], 'hidden_passed': correctness['hidden_passed'],
            'hidden_total': correctness['hidden_total'], 'public_pass': correctness['public_pass'],
            'public_test_attempts': correctness['public_tests_invoked'], 'exit': correctness['exit_status'],
            'context_overflow': correctness['context_overflow'], 'actions': item['agent']['actions'],
            'repairs': item['agent']['repairs'], 'local_prompt_tokens': local['prompt_tokens'],
            'local_completion_tokens': local['completion_tokens'], 'local_inference_seconds':
                local['total_inference_seconds'], 'local_truncations': local['truncated_responses'],
            'wall_seconds': perf['wall_seconds'], 'local_coding_seconds': perf['local_coding_seconds'],
            'frontier_wait_seconds': perf['frontier_seconds'],
            'cold_wall_seconds': float(source['cold_start_seconds']) if source['cold_start_seconds'] else None,
            'frontier_slice': get_sums(recurring, ('input_tokens', 'output_tokens', 'reasoning_tokens',
                                                    'cached_input_tokens', 'cost_usd')),
            'frontier_requests': len(recurring), 'upfront_requests': len(upfront),
            'upfront': get_sums(upfront, ('input_tokens', 'output_tokens', 'cost_usd')),
            'process': {'triggered': diagnosis.get('triggered'), 'delivered':
                        diagnosis.get('delivered') if arm == 'E' else guidance.get('delivered')},
        }

    expected = {(task, seed, arm) for task in tasks for seed in SEEDS for arm in ARCHIVE_PASSES}
    require(set(rows) == expected, 'Archived A–E grid differs from the registered task/seed allocation')
    require(Counter(row['condition'] for row in rows.values() if row['passed']) == ARCHIVE_PASSES,
            'Archived A–E pass totals do not match the official export')
    require(len(public_hashes) == len(hidden_hashes) == 1 and None not in public_hashes | hidden_hashes,
            'Archived suite provenance is inconsistent')
    return rows, tasks, plans, provenance, public_hashes.pop(), hidden_hashes.pop()


def load_specs(paths, study, plans):
    batches, seen = {}, set()
    for path in paths:
        specs = read_json(path)
        require(specs, f'Empty specs file {path.name}')
        name = specs[0]['batch']
        require(name not in batches, f'Duplicate specs for {name}')
        batches[name] = (path, specs)
        for spec in specs:
            task, seed, label = spec['task_id'], spec['seed'], spec['bench']['label']
            name_and_id = (name, spec['run_id'])
            expected_out = study / 'runs' / name / spec['run_id']
            require(spec['batch'] == name and label in ARMS and spec['arm'] == ARMS[label]
                    and spec['bench']['lane'] == 'gpu' and spec['bench']['role'] == 'primary'
                    and Path(spec['output']).resolve() == expected_out.resolve()
                    and task in plans and seed in SEEDS and name_and_id not in seen
                    and ((spec.get('f3') or {}).get('stress_policy') == 'trigger' if label == 'F'
                         else (spec.get('g3') or {}).get('trigger_policy') == 'strict'),
                    f'Out-of-scope or duplicated spec {spec["run_id"]}')
            seen.add(name_and_id)
            require(bench.sha256_file(spec['plan']) == plans[task]['sha256'],
                    f'Original plan bytes differ for {spec["run_id"]}')
    expected = Counter((task, seed, arm) for task in plans for seed in SEEDS for arm in ARMS)
    actual = Counter((s['task_id'], s['seed'], s['bench']['label']) for _, specs in batches.values() for s in specs)
    require(actual == expected and len(batches) == 3, 'F/G specs differ from the registered 360 primary cells')
    return batches


def exposure_registry(path, tasks):
    source = read_json(path)['tasks']
    require(set(source) == set(tasks), 'Exposure registry differs from the original task manifest')
    return {task: {'stages': sorted(set(record['stages'])), 'exposure_subgroup': record['exposure_subgroup'],
                   'original_exposure_class': record.get('original_exposure_class')}
            for task, record in source.items()}


def prefix_match(row, rec, run_dir, historical_dir, original):
    if not row['process'].get('delivered') or historical_dir is None:
        return {}
    control_dir = historical_dir / 'runs' / 'final-main' / original['archive_run_directory']
    control = analyze_fg3._requests(control_dir)
    current = analyze_fg3._requests(run_dir)
    ctrl = rec.get('f3') or rec.get('g') or {}
    intervention = next(iter(ctrl.get('interventions') or ()), {})
    digest = ctrl.get('message_sha256') or intervention.get('message_sha256')
    delivered_index = analyze_fg3.first_request_with_message(run_dir, digest)
    if delivered_index is None or delivered_index == 0 or len(control) < delivered_index:
        return {}
    same_requests = current[:delivered_index] == control[:delivered_index]
    current_replies, control_replies = analyze_fg._responses(run_dir), analyze_fg._responses(control_dir)
    same_replies = (current_replies[:delivered_index] == control_replies[:delivered_index]
                    if min(len(current_replies), len(control_replies)) >= delivered_index else None)
    attempts_path = control_dir / 'attempts.jsonl'
    matching_state = None
    if attempts_path.is_file():
        record = row['process']
        current_hash, judge_hash = record.get('trigger_candidate_sha256'), record.get('judged_candidate_sha256')
        action = record.get('trigger_action')
        for attempt in jsonl(attempts_path):
            if action is not None and attempt['action'] == action and current_hash and judge_hash:
                matching_state = current_hash == judge_hash == attempt.get('source_sha256')
                break
    return {'archive_prefix_identical_before_delivery': same_requests,
            'archive_reply_prefix_identical_before_delivery': same_replies,
            'archive_trigger_bytes_identical': matching_state,
            'archive_verified_trajectory_prefix': same_requests and same_replies is True and matching_state is True}


def fg_input(study, batches, binding, tasks, plans, original, historical_dir=None):
    archive_prov, public_hash, hidden_hash = binding
    expected_judge = archive_prov['judge']['image_id']
    rows, evidence, retries = [], {}, []
    for name, (path, specs) in batches.items():
        batch = study / 'runs' / name
        prov_path = batch / 'bench-provenance.json'
        preflight_path = study / 'ops-logs' / f'preflight-{name}.json'
        provenance = read_json(prov_path) if prov_path.is_file() else {}
        preflight = read_json(preflight_path) if preflight_path.is_file() else {}
        preflight_info = preflight.get('info') or {}
        done = study / 'ops-logs' / f'DONE_{name}'
        partial = study / 'ops-logs' / f'partial-score-{name}.json'
        proof = {
            'specs_file_sha256': bench.sha256_file(path), 'specs_canonical_sha256': bench.canonical_sha(specs),
            'strict_preflight_ready': preflight.get('ready') is True
                and preflight_info.get('mode') == 'strict',
            'strict_preflight_sha256': bench.sha256_file(preflight_path) if preflight_path.is_file() else None,
            'preflight_checks': take(preflight_info, ('model_digest', 'ollama_version', 'ollama_binary_sha256',
                                                      'images', 'ledger_profile', 'planned', 'free_gb')),
            'preflight_warning_count': len(preflight.get('warnings') or []),
            'done_marker_valid': done.is_file() and done.read_text(encoding='utf-8-sig').split()[:1] == [name],
            'runner_commit': (provenance.get('git') or {}).get('commit'),
            'runner_clean': (provenance.get('git') or {}).get('dirty') is False,
            'freeze_sha256': provenance.get('freeze_manifest_sha256'),
            'ollama': take(provenance.get('ollama') or {}, ('version', 'model_digest', 'quantization')),
        }
        evidence[name] = proof
        if provenance:
            require(proof['specs_canonical_sha256'] == provenance['specs_sha256']
                    and proof['ollama'].get('version') == '0.40.19' and proof['runner_clean'],
                    f'Batch provenance disagrees with the pinned campaign for {name}')
        if partial.is_file():
            receipt = read_json(partial)
            require(receipt['batch'] == name and receipt['freeze_sha256'] == proof['freeze_sha256']
                    and receipt['specs_sha256'] == proof['specs_file_sha256']
                    and receipt['strict_preflight_ready'] is True, f'Invalid selective scoring receipt for {name}')
            proof['partial_scoring_receipt'] = take(receipt, ('scored', 'unresolved', 'utc'))
        quarantine_log = batch / '_quarantine' / 'QUARANTINE_LOG.jsonl'
        if quarantine_log.is_file():
            retries.extend(retry_evidence(row, quarantine_log.parent) for row in jsonl(quarantine_log))
        for spec in specs:
            row = fg_attempt(spec, proof, expected_judge, public_hash, hidden_hash, tasks, plans)
            if historical_dir and row['process'].get('delivered'):
                row.update(prefix_match(
                    row, read_json(Path(spec['output']) / 'result.json'), Path(spec['output']), historical_dir,
                    original[(row['task_id'], row['seed'], 'C')],
                ))
            rows.append(row)
    return rows, evidence, retries


def retry_evidence(entry, root):
    output = take(entry, ('utc', 'run', 'reason', 'moved_to'))
    name = entry['moved_to']
    require(Path(name).name == name, 'Unsafe quarantine directory name')
    result_path = root / name / 'result.json'
    if not result_path.is_file():
        return output
    record = read_json(result_path)
    error = record.get('frozen_error') or {}
    text = str(error.get('error') or '').lower()
    inference = record.get('inference') or {}
    usage = (record.get('usage') or {}).get('coding') or []
    last = usage[-1] if usage else {}
    output.update(
        exit_status=record.get('exit_status'), raw_exit_status=record.get('raw_exit_status'),
        error_type=error.get('error_type'), wall_seconds=record.get('wall_seconds'),
        local_inference_seconds=sum(inference.get(key) or 0 for key in
                                    ('prompt_eval_duration', 'eval_duration', 'load_duration')) / 1e9,
        last_successful_context_tokens=(last.get('prompt_tokens') or 0) + (last.get('completion_tokens') or 0),
        ollama_connection_reset=error.get('error_type') == 'APIConnectionError'
        and ('connection reset' in text or 'forcibly closed' in text),
    )
    return output


def fg_attempt(spec, proof, expected_judge, public_hash, hidden_hash, tasks, plans):
    run_id, task, seed = spec['run_id'], spec['task_id'], spec['seed']
    run = Path(spec['output'])
    result_path = run / 'result.json'
    row = {
        'task_id': task, 'seed': seed, 'condition': spec['bench']['label'], 'batch': spec['batch'], 'run_id': run_id,
        'difficulty': tasks[task]['difficulty'], 'study': 'historical F/G extension',
        'run_commit': proof['runner_commit'], 'ollama_version': proof['ollama'].get('version'),
        'local_model_digest': proof['ollama'].get('model_digest'), 'plan_sha256': plans[task]['sha256'],
        'plan_reused_from': 'original C plan-v1', 'judge_image_id': expected_judge,
        'status': 'pending', 'passed': None, 'process': {},
    }
    if not result_path.is_file():
        return row
    rec = read_json(result_path)
    require((rec['run_id'], rec['task_id'], int(rec['seed']), rec['arm']) == (run_id, task, seed, spec['arm'])
            and read_json(run / 'spec.json') == spec, f'F/G run identity differs from schedule for {run_id}')
    status = bench.classify(rec)
    exit_status = rec['exit_status']
    frozen_error = rec.get('frozen_error') or {}
    error_text = str(frozen_error.get('error') or '').lower()
    context_overflow = exit_status == 'context_overflow' or (
        frozen_error.get('error_type') in ('ContextWindowExceededError', 'ContextLengthExceededError')
        or 'context_length_exceeded' in error_text
    )
    row.update(exit=exit_status, status=status, context_overflow=context_overflow,
               reported_context_events=len(rec.get('context_events') or []))
    if status != 'done':
        return row
    judge = rec.get('judge_public') or {}
    plan = rec.get('plan_provenance') or {}
    require(plan.get('artifact_sha256') == row['plan_sha256'] and judge.get('image_id') == expected_judge
            and judge.get('tests_sha256') == public_hash
            and (rec.get('source') or {}).get('commit') == proof['runner_commit']
            and rec.get('model_digest') == proof['ollama'].get('model_digest'),
            f'F/G run provenance differs from the archive or freeze for {run_id}')
    control = (analyze_fg3.extract_f3 if row['condition'] == 'F' else analyze_fg3.extract_g3)(rec, run)
    inference = rec.get('inference') or {}
    attempts = rec.get('public_trace') or []
    process = take(control, PROCESS_KEYS)
    process['judge_candidate_match'] = (
        control['trigger_candidate_sha256'] == control['judged_candidate_sha256']
        if control.get('trigger_candidate_sha256') and control.get('judged_candidate_sha256') else None
    )
    integrity = []
    if control.get('requested') and process['judge_candidate_match'] is not True:
        integrity.append('missing_or_mismatched_judged_candidate')
    raw_control = rec.get('f3') or rec.get('g') or {}
    if control.get('delivered'):
        first = next(iter(raw_control.get('interventions') or ()), {})
        digest = raw_control.get('message_sha256') or first.get('message_sha256')
        if not digest or analyze_fg3.first_request_with_message(run, digest) is None:
            integrity.append('delivery_absent_from_request_log')
    process['integrity_flags'] = integrity
    process['public_reach'] = (
        any(event.get('status') == 'pass' for event in attempts) if row['condition'] == 'F'
        else any(event.get('verdict') in ('WA', 'RE', 'TLE', 'CE') for event in attempts)
    )
    process['public_pass_after_delivery'] = (
        any(event.get('status') == 'pass' and event.get('action', 0) > (control.get('trigger_action') or 0)
            for event in attempts) if process.get('delivered') else None
    )
    rollback = (rec.get('f3') or {}).get('rollback') or {}
    final_public_status = rollback.get('final_public_status')
    process['retained_public_pass'] = (
        process.get('rolled_back') or final_public_status == 'pass'
        if final_public_status is not None or process.get('rolled_back') else None
    )
    process['public_regression_before_rollback'] = final_public_status in ('candidate_failure', 'missing_candidate')
    durations = ('prompt_eval_duration', 'eval_duration', 'load_duration')
    row.update(
        status='awaiting_hidden', process=process, submission_sha256=rec.get('submission_sha256'),
        public_suite_sha256=judge['tests_sha256'], public_test_attempts=rec.get('public_attempts'),
        public_pass=attempts[-1].get('status') == 'pass' if attempts else False,
        local_prompt_tokens=inference.get('prompt_eval_count'), local_completion_tokens=inference.get('eval_count'),
        local_inference_seconds=sum(inference.get(key) or 0 for key in durations) / 1e9 if inference else None,
        local_truncations=(inference.get('done_reasons') or []).count('length') if inference else None,
        actions=rec.get('n_actions'), repairs=rec.get('n_repairs'), wall_seconds=analyze_fg3.gross_seconds(rec),
        local_coding_seconds=rec.get('local_coding_seconds_net'), frontier_wait_seconds=rec.get(
            'frontier_wait_seconds'), verification_seconds=rec.get('verification_seconds'),
        spec_author_seconds=rec.get('spec_author_seconds'),
    )
    verdict_path = run.parent / 'eval' / f'{run_id}.json'
    if not verdict_path.is_file():
        return row
    ev = read_json(verdict_path)
    problem = analyze_fg3.eval_binding_problem(ev, rec, run)
    if problem or ev.get('judge_tests_sha256') != hidden_hash or ev.get('arm') != spec['arm'] or ev.get('seed') != seed:
        row.update(status='invalid_hidden', verdict_binding_issue=problem or 'suite_or_condition_identity')
        return row
    if rec.get('submission_sha256') is not None:
        require(ev['tests_sha256'] == tasks[task]['hidden_judge_sha256']
                and ev['total'] == tasks[task]['n_hidden'], f'F/G wrong task test binding for {run_id}')
    else:
        require(ev['status'] == 'missing_submission', f'F/G missing submission mismatch for {run_id}')
    row.update(
        status='scored', passed=ev['status'] == 'pass', hidden_status=ev['status'], hidden_passed=ev['passed'],
        hidden_total=ev['total'], hidden_suite_sha256=ev['judge_tests_sha256'], task_hidden_sha256=ev.get('tests_sha256'),
        evaluated_utc=ev['evaluated_utc'],
    )
    return row


def ledger_input(path, rows, plans):
    doc = read_json(path)
    require(doc['schema'] == 'csc2108-fg-ledger-v1' and isinstance(doc['requests'], list), 'Unexpected campaign ledger')
    buckets, by_message, by_cell = defaultdict(list), defaultdict(list), {}
    for row in rows:
        msg = row['process'].get('messages_sha256')
        if msg:
            by_message[(row['task_id'], msg)].append(row)
        by_cell[(row['task_id'], row['seed'], row['condition'])] = row
        row['recurring_ledger_indices'] = []
        row['spec_ledger_indices'] = []
    unbound = []
    entries = []
    for index, entry in enumerate(doc['requests']):
        kind, task = entry.get('kind'), entry.get('task_id')
        require(task in plans and isinstance(kind, str), f'Unexpected campaign ledger scope at row {index}')
        group = ('F-spec' if kind == 'f3-spec' else 'F-review' if kind.startswith('F3-review') else
                 'G-review' if kind.startswith('g3-') else None)
        require(group is not None, f'Unexpected request kind at row {index}')
        item = take(entry, export_fg3.LEDGER_ROW_KEYS)
        usage = item.get('usage') or {}
        usage_fields = take(usage, ('prompt_tokens', 'completion_tokens', 'reasoning_tokens', 'cached_input_tokens'))
        for key, details, field in (
                ('reasoning_tokens', 'completion_tokens_details', 'reasoning_tokens'),
                ('cached_input_tokens', 'prompt_tokens_details', 'cached_tokens')):
            value = (usage.get(details) or {}).get(field)
            if value is not None:
                usage_fields[key] = value
        item['usage'] = usage_fields
        item.update(index=index, category=group, accounted_standard_usd=_row_standard_cost(entry),
                    accounted_conservative_usd=_row_conservative_cost(entry))
        entries.append(item)
        buckets[group].append(item)
        if group == 'F-spec':
            for seed in SEEDS:
                by_cell[(task, seed, 'F')]['spec_ledger_indices'].append(index)
        elif group == 'G-review' and (task, entry.get('seed'), 'G') in by_cell:
            by_cell[(task, entry['seed'], 'G')]['recurring_ledger_indices'].append(index)
        elif group == 'F-review' and len(matches := by_message[(task, entry.get('messages_sha256'))]) == 1:
            matches[0]['recurring_ledger_indices'].append(index)
        else:
            unbound.append(index)

    metadata = take(doc, ('schema', 'max_requests', 'max_usd', 'price_standard_per_1m', 'price_conservative_per_1m',
                          'created_utc'))
    return {
        'metadata': metadata,
        'total': ledger_economics(entries),
        'by_kind': {group: ledger_economics(buckets[group]) for group in ('F-spec', 'F-review', 'G-review')},
        'unbound_review_indices': unbound, 'entries': entries,
    }


def ledger_economics(entries):
    return {
        'requests': len(entries),
        'states': dict(Counter(row.get('state') or 'unknown' for row in entries)),
        'missing_usage': sum(not row['usage'] for row in entries),
        'standard_usd': sum(row['accounted_standard_usd'] or 0 for row in entries),
        'conservative_usd': sum(row['accounted_conservative_usd'] or 0 for row in entries),
        'tokens': get_sums((row['usage'] for row in entries),
                           ('prompt_tokens', 'completion_tokens', 'reasoning_tokens', 'cached_input_tokens')),
    }


def accuracy(rows, difficulty, *, bootstrap=False):
    scored = [row for row in rows if row['passed'] is not None]
    task_counts = defaultdict(Counter)
    for row in rows:
        cnt = task_counts[row['task_id']]
        cnt['assigned'] += 1
        cnt['scored'] += row['passed'] is not None
        cnt['passed'] += row['passed'] is True
    passes = sum(row['passed'] for row in scored)
    stats = {'assigned': len(rows), 'scored': len(scored), 'passes': passes,
             'unresolved': len(rows) - len(scored), 'assigned_pass_at_1_lower_bound': ratio(passes, len(rows)),
             'assigned_pass_at_1_upper_bound': ratio(passes + len(rows) - len(scored), len(rows)),
             'scored_pass_at_1': ratio(passes, len(scored)),
             'states': dict(Counter(row['status'] for row in rows))}
    complete = sorted(task for task, counts in task_counts.items() if counts['scored'] == counts['assigned'])
    stats['pass_at_k_complete_tasks'] = {}
    for k in (1, 2, 3):
        names = [task for task in complete if task_counts[task]['scored'] >= k]
        values = np.asarray([bench_analysis.pass_at_k(task_counts[task]['scored'], task_counts[task]['passed'], k)
                             for task in names])
        measure = {'estimate': float(values.mean()) if names else None, 'tasks': len(names)}
        if bootstrap:
            samples, = bench_analysis.bootstrap_means([values], names, difficulty, boot=bench_analysis.DEFAULT_BOOT,
                                                      rng=np.random.default_rng(bench_analysis.RNG_SEED))
            measure['task_cluster_ci95'] = bench_analysis.percentile_ci(samples)
        stats['pass_at_k_complete_tasks'][str(k)] = measure
    return stats


def ratio(value, denominator):
    return value / denominator if denominator else None


def quantiles(rows, key):
    values = [float(row[key]) for row in rows if row.get(key) is not None]
    return (dict(zip(('q25', 'median', 'q75', 'p95'), [float(x) for x in np.percentile(values, [25, 50, 75, 95])]))
            | {'n': len(values)}) if values else {'n': 0}


def process_metrics(rows):
    scored = [row for row in rows if row['status'] == 'scored']
    events = [row['process'] for row in rows if row['process']]
    group = {
        'local_use': get_sums(rows, ('local_prompt_tokens', 'local_completion_tokens', 'local_inference_seconds',
                                     'actions', 'repairs', 'local_truncations')),
        'latency_seconds': {key: quantiles(rows, key) for key in (
            'wall_seconds', 'cold_wall_seconds', 'local_coding_seconds', 'frontier_wait_seconds',
            'verification_seconds', 'spec_author_seconds',
        )},
        'coverage': dict(Counter(row['exit'] for row in rows if row.get('exit'))),
        'context_overflow': sum(row.get('context_overflow') is True for row in rows),
        'reported_context_events': sum(row.get('reported_context_events') or 0 for row in rows),
        'action_limit': sum(row.get('exit') == 'action_limit' for row in rows),
        'repair_limit': sum(row.get('exit') == 'repair_limit' for row in rows),
        'truncated_attempts': sum(bool(row.get('local_truncations')) for row in rows),
        'public_pass': sum(bool(row.get('public_pass')) for row in rows),
        'public_pass_hidden_fail': sum(row.get('public_pass') is True and row['passed'] is False for row in scored),
    }
    for key in ('review_status', 'decision', 'gate_label', 'spec_status', 'spec_reference_status',
                'trigger_reason', 'trigger_verdict', 'gate_witness_kind', 'judge_candidate_match'):
        group[key] = dict(Counter(str(event[key]) for event in events if event.get(key) is not None))
    for key in ('public_reach', 'triggered', 'requested', 'abstained', 'delivered', 'rolled_back', 'spec_bug',
                'public_pass_after_delivery', 'retained_public_pass', 'rechecks', 'recheck_notes_delivered'):
        group[key] = sum(event.get(key) or 0 for event in events)
    group['delivered_hidden_pass'] = sum(bool(row['process'].get('delivered')) and row['passed'] for row in scored)
    group['delivered_prefix_verified'] = sum(row.get('archive_prefix_identical_before_delivery') is True for row in rows)
    group['delivered_prefix_differs'] = sum(row.get('archive_prefix_identical_before_delivery') is False for row in rows)
    group['delivered_trajectory_verified'] = sum(row.get('archive_verified_trajectory_prefix') is True for row in rows)
    group['public_regressions_before_rollback'] = sum(bool(row.get('public_regression_before_rollback')) for row in events)
    return group


def economics(rows, plans, ledger):
    result = {}
    for arm in 'ABCDE':
        selected = [row for row in rows if row['condition'] == arm]
        one_per_task = {row['task_id']: row for row in selected}
        recurring_usd = sum(row['frontier_slice']['cost_usd'] for row in selected)
        upfront_usd = sum(row['upfront']['cost_usd'] for row in one_per_task.values())
        passes = sum(row['passed'] for row in selected)
        results = {'token_derived_usd': recurring_usd + upfront_usd, 'upfront_usd': upfront_usd,
                   'requests': sum(row['frontier_requests'] for row in selected)
                   + sum(row['upfront_requests'] for row in one_per_task.values())}
        results['usd_per_pass'] = ratio(results['token_derived_usd'], passes)
        results['usd_per_attempt'] = ratio(results['token_derived_usd'], len(selected))
        results['cold_usd_per_attempt'] = ratio(recurring_usd + len(SEEDS) * upfront_usd, len(selected))
        results['tokens'] = sum(row['frontier_slice']['input_tokens'] + row['frontier_slice']['output_tokens']
                                for row in selected) + sum(row['upfront']['input_tokens'] + row['upfront']['output_tokens']
                                                           for row in one_per_task.values())
        result[arm] = results

    plan_total = sum(plan['cost_usd'] for plan in plans.values())
    n = len(plans) * len(SEEDS)
    spec_cost_by_task = defaultdict(float)
    for entry in ledger['entries']:
        if entry['category'] == 'F-spec':
            spec_cost_by_task[entry['task_id']] += entry['accounted_standard_usd'] or 0
    for arm in ARMS:
        selected = [row for row in rows if row['condition'] == arm]
        passes = sum(row['passed'] is True for row in selected)
        review = ledger['by_kind'][f'{arm}-review']
        spec = ledger['by_kind']['F-spec'] if arm == 'F' else ledger_economics([])
        bank_usd, review_usd = spec['standard_usd'], review['standard_usd']
        incremental = bank_usd + review_usd
        amortized = plan_total + incremental
        cold_bank_usd = (sum(spec_cost_by_task[row['task_id']] for row in selected if row['process'].get('public_reach'))
                         if arm == 'F' else 0.0)
        cold_usd = len(SEEDS) * plan_total + cold_bank_usd + review_usd
        result[arm] = {
            'token_derived_usd': incremental, 'historical_reused_plan_usd': plan_total,
            'spec_authoring_usd': bank_usd, 'review_usd': review_usd, 'requests': review['requests'] + spec['requests'],
            'tokens': sum(report['tokens'][key] for report in (review, spec)
                          for key in ('prompt_tokens', 'completion_tokens')),
            'attempts_assigned': n, 'attempts_scored': sum(row['passed'] is not None for row in selected),
            'usd_per_attempt': ratio(incremental, n), 'usd_per_pass': ratio(incremental, passes),
            'warm_review_usd_per_attempt': ratio(review_usd, n),
            'cold_usd_per_attempt': ratio(cold_usd, n),
            'cold_usd_per_pass': ratio(cold_usd, passes),
            'cold_spec_authoring_usd': cold_bank_usd,
            'three_seed_amortized_usd_per_attempt': ratio(amortized, n),
            'three_seed_amortized_usd_per_pass': ratio(amortized, passes),
        }
    return result


def matched_contrasts(rows, difficulty):
    cells = [dict(label=row['condition'], task=row['task_id'], seed=row['seed'], passed=row['passed']) for row in rows]
    result = {}
    for arm, baseline in (('F', 'C'), ('G', 'C'), ('F', 'G'), ('F', 'B'), ('G', 'B')):
        names, values, _, _ = bench_analysis.paired_task_diffs(cells, arm, baseline)
        compared = bench_analysis.discordance(cells, arm, baseline)
        samples, = bench_analysis.bootstrap_means([values], names, difficulty, boot=bench_analysis.DEFAULT_BOOT,
                                                  rng=np.random.default_rng(bench_analysis.RNG_SEED))
        result[f'{arm}_vs_{baseline}'] = {
            'paired_tasks': len(names), 'task_mean_delta': float(values.mean()) if names else None,
            'task_cluster_ci95': bench_analysis.percentile_ci(samples), 'discordance': compared,
        }
    return result


def summarize(rows, exposure, ledger, evidence, retries, *, complete):
    difficulty = {row['task_id']: row['difficulty'] for row in rows}
    condition = defaultdict(list)
    by_pair = defaultdict(list)
    for row in rows:
        stages = exposure[row['task_id']]['stages']
        row['development_exposure_stages'] = stages
        row['development_exposure_subgroup'] = exposure[row['task_id']]['exposure_subgroup']
        row['original_exposure_class'] = exposure[row['task_id']]['original_exposure_class']
        condition[row['condition']].append(row)
        by_pair[(row['task_id'], row['seed'])].append(row)
    matched = [row for members in by_pair.values() if all(row['passed'] is not None for row in members) for row in members]
    integrity_clean = [
        row for members in by_pair.values()
        if all(row['passed'] is not None and not row['process'].get('integrity_flags') for row in members)
        for row in members
    ]
    judge_clean = [row for row in rows if row['task_id'] not in JUDGE_ISSUES]
    subgroups = {
        'all_assigned': rows, 'all_seven_scored': matched, 'judge_sensitivity': judge_clean,
        'judge_sensitivity_all_seven_scored': [row for row in matched if row['task_id'] not in JUDGE_ISSUES],
        'all_seven_scored_integrity_clean': integrity_clean,
        'judge_sensitivity_integrity_clean': [row for row in integrity_clean if row['task_id'] not in JUDGE_ISSUES],
    }
    for level in LEVELS:
        subgroups[level] = [row for row in rows if row['difficulty'] == level]
    for seed in SEEDS:
        subgroups[f'seed_{seed}'] = [row for row in rows if row['seed'] == seed]
    for group in sorted({item['exposure_subgroup'] for item in exposure.values()}):
        subgroups[group] = [row for row in rows if row['development_exposure_subgroup'] == group]
    for group in sorted({item['original_exposure_class'] for item in exposure.values()} - {None}):
        subgroups[f'original_exposure_{group}'] = [row for row in rows if row['original_exposure_class'] == group]
    for stage in sorted({stage for item in exposure.values() for stage in item['stages']} - {'A–E', 'A-E'}):
        subgroups[f'development_{stage}'] = [row for row in rows if stage in row['development_exposure_stages']]
    matched_historical_prefix = {}
    archived_c = {(row['task_id'], row['seed']): row['passed'] for row in condition['C']}
    for arm in ARMS:
        eligible = [row for row in condition[arm]
                    if row.get('archive_verified_trajectory_prefix') and row['passed'] is not None]
        matched_historical_prefix[arm] = {
            'scored_pairs': len(eligible),
            'gains': sum(row['passed'] and not archived_c[(row['task_id'], row['seed'])] for row in eligible),
            'losses': sum(not row['passed'] and archived_c[(row['task_id'], row['seed'])] for row in eligible),
        }
    return {
        'schema': 'csc2108-historical-ag-comparison-v1', 'complete': complete,
        'archive_export_commit': ARCHIVE_COMMIT, 'archive_run_commit': ARCHIVE_RUN_COMMIT,
        'scoring': {
            label: {arm: accuracy([row for row in subset if row['condition'] == arm], difficulty,
                                  bootstrap=label in ('all_assigned', 'judge_sensitivity', 'all_seven_scored'))
                    for arm in 'ABCDEFG'}
            for label, subset in subgroups.items()
        },
        'comparisons': {label: matched_contrasts(subgroups[label], difficulty)
                        for label in ('all_seven_scored', 'judge_sensitivity_all_seven_scored',
                                      'all_seven_scored_integrity_clean', 'judge_sensitivity_integrity_clean')},
        'intervention_integrity_flags': {
            row['run_id']: row['process']['integrity_flags'] for row in rows if row['process'].get('integrity_flags')
        },
        'process': {arm: process_metrics(condition[arm]) for arm in 'ABCDEFG'},
        'verified_archival_prefix_outcomes': matched_historical_prefix,
        'frontier_expenditure': {k: v for k, v in ledger.items() if k != 'entries'},
        'preflight_and_completion': evidence, 'quarantined_retries': retries,
    }


def verify_completion(rows, evidence, freeze, study, ledger):
    pending = [row['run_id'] for row in rows if row['status'] != 'scored']
    findings = []
    if pending:
        findings.append(f'{len(pending)} scheduled F/G cells lack valid hidden scores.')
    required = ('strict_preflight_ready', 'runner_commit', 'runner_clean', 'freeze_sha256')
    for batch, record in evidence.items():
        if not all(record[key] for key in required):
            findings.append(f'{batch} lacks strict preflight or clean pinned provenance.')
        if freeze is not None and record['freeze_sha256'] != bench.sha256_file(freeze):
            findings.append(f'{batch} is missing the provided freeze binding.')
        queue_path = study / 'queue-gpu' / 'done'
        done_items = [path for path in queue_path.glob(f'*-{batch}.json')
                      if bench.sha256_file(path) == record['specs_file_sha256']]
        if record.get('partial_scoring_receipt'):
            capped = len(record['partial_scoring_receipt']['unresolved'])
            findings.append(f'{batch} stopped with {capped} capped infrastructure cells and used selective scoring.')
        elif len(done_items) != 1 or not record['done_marker_valid']:
            findings.append(f'{batch} lacks a DONE marker or its bound successful queue item.')
    if len({record['runner_commit'] for record in evidence.values()}) > 1:
        findings.append('F/G batch commits differ.')
    if len({record['freeze_sha256'] for record in evidence.values()}) > 1:
        findings.append('F/G batch freeze bindings differ.')
    if any(row.get('state') in ('pending', 'reserved', 'in_progress') for row in ledger['entries']):
        findings.append('The ledger contains unresolved reservations.')
    return findings


def display_ratio(value):
    return f'{100 * value:.1f}%' if value is not None else '—'


def display_number(value, digits=3):
    return f'{value:.{digits}f}' if value is not None else '—'


def correctness_table(scoring):
    lines = ['| Condition | Assigned | Scored | Pass | Pass@1 on scored | Pass@2 | Pass@3 |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for arm, item in scoring.items():
        metric = item['pass_at_k_complete_tasks']
        lines.append(
            f"| {arm} | {item['assigned']} | {item['scored']} | {item['passes']} | "
            f"{display_ratio(item['scored_pass_at_1'])} | {display_ratio(metric['2']['estimate'])} | "
            f"{display_ratio(metric['3']['estimate'])} |"
        )
    return lines


def render(report):
    spend = report['frontier_expenditure']['total']
    scoring = report['scoring']
    lines = [
        '# Historical A–G benchmark comparison', '',
        'F uses frozen F3-verify with A4 stress triggering. G uses frozen strict G3-replan.',
        'This retrospective extension reused the original 60 AtCoder tasks, public and hidden suites, '
        'and task-specific plan-v1 artifacts. Seeds were 2108, 2109 and 2110.', '',
        'A4 stress triggering was chosen after the FG3 pilot and frozen before this extension.', '',
        f'Original A–E archive at {ARCHIVE_COMMIT} ({ARCHIVE_RUN_COMMIT} execution). '
        f'[Official A–E report]({ARCHIVE_REPORT})', '',
        ('All 360 F/G primary cells had bound hidden verdicts and passed batch completion checks.'
         if report['complete'] else 'The historical F/G campaign is incomplete.'), '',
    ]
    if report['completion_findings']:
        lines.extend([*(f'- {finding}' for finding in report['completion_findings']), ''])
    for batch, evidence in report['preflight_and_completion'].items():
        partial = evidence.get('partial_scoring_receipt')
        if partial:
            ids = ', '.join(f"`{rid}`" for rid in partial['unresolved'])
            lines += [f"Selective offline scoring recovered {partial['scored']} valid outcomes from {batch}. "
                      f"Unresolved states at the retry cap were {ids}.", '']
    lines += ['## Correctness', '', *correctness_table(scoring['all_assigned']), '',
              'Pass@2 and pass@3 use the original combinatorial estimator on tasks with all assigned seeds scored. '
              'Attempts share task-specific plans and, for F, a task-specific specification bank. An oracle is '
              'implicit in the any-pass metric. Task-cluster intervals and assigned-denominator bounds are in the '
              'machine-readable summary.', '',
              '| Difficulty | A | B | C | D | E | F | G |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for level in LEVELS:
        numbers = [f"{item['passes']}/{item['scored']}" for item in scoring[level].values()]
        lines.append(f'| {level} | ' + ' | '.join(numbers) + ' |')
    lines += ['', '## Sensitivity', '',
              'The symmetric judge sensitivity drops all cells for abc388_d (output cap) and abc392_f '
              '(invalid hidden cases). Primary scoring preserves both tasks and the historical judge.', '',
              *correctness_table(scoring['judge_sensitivity']), '']
    if not report['complete']:
        lines += ['The all-seven-scored view removes unresolved task/seed cells symmetrically.', '',
                  *correctness_table(scoring['all_seven_scored']), '']
    if report['intervention_integrity_flags']:
        lines += ['A separate sensitivity drops flagged delivery or candidate-binding cells symmetrically.',
                  *correctness_table(scoring['all_seven_scored_integrity_clean']), '']
    lines += ['| Additional development exposure | A | B | C | D | E | F | G |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for group in ('documented_development', 'no_additional_development_recorded'):
        items = scoring.get(group)
        if items:
            lines.append(f"| {group.replace('_', ' ')} | "
                         + ' | '.join(f"{item['passes']}/{item['scored']}" for item in items.values()) + ' |')
    lines += ['', '## Task-matched historical differences', '',
              '| Comparison | Common pairs | Gains | Losses | Task mean Δ [95% interval] |',
              '| --- | ---: | ---: | ---: | ---: |']
    for label, item in report['comparisons']['all_seven_scored'].items():
        contrast, delta = item['discordance'], item['task_mean_delta']
        lo, hi = item['task_cluster_ci95']
        lines.append(
            f"| {label.replace('_', ' ')} | {contrast['attempts']} | {contrast['rescues']} | "
            f"{contrast['regressions']} | {display_number(delta)} "
            f"[{display_number(lo)}, {display_number(hi)}] |"
        )
    lines += ['', 'These are descriptive changes in archived task/seed outcomes. The percentile intervals '
              'resample whole tasks within difficulty. The matching identifies corresponding cells. Runtime '
              'and chronology still confound interpretation of intervention effects.', '',
              '## Frontier expenditure and latency', '',
              f"This campaign reserved {spend['requests']} API requests in the ledger. Known token-derived spend "
              f"was ${spend['standard_usd']:.6f}, and conservative ledger accounting was "
              f"${spend['conservative_usd']:.6f}. {spend['missing_usage']} ledger entries lacked usage. The standard "
              'figure applies the frozen ledger rates to total input and output usage. It does not deduct cached-input '
              'discounts. Invoice totals are unavailable here.', '',
              f"The provider reports {spend['tokens']['prompt_tokens']:,} input tokens "
              f"({spend['tokens']['cached_input_tokens']:,} cached) and {spend['tokens']['completion_tokens']:,} "
              f"completion tokens ({spend['tokens']['reasoning_tokens']:,} reasoning).", '',
              '| Arm | Requests | Frontier tokens | Token-derived USD | USD/pass | Cold USD/attempt | '
              '3-seed amortized USD/attempt | Median wall s | Local inference h |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for arm, item in report['economics'].items():
        process = report['process'][arm]
        lines.append(
            f"| {arm} | {item['requests']} | {item['tokens']} | {item['token_derived_usd']:.5f} | "
            f"{display_number(item['usd_per_pass'], 5)} | {display_number(item['cold_usd_per_attempt'], 5)} | "
            f"{display_number(item.get('three_seed_amortized_usd_per_attempt', item['usd_per_attempt']), 5)} | "
            f"{display_number(process['latency_seconds']['wall_seconds'].get('median'), 1)} | "
            f"{process['local_use']['local_inference_seconds'] / 3600:.2f} |"
        )
    lines += ['', 'F/G cold estimates charge a full archival plan to each seed and F specification authoring to '
              'each F attempt that reached its first authoritative public pass. The amortized estimates share '
              'these one-off artifacts across the three seeds. '
              'Measured wall time includes observed pipeline waits and excludes offline hidden scoring and original '
              'plan generation. The inference-duration sum uses captured local runner telemetry. GPU energy '
              'is unmeasured. Original report latency definitions and original study accounting remain '
              'available in the archival report. The Windows runner reads its historical server log path for context '
              'events. The isolated 0.40.19 process logs separately, so per-run context-event counts can be incomplete. '
              'Reply-cap truncations come from captured responses and explicit context errors from exit records.', '']
    if report['complete']:
        f_pass, g_pass = (scoring['all_assigned'][arm]['passes'] for arm in ARMS)
        f_cost, g_cost = (report['economics'][arm]['three_seed_amortized_usd_per_attempt'] for arm in ARMS)
        lines += [f"The full-cohort F/G comparison was {f_pass} versus {g_pass} passes. "
                  f"Three-seed amortized costs were USD {f_cost:.5f} for F and USD {g_cost:.5f} for G per attempt. "
                  "These are retrospective inputs for later candidate selection.", '']
    retries = report['quarantined_retries']
    if retries:
        resets = sum(bool(row.get('ollama_connection_reset')) for row in retries)
        retry_compute = sum(row.get('local_inference_seconds') or 0 for row in retries)
        lines += [f"Recovery preserved {len(retries)} set-aside attempts, including {resets} with an Ollama "
                  f"connection reset. Their captured local inference adds {retry_compute / 60:.2f} minutes "
                  "to the primary-attempt totals above. A connection reset near the context limit does not "
                  "establish the underlying cause.", '']
    lines += ['## Intervention behavior', '',
              '| Arm | Reached public evidence | Triggers | Reviews requested | Delivered | Abstained | '
              'Delivered and hidden pass | Public pass after delivery | F rollbacks |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for arm in ARMS:
        process = report['process'][arm]
        keys = ('public_reach', 'triggered', 'requested', 'delivered', 'abstained', 'delivered_hidden_pass',
                'public_pass_after_delivery', 'rolled_back')
        lines.append(f'| {arm} | ' + ' | '.join(str(process[key]) for key in keys) + ' |')
    lines += ['', 'F reviews selected programs after public success and admitted verification evidence. G reviews '
              'selected programs after a qualifying public failure under the frozen budget guards. Delivery-subset '
              'outcomes reflect different selection policies. Gate and admission labels, candidate-hash validity, '
              'delivery decisions, rechecks, limits and token counts are in the summary and F/G cells.', '']
    for arm in ARMS:
        process = report['process'][arm]
        verified = report['verified_archival_prefix_outcomes'][arm]
        lines.append(f"- {arm} had {process['delivered_prefix_verified']} delivered cells with identical captured "
                     f"pre-delivery request prefixes and {process['delivered_prefix_differs']} with divergent prefixes. "
                     f"{verified['scored_pairs']} scored pairs also shared aligned responses and trigger-candidate "
                     f"bytes, with {verified['gains']} gains and {verified['losses']} losses relative to archived C. "
                     "Even this prefix-matched subset spans different Ollama runtimes.")
    lines += ['', '## Comparability and reproducibility', '',
              'Original A–E local execution used Ollama 0.40.17. F/G used the isolated pinned 0.40.19 runtime. '
              'Identical seeds, model weights and sampling configuration can yield different trajectories '
              'across runtime versions. FG1 observed divergent trajectories on all five tested historical C cases. '
              'The separate execution dates, prior development exposure, shared artifacts and known judge defects '
              'limit the retrospective comparison. The original 60 were previously evaluated. Exposure labels '
              'record further documented experimental use. Training-data contamination and undocumented exposure '
              'remain unknown. B is a historical frontier reference.', '',
              'The export manifest hashes each released file. The bindings file records the pinned source, '
              'prompt, suite, plan, config and environment fingerprints. Private suites, raw model and provider '
              'payloads, code submissions, full logs and workspace snapshots stay in the campaign study root under '
              'judge, runs, ops-logs and artifacts. The sanitized ledger preserves request indexes, recorded usage '
              'and charges. The original A–E export contains the original aggregate verification evidence.', '']
    return '\n'.join(lines)


def csv_text(rows):
    exclude = {'archive_run_directory', 'process', 'frontier_slice', 'upfront'}
    flat_rows = [{key: value for key, value in row.items() if key not in exclude}
                 | {f'process_{key}': value for key, value in row['process'].items()} for row in rows]
    keys = sorted({key for row in flat_rows for key in row})
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=keys, lineterminator='\n')
    writer.writeheader()
    for row in flat_rows:
        writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value
                         for key, value in row.items()})
    return out.getvalue()


def export_report(out, study, rows, report, ledger, bindings, exposure):
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), 'The export destination must be a new or empty directory.')
    rule_dirs = dict(fg3_study=study, fg2_study=study.parent / 'fg2-study', fg1_study=study.parent / 'fg-study')
    rules = export_fg3.build_path_rules(**rule_dirs)
    exporter = export_fg3.Exporter(out, rules)
    rows = [{k: v for k, v in row.items() if k != 'archive_run_directory'} for row in rows]
    fg_rows = [row for row in rows if row['condition'] in ARMS]
    exporter.json('joined-ag.json', rows)
    exporter.text('joined-ag.csv', csv_text(rows))
    exporter.json('fg-results.json', fg_rows)
    exporter.text('fg-results.csv', csv_text(fg_rows))
    exporter.json('summary.json', report)
    exporter.json('ledger.json', ledger)
    exporter.json('bindings.json', bindings)
    exporter.json('exposure.json', exposure)
    exporter.text('report.md', render(report))
    files = [{'path': p.relative_to(out).as_posix(), 'sha256': bench.sha256_file(p), 'bytes': p.stat().st_size}
             for p in exporter.files]
    exporter.json('MANIFEST.json', {'schema': 'csc2108-historical-fg-export-v1', 'complete': report['complete'],
                                   'files': sorted(files, key=lambda item: item['path'])})
    export_fg3.verify_exports(exporter.files, rules=rules, scan_docs=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('archive', 'study', 'exposure', 'ledger', 'out'):
        parser.add_argument(f'--{option}', type=Path, required=True)
    parser.add_argument('--specs', nargs='+', type=Path, required=True)
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--historical-study', type=Path, help='Optional private original C request trace location')
    parser.add_argument('--allow-incomplete', action='store_true')
    args = parser.parse_args(argv)
    protected = (args.archive.resolve(), args.study.resolve())
    require(not any(args.out.resolve().is_relative_to(root) for root in protected),
            'Choose a separate export destination outside the input archives.')
    require(args.freeze or args.allow_incomplete, 'Provide the primary freeze with --freeze.')
    orig, tasks, plans, provenance, public, hidden = archive_input(args.archive)
    exposure = exposure_registry(args.exposure, tasks)
    batches = load_specs(args.specs, args.study, plans)
    fg_rows, evidence, retries = fg_input(args.study, batches, (provenance, public, hidden), tasks, plans, orig,
                                           historical_dir=args.historical_study)
    ledger = ledger_input(args.ledger, fg_rows, plans)
    findings = verify_completion(fg_rows, evidence, args.freeze, args.study, ledger)
    require(args.allow_incomplete or not findings, '\n'.join(findings))
    rows = sorted([*orig.values(), *fg_rows], key=lambda row: (row['task_id'], row['seed'], row['condition']))
    require(len(rows) == 1260 and len(fg_rows) == 360, 'Joined grid does not have exactly 1,260 rows.')
    report = summarize(rows, exposure, ledger, evidence, retries, complete=not findings)
    report['completion_findings'] = findings
    report['economics'] = economics(rows, plans, ledger)
    freeze = read_json(args.freeze) if args.freeze else {}
    freeze_report = take(freeze, ('schema', 'label', 'commit', 'arms', 'files', 'prompt_ids', 'settings',
                                  'task_manifest_sha256', 'ollama_binary_sha256', 'ollama_version',
                                  'model_digest', 'images'))
    plan_scope = {task: take(plan, ('sha256', 'system_prompt_sha256', 'cost_usd', 'latency_seconds'))
                  for task, plan in plans.items()}
    preparation = args.study / 'freeze/preparation-evidence.json'
    bindings = {
        'archive_export_commit': ARCHIVE_COMMIT, 'archive_run_commit': ARCHIVE_RUN_COMMIT,
        'archive_provenance_sha256': bench.sha256_file(args.archive / 'batch' / 'provenance.json'),
        'dataset': provenance['dataset'], 'agent': provenance['agent'], 'judge': provenance['judge'],
        'original_task_manifest_sha256': provenance['benchmark_manifest_sha256'],
        'archived_built_tasks_sha256': provenance['built_tasks_sha256'],
        'public_suite_sha256': public, 'hidden_suite_sha256': hidden,
        'tasks': {task: take(data, TASK_KEYS) for task, data in tasks.items()},
        'original_plans': plan_scope, 'batch_evidence': evidence,
        'primary_freeze': freeze_report, 'exposure_input_sha256': bench.sha256_file(args.exposure),
        'primary_freeze_sha256': bench.sha256_file(args.freeze) if args.freeze else None,
        'preparation_evidence': read_json(preparation) if preparation.is_file() else None,
        'schedule': {name: [take(spec, ('run_id', 'task_id', 'seed', 'arm', 'bench')) for spec in specs]
                     for name, (_, specs) in batches.items()},
    }
    export_report(args.out, args.study, rows, report, ledger, bindings, exposure)
    print(f"Archived {len(orig)} A–E rows and {len(fg_rows)} F/G rows. Complete={report['complete']}.")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
