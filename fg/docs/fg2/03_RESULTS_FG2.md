# FG2: Feedback-Driven Plan Augmentation — Final Results (2026-12-02)

**Status:** Exploratory development cohorts (`g2a`, `f2s1`, `f2bp`, `f2af`, `f2afl`) plus a fresh, outcome-blind 10-task × 3-seed pilot (`pc`, `pg`, `pc2`, `pf`), all evaluated on live host Ollama **0.40.19** (`qwen3.5:9b` digest `56671c2a…3c90`, `frozen-v6`, `gpt-6.2-sol` via the `fg2` paid-API ledger). Counts are small (dev `n = 8` C-fails / `n = 8` PPHF; pilot `n = 5` C-fails / `0` PPHF) with single frontier draws per run: **no statistical significance claims and no population pass@1 claims are made.**

**Integrity summary:** Across the 10 FG2 batches (`det3`, `pc`, `g2a`, `f2s1`, `f2bp`, `f2af`, `f2afl`, `pg`, `pc2`, `pf`), **318** FG2 runs completed and were evaluated (**316** valid efficacy runs + **2** A6-excluded invalid `missing_bank` runs in `f2af`; **421** valid efficacy runs / **423** total when pooled with 105 matched overnight FG1 reference runs in `r-full-v2.md`). All **326** valid pairing/reproduction-checked runs across FG2 (234) and overnight FG1 (92) passed prefix-equality, trigger-hash, and non-triggered exact-C reproduction invariants (**0 flags**). Ledger `api-ledger-fg2.json` closed at **209/250** completed requests (`$2.6110` standard USD / `$15.6657` conservative against the `$25.00` cap, 0 unsuccessful, 0 pending, all `gpt-6.2-sol`).

---

## Headline (One Page)

**On the 10-task pilot, strict G2-replan rescued all five C failures with zero regressions on ten eligible C passes. C2-direct finished at 20/30 versus live C at 25/30.**

* **Fresh pilot (`pg`, 10 outcome-blind tasks × 3 seeds = 30 states; live C 25/30, 5 C-fails, 10 C self-recoveries, 0 PPHF; exploratory baseline-informed screen whose arms were frozen in A5 [`503f115`] before any pilot intervention coding run):**
  * **`G2-replan` rescued 5/5 C-failing states with 0/10 observed regressions among eligible C-pass states** (30/30 full-pilot pass rate; no population safety or independent-seed inference) and outperformed **`G2-refresh`** (2/5 rescues, 0/10 regressions; 27/30) and **`G2-sham`** (2/5 rescues, **3/10 regressions**; 24/30). This cleared A5's pre-stated screening bar (`≥2/5` rescues, `≤1/10` regressions, `> G2-sham`, `> G2-refresh`), at `n = 5` failures and as an observed v1 **package contrast** (mixing evidence, framing, and 15 `G2-replan` vs 7 `G2-refresh` frontier draws across seeds; `G2_DESIGN.md §2.5`).
  * **`G2-replan` emitted the first non-RETAIN decisions observed** (`RETAIN: 12, REPLACE: 2, REVISE: 1`): all three occurred on **`abc383_d`** (one faulty-plan task where `plan-v1` used $\lfloor N^{1/4} \rfloor$ instead of $\lfloor N^{1/2} \rfloor$ as the prime-pair bound for $p^2 q^2 \le N$). Note that `abc383_d` passed under live C on all three seeds (self-recovered), so its plan revisions cannot explain the five rescues.
  * **Upfront `C2-direct` (`pc2`, 30 runs) did not meet A5's safety screen (`≤1/25` regressions):** it rescued 3/5 C-fails with **8/25 regressions** on C-passing states (including 3 `missing_submission` runs at `act = 0` after repeated 4,096-token derivation cutoffs), finishing at **20/30** versus live C at **25/30**.
* **In-sample dev (`g2a`, 8 C-fail + 3 C-pass safety):** `G2-replan` **5/8 rescues, 0/3 regressions**; `G2-refresh` **5/8, 1/3**; `G2-sham` **0/8, 1/3**; `C2-direct` **2/8, 0/3**; `C2-refined` **3/8, 1/3**. Across dev + pilot combined, `G2-replan` recorded **10/13 rescues and 0/13 observed regressions**.

**F2 (specification-driven augmentation) lifted dev conversion on existing D2 firings, exposed a selection-vs-evidence split on dev, and surfaced a lean-spec precision trade-off on the pilot.**

* **Dev conversion (`f2s1`, 8 property-firing PPHF across 4 unique tasks + 5 safety, reused overnight `D2_BUNDLE_V1` banks):** Adding one frontier augmentation call achieved **6/8 (`F2-replan`)**, **7/8 (`F2-example`)**, **6/8 (`F2-blind`, gate-fail trigger)**, and **7/9 (`F2-oracle-replan`)**, against **0/8 (`F2-sham`)** and historical overnight `F-property` (**1/8**, different policy/timing), with **0 regressions** and **0/5 safety false alarms**.
* **Selection vs. evidence content (`H-F2` predicted ordering absent on dev):** `F2-blind` (6/8) received *zero* check evidence—only `(statement, plan-v1, candidate code)`—yet in retrospective forensic review (`agent_reports/2026-12-02_gemini_fg2_dev_process_analysis.md`) was assessed as identifying the same defects and line locations on **8/8** triggered states as `F2-replan` (6/8) and `F2-example` (7/8). On these dev tasks (all with sound `plan-v1`s), the observed package contrast aligns with high-precision trigger selection and local reproduction rather than diagnostic information unavailable from static code reading.
* **Deployable blind audit (`F2-blind-pass`, auditing every first public pass without a spec gate):** Rescued **4/8** dev PPHF (`f2bp`) with **1/5** dev regressions (`abc387_f@2110` 13/40), and on the pilot (`pf`, 25 audits requested, **22/25 delivered**) recorded **2/25 regressions** (`abc380_f@2109` 20/40, `arc186_a@2109` 6/40) on already-passing programs. Notably, the **3 undelivered** pilot audits occurred because the frontier wrote `NONE` for defect class, which the schema validator rejected.
* **Pilot F2 (`pf`, lean lazy `F2-spec-prop-v1`, effort low):** Pilot `pc` had **0/30 PPHF states**, so pilot F2 conversion and detection recall are unmeasured. Lean authoring cut bank authoring cost by **54.1%** (`$0.01388`/call vs `$0.03023` for `D2_BUNDLE_V1`), **but** hit **2/21 AST compilation errors** (`Unsafe attribute: __getitem__` across `f2afl` + `pf`) and **5/25 assigned / 5/24 checked state-level false alarms** (`2/10` pilot tasks: `abc383_d` ×3, `abc385_e` ×2) from two flawed task-level `POST-3` specifications. On all 5/5 triggered runs, the frontier flagged the spec error (emitting `REVISE / SPEC_MISREAD` because no `SPEC_BUG`/`NONE` class exists) and observed hidden-test regressions were **0/25**.

**Matched F-vs-G at public failure (`f2af` vs `f2afl` vs `g2a`):** Adding lean spec checks at G's public-failure trigger (`f2afl` `F2-at-fail`: 5/8 rescues, 0/3 reg; 4/7 where gate ran) did **not** beat public-failure-only augmentation (`f2af` `F2-at-fail-public`: 6/8, 0/3 reg; valid D2-banked `f2af` `F2-at-fail`: 1/3; on the 9 overlapping states, `G2-replan`, `f2af` `F2-at-fail-public`, and `f2afl` `F2-at-fail` all rescued 4/6 with 0/3 regressions).

**Economics:** On the full 30-attempt pilot, `G2-replan` cost **`$0.0166`/attempt cold** and **`$0.0101`/attempt 3-seed amortized** (30/30 passes). Lean lazy `F2-replan` cost **`$0.0234`/attempt cold** incl. `abc385_e@2108`'s AST-rejected spec call (`$0.0229`/att excl. it), and under 3-seed amortization cost **`$0.0105`/attempt** by actual observed 3-seed pilot spend (`$0.3153 / 30`, incl. all 11 spec calls; `$0.0100`/att excl. the AST error) or **`$0.0092`/attempt** (`$0.0091`/att excl. AST error) under mechanical per-run `upfront/3` amortization (25/30 passes; full per-state calculation in §8.1). Neither cold cost beats historical unmatched official B (`$0.0103`/attempt cold and amortized, `12.0 s` median), and the amortized comparison for `F2-replan` is sensitive to amortization policy assumptions; local 9B execution also incurs higher measured per-attempt gross latency (`48.5–51.8 s` triggered medians) and higher reconstructed cold latency (`81.7–85.3 s` triggered medians).

**Recommendation:** Advance **finalized `G2-replan`** (with anti-anchoring, `NONE/KEEP` decision exit, and `G2-defer-replan` vs strict testing) as the primary formal-benchmark augmentation arm; **drop `C2-direct`** as a standalone replacement for `C` (unsafe); retain **F2** only if spec verification is upgraded back to zero-FA reliability (medium-effort/validated specs + local re-verification) or replaced by a `NO_DEFECT`-capable post-pass audit.

---

## 1. What Changed Since Overnight (`fg/docs/03_RESULTS.md`)

| Question / Overnight Tentative Reading (`03_RESULTS.md`) | FG2 Result | Direction of Update |
|---|---|---|
| **F-property conversion (1/8):** Overnight recommended dropping `F-property` as a primary arm because local 9B rarely converted raw witnesses. | **`F2-replan` lifted conversion to 6/8** (`F2-example` 7/8, `F2-oracle-replan` 7/9, `F2-sham` 0/8) on the exact same 8 property firings with 0/5 safety regressions (conditional on existing D2 firings; historical `F-property` differed in policy/timing). | **Reversed on dev conversion**, **qualified**: `F2-blind` tied at 6/8, so the observed contrast aligns with selection rather than unique diagnostic prose. |
| **Upfront recipe concreteness (`C-R0` 4/8):** Overnight suggested most of G's effect might come from an upfront concrete recipe (`C2`). | **`C2-direct` (2/8 dev; 3/5 rescues, 8/25 regressions on pilot; net 20/30 vs C 25/30)** and **`C2-refined` (3/8 dev, 1/3 reg)** lagged mid-run `G2-replan` (5/8 dev, 5/5 pilot, 0/13 total regressions). | **Did not meet A5 safety screen:** The tested upfront recipe was a net loss on this cohort (no broad claim about all stronger plans). |
| **G2 grounding vs blind refresh:** Overnight tied `G-replan` (5/8) and `G-refresh` (5/8) on dev (`n = 8`). | Dev `g2a` again tied on rescues (`5/8` vs `5/8`, but `0/3` vs `1/3` reg); fresh pilot `pg` separated them (**`5/5` vs `2/5`**, both `0/10` reg). | **Observed v1 package contrast:** Mid-run `G2-replan` package outperformed `G2-refresh` on fresh tasks (`n = 5` fails; mixes evidence, framing, and 15 vs 7 draws). |
| **19/19 `RETAIN` collapse:** Overnight never observed `REVISE` or `REPLACE`. | Dev `G2-replan` still emitted 11/11 `RETAIN` (all dev `plan-v1`s were sound), **but** pilot `G2-replan` emitted **`REPLACE` ×2 and `REVISE` ×1** on `abc383_d` (one faulty-plan task that passed under C on all 3 seeds). | **Partially observed (`n = 1` faulty-plan task):** Non-RETAIN activated on `abc383_d` (cannot explain the 5 rescues), and schema still lacks `NONE`/`SPEC_BUG`. |
| **F spec economics ($0.0302/bank upfront):** Overnight `D2_BUNDLE_V1` was costlier than B even amortized. | Lean lazy `F2-spec-prop-v1` (effort low) cut authoring cost **54.1%** to **`$0.01388`/call** (`n = 21`), yielding **`$0.0234`/att cold** (`$0.0229` excl. AST error) and **`$0.0105`/att** actual 3-seed spend (`$0.0100` excl. AST error; `$0.0092`/`$0.0091` mechanical 1/3), **but** pilot false alarms reached **2/10 tasks (5/25 assigned, 5/24 checked)**. | **Trade-off exposed:** Lowering spec effort left cold cost >2× B, made amortized cost policy-sensitive, and coincided with AST errors + buggy `POST-3` assertions. |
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
4. **A4 (Mid-batch code-version incident in `g2a` & pinned runner worktree policy):** Because `fg batch` spawns a new process per run, commits merged into `ar-fg2` took effect mid-`g2a` (raw `g2a` starts span `12:02:02–13:35:58 EST`). Pre-12:22:47 runs used `8234729`-era code; later live-worktree runs used `df737a1`/`0cb0891`+. Prompts and delivery templates were byte-identical (verified by SHA-256), but the DATA-boundary nonce changed from random to content-derived, causing `G2-refresh` on `abc399_b@2109` to miss cache (`11` fresh calls instead of `10`). Two runs (`arc196_a@2110` `C2-direct` and `C2-refined`) started during a 25 s merge window and hit setup `infra_error` (0 agent actions, 0 API calls); they were quarantined in `runs/g2a/_infra_failed/` and re-run with identical specs. **Policy enacted:** all subsequent batches ran from a pinned, detached runner worktree `ar-fg2-run` updated only between batches, with commit logged in `ops-logs/chains.log` (`chain1` @ `41296b5` from `13:35:19 EST` completed the remainder of `g2a` plus all of `f2s1`; `chain2` and `chain3` ran @ `503f115`).
5. **A5 (Budget raise & pilot freeze before any pilot intervention coding run):** User approved raising `fg2` ledger caps from `150 / $15` to **`250 requests / $25 conservative`** (`21:04:18Z`, recorded in `cap_changes`). Pilot `C2-direct` statement-only plans were authored at `21:06:14Z`; the Git freeze commit `503f115` landed at `16:08:26 EST` (`21:08:26Z`), predating all pilot intervention **coding runs** (`pg` started `22:19:34Z`, `pc2` `23:18:28Z`, `pf` `23:55:29Z`). Prompts frozen (`G2-*-v1`, `C2-direct-v1`, `F2-*-v2`, `F2-spec-prop-v1`). Added deployable **`F2-blind-pass`** arm (`blind_trigger='first_public_pass'`). Locked pilot eligibility strictly from live-C **public** trajectories (`pc`), intention-to-treat (ITT) scoring, and pre-stated reading thresholds (making this an exploratory baseline-informed screen).
6. **A6 (User pause/resume & `f2af` missing-bank defect):**
   * User paused GPU work at **16:18:19 EST, per `chains.log`** during `f2af` (7/22 done; resume requested `16:57:00 EST`, restarted `16:57:11 EST`); partial run `f2af-abc394_f-F2-at-fail-public-s2110` (which had already completed 1 frontier call in the ledger) was moved to `runs/f2af/_interrupted/` and re-run cleanly after Ollama 0.40.19 restarted at the same pinned commit `503f115`.
   * **Missing-bank defect in `f2af`:** `f2af.specs.json` reused only existing `D2_BUNDLE_V1` banks with lazy authoring disabled. Six of its 10 tasks had no D2 bank, so 2 already-executed `F2-at-fail` runs (`abc399_b@2108`, `arc192_e@2108`) logged `bank_telemetry.status = missing_bank` and ran with **no gate and no spec evidence**—making them `F2-at-fail-public` under another label. Those 2 runs are **excluded as invalid** from all efficacy aggregates (their API costs remain in canonical ledger totals). `f2af` finished with all 11 `F2-at-fail-public` runs + the **3 valid D2-banked `F2-at-fail` runs** (`plans/f2af-rest.specs.json`), and a new batch **`f2afl`** ran `F2-at-fail` on all 11 states using lean lazy `F2-spec-prop-v1`.

### 2.3 Mandatory Interpretive Disclosures

* **In-sample dev tuning (`G2_DESIGN.md §2.6`):** All G2 v1 and C2 v1 rules (correctness-first, `DELETE L##`, distinct variables, direct-net-effect, anti-comment-bloat) were motivated by forensic analysis of the overnight `g1`/`gsafe` states. **`g2a` is in-sample development evidence**, not out-of-sample generalization. All prompts are strictly task-generic and were frozen unchanged for the fresh pilot.
* **v1 `G2-replan` vs `G2-refresh` is a package comparison (`G2_DESIGN.md §2.5`):** Beyond the evidence packet, v1 `G2-replan` and `G2-refresh` differ in local delivery header, evidence disclosure, failure mention, 3 candidate-specific recipe rules (including direct-net-effect), and draw diversity (15 unique `G2-replan` draws vs 7 task-reused `G2-refresh` draws on pilot). `G2-sham` is an active zero-paid procedural checkpoint cue, not a passive no-op.
* **`F2-blind` (`gate_fail`) is an evidence-content control, not a deployable policy (`F2_DESIGN.md §4.2`):** Calling `F2-blind` only when the spec gate fires gives it 1 bit of high-precision trigger selection while withholding check evidence. Its deployable counterpart is `F2-blind-pass` (firing at first public pass with no gate).
* **Pairing & audit count clarification:** Across the **10 FG2 batches**, there are **318** completed runs (`det3: 2`, `pc: 30`, `g2a: 55`, `f2s1: 66`, `f2bp: 13`, `f2af: 16` [14 valid + 2 A6-excluded `missing_bank`], `f2afl: 11`, `pg: 45`, `pc2: 30`, `pf: 50`), i.e. **316** valid efficacy runs, of which **234** are pairing/reproduction-checked (excluding 30 `pc` baseline runs, 41 `C2-direct`, and 11 `C2-refined` upfront arms whose turn-0 prefix differs by design; `det3`'s 2 runs pass exact determinism checks; the 2 excluded `f2af` runs also passed pairing). Pooled with 105 matched overnight FG1 runs (`r-full-v2.md`: **421** valid efficacy runs / **423** total), **326** valid runs are pairing/reproduction-checked (**0 flags** across all 326).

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
* `G2-replan` cleared A5's pre-stated screening bars on the 10-task pilot: **5/5** rescues (`≥2/5`), **0/10** observed regressions among eligible C-pass (self-recovering) states (`≤1/10`; no population safety or independent-seed inference), beat `G2-sham` (`5/5` vs `2/5` rescues, `0/10` vs `3/10` regressions), and beat `G2-refresh` (`5/5` vs `2/5` rescues, both `0/10` regressions). This is an observed v1 **package contrast** (mixing evidence, framing, and 15 `G2-replan` vs 7 task-reused `G2-refresh` frontier draws across seeds; `G2_DESIGN.md §2.5`).
* On the two hard failures where `G2-refresh` stalled (`abc380_f@2108` 39/40, `abc380_g@2110` 14/40) and on `abc379_c@2109` (34/40), `G2-replan` localized the candidate's concrete bugs and rescued all three (passing `abc380_g@2110` in 5 actions vs C's 15-action crash).
* **First non-RETAIN decisions (`abc383_d` — one plan defect):** `abc383_d`'s `plan-v1` explicitly wrote *"Let $M = \lfloor N^{1/4} \rfloor$. Then $p^8 \le N$ iff $p^2 \le M$, and $p^2 q^2 \le N$ iff $pq \le M$"*—mathematically wrong for $p^2 q^2 \le N$ (requires $\lfloor N^{1/2} \rfloor$). On all 3 seeds, `qwen3.5:9b` initially followed `plan-v1`, failed Public Case 01 (`N = 200`, got `0` instead of `3`), and triggered G2. `G2-replan` flagged the faulty plan on all three seeds (`REPLACE/ALGORITHMIC` on `@2108` and `@2109`; `REVISE/SPEC_MISREAD` on `@2110`), as did `G2-refresh` (`REVISE/ALGORITHMIC` ×3), while `G2-sham` regressed 2/3 seeds to `0/40`. Because `abc383_d` passed under live C on all three seeds (self-recovered), its plan revisions represent one faulty-plan task and cannot explain the five rescues.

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
1. **Conversion leap (H-F1, conditional on selected D2 firings):** Frontier plan augmentation converted **6/8** (`F2-replan`) vs **0/8** concurrent `F2-sham` and **1/8** historical overnight `F-property` (note the historical raw-witness baseline differs in policy and timing), with **0/5** safety false alarms/regressions—clearing `F2_DESIGN.md §7.2`'s pre-registered dev screening bar (`≥4/8`, `F2-replan - F2-sham ≥ 3`, `0/5` safety FA/reg). Batched gate wall time dropped from overnight's **11.4 s** median to **2.6–2.8 s** (~4× speedup).
2. **Evidence vs selection (H-F2 predicted ordering absent on dev):** In the retrospective forensic review comparing all 4 frontier replies across the 8 triggered states (`agent_reports/2026-12-02_gemini_fg2_dev_process_analysis.md`), the reviewer assessed **`F2-blind` as identifying the same defect(s) and line locations on 8/8 states** without seeing any spec violation or counterexample, and attributed the 3 divergent outcomes (`abc394_f@2110`, `abc394_f@2111`, `abc398_g@2110`) to 9B transcription variance / code inertia (plus late-trigger `RepairLimit` on `abc394_f@2110` and disabled local re-verification under `single_intervention=True` on `abc394_f@2111`). This is an observed package contrast plus retrospective process assessment, not a causal proof across all task distributions.
3. **Observed `F2-blind-pass` (`f2bp`) vs `F2-blind` (`f2s1`) contrast:** Even though `F2-blind` and `F2-blind-pass` share the exact same `F2-blind-v2` prompt (`8fddf617…`), on dev `F2-blind-pass` recorded **4/8** rescues (vs 6/8; single-draw variance on `abc391_d@2109`, `abc394_f@2108`, `abc394_f@2111`, `abc398_g@2110`) **and** **1/5 safety regression** (`abc387_f@2110` 40/40 → 13/40): the frontier explicitly wrote *"No hidden correctness or asymptotic defect found (high confidence)... The only issue found is dead code: the unused queue at L028 and unused accumulator at L064"* and ordered a `DELETE` refactor after which 9B submitted a failing program.

### 5.2 Fresh Pilot F2 (`pf`: 25 Public-Passing C States, Lean Lazy `F2-spec-prop-v1`)

Pilot `pc` had **0/30 PPHF states**, so all 25 public-passing runs are hidden-passing safety states (the 5 states that never passed public are C by construction, 0/5 pass). `pf` therefore measures **reach (0/5 C-fails), lean-spec cost, lean-spec false alarms, and deployable blind-audit safety**; pilot conversion and detection recall are unmeasured.

| Arm (`pf`, 25 public-passing states) | Eval | Gate Checks | Gate Fired (FA) | Frontier Requested | Delivered (ITT) | Regressions (`/25`) | Full-Pilot Pass (`/30`) | Decisions | Defect Classes | Med Gross / Net (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| **`F2-replan`** (lean lazy `F2-spec-prop-v1`) | 25/25 | **24** *(1 spec AST err)* | **5/25** (`5/24` checked; `2/10` tasks) | 5 | 5/5 | **0/25** | **25/30** | `REVISE: 5` | `SPEC_MISREAD: 5` | 48.5 / 29.5 |
| **`F2-blind-pass`** (no gate) | 25/25 | 0 | N/A | 25 | **22/25** *(3 `NONE` rejected)* | **2/25** | **23/30** | `RET: 19, REV: 3` | `IMP: 19, SPE: 3` | 61.1 / 50.1 |

**Forensic findings on pilot `pf` (what actually happened on every anomaly):**

1. **Lean spec AST compilation error (`abc385_e@2108`):** Lazy authoring on `abc385_e@2108` spent 1 completed API call (`$0.0149` standard USD [`$0.014908`, `req_f694918f84a14f0eae4faeb6d6fad548`], 15.95 s ledger latency / 15.97 s `spec_author_seconds`) whose generated Python spec failed AST validation (`ValueError: Unsafe attribute: __getitem__`), leaving `@2108` unchecked (`gate_checks = 0`, silent pass). On `@2109`, a fresh lazy draw compiled cleanly (`$0.0136` [`$0.013568`]) and was reused on `@2110`—so 10 pilot tasks required **11 `F2-spec-prop-v1` API calls** (`$0.1536` [`$0.153572`] total).
2. **All 5/25 assigned (5/24 checked) `F2-replan` false alarms stemmed from two flawed task-level `POST-3` specifications—with 0/25 observed regressions:**
   * **`abc383_d` (`@2108`, `@2109`, `@2110` — 3/3 seeds fired `POST-3`):** Low-effort `F2-spec-prop-v1` authored a mathematically wrong `POST-3` expecting `3` at `N = 255` (forgetting $225 = 3^2 \cdot 5^2$ also has 9 divisors; true answer `4`). On all 3 seeds, `gpt-6.2-sol` explicitly wrote that `POST-3` was wrong and the candidate's output `4` was right—and simultaneously noted that `plan-v1`'s fourth-root bound was wrong (`"Correct the plan, not the candidate's logic"`). All 3 runs still passed 40/40 (`@2108` and `@2109` submitted; `@2110` hit `action_limit` at `act = 20` with the 40/40 file intact).
   * **`abc385_e` (`@2109`, `@2110` — 2/2 checked seeds fired `POST-3`):** `POST-3` erroneously required `0` deletions on the 4-vertex path `1–3–2–4` (no positive integers satisfy $1 + x(1 + y) = 4$; true answer `1`). On both seeds, `gpt-6.2-sol` wrote that the spec was wrong (`"POST-3 incorrectly requires zero deletions... Keep the candidate unchanged"`) and both runs submitted 40/40 at `act = 6`.
   * Because `F2-replan-v2`'s taxonomy lacks a `SPEC_BUG` or `NONE` class, the frontier emitted `REVISE / SPEC_MISREAD` on all 5/5 false alarms.
   * **A5 safety bar:** `F2-replan` **did not meet** A5's pre-stated `0 false alarms` safety threshold (5/25 assigned / 5/24 checked state-level FA across 2/10 flawed task-level specs), with **0/25 observed hidden-test regressions**.
3. **`F2-blind-pass` — 3 validator-blocked `NONE` audits and 2 observed regressions:**
   * **3 undelivered (`abc376_a@2108`, `abc376_a@2109`, `abc385_e@2108`):** The frontier found no bug and emitted `## Defect class\nNONE` (`"None — no defect found"`), which `validate_f2` rejected (`error_category = validation_failed`), leaving the passing candidate untouched (`PASS`).
   * **2 regressions (`abc380_f@2109` → `20/40`, `arc186_a@2109` → `6/40`):** Without a `NO_DEFECT` exit, the frontier wrote *"no correctness defect apparent... diverges from [plan's] representation... a timeout is not established"* (`IMPLEMENTATION / RETAIN`) and prescribed mask/bitset refactors; both runs subsequently failed hidden tests.

### 5.3 Lean Spec (`F2-spec-prop-v1`, effort=low) vs. Overnight `D2_BUNDLE_V1` (effort=medium)

| Metric | Overnight `D2_BUNDLE_V1` (`n = 9`) | FG2 Lean `F2-spec-prop-v1` (`n = 21`: 10 `f2afl` + 11 `pf`) | Observed Comparison |
|---|---:|---:|---|
| Mean API cost / authoring call (standard USD) | `$0.03023` | **`$0.01388`** *(median `$0.01409`, range `$0.0080–$0.0176`)* | **−54.1%** |
| Mean tokens (prompt / completion) | `1,018 / 2,819` | `1,057 / 1,177` *(mean reasoning: `33.2` tok)* | −58.3% comp |
| Median authoring latency | `39.2 s` (mean) | **`15.2 s`** *(mean `14.9 s`)* | **−61.2%** |
| AST compilation errors | `0/9` *(1 `bytearray` compiler fix)* | **`2/21` (9.5%)** (`abc391_d`, `abc385_e@2108`: `Unsafe attribute: __getitem__`) | Higher observed error rate |
| False-alarm rate on hidden-passing candidates | `0/32` offline, `0/5` live (`0/7` tasks) | **`5/24` checked pilot states (`5/25` assigned; `2/10` pilot tasks)** | **Higher observed false-alarm rate on the pilot** *(different gate, task set, trigger conditions, and effort)* |

---

## 6. Matched F-vs-G Contrast at Public Failure (`f2af`, `f2afl`, `g2a`)

> **Table-integrity note:** The original `reports/r-full.md` merged `f2af` and `f2afl` `F2-at-fail` runs into one column and mislabelled gate firings on public-failing C-self-recovering snapshots as "Safety FA". That defect is fixed in `fg/report_fg2.py` and `fg/economics_fg2.py`, and reproduced cleanly in the regenerated **`reports/r-full-v2.md`** (exported at `results/fg2-exploration/reports/r-full-v2.md`) and **`reports/econ-full-v2.md`**. All numbers below match `r-full-v2.md` strictly per batch and spec source. Per A6, the 2 `f2af` `F2-at-fail` runs with `bank_telemetry.status = missing_bank` (`abc399_b@2108`, `arc192_e@2108`) are **invalid** and excluded from efficacy aggregates (retained only in ledger totals).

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

Synthesizing the independent retrospective dev forensic review (`agent_reports/2026-12-02_gemini_fg2_dev_process_analysis.md`) with our pilot forensics (note these are observed package contrasts and retrospective process assessments, not causal ablations):

1. **Observed frontier-recipe contrasts (`F2-replan` 6/8 vs historical `F-property` 1/8 and `F2-sham` 0/8; `G2-replan` 10/13 vs `G2-sham` 2/13):**
   * Four concrete features in the v1/v2 prompt package coincide with higher repair conversion on `qwen3.5:9b`: (a) **line-numbered localization (`L##`)**, (b) **explicit `DELETE L##–L##` removal orders**, (c) **direct-net-effect concrete steps** (e.g., *"leave `expected` unchanged"*), and (d) **full-program review against `plan-v1`**, which surfaced co-occurring bugs not exposed by the single violated property (`abc394_f@2108`, `abc398_g@2110`).
   * In the retrospective forensic review of `f2s1` (`2026-12-02_gemini_fg2_dev_process_analysis.md`), the reviewer assessed frontier diagnoses as accurate on **8/8 `F2-replan` and 9/9 `F2-oracle-replan`** triggered states, and attributed the non-rescues to **9B transcription / code-inertia / budget limits** (e.g., ignoring `DELETE` on `abc394_f@2110`, missing Bug 2 on `abc394_f@2111`, hitting pre-exhausted `RepairLimit` on `abc394_f@2110`, or submitting after `case1.in` printed `5` because `single_intervention=True` disabled local gate re-checking).
2. **Observed failure modes in upfront `C2` (`g2a` and pilot `pc2`):**
   * Rather than plan length (C2 plans are ~200–395 words, shorter than `plan-v1` + review), forensic inspection observed **three trajectory failure modes**: (a) **absence of a mid-run recovery checkpoint** after a call-1 coding typo (`arc192_e` 18 identical writes without re-testing, `abc394_e` 17 writes, `abc397_b` 8 writes); (b) **unmitigated upfront plan flaws/over-complexity** (`abc398_g` wrong `C2-direct` plan ignoring singletons; `abc389_g` $O(N^6)$ Newton interpolation; `abc382_f` 0/3 pilot); and (c) **call-0 4,096-token derivation overflows** ending 4 hard runs at `act = 0` (`missing_submission`: `arc194_c`, `abc380_g@2110`, `arc186_a@2108`, `arc186_a@2110`).
3. **Decision & defect-class behavior (and factual correction to `G2_ANALYSIS.md`):**
   * Direct packet inspection (`2026-12-02_gemini_fg2_dev_process_analysis.md §3.3`) corrected a factual error in `G2_ANALYSIS.md`: `plan-v1` **did** already state the core formulas on `arc190_d`, `arc192_e`, and `arc196_a` (the candidates had concrete coding bugs). Thus 10/11 dev G2 states and 9/9 dev F2 states were assessed as `IMPLEMENTATION / RETAIN` (only `arc194_c` had an underspecified Step 5), matching the 100% `RETAIN` rate observed on dev.
   * On `G2-refresh`, withholding candidate code meant the frontier labelled 7/11 dev and 10/15 pilot states `INCOMPLETE_GUIDANCE / REVISE`—confounding the field with evidence visibility.
   * On pilot `abc383_d` (**one faulty-plan task**, where `plan-v1` used $N^{1/4}$ instead of $N^{1/2}$), `G2-replan` emitted non-`RETAIN` decisions on **3/3 seeds** (`REPLACE/ALGORITHMIC` ×2, `REVISE/SPEC_MISREAD` ×1). Because `abc383_d` passed under live C on all three seeds (self-recovered), its revisions represent a single plan-defect case and do not explain the five rescues.
   * **Missing `NONE` / `SPEC_BUG` class:** In post-pass audits (`F2-blind-pass`, `F2-replan` false alarms), omitting a `NONE` / `KEEP` / `SPEC_BUG` class coincided with **both** validator rejections (3/25 `F2-blind-pass` runs) **and** cosmetic refactors followed by regressions on already-passing code (1/5 dev, 2/25 pilot).
4. **Observed regression patterns across all arms:**
   * **Zero observed regressions** in `G2-replan` (0/13 across dev+pilot) and `F2-replan` (0/30 across dev+pilot), though `G2-replan` showed one dev partial-credit drop via **code-anchoring** on `abc394_e@2109` (`14 → 9/40`, telling 9B to keep its broken state dict while clean-slate `G2-refresh` passed 40/40).
   * **`G2-refresh` regression (`abc397_b@2108`, 16/40):** omitted the direct-net-effect rule (absent from v1 `G2-refresh`).
   * **`G2-sham` regressions (1/3 dev, 3/10 pilot):** interrupting a self-recovering trajectory with a content-free rewrite cue coincided with dropped imports (`abc393_f@2109`) or looping (`abc380_g@2109`, `abc383_d@2109/2110`).
   * **`F2-blind-pass` regressions (1/5 dev, 2/25 pilot):** non-essential dead-code / representation refactors on already-passing candidates (`abc387_f@2110`, `abc380_f@2109`, `arc186_a@2109`).

---

## 8. Economics, Latency & Ledger Reconciliation

All dollar figures are **token-derived standard USD** from `gpt-6.2-sol` actual completed usage (not provider invoices). Replays count `$0.00` in new spend while retaining historical artifact cost in `Cold $/att` and `Amort $/att` so caching never makes an unseen problem appear artificially cheaper. Latencies are computed **per run first**, then summarized (median and mean). Measured per-attempt gross latency and reconstructed cold latency (which adds upfront `plan-v1` / pre-authored spec time) answer different questions and are reported separately.

### 8.1 Pilot Cohort Economics — Full 30-Attempt Population vs. Triggered Subset (`pc`, `pg`, `pc2`, `pf`)

Because `pg` ran only on the 15 public-failing states and `pf` ran only on the 25 public-passing states (non-triggered states are live C by construction), **both** the triggered-subset view (directly from `fg.economics_fg2` / `reports/econ-full-v2.md`) and the **full 30-attempt pilot population view** are shown:

| Arm (Pilot, 10 tasks × 3 seeds = 30 attempts) | Full-Pilot Passes | Mid Calls (`/30`) | **Full-Pilot Cold $/att** | **Full-Pilot Amort $/att** *(3 seeds, actual pop. spend)* | **Full-Pilot Cold $/pass** | **Full-Pilot Amort $/pass** *(actual pop. spend)* | Triggered-Subset Cold / Amort $/att (`n`) | Triggered Med Gross / Cold / Net (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Live C (`pc`)** | 25/30 | 0/30 | `$0.0097` | `$0.0032` | `$0.0116` | `$0.0039` | `$0.0097 / $0.0032` (`30`) | 44.3 / 71.6 / 44.3 |
| **`C2-direct` (`pc2`)** | 20/30 | 0/30 | `$0.0086` | `$0.0029` | `$0.0129` | `$0.0043` | `$0.0086 / $0.0029` (`30`) | 44.4 / 55.1 / 44.4 |
| **`G2-replan` (`pg` + C)** | **30/30** | 15/30 | **`$0.0166`** | **`$0.0101`** | **`$0.0166`** | **`$0.0101`** | `$0.0246 / $0.0174` (`15`) | 51.8 / 85.3 / 45.8 |
| **`G2-refresh` (`pg` + C)** | 27/30 | 15/30 *(7 unique)* | `$0.0154` | `$0.0089` *(`$0.0060` task-reuse)* | `$0.0171` | `$0.0099` *(`$0.0066`)* | `$0.0222 / $0.0149` (`15`) | 55.3 / 90.8 / 51.7 |
| **`G2-sham` (`pg` + C)** | 24/30 | 0/30 | `$0.0097` | `$0.0032` | `$0.0121` | `$0.0040` | `$0.0109 / $0.0036` (`15`) | 83.0 / 113.4 / 83.0 |
| **`F2-replan` (`pf` + C)** *(lean lazy)* | 25/30 | 5/30 *(+11 specs)* | **`$0.0234`** *(`$0.0229` excl. AST err)* | **`$0.0105`** *(`$0.0100` excl. AST; `$0.0092`/`$0.0091` mech. 1/3)* | **`$0.0281`** *(`$0.0275`)* | **`$0.0126`** *(`$0.0120`; `$0.0111`/`$0.0109`)* | `$0.0262 / $0.0104` (`25`) | 48.5 / 81.7 / 29.5 |
| **`F2-blind-pass` (`pf` + C)** | 23/30 | 25/30 | `$0.0212` | `$0.0147` | `$0.0276` | `$0.0192` | `$0.0235 / $0.0170` (`25`) | 61.1 / 91.8 / 50.1 |

*(Amortization policy disclosures: For **`G2-refresh`**, the primary amortized row conservatively prices each replayed call per triggered attempt (`$0.00890/att`, `$0.00989/pass`); applying an explicit task-reuse denominator—10 `plan-v1`s `$0.097014` + 7 actually authored unique refresh artifacts `$0.081594` = `$0.178608` across 30 attempts—yields **`$0.00595/att` (`$0.00662/pass`)**, noting that this reuse correlates outcomes across seeds sharing one of those 7 frontier draws. For **`F2-replan`**, the amortized decision vs historical B (`$0.01028/att`) is **sensitive to amortization policy assumptions**, documented in full per-state detail in §8.1.1 below.)*

#### 8.1.1 Pilot `F2-replan` Per-State Cost Calculation & Amortization Policy Breakdown

All dollar inputs come directly from canonical `api-ledger-fg2.json` rows and reproduce `reports/econ-full-v2.md` § Pilot `F2-replan`:
* **10 `plan-v1`s:** `$0.097014` (paid once per task under actual 3-seed spend; `3× = $0.291042` across 30 cold attempts).
* **10 compiled `F2-spec-prop-v1` calls:** `$0.138664` (24 compiled-spec state uses across the 25 public-passing runs sum to `$0.330742` cold).
* **1 AST-error `F2-spec-prop-v1` call (`abc385_e@2108`, `req_f694918f84a14f0eae4faeb6d6fad548`):** **`$0.014908`** (`ValueError: Unsafe attribute: __getitem__`; replaced by compiled `$0.013568` call on `abc385_e@2109`, reused on `@2110`; total 11 pilot spec calls = `$0.153572`).
* **5 `F2-replan-v2` augmentation calls (false alarms on `abc383_d@2108/2109/2110` and `abc385_e@2109/2110`):** `$0.012440 + $0.016650 + $0.012802 + $0.011036 + $0.011794 =` **`$0.064722`**.

| Policy / Amortization Assumption (Pilot `F2-replan`, 30 states, 25 passes) | Total USD (30 states) | `$/attempt` (`/30`) | `$/pass` (`/25`) | Notes on Denominator / Treatment |
|---|---:|---:|---:|---|
| **Cold single-attempt (incl. `@2108` AST-error spec)** | `$0.701414` | **`$0.02338`** | **`$0.02806`** | Every public-passing run pays full `plan-v1` + its spec call (`@2108` pays `$0.014908`; `@2109`/`@2110` pay `$0.013568`) + mid-run aug |
| Cold single-attempt (excl. `@2108` AST-error spec) | `$0.686506` | `$0.02288` | `$0.02746` | Same, setting `abc385_e@2108` spec = `$0` (matches pre-fix `compute_run_economics`) |
| **Actual 3-seed pilot spend (incl. 11th AST-error spec)** | **`$0.315308`** | **`$0.01051`** | **`$0.01261`** | Exact ledger spend: 10 plans `$0.097014` + 11 specs `$0.153572` + 5 augs `$0.064722` *(exceeds B's `$0.01028`)* |
| Actual 3-seed pilot spend (excl. 11th AST-error spec) | `$0.300400` | `$0.01001` | `$0.01202` | Excludes `$0.014908` AST-error call: 10 plans + 10 compiled specs + 5 augs |
| Mechanical per-run `upfront/3 + mid` (incl. `@2108` AST err) | `$0.276950` | `$0.00923` | `$0.01108` | Each run pays `1/3` of its own upfront artifacts; 5 non-public-passing C runs pay `$0` spec share (dropping `5/3` spec shares) |
| Mechanical per-run `upfront/3 + mid` (excl. `@2108` AST err) | `$0.271981` | `$0.00907` | `$0.01088` | Pre-fix raw helper (omits `@2108` AST-error call and drops `5/3` spec shares on non-passing C runs) |

| Pilot State (`n = 30`) | Source | Spec Status | Pass | `plan-v1` $ | Compiled Spec $ | Failed Spec $ | Mid-Run $ | Cold $ | Mech. `1/3` Amort $ |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `abc376_a@2108` / `@2109` / `@2110` | `pf` ×3 | `authored_lazy` / `reused` ×2 | PASS ×3 | `$0.004700` | `$0.013424` | `$0.000000` | `$0.000000` | `$0.018124` | `$0.006041` |
| `abc376_c@2108` / `@2109` | `pf` ×2 | `authored_lazy` / `reused` | PASS ×2 | `$0.008212` | `$0.014696` | `$0.000000` | `$0.000000` | `$0.022908` | `$0.007636` |
| `abc376_c@2110` | `pc (C)` | `no_public_pass_C` | FAIL | `$0.008212` | `$0.000000` | `$0.000000` | `$0.000000` | `$0.008212` | `$0.002737` |
| `abc379_c@2108` / `@2109` | `pc (C)` ×2 | `no_public_pass_C` | FAIL ×2 | `$0.008290` | `$0.000000` | `$0.000000` | `$0.000000` | `$0.008290` | `$0.002763` |
| `abc379_c@2110` | `pf` | `authored_lazy` | PASS | `$0.008290` | `$0.013954` | `$0.000000` | `$0.000000` | `$0.022244` | `$0.007415` |
| `abc380_f@2108` | `pc (C)` | `no_public_pass_C` | FAIL | `$0.011330` | `$0.000000` | `$0.000000` | `$0.000000` | `$0.011330` | `$0.003777` |
| `abc380_f@2109` / `@2110` | `pf` ×2 | `authored_lazy` / `reused` | PASS ×2 | `$0.011330` | `$0.013564` | `$0.000000` | `$0.000000` | `$0.024894` | `$0.008298` |
| `abc380_g@2108` / `@2109` | `pf` ×2 | `authored_lazy` / `reused` | PASS ×2 | `$0.010610` | `$0.015514` | `$0.000000` | `$0.000000` | `$0.026124` | `$0.008708` |
| `abc380_g@2110` | `pc (C)` | `no_public_pass_C` | FAIL | `$0.010610` | `$0.000000` | `$0.000000` | `$0.000000` | `$0.010610` | `$0.003537` |
| `abc382_f@2108` / `@2109` / `@2110` | `pf` ×3 | `authored_lazy` / `reused` ×2 | PASS ×3 | `$0.012568` | `$0.017082` | `$0.000000` | `$0.000000` | `$0.029650` | `$0.009883` |
| `abc383_d@2108` | `pf` | `authored_lazy` (FA `POST-3`) | PASS | `$0.010822` | `$0.009486` | `$0.000000` | `$0.012440` | `$0.032748` | `$0.019209` |
| `abc383_d@2109` | `pf` | `reused` (FA `POST-3`) | PASS | `$0.010822` | `$0.009486` | `$0.000000` | `$0.016650` | `$0.036958` | `$0.023419` |
| `abc383_d@2110` | `pf` | `reused` (FA `POST-3`) | PASS | `$0.010822` | `$0.009486` | `$0.000000` | `$0.012802` | `$0.033110` | `$0.019571` |
| `abc384_b@2108` / `@2109` / `@2110` | `pf` ×3 | `authored_lazy` / `reused` ×2 | PASS ×3 | `$0.006004` | `$0.014188` | `$0.000000` | `$0.000000` | `$0.020192` | `$0.006731` |
| **`abc385_e@2108`** | **`pf`** | **`ast_error_spec` (`__getitem__`)** | **PASS** | **`$0.008814`** | **`$0.000000`** | **`$0.014908`** | **`$0.000000`** | **`$0.023722`** | **`$0.007907`** |
| **`abc385_e@2109`** | **`pf`** | **`authored_lazy` (replacement; FA)** | **PASS** | **`$0.008814`** | **`$0.013568`** | **`$0.000000`** | **`$0.011036`** | **`$0.033418`** | **`$0.018497`** |
| `abc385_e@2110` | `pf` | `reused` (FA `POST-3`) | PASS | `$0.008814` | `$0.013568` | `$0.000000` | `$0.011794` | `$0.034176` | `$0.019255` |
| `arc186_a@2108` / `@2109` / `@2110` | `pf` ×3 | `authored_lazy` / `reused` ×2 | PASS ×3 | `$0.015664` | `$0.013188` | `$0.000000` | `$0.000000` | `$0.028852` | `$0.009617` |
| **30-State Sum** | **25 `pf` + 5 `pc`** | **10 compiled + 1 AST err** | **25/30** | **`$0.291042`** *(10 unique: `$0.097014`)* | **`$0.330742`** *(10 unique: `$0.138664`)* | **`$0.014908`** | **`$0.064722`** | **`$0.701414`** | **`$0.276950`** |

*(Each grouped multi-seed row shows per-state identical values; the full ungrouped 30-row table is emitted identically in `reports/econ-full-v2.md` and `results/fg2-exploration/economics.json`.)*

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
| `f2af` `F2-at-fail` *(valid D2 banks only)* | 3 | 1 | `$0.0679` | `$0.0326` | `$0.2037` | `$0.0979` | 3.00 | 1.00 | 83.3 / 142.9 / 70.3 | 9.3 / 2.8 / 0.0 |
| `f2afl` `F2-at-fail` *(lean lazy, incl. `abc391_d` AST err)* | 11 | 8 | `$0.0400` | `$0.0221` | `$0.0550` | `$0.0304` | 3.00 | 1.00 | 74.9 / 88.8 / 44.9 | 7.6 / 2.5 / 18.6 |

### 8.3 Historical Context Only (Unmatched Cohort — `fg/docs/03_RESULTS.md §5`)

> **Not matched to FG2 dev or pilot tasks.** Official B and C figures come from `final-main` (60 tasks × 3 seeds = 180 attempts, same frontier API `gpt-6.2-sol`) and provide scale context only.

| Reference (Historical / Unmatched) | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Req/att | Med Gross Cold (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Official B (`final-main`, cached prefix) | 174/180 *(174/174 excl. two judge-artifact tasks)* | `$0.0103` | `$0.0103` | `$0.0106` | `$0.0106` | 3.17 | `12.0 s` |
| Official C (`final-main`) | 129/180 | `$0.0095` | `$0.0032` | `$0.0133` | `$0.0044` | 1.00 | — |

**Observed historical comparison:** Because official `B` was run on a different cohort (`final-main`), this is a descriptive cost/latency comparison only—establishing equal accuracy or Pareto ordering requires matched new tasks. Historically, `B` solved `174/174` attempts after excluding two judge-artifact tasks (removing six attempts) at `$0.0103`/attempt both cold and amortized and `12.0 s` median end-to-end latency. On the separate 10-task pilot, `G2-replan` achieved `30/30` while keeping code generation on local 9B hardware: its **cold single-problem API cost** was higher (`$0.0166` vs `$0.0103`), its **3-seed amortized API cost** was similar (`$0.0101`/att), its **measured per-attempt gross latency** was `51.8 s` median on triggered runs (`44.3 s` median on `pc`), and its **reconstructed cold latency** (adding upfront `plan-v1` authoring time) was `85.3 s` median on triggered runs. As an illustrative scenario—requiring assumptions about judge behavior, task mix, and per-call cost—applying `final-main`'s 21.7% public-failure trigger rate (versus the pilot's 50% hard-heavy trigger rate) would project `~$0.0062`/attempt 3-seed amortized API cost.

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
| **H-F1 (conversion):** Frontier interpretation converts spec violations better than raw witness delivery (`F-property` 1/8). | **Cleared dev screen (conditional on selected D2 firings)** | `F2-replan` **6/8** (`F2-oracle-replan` **7/9**) vs concurrent `F2-sham` **0/8** and historical overnight `F-property` **1/8** (different policy and timing), with **0/5** safety regressions—clearing `F2_DESIGN.md §7.2`'s dev screen. *Limits:* `n = 8` across 4 unique tasks, reused `D2_BUNDLE_V1` banks, and 0 pilot PPHF states so pilot conversion and recall are unmeasured. |
| **H-F2 (evidence form):** Violated property + counterexample > bare counterexample > blind code review at same trigger. | **Did not meet the screen (predicted ordering absent on this cohort)** | `F2-replan` (**6/8**) tied `F2-blind` (**6/8**) and trailed `F2-example` (**7/8**). In retrospective forensic review (`2026-12-02_gemini_fg2_dev_process_analysis.md`), `F2-blind` was assessed as identifying the same defects and line locations on **8/8** states from static code reading against `plan-v1`. *Limits:* all 4 dev tasks had sound `plan-v1`s; evidence content could still matter when `plan-v1` itself is wrong. |
| **H-F3a (cold economics):** Lazy lean F2 cuts cold single-problem cost to `≤ B` (`$0.0103`). | **Did not meet the screen (missed cold threshold)** | Full-pilot cold cost for lean lazy `F2-replan` was **`$0.0234`/att** incl. `abc385_e@2108`'s AST-error spec (`$0.0229`/att excl. it; `$0.0262`/att on the 25 public-passing runs)—more than **2×** historical B (`$0.0103`). C's `$0.0097` `plan-v1` alone consumes ~94% of B's cold budget. |
| **H-F3b (3-seed amortized economics):** Lazy lean F2 cuts 3-seed amortized cost to `≤ B` (`$0.0103`) without losing detection/safety. | **Did not meet the screen (failed false-alarm criterion; amortized cost sensitive to policy assumptions)** | Lean spec authoring cut unit cost (`$0.01388`/call `≤ $0.015`, −54.1% vs `D2_BUNDLE_V1`), but full-pilot 3-seed amortized cost is **`$0.0105`/att** by actual pilot spend incl. the 11th AST-error spec (`$0.0100`/att excl. it; `$0.0092`/`$0.0091`/att under mechanical per-run `upfront/3` amortization—§8.1.1). Crucially, `F2-spec-prop-v1` failed the `0` false-alarm bar with **5/25 assigned / 5/24 checked false alarms** (from 2 flawed task-level specs) plus **2/21 AST compilation errors**, and pilot PPHF recall was unmeasured (0 PPHF). |
| **H-G1 (grounding):** Execution-conditioned augmentation adds value beyond blind refresh and C2. | **Cleared pilot screen as an observed v1 package contrast (inconclusive as an evidence-only ablation)** | On the 10-task pilot (`pg`), `G2-replan` rescued **5/5** with **0/10** observed regressions on eligible C-pass states vs `G2-refresh` **2/5** (`0/10` reg), `G2-sham` **2/5** (`3/10` reg), and `C2-direct` **3/5** (`8/25` reg). On dev (`g2a`), `G2-replan` (5/8, 0/3 reg) beat `C2-direct` (2/8) and `C2-refined` (3/8) with fewer regressions than `G2-refresh` (5/8, 1/3 reg). *Limits:* pilot `n = 5` C-fails; v1 `G2-replan` vs `G2-refresh` mixes evidence, framing, and 15 vs 7 frontier draws (`G2_DESIGN.md §2.5`); no population safety or independent-seed inference. |
| **H-G2 (decision quality):** `REVISE`/`REPLACE` are used when warranted (vs overnight 19/19 `RETAIN`). | **Inconclusive (`n = 1` faulty-plan task)** | Dev had 0/11 algorithmically wrong `plan-v1`s (11/11 `RETAIN` in `G2-replan`). On the pilot, `abc383_d`'s `plan-v1` had a real $N^{1/4}$ math bug, and `G2-replan` emitted **`REPLACE` ×2 and `REVISE` ×1** (3/3 pass). However, `abc383_d` is one plan defect and passed under live C on all 3 seeds (so its revisions cannot explain the 5 rescues), `n = 1` task is too small for calibration claims, and the taxonomy lacks a `NONE`/`SPEC_BUG` class. |
| **H-G3 (safety):** Selectivity/timing rules reduce regressions on C-recovering runs. | **Untested as a timing effect (`defer` not run live)** | Strict `G2-replan` observed `0/3` dev + `0/10` pilot = **0/13** regressions vs `1/3` overnight `G-replan` and `4/13` `G2-sham`. However, `G2-defer-replan` (1-retry deferral + stall guard) and `G2x-replan` were implemented and unit-tested but not run live, so timing-selectivity's incremental safety/cost effect remains untested. |
| **H-C2 (upfront control):** Stronger upfront plan (`C2-direct`/`C2-refined`) captures most of G's benefit. | **Did not meet the screen (net loss for tested upfront recipe)** | Dev: `C2-direct` **2/8** (0/3 reg), `C2-refined` **3/8** (1/3 reg) vs `G2-replan` **5/8** (0/3 reg). Pilot: `C2-direct` **3/5** rescues with **8/25 regressions** (net `20/30` vs live C `25/30`, including 3 zero-action `missing_submission` errors). This reflects the tested upfront recipe on this cohort and supports no broad conclusion about stronger plans in general. |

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
* **Primary endpoints:** Paired rescue rate, regression rate, net pass rate (preferring paired task-clustered inference / task-level cluster bootstrap and power calculation based on eligible discordances rather than ordinary seed-level McNemar, which treats clustered seeds as independent; Holm correction across arms; predefine active vs. inactive delivery), cold & 3-seed amortized USD/attempt and USD/pass, and per-run measured gross vs. reconstructed cold/net latency. Any modified F gate or blind-pass arm with abstention remains a candidate requiring a new live screen on both PPHF and safety states before confirmatory use.
* **Estimated expected API usage (30 tasks × 3 seeds = 90 attempts, `gpt-6.2-sol`; Option F-A baseline — expected usage, NOT a reservation bound):**
  * `plan-v1`: 30 calls (`~$0.30` std).
  * `B` (live matched, ~3.2 calls/att): ~288 calls (`~$0.95` std).
  * `G2-replan` strict + `G2-defer` + `G2-refresh-v2` (~30% trigger rate on medium/hard-heavy pool ≈ 27 strict, ~16 defer, ~15 unique refresh — note 15 unique refresh calls presuppose a frozen per-task reuse policy): ~58 calls (`~$0.80` std).
  * **Option F-A** (22 medium/hard specs at `~$0.025` + ~8 triggered augs): ~30 calls (`~$0.65` std). *(Alternative **Option F-B**, zero-bank `F2-blind-pass-noop` on medium/hard: every eligible public pass can request a review, so ~50–66 calls ≈ `$0.65–$0.90` std instead of F-A's ~30 calls, raising total expected calls to ~426–442.)*
  * **Expected usage total (Option F-A):** **~406 requests**, **~$2.70 standard USD** (**~$16.20 conservative**). Ledger reservation caps must add headroom above expected usage for per-task spread, B step/call caps, max in-flight reservation, and the chosen F option (e.g., **≥ 475–500 requests / $30 conservative**).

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
