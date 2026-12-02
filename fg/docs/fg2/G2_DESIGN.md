# FG2 Design Specification: Condition G2 (Diagnosis-Driven Plan Augmentation) & C2 Controls

**Owner:** Condition G2 + C2 (`fg/g2_replan.py`, `fg/c2_plans.py`, `fg/plan_g2.py`, delimited hooks in `fg/runner_fg.py`).
**Claim boundary:** G2 uses **ordinary execution evidence and natural-language diagnosis ONLY** (public-test results, failing public case I/O/stderr, timings, static facts, and in-session attempt history). It never generates, stores, or runs executable behavioral specs, contracts, or bounded oracles (which belong exclusively to Condition F2). Hidden tests, hidden expected outputs, reference programs, and task-specific knowledge never enter any prompt or packet.

---

## 1. Literature Grounding

Every mechanism in G2 and C2 addresses a concrete failure observed in `G2_ANALYSIS.md` and is anchored in the code-repair and planning literature:

1. **Translation error from abstract upfront plans (PlanSearch — Wang et al., ICLR 2025, `papers/planning frontier paper.pdf`, §3.2 & §4.3.3):** PlanSearch defines our Condition C (`plan-v1`) paradigm and documents *translation error* when models fail to translate high-level prose observations into exact code. Overnight `arc190_d`, `arc192_e`, and `arc196_a` were pure translation-error failures: `plan-v1` had the right strategy but omitted explicit recurrences and edge-case formulas. This motivates both (a) classifying abstract plans honestly as `INCOMPLETE_GUIDANCE` + `REVISE` in G2 and (b) building clean upfront controls **`C2-refined`** and **`C2-direct`** to test how much of G's gain is simply eliminating upfront translation error (**H-C2**).
2. **Feedback quality as the repair bottleneck ("Is Self-Repair a Silver Bullet?" — Olausson et al., ICLR 2024, arXiv:2306.09896; cited in `papers/2310.01831v2.pdf`):** Shows that iterative self-repair by weaker coding models fails unless external feedback provides high-quality, localized error explanations — directly explaining why `G-sham` (1/8) and `C+LB` (1/8) stalled even when `qwen3.5:9b` verbally noticed the bug.
3. **Correctness before performance (CUDAnalyst — Chong et al., ICML 2026 / PMLR 306, `papers/chong26b.pdf`, Appendix E.2 CuGEdit Principle 2):** Explicitly separates structured execution evidence from repair decisions and prescribes fixing correctness *before* introducing performance optimizations. Overnight `G-replan` violated this on `abc389_g@2108` by marking 5/6 steps `(FIX)` and bundling byte-packed big-integer optimizations into a WA fix, overwhelming 9B. G2 enforces a hard **correctness-first** rule: on WA/RE/CE, fix correctness only; optimize complexity/speed only for TLE or clear asymptotic overflow.
4. **Line-level localization & execution-trace grounding (LDB — Zhong et al., ACL 2024, arXiv:2402.16906; Self-Debugging — Chen et al., ICLR 2024, arXiv:2304.05128):** Grounding explanations in concrete failing test inputs/outputs and localizing defects to specific code blocks/lines substantially outperforms whole-file generic feedback. G2 therefore supplies **line-numbered source (`L001: ...`)** and **individually size-capped failing-case fields** (`input`, `expected`, `actual`, `stderr`, `exit_code`, `time_s`) and requires explicit `DELETE` instructions for leftover buggy constructs (solving `abc398_g@2108` and `@2109`).
5. **Episodic attempt memory (Reflexion — Shinn et al., NeurIPS 2023, arXiv:2303.11366):** Recording compact episodic history of failed hypotheses prevents agents from repeating identical failing edits. G2 injects a deterministic `ATTEMPT HISTORY IN THIS SESSION` block (tested hashes, verdicts, passed/total counts, unchanged-candidate flags, and any prior review decision/defect) so the reviewer knows what was already tried.
6. **Intrinsic refinement vs. tool-grounded critique (Self-Refine — Madaan et al., NeurIPS 2023, arXiv:2303.17651; CRITIC — Gou et al., ICLR 2024, arXiv:2305.11738):** Separates feedback-blind plan refinement (`C2-refined`, `G2-refresh`) from external execution-grounded critique (`G2-replan`, `C2+G2`), framing **H-G1** sharply: execution feedback should rescue candidate-specific bugs (like `abc398_g`) that feedback-blind refinement cannot anticipate.
7. **Structured upfront vs. iterative planning (MapCoder — Islam et al., ACL 2024, arXiv:2405.11403; CodeChain — Le et al., ICLR 2024, arXiv:2310.08992; AlphaCodium — Ridnik et al., 2024, arXiv:2401.08500):** Motivates contrasting single-pass concrete upfront planning (`C2-direct`) and two-stage upfront refinement (`C2-refined`) against public-test-driven mid-run replanning (`G2-replan`, `G2x-replan`) — while keeping AI-generated extra tests strictly outside G2 (in F2).

---

## 2. Condition G2 Architecture (`fg/g2_replan.py`)

### 2.1 Structured, Size-Capped Execution Evidence Packet
Every non-`refresh` G2 call (`G2-replan-v1`, `G2-diagnosis-v1`) receives an untrusted-data packet wrapped in fresh per-call `<<<DATA-<nonce> ...>>>` markers:

1. **Problem statement** + **`SUBMISSION CONTRACT`** + **Original implementation plan** (`plan-v1`, or the C2 plan in `C2+G2` runs).
2. **Line-numbered candidate program (`L001:`, `L002:`, ...)**, clipped head+tail at `MAX_PROGRAM_CHARS = 16000`.
3. **Structured public failure evidence** (`extract_structured_failure`), parsed directly from `result['first_failure']` and `result['cases']` (with regex fallback on `result['report']`), with independent per-field caps:
   * Header: status, passed/total, first failing case name, verdict (`WA`/`RE`/`TLE`/`CE`), runtime vs. time limit, non-zero exit code, note.
   * `FAILING PUBLIC INPUT` (`MAX_INPUT_CHARS = 1500`)
   * `EXPECTED PUBLIC OUTPUT` (`MAX_EXPECTED_CHARS = 1000`)
   * `ACTUAL PROGRAM OUTPUT` (`MAX_ACTUAL_CHARS = 1000`)
   * `STDERR / ERROR TRACEBACK` (`MAX_STDERR_CHARS = 1500`, tail-preserved so Python tracebacks stay intact)
4. **Per-case public results table** (every public case's verdict, runtime, and non-zero exit code).
5. **Attempt history in this session** (`format_attempt_history`): chronological list of prior public-test attempts (`action`, short sha256, status, verdict, passed/total, `UNCHANGED candidate` flag) plus any prior G2 review summary (`decision`, `defect_class`, `trigger_verdict`, `sha`) for multi-intervention arms.
6. **Static facts & trajectory telemetry** (`static_and_telemetry`): deterministic code/comment line counts, loop nesting, recursion flags, **explicit `HIGH COMMENT BLOAT` alert** (when `comment_lines >= 40` and `comment_lines > code_lines`, directly addressing `arc194_c@2108`), count of prior 4,096-token `length`-stop truncations & `FormatError`s, and approximate local prompt tokens vs. the 16,384-token context limit (`HIGH CONTEXT PRESSURE` at $\ge 65\%$).
7. **Local budget**: actions used/left, repair groups used/left, remaining coding seconds, and review index (`#1` or `#2`).

**Strict isolation of `G2-refresh-v1`:** Receives ONLY `(statement, SUBMISSION_CONTRACT, original plan)`. Never receives candidate source, test report, attempt history, or telemetry; its cache `binding_key` hashes ONLY `(prompt_id, prompt_sha256, provider_config, statement_sha256, plan_sha256)`, so it stays 100% feedback-blind and reusable across seeds of the same task.

### 2.2 Four-Class Defect Taxonomy & Unbiased Decision Calibration (H-G2)
To eliminate overnight's 19/19 `RETAIN` collapse and the semantic contradiction on plan-abandoning candidates (`arc194_c`, `abc399_b`), G2 requires two explicit metadata headings in order:

| `## Defect class` | Definition | Calibrated `## Decision` |
| --- | --- | --- |
| `IMPLEMENTATION` | Original plan's strategy & steps are already concrete and complete; the program has a coding bug (off-by-one, wrong operator/variable, leftover loop, runtime/syntax error) or abandoned the plan. | **`RETAIN`** *(ONLY when defect is `IMPLEMENTATION` and plan steps were already concrete)* |
| `INCOMPLETE_GUIDANCE` | Original plan's high-level strategy is sound, but one or more steps are abstract, omit an explicit formula/recurrence/edge case, or leave an ambiguous representation for a 9B model. | **`REVISE`** *(even if the algorithm name stays the same!)* |
| `SPEC_MISREAD` | Plan or program misreads a statement constraint, requirement, indexing rule, tie-breaker, or I/O format. | **`REVISE`** (localized requirement) or **`REPLACE`** (invalidates core strategy) |
| `ALGORITHMIC` | Strategy itself is mathematically wrong or asymptotically too slow for constraints. | **`REPLACE`** |

**Rendered decision header (`render_decision_line`):** Never tells a plan-abandoning program *"Your overall approach is right."* Instead:
* `RETAIN` (`IMPLEMENTATION`): *"The original plan strategy is sound, but the current program has implementation bugs or diverged from the plan: rewrite /workspace/solution.py cleanly to match the plan below, applying every (FIX) step and removing any flagged bad code."*
* `REVISE`: *"The earlier plan needed missing details or step corrections: rewrite /workspace/solution.py following the updated plan below, especially the (FIX) steps."*
* `REPLACE`: *"The previous strategy cannot work: discard the old approach and rewrite /workspace/solution.py from scratch following the new plan below."*

### 2.3 Concrete, Anti-Drift Augmented Plan Rules
`## Plan to implement now` enforces five forensic rules directly targeting overnight failures:
1. **Correctness first** (fixes `abc389_g`): on WA/RE/CE, fix correctness only; no speculative speedups or bit-packing.
2. **Explicit `DELETE` targets** (fixes `abc398_g`): name leftover buggy loops/branches by line number (`L##`) to delete.
3. **Distinct variable names** (fixes `abc394_e`): never reuse an outer unpacked variable name (especially a sentinel `None` field) as an inner loop variable.
4. **Simple expressions & direct net effects** (fixes `arc194_c` and `abc397_b`): decompose dense nested index algebra into 2–3 named scalar intermediates; state each branch's net state effect directly (never describe a no-op as two cancelling toggles).
5. **Focused `(FIX)` tags & tight word budget**: 3–7 numbered steps, 1–3 `(FIX)` tags, target `< 360` words (hard validator cap `850` words), strictly no code blocks, no shell writes, no multi-line Python `def` blocks.

**Matched procedural tail (`PROCEDURE_TAIL_V2`):** Delivered identically at the end of EVERY G2 arm (including `G2-sham`, `G2-refresh`, `G2-diagnosis`, `G2-replan`):
> *"Next: write the complete corrected program to /workspace/solution.py using a command that ONLY writes the file. Keep the code concise and free of long explanatory comments (do not derive formulas in comments). Then run python -I /public/check.py as a separate command."*

Holding `PROCEDURE_TAIL_V2` constant across all arms prevents procedural confounds while eliminating 4,096-token comment-bloat truncations.

### 2.4 Timing, Selectivity, Safety & Bounded Additional Interventions (H-G3)
Every trigger policy is **strictly bound to its own arm name** (enforced in `fg/runner_fg.py:_build_hooks`; passing a mismatched `trigger_policy` raises `ValueError`):

| Arm(s) | `trigger_policy` | Max Reviews | Firing Rule & Guards | Purpose |
| --- | --- | ---: | --- | --- |
| `G2-replan`, `G2-refresh`, `G2-diagnosis`, `G2-sham` | `strict` | 1 | Official E `qualifies(result, source)` + judged code hash present, on 1st qualifying public failure. **Budget guard:** skips if `< 2` actions left. Never retries after provider error. | Clean, strict-trigger head-to-head comparison with overnight G and across G2 controls. |
| `G2-defer-replan`, `G2-defer-sham` | `defer` | 1 | Skips immediate interruption on failure #1 (protecting ~45% 1-retry C self-recoveries per `G2_ANALYSIS.md` §5). Fires on earliest of: (a) **2nd qualifying public failure**, OR (b) **post-failure stall** (identical rewrite of `solution.py`, $\ge 2$ consecutive non-test actions after failure #1, or a post-failure `length`-stop). Budget guard: `< 2` actions left. | Selectivity/safety arm testing whether 1-retry deferral + stall guard cuts regressions & API spend without dropping stalling failures. |
| `G2x-replan` | `multi2` | 2 | Review #1 = `strict`. Review #2 fires ONLY if review #1 was delivered, candidate **changed** (`digest != last_review_candidate`), AND either **verdict class shifted** (e.g., `RE` $\to$ `WA`, fixing `abc394_e@2109`) OR $\ge 2$ post-review public failures occurred, with $\ge 3$ actions left. Packet #2 includes prior review summary. | Bounded follow-up arm for two-stage bugs and post-fix regressions. |

**Auditability (Codex overnight recommendation):** `GController2` records exact `trigger_model_call_index` (number of assistant responses prior to delivery) and `trigger_model_call_indices` on every run (`record['g']` and `record['guidance']`), suspends both `env.deadline` and `agent._start_time` during packet build + frontier wait, and caches validated artifacts under `<study>/artifacts/g2/<provider>/`.

---

## 3. Stronger-Planning Upfront Controls: C2 & C2+G2 (`fg/c2_plans.py`)

| Arm | Authoring Input | Cold Upfront API Calls | Turn-0 Delivery | Hypothesis Tested |
| --- | --- | ---: | --- | --- |
| **`C2-refined`** | `(statement, plan-v1)` via `C2-refined-v1` | 2 (`plan-v1` + refine) | **Supersedes** `plan-v1` cleanly with ONE unified concrete recipe (`## Key observations`, `## Plan to implement now`, `## Check`) using frozen `inject-v1` template — eliminating `C-R0`'s two-plan concatenation conflict. | **H-C2**: does clean upfront refinement match or beat mid-run `G2-refresh` without `C-R0`'s partial-credit regressions? |
| **`C2-direct`** | `(statement)` ONLY via `C2-direct-v1` | **1** (same as C!) | Replaces `plan-v1` directly at turn 0 via frozen `inject-v1` template. | **H-C2**: was `plan-v1`'s abstract prompt style the real bottleneck? Can 1 upfront concrete-recipe call match 2-call `C2-refined`? |
| **`C2-refined+G2-replan`** / **`C2-direct+G2-replan`** (and `+G2-refresh`/`+G2-sham`/`+G2x-replan`) | C2 upfront plan + mid-run `GController2` | 1–2 upfront + 1 only if C2 fails public | G2 receives the **actual C2 turn-0 plan** in its evidence packet when C2 fails public tests. | **H-G1 (decisive):** does execution-conditioned G2 still rescue residual failures that strong upfront C2 plans cannot prevent? |

All C2 authoring routes exclusively through `fg.ledger_fg.api_chat`, validates headings / numbered steps / no-code-blocks / word cap (`850`), and enforces strict sha256 binding (`prompt_id`, `prompt_sha256`, `statement_sha256`, `plan_v1_sha256` for refined, `text_sha256`) on load.

---

## 4. Versioned Prompt Registry & SHA-256 Hashes

Verified directly from `fg.g2_replan` and `fg.c2_plans`:

| Module & ID | SHA-256 |
| --- | --- |
| `fg.g2_replan` `G2-replan-v1` | `0a4bc7c3e8b6a7cf3d5021f414306e0014207f8c35b748db52c49ba1674d1cae` |
| `fg.g2_replan` `G2-refresh-v1` | `50a03a9546de53f03c9090acad531d150c4cad3b9b197e069f0ddd042abe6eee` |
| `fg.g2_replan` `G2-diagnosis-v1` | `356a093d82f3e6a3f14ddebd094717de5cb90340654234171bd1a03f31db1653` |
| `fg.g2_replan` delivery `replan` | `1b4fb75d44fa4880a456fe5476718bc7ef86ff142e743731612158199d3e5b3b` |
| `fg.g2_replan` delivery `refresh` | `8e4a6d47d869f6ced50dc609d0ca11200e086855443411ffb91896eecd3a21ed` |
| `fg.g2_replan` delivery `diagnosis` | `f13c8cb04ab512904edc79acc8fc436f7d9a35c4d2aeb7990ecef075649b16a0` |
| `fg.g2_replan` delivery `sham` | `12cfd6925d3f7dbd8c7158a654a4da9ec637e83fc45ab1ab2fec0865f7a9c4c6` |
| `fg.c2_plans` `C2-refined-v1` | `2a4a3f91846a3b27ebd5154581908e3f1de3f01c3d57ab4eac202fe8ecec6d7b` |
| `fg.c2_plans` `C2-direct-v1` | `2351f078c0624579140b0f6682fa04e49a0e7ed006c8a57267875e39b8fa4100` |

---

## 5. Proposed FG2 Experiment Plan, Cost Estimates & Decision Criteria

**Ledger context (`CSC2108_LEDGER_PROFILE=fg2`):** 150 requests / $15.00 conservative cap (target $\le 120$ total; 10 already spent on pilot `plan-v1`s $\implies$ **140 requests / $14.42 conservative remaining** shared across F2 and G2+C2).
**Unit cost estimates** (calibrated from overnight `gpt-6.2-sol` `effort=medium` actuals in `03_RESULTS.md` §5.1):
* `C2-direct-v1` / `C2-refined-v1`: **~$0.011–$0.013 standard** (~$0.060 conservative reservation) per unique task, cached and amortized across seeds.
* `G2-refresh-v1`: **~$0.012 standard** (~$0.060 conservative) per unique task (reused across seeds).
* `G2-replan-v1` / `G2-diagnosis-v1`: **~$0.014–$0.016 standard** (~$0.068 conservative, slightly larger structured packet) per triggered run.
* `G2-sham` / `G2-defer-sham`: **$0.000** (0 API calls).

### 5.1 Stage 1 — Core Development Matrix (Mandatory Overnight 8 G-Fail + 3 G-Safe = 11 States, 10 Unique Tasks)

**States:**
* **8 G-fail:** `abc389_g@2108`, `abc394_e@2109`, `abc398_g@2108`, `abc399_b@2108`, `arc190_d@2108`, `arc192_e@2108`, `arc194_c@2108`, `arc196_a@2110`
* **3 G-safe (mandatory):** `abc393_f@2109`, `abc397_b@2108`, `abc399_b@2109`

| Step / Arm | Local Runs | New Paid API Calls | Est. Standard USD | Est. Conservative USD |
| --- | ---: | ---: | ---: | ---: |
| Author `C2-refined` (10 unique tasks) | — | 10 | $0.12 | $0.60 |
| Author `C2-direct` (10 unique tasks) | — | 10 | $0.12 | $0.60 |
| Run `C2-refined` (8 G-fail + 3 G-safe) | 11 | 0 (uses authored) | — | — |
| Run `C2-direct` (8 G-fail + 3 G-safe) | 11 | 0 (uses authored) | — | — |
| Run `G2-replan` (8 G-fail + 3 G-safe) | 11 | 11 | $0.17 | $0.75 |
| Run `G2-refresh` (8 G-fail + 3 G-safe; `abc399_b` replayed) | 11 | 10 | $0.12 | $0.60 |
| Run `G2-sham` (8 G-fail + 3 G-safe) | 11 | 0 | $0.00 | $0.00 |
| **Stage 1 Subtotal** | **55** | **41** | **~$0.53** | **~$2.55** |

*(Optional ablation if budget permits: `G2-diagnosis` on 8 G-fail = +8 API calls, ~$0.12 std.)*

### 5.2 Stage 2 — Targeted Extensions (`C2+G2`, `G2x-replan`, `G2-defer-replan`) & Outcome-Blind Pilot

| Extension | States | Local Runs | New Paid API Calls | Est. Standard USD |
| --- | --- | ---: | ---: | ---: |
| **`C2+G2` (decisive H-G1)** | Whichever of the 8 G-fail states still fail public under the stronger Stage-1 C2 arm (est. 3–4 states) | 3–4 | 3–4 | ~$0.06 |
| **`G2x-replan` (bounded 2nd review)** | Stage-1 `G2-replan` non-passes with changed candidate (est. 2–3 states; rev #1 replays free from cache!) | 2–3 | 2–3 | ~$0.05 |
| **`G2-defer-replan` + `G2-defer-sham`** | 3 G-safe + 3 host-C 1-failure stallers (`abc399_e@2110`, `arc191_d@2112`, `arc191_d@2113`) + 2 replication seeds (`abc398_g@2109`, `arc192_e@2110`) | 16 (8+8) | 8 (defer-replan only) | ~$0.12 |
| **Outcome-blind pilot (`pilot-cohort.json`, 10 tasks @ seed 2108)** | Lead runs live C first (0 API; `plan-v1` already authored). Run `G2-replan` + `G2-refresh` + `G2-sham` ONLY on C-failing pilot states (est. 3–4 tasks) + optionally `C2-direct` on all 10 tasks | ~20 | ~6–16 | ~$0.09–$0.22 |
| **Stage 1 + Stage 2 Dev Total (excl. optional `C2-direct` pilot)** | — | **~85** | **~55–62** | **~$0.80–$0.90** |

This stays comfortably under half of the remaining 140-request / $14.42 conservative `fg2` budget, preserving ~75–85 requests for Condition F2 and shared pilot runs.

### 5.3 Pre-Declared Evaluation Criteria for Hypotheses

* **H-G1 (grounding beyond blind refresh & C2):** Supported if (a) `G2-replan` beats `G2-refresh` on the 8 G-fail cohort (especially preserving 2/2 on `abc398_g@2108,2109` and fixing `abc394_e@2109` without variable-name collision), AND (b) `C2+G2-replan` rescues $\ge 1$–2 residual states that `C2-refined`/`C2-direct` still fail on public tests (proving execution-grounded value *on top of* strong upfront plans), while `G2-sham` remains low ($\le 2/8$).
* **H-G2 (calibrated decision quality):** Supported if `REVISE` and/or `REPLACE` are actually chosen on warranted tasks (e.g., `INCOMPLETE_GUIDANCE` + `REVISE` on abstract `plan-v1` tasks `arc190_d`, `arc192_e`, `arc196_a`, `abc389_g`, vs. `IMPLEMENTATION` + `RETAIN` on `abc398_g`, `abc399_b`, `abc393_f`, `abc397_b`), eliminating overnight's 19/19 `RETAIN` collapse without hurting rescue accuracy.
* **H-G3 (safety):** Supported if `G2-replan` achieves **3/3** on `gsafe` (eliminating the `abc397_b@2108` regression) AND `G2-defer-replan` achieves **3/3** on `gsafe` while still triggering via its stall guard on the 3 host-C 1-failure stallers (`abc399_e@2110`, `arc191_d@2112`, `arc191_d@2113`) and sparing 1-retry C recoveries on the pilot.
* **H-C2 (stronger upfront planning control):** Supported if `C2-refined` and/or `C2-direct` rescue $\ge 5/8$ G-fail states with **3/3** safety on `gsafe` and eliminate `C-R0`'s partial-credit regressions on `abc398_g`/`abc394_e`/`arc194_c`. Compare 1-call `C2-direct` vs. 2-call `C2-refined` directly on both pass rate and amortized cost/attempt.
