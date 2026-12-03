# FG2: Feedback-Driven Plan Augmentation — Final Results (2026-12-02)

**Status:** Exploratory development cohorts (`g2a`, `f2s1`, `f2bp`, `f2af`, `f2afl`) plus a fresh, outcome-blind 10-task × 3-seed pilot (`pc`, `pg`, `pc2`, `pf`), all evaluated on live host Ollama **0.40.19** (`qwen3.5:9b` digest `56671c2a…3c90`, `frozen-v6`, `gpt-6.2-sol` via the `fg2` paid-API ledger). Counts are small (dev `n = 8` C-fails / `n = 8` PPHF; pilot `n = 5` C-fails / `0` PPHF) with single frontier draws per run: **no statistical significance claims and no population pass@1 claims are made.**

**Integrity summary:** Across the 10 FG2 batches (`det3`, `pc`, `g2a`, `f2s1`, `f2bp`, `f2af`, `f2afl`, `pg`, `pc2`, `pf`), **318** FG2 runs completed and were evaluated (423 total analysed runs when pooled with 105 matched overnight FG1 reference runs in `r-full.md`). All **328** pairing/reproduction-checked runs across FG2 (236) and overnight FG1 (92) passed prefix-equality, trigger-hash, and non-triggered exact-C reproduction invariants (**0 flags**). Ledger `api-ledger-fg2.json` closed at **209/250** completed requests (`$2.6110` standard USD / `$15.6657` conservative against the `$25.00` cap, 0 unsuccessful, 0 pending, all `gpt-6.2-sol`).

---

## Headline (One Page)

**G2 (diagnosis-driven mid-run augmentation) generalized cleanly on the fresh pilot, while upfront stronger planning (C2) failed safety.**

* **Fresh pilot (`pg`, 10 outcome-blind tasks × 3 seeds = 30 states; live C 25/30, 5 C-fails, 10 C self-recoveries, 0 PPHF; arms frozen in A5 before any pilot intervention):**
  * **`G2-replan` rescued 5/5 C-failing states with 0/10 regressions** (30/30 full-pilot pass rate) and beat **`G2-refresh`** (2/5 rescues, 0/10 regressions; 27/30) and **`G2-sham`** (2/5 rescues, **3/10 regressions**; 24/30). This satisfies A5's pre-stated pilot criteria (`≥2/5` rescues, `≤1/10` regressions, `> G2-sham`, `> G2-refresh`), though at `n = 5` failures and as a v1 *package* comparison (`G2_DESIGN.md §2.5`).
  * **`G2-replan` emitted the first non-RETAIN decisions observed** (`RETAIN: 12, REPLACE: 2, REVISE: 1`): all three occurred on `abc383_d`, where `plan-v1` genuinely contained a mathematical error (using $\lfloor N^{1/4} \rfloor$ instead of $\lfloor N^{1/2} \rfloor$ as the prime-pair bound for $p^2 q^2 \le N$).
  * **Upfront `C2-direct` (`pc2`, 30 runs) failed A5's safety screen (`≤1/25` regressions):** it rescued 3/5 C-fails but caused **8/25 regressions** on C-passing states (including 3 `missing_submission` runs at `act = 0` from repeated 4,096-token derivation cutoffs), dropping net pilot passes from **25/30 → 20/30**.
* **In-sample dev (`g2a`, 8 C-fail + 3 C-pass safety):** `G2-replan` **5/8 rescues, 0/3 regressions**; `G2-refresh` **5/8, 1/3**; `G2-sham` **0/8, 1/3**; `C2-direct` **2/8, 0/3**; `C2-refined` **3/8, 1/3**. Across dev + pilot combined, `G2-replan` recorded **10/13 rescues and 0/13 regressions**.

**F2 (specification-driven augmentation) solved overnight F's local conversion bottleneck on dev, but exposed a sharp selection-vs-evidence split and a lean-spec precision problem on the pilot.**

* **Dev conversion (`f2s1`, 8 property-firing PPHF across 4 unique tasks + 5 safety, reused overnight `D2_BUNDLE_V1` banks):** Adding one frontier augmentation call lifted live rescue rate from overnight `F-property`'s **1/8** to **6/8 (`F2-replan`)**, **7/8 (`F2-example`)**, **6/8 (`F2-blind`, gate-fail trigger)**, and **7/9 (`F2-oracle-replan`)**, against **0/8 (`F2-sham`)**, with **0 regressions** and **0/5 safety false alarms**.
* **Selection vs. evidence content (`H-F2` refuted on dev):** `F2-blind` (6/8) saw *zero* check evidence—only `(statement, plan-v1, candidate code)`—yet diagnosed the exact same defects and line numbers on **8/8** triggered states as `F2-replan` (6/8) and `F2-example` (7/8). On these tasks (all with sound `plan-v1`s), the spec gate's measured value was **high-precision trigger selection** and a local reproduction input, not diagnostic information unavailable from static code reading.
* **Deployable blind audit (`F2-blind-pass`, auditing every first public pass without a spec gate):** Rescued **4/8** dev PPHF (`f2bp`) with **1/5** dev regressions (`abc387_f@2110` 13/40), and on the pilot (`pf`, 25 audits requested, **22/25 delivered**) caused **2/25 regressions** (`abc380_f@2109` 20/40, `arc186_a@2109` 6/40) from unnecessary refactors on already-passing programs. Notably, the **3 undelivered** pilot audits occurred because the frontier wrote `NONE` for defect class, which the schema validator rejected.
* **Pilot F2 (`pf`, lean lazy `F2-spec-prop-v1`, effort low):** Pilot `pc` had **0/30 PPHF states**, so F2 had zero rescue reach. Lean authoring cut bank cost by **54.1%** (`$0.01388`/call vs `$0.03023` for `D2_BUNDLE_V1`), **but** suffered **2/21 AST compilation errors** (`Unsafe attribute: __getitem__` across `f2afl` + `pf`) and **5/25 state-level false alarms** (`2/10` pilot tasks: `abc383_d` ×3, `abc385_e` ×2) due to mathematically buggy `POST-3` assertions. Crucially, frontier augmentation **caught all 5/5 spec bugs** (emitting `REVISE / SPEC_MISREAD` because no `SPEC_BUG`/`NONE` class exists) and produced **0/25 regressions**.

**Matched F-vs-G at public failure (`f2af` vs `f2afl` vs `g2a`):** Adding lean spec checks at G's public-failure trigger (`f2afl` `F2-at-fail`: 5/8 rescues, 0/3 reg; 4/7 where gate ran) did **not** beat public-failure-only augmentation (`f2af` `F2-at-fail-public`: 6/8, 0/3 reg; `g2a` `G2-replan`: 4/6 on the 9 overlapping states, matching `f2af` 4/6 and `f2afl` 4/6).

**Economics:** On the full 30-attempt pilot, `G2-replan` cost **`$0.0166`/attempt cold** and **`$0.0101`/attempt 3-seed amortized** (30/30 passes); lean lazy `F2-replan` cost **`$0.0227`/attempt cold** and **`$0.0098`/attempt amortized** (25/30 passes). Neither cold cost beats historical unmatched official B (`$0.0103`/attempt cold and amortized, 12.0 s median); 3-seed amortized costs sit near B's API spend while keeping execution on local 9B hardware at ~5×–7× longer wall time.

**Recommendation:** Advance **finalized `G2-replan`** (with anti-anchoring, `NONE/KEEP` decision exit, and `G2-defer-replan` vs strict testing) as the primary formal-benchmark augmentation arm; **drop `C2-direct`** as a standalone replacement for `C` (unsafe); retain **F2** only if spec verification is upgraded back to zero-FA reliability (medium-effort/validated specs + local re-verification) or replaced by a `NO_DEFECT`-capable post-pass audit.

---

## 1. What Changed Since Overnight (`fg/docs/03_RESULTS.md`)

| Question / Overnight Tentative Reading (`03_RESULTS.md`) | FG2 Result | Direction of Update |
|---|---|---|
| **F-property conversion (1/8):** Overnight recommended dropping `F-property` as a primary arm because local 9B rarely converted raw witnesses. | **`F2-replan` lifted conversion to 6/8** (`F2-example` 7/8, `F2-oracle-replan` 7/9, `F2-sham` 0/8) on the exact same 8 property firings with 0/5 safety regressions. | **Reversed on conversion**, but **qualified**: `F2-blind` tied at 6/8, showing the gate's value here was selection, not unique diagnostic prose. |
| **Upfront recipe concreteness (`C-R0` 4/8):** Overnight suggested most of G's effect might come from an upfront concrete recipe (`C2`). | **`C2-direct` (2/8 dev; 3/5 rescues, 8/25 regressions on pilot)** and **`C2-refined` (3/8 dev, 1/3 reg)** lagged mid-run `G2-replan` (5/8 dev, 5/5 pilot, 0/13 total regressions). | **Refuted:** Upfront concrete rewriting is materially less safe and less effective than mid-run failure-triggered augmentation. |
| **G2 grounding vs blind refresh:** Overnight tied `G-replan` (5/8) and `G-refresh` (5/8) on dev (`n = 8`). | Dev `g2a` again tied on rescues (`5/8` vs `5/8`, but `0/3` vs `1/3` reg); fresh pilot `pg` separated them (**`5/5` vs `2/5`**, both `0/10` reg). | **Strengthened (package level):** Mid-run execution-grounded package outperformed blind refresh on fresh tasks (`n = 5` fails). |
| **19/19 `RETAIN` collapse:** Overnight never observed `REVISE` or `REPLACE`. | Dev `G2-replan` still emitted 11/11 `RETAIN` (all dev `plan-v1`s were sound), **but** pilot `G2-replan` emitted **`REPLACE` ×2 and `REVISE` ×1** on `abc383_d` (where `plan-v1` had a real math bug). | **Partially resolved:** Non-RETAIN decisions activate when `plan-v1` is actually wrong, though schema lacks a `NONE`/`SPEC_BUG` class. |
| **F spec economics ($0.0302/bank upfront):** Overnight `D2_BUNDLE_V1` was costlier than B even amortized. | Lean lazy `F2-spec-prop-v1` (effort low) cut authoring cost **54.1%** to **`$0.01388`/call** (`n = 21`), bringing 3-seed amortized pilot cost to `$0.0098`/att (`≤ B`'s `$0.0103`), **but** cold cost stayed `$0.0227`/att and false alarms rose from `0/32` offline → **2/10 tasks (5/25 states)** on pilot. | **Trade-off exposed:** Lowering spec effort solved amortized cost at the expense of spec reliability (AST errors + buggy `POST-3`). |
| **No out-of-sample pilot:** Overnight had selected dev states only. | FG2 executed a **10-task × 3-seed outcome-blind pilot** (A2), frozen before intervention (A5). | **Added out-of-sample evidence** for G2, C2, and F2 safety/cost (pilot had 0 PPHF, so out-of-sample F2 rescue remains untested). |

---

## 2. Protocol Summary, Amendments (A1–A6), Incidents & Disclosures

### 2.1 Frozen Runtime, Pairing & Isolation

* **Local stack:** Project Ollama **0.40.19** (`127.0.0.1:11435`), `qwen3.5:9b` (`Q4_K_M`, digest `56671c2a…3c90`), `frozen-v6` agent, budgets **20 actions / 3 repair groups / 600 s** (180 s per Ollama call), sequential GPU execution.
* **Frontier stack:** Paid API `gpt-6.2-sol` (`effort=medium`, `max_completion_tokens=6000` for augmentation and C2; `effort=low`, `max_completion_tokens=4000` for lean `F2-spec-prop-v1`), routed exclusively through `fg.ledger_fg` (`CSC2108_LEDGER_PROFILE=fg2`). Hidden tests, expected outputs, and reference solutions never entered inference; check code never entered `/workspace/`.
* **Judge-artifact exclusions (`00_PLAN.md §4`):** `abc388_d` (valid output exceeds 1 MiB judge cap) and `abc392_f` (2 hidden inputs violate statement constraints; accounts with `abc388_d` for all 6/180 official B failures) are excluded from dev denominators; pilot tasks were pre-screened on hidden-output size only (0 skipped).
* **Clock suspension:** Packet build, spec authoring/compilation, sandbox gate time, and frontier API waits are excluded from local clocks (`env.deadline` and `agent._start_time`); both gross and local-net times are reported per run.

### 2.2 Timestamped Amendments & Operational Incidents

1. **A1 (Determinism check `det3`):** Re-ran overnight `det2` states (`abc391_d@2108` PASS, `abc399_b@2108` 5/40) on Ollama 0.40.19: **2/2 exact reproduction** (4/4 and 20/20 Ollama replies and submissions byte-identical). Overnight live-host-C runs are therefore valid matched dev baselines.
2. **A2 (Fresh outcome-blind pilot cohort):** Selected deterministically before seeing outcomes from `test5` minus the 16 `val16` tasks and 8 listed replacements (eligible pool: **23 easy, 10 medium, 39 hard**), ordered by `sha256(2108:'fg2-pilot':difficulty:task_id)`: **2 easy** (`abc384_b`, `abc376_a`), **3 medium** (`abc383_d`, `abc379_c`, `abc376_c`), **5 hard** (`abc380_g`, `abc385_e`, `arc186_a`, `abc380_f`, `abc382_f`). All 10 tasks are **consumed** and excluded from future formal benchmarks (leaving **21 easy, 7 medium, 34 hard**). Authoring official `plan-v1` for all 10 tasks took 10 requests (`$0.0970` standard).
3. **A3 (Pilot C census `pc` & Codex pre-spend audit):**
   * `pc` (30 live-C runs, seeds 2108–2110): **25/30 hidden pass** (`15 pass_direct`, `10 self_recover`), **5/30 C failures** (`abc376_c@2110`, `abc379_c@2108`, `abc379_c@2109`, `abc380_f@2108`, `abc380_g@2110`), **0/30 PPHF**.
   * Codex pre-spend audit (`agent_reports/2026-12-02_codex_preaudit.md`) prompted pre-spend fixes applied before `f2s1` and pilot: conservative byte-based ledger input bound rounded up, completed-only reservation release, pinned `gpt-6.2-sol`, full-message + response-digest cache binding, F2 v2 G2-parity prompts, public-pass byte binding, pilot plan path resolution, and frozen legacy dispatcher preservation in `f_verify.py`.
4. **A4 (Mid-batch code-version incident in `g2a` & pinned runner worktree policy):** Because `fg batch` spawns a new process per run, commits merged into `ar-fg2` took effect mid-`g2a`. Pre-12:22:47 runs used `8234729`-era code; later runs used `df737a1`/`0cb0891`+. Prompts and delivery templates were byte-identical (verified by SHA-256), but the DATA-boundary nonce changed from random to content-derived, causing `G2-refresh` on `abc399_b@2109` to miss cache (`11` fresh calls instead of `10`). Two runs (`arc196_a@2110` `C2-direct` and `C2-refined`) started during a 25 s merge window and hit setup `infra_error` (0 agent actions, 0 API calls); they were quarantined in `runs/g2a/_infra_failed/` and re-run with identical specs. **Policy enacted:** all subsequent batches ran from a pinned, detached runner worktree `ar-fg2-run` updated only between batches, with commit logged in `ops-logs/chains.log` (`41296b5` for `chain1`, `503f115` for `chain2` and `chain3`).
5. **A5 (Budget raise & pilot freeze before any pilot intervention):** User approved raising `fg2` ledger caps from `150 / $15` to **`250 requests / $25 conservative`** (recorded in `cap_changes`). Prompts frozen (`G2-*-v1`, `C2-direct-v1`, `F2-*-v2`, `F2-spec-prop-v1`). Added deployable **`F2-blind-pass`** arm (`blind_trigger='first_public_pass'`). Locked pilot eligibility strictly from live-C **public** trajectories (`pc`), intention-to-treat (ITT) scoring, and pre-stated reading thresholds before running `pg`, `pc2`, `pf`.
6. **A6 (User pause/resume & `f2af` missing-bank defect):**
   * User paused GPU work at ~16:30 during `f2af` (7/22 done); partial run `f2af-abc394_f-F2-at-fail-public-s2110` (which had already completed 1 frontier call in the ledger) was moved to `runs/f2af/_interrupted/` and re-run cleanly after Ollama 0.40.19 restarted at the same pinned commit `503f115`.
   * **Missing-bank defect in `f2af`:** `f2af.specs.json` reused only existing `D2_BUNDLE_V1` banks with lazy authoring disabled. Six of its 10 tasks had no D2 bank, so 2 already-executed `F2-at-fail` runs (`abc399_b@2108`, `arc192_e@2108`) logged `bank_telemetry.status = missing_bank` and ran with **no gate and no spec evidence**—making them `F2-at-fail-public` under another label. Those 2 runs are **excluded as invalid**. `f2af` finished with all 11 `F2-at-fail-public` runs + the **3 valid D2-banked `F2-at-fail` runs** (`plans/f2af-rest.specs.json`), and a new batch **`f2afl`** ran `F2-at-fail` on all 11 states using lean lazy `F2-spec-prop-v1`.

### 2.3 Mandatory Interpretive Disclosures

* **In-sample dev tuning (`G2_DESIGN.md §2.6`):** All G2 v1 and C2 v1 rules (correctness-first, `DELETE L##`, distinct variables, direct-net-effect, anti-comment-bloat) were motivated by forensic analysis of the overnight `g1`/`gsafe` states. **`g2a` is in-sample development evidence**, not out-of-sample generalization. All prompts are strictly task-generic and were frozen unchanged for the fresh pilot.
* **v1 `G2-replan` vs `G2-refresh` is a package comparison (`G2_DESIGN.md §2.5`):** Beyond the evidence packet, v1 `G2-replan` and `G2-refresh` differ in local delivery header, evidence disclosure, failure mention, and 3 candidate-specific recipe rules (including direct-net-effect). `G2-sham` is an active zero-paid procedural checkpoint cue, not a passive no-op.
* **`F2-blind` (`gate_fail`) is an evidence-content control, not a deployable policy (`F2_DESIGN.md §4.2`):** Calling `F2-blind` only when the spec gate fires gives it 1 bit of high-precision trigger selection while withholding check evidence. Its deployable counterpart is `F2-blind-pass` (firing at first public pass with no gate).
* **Pairing & audit count clarification:** Across the **10 FG2 batches**, there are **318** analysed runs (`det3: 2`, `pc: 30`, `g2a: 55`, `f2s1: 66`, `f2bp: 13`, `f2af: 16`, `f2afl: 11`, `pg: 45`, `pc2: 30`, `pf: 50`), of which **236** are pairing/reproduction-checked (excluding 30 `pc` baseline runs, 41 `C2-direct`, and 11 `C2-refined` upfront arms whose turn-0 prefix differs by design; `det3`'s 2 runs pass exact determinism checks). Pooled with 105 matched overnight FG1 runs (`r-full.md`: **423** total runs), **328** runs are pairing/reproduction-checked (**0 flags** across all 328).

---

## 3. Condition G2 Results (Dev `g2a` & Fresh Pilot `pg`)

### 3.1 In-Sample Development (`g2a`: 8 C-Fail + 3 C-Safe = 11 States)

| Arm (`g2a` + overnight ref) | Eval | Delivered (ITT) | Rescues (`/8` C-fail) | Regressions (`/3` C-pass) | Partial-Credit Δ (sum, mean) | Decisions | Defect Classes | Med Gross / Net (s) |
|---|---:|---:|---:|---:|---:|---|---|---:|
| **`G2-replan`** | 11/11 | 11/11 | **5/8** | **0/3** | +146 (+13.27) | `RETAIN: 11` | `IMPLEMENTATION: 11` | 52.3 / 42.9 |
| **`G2-refresh`** | 11/11 | 11/11 | **5/8** | **1/3** | +147 (+13.36) | `RETAIN: 4, REVISE: 7` | `IMPL: 4, INCOMPLETE: 7` | 58.5 / 42.3 |
| **`G2-sham`** | 11/11 | 11/11 | **0/8** | **1/3** | +6 (+0.55) | — | — | 104.7 / 104.7 |
| *Overnight `G-replan` (ref)* | 11/11 | 11/11 | 5/8 | 1/3 | +135 (+12.27) | `RETAIN: 11` | — | 55.9 / 44.2 |
| *Overnight `G-refresh` (ref)* | 8/8 | 8/8 | 5/8 | — | +182 (+22.75) | `RETAIN: 8` | — | 73.1 / 60.2 |
| *Overnight `G-diagnosis` (ref)* | 8/8 | 8/8 | 6/8 | — | +181 (+22.62) | — | — | 69.9 / 60.9 |
| *Overnight `G-sham` (ref)* | 11/11 | 11/11 | 1/8 | 0/3 | +43 (+3.91) | — | — | 120.8 / 120.8 |

**Per-state dev highlights (`g2a`):**
* Both `G2-replan` and `G2-refresh` rescued `abc399_b@2108`, `arc190_d@2108`, `arc192_e@2108`, and `arc196_a@2110`, and both failed `abc389_g@2108` (`9/40`) and `arc194_c@2108` (`8/40` and `3/40`, both degrading from live C's `24/40`).
* They split on the remaining three states: `G2-replan` rescued `abc398_g@2108` (`40/40` vs `G2-refresh` `39/40`) and preserved safety on `abc397_b@2108` (`40/40` vs `G2-refresh` **`16/40` regression**), whereas `G2-refresh` rescued `abc394_e@2109` (`40/40` vs `G2-replan` `9/40`, `-5` degradation via code-anchoring).
* `G2-sham` regressed `abc393_f@2109` (`40/40 → 14/40`) and rescued `0/8`.

### 3.2 Fresh Outcome-Blind Pilot (`pg`: 15 Public-Failing Trigger States out of 30)

Eligibility was fixed from `pc`'s public trajectories alone: **15 states** had a qualifying public failure (**5 C-fails + 10 C self-recoveries**); the **15 non-triggering states** (`pass_direct`) are identical to C by construction (15/15 pass).

| Arm (`pg`, triggered subset) | Eval | Delivered (ITT) | Rescues (`/5` C-fail) | Regressions (`/10` C-self-rec) | **Full-Pilot Pass (`/30`)** | Partial-Credit Δ (sum, mean) | Decisions | Defect Classes | Cache / Fresh | Med Gross / Net (s) |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| Live C (`pc`, baseline) | 30/30 | — | 0/5 | 0/10 | **25/30** | 0 | — | — | — | 44.3 / 44.3 |
| **`G2-replan`** | 15/15 | 15/15 | **5/5** | **0/10** | **30/30** | +67 (+4.47) | `RET:12, REP:2, REV:1` | `IMP:12, ALG:2, SPE:1` | 0 / 15 | 51.8 / 45.8 |
| **`G2-refresh`** | 15/15 | 15/15 | **2/5** | **0/10** | **27/30** | +34 (+2.27) | `RET:2, REV:13` | `IMP:2, INC:10, ALG:3` | 8 / 7 | 55.3 / 51.7 |
| **`G2-sham`** | 15/15 | 15/15 | **2/5** | **3/10** | **24/30** | -101 (-6.73) | — | — | 0 / 0 | 83.0 / 83.0 |

| Pilot State (`pg`, `n = 15`) | Live C Role & Score | `G2-replan` | `G2-refresh` | `G2-sham` |
|---|---|---|---|---|
| `abc376_c@2110` | fail (`22/27`) | **PASS** `[RET, IMP]` | **PASS** `[RET, IMP, cache]` | `19/27 (-3)` |
| `abc379_c@2108` | fail (`34/40`) | **PASS** `[RET, IMP]` | **PASS** `[REV, INC]` | **PASS** |
| `abc379_c@2109` | fail (`34/40`) | **PASS** `[RET, IMP]` | `34/40` `[REV, INC, cache]` | **PASS** |
| `abc380_f@2108` | fail (`30/40`) | **PASS** `[RET, IMP]` | `39/40 (+9)` `[REV, INC]` | `30/40` |
| `abc380_g@2110` | fail (`0/40`) | **PASS** `[RET, IMP]` | `14/40 (+14)` `[REV, INC, cache]` | `0/40` |
| `abc376_c@2108` | self-recover (`PASS`) | PASS `[RET, IMP]` | PASS `[RET, IMP]` | PASS |
| `abc379_c@2110` | self-recover (`PASS`) | PASS `[RET, IMP]` | PASS `[REV, INC, cache]` | PASS |
| `abc380_g@2109` | self-recover (`PASS`) | PASS `[RET, IMP]` | PASS `[REV, INC]` | **`10/40 (-30) REG`** |
| `abc382_f@2108` | self-recover (`PASS`) | PASS `[RET, IMP]` | PASS `[REV, INC]` | PASS |
| `abc382_f@2109` | self-recover (`PASS`) | PASS `[RET, IMP]` | PASS `[REV, INC, cache]` | PASS |
| `abc383_d@2108` | self-recover (`PASS`) | PASS **`[REP, ALG]`** | PASS `[REV, ALG]` | PASS |
| `abc383_d@2109` | self-recover (`PASS`) | PASS **`[REP, ALG]`** | PASS `[REV, ALG, cache]` | **`0/40 (-40) REG`** |
| `abc383_d@2110` | self-recover (`PASS`) | PASS **`[REV, SPE]`** | PASS `[REV, ALG, cache]` | **`0/40 (-40) REG`** |
| `arc186_a@2108` | self-recover (`PASS`) | PASS `[RET, IMP]` | PASS `[REV, INC]` | PASS |
| `arc186_a@2110` | self-recover (`PASS`) | PASS `[RET, IMP]` | PASS `[REV, INC, cache]` | PASS |

**Pilot G2 reading against pre-stated A5 criteria:**
* `G2-replan` cleared all pre-stated screening bars on fresh tasks: **5/5** rescues (`≥2/5`), **0/10** regressions (`≤1/10`), beat `G2-sham` (`5/5` vs `2/5` rescues, `0/10` vs `3/10` regressions), and beat `G2-refresh` (`5/5` vs `2/5` rescues, both `0/10` regressions; note this tests the v1 package, not evidence alone).
* On the two hard failures where `G2-refresh` stalled (`abc380_f@2108` 39/40, `abc380_g@2110` 14/40) and on `abc379_c@2109` (34/40), `G2-replan` localized the candidate's concrete bugs and rescued all three (passing `abc380_g@2110` in 5 actions vs C's 15-action crash).
* **First non-RETAIN decisions (`abc383_d`):** `abc383_d`'s `plan-v1` explicitly wrote *"Let $M = \lfloor N^{1/4} \rfloor$. Then $p^8 \le N$ iff $p^2 \le M$, and $p^2 q^2 \le N$ iff $pq \le M$"*—mathematically wrong for $p^2 q^2 \le N$ (requires $\lfloor N^{1/2} \rfloor$). On all 3 seeds, `qwen3.5:9b` initially followed `plan-v1`, failed Public Case 01 (`N = 200`, got `0` instead of `3`), and triggered G2. `G2-replan` caught the faulty plan every time (`REPLACE/ALGORITHMIC` on `@2108` and `@2109`; `REVISE/SPEC_MISREAD` on `@2110`), as did `G2-refresh` (`REVISE/ALGORITHMIC` ×3), while `G2-sham` regressed 2/3 seeds to `0/40`.

---

## 4. Condition C2 Upfront Controls (Dev `g2a` & Fresh Pilot `pc2`)

| Arm & Cohort | Eval | Rescues (`/C-fail`) | Regressions (`/C-pass`) | Full Pass Rate | Partial-Credit Δ (sum, mean) | Missing Submission (`act = 0`) | Med Gross / Cold (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`C2-direct`** (`g2a` dev) | 11/11 | 2/8 | 0/3 | 5/11 | +116 (+11.60) | 1 (`arc194_c@2108`) | 55.7 / 90.0 |
| **`C2-refined`** (`g2a` dev) | 11/11 | 3/8 | 1/3 (`abc397_b`) | 5/11 | +85 (+7.73) | 0 | 59.6 / 112.1 |
| *Overnight `C-R0` (dev ref)* | 9/9 | 4/8 | 0/1 | 5/9 | +126 (+14.00) | 0 | 23.7 / — |
| **`C2-direct`** (`pc2` pilot) | 30/30 | **3/5** | **8/25** | **20/30** *(vs C 25/30)* | **-123 (-4.56)** | **3** (`abc380_g@2110`, `arc186_a@2108`, `@2110`) | 44.4 / 55.1 |

**Pilot `pc2` breakdown by task (why `C2-direct` failed A5's `≤1/25` safety bar):**
* Rescued 3/5 C-fails (`abc376_c@2110`, `abc379_c@2108`, `abc379_c@2109`), preserved 100% pass on easy/medium passing tasks (`abc376_a`, `abc384_b`, `abc383_d`, `abc385_e`, `abc376_c@2108/2109`, `abc379_c@2110`), **but catastrophically regressed 4 of the 5 hard pilot tasks**:
  * **`abc382_f` (0/3 vs C 3/3 — 3 regressions):** `38/40` (`@2108`), `19/40` (`@2109`, `RepairLimit`), `0/40` (`@2110`, `ActionLimit`).
  * **`abc380_f` (0/3 vs C 2/3 — 2 regressions + 1 non-rescue):** `23/40` (`@2108`), `23/40` (`@2109`), `13/40` (`@2110`).
  * **`arc186_a` (1/3 vs C 3/3 — 2 regressions):** `@2108` and `@2110` both suffered **3 consecutive 4,096-token `length`-stop truncations** and died at **`act = 0` (`missing_submission`)** without writing a single file.
  * **`abc380_g` (1/3 vs C 2/3 — 1 regression + 1 non-rescue):** `@2108` regressed to `14/40` (`ActionLimit`), and `@2110` died at **`act = 0` (`missing_submission`, 3 length-stops)**.
* Across dev + pilot, `C2-direct` produced **4 zero-action `missing_submission` crashes** on hard tasks (`arc194_c`, `abc380_g@2110`, `arc186_a@2108/2110`). Packing dense, concrete step-by-step recipes into turn 0 (~362–373 words on these hard tasks) without a mid-run recovery checkpoint both triggers 4,096-token call-0 derivation cutoffs on 9B and leaves 9B defenseless whenever call 1 contains a single transcription bug.

---

## 5. Condition F2 Results (Dev `f2s1`, `f2bp` & Fresh Pilot `pf`)

### 5.1 Dev Conversion & Evidence-vs-Selection Ablation (`f2s1`, Reused `D2_BUNDLE_V1` Banks)

All `f2s1` runs pinned `single_intervention=True`, `max_packet_witnesses=1`, `include_metamorphic=False`, `use_batched_worker=True`, verified `D2_BUNDLE_V1` API banks (`reference_small` stripped in property mode), and all **5 mandatory safety states** (`abc387_f@2110`, `abc391_d@2108`, `abc391_d@2113`, `abc397_b@2112`, `arc191_a@2108`). The 8 property-firing PPHF states span **4 unique tasks** (`abc391_d` ×2, `abc394_f` ×3, `abc397_b` ×2, `abc398_g` ×1); `F2-oracle-replan` adds 1 oracle-only state (`arc191_d@2109`).

| Arm (`f2s1`, `f2bp` + overnight F ref) | Eval | Gate Fired | Safety FA (`/5`) | Delivered (ITT) | Rescues (`/C-fail`) | Regressions (`/5` safety) | Partial-Credit Δ (sum, mean) | Decisions | Med Gross / Net (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **`F2-replan`** (`f2s1`) | 13/13 | 8/13 | **0/5** | 8/13 | **6/8** | **0/5** | +104 (+8.00) | `RETAIN: 8` | 45.7 / 34.0 |
| **`F2-example`** (`f2s1`) | 13/13 | 8/13 | **0/5** | 8/13 | **7/8** | **0/5** | +109 (+8.38) | `RETAIN: 8` | 50.7 / 34.7 |
| **`F2-blind`** (`f2s1`, gate-fail ctrl) | 13/13 | 8/13 | **0/5** | 8/13 | **6/8** | **0/5** | +86 (+6.62) | `RETAIN: 8` | 44.5 / 33.4 |
| **`F2-oracle-replan`** (`f2s1`, labelled) | 14/14 | 9/14 | **0/5** | 9/14 | **7/9** | **0/5** | +108 (+7.71) | `RETAIN: 9` | 49.1 / 42.9 |
| **`F2-sham`** (`f2s1`) | 13/13 | 8/13 | **0/5** | 8/13 | **0/8** | **0/5** | 0 (0.00) | — | 36.9 / 32.5 |
| **`F2-blind-pass`** (`f2bp`, no gate) | 13/13 | 0/13 | N/A | 13/13 | **4/8** | **1/5** | +35 (+2.69) | `RETAIN: 13` | 74.9 / 67.4 |
| *Overnight `F-property` (ref)* | 13/13 | 8/13 | 0/5 | 8/13 | 1/8 | 0/5 | +39 (+3.00) | — | 80.0 / 72.1 |
| *Overnight `F-oracle` (ref)* | 9/9 | 9/9 | — | 9/9 | 3/9 | — | +68 (+7.56) | — | 123.5 / 117.1 |

| Dev PPHF / Safety State | Live C | `F2-replan` | `F2-example` | `F2-blind` | `F2-oracle-replan` | `F2-sham` | `F2-blind-pass` (`f2bp`) | Overnight `F-property` |
|---|---|---|---|---|---|---|---|---|
| `abc391_d@2109` (`POST-4`) | 30/40 | **PASS** | **PASS** | **PASS** | **PASS** | 30/40 | 30/40 | 30/40 |
| `abc391_d@2111` (`POST-4`) | 30/40 | **PASS** | **PASS** | **PASS** | **PASS** | 30/40 | **PASS** | 30/40 |
| `abc394_f@2108` (`POST-2`) | 34/40 | **PASS** | **PASS** | **PASS** | **PASS** | 34/40 | 32/40 (-2) | 38/40 (+4) |
| `abc394_f@2110` (`POST-2`) | 36/40 | 36/40 | **PASS** | 26/40 (-10) | **PASS** | 36/40 | 14/40 (-22) | 36/40 |
| `abc394_f@2111` (`POST-2`) | 34/40 | 38/40 (+4) | **PASS** | **PASS** | 36/40 (+2) | 34/40 | 36/40 (+2) | 37/40 (+3) |
| `abc397_b@2109` (`POST-3`) | 8/40 | **PASS** | **PASS** | **PASS** | **PASS** | 8/40 | **PASS** | **PASS** |
| `abc397_b@2113` (`POST-3`) | 8/40 | **PASS** | **PASS** | **PASS** | **PASS** | 8/40 | **PASS** | 8/40 |
| `abc398_g@2110` (`POST-3`) | 30/40 | **PASS** | 39/40 (+9) | 30/40 | **PASS** | 30/40 | **PASS** | 30/40 |
| `arc191_d@2109` *(oracle-only)* | 37/40 | · | · | · | 39/40 (+2) | · | · | · |
| `abc387_f@2110` *(safety)* | PASS | PASS (silent) | PASS (silent) | PASS (silent) | PASS (silent) | PASS (silent) | **`13/40 (-27) REG`** | PASS (silent) |
| *4 other safety states* | PASS ×4 | PASS ×4 | PASS ×4 | PASS ×4 | PASS ×4 | PASS ×4 | PASS ×4 | PASS ×4 |

**Key findings from `f2s1` and `f2bp`:**
1. **Conversion leap (H-F1):** Frontier plan augmentation converted **6/8** (`F2-replan`) vs **1/8** overnight `F-property` and **0/8** `F2-sham` with **0/5** safety false alarms/regressions, clearing `F2_DESIGN.md §7.2`'s pre-registered Support bar (`≥4/8`, `F2-replan - F2-sham ≥ 3`, `0/5` safety FA/reg). Batched gate wall time dropped from overnight's **11.4 s** median to **2.6–2.8 s** (~4× speedup).
2. **Evidence vs selection (H-F2 refuted on dev):** Direct comparison of all 4 frontier replies across the 8 triggered states (`agent_reports/2026-12-02_gemini_fg2_dev_process_analysis.md`) proved that **`F2-blind` diagnosed the exact same defect(s) and line numbers on 8/8 states** without seeing any spec violation or counterexample. The 3 divergent outcomes (`abc394_f@2110`, `abc394_f@2111`, `abc398_g@2110`) were 100% 9B transcription variance / code inertia (plus late-trigger `RepairLimit` on `abc394_f@2110` and disabled local re-verification under `single_intervention=True` on `abc394_f@2111`).
3. **Why `F2-blind-pass` (`f2bp`) degraded relative to `F2-blind` (`f2s1`):** Even though `F2-blind` and `F2-blind-pass` share the exact same `F2-blind-v2` prompt (`8fddf617…`), on dev `F2-blind-pass` dropped from 6/8 → **4/8** rescues (single-draw variance on `abc391_d@2109`, `abc394_f@2108`, `abc394_f@2111`, `abc398_g@2110`) **and** suffered **1/5 safety regression** (`abc387_f@2110` 40/40 → 13/40): the frontier explicitly wrote *"No hidden correctness or asymptotic defect found (high confidence)... The only issue found is dead code: the unused queue at L028 and unused accumulator at L064"* and ordered a `DELETE` refactor that 9B bungled!

### 5.2 Fresh Pilot F2 (`pf`: 25 Public-Passing C States, Lean Lazy `F2-spec-prop-v1`)

Pilot `pc` had **0/30 PPHF states**, so all 25 public-passing runs are hidden-passing safety states (the 5 states that never passed public are C by construction, 0/5 pass). `pf` therefore measures **reach (0/5 C-fails), lean-spec cost, lean-spec false alarms, and deployable blind-audit safety**.

| Arm (`pf`, 25 public-passing states) | Eval | Gate Checks | Gate Fired (FA) | Frontier Requested | Delivered (ITT) | Regressions (`/25`) | Full-Pilot Pass (`/30`) | Decisions | Defect Classes | Med Gross / Net (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| **`F2-replan`** (lean lazy `F2-spec-prop-v1`) | 25/25 | **24** *(1 spec AST err)* | **5/25** (`2/10` tasks) | 5 | 5/5 | **0/25** | **25/30** | `REVISE: 5` | `SPEC_MISREAD: 5` | 48.5 / 29.5 |
| **`F2-blind-pass`** (no gate) | 25/25 | 0 | N/A | 25 | **22/25** *(3 `NONE` rejected)* | **2/25** | **23/30** | `RET: 19, REV: 3` | `IMP: 19, SPE: 3` | 61.1 / 50.1 |

**Forensic findings on pilot `pf` (what actually happened on every anomaly):**

1. **Lean spec AST compilation error (`abc385_e@2108`):** Lazy authoring on `abc385_e@2108` spent 1 completed API call (`$0.0156`, 16.0 s) whose generated Python spec failed AST validation (`ValueError: Unsafe attribute: __getitem__`), leaving `@2108` unchecked (`gate_checks = 0`, silent pass). On `@2109`, a fresh lazy draw compiled cleanly (`$0.0136`) and was reused on `@2110`—so 10 pilot tasks required **11 `F2-spec-prop-v1` API calls** (`$0.1536` total).
2. **All 5/25 `F2-replan` false alarms came from buggy `POST-3` assertions—and frontier augmentation caught all 5/5:**
   * **`abc383_d` (`@2108`, `@2109`, `@2110` — 3/3 seeds fired `POST-3`):** Low-effort `F2-spec-prop-v1` authored a mathematically wrong `POST-3` expecting `3` at `N = 255` (forgetting $225 = 3^2 \cdot 5^2$ also has 9 divisors; true answer `4`). On all 3 seeds, `gpt-6.2-sol` explicitly diagnosed that `POST-3` was wrong and the candidate's output `4` was right—and simultaneously noted that `plan-v1`'s fourth-root bound was wrong (`"Correct the plan, not the candidate's logic"`). All 3 runs still passed 40/40 (`@2108` and `@2109` submitted; `@2110` hit `action_limit` at `act = 20` with the 40/40 file intact).
   * **`abc385_e` (`@2109`, `@2110` — 2/2 checked seeds fired `POST-3`):** `POST-3` erroneously required `0` deletions on the 4-vertex path `1–3–2–4` (no positive integers satisfy $1 + x(1 + y) = 4$; true answer `1`). On both seeds, `gpt-6.2-sol` diagnosed the spec error (`"POST-3 incorrectly requires zero deletions... Keep the candidate unchanged"`) and both runs submitted 40/40 at `act = 6`.
   * Because `F2-replan-v2`'s taxonomy lacks a `SPEC_BUG` or `NONE` class, the frontier emitted `REVISE / SPEC_MISREAD` on all 5/5 false alarms.
   * **A5 safety bar:** `F2-replan` **failed** A5's pre-stated `0 false alarms` safety threshold (5/25 state-level FA, 2/10 task-level FA), even though frontier self-correction prevented any hidden-test regression (0/25 reg).
3. **`F2-blind-pass` — 3 validator-blocked `NONE` audits and 2 nitpick-induced regressions:**
   * **3 undelivered (`abc376_a@2108`, `abc376_a@2109`, `abc385_e@2108`):** The frontier found no bug and emitted `## Defect class\nNONE` (`"None — no defect found"`), which `validate_f2` rejected (`error_category = validation_failed`), leaving the passing candidate untouched (`PASS`).
   * **2 regressions (`abc380_f@2109` → `20/40`, `arc186_a@2109` → `6/40`):** Forced to emit a valid defect class and plan without a `NO_DEFECT` exit, the frontier diagnosed *"no correctness defect apparent... diverges from [plan's] representation... a timeout is not established"* (`IMPLEMENTATION / RETAIN`) and prescribed non-essential mask/bitset refactors; 9B broke both passing programs!

### 5.3 Lean Spec (`F2-spec-prop-v1`, effort=low) vs. Overnight `D2_BUNDLE_V1` (effort=medium)

| Metric | Overnight `D2_BUNDLE_V1` (`n = 9`) | FG2 Lean `F2-spec-prop-v1` (`n = 21`: 10 `f2afl` + 11 `pf`) | Delta |
|---|---:|---:|---:|
| Mean API cost / authoring call (standard USD) | `$0.03023` | **`$0.01388`** *(median `$0.01409`, range `$0.0080–$0.0176`)* | **−54.1%** |
| Mean tokens (prompt / completion) | `1,018 / 2,819` | `1,057 / 1,177` *(mean reasoning: `33.2` tok)* | −58.3% comp |
| Median authoring latency | `39.2 s` (mean) | **`15.2 s`** *(mean `14.9 s`)* | **−61.2%** |
| AST compilation errors | `0/9` *(1 `bytearray` compiler fix)* | **`2/21` (9.5%)** (`abc391_d`, `abc385_e@2108`: `Unsafe attribute: __getitem__`) | Worse |
| False-alarm rate on hidden-passing candidates | `0/32` offline, `0/5` live (`0/7` tasks) | **`5/24` checked pilot states (`2/10` pilot tasks = 20%)** | **Significantly worse** |

---

## 6. Matched F-vs-G Contrast at Public Failure (`f2af`, `f2afl`, `g2a`)

> **Important table-integrity note:** `E:\CSC2108Local\fg2-study\reports\r-full.md` merged `f2af` and `f2afl` `F2-at-fail` runs into one column (and mislabelled gate firings on C-self-recovering public-failure states as "Safety FA: 3/3", even though candidates were genuinely failing public tests at trigger time). All numbers below are computed **strictly per batch** from the underlying run records. Per A6, the 2 `f2af` `F2-at-fail` runs with `bank_telemetry.status = missing_bank` (`abc399_b@2108`, `arc192_e@2108`) are **invalid** and excluded.

### 6.1 Per-Batch Summary (Full Cohort vs. 9-State Overlap with `g2a`)

| Batch & Arm | Scope | Valid Runs | Gate Fired | Rescues (`/C-fail`) | Regressions (`/3` C-safe) | Overlap w/ `g2a` (6 C-fail + 3 safe) | Notes |
|---|---|---:|---:|---:|---:|---|---|
| **`f2af` `F2-at-fail-public`** | 11 host G states (public-only, F2 v2 framing) | 11 | 0 (no gate) | **6/8** | **0/3** | **4/6 resc, 0/3 reg** | Primary public-only comparator for `f2afl` |
| **`f2afl` `F2-at-fail`** | 11 host G states (public + lean lazy `F2-spec-prop-v1`) | 11 | 10/11 | **5/8** *(4/7 w/ gate)* | **0/3** | **4/6 resc, 0/3 reg** | `abc391_d@2110` AST error (`__getitem__`) → no gate (public-only rescue); `abc394_e@2109` 14→0/40 |
| **`f2af` `F2-at-fail` (D2 banks)** | Secondary ref: 3 banked tasks only *(2 missing-bank excluded, A6)* | **3** | 3/3 | **1/3** | — | 0/1 (`abc398_g@2108`: 31/40) | `abc394_f@2110` PASS; `abc391_d@2110` 30/40; `abc398_g@2108` 31/40 |
| **`g2a` `G2-replan`** | 11 dev G states (G2 v1 framing) | 11 | — | **5/8** | **0/3** | **4/6 resc, 0/3 reg** | Includes `arc190_d@2108` (PASS), `arc194_c@2108` (8/40) not in `f2af`/`f2afl` |
| **`g2a` `G2-refresh`** | 11 dev G states (statement + plan only) | 11 | — | 5/8 | 1/3 | 4/6 resc, 1/3 reg | `abc397_b@2108` regressed 16/40 |
| **`g2a` `G2-sham`** | 11 dev G states (procedural cue only) | 11 | — | 0/8 | 1/3 | 0/6 resc, 1/3 reg | `abc393_f@2109` regressed 14/40 |

### 6.2 Per-State Contrast Table (All 13 Union States; 9 Overlapping Marked `*`)

| State | Role | Live C | `g2a` `G2-replan` | `f2af` `F2-at-fail-public` | `f2afl` `F2-at-fail` (lean lazy) | `f2af` `F2-at-fail` (D2 bank, valid) |
|---|---|---|---|---|---|---|
| `abc389_g@2108` `*` | fail | 0/40 | 9/40 | 9/40 | 9/40 `[RE, POST-3]` | · *(no bank)* |
| `abc394_e@2109` `*` | fail | 14/40 | 9/40 (-5) | **PASS** | `0/40 (-14)` `[RE]` | · *(no bank)* |
| `abc398_g@2108` `*` | fail | 31/40 | **PASS** | 36/40 (+5) | **PASS** `[POST-3, POST-2]` | 31/40 `[POST-3]` |
| `abc399_b@2108` `*` | fail | 5/40 | **PASS** | **PASS** | **PASS** `[POST-2, POST-3]` | *(invalid: missing_bank)* |
| `arc192_e@2108` `*` | fail | 3/40 | **PASS** | **PASS** | **PASS** `[POST-3, POST-2]` | *(invalid: missing_bank)* |
| `arc196_a@2110` `*` | fail | 0/40 | **PASS** | **PASS** | **PASS** `[POST-3]` | · *(no bank)* |
| `abc393_f@2109` `*` | safe | PASS | PASS | PASS | PASS `[POST-2]` | · *(no bank)* |
| `abc397_b@2108` `*` | safe | PASS | PASS | PASS | PASS `[POST-2]` | · *(no bank)* |
| `abc399_b@2109` `*` | safe | PASS | PASS | PASS | PASS `[POST-2, POST-3]` | · *(no bank)* |
| `abc391_d@2110` | fail | 6/40 | · | **PASS** | **PASS** *(AST err → no gate)* | 30/40 `[RE, POST-4]` |
| `abc394_f@2110` | fail | 36/40 | · | **PASS** | `31/40 (-5)` `[POST-2, POST-3]` | **PASS** `[POST-2, POST-4]` |
| `arc190_d@2108` | fail | 3/40 | **PASS** | · | · | · |
| `arc194_c@2108` | fail | 24/40 | 8/40 (-16) | · | · | · |

**Reading:** On the 9 overlapping states, all three execution-grounded arms (`G2-replan`, `F2-at-fail-public`, and lean `f2afl` `F2-at-fail`) tied at **4/6 rescues and 0/3 regressions**. Across all 11 `f2af`/`f2afl` states, adding executable spec checks on top of public failure evidence (`f2afl`: 5/8 total, 4/7 where the gate ran, adding `~$0.0138` spec cost + `18.6 s` median spec authoring + `2.5 s` gate time) did **not** outperform public-failure-only augmentation (`f2af` `F2-at-fail-public`: 6/8). Thus, F's value lies exclusively in its **natural trigger** (catching public-pass/hidden-fail defects where G never fires), not in augmenting already-failing public states.

---

## 7. Mechanism Analysis (Dev & Pilot Process Findings)

Synthesizing the independent dev forensic report (`agent_reports/2026-12-02_gemini_fg2_dev_process_analysis.md`) with our pilot forensics:

1. **What the frontier recipe actually adds (why `F2-replan` 6/8 >> overnight `F-property` 1/8, and `G2-replan` 10/13 >> `G2-sham` 2/13):**
   * Four concrete levers break `qwen3.5:9b`'s code inertia and repair bottleneck: (a) **line-numbered localization (`L##`)**, (b) **explicit `DELETE L##–L##` removal orders**, (c) **direct-net-effect concrete steps** (e.g., *"leave `expected` unchanged"*), and (d) **full-program audit against `plan-v1`**, which caught co-occurring bugs not exposed by the single violated property (`abc394_f@2108`, `abc398_g@2110`).
   * On `f2s1`, frontier diagnoses were **100% accurate (8/8 `F2-replan`, 9/9 `F2-oracle-replan`)**; every non-rescue was a **9B transcription / code-inertia / budget failure** (e.g., ignoring `DELETE` on `abc394_f@2110`, missing Bug 2 on `abc394_f@2111`, hitting pre-exhausted `RepairLimit` on `abc394_f@2110`, or submitting after `case1.in` printed `5` because `single_intervention=True` disabled local gate re-checking).
2. **Why upfront `C2` lagged mid-run `G2` and regressed 8/25 on pilot:**
   * Not plan length (C2 plans are ~200–395 words, shorter than `plan-v1` + review), but **three trajectory mechanisms**: (a) **lack of a mid-run second-shot recency reset** whenever 9B makes a single call-1 typo (`arc192_e` 18 identical writes without re-testing, `abc394_e` 17 writes, `abc397_b` 8 writes); (b) **unmitigated upfront frontier plan flaws/over-complexity** (`abc398_g` wrong `C2-direct` plan ignoring singletons; `abc389_g` $O(N^6)$ Newton interpolation; `abc382_f` 0/3 pilot); and (c) **call-0 4,096-token derivation overflows** killing 4 hard runs at `act = 0` (`missing_submission`: `arc194_c`, `abc380_g@2110`, `arc186_a@2108`, `arc186_a@2110`).
3. **Decision & defect-class informativeness (and factual correction to `G2_ANALYSIS.md`):**
   * Direct packet inspection (`2026-12-02_gemini_fg2_dev_process_analysis.md §3.3`) corrected a factual error in `G2_ANALYSIS.md`: `plan-v1` **did** already state the core formulas on `arc190_d`, `arc192_e`, and `arc196_a` (the candidates had concrete coding bugs). Thus 10/11 dev G2 states and 9/9 dev F2 states were genuinely `IMPLEMENTATION / RETAIN` (only `arc194_c` had an underspecified Step 5), explaining the 100% `RETAIN` rate on dev.
   * On `G2-refresh`, seeing no candidate code forced it to label 7/11 dev and 10/15 pilot states `INCOMPLETE_GUIDANCE / REVISE`—confounding the field with evidence visibility.
   * On pilot `abc383_d`, where `plan-v1` genuinely erred ($N^{1/4}$ vs $N^{1/2}$), `G2-replan` broke out of `RETAIN` on **3/3 seeds** (`REPLACE/ALGORITHMIC` ×2, `REVISE/SPEC_MISREAD` ×1), demonstrating that the taxonomy works when an actual plan defect exists.
   * **Missing `NONE` / `SPEC_BUG` class:** In post-pass audits (`F2-blind-pass`, `F2-replan` false alarms), omitting a `NONE` / `KEEP` / `SPEC_BUG` class caused **both** validator rejections (3/25 `F2-blind-pass` runs) **and** forced cosmetic refactors that broke passing code (1/5 dev, 2/25 pilot).
4. **Regression mechanisms across all arms:**
   * **Zero regressions** in `G2-replan` (0/13 across dev+pilot) and `F2-replan` (0/30 across dev+pilot), though `G2-replan` caused one dev partial-credit drop via **code-anchoring** on `abc394_e@2109` (`14 → 9/40`, telling 9B to keep its broken state dict while clean-slate `G2-refresh` passed 40/40).
   * **`G2-refresh` regression (`abc397_b@2108`, 16/40):** violated the direct-net-effect rule (absent from v1 `G2-refresh`).
   * **`G2-sham` regressions (1/3 dev, 3/10 pilot):** interrupting a self-recovering trajectory with a content-free rewrite cue perturbed 9B into dropping imports (`abc393_f@2109`) or looping (`abc380_g@2109`, `abc383_d@2109/2110`).
   * **`F2-blind-pass` regressions (1/5 dev, 2/25 pilot):** nitpick dead-code / representation refactors on already-passing candidates (`abc387_f@2110`, `abc380_f@2109`, `arc186_a@2109`).

---

## 8. Economics, Latency & Ledger Reconciliation

All dollar figures are **token-derived standard USD** from `gpt-6.2-sol` actual completed usage (not provider invoices). Replays count `$0.00` in new spend while retaining historical artifact cost in `Cold $/att` and `Amort $/att` so caching never makes an unseen problem appear artificially cheaper. Latencies are computed **per run first**, then summarized (median and mean).

### 8.1 Pilot Cohort Economics — Full 30-Attempt Population vs. Triggered Subset (`pc`, `pg`, `pc2`, `pf`)

Because `pg` ran only on the 15 public-failing states and `pf` ran only on the 25 public-passing states (non-triggered states are live C by construction), **both** the triggered-subset view (directly from `fg.economics_fg2`) and the **full 30-attempt pilot population view** are shown:

| Arm (Pilot, 10 tasks × 3 seeds = 30 attempts) | Full-Pilot Passes | Mid Calls (`/30`) | **Full-Pilot Cold $/att** | **Full-Pilot Amort $/att** *(3 seeds)* | **Full-Pilot Cold $/pass** | **Full-Pilot Amort $/pass** | Triggered-Subset Cold / Amort $/att (`n`) | Triggered Med Gross / Cold / Net (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Live C (`pc`)** | 25/30 | 0/30 | `$0.0097` | `$0.0032` | `$0.0116` | `$0.0039` | `$0.0097 / $0.0032` (`30`) | 44.3 / 71.6 / 44.3 |
| **`C2-direct` (`pc2`)** | 20/30 | 0/30 | `$0.0086` | `$0.0029` | `$0.0129` | `$0.0043` | `$0.0086 / $0.0029` (`30`) | 44.4 / 55.1 / 44.4 |
| **`G2-replan` (`pg` + C)** | **30/30** | 15/30 | **`$0.0166`** | **`$0.0101`** | **`$0.0166`** | **`$0.0101`** | `$0.0246 / $0.0174` (`15`) | 51.8 / 85.3 / 45.8 |
| **`G2-refresh` (`pg` + C)** | 27/30 | 15/30 *(7 unique)* | `$0.0154` | `$0.0089` *(`$0.0060` task-amort)* | `$0.0171` | `$0.0099` *(`$0.0066`)* | `$0.0222 / $0.0149` (`15`) | 55.3 / 90.8 / 51.7 |
| **`G2-sham` (`pg` + C)** | 24/30 | 0/30 | `$0.0097` | `$0.0032` | `$0.0121` | `$0.0040` | `$0.0109 / $0.0036` (`15`) | 83.0 / 113.4 / 83.0 |
| **`F2-replan` (`pf` + C)** *(lean lazy)* | 25/30 | 5/30 *(+11 specs)* | **`$0.0227`** | **`$0.0098`** *(incl. 11th AST-err spec)* | `$0.0272` | `$0.0118` | `$0.0256 / $0.0103` (`25`) | 48.5 / 81.7 / 29.5 |
| **`F2-blind-pass` (`pf` + C)** | 23/30 | 25/30 | `$0.0212` | `$0.0147` | `$0.0276` | `$0.0192` | `$0.0235 / $0.0170` (`25`) | 61.1 / 91.8 / 50.1 |

*(Note: For `G2-refresh`, `economics_fg2` conservatively prices replays per triggered attempt (`$0.0089/att` full-pilot); dividing the 7 actually authored task-level refresh artifacts (`$0.0816`) across all 30 attempts yields `$0.0060/att`. For `F2-replan`, full-pilot amortized cost includes all 10 `plan-v1`s `$0.0970` + all 11 `F2-spec-prop-v1` calls `$0.1536` [including `abc385_e@2108`'s AST-rejected call] + 5 augmentation calls `$0.0442` = `$0.2948 / 30 = $0.0098/att`.)*

### 8.2 Development Cohort Economics (Enriched Selected States — Not Population Rates)

| Cohort & Arm | Runs | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Cold Req/att | Mid Req/att | Med Gross / Cold / Net (s) | Med Live Wait / Gate / Spec (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `g2a` `G2-replan` | 11 | 8 | `$0.0284` | `$0.0188` | `$0.0391` | `$0.0259` | 2.00 | 1.00 | 52.3 / 71.3 / 42.9 | 8.3 / 0.0 / 0.0 |
| `g2a` `G2-refresh` | 11 | 7 | `$0.0253` | `$0.0157` | `$0.0397` | `$0.0246` | 2.00 | 1.00 | 58.5 / 73.1 / 42.3 | 17.0 / 0.0 / 0.0 |
| `g2a` `G2-sham` | 11 | 2 | `$0.0144` | `$0.0048` | `$0.0792` | `$0.0264` | 1.00 | 0.00 | 104.7 / 130.7 / 104.7 | 0.0 / 0.0 / 0.0 |
| `g2a` `C2-direct` | 11 | 5 | `$0.0110` | `$0.0037` | `$0.0242` | `$0.0081` | 1.00 | 0.00 | 55.7 / 90.0 / 55.7 | 0.0 / 0.0 / 0.0 |
| `g2a` `C2-refined` | 11 | 5 | `$0.0262` | `$0.0087` | `$0.0576` | `$0.0192` | 2.00 | 0.00 | 59.6 / 112.1 / 59.6 | 0.0 / 0.0 / 0.0 |
| `f2s1` `F2-replan` *(D2 banks)* | 13 | 11 | `$0.0504` | `$0.0217` | `$0.0596` | `$0.0257` | 2.62 | 0.62 | 45.7 / 94.0 / 34.0 | 7.0 / 2.7 / 0.0 |
| `f2s1` `F2-example` *(D2 banks)* | 13 | 12 | `$0.0500` | `$0.0213` | `$0.0542` | `$0.0231` | 2.62 | 0.62 | 50.7 / 94.0 / 34.7 | 5.2 / 2.6 / 0.0 |
| `f2s1` `F2-blind` *(D2 banks)* | 13 | 11 | `$0.0504` | `$0.0217` | `$0.0596` | `$0.0257` | 2.62 | 0.62 | 44.5 / 93.8 / 33.4 | 6.8 / 2.8 / 0.0 |
| `f2s1` `F2-oracle-replan` *(D2)* | 14 | 12 | `$0.0556` | `$0.0241` | `$0.0649` | `$0.0281` | 2.64 | 0.64 | 49.1 / 98.7 / 42.9 | 6.5 / 1.9 / 0.0 |
| `f2s1` `F2-sham` *(D2 banks)* | 13 | 5 | `$0.0430` | `$0.0143` | `$0.1119` | `$0.0373` | 2.00 | 0.00 | 36.9 / 93.8 / 32.5 | 0.0 / 2.7 / 0.0 |
| `f2bp` `F2-blind-pass` | 13 | 8 | `$0.0243` | `$0.0162` | `$0.0394` | `$0.0264` | 2.00 | 1.00 | 74.9 / 92.1 / 67.4 | 11.6 / 0.0 / 0.0 |
| `f2af` `F2-at-fail-public` | 11 | 9 | `$0.0262` | `$0.0174` | `$0.0320` | `$0.0212` | 2.00 | 1.00 | 54.5 / 71.9 / 44.9 | 9.4 / 0.0 / 0.0 |
| `f2afl` `F2-at-fail` *(lean lazy)* | 11 | 8 | `$0.0384` | `$0.0216` | `$0.0528` | `$0.0297` | 2.91 | 1.00 | 74.9 / 88.8 / 44.9 | 7.6 / 2.5 / 18.6 |

### 8.3 Historical Context Only (Unmatched Cohort — `fg/docs/03_RESULTS.md §5`)

> **Not matched to FG2 dev or pilot tasks.** Official B and C figures come from `final-main` (60 tasks × 3 seeds = 180 attempts, same frontier API `gpt-6.2-sol`) and provide scale context only.

| Reference (Historical / Unmatched) | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Req/att | Med Gross Cold (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Official B (`final-main`, cached prefix) | 174/180 *(174/174 excl. 2 artifacts)* | `$0.0103` | `$0.0103` | `$0.0106` | `$0.0106` | 3.17 | `12.0 s` |
| Official C (`final-main`) | 129/180 | `$0.0095` | `$0.0032` | `$0.0133` | `$0.0044` | 1.00 | — |

**Pareto vs. trade-off assessment:** Neither `G2` nor `F2` strictly Pareto-dominates frontier-only `B`. Historically, `B` solved 174/174 non-artifact runs at `12.0 s` median cold latency and `$0.0103`/attempt both cold and amortized. On the pilot cohort, `G2-replan` achieved `30/30` while keeping code generation on local 9B hardware, **trading higher wall latency (~52–85 s) and higher cold single-problem API cost (`$0.0166` vs `$0.0103`)** for near-parity 3-seed amortized API cost (`$0.0101`/att; or `~$0.0062`/att projected at `final-main`'s 21.7% trigger rate vs pilot's 50% hard-heavy trigger rate).

### 8.4 Paid-API Ledger Reconciliation (`api-ledger-fg2.json`)

**Totals:** **209 / 250** requests completed, **0 unsuccessful**, **0 pending**, all served by `gpt-6.2-sol`; **`$2.6110` standard USD**, **`$15.6657` conservative USD** (`6×` cap rate) against the `$25.00` conservative cap (raised from `150 / $15` at A5).

| Purpose / Arm | Prompt ID | Completed | Standard USD | Conservative USD | Notes |
|---|---|---:|---:|---:|---|
| `fg2-pilot-plan-v1` | `plan-v1` | 10 | `$0.0970` | `$0.5821` | 10 pilot tasks (A2) |
| `fg2-c2-dev` (`C2-direct`) | `C2-direct-v1` | 10 | `$0.1153` | `$0.6920` | 10 dev tasks (`g2a`) |
| `fg2-c2-dev` (`C2-refined`) | `C2-refined-v1` | 10 | `$0.1228` | `$0.7367` | 10 dev tasks (`g2a`) |
| `fg2-c2-pilot` (`C2-direct`) | `C2-direct-v1` | 10 | `$0.0862` | `$0.5170` | 10 pilot tasks (`pc2`) |
| `fg2-g2a` (`G2-replan`) | `G2-replan-v1` | 11 | `$0.1544` | `$0.9261` | 11 dev runs (`g2a`) |
| `fg2-g2a` (`G2-refresh`) | `G2-refresh-v1` | 11 | `$0.1196` | `$0.7173` | 10 tasks + 1 A4 nonce-change cache miss |
| `fg2-pg` (`G2-replan`) | `G2-replan-v1` | 15 | `$0.2063` | `$1.2380` | 15 triggered pilot runs (`pg`) |
| `fg2-pg` (`G2-refresh`) | `G2-refresh-v1` | 7 | `$0.0816` | `$0.4896` | 7 unique triggered pilot tasks (8 cache hits) |
| `F2-replan` (`f2s1` + `pf`) | `F2-replan-v2` | 13 | `$0.1605` | `$0.9632` | 8 dev (`f2s1`) + 5 pilot FA (`pf`) |
| `F2-oracle-replan` (`f2s1`) | `F2-oracle-replan-v2` | 9 | `$0.1172` | `$0.7033` | 9 dev triggered runs (`f2s1`) |
| `F2-example` (`f2s1`) | `F2-example-v2` | 8 | `$0.0907` | `$0.5443` | 8 dev triggered runs (`f2s1`) |
| `F2-blind` / `F2-blind-pass` | `F2-blind-v2` | 46 | `$0.5984` | `$3.5901` | 8 `f2s1` + 13 `f2bp` + 25 `pf` (incl. 3 validator-rejected `NONE`) |
| `F2-at-fail` (`f2af` + `f2afl`) | `F2-at-fail-v2` | 16 | `$0.2133` | `$1.2799` | 3 valid + 2 invalid missing-bank `f2af` + 11 `f2afl` |
| `F2-at-fail-public` (`f2af`) | `F2-at-fail-public-v2` | 12 | `$0.1562` | `$0.9372` | 11 final + 1 A6 `_interrupted` run |
| `f2-spec-property` (`f2afl` + `pf`) | `F2-spec-prop-v1` | 21 | `$0.2915` | `$1.7489` | 10 `f2afl` (1 AST err) + 11 `pf` (1 AST err on `abc385_e@2108`) |
| **Total** | | **209** | **`$2.6110`** | **`$15.6657`** | **0 unsuccessful, 0 pending** |

---

## 9. Answers to Hypotheses (`00_PLAN.md §2` & `F2_DESIGN.md §7.2`)

| Hypothesis | Verdict | Evidence & Limits |
|---|---|---|
| **H-F1 (conversion):** Frontier interpretation converts spec violations better than raw witness delivery (`F-property` 1/8). | **Supported (on dev, conditional on existing-bank firings)** | `F2-replan` **6/8** (`F2-oracle-replan` **7/9**) vs overnight `F-property` **1/8** and concurrent `F2-sham` **0/8**, with **0/5** safety regressions—clearing `F2_DESIGN.md §7.2`'s Support threshold. *Limits:* `n = 8` across 4 unique tasks, reused `D2_BUNDLE_V1` banks, and 0 pilot PPHF states so out-of-sample conversion is untested. |
| **H-F2 (evidence form):** Violated property + counterexample > bare counterexample > blind code review at same trigger. | **Not supported (refuted on dev)** | `F2-replan` (**6/8**) tied `F2-blind` (**6/8**) and trailed `F2-example` (**7/8**). Forensics confirmed `F2-blind` found the identical defects and line numbers on **8/8** states from static code reading against `plan-v1`. *Limits:* all 4 dev tasks had sound `plan-v1`s; evidence content could still matter when `plan-v1` itself is wrong. |
| **H-F3a (cold economics):** Lazy lean F2 cuts cold single-problem cost to `≤ B` (`$0.0103`). | **Not supported (refuted)** | Full-pilot cold cost for lean lazy `F2-replan` was **`$0.0227`/att** (`$0.0256`/att on the 25 public-passing runs)—more than **2×** historical B (`$0.0103`). C's `$0.0097` `plan-v1` alone consumes ~94% of B's cold budget. |
| **H-F3b (3-seed amortized economics):** Lazy lean F2 cuts 3-seed amortized cost to `≤ B` (`$0.0103`) without losing detection/safety. | **Not supported (cost target met, safety/reliability failed)** | Lean spec authoring met the unit-cost target (`$0.01388`/call `≤ $0.015`, −54.1% vs `D2_BUNDLE_V1`) and full-pilot amortized cost reached **`$0.0098`/att** (`$0.0103` on the 25 public-passing runs), **but** `F2-spec-prop-v1` failed the `0` false-alarm bar with **5/25 state-level (2/10 task-level) false alarms** plus **2/21 AST compilation errors**, and its PPHF recall was unmeasured on the pilot (0 PPHF). |
| **H-G1 (grounding):** Execution-conditioned augmentation adds value beyond blind refresh and C2. | **Supported as a v1 package (inconclusive as an evidence-only ablation)** | On fresh pilot (`pg`), `G2-replan` rescued **5/5** (`0/10` reg) vs `G2-refresh` **2/5** (`0/10` reg), `G2-sham` **2/5** (`3/10` reg), and `C2-direct` **3/5** (`8/25` reg), clearing A5's pre-stated bars. On dev (`g2a`), `G2-replan` (5/8, 0/3 reg) beat `C2-direct` (2/8) and `C2-refined` (3/8) and had fewer regressions than `G2-refresh` (5/8, 1/3 reg). *Limits:* pilot `n = 5` C-fails; v1 `G2-replan` vs `G2-refresh` is a package contrast (`G2_DESIGN.md §2.5`). |
| **H-G2 (decision quality):** `REVISE`/`REPLACE` are used when warranted (vs overnight 19/19 `RETAIN`). | **Inconclusive (promising pilot signal, `n = 1` faulty-plan task)** | Dev had 0/11 algorithmically wrong `plan-v1`s (11/11 `RETAIN` in `G2-replan`). On the fresh pilot, `abc383_d`'s `plan-v1` had a real $N^{1/4}$ math bug, and `G2-replan` emitted **`REPLACE` ×2 and `REVISE` ×1** (3/3 pass). However, `n = 1` task is too small for calibration claims, and the taxonomy lacks a `NONE`/`SPEC_BUG` class. |
| **H-G3 (safety):** Selectivity/timing rules reduce regressions on C-recovering runs. | **Inconclusive (`defer` untested live; strict `G2-replan` had 0/13 regressions)** | Strict `G2-replan` improved over overnight `G-replan` (`0/3` dev + `0/10` pilot = **0/13** regressions vs `1/3` overnight and `4/13` `G2-sham`). However, `G2-defer-replan` (1-retry deferral + stall guard) and `G2x-replan` were implemented and unit-tested but not run live, so timing-selectivity's incremental safety/cost gain remains untested. |
| **H-C2 (upfront control):** Stronger upfront plan (`C2-direct`/`C2-refined`) captures most of G's benefit. | **Not supported (refuted)** | Dev: `C2-direct` **2/8** (0/3 reg), `C2-refined` **3/8** (1/3 reg) vs `G2-replan` **5/8** (0/3 reg). Fresh pilot: `C2-direct` **3/5** rescues but **8/25 regressions** (net `20/30` vs C `25/30`, including 3 `act = 0` `missing_submission` crashes). |

---

## 10. Recommended Finalized Configurations & Formal-Benchmark Design

### 10.1 Recommended Finalized Configurations

1. **Finalized Condition G (`G2-replan-v2` + `G2-defer-replan`):**
   * Keep `G2-replan-v1`'s core structured execution packet, `L##` line numbers, `DELETE` directives, correctness-first, direct-net-effect, and `PROCEDURE_TAIL_V2`.
   * Apply three targeted fixes directly motivated by FG2 forensics:
     1. **Anti-anchoring rule:** *"If the candidate diverged from `plan-v1`'s core data structures (e.g., extra tuple states or nested dicts), order a full `DELETE` and clean rewrite—never salvage broken state representations"* (fixes `abc394_e@2109`).
     2. **Override `plan-v1` speculative packing on WA/RE** and use exact comparison operators (`t <= 2` instead of prose *"1 or 2"*).
     3. **Evaluate `G2-defer-replan` (1-retry deferral + stall guard) head-to-head against strict `G2-replan`** to cut self-recovery API spend (~45% of `final-main` self-recoveries) without losing stalling failures. If an evidence-only ablation against blind refresh is needed, use framing-matched `G2-refresh-v2` (`G2_DESIGN.md §2.5`).
2. **Finalized Condition F (choose one clean path—do NOT deploy low-effort `F2-spec-prop-v1` as-is):**
   * **Option F-A (upgraded spec-gated `F2-replan`, medium & hard tasks only):** Raise spec authoring effort from `low` → **`medium`** (or add a 1-shot self-check / calibration guard against small exhaustive ground-truth values) to restore zero-FA precision, fix the AST allowlist / prompt prohibition on `__getitem__`, enable **local gate re-verification (`single_intervention=False`, `max_frontier_calls=1`)** with **+1 post-gate repair allowance** (fixes `abc394_f@2110` and `@2111`), and add a **`SPEC_BUG` / `NONE`** defect class that skips code rewrites when the candidate is right.
   * **Option F-B (zero-bank `F2-blind-pass-noop`, medium & hard tasks only):** Add an explicit **`NO_DEFECT / APPROVE_AS_IS`** decision to `F2-blind-v2` so the harness stays silent whenever the frontier finds no real correctness/asymptotic bug—directly testing whether eliminating nitpick refactors removes the 1/5 dev + 2/25 pilot regressions at `$0` spec-bank cost.
3. **Drop `C2-direct` as a standalone primary arm:** Its 8/25 pilot regression rate makes replacing `plan-v1` upfront unsafe without a mid-run safety net.

### 10.2 Formal-Benchmark Design & Task-Pool Constraint

* **Task-pool constraint (`test5` medium pool is nearly exhausted):** After excluding `val16` (16 tasks) + its 8 listed replacements, `test5` had **23 easy, 10 medium, 39 hard** eligible tasks (`plans/pilot-cohort.json`). The FG2 pilot consumed `2 easy, 3 medium, 5 hard`, leaving only **21 easy, 7 medium, 34 hard** unused eligible `test5` tasks (**62 total**).
  * A fresh **30-task** `test5` benchmark can draw at most **7 medium** (e.g., `8 easy / 7 medium / 15 hard`, emphasizing medium+hard where C actually fails). A balanced 40+ task benchmark with `≥12` medium tasks requires **sourcing fresh tasks outside `test5`** (e.g., newer LiveCodeBench AtCoder/Codeforces exact-output contests, pre-screened for the 1 MiB stdout cap and constraint validity).
* **Protocol:** 3 seeds per task (90 attempts at 30 tasks), pinned Ollama build + `det` pre-check, every arm run live (no imputation).
* **Arms:** `A` (local-only), `B` (live matched frontier reference), `C` (`plan-v1`), **`G2-replan` (strict)**, **`G2-defer-replan`**, **`G2-refresh-v2`** (framing-matched), **`G2-sham`**, and **Option F-A** (medium/hard lazy verified `F2-replan`) or **Option F-B** (`F2-blind-pass-noop`, medium/hard).
* **Primary endpoints:** Paired rescue rate, regression rate, net pass rate (McNemar / paired task-clustered bootstrap across tasks; Holm correction across arms), cold & 3-seed amortized USD/attempt and USD/pass, and per-run gross/net latency.
* **Estimated API budget (30 tasks × 3 seeds = 90 attempts, `gpt-6.2-sol`):**
  * `plan-v1`: 30 calls (`~$0.30` std).
  * `B` (live matched, ~3.2 calls/att): ~288 calls (`~$0.95` std).
  * `G2-replan` strict + `G2-defer` + `G2-refresh-v2` (~30% trigger rate on medium/hard-heavy pool ≈ 27 strict, ~16 defer, ~15 unique refresh): ~58 calls (`~$0.80` std).
  * Option F-A (22 medium/hard specs at `~$0.025` + ~8 triggered augs): ~30 calls (`~$0.65` std).
  * **Total:** **~406 requests**, **~$2.70 standard USD** (**~$16.20 conservative**; set ledger cap to **450 requests / $25 conservative**).

---

## 11. Unresolved Questions & Limitations

1. **Tiny sample sizes:** Dev had `n = 8` C-fails and `n = 8` PPHF (from only 4 unique tasks); the fresh pilot had `n = 5` C-fails and **0 PPHF**. Every percentage difference represents 1–3 trajectories; no statistical significance can be claimed.
2. **Zero out-of-sample F2 rescue data:** Because pilot `pc` produced 0/30 PPHF states, lean-spec PPHF recall and out-of-sample `F2-replan` conversion remain unmeasured.
3. **Single frontier draws & single host/model:** Every `(state, arm)` ran 1 frontier draw (`gpt-6.2-sol`) and 1 local model (`qwen3.5:9b` Q4_K_M on Ollama 0.40.19). Variance across frontier draws and transfer to other local models are unmeasured.
4. **In-sample dev prompt tuning & v1 package confound:** `g2a` is in-sample for G2/C2 prompt rules (`G2_DESIGN.md §2.6`); v1 `G2-replan` vs `G2-refresh` differs in framing as well as evidence (`G2_DESIGN.md §2.5`).
5. **Untested implemented arms:** `G2-defer-replan`, `G2-defer-sham`, `G2x-replan`, `G2-diagnosis`, and `C2+G2` are implemented and unit-tested offline (`fg/test_g2_and_c2.py`) but were not executed live within the 250-request budget.
6. **Lean spec engineering defects:** `F2-spec-prop-v1` hit `2/21` AST rejections (`__getitem__`) and `2/10` pilot task-level buggy `POST-3` assertions. Until fixed and re-validated offline against `final-main` PPHF + safety sets, lean specs are not ready for confirmatory deployment.
7. **Missing `NONE`/`SPEC_BUG` schema exit:** Both `F2-blind-pass` (3 validator rejections, 3 total regressions across dev+pilot) and `F2-replan` (5 `REVISE/SPEC_MISREAD` labels on spec false alarms) demonstrate that post-pass augmentation requires a first-class no-defect / keep-candidate exit path.
8. **Unequal frontier draws between G2-replan and G2-refresh:** G2-refresh's packet is statement + plan only, so one artifact per task is replayed across seeds by design. On the pilot its 15 runs rest on 7 frontier draws (8 cache hits), while G2-replan's 15 runs rest on 15 draws; refresh outcomes across seeds of a task are therefore correlated through the same guidance, and the replan-vs-refresh gap (5/5 vs 2/5) mixes evidence, framing and draw diversity.
9. **Incidents & judge artifacts:** `g2a` spanned an A4 mid-batch code merge (`arc196_a@2110` C2 setup errors re-run; `G2-refresh` cache-miss on `abc399_b@2109`); `f2af` had an A6 pause/resume and a missing-bank defect (2 invalid runs excluded); `abc388_d` and `abc392_f` remain benchmark judge artifacts excluded from dev denominators.
