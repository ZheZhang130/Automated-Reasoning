# Prioritized H2 Plan & Compact Sunday Opus Checkpoint Package

> The [H1 critical assessment and revised H2 addendum](08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md) supersedes the original shortlist, selection rules, budget estimate and schedule below.

## 1. Original Sunday H2 Shortlist

**Objective:** Evaluate the concise quadratic-time false accept observed in H1 (`abc356_e@2109`) on the separately held 43-task H2 development panel (reported as 3 easy, 7 medium and 33 hard). Select and freeze one H policy, finalize C+ and stage the Monday launch workflow for future authorized use.

### Retain, Refine, or Abandon

- **RETAIN (Proven Core):**
  1. **H-P:** Passed 22/24 (91.7%) with zero paired losses against B-live on seed 2108. The 20-task development view passed 18/20 and the 16-task core 14/16, each with zero paired losses. Monday-reweighted matched-B savings were 31.8% standard / 27.9% cached vs B and 15.8% / 17.4% vs B-Guard. Live guards fired in 60 unique arm–task–seed observations across 35 task–seed pairs: 35 B-Guard shadows (3 fidelity, 22 disjoint s2108, 10 disjoint s2109) and 25 H-P stops (2, 16, 7). All 35 shadows matched the final B-live bytes and verdict, with 33 hidden passes. H-P stops passed 23/25 with zero paired losses vs B-live. The 199 historical and pilot guard firings preserved B’s submission and hidden verdict, with 193 hidden passes.
  2. **H-R** remains a collaboration reference. **B-Guard** is a derived comparison that needs a verified postprocessor for the official Monday B logs, with exact-byte offline scoring when the action-2 digest differs.
  3. **C+ (`341aec3`):** Implementation, 16 tests and three smoke cells are recorded. Freeze after shared-plan compatibility, authorized Monday ledger routing, batch resume and manifest binding are ready.
- **TEST ONE FOCUSED REFINEMENT PAIR IN H2 (Zero Frontier API Cost First!):**
  Compare three pre-registered local-acceptance gates on **all 43 untouched H2 disjoint reserve tasks** (`local-probe`, `$0` API, 2 seeds `2108–2109` on the 10 easy/medium + 1–2 seeds on hard = ~60–90 min GPU):
  1. **`H-P` (Baseline Contender):** Current `≤3` act, `≤45 s`, clean 1st-try pass, `≤512` tok + Action-2 Guarded B.
  2. **H-P-AST (retrospective hypothesis):** Add a host-side veto for nested Python loop depth ≥2 and parsed public-statement maximum constraint ≥10⁴. The rule flagged the `abc356_e@2109` candidate and one of ten true accepts, retaining six of six correct easy cells and three of four correct medium cells in the retrospective sample. It needs no new frontier or GPU requests. CPU overhead has yet to be measured.
  3. **Proposed H-P-Strict:** The H1 H-R-Strict offline cut (≤3 actions, clean exact submission, ≤320 first-reply tokens, ≤45 code lines, ≤30 s), combined with the H-P frontier guard. This combination requires a live policy binding if selected.
  4. *(Optional secondary only if `H-P-AST` rejects >2 true amortized-$O(N)$ mediums on the 43-task H2 reserve)*: **`H-P-Stress`** — when `H-P-AST` flags a candidate (`~3–5%` of tasks), run a single `2 s` sandbox timing check on a locally generated max-$N$ input (`$0` API) and escalate on TLE/error instead of rejecting unconditionally.
- **ABANDON (Falsified / Killed — Do Not Revisit in H2):**
  - `H-R30` & `H-R-Clean30` (killed in Phase 1: `2` wrong hard accepts each).
  - `T` low-effort frontier code audit (killed in H1 live probe: `$0.00604` = `87%` of Guarded-B cost, `1` false `KEEP`).
  - `V` local brute-force oracle & `D-Esc` new frontier harness (killed at Opus review).
  - `H-P-Skip` 600-char statement skip (forfeited `4/4` medium wins in Phase 1; document as latency ablation only).
  - Universal upfront planning, G-style review and F-style verification were excluded from H1’s shortlist. Direct B was favored on the historical matched A-failure/G-review sample.

### Original H2 Schedule and Budget Estimate

The original estimate of 90–120 paid requests exceeds H1’s 89 remaining requests (261/350). Paid H2 requires explicit H2 budget authorization or an explicitly approved cap within remaining authorized headroom. The revised schedule and 12-task paired subset are specified in [the addendum](08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md#5-h2-preregistration-and-eight-hour-plan).

1. **H2 Step 1 (GPU-only, `$0` API, ~75 min):** Run `local-probe` on untouched `h2_disjoint_reserve_43.json` (`43` tasks, seed `2108`, plus seed `2109` on the `10` easy+medium + `10` hard = `63` probe cells) and score offline across `H-P`, `H-P-AST`, and `H-P-Strict`.
   - **Selection rule to freeze before H2 scoring:** Among policies with zero wrong local accepts, select the one with the greatest preregistered matched-B savings estimate. Specify the comparator and fallback in advance. If no policy meets the accuracy criterion, classify that as a failed screen and report the explicitly selected fallback and its observed errors.
2. **H2 Step 2 (paid API, planning estimate 90–120 requests / ~$4–$6 conservative / ~25 min):** On a pre-registered 15–20 task dev subset, run B-live, the selected policy (including Strict if chosen), and H-R as reference if distinct. Confirm the approved budget can cover request bounds/retries and measure paired losses and end-to-end costs and latency.
3. **H2 Step 3 (Opus H2 Checkpoint + Independent Audit + Freeze, ~45 min):**
   - Present compact H1+H2 evidence package to Claude Opus 5.5 for final Monday go/no-go selection (uses remaining Sunday Claude reserve).
   - Run independent GPT-6.2 Sol code & claims audit on the frozen H and C+ implementation.
   - Freeze Monday execution code, the selected H and C+ definitions, the already-attested selection-manifest digest, budget allocations and 240-cell schedule template. At the authorized Monday launch, verify the selected manifest, stage the approved tasks, author 20 shared plans, pin staged hashes and all generated specs, and run strict preflight before the four-arm queue.
   - **Fallback:** H-R-Strict passed five of five Phase 1 accepts and rejects `abc356_e@2109` under its 320-token cap. H2 determines end-to-end accuracy and savings for a selected strict hybrid. Freeze a live implementation with recorded results and actual measured cost.

---

## 2. Compact Evidence Package for Sunday's Opus H2 Checkpoint

*(Self-contained brief — ready to paste directly into Claude Opus 5.5 tomorrow night after adding H2's 43-task reserve results; zero raw log reading required.)*

- **H1 status:** H1 attested 20 validation tasks (`4E/8M/8H`) with zero overlap with 169 consumed tasks. C+ passed 16 tests and completed three smoke cells with one hidden pass, two KEEP responses on two requests, and two verified isolated payloads. H1 recorded a separate 43-task (`3E/7M/33H`) consumed panel for H2.
- **H1 Phase 1 (`42` disjoint tasks `5E/14M/23H`, `$0` API):** `H-R` = `8/8 (100%)` precision (`4/5 E`, `4/14 M`, `0/23 H`, rejected all `4` PPHFs including `11.35 s` hard `abc388_f`); `H-R-Strict` = `5/5 (100%)`; `H-R30` & `H-R-Clean30` KILLED (`2` hard PPHFs each).
- **H1 Phase 2 (24 consumed tasks, `4E/8M/12H`, seed 2108):** Each scored policy passed 22/24 (91.7%) with zero paired losses vs B-live. Both smaller views also had zero paired losses (18/20 Monday-shaped, 14/16 core). Monday-reweighted per-attempt standard/cached cost was B-live $0.01131/$0.00953, B-Guard $0.00916/$0.00832, H-R matched-B $0.00928/$0.00770, and H-P matched-B $0.00772/$0.00687. Observed H-P saved 40.9%/35.0% on Monday weights and used 39 vs 77 calls on the unweighted panel. H-P mean wall was 34.7 s (p90 56.9 s vs 15.1 s for B-live) with 23.6 s mean inference-request time. Live guards fired in 60 unique arm–task–seed observations across 35 task–seed pairs: 35 B-Guard shadows (3 fidelity, 22 disjoint s2108, 10 disjoint s2109) and 25 H-P stops (2, 16, 7). All 35 shadows matched the final B-live bytes and verdict, with 33 hidden passes. H-P stops passed 23/25 with zero paired losses vs B-live. The 199 historical and pilot guard firings preserved B’s submission and hidden verdict, with 193 hidden passes.
- **H1 Multi-Seed (`10` tasks `2E/4M/4H`, seeds `2108+2109`):** `B-live 20/20`, `B-Guard 20/20`, `H-P 19/20` (`-42.0%` std / `-38.7%` cached). Single regression (`abc356_e@2109`, hard): concise `373`-tok / `44`-line naive $O(U^2)$ double loop passed public in `9.8 s`, failed hidden `16/20 TLE`. Caught by both `H-R-Strict` (`≤320` tok) and zero-cost `AST nested-loop depth≥2 + statement constraint≥10^4` (`H-P-AST`, flagging `abc356_e@2109` and only `1/10` true accepts).
- **H1 `T` Probe (`6` live low-effort audits):** Killed (`$0.00604` mean = `87%` of `H-P` Guarded-B `$0.00692`, `1` false `KEEP`).
- **H1 spend:** 261/350 completed requests (121 B-live, 65 H-R, 67 H-P, 2 C+, 6 T-probe). Spend was $1.125384 standard, $0.946953 cached and $6.752304 conservative.
- **H2 decision:** Apply the signed correctness, cost, latency and integrity screens in the [revised H2 plan](08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md#5-h2-preregistration-and-eight-hour-plan). Record a qualifying H policy, the audited conservative fallback with measured shortfalls, or H no-go. Monday needs a separate authorized launch and 240-cell readiness check.
