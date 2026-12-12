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
Every non-`refresh` G2 call (`G2-replan-v1`, `G2-diagnosis-v1`) receives an untrusted-data packet wrapped in content-bound `<<<DATA-<nonce> ...>>>` markers:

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

**Strict isolation of `G2-refresh-v1` & exact full-message cache binding (`g2-cache-v2`):**
* `G2-refresh-v1` receives ONLY `(statement, SUBMISSION_CONTRACT, original plan)`. It never receives candidate source, test report, attempt history, or telemetry.
* Both G2 (`fg/g2_replan.py`) and C2 (`fg/c2_plans.py`) derive the 12-hex-char untrusted-data boundary nonce deterministically via SHA-256 over the exact model-visible content. Untrusted text still cannot forge `<<<END-DATA-<nonce>>>>` without finding a SHA-256 preimage, and identical model-visible inputs produce byte-identical full messages by construction.
* **G2 cache key (`g2-cache-v2`):** `binding_key` binds to `schema`, `mode`, `prompt_id`, `prompt_sha256`, `provider_config` (including resolved API model, e.g. `gpt-6.2-sol`), `messages_sha256` (SHA-256 of the exact `[system, user]` message list sent), `user_message_sha256`, and provenance digests (`statement_sha256`, `plan_sha256`, plus candidate/report/budget/history/index for non-refresh). Any difference in model-visible evidence — including `telemetry`, `seconds_left`, `repair_limit`, per-case timings, exit codes, or resolved API model — changes `messages_sha256` and misses cache. Because `G2-refresh-v1`'s packet contains statement + contract + plan only, its full-message hash is stable and reusable across seeds of a task by construction.
* **Fail-closed replay & spend separation:** Cache artifacts persist `messages_sha256`, `packet_user_message_sha256`, `text_sha256`, and `response_sha256` (canonical SHA-256 over the full recorded response dict). Replay verifies every field (`schema`, `binding`, `messages_sha256`, `packet_user_message_sha256`, `response_sha256`, `text_sha256`, resolved model, and `validate`) and raises `G2Failure('replay_mismatch')` on any mismatch. Run records (`record['g']` and per-intervention entries) record `cache_hits` vs. `fresh_requests` separately and separate `new_spend_usd` ($0.00 on replay) from `replayed_historical_cost_usd`.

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
`## Plan to implement now` enforces five generic rules (all motivated by the development failures disclosed in §2.6):
1. **Correctness first:** on WA/RE/CE, fix correctness only; no speculative speedups or bit-packing.
2. **Explicit `DELETE` targets:** name leftover buggy loops/branches by line number (`L##`) to delete.
3. **Distinct variable names:** never reuse an outer unpacked variable name (especially a sentinel `None` field) as an inner loop variable.
4. **Simple expressions & direct net effects:** decompose dense nested index algebra into 2–3 named scalar intermediates; state each branch's net state effect directly (never describe a no-op as two cancelling toggles).
5. **Focused `(FIX)` tags & tight word budget:** 3–7 numbered steps, 1–3 `(FIX)` tags, target `< 360` words (hard validator cap `850` words), strictly no code blocks, no shell writes, no multi-line Python `def` blocks. *(Validator note: `validate()` performs lexical heading/pattern/fence/word checks and does not prove semantic plan correctness or complete exclusion of code-like prose.)*

**Matched procedural tail (`PROCEDURE_TAIL_V2`):** Delivered identically at the end of EVERY G2 arm (including `G2-sham`, `G2-refresh`, `G2-diagnosis`, `G2-replan`):
> *"Next: write the complete corrected program to /workspace/solution.py using a command that ONLY writes the file. Keep the code concise and free of long explanatory comments (do not derive formulas in comments). Then run python -I /public/check.py as a separate command."*

Holding `PROCEDURE_TAIL_V2` constant across all arms keeps the procedural tail matched across conditions while addressing 4,096-token comment-bloat truncations.

### 2.4 Timing, Selectivity, Safety & Bounded Additional Interventions (H-G3)

#### Definition of a Qualifying Failed Public Attempt (`is_qualifying_public_failure`)
A public test run counts as a **qualifying failed public attempt** if and only if ALL of the following hold:
1. It is a recognized public-test invocation (`python -I /public/check.py` intercepted by `_public_judge` and routed to `on_public_result`),
2. `result['suite'] in (None, 'public')`,
3. `result['status'] == 'candidate_failure'`,
4. `source` is non-empty (`bool(source and source.strip())`),
5. `result['code_sha256']` is present (non-empty) AND `result['code_sha256'] == sha256_bytes(source)` (the exact bytes judged by `judge-public` equal the harness snapshot), and
6. `(result.get('first_failure') or {}).get('verdict') in {'WA', 'RE', 'TLE', 'CE'}`.

Any public test failing any criterion (e.g., `pass`, `infrastructure_error`, empty candidate, missing or mismatched `code_sha256`, non-public suite, or non-qualifying verdict such as `MLE`/`IE`/`None`) is logged in `observations` and `attempts_history` with `qualifying=False`, and **never** arms a trigger or increments any failure counter (`later_public_failures` or `multi2`'s post-review counter).

#### Trigger Policies & Formal Invariants
Every trigger policy is **strictly bound to its own arm name** (enforced in `fg/runner_fg.py:_build_hooks`; passing a mismatched `trigger_policy` raises `ValueError`):

| Arm(s) | `trigger_policy` | Max Reviews | Firing Rule & Guards | Purpose |
| --- | --- | ---: | --- | --- |
| `G2-replan`, `G2-refresh`, `G2-diagnosis`, `G2-sham` | `strict` | 1 | 1st qualifying failed public attempt (`is_qualifying_public_failure`). **Budget guard:** skips if `< 2` actions left. Never retries after provider error. | Clean, strict-trigger head-to-head comparison with overnight G and across G2 controls. |
| `G2-defer-replan`, `G2-defer-sham` | `defer` | 1 | Defers failure #1 (judged hash $H_1$ at action $a_1$). Cleared on public pass. Fires at most once on earliest of: (a) **2nd qualifying failed public attempt** (using fresh judged bytes $H_2$), OR (b) **post-failure stall** (see exact invariants below) **strictly requiring `current_sha256 == H_1`**. Budget guard: `< 2` actions left. | Selectivity/safety arm testing whether 1-retry deferral + stall guard cuts regressions & API spend without dropping stalling failures. |
| `G2x-replan` | `multi2` | 2 | Review #1 = `strict`. Review #2 fires ONLY if review #1 was delivered, current attempt is a **qualifying** failed public attempt on a **changed** candidate (`digest != last_review_candidate`), `actions_left >= 3`, AND either **verdict class shifted** OR **$\ge 2$ qualifying post-review failures on changed candidate(s)** occurred. Packet #2 includes prior review summary. | Bounded follow-up arm for two-stage bugs and post-fix regressions. |

**Exact `defer` stall-guard invariants (`observe_non_test_step` / `observe_format_error` / `deliver`):**
1. **Current-action evidence only:** `_current_step_evidence` inspects only a newly appended, non-public-test `env.evidence` entry matching `budget.actions > a_1`. Pure no-action steps (no new evidence entry and no new post-failure format/length error) never read stale `env.evidence[-1]` and never increment `_non_test_actions_since_first_failure`.
2. **Write vs. read distinction:** Only commands matched by `fg.interface_lb.is_solution_write(cmd)` count as candidate writes. Read-only commands mentioning `solution.py` (e.g., `cat`, `head`, `nl`, `grep`, `python /workspace/solution.py < ...`) never trigger `deferred_identical_rewrite_stall`.
3. **Current-file == last-judged hash invariant (no stale snapshots):** Every stall trigger verifies `sha256(env.snapshot()) == H_1` both when arming and again in `deliver()` before any provider call. If the current workspace file differs from $H_1$ (e.g., an untested edit or deleted file), stall delivery is **skipped** and recorded in `record['deferred_stall_skips']` with both `last_judged_sha256` and `current_sha256`. Delivered stall entries tag both hashes (`last_judged_sha256 == current_sha256`).
4. **Stall predicates (evaluated only when `current_sha256 == H_1`):**
   * `deferred_identical_rewrite_stall`: current step ran `is_solution_write(cmd)` leaving `solution.py` byte-identical to $H_1$.
   * `deferred_repeated_command_stall`: $\ge 2$ post-failure non-test actions ran and the current command equals the immediately preceding post-failure non-test command.
   * `deferred_non_test_stall`: $\ge 2$ post-failure non-test actions ran without testing.
   * `deferred_length_stop_stall` / `deferred_format_error_stall`: $\ge 1$ new `length`-stop truncation or `FormatError` occurred **after** failure #1's public-test observation (pre-failure truncations/format errors are excluded).
5. **Runner hook boundary note for `FormatError`:** In frozen `fg/runner_fg.py`, `observe_non_test_step` is called from `FGAgent.execute_actions`, which `DefaultAgent.run` skips when `self.query()` raises `FormatError`. Consequently, a post-failure format/length stop followed by a normal non-test action is caught on that action via `_post_defer_telemetry`, whereas a run that hits consecutive `FormatError`s straight to `RepeatedFormatError` without executing another action exits without reaching `execute_actions` unless `observe_format_error(agent)` is wired into the runner's `FormatError` path.

**Auditability (Codex overnight recommendation):** `GController2` records exact `trigger_model_call_index` (number of assistant responses prior to delivery) and `trigger_model_call_indices` on every run (`record['g']` and `record['guidance']`), records `cache_hits`, `fresh_requests`, `new_spend_usd`, and `replayed_historical_cost_usd`, suspends both `env.deadline` and `agent._start_time` during packet build + frontier wait, and caches validated artifacts under `<study>/artifacts/g2/<provider>/`.

### 2.5 Refresh vs. Replan Framing (v1 Package Comparison) & Optional Framing-Matched v2 Proposal

In frozen **v1** (kept unchanged so in-flight `g2a` runs remain valid), `G2-replan` and `G2-refresh` share identical `strict` trigger routing, identical 5-heading schema/criteria/renderer (`RECIPE_HEADINGS`, `DEFECT_CRITERIA`, `DECISION_CRITERIA`, `render_body`), and identical `PROCEDURE_TAIL_V2`, **but differ in framing beyond the evidence packet itself**:

| Dimension | `G2-replan` (v1) | `G2-refresh` (v1) |
| --- | --- | --- |
| **Evidence packet** | Statement + plan + line-numbered candidate + structured public failure + per-case timings + attempt history + static/trajectory telemetry + local budget | Statement + submission contract + original plan ONLY |
| **Local delivery header (`DELIVERY`)** | `[Plan review #{index} after failed public test]` | `[Plan review #{index}]` *(omits failure-checkpoint label)* |
| **Local evidence disclosure (`DELIVERY`)** | Explicitly tells 9B the reviewer read *"your current program, the failing public test evidence, and your attempt history"* | Explicitly tells 9B the reviewer *"did NOT see your program or any test result"* |
| **Frontier task framing (`PROMPTS`)** | Tells frontier model the smaller model wrote a program, tested it on public cases, and **failed** | Tells frontier model only that a smaller model *"is implementing it now"* (no mention of failure) |
| **Frontier `## Diagnosis` / `## Plan` / `## Check` instructions** | Cites failing case, `L##`, plan divergence; includes `DELETE (L##)`, WA/RE/CE vs. TLE conditional rule, sentinel-`None` naming warning; checks failing public case | Cites weakest plan step; 4-bullet plan rules without `DELETE`, WA/RE/CE conditional, or sentinel-`None` warning; checks 1–2 small inputs on riskiest step |

**Interpretation boundary for v1:**
* The v1 `G2-replan` vs. `G2-refresh` contrast is a **package comparison** *(execution evidence + evidence-aware frontier instructions + evidence-disclosing failure-checkpoint local framing vs. statement/plan-only review + plan-only instructions + blind-review disclosure)* — **NOT** an evidence-only ablation holding local framing constant.
* `G2-sham` (`[Review checkpoint #{index}] Your program failed a public test (report above)...` + `PROCEDURE_TAIL_V2`) is a **zero-paid active procedural + failure-checkpoint cue**, not a passive no-op; frontier gains should be evaluated both against live `C` and incrementally above `G2-sham`.

**Optional framing-matched v2 proposal (NOT implemented as default):** If a future confirmatory stage requires a pure evidence-only ablation between `replan` and `refresh`, define separately named v2 arms (`G2-replan-v2` / `G2-refresh-v2`) with:
1. An **identical, evidence-neutral local wrapper** for both arms keeping the failure-checkpoint label while hiding what the reviewer saw:
   `[Plan review #{index} after failed public test] A separate, stronger model reviewed this task and wrote the updated plan below. Follow the numbered plan in it: it supersedes the earlier plan. It has not seen any hidden tests and may be wrong; verify it against the statement and public tests. Your files, history and remaining budget are unchanged ({actions_left} actions left).`
2. **Matched non-program-specific frontier recipe rules** in `G2-refresh-v2` (including the correctness-first no-bit-packing rule, distinct plain variable naming across scopes, nested algebra decomposition + direct net branch effects, and 1–3 `(FIX)` tags), leaving only the evidence packet and program-line-citation clauses (`L##`, `DELETE`) distinct.

### 2.6 Development Tuning Disclosure (In-Sample Boundary)

**In-sample status:** Every rule, threshold, and trigger refinement in G2 v1 and C2 v1 was designed after forensic inspection of the overnight development cohort documented in `G2_ANALYSIS.md` (8 G-fail + 3 G-safe + 3 extension seeds + 3 host-C 1-failure stallers + `final-main` self-recovery curves). Accordingly, **all Stage 1 and Stage 2 development-cohort results are IN-SAMPLE development evidence**, not held-out generalization evidence and not population efficacy or safety rates (3 safety states serve only as a regression check, not a population safety estimate).

| Mechanism / Rule / Threshold in G2 v1 & C2 v1 | Motivating Development State(s) (`G2_ANALYSIS.md`) |
| --- | --- |
| `HIGH COMMENT BLOAT` alert (`comment_lines >= 40` and `comment_lines > code_lines`), `PROCEDURE_TAIL_V2` anti-comment-bloat clause, and nested-algebra decomposition | `arc194_c@2108` (39 code / 166 comment lines, 3 length-stops, 0 edits) |
| Correctness-first rule (no speculative bit-packing / speedups on WA/RE/CE) & focused 1–3 `(FIX)` tags | `abc389_g@2108` (5/6 steps tagged `(FIX)` with byte-packed big-int optimizations) |
| Line-numbered candidate source (`L001: ...`) & explicit `DELETE (L##)` instructions | `abc398_g@2108`, `abc398_g@2109` (leftover isolated-vertex rescan loop / condition inertia) |
| Distinct variable naming (no outer unpacked sentinel `None` reused in inner loop) & `multi2` verdict-shift follow-up | `abc394_e@2109` (`c=None` shadowing $\to$ `if c_in == c:` WA after RE fix) |
| Direct net state-effect phrasing (no cancelling double toggles) | `abc397_b@2108` (2-state toggle regression on `gsafe`) |
| 4-class defect taxonomy (`INCOMPLETE_GUIDANCE` $\to$ `REVISE`), non-contradictory `RETAIN` header, & single-plan `C2-refined` / `C2-direct` | `arc190_d@2108`, `arc192_e@2108`, `arc196_a@2110`, `abc399_b@2108`, `arc194_c@2108` (19/19 `RETAIN` collapse; `C-R0` two-plan conflicts) |
| `defer` 1-retry deferral + stall guard | `final-main` 5/11 1-retry self-recovery curve + 3 host-C 1-failure stallers (`abc399_e@2110`, `arc191_d@2112`, `arc191_d@2113`) |
| Action-budget guards (`>= 2` actions for review #1, `>= 3` for review #2) | Late-action triggers lacking room to write + test (+ submit) |

**Task-genericity verification & pilot freeze:**
* All frozen v1 prompt strings and delivery templates (`G2-replan-v1`, `G2-refresh-v1`, `G2-diagnosis-v1`, `C2-refined-v1`, `C2-direct-v1`, `DELIVERY`, `PROCEDURE_TAIL_V2`) have been audited and unit-tested (`test_prompts_are_task_generic`) to confirm they contain **zero task-specific facts, task IDs, or problem-specific formulas** — their wording is strictly task-generic.
* **Frozen for fresh pilot:** The exact frozen v1 prompts registered in §4 (with SHA-256 hashes unchanged) are the ones to be used **without modification** on the fresh outcome-blind pilot cohort (`pilot-cohort.json`). No post-hoc prompt edits will be made after observing pilot outcomes.

---

## 3. Stronger-Planning Upfront Controls: C2 & C2+G2 (`fg/c2_plans.py`)

| Arm | Authoring Input | Cold Upfront API Calls | Turn-0 Delivery | Hypothesis Tested |
| --- | --- | ---: | --- | --- |
| **`C2-refined`** | `(statement, plan-v1)` via `C2-refined-v1` | 2 (`plan-v1` + refine; cold cost ~$0.0205–$0.0225 incl. parent `plan-v1`) | **Supersedes** `plan-v1` cleanly with ONE unified concrete recipe (`## Key observations`, `## Plan to implement now`, `## Check`) using frozen `inject-v1` template — eliminating `C-R0`'s two-plan concatenation conflict. | **H-C2**: does clean upfront refinement match or beat mid-run `G2-refresh` without `C-R0`'s partial-credit regressions? |
| **`C2-direct`** | `(statement)` ONLY via `C2-direct-v1` | **1** (same as C; cold cost ~$0.011–$0.013) | Replaces `plan-v1` directly at turn 0 via frozen `inject-v1` template. | **H-C2**: was `plan-v1`'s abstract prompt style the real bottleneck? Can 1 upfront concrete-recipe call match 2-call `C2-refined`? |
| **`C2-refined+G2-replan`** / **`C2-direct+G2-replan`** (and `+G2-refresh`/`+G2-sham`/`+G2x-replan`) | C2 upfront plan + mid-run `GController2` | 1–2 upfront + 1 only if C2 fails public | G2 receives the **actual C2 turn-0 plan** in its evidence packet when C2 fails public tests. | **H-G1:** does execution-conditioned G2 still rescue residual failures that strong upfront C2 plans cannot prevent? *(Paired against matched `C2+G2-refresh` / `C2+G2-sham` controls when attributing gains specifically to grounding.)* |

All C2 authoring routes exclusively through `fg.ledger_fg.api_chat`, validates headings / numbered steps / no-code-blocks / word cap (`850`), and enforces strict full-message & response-digest binding (`c2-binding-v2`: `prompt_id`, `prompt_sha256`, `provider_config` incl. resolved `api_model`, `statement_sha256`, `plan_v1_sha256` for refined, `messages_sha256`, `user_message_sha256`, `text_sha256`, and `response_sha256`) on both authoring cache reuse and `load_c2_plan`.

---

## 4. Versioned Prompt Registry & SHA-256 Hashes

Verified directly from `fg.g2_replan` and `fg.c2_plans` (frozen v1 — unchanged for in-flight `g2a` and fresh pilot):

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

## 5. Proposed FG2 Experiment Plan, Cost Estimates & Screening Criteria

**Ledger context (`CSC2108_LEDGER_PROFILE=fg2`):** 150 requests / $15.00 conservative cap shared across F2 and G2+C2. *(Note: the earlier 140-remaining figure reflected the initial 10 pilot `plan-v1` rows; at the 2026-12-02 pre-audit snapshot, 30 rows were completed leaving 120 slots before `g2a`. Always recompute remaining headroom from live `fg.ledger_fg summary` before queueing.)*
**Unit cost vs. reservation distinction** (calibrated from overnight `gpt-6.2-sol` `effort=medium` actuals in `03_RESULTS.md` §5.1):
* **Estimated final standard / conservative spend** (after completed-row usage reconciliation, ~6× standard):
  * `C2-direct-v1` / `C2-refined-v1`: **~$0.011–$0.013 standard** (~$0.066–$0.078 final conservative) per unique task, cached across seeds (`C2-refined` cold total includes parent `plan-v1`: ~$0.0205–$0.0225 standard).
  * `G2-refresh-v1`: **~$0.012 standard** (~$0.072 final conservative) per unique task (reused across seeds).
  * `G2-replan-v1` / `G2-diagnosis-v1`: **~$0.014–$0.016 standard** (~$0.084–$0.096 final conservative) per triggered run.
  * `G2-sham` / `G2-defer-sham`: **$0.000** (0 API calls).
* **Upfront ledger reservation (pre-send):** With `max_completion_tokens=6000` at conservative output rate $60/1M tokens, each in-flight call reserves $\ge \$0.36$ plus conservative UTF-8-byte input bound before completion reconciles it down to actual completed usage (pending/failed rows keep the full reservation).

### 5.1 Stage 1 — Core Development Matrix (In-Sample; 8 G-Fail + 3 G-Safe = 11 States, 10 Unique Tasks)

**States:**
* **8 G-fail:** `abc389_g@2108`, `abc394_e@2109`, `abc398_g@2108`, `abc399_b@2108`, `arc190_d@2108`, `arc192_e@2108`, `arc194_c@2108`, `arc196_a@2110`
* **3 G-safe (regression check only):** `abc393_f@2109`, `abc397_b@2108`, `abc399_b@2109`

| Step / Arm | Local Runs | New Paid API Calls | Est. Standard USD | Est. Final Conservative USD (~6×) |
| --- | ---: | ---: | ---: | ---: |
| Author `C2-refined` (10 unique tasks) | — | 10 | $0.12 | $0.72 |
| Author `C2-direct` (10 unique tasks) | — | 10 | $0.12 | $0.72 |
| Run `C2-refined` (8 G-fail + 3 G-safe) | 11 | 0 (uses authored) | — | — |
| Run `C2-direct` (8 G-fail + 3 G-safe) | 11 | 0 (uses authored) | — | — |
| Run `G2-replan` (8 G-fail + 3 G-safe) | 11 | 11 | $0.17 | $1.02 |
| Run `G2-refresh` (8 G-fail + 3 G-safe; `abc399_b` replayed) | 11 | 10 | $0.12 | $0.72 |
| Run `G2-sham` (8 G-fail + 3 G-safe) | 11 | 0 | $0.00 | $0.00 |
| **Stage 1 Subtotal** | **55** | **41** | **~$0.53** | **~$3.18** |

*(Optional ablation if budget permits: `G2-diagnosis` on 8 G-fail = +8 API calls, ~$0.12 std.)*

### 5.2 Stage 2 — Targeted Extensions (`C2+G2`, `G2x-replan`, `G2-defer-replan`) & Fresh Pilot

| Extension | States | Local Runs | New Paid API Calls | Est. Standard USD |
| --- | --- | ---: | ---: | ---: |
| **`C2+G2` (H-G1 residual test)** | Whichever of the 8 G-fail states still fail public under the stronger Stage-1 C2 arm (est. 3–4 states), paired with `C2+G2-refresh` / `C2+G2-sham` if attributing to grounding | 3–4 (per arm) | 3–4 (per paid arm) | ~$0.06 |
| **`G2x-replan` (bounded 2nd review)** | Stage-1 `G2-replan` non-passes with changed candidate (est. 2–3 states; rev #1 replays only when full messages match!) | 2–3 | 2–3 | ~$0.05 |
| **`G2-defer-replan` + `G2-defer-sham`** | Same eligibility set across strict, defer-replan, and defer-sham (3 G-safe + 3 host-C 1-failure stallers + replication seeds), reporting denominators for triggered, skipped, self-recovered, and regressed runs | 16 (8+8) | 8 (defer-replan only) | ~$0.12 |
| **Fresh outcome-blind pilot (`pilot-cohort.json`, 10 tasks)** | Lock included seeds (2108–2110 vs. seed 2108), deterministic public-trajectory eligibility (including C-recovering trajectories needed for safety denominators, not C-failing states alone), and frozen v1 arms **before** scoring intervention outcomes | TBD (locked pre-intervention) | TBD | TBD |

### 5.3 In-Sample Development Screening Criteria (Not Confirmatory Population Tests)

These criteria evaluate mechanism screening on the in-sample development matrix (§5.1–§5.2); out-of-sample generalization requires the frozen fresh pilot (§2.6):

* **H-G1 (package & grounding screening):** On the 8 G-fail dev states, compare `G2-replan` vs. `G2-refresh` (as a v1 package contrast per §2.5) and both vs. `G2-sham` (estimating incremental effect above the active procedural cue). Test `C2+G2-replan` on residual C2 public failures alongside matched `C2+G2-refresh`/`C2+G2-sham` controls before attributing rescues to execution grounding specifically.
* **H-G2 (calibrated decision quality):** Assign independent blinded defect-class and decision labels *before* inspecting model outputs, then score label agreement, evidence accuracy, and inappropriate revision on recoverable states (eliminating overnight's 19/19 `RETAIN` collapse is necessary but not sufficient by itself).
* **H-G3 (safety & selectivity):** Check `3/3` non-regression on `gsafe` for `G2-replan` and `G2-defer-replan` (a necessary dev regression check, not a population safety rate), and evaluate `G2-defer-replan` against `G2-replan` and `G2-defer-sham` on the same eligibility set with explicit triggered / skipped / self-recovered / regressed denominators.
* **H-C2 (stronger upfront planning control):** Evaluate `C2-refined` and `C2-direct` across all assigned runs on hidden pass rate, partial-credit preservation, `3/3` `gsafe` check, and both cold (including parent `plan-v1` for `C2-refined`) and amortized API cost per attempt.
