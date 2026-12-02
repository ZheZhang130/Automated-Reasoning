# Condition F2: Specification-Driven Plan Augmentation — Design & Technical Report

**Owner:** Condition F2 (Gemini research/implementation sub-agent)  
**Branch:** `feat/csc2108-fg2-augmentation`  
**Status:** Implemented (v2 G2-parity prompts default, v1 retained as versioned reference), unit-tested offline, ready for lead GPU/API execution (pending offline Docker timing verification once `GPU_BATCH_ACTIVE` clears)

---

## 1. Executive Summary & Critique of Overnight Conclusions

Overnight Condition F (`fg/docs/03_RESULTS.md` §2, §5, §6.2) exposed a sharp dissociation between **detection** and **conversion**, plus an economic penalty:
- **Strong offline detection, zero false alarms:** Statement-only executable specifications detected **8/13 (61.5%)** solvable official-C public-pass/hidden-fail (PPHF) submissions in pure `property` mode (`postcondition`: 5/10 WA; `stress TLE`: 3/3 TLE) with **0/32 (0%)** false alarms on hidden-passing C submissions. The explicitly labelled bounded small-input brute-force `oracle` detected **11/13 (84.6%)** with **0/32** false alarms.
- **Poor live conversion when delivered straight to `qwen3.5:9b`:** Live `F-property` rescued only **1/8** property-firing host-C states (`F-oracle`: 3/9; `F-sham`: 0/8; `F-stress`: 0/8).
- **High upfront spec cost:** Upfront `D2_BUNDLE_V1` authoring on `gpt-6.2-sol` averaged **$0.03023/task** (`1,018` prompt / `2,819` completion tokens; `845` reasoning + `1,975` text), ~3.2x a `plan-v1` ($0.00951), making upfront F costlier than frontier-only B.

### What we challenge in overnight conclusions (`03_RESULTS.md` §6.2)

1. **Premature recommendation to drop `F-property`:** Overnight §6.2 suggested discontinuing `F-property` because live conversion was 1/8. Our process analysis (`fg/docs/agent_reports/2026-12-02_gemini_F_live_process_analysis.md`) shows this conflates *detection* (strong: 8/13, 0/32 FA) with *local 9B repair synthesis* (weak). The local agent reproduced `/workspace/.verify/caseN.in` and traced it in prose, yet failed to translate the violated postcondition into a valid algorithmic fix in 7/8 trajectories (e.g., hallucinating an expected output on `abc391_d@2109`). This directly mirrors Olausson et al. (ICLR 2024, *"Is Self-Repair a Silver Bullet for Code Generation?"*): weak coders struggle to convert raw execution feedback into repairs without stronger external diagnostic/planning guidance. Meanwhile, overnight Condition G showed that **one frontier concrete recipe** converted 5–6/8 failing C states. **F2 tests whether frontier plan augmentation unlocks F's conversion bottleneck.**
2. **`metamorphic_pairs` is dead weight in this benchmark:** Across all 45 official-C runs and all 8 live host-C property-firing states, `metamorphic_pairs` contributed **0 unique detections** (the only 2 runs where `meta_fail > 0` — `abc391_d@2109` and `abc397_b@2109` — already failed `check_postconditions`), while consuming **9.8%** of authored bank characters, extra compile-time calls, and roughly **2x** candidate/property evaluations inside the gate. Dropping `metamorphic_pairs` in lean F2 preserves 100% of observed detection while cutting both authoring cost and gate wall time.
3. **Delivery policy (`F-v2`) was hygiene, not the bottleneck:** Overnight `F-v2` changed 0/3 hidden outcomes, confirming that semantic repair synthesis—not delivery wording—limited F. We keep v2's clean decoupled cap and non-cached reminder hygiene for post-augmentation local re-verification.
4. **Clarifying B's cold vs amortized cost:** `03_RESULTS.md` §5.3 reports B at **$0.0103/attempt** ($1.8496 across 180 attempts, 571 requests = 3.17 calls/attempt, using prompt caching; raw uncached sum is $0.0119/attempt). Because B builds no reusable per-task artifact, B's cost is **$0.0103 per attempt both cold (1 seed) and amortized (3 seeds)**, or **$0.0308 per task over 3 seeds**. Any honest comparison against H-F3 must evaluate F2 on **both** single-seed cold attempts and 3-seed amortized attempts (Section 5).

---

## 2. Core F2 Mechanism & Literature Grounding

### 2.1 Execution Loop

1. **Plan-v1 + local implementation:** Identical to Condition C (`inject-v1` + frozen `plan-v1` resolved via `fg.c2_plans.plan_v1_path_for` across `final-plans` and `pilot-plans`, verified against `task_id` / `prompt_id` + local `qwen3.5:9b` on frozen runtime/budgets).
2. **Authoritative public pass -> byte-bound lazy statement-only executable spec gate:**
   - When the local candidate passes `judge-public`, `F2Controller` first verifies **exact candidate byte binding**: `sha256_bytes(source) == result['code_sha256']` (non-empty candidate, non-empty judge hash), recording both hashes; any missing/mismatched hash skips gating and logs the skip in `record['skipped_public_passes']`.
   - `LazyBankProvider` (`fg/f2_specs.py`) resolves a compiled statement-only bank (verifying bank provenance: statement-only API `bundle_provider`, allowlisted `prompt_sha256`, optional manifest check; and in `property` mode calling `strip_bank_for_property_mode` to AST-assert zero callers of `reference_small`, stub `reference_small` to `return None`, strip `ref_output` from `small_pools`, and force `oracle_enabled=False`).
   - `FGate` (`fg/f_verify.py`) executes the candidate on bounded small inputs (and worst-case stress inputs in-sandbox). Only F2 arms opt into `use_batched_worker=True` (`_F_PROPERTIES_BATCH_DISPATCHER` / `_F_VALIDATE_BATCH_DISPATCHER`), which compiles the AST-verified module once per worker and **re-executes** the compiled code object into a brand-new module namespace on every request (preventing cross-request module-level state leakage while avoiding per-case OS interpreter spawns) with per-case wall timeouts, `SIGKILL` process-group cleanup, and automatic restart on timeout/death. Frozen overnight F arms keep `use_batched_worker=False` and run the byte-for-byte `c8361f5` legacy per-case dispatchers.
   - **Silent pass:** If all checks pass (all safety states), the gate stays completely silent—0 frontier augmentation calls, 0 delivered messages, 0 regressions.
3. **On violation -> ONE bounded frontier augmentation call (`fg/f2_augment.py`):**
   - By default (`max_packet_witnesses=1`), the harness sends **exactly 1 primary minimized witness** across both `F2-replan` and `F2-example` (equal witness count so H-F2 isolates violated property text vs isolated counterexample; configurable via `max_packet_witnesses`) and writes failing input data **only** (never check code) to `/workspace/.verify/case1.in`. All bank-derived violation strings (`post_id`, `post_text`, `detail`, `relation`, I/O previews) are sanitized (control/bidi chars and DATA-marker lookalikes stripped, length-capped) and enclosed inside nonce-delimited `<<<DATA-{nonce} ... DATA-{nonce}>>>` markers.
   - ONE frontier call (`gpt-6.2-sol`, `effort='medium'`, `max_completion_tokens=6000`, `timeout=300`, max 1 augmentation per attempt by default) receives the packet:
     `{problem statement, original plan-v1, line-numbered candidate code (L001: ... via g2_replan.number_lines), mode-filtered evidence (for replan: violated property clause + diagnostic + minimized counterexample + candidate output/stderr/elapsed), static AST facts, local remaining budget}`.
   - The F2 augmentation cache (`F2CachedProvider`) binds to `messages_sha256` (sha256 of the exact full `[system, user]` messages transmitted, using a deterministic content-derived nonce when none is supplied), `prompt_id` / `prompt_sha256`, `provider_config` including resolved `api_model`, and `response_sha256` (verified on replay; refuses unconditionally on mismatch or corruption). Cache hits (`cache_hits`) and fresh API calls (`fresh_requests`) are recorded separately, and replay historical spend (`replay_historical_cost_usd`) is kept strictly separate from new spend (`cost_usd`). Lean spec bundles (`fg/f2_specs.py`) enforce the same full-message and digest verification on load.
   - Default v2 prompt (`F2-replan-v2`, sha256-hashed; v1 retained as a selectable versioned reference) imports G2's exact shared building blocks verbatim from `fg/g2_replan.py` (`LOCAL_MODEL_NOTE_G2`, `DEFECT_CRITERIA`, `DECISION_CRITERIA`, `RECIPE_RULES_G2`, `RECIPE_HEADINGS`) and returns five strict headings: `## Diagnosis`, `## Defect class` (`IMPLEMENTATION` / `INCOMPLETE_GUIDANCE` / `ALGORITHMIC` / `SPEC_MISREAD`), `## Decision` (`RETAIN` / `REVISE` / `REPLACE`, calibrated against defaulting to `RETAIN`), `## Plan to implement now` (3–7 concrete ordered steps with `(FIX)` markers, explicit `DELETE` by `L##`, distinct variable names, decomposed expressions; **no code blocks, no solution code**), and `## Check` (~360-word target).
   - `validate_f2` enforces heading order, valid `defect_class` and `decision`, numbered plan steps, word cap (`<= 850` words for v2, matching G2), and zero code leakage (`HARD_PATTERNS`, multi-line `def`, `FENCE`, `soft_flags`). `render_f2_delivery` reuses `g2_replan.render_decision_line`, `g2_replan.section`, and `g2_replan.PROCEDURE_TAIL_V2` (plus the saved `/workspace/.verify/caseN.in` reproduction pointer for non-blind modes) and delivers **ONE** user message right after the `judge-public` observation, recording `prompt_id`, `prompt_sha256`, `messages_sha256`, `response_sha256`, `candidate_sha256`, `judged_sha256`, `defect_class`, and `decision` in the F2 run record and artifacts.
4. **Local implementation & post-first-intervention recheck policy:**
   - Local `qwen3.5:9b` implements the augmented plan, tests `/workspace/.verify/case1.in` (in non-blind arms) and `judge-public`.
   - Under **`single_intervention=True` (default for Stage-1 evidence-only contrasts)**, **no arm delivers any post-first-intervention recheck or cap notice**—strictly at most one augmentation message per attempt across `F2-replan`, `F2-example`, `F2-blind`, `F2-sham`, and `F2-oracle-replan`.
   - Under **`single_intervention=False` (whole-policy mode)**, subsequent distinct public passes are locally re-verified at 0 extra frontier API cost (see §4.1 for exact per-arm recheck rules).
5. **Clock & budget neutrality:** Spec authoring/compilation (`spec_author_seconds`), sandbox verification (`verification_seconds`), and frontier wait (`frontier_wait_seconds`) are all excluded from local clocks (`env.deadline` and `agent._start_time` shift forward together). Action/repair limits are never reset. Gross coding wall time and net excluded time are both logged per run.

### 2.2 Literature Justification for Key Design Decisions

| Design Decision | Literature Basis |
|---|---|
| **Two-stage split: executable spec detection + frontier plan augmentation** | **Tufano et al. (SpecOps '26, arXiv:2608.17177v2)** show semi-formal contracts $S_c = \langle D_c, Pre_c, Post_c, Sug_c \rangle$ strongly predict bug detection (`ContractCoverage@k`: 54.9% vs 19.4%, $p = 3.62\times 10^{-14}$), while **Olausson et al. (ICLR 2024)** show weak coders fail at self-repair from raw execution errors without strong external feedback. Combining independent spec detection with frontier plan synthesis bridges both findings. |
| **Explicit `RETAIN`/`REVISE`/`REPLACE` plan augmentation (no solution code)** | **Chong et al. (ICML 2026, CUDAnalyst/CuGEdit)** show that explicit planning improves weaker models *only* when grounded in aligned execution feedback, that structured summarization lowers representational burden, and that strong-to-weak plan distillation transfers decision abstractions. **Wang et al. (ICLR 2025, PlanSearch)** show natural-language plan search strongly shifts solve rates. |
| **Statement-only spec authoring (spec author does NOT see `plan-v1`)** | **Endres et al. (FSE 2024, `nl2postcond`, arXiv:2310.01831v2)** found including reference code gave no statistically significant improvement in postcondition correctness (`accept@1`, $p=0.42$) and risked mimicking implementation bias rather than intent. Conditioning specs on `plan-v1` introduces **common-mode errors**: if `plan-v1` misreads a constraint or edge case, a plan-conditioned spec inherits the blind spot and never fires. |
| **High-yield postconditions, dropping `metamorphic_pairs` & filler checks** | **Endres et al. (FSE 2024)** show arithmetic/exact invariant postconditions kill 82% of natural bugs vs 14% for weak type checks, and simpler specs have significantly higher correctness (`accept@1`, $p=0.008$, $d=1.73$). Overnight data confirmed `metamorphic_pairs` had 0/13 unique catches while doubling gate execution. (Contrast classical **Chen et al. 1998** metamorphic testing, which shines when no output invariant exists, whereas competitive programming statements specify tight output invariants and bounds.) |
| **Deterministic counterexample shrinking + `/workspace/.verify/case1.in`** | **Claessen & Hughes (ICFP 2000, QuickCheck)** show shrinking produces minimal witnesses that localize bugs; **Yang et al. (NeurIPS 2024, SWE-agent)** show concise, reproducible ACI artifacts prevent cascading edit loops. |
| **Lazy spec authoring at first public pass** | **Chong et al. (ICML 2026)** note lazy feedback materialization avoids wasted tokens on branches that never reach the evaluation point. **Liu et al. (NeurIPS 2023, EvalPlus)** and **Ridnik et al. (2024, AlphaCodium)** motivate extra test generation beyond public samples once a candidate passes public tests. |
| **Single-message grounded feedback vs iterative reflection** | **Shinn et al. (NeurIPS 2023, Reflexion)**, **Chen et al. (ICLR 2024, Self-Debugging)**, and **Zhong et al. (ACL 2024, LDB)** highlight the value of concrete execution traces/values; **Chen et al. (ICLR 2023, CodeT)** uses generated-test execution agreement. F2 restricts frontier involvement to **one** bounded call triggered only on concrete failure, keeping cost tractable while preserving local execution ownership. |

*(Citation verification note: Endres et al. FSE 2024, Wang et al. ICLR 2025, Chong et al. ICML 2026, Yang et al. NeurIPS 2024, Tufano et al. SpecOps '26 are verified directly from `papers/`. External citations—Olausson et al. ICLR 2024, Chen et al. ICLR 2023 CodeT, Chen et al. ICLR 2024 Self-Debugging, Zhong et al. ACL 2024 LDB, Shinn et al. NeurIPS 2023 Reflexion, Liu et al. NeurIPS 2023 EvalPlus, Ridnik et al. 2024 AlphaCodium, Claessen & Hughes ICFP 2000, Chen et al. 1998—are drawn from standard literature knowledge; verify exact page/venue details if citing in a final camera-ready paper.)*

---

## 3. Epistemic Boundary: Finite Checks vs Proofs & Threats to Validity

### 3.1 Finite Checks Are Never Proofs
Executable specifications in F2 are **finite randomized/bounded falsification checks**, never formal proofs of correctness:
- Passing `check_postconditions` and `gen_stress` does **not** prove hidden-test correctness (e.g., `abc394_f` passed all property and oracle checks on 2/3 official-C seeds yet failed 2/40 hidden cases).
- Failing a statement-derived check is strong *evidence* of a defect, not an infallible oracle—the spec itself can contain an authoring bug. Therefore `F2-replan-v2` (like `F2-replan-v1`) explicitly instructs the frontier planner to verify the reported violation against the problem statement before deciding.
- **Strict arm separation:** Pure statement-only property checking (`F2-replan`, `F2_SPEC_PROP_V1`, `oracle_enabled=False`) is strictly separated in prompts, parsers, bank metadata, and arms from the explicitly labelled bounded small-input brute-force differential oracle (`F2-oracle-replan`, `F2_SPEC_ORACLE_V1`, `property_enabled=False`).

### 3.2 Threats to Validity & Mitigations
1. **Common-mode errors (spec seeing `plan-v1`):** Mitigated by keeping spec authoring strictly statement-only (`F2_SPEC_PROP_V1` / `F2_SPEC_ORACLE_V1` never receive `plan-v1`).
2. **Spec bugs / false alarms:** Mitigated by (a) calibrating every compiled bank on public examples only (`fg.compile_bank` disables `property_enabled` or `oracle_enabled` automatically if a check rejects any public example), (b) AST whitelist sandboxing (`d2._check_module` + `_F_SAFE_BUILTINS`), (c) calibrated `judge_time_limit_s * 1.15` stress timeout, and (d) explicit mandatory safety-state testing (0/32 offline FA, 0/5 live FA overnight).
3. **Check-code / hidden-test leakage:** Check code runs strictly in throwaway `--network=none --read-only` Docker containers and **never** enters `/workspace/`. Only raw failing input bytes go to `/workspace/.verify/case1.in`. Hidden tests are never read by any spec author, compiler, or live run.
4. **Confounding check content with trigger timing or frontier capacity:** Mitigated by exact trigger-matched controls (`F2-example`, `F2-blind`, `F2-sham`) sharing the identical gate trigger, delivery hook, prompt schema, and validator.
5. **Development state selection & single-draw variance:** Host-C PPHF states are small-sample development diagnostics (5 primary + 3 extension property-firing states, excluding judge artifacts `abc388_d` and `abc392_f`). Any H-F1/H-F2 effect on development states must be reported honestly as single-draw dev evidence (or multi-seed replicated) rather than population generalization without held-out validation.

---

## 4. Exact Arm Definitions

All F2 arms are registered in `fg/runner_fg.py` (`F2_ARMS`) and share identical frozen runtime, `plan-v1`, trigger detection, validation, and single-message delivery mechanics:

| Arm | Mode (`f2_augment`) | Spec Gate Mode | What Frontier Sees | Workspace `.verify` File | Frontier Calls | Research Role |
|---|---|---|---|---|---:|---|
| **`F2-replan`** | `replan` | `property` (pure, `reference_small` stripped & `ref_output` removed) | Statement + `plan-v1` + code + violated `POST-k` clause & diagnostic + **1 primary minimized counterexample** + candidate output/stderr/elapsed + static facts + budget | `case1.in` (data only) | <= 1 | **Primary F2** (H-F1, H-F2, H-F3) |
| **`F2-oracle-replan`** | `oracle-replan` | `oracle` (explicitly labelled bounded brute-force) | Same + **explicitly labelled bounded small-input brute-force oracle expected output** (1 primary witness; no `POST-k` prose) | `case1.in` (data only) | <= 1 | Labelled oracle upper bound (strictly separate from pure property) |
| **`F2-example`** | `example` | `property` (identical bank/gate/budget) | Statement + `plan-v1` + code + **1 primary minimized counterexample** + candidate output/stderr/elapsed **ONLY** (NO `POST-k` ID, NO property clause, NO diagnostic, NO relation, NO expected output) | `case1.in` (data only) | <= 1 | **Control for H-F2**: equal 1-witness cap isolates violated property text vs bare counterexample |
| **`F2-blind`** | `blind` | `property` (identical bank/gate/budget, default `blind_trigger='gate_fail'`) | Statement + `plan-v1` + code + static facts + budget **ONLY** (ZERO check evidence, ZERO counterexample, ZERO candidate output) | None | <= 1 | **Evidence-content control for H-F2** *(not a deployable policy)*: isolates spec evidence content vs frontier code review at identical gate-fail timing |
| **`F2-sham`** | `sham` | `property` (identical bank/gate/budget) | None (matched content-free verification review checkpoint) | None | 0 | **Control for H-F1**: isolates interruption/prompting effect |
| **`F2-at-fail`** *(optional)* | `at-fail` | `property` evaluated on G's first qualifying public failure | Statement + `plan-v1` + code + public failure report + any statement-only spec violation (1 primary witness) found on that failing candidate | `case1.in` if spec fires | <= 1 | **Cross-arm (public+spec)**: tests additive value of executable spec evidence at G's public-failure trigger |
| **`F2-at-fail-public`** *(optional)* | `at-fail-public` | None (same G qualifying public-failure trigger) | Statement + `plan-v1` + code + public failure report **ONLY** (same prefix, candidate, reviewer, and rendering as `F2-at-fail`; spec evidence removed) | None | <= 1 | **Matched public-only control for `F2-at-fail`**: isolates public-plus-spec vs public-only cleanly |

### 4.1 Arm Comparability & Post-First-Intervention Recheck Policy

To keep H-F2 an unconfounded **evidence-content contrast**, Stage-1 pins one shared verified bank, gate (`include_metamorphic=False`, `property` mode with `reference_small` stripped), local budget, equal witness count (`max_packet_witnesses=1` for both `F2-replan` and `F2-example`), and **`single_intervention=True`** (default in `fg.plan_f2`):

| Policy Flag | `F2-replan` / `F2-oracle-replan` | `F2-example` | `F2-blind` | `F2-sham` | `F2-at-fail` / `F2-at-fail-public` | Interpretation |
|---|---|---|---|---|---|---|
| **`single_intervention=True`** *(Stage-1 default)* | At most 1 augmentation; **0 post-intervention rechecks or cap notices** | At most 1 augmentation; **0 post-intervention rechecks** | At most 1 blind review; **0 rechecks** | At most 1 sham note; **0 rechecks** | At most 1 augmentation at first qualifying public fail; **0 rechecks** | **Clean evidence-only contrast** (H-F2): arms differ solely in the evidence provided in that single intervention |
| **`single_intervention=False`** *(whole-policy mode, `--allow-rechecks`)* | Local v2 `FGate` re-verification on later distinct public passes (0 API cost, up to `max_fresh_deliveries=3`) | Local re-verification with all `POST-k` / diagnostic text stripped (0 API cost) | Silent after first review (no check evidence leak) | Silent after first sham note | Silent on pass unless `at_fail_reverify_on_pass=True` (`F2-at-fail` only) | **Whole-policy evaluation** (includes local re-verification feedback loop; must not be conflated with evidence-only ablation) |

### 4.2 `F2-blind` Trigger Clarification (Evidence-Content Control, Not a Deployable Policy)

By default (`blind_trigger='gate_fail'`), **`F2-blind` triggers at the exact gate-fail moment**: the harness runs the same statement-only `property` spec gate on the public-passing candidate and invokes the frontier blind review *only* when the gate rejects that candidate.
- **What `F2-blind` knows vs. does not see:** Because the call fires only when the gate rejects the candidate, `F2-blind` receives **1 bit of timing/selection information** (the run was selected because a check fired), while receiving **zero evidence content** (no violated `POST-k` clause, no diagnostic, no counterexample input, no candidate output/stderr/timeout, no `/workspace/.verify/` file, and no post-review local re-verification).
- **Why it is an evidence-content control, not a deployable policy:** Conditioning invocation on `FGate` failure still requires running a spec bank to decide *when* to fire, so `F2-blind` under `blind_trigger='gate_fail'` cannot be deployed without the spec gate. Its sole experimental role is to hold trigger timing, selection set, prompt quality, and frontier capacity strictly constant against `F2-replan` and `F2-example` so any conversion delta measures the causal value of **specification evidence content** (H-F2). *(An unconditionally deployable blind audit would instead use `blind_trigger='first_public_pass'`, firing on every public-passing candidate—including all safety states—and paying a frontier call on 83–90% of attempts.)*

### 4.3 F2 vs G2 Parity (Structural Equivalence of Augmentation Calls)

To ensure that comparing specification-driven (F2) against diagnosis-driven (G2) plan augmentation measures **only the feedback evidence and trigger**, not prompt engineering quality, all default F2 v2 prompts (`F2-replan-v2`, `F2-oracle-replan-v2`, `F2-example-v2`, `F2-blind-v2`, `F2-at-fail-v2`, `F2-at-fail-public-v2`) structurally import and reuse G2's shared building blocks from `fg/g2_replan.py` (enforced by unit test `test_v2_prompts_share_g2_blocks_byte_identically` in `fg/test_f2.py`):

- **Shared verbatim between G2 (`G2-replan-v1`) and F2 (`F2-*-v2`):**
  1. **Local-model profile:** `g2_replan.LOCAL_MODEL_NOTE_G2` (9B model, 16k context, 4,096-token reply cap, whole-file rewrite failure modes).
  2. **4-class defect taxonomy & calibrated decision criteria:** `g2_replan.DEFECT_CRITERIA` (`IMPLEMENTATION`, `INCOMPLETE_GUIDANCE`, `ALGORITHMIC`, `SPEC_MISREAD`) and `g2_replan.DECISION_CRITERIA` (`RETAIN` / `REVISE` / `REPLACE`).
  3. **Recipe authoring rules & length/leakage rules:** `g2_replan.RECIPE_RULES_G2` (correctness-first, explicit `DELETE` by `L##` line numbers, distinct variable names, decomposed scalar intermediates, focused `(FIX)` tags, target time complexity), exact five headings in order (`g2_replan.RECIPE_HEADINGS`: `## Diagnosis`, `## Defect class`, `## Decision`, `## Plan to implement now`, `## Check`), no code blocks/snippets, no hidden-test speculation, ~360-word prompt target, and `MAX_WORDS_VALID = 850` validator cap.
  4. **Line-numbered candidate code:** `g2_replan.number_lines` (`L001: ...`) and `MAX_PROGRAM_CHARS = 16,000` clipping.
  5. **Parsing, recording & delivery structure:** `defect_class` and `decision` parsed, validated, and recorded in the run record and artifacts; delivered message rendered via `g2_replan.render_decision_line`, `g2_replan.section` (`## Diagnosis`, `## Plan to implement now`, `## Check`), and `g2_replan.PROCEDURE_TAIL_V2`.
  6. **Frontier call settings:** `gpt-6.2-sol`, `effort='medium'`, `max_completion_tokens=6000`, `timeout=300`, prompt-hash-bound artifact cache.
- **What differs (by experimental design):**
  1. **Trigger point:** G2 fires on qualifying public-test failures (`strict` / `defer` / `multi2`); primary F2 arms fire on authoritative public-test passes rejected by the statement-only executable spec gate (`F2-at-fail` matches G2's public-failure trigger).
  2. **Evidence packet & opening prompt paragraph:** G2 receives structured public-failure evidence, per-case public timings, attempt history, and trajectory telemetry; F2 receives mode-filtered statement-only executable spec evidence (`replan`: violated `POST-k` + diagnostic + minimized counterexample + candidate output/stderr/timing; `oracle-replan`: labelled small-input brute-force oracle mismatch; `example`: bare counterexample + candidate output/status; `blind`: no check evidence; `at-fail`: public failure report + executable spec results).
  3. **Workspace reproduction & local re-verification:** Non-blind F2 arms write failing input data only to `/workspace/.verify/caseN.in` (referenced in F2's delivery tail alongside `PROCEDURE_TAIL_V2`) and locally re-verify subsequent distinct public passes at 0 frontier cost.

*(Legacy `F2-*-v1` prompts remain registered in `F2_PROMPTS` and selectable via `prompt_id` / `--prompt-version v1` for versioned reference; cache keys bind both `prompt_id` and `prompt_sha256`.)*

---

## 5. Lower-Cost Spec Generation & Economic Analysis (H-F3)

### 5.1 Where Overnight Bank Tokens Went (Measured, `n=9` `d2-api` banks)

From `E:\CSC2108Local\fg-study\banks\d2-api-bundles`:
- Mean cost: **$0.03023/bank** (`1,018` prompt tokens, `2,819` completion tokens = `845` reasoning + `1,975` text; mean latency `39.2 s`).
- Character distribution across sections: `contract_md` **21.9%**, `check_postconditions` **19.1%**, helpers/imports **19.0%**, `gen_small` **13.0%**, `metamorphic_pairs` **9.8%**, `reference_small` **9.5%**, `gen_stress` **6.5%**, `validate_input` **1.3%**.

### 5.2 Three Concrete Cost Levers in F2

1. **Lean, single-purpose spec prompts (`F2_SPEC_PROP_V1` / `F2_SPEC_ORACLE_V1`, `effort='low'`, `max_completion_tokens=4000`):**
   - `F2_SPEC_PROP_V1` drops `metamorphic_pairs` (9.8% chars, 0/13 unique catches) and `reference_small` (9.5% chars), trims `contract_md` to 3–5 single-line `POST-k` bullets (~12% reduction), caps module target at `<= 90` lines, and lowers spec authoring `reasoning_effort` from `medium` (`~845` reasoning tokens) to `low` (`~250–350` reasoning tokens).
   - Expected tokens per `F2_SPEC_PROP_V1` bank: `~950` prompt + `~1,050–1,250` completion -> **~$0.0115–$0.0135/bank** (a **~55–62% reduction** from $0.0302).
   - Expected tokens per `F2_SPEC_ORACLE_V1` bank (drops `contract_md`, `check_postconditions`, `metamorphic_pairs`): `~900` prompt + `~1,100–1,350` completion -> **~$0.0120–$0.0145/bank**.
2. **Lazy authoring (`LazyBankProvider`, triggered ONLY on first public pass):**
   - On official C (`final-main`, 60 tasks × 3 seeds = 180 runs): **54/60 (90.0%)** tasks reach a public pass across 3 seeds (**50/60 = 83.3%** on a single cold seed; **14/20 = 70%** on hard tasks across 3 seeds, **12/20 = 60%** on 1 cold hard seed). Lazy authoring immediately skips all tasks that never pass public tests (30–40% of hard tasks).
3. **Optional statement-only difficulty/risk gate (`skip_difficulties=('easy',)`):**
   - On official C, `easy` tasks passed **60/60 (100%)** on hidden tests with **0 PPHF** (yet 20/20 reached public pass, wasting 37% of all lazy banks!). Skipping `easy` tasks reduces lazily banked tasks from **54/60 -> 34/60 (56.7%)** across 3 seeds, and from **50/60 -> 30/60 (50.0%)** on a single cold seed. *(Disabled by default in controlled dev-cohort tests; recommended for population deployment.)*
4. **Rare augmentation calls:** `F2-replan` fires only when the spec gate detects a violation: **8/180 (4.4%)** attempts in property mode (**11/180 = 6.1%** oracle) on official C (`~$0.0137/call`, matching `03_RESULTS.md` §5's historical `G-replan` rate). That adds only **$0.0006/attempt** (`$0.0008` oracle)!

### 5.3 Cost Comparison vs C, G, and B (Standard GPT-6.2-sol API Pricing; Cold vs Amortized Separate Endpoints)

Exact reference rates from `03_RESULTS.md` §5 (`final-main`, `n=180` attempts, 60 tasks × 3 seeds) and `fg-study` (`api-ledger-fg.json`):
- **C (`plan-v1`):** `$0.00951` cold / task (`$0.00317`/attempt amortized over 3 seeds).
- **G call (`G-replan`, arm-specific overnight rate from `03_RESULTS.md` §5):** `$0.0137`/call; triggers on `39/180 = 21.7%` of official-C attempts (`$0.00297`/attempt).
- **B (frontier-only):** `$0.01028`/attempt **both cold and amortized** (`$1.8496 / 180`; `$0.03084` per 3-seed task; hard tasks = `$0.01763`/attempt). Note that B's experimental prompt cache reduces study spend, not the fresh-problem cold baseline; C's `$0.00951` cold plan leaves only **`$0.00077`/attempt** of average cold headroom below B's `$0.01028`.

*(Provisional projection notice: lean `F2_SPEC_PROP_V1` / `F2_SPEC_ORACLE_V1` bank costs and retained detection rates below are estimates until measured empirically in Stage 2; always compare accuracy alongside cost and include upfront authoring + unsuccessful paid calls + amortization denominator.)*

| System | Est. Bank Cost (when authored) | **H-F3a: Cold Cost / Unseen Problem (1 seed)** | **H-F3b: Amortized Cost / Attempt (3 seeds)** | Total 3-Seed Task Cost | Cold H-F3a (`<= B $0.0103`) | Amortized H-F3b (`<= B $0.0103`) |
|---|---:|---:|---:|---:|---|---|
| **C** (`plan-v1` only) | — | `$0.0095` | `$0.0032` | `$0.0095` | Baseline (`-$0.0008` headroom) | Baseline |
| **B** (frontier-only, cached) | — | **`$0.0103`** | **`$0.0103`** | **`$0.0308`** | Reference | Reference |
| **C + G** (`G-replan` at `$0.0137`, 39/180) | — | `$0.0125` | `$0.0062` | `$0.0185` | **Unmet** (`+21%`) | Met (`-40%`) |
| **Overnight F** (upfront `D2_BUNDLE_V1`) | `$0.0302` | `$0.0397` | `$0.0132` | `$0.0397` | **Unmet** (`+286%`) | **Unmet** (`+29%`) |
| **F2-replan (lazy lean, all difficulties)** | `~$0.0125` | `$0.0205` (`0.0095 + 0.833*0.0125 + 0.044*0.0137`) | **`$0.0075`** (`0.0032 + 0.90*0.0125/3 + 0.0006`) | `$0.0226` | **Unmet** (`+99%`) | Projected Met (`-27%`) |
| **F2-replan (lazy lean + non-easy gate)** | `~$0.0125` | `$0.0164` (`0.0095 + 0.50*0.0125 + 0.0006`) | **`$0.0061`** (`0.0032 + 0.567*0.0125/3 + 0.0006`) | `$0.0184` | **Unmet** (`+59%`) | Projected Met (`-41%`) |
| **F2-oracle-replan (lazy lean + non-easy)** | `~$0.0135` | `$0.0171` | **`$0.0065`** | `$0.0196` | **Unmet** (`+67%`) | Projected Met (`-36%`) |

**Separate H-F3a (cold) vs H-F3b (amortized) conclusions (no conflation):**
- **H-F3a (Cold single-problem criterion from `00_PLAN.md §2` — `<= B`'s `$0.0103`/unseen problem) is UNMET under current projections:** Because C's `plan-v1` (`$0.00951`) leaves only **`$0.00077`** average cold headroom below B (`$0.01028`), any lazy spec bank costing `~$0.0125` pushes 1-seed cold cost to **`$0.0164–$0.0205`** (`+59%` to `+99%` above B). We **do not** claim amortized savings as support for the cold H-F3 criterion; achieving cold cost `<= B` would require either a substantially cheaper spec model/authoring pass or amortizing specs across attempts.
- **H-F3b (Amortized 3-seed endpoint, secondary):** On 3-seed workloads (the study's multi-seed protocol, denominator = 3 attempts/task), lazy lean F2 projects to **`$0.0061–$0.0075`/attempt** (`27–41%` below B's `$0.0103`, matching C+G's `$0.0062`/attempt while covering PPHF states where G is blind). On **hard tasks** specifically (where B costs `$0.0176/attempt` and C costs `$0.0164` cold / `$0.0055` amortized), amortized hard-task F2 projects to `$0.0055 + 0.70*$0.0135/3 + 0.17*$0.0137 = $0.0110/attempt` (`38%` below B's `$0.0176`).

---

## 6. Offline Verification & Gate Speedup

### 6.1 Opt-In Batched Gate Engineering (`fg/f_verify.py`)
Overnight `fg/f_offline.py` measurements (`fg-study/reports/f-offline/offline_results.json`, `n=45` official-C banked submissions) showed:
- `fixed_gate[oracle]` (no `_F_PROPERTIES_DISPATCHER` subprocess loop): median **2.204 s**, mean **2.819 s**
- `fixed_gate[stress]`: median **2.172 s**, mean **2.799 s**
- `fixed_gate[property]` (unbatched per-case `python -I` subprocesses + `metamorphic_pairs`): median **8.296 s**, mean **8.497 s**

Nearly **6.1 s** of overhead came from spawning ~45–85 fresh Python interpreters per public pass inside `_F_PROPERTIES_DISPATCHER` (plus extra candidate runs for `metamorphic_pairs`).
- **Frozen F preservation (`use_batched_worker=False` default):** `_F_PROPERTIES_DISPATCHER` and `_F_VALIDATE_DISPATCHER` are preserved **byte-for-byte identical to `c8361f5`** (enforced by unit test `test_legacy_dispatchers_match_c8361f5_and_are_default` in `fg/test_f_verify.py`). All frozen overnight F arms (`F-property`, `F-stress`, `F-sham`, `F-oracle`, `*-v2`) continue using the legacy per-case dispatchers unchanged.
- **Opt-in F2 batched worker (`use_batched_worker=True`, enabled only by `F2Controller` and `fg/f2_offline.py`):** `_F_PROPERTIES_BATCH_DISPATCHER` and `_F_VALIDATE_BATCH_DISPATCHER` run a persistent `BatchClient` worker (`_F_BATCH_MODULE_WORKER`) that compiles the AST-verified module **once** per worker process and **re-executes** the compiled code object into a brand-new module namespace on every request—eliminating module-level state leakage (mutable globals, caches, mutable default arguments) while avoiding per-case OS process spawns—with strict per-case wall timeouts via `select`, `SIGKILL` process-group cleanup, and automatic worker respawn on timeout or worker death (tested offline via stateful, timeout, and crash/restart fixtures). Combined with `include_metamorphic=False` (lean F2), expected property-gate wall time drops to **~2.3–2.8 s** (~3x speedup), matching `oracle` and `stress`.

### 6.2 Offline Detection Parity (Official C, `n=45`)
From overnight `fixed_gate` per-run counts (verified by `fg/f2_offline.py` and `fg/test_f2.py`):
- **Full `property`:** **8/13** PPHF detected (`postcondition`: 5, `TLE`: 3), **0/32** false alarms.
- **Lean `property-no-meta` (`include_metamorphic=False`):** **8/13** PPHF detected (`postcondition`: 5, `TLE`: 3), **0/32** false alarms — **100% identical detection** with zero metamorphic pairs!
- **Labelled `oracle`:** **11/13** PPHF detected (`oracle_mismatch`: 8, `TLE`: 3), **0/32** false alarms (+3 WA on `abc398_g@2110`, `abc399_e@2109`, `arc191_d@2108`).
- *(Note: `fg/f2_offline.py` and `fg/test_f2_integration.py` are implemented and guarded by `GPU_BATCH_ACTIVE`. Because `E:\CSC2108Local\fg2-study\ops-logs\GPU_BATCH_ACTIVE` was active during our run, live Docker timing measurements will be captured once the lead's GPU batch finishes.)*

---

## 7. Proposed Live Experiment (for Lead Execution)

### 7.1 Target States (Host-C Matched Cohort, Mandatory Safety States on Every F2 Arm)

Stage 1 measures **conversion conditional on selected existing-bank firings** on the development cohort (not population reach or lean-bank detection; those are evaluated separately in Stage 2 and pilot runs). All Stage-1 runs pin `single_intervention=True`, `max_packet_witnesses=1`, `include_metamorphic=False`, verified `plan-v1` artifacts, verified `d2-api` statement-only API bank provenance (with `reference_small` stripped in property mode), and **all 5 mandatory safety states on EVERY F2 arm** (`00_PLAN.md §4`):

- **8 property-firing host-C PPHF states** (5 primary + 3 extension from `03_RESULTS.md` §2.2–2.3, all have verified `d2-api` banks):
  - Primary (5): `abc391_d@2109`, `abc394_f@2108`, `abc394_f@2110`, `abc397_b@2109`, `abc398_g@2110`
  - Extension (3): `abc391_d@2111`, `abc394_f@2111`, `abc397_b@2113`
- **1 oracle-only host-C PPHF state:** `arc191_d@2109` (run under explicitly labelled `F2-oracle-replan` only)
- **5 mandatory safety states (assigned to EVERY F2 arm):** `abc387_f@2110`, `abc391_d@2108`, `arc191_a@2108`, `abc391_d@2113`, `abc397_b@2112` (expected 0 alerts and 0 paid frontier calls across all arms!)

| Arm | States Run | Expected Paid Aug. Calls | Paid Spec Calls | Est. Standard Cost (USD) | Est. Conservative Final (~6x) |
|---|---|---:|---:|---:|---:|
| **`F2-replan`** | 8 PPHF + **5 safety** | 8 (0 on safety) | 0 (reuse `d2-api`) | `~$0.11` | `~$0.66` |
| **`F2-example`** | 8 PPHF + **5 safety** | 8 (0 on safety) | 0 | `~$0.11` | `~$0.66` |
| **`F2-blind`** | 8 PPHF + **5 safety** | 8 (0 on safety) | 0 | `~$0.11` | `~$0.66` |
| **`F2-sham`** | 8 PPHF + **5 safety** | 0 | 0 | `$0.00` | `$0.00` |
| **`F2-oracle-replan`** *(labelled)* | 8 PPHF + 1 oracle-only + **5 safety** | 9 (0 on safety) | 0 | `~$0.12` | `~$0.74` |
| **Stage 1 Subtotal** | **66 local runs** | **33 requests** | **0 requests** | **`~$0.45`** | **`~$2.72`** |

*(Budget & reservation note: under the `fg2` ledger's byte-based conservative upper bound at `$60/1M` output tokens, each `max_completion_tokens=6000` call reserves `~$0.36+` while in flight and reconciles to actual conservative usage on completion; sequential execution of 33 calls stays well inside the `fg2` 150-request / `$15` conservative cap, which should be re-checked against live ledger actuals before queueing.)*

**Exact Stage-1 spec regeneration command:**
```powershell
python -m fg.plan_f2 f2s1 --stage1 --bank-dir E:\CSC2108Local\fg-study\banks\d2-api --out E:\CSC2108Local\fg2-study\reports\f2\stage1_pphf.specs.json
```

**Stage 2 — Lean Spec Authoring Validation (H-F3 Empirical Cost & Detection on the 7 Dev Tasks) + Prepared `F2-at-fail` Contrast:**
- Author fresh `F2_SPEC_PROP_V1` (`effort='low'`) on the **7 unique F-cohort tasks** (`abc387_f`, `abc391_d`, `abc394_f`, `abc397_b`, `abc398_g`, `arc191_a`, `arc191_d`) via `python -m fg.f2_specs author --kind property --compile` to directly measure real `F2_SPEC_PROP_V1` token counts, actual `$`/bank vs `$0.0302`, and offline detection/false alarms vs `D2_BUNDLE_V1` on those 7 development tasks: **7 requests (`~$0.09` standard / `~$0.54` conservative)**.
- Optionally author `F2_SPEC_ORACLE_V1` on the same 7 tasks: **7 requests (`~$0.10` standard / `~$0.60` conservative)**.
- Prepared (not run) **`F2-at-fail` vs `F2-at-fail-public` contrast** on G trigger states (clean public+spec vs public-only comparison with identical prefix, candidate binding, reviewer, and rendering):
  ```powershell
  python -m fg.plan_f2 f2af --at-fail-contrast --existing-bank-dir E:\CSC2108Local\fg-study\banks\d2-api --out E:\CSC2108Local\fg2-study\reports\f2\at_fail_contrast.specs.json
  ```
- **Stage 1 + Stage 2 Prop Subtotal:** **40 paid API requests (`~$0.54` standard / `~$3.26` conservative)**.

### 7.2 Locked Pre-Registered Support / Inconclusive / Refute Criteria

**Common pairing, delivery, and missing-response rules (locked before running):**
1. **Prefix & byte-binding validity:** Every run is paired with live host C on `(task_id, seed)` and verified for identical pre-trigger response prefix and exact `candidate_sha256 == judged_sha256` at trigger.
2. **Intent-to-treat (ITT) missing-response handling:** Any run with an API/transport error, ledger refusal, schema validation failure (`delivered=False`), or outer timeout is kept in the denominator and scored **0 (non-rescue)** under ITT (never dropped). A secondary per-protocol diagnostic count may be reported alongside, and if **>= 2/8** runs in any compared arm fail to deliver due to infrastructure/validation failure, that arm contrast is declared **Inconclusive (incomplete delivery)** rather than Support or Refute.
3. **Mandatory safety across all arms:** Every F2 arm (`F2-replan`, `F2-example`, `F2-blind`, `F2-sham`, `F2-oracle-replan`) is evaluated on all **5 safety states**; any false-alarm alert or hidden-test regression is reported per arm.

- **H-F1 (F2 converts detected defects where overnight F stalled; uses actual `F2-sham` outcomes):**
  - *Support:* `F2-replan` rescues **>= 4/8** PPHF states **AND** exceeds actual `F2-sham` rescues by **>= 3** (`F2-replan - F2-sham >= 3`, vs `1/8` historical overnight `F-property`) **AND** maintains **5/5 (0 regressions, 0 alerts)** on safety states.
  - *Inconclusive:* `F2-replan == 3/8` with `F2-replan > F2-sham`, **OR** `F2-replan >= 4/8` with `F2-replan - F2-sham` in `{1, 2}` (while maintaining `0/5` safety regressions), **OR** `>= 2/8` non-delivery errors in `F2-replan` or `F2-sham`.
  - *Refute:* `F2-replan <= 2/8`, **OR** `F2-replan <= F2-sham`, **OR** **>= 1/5** false-alarm regression on safety states.
- **H-F2 (violated property + counterexample > bare counterexample > blind review; `single_intervention=True`, `max_packet_witnesses=1`):**
  - *Support:* Full predicted ordering holds: `F2-replan >= F2-example + 1` **AND** `F2-example >= F2-blind + 1` **AND** `F2-replan >= F2-blind + 2` (with process evidence that `F2-replan` cites the violated `POST-k` clause accurately while `F2-blind` misses the hidden defect).
  - *Inconclusive:* Partial separation only — e.g., `F2-replan - F2-blind == 1`, **OR** `F2-replan >= F2-blind + 2` while `F2-replan == F2-example` (supports counterexample grounding, inconclusive for property prose alone), **OR** `F2-replan >= F2-example + 2` while `F2-example == F2-blind` (property text helps, bare example inconclusive), **OR** `>= 2/8` non-delivery errors in any arm.
  - *Refute:* `F2-blind >= F2-replan` (executable spec evidence adds nothing over blind review at matched timing) **OR** `F2-example > F2-replan` (property text degrades conversion vs isolated counterexample).
- **H-F3a (Cold single-problem cost `<= B`'s `$0.0103`/attempt — `00_PLAN.md §2` cold criterion):**
  - *Status:* **Unmet by current GPT-6.2-sol projections** (`~$0.0164–$0.0205` cold vs `$0.0103` B). Would only be *Supported* if empirical cold 1-seed mean cost `<= $0.0103`/attempt with `>= 7/8` PPHF detection and `0/5` safety FA; *Refuted* whenever empirical cold 1-seed mean cost `> $0.0103`/attempt.
- **H-F3b (Amortized 3-seed cost `<= B`'s `$0.0103`/attempt — secondary amortized endpoint, Stage-2 dev tasks):**
  - *Support:* Empirical `F2_SPEC_PROP_V1` mean cost **<= $0.015/bank** **AND** projected 3-seed amortized cost **<= $0.0080/attempt** (strictly below B's `$0.0103/attempt`) **AND** retained detection **>= 7/8** PPHF with **0/5** safety FA.
  - *Inconclusive:* Empirical bank cost in **`($0.015, $0.022]`** **OR** amortized 3-seed cost in **`($0.0080, $0.0103]`** **OR** retained detection **`== 6/8`** (with `0/5` safety FA).
  - *Refute:* Empirical bank cost **`> $0.022/bank`** **OR** amortized 3-seed cost **`> $0.0103/attempt`** **OR** retained detection **`<= 5/8`** **OR** safety FA **`> 0/5`**.

---

## 8. Implementation Inventory

| File | Purpose |
|---|---|
| `fg/f_verify.py` | Preserves `c8361f5` `_F_PROPERTIES_DISPATCHER` and `_F_VALIDATE_DISPATCHER` byte-for-byte for frozen F arms (`use_batched_worker=False` default); adds opt-in `use_batched_worker=True` (`_F_PROPERTIES_BATCH_DISPATCHER` / `_F_VALIDATE_BATCH_DISPATCHER` with per-request re-exec `BatchClient` eliminating module-level state leakage); `include_metamorphic` option; `distinct_failures` returned for F2 packets. |
| `fg/f2_specs.py` | `F2_SPEC_PROP_V1` & `F2_SPEC_ORACLE_V1` (sha256-hashed, statement-only, strict property/oracle separation), full-message `messages_sha256` + digest verification on load (`verify_f2_spec_bundle` / `load_f2_spec_bundle`), `verify_bank_provenance` (API source + allowlisted prompt hash + optional manifest), `strip_bank_for_property_mode` (AST caller check + `reference_small` stubbing + `ref_output` stripping), `author_f2_spec` via `fg.ledger_fg`, `compile_f2_bank`, `LazyBankProvider`, CLI (`--dry-run` supported). |
| `fg/f2_augment.py` | Default v2 prompts (`F2-replan-v2`, `F2-oracle-replan-v2`, `F2-example-v2`, `F2-blind-v2`, `F2-at-fail-v2`, `F2-at-fail-public-v2`) importing G2's shared building blocks verbatim from `fg/g2_replan.py` (v1 retained as selectable reference), `L001:` line-numbered mode-filtered sanitized nonce-delimited `build_f2_packet` (equal `max_witnesses=1` default), public-pass byte binding (`candidate_sha256 == judged_sha256`), full-message + response-digest-verified `F2CachedProvider` (refuse on mismatch, separate cache hits/fresh & replay historical/new spend), `single_intervention` flag, `F2Controller`, and `build_controller_from_spec`. |
| `fg/plan_f2.py` | Batch spec builder CLI importing `c2_plans.plan_v1_path_for` (supporting both `final-plans` and `pilot-plans`) with parent plan verification, bank provenance & sha256 pinning, `single_intervention=True` / `max_packet_witnesses=1` defaults, `--stage1` locked cohort preset (5 safety states on every F2 arm), `--at-fail-contrast` (`F2-at-fail` vs `F2-at-fail-public` on G trigger states), and `--pilot`. |
| `fg/runner_fg.py` | Minimal `# --- F2 arms ---` registration (`F2-replan`, `F2-oracle-replan`, `F2-example`, `F2-blind`, `F2-sham`, `F2-at-fail`, `F2-at-fail-public`) and hook wiring. |
| `fg/f2_offline.py` | Offline batched-gate detection & speedup evaluator (`use_batched_worker=True`, guarded by `GPU_BATCH_ACTIVE`). |
| `fg/test_f_verify.py` | Frozen Condition F tests plus `c8361f5` legacy dispatcher byte-parity and opt-in batched-worker tests. |
| `fg/test_f2.py` | Comprehensive offline unit test suite (no GPU, no API, no Docker) covering all F2 mechanisms, cache/byte binding, provenance, arm comparability, worker isolation/timeout/restart fixtures, and `at-fail` contrast. |
| `fg/test_f2_integration.py` | `FG_INTEGRATION=1` scripted-coder Docker + `judge-public` end-to-end integration test (guarded by `GPU_BATCH_ACTIVE`). |
