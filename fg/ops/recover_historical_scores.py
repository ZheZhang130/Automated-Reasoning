"""Score completed cells of a historical F/G batch with capped infrastructure failures."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('runner', 'specs', 'freeze', 'task-manifest'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    args = parser.parse_args()
    runner = args.runner.resolve()
    sys.path.insert(0, str(runner))
    os.environ['CSC2108_LEDGER_PROFILE'] = 'fg3-historical'
    from fg import bench, runner_fg
    from fg.ops import preflight_fg3

    specs = bench.read_json(args.specs)
    study = Path(specs[0]['study'])
    batch_name = specs[0]['batch']
    batch = study / 'runs' / batch_name
    require(len(specs) == 120 and all(spec['cohort'] == 'fg3-final-main-extension-v1' and
            spec['batch'] == batch_name for spec in specs), 'Expected one frozen historical GPU batch')
    failed = list((study / 'queue-gpu/failed').glob(f'*-{batch_name}.json'))
    require(len(failed) == 1 and failed[0].read_bytes() == args.specs.read_bytes(),
            'Expected the same failed frozen batch in the queue')
    proof = bench.read_json(batch / 'bench-provenance.json')
    require(proof['freeze_manifest_sha256'] == bench.sha256_file(args.freeze) and
            proof['specs_sha256'] == bench.canonical_sha(specs), 'Failed batch provenance mismatch')
    require(not (study / 'ops-logs' / f'DONE_{batch_name}').exists(), 'Batch already has a completion marker')
    done = bench.completion(specs)
    require(not done['missing'] and not done['ledger_refused'] and bool(done['infra']),
            'Recovery needs a fully attempted batch with unresolved infrastructure only')
    invalid = set(done['infra'])
    require(all(bench.quarantined_count(Path(spec['output'])) >= 2
                for spec in specs if spec['run_id'] in invalid), 'Infrastructure retry allowance remains')
    report = preflight_fg3.check(specs, repo=runner, study=study, freeze=args.freeze,
                               task_manifest=args.task_manifest, specs_paths=[args.specs])
    require(report['ready'], f'Strict scoring recovery preflight refused: {report["problems"]}')
    active = subprocess.check_output(
        ['powershell.exe', '-NoProfile', '-Command',
         "Get-CimInstance Win32_Process | Where-Object {$_.ProcessId -ne $PID -and $_.Name -eq 'powershell.exe' -and "
         "$_.CommandLine -match '-File.*queue_bench\.ps1.*-Lane\s+gpu'} | Select-Object -Expand ProcessId"],
        encoding='utf-8',
    ).strip()
    require(not active, 'GPU queue worker is still active')

    stamp = bench.utc_now().replace(':', '')
    view = study / 'recovery-scores' / f'{batch_name}-{stamp}'
    view.mkdir(parents=True, exist_ok=False)
    selected = set()
    for spec in specs:
        run = Path(spec['output'])
        rid = spec['run_id']
        if rid in invalid:
            continue
        record = bench.read_json(run / 'result.json')
        require(record['run_id'] == rid and record['task_id'] == spec['task_id'] and
                record['seed'] == spec['seed'] and record['arm'] == spec['arm'], f'Run identity mismatch: {rid}')
        submission = run / 'submission.py'
        digest = bench.sha256_file(submission) if submission.exists() else None
        require(record.get('submission_sha256') == digest, f'Submission identity mismatch: {rid}')
        target = view / rid
        target.mkdir()
        shutil.copyfile(run / 'result.json', target / 'result.json')
        if submission.exists():
            shutil.copyfile(submission, target / 'submission.py')
        previous = batch / 'eval' / f'{rid}.json'
        if previous.exists():
            (view / 'eval').mkdir(exist_ok=True)
            shutil.copyfile(previous, view / 'eval' / previous.name)
        selected.add(rid)

    results = runner_fg.evaluate(view, study)
    require(set(results) == selected and not bench.evaluation_problems(view, results)[0],
            'Selective hidden scoring failed; preserve the recovery view and retry scoring only')
    (batch / 'eval').mkdir(exist_ok=True)
    for rid in sorted(selected):
        name = f'{rid}.json'
        target = batch / 'eval' / name
        source = view / 'eval' / name
        if target.exists():
            if target.read_bytes() == source.read_bytes():
                continue
            (view / 'prior-eval').mkdir(exist_ok=True)
            shutil.copyfile(target, view / 'prior-eval' / name)
        temporary = target.with_name(f'{name}.recovery-tmp')
        shutil.copyfile(source, temporary)
        os.replace(temporary, target)
    bench.write_json(study / 'ops-logs' / f'partial-score-{batch_name}.json', {
        'schema': 'csc2108-historical-partial-score-v1', 'batch': batch_name,
        'freeze_sha256': bench.sha256_file(args.freeze), 'specs_sha256': bench.sha256_file(args.specs),
        'strict_preflight_ready': report['ready'], 'scored': len(selected), 'unresolved': sorted(invalid),
        'utc': bench.utc_now(),
    })
    print(f'{batch_name}: {len(selected)} completed outcomes scored, {len(invalid)} unresolved infrastructure cells.')


if __name__ == '__main__':
    main()
