# 03 — Monday 240-Cell Validation Infrastructure (`M01–M09`)

All nine Monday launch blockers identified in [`../h1/08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md`](../h1/08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md) (`M01–M09`) are **resolved** inside the new `h/monday/` package (`0` edits to frozen A–G code or the development firewall `h/firewall.py`, `0` access to reserved validation manifests, `17/17` unit and full-scale dry-run tests passing).

---

## 1. Package Inventory (`h/monday/`)

| Module | Role & Primary Symbols |
|---|---|
| [`h/monday/__init__.py`](../../monday/__init__.py) | Campaign constants (`ARMS=('B','C+','G','H')`, `SEEDS=(2108,2109,2110)`, `MODE='monday_validation_240'`), deterministic canonical JSON hashing (`canonical`, `digest`, `is_sha`), canonical path guard (`canonical_path`), pre-outcome block-rotated 240-cell schedule generator (`matrix`, `cell_key`), and thread-safe + OS-backed exclusive lease (`file_lease`). |
| [`h/monday/staging.py`](../../monday/staging.py) | Authorized Monday staging & strict runtime/scoring split: `MondayAuthorizationTicket`, `MondayCohort`, `stage_monday_cohort`, `require_monday_authorization`, `signature`. |
| [`h/monday/ledger_bridge.py`](../../monday/ledger_bridge.py) | Coordinated FG + H budget authority & input-cap alignment: `MondayBudgetCoordinator`, `MondayBudgetRefusal`, `request_costs`, `H_CODER_CAP` (`240,000` chars matching official `B`). |
| [`h/monday/plans.py`](../../monday/plans.py) | Shared `plan-v1` authoring & dual-loader binding verification: `plan_v1_prompt`, `g3_replan_contract`, `c_plus_contract`, `validate_plan_cross_loaders`, `author_or_load_monday_plans`, `verify_plan_bindings`. |
| [`h/monday/dispatcher.py`](../../monday/dispatcher.py) | Complete campaign freeze, preflight gate, and unified dual-lane 240-cell resumable executor: `build_freeze_manifest`, `preflight_monday`, `CellExecutionContext`, `MondayDispatcher`. |
| [`h/monday/scoring_and_report.py`](../../monday/scoring_and_report.py) | Outcome-free leakage sentinel, 4-arm hidden scorer, read-only `B-Guard` shadow reconstruction, and cross-ledger report builder: `MondayLeakageError`, `assert_outcome_free_policy_input`, `assert_c_plus_prompt_isolation`, `assert_outcome_free_runtime_environment`, `normalize_cell_result`, `recover_action2_bytes_readonly`, `reconstruct_b_guard_shadow`, `score_monday_campaign`, `build_monday_report`. |
| [`h/monday/test_monday.py`](../../monday/test_monday.py) | `17` offline tests covering `M01–M09` individually plus a full synthetic 240-cell end-to-end crash/resume/scoring/reconciliation dry-run. |

---

## 2. Complete `M01–M09` Resolution Matrix

| ID | Monday Blocker | Module & Key Symbols | Enforced Design Invariants | Verified Test Evidence (`h.monday.test_monday`) |
|---|---|---|---|---|
| **M01** | Authorized Monday staging & firewall isolation | `staging.py`: `MondayAuthorizationTicket.verify`, `stage_monday_cohort`, `require_monday_authorization` | Verifies HMAC-SHA256 ticket + pinned `MONDAY_MANIFEST_SHA256` + exact `20` unique IDs (`4E/8M/8H`); write-once staging with 4-arm byte equality; public-only `runtime/` projection vs hidden+difficulty-only `scoring/` projection; dev `h/firewall.py` remains untouched and still rejects reserved IDs. | `TestM01StagingAndFirewall` (3 tests): valid staging isolation; ticket/tamper/arm-mismatch rejections; dev `Firewall` strictly rejects reserved IDs. |
| **M02** | Single shared `plan-v1` per task + dual-loader verification | `plans.py`: `author_or_load_monday_plans`, `validate_plan_cross_loaders`, `verify_plan_bindings` | Exactly `20` single-slot FG authoring calls (`gpt-6.2-sol`, `medium`, `8000` cap, `600 s`, frozen prompt SHA `f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6`); validates every plan through real `fg.runner_fg._load_plan` AND `h.runner_c_plus.load_plan`; emits & verifies `120` `C+`/`G` cell bindings (`monday_plan_bindings.json`). | `TestM02SharedPlansAndCrossLoaders` (2 tests): exact `20` FG calls (`0` on H, idempotent reload), `120` identical bindings, hash-drift fail-closed rejection. |
| **M03** | Coordinated isolated FG + H ledgers & input-cap alignment | `ledger_bridge.py`: `MondayBudgetCoordinator`, `MondayBudgetRefusal`, `H_CODER_CAP` | Coordinates `api-ledger-monday-fg.json` + `api-ledger-monday-h.json` under joint + per-lane ceilings; routes `plan-v1` solely to FG (`0` double-counting); aligns H coder input cap to `240,000` chars (`H_CODER_CAP`, matching official `B`) vs `60,000` for `C+`/`G`; exposes `disclosure()` and `summary()`. | `TestM03M09LedgerBridgeAndFailureIntegrity` (3 tests): zero double-billing replay, `240k` H vs `60k` C+/G enforcement, forced refusal halts dispatcher cleanly & writes `budget_refusal.json`. |
| **M04** | Outcome-free runtime provenance & leakage sentinel | `scoring_and_report.py`: `assert_outcome_free_policy_input`, `assert_c_plus_prompt_isolation`, `assert_outcome_free_runtime_environment` | Allowlist + recursive forbidden key/sentinel scan on all H policy inputs and C+ wire payloads; fresh isolated `caches/<campaign>`; zero runtime `hidden/` or `difficulty` files; requires `decisions_sealed.json` before scoring; forbids `analyze_h1` import. | `TestM04LeakageSentinel` (2 tests) + verified across all `60` H policy inputs and all triggered `C+` payloads in the 240-cell dry-run. |
| **M05** | Unified resumable 240-cell dispatcher & single GPU lease | `dispatcher.py`: `MondayDispatcher`, `file_lease`, `matrix` | Runs official `B` (`60` cells) in an API-only lane concurrently with `G`/`C+`/`H` (`180` cells) serialized under one host-wide exclusive `file_lease(gpu.lane.lock)`; fixed pre-outcome block-rotated order; `240` unique per-cell judge namespaces; atomic `monday_queue_state.json`; bounded infra retries; status-aware `C+` resume; `STOP` & fail-closed halt. | `TestM05M06M08Full240CellSyntheticDryRun` + `test_exclusive_gpu_file_lease_prevents_concurrent_holders` + `test_status_aware_c_plus_resume_rejects_faulted_result_file`. |
| **M06** | Complete campaign freeze & preflight gate | `dispatcher.py`: `build_freeze_manifest`, `preflight_monday` | Writes `monday_freeze_manifest.json` pinning `campaign_sha256`, git HEAD/dirty status, `fg` + `h` file hashes, `C+` & selected `H` policy hashes, plan bindings, Docker/Ollama digests, and the 240-cell matrix; `preflight_monday` fails closed on any mismatch before cell 1. | `TestM05M06M08Full240CellSyntheticDryRun` + `test_preflight_catches_tampered_freeze_manifest_and_schedule`. |
| **M07** | Normalized 4-arm hidden scorer + read-only `B-Guard` shadow | `scoring_and_report.py`: `score_monday_campaign`, `recover_action2_bytes_readonly`, `reconstruct_b_guard_shadow` | Requires `decisions_sealed.json`; verifies submission + hidden-suite SHA-256 on all `240` cells; evaluates all 4 `B-Guard` conditions read-only from official `B` logs (`turn1_tokens <= 1024`, non-truncated `stop`, `action2_public_passed`, `repairs == 0`, exact judged SHA); handles all 4 shadow cases (see Section 4). | `TestM07BGuardShadowFourCases` + `test_hidden_scorer_rejects_unsealed_or_mismatched_verdict_hash` + 240-cell dry-run. |
| **M08** | Full cross-ledger reconciliation & unified campaign report | `scoring_and_report.py`: `build_monday_report` | Reconciles `100%` of FG + H rows (selected, retries, failed/aborted, pending/orphans, refusals); reports standard, project-cached, and conservative rates; cold vs 3-seed amortized `plan-v1` sharing (`C+`/`G`); observed vs matched-B variance-reduced attribution; task-clustered paired deltas (`H-B`, `H-BGuard`, `H-G`, `H-C+`, `G-C+`); full H compute breakdown (local GPU/wall, `V1`/`V2`, assist, Stage-2 entry & guard firings). | `TestM05M06M08Full240CellSyntheticDryRun` + `test_failed_and_aborted_ledger_rows_retain_conservative_bound_and_reconcile`. |
| **M09** | Resume, orphan reservation & completion integrity | `ledger_bridge.py` + `dispatcher.py`: `reconcile_aborted`, deterministic per-cell/turn slots | Fail-closed orphan `"reserved"` detection + audited `reconcile_aborted`; deterministic per-cell/turn slots prevent `C+` or replay double-billing; forbids `DONE` / `decisions_sealed.json` until `240/240` verified completed and both ledgers reconcile cleanly. | `test_orphan_pending_reservation_detected_and_reconciled`, `test_forced_ledger_refusal_halts_dispatcher_cleanly`, `test_status_aware_c_plus_resume_rejects_faulted_result_file`, and 240-cell crash/resume dry-run. |

---

## 3. Synthetic 240-Cell End-to-End Dry-Run Results

`h.monday.test_monday` (`17/17 PASSED`, `~92 s`) executes a full synthetic Monday validation campaign (`4` arms × `20` tasks × `3` seeds = `240` cells) exercising every operational and failure path:

- **Dual-lane concurrency & GPU exclusion:** Official `B` (`60` cells) ran on the API lane concurrently with `G`/`C+`/`H` (`180` cells) under one exclusive host-wide GPU lock — verified **`max_concurrent_gpu == 1`** with positive concurrent API/GPU overlap observed.
- **Namespace & leakage isolation:** Verified **`240` distinct judge namespaces**, isolated campaign cache directory, zero hidden/difficulty paths in runtime staging, and zero forbidden keys/sentinels across all `60` `H` policy inputs and all triggered `C+` wire payloads.
- **Crash & atomic resume:** Injected a mid-campaign crash at **cell ~115**; resumed cleanly from `monday_queue_state.json` to **`240/240` completed** with **`0` duplicate ledger charges** and deterministic slot replay.
- **Fail-closed operational guards:** Verified forced budget refusal cleanly halts dispatch and emits `budget_refusal.json`; orphan `"reserved"` entries are caught and reconciled via `reconcile_aborted`; faulted `C+` result files cannot spoof completed status; tampered freeze manifests/schedules fail preflight before cell 1.
- **End-to-end scoring & reconciliation:** All `240` submissions sealed before scoring (`decisions_sealed.json`), scored with verified submission and hidden-suite SHA-256 bindings, all 4 `B-Guard` shadow cases reconstructed, and `100%` of FG + H ledger rows reconciled across cold, cached, conservative, amortized, and matched-B views.

---

## 4. Shadow vs Live `B-Guard` Methodology & Explicit Limitations

Official `B` always executes through its unmodified frozen FG runner and bills its full execution. `reconstruct_b_guard_shadow` derives `B-Guard` read-only from the archived official `B` logs using all four exact guard predicates (`turn1_tokens <= 1,024` incl. reasoning, `2` normally completed `stop` calls aligned 1-to-1 with actions, Action-2 first authoritative all-pass, `repairs == 0`, exact judged-source SHA-256):

| Shadow Case | Trigger & Digest State | Handling in `scoring_and_report.py` |
|---|---|---|
| **Case 1 — Non-fire** | Guard predicates not satisfied | Uses full official `B` bill and final `B` verdict. |
| **Case 2 — Exact SHA match** | Guard fires; Action-2 judged SHA == final `B` submission SHA | Exact suffix cost (realized tokens + cache hits through call 2) and exact final `B` verdict reuse (verified suite + judge bindings). |
| **Case 3 — Recoverable mismatch** | Guard fires; Action-2 SHA differs from final `B` SHA | `recover_action2_bytes_readonly` recovers exact Action-2 bytes from literal heredoc/snapshot **without executing archived commands**, verifies SHA-256, and scores those bytes offline. |
| **Case 4 — Unrecoverable mismatch** | Guard fires; Action-2 bytes cannot be verified read-only | Explicitly flagged **`unresolved_mismatch`**; excluded from clean point estimates and bounded via worst-case sensitivity intervals. |

**Explicit Shadow vs Live Limitations (Must Always Be Disclosed):**
1. **Wall latency is unavailable in shadow:** Stopping official `B` early in live execution changes post-action-2 waits, cleanup, and scheduler queueing; shadow `B-Guard` latency is reported as `unavailable` (never imputed).
2. **In-flight / prefetched requests stay billable:** The shadow prefix estimates what a serial live guard avoids *before* dispatching call 3; already-dispatched requests remain billed.
3. **Cache-warming & trajectory side effects:** Live early termination can subtly alter downstream prefix-cache warming relative to an uninterrupted `B` run.

---

## 5. Monday-Morning Live Launch Wiring Checklist

Zero engineering blockers remain (`M01–M09` all green). Only operational authorization, live arm adapter wiring, and final freeze remain for Monday morning:

1. **Authorize & Stage Cohort:** Issue a signed live `MondayAuthorizationTicket` (`synthetic=False`, pinning `MONDAY_MANIFEST_SHA256 = efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249`) and run `stage_monday_cohort(...)` into an external Monday study root outside the repo.
2. **Initialize Joint Budget Coordinator:** Instantiate `MondayBudgetCoordinator` (`transport=None` for live OpenAI API) with operator-approved joint and per-lane (`FG` / `H`) ceilings (recommended Monday authorization: `750` requests / `$45.00` conservative; protocol worst-case bounds prior to reruns are `1,740` FG + `1,760` H as disclosed in `M03`).
3. **Author Shared Plans & Freeze Manifest:** Run `author_or_load_monday_plans(cohort, coordinator)` (exact `20` calls on FG, dual-loader verified across `fg` and `h`) and call `build_freeze_manifest(..., selected_h_policy=<frozen H2 winner>, allow_dirty=False)` on a clean commit recording live Docker image digests and vendored Ollama binary SHA-256.
4. **Bind Live Thin Arm Adapters & Preflight:** Wire `MondayDispatcher.executors` (`B` → frozen `fg.runner_fg` API lane; `G` → `fg.runner_fg` `G3-replan`; `C+` → `h.runner_c_plus`; `H` → frozen H2 winner) routing every paid call through `ctx.coordinator.request(...)` with per-cell `ctx.judge_namespace` and isolated `ctx.cache_dir`. Run `preflight_monday(...)` and verify exit `0`.
5. **Execute, Seal, Score & Reconcile:** Run `MondayDispatcher.run()` until `decisions_sealed.json` seals `240/240`, then run `score_monday_campaign(..., hidden_scorer=<manifest-bound hidden Docker judge>)` and `build_monday_report(...)` for full cross-ledger reconciliation and task-clustered paired reporting.
