# Main H2 Experimental Results, Confirmatory Live Run & Architecture Selection

- **Preregistration Commit:** `1f26a0a` ([00_H2_PREREGISTRATION.md](00_H2_PREREGISTRATION.md), full SHA-256 `fe104c003e52254492ffba7ba1eca995ce406ce1da81cbf058c2eeb4e180a180`)
- **Daytime Seal-1 Checkpoint Commit:** `1551543` ([01_DAYTIME_SEAL1_CHECKPOINT.md](01_DAYTIME_SEAL1_CHECKPOINT.md))
- **Seal-1 (Local, $0 API):** `bc4aa4389370df2777977889bd4fda3cf98ea9a58f85b4038f338a4f7b4eff13`
- **Seal-2 (Paid Lane, Chained to Seal-1):** `a2a92f336636041a71829dfc26996f799b64c5546e491e8af8605860aaa2ea5c`
- **Single Hidden Scoring Batch (§10 Rule 3):** `35` unique sealed `(task_id, code_sha256)` pairs (`27` pass / `8` fail; `csc2108-judge:0.2.1`; never re-run post-unseal)
- **Selected & Frozen Condition H:** **`H-P-Stress-EA`** (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`) — selected via the preregistered §11.2 fallback ladder and confirmed on the mandatory §9.5 post-unseal public-suite-only `live12` run (`12/12` Stage-1 decision identity, `4/4` byte-identical accepted candidate hashes, `C5` PASS, `C6` PASS)
- **Machine-Readable Exports:** [h2_results_sanitized.json](exports/h2_results_sanitized.json) · [h2_ledger_reconciled_sanitized.json](exports/h2_ledger_reconciled_sanitized.json) · [final_freeze_manifest.json](exports/final_freeze_manifest.json)

---

## 1. Evidence Separation & Provenance Summary

Per §2, §9.5, and §12 of [00_H2_PREREGISTRATION.md](00_H2_PREREGISTRATION.md), all evidence is strictly separated into four non-pooled classes:

1. **Class (a) — Exposed Historical & Pre-Opening Smoke:** H1 development panels, four named exposed scaling counterexamples (`abc356_e@2109`, `abc388_f@2108`, `abc400_c@2110`, `abc392_f@2110`), and as-run `h-ar-v1` exposed smoke (`FAIL_EMPIRICALLY_REJECTED`).
2. **Class (b) — Post-Fix Diagnostic Replay:** `$0`-API cached `h-ar-v2` replay over the same exposed smoke replies (never pooled with prospective metrics).
3. **Class (c) — Prospective Pre-Unseal Main H2 (43-Task Previously Consumed Development Reserve Withheld from H1/H2-Prep):** `63` zero-API probes (`43` @ seed `2108` + `20` @ seed `2109`; `3E/7M/33H`), shared V1/V2 verification, `4` zero-API `R0` branches, paid `B-live` and `H-P-Verify-EA` on the outcome-blind `12`-task live paired cohort (`3E/4M/5H`, seed `2108`), `1` primary gated `H-AR-Verify-Gated` branch, and `3` exploratory ungated `H-AR-Verify` branches — all sealed under `Seal-1` and `Seal-2` before the single hidden scoring batch. *(Note: these 43 tasks were strictly withheld from H1 and H2-prep execution, though they belong to the project's 169-task consumed pool—e.g., `abc384_b` appeared in the earlier FG2 pilot—and are strictly disjoint from the 103 protected validation tasks.)*
4. **Post-Unseal Confirmatory Live Run (§9.5, Public-Suite-Only):** Live end-to-end execution of the §11.2 fallback finalist **`H-P-Stress-EA`** on the same fixed `live12` cohort (`seed 2108`, `--batch h2-confirm`), strictly separated from Class (c) discovery, verifying Stage-1 determinism, own live `C5` latency/GPU, and `C6` ledger reconciliation without invoking a second hidden scoring pass.

All **8/8** preregistered implementation files (`h/firewall.py`, `h/h2_campaign.py`, `h/ledger_h.py`, `h/policies.py`, `h/queue_h.py`, `h/reasoning_assist.py`, `h/runner_h.py`, `h/verify_local.py`) remain byte-identical to commit `1f26a0a`. All **19/19** policy SHA-256 hashes match preregistration (Seal-1 directly recorded the 15 runnable modes; the 4 archived H1 definitions `H-R-Strict`, `H-R30`, `H-R-Clean30`, and `H-P-Skip` were independently verified unchanged per the technical audit and are archived in [final_freeze_manifest.json](exports/final_freeze_manifest.json)).

---

## 2. Prospective `63`-Probe Correctness (`C1`) & Shared Verification (`C2`)

### 2.1 Local Acceptance Correctness Across All 63 Probes (`3E/7M/33H` -> `6E/14M/43H` Cells)

All 63 `h2-probe --zero-api` executions completed with `0` errors, `0` infrastructure retries, `45/63` (`71.4%`) Turn-1 early aborts, and `0/315` evaluations inside the `±3.0 s` clock-boundary band.

| Policy | Reserve Accepts | Hidden-Correct | Wrong Accepts | E / M / H Accepts | 4 Exposed Regression Tests (`C1`) | `C1` Probe + Regression Status |
|---|---:|---:|---:|---|---|---|
| `H-P` / `H-P-EA` | 10/63 | 10 | 0 | 6 / 4 / 0 | **FAIL** (accepts `abc356_e@2109`, 16 TLE / 4 AC) | **DISQUALIFIED** |
| `H-P-Strict` | 6/63 | 6 | 0 | 6 / 0 / 0 | PASS (escalates all 4) | PASS |
| `H-P-AST` *(ablation)* | 10/63 | 10 | 0 | 6 / 4 / 0 | PASS end-to-end (upstream cuts + AST veto) | PASS |
| **`H-P-Stress-EA`** | **10/63** | **10** | **0** | **6 / 4 / 0** | **PASS** (`V1` caught 4/4 in exposed component test) | **PASS** |
| `H-P-Verify-EA` | 10/63 | 10 | 0 | 6 / 4 / 0 | PASS (`V1` caught 4/4 in exposed component test) | PASS |

**Counterexample attribution nuance:** On `abc356_e@2109` (`373` tokens, clean Tier-1 public pass), `H-P` and `H-P-EA` accept the quadratic solution and fail `C1`, whereas `H-P-Strict` (`>320` tok), `H-P-AST` (nested-loop veto), and `V1` (`timing_failed`) all escalate. On `abc388_f@2108`, `abc400_c@2110`, and `abc392_f@2110`, upstream Stage-1 eligibility cuts (`572` tokens / `2` repairs / `4,096` tokens) exclude them end-to-end for both `H-P-AST` and `H-P-Stress-EA`; in standalone exposed component testing, `V1` timed out on all `4/4` while static AST alone missed the non-nested patterns in `abc400_c` and `abc392_f`. These four exposed tests constrain eligibility and contribute zero prospective counts.

### 2.2 Shared Verification (`14` Unique Candidates) & Corrected Tier-2 Diagnostics

Shared verification executed **14** unique `V1` evaluations and **2** `V2` evaluations (`0` borderline repeats):
- **Tier-1 (`10` clean public-passing candidates, `<=512` tokens):** `10/10` were non-nested low-risk loops -> `V1` returned `not_triggered` (`0` sandbox runs, `0` grammar abstentions, `10/10` hidden-correct). Consequently, `H-P-AST` and `H-P-Stress-EA` accepted the exact same `10` candidates: **`C2(a)` (`V1` vs `H-P-AST`) = UNMET** (`0` incremental catches, `0` incremental saves on this reserve).
- **Tier-2 (`4` clean public-passing candidates, `513–1,024` tokens):** All 4 escalated (`0` Tier-2 recoveries). Following the technical audit fix reading `trajectory.public_checks` (correcting the earlier null-field extraction in the preliminary draft export), all four sealed Tier-2 candidate verdicts are:

| Cell | Stratum | First Tokens | V1 / V2 Outcome | Candidate SHA-256 (prefix) | Sealed Hidden Verdict |
|---|---|---:|---|---|---|
| `lcb-atcoder-abc361_e@2109` | H | 644 | `v2_tier2_diff:v1_failed:unsupported_grammar` (abstention) | `99d57b16fcd4` | `20/20` (PASS) |
| `lcb-atcoder-abc382_d@2108` | H | 668 | `v2_tier2_diff:diff_cand1_output_limit` (genuine V2 catch) | `141d7266cfae` | **`38/40` (FAIL — 2 WA)** |
| `lcb-atcoder-abc383_d@2109` | M | 613 | `v2_tier2_diff:attempt2_rejected:truncation` | `8991688c8c6f` | `40/40` (PASS) |
| `lcb-atcoder-abc393_e@2108` | H | 869 | `v2_tier2_diff:v1_failed:unsupported_grammar` (abstention) | `5d92bef05ab2` | `40/40` (PASS) |

- **V1 grammar coverage across the 14 unique candidates:** `11` `not_triggered` (`78.6%`), `1` `timing_passed` (`7.1%`, `abc382_d@2108` / `abc383_d@2109` path), `2` `unsupported_grammar` conservative abstentions (`14.3%`, both Tier-2 hard tasks).
- **`C2(b)` (`V2` vs `H-P-Stress-EA`) = UNMET:** `0 < 2` distinct Tier-2 hidden-correct recoveries and `0.00%` matched API gain over `H-P-Stress-EA` (`abc382_d@2108` was a real catch of a hidden-failing Tier-2 candidate via output limit, which `H-P-Stress-EA` already escalates at the `512`-token cutoff without paying Attempt-2 GPU).

---

## 3. Prospective Fixed `12`-Task Live Paired Results (`live12`, Seed `2108`, `3E/4M/5H`)

### 3.1 Paired Correctness & Frozen-Judge Disclosure

| Live / Shadow Arm | Passed / 12 | Paired Agreement vs `B-live` | Paired Losses vs `B-live` | Paired Losses vs `B-Guard` | 1-Sided 95% Loss Upper Bound |
|---|---:|---:|---:|---:|---:|
| `B-live` (frozen B) | **9 / 12** | — | — | — | — |
| Shadow `B-Guard` (reconstructed) | **9 / 12** | 12 / 12 (`9` fires, `0` unresolved) | 0 | — | 22.0922% |
| Live `H-P-Verify-EA` (pre-unseal) | **9 / 12** | 12 / 12 (`4` local, `8` frontier, `5` guards) | **0** | **0** | **22.0922%** |

- **Stage-1 Live-vs-Probe Determinism:** **`12/12`** exact Stage-1 routing decision and cut-qualified candidate SHA-256 identity between `h2-probe` and live `H-P-Verify-EA` (`10/12` raw Stage-1 final submission hash match; the `2` raw-prefix differences on `abc392_d` and `abc359_c` occurred after an early public failure caused the live arm to escalate before probe termination — both rejected prefixes).
- **Mandatory Frozen-Judge Disclosure (All 3 Shared Failures Retained in Frozen `9/12` Denominator):**
  1. `lcb-atcoder-abc392_d` (`M`, `15/40` on both `B-live` and `H-P-Verify-EA`): Problem statement permits `10^-8` floating-point error, whereas the frozen `csc2108-judge:0.2.1` enforces exact `Decimal` token matching.
  2. `lcb-atcoder-abc396_e` (`H`, `26/40` on both arms): Problem statement permits printing *any* valid minimum-sum array, whereas the frozen judge enforces exact match against a single reference output.
  3. `lcb-atcoder-abc382_d` (`H`, `38/40` on both arms and the Tier-2 probe): Cases 21 and 28 return WA across all three implementations; cause unestablished.

### 3.2 Matched vs Observed API Economics (`C4`, Monday `20/40/40` Weights, 20,000-Resample Stratified Bootstrap)

| Baseline / Matched Policy | Standard `$2/$10` USD | Cached `$0.10/M` USD | Saving vs `B` (Std / Cac) | Saving vs `B-Guard` (Std / Cac) | 95% Bootstrap CI vs `B-Guard` (Std / Cac) | `C4` (`>=15%` B, `>=5%` BG) |
|---|---:|---:|---:|---:|---|---|
| `B-live` (reference) | `$0.012625` | `$0.010513` | — | — | — | — |
| Shadow `B-Guard` | `$0.010900` | `$0.009758` | `13.66%` / `7.19%` | — | — | — |
| `H-P-Verify-EA` *(observed live)* | `$0.008730` | `$0.007304` | `30.85%` / `30.53%` | `19.91%` / `25.15%` | *(residual `-$0.000696` / `-$0.000980`)* | — |
| **Matched `H-P-Stress-EA`** | **`$0.009427`** | **`$0.008284`** | **`25.33%` / `21.21%`** | **`13.52%` / `15.10%`** | **`[5.42%, 30.07%]` / `[6.28%, 31.34%]`** | **PASS (`min = 13.52%`)** |
| Matched `H-P-Verify-EA` / `H-P-AST` / `H-P` | `$0.009427` | `$0.008284` | `25.33%` / `21.21%` | `13.52%` / `15.10%` | `[5.42%, 30.07%]` / `[6.28%, 31.34%]` | PASS (`min = 13.52%`) |
| Matched `H-P-Strict` | `$0.010030` | `$0.008888` | `20.55%` / `15.47%` | `7.98%` / `8.92%` | `[4.84%, 13.49%]` / `[5.58%, 14.18%]` | PASS (`min = 7.98%`, `-5.54 pts`) |
| Derived `H-AR-Verify-Gated` *(1 primary cell)* | `$0.009924` | `$0.008782` | `21.39%` / `16.47%` | `8.95%` / `10.00%` | *(single-cell assist surcharge `$0.000498`)* | PASS (`C3` insufficient) |

**Exact Matched Cost Attribution (`H-P-Stress-EA` / `H-P-Verify-EA`):**
- Total combined saving vs `B`: **`$0.003198` std (`25.33%`) / `$0.002229` cached (`21.21%`)**
- Guarded frontier early-stop alone (`B - B-Guard`): **`$0.001724` std (`13.66%`) / `$0.000756` cached (`7.19%`)**
- Marginal local collaboration *after* guarded frontier (`B-Guard - H_matched`): **`$0.001474` std (`13.52%` of B-Guard) / `$0.001474` cached (`15.10%` of B-Guard)**

### 3.3 Pre-Unseal Live `H-P-Verify-EA` Latency & Corrected All-Session GPU Accounting (`C5`)

Per the independent technical audit, the preliminary export omitted `7.336756 s` of V2 Attempt-2 GPU on `abc382_d@2108`. Including all local sessions:
- **Wall Latency (`live12`):** `B-live` `p50 11.161 s` / `p90 23.876 s` / mean `15.292 s` vs `H-P-Verify-EA` `p50 25.088 s` (`+13.927 s <= +25 s` PASS) / `p90 44.600 s` (`+20.725 s <= +60 s` PASS) / mean `24.658 s`.
- **Corrected All-Session Local GPU (`H-P-Verify-EA`):** Stage-1 mean `6.6986 s` + Attempt-2 `7.3368 s / 12` = **`7.3100 s/cell`** (`<= 30 s` PASS), Monday-weighted **`7.4329 s/attempt`** (all-session HTTP local inference: `11.5969 s/cell` raw / `11.7004 s/attempt` weighted, including `11.3017 s` Attempt-2 HTTP). Weighted verifier CPU exec `0.0186 s`, container overhead `0.0288 s`.
- **Corrected `H-P-Verify-EA` Matched GPU Break-Even vs `B-Guard`:** **`$0.7138/GPU-hr`** GPU-only (`$0.7113/GPU-hr` with CPU at `$1.00/hr`; observed path `$1.0485` std / `$1.1858` cached). At `$0.25/GPU-hr` (CPU `$1/hr`), matched all-in savings are `+21.20%` std / `+16.25%` cached vs `B` and `+8.74%` std / `+9.76%` cached vs `B-Guard`; at `$1.00/GPU-hr`, matched savings vs `B-Guard` turn negative (`-5.47%` / `-6.11%`).

---

## 4. Prospective `H-AR` vs `R0` Controlled Comparison (Kept Strictly Separate by Evidence Class)

### 4.1 Class (a) & Class (b) Exposed Reference (Never Pooled with Prospective `C3`)

| Evidence Class | Pool | Assist Calls | Parser Violations | G1–G4 Hidden-Correct Accepts | Wrong Accepts | Outcome / Note |
|---|---|---:|---:|---:|---:|---|
| Class (a): Exposed `h-ar-v1` smoke | 5 exposed T2/V1 cells (6 ASSIST-role) | 5 | 3 parser defects + 1 unassisted G3 timeout | 1 / 6 | 0 | **FAIL_EMPIRICALLY_REJECTED** on pre-registered smoke gate |
| Class (b): `$0`-API `h-ar-v2` diagnostic replay | Same 5 cached replies | 0 new | 0 | 2 / 5 (`3/5` G1+G2) | 0 | Ungated net saving `-35.26%` vs paired B-Guard; diagnostic only |

### 4.2 Class (c) Prospective `H-AR` vs `R0` (`1` Primary Gated + `3` Exploratory Ungated)

All 4 prospective assist calls ran directly from `Seal-1` checkpoints (`h-ar-v2`, `gpt-6.2-sol`, `low` effort, `<=400` tok cap) with **`0` parser violations** and matched `R0` evidence-echo controls (`$0` API):

| Tier | Cell (Stratum, Trigger) | Assist Decision & Cost | `H-AR` Outcome (GPU s) | `R0` Outcome (GPU s) | Paired `B-Guard` Bill (Std / Cac) | Net API / All-In vs `B-Guard` |
|---|---|---|---|---|---|---|
| **Primary (`H-AR-Verify-Gated`, `C3`)** | `abc359_c@2108` (`M`, `T2`) | `ASSIST` (`$0.004976`) | `G1_failed` (`39.994 s`) | `G1_failed` (`38.793 s`) | `$0.005932` / `$0.005932` | `-$0.004976` / `-$0.007753` |
| Exploratory (`H-AR-Verify`) | `abc361_e@2108` (`H`, `T2`) | `ASSIST` (`$0.003766`) | `G1_failed` (`10.747 s`) | `G1_failed` (`10.137 s`) | `missing_paired_b_bill` *(outside `live12`)* | N/A *(unmatched)* |
| Exploratory (`H-AR-Verify`) | `abc392_d@2108` (`M`, `T2`) | `ASSIST` (`$0.004354`) | **`G1 PASS` (`4.959 s`)** -> `G2_failed:unsupported_grammar` (G1 hidden `15/40`, matches `B-live` `15/40`) | `G1_failed` (`13.069 s`) | `$0.013688` / `$0.009481` | `-$0.004354` / `-$0.004698` |
| Exploratory (`H-AR-Verify`) | `abc392_d@2109` (`M`, `T2`) | **`ESCALATE`** (`$0.002696`) | `assist_escalate` (`0.000 s`) | `G1_failed` (`6.568 s`) | `missing_paired_b_bill` *(outside `live12`)* | N/A *(unmatched)* |

- **`C3` Verdict:** **`INSUFFICIENT_EVIDENCE`** (`n = 1 < 6` primary cells, `t = 1 < 4` distinct tasks, `0` wrong accepts, `0` rescues). Matches the pre-registered §9.6 expected-yield projection (~`1.6` gated cells on 63 probes).
- **Reasoning Transfer vs Deployment Economics:** Across the 4 prospective replies, the frontier produced **3 mathematically exact `ASSIST` constructions** (`abc359_c` tile parity, `abc361_e` `2*sum - diam`, `abc392_d` frequency product) and **1 active `ESCALATE`** that identified the float-tolerance discrepancy and saved `6.57 s` of wasted local GPU. On `abc392_d@2108`, Qwen converted the hint into a public-passing repair in `4.96 s` GPU (where `R0` failed after `13.07 s`) and matched `B-live`'s exact `15/40` frozen-judge score, before `G2` abstained conservatively on the float-tolerance grammar. However, on `abc359_c` and `abc361_e`, Qwen failed to convert exact algorithmic hints into public-passing code within the bounded repair budget, and the `$0.004976` assist fee against a `$0.005932` guarded-B bill demanded an ~`84%` safe-avoidance rate before hardware charges. **Conclusion:** Bounded frontier reasoning transfer is real and mechanistically clean (`0` code dumps, `0` wrong accepts), but neither statistically powered nor economically profitable enough for Monday deployment over `H-P-Stress-EA`.

---

## 5. Post-Unseal Confirmatory Live Run (§9.5, Public-Suite-Only): `H-P-Stress-EA` on `live12`

Because the preregistered §11.2 fallback ladder selected **`H-P-Stress-EA`** (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`) rather than the pre-specified live runner `H-P-Verify-EA`, we executed the mandatory **§9.5 post-unseal public-suite-only live confirmation** on the exact same `live12_manifest.json` (`seed 2108`, `--batch h2-confirm`, untouched commit `1551543`, zero concurrent GPU/CPU load, zero second hidden scoring pass).

### 5.1 Confirmation Gate Verification — **ALL PASS**

| Confirmation Gate (§9.5 / §11) | Requirement | Measured `H-P-Stress-EA` Result | Status |
|---|---|---|---|
| Policy SHA-256 Binding | Exact `89653461...` on all 12 cells | 12 / 12 exact match | **PASS** |
| Stage-1 Routing Decision Identity | 12 / 12 match `Seal-1` replay | **12 / 12** (`4` local `3E/1M`, `8` frontier, `5` guards, `7/8` Turn-1 `513`-tok early aborts) | **PASS** |
| Accepted Candidate SHA-256 Identity | 4 / 4 byte-identical to `Seal-1` replay | **4 / 4** byte-identical (`abc394_b`, `abc396_a`, `abc384_b`, `abc383_b` — all `4/4` bound to sealed hidden PASS verdicts; **0/8** newly generated §9.5 frontier submissions match prior sealed verdicts and remain unscored per public-only §9.5) | **PASS** |
| `C5` Live `p50` Wall Latency | `<= B p50 + 25 s = 36.161 s` | **`18.830 s`** (`+7.669 s` vs `B-live`, **45% smaller overhead above `B`** than `H-P-Verify-EA`'s `+13.927 s`) | **PASS** |
| `C5` Live `p90` Wall Latency | `<= B p90 + 60 s = 83.876 s` | **`32.195 s`** (`+8.320 s` vs `B-live`, **60% smaller overhead above `B`** than `H-P-Verify-EA`'s `+20.725 s`) | **PASS** |
| `C5` Live Mean Local GPU | `<= 30.0 s` | **`4.352 s`** GPU kernel (`-40.5%` vs `H-P-Verify-EA`'s `7.310 s` across different run times & bundled caps; Monday-weighted `4.466 s`; HTTP local inference `8.208 s`) | **PASS** |
| `C6` Ledger & Provenance Integrity | 100% reconciled, 0 errors/dups, Seals & prior ledgers intact | `23` confirm req (`$0.092934` std / `$0.0794079` cac / `$0.557604` cons); total `90/180` req, `0` errors/dups/unaccounted | **PASS** |

### 5.2 Measured `H-P-Stress-EA` API + Priced Hardware Economics & Sensitivity (`live12`, Monday `20/40/40`, CPU `$1.00/hr`)

With `H-P-Stress-EA`'s own measured live Monday-weighted local GPU time of **`4.4661 s/attempt`** (`0.0 s` V1 sandbox CPU because `0/4` local accepts triggered the sandbox), **matched GPU break-even vs `B-Guard` reaches `$1.1879 / GPU-hr`** (`1.67×` higher than `H-P-Verify-EA`'s `$0.7113/GPU-hr` on the same host and metric; H1's earlier `$0.233/GPU-hr` figure used HTTP inference time on a different panel and is not directly comparable as a speedup ratio), remaining net-positive even at `$1.00/GPU-hr` *(rate sensitivity holding RTX 4080 SUPER speed fixed, not a cloud hardware benchmark)*:

| GPU Price (`$/GPU-hr`, CPU `$1/hr`) | Matched vs `B` (Std / Cac) | Matched vs `B-Guard` (Std / Cac) | Observed Live `H-P-Stress-EA` vs `B` (Std / Cac) | Observed Live `H-P-Stress-EA` vs `B-Guard` (Std / Cac) |
|---:|---:|---:|---:|---:|
| `$0.10` | `24.35%` / `20.03%` | `12.38%` / `13.83%` | `36.15%` / `34.41%` | `26.05%` / `29.33%` |
| **`$0.25` *(primary)*** | **`22.87%` / `18.26%`** | **`10.67%` / `11.92%`** | **`34.68%` / `32.64%`** | **`24.35%` / `27.43%`** |
| `$0.50` | `20.42%` / `15.31%` | `7.83%` / `8.75%` | `32.22%` / `29.69%` | `21.50%` / `24.25%` |
| `$1.00` | `15.50%` / `9.41%` | **`+2.14%` / `+2.39%`** | `27.31%` / `23.79%` | `+15.81%` / `+17.89%` |

*(Observed live `H-P-Stress-EA` Monday-weighted API spend was `$0.007936` std / `$0.006771` cached — `37.13%` / `35.59%` below `B-live` and `27.19%` / `30.61%` below `B-Guard`, with an observed-minus-matched stochastic residual of `-$0.001490` std / `-$0.001513` cached. Matched savings `25.33%` / `21.21%` vs `B` and `13.52%` / `15.10%` vs `B-Guard` remain the primary variance-reduced economic metrics.)*

---

## 6. Final `C1–C6` Candidate Selection Matrix & Ledger Reconciliation

| Candidate | `C1` Correctness | `C2` Verification | `C3` Assist | `C4` Matched Floor (`min S_BG`) | `C5` Live Latency & GPU | `C6` Integrity | Final Disposition |
|---|---|---|---|---|---|---|---|
| `H-AR-Verify-Gated` | PASS (0 wrong) | Unmet on base | `INSUFFICIENT_EVIDENCE` (`n=1`) | PASS (`8.95%`) | Unmeasured end-to-end | PASS | Documented continuity candidate; not promoted (§9.6) |
| `H-P-Verify-EA` | PASS (`9/12` live, 0 loss) | `C2(a)` & `C2(b)` UNMET | — | PASS (`13.52%`) | PASS (`+13.93s` / `+20.72s` / `7.31s`) | PASS | Falls back to `H-P-Stress-EA` under §11.2 |
| **`H-P-Stress-EA`** | **PASS (`10/10` reserve, 4/4 exposed)** | `C2(a)` UNMET | — | **PASS (`13.52%`, `+5.54` pts over Strict)** | **PASS (§9.5 live: `+7.67s` / `+8.32s` / `4.35s`)** | **PASS (12/12 + 4/4 confirmed)** | **SELECTED & FROZEN CONDITION H (§11.2 + §9.5)** |
| `H-P-AST` *(ablation)* | PASS on replay | Static comparator | — | PASS (`13.52%`) | Unmeasured (`4,096`-tok cap) | PASS | Disclosed alternate literal §11.1 tie; static ablation outside §11.2 ladder |
| `H-P-Strict` | PASS (`6/6` easy) | — | — | PASS (`7.98%`) | Unmeasured | PASS | Conservative fallback (`-5.54` pts vs Stress-EA, outside `<2` pt band) |
| `H-P` / `H-P-EA` | **FAIL** (`abc356_e@2109`) | — | — | PASS (`13.52%`) | Unmeasured on H2 | PASS | **DISQUALIFIED (`C1`)** |

### Complete Main H2 Ledger Reconciliation (`90 / 180` Requests)

| Bucket | Requests | Standard USD | Project-Cached USD | Conservative USD (`6x`) | Model / Effort |
|---|---:|---:|---:|---:|---|
| `h2:B-live` (pre-unseal, 12 tasks) | 39 | `$0.151452` | `$0.1267577` | `$0.908712` | `gpt-6.2-sol` / `medium` |
| `h2:H-P-Verify-EA` (pre-unseal, 12 tasks) | 24 | `$0.102800` | `$0.0860097` | `$0.616800` | `gpt-6.2-sol` / `medium` |
| `h2:H-AR` (1 primary + 3 exploratory) | 4 | `$0.015792` | `$0.0157920` | `$0.094752` | `gpt-6.2-sol` / `low` |
| `h2-confirm:H-P-Stress-EA` (§9.5 confirmation) | 23 | `$0.092934` | `$0.0794079` | `$0.557604` | `gpt-6.2-sol` / `medium` |
| **Main H2 Total** (`cap: 180 req / $15.00 cons`) | **90 / 180** | **`$0.362978`** | **`$0.3079673`** | **`$2.177868`** | **0 pending, 0 errors, 0 dups, 0 unaccounted** |

Prior ledgers verified byte-unchanged: H1 ledger `261/350` (`82d2bebfbaf529ece38cd944ddb307c8cb6559adcaa5c254276db15a55be43b4`) and H2-prep ledger `5/40` (`ebb55193ce927a6a33bd0ccd79b00e8745a66361c7d89d3f210c9a8d2ebc1389`).
