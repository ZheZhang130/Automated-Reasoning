# Monday 240-Cell Independent Validation Launch Readiness & Runbook

- **Campaign Scope:** **4 arms (`B`, `C+`, `G`, `H = H-P-Stress-EA`) × 20 untouched tasks (`4E/8M/8H`) × 3 paired seeds (`2108`, `2109`, `2110`) = 240 live executions** + shadow `B-Guard` reconstruction (`60` paired cells from unmodified frozen `B`)
- **Launch Status:** **INFRASTRUCTURE & FREEZE READY — STOPPED PENDING EXPLICIT OPERATOR AUTHORIZATION FOR MONDAY PAID LAUNCH**
- **Cohort Protection Status:** **103 protected validation tasks (`8d7f7332...`) & 20 selected Monday validation tasks (`efddf6e5...`) remain 100% SEALED & UNTOUCHED (`0` Monday tasks staged, `0` Monday plans authored, `0` Monday API calls made)**

---

## 1. Readiness Matrix (`M01–M09` + Freeze-Boundary Fixes — ALL RESOLVED)

| Blocker | Scope & Guarantee | Implementation & Verification Status |
|---|---|---|
| **M01** | Signed authorization ticket (`MondayAuthorizationTicket`), pinned manifest SHA-256 (`efddf6e5...`), `20` unique IDs (`4E/8M/8H`), isolated `runtime/` vs `scoring/` roots | **RESOLVED** (`h/monday/staging.py`); dev `h/firewall.py` untouched. |
| **M02** | Single shared `plan-v1` per task (`20` calls total, prompt SHA `f4f830d2...`, `gpt-6.2-sol`, `medium`, `8,000` tok, `600 s`), cross-validated by real `fg.runner_fg._load_plan` and `h.runner_c_plus.load_plan` | **RESOLVED** (`h/monday/plans.py`); both `C+` and `G` bind exact same plan SHA. |
| **M03** | Coordinated joint FG + H budget ledger (`MondayBudgetCoordinator`), atomic write-ahead slots, zero duplicate billing across crash/resume, hard refusal on cap, exact cold / project-cached / conservative (`6x`) accounting | **RESOLVED** (`h/monday/ledger_bridge.py`); verified across real-runner crash/resume & provider-failure tests. |
| **M04** | Outcome-free runtime provenance sentinel (`assert_outcome_free_policy_input`, `assert_c_plus_prompt_isolation`, fresh campaign cache root, seal-before-scoring order) | **RESOLVED** (`h/monday/scoring_and_report.py`, `h/monday/live_runners.py`); key-agnostic forbidden-signal scan across every H stage. |
| **M05** | Dedicated dual-lane scheduler (`API` lane for `B`, exclusive `GPU` lane with OS-backed lock for `H`/`C+`/`G`), unique per-cell judge namespaces (`240/240`), zero stale containers | **RESOLVED** (`h/monday/dispatcher.py`, `h/monday/live_runners.py`); verified `max_concurrent_gpu == 1` & Windows cross-process lock. |
| **M06** | Atomic pause/stop sentinels (`PAUSE` / `STOP`), first-complete-wins immutable cell records, max `2` retries strictly for retryable infra errors (never billed provider failures), zero-charge replay on resume | **RESOLVED** (`h/monday/dispatcher.py`); verified 240-cell crash/resume dry-run. |
| **M07** | Post-seal manifest-bound offline hidden scoring (`csc2108-judge:0.2.1`) + exact `B-Guard` shadow reconstruction (`18` logic cases + `60/60` synthetic B-Guard parity, read-only Action-2 byte recovery) | **RESOLVED** (`h/monday/scoring_and_report.py`); verified on live Windows Docker host. |
| **M08** | Unified 4-arm + `B-Guard` cross-ledger reconciliation, cold vs 3-seed amortized plan sharing, matched-B variance-reduced cost attribution, task-clustered paired CIs (`df = 19`), and H stage breakdown | **RESOLVED** (`h/monday/scoring_and_report.py`). |
| **M09** | Full preflight environment pinning (`csc2108-judge:0.2.1`, `python:3.11-slim-bookworm`, Ollama `0.40.19`, `qwen3.5:9b` digest, clean Git state) & isolated live runner tripwires blocking any raw network/default ledger call | **RESOLVED** (`h/monday/dispatcher.py`, `h/monday/live_runners.py`). |
| **Freeze-Boundary Polish (Sol Audits)** | (1) Explicit `v1_evaluated` / `v1_triggered` / `v1_sandbox_ran` (honoring native `sandbox_ran: False` even when `runs: []`) / `v1_abstained` / `v2_abstained` extraction & reporting; (2) `verify_local.run_sandbox_batch` wrapped in `live_runner_executors` to pin preflight-verified `python:3.11-slim-bookworm` image ID; (3) Tested post-scoring statistical & judge-defect sensitivity pipeline (`h/monday/analyze_monday.py`) | **RESOLVED** (`h/monday/live_runners.py`, `h/monday/scoring_and_report.py`, `h/monday/analyze_monday.py`, `h/monday/test_analyze_monday.py` — **zero edits to any of the 8 pinned H2 files!**). |

### Verification Evidence (All Executed Locally at `$0` Paid API)
- **Monday real-runner & M01–M09 suite:** `42/42` tests PASS (`python -m unittest h.monday.test_monday`)
- **Monday post-scoring analysis & judge-defect sensitivity suite:** `10/10` tests PASS (`python -m unittest h.monday.test_analyze_monday`)
- **H / C+ / Verifier / H-AR / H2-Campaign suite:** `307/307` tests PASS
- **Frozen FG baseline regression suite:** `262` tests ran (`16` skipped, `0` failures; `fg/` 100% untouched)
- **Windows Live-Host Docker / Lock / LiteLLM Audit:** Real `csc2108-judge:0.2.1` image pinning & verdict binding, Windows cross-process file lock contention, and frozen `B` runner with mocked HTTPS all verified PASS.

---

## 2. Recommended Budget, Runtime & Empirical Cost Projection (Full Derivation in `08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md`)

| Parameter | Recommended Monday Setting | Empirical Expected / Upper-Realistic Usage (240 Cells + 20 Plans) |
|---|---|---|
| **Joint Hard Request Cap & Lane Split** | **`750` requests** (`FG`: `450`, `H`: `300`) | **Expected `366` / Upper-realistic `480`** (`FG`: `227`/`257` across `plan-v1` + `B` + `G`; `H`: `139`/`223` across `C+` + `H-P-Stress-EA`; protocol worst-case `3,500`) |
| **Joint Conservative Cap (`6x`) & Lane Split** | **`$45.00` conservative** (`FG`: `$27.00`, `H`: `$18.00`) | **Expected `$1.92` std (`$1.70` cached, `$11.54` cons `6x`) / Upper-realistic `$3.60` std (`$3.03` cached, `$21.59` cons `6x`)** — ~`2×` margin on both lanes including peak in-flight reservations (`~$0.66–$3.36`/call) & retry contingency |
| **Wall-Clock Runtime (Dual-Lane)** | ~**`2.0–2.5` hours** (allow `3.0–3.5` hr with retries/scoring) | `plan-v1` `~5 min` + `max(API B ~23 min, GPU H+C++G ~104 min)` + staging/hidden scoring `~12–20 min` (single-lane: `~2.4–3.0` hr) |
| **Dedicated Study Root** | `<LOCAL_ROOT>/monday-validation-240` (`CSC2108_STUDY_ROOT` **unset**, strictly isolated from `h1-study`, `h2-prep-study`, and `h2-study`) | Fresh ledgers: `accounting/fg/api-ledger-monday-fg.json` + `accounting/h/api-ledger-monday-h.json` under dedicated Monday root |
| **Selected Frozen H Policy** | **`H-P-Stress-EA`** (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`) | Bound cryptographically in `monday_freeze_manifest.json` before cell 1 starts |

---

## 3. Exact Monday Launch Sequence (Execute Only After Operator Authorization)

### Step 0 — Host Pre-Flight Verification (`$0` API)
Verify clean Git worktree, Docker (`csc2108-judge:0.2.1` & `python:3.11-slim-bookworm` image IDs), vendored Ollama `0.40.19` on `127.0.0.1:11435` with pinned `qwen3.5:9b`, idle RTX 4080 SUPER, and `CSC2108_STUDY_ROOT` unset:
```powershell
Set-Location "<REPO_ROOT>/ar-h"
Remove-Item Env:CSC2108_STUDY_ROOT -ErrorAction SilentlyContinue
git status --short --branch
docker image inspect csc2108-judge:0.2.1 python:3.11-slim-bookworm --format "{{.RepoTags}} {{.Id}}"
(Invoke-RestMethod -Uri "http://127.0.0.1:11435/api/version").version
& "<VENV_PYTHON>" -m h.audit_h2_final
```

### Step 1 — Issue Signed Authorization Ticket, Stage 20-Task Cohort, Author 20 Shared `plan-v1` Artifacts, Build Freeze Manifest & Run Preflight
Run a single operator launch script using the verified `h.monday` public APIs (with operator-provided key and explicit `MondayAuthorizationTicket` binding `<VALIDATION_MANIFEST_PATH>` SHA-256 `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249`):
1. `cohort = stage_monday_cohort(ticket=ticket, operator_key=key, sources={'B': src_root, 'C+': src_root, 'G': src_root, 'H': src_root}, destination=monday_root)` -> writes isolated `runtime/` (public-only, difficulty-free) and `scoring/` (hidden suites + difficulty strata). *(All arguments are keyword-only; `sources` maps all four arms to verified prepared roots, and `destination` must be a new external directory outside the repository.)*
2. `coordinator = MondayBudgetCoordinator(cohort, joint_requests=750, joint_usd=45.0, allocations={'FG': (450, 27.0), 'H': (300, 18.0)}); coordinator.initialize()` -> initializes coordinated FG (`plan-v1`, `B`, `G`) and H (`C+`, `H`) ledgers.
3. `author_or_load_monday_plans(cohort, coordinator)` -> authors exactly `20` `plan-v1` artifacts (`gpt-6.2-sol`, `medium`, `8,000` tok, `600 s`) and cross-validates via `verify_plan_bindings`.
4. `build_freeze_manifest(cohort, coordinator, plan_bindings_path=..., selected_h_policy='H-P-Stress-EA', docker_images=..., ollama_version='0.40.19', ...)` -> locks exact campaign SHA-256 (`H-P-Stress-EA` = `89653461...`).
5. `preflight_monday(cohort, coordinator, freeze_path)` -> verifies runtime isolation, pinned Docker IDs, Ollama identity, and clean ledgers before launching cell 1.

### Step 2 — Execute 240-Cell Dual-Lane Campaign (Resumable, Pause-Safe)
```python
with live_runner_executors() as executors:
    dispatcher = MondayDispatcher(
        cohort, coordinator, freeze_path,
        executors=executors,
        stop_file=monday_root / 'PAUSE_REQUESTED',
        parallel_lanes=True,
    )
    summary = dispatcher.run()
```
- **Graceful Pause:** Create the exact configured `stop_file` path passed to `MondayDispatcher` (e.g., `<MONDAY_ROOT>/PAUSE_REQUESTED`). Running cells finish cleanly; pending cells halt immediately; queue state & ledgers flush atomically. Build a fresh `MondayDispatcher` instance if resuming after `Ctrl-C`.
- **Zero-Duplicate Resume:** Delete `PAUSE_REQUESTED` and re-invoke `dispatcher.run()`. Completed cells are immutable (first-complete-wins); any interrupted API turn replays from its atomic ledger slot at `$0` new spend; retryable infra errors (`ollama_connection_reset`, `docker_transport`) auto-retry at most twice; billed provider failures halt fail-closed for operator inspection without duplicate billing.
- **Route Decision Seal:** Upon `240/240` completion, `MondayDispatcher` automatically writes and hashes `decisions_seal.json` before hidden scoring is permitted.

### Step 3 — Offline Manifest-Bound Hidden Scoring, Shadow `B-Guard`, Unified Report & Preregistered Statistical Analysis (`$0` API)
```python
assert_outcome_free_runtime_environment(cohort, manifest)
scores_path, scores_doc = score_monday_campaign(cohort, coordinator, freeze_path)
report_path, report = build_monday_report(cohort, coordinator, freeze_path, scores_path)
```
```powershell
& "<VENV_PYTHON>" -m h.monday.analyze_monday analyze `
  --report "<MONDAY_ROOT>/scoring/monday_report.json" `
  --scores "<MONDAY_ROOT>/scoring/monday_hidden_scores.json" `
  --manifest "<MONDAY_ROOT>/monday_freeze_manifest.json" `
  --out-dir "<MONDAY_ROOT>/scoring/analysis"
```
- Verifies `240/240` hidden verdicts against manifest-bound `hidden_suite_sha256` and exact `submission_sha256` (`csc2108-judge:0.2.1`).
- Reconstructs all `60` shadow `B-Guard` cells read-only from frozen `B` records (rescoring any recovered Action-2 != final divergences offline; reporting any unresolved mismatch as strict worst-case bounds).
- Runs `h.monday.analyze_monday` to produce `monday_analysis.json`, `monday_analysis_report.md`, `monday_arm_summary.csv`, `monday_paired_summary.csv`, standalone SVG plots, and (if any blinded verified judge defect is recorded under §11) a separately labeled task-symmetric sensitivity report.

---

## 4. Explicit Untouched Validation Cohort Attestation

As verified by automated firewall audit (`h/audit_h2_final.py`) and independent technical audit (Sol Audit §6):
- **103-task protected validation reservation** (`fg/docs/fg3/holdout-reservation.json`, sorted-ID SHA-256 `8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd`): **0** references in any repository doc, export, Python module, or study directory path.
- **20-task Monday final validation cohort** (`final_validation_20.json`, attested SHA-256 `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249`, `4` easy / `8` medium / `8` hard, `0` overlap with all `169` consumed tasks): **never opened, staged, planned, executed, or scored** during H1, H2-prep, or Main H2.
