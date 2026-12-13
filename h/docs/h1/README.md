# CSC2108 — Condition H1 Overnight Research & Development Handoff

Interim development pass (Saturday Dec 12 → Sunday Dec 13, 2026) on branch `feat/csc2108-h`. **Neither final Condition H nor Monday's 20-task validation is frozen or run yet.**

| Document | Contents |
|---|---|
| [`00_SCOPE_AND_STATUS.md`](00_SCOPE_AND_STATUS.md) | Executive summary, complete H1 API ledger reconciliation (`261/350` req, `$1.13` std / `$6.75` cons), machine state, reproducibility & resume commands |
| [`01_LITERATURE_AND_PROPOSALS.md`](01_LITERATURE_AND_PROPOSALS.md) | Verified literature synthesis, Astra independent proposals, Claude Opus 5.5 strategic critique, retained/adapted/rejected A–G mechanisms |
| [`02_OFFLINE_ANALYSIS.md`](02_OFFLINE_ANALYSIS.md) | Historical A–G economics, Monday `4E/8M/8H` reweighting, `22%` routing ceiling, trajectory/PPHF/CV analysis, frozen-B `B-Guard` reconstructability & cached-rate audit |
| [`03_C_PLUS_CONTROL.md`](03_C_PLUS_CONTROL.md) | Lightweight C+ control specification, SHA-256 prompt/delivery hashes, G3 match/nonmatch table, 16 unit tests, 3-task live smoke test |
| [`04_H_IMPLEMENTATION.md`](04_H_IMPLEMENTATION.md) | Condition H state machine (`H-R`, `H-P`, `B-live`), immutable policy SHA-256 fingerprints, safeguards, 61 tests, sample live traces |
| [`05_DEVELOPMENT_RESULTS.md`](05_DEVELOPMENT_RESULTS.md) | Phase 1 (42 disjoint tasks), Phase 2 (24 disjoint tasks + 20-task Monday prefix + 10-task 2-seed), variance-reduced & cached accounting, `T` empirical falsification, `abc356_e@2109` root-cause failure analysis |
| [`06_H2_PLAN_AND_OPUS_PACK.md`](06_H2_PLAN_AND_OPUS_PACK.md) | Prioritized Sunday H2 refinement plan (`H-P` vs `H-P-AST` vs `H-P-Strict` on untouched 43-task H2 disjoint reserve) & compact Sunday Opus evidence package |
| [`07_FIREWALL_AND_INTEGRITY.md`](07_FIREWALL_AND_INTEGRITY.md) | 103-task holdout protection, 20-task validation cohort SHA-256/counts/zero-overlap attestation, baseline A–G hash invariance, export sanitization audit |
| [`exports/h1_master_summary.json`](exports/h1_master_summary.json) | Machine-readable master summary of all H1 cohorts, cuts, live runs, diagnostics, policy hashes, and ledger totals |
| [`exports/h1_ledger_sanitized.json`](exports/h1_ledger_sanitized.json) | Sanitized per-request ledger reconciliation (hashed request IDs, observed model/effort, token counts, standard/cached/conservative costs) |
| [`exports/h1_live_cells.csv`](exports/h1_live_cells.csv) | Flat per-cell live results table (`B-live`, `H-R`, `H-P`, shadow `B-Guard`) |
