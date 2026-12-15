"""Fail-closed consumed-task validation and isolated staging for H1."""
import math
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from guided_agent.common import REPO, read_json, sha256_file, write_json

from .ledger_h import DEFAULT_STUDY, study_root

DEFAULT_ALLOWLIST = DEFAULT_STUDY / 'work/firewall/consumed_allowlist.json'
DEFAULT_RESERVATION = REPO / 'fg/docs/fg3/holdout-reservation.json'
TASK_ID = re.compile(r'[a-z0-9][a-z0-9_-]*')
BUNDLE_FILES = ('task.json', 'public_tests.json', 'check.py')


class FirewallError(RuntimeError):
    """A task or its prepared artifacts failed the experiment firewall."""


def _read(path):
    try:
        return read_json(path)
    except (OSError, ValueError) as error:
        raise FirewallError(f'Cannot read firewall input {path}: {error}') from error


def _ids(values):
    if not isinstance(values, list) or any(not isinstance(value, str) or not TASK_ID.fullmatch(value)
                                           for value in values) or len(values) != len(set(values)):
        raise FirewallError('Malformed or duplicate task IDs in firewall input')
    return frozenset(values)


@dataclass(frozen=True)
class StagedTask:
    root: Path
    bundle: Path
    judge_root: Path


class Firewall:
    def __init__(self, allowlist=DEFAULT_ALLOWLIST, reservation=DEFAULT_RESERVATION):
        holdout = _read(reservation)
        consumed = _read(allowlist)
        if not isinstance(holdout, dict) or not isinstance(consumed, dict):
            raise FirewallError('Malformed firewall input')
        self._reserved = _ids(holdout.get('reserved_task_ids'))
        entries = consumed.get('tasks')
        if not self._reserved or not isinstance(entries, list) or any(not isinstance(row, dict) for row in entries):
            raise FirewallError('Missing reserved IDs or malformed consumed allowlist')
        if Path(reservation).resolve() == DEFAULT_RESERVATION and len(self._reserved) != 103:
            raise FirewallError('Frozen holdout reservation must contain 103 task IDs')
        self._consumed = _ids([row.get('task_id') for row in entries])
        if consumed.get('count', len(entries)) != len(entries):
            raise FirewallError('Consumed allowlist count mismatch')
        # Retain artifact locations only. No outcome or difficulty metadata crosses the firewall.
        self._artifacts = {row['task_id']: row.get('prepared_artifacts') for row in entries}

    def require(self, task_id):
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            raise FirewallError('Invalid task ID')
        if task_id in self._reserved:
            raise FirewallError(f'Reserved holdout task: {task_id}')
        if task_id not in self._consumed:
            raise FirewallError(f'Task is missing from the consumed allowlist: {task_id}')

    def stage_task(self, task_id, *, study=None, include_hidden=True):
        self.require(task_id)
        stage_parent = study_root(study) / 'staged'
        root = stage_parent / task_id
        _canonical(root)
        staged = StagedTask(root, root / 'bundle', root / 'judge')
        source = self._source(task_id, include_hidden=include_hidden)
        if not root.exists():
            stage_parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=stage_parent) as temp:
                pending = Path(temp) / 'public'
                _copy_public(source, pending, task_id)
                _publish(pending, root)
        _verify_public(staged, task_id)
        if include_hidden:
            binding = _read(staged.root / 'public-binding.json')
            judge_meta = _read(_file(source['judge_task'] / 'task.json'))
            if (binding['bundle'] != {name: sha256_file(_file(source['bundle'] / name)) for name in BUNDLE_FILES}
                    or binding['public'] != _suite_hashes(source['public_suite'])
                    or not isinstance(judge_meta, dict) or judge_meta.get('task_id') != task_id):
                raise FirewallError('Hidden source study does not match the staged public artifacts')
            hidden = staged.judge_root / 'hidden' / task_id
            _canonical(hidden)
            if not hidden.exists():
                hidden.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=hidden.parent) as temp:
                    pending = Path(temp) / 'hidden'
                    _copy_suite(source['hidden_suite'], pending)
                    _publish(pending, hidden)
            if _suite_hashes(hidden) != _suite_hashes(source['hidden_suite']):
                raise FirewallError('Staged hidden suite differs from the recorded source')
        return staged

    def _source(self, task_id, *, include_hidden):
        roots = self._artifacts[task_id]
        required = {'bundle': Path('bundles') / task_id, 'judge_task': Path('judge/tasks') / task_id,
                    'public_suite': Path('judge/tasks') / task_id / 'tests/public'}
        if include_hidden:
            required['hidden_suite'] = Path('judge/hidden') / task_id
        if isinstance(roots, dict):
            # Select by recorded artifact presence and a fixed root ordering, independent of policy.
            for root_name, assets in sorted(roots.items()):
                if not isinstance(assets, dict):
                    continue
                paths = {}
                for key, suffix in required.items():
                    entry = assets.get(key)
                    if not isinstance(entry, dict) or entry.get('exists') is not True:
                        break
                    raw = entry.get('path')
                    if not isinstance(raw, str):
                        raise FirewallError('Invalid prepared artifact path')
                    path = Path(raw)
                    _canonical(path)
                    if len(path.parents) < len(suffix.parts):
                        raise FirewallError('Incomplete recorded prepared artifact path')
                    source_root = path.parents[len(suffix.parts) - 1]
                    if source_root.name != root_name or path != source_root / suffix:
                        raise FirewallError('Prepared artifact path does not match its recorded study layout')
                    paths[key] = path
                if len(paths) == len(required) and len({path.parents[len(required[key].parts) - 1]
                                                        for key, path in paths.items()}) == 1:
                    return paths
        raise FirewallError(f'No recorded prepared suite and bundle for {task_id}')


def _canonical(path):
    if not path.is_absolute() or path.is_symlink() or path.resolve() != path:
        raise FirewallError(f'Artifact path must be absolute and cannot redirect: {path}')


def _file(path):
    _canonical(path)
    if not path.is_file():
        raise FirewallError(f'Missing prepared file: {path}')
    return path


def _suite_hashes(path):
    _canonical(path)
    if not path.is_dir():
        raise FirewallError(f'Missing prepared test suite: {path}')
    files = {p.name: sha256_file(_file(p)) for p in path.iterdir() if p.suffix in {'.in', '.out'}}
    inputs = {name[:-3] for name in files if name.endswith('.in')}
    outputs = {name[:-4] for name in files if name.endswith('.out')}
    if not inputs or inputs != outputs:
        raise FirewallError(f'Missing or unpaired prepared test cases: {path}')
    return files


def _copy_suite(source, dest):
    names = _suite_hashes(source)
    dest.mkdir(parents=True)
    for name in sorted(names):
        shutil.copyfile(_file(source / name), dest / name)


def _copy_public(source, dest, task_id):
    bundle = dest / 'bundle'
    bundle.mkdir(parents=True)
    for name in BUNDLE_FILES:
        shutil.copyfile(_file(source['bundle'] / name), bundle / name)
    meta = _read(_file(source['judge_task'] / 'task.json'))
    if not isinstance(meta, dict) or meta.get('task_id') != task_id:
        raise FirewallError('Judge task metadata does not bind the allowed task')
    # The frozen judge uses a six-second per-case deadline throughout the source studies.
    limit = meta.get('time_limit_s', 6.0)
    if type(limit) not in (int, float) or not math.isfinite(limit) or limit != 6.0:
        raise FirewallError('Prepared task differs from the frozen judge time limit')
    judge_task = dest / 'judge/tasks' / task_id
    _copy_suite(source['public_suite'], judge_task / 'tests/public')
    write_json(judge_task / 'task.json', {'task_id': task_id, 'time_limit_s': 6.0})
    staged = StagedTask(dest, bundle, dest / 'judge')
    write_json(dest / 'public-binding.json', _public_binding(staged, task_id))


def _public_binding(staged, task_id):
    _canonical(staged.bundle)
    if not staged.bundle.is_dir() or {p.name for p in staged.bundle.iterdir()} != set(BUNDLE_FILES):
        raise FirewallError('Unexpected staged public bundle contents')
    bundle = {name: sha256_file(_file(staged.bundle / name)) for name in BUNDLE_FILES}
    task = _read(staged.bundle / 'task.json')
    if (not isinstance(task, dict) or set(task) != {'task_id', 'version', 'statement', 'submission_path'}
            or task['task_id'] != task_id or task['submission_path'] != 'solution.py'
            or not isinstance(task['statement'], str)):
        raise FirewallError('Staged bundle task does not bind the allowed task')
    judge_task = staged.judge_root / 'tasks' / task_id
    return {'bundle': bundle, 'judge_task': sha256_file(_file(judge_task / 'task.json')),
            'public': _suite_hashes(judge_task / 'tests/public')}


def _verify_public(staged, task_id):
    if _read(_file(staged.root / 'public-binding.json')) != _public_binding(staged, task_id):
        raise FirewallError('Staged public artifacts were modified')


def _publish(source, dest):
    try:
        source.rename(dest)
    except OSError:
        if not dest.is_dir():
            raise
