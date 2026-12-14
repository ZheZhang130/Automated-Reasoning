# Independent Strategic Review, Technical Audit & Final Architecture Synthesis

This document records the three-part independent evaluation completed prior to freezing **Condition H (`H-P-Stress-EA`)** for Monday's independent 240-cell validation campaign:

1. **Independent Strategic Architecture Review** — conducted by **GPT-6.2 Astra** (substituting for Claude Opus 5.5 due to weekly Claude API quota exhaustion at `0%` on December 13, 2026; documented transparently as an operational reviewer substitution with zero changes to preregistered criteria).
2. **Independent Technical & Methodological Audit** — conducted by **GPT-6.2 Sol** (read-only code, seal, judge-binding, economics, firewall, and Monday-runner audit at commit `1551543`).
3. **Final Lead Synthesis & Freeze Reconciliation** — conducted by **Gemini Neon** after resolving every audit defect and passing the mandatory §9.5 post-unseal public-suite-only live confirmation of `H-P-Stress-EA`.

---

## 1. GPT-6.2 Astra Independent Strategic Review Summary

- **Verdict:** **Select `H-P-Stress-EA` under the §11.2 fallback ladder; hold Monday freeze until it passes the mandatory §9.5 public-suite-only live confirmation on `live12` (`seed 2108`).**
- **Key Interpretive Ruling (§11.1 vs §11.2):**
  - Under a literal all-candidate §11.1 simplicity tie-break (after disqualifying `H-P`/`H-P-EA` on `abc356_e@2109`), static ablation `H-P-AST` ties `H-P-Stress-EA` on matched `C4` (`13.52%` vs `B-Guard`).
  - Astra ruled that **§11.2 governs fallback eligibility when component promotion (`C2(b)` / `C3`) fails**: §1 designates `H-P-AST` as the static ablation (`4,096`-token cap, no early abort), §11 directs unmet component gates to the fallback ladder, and §11.2 explicitly names `H-P-Stress-EA` as the deployable rung directly below `H-P-Verify-EA` without making `C2(a)` a prerequisite. `H-P-Stress-EA` beats `H-P-Strict` by **+5.54 percentage points** (`13.52%` vs `7.98%`, outside the `<2` percentage-point simplicity tie band).
  - Astra required explicitly disclosing both the unmet `C2(a)` gate and the alternate literal §11.1 `H-P-AST` reading in the publication record (honored in [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md) and below), and cautioned against citing H1's sample-contaminated `6/80` AST false-veto rate as a prospective rate for the frozen constraints-only AST.
- **Five Anticipated Paper Reviewer Objections & Monday Responses:**
  1. *Multi-arm development search:* Publish the ordered §11.2 decision path, the literal §11.1 `H-P-AST` tie disclosure, the unmet `C2(a)`/`C2(b)`/`C3` gates, and strict separation of pre-unseal discovery vs §9.5 confirmation.
  2. *Small clustered development sample & easy-task concentration:* Monday's 240 cells provide **20 independent task clusters** (`4E/8M/8H`) × 4 arms × 3 paired seeds, reported with discordant pairs, per-task seed means, task-cluster CIs, and 20/40/40 weights.
  3. *Frozen checker validity & verifier coverage:* Keep frozen `csc2108-judge:0.2.1` primary across all four arms, disclose statement/checker mismatches (`abc392_d` float tolerance, `abc396_e` multi-answer) alongside frozen `9/12` counts, and report V1 trigger/sandbox/abstention counts explicitly.
  4. *Cost attribution & hardware sensitivity:* Report matched vs observed bills separately against both `B` and `B-Guard`, standard vs project-cached pricing, and full hardware break-even & `$0.10/$0.25/$0.50/$1.00/GPU-hr` sensitivity using the selected policy's *own* measured live GPU time.
  5. *Reproducibility & cohort independence:* Preserve first-complete-wins records, hash-chained seals, shared `plan-v1` bindings for `C+`/`G`, exclusive timing leases, 100% ledger reconciliation, and verified untouched Monday cohort sealing until policy freeze.

---

## 2. GPT-6.2 Sol Independent Technical Audit & Defect Resolution Ledger

GPT-6.2 Sol audited commit `1551543` end-to-end (`CONDITIONAL PASS — Monday freeze pending`) and verified:
- Both chained seals (`Seal-1` `bc4aa438...`, `Seal-2` `a2a92f33...`), `2/2` ordered seal-log entries, `35/35` hidden verdict bindings across `15` re-hashed staged hidden suites (`27` pass / `8` fail, `csc2108-judge:0.2.1`), `12/12` Stage-1 decision & cut-qualified SHA matches, `0/315` clock-boundary evaluations, `67/67` pre-confirm ledger rows (`$0.270044` std / `$0.2285594` cached / `$1.620264` cons), byte-identical prior ledgers, `0` frozen A–G edits, `0/103` reserved validation paths across `3,959` study filenames, and `5/5` finalist compatibility on synthetic Monday runners.

Every single finding raised by Sol has been resolved prior to freeze:

| Sol Finding ID | Severity | Finding Summary | Resolution Applied Tonight |
|---|---|---|---|
| `tier2_diagnostics_null` | Reporting defect | Preliminary export looked up `public_checks` at checkpoint root instead of `trajectory.public_checks`, leaving all 4 Tier-2 diagnostic rows null. | **RESOLVED:** Fixed extraction in final sanitized export ([h2_results_sanitized.json](exports/h2_results_sanitized.json)) and §2.2 of [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md): `abc361_e@2109` `20/20`, `abc382_d@2108` `38/40` (V2 catch), `abc383_d@2109` `40/40`, `abc393_e@2108` `40/40`. |
| `gpu_attempt2_omitted` | Reporting defect | Preliminary `H-P-Verify-EA` GPU mean (`6.6986 s`) omitted `7.336756 s` of V2 Attempt-2 GPU (`abc382_d@2108`), overstating GPU break-even (`$0.775` vs corrected `$0.7138/hr`). | **RESOLVED:** Corrected all-session `H-P-Verify-EA` GPU accounting (`7.3100 s` mean, `7.4329 s` Monday-weighted, `$0.7138/GPU-hr` GPU-only / `$0.7113/hr` with CPU) AND measured `H-P-Stress-EA`'s own all-session live GPU (`4.3515 s` mean, `4.4661 s` Monday-weighted, **`$1.1879/GPU-hr`** break-even). |
| `seal1_archived_policy_omission` | Integrity caveat | Seal-1 recorded 15 active modes and omitted 4 archived H1 definitions (`H-R-Strict`, `H-R30`, `H-R-Clean30`, `H-P-Skip`). | **RESOLVED:** All 19/19 policy digests verified against preregistration and recorded supplementally in [final_freeze_manifest.json](exports/final_freeze_manifest.json) without altering Seal-1 or Seal-2. |
| `stage1_raw_sha_scope` | Definition caveat | `12/12` decisions & cut-qualified SHAs matched; `10/12` raw Stage-1 submission SHAs matched (`2` rejected early-failure prefixes differed). | **RESOLVED:** Explicitly documented in §3.1 of [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md). |
| `confirmatory_run` | **Freeze blocker** | `H-P-Stress-EA` required mandatory §9.5 public-suite-only live12 confirmation before promotion. | **RESOLVED:** Executed against untouched commit `1551543` (`--batch h2-confirm`, public suite only): **12/12** decisions, **4/4** byte-identical accepted hashes, **`C5` PASS** (`p50 +7.67 s`, `p90 +8.32 s`, GPU `4.35 s`), **`C6` PASS** (`90/180` ledger reconciled). |
| Monday §7 freeze-boundary items | Launch polish | (a) `live_runners.py` reported `bool(v1)` / `bool(v2)` as triggers even on `not_triggered` / grammar abstention; (b) `verify_local` sandbox used tag rather than preflight-pinned Docker image ID. | **RESOLVED (zero edits to any of the 8 pinned H2 files):** Updated `h/monday/live_runners.py` and `h/monday/scoring_and_report.py` to report explicit `v1_evaluated` / `v1_triggered` / `v1_sandbox_ran` / `v2_abstained` counts AND wrap `verify_local.run_sandbox_batch` inside `live_runner_executors` to inject the preflight-pinned `python:3.11-slim-bookworm` image ID; verified by 2 new unit tests (`42/42` Monday suite PASS). |

---

## 3. Gemini Neon Final Synthesis & Unanimous Freeze Authorization

Reconciling Astra's strategic ruling, Sol's technical audit, and the newly passed §9.5 live confirmation yields a **unanimous, empirically grounded freeze decision**:

1. **Selected Condition H:** **`H-P-Stress-EA`** (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`).
2. **Why `H-P-Stress-EA` is the strongest scientifically defensible deployment architecture tonight:**
   - **Strict adherence to frozen preregistration:** Respects `C1` (disqualifying unverified `H-P`/`H-P-EA`), respects `C3 = INSUFFICIENT_EVIDENCE` (declining premature promotion of `H-AR-Verify-Gated`), respects `C2(b) = UNMET` (stepping cleanly down §11.2 from `H-P-Verify-EA` to `H-P-Stress-EA`), and clears `H-P-Strict` by `+5.54` percentage points (`>2` pct pt tie-break margin).
   - **Substantial live operational advantage validated by §9.5 confirmation:** Dropping `V2`'s Attempt-2 and tightening the Turn-1 cap from `1,025` to `513` tokens cut live `p50` latency overhead by **45%** (`+7.67 s` vs `+13.93 s`), cut `p90` latency overhead by **60%** (`+8.32 s` vs `+20.72 s`), cut local GPU time by **40.5%** (`4.35 s` vs `7.31 s`), and raised matched GPU break-even vs `B-Guard` from **`$0.711/GPU-hr` to `$1.188/GPU-hr`** (remaining net-positive even on `$1.00/GPU-hr` cloud hardware while preserving identical `25.33% / 21.21%` matched API savings vs `B` and `13.52% / 15.10%` vs `B-Guard`).
   - **Preserves executable verification continuity:** Retains Condition F's zero-API post-pass executable verification (`V1` constraints-only sandboxed stress timing) to guard against clean-looking quadratic/scaling failures like `abc356_e@2109`, without overclaiming unproven prospective `V1 > AST` superiority on H2's reserve.
3. **Freeze Status:** **AUTHORIZED FOR MONDAY INDEPENDENT VALIDATION** (`B`, `C+`, `G`, `H = H-P-Stress-EA` × `20` untouched tasks × `3` paired seeds = `240` cells, plus shadow `B-Guard`), pending explicit operator authorization to unseal the Monday validation cohort and launch paid execution.
