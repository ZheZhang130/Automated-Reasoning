# CSC2108 Main H2 — Final Condition H Closure, Freeze & Monday Validation Readiness

> **Final independent validation: complete (2026-12-15 UTC).** Results, analysis, operations log and the paper
> handoff are in [`results/final-validation/`](../../../results/final-validation/README.md); start with
> [FINAL_REPORT.md](../../../results/final-validation/FINAL_REPORT.md). Headline (frozen judge, 60 attempts per
> arm): B 54/60, H (`H-P-Stress-EA`) 53/60 (1 unresolved), G 46/60, C+ 44/60, shadow B-Guard 54/60.
> Everything below describes the **frozen pre-validation state** at `01d8e583cf846c24c62b37e7c381b1b96477f59a`
> and is kept unchanged as development evidence; its `live12` and matched figures are not validation results.

- **Development Status:** **CONDITION H DEVELOPMENT FORMALLY CLOSED — READY FOR MONDAY 240-CELL INDEPENDENT VALIDATION**
- **Final Selected & Frozen Condition H:** **`H-P-Stress-EA`** (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`)
- **Final Frozen Condition C+:** **`C+` (`c-plus-v1` + shared `plan-v1` + `DELIVERY_G3_MATCHED`)**
- **Campaign Seals:** `Seal-1` `bc4aa4389370df2777977889bd4fda3cf98ea9a58f85b4038f338a4f7b4eff13` · `Seal-2` `a2a92f336636041a71829dfc26996f799b64c5546e491e8af8605860aaa2ea5c`
- **Main H2 Reconciled Ledger:** `90 / 180` requests (`$0.362978` standard / `$0.3079673` project-cached / `$2.177868` conservative vs `$15.00` cap; `0` pending, `0` errors, `0` duplicates, `0` unaccounted)
- **Prior Immutable Ledgers:** H1 `261/350` (`82d2bebf...`, untouched) · H2-prep `5/40` (`ebb55193...`, untouched)
- **Verification Suites:** `307/307` H tests PASS · `42/42` Monday real-runner & M01–M09 tests PASS · `10/10` Monday post-scoring analyzer tests PASS · `262` frozen FG tests ran (`16` skipped, `0` failures) · `h.audit_h2_final` / `h.audit_h2_prep` / `h.audit_h1_export` ALL PASS
- **Monday Validation Status (pre-validation snapshot; superseded by the completed validation above):** **READY TO LAUNCH — STOPPED PENDING EXPLICIT OPERATOR AUTHORIZATION** (`103` protected & `20` Monday validation tasks 100% sealed & untouched; `0` Monday plans authored; `0` Monday paid API calls)

---

## Headline Results Summary (Strictly Separated by Provenance)

| Metric (Monday `20/40/40` Weights, `live12` Paired Cohort) | `B-live` | Shadow `B-Guard` | Pre-Unseal `H-P-Verify-EA` | Confirmed Final **`H-P-Stress-EA`** (§9.5 Public-Only) |
|---|---:|---:|---:|---:|
| Reserve `63`-Probe Wrong Local Accepts (`C1`) | — | — | `0 / 63` (`10/10` AC) | **`0 / 63` (`10/10` AC)** |
| `live12` Frozen-Judge Pass Rate (`0` Paired Losses) | `9 / 12` | `9 / 12` (`9` fires, `0` unres.) | `9 / 12` (`0` wins / `0` losses; `22.09%` 95% UB) | `4/4` local accepts bound to sealed PASS (`0/8` new §9.5 frontier subs scored on hidden) |
| Matched API Cost — Standard `$2/$10` (`C4`) | `$0.012625` | `$0.010900` (`-13.66%`) | `$0.009427` (`-25.33%` B / `-13.52%` BG) | **`$0.009427` (`-25.33%` B / `-13.52%` BG)** |
| Matched API Cost — Cached `$0.10/M` (`C4`) | `$0.010513` | `$0.009758` (`-7.19%`) | `$0.008284` (`-21.21%` B / `-15.10%` BG) | **`$0.008284` (`-21.21%` B / `-15.10%` BG)** |
| Live Outer Wall `p50` / `p90` (`C5` Gates: `+25s` / `+60s`) | `11.16 s` / `23.88 s` | N/A *(shadow)* | `25.09 s` (`+13.93 s`) / `44.60 s` (`+20.72 s`) | **`18.83 s` (`+7.67 s`) / `32.20 s` (`+8.32 s`)** |
| Live Mean Local GPU Kernel Time (`C5` Gate: `<=30s`) | `0.00 s` | `0.00 s` | `7.310 s` *(corrected w/ Attempt-2)* | **`4.352 s`** (HTTP inf. `8.208 s`) |
| Matched GPU Break-Even vs `B-Guard` (CPU `$1/hr`, fixed host speed) | — | — | `$0.711 / GPU-hr` | **`$1.188 / GPU-hr`** (`+2.14%` even at `$1/hr`) |
| Priced API + Hardware Matched Saving vs `B` / `B-Guard` (`$0.25/GPU-hr`) | — | — | `+21.20%` / `+8.74%` std | **`+22.87%` / `+10.67%` std** (`+18.26%` / `+11.92%` cac) |

---

## Complete Canonical Document & Artifact Index

| File | Description |
|---|---|
| [00_H2_PREREGISTRATION.md](00_H2_PREREGISTRATION.md) | Frozen pre-opening preregistration protocol (`1f26a0a`, untouched; paired with [preregistration_spec.json](preregistration_spec.json)) |
| [01_DAYTIME_SEAL1_CHECKPOINT.md](01_DAYTIME_SEAL1_CHECKPOINT.md) | Sanitized daytime zero-API `Seal-1` checkpoint record (`1551543`, untouched) |
| [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md) | Complete prospective H2 results (`C1–C6`), corrected Tier-2 diagnostics & Verify-EA GPU accounting, separated `H-AR` vs `R0` evidence classes, §9.5 confirmation of `H-P-Stress-EA`, and `90/180` ledger reconciliation |
| [03_STRATEGIC_REVIEW_AND_TECHNICAL_AUDIT.md](03_STRATEGIC_REVIEW_AND_TECHNICAL_AUDIT.md) | Pre-freeze GPT-6.2 Astra strategic review, GPT-6.2 Sol technical audit & defect-resolution ledger, and Gemini Neon freeze synthesis |
| [04_FINAL_H_AND_C_PLUS_FREEZE.md](04_FINAL_H_AND_C_PLUS_FREEZE.md) | Frozen Condition H (`H-P-Stress-EA`) & Condition C+ definitions, cryptographic pins, 5-part A–G & C+ -> H summary, and boundary conditions |
| [05_MONDAY_VALIDATION_LAUNCH_RUNBOOK.md](05_MONDAY_VALIDATION_LAUNCH_RUNBOOK.md) | `M01–M09` + freeze-boundary readiness status, exact `MondayBudgetCoordinator` lane allocations (`750` req / `$45` cons: `FG 450/$27`, `H 300/$18`), exact launch/pause/resume/scoring/analysis CLI runbook, and untouched cohort attestation |
| [06_RESEARCH_CONTINUITY_AND_MECHANISM_AUDIT.md](06_RESEARCH_CONTINUITY_AND_MECHANISM_AUDIT.md) | Independent final-H selection audit, comprehensive 12-dimension A–G / C+ / H-AR mechanism continuity matrix, detailed exclusion justifications (C, D, E, F, G), substantive H-AR synthesis assessment, 5-category disposition of all alternatives, and bounded practical optimality rationale |
| [07_FINAL_H_EVIDENCE_STATUS_AND_PAPER_PACKAGE.md](07_FINAL_H_EVIDENCE_STATUS_AND_PAPER_PACKAGE.md) | Exact 12-cell §9.5 SHA binding check, 6-category Final-H Evidence-Status Table, paper-ready Research Progression & Contextual Interpretation (10 regimes), 14-point Threats to Validity, Future Work, neutral Monday placeholders, and Claim-to-Evidence Reference Table |
| [08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md](08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md) | Prospective Monday validation analysis protocol (§9), 26 preregistered metrics & task-clustered bootstrap/t-CI statistical methodology (§10), blinded judge-defect adjudication & arm-symmetric sensitivity policy (§11), 27-item operational readiness audit (§12), and empirical 240-cell workload/runtime/budget forecast + budget-exhaustion policy (§13) |
| [09_FINAL_CLOSURE_REVIEWS_AND_SYNTHESIS.md](09_FINAL_CLOSURE_REVIEWS_AND_SYNTHESIS.md) | Independent closure reviews (GPT-6.2 Astra scientific review + Sol/programmatic technical verification), Gemini Neon final synthesis & closure sign-off, outstanding non-blocking limitations, and explicit firewall & zero-new-spend attestation |
| [templates/monday_reporting_templates.md](templates/monday_reporting_templates.md) | Committed empty preregistered Monday reporting tables emitted by `h/monday/analyze_monday.py` |
| [exports/h2_results_sanitized.json](exports/h2_results_sanitized.json) | Complete sanitized machine-readable H2 results (pre-unseal + §9.5 confirmation separated) |
| [exports/h2_ledger_reconciled_sanitized.json](exports/h2_ledger_reconciled_sanitized.json) | Sanitized `90/180` request reconciliation table & prior immutable ledger hashes |
| [exports/final_freeze_manifest.json](exports/final_freeze_manifest.json) | Cryptographic freeze manifest for Condition H, Condition C+, all 19 policy hashes, 8 implementation pins, and untouched Monday cohort attestation |
| `h/monday/analyze_monday.py` & `test_analyze_monday.py` | Tested stdlib-only offline Monday statistical analysis, SVG figure generation, and fail-closed §11 judge-defect sensitivity suite (`10/10` tests PASS) |
| `h/docs/h1/README.md` & `h/docs/h2-prep/README.md` | Prior H1 development and H2-prep continuity documentation indexes |
