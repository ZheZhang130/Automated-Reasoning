# FG3 Design Specification: Condition G3 (Diagnosis-Driven Plan Augmentation)

**Owner / Branch:** Condition G lead (`fg3-g-impl`), modules [`fg/g3_replan.py`](../../g3_replan.py), [`fg/g3_defer_sim.py`](../../g3_defer_sim.py), [`fg/plan_g3.py`](../../plan_g3.py), [`fg/test_g3.py`](../../test_g3.py), and delimited `# --- G3 arms ---` hooks in [`fg/runner_fg.py`](../../runner_fg.py).  
**Frozen baseline preserved:** [`fg/g2_replan.py`](../../g2_replan.py) (`G2-replan-v1`, `G2-refresh-v1`, `G2-diagnosis-v1`, `G2-sham`) is **completely untouched** (SHA-256 verified identical to FG2 freeze).  
**Claim boundary:** Condition G uses **ordinary public execution evidence and natural-language diagnosis ONLY**. It never generates, stores, or executes behavioral specification banks, contracts, or bounded oracles (Condition F). Hidden tests, hidden expected outputs, reference programs, and hidden verdicts never enter any prompt, packet, or runtime decision; hidden verdicts appear strictly in offline research cohort summaries.

---

## 1. What Changed vs. Frozen `G2-replan-v1` and Why (FG2 Evidence)

`G2-replan-v1` rescued **5/8** dev C-fails (`0/3` regressions) and **5/5** fresh pilot C-fails (`0/10` observed regressions among eligible C-pass states; 30/30 full-pilot passes vs. live C 25/30), so G3 keeps the entire proven core (**strict first-qualifying-public-failure trigger**, **line-numbered `L##` source localization**, **explicit `DELETE` orders**, **concrete direct-net-effect steps**, **correctness-first guidance**, **single coherent 3–7 step recipe**, **`PROCEDURE_TAIL_V2`**, **≤ 1 frontier call**).

Every G3 refinement below is a **targeted, testable hypothesis** motivated by a concrete FG2 forensic or audit finding — we evaluate `G3-replan` head-to-head against frozen `G2-replan` rather than assuming improvement (`00_PLAN.md §3`):

| G3 Change | Motivating FG2 Evidence / Audit Finding | Where Implemented |
|---|---|---|
| **1. Anti-anchoring & clean replacement of broken representations** | On dev `abc394_e@2109`, `G2-replan` degraded live C (`14/40 → 9/40`) by telling 9B to salvage its broken 4-tuple state dict (*"Keep ... the state-distance dictionary"*), whereas clean-slate `G2-refresh` passed `40/40`. G3 orders a full `DELETE (L##-L##)` and clean rewrite of broken/tangled data structures or state layouts while explicitly forbidding forced algorithm changes when the core strategy is valid. | `RECIPE_RULES_G3_CODE`, `DECISION_CRITERIA_G3` in `fg/g3_replan.py` |
| **2. First-class `NO_DEFECT` / `KEEP` abstention exit (zero delivery)** | FG2 lacked any no-defect exit: `F2-blind-pass` had 3/25 validator rejections on `NONE` plus 1/5 dev + 2/25 pilot regressions from cosmetic refactors, and `G2-sham` showed that even a neutral procedural cue caused **4/13 regressions** (1/3 dev, 3/10 pilot). G3 adds `NO_DEFECT` + `KEEP` delivering **nothing** to the local agent (trajectory remains byte-identical to live C). | `DEFECT_CLASSES_G3`, `DECISIONS_G3`, `validate()`, `render_body()`, `GController3.deliver()` |
| **3. Exact comparison operators & explicit bounds** | On dev `abc398_g@2108` (`G2-refresh`, `39/40`) and `abc398_g@2110` (`F2-example`, `39/40`), 9B mistranscribed prose *"1 or 2"* as `>= 1`, making the `>= 3` branch dead code. G3 requires exact operators/intervals (e.g., `1 <= k <= 2`, `x <= 2`, `0 <= i < n`) across all three G3 prompts. | `RECIPE_RULES_G3_CODE`, `RECIPE_RULES_G3_REFRESH` |
| **4. Correctness-first override + inner comprehension shadowing guard** | On `abc389_g@2108`, `plan-v1` mentioned bit-packing and `G2-replan` bundled it into a WA fix, overwhelming 9B. On `abc394_e@2109`, 9B wrote `for c in range(26): ... [(a, c) for a, c in ... if c == c]`. G3 explicitly drops optional low-level optimizations on WA/RE/CE even if `plan-v1` mentioned them, and forbids reusing enclosing loop variables inside comprehensions. | `RECIPE_RULES_G3_CODE`, `RECIPE_RULES_G3_REFRESH` |
| **5. Clean 3-level matched feedback ablation (`refresh ⊂ codeonly ⊂ replan`)** | FG2's `G2-replan` vs. `G2-refresh` was a **package contrast** (`G2_DESIGN.md §2.5`): it mixed evidence, local delivery framing, non-program recipe rules, and draw diversity (15 `G2-replan` vs. 7 task-reused `G2-refresh` draws on pilot). G3 matches output schema, recipe rules, delivery wrapper (`DELIVERY_G3_MATCHED`), budgets, and **one independent frontier draw per attempt** (binding `arm`, `seed`, and `draw_index` in `g3-cache-v1`), and adds `G3-codeonly` to separate code visibility from execution evidence. | `G3_REPLAN_V1`, `G3_CODEONLY_V1`, `G3_REFRESH_V1`, `DELIVERY_G3_MATCHED`, `binding_key()` |
| **6. Fixed `mini-swe-agent` `FormatError` / `length` telemetry & inline stall hook** | Forensic inspection of `census-arc194_c-C-s2108` and `g2a-arc194_c-G2-replan-s2108/g2/packet.json` revealed a latent FG2 bug: real `mini-swe-agent` records truncated/rejected turns as `role=='user'` with `extra.interrupt_type=='FormatError'` and `extra.response.choices[0].finish_reason=='length'`, so G2's parser silently logged `length_stops=0, format_errors=0` despite 2 actual length-stops. Additionally, `DefaultAgent.run()` skips `execute_actions()` on `FormatError`. G3 fixes `inspect_messages_telemetry()` and wires `FGAgent.add_messages()` (inside `# --- G3 arms ---`) so `G3-defer` catches a post-failure `FormatError`/length-stop inline before `RepeatedFormatError` terminates the run. | `inspect_messages_telemetry()`, `is_format_error_message()`, `GController3.observe_format_error()`, `FGAgent.add_messages()` |
| **7. Local repair-budget & time-budget guards (`check_local_budget_guard`)** | `G2` checked `actions_left >= 2` only. Inspecting `local_baseline/runner.py:77-89` shows that once `budget.repairs >= budget.repair_limit` and `not budget.repairing` after a failed public test, the very next edit to `/workspace/solution.py` immediately raises `RepairLimit` and discards the edit. G3 blocks pre-call with `no_repair_budget` (and `no_time_budget` if `deadline <= now`) so no paid call is wasted when no edit can land. | `check_local_budget_guard()`, `GController3.deliver()` |

---

## 2. Exact Arm, Packet, and Caching Matrix

All G3 frontier arms share **identical** 5-heading output schema (`## Diagnosis`, `## Defect class`, `## Decision`, `## Plan to implement now`, `## Check`), **identical** `DEFECT_CRITERIA_G3` and `DECISION_CRITERIA_G3`, **identical** `validate()` and `render_body()` logic, **identical** evidence-neutral local delivery wrapper (`DELIVERY_G3_MATCHED` + `PROCEDURE_TAIL_V2`), **identical** frozen local budgets (`20` actions / `3` repair groups / `600 s` local / `180 s` request), **≤ 1** frontier call (`gpt-6.2-sol`, `effort=medium`, `max_completion_tokens=6000`), and **one independent frontier draw per attempt** (no cross-seed artifact reuse).

### 2.1 Arm Definitions

| Arm | Runner Binding `(mode, policy)` | Trigger Policy | Frontier Prompt ID | Local Delivery Wrapper | Paid Calls | Cache Key Scope |
|---|---|---|---|---|---:|---|
| **`G3-replan`** *(G candidate, strict)* | `('replan', 'strict')` | 1st qualifying public failure | `G3-replan-v1` | `DELIVERY_G3_MATCHED` *(or none on `KEEP`)* | ≤ 1 | `g3-cache-v1` + `(arm, seed, draw_index, full messages, candidate, report, budget, history)` |
| **`G3-defer`** *(selectivity candidate)* | `('replan', 'defer')` | 2nd qualifying public failure OR post-fail-1 stall | `G3-replan-v1` | `DELIVERY_G3_MATCHED` *(or none on `KEEP`)* | ≤ 1 | `g3-cache-v1` + `(arm, seed, draw_index, full messages, candidate, report, budget, history)` |
| **`G3-codeonly`** *(code-visibility ablation)* | `('codeonly', 'strict')` | 1st qualifying public failure | `G3-codeonly-v1` | `DELIVERY_G3_MATCHED` *(or none on `KEEP`)* | ≤ 1 | `g3-cache-v1` + `(arm, seed, draw_index, full messages, candidate)` |
| **`G3-refresh`** *(feedback-free ablation)* | `('refresh', 'strict')` | 1st qualifying public failure | `G3-refresh-v1` | `DELIVERY_G3_MATCHED` *(or none on `KEEP`)* | ≤ 1 | `g3-cache-v1` + `(arm, seed, draw_index, full messages)` |
| **`G2-replan`** *(frozen v1 reference)* | `('replan', 'strict')` (`G2`) | 1st qualifying public failure | `G2-replan-v1` | `g2_replan.DELIVERY['replan']` | ≤ 1 | `g2-cache-v2` *(isolated `api-d<k>` dir if `draw_index > 1`)* |
| **`G2-sham`** *(zero-paid procedural ctrl)* | `('sham', 'strict')` (`G2`) | 1st qualifying public failure | None | `g2_replan.DELIVERY['sham']` | 0 | None |

### 2.2 Exact Packet Field Differences (`G3-refresh` ⊂ `G3-codeonly` ⊂ `G3-replan`)

Every untrusted field is wrapped in content-derived `<<<DATA-<nonce> ...>>>` markers (`sha256` of exact model-visible packet content). Provenance fields `arm`, `seed`, and `draw_index` NEVER appear in `user_message` or `nonce_basis`.

| Model-Visible Packet Section | `G3-refresh` | `G3-codeonly` | `G3-replan` / `G3-defer` |
|---|:---:|:---:|:---:|
| `PROBLEM STATEMENT` (`<<<DATA statement>>>`) | Yes | Yes | Yes |
| `SUBMISSION CONTRACT` | Yes | Yes | Yes |
| `ORIGINAL IMPLEMENTATION PLAN` (`plan-v1`, `<<<DATA plan>>>`) | Yes | Yes | Yes |
| Line-numbered candidate source (`L001:`, `L002:`, ..., clipped 16k chars) | **No** | **Yes** | **Yes** |
| `STRUCTURED PUBLIC FAILURE EVIDENCE` (status, case, verdict, runtime, exit code, clipped input/expected/actual/stderr) | **No** | **No** | **Yes** |
| `PER-CASE PUBLIC RESULTS` (per-case verdicts, timings, exit codes, time limit) | **No** | **No** | **Yes** |
| `ATTEMPT HISTORY IN THIS SESSION` (chronological tested hashes, verdicts, unchanged flags) | **No** | **No** | **Yes** |
| `STATIC FACTS & TRAJECTORY TELEMETRY` (code/comment lines, `HIGH COMMENT BLOAT`, fixed `length_stops`/`format_errors`, context %) | **No** | **No** | **Yes** |
| `LOCAL BUDGET` (actions used/left, repairs used/left, seconds left, review index) | **No** | **No** | **Yes** |

**Accounting note on task-level reuse economics:** In the matched ablation, `G3-refresh` draws one independent frontier response per triggered attempt (no cross-seed reuse) so draw counts match `G3-replan` and seed outcomes are not correlated through a single shared response. Because `G3-refresh`'s model-visible input depends only on `(statement, plan-v1)`, **task-level artifact reuse** (charging 1 refresh call per unique triggered task across 3 seeds) may be reported separately as an **alternative economic accounting sensitivity**, never as the definition of the mechanism ablation arm.

---

## 3. Versioned Prompt & Delivery SHA-256 Registry

Computed directly from [`fg/g3_replan.py`](../../g3_replan.py) and [`fg/g2_replan.py`](../../g2_replan.py) (verified by `fg/test_g3.py`):

| Module & Artifact ID | SHA-256 | Notes |
|---|---|---|
| `fg.g3_replan` `G3-replan-v1` | `d518ca92d277da3c393c0ddf3074bf3789fd913264685dd919529d519c23d300` | Used by `G3-replan` and `G3-defer` |
| `fg.g3_replan` `G3-codeonly-v1` | `93a98dd78c7201c2431ddd254cf4edbcbf1fc30a11bc692426c00895c49125cd` | Used by `G3-codeonly` |
| `fg.g3_replan` `G3-refresh-v1` | `3be8d408c8dfa6144f44745cec21d0fbeffbfc6bad2bb7f588e0717a1a914e5f` | Used by `G3-refresh` |
| `fg.g3_replan` delivery (`replan`, `codeonly`, `refresh`) | `c17e0e87c5f568b6beb5d55061062ebaee8ceb382fc63386a736e505bbfe6689` | Byte-identical `DELIVERY_G3_MATCHED` across all 3 modes |
| `fg.g2_replan` `G2-replan-v1` *(frozen ref)* | `0a4bc7c3e8b6a7cf3d5021f414306e0014207f8c35b748db52c49ba1674d1cae` | Unchanged from FG2 freeze |
| `fg.g2_replan` `G2-refresh-v1` *(frozen ref)* | `50a03a9546de53f03c9090acad531d150c4cad3b9b197e069f0ddd042abe6eee` | Unchanged from FG2 freeze |
| `fg.g2_replan` `G2-diagnosis-v1` *(frozen ref)* | `356a093d82f3e6a3f14ddebd094717de5cb90340654234171bd1a03f31db1653` | Unchanged from FG2 freeze |
| `fg.g2_replan` delivery `sham` *(frozen ref)* | `12cfd6925d3f7dbd8c7158a654a4da9ec637e83fc45ab1ab2fec0865f7a9c4c6` | Unchanged from FG2 freeze |

---

## 4. First-Class `KEEP` / `NO_DEFECT` Semantics

1. **Parsing (`_parse_single_token`):** Reads the first non-empty line of `## Defect class` and `## Decision` for a single unambiguous uppercase token (`NO_DEFECT | IMPLEMENTATION | INCOMPLETE_GUIDANCE | ALGORITHMIC | SPEC_MISREAD` and `KEEP | RETAIN | REVISE | REPLACE`). Ambiguous lines mentioning multiple tokens (e.g., *"Not RETAIN, choose KEEP"*) are rejected rather than mis-parsed.
2. **Consistency validation (`validate()`):**
   * `decision == 'KEEP'` **if and only if** `defect_class == 'NO_DEFECT'`.
   * On `KEEP`: all 5 headings must still appear in order; `## Plan to implement now` must be non-empty and must **not** contain `(FIX)` tags; code blocks / multi-line `def` / word cap (`850`) still apply; numbered steps are **not** required.
   * On `RETAIN` / `REVISE` / `REPLACE`: `## Plan to implement now` must contain numbered steps (`1. ...`).
3. **Zero-delivery behavior & justification:**
   * When `decision == 'KEEP'`, `render_body()` returns `None` and `GController3.deliver()` injects **zero user messages** into `agent.messages` (no minimal neutral note).
   * **Why zero delivery instead of a neutral note:** (a) matches `00_PLAN.md §2–3` (*"delivers nothing and leaves the candidate untouched"*); (b) in FG2, even a content-free procedural checkpoint (`G2-sham`) induced **3/10 pilot** and **1/3 dev** regressions on C-self-recovering trajectories by disrupting local repair loops. Zero delivery guarantees that an abstaining review leaves the remaining local trajectory byte-identical to live C.
4. **Distinct telemetry:** A valid `KEEP` sets `abstained=True`, `abstention_reason='keep_no_defect'`, `delivered=False`, `delivered_count=0`, `decision='KEEP'`, `defect_class='NO_DEFECT'`, `error=None`, `error_category=None`, consumes the single intervention slot (`_attempted_count == 1`, no retry on later failures), suspends local clocks for the API wait, logs spend/cache metrics identically, and archives the full raw frontier response in `g3/g3.json`.

---

## 5. Defer Policy (`G3-defer`) & Local Budget Guards

1. **Qualifying public failure (`is_qualifying_public_failure`):** Public suite, `status == 'candidate_failure'`, non-empty `source`, present `code_sha256 == sha256_bytes(source)`, and `first_failure.verdict in {'WA', 'RE', 'TLE', 'CE'}`. Non-qualifying observations never arm triggers or increment counters.
2. **One-retry deferral (`G3-defer`):**
   * On qualifying failure #1 (action $a_1$, judged hash $H_1$): defer (0 calls). If a subsequent public test passes, clear deferral (`deferred_passed_without_trigger=True`, 0 calls).
   * Fire at most once on the earliest of:
     1. **2nd qualifying public failure** (`deferred_second_failure:<reason>`) with fresh judged bytes $H_2$; OR
     2. **Post-failure stall** (strictly requiring `sha256(env.snapshot()) == H_1` both when arming and again inside `deliver()`, skipping stale snapshots into `deferred_stall_skips`):
        * `deferred_identical_rewrite_stall`: non-test `is_solution_write(cmd)` leaving `solution.py` byte-identical to $H_1$;
        * `deferred_repeated_command_stall`: $\ge 2$ post-failure non-test actions with repeated command;
        * `deferred_non_test_stall`: $\ge 2$ post-failure non-test actions without re-testing;
        * `deferred_length_stop_stall` / `deferred_format_error_stall`: $\ge 1$ new post-failure 4,096-token `length` stop or `FormatError` (caught inline via `FGAgent.add_messages()` on non-exit `FormatError` turns, and never firing on `role=='exit'` `RepeatedFormatError` termination or on pre-failure errors).
   * Pure no-action steps (no new `env.evidence` entry and no new post-failure `FormatError`) never read stale `env.evidence[-1]` and never arm stalls.
3. **Pre-call local budget guards (`check_local_budget_guard`):**
   * `actions_left >= 2` (`MIN_ACTIONS_FIRST_REVIEW`: at least 1 write + 1 `python -I /public/check.py`; note that even if `ActionLimit` fires after action 20 `check.py`, `env.last_candidate` submits the updated candidate). Fewer than 2 actions left skips with `no_local_budget` (0 API calls).
   * `budget.repairs < budget.repair_limit or budget.repairing`: if all 3 repair groups are already spent and not inside an open repair group, any edit to `/workspace/solution.py` raises `RepairLimit` and discards the edit; skip with `no_repair_budget` (0 API calls).
   * `deadline - now > 0`: skip with `no_time_budget` (0 API calls).

---

## 6. Offline Defer-Simulation Results (`fg/g3_defer_sim.py`)

We replayed all **96** recorded live-C runs (**88 unique `(task_id, seed)` states** after deduplicating 8 determinism reruns across `det1`/`det2`/`det3`/`det4`) from `fg2-study/runs/{pc,det3}`, `fg-study/runs/{census,census2,census3,det1,det2}`, and `fg3-study/runs/det4` through `GController3` + exact `Budget` rules using **public trajectory data only**. Full outputs are saved at `E:\CSC2108Local\fg3-study\g3\defer-sim-existing.json` and `defer-sim-existing.md`.

### 6.1 Per-Batch & Deduplicated Summary

| Scope / Batch | C Runs | Strict Fires | Defer Fires | Calls Saved (`/Strict`) | Defer Blocked | Defer Trigger Breakdown | Needs Live Defer | Budget Parity Mismatches |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| **`pc`** *(FG2 outcome-blind pilot)* | 30 | 15 | 12 | **3 (20.0%)** | 0 | `second_failure`:9, `identical_rewrite_stall`:3 | 12 | 0 |
| `census` *(FG1 enriched dev)* | 22 | 8 | 8 | 0 (0.0%) | 0 | `second_failure`:6, `identical_rewrite_stall`:2 | 8 | 0 |
| `census2` *(FG1 enriched dev)* | 16 | 8 | 8 | 0 (0.0%) | 0 | `second_failure`:4, `identical_rewrite_stall`:4 | 8 | 0 |
| `census3` *(FG1 enriched dev)* | 15 | 8 | 8 | 0 (0.0%) | 0 | `identical_rewrite_stall`:7, `second_failure`:1 | 8 | 0 |
| `det1` / `det2` / `det3` / `det4` | 5 / 2 / 2 / 4 | 3 / 1 / 1 / 3 | 3 / 1 / 1 / 3 | 0 | 0 | 4/4 identical to matched originals | 3 / 1 / 1 / 3 | 0 |
| **Combined Unique States** | **88** | **42** | **39** | **3 (7.1%)** | **0** | **`second_failure`:21, `identical_rewrite_stall`:18** | **39** | **0 / 49 checked** |

### 6.2 Offline Research Cohort Breakdown (Hidden Outcomes Joined for Summary Only)

| Live-C Trajectory Class | Unique States | Strict Fires | Defer Fires | Calls Saved | Strict-Fire Non-Passes Not Fired by Defer |
|---|---:|---:|---:|---:|---:|
| `fail_public` | 28 | 28 | 28 | 0 | **0** |
| `pphf` | 16 | 1 | 1 | 0 | **0** |
| `self_recover` | 13 | 13 | 10 | **3** *(all 3 from `pc`: `abc382_f@2108`, `abc382_f@2109`, `arc186_a@2110`)* | — |
| `pass_direct` | 27 | 0 | 0 | 0 | — |
| `other_fail` | 4 | 0 | 0 | 0 | — |

### 6.3 Key Simulation Takeaways
* **Zero missed failures & ample budget headroom:** Across all 29 strict-triggering non-passing states (`28 fail_public + 1 public-failing pphf`), `G3-defer` caught **29/29 (100%)** (`0` budget-guard blocks; across all 39 firing states, `min actions_left = 14`, `max repairs_used = 1`). All 39 firing states diverge from live C and require live `G3-defer` runs; the 49 non-firing states (including the 3 saved `pc` self-recoveries) are byte-identical to live C under deterministic local execution.
* **Honest early signal vs. `00_PLAN.md §3` threshold (`≥ 25%` calls saved):** `G3-defer` saved **20.0% (3/15)** on outcome-blind `pc` (30.0% of pilot `self_recover` states) and **0.0% (0/27)** on FG1's failure-enriched dev census (**7.1%** combined). Even the 3 `self_recover` states caught by `identical_rewrite_stall` (`abc376_c@2108`, `arc186_a@2108`, `abc393_f@2109`) re-tested the identical file at action 4 in live C, so a pure 2nd-failure rule would still have fired on them too. On the upcoming FG3 enriched C census and dev screen, re-running `fg.g3_defer_sim` will measure exact savings on the fresh cohort; if savings remain `< 25%` (or lose `> 1` rescue), strict `G3-replan` stays the primary G arm per `00_PLAN.md §3`.

---

## 7. Literature Notes (Prior Evidence vs. Our Hypotheses)

* **Prior evidence (verified against referenced papers):**
  * **PlanSearch** (Wang et al., ICLR 2025, `papers/planning frontier paper.pdf` §3.2, §4.3.3): establishes statement-derived high-level plans (`plan-v1`) and documents *translation error* when models translate abstract prose plans into exact code.
  * **"Is Self-Repair a Silver Bullet?"** (Olausson et al., ICLR 2024, arXiv:2306.09896): shows iterative self-repair by weaker models fails unless external feedback provides accurate, localized error explanations.
  * **CUDAnalyst** (Chong et al., ICML 2026, `papers/chong26b.pdf` Appendix E.2 CuGEdit Principle 2): separates structured execution evidence from repair decisions and prescribes fixing correctness before introducing performance optimizations.
  * **LDB** (Zhong et al., ACL 2024, arXiv:2402.16906) & **Self-Debugging** (Chen et al., ICLR 2024, arXiv:2304.05128): show fine-grained block/line localization grounded in concrete execution behavior outperforms coarse generic feedback.
  * **Reflexion** (Shinn et al., NeurIPS 2023, arXiv:2303.11366): motivates compact episodic attempt history to reduce repeated failing edits.
  * **Self-Refine** (Madaan et al., NeurIPS 2023, arXiv:2303.17651) & **CRITIC** (Gou et al., ICLR 2024, arXiv:2305.11738): frame the contrast between feedback-free intrinsic refinement and tool/execution-grounded critique.
* **Our FG3 hypotheses (NOT proven by prior papers — to be tested empirically):**
  1. Adding anti-anchoring clean-replacement instructions, exact operator notation, and correctness-first override to `G2-replan-v1` reduces code-anchoring and transcription failures on `qwen3.5:9b` without losing rescues (`G3-replan` vs. `G2-replan`).
  2. A first-class zero-delivery `NO_DEFECT` / `KEEP` exit prevents unnecessary rewrites when no defect is localizable without inducing false abstentions on true public failures.
  3. Holding local framing, schema, recipe rules, and independent draw counts strictly constant separates execution-evidence value (`G3-replan` vs. `G3-codeonly`) from static code-visibility value (`G3-codeonly` vs. `G3-refresh`) and feedback-free plan refresh (`G3-refresh` vs. `G2-sham`).
  4. One-retry deferral with stall guard (`G3-defer`) may reduce calls on self-recovering trajectories, though offline simulation on existing 0.40.19 C trajectories suggests modest call savings (20.0% on `pc`, 7.1% combined), making strict `G3-replan` a plausible winner under `00_PLAN.md §3`.

---

## 8. Limitations

1. **In-sample development origin:** Every G3 refinement was designed from FG1/FG2 forensic cases (`abc394_e`, `abc398_g`, `abc389_g`, `arc194_c`, `abc397_b`, `F2-blind-pass`). Live dev-screen runs test mechanism behavior; generalization requires the frozen fresh pilot (`00_PLAN.md §3`).
2. **Structural vs. semantic validation:** `g3_replan.validate()` enforces headings, token consistency, no code blocks, and word limits; it cannot certify semantic correctness of a frontier recipe or prove zero code-like prose.
3. **Single local & frontier model pair:** All local mechanics target `qwen3.5:9b` (`Q4_K_M`, 16k ctx, 4,096 reply cap) assisted by `gpt-6.2-sol`; behavior on other local or frontier models is unmeasured.
4. **Defer non-firing assumption requires verified determinism:** Equating non-firing `G3-defer` outcomes to live C relies on verified bit-identical determinism on the pinned Ollama `0.40.19` build (`det4`); live confirmatory benchmark arms will still run live without imputation (`00_PLAN.md §6`).

---

## 9. Commands for Orchestrator (Tests, Simulator, Live Dev-Screen Batch Builder)

```powershell
# 1. Offline G3 + existing G unit and mocked integration tests (no GPU, no Docker, no API)
$env:PYTHONUTF8 = "1"
E:\CSC2108Local\.venv\Scripts\python.exe -m unittest fg.test_g3 fg.test_g2_and_c2 fg.test_g_and_ledger fg.test_interface_lb fg.test_g2_integration

# 2. Offline defer simulator on existing + new FG3 live-C batch(es)
E:\CSC2108Local\.venv\Scripts\python.exe -m fg.g3_defer_sim `
    E:\CSC2108Local\fg3-study\runs\<fg3_c_batch> `
    --json-out E:\CSC2108Local\fg3-study\g3\defer-sim-<fg3_c_batch>.json `
    --md-out E:\CSC2108Local\fg3-study\g3\defer-sim-<fg3_c_batch>.md

# 3. Dev-screen batch builder (ledger profile chosen at run time via $env:CSC2108_LEDGER_PROFILE)
E:\CSC2108Local\.venv\Scripts\python.exe -m fg.plan_g3 g3dev `
    --states-json E:\CSC2108Local\fg3-study\plans\g3-dev-states.json `
    --arms G3-replan,G3-defer,G3-refresh,G3-codeonly,G2-replan,G2-sham `
    --repeat-states <state1,state2> --repeat-draws 3 `
    --require-plan-exists `
    --out E:\CSC2108Local\fg3-study\plans\g3dev.specs.json
```
