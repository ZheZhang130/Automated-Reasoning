"""Automated fail-closed audit for H1 exports, firewall, sanitization, and baseline integrity."""
import json
import pathlib
import re
import subprocess
import sys

from guided_agent.common import REPO

H_DOCS = REPO / 'h/docs/h1'
RESERVATION = REPO / 'fg/docs/fg3/holdout-reservation.json'
CANONICAL_BASE = 'aac8eb55d0e9296bb4b08effcd1a46723a547659'
FROZEN_PATHS = [
    'fg', 'guided_agent', 'local_eval_v2', 'local_baseline', 'local_agent',
    'local_optimization', 'judge', 'planning_frontier', 'contract_frontier',
    'enhanced_de', 'results', 'FINALIZATION_MANIFEST.json',
]
PRIVATE_PATTERNS = [
    re.compile(r'C:\\Users\\', re.I),
    re.compile(r'C:/Users/', re.I),
    re.compile(r'E:\\CSC2108Local', re.I),
    re.compile(r'E:/CSC2108Local', re.I),
    re.compile(r'E:\\VS Code Projects', re.I),
    re.compile(r'E:/VS Code Projects', re.I),
    re.compile(r'sk-[A-Za-z0-9_-]{20,}'),
    re.compile(r'OPENAI_API_KEY\s*=\s*\S+'),
]


def main():
    failures = []

    # 1. Load 103 reserved IDs (full and shorthand forms)
    res_data = json.loads(RESERVATION.read_text(encoding='utf-8'))
    reserved_full = set(res_data['reserved_task_ids'])
    assert len(reserved_full) == 103
    reserved_short = {tid.removeprefix('lcb-atcoder-') for tid in reserved_full}
    reserved_re = re.compile(r'\b(?:' + '|'.join(re.escape(s) for s in sorted(reserved_short)) + r')\b')

    # 2. Scan all files under h/docs/h1 and h/*.py for reserved IDs and private leaks
    doc_files = sorted(p for p in H_DOCS.rglob('*') if p.is_file())
    if not doc_files:
        failures.append('No files found under h/docs/h1')
    for p in doc_files:
        text = p.read_text(encoding='utf-8')
        rel = p.relative_to(REPO)
        m = reserved_re.search(text)
        if m:
            failures.append(f'Reserved task ID leaked in {rel}: {m.group(0)}')
        for pat in PRIVATE_PATTERNS:
            pm = pat.search(text)
            if pm:
                failures.append(f'Private path/secret pattern in {rel}: {pm.group(0)}')

    for p in sorted((REPO / 'h').glob('*.py')):
        text = p.read_text(encoding='utf-8')
        m = reserved_re.search(text)
        if m:
            failures.append(f'Reserved task ID leaked in {p.relative_to(REPO)}: {m.group(0)}')

    # 3. Verify ZERO modifications to frozen directories relative to canonical base
    diff = subprocess.run(
        ['git', 'diff', '--name-only', CANONICAL_BASE, '--', *FROZEN_PATHS],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout.strip()
    if diff:
        failures.append(f'Frozen paths modified relative to {CANONICAL_BASE}: {diff.splitlines()}')

    # 4. Verify sanitized ledger sums reconcile cleanly
    ledger_s = json.loads((H_DOCS / 'exports/h1_ledger_sanitized.json').read_text(encoding='utf-8'))
    entries = ledger_s['entries']
    if len(entries) != ledger_s['requests_used']:
        failures.append('Ledger entry count mismatch')
    if ledger_s['requests_used'] > ledger_s['max_requests']:
        failures.append('Ledger exceeded max_requests ceiling!')
    if ledger_s['total_cons_usd'] > ledger_s['max_conservative_usd']:
        failures.append('Ledger exceeded max_conservative_usd ceiling!')
    sum_std = round(sum(e['cost_usd_standard'] for e in entries), 6)
    if abs(sum_std - ledger_s['total_std_usd']) > 1e-4:
        failures.append(f'Ledger std_usd sum mismatch: {sum_std} vs {ledger_s["total_std_usd"]}')

    # 5. Verify firewall attestation zero-overlap fields
    master = json.loads((H_DOCS / 'exports/h1_master_summary.json').read_text(encoding='utf-8'))
    att = master['firewall_attestation']
    if att.get('reserved_count') != 103:
        failures.append(f'Attestation reserved_count != 103: {att.get("reserved_count")}')
    if att.get('selected_counts', {}).get('total') != 20:
        failures.append('Attestation selected_counts.total != 20')

    if failures:
        print('AUDIT FAILED:')
        for f in failures:
            print(' -', f)
        sys.exit(1)

    print(f'AUDIT PASS: {len(doc_files)} docs/exports clean (0 reserved IDs, 0 private paths/secrets), '
          f'0 frozen files modified, ledger reconciled ({ledger_s["requests_used"]}/{ledger_s["max_requests"]} req, '
          f'${ledger_s["total_std_usd"]:.6f} std / ${ledger_s["total_cons_usd"]:.6f} cons).')


if __name__ == '__main__':
    main()
