# Condition H Architecture & Implementation

All Condition H code lives in the isolated `h/` package on branch `feat/csc2108-h` with **zero modifications** to any frozen A–G file (`fg/`, `guided_agent/`, `local_eval_v2/`, `local_baseline/`, `local_agent/`, `judge/`, `planning_frontier/`, `enhanced_de/`).

## 1. Module Layout

| Module | Responsibility |
|---|---|
| `h/firewall.py` | Fail-closed consumed-allowlist validation, 103-reservation exclusion check, and isolated staging into `<H1_STUDY_ROOT>/staged/` without touching old study roots. |
| `h/policies.py` | Immutable `MappingProxyType` policy definitions (`csc2108-h1-policy-v1`) with SHA-256 fingerprints and pure, zero-leakage decision functions (`local_acceptance`, `local_early_escalation`, `frontier_guard`, `evaluate_local_policy_cut`, `should_skip_local_statement`). |
| `h/ledger_h.py` | Isolated `h1` ledger (`350` requests / `$60.00` conservative ceiling), exclusive file locking, atomic pending reservation, write-ahead response replay cache, pinned model verification (`gpt-6.2-sol`), and support for `low` and `medium` reasoning effort. |
| `h/runner_h.py` | End-to-end execution across four modes (`local-probe`, `H-R`, `H-P`, `B-live`), interruptible in-flight Ollama deadlines (`min(180s, remaining_seconds)`), clean fresh-workspace frontier takeover, immutable candidate snapshots, fallback checkpoint preservation, and offline Docker hidden scoring. |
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

- **Zero runtime leakage:** No task ID, official difficulty label, archive outcome, or hidden-suite metadata enters any decision function, timeout, or routing threshold.
- **Aggregate resource bounds:** Stage 1 + Stage 2 respect shared aggregate ceilings (`20` actions, `3` repair groups, `600 s` coding, `≤28` frontier requests). All local inference seconds (including aborted/canceled Stage-1 calls) and all frontier tokens (standard, cached, conservative) are recorded.
- **Fail-closed fallback & resume:** On provider failure or ledger refusal during Stage 2, any public-passing local checkpoint is preserved as an explicit flagged fallback (`error_category` populated, never misclassified as normal H success). Interrupted runs replay completed frontier turns from write-ahead cache without re-billing.
- **Test coverage:** `61/61` tests pass (`h.test_h` + `h.test_c_plus`) covering firewall rejection, all 8 `H-R` early-escalation branches, all 5 `H-P` guard conditions, async Ollama deadline cancellation, clean takeover workspace isolation, ledger refusal vs transport failure, replay zero-double-billing, and `245/245` existing FG tests remain green.

### Representative Live Traces (Disjoint Panel, Seed `2108`)

1. **Zero-cost local accept (`abc390_c`, medium, `H-P`):** Qwen wrote clean solution in `475` tokens, passed public tests on Action 2, submitted on Action 3 (`10.4 s` local / `12.3 s` wall, `$0.00000`, `40/40` hidden AC).
2. **Immediate Turn-1 escalation + live `GuardedEarlyStop` (`abc388_f`, hard, `H-P`):** Qwen Turn 1 emitted `572` tokens (`>512`); host immediately escalated after Action 1 (`9.4 s`, saving `35 s` of local budget). Clean frontier wrote & passed public check on Action 2 (`≤1,024` Turn-1 tokens); host fired `GuardedEarlyStop` (`2` req, `$0.01167`, `24.1 s` total wall, `40/40` hidden AC — preventing the PPHF TLE bug `H-R30` accepted).
3. **Hard multi-turn ARC task declining early stop (`arc194_e`, hard, `H-P`):** Qwen hit the interruptible `42.2 s` cap and escalated cleanly. Frontier Turn 1 exceeded `1,024` tokens and required repair turns; `GuardedEarlyStop` properly declined to fire, allowing frontier to finish in `4` turns (`$0.03577` std / `$0.02971` cached, `77.9 s` total wall, `40/40` hidden AC).
