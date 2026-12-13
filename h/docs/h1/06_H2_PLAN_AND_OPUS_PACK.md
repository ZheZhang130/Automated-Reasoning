# Prioritized H2 Plan & Compact Sunday Opus Checkpoint Package

## 1. Prioritized Plan for Sunday Night (H2 — Final Refinement, Selection & Freeze)

**Objective:** Resolve the single remaining precision failure mode discovered in H1 (`abc356_e@2109` concise naive $O(U^2)$ TLE) **out-of-sample** on the untouched **43-task H2 disjoint reserve** (`h2_disjoint_reserve_43.json`: `3` easy / `7` medium / `33` hard), select ONE frozen Condition H policy + finalize C+ freeze, run an independent audit, and hand off Monday-ready launch scripts — WITHOUT touching any of the 103 reserved holdout tasks.

### Retain, Refine, or Abandon

- **RETAIN (Proven Core):**
  1. **`H-P` (`H-R` + Action-2 Guarded Early Stop):** `24/24` parity with B on seed `2108` (`-31.8%` std / `-27.9%` cached Monday-reweighted variance-reduced savings vs B; `-15.8%` std / `-17.4%` cached over `B-Guard`; `247/247` guarded cells with `0` regressions across archive + live).
  2. **`H-R` as simple pure-collaboration reference** and **`B-Guard` free ablation** (reconstructable from unmodified Monday frozen-B logs).
  3. **Condition C+ (`341aec3`):** Implementation, 16 tests, and live smoke are complete; freeze as-is on Sunday after final manifest hash binding.
- **TEST ONE FOCUSED REFINEMENT PAIR IN H2 (Zero Frontier API Cost First!):**
  Compare three pre-registered local-acceptance gates on **all 43 untouched H2 disjoint reserve tasks** (`local-probe`, `$0` API, 2 seeds `2108–2109` on the 10 easy/medium + 1–2 seeds on hard = ~60–90 min GPU):
  1. **`H-P` (Baseline Contender):** Current `≤3` act, `≤45 s`, clean 1st-try pass, `≤512` tok + Action-2 Guarded B.
  2. **`H-P-AST` (Top Refinement Candidate — Zero Cost, Zero Latency):** Identical to `H-P`, plus a static host-side complexity veto: **escalate if candidate Python AST has nested loop depth `≥ 2` AND parsed statement max constraint `≥ 10^4`**. Zero API cost, zero GPU cost, `<1 ms` CPU, zero new prompts, deterministic, catches `abc356_e@2109` while preserving `5/5` easy and `3/4` medium H1 accepts (including $H,W \le 1000$ grids).
  3. **`H-P-Strict` (Pre-Registered Conservative Fallback):** `≤320` tok, `≤45` lines, `≤30 s` + Action-2 Guarded B.
  4. *(Optional secondary only if `H-P-AST` rejects >2 true amortized-$O(N)$ mediums on the 43-task H2 reserve)*: **`H-P-Stress`** — when `H-P-AST` flags a candidate (`~3–5%` of tasks), run a single `2 s` sandbox timing check on a locally generated max-$N$ input (`$0` API) and escalate on TLE/error instead of rejecting unconditionally.
- **ABANDON (Falsified / Killed — Do Not Revisit in H2):**
  - `H-R30` & `H-R-Clean30` (killed in Phase 1: `2` wrong hard accepts each).
  - `T` low-effort frontier code audit (killed in H1 live probe: `$0.00604` = `87%` of Guarded-B cost, `1` false `KEEP`).
  - `V` local brute-force oracle & `D-Esc` new frontier harness (killed at Opus review).
  - `H-P-Skip` 600-char statement skip (forfeited `4/4` medium wins in Phase 1; document as latency ablation only).
  - Universal upfront planning / G-review / F-verify (dominated by direct B takeover on cold cost & accuracy).

### Concrete H2 Execution Schedule & Budget Estimate

1. **H2 Step 1 (GPU-only, `$0` API, ~75 min):** Run `local-probe` on untouched `h2_disjoint_reserve_43.json` (`43` tasks, seed `2108`, plus seed `2109` on the `10` easy+medium + `10` hard = `63` probe cells) and score offline across `H-P`, `H-P-AST`, and `H-P-Strict`.
   - **Selection rule (pre-register before scoring H2!):** Prefer the highest-savings policy among `{H-P, H-P-AST, H-P-Strict}` that achieves **0 wrong local accepts** on `h2_disjoint_reserve_43` (or fewest wrong accepts if none hits 0, falling back to `H-P-Strict` or `H-R` if guarded early stop ever regresses).
2. **H2 Step 2 (Paid API ~90–120 requests / `~$4–$6` conservative, ~25 min):** Run live paired `B-live` vs the selected winner (`H-P` or `H-P-AST`) vs `H-R` on a pre-registered `15–20` task subset of `h2_disjoint_reserve_43` (weighted toward easy/medium + hard ARC), verifying end-to-end live execution, zero regressions, and exact cost/latency reconciliation.
3. **H2 Step 3 (Opus H2 Checkpoint + Independent Audit + Freeze, ~45 min):**
   - Present compact H1+H2 evidence package to Claude Opus 5.5 for final Monday go/no-go selection (uses remaining Sunday Claude reserve).
   - Run independent GPT-6.2 Sol code & claims audit on the frozen H and C+ implementation.
   - Freeze final H and C+ manifests, source/prompt/policy SHA-256 hashes, preflight checks, and Monday `20 × 3 × 4 = 240`-cell launch queue (`B`, `C+`, `G`, `H`) WITHOUT staging or opening the 20 validation tasks until Monday's authorized launch.
   - **Realistic fallback if no hybrid clears H2 precision bar:** Freeze `H-P-Strict` (zero wrong accepts across all 60 historical + 42 Phase 1 + 10 seed-2109 tasks) or `H-R-Strict` (pure collaboration fallback), reporting exact savings honestly even if modest (~15–22%).

---

## 2. Compact Evidence Package for Sunday's Opus H2 Checkpoint

*(Self-contained brief — ready to paste directly into Claude Opus 5.5 tomorrow night after adding H2's 43-task reserve results; zero raw log reading required.)*

- **H1 Status:** Firewall verified (`20` validation tasks locked `4E/8M/8H`, `0` overlap with `169` consumed); `C+` built, `16` tests + 3-task live smoke passed (`2` calls, both `KEEP`, strict prompt isolation verified). `43` disjoint consumed tasks (`3E/7M/33H`) kept completely untouched for H2.
- **H1 Phase 1 (`42` disjoint tasks `5E/14M/23H`, `$0` API):** `H-R` = `8/8 (100%)` precision (`4/5 E`, `4/14 M`, `0/23 H`, rejected all `4` PPHFs including `11.35 s` hard `abc388_f`); `H-R-Strict` = `5/5 (100%)`; `H-R30` & `H-R-Clean30` KILLED (`2` hard PPHFs each).
- **H1 Phase 2 (`24` disjoint tasks `4E/8M/12H`, seed `2108`, live paired):** All 4 arms matched `22/24 (91.7%, 0 losses)`. Monday-reweighted variance-reduced spend: `B-live $0.01131` std / `$0.00953` cached; `B-Guard $0.00916` (-19.0%) / `$0.00832` (-12.7%); `H-R $0.00928` (-18.0%) / `$0.00770` (-19.2%, beats `B-Guard` by `7.4%` cached); `H-P $0.00772` (**-31.8% vs B, -15.8% vs B-Guard**) / `$0.00687` (**-27.9% vs B, -17.4% vs B-Guard**). Observed live `H-P` saved `40.9%` std / `35.0%` cached (`-49.4%` requests), mean wall `34.7 s` (`p90 = 56.9 s` vs B `15.1 s`), GPU `23.6 s`/att. `GuardedEarlyStop` = `247/247` (`199` archived + `48` live) zero regressions, properly declined on hard multi-turn ARC (`arc184_e`, `arc194_e`).
- **H1 Multi-Seed (`10` tasks `2E/4M/4H`, seeds `2108+2109`):** `B-live 20/20`, `B-Guard 20/20`, `H-P 19/20` (`-42.0%` std / `-38.7%` cached). Single regression (`abc356_e@2109`, hard): concise `373`-tok / `44`-line naive $O(U^2)$ double loop passed public in `9.8 s`, failed hidden `16/20 TLE`. Caught by both `H-R-Strict` (`≤320` tok) and zero-cost `AST nested-loop depth≥2 + statement constraint≥10^4` (`H-P-AST`, flagging `abc356_e@2109` and only `1/10` true accepts).
- **H1 `T` Probe (`6` live low-effort audits):** Killed (`$0.00604` mean = `87%` of `H-P` Guarded-B `$0.00692`, `1` false `KEEP`).
- **H1 Spend:** `261 / 350` requests (`$1.125` std / `$6.752` of `$60.00` conservative, `0` failures).
- **Decision for Opus on Sunday:** After observing H2's 43-task reserve results, choose final Monday Condition H from `{H-P, H-P-AST, H-P-Strict}` (or `H-P-Stress` if tested) and confirm Monday `20 × 3 × 4` readiness.
