# Offline Strict vs. Defer Trigger Simulation (`fg/g3_defer_sim.py`)

**Generated (UTC):** `2026-12-09T14:08:03Z`  
**Trigger decision basis:** Public trajectory information ONLY (`result.json`, `attempts.jsonl`, `agent-*/result.json`, `agent-*/trajectory.json`) replayed through `GController3` + live `Budget`.  
**Hidden-outcome note:** Hidden verdicts (where shown) label offline research cohorts ONLY and never enter trigger logic.

## 1. Per-Batch Summary

| Batch | C Runs | Strict Fires | Defer Fires | Calls Saved (`/Strict`) | Defer Blocked | Defer Trigger Kinds | Needs Live Defer | Budget Parity Mismatches |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| `cen3` | 37 | 21 | 20 | 1 (4.8%) | 0 | `identical_rewrite_stall`:7, `length_stop_stall`:1, `second_failure`:12 | 20 | 0 |
| `pilot-c` | 39 | 11 | 11 | 0 (0.0%) | 0 | `identical_rewrite_stall`:9, `second_failure`:2 | 11 | 0 |
| `pc` | 30 | 15 | 12 | 3 (20.0%) | 0 | `identical_rewrite_stall`:3, `second_failure`:9 | 12 | 0 |
| `census` | 22 | 8 | 8 | 0 (0.0%) | 0 | `identical_rewrite_stall`:2, `second_failure`:6 | 8 | 0 |
| `census2` | 16 | 8 | 8 | 0 (0.0%) | 0 | `identical_rewrite_stall`:4, `second_failure`:4 | 8 | 0 |
| `census3` | 15 | 8 | 8 | 0 (0.0%) | 0 | `identical_rewrite_stall`:7, `second_failure`:1 | 8 | 0 |

## 2. Deduplicated Unique Live-C States Summary

- **Unique `(task_id, seed)` C states:** 159 (omitted 0 determinism-check duplicates from unique totals)
- **Strict (`G3-replan`) would fire:** 71 / 159 (blocked by budget guard: 0; min `actions_left`: 15)
- **Defer (`G3-defer`) would fire:** 67 / 159 (blocked by budget guard: 0; min `actions_left`: 14; max `repairs_used`: 1)
- **Frontier calls saved by defer:** **4 / 71 (5.6%)**
- **Non-firing states identical to live C under defer:** 92 / 159
- **States requiring live defer runs:** 67
- **Defer trigger breakdown:** `identical_rewrite_stall`=32, `length_stop_stall`=1, `second_failure`=34
- **Budget replay parity:** 92 full-trajectory runs checked, 0 mismatches

## 3. States Where Defer Saves a Call (Strict Fires, Defer Does Not: n=4)

Under deterministic local execution, these states are **identical to live C** under `G3-defer` (0 frontier calls).

| State | Batch | Strict Act | Defer Outcome | Stall Skips | C Exit (`act`, `rep`) | Hidden Class (Research Only) |
|---|---|---:|---|---:|---|---|
| `abc399_e@2120` | `cen3` | a2 | 1-retry public pass (no trigger) | 0 | `submitted` (5, 1) | `—` |
| `abc382_f@2108` | `pc` | a3 | 1-retry public pass (no trigger) | 0 | `submitted` (6, 1) | `—` |
| `abc382_f@2109` | `pc` | a3 | 1-retry public pass (no trigger) | 0 | `submitted` (6, 1) | `—` |
| `arc186_a@2110` | `pc` | a2 | 1-retry public pass (no trigger) | 0 | `submitted` (5, 1) | `—` |

## 4. States Requiring Live Defer Runs (Defer Fires: n=67)

Each state below triggers `G3-defer` at a post-failure-1 action and therefore diverges from live C (and from strict `G3-replan`), so its outcome requires a live `G3-defer` run.

| State | Batch | Strict Act | Defer Act | Defer Trigger Kind | `actions_left` | `repairs_used` | C Exit | Hidden Class (Research Only) |
|---|---|---:|---:|---|---:|---:|---|---|
| `abc376_c@2121` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc379_c@2120` | `cen3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc379_c@2121` | `cen3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc380_f@2120` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc380_f@2121` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `—` |
| `abc380_g@2120` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc389_g@2120` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `—` |
| `abc389_g@2121` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `repair_limit` | `—` |
| `abc391_d@2120` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc391_g@2120` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc391_g@2121` | `cen3` | a2 | a2 | `length_stop_stall` | 18 | 0 | `action_limit` | `—` |
| `abc394_e@2120` | `cen3` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `action_limit` | `—` |
| `abc394_f@2121` | `cen3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `—` |
| `abc399_e@2121` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `arc190_d@2120` | `cen3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `arc190_d@2121` | `cen3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `arc192_e@2120` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `arc192_e@2121` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `arc194_c@2121` | `cen3` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `agent_error` | `—` |
| `arc196_a@2121` | `cen3` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `—` |
| `abc363_d@2108` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc363_d@2109` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc363_d@2110` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc370_e@2108` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc370_e@2109` | `pilot-c` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc372_f@2108` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `arc182_d@2108` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `arc182_d@2110` | `pilot-c` | a3 | a5 | `second_failure` | 15 | 1 | `action_limit` | `—` |
| `arc182_e@2108` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `—` |
| `arc182_e@2109` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `agent_error` | `—` |
| `arc182_e@2110` | `pilot-c` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `—` |
| `abc376_c@2108` | `pc` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `—` |
| `abc376_c@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc379_c@2108` | `pc` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc379_c@2109` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc379_c@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc380_f@2108` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc380_g@2109` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc380_g@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `—` |
| `abc383_d@2108` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc383_d@2109` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc383_d@2110` | `pc` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `arc186_a@2108` | `pc` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `—` |
| `abc391_g@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `abc394_e@2109` | `census` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `action_limit` | `—` |
| `abc399_e@2109` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `—` |
| `arc190_d@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `repair_limit` | `—` |
| `arc192_e@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `repair_limit` | `—` |
| `arc192_e@2109` | `census` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `arc194_c@2108` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `—` |
| `arc196_a@2110` | `census` | a2 | a4 | `second_failure` | 16 | 1 | `repair_limit` | `—` |
| `abc391_d@2110` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `agent_error` | `—` |
| `abc393_f@2109` | `census2` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `submitted` | `—` |
| `abc394_f@2110` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc397_b@2108` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc398_g@2109` | `census2` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `repair_limit` | `—` |
| `abc399_b@2109` | `census2` | a2 | a4 | `second_failure` | 16 | 1 | `submitted` | `—` |
| `abc399_e@2110` | `census2` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `action_limit` | `—` |
| `arc192_e@2110` | `census2` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `repair_limit` | `—` |
| `abc391_d@2112` | `census3` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `agent_error` | `—` |
| `abc394_f@2112` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc397_b@2111` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc398_g@2112` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `abc398_g@2113` | `census3` | a2 | a3 | `identical_rewrite_stall` | 17 | 0 | `action_limit` | `—` |
| `arc191_d@2111` | `census3` | a2 | a4 | `second_failure` | 16 | 1 | `action_limit` | `—` |
| `arc191_d@2112` | `census3` | a5 | a6 | `identical_rewrite_stall` | 14 | 0 | `agent_error` | `—` |
| `arc191_d@2113` | `census3` | a3 | a4 | `identical_rewrite_stall` | 16 | 0 | `agent_error` | `—` |
