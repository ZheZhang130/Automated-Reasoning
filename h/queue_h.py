"""Resumable single-lane H1 batches and offline scoring."""
import argparse
import contextlib
import json
import os
from pathlib import Path

from guided_agent.common import SEED, read_json, utc_now, write_json

from . import ledger_h, policies, runner_h
from .firewall import DEFAULT_ALLOWLIST, DEFAULT_RESERVATION, Firewall


def manifest_cells(path, default_seed=SEED):
    """Accept an ordered JSON task list or an object with a tasks list or map."""
    manifest = read_json(path)
    rows = manifest.get('tasks') if isinstance(manifest, dict) else manifest
    if isinstance(rows, dict):
        rows = list(rows)
    if not isinstance(rows, list) or not rows:
        raise ValueError('H1 manifest needs a nonempty tasks list or map')
    cells = []
    for row in rows:
        task_id, seed = (row.get('task_id'), row.get('seed', default_seed)) if isinstance(row, dict) else (row, default_seed)
        if not isinstance(task_id, str) or type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('Invalid H1 manifest task_id or seed')
        cells.append((task_id, seed))
    if len(cells) != len(set(cells)):
        raise ValueError('Duplicate H1 manifest cell')
    return tuple(cells)


def _load_progress(path):
    """Discard a partially written last line after a hard interruption."""
    if not path.exists():
        return set()
    seen = set()
    with path.open('r+b') as stream:
        while line := stream.readline():
            if not line.endswith(b'\n'):
                stream.seek(-len(line), os.SEEK_CUR)
                stream.truncate()
                break
            item = json.loads(line)
            seen.add((item['task_id'], item['seed'], item['attempt']))
    return seen


def _publish_progress(path, record, seen):
    key = (record['task_id'], record['seed'], record['work_dir'])
    if key in seen:
        return
    item = {field: record[field] for field in ('task_id', 'seed', 'mode', 'exit_status', 'error_category',
                                                'accepted_stage', 'infra_retries', 'submission_sha256',
                                                'outer_wall_seconds')}
    item.update(attempt=record['work_dir'], timestamp_utc=utc_now())
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(item, ensure_ascii=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    seen.add(key)


PAUSE_SENTINEL = 'PAUSE_REQUESTED'
ALL_CUTS = (*policies.LOCAL_CUTS, *policies.H2_LOCAL_CUTS)


def pause_paths(queue_dir, study, pause_file=None):
    """Sentinels that pause the queue: the explicit/queue-level file and the study-level file."""
    first = Path(pause_file) if pause_file else Path(queue_dir) / PAUSE_SENTINEL
    return tuple(dict.fromkeys((first, Path(study) / PAUSE_SENTINEL)))


def _pause_requested(paths):
    return next((path for path in paths if path.exists()), None)


def _summary(mode, batch, total, records, *, status=None, pause=None, pending=None):
    pending = [] if pending is None else pending
    status = status or ('complete' if len(records) >= total else 'running')
    return {'mode': mode, 'batch': batch, 'total': total, 'completed': len(records),
            'status': status, 'paused': pause is not None, 'pending': len(pending),
            'pending_cells': [{'task_id': task_id, 'seed': cell_seed} for task_id, cell_seed in pending],
            'pause_file': str(pause) if pause is not None else None,
            'paused_utc': utc_now() if pause is not None else None,
            'accepted': sum(bool(record['accepted_stage']) for record in records.values()),
            'errors': sum(bool(record['error_category']) for record in records.values()),
            'infra_retries': sum(record['infra_retries'] for record in records.values()),
            'updated_utc': utc_now(),
            'cells': [{key: record[key] for key in ('task_id', 'seed', 'exit_status', 'error_category', 'accepted_stage',
                                                     'infra_retries', 'submission_sha256')}
                      for record in records.values()]}


def _queue_paths(study, firewall, cells, batch, mode):
    for task_id, _ in cells:
        firewall.require(task_id)
    return [runner_h.cell_path(study, batch, mode, task_id, seed) for task_id, seed in cells]


def run_batch(manifest, mode, *, study=None, batch='h1', seed=SEED, firewall=None, probe_actions=None,
              pause_file=None, zero_api=False):
    """Run (or resume) a single-lane batch. A pause sentinel stops the queue cleanly before any new cell or retry.

    `zero_api` is fail-closed: it is forced on for `$0` modes and refused outright for any mode with a paid path.
    """
    study = ledger_h.study_root(study)
    zero_api = bool(zero_api or policies.zero_api(mode))
    if zero_api and not policies.zero_api(mode):
        raise runner_h.ZeroApiViolationError(f'--zero-api refused: {mode} can escalate to a paid frontier request')
    firewall = firewall or Firewall()
    cells = manifest_cells(manifest, seed)
    paths = _queue_paths(study, firewall, cells, batch, mode)
    queue_dir = paths[0].parent
    progress = queue_dir / 'progress.jsonl'
    summary_path = queue_dir / 'summary.json'
    gpu_lane = (runner_h.exclusive_run_lock(study / '.h1-gpu-queue.lock')
                if mode != 'B-live' else contextlib.nullcontext())
    with gpu_lane, runner_h.exclusive_run_lock(queue_dir / '.queue.lock'):
        if any(path.resolve() != path for path in (progress, summary_path)):
            raise ValueError('H1 queue journal path redirects')
        seen = _load_progress(progress)
        records = {cell: runner_h._score_record(out, firewall, study) for cell, out in zip(cells, paths)
                   if (out / 'record.json').is_file()}
        sentinels = pause_paths(queue_dir, study, pause_file)

        def paused(index):
            pause = _pause_requested(sentinels)
            if pause is not None:
                pending = [cell for cell in cells[index:] if not _finished(records.get(cell))]
                write_json(summary_path, _summary(mode, batch, len(cells), records, status='paused',
                                                  pause=pause, pending=pending))
            return pause is not None

        for index, (task_id, cell_seed) in enumerate(cells):
            if _finished(records.get((task_id, cell_seed))):
                continue  # resume: completed cells are never re-run
            if paused(index):
                return read_json(summary_path)
            options = {'study': study, 'batch': batch, 'seed': cell_seed, 'firewall': firewall,
                       'probe_actions': probe_actions, 'zero_api': zero_api}
            record = runner_h.run_task(task_id, mode, **options)
            while True:
                _publish_progress(progress, record, seen)
                records[task_id, cell_seed] = record
                write_json(summary_path, _summary(mode, batch, len(cells), records))
                if record['error_category'] not in runner_h.RETRYABLE or record['infra_retries'] >= 2:
                    break
                if paused(index):
                    return read_json(summary_path)
                record = runner_h.run_task(task_id, mode, retry_infrastructure=True, **options)
        write_json(summary_path, _summary(mode, batch, len(cells), records))
        return read_json(summary_path)


def _finished(record):
    """A completed record that needs no infrastructure retry."""
    return bool(record) and (record['error_category'] not in runner_h.RETRYABLE or record['infra_retries'] >= 2)


def score_batch(manifest, mode, *, study=None, batch='h1', seed=SEED, firewall=None, cuts=None):
    study = ledger_h.study_root(study)
    firewall = firewall or Firewall()
    cells = manifest_cells(manifest, seed)
    paths = _queue_paths(study, firewall, cells, batch, mode)
    with runner_h.exclusive_run_lock(paths[0].parent / '.queue.lock'):
        return runner_h.score_batch(paths, study=study, firewall=firewall, cuts=cuts)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('run', 'score'):
        sub = commands.add_parser(command)
        sub.add_argument('--manifest', required=True, type=Path)
        sub.add_argument('--mode', required=True, choices=policies.MODES)
        sub.add_argument('--study', type=Path)
        sub.add_argument('--batch', default='h1')
        sub.add_argument('--seed', default=SEED, type=int)
        sub.add_argument('--allowlist', default=DEFAULT_ALLOWLIST, type=Path)
        sub.add_argument('--reservation', default=DEFAULT_RESERVATION, type=Path)
        if command == 'run':
            sub.add_argument('--probe-actions', type=int)
            sub.add_argument('--pause-file', type=Path,
                             help=f'pause sentinel (default <queue_dir>/{PAUSE_SENTINEL}; <study>/{PAUSE_SENTINEL} is also honored)')
            sub.add_argument('--zero-api', action='store_true',
                             help='fail closed: any frontier transport or paid-ledger contact raises ZeroApiViolationError')
        else:
            sub.add_argument('--cut', action='append', choices=ALL_CUTS)
    args = parser.parse_args(argv)
    options = {'study': args.study, 'batch': args.batch, 'seed': args.seed,
               'firewall': Firewall(args.allowlist, args.reservation)}
    if args.command == 'run':
        result = run_batch(args.manifest, args.mode, probe_actions=args.probe_actions, pause_file=args.pause_file,
                           zero_api=args.zero_api, **options)
    else:
        result = score_batch(args.manifest, args.mode, cuts=args.cut, **options)
        result = {'cells_scored': len(result), 'variants_scored': sum(len(item['scores']) for item in result)}
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
