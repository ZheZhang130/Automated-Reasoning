# Final Condition H & Condition C+ Freeze Specification, Research Continuity & Threats to Validity

- **Freeze Status:** **FROZEN — READY FOR MONDAY 240-CELL INDEPENDENT VALIDATION**
- **Frozen Condition H:** **`H-P-Stress-EA`** (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`)
- **Frozen Condition C+:** **`C+` (`c-plus-v1` + shared `plan-v1` + `DELIVERY_G3_MATCHED`)**
- **Machine-Readable Freeze Manifest:** [final_freeze_manifest.json](exports/final_freeze_manifest.json)

---

## 1. Final Frozen Condition H (`H-P-Stress-EA`)

### 1.1 Exact Execution Architecture & Policy Definition

`H-P-Stress-EA` is a three-stage, outcome-blind, hash-bound hybrid architecture combining bounded local execution, decision-preserving early abort, zero-API conditional executable verification (`V1`), and guarded frontier takeover (`B-Guard`):

1. **Stage 1 — Bounded Local Attempt (`qwen3.5:9b`, vendored Ollama `0.40.19`, port `11435`, frozen-v6 loop):**
   - **Decision-preserving Turn-1 early abort (`EA`):** Turn 1 enforces `num_predict = 513` (`512 + 1`). Any problem requiring `>512` completion tokens on Turn 1 triggers immediate escalation on Turn 1 (~`5.0 s` GPU) with zero wasted multi-turn local generation.
   - **Tier-1 Clean Acceptance Gate:** Local Stage 1 admits a candidate into verification **only if** all of the following hold: `actions <= 3`, `repairs == 0`, `first_reply_tokens <= 512`, `elapsed_seconds <= 45.0`, `truncations == 0`, `format_errors == 0`, `public_failures == 0`, `public_hash_mismatches == 0`, and an authoritative public suite pass on the exact final `submission.py` SHA-256.
2. **Stage 1.5 — Zero-API Conditional Executable Timing Verification (`V1`, `h/verify_local.py`):**
   - Derives numeric complexity bounds **strictly from the public statement's *Constraints* section** (never from sample-output magnitudes, task IDs, difficulty labels, or hidden artifacts) and inspects candidate AST patterns.
   - If static complexity risk triggers (large constraints `>=10^4` or `N*M >= 10^6` combined with nested loops, quadratic collection operations, unmemoized recursion, or single loops over `>=10^6` scalar bounds), `infer_grammar` parses the *Input* specification, validates the inferred grammar against **public sample inputs** (`parse_instance`/`check_instance`), synthesizes `1–2` deterministic high-work inputs re-validated against that grammar, and times the candidate inside an isolated, network-less, read-only, `1g`-memory-capped `python:3.11-slim-bookworm` container (image ID pinned by Monday preflight) with an inner-only `2.0 s` execution cap. *(This targets high-work runtime scaling defects; it is not a proof of formal worst-case complexity or semantic correctness.)*
   - **Fail-closed contract:** Only `not_triggered` or `timing_passed` accepts locally (`$0` frontier spend). Timeout, runtime error, output limit, or unsupported grammar abstention escalates immediately to Stage 2.
3. **Stage 2 — Guarded Frontier Takeover (`gpt-6.2-sol`, `medium` effort, `8,000` completion-token cap, `180 s` timeout):**
   - Escalated tasks enter a clean frontier `B` session (zero contaminated local draft transferred).
   - **Guarded Early Stop (`B-Guard`):** Terminates cleanly immediately after Action 2 whenever all four conditions hold: `actions == 2`, `repairs == 0`, `exactly 2 completed stop-reason paid calls` with Turn-1 completion tokens `<= 1,024`, and an authoritative public pass on the exact Action-2 `submission.py` SHA-256; otherwise continues under frozen `B` limits (up to `28` requests).

### 1.2 Frozen H Cryptographic Pins (100% Unchanged Since Preregistration Commit `1f26a0a`)

| Artifact | Canonical SHA-256 / Git Blob |
|---|---|
| Selected Condition H (`H-P-Stress-EA`) policy hash | `896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d` |
| `h/firewall.py` (LF-SHA256 / Git blob) | `17b65457b46a0db0cec6208ad39ce9185ef49085fd6517b23d4822422835427a` / `89cf5414c17784a4a82b9e30088f0764bf45e465` |
| `h/h2_campaign.py` (LF-SHA256 / Git blob) | `01396599744f1882e9d3be454df0b0235612bf3a3d17e32480d0b162b9abb2e9` / `660b5fbd522ce82ba97b47fea6d2ceebe28c8bd3` |
| `h/ledger_h.py` (LF-SHA256 / Git blob) | `677018b170b816de01a406126ff6e5b9885d252d1eb9e5b9a8478eac2283f737` / `d5c1cc14fdde338907943138d31a65b8749a092c` |
| `h/policies.py` (LF-SHA256 / Git blob) | `1467dbaa3e7a23e4f13c38ec7508c5692556e232529b6377609f2fbcdc88df6a` / `c38e560e43edad7b6f65db63a0883439f4b61e4f` |
| `h/queue_h.py` (LF-SHA256 / Git blob) | `ebcbebbf06bb22144ba28832eb5d909404c6cb79d1854d243c071c3ce33e0fcc` / `384c39448712264c425b38e577480c713bbbe67f` |
| `h/reasoning_assist.py` (LF-SHA256 / Git blob) | `70b2bb092c3b29bfc751bb68b08775921442e40c82d5d516e9f1a772b04d42c6` / `747d172b0e1b3661252bc88c1a3834ceef2553fe` |
| `h/runner_h.py` (LF-SHA256 / Git blob) | `d8017743cb36a34bc52d4f5a09b1d1d04872e75181ebdcde481658b2db398714` / `e7806fed234b14fe7e484a141458d4b62ff02569` |
| `h/verify_local.py` (LF-SHA256 / Git blob) | `8590f0ab2cde681e6b64a71614deeab9353a84cf9694fee56203555e12ce32d6` / `0a003c32714d097bc31572b21d319e94ed9f9ef9` |
| All 8 frozen H1 + 11 H2 policy hashes | 19 / 19 verified invariant (full table in [final_freeze_manifest.json](exports/final_freeze_manifest.json)) |

---

## 2. Final Frozen Condition C+ Specification (Controlled Comparator for G)

Condition `C+` is the strict evidence-isolation control for Condition `G` (`G3-replan`) on Monday's 240-cell validation:

- **Matched with `G3-replan`:** Consumes the **exact same statement-bound `plan-v1` artifact** (`prompt_sha256 = f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6`, authored once per task at `gpt-6.2-sol`, `medium`, `8,000` tok, `600 s`, `inject-v1` SHA `e5d9ff35f486775d820fd14ed8681b5e4478b92fbd74b7a8d3934eddd28425cf`); identical `frozen-v6` local runtime (`20` actions, `3` repair groups, `600 s` coding clock, `180 s`/req); identical first-qualifying-public-failure trigger and action/repair/deadline guards; at most `1` replan call (`gpt-6.2-sol`, `medium`, `6,000` tok, `300 s`); byte-identical `DELIVERY_G3_MATCHED` delivery template (`c17e0e87c5f568b6beb5d55061062ebaee8ceb382fc63386a736e505bbfe6689`, `KEEP` leaves transcript unchanged).
- **Controlled Difference vs `G3-replan`:** The replan frontier call sends **only** the raw problem statement, the original `plan-v1`, and a generic public-failure notice (zero candidate code, zero tracebacks, zero failing test cases, zero trajectory telemetry). Verified dynamically on every call by Monday's `assert_c_plus_prompt_isolation` sentinel (`M04`).
- **Frozen `C+` Hashes:**
  - `c-plus-v1` system prompt SHA-256: `64ae0425daec79438c76f816b60e6ea45fc8ec5ff101e4e5493a8602b3642051`
  - `c-plus-v1` user template SHA-256: `baa92a836d5d83cc32fb6a89cb8dca50d4a44dcc587aa079087e1044a8eb8a0e`
  - `h/c_plus.py` LF-SHA256: `d90253f9edf3a8084e118716ffca1171627ad2ef51f4fd9ea70f99617b85f2ca` and `h/runner_c_plus.py` LF-SHA256: `59e5f457d007124607fa7736fc9acb50bba062d68ec2a6ead79b98202bac5590` (exact match to [final_freeze_manifest.json](exports/final_freeze_manifest.json); all `16/16` unit tests + live smoke + Monday real-runner tests passing).

---

## 3. Research Continuity Record (Five-Part Disposition Across Conditions A–G, C+, and H)

Condition H concludes the A–G automated reasoning investigation as a principled, empirically grounded synthesis — explicitly tracing every mechanism from A–G into one of five evidence-backed dispositions:

| Disposition | Mechanisms & Prior Evidence | Architectural Consequence in Frozen Condition H |
|---|---|---|
| **1. Retained directly** | **Condition A** (`qwen3.5:9b` local solver: `96/180` historical, fast on easy/clean medium, `18/113` public-pass/hidden-fail silent errors), **Condition B** (`gpt-6.2-sol` frontier: `174/180`), and **H1 `H-P`** (clean hash-bound local acceptance + guarded frontier takeover: `22/24` live, `0` paired losses, `31.78%/27.89%` matched savings vs B, exposed one clean quadratic TLE on two-seed study). | Forms the backbone of `H-P-Stress-EA`: clean bounded local attempt + guarded frontier takeover. |
| **2. Adapted** | **Condition F** (`F3` selected offline C/B audit caught `17/23` silent failures with `0/82` false alarms at `$0.348` across `24` calls / `23` tasks = `$0.0145/call`, `$0.0151/task` with retry) and H1's `512`-token acceptance cut (which previously burned up to `4,096` local tokens before discarding long drafts). | Adapted into **zero-API conditional `V1` sandboxed scaling verification** (targeting the exact clean-looking TLE failure class exposed by `abc356_e@2109`) and **decision-preserving Turn-1 `513`-token early abort** (`4.352 s` live GPU kernel mean, `$1.188/GPU-hr` matched break-even vs `B-Guard`). |
| **3. Implemented & tested in `H-AR` vs `R0`, omitted from final H** | Selective synthesis of **C/G** (concise algorithmic correction), **D** (invariant check), **E** (failure diagnosis), and **F** (optional counterexample witness) into a `<=400`-token `low`-effort post-evidence assist (`h-ar-v2`, SHA `3b3985d9...`) with explicit `ESCALATE`, paired against a `$0`-API `R0` evidence-echo control. | Executed prospectively on H2 (`4/4` zero-violation parses, `3/3` mathematically exact `ASSIST` plans, `1` active `ESCALATE`, `1` exploratory public repair on `abc392_d@2108` matching `B-live` `15/40`, `0` wrong accepts), but `C3 = INSUFFICIENT_EVIDENCE` (`n=1 < 6` primary gated cells, `0/1` primary rescues, `-$0.004976` net API). Preserved as a documented continuity candidate and omitted from Monday H. |
| **4. Rejected empirically or economically for this deployment** | **Universal upfront C planning** (`129/180`, but medium plans cost as much as guarded B), **standalone D/E** (`98/180` and `99/180`), **paid F3 review** (`~$0.0145/task` exceeds marginal savings), **G3 review on A failures** (`151/179`, `$0.01693` mean review above `$0.01179` break-even), **statement-only upfront routing `H-Route`** (5-fold CV failed to beat thresholded cascades), and **V2 Tier-2 differential recovery** (`0/2` required recoveries on H2 reserve; added `7.34 s` Attempt-2 GPU for `0%` matched API gain). | Omitted from Condition H; Condition `G` and Condition `C+` remain active comparators on Monday to isolate evidence-grounded replanning vs generic replanning. |
| **5. Insufficient evidence / open questions** | Prospective incremental benefit of `V1` over static `H-P-AST` (`C2(a)` unmet: `0` catches / `0` saves on 10 non-nested reserve accepts), Tier-2 recovery value across broader task distributions, statistically powered prospective `H-AR` rescue rate (`n >= 6` gated cells), `C+` vs `G` causal delta (tested Monday on 20 independent tasks × 3 seeds), and generalization to hard tasks or alternative hardware. | Reported transparently as open empirical questions rather than claimed wins; Monday's 240-cell validation directly resolves `H` vs `B`, `H` vs `B-Guard`, `H` vs `G`, `H` vs `C+`, and `G` vs `C+` on untouched data. |

---

## 4. Threats to Validity, Limitations & Scientific Boundary Conditions

1. **Unproven Prospective `V1` Gain & Alternate `H-P-AST` Reading:** All `10` reserve Tier-1 accepts were clean non-nested loops, so `C2(a)` was unmet (`0` catches, `0` saves vs `H-P-AST`), and an alternate literal §11.1 tie-break without §11.2 fallback eligibility would pick static ablation `H-P-AST`. We keep `H-P-Stress-EA` per §11.2 and expose V1 trigger/sandbox/abstention telemetry explicitly on Monday.
2. **Small Development Live Sample & Hard-Task Ceiling:** `live12` has `12` tasks (`3E/4M/5H`) at `1` seed, yielding an exact one-sided 95% upper bound of `22.09%` on paired loss even with `0/12` observed losses; local Qwen accepted `0` hard tasks across all `63` probes, confirming that local-to-frontier savings originate from easy/medium solves plus guarded frontier early termination.
3. **Frozen Judge Contract vs Statement Specification:** `csc2108-judge:0.2.1` enforces exact `Decimal`/string matching, producing shared failures on `abc392_d` (`10^-8` float tolerance) and `abc396_e` (multi-answer optimum). Both remain in the frozen `9/12` denominator and must be audited identically on Monday.
4. **Shadow `B-Guard` vs Live Guarded B:** Monday reconstructs `B-Guard` from unmodified frozen `B` runs (`M07`), saving a redundant 5th paid arm. Shadow reconstruction accurately captures API tokens and Action-2 submission verdicts (with read-only heredoc/snapshot recovery for Action-2 != final divergences), but cannot measure live wall-clock latency for `B-Guard` and remains subject to unresolved-shadow reporting bounds if arbitrary non-heredoc writes occur.
5. **Verifier Grammar Coverage & Host Sensitivity:** `V1` abstained conservatively (`unsupported_grammar`) on `2/14` (`14.3%`) unique reserve candidates (both Tier-2 hard tasks) and remains sensitive to concurrent CPU contention during Monday's dual-lane execution (explicitly monitored via exclusive container timing and reported `v1_verification` metrics).
6. **Hardware-Price Dependence & Reviewer Substitution:** All-in economics depend on GPU pricing (though `H-P-Stress-EA` achieves `$1.188/GPU-hr` matched break-even vs `B-Guard`, remaining positive even at `$1.00/GPU-hr`). Strategic review was performed by GPT-6.2 Astra rather than Claude Opus 5.5 due to weekly Claude quota exhaustion; every quantitative claim was independently re-derived from raw artifacts by GPT-6.2 Sol.
