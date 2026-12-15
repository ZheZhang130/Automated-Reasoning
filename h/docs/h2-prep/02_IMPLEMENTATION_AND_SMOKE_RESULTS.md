# 02 — Implementation Inventory, Policy Fingerprints & Live Smoke Results

All preliminary H2 engineering lives strictly under `h/` (`0` frozen A–G files touched). Live Docker, Ollama, and bounded API smokes used exclusively already-exposed consumed tasks (`0` H2-reserve or validation tasks touched).

---

## 1. Implemented H2 Architecture & Module Inventory

| Module | Lines | Role & Key Deployable Symbols |
|---|---:|---|
| [`h/verify_local.py`](../../verify_local.py) | 2,980 | Zero-API local executable verification (`SCHEMA = 'csc2108-h2-verify-local-v1'`): constraints-only parser (`parse_constraints` — never reads sample outputs), fail-closed AtCoder grammar recognizer & validator (`infer_grammar`, `build_model`, `check_instance`, `render_instance`, `parse_instance`, `validate_witness_input`), broad static complexity trigger (`evaluate_static_complexity_risk`) + clean AST veto (`ast_nested_loop_veto`), Docker `V1` timing (`run_timing_verification`, `python:3.11-slim-bookworm`, `--network none`, `--memory 1g`, `2.0 s` cap excluding container startup), and bounded Tier-2 `V2` differential verifier (`run_tier2_diff_verification`, `513–1,024` tokens, grammar checked *before* Ollama, Attempt-2 `seed + 10007`, `<=3` actions / `<=15 s`, `8` deterministic inputs, `5.0 s` cap). |
| [`h/reasoning_assist.py`](../../reasoning_assist.py) | 911 | Selective post-evidence code-free frontier reasoning assist (`PROMPT_ID = 'h-ar-v2'`, `EFFORT = 'low'`, `ASSIST_MAX_COMPLETION_TOKENS = 400`, `INPUT_CAP_CHARS = 9000`, `ONE_ASSIST_CALL_PER_CELL = True`, `NO_RETRY = True`): canonical `prompt_sha256()` / `definition()`, deployable zero-leakage eligibility (`evaluate_assist_eligibility`, `E0`, `T1-V1`, `T1-V2`, `T2`, `VALUE_GATE_MIN_STATEMENT_CHARS = 950`, `ForbiddenFieldError`), nonce-fenced `build_assist_messages()`, fail-closed anti-code-dump validator (`parse_assist` with 11 logged violation tags, explicit ASCII math/typography whitelist, context-aware code vs English prose keyword checks, math-neutralized `symbol_density <= 0.12`, `ast_span`, `copy_through`), E-style `format_delivery_message()` / `format_reopen_payload()`, single-slot ledger caller (`request_reasoning_assist`), and Section 4.7 `build_har_accounting_row()`. |
| [`h/policies.py`](../../policies.py) | 335 | Preserves all `8` frozen H1 `POLICY_DEFINITIONS` byte-identically; adds `8` H2 policy definitions (`H2_POLICY_DEFINITIONS`), `stage1_turn1_num_predict()`, `verification_kind()`, `is_har_mode()`, `har_value_gate_enabled()`, `har_g3_mode()`, and `H2_LOCAL_CUTS` (`H-AR-Repair`: `<=4` actions / `45 s`; `H-AR-Attempt2-Assisted`: `<=4` actions / `30 s`). |
| [`h/runner_h.py`](../../runner_h.py) | 1,413 | Wires Turn-1 `num_predict` cap (`513` or `1,025`) for `H-P-EA*` modes, `V1`/`V2`/`AST` verification stages, and `H-AR` repair + `G1–G4` post-repair gates (`har_g3_mode = 'assisted_diff'`, `g3_seed_offset = 20011`, total added local budget `80.0 s`) while keeping frozen H1 modes invariant. |
| [`h/test_verify_local.py`](../../test_verify_local.py) | 735 | `17` offline unit tests covering constraint parsing, grammar abstention, static triggers, `V1`/`V2` fail-closed paths, H1 policy invariance, and runner integration. |
| [`h/test_reasoning_assist.py`](../../test_reasoning_assist.py) | 1,393 | `149` offline unit tests covering parser fuzzing (code dumps vs math/English prose), zero-leakage sentinels, ledger refusal/replay, Section 4.7 accounting, 232-cell audit-pool reproduction, witness validation, and `EA`/`H-AR` runner integration. |

**Full Offline Unit Suite Status:** `244/244` H / C+ / Monday unit tests passing (`149` `h.test_reasoning_assist` + `17` `h.test_verify_local` + `45` `h.test_h` + `16` `h.test_c_plus` + `17` `h.monday.test_monday`) plus `262` FG regression tests intact (`246` passed, `16` skipped).

---

## 2. Canonical SHA-256 Policy & Prompt Fingerprints

### 2.1 Frozen H1 Policies (100% Invariant vs Base Commit `656ba427`)

| H1 Policy | Canonical SHA-256 (`policies.policy_sha256`) |
|---|---|
| `H-R` | `a2e1c666549f76db924bd11532bdae4267f15b9ede84c27ba2a894b1795b25cc` |
| `H-P` | `23411ad1c4e8d2348073b59d7f374ce7f5279b46db67b8b5618aad0300851768` |
| `B-live` | `5dc7a0bfba9c1fd85a7e00e42221c2857b122838a88dfc8ddb7dd305cfc8e9f0` |
| `local-probe` | `7768abcf967eca95d2a8a737f81db45faade75324b52f7a509965a26c6d0911b` |
| `H-R-Strict` | `f7fc742668adbd52aed8578f54ff0b6811afec64cc97b87c5336e99ab82c272f` |
| `H-R30` | `df2ef6d302308b338097b02987d0f90e2cb7df7438ec4c4349f89831a9eec68d` |
| `H-R-Clean30` | `2438e710d93dfbbc4b7c5d010da171149de91f854763b33da858262e4b4b724b` |
| `H-P-Skip` | `12906694590aa1c71ae51421be1097c7844b81c2dee49cc9dca48a25d64e7081` |

### 2.2 New H2 Policies & `H-AR` Prompt / Definition Fingerprints

| H2 Policy / Artifact | Key Configuration | Canonical SHA-256 |
|---|---|---|
| `H-P-Stress` | `H-P` + `V1` timing (`<=512` tok) | `bd920e6751755acbcd794338279c3dba155c4b3a5f74c702702f204f2c257826` |
| `H-P-Verify` | `H-P` + `V1` + `V2` Tier-2 diff (`<=1,024` tok) | `02fb4e9af68c754d5f5d4136ec68bfd524b5b009d8cb2cd1cc7656ece1489b5d` |
| `H-P-AST` | `H-P` + clean constraints-only AST veto ablation | `c091c07fa3c959685d4bbbaf4c5b91229553acf1e8790bff5ba1a1a13fcc1d05` |
| `H-P-EA` | `H-P` + Turn-1 early abort (`num_predict=513`) | `ccb77bab7159f7ea4f2219d2cf3d47217d8195892b62275b5a896654228d43c0` |
| `H-P-Stress-EA` | `H-P-Stress` + Turn-1 early abort (`num_predict=513`) | `896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d` |
| `H-P-Verify-EA` | `H-P-Verify` + Turn-1 early abort (`num_predict=1025`) | `fd68696697b5185e8496e3b7b55f37240379b8c473d0b95f0aad6f96881ef273` |
| `H-AR-Verify` | `H-P-Verify-EA` + ungated `h-ar-v2` + `assisted_diff` G3 | `54b2d3c9d65a6de2b6471a9d4d7d1126195402754cfd45025ec18fa5eefb2ab2` |
| `H-AR-Verify-Gated` | `H-P-Verify-EA` + value-gated (`>=950` ch) `h-ar-v2` + `assisted_diff` G3 | `ebe506cca9c468b5372e01edeeeb21cd9f484d01cfc98618eb3f376d2f1c26fe` |
| `h-ar-v2` `prompt_sha256` | Current system prompt (`reasoning_assist.prompt_sha256()`) | `3b3985d915a783065d7ccddeeef3e1797562030b387eaaf3d8a3043e69ce9a7e` |
| `h-ar-v2` `definition_sha256` | Full `h-ar-v2` constants + templates + parser rules | `3cd7f57c1d62a9e5fa53e67521a92738106c16df0af8f64ec4c9f982e620868d` |
| `h-ar-v1` `prompt_sha256` | Archived pre-fix smoke system prompt (for audit trail) | `63978df8b24ce3798026769c45e03f69d2414ff6bb9893e673f1b6dfbb35e4d1` |

---

## 3. `V1` Conditional Sandboxed Timing Smoke (15 Exposed Cells, `$0` API)

Executed inside live Docker (`python:3.11-slim-bookworm`, `--network none`, `--memory 1g`, `2.0 s` execution cap excluding container startup).

| Cell | Group | Hidden | Clean AST Veto | V1 Triggered | Grammar | V1 Decision | V1 Reason | Exec (s) | Container Ovh (s) |
|---|---|---|---|---|---|---|---|---:|---:|
| `abc356_e@2109` | `scaling_failure` | Fail (`16 TLE / 4 AC`) | Veto | Yes | `n_and_array` | **escalate** | `timing_timeout` | 2.004 | 0.297 |
| `abc400_c@2110` | `scaling_failure` | Fail (`3 TLE / 37 AC`) | **Clear (miss)** | Yes | `single_int` | **escalate** | `timing_timeout` | 2.003 | 0.304 |
| `abc392_f@2110` | `scaling_failure` | Fail (`2 RE / 38 AC`) | **Clear (miss)** | Yes | `n_and_array` | **escalate** | `timing_timeout` | 2.152 | 0.309 |
| `abc388_f@2108` | `scaling_failure` | Fail (`1 TLE / 1 RE / 38 AC`) | Veto | Yes | `n_pairs` | **escalate** | `timing_timeout` | 2.003 | 0.307 |
| `abc388_b@2108` | `false_veto_trap` | Pass (`40 AC`) | Clear | No | `n/a` | **accept** | `not_triggered` | 0.000 | 0.000 |
| `abc360_c@2108` | `false_veto_trap` | Pass (`20 AC`) | Veto | Yes | `n_and_two_arrays` | **accept** | `timing_passed` | 0.103 | 0.302 |
| `abc357_d@2108` | `false_veto_trap` | Pass (`20 AC`) | Clear | No | `n/a` | **accept** | `not_triggered` | 0.000 | 0.000 |
| `abc377_c@2108` | `false_veto_trap` | Pass (`32 AC`) | Veto | Yes | `n_pairs` | **accept** | `timing_passed` | 0.282 | 0.311 |
| `abc387_c@2109` | `false_veto_trap` | Pass (`40 AC`) | Veto | Yes | `few_scalars` | **accept** | `timing_passed` | 0.009 | 0.297 |
| `abc395_c@2110` | `false_veto_trap` | Pass (`40 AC`) | Veto | Yes | `n_and_array` | **accept** | `timing_passed` | 0.140 | 0.318 |
| `abc399_c@2108` | `false_veto_trap` | Pass (`40 AC`) | Veto | Yes | `tree_or_graph_edges` | **accept** | `timing_passed` | 0.255 | 0.369 |
| `abc399_f@2108` | `false_veto_trap` | Pass (`40 AC`) | Veto | Yes | `n_and_array` | **accept** | `timing_passed` | 1.158 | 0.298 |
| `abc393_f@2108` | `false_veto_trap` | Pass (`40 AC`) | Veto | Yes | `abstain` | **escalate** | `unsupported_grammar` | 0.000 | 0.000 |
| `abc395_e@2108` | `false_veto_trap` | Pass (`40 AC`) | Veto | Yes | `abstain` | **escalate** | `unsupported_grammar` | 0.000 | 0.000 |
| `abc380_c@2108` | `false_veto_trap` | Pass (`40 AC`) | Veto | Yes | `abstain` | **escalate** | `unsupported_grammar` | 0.000 | 0.000 |

- **`4/4` scaling failures caught** in `2.003–2.152 s`, including both naive-AST misses (`abc400_c@2110` single-loop $O(\sqrt{N})$ and `abc392_f@2110` quadratic `list.pop(p-1)`).
- **`8/8` supported false-veto traps accepted** (`abc388_b` `10400` sample-output contamination eliminated by constraints-only parsing; `6` AST-vetoed efficient solutions cleared in `0.009–1.158 s`).
- **`3` complex relational grammars abstained fail-closed** in `0.000 s` without launching Docker (`abc393_f` min-array query bound, `abc395_e` graph reachability guarantee, `abc380_c` `K` 1-blocks constraint).

---

## 4. `V2` Bounded Tier-2 Differential Smoke (3 Exposed Phase-1 Cells, `$0` API)

Executed on vendored Ollama `0.40.19` (`qwen3.5:9b`, Attempt-2 seed `seed + 10007 = 12115`) + live Docker (`5.0 s` diff cap).

| Cell | 1st Tok | Hidden | V1 | Att-2 Ran | Att-2 Tok | Att-2 GPU (s) | Same Hash | Diff | Decision | Reason | Exec (s) |
|---|---:|---|---|---|---|---:|---|---|---|---:|---:|
| `abc388_f@2108` | 572 | Fail (`TLE+RE`) | `escalate` | No | — | `0.00` | — | `0/8` | **escalate** | `v1_failed:timing_timeout` | `2.004` |
| `abc357_d@2108` | 529 | Pass (`20 AC`) | `accept` | Yes | 441 | `8.47` | `False` | `8/8` | **accept** | `tier2_diff_and_v1_passed` | `0.132` |
| `abc377_c@2108` | 804 | Pass (`32 AC`) | `accept` | Yes | 775 | `11.77` | `False` | `8/8` | **accept** | `tier2_diff_and_v1_passed` | `0.549` |

`V1` rejected the `abc388_f@2108` Tier-2 PPHF before incurring any Attempt-2 GPU time (`0.00 s`), while both hidden-correct medium cells (`abc357_d`, `abc377_c`) produced distinct second-seed programs (`Same Hash = False`) that agreed `8/8` in `8.47 s` and `11.77 s` GPU.

---

## 5. `H-P-EA` Live Ollama Verification (4 Exposed Cells, `$0` API)

Run UTC `2026-12-13T09:12:57Z`; `0` API calls added. Compares `H-P` (`num_predict=4096`) vs `H-P-EA` (`num_predict=513`).

| Cell | Role | `H-P` Accept / Tok / GPU (s) | `H-P-EA` Accept / Tok / GPU (s) | Early Aborted | Decision / Tok / SHA Identical | GPU Saved |
|---|---|---|---|---|---|---|
| `abc387_a@2108` | `accept_le512` | `True` / `96` / `5.28 s` | `True` / `96` / `5.61 s` | `False` | `True / True / True` | `-0.33 s (-6.3%)` |
| `abc360_c@2108` | `accept_le512` | `True` / `453` / `9.16 s` | `True` / `453` / `8.96 s` | `False` | `True / True / True` | `+0.20 s (+2.1%)` |
| `abc361_f@2108` | `trunc_4096` | `False` / `4096` / `41.99 s` | `False` / `513` / `8.48 s` | `True` | `True / False / True` | **`+33.51 s (+79.8%)`** |
| `arc190_d@2108` | `trunc_4096` | `False` / `4096` / `42.56 s` | `False` / `513` / `8.61 s` | `True` | `True / False / True` | **`+33.95 s (+79.8%)`** |

- **Accept identity:** `100%` identical decisions, token counts (`96`, `453`), and submission SHA-256 digests (`e5196c56...`, `a4c9ab31...`).
- **Hard-truncation savings:** **`67.46 s` (`-79.8%`)** total GPU saved across the two truncated hard cells (`84.55 s -> 17.09 s`).

---

## 6. `H-AR` Bounded 10-Cell Smoke (`h-ar-v1` As-Run + `$0`-API `h-ar-v2` Replay)

Both runs are reported separately and transparently to preserve strict pre-registration integrity.

### 6.1 Pre-Registered `h-ar-v1` Live Bounded Smoke (Run UTC `2026-12-13T09:17:13Z`)

Isolated ledger `<h2-prep-study>/api-ledger-h1.json`: **`5/40` requests**, **`$0.023184` std / `$0.023184` cached / `$0.139104` conservative**.

| # | Cell | Role | Trigger / Gate | `v1` Parse (Violations) | Tokens (in/out/reas) | USD Std / Cons | G1 / G2 / G3 / G4 | Sealed | Hidden |
|---:|---|---|---|---|---|---:|---|---|---|
| 1 | `abc356_e@2108` | `ASSIST_T2` | `T2` (gate-skip) | `ASSIST` | `1152/178/0` | `$0.00408 / $0.0245` | `P / P / P / P` | **ACCEPT** | **PASS (20/20)** |
| 2 | `abc370_e@2108` | `ASSIST_T2_TIER2` | `T2` | `ASSIST` | `1736/130/0` | `$0.00477 / $0.0286` | `P / P / F / P` | `ESC (G3_failed)` | **PASS (25/25)** |
| 3 | `abc356_e@2109` | `ASSIST_T1_V1` | `T1-V1` (gate-skip) | `UNUSABLE (word_budget)` | `1197/176/0` | `$0.00415 / $0.0249` | — | `ESC (assist_unusable)` | — |
| 4 | `abc388_f@2108` | `ASSIST_T1_V1_TIER2` | `T1-V1` | `UNUSABLE (format)` | `1421/286/39` | `$0.00570 / $0.0342` | — | `ESC (assist_unusable)` | — |
| 5 | `abc398_g@2109` | `ASSIST_OR_ESC_T1_V2` | `skip:no_trigger` | `NO_CALL` | `0/0/0` | `$0 / $0` | — | `ESC (no_trigger)` | — |
| 6 | `abc400_c@2110` | `ASSIST_T2_TLE` | `T2` (gate-skip) | `UNUSABLE (format)` | `1386/170/0` | `$0.00447 / $0.0268` | — | `ESC (assist_unusable)` | — |
| 7 | `abc395_c@2109` | `CONTROL_T2_STALL` | `skip:no_trigger` | `NO_CALL` | `0/0/0` | `$0 / $0` | — | `ESC (no_trigger)` | — |
| 8 | `abc393_a@2108` | `CONTROL_VALUE_GATE` | `skip:no_trigger` | `NO_CALL` | `0/0/0` | `$0 / $0` | — | `ESC (no_trigger)` | — |
| 9 | `abc357_d@2108` | `NEG_CTRL_TIER2_OK` | `skip:no_trigger` | `NO_CALL` | `0/0/0` | `$0 / $0` | — | `ESC (no_trigger)` | — |
| 10 | `abc361_f@2108` | `NEG_CTRL_CLASS_D` | `skip:class_D` | `NO_CALL` | `0/0/0` | `$0 / $0` | — | `ESC (class_D)` | — |

- **Strict pre-registered `h-ar-v1` kill-switch verdict:** **`FAIL_EMPIRICALLY_REJECTED`** (`1/6` ASSIST-role G1–G4 hidden-correct accepts vs `>=2/6` threshold; `2/6` G1+G2 hidden-correct; `0` wrong accepts; `0` API calls on negative controls `#9/#10`; replay check on `#1` confirmed `cache_hit=True`, `$0.00` new spend, identical decision).
- **Root cause of `v1` rejection (parser & unassisted G3 defects, not frontier quality):** Inspecting the `3` `UNUSABLE` frontier replies showed zero code dumps and high-quality mathematical hints — `#3` (`abc356_e@2109`) failed solely on a `31`-word `INVARIANT` (cap `30`), `#4` (`abc388_f@2108`) failed on Unicode `²` and `’`, and `#6` (`abc400_c@2110`) failed on Unicode `Θ` and `√`. Meanwhile `#2` (`abc370_e@2108`) produced a `25/25` hidden-correct repair but failed G3 because the *unassisted* Attempt-2 timed out at `15 s` on an `857`-token problem.

### 6.2 `$0`-API `h-ar-v2` Diagnostic Replay (Exact Same 5 Cached Frontier Replies, Run UTC `2026-12-13T09:33:45Z`)

After upgrading `reasoning_assist.py` to `h-ar-v2` (explicit ASCII math/typography whitelist, modest prose word limits `250`/`60`/`45`/`50`, context-aware keyword checks, and `assisted_diff` G3 where Attempt 2 receives the same validated code-free hint with a distinct seed `seed + 20011`), the exact same `5` cached frontier replies were replayed at **`$0.000000` new API spend** (`0` new API requests; both ledgers byte-unchanged):

| # | Cell | Trigger | `v1 -> v2` Parse | G1 / G2 / G3 / G4 | Diff | Sealed | Hidden | GPU (s) | Docker (s) | Assist `$` | Paired B-Guard `$` | Net `$` |
|---:|---|---|---|---|---|---|---|---|---:|---:|---:|---:|
| 1 | `abc356_e@2108` | `T2` | `ASSIST -> ASSIST` | `P / P / P / P` | `8/8` | **ACCEPT** | **PASS (20/20)** | 27.61 | 1.23 | `$0.00408` | `$0.00747` | **`+$0.00339`** |
| 2 | `abc370_e@2108` | `T2` | `ASSIST -> ASSIST` | `P / P / F / P` | `0/8` | `ESC (G3_failed)` | **PASS (25/25)** | 35.36 | 0.40 | `$0.00477` | `$0.00565` | `-$0.00477` |
| 3 | `abc356_e@2109` | `T1-V1` | `UNUSABLE -> ASSIST` | `F / — / — / —` | — | `ESC (G1_failed)` | — | 22.15 | 0.00 | `$0.00415` | `$0.00616` | `-$0.00415` |
| 4 | `abc388_f@2108` | `T1-V1` | `UNUSABLE -> ASSIST` | `F / — / — / —` | — | `ESC (G1_failed)` | — | 42.27 | 0.00 | `$0.00570` | `$0.01099` | `-$0.00570` |
| 6 | `abc400_c@2110` | `T2` | `UNUSABLE -> ASSIST` | `P / P / P / P` | **`9/9`** | **ACCEPT** | **PASS (40/40)** | 39.47 | 0.17 | `$0.00447` | `$0.00373` | `-$0.00074` |

- **Parsing & Anti-Code-Dump Integrity:** **`5/5`** parsed cleanly as `ASSIST` (`0` code dumps, `0` false keyword hits). On `#6` (`abc400_c@2110`), the frontier's `WITNESS: 20` passed grammar validation and added a 9th differential case (`9/9` agree).
- **Rescue Power & Safety:** **`2/5` (`2/6` ASSIST-role) G1–G4 hidden-correct accepts** (`abc356_e@2108` 20/20 AC, `abc400_c@2110` 40/40 AC); **`3/5` (`3/6` ASSIST-role) G1+G2 hidden-correct** (`abc370_e@2108` 25/25 AC); **`0` wrong local accepts**. Compute: `166.86 s` local GPU, `1.79 s` Docker exec, `200.31 s` wall.
- **Economics (Why the Value Gate Is Mandatory):** Across all `5` ungated replayed cells, effective `H-AR` spend was **`$0.045980`** (cached assist `$0.023184` + fallback `G` on the `3` escalations `$0.022796`) versus paired `B-Guard` **`$0.033994`** — net **`-$0.011986` (`-35.26%`)**. Notably, `abc400_c@2110` achieved a `40/40` AC rescue yet lost `-$0.00074` because its guarded bill (`$0.00373`) was cheaper than the assist call (`$0.00447`) — the exact cell the `>=950`-char value gate (`539` chars) excludes (`H-AR-Verify-Gated`).
- **Methodological Status:** Because `h-ar-v2` replay was a **post-fix diagnostic** on the 5 cached replies rather than fresh pre-registered live calls, it justifies advancing `H-AR-Verify-Gated` into tomorrow's controlled head-to-head on the unopened 43-task H2 reserve, **not** promoting it ahead of `H-P-Verify-EA`.

---

## 7. Ledger Reconciliation & Known Limitations

### 7.1 Ledger Reconciliation

| Ledger | File Path (Sanitized) | Requests / Cap | Standard USD | Cached USD | Conservative USD | SHA-256 | Status |
|---|---|---:|---:|---:|---:|---|---|
| Frozen H1 Ledger | `<study-root>/api-ledger-h1.json` | `261 / 350` | `$1.125384` | `$0.946953` | `$6.752304` | `82d2bebfbaf529ece38cd944ddb307c8cb6559adcaa5c254276db15a55be43b4` | **Untouched** |
| Isolated `h2-prep` Ledger | `<h2-prep-study>/api-ledger-h1.json` | `5 / 40` | `$0.023184` | `$0.023184` | `$0.139104` | `ebb55193ce927a6a33bd0ccd79b00e8745a66361c7d89d3f210c9a8d2ebc1389` | **Reconciled** (`$0` on replay/V1/V2/EA) |

### 7.2 Known Limitations

1. **Small smoke sample sizes:** `15` V1 cells, `3` V2 cells, `4` `H-P-EA` cells, and `5` assisted `H-AR` cells are sanity and mechanism checks on exposed tasks, not statistically powered estimates.
2. **Unsupported complex relational V1 grammars (`3/15`):** Complex natural-language or min/reachability constraints (`abc393_f`, `abc395_e`, `abc380_c`) intentionally abstain fail-closed to escalation; grammar coverage on unseen H2 tasks must be measured prospectively.
3. **Unproven `V2` semantic-PPHF recall:** `abc388_f` was caught by `V1` timing, and `abc398_g@2109` abstained on its odd-cycle graph constraint. `V2`'s ability to catch *semantic* Tier-2 PPHF via second-seed disagreement remains unproven.
4. **Ungated `H-AR` loses money (`-35.26%`):** Confirmed empirically on the 5 replayed cells; only `H-AR-Verify-Gated` is economically viable to test in H2, and its `>=950`-char gate is an in-sample hypothesis.
5. **Conservative `G3` rejections:** Even with `assisted_diff`, `abc370_e@2108`'s `25/25` hidden-correct repair escalated because Attempt 2 failed to produce an exact public pass in 4 actions (`20.11 s` GPU). This keeps false-accept risk at `0` at the cost of lower realized $p$.
6. **Post-fix diagnostic status of `h-ar-v2` replay:** The `2/5` (`2/6`) G1–G4 result is diagnostic evidence that `h-ar-v2` fixed the `v1` parser defects; fresh prospective measurement happens tomorrow on the 43-task H2 reserve.
