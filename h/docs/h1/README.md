# CSC2108 — Condition H1 Overnight Research & Development Handoff

Interim development pass (Saturday Dec 12 → Sunday Dec 13, 2026) on branch `feat/csc2108-h`. **Neither final Condition H nor Monday's 20-task validation is frozen or run yet.**

| Document | Contents |
|---|---|
| [`00_SCOPE_AND_STATUS.md`](00_SCOPE_AND_STATUS.md) | Executive summary, per-mode ledger reconciliation (261/350 requests, 89 remaining), reproducibility and resume commands |
| [`01_LITERATURE_AND_PROPOSALS.md`](01_LITERATURE_AND_PROPOSALS.md) | Verified literature synthesis, Astra independent proposals, Claude Opus 5.5 strategic critique, retained/adapted/rejected A–G mechanisms |
| [`02_OFFLINE_ANALYSIS.md`](02_OFFLINE_ANALYSIS.md) | Historical A–G economics, `4E/8M/8H` reweighting, `22.0%` historical A-to-full-B savings oracle, trajectory/PPHF/CV analysis, and frozen-B shadow reconstruction and cached-price audit |
| [`03_C_PLUS_CONTROL.md`](03_C_PLUS_CONTROL.md) | Lightweight C+ control specification, SHA-256 prompt/delivery hashes, G3 match/nonmatch table, 16 unit tests, 3-task live smoke test |
| [`04_H_IMPLEMENTATION.md`](04_H_IMPLEMENTATION.md) | Condition H state machine (`H-R`, `H-P`, `B-live`), immutable policy SHA-256 fingerprints, safeguards, 61 tests, sample live traces |
| [`05_DEVELOPMENT_RESULTS.md`](05_DEVELOPMENT_RESULTS.md) | Phase 1 (42 development tasks), Phase 2 (24 of those tasks, including a 20-task Monday-shaped development subset and a 10-task two-seed check), cost accounting, T-probe, and `abc356_e@2109` failure analysis |
| [`06_H2_PLAN_AND_OPUS_PACK.md`](06_H2_PLAN_AND_OPUS_PACK.md) | Original H2 shortlist and compact H1 checkpoint evidence |
| [`07_FIREWALL_AND_INTEGRITY.md`](07_FIREWALL_AND_INTEGRITY.md) | 103-task holdout protection, 20-task validation cohort SHA-256/counts/zero-overlap attestation, baseline A–G hash invariance, export sanitization audit |
| [`08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md`](08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md) | H1 critical assessment, matched cost attribution, AST and probe audits, Monday readiness, and the superseding H2 preregistration and schedule |
| [`exports/h1_master_summary.json`](exports/h1_master_summary.json) | Phase 1 and 2 results and panel overlap, three C+ smoke cells, T-probe and AST diagnostics, policy hashes, firewall attestation and ledger totals |
| [`exports/h1_ledger_sanitized.json`](exports/h1_ledger_sanitized.json) | Per-mode and per-request reconciliation. The request-ID field is a 16-hex SHA-256 prefix. Requested and nullable observed effort are recorded separately. |
| [`exports/h1_live_cells.csv`](exports/h1_live_cells.csv) | 104 physical Phase 2 B-live, H-R and H-P rows, with panel memberships, ledger receipt indices and B-Guard shadow prefix evidence on the B-live rows |
