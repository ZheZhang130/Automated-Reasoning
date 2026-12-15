"""Fail-closed leak and integrity audit for the committed final-validation package (stdlib only).

usage: python -I -X utf8 audit_final_validation.py <package_dir> [<repo_root>]

Checks every committed file for: any of the 103 protected reservation IDs in any spelling (full, short, hyphenated,
contest prefix); private paths and credential patterns; and, when the private campaign root is available, every
per-task content digest (statement, judge task, public/hidden suite and bundle hashes) that could re-identify a task
against the public dataset. IDs and digests are never printed.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fv_common as fc  # noqa: E402

EXPECTED_RESERVED_IDS_SHA256 = '8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd'
EXECUTION_COMMIT = '01d8e583cf846c24c62b37e7c381b1b96477f59a'
ALLOWED_POST_CAMPAIGN = ('results/final-validation/', 'h/docs/h2/README.md')
ALLOWED_INDEX_FILES = {'README.md', 'BRANCH_INVENTORY.md'}  # root navigation docs (master); never code


def frozen_invariance(repo):
    """Every tracked or untracked change since the execution commit must be the results package or the H2 index."""
    import subprocess
    run = lambda *args: subprocess.run(['git', *args], cwd=repo, capture_output=True, text=True, check=True).stdout
    changed = set(run('diff', '--name-only', EXECUTION_COMMIT).splitlines())
    changed |= set(run('ls-files', '--others', '--exclude-standard').splitlines())
    return sorted(p for p in changed if p and not p.startswith(ALLOWED_POST_CAMPAIGN) and p not in ALLOWED_INDEX_FILES)


def private_digests():
    root = fc.campaign_root()
    binding = root / 'monday_cohort_binding.json'
    scoring = root / 'scoring' / 'monday_scoring_binding.json'
    if not binding.is_file() or not scoring.is_file():
        return None
    digests = set()

    def walk(value):
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str) and len(value) == 64:
            digests.add(value.lower())

    walk(fc.read_json(binding)['tasks'])
    walk(fc.read_json(scoring)['tasks'])
    attest = root.parent / 'monday-validation-240-ops' / 'prepared_sources_attestation.json'
    if attest.is_file():
        walk(fc.read_json(attest)['tasks'])
    return digests


FORBIDDEN_KEYS = {'input', 'expected', 'actual', 'stdout', 'stderr', 'stderr_tail', 'report', 'statement', 'messages',
                  'content', 'text', 'payload', 'raw_response', 'prompt', 'source', 'code', 'plan_text'}


def forbidden_keys(value, found):
    if isinstance(value, dict):
        for key, item in value.items():
            benign = isinstance(item, (int, float, bool)) or item is None or (
                isinstance(item, str) and len(item) == 64 and all(c in '0123456789abcdef' for c in item))
            if str(key).lower() in FORBIDDEN_KEYS and not benign:
                found.add(str(key))
            forbidden_keys(item, found)
    elif isinstance(value, list):
        for item in value:
            forbidden_keys(item, found)
    return found


def hidden_snippets():
    """Every private hidden-test input/output of at least 16 characters (scored suites; never printed)."""
    judge = fc.campaign_root() / 'scoring' / 'judge' / 'hidden'
    if not judge.is_dir():
        return None
    snippets = set()
    for path in judge.rglob('*'):
        if path.suffix in ('.in', '.out'):
            text = path.read_text(encoding='utf-8', errors='replace').strip()
            for line in text.splitlines():
                line = line.strip()
                if len(line) >= 16:
                    snippets.add(line)
            if 16 <= len(text) <= 4096:
                snippets.add(text)
    return snippets


def main():
    package = Path(sys.argv[1]).resolve()
    repo = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else package.parents[1]
    reservation = json.loads((repo / 'fg/docs/fg3/holdout-reservation.json').read_text(encoding='utf-8-sig'))
    reserved = set(reservation['reserved_task_ids'])
    failures = []
    if len(reserved) != 103 or hashlib.sha256('\n'.join(sorted(reserved)).encode()).hexdigest() != EXPECTED_RESERVED_IDS_SHA256:
        failures.append('protected reservation list does not match its pinned digest')
    id_re = fc.id_regex(reserved)
    digests = private_digests()
    snippets = hidden_snippets()
    files = sorted(p for p in package.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for path in files:
        rel = path.relative_to(package).as_posix()
        try:
            text = path.read_text(encoding='utf-8-sig')
        except UnicodeDecodeError:
            failures.append(f'non-text file in package: {rel}')
            continue
        if id_re.search(text):
            failures.append(f'protected task identity in {rel} [suppressed]')
        for label, pattern in fc.PRIVATE_PATTERNS:
            if pattern.search(text):
                failures.append(f'private path/secret pattern ({label}) in {rel}')
        if path.suffix == '.json':
            keys = forbidden_keys(json.loads(text), set())
            if keys:
                failures.append(f'forbidden content keys {sorted(keys)} in {rel}')
        if snippets and any(snippet in text for snippet in snippets):
            failures.append(f'hidden test content in {rel} [suppressed]')
        if digests:
            lowered = text.lower()
            if any(d in lowered for d in digests):
                failures.append(f'per-task content digest in {rel} [suppressed]')
    outside = frozen_invariance(repo)
    if outside:
        failures.append(f'changes outside the results package since {EXECUTION_COMMIT[:8]}: {outside[:10]}')
    summary = {'files_scanned': len(files), 'protected_ids_checked': len(reserved),
               'frozen_source_invariant_since_execution_commit': not outside,
               'per_task_digests_checked': len(digests) if digests else 'private root unavailable',
               'hidden_snippets_checked': len(snippets) if snippets else 'private root unavailable',
               'failures': len(failures)}
    print(json.dumps(summary))
    for failure in failures:
        print('FAIL:', failure)
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__':
    main()
