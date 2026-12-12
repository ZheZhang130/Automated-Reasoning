# FG3 matched results: f3ds

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| f3ds | 4 | 4 | 4 | 0 | 0 |

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| f3ds | F3-verify | 4 | 4 | 4 | 4/4 | 0/0 | +4 | 4/0 | 4/4/4 | 1 (0) | 4/0 | 4 (0) | 0 | 0.0542 | 0.0412 | 111.7 / 183.5 | 78.1 | 12.5 | 20.5 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| f3ds | F3-verify | PPHF | 4 | 4 | 4 | 4/4 | 0/0 | +4 |

### Decisions, review status, defect classes, exits

* **f3ds|F3-verify**: status {'delivered': 4}; decisions {'REPAIR': 4}; defects {'IMPLEMENTATION': 4}; exits {'submitted': 3, 'action_limit': 1}; actions after trigger (median) 3.0000; repairs after trigger (median) -

## F3 gate alerts (before abstention) and spec telemetry

* **F3-verify**: states_assigned=4; states_checked=4; labels={'STRESS_FAILURE': 4}; alerts_states=0; alerts_snapshots=0; alerts_tasks=0; alert_truth_snapshots={}; pphf_assigned=4; pphf_checked=4; pphf_detected=0; pphf_distinct_tasks_fired=0; false_alarm_states=0; safe_checked=0; false_alarm_tasks=0; false_alarms_kept=0; true_firings_kept_miss=0; converted_among_firings=0; stress_failures=4; verifier_errors=0; no_admitted_checks=0; spec_bug=0; rolled_back=0; rechecks=3; spec_status={'reused_bank': 4}; spec_reference_status={'admitted': 4}; note=conversion informative only with >= 4 distinct PPHF tasks among firings (Amendment A1)

## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 354 rows, std $3.2712, conservative $19.6274 (cap 550 req / $45.0); by kind {'f3-spec': 37, 'plan': 13, 'coder': 118, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 19, 'F3-review-blind-v1': 45, 'g2-replan': 11}; not joined to an analyzed run: {'f3-spec': 37, 'plan': 13, 'coder': 118, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 15, 'F3-review-blind-v1': 45, 'g2-replan': 11} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| f3ds | abc372_f@2109 | F3-verify | 1 | PPHF | candidate_failure:6 | pass:25/25 | rescue | 19 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0379 | 96.6 | 13.7 | OK | - | - | - |
| f3ds | abc372_f@2110 | F3-verify | 1 | PPHF | candidate_failure:6 | pass:25/25 | rescue | 19 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0371 | 60.2 | 10.2 | OK | - | - | - |
| f3ds | arc182_e@2108 | F3-verify | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | REPAIR | IMPLEMENTATION | action_limit | 1 | 1 | 0.0457 | 183.5 | 14.0 | OK | - | - | - |
| f3ds | arc182_e@2110 | F3-verify | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0442 | 126.9 | 11.3 | OK | - | - | - |
