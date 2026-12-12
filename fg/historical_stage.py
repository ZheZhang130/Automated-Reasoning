"""Stage the original final-main inputs for the F/G-only retrospective extension."""

import argparse
import hashlib
import shutil
from collections import Counter
from pathlib import Path

from evaluation.provenance import built_tasks_sha256
from fg import bench, freeze_fg3
from guided_agent import guidance
from guided_agent.tasks import build_data_module, load_statement


REPO = bench.REPO
SOURCE_COMMIT = 'bf160d8958549e2c0957b4be1034fa6905201d0f'
ARCHIVE_COMMIT = 'b4d944ce78efd53c1b712275c1c713441aac36e4'
FG3_COMMIT = '736032265ab9017bf7e6f7951c7a163a0cc332cf'
REVISION = '0fe84c3912ea0c4d4a78037083943e8f0c4dd505'
PLAN_PROMPT = 'f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6'
PROFILE = 'fg3-historical'
BATCH_PREFIX = 'fg-history'
ARMS = ('F3-verify', 'G3-replan')
DOCS = REPO / 'fg/docs/fg3'
FROZEN_REFERENCE = DOCS / 'freeze/lsmoke-freeze.json'
MECHANISMS = ('fg/f3_specs.py', 'fg/f3_gate.py', 'fg/f3_augment.py', 'fg/g3_replan.py')
PROMPTS = ('f3-spec:F3-spec-v1', 'f3-review:F3-review-v1', 'g3:G3-replan-v1', 'g3:DELIVERY_G3_MATCHED')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_frozen_mechanisms():
    reference = bench.read_json(FROZEN_REFERENCE)
    prompts = freeze_fg3.prompt_ids()
    for key in PROMPTS:
        require(prompts[key] == reference['prompt_ids'][key], f'Frozen prompt changed: {key}')
    for name in MECHANISMS:
        require(bench.sha256_file(REPO / name) == reference['files'][name], f'Frozen mechanism changed: {name}')


def copy_inputs(source, study):
    original = bench.read_json(REPO / 'judge/manifests/final.json')
    archived = REPO / 'results/final-main'
    provenance = bench.read_json(archived / 'batch/provenance.json')
    original_manifest = source / 'tasks-manifest.json'
    built = bench.read_json(original_manifest)
    require(provenance['git']['commit'] == SOURCE_COMMIT, 'Unexpected A–E execution commit')
    require(provenance['benchmark_manifest_sha256'] == bench.sha256_file(REPO / 'judge/manifests/final.json'),
            'Original cohort manifest differs from A–E provenance')
    require(bench.sha256_file(original_manifest) == bench.sha256_file(archived / 'study/tasks-manifest.json'),
            'Source built-task manifest differs from A–E export')
    require(original['hf_revision'] == [REVISION] and built['hf_revision'] == REVISION and
            provenance['dataset']['revision'] == REVISION and
            provenance['dataset']['shard_sha256'] == built['shard_sha256'], 'Unexpected original dataset revision')
    require(provenance['seeds']['seeds'] == list(bench.SEEDS), 'Unexpected original seeds')
    freeze_path = source / 'plans/final-main.freeze.json'
    freeze = bench.read_json(freeze_path)
    require(bench.sha256_file(freeze_path) == provenance['guidance_freeze_sha256'],
            'Source guidance freeze differs from A–E provenance')
    plan_hashes = {Path(name).name: digest for name, digest in freeze['artifacts'].items()
                   if name.endswith('.plan-v1.api.json')}
    tasks = original['tasks']
    ids = {t['task_id'] for t in tasks}
    require(len(tasks) == len(ids) == 60 and set(built['tasks']) == ids and len(plan_hashes) == len(ids) and
            Counter(t['difficulty'] for t in tasks) == {'easy': 20, 'medium': 20, 'hard': 20},
            'Original cohort cardinality or difficulty changed')
    require(provenance['built_tasks_sha256'] == built_tasks_sha256(source, ids),
            'Source built-task bindings differ from A–E provenance')
    reserved = bench.read_json(DOCS / 'holdout-reservation.json')['reserved_task_ids']
    require(len(set(reserved)) == 103 and not ids.intersection(reserved), 'Fresh reservation identity or overlap')
    require(source.resolve() != study.resolve() and not study.exists(), 'Destination must be a new study root')
    plan_dir = study / 'guidance/final-plans'
    records = {}
    data = build_data_module()
    for task in tasks:
        task_id = task['task_id']
        entry = built['tasks'][task_id]
        for key in ('task_id', 'public_sha256', 'hidden_sha256', 'difficulty', 'n_hidden'):
            require(task[key] == entry[key], f'{task_id}: original {key} mismatch')
        for sub in ('bundles', 'judge/tasks', 'judge/hidden'):
            shutil.copytree(source / sub / task_id, study / sub / task_id)
        public = study / 'judge/tasks' / task_id / 'tests/public'
        hidden = study / 'judge/hidden' / task_id
        require(data.sha256_dir(public) == entry['public_sha256'] and
                data.sha256_dir(hidden) == entry['hidden_sha256'], f'{task_id}: copied judge suite mismatch')
        bundle = study / 'bundles' / task_id
        require({p.name: bench.sha256_file(p) for p in bundle.iterdir()} == entry['bundle_sha256'],
                f'{task_id}: copied bundle mismatch')
        statement = load_statement(study, task_id)
        raw_statement = study / 'judge/tasks' / task_id / 'problem.md'
        require(raw_statement.read_text(encoding='utf-8') == statement and
                hashlib.sha256(statement.encode()).hexdigest() == entry['statement_sha256'],
                f'{task_id}: copied statement mismatch')
        plan = plan_dir / f'{task_id}.plan-v1.api.json'
        plan_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / 'guidance/final-plans' / plan.name, plan)
        digest = bench.sha256_file(plan)
        require(digest == plan_hashes[plan.name] == bench.sha256_file(archived / 'guidance/final-plans' / plan.name),
                f'{task_id}: original plan artifact differs from the freeze or export')
        _, metadata = guidance.load_for_run(plan, statement)
        require(metadata['kind'] == 'plan' and metadata['task_id'] == task_id and metadata['prompt_id'] == 'plan-v1'
                and metadata['system_prompt_sha256'] == PLAN_PROMPT, f'{task_id}: original plan provenance mismatch')
        records[task_id] = entry | {'plan_sha256': digest, 'raw_statement_sha256': bench.sha256_file(raw_statement)}
    shutil.copyfile(original_manifest, study / 'tasks-manifest.json')
    return plan_dir, {
        'schema': 'csc2108-fg3-historical-tasks-v1',
        'source_commit': SOURCE_COMMIT,
        'archive_commit': ARCHIVE_COMMIT,
        'fg3_commit': FG3_COMMIT,
        'hf_revision': REVISION,
        'shard_sha256': built['shard_sha256'],
        'benchmark_manifest_sha256': provenance['benchmark_manifest_sha256'],
        'built_tasks_sha256': provenance['built_tasks_sha256'],
        'guidance_freeze_sha256': provenance['guidance_freeze_sha256'],
        'plan_prompt_sha256': PLAN_PROMPT,
        'original_judge': provenance['judge'],
        'tasks': records,
    }


def stage(source, study):
    check_frozen_mechanisms()
    plan_dir, tasks = copy_inputs(source, study)
    task_manifest = study / 'freeze/task-manifest.json'
    bench.write_json(task_manifest, tasks)
    template = bench.read_json(DOCS / 'bench-config.template.json')
    config = {
        'schema': bench.CONFIG_SCHEMA,
        'batch_prefix': BATCH_PREFIX,
        'study': str(study),
        'cohort': 'fg3-final-main-extension-v1',
        'task_manifest': str(task_manifest),
        'seeds': list(bench.SEEDS),
        'ledger_profile': PROFILE,
        'plan_dir': str(plan_dir),
        'state_prefix': 'FGHIST',
        'include': ['F', 'G'],
        'arms': {k: template['arms'][k] for k in ('F', 'G')},
    }
    config_path = study / 'freeze/bench-config.json'
    bench.write_json(config_path, config)
    batches = bench.build(config, config_sha=bench.sha256_file(config_path))
    specs = [s for batch in batches.values() for s in batch]
    grid = {(s['arm'], s['task_id'], s['seed']) for s in specs}
    want = {(arm, task, seed) for arm in ARMS for task in tasks['tasks'] for seed in bench.SEEDS}
    require(len(specs) == len({s['run_id'] for s in specs}) == len(grid) == 360 and grid == want,
            'Historical schedule does not cover the exact 360 assigned cells')
    for name, rows in batches.items():
        require(len(rows) == 120 and all(s['bench']['lane'] == 'gpu' and s['bench']['role'] == 'primary' and
                bench.sha256_file(s['plan']) == tasks['tasks'][s['task_id']]['plan_sha256'] for s in rows),
                f'{name}: lane, role or plan binding mismatch')
        require(Counter(s['bench']['label'] for s in rows if s['bench']['order_index'] == 0) == {'F': 30, 'G': 30},
                f'{name}: imbalance in first policy by task block')
        bench.write_json(study / 'plans' / f'{name}.specs.json', rows)
    print(f'Staged {len(tasks["tasks"])} original tasks, {len(specs)} F/G cells and {len(batches)} GPU batches.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--study', type=Path, required=True)
    args = parser.parse_args()
    stage(args.source.resolve(), args.study.resolve())


if __name__ == '__main__':
    main()
