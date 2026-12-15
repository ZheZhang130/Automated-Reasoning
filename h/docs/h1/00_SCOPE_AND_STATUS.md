# H1 Scope, Status, and Operations Handoff

- **Session:** Saturday, December 12, 2026 (22:38 EST) → Sunday, December 13, 2026 (~02:00 EST), America/Toronto.
- **Lead Orchestrator:** Gemini Neon (`gemini-4-neon`), with GPT-6.2 Sol (firewall, offline analysis, C+, H engine, Phase 0 audit), GPT-6.2 Astra (independent literature review and unanchored architecture proposals), and Claude Opus 5.5 (one focused strategic architecture critique; remaining weekly capacity preserved for Sunday's H2 checkpoint).
- **Integration Branch:** `feat/csc2108-h` (branched from canonical historical F/G commit `aac8eb55d0e9296bb4b08effcd1a46723a547659`).
- **Isolated Study Root:** `<H1_STUDY_ROOT>` (separate from `final-study`, `fg3-study`, and `fg3-historical-bench-study`; zero writes to prior study roots).
- **Experimental Model Pair (unchanged):** Local `qwen3.5:9b` Q4_K_M (`56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`) via vendored Ollama `0.40.19` on `127.0.0.1:11435` + Frontier `gpt-6.2-sol` via paid API (`h1` ledger profile). Judge: `csc2108-judge:0.2.1` (`sha256:c8e6c9b6aeed7dd368d682c21d147041b46d93d7d7f627802eb21d9e1682c992`); sandbox: `python:3.11-slim-bookworm` (`sha256:a83ba18aef0f865b1a4a611c2cf460fe446f2795673bbb9fe43be570439e3b39`).

## Executive Summary

1. **Validation cohort designated before development:** The H1 firewall attestation records an outcome-blind 20-task validation selection (4 easy / 8 medium / 8 hard, intended seeds 2108–2110), zero overlap with 169 consumed tasks, and restricted manifest SHA-256 `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249`. The handoff records a separate 43-task consumed H2 panel withheld from H1 execution.
2. **C+ implementation and smoke:** C+ uses the strict G3 public-failure trigger, local-budget guard and delivery wrapper. Both paid calls received only the public statement, original plan and generic failure notice and returned KEEP. The three smoke cells yielded one hidden pass (`abc387_a`, no trigger) and two hidden failures. All 16 C+ tests passed. The Monday plan, authorization and freeze wiring remain open.
3. **Condition H candidates implemented and tested live on disjoint consumed tasks:** Built `H-R` (strict bounded local cascade → clean frozen B) as the pure-collaboration reference and `H-P` (`H-R` + host-enforced guarded frontier early termination after Action 2) as the main contender, paired with passive shadow `B-Guard` from live frozen `B`.
   - **Phase 1 (42 disjoint tasks, `$0` API):** `H-R` achieved **8/8 (100.0%) prospective precision** (`0` wrong accepts), rejecting all `4` disjoint PPHF cases including an `11.35 s` clean hard public pass (`abc388_f`, `572` first-reply tokens). Both time-only cuts (`H-R30`, `H-R-Clean30`) failed the pre-registered kill criterion with `2` wrong hard accepts each.
   - **Phase 2 (24 consumed development tasks drawn from Phase 1, `4E/8M/12H`, seed `2108`):** B-live, B-Guard, H-R and H-P each passed 22/24 (91.7%) on the same cells with zero paired losses vs B-live. The Monday-shaped 20-task subset was 18/20 and the preregistered 16-task core was 14/16, both with zero paired losses. Monday-reweighted matched-B estimates were 18.0% standard / 19.2% cached savings for H-R vs B (7.4% cached vs B-Guard) and 31.8% / 27.9% for H-P vs B (15.8% / 17.4% vs B-Guard). Observed H-P savings were 40.9% standard / 35.0% cached on Monday weights. On the unweighted 24-task panel, live requests fell from 77 to 39 (49.4%).
   - **Two-seed stability check (10 consumed tasks from the 24-task panel, `2E/4M/4H`):** B-live and B-Guard passed 20/20. H-P passed 19/20, with one paired loss. On `abc356_e@2109` a 373-token, 44-line quadratic candidate passed public in 9.8 s and timed out on 16/20 hidden cases. The strict cap and a retrospective AST/constraint rule flagged this candidate. H2 compares a static veto with a conditional timing check.
   - **Candidate T spend screen:** Six live low-effort audit calls averaged $0.006042, 87.4% of the $0.00691433 mean of the six paired guarded H-P runs. The preregistered screen was 40% of the expected medium B-Guard price (~$0.007, or ~$0.0028). One KEEP failed hidden scoring on the confirmed `abc376_e@2108` stdout-cap defect. T was dropped before H2.

## API Authorization & Complete H1 Ledger Reconciliation

Authorized H1 development ceilings: **350 requests** | **USD $60.00 conservative** (isolated `h1` ledger profile).

| Condition / Lane | Requests | Completed / Failed | Input Tokens | Cached Tokens | Output Tokens | Reasoning Tokens | Standard USD | Cached USD ($0.10/M) | Conservative USD (6×) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `C+` live smoke (3 tasks) | 2 | 2 / 0 | 4,177 | 0 | 60 | 46 | $0.008954 | $0.008954 | $0.053724 |
| `B-live` | 121 | 121 / 0 | 134,130 | 42,578 | 19,762 | 7,704 | $0.465880 | $0.3849818 | $2.795280 |
| `H-R` | 65 | 65 / 0 | 65,872 | 17,798 | 13,500 | 5,702 | $0.266744 | $0.2329278 | $1.600464 |
| `H-P` | 67 | 67 / 0 | 87,263 | 33,535 | 17,303 | 6,573 | $0.347556 | $0.2838395 | $2.085336 |
| `T-probe` low-effort audit falsification (6 tasks) | 6 | 6 / 0 | 13,980 | 0 | 829 | 160 | $0.036250 | $0.036250 | $0.217500 |
| **H1 Total Spent** | **261** | **261 / 0** | **305,422** | **93,911** | **51,454** | **20,185** | **$1.125384** | **$0.946953** | **$6.752304** |
| **Remaining H1 Ceiling Headroom** | **89 (25.4%)** | — | — | — | — | — | — | — | **$53.247696 (88.7%)** |

All 261 exported ledger reservations completed, and the 104 exported Phase 2 live cells have scored candidates and no recorded error category or infrastructure retry. Those cells account for the 253 coder calls. The C+ and T records account for the other eight. Unreserved refusals and payment duplication outside the export require independent log or provider reconciliation. Paid H2 work requires explicit H2 authorization or an explicitly approved cap within the remaining 89 requests and $53.247696 conservative. [Revised H2 plan](08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md#5-h2-preregistration-and-eight-hour-plan)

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
  <VENV_PYTHON> -m unittest discover -s fg -t . -p "test_*.py"
  ```
- **Reproduce H1 sanitized exports & tables (from repo root):**
  ```powershell
  $env:PYTHONUTF8 = '1'; $env:CSC2108_STUDY_ROOT = '<H1_STUDY_ROOT>'
  <VENV_PYTHON> -m h.analyze_h1
  ```
- **Run or resume the development H queue:** Reuses bound terminal results and available ledger receipts. The same batch and study bindings must be preserved, and infrastructure or pending-payment outcomes require review before a rerun.
  ```powershell
  $env:PYTHONUTF8 = '1'; $env:CSC2108_STUDY_ROOT = '<H1_STUDY_ROOT>'
  $env:CSC2108_OLLAMA_BASE = 'http://127.0.0.1:11435'; $env:OLLAMA_HOST = '127.0.0.1:11435'
  $env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
  <VENV_PYTHON> -m h.queue_h run --manifest <MANIFEST_JSON> --mode H-P --batch <BATCH> --study <H1_STUDY_ROOT> --allowlist <ALLOWLIST_JSON>
  <VENV_PYTHON> -m h.queue_h score --manifest <MANIFEST_JSON> --mode H-P --batch <BATCH> --study <H1_STUDY_ROOT> --allowlist <ALLOWLIST_JSON>
  ```
- **H2 / Validation Safeguard:** Neither H2 nor Monday's 20-task validation has been started. All 103 reserved tasks and all 43 H2 disjoint reserve tasks remain untouched.
