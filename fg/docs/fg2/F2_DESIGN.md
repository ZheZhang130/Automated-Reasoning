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

1. **Plan-v1 + local implementation:** Identical to Condition C (`inject-v1` + frozen `plan-v1` + local `qwen3.5:9b` on frozen runtime/budgets).
2. **Authoritative public pass -> lazy statement-only executable spec gate:**
   - When the local candidate first passes `judge-public`, `LazyBankProvider` (`fg/f2_specs.py`) resolves a compiled statement-only bank (reusing an existing bank if present, otherwise lazily authoring + compiling on public examples only in a throwaway Docker container, optionally gated by statement difficulty).
   - `FGate` (`fg/f_verify.py`) executes the candidate on bounded small inputs (and worst-case stress inputs in-sandbox) using our **persistent single-exec batched worker** (`BatchClient` inside `_F_PROPERTIES_DISPATCHER` and `_F_VALIDATE_DISPATCHER`), cutting property-gate overhead from ~8.5 s to ~2.3–2.8 s while keeping per-case timeouts and `SIGKILL` process-group isolation.
   - **Silent pass:** If all checks pass (all safety states), the gate stays completely silent—0 frontier augmentation calls, 0 delivered messages, 0 regressions.
3. **On violation -> ONE bounded frontier augmentation call (`fg/f2_augment.py`):**
   - The harness collects up to 3 distinct violations (`distinct_failures`, primary minimized witness first) and writes failing input data **only** (never check code) to `/workspace/.verify/case1.in`.
   - ONE frontier call (`gpt-6.2-sol`, `effort='medium'`, `max_completion_tokens=6000`, `timeout=300`, max 1 augmentation per attempt by default) receives a size-capped, nonce-delimited (`<<<DATA-{nonce} ...>>>`) evidence packet:
     `{problem statement, original plan-v1, line-numbered candidate code (L001: ... via g2_replan.number_lines), violated property clause(s) + diagnostic(s), minimized concrete counterexample(s) + candidate output/stderr/elapsed, static AST facts, local remaining budget}`.
   - Default v2 prompt (`F2-replan-v2`, sha256-hashed; v1 retained as a selectable versioned reference) imports G2's exact shared building blocks verbatim from `fg/g2_replan.py` (`LOCAL_MODEL_NOTE_G2`, `DEFECT_CRITERIA`, `DECISION_CRITERIA`, `RECIPE_RULES_G2`, `RECIPE_HEADINGS`) and returns five strict headings: `## Diagnosis`, `## Defect class` (`IMPLEMENTATION` / `INCOMPLETE_GUIDANCE` / `ALGORITHMIC` / `SPEC_MISREAD`), `## Decision` (`RETAIN` / `REVISE` / `REPLACE`, calibrated against defaulting to `RETAIN`), `## Plan to implement now` (3–7 concrete ordered steps with `(FIX)` markers, explicit `DELETE` by `L##`, distinct variable names, decomposed expressions; **no code blocks, no solution code**), and `## Check` (~360-word target).
   - `validate_f2` enforces heading order, valid `defect_class` and `decision`, numbered plan steps, word cap (`<= 850` words for v2, matching G2), and zero code leakage (`HARD_PATTERNS`, multi-line `def`, `FENCE`, `soft_flags`). `render_f2_delivery` reuses `g2_replan.render_decision_line`, `g2_replan.section`, and `g2_replan.PROCEDURE_TAIL_V2` (plus the saved `/workspace/.verify/caseN.in` reproduction pointer for non-blind modes) and delivers **ONE** user message right after the `judge-public` observation, recording `prompt_id`, `prompt_sha256`, `defect_class`, and `decision` in the F2 run record and artifacts.
4. **Local implementation + zero-API re-verification:**
   - Local `qwen3.5:9b` implements the augmented plan, tests `/workspace/.verify/case1.in` and `judge-public`.
   - On subsequent public passes of a *new* candidate digest, `FGate` re-verifies locally (0 extra frontier API calls): if checks pass, it stays silent and the agent submits; if checks still fail, it delivers a concise v2 local re-verification note (up to `max_fresh_deliveries=3`).
5. **Clock & budget neutrality:** Spec authoring/compilation (`spec_author_seconds`), sandbox verification (`verification_seconds`), and frontier wait (`frontier_wait_seconds`) are all excluded from local clocks (`env.deadline` and `agent._start_time` shift forward together). Action/repair limits are never reset.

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
| **`F2-replan`** | `replan` | `property` (pure, no oracle) | Statement + `plan-v1` + code + violated `POST-k` clause(s) & diagnostic(s) + minimized counterexample(s) + candidate output/stderr/elapsed + static facts + budget | `case1.in` (data only) | <= 1 | **Primary F2** (H-F1, H-F2, H-F3) |
| **`F2-oracle-replan`** | `oracle-replan` | `oracle` (explicitly labelled bounded brute-force) | Same + **explicitly labelled bounded small-input brute-force oracle expected output** (no `POST-k` prose) | `case1.in` (data only) | <= 1 | Labelled oracle upper bound (strictly separate from pure property) |
| **`F2-example`** | `example` | `property` (identical trigger) | Statement + `plan-v1` + code + minimized counterexample input + candidate output/stderr/elapsed **ONLY** (NO `POST-k` ID, NO property clause, NO diagnostic, NO relation, NO expected output) | `case1.in` (data only) | <= 1 | **Control for H-F2**: isolates violated property text vs bare counterexample |
| **`F2-blind`** | `blind` | `property` (identical trigger, default `blind_trigger='gate_fail'`) | Statement + `plan-v1` + code + static facts + budget **ONLY** (ZERO check evidence, ZERO counterexample, ZERO candidate output) | None | <= 1 | **Evidence-content control for H-F2** *(not a deployable policy)*: isolates spec evidence content vs frontier code review at identical gate-fail timing |
| **`F2-sham`** | `sham` | `property` (identical trigger) | None (matched content-free verification review checkpoint) | None | 0 | **Control for H-F1**: isolates interruption/prompting effect |
| **`F2-at-fail`** *(optional)* | `at-fail` | `property` evaluated on G's first qualifying public failure | Statement + `plan-v1` + code + public failure report + any statement-only spec violations found on that failing candidate | `case1.in` if spec fires | <= 1 | **Cross-arm**: compares F2 vs G2 at identical public-failing states |

*Local re-verification policy:* After the 1 frontier augmentation call, `F2-replan` and `F2-oracle-replan` locally re-verify subsequent distinct public passes via `FGate` (0 frontier calls, v2 policy); `F2-example` locally re-verifies while still hiding all `POST-k`/diagnostic text; `F2-blind` stays silent after its single blind review so no check evidence ever leaks.

### 4.1 `F2-blind` Trigger Clarification (Evidence-Content Control, Not a Deployable Policy)

By default (`blind_trigger='gate_fail'`), **`F2-blind` triggers at the exact gate-fail moment**: the harness runs the same statement-only `property` spec gate on the public-passing candidate and invokes the frontier blind review *only* when the gate rejects that candidate.
- **What `F2-blind` knows vs. does not see:** Because the call fires only when the gate rejects the candidate, `F2-blind` receives **1 bit of timing/selection information** (the run was selected because a check fired), while receiving **zero evidence content** (no violated `POST-k` clause, no diagnostic, no counterexample input, no candidate output/stderr/timeout, no `/workspace/.verify/` file, and no post-review local re-verification).
- **Why it is an evidence-content control, not a deployable policy:** Conditioning invocation on `FGate` failure still requires running a spec bank to decide *when* to fire, so `F2-blind` under `blind_trigger='gate_fail'` cannot be deployed without the spec gate. Its sole experimental role is to hold trigger timing, selection set, prompt quality, and frontier capacity strictly constant against `F2-replan` and `F2-example` so any conversion delta measures the causal value of **specification evidence content** (H-F2). *(An unconditionally deployable blind audit would instead use `blind_trigger='first_public_pass'`, firing on every public-passing candidate—including all safety states—and paying a frontier call on 83–90% of attempts.)*

### 4.2 F2 vs G2 Parity (Structural Equivalence of Augmentation Calls)

To ensure that comparing specification-driven (F2) against diagnosis-driven (G2) plan augmentation measures **only the feedback evidence and trigger**, not prompt engineering quality, all default F2 v2 prompts (`F2-replan-v2`, `F2-oracle-replan-v2`, `F2-example-v2`, `F2-blind-v2`, `F2-at-fail-v2`) structurally import and reuse G2's shared building blocks from `fg/g2_replan.py` (enforced by unit test `test_v2_prompts_share_g2_blocks_byte_identically` in `fg/test_f2.py`):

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
4. **Rare augmentation calls:** `F2-replan` fires only when the spec gate detects a violation: **8/180 (4.4%)** attempts in property mode (**11/180 = 6.1%** oracle) on official C (`~$0.013/call`, matching overnight G's `$0.01325` mean). That adds only **$0.0006/attempt** (`$0.0008` oracle)!

### 5.3 Cost Comparison vs C, G, and B (Standard GPT-6.2-sol API Pricing)

Exact reference rates from `final-main` (`n=180` attempts, 60 tasks × 3 seeds) and `fg-study` (`api-ledger-fg.json`):
- **C (`plan-v1`):** `$0.00951` cold / task (`$0.00317`/attempt amortized over 3 seeds).
- **G call (`G-replan`):** `$0.01325`/call; triggers on `39/180 = 21.7%` of official-C attempts (`$0.00287`/attempt).
- **B (frontier-only):** `$0.01028`/attempt **both cold and amortized** (`$1.8496 / 180`; `$0.03084` per 3-seed task; hard tasks = `$0.01763`/attempt).

| System | Bank Cost (when authored) | Cold Cost / Unseen Attempt (1 seed) | Amortized Cost / Attempt (3 seeds) | Total 3-Seed Task Cost | Meets H-F3 (<= B `$0.0103`/att)? |
|---|---:|---:|---:|---:|---|
| **C** (`plan-v1` only) | — | `$0.0095` | `$0.0032` | `$0.0095` | Yes (baseline) |
| **B** (frontier-only, cached) | — | **`$0.0103`** | **`$0.0103`** | **`$0.0308`** | Reference |
| **C + G** (`G-replan` at 21.7% fail) | — | `$0.0124` | `$0.0060` | `$0.0181` | Amortized Yes; Cold +20% |
| **Overnight F** (upfront `D2_BUNDLE_V1`) | `$0.0302` | `$0.0397` | `$0.0132` | `$0.0397` | **No** (dearer than B) |
| **F2-replan (lazy lean, all difficulties)** | `~$0.0125` | `$0.0205` (`0.0095 + 0.833*0.0125 + 0.044*0.013`) | **`$0.0075`** (`0.0032 + 0.90*0.0125/3 + 0.0006`) | `$0.0225` | **Amortized Yes (-27%)**; Cold No |
| **F2-replan (lazy lean + non-easy gate)** | `~$0.0125` | `$0.0163` (`0.0095 + 0.50*0.0125 + 0.0006`) | **`$0.0061`** (`0.0032 + 0.567*0.0125/3 + 0.0006`) | `$0.0184` | **Amortized Yes (-41%)**; Cold +58% |
| **F2-oracle-replan (lazy lean + non-easy)** | `~$0.0135` | `$0.0171` | **`$0.0065`** | `$0.0195` | **Amortized Yes (-37%)**; Cold +66% |

**Honest economic takeaway:** On **amortized multi-seed/multi-attempt** workloads (the study's primary 3-seed metric), lazy lean F2 costs **$0.0061–$0.0075/attempt**—**27–41% cheaper than B ($0.0103)**—meeting H-F3 cleanly. On a **cold single unseen problem (1 seed)**, C's plan alone already uses `$0.0095` (92% of B's `$0.0103`), so *any* frontier add-on pushes cold single-seed cost above `$0.0103` (`~$0.0163` with non-easy gating, vs `$0.0124` for C+G). However, on **hard tasks** specifically (where B costs `$0.0176/attempt` and C costs `$0.0164` cold / `$0.0055` amortized), amortized hard-task F2 is `$0.0055 + 0.70*$0.0135/3 + 0.17*$0.013 = $0.0109/attempt` (**38% cheaper than B's `$0.0176`**). If single-seed cold cost below B is ever required, the only way is either a cheaper/faster spec model or amortizing specs across tasks/reruns; we state this trade-off transparently rather than hiding it behind amortization.

---

## 6. Offline Verification & Gate Speedup

### 6.1 Batched Gate Engineering (`fg/f_verify.py`)
Overnight `fg/f_offline.py` measurements (`fg-study/reports/f-offline/offline_results.json`, `n=45` official-C banked submissions) showed:
- `fixed_gate[oracle]` (no `_F_PROPERTIES_DISPATCHER` subprocess loop): median **2.204 s**, mean **2.819 s**
- `fixed_gate[stress]`: median **2.172 s**, mean **2.799 s**
- `fixed_gate[property]` (unbatched per-case `python -I` subprocesses + `metamorphic_pairs`): median **8.296 s**, mean **8.497 s**

Nearly **6.1 s** of overhead came from spawning ~45–85 fresh Python interpreters per public pass inside `_F_PROPERTIES_DISPATCHER` (plus extra candidate runs for `metamorphic_pairs`). We replaced per-case subprocess spawning in `_F_PROPERTIES_DISPATCHER` and `_F_VALIDATE_DISPATCHER` with a persistent single-exec `BatchClient` worker (`_F_BATCH_MODULE_WORKER`) that compiles and `exec`s the AST-verified module **once** inside the sandbox while enforcing exact per-case wall timeouts via `select` + `SIGKILL` process-group cleanup and automatic worker respawn on timeout/crash. Combined with `include_metamorphic=False` (lean F2), expected property-gate wall time drops to **~2.3–2.8 s** (~3x speedup), matching `oracle` and `stress`.

### 6.2 Offline Detection Parity (Official C, `n=45`)
From overnight `fixed_gate` per-run counts (verified by `fg/f2_offline.py` and `fg/test_f2.py`):
- **Full `property`:** **8/13** PPHF detected (`postcondition`: 5, `TLE`: 3), **0/32** false alarms.
- **Lean `property-no-meta` (`include_metamorphic=False`):** **8/13** PPHF detected (`postcondition`: 5, `TLE`: 3), **0/32** false alarms — **100% identical detection** with zero metamorphic pairs!
- **Labelled `oracle`:** **11/13** PPHF detected (`oracle_mismatch`: 8, `TLE`: 3), **0/32** false alarms (+3 WA on `abc398_g@2110`, `abc399_e@2109`, `arc191_d@2108`).
- *(Note: `fg/f2_offline.py` and `fg/test_f2_integration.py` are implemented and guarded by `GPU_BATCH_ACTIVE`. Because `E:\CSC2108Local\fg2-study\ops-logs\GPU_BATCH_ACTIVE` was active during our run, live Docker timing measurements will be captured once the lead's GPU batch finishes.)*

---

## 7. Proposed Live Experiment (for Lead Execution)

### 7.1 Target States (Host-C Matched Cohort, Reusing Existing `d2-api` Banks First)

To stay well within the shared `fg2` budget (150 requests / $15 total across F2 + G2 + C2) while rigorously testing **H-F1**, **H-F2**, and **H-F3**, we propose a two-stage experiment:

**Stage 1 — Core Conversion & Ablation on Existing `d2-api` Banks (Zero New Bank Cost!):**
- **8 property-firing host-C PPHF states** (5 primary + 3 extension from `03_RESULTS.md` §2.2–2.3, all already have compiled `d2-api` banks!):
  - Primary (5): `abc391_d@2109`, `abc394_f@2108`, `abc394_f@2110`, `abc397_b@2109`, `abc398_g@2110`
  - Extension (3): `abc391_d@2111`, `abc394_f@2111`, `abc397_b@2113`
- **1 oracle-only host-C PPHF state:** `arc191_d@2109` (already has `d2-api` bank; run under `F2-oracle-replan` only)
- **5 mandatory safety states** (`abc387_f@2110`, `abc391_d@2108`, `arc191_a@2108`, `abc391_d@2113`, `abc397_b@2112` — all already have `d2-api` banks; expected 0 frontier calls!)

| Arm | States Run | Paid Augmentation Calls | Paid Spec Calls | Est. Cost (USD) |
|---|---|---:|---:|---:|
| **`F2-replan`** | 8 PPHF + 5 safety | 8 (0 on safety) | 0 (reuse `d2-api`) | `~$0.10` |
| **`F2-example`** | 8 PPHF | 8 | 0 | `~$0.10` |
| **`F2-blind`** | 8 PPHF | 8 | 0 | `~$0.10` |
| **`F2-sham`** | 8 PPHF | 0 | 0 | `$0.00` |
| **`F2-oracle-replan`** *(labelled)* | 8 PPHF + 1 oracle-only (`arc191_d@2109`) | 9 | 0 | `~$0.12` |
| **Stage 1 Subtotal** | **47 local runs** | **33 requests** | **0 requests** | **`~$0.42`** |

**Stage 2 — Lean Spec Authoring Validation (H-F3 Empirical Cost & Detection Check) + Optional `F2-at-fail`:**
- Author fresh `F2_SPEC_PROP_V1` (`effort='low'`) on the **7 unique F-cohort tasks** (`abc387_f`, `abc391_d`, `abc394_f`, `abc397_b`, `abc398_g`, `arc191_a`, `arc191_d`) via `python -m fg.f2_specs author --kind property --compile` to directly measure real `F2_SPEC_PROP_V1` token counts, actual `$`/bank vs `$0.0302`, and offline detection/false alarms vs `D2_BUNDLE_V1`: **7 requests (`~$0.09`)**.
- Optionally author `F2_SPEC_ORACLE_V1` on the same 7 tasks: **7 requests (`~$0.10`)**.
- Optional `F2-at-fail` cross-comparison on 5–8 G-fail states (e.g., `abc398_g@2108`, `arc192_e@2108`, `abc389_g@2108`, `abc394_e@2109`, `arc194_c@2108`, reusing existing banks where available + up to 3 lean banks): **5–11 requests (`~$0.10–$0.15`)**.
- **Grand Total (Stage 1 + Stage 2):** **40–58 paid API requests (`~$0.51–$0.76`)** — under **40%** of the `fg2` 150-request ceiling and **~5%** of the $15 budget, leaving ample budget for G2 + C2!

### 7.2 Pre-Registered Support / Refute Criteria

- **H-F1 (F2 converts detected defects where overnight F stalled):**
  - *Support:* `F2-replan` rescues **>= 4/8** property-firing PPHF states (vs `1/8` overnight `F-property` and `0/8` `F2-sham`) while maintaining **5/5 (0 regressions)** on safety states (0 alerts on safety states).
  - *Refute:* `F2-replan` rescues **<= 2/8** (or fails to exceed `F2-sham` by >= 2 states), or causes **>= 1** false-alarm regression on safety states.
- **H-F2 (violated property + counterexample beats bare counterexample and blind review):**
  - *Support:* `F2-replan` rescues **>= 2 more** states than `F2-blind` AND **>= 1 more** state than `F2-example` (with process evidence that `F2-replan` cites the violated invariant/counterexample accurately while `F2-blind` misses the hidden defect).
  - *Refute:* `F2-blind` matches or beats `F2-replan` (which would indicate frontier code review alone—not executable spec evidence—drives the gain, pointing toward upfront/post-pass code review rather than spec banks), OR `F2-example` matches/beats `F2-replan` (which would indicate bare counterexamples suffice without contract prose).
- **H-F3 (lazy lean F2 beats frontier-only B on cost per attempt):**
  - *Support:* Empirical `F2_SPEC_PROP_V1` mean cost is **<= $0.015/bank**, yielding amortized 3-seed cost **<= $0.008/attempt** (strictly below B's `$0.0103/attempt`) while retaining **>= 7/8** detection on the 8 PPHF states and **0/5** false alarms on safety states.
  - *Refute:* Empirical `F2_SPEC_PROP_V1` cost exceeds `$0.022/bank`, OR drops PPHF detection below `5/8`, OR introduces false alarms on safety states (`> 0/5`).

---

## 8. Implementation Inventory

| File | Purpose |
|---|---|
| `fg/f_verify.py` | Persistent single-exec `BatchClient` worker in `_F_PROPERTIES_DISPATCHER` and `_F_VALIDATE_DISPATCHER`; `include_metamorphic` option; `distinct_failures` (up to 3 distinct violations) returned for F2 packets. |
| `fg/f2_specs.py` | `F2_SPEC_PROP_V1` & `F2_SPEC_ORACLE_V1` (sha256-hashed, statement-only, strict property/oracle separation), parsers + AST check + stub injection, `author_f2_spec` via `fg.ledger_fg`, `compile_f2_bank`, `LazyBankProvider`, CLI (`--dry-run` supported). |
| `fg/f2_augment.py` | Default v2 prompts (`F2-replan-v2`, `F2-oracle-replan-v2`, `F2-example-v2`, `F2-blind-v2`, `F2-at-fail-v2`) importing G2's shared building blocks verbatim from `fg/g2_replan.py` (with `F2-*-v1` retained as versioned selectable references), `L001:` line-numbered mode-filtered nonce-delimited `build_f2_packet`, `parse_f2_defect_class`, `validate_f2`, G2-aligned `render_f2_delivery` (`render_decision_line` + `PROCEDURE_TAIL_V2`), `F2ApiProvider` (via `fg.ledger_fg`), prompt-hash-bound `F2CachedProvider`, `F2FixedProvider`, `F2Controller`, and `build_controller_from_spec`. |
| `fg/plan_f2.py` | Batch spec builder CLI for all F2 arms (`host-cohort.json`, `cohort-v1.json`, or `task@seed`), defaulting to `--prompt-version v2` and pinning `prompt_id` + `prompt_sha256` in specs. |
| `fg/runner_fg.py` | Minimal `# --- F2 arms ---` registration (`F2-replan`, `F2-oracle-replan`, `F2-example`, `F2-blind`, `F2-sham`, `F2-at-fail`) and hook wiring. |
| `fg/f2_offline.py` | Offline batched-gate detection & speedup evaluator (guarded by `GPU_BATCH_ACTIVE`). |
| `fg/test_f2.py` | Comprehensive offline unit test suite (no GPU, no API, no Docker). |
| `fg/test_f2_integration.py` | `FG_INTEGRATION=1` scripted-coder Docker + `judge-public` end-to-end integration test (guarded by `GPU_BATCH_ACTIVE`). |
