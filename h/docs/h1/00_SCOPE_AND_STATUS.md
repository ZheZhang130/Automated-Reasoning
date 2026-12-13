# H1 Scope, Status, and Operations Handoff

- **Session:** Saturday, December 12, 2026 (22:38 EST) → Sunday, December 13, 2026 (~02:00 EST), America/Toronto.
- **Lead Orchestrator:** Gemini Neon (`gemini-4-neon`), with GPT-6.2 Sol (firewall, offline analysis, C+, H engine, Phase 0 audit), GPT-6.2 Astra (independent literature review and unanchored architecture proposals), and Claude Opus 5.5 (one focused strategic architecture critique; remaining weekly capacity preserved for Sunday's H2 checkpoint).
- **Integration Branch:** `feat/csc2108-h` (branched from canonical historical F/G commit `aac8eb55d0e9296bb4b08effcd1a46723a547659`).
- **Isolated Study Root:** `<H1_STUDY_ROOT>` (separate from `final-study`, `fg3-study`, and `fg3-historical-bench-study`; zero writes to prior study roots).
- **Experimental Model Pair (unchanged):** Local `qwen3.5:9b` Q4_K_M (`56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`) via vendored Ollama `0.40.19` on `127.0.0.1:11435` + Frontier `gpt-6.2-sol` via paid API (`h1` ledger profile). Judge: `csc2108-judge:0.2.1` (`sha256:c8e6c9b6aeed7dd368d682c21d147041b46d93d7d7f627802eb21d9e1682c992`); sandbox: `python:3.11-slim-bookworm` (`sha256:a83ba18aef0f865b1a4a611c2cf460fe446f2795673bbb9fe43be570439e3b39`).

## Executive Summary

1. **Firewall locked before development:** Designated the 20-task independent validation cohort (`4` easy / `8` medium / `8` hard, seeds `2108–2110`) outcome-blind from the 103-task holdout reservation (`0` overlap with all `169` consumed tasks). Restricted manifest SHA-256: `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249`. Held back **43 prepared disjoint consumed tasks** (`h2_disjoint_reserve_43.json`) completely untouched for Sunday's H2 session.
2. **Condition C+ complete and live smoke-tested:** Implemented lightweight generic-replanning control in `h/c_plus.py` and `h/runner_c_plus.py` matching frozen `G3-replan` trigger, guards, timing, and delivery with strict prompt isolation (statement + original plan + generic public-failure notice only). `16/16` unit/scripted tests pass; 3-task live smoke completed cleanly (`abc387_a` no-trigger 40/40; `abc400_d` and `arc190_d` triggered, prompt-isolated, returned `KEEP`).
3. **Condition H candidates implemented and tested live on disjoint consumed tasks:** Built `H-R` (strict bounded local cascade → clean frozen B) as the pure-collaboration reference and `H-P` (`H-R` + host-enforced guarded frontier early termination after Action 2) as the main contender, paired with passive shadow `B-Guard` from live frozen `B`.
   - **Phase 1 (42 disjoint tasks, `$0` API):** `H-R` achieved **8/8 (100.0%) prospective precision** (`0` wrong accepts), rejecting all `4` disjoint PPHF cases including an `11.35 s` clean hard public pass (`abc388_f`, `572` first-reply tokens). Both time-only cuts (`H-R30`, `H-R-Clean30`) failed the pre-registered kill criterion with `2` wrong hard accepts each.
   - **Phase 2 (24 disjoint tasks `4E/8M/12H`, seed `2108`, live paired):** `B-live`, `B-Guard`, `H-R`, and `H-P` all matched identically at **22/24 (91.7%, 0 losses vs B)**. On Monday-reweighted (`20%/40%/40%`) variance-reduced matched-B spend, `H-R` saved **18.0% undiscounted / 19.2% cached** vs B (`+7.4%` cached vs `B-Guard`), and `H-P` saved **31.8% undiscounted / 27.9% cached** vs B (**15.8% undiscounted / 17.4% cached** incremental over `B-Guard`), cutting API requests by **49.4%** (`77 → 39`). Observed live savings were even larger (`H-P` `-40.9%` std / `-35.0%` cached on Monday weights).
   - **Multi-seed stability check (10 disjoint tasks `2E/4M/4H`, seeds `2108+2109`):** Uncovered **1 high-value failure mode** on `abc356_e@2109` (hard): Qwen wrote a 373-token, 44-line naive $O(U^2)$ double-loop brute force that passed tiny public samples in `9.8 s` and timed out (`16/20 TLE`) on hidden tests. Pre-registered `H-R-Strict` (`≤320` tokens) and a zero-cost AST nested-loop + large-$N$ complexity gate both catch this exact failure mode — giving Sunday's H2 a focused, testable refinement on the untouched 43-task H2 disjoint reserve.
   - **Deferred candidate `T` empirically falsified (6 live low-effort audits):** Mean low-effort audit cost was `$0.00604` (`87%` of `H-P`'s full Guarded-B cost `$0.00692`, exceeding Opus's `40%` break-even threshold by >2×) with `1` false `KEEP` (`abc376_e`). Killed before H2.

## API Authorization & Complete H1 Ledger Reconciliation

Authorized H1 development ceilings: **350 requests** | **USD $60.00 conservative** (isolated `h1` ledger profile).

| Condition / Lane | Requests | Completed / Failed | Input Tokens | Cached Tokens | Output Tokens | Reasoning Tokens | Standard USD | Cached USD ($0.10/M) | Conservative USD (6×) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `C+` live smoke (3 tasks) | 2 | 2 / 0 | 4,177 | 0 | 60 | 46 | $0.008954 | $0.008954 | $0.053724 |
| `B` / `H-R` / `H-P` frontier coder (`fidelity` + `24-task s2108` + `10-task s2109`) | 253 | 253 / 0 | 287,265 | 93,911 | 50,565 | 19,979 | $1.080180 | $0.901749 | $6.481080 |
| `T-probe` low-effort audit falsification (6 tasks) | 6 | 6 / 0 | 13,980 | 0 | 829 | 160 | $0.036250 | $0.036250 | $0.217500 |
| **H1 Total Spent** | **261** | **261 / 0** | **305,422** | **93,911** | **51,454** | **20,185** | **$1.125384** | **$0.946953** | **$6.752304** |
| **Remaining H1 Ceiling Headroom** | **89 (25.4%)** | — | — | — | — | — | — | — | **$53.247696 (88.7%)** |

Zero provider failures, zero ledger refusals, zero unresolved cells, zero double-billed retries. Reconciled directly from `exports/h1_ledger_sanitized.json`.

## Milestones & Commits

| Milestone | Status | Anchor / Artifact |
|---|---|---|
| M0: Recon, branch creation, verified web literature | Complete | `feat/csc2108-h` from `aac8eb55` |
| M1: Firewall lock, 20-task validation selection, offline A–G analysis, Astra proposals, Opus review | Complete | `01_LITERATURE_AND_PROPOSALS.md`, `02_OFFLINE_ANALYSIS.md`, `07_FIREWALL_AND_INTEGRITY.md` |
| M2: C+ implementation, `h1` ledger, 16 unit tests, 3-task live smoke | Complete | Commit `341aec3`, `03_C_PLUS_CONTROL.md` |
| M3: Phase 0 B-Guard audit, disjoint manifests, H engine (`H-R`, `H-P`, `B-live`, `local-probe`, `queue_h`), 61 unit tests | Complete | Commit `77ec10a`, `04_H_IMPLEMENTATION.md` |
| M4: Phase 1 (42 disjoint tasks, `$0` API) + Phase 2 (24 disjoint tasks + 10-task 2-seed + 4 fidelity) + `T` probe | Complete | `05_DEVELOPMENT_RESULTS.md`, `exports/h1_master_summary.json` |
| M5: H1 handoff report, H2 plan + Sunday Opus evidence pack, automated sanitization & baseline audit, push | Complete | This report (`h/docs/h1/`) |

## Machine State & Reproducibility / Recovery

- **GPU / Queues:** Idle; no active H1 GPU or API batch processes; zero stale `.queue.lock` / `.h1-gpu-queue.lock` files.
- **Services:** Vendored Ollama `0.40.19` running on `127.0.0.1:11435` (shared Ollama on `11434` untouched); Docker Desktop Linux engine `29.4.1` running with pinned `csc2108-judge:0.2.1` and `python:3.11-slim-bookworm`.
- **Reproduce all offline tests (from repo root):**
  ```powershell
  $env:PYTHONUTF8 = '1'
  <VENV_PYTHON> -m unittest h.test_h h.test_c_plus
  <VENV_PYTHON> -m unittest discover -s fg -p "test_*.py"
  ```
- **Reproduce H1 sanitized exports & tables (from repo root):**
  ```powershell
  $env:PYTHONUTF8 = '1'; $env:CSC2108_STUDY_ROOT = '<H1_STUDY_ROOT>'
  <VENV_PYTHON> -m h.analyze_h1
  ```
- **Resume / launch an H queue safely (never double-bills completed cells):**
  ```powershell
  $env:PYTHONUTF8 = '1'; $env:CSC2108_STUDY_ROOT = '<H1_STUDY_ROOT>'
  $env:CSC2108_OLLAMA_BASE = 'http://127.0.0.1:11435'; $env:OLLAMA_HOST = '127.0.0.1:11435'
  $env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
  <VENV_PYTHON> -m h.queue_h run --manifest <MANIFEST_JSON> --mode H-P --batch <BATCH> --study <H1_STUDY_ROOT> --allowlist <ALLOWLIST_JSON>
  <VENV_PYTHON> -m h.queue_h score --manifest <MANIFEST_JSON> --mode H-P --batch <BATCH> --study <H1_STUDY_ROOT> --allowlist <ALLOWLIST_JSON>
  ```
- **H2 / Validation Safeguard:** Neither H2 nor Monday's 20-task validation has been started. All 103 reserved tasks and all 43 H2 disjoint reserve tasks remain untouched.
