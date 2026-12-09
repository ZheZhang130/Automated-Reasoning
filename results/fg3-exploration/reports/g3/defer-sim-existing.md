# Offline Strict vs. Defer Trigger Simulation (`fg/g3_defer_sim.py`)

**Generated (UTC):** `2026-12-09T04:16:33Z`  
**Trigger decision basis:** Public trajectory information ONLY (`result.json`, `attempts.jsonl`, `agent-*/result.json`, `agent-*/trajectory.json`) replayed through `GController3` + live `Budget`.  
**Hidden-outcome note:** Hidden verdicts (where shown) label offline research cohorts ONLY and never enter trigger logic.

## 1. Per-Batch Summary

| Batch | C Runs | Strict Fires | Defer Fires | Calls Saved (`/Strict`) | Defer Blocked | Defer Trigger Kinds | Needs Live Defer | Budget Parity Mismatches |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| `pc` | 30 | 15 | 12 | 3 (20.0%) | 0 | `identical_rewrite_stall`:3, `second_failure`:9 | 12 | 0 |
| `census` | 22 | 8 | 8 | 0 (0.0%) | 0 | `identical_rewrite_stall`:2, `second_failure`:6 | 8 | 0 |
| `census2` | 16 | 8 | 8 | 0 (0.0%) | 0 | `identical_rewrite_stall`:4, `second_failure`:4 | 8 | 0 |
| `census3` | 15 | 8 | 8 | 0 (0.0%) | 0 | `identical_rewrite_stall`:7, `second_failure`:1 | 8 | 0 |
| `det1` | 5 | 3 | 3 | 0 (0.0%) | 0 | `identical_rewrite_stall`:2, `second_failure`:1 | 3 | 0 |
| `det2` | 2 | 1 | 1 | 0 (0.0%) | 0 | `identical_rewrite_stall`:1 | 1 | 0 |
| `det3` | 2 | 1 | 1 | 0 (0.0%) | 0 | `identical_rewrite_stall`:1 | 1 | 0 |
| `det4` | 4 | 3 | 3 | 0 (0.0%) | 0 | `identical_rewrite_stall`:1, `second_failure`:2 | 3 | 0 |

## 2. Deduplicated Unique Live-C States Summary

- **Unique `(task_id, seed)` C states:** 88 (omitted 8 determinism-check duplicates from unique totals)
- **Strict (`G3-replan`) would fire:** 42 / 88 (blocked by budget guard: 0; min `actions_left`: 15)
- **Defer (`G3-defer`) would fire:** 39 / 88 (blocked by budget guard: 0; min `actions_left`: 14; max `repairs_used`: 1)
- **Frontier calls saved by defer:** **3 / 42 (7.1%)**
- **Non-firing states identical to live C under defer:** 49 / 88
- **States requiring live defer runs:** 39
- **Defer trigger breakdown:** `identical_rewrite_stall`=18, `second_failure`=21
- **Budget replay parity:** 49 full-trajectory runs checked, 0 mismatches

### Offline Research Cohort Breakdown (Hidden Outcomes Joined for Analysis Only)

| Live-C Trajectory Class | Unique States | Strict Fires | Defer Fires | Calls Saved | Defer Blocked | Strict-Fire Non-Passes Not Fired by Defer |
|---|---:|---:|---:|---:|---:|---:|
| `fail_public` | 28 | 28 | 28 | 0 | 0 | 0 |
| `other_fail` | 4 | 0 | 0 | 0 | 0 | 0 |
| `pass_direct` | 27 | 0 | 0 | 0 | 0 | 0 |
| `pphf` | 16 | 1 | 1 | 0 | 0 | 0 |
| `self_recover` | 13 | 13 | 10 | 3 | 0 | 0 |

## 3. States Where Defer Saves a Call (Strict Fires, Defer Does Not: n=3)

Under deterministic local execution, these states are **identical to live C** under `G3-defer` (0 frontier calls).

| State | Batch | Strict Act | Defer Outcome | Stall Skips | C Exit (`act`, `rep`) | Hidden Class (Research Only) |
|---|---|---:|---|---:|---|---|
| `abc382_f@2108` | `pc` | a3 | 1-retry public pass (no trigger) | 0 | `submitted` (6, 1) | `self_recover` |
| `abc382_f@2109` | `pc` | a3 | 1-retry public pass (no trigger) | 0 | `submitted` (6, 1) | `self_recover` |
| `arc186_a@2110` | `pc` | a2 | 1-retry public pass (no trigger) | 0 | `submitted` (5, 1) | `self_recover` |

## 4. States Requiring Live Defer Runs (Defer Fires: n=39)

Each state below triggers `G3-defer` at a post-failure-1 action and therefore diverges from live C (and from strict `G3-replan`), so its outcome requires a live `G3-defer` run.

| State | Batch | Strict Act | Defer Act | Defer Trigger Kind | `actions_left` | `repairs_used` | C Exit | Hidden Class (Research Only) |
|---|---|---:|---:|---|---:|---:|---|---|
| `abc376_c@2108` | `pc` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `self_recover` |
| `abc376_c@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `fail_public` |
| `abc379_c@2108` | `pc` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
| `abc379_c@2109` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `fail_public` |
| `abc379_c@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `self_recover` |
| `abc380_f@2108` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `fail_public` |
| `abc380_g@2109` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `self_recover` |
| `abc380_g@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `fail_public` |
| `abc383_d@2108` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `self_recover` |
| `abc383_d@2109` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `self_recover` |
| `abc383_d@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `self_recover` |
| `arc186_a@2108` | `pc` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `self_recover` |
| `abc391_g@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `fail_public` |
| `abc394_e@2109` | `census` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `action_limit` | `fail_public` |
| `abc399_e@2109` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `fail_public` |
| `arc190_d@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `repair_limit` | `fail_public` |
| `arc192_e@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `repair_limit` | `fail_public` |
| `arc192_e@2109` | `census` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
| `arc194_c@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `fail_public` |
| `arc196_a@2110` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `repair_limit` | `fail_public` |
| `abc391_d@2110` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `fail_public` |
| `abc393_f@2109` | `census2` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `self_recover` |
| `abc394_f@2110` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `pphf` |
| `abc397_b@2108` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `self_recover` |
| `abc398_g@2109` | `census2` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `repair_limit` | `fail_public` |
| `abc399_b@2109` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `self_recover` |
| `abc399_e@2110` | `census2` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `action_limit` | `fail_public` |
| `arc192_e@2110` | `census2` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `repair_limit` | `fail_public` |
| `abc391_d@2112` | `census3` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `agent_error` | `fail_public` |
| `abc394_f@2112` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
| `abc397_b@2111` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
| `abc398_g@2112` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
| `abc398_g@2113` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
| `arc191_d@2111` | `census3` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `fail_public` |
| `arc191_d@2112` | `census3` | a5 | a6 | `identical_rewrite_stall` | 14 | 0 | `agent_error` | `fail_public` |
| `arc191_d@2113` | `census3` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `agent_error` | `fail_public` |
| `abc389_g@2108` | `det1` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `fail_public` |
| `abc398_g@2108` | `det1` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
| `abc399_b@2108` | `det1` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `fail_public` |
