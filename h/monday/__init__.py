"""Authorized, isolated four-arm Monday validation campaign."""

import hashlib
import json
import re
import threading
from contextlib import contextmanager
from pathlib import Path

ARMS = ('B', 'C+', 'G', 'H')
SEEDS = (2108, 2109, 2110)
MODE = 'monday_validation_240'
_THREAD_LOCKS_GUARD = threading.Lock()
_THREAD_LOCKS = {}


def _thread_lock(path):
    key = str(path)
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _THREAD_LOCKS[key] = lock
        return lock


class MondayIntegrityError(RuntimeError):
    """A campaign invariant failed and dispatch must stop."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def is_sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def canonical_path(value):
    path = Path(value)
    if not path.is_absolute() or path.resolve() != path or path.is_symlink():
        raise MondayIntegrityError(f'Monday path is relative or redirected: {path}')
    return path


def cell_key(arm, task, seed):
    return f'{arm}/{task}/{seed}'


def matrix(task_ids):
    """Rotate arms within each outcome-blind task and seed block."""
    keys = []
    for index, task in enumerate(task_ids):
        for offset, seed in enumerate(SEEDS):
            rotation = (index + offset) % len(ARMS)
            keys.extend(cell_key(arm, task, seed) for arm in ARMS[rotation:] + ARMS[:rotation])
    return keys


@contextmanager
def file_lease(path, *, wait=True):
    """Thread-safe and OS-backed exclusive lock. A killed process releases it without unlinking."""
    import os
    import time

    path = canonical_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tlock = _thread_lock(path)
    acquired = tlock.acquire(blocking=wait)
    if not acquired:
        raise BlockingIOError(f'Lock busy in current process: {path}')
    try:
        with path.open('a+b') as stream:
            if os.name == 'nt':
                import msvcrt

                while True:
                    try:
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                        break
                    except OSError as error:
                        if error.errno not in (13, 36) or not wait:
                            raise
                        time.sleep(.05)
                try:
                    yield
                finally:
                    try:
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                    except OSError:
                        pass
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
                try:
                    yield
                finally:
                    try:
                        fcntl.flock(stream, fcntl.LOCK_UN)
                    except OSError:
                        pass
    finally:
        tlock.release()
