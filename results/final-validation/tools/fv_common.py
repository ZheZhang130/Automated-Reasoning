"""Shared helpers for the final-validation export and leak audit (stdlib only).

Paths come from environment variables so the committed copy contains no private locations:
  CSC2108_LOCAL_ROOT   host data root (default: the directory two levels above this file's ops folder)
  MV240_ROOT           campaign root           (default: <LOCAL_ROOT>/monday-validation-240)
  MV240_KEY            operator HMAC key file  (default: <LOCAL_ROOT>/monday-validation-240-secrets/operator_key.bin)
"""
import hashlib
import hmac
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def local_root():
    return Path(os.environ.get('CSC2108_LOCAL_ROOT') or HERE.parent)


def campaign_root():
    return Path(os.environ.get('MV240_ROOT') or local_root() / 'monday-validation-240')


def key_path():
    return Path(os.environ.get('MV240_KEY') or local_root() / 'monday-validation-240-secrets' / 'operator_key.bin')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8',
                    newline='\n')


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def id_tokens(task_ids):
    """Every spelling of a task identity that could appear in logs, namespaces or reports."""
    tokens = set()
    for tid in task_ids:
        short = tid.removeprefix('lcb-atcoder-')
        contest = short.split('_')[0]
        tokens |= {tid, short, short.replace('_', '-'), tid.replace('_', '-'), contest}
    return tokens


def id_regex(task_ids):
    tokens = sorted(id_tokens(task_ids), key=len, reverse=True)
    return re.compile(r'(?<![A-Za-z0-9])(?:' + '|'.join(re.escape(t) for t in tokens) + r')(?![A-Za-z0-9])', re.I)


def aliases(scoring_binding, key):
    """Opaque, stable, keyed aliases E01..E04, M01..M08, H01..H08 (order hidden by the operator HMAC key)."""
    out = {}
    for stratum in ('E', 'M', 'H'):
        members = [t for t, row in scoring_binding['tasks'].items() if row['difficulty'] == stratum]
        members.sort(key=lambda t: hmac.new(key, b'mv240-alias-v1:' + t.encode(), 'sha256').hexdigest())
        for index, task in enumerate(members, 1):
            out[task] = f'{stratum}{index:02d}'
    return out


PRIVATE_PATTERNS = (
    ('windows_user_path', re.compile(r'C:\\+Users', re.I)),
    ('posix_user_path', re.compile('C:' + '/' + 'Users', re.I)),
    ('local_root', re.compile(r'E:(\\+|/)CSC2108Local', re.I)),
    ('vscode_root', re.compile(r'E:(\\+|/)VS Code', re.I)),
    ('api_key_sk', re.compile(r'sk-[A-Za-z0-9_-]{20,}')),
    ('openai_key_env', re.compile(r'OPENAI_API_KEY\s*=\s*\S+')),
    ('bearer', re.compile(r'Bearer\s+[A-Za-z0-9._-]{16,}')),
)
