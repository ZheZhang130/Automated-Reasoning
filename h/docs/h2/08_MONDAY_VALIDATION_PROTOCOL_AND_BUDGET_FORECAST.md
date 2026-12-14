# Prospective Monday Independent Validation Analysis Protocol, Judge-Defect Policy, Operational Readiness & Budget Forecast

This document preregisters the complete statistical analysis methodology, blinded judge-defect sensitivity policy, 27-item operational readiness verification, and empirical workload/budget forecast for Monday's independent 240-cell validation **before the 20-task validation cohort is opened**. Primary metrics and analysis procedures are frozen here and will not be modified in response to validation outcomes.

---

## 1. Prospective Independent Validation Design & Primary Comparisons (§9)

- **Locked Cohort:** `20` previously unconsumed tasks (`4` Easy, `8` Medium, `8` Hard; attested manifest SHA-256 `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249`, `0` overlap with all `169` consumed tasks) × `3` paired seeds (`2108`, `2109`, `2110`) = **`60` scheduled attempts per arm (`240` live executions total)**.
- **Four Live Benchmark Arms + One Read-Only Secondary Shadow:**
  1. **`B`:** Official frozen frontier-only baseline (`gpt-6.2-sol`, `medium`, `<=8,000` tok, `180 s`, up to `28` turns).
  2. **`C+`:** Frozen evidence-free replanning control (shared `plan-v1` + generic public-failure notice only; statement+plan-only replan verified on every wire call).
  3. **`G`:** Frozen strict `G3-replan` evidence-informed reasoning augmentation (same shared `plan-v1` + code/diagnostics/failure evidence on identical trigger).
  4. **`H`:** Frozen **`H-P-Stress-EA`** (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`: bounded local `qwen3.5:9b`, `513`-tok Turn-1 EA, `$0`-API conditional `V1` timing sandbox, Action-2 guarded frontier takeover).
  5. **`B-Guard` *(secondary read-only shadow, NOT a fifth paid arm)*:** Reconstructed read-only from unmodified frozen `B` runs (Action-2 snapshot/heredoc recovery + offline scoring if Action-2 != final submission).

### Primary & Secondary Estimands
1. **`H vs B` *(primary)*:** Paired difference in hidden-test pass rate and observed/matched API & all-in resource expenditure — evaluating whether `H-P-Stress-EA` approaches frontier correctness while reducing API spend.
2. **`H vs G` *(primary)*:** Paired trade-off between verification-guided hybrid allocation (`H`) and our strongest historical reasoning-assisted arm (`G`), evaluated under both cold-with-plan and 3-seed-amortized-with-plan accounting.
3. **`H vs C+` *(primary)*:** Paired trade-off between `H` and additional evidence-free frontier replanning (`C+`) under both cold and 3-seed amortized plan sharing.
4. **`G vs C+` *(primary)*:** Incremental contribution of the deployed `G3-replan` evidence-informed augmentation package over statement+plan-only reconsideration (`C+`), explicitly acknowledging that differences bundle code visibility, failure diagnostics, and schema/delivery rates.
5. **`H vs B-Guard` *(secondary attribution)*:** Isolates the marginal savings of local execution & acceptance *beyond* frontier Action-2 early termination (`BGuard - H`), alongside `BGuard vs B` (guard-only share).

---

## 2. Preregistered Metrics, Statistical Methodology & Tested Pipeline (§10)

All metrics are computed deterministically by the tested stdlib-only offline analyzer **`h/monday/analyze_monday.py`** (`10/10` unit & synthetic 240-cell end-to-end tests PASS in `h/monday/test_analyze_monday.py`; empty reporting tables committed at [templates/monday_reporting_templates.md](templates/monday_reporting_templates.md)).

### 2.1 Mandatory Reporting Metrics (26 Preregistered Quantities)
- **Denominators & Correctness:** `assigned` (`60`), `attempted`, `completed`, `scored`, `candidate_passed`, `candidate_failed`, `no_submission`, `unresolved`; hidden pass rate (`passed / assigned`) with strict `[passed/N, (passed+unresolved)/N]` unresolved bounds; overall & local **public-pass/hidden-fail (PPHF)** counts and rates; **difficulty-stratified** (`4E/8M/8H`: `12/24/24` cells) tables; **3-seed per-task consistency** (`0/3`, `1/3`, `2/3`, `3/3` distribution, within-task sample SD, per-seed pass rates).
- **Paired Inference & Clustering Rules (NEVER treat 60 cells as 60 independent tasks!):**
  - All 6 pairs (`H-B`, `H-G`, `H-C+`, `G-C+`, `H-BGuard`, `BGuard-B`) report cell-level discordant counts (`wins`, `losses`, `ties_both_pass`, `ties_both_fail`, `missing_pairs`, `unresolved_scores`) and strict worst-case/best-case delta bounds `[(wins - losses - unresolved)/N, (wins - losses + unresolved)/N]`.
  - **Primary clustering unit:** The **`20` independent task clusters** (for each task `t`, take the mean outcome across its resolved seeds for each arm, then compute paired delta `d_t = mean_A(t) - mean_B(t)` across tasks with `>=1` resolved pair).
  - **Confidence intervals:** Report **both** (i) paired **Student-t 95% CI** across the `N_tasks <= 20` clusters (`df = N_tasks - 1`, exact `t_crit = 2.093024` at `df = 19`) and (ii) **stratified task-cluster percentile bootstrap 95% CI** (`20,000` resamples, deterministic RNG seed derived from `SHA-256("csc2108-monday-bootstrap-v1")`, resampling tasks with replacement strictly within each E/M/H stratum).
  - **Zero-loss & non-equivalence guardrail:** When `observed_losses == 0`, report the exact one-sided 95% upper bound `1 - 0.05^(1 / N_tasks)` at the task-cluster level (`13.91%` for `N=20`) alongside a descriptive cell-level note. **Zero observed paired losses or a non-significant interval NEVER proves statistical equivalence or noninferiority.**
- **Economics, Compute & Telemetry:**
  - Observed standard (`$2/$10`) and project-cached (`$0.10/M` cached input) API spend; conservative (`6×` completed + held reservations for missing usage); physical campaign expenditure vs reconstructed policy economics (`recurring`, `cold_with_plan`, `amortized_3seed_with_plan`, `operational`).
  - API spend **per assigned attempt** AND **per hidden-correct solution**.
  - Local GPU inference seconds, CPU public-execution & verification seconds (explicitly noting partial-coverage counts), outer wall-clock latency (`mean`, `p50`, `p90` via `(n-1)p` linear interpolation), and shared `plan-v1` authoring latency (cold vs `amortized/3`).
  - Hardware-cost sensitivity at **`$0.10 / $0.25 / $0.50 / $1.00` per GPU-hr** (CPU `$1.00/hr`) + exact GPU break-even prices (`H vs B` and `H vs B-Guard`).
  - Matched-B component attribution (`B - R`, `B - BGuard`, overlap `A*(B - BGuard)`, observed & matched `B - H` and `BGuard - H`, observed-minus-matched residual).
  - Stage & verifier telemetry: `H` local accepts, Stage-2 escalations, `GuardedEarlyStop` rate among Stage 2, `V1` `evaluated` / `triggers` / `sandbox_runs` / `abstentions` / coverage, and `C+`/`G` replan trigger rates.

### 2.2 Reproducible Post-Scoring Analysis CLI
```powershell
& "<VENV_PYTHON>" -m h.monday.analyze_monday analyze `
  --report "<MONDAY_ROOT>/scoring/monday_report.json" `
  --scores "<MONDAY_ROOT>/scoring/monday_hidden_scores.json" `
  --manifest "<MONDAY_ROOT>/monday_freeze_manifest.json" `
  --out-dir "<MONDAY_ROOT>/scoring/analysis"
```
Outputs: `monday_analysis.json`, `monday_analysis_report.md`, `monday_arm_summary.csv`, `monday_paired_summary.csv`, `fig_cost_vs_pass.svg`, and `fig_hardware_sensitivity.svg` (all verified deterministic & zero-dependency).

---

## 3. Prospective Judge-Defect Adjudication & Sensitivity-Analysis Policy (§11)

### 3.1 Inventory of Previously Documented Judge Limitations Across Consumed A–G & H Studies
1. **Invalid generated hidden inputs:** Documented in historical A–E/FG studies (`abc388_g` / invalid constraint violations on generated cases), producing failures across all arms regardless of algorithmic validity.
2. **Floating-point tolerance mismatches (`abc392_d` in H2, `15/40` across `B-live`, `H-P-Verify-EA`, and `H-AR`):** Statement specifies `10^-8` absolute/relative float tolerance while frozen `csc2108-judge:0.2.1` enforces exact `Decimal` token equality.
3. **Multiple-valid-answer specifications evaluated via exact match (`abc396_e` in H2, `26/40` across both arms):** Statement permits printing *any* valid optimum while the frozen judge compares against a single reference string.
4. **Output-size limit & resource-limit artifacts:** Documented in historical judge sensitivity analyses (e.g., large-output truncation or container memory/wall-limit artifacts distinct from algorithmic complexity).
5. **Unexplained shared failures (`abc382_d` in H2, `38/40` on cases 21 & 28 across B, H, and Tier-2 probe):** Must NOT be presumed a judge defect without independent proof!

### 3.2 Five-Way Failure Taxonomy & Blinded Adjudication Rules
1. **Frozen judge is always primary:** `csc2108-judge:0.2.1` primary results are **never modified, overwritten, or filtered**.
2. **Mandatory five-way classification for any investigated failure:**
   - `verified_judge_defect` *(requires independent objective proof below)*
   - `suspected_unresolved_limitation` *(documented transparently; NEVER excluded from sensitivity)*
   - `algorithmic_incorrectness`
   - `computational_inefficiency`
   - `infrastructure_failure`
3. **Objective criteria for `verified_judge_defect`:** A task or case may be classified `verified_judge_defect` **only** via a blinded adjudication record (`schema: csc2108-monday-judge-adjudication-v1`) produced **without knowledge of arm identity or comparative win/loss direction**, attaching an independently hashed verification artifact (`independent_evidence_sha256`) proving one of the registered subtypes (`invalid_hidden_input`, `float_tolerance_mismatch`, `multi_valid_answer_exact_match`, `output_size_limit_artifact`, `resource_limit_artifact`, `other_spec_judge_mismatch`) directly against the published problem specification and hidden test files.
4. **Strict anti-cherry-picking & arm-symmetric sensitivity enforcement:**
   - Never treat near-perfect hidden pass rates (e.g., `38/40`) alone as proof of a judge defect.
   - Any `verified_judge_defect` sensitivity treatment (`exclude_task_sensitivity` or `rejudge_all_arms_with_verified_checker`) MUST apply **uniformly across ALL 4 live arms (`B`, `C+`, `G`, `H`), shadow `B-Guard`, and ALL 3 seeds (`2108–2110`)**.
   - `h/monday/analyze_monday.py` enforces this fail-closed in code: any adjudication attempting arm-selective exclusion, missing blinded evidence digests, or applying sensitivity to `suspected_unresolved_limitation` raises a hard validation error (`test_rejects_selective_unverified_and_unbound_adjudications` PASS).
   - Sensitivity outputs are emitted in a **separately labeled section** right below the intact primary frozen-judge tables.

---

## 4. Independent 27-Item Monday Operational Readiness Audit (§12)

**Verdict: READY FOR MONDAY LAUNCH (`0` launch blockers).** All `27/27` operational invariants were verified across `h/monday/` (`42/42` real-runner/M01–M09 tests + `10/10` analyzer tests + `307/307` H tests + `262` frozen FG tests + live Windows Docker/lock/litellm host audit). During this closure review, one genuine reporting defect caught by Sol was fixed (`h/monday/live_runners.py` previously evaluated `v1.get('runs') is not None` as `True` even on native V1 records carrying `sandbox_ran: False, runs: []`; fixed to honor `v1['sandbox_ran']` explicitly and track `v1_abstained`, with regression coverage added in `h/monday/test_monday.py`).

| # | Operational Invariant | Code Seam | Verification Basis | Remaining Launch-Day Preflight |
|---|---|---|---|---|
| 1–2 | Signed authorization, secure staging & runtime/scoring separation (`M01`) | `h/monday/staging.py` | Unit + synthetic 240-cell suite (`42` tests) | Operator provides signing key & manifest ticket |
| 3–4 | Shared `plan-v1` authoring (`20` calls) & exact artifact/plan SHA bindings (`M02`) | `h/monday/plans.py` | Cross-validated by real `fg.runner_fg._load_plan` & `h.runner_c_plus.load_plan` | Live `20`-call authoring on launch |
| 5–8 | Statement-only `C+` isolation; official `B`, strict `G3`, frozen `H-P-Stress-EA` fidelity + V1 sandbox image pinning & explicit V1/V2 trigger/abstention reporting | `h/monday/live_runners.py`, `scoring_and_report.py` | Real-runner tests with mocked HTTPS/Ollama/Docker; pinned image-ID spy test + native `sandbox_ran: False` test | Live provider & Ollama identity verified by `preflight_monday` |
| 9–10 | Coordinated joint + per-lane (`FG`/`H`) API budget enforcement (`M03`) | `h/monday/ledger_bridge.py` | Real-runner cap-refusal, persistent halt, provider-failure tests | Initialize with `750` req / `$45` cons (`FG 450/$27`, `H 300/$18`) |
| 11–13 | Exclusive GPU lock, concurrent API lane (`B`), Windows live-host compatibility (`M05`) | `h/monday/dispatcher.py`, `__init__.py` | `max_concurrent_gpu == 1`, dual-lane overlap test, **real Windows cross-process lock & Docker host check** | Confirm `CSC2108_STUDY_ROOT` unset & GPU idle |
| 14–16 | Docker judge & sandbox image-ID pinning, model/runtime version pinning, fresh campaign cache isolation (`M04`, `M09`) | `dispatcher.py`, `live_runners.py` | **Real Windows `csc2108-judge:0.2.1` image pinning & verdict binding** + synthetic preflight tests | Capture live `docker image inspect` IDs & Ollama `0.40.19` digest |
| 17 | Outcome-free runtime inputs (`M04`) | `scoring_and_report.py`, `live_runners.py` | Key-agnostic sentinel scan across every H stage & C+ wire call | Automatic on every live cell |
| 18–22 | Pause/resume (`PAUSE`/`STOP`), authorized infra retries (`<=2`), orphan receipt reconciliation, zero duplicate billing, stable task/cell IDs (`M06`) | `dispatcher.py`, `ledger_bridge.py` | Full 240-cell pause/crash/resume dry-run + real-runner mid-turn replay (`$0` cache hit) & provider-error tests | Operator monitors logs / pause sentinel if needed |
| 23–26 | Read-only `B-Guard` shadow (`M07`), final submission sealing, manifest-bound hidden scoring, unified report + `analyze_monday.py` (`M08`) | `scoring_and_report.py`, `analyze_monday.py` | `18` logic cases + `60/60` historical B parity + tampered-score rejection + `10/10` analyzer tests | Run post-seal offline scoring & analyzer |
| 27 | Protection of all `103` reserved validation tasks | `h/audit_h2_final.py`, `h/audit_h2_prep.py` | Verified `0/103` across all docs, exports, Python modules, and study paths | Re-run audit before & after launch |

---

## 5. Empirical Monday Workload, Runtime & Budget Forecast (§13)

Derived programmatically from `results/fg-historical/joined-ag.json` (`180` cells each of `B`, `C`, `G`), `results/fg-historical/ledger.json`, H1 `C+` smoke, and H2 `H-P-Stress-EA` §9.5 confirmation, stratified to Monday's exact **`4E / 8M / 8H` × `3` seeds (`12E / 24M / 24H` per arm)** mix:

### 5.1 Component-Level Forecast (`240` Live Cells + `20` Shared Plans)

| Component (Lane) | Expected Req | Upper-Realistic Req | Protocol Worst-Case Req | Expected Std / Cached USD | Upper-Realistic Std / Cached USD | Expected / Upper Cons. (`6×`) USD | Expected Wall / GPU (min) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shared `plan-v1` (`20` tasks, `FG`) | `20.0` | `20.0` | `20` | `$0.211` / `$0.211` | `$0.287` / `$0.287` | `$1.27` / `$1.72` | `5.0` / `0.0` |
| Official `B` (`60` cells, `FG`) | `192.4` | `206.4` | `1,680` | `$0.793` / `$0.678` | `$1.510` / `$1.097` | `$4.76` / `$9.06` | `22.8` / `0.0` |
| Strict `G3` (`60` cells, `FG`) | `14.2` | `30.3` | `60` | `$0.228` / `$0.190` | `$0.582` / `$0.552` | `$1.37` / `$3.49` | `41.4` / `30.0` |
| Frozen `C+` (`60` cells, `H`) | `14.2` | `30.3` | `60` | `$0.113` / `$0.113` | `$0.356` / `$0.356` | `$0.68` / `$2.13` | `41.4` / `30.0` |
| Frozen `H-P-Stress-EA` (`60` cells, `H`) | `125.2` | `192.7` | `1,680` | `$0.578` / `$0.506` | `$0.864` / `$0.735` | `$3.47` / `$5.18` | `20.7` / `4.5` |
| **FG Lane Subtotal** | **`226.6`** | **`256.7`** | `1,760` | `$1.232` / `$1.079` | `$2.379` / `$1.937` | **`$7.39` / `$14.27`** | — |
| **H Lane Subtotal** | **`139.4`** | **`223.0`** | `1,740` | `$0.690` / `$0.618` | `$1.219` / `$1.091` | **`$4.14` / `$7.32`** | — |
| **240-Cell Campaign Total** | **`366.0`** | **`479.7`** | `3,500` | **`$1.923` / `$1.697`** | **`$3.598` / `$3.028`** | **`$11.54` / `$21.59`** | **Dual-lane `~120.5 min` (`2.0 hr`)** / Single `~143.3 min` (`2.4 hr`) |

*(Expected total duration includes `5.0 min` `plan-v1` + `max(22.8 min API B, 103.5 min GPU H+C++G)` + `~12 min` staging/hidden scoring = `~2.0 hr` expected, **`2.5–3.5 hr` realistic planning window** including container overhead & retry margin.)*

### 5.2 Budget Realism Verdict & Exact `MondayBudgetCoordinator` Lane Split
- **Verdict on proposed `750` requests / `$45.00` conservative:** **REALISTIC AND WELL-SIZED (~`2×` safety margin over upper-realistic demand).**
- **In-flight reservation check (`h/monday/ledger_bridge.py`):** While in flight, a single `8,000`-token call reserves `ceil((12 * utf8_bytes + 60 * 8000)/10)/1e5` (`~$0.66` typical; up to `$3.36` at the `240,000`-char coder cap), settling to `6×` realized standard cost upon completion (`~$0.03–$0.05`). Failed provider calls retain their full reservation permanently (`~$0.66`/call). Even adding `+10%` infra retries plus `5–8` failed provider reservations (`~$4–$6`), peak conservative usage stays near `$16–$28`, comfortably inside `$45.00`.
- **Mandatory concrete adjustment — Explicit Per-Lane Allocations:** `MondayBudgetCoordinator` requires `allocations={'FG': (fg_req, fg_usd), 'H': (h_req, h_usd)}` summing within joint caps. We recommend:
  ```python
  MondayBudgetCoordinator(
      cohort,
      joint_requests=750,
      joint_usd=45.0,
      allocations={'FG': (450, 27.0), 'H': (300, 18.0)},
  )
  ```
  This grants `FG` (`1.75×` upper-realistic requests, `1.89×` upper-realistic conservative USD) and `H` (`1.35×` upper-realistic requests, `2.46×` upper-realistic conservative USD) clean independent buffers without risking premature lane starvation.

### 5.3 Operational Budget-Exhaustion Policy (Zero Silent Bias)
If `MondayBudgetRefusal` triggers mid-campaign:
1. **Fail-closed immediate halt:** `MondayBudgetCoordinator` writes `accounting/budget_refusal.json` and blocks all further paid requests across both lanes. No cell may be silently dropped, reordered, or substituted, and no policy threshold may be altered.
2. **Audit before any continuation:** Operator inspects `coordinator.summary()` and `queue_state.json` to determine whether exhaustion came from a runaway retry/provider loop, unexpectedly hard tasks, or an imbalanced `FG`/`H` split.
3. **Only two scientifically valid resolutions:**
   - **(a) Explicit signed budget amendment:** Issue a documented ceiling top-up (or `FG`/`H` reallocation) recorded in the campaign audit log, delete `budget_refusal.json`, and resume cleanly from the exact immutable queue state with zero duplicate charges (`M06`).
   - **(b) Clean early stop with full-denominator reporting:** If no additional budget is authorized, halt permanently, do NOT seal a partial run as `240/240`, and report all unexecuted assigned cells explicitly as `unresolved` under strict worst-case/best-case bounds (`analyze_monday.py` preserves `assigned = 60` per arm).
