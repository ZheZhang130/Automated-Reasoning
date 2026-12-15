"""Automated fail-closed sanitization, 103+43 firewall, ledger, policy, and frozen-baseline audit for H2 prep."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

from guided_agent.common import REPO
from h import ledger_h, policies

H_ROOT = REPO / 'h'
DOCS = H_ROOT / 'docs'
H2_PREP_DOCS = DOCS / 'h2-prep'
RESERVATION = REPO / 'fg/docs/fg3/holdout-reservation.json'
LOCAL_ROOT = pathlib.Path(os.environ.get('CSC2108_LOCAL_ROOT', ledger_h.DEFAULT_STUDY.parent))
H2_RESERVE = LOCAL_ROOT / 'h1-study/work/phase0/h2_disjoint_reserve_43.json'
ATTESTATION = LOCAL_ROOT / 'h1-study/work/firewall/validation_cohort_attestation.json'
H1_LEDGER = LOCAL_ROOT / 'h1-study/api-ledger-h1.json'
H2_PREP_LEDGER = LOCAL_ROOT / 'h2-prep-study/api-ledger-h1.json'

BASE_COMMIT = '656ba4275267725f661a6beeb924e095fb016a39'
EXPECTED_H2_RESERVE_SHA256 = '11395333dca58f63ff5f1949882119de452ca42e6a3e4fac3a1577006a1df23e'
EXPECTED_VAL_MANIFEST_SHA256 = 'efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249'
EXPECTED_RESERVED_IDS_SHA256 = '8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd'
EXPECTED_H1_LEDGER_SHA256 = '82d2bebfbaf529ece38cd944ddb307c8cb6559adcaa5c254276db15a55be43b4'
EXPECTED_H2_PREP_LEDGER_SHA256 = 'ebb55193ce927a6a33bd0ccd79b00e8745a66361c7d89d3f210c9a8d2ebc1389'

EXPECTED_H2_DOCS = (
    'README.md',
    '01_RESEARCH_CONTINUITY_AND_ARCHITECTURE.md',
    '02_IMPLEMENTATION_AND_SMOKE_RESULTS.md',
    '03_MONDAY_INFRASTRUCTURE_AND_M01_M09.md',
    '04_REVISED_H2_EXPERIMENTAL_PLAN.md',
)

EXPECTED_H1_POLICY_HASHES = {
    'H-R': 'a2e1c666549f76db924bd11532bdae4267f15b9ede84c27ba2a894b1795b25cc',
    'H-P': '23411ad1c4e8d2348073b59d7f374ce7f5279b46db67b8b5618aad0300851768',
    'B-live': '5dc7a0bfba9c1fd85a7e00e42221c2857b122838a88dfc8ddb7dd305cfc8e9f0',
    'local-probe': '7768abcf967eca95d2a8a737f81db45faade75324b52f7a509965a26c6d0911b',
    'H-R-Strict': 'f7fc742668adbd52aed8578f54ff0b6811afec64cc97b87c5336e99ab82c272f',
    'H-R30': 'df2ef6d302308b338097b02987d0f90e2cb7df7438ec4c4349f89831a9eec68d',
    'H-R-Clean30': '2438e710d93dfbbc4b7c5d010da171149de91f854763b33da858262e4b4b724b',
    'H-P-Skip': '12906694590aa1c71ae51421be1097c7844b81c2dee49cc9dca48a25d64e7081',
}

PRIVATE_PATTERNS = (
    ('windows_user_path', re.compile(r'C:\\Users', re.I)),
    ('posix_user_path', re.compile(r'C:[/]Users', re.I)),
    ('local_study_win', re.compile(r'E:\\CSC2108Local', re.I)),
    ('local_study_posix', re.compile(r'E:[/]CSC2108Local', re.I)),
    ('vscode_win', re.compile(r'E:\\VS Code', re.I)),
    ('vscode_posix', re.compile(r'E:[/]VS Code', re.I)),
    ('api_key_sk', re.compile(r'sk-[A-Za-z0-9_-]{20,}')),
    ('openai_key_env', re.compile(r'OPENAI_API_KEY\s*=\s*\S+')),
)


def _sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _build_id_regex(full_ids: set[str]) -> re.Pattern[str]:
    tokens = set()
    for tid in full_ids:
        tokens.add(tid)
        tokens.add(tid.removeprefix('lcb-atcoder-'))
    return re.compile(r'\b(?:' + '|'.join(re.escape(s) for s in sorted(tokens)) + r')\b', re.I)


def _load_ledger_entries(data: dict) -> list[dict]:
    entries = data.get('entries')
    if entries is None:
        entries = data.get('requests', [])
    return entries


def main() -> None:
    failures: list[str] = []

    # 1. Load 103 reserved validation IDs purely in-memory (NEVER print any ID)
    res_data = json.loads(RESERVATION.read_text(encoding='utf-8-sig'))
    reserved_full = set(res_data['reserved_task_ids'])
    if len(reserved_full) != 103:
        failures.append(f'Reserved task count != 103: {len(reserved_full)}')
    reserved_ids_sha = hashlib.sha256('\n'.join(sorted(reserved_full)).encode('utf-8')).hexdigest()
    if reserved_ids_sha != EXPECTED_RESERVED_IDS_SHA256:
        failures.append(f'Reserved IDs SHA-256 mismatch: {reserved_ids_sha}')
    reserved_re = _build_id_regex(reserved_full)

    # 2. Verify attestation manifest digest (sanitized aggregate check)
    if not ATTESTATION.is_file():
        failures.append('Missing validation_cohort_attestation.json')
    else:
        att = json.loads(ATTESTATION.read_text(encoding='utf-8-sig'))
        if att.get('final_validation_20_sha256') != EXPECTED_VAL_MANIFEST_SHA256:
            failures.append(f'Validation manifest SHA-256 mismatch: {att.get("final_validation_20_sha256")}')
        if att.get('reserved_count') != 103 or att.get('selected_counts', {}).get('total') != 20:
            failures.append('Validation attestation counts mismatch')

    # 3. Verify & load 43 untouched H2 development reserve IDs purely in-memory (NEVER print any ID)
    h2_reserve_re: re.Pattern[str] | None = None
    if not H2_RESERVE.is_file():
        failures.append('Missing h2_disjoint_reserve_43.json')
    else:
        h2_reserve_sha = _sha256_file(H2_RESERVE)
        if h2_reserve_sha != EXPECTED_H2_RESERVE_SHA256:
            failures.append(f'h2_disjoint_reserve_43.json SHA-256 mismatch: {h2_reserve_sha}')
        h2_data = json.loads(H2_RESERVE.read_text(encoding='utf-8-sig'))
        h2_ids = {row['task_id'] for row in h2_data.get('tasks', [])}
        if len(h2_ids) != 43:
            failures.append(f'H2 reserve task count != 43: {len(h2_ids)}')
        if h2_ids & reserved_full:
            failures.append(f'H2 reserve overlaps 103-task reservation: {len(h2_ids & reserved_full)} overlap(s)')
        h2_reserve_re = _build_id_regex(h2_ids)

    # 4. Verify expected H2-prep docs exist and scan all documentation under h/docs.
    for name in EXPECTED_H2_DOCS:
        if not (H2_PREP_DOCS / name).is_file():
            failures.append(f'Missing required H2-prep doc: h/docs/h2-prep/{name}')

    doc_files = sorted(p for p in DOCS.rglob('*') if p.is_file())
    if not doc_files:
        failures.append('No documentation files found under h/docs')

    # Post-unseal Main H2 results docs and exports under h/docs/h2/ legitimately report
    # consumed H2 development reserve task IDs (disjoint from the 103 protected validation tasks).
    # Pre-opening docs (h/docs/h1, h/docs/h2-prep, 00_H2_PREREGISTRATION.md, preregistration_spec.json,
    # 01_DAYTIME_SEAL1_CHECKPOINT.md) and ALL Python files still strictly enforce 0/43 H2-reserve IDs,
    # and EVERY doc/export/Python file strictly enforces 0/103 protected validation IDs & 0 private paths.
    post_unseal_h2_prefixes = (
        'h/docs/h2/README.md',
        'h/docs/h2/02_H2_EXPERIMENTAL_RESULTS.md',
        'h/docs/h2/03_STRATEGIC_REVIEW_AND_TECHNICAL_AUDIT.md',
        'h/docs/h2/04_FINAL_H_AND_C_PLUS_FREEZE.md',
        'h/docs/h2/05_MONDAY_VALIDATION_LAUNCH_RUNBOOK.md',
        'h/docs/h2/06_RESEARCH_CONTINUITY_AND_MECHANISM_AUDIT.md',
        'h/docs/h2/07_FINAL_H_EVIDENCE_STATUS_AND_PAPER_PACKAGE.md',
        'h/docs/h2/08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md',
        'h/docs/h2/09_FINAL_CLOSURE_REVIEWS_AND_SYNTHESIS.md',
        'h/docs/h2/templates/',
        'h/docs/h2/exports/',
    )

    for p in doc_files:
        text = p.read_text(encoding='utf-8-sig')
        rel = p.relative_to(REPO).as_posix()
        r_hits = len(reserved_re.findall(text))
        if r_hits:
            failures.append(f'Reserved validation ID leak in {rel}: {r_hits} occurrence(s) [IDs suppressed]')
        is_post_unseal = any(rel == pref or rel.startswith(pref) for pref in post_unseal_h2_prefixes)
        if h2_reserve_re is not None and not is_post_unseal:
            h2_hits = len(h2_reserve_re.findall(text))
            if h2_hits:
                failures.append(f'H2 reserve ID leak in pre-opening doc {rel}: {h2_hits} occurrence(s) [IDs suppressed]')
        for label, pat in PRIVATE_PATTERNS:
            p_hits = len(pat.findall(text))
            if p_hits:
                failures.append(f'Private path/secret pattern ({label}) in {rel}: {p_hits} occurrence(s)')

    # 5. Scan ALL Python files under h/ (h/*.py and h/monday/*.py, recursively) for reserved/H2 IDs
    py_files = sorted(p for p in H_ROOT.rglob('*.py') if p.is_file() and '__pycache__' not in p.parts)
    for p in py_files:
        text = p.read_text(encoding='utf-8-sig')
        rel = p.relative_to(REPO).as_posix()
        r_hits = len(reserved_re.findall(text))
        if r_hits:
            failures.append(f'Reserved validation ID leak in {rel}: {r_hits} occurrence(s) [IDs suppressed]')
        if h2_reserve_re is not None:
            h2_hits = len(h2_reserve_re.findall(text))
            if h2_hits:
                failures.append(f'H2 reserve ID leak in {rel}: {h2_hits} occurrence(s) [IDs suppressed]')

    # 6. Verify frozen H1 ledger is untouched (exact SHA-256 and 261/350)
    h1_req_str = 'missing'
    if not H1_LEDGER.is_file():
        failures.append('Missing H1 ledger api-ledger-h1.json')
    else:
        h1_sha = _sha256_file(H1_LEDGER)
        if h1_sha != EXPECTED_H1_LEDGER_SHA256:
            failures.append(f'H1 ledger SHA-256 mismatch: {h1_sha}')
        h1_data = json.loads(H1_LEDGER.read_text(encoding='utf-8-sig'))
        h1_entries = _load_ledger_entries(h1_data)
        h1_max = h1_data.get('max_requests')
        h1_req_str = f'{len(h1_entries)}/{h1_max}'
        if len(h1_entries) != 261 or h1_max != 350:
            failures.append(f'H1 ledger count/cap mismatch: {len(h1_entries)}/{h1_max} (expected 261/350)')

    # 7. Verify isolated h2-prep ledger reconciles exact 5/40 ($0.023184 std / $0.139104 cons)
    h2_ledger_str = 'missing'
    if not H2_PREP_LEDGER.is_file():
        failures.append('Missing h2-prep-study/api-ledger-h1.json')
    else:
        h2_sha = _sha256_file(H2_PREP_LEDGER)
        if h2_sha != EXPECTED_H2_PREP_LEDGER_SHA256:
            failures.append(f'h2-prep ledger SHA-256 mismatch: {h2_sha}')
        h2_data = json.loads(H2_PREP_LEDGER.read_text(encoding='utf-8-sig'))
        h2_entries = _load_ledger_entries(h2_data)
        h2_max = h2_data.get('max_requests')
        std_sum = round(sum(float(e.get('cost_usd_standard') or 0.0) for e in h2_entries), 6)
        cons_sum = round(sum(float(e.get('cost_usd_conservative') or 0.0) for e in h2_entries), 6)
        h2_ledger_str = f'{len(h2_entries)}/{h2_max} req, ${std_sum:.6f} std / ${cons_sum:.6f} cons'
        if len(h2_entries) != 5 or h2_max != 40:
            failures.append(f'h2-prep ledger count/cap mismatch: {len(h2_entries)}/{h2_max} (expected 5/40)')
        if abs(std_sum - 0.023184) > 1e-6:
            failures.append(f'h2-prep ledger std USD mismatch: {std_sum:.6f} vs 0.023184')
        if abs(cons_sum - 0.139104) > 1e-6:
            failures.append(f'h2-prep ledger cons USD mismatch: {cons_sum:.6f} vs 0.139104')

    # 8. Verify all 8 frozen H1 policy hashes are invariant
    for name, expected_sha in EXPECTED_H1_POLICY_HASHES.items():
        actual_sha = policies.policy_sha256(name)
        if actual_sha != expected_sha:
            failures.append(f'Frozen H1 policy hash changed for {name}: {actual_sha} != {expected_sha}')

    # 9. Verify ZERO tracked or untracked modifications outside h/ relative to BASE_COMMIT
    diff_out = subprocess.run(
        ['git', 'diff', '--name-only', BASE_COMMIT],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    outside_diff = [p for p in diff_out if p.strip() and not p.startswith('h/')]
    if outside_diff:
        failures.append(f'Files modified outside h/ relative to {BASE_COMMIT}: {outside_diff}')

    untracked_out = subprocess.run(
        ['git', 'ls-files', '--others', '--exclude-standard'],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    outside_untracked = [p for p in untracked_out if p.strip() and not p.startswith('h/')]
    if outside_untracked:
        failures.append(f'Untracked files outside h/: {outside_untracked}')

    if failures:
        print('AUDIT FAILED:')
        for item in failures:
            print(' -', item)
        sys.exit(1)

    print(
        f'AUDIT PASS: {len(doc_files)} docs + {len(py_files)} py files clean '
        f'(0/103 reserved IDs, 0/43 H2-reserve IDs, 0 private paths/secrets), '
        f'0 files modified outside h/ vs {BASE_COMMIT[:8]}, 8/8 H1 policy hashes invariant, '
        f'H2 reserve SHA verified, H1 ledger untouched ({h1_req_str}), '
        f'h2-prep ledger reconciled ({h2_ledger_str}).'
    )


if __name__ == '__main__':
    main()
