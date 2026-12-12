# FG3 matched results: f3dv

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| f3dv | 7 | 7 | 7 | 0 | 0 |

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| f3dv | F3-verify | 7 | 7 | 5 | 5/7 | 0/0 | +5 | 5/0 | 7/7/7 | 2 (0) | 7/0 | 7 (0) | 0 | 0.0854 | 0.0465 | 117.1 / 187.9 | 92.3 | 11.9 | 7.6 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| f3dv | F3-verify | PPHF | 7 | 7 | 5 | 5/7 | 0/0 | +5 |

### Decisions, review status, defect classes, exits

* **f3dv|F3-verify**: status {'delivered': 7}; decisions {'REPAIR': 7}; defects {'IMPLEMENTATION': 7}; exits {'submitted': 5, 'action_limit': 2}; actions after trigger (median) 3.0000; repairs after trigger (median) -

## F3 gate alerts (before abstention) and spec telemetry

* **F3-verify**: states_assigned=7; states_checked=7; labels={'VERIFIED_PROPERTY_VIOLATION': 6, 'BOUNDED_ORACLE_MISMATCH': 1}; alerts_states=7; alerts_snapshots=7; alerts_tasks=4; alert_truth_snapshots={'hidden_fail': 7}; pphf_assigned=7; pphf_checked=7; pphf_detected=7; pphf_distinct_tasks_fired=4; false_alarm_states=0; safe_checked=0; false_alarm_tasks=0; false_alarms_kept=0; true_firings_kept_miss=0; converted_among_firings=5; stress_failures=0; verifier_errors=0; no_admitted_checks=0; spec_bug=0; rolled_back=1; rechecks=6; spec_status={'compiled_cached_bundle': 4, 'reused_bank': 3}; spec_reference_status={'admitted': 7}; note=conversion informative only with >= 4 distinct PPHF tasks among firings (Amendment A1)

## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 240 rows, std $1.9593, conservative $11.7556 (cap 550 req / $45.0); by kind {'f3-spec': 24, 'plan': 13, 'coder': 118, 'g3-replan': 36, 'g3-codeonly': 21, 'g3-refresh': 21, 'F3-review-v1': 7}; not joined to an analyzed run: {'f3-spec': 24, 'plan': 13, 'coder': 118, 'g3-replan': 36, 'g3-codeonly': 21, 'g3-refresh': 21} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| f3dv | abc391_d@2109 | F3-verify | 1 | PPHF | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0639 | 64.1 | 9.4 | OK | - | - | - |
| f3dv | abc391_d@2111 | F3-verify | 1 | PPHF | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0622 | 118.5 | 10.8 | OK | - | - | - |
| f3dv | abc394_f@2108 | F3-verify | 1 | PPHF | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0374 | 97.9 | 13.9 | OK | - | - | - |
| f3dv | abc394_f@2110 | F3-verify | 1 | PPHF | candidate_failure:36 | candidate_failure:36/40 | both_fail | 0 | delivered | REPAIR | IMPLEMENTATION | action_limit | 8 | 1 | 0.0374 | 187.9 | 12.4 | OK | - | - | - |
| f3dv | abc394_f@2111 | F3-verify | 1 | PPHF | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0378 | 117.1 | 15.6 | OK | - | - | - |
| f3dv | abc397_b@2109 | F3-verify | 1 | PPHF | candidate_failure:8 | candidate_failure:8/40 | both_fail | 0 | delivered | REPAIR | IMPLEMENTATION | action_limit | 17 | 1 | 0.0231 | 152.5 | 8.0 | OK | - | - | - |
| f3dv | abc398_g@2110 | F3-verify | 1 | PPHF | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0634 | 114.7 | 11.9 | OK | - | - | - |
