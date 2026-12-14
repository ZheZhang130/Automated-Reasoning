"""Automated fail-closed final audit for Main H2 deliverables, freeze pins, ledgers, seals, and firewall."""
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
H2_DOCS = DOCS / 'h2'
H2_EXPORTS = H2_DOCS / 'exports'
RESERVATION = REPO / 'fg/docs/fg3/holdout-reservation.json'
LOCAL_ROOT = pathlib.Path(os.environ.get('CSC2108_LOCAL_ROOT', ledger_h.DEFAULT_STUDY.parent))
H2_RESERVE = LOCAL_ROOT / 'h1-study/work/phase0/h2_disjoint_reserve_43.json'
ATTESTATION = LOCAL_ROOT / 'h1-study/work/firewall/validation_cohort_attestation.json'
H1_LEDGER = LOCAL_ROOT / 'h1-study/api-ledger-h1.json'
H2_PREP_LEDGER = LOCAL_ROOT / 'h2-prep-study/api-ledger-h1.json'
H2_MAIN_LEDGER = LOCAL_ROOT / 'h2-study/api-ledger-h1.json'
SEAL1_PATH = LOCAL_ROOT / 'h2-study/campaign/seal1_local.json'
SEAL2_PATH = LOCAL_ROOT / 'h2-study/campaign/seal2_paid.json'

BASE_COMMIT = '656ba4275267725f661a6beeb924e095fb016a39'
EXPECTED_RESERVED_IDS_SHA256 = '8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd'
EXPECTED_VAL_MANIFEST_SHA256 = 'efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249'
EXPECTED_H2_RESERVE_SHA256 = '11395333dca58f63ff5f1949882119de452ca42e6a3e4fac3a1577006a1df23e'
EXPECTED_H1_LEDGER_SHA256 = '82d2bebfbaf529ece38cd944ddb307c8cb6559adcaa5c254276db15a55be43b4'
EXPECTED_H2_PREP_LEDGER_SHA256 = 'ebb55193ce927a6a33bd0ccd79b00e8745a66361c7d89d3f210c9a8d2ebc1389'
EXPECTED_SEAL1_SHA256 = 'bc4aa4389370df2777977889bd4fda3cf98ea9a58f85b4038f338a4f7b4eff13'
EXPECTED_SEAL2_SHA256 = 'a2a92f336636041a71829dfc26996f799b64c5546e491e8af8605860aaa2ea5c'
EXPECTED_SELECTED_H = 'H-P-Stress-EA'
EXPECTED_SELECTED_H_SHA256 = '896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d'

REQUIRED_H2_DOCS = (
    'README.md',
    '00_H2_PREREGISTRATION.md',
    'preregistration_spec.json',
    '01_DAYTIME_SEAL1_CHECKPOINT.md',
    '02_H2_EXPERIMENTAL_RESULTS.md',
    '03_STRATEGIC_REVIEW_AND_TECHNICAL_AUDIT.md',
    '04_FINAL_H_AND_C_PLUS_FREEZE.md',
    '05_MONDAY_VALIDATION_LAUNCH_RUNBOOK.md',
    '06_RESEARCH_CONTINUITY_AND_MECHANISM_AUDIT.md',
    '07_FINAL_H_EVIDENCE_STATUS_AND_PAPER_PACKAGE.md',
    '08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md',
    '09_FINAL_CLOSURE_REVIEWS_AND_SYNTHESIS.md',
    'templates/monday_reporting_templates.md',
)
REQUIRED_H2_EXPORTS = (
    'h2_results_sanitized.json',
    'h2_ledger_reconciled_sanitized.json',
    'final_freeze_manifest.json',
)
PRE_OPENING_H2_DOCS = {
    'h/docs/h2/00_H2_PREREGISTRATION.md',
    'h/docs/h2/preregistration_spec.json',
    'h/docs/h2/01_DAYTIME_SEAL1_CHECKPOINT.md',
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


def _sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _lf_sha256(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def _build_id_regex(full_ids: set[str]) -> re.Pattern[str]:
    tokens = set()
    for tid in full_ids:
        tokens.add(tid)
        tokens.add(tid.removeprefix('lcb-atcoder-'))
    return re.compile(r'\b(?:' + '|'.join(re.escape(s) for s in sorted(tokens)) + r')\b', re.I)


def main() -> None:
    failures: list[str] = []

    # 1. Protected 103-task validation reservation (in-memory only; never print IDs)
    res_data = json.loads(RESERVATION.read_text(encoding='utf-8-sig'))
    reserved_full = set(res_data['reserved_task_ids'])
    if len(reserved_full) != 103:
        failures.append(f'Reserved task count != 103: {len(reserved_full)}')
    res_sha = hashlib.sha256('\n'.join(sorted(reserved_full)).encode('utf-8')).hexdigest()
    if res_sha != EXPECTED_RESERVED_IDS_SHA256:
        failures.append(f'Reserved IDs SHA-256 mismatch: {res_sha}')
    reserved_re = _build_id_regex(reserved_full)

    # 2. Public validation attestation digest (untouched Monday 20-task cohort)
    if not ATTESTATION.is_file():
        failures.append('Missing validation_cohort_attestation.json')
    else:
        att = json.loads(ATTESTATION.read_text(encoding='utf-8-sig'))
        if att.get('final_validation_20_sha256') != EXPECTED_VAL_MANIFEST_SHA256:
            failures.append('Validation manifest SHA-256 mismatch in attestation')
        if att.get('reserved_count') != 103 or att.get('selected_counts', {}).get('total') != 20:
            failures.append('Validation attestation counts mismatch')

    # 3. H2 43-task reserve (verify disjoint from 103 and check pre-opening docs + all Python files)
    h2_reserve_re: re.Pattern[str] | None = None
    if H2_RESERVE.is_file():
        if _sha256_file(H2_RESERVE) != EXPECTED_H2_RESERVE_SHA256:
            failures.append('h2_disjoint_reserve_43.json SHA-256 mismatch')
        h2_ids = {row['task_id'] for row in json.loads(H2_RESERVE.read_text(encoding='utf-8-sig')).get('tasks', [])}
        if len(h2_ids) != 43 or (h2_ids & reserved_full):
            failures.append('H2 reserve count or disjointness failure')
        h2_reserve_re = _build_id_regex(h2_ids)
    else:
        failures.append('Missing h2_disjoint_reserve_43.json')

    # 4. Required H2 docs & sanitized JSON exports
    for name in REQUIRED_H2_DOCS:
        if not (H2_DOCS / name).is_file():
            failures.append(f'Missing required H2 doc: h/docs/h2/{name}')
    for name in REQUIRED_H2_EXPORTS:
        p = H2_EXPORTS / name
        if not p.is_file():
            failures.append(f'Missing required H2 export: h/docs/h2/exports/{name}')
        else:
            try:
                json.loads(p.read_text(encoding='utf-8-sig'))
            except Exception as exc:
                failures.append(f'Invalid JSON in h/docs/h2/exports/{name}: {exc}')

    # 5. Scan ALL files under h/docs/ for 0/103 reserved IDs & 0 private paths/secrets
    doc_files = sorted(p for p in DOCS.rglob('*') if p.is_file())
    for p in doc_files:
        text = p.read_text(encoding='utf-8-sig')
        rel = p.relative_to(REPO).as_posix()
        if reserved_re.search(text):
            failures.append(f'Protected validation ID leak in {rel} [IDs suppressed]')
        for label, pat in PRIVATE_PATTERNS:
            if pat.search(text):
                failures.append(f'Private path/secret pattern ({label}) in {rel}')
        is_pre_opening = rel.startswith('h/docs/h1/') or rel.startswith('h/docs/h2-prep/') or rel in PRE_OPENING_H2_DOCS
        if is_pre_opening and h2_reserve_re is not None and h2_reserve_re.search(text):
            failures.append(f'H2 reserve ID leak in pre-opening doc {rel} [IDs suppressed]')

    # 6. Scan ALL Python files under h/ for 0/103 reserved IDs & 0/43 H2-reserve IDs
    py_files = sorted(p for p in H_ROOT.rglob('*.py') if p.is_file() and '__pycache__' not in p.parts)
    for p in py_files:
        text = p.read_text(encoding='utf-8-sig')
        rel = p.relative_to(REPO).as_posix()
        if reserved_re.search(text):
            failures.append(f'Protected validation ID leak in {rel} [IDs suppressed]')
        if h2_reserve_re is not None and h2_reserve_re.search(text):
            failures.append(f'H2 reserve ID leak in {rel} [IDs suppressed]')

    # 7. Verify all 8 preregistered implementation file LF-SHA256 pins + all 19 policy hashes
    prereg = json.loads((H2_DOCS / 'preregistration_spec.json').read_text(encoding='utf-8-sig'))
    for rel, spec in prereg['file_hashes']['files'].items():
        actual_lf = _lf_sha256(REPO / rel)
        if actual_lf != spec['lf_sha256']:
            failures.append(f'Preregistered file pin drift on {rel}: {actual_lf} != {spec["lf_sha256"]}')
    for bucket in ('frozen_h1', 'h2'):
        for name, expected_sha in prereg['policy_hashes'][bucket].items():
            actual_sha = policies.policy_sha256(name)
            if actual_sha != expected_sha:
                failures.append(f'Policy hash drift on {name}: {actual_sha} != {expected_sha}')
    if policies.policy_sha256(EXPECTED_SELECTED_H) != EXPECTED_SELECTED_H_SHA256:
        failures.append('Selected Condition H policy hash mismatch')

    # 8. Verify Seal-1 & Seal-2 intact
    if not SEAL1_PATH.is_file() or json.loads(SEAL1_PATH.read_text(encoding='utf-8')).get('seal_sha256') != EXPECTED_SEAL1_SHA256:
        failures.append('Seal-1 missing or hash mismatch')
    if not SEAL2_PATH.is_file() or json.loads(SEAL2_PATH.read_text(encoding='utf-8')).get('seal_sha256') != EXPECTED_SEAL2_SHA256:
        failures.append('Seal-2 missing or hash mismatch')

    # 9. Verify all 3 ledgers (H1 immutable, h2-prep immutable, Main H2 reconciled 90/180)
    if not H1_LEDGER.is_file() or _sha256_file(H1_LEDGER) != EXPECTED_H1_LEDGER_SHA256:
        failures.append('H1 ledger missing or modified')
    if not H2_PREP_LEDGER.is_file() or _sha256_file(H2_PREP_LEDGER) != EXPECTED_H2_PREP_LEDGER_SHA256:
        failures.append('h2-prep ledger missing or modified')
    main_ledger_summary = 'missing'
    if not H2_MAIN_LEDGER.is_file():
        failures.append('Main H2 ledger missing')
    else:
        ml = json.loads(H2_MAIN_LEDGER.read_text(encoding='utf-8-sig'))
        entries = ml.get('entries') or ml.get('requests') or []
        pending = [e for e in entries if e.get('state') != 'completed']
        errs = [e for e in entries if e.get('error')]
        std_tot = round(sum(float(e.get('cost_usd_standard') or 0.0) for e in entries), 6)
        con_tot = round(sum(float(e.get('cost_usd_conservative') or 0.0) for e in entries), 6)
        max_req = int(ml.get('max_requests', 180))
        max_con = float(ml.get('max_spend_usd', 15.0))
        main_ledger_summary = f'{len(entries)}/{max_req} req, ${std_tot:.6f} std / ${con_tot:.6f} cons'
        if len(entries) != 90 or pending or errs or len(entries) > max_req or con_tot > max_con:
            failures.append(f'Main H2 ledger check failed: {main_ledger_summary}, pending={len(pending)}, errs={len(errs)}')

    # 10. Verify zero edits outside h/ vs BASE_COMMIT
    diff_out = subprocess.run(['git', 'diff', '--name-only', BASE_COMMIT], cwd=REPO, capture_output=True, text=True, check=True).stdout.splitlines()
    outside = [p for p in diff_out if p.strip() and not p.startswith('h/')]
    if outside:
        failures.append(f'Files modified outside h/ vs {BASE_COMMIT}: {outside}')
    untracked = subprocess.run(['git', 'ls-files', '--others', '--exclude-standard'], cwd=REPO, capture_output=True, text=True, check=True).stdout.splitlines()
    outside_u = [p for p in untracked if p.strip() and not p.startswith('h/')]
    if outside_u:
        failures.append(f'Untracked files outside h/: {outside_u}')

    if failures:
        print('FINAL H2 AUDIT FAILED:')
        for item in failures:
            print(' -', item)
        sys.exit(1)

    print(
        f'FINAL H2 AUDIT PASS: {len(doc_files)} docs/exports + {len(py_files)} py files clean '
        f'(0/103 protected validation IDs, 0 private paths/secrets, 0/43 H2-reserve IDs in pre-opening docs & code), '
        f'8/8 implementation pins intact, 19/19 policy hashes invariant, Selected H={EXPECTED_SELECTED_H} '
        f'({EXPECTED_SELECTED_H_SHA256[:12]}), Seal-1 & Seal-2 verified, 0 frozen A-G edits, '
        f'H1/h2-prep ledgers immutable, Main H2 ledger reconciled ({main_ledger_summary}).'
    )


if __name__ == '__main__':
    main()
