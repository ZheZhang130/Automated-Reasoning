# Condition H Architecture & Implementation

All Condition H code lives in the isolated `h/` package on branch `feat/csc2108-h` with **zero modifications** to any frozen A–G file (`fg/`, `guided_agent/`, `local_eval_v2/`, `local_baseline/`, `local_agent/`, `judge/`, `planning_frontier/`, `enhanced_de/`).

## 1. Module Layout

| Module | Responsibility |
|---|---|
| `h/firewall.py` | Fail-closed consumed-allowlist validation, 103-reservation exclusion check, and isolated staging into `<H1_STUDY_ROOT>/staged/` without touching old study roots. |
| `h/policies.py` | Immutable `csc2108-h1-policy-v1` definitions and pure decision functions over local telemetry, authoritative public checks and, for the offline length ablation, statement text. |
| `h/ledger_h.py` | Isolated `h1` ledger (350 requests / $60 conservative), locked write-ahead reservations, exact-binding replay, pinned configured API model (`gpt-6.2-sol`), and low/medium reasoning options. Records the model reported by the provider when available. |
| `h/runner_h.py` | Four modes (`local-probe`, `H-R`, `H-P`, `B-live`), an interruptible Ollama request bound from the remaining local deadline, fresh-workspace takeover, candidate snapshots and a separate offline hidden-scoring entry point. |
| `h/queue_h.py` | Resumable single-GPU-lane batch runner (`run` / `score`), atomic `progress.jsonl` + `summary.json`, exclusive GPU lock (unlocked for frontier-only `B-live`), bounded outcome-blind infra retries (`≤2` on transport resets only). |
| `h/test_h.py` | 45 H-engine tests (+ 16 C+ tests in `h/test_c_plus.py` = **61 tests** total). |
| `h/analyze_h1.py` | Reproducible analysis and sanitized exporter producing `h/docs/h1/exports/`. |

## 2. State Machine & Policy Definitions

```text
                       [Task Statement + Public Tests]
                                      │
                                      ▼
         ┌────────────────────────────────────────────────────────┐
         │ Stage 1: Bounded Local Attempt (frozen-v6 Qwen3.5:9b)  │
         │ Prompt: frozen A (no upfront plan)                     │
         │ Caps: <= 3 actions, <= 45.0s interruptible deadline    │
         │ Immediate escalate on: 1st reply > 512 tok or missing, │
         │ truncation, format error, public fail, repair started  │
         └──────────────────────────┬─────────────────────────────┘
                                    │
            Clean Submitted exit + exact authoritative public PASS
            within all Stage-1 caps (<=3 act, <=45s, <=512 tok)?
                       │                                │
                      YES                               NO
                       │                                │
                       ▼                                ▼
         ┌─────────────────────────┐    ┌─────────────────────────────────────┐
         │ LOCAL ACCEPT ($0.00)    │    │ Stage 2: Clean Frontier Takeover    │
         │ Submit exact judged     │    │ Fresh workspace, empty history,     │
         │ bytes snapshot          │    │ zero weak code; gpt-6.2-sol medium, │
         └─────────────────────────┘    │ 8000 cap, 180s/req, max 28 reqs     │
                                        └──────────────────┬──────────────────┘
                                                           │
                       ┌───────────────────────────────────┴───────────────────┐
                       │                                                       │
                       ▼ (H-R: Reference)                                      ▼ (H-P: Main Contender)
         ┌───────────────────────────┐                         ┌──────────────────────────────────────┐
         │ Standard Frozen-B Exit    │                         │ Guarded Early Stop Check (Action 2): │
         │ (continues until normal   │                         │ - Exactly 2 normal 'stop' API calls  │
         │ B submission or cap)      │                         │ - Aligned 1:1 with 2 executed acts   │
         └───────────────────────────┘                         │ - Turn-1 completion_tokens <= 1024   │
                                                               │ - 1st authoritative public PASS      │
                                                               │ - Immutable snapshot matches SHA-256 │
                                                               └──────────┬────────────────┬──────────┘
                                                                         YES               NO
                                                                          │                │
                                                                          ▼                ▼
                                                               ┌────────────────┐  ┌──────────────────┐
                                                               │ Submit judged  │  │ Continue normal  │
                                                               │ Action-2 bytes │  │ B until normal   │
                                                               │ (saves Turn 3) │  │ exit or cap      │
                                                               └────────────────┘  └──────────────────┘
```

### Immutable Policy Fingerprints (`csc2108-h1-policy-v1`)

| Policy / Cut | Role | SHA-256 |
|---|---|---|
| `H-R` | Pure-collaboration reference (bounded local → frozen B) | `a2e1c666549f76db924bd11532bdae4267f15b9ede84c27ba2a894b1795b25cc` |
| `H-P` | Main contender (`H-R` + active Action-2 guarded frontier stop) | `23411ad1c4e8d2348073b59d7f374ce7f5279b46db67b8b5618aad0300851768` |
| `B-live` | Matched live frozen B + passive shadow `B-Guard` snapshot | `5dc7a0bfba9c1fd85a7e00e42221c2857b122838a88dfc8ddb7dd305cfc8e9f0` |
| `local-probe` | Phase 1 GPU-only probe (`≤6` act, `≤90 s`, saves all public-pass snapshots) | `7768abcf967eca95d2a8a737f81db45faade75324b52f7a509965a26c6d0911b` |
| `H-R-Strict` | Pre-registered stricter fallback (`≤320` tok, `≤45` lines, `≤30 s`) | `f7fc742668adbd52aed8578f54ff0b6811afec64cc97b87c5336e99ab82c272f` |
| `H-R30` | Time-only cut (`≤30 s`, no truncation) — killed in Phase 1 | `df2ef6d302308b338097b02987d0f90e2cb7df7438ec4c4349f89831a9eec68d` |
| `H-R-Clean30` | Clean 1st-try cut (`≤3` act, `≤30 s`, no token limit) — killed in Phase 1 | `2438e710d93dfbbc4b7c5d010da171149de91f854763b33da858262e4b4b724b` |
| `H-P-Skip` | Latency sensitivity ablation (`>600` chars before `Sample Input` → skip local) | `12906694590aa1c71ae51421be1097c7844b81c2dee49cc9dca48a25d64e7081` |

## 3. Safeguards, Tests & Sample Live Traces

- **Policy inputs:** Routing and deadlines derive from frozen caps, live local/assistant telemetry and public results. Structured official difficulty, prior hidden outcomes and hidden-suite metadata stay outside runtime routing. IDs serve dispatch, judging, trace identity and cache binding, which can affect admission and replay. Model prompts use staged public statement text and the applicable arm’s permitted context.
- **Aggregate coding bounds:** Stage 2 receives the remaining 20-action / three-repair / 600 s budget and at most 28 frontier requests. The runner times local inference attempts, including caught cancellation, and logs the four frontier token counters and three USD views when available. Process-killed work and missing provider usage require ledger/journal reconciliation.
- **Fallback and replay:** On Stage-2 provider or ledger failure, H preserves a public-passing local snapshot as a flagged diagnostic. Offline scoring can evaluate that fallback separately. The primary result remains an infrastructure-error outcome. Matching completed ledger slots replay without a fresh request.
- **Test coverage:** All 61 H and C+ tests passed, including firewall rejection, escalation/guard conditions, cancellation, takeover isolation, transport/ledger failure and replay. FG package discovery counted 262 tests, with 246 passing and 16 skipped.

### Representative Live Traces (Disjoint Panel, Seed `2108`)

1. **Zero-cost local accept (`abc390_c`, medium, `H-P`):** Qwen wrote clean solution in `475` tokens, passed public tests on Action 2, submitted on Action 3 (`10.4 s` local / `12.3 s` wall, `$0.00000`, `40/40` hidden AC).
2. **Escalation and live guard (`abc388_f`, hard, H-P):** The 572-token first reply exceeded 512 tokens. H-P ended the local stage after Action 1 at 9.4 s and took over in a fresh workspace. The frontier guard fired on Action 2. Two requests cost $0.01167, 24.1 s wall, and the final candidate passed 40/40 hidden cases. The Phase 1 H-R30 candidate failed two hidden cases (one TLE, one RE).
3. **Hard ARC task continuing beyond Action 2 (`arc194_e`, H-P):** The 4,096-token first local reply exceeded the 512-token gate, and the local stage escalated after 42.2 s under its 45 s limit. Frontier Turn 1 used 1,987 completion tokens so the guard did not fire. Four frontier requests cost $0.03577 standard / $0.02972 cached. Wall was 77.9 s and the candidate passed 40/40 hidden cases.
