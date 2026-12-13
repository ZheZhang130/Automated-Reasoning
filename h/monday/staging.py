"""Authenticate the operator and stage public and scoring inputs into separate roots."""

import hmac
import shutil
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from guided_agent.common import REPO, read_json, sha256_bytes, sha256_file, sha256_text, write_json
from h.firewall import BUNDLE_FILES, TASK_ID, StagedTask, _copy_suite, _file, _public_binding, _suite_hashes

from . import ARMS, MODE, MondayIntegrityError, canonical, canonical_path, digest, file_lease, is_sha

MONDAY_MANIFEST_SHA256 = 'efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249'
STUDY_NAMES = {'B': 'b', 'C+': 'c-plus', 'G': 'g', 'H': 'h'}
DIFFICULTIES = {'E': 'E', 'M': 'M', 'H': 'H', 'e': 'E', 'm': 'M', 'h': 'H',
                'easy': 'E', 'medium': 'M', 'hard': 'H'}


def signature(payload, key):
    if not isinstance(key, bytes) or len(key) < 32:
        raise MondayIntegrityError('An operator signing key of at least 32 bytes is required')
    return hmac.digest(key, canonical(payload), 'sha256').hex()


def _signed(path, key):
    record = read_json(_file(canonical_path(path)))
    mac = record.pop('signature', None) if isinstance(record, dict) else None
    if not is_sha(mac) or not hmac.compare_digest(mac, signature(record, key)):
        raise MondayIntegrityError(f'Invalid operator signature: {Path(path).name}')
    return record


@dataclass(frozen=True)
class MondayAuthorizationTicket:
    path: Path

    def verify(self, key, *, synthetic=False):
        ticket = _signed(self.path, key)
        if (ticket.get('mode') != MODE or not is_sha(ticket.get('manifest_sha256'))
                or not isinstance(ticket.get('authorized_by'), str) or not ticket['authorized_by'].strip()
                or ticket.get('synthetic') is not synthetic):
            raise MondayIntegrityError('Operator ticket does not authorize this Monday campaign')
        if not synthetic and ticket['manifest_sha256'] != MONDAY_MANIFEST_SHA256:
            raise MondayIntegrityError('Operator ticket does not pin the approved Monday selection')
        try:
            timestamp = datetime.fromisoformat(ticket['timestamp'])
            if timestamp.tzinfo is None or timestamp > datetime.now(timezone.utc):
                raise ValueError('invalid UTC authorization time')
            path = canonical_path(ticket['manifest_path'])
            if synthetic and not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
                raise ValueError('synthetic manifest must be in the temporary directory')
            raw = _file(path).read_bytes()
        except (KeyError, TypeError, ValueError, OSError) as error:
            raise MondayIntegrityError('Invalid operator ticket timestamp or manifest path') from error
        if sha256_bytes(raw) != ticket['manifest_sha256']:
            raise MondayIntegrityError('Monday manifest SHA-256 mismatch')
        import json

        manifest = json.loads(raw)
        rows = manifest.get('tasks') if isinstance(manifest, dict) else None
        if not isinstance(rows, list) or len(rows) != 20 or any(not isinstance(row, dict) for row in rows):
            raise MondayIntegrityError('Monday requires 20 tasks')
        ids = [row.get('task_id') for row in rows]
        if any(not isinstance(task, str) or not TASK_ID.fullmatch(task) for task in ids) or len(set(ids)) != 20:
            raise MondayIntegrityError('Monday requires 20 unique, safe task IDs')
        labels = {row['task_id']: DIFFICULTIES.get(str(row.get('difficulty')).lower(), row.get('difficulty'))
                  for row in rows}
        if Counter(labels.values()) != {'E': 4, 'M': 8, 'H': 8}:
            raise MondayIntegrityError('Monday difficulty attestation does not match 4E/8M/8H')
        return ticket, labels


def _locations(study, arm, task):
    if arm == 'H':
        staged = study / 'staged' / task
        return staged / 'bundle', staged / 'judge'
    return study / 'bundles' / task, study / 'judge'


def _public(study, arm, task):
    bundle, judge = _locations(study, arm, task)
    task_dir = judge / 'tasks' / task
    binding = _public_binding(StagedTask(bundle.parent, bundle, judge), task)
    meta = read_json(_file(task_dir / 'task.json'))
    if (set(meta) != {'task_id', 'time_limit_s'} or meta['task_id'] != task
            or type(meta['time_limit_s']) not in (float, int) or meta['time_limit_s'] != 6):
        raise MondayIntegrityError('Judge metadata must bind the task and six-second case limit')
    statement = read_json(bundle / 'task.json')['statement']
    return binding | {'statement_sha256': sha256_text(statement)}


class MondayCohort:
    def __init__(self, root, *, key):
        self.root = canonical_path(root)
        self.binding_path = self.root / 'monday_cohort_binding.json'
        self._key = key
        self._payload = _signed(self.binding_path, key)
        self.binding_sha256 = digest(self._payload)
        if self._payload.get('mode') != MODE or self._payload.get('root') != str(self.root):
            raise MondayIntegrityError('Monday cohort binding belongs to a different staging root')
        self.task_ids = tuple(self._payload['tasks'])

    def study(self, arm):
        return self.root / 'runtime' / STUDY_NAMES[arm]

    def require(self, task):
        if task not in self._payload['tasks']:
            raise MondayIntegrityError('Cell task is absent from the authorized Monday cohort')

    def verify_public(self, arm, task):
        self.require(task)
        if _public(self.study(arm), arm, task) != self._payload['tasks'][task]:
            raise MondayIntegrityError(f'Staged {arm} public artifacts changed for {task}')

    def statement(self, arm, task):
        self.verify_public(arm, task)
        bundle, _ = _locations(self.study(arm), arm, task)
        return read_json(bundle / 'task.json')['statement']

    def stage_task(self, task_id, *, study, include_hidden=False):
        if include_hidden or canonical_path(study) != self.study('H'):
            raise MondayIntegrityError('Monday H staging can only serve its authorized public study')
        self.verify_public('H', task_id)
        bundle, judge = _locations(self.study('H'), 'H', task_id)
        return StagedTask(bundle.parent, bundle, judge)

    def require_runtime_access(self, arm, task_id):
        if arm not in ARMS:
            raise MondayIntegrityError(f'Unknown Monday arm: {arm!r}')
        self.verify_public(arm, task_id)
        return _locations(self.study(arm), arm, task_id)

    def verify(self):
        if digest(_signed(self.binding_path, self._key)) != self.binding_sha256:
            raise MondayIntegrityError('Monday public binding changed')
        if 'difficulty' in self._payload or any('difficulty' in row for row in self._payload['tasks'].values()):
            raise MondayIntegrityError('Runtime cohort binding must not contain difficulty labels')
        runtime_root = self.root / 'runtime'
        if any(path.name == 'hidden' for path in runtime_root.rglob('*')):
            raise MondayIntegrityError('Hidden test directory detected inside Monday runtime root')
        for task in self.task_ids:
            for arm in ARMS:
                self.verify_public(arm, task)

    def scoring_binding(self):
        data = _signed(self.root / 'scoring' / 'monday_scoring_binding.json', self._key)
        if data['cohort_sha256'] != self.binding_sha256 or set(data['tasks']) != set(self.task_ids):
            raise MondayIntegrityError('Scoring binding differs from the authorized cohort')
        for task, row in data['tasks'].items():
            judge = self.root / 'scoring' / 'judge'
            if (digest(_suite_hashes(judge / 'hidden' / task)) != row['hidden_suite_sha256']
                    or sha256_file(_file(judge / 'tasks' / task / 'task.json')) != row['judge_task_sha256']):
                raise MondayIntegrityError(f'Monday scoring artifacts changed for {task}')
        return data


def stage_monday_cohort(*, ticket, operator_key, sources, destination, synthetic=False):
    """Use the common prepared-study layout for inputs and the native layout per output runner."""
    if not isinstance(ticket, MondayAuthorizationTicket):
        raise MondayIntegrityError('Monday staging requires a signed operator ticket')
    authorization, labels = ticket.verify(operator_key, synthetic=synthetic)
    root = canonical_path(destination)
    if root.is_relative_to(REPO) or root == root.parent or set(sources) != set(ARMS):
        raise MondayIntegrityError('Provide four prepared roots and a dedicated external Monday destination')
    sources = {arm: canonical_path(path) for arm, path in sources.items()}
    if synthetic and any(not path.is_relative_to(Path(tempfile.gettempdir()).resolve())
                         for path in (root, *sources.values())):
        raise MondayIntegrityError('Synthetic Monday artifacts must be temporary')
    with file_lease(root.with_name(root.name + '.staging.lock')):
        if root.exists():
            raise MondayIntegrityError('Monday staging is write-once')
        with tempfile.TemporaryDirectory(dir=root.parent) as temp:
            work = Path(temp) / 'publication'
            public, scoring = {}, {}
            for task in sorted(labels):
                public_rows = [_public(sources[arm], 'B', task) for arm in ARMS]
                hidden_rows = [_suite_hashes(sources[arm] / 'judge' / 'hidden' / task) for arm in ARMS]
                if any(row != public_rows[0] for row in public_rows) or any(row != hidden_rows[0] for row in hidden_rows):
                    raise MondayIntegrityError(f'Prepared arms disagree on statement, judge or suites for {task}')
                source_bundle, source_judge = _locations(sources['B'], 'B', task)
                source_meta = source_judge / 'tasks' / task / 'task.json'
                for arm in ARMS:
                    bundle, judge = _locations(work / 'runtime' / STUDY_NAMES[arm], arm, task)
                    bundle.mkdir(parents=True)
                    for name in BUNDLE_FILES:
                        shutil.copyfile(_file(source_bundle / name), bundle / name)
                    judge_task = judge / 'tasks' / task
                    _copy_suite(source_meta.parent / 'tests' / 'public', judge_task / 'tests' / 'public')
                    shutil.copyfile(_file(source_meta), judge_task / 'task.json')
                    if _public(work / 'runtime' / STUDY_NAMES[arm], arm, task) != public_rows[0]:
                        raise MondayIntegrityError('Public source changed during staging')
                    if arm == 'H':
                        staged = StagedTask(bundle.parent, bundle, judge)
                        write_json(staged.root / 'public-binding.json', _public_binding(staged, task))
                judge = work / 'scoring' / 'judge'
                meta = judge / 'tasks' / task / 'task.json'
                meta.parent.mkdir(parents=True)
                shutil.copyfile(_file(source_meta), meta)
                _copy_suite(source_judge / 'hidden' / task, judge / 'hidden' / task)
                if (_suite_hashes(judge / 'hidden' / task) != hidden_rows[0]
                        or sha256_file(meta) != public_rows[0]['judge_task']):
                    raise MondayIntegrityError('Scoring source changed during staging')
                public[task] = public_rows[0]
                scoring[task] = {'difficulty': labels[task], 'hidden_suite_sha256': digest(hidden_rows[0]),
                                 'judge_task_sha256': public_rows[0]['judge_task']}
            payload = {'mode': MODE, 'root': str(root), 'manifest_sha256': authorization['manifest_sha256'],
                       'ticket_sha256': digest(authorization), 'synthetic': synthetic, 'tasks': public}
            score_payload = {'cohort_sha256': digest(payload), 'tasks': scoring}
            write_json(work / 'monday_cohort_binding.json', payload | {'signature': signature(payload, operator_key)})
            write_json(work / 'scoring' / 'monday_scoring_binding.json',
                       score_payload | {'signature': signature(score_payload, operator_key)})
            work.rename(root)
    return MondayCohort(root, key=operator_key)


def require_monday_authorization(cohort, arm, task_id):
    """Fail-closed gate blocking unapproved direct C+/H/B/G entry on reserved IDs."""
    if not isinstance(cohort, MondayCohort):
        raise MondayIntegrityError('Monday runtime entry requires a verified MondayCohort')
    return cohort.require_runtime_access(arm, task_id)
