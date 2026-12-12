# FG3 matched results: f3dv

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| f3dv | 32 | 32 | 32 | 0 | 0 |

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| f3dv | F3-verify | 32 | 32 | 28 | 13/17 | 0/15 | +13 | 13/0 | 15/15/15 | 2 (0) | 32/0 | 15 (0) | 0 | 0.2165 | 0.0402 | 64.1 / 195.5 | 50.3 | 0.0 | 4.6 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| f3dv | F3-verify | PPHF | 17 | 17 | 13 | 13/17 | 0/0 | +13 |
| f3dv | F3-verify | self-recover | 5 | 5 | 5 | 0/0 | 0/5 | +0 |
| f3dv | F3-verify | C-pass | 10 | 10 | 10 | 0/0 | 0/10 | +0 |

### Decisions, review status, defect classes, exits

* **f3dv|F3-verify**: status {'gate_not_firing': 17, 'delivered': 15}; decisions {'REPAIR': 15}; defects {'IMPLEMENTATION': 15}; exits {'submitted': 30, 'action_limit': 2}; actions after trigger (median) 3.0000; repairs after trigger (median) -

## F3 gate alerts (before abstention) and spec telemetry

* **F3-verify**: states_assigned=32; states_checked=32; labels={'PASS': 17, 'VERIFIED_PROPERTY_VIOLATION': 9, 'BOUNDED_ORACLE_MISMATCH': 6}; alerts_states=15; alerts_snapshots=15; alerts_tasks=5; alert_truth_snapshots={'hidden_fail': 15}; pphf_assigned=17; pphf_checked=17; pphf_detected=15; pphf_distinct_tasks_fired=5; false_alarm_states=0; safe_checked=15; false_alarm_tasks=0; false_alarms_kept=0; true_firings_kept_miss=0; converted_among_firings=13; stress_failures=0; verifier_errors=0; no_admitted_checks=0; spec_bug=0; rolled_back=1; rechecks=14; spec_status={'compiled_cached_bundle': 12, 'reused_bank': 19, 'authored': 1}; spec_reference_status={'admitted': 30, 'unverified': 2}; note=conversion informative only with >= 4 distinct PPHF tasks among firings (Amendment A1)

## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 249 rows, std $2.1054, conservative $12.6325 (cap 550 req / $45.0); by kind {'f3-spec': 25, 'plan': 13, 'coder': 118, 'g3-replan': 36, 'g3-codeonly': 21, 'g3-refresh': 21, 'F3-review-v1': 15}; not joined to an analyzed run: {'f3-spec': 25, 'plan': 13, 'coder': 118, 'g3-replan': 36, 'g3-codeonly': 21, 'g3-refresh': 21} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| f3dv | abc376_c@2120 | F3-verify | 1 | C-pass | pass:27 | pass:27/27 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0224 | 35.1 | 0.0 | OK | - | - | - |
| f3dv | abc380_f@2120 | F3-verify | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0241 | 195.5 | 0.0 | OK | - | - | - |
| f3dv | abc380_g@2121 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0226 | 38.4 | 0.0 | OK | - | - | - |
| f3dv | abc383_d@2108 | F3-verify | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0193 | 64.0 | 0.0 | OK | pass | pass | pass |
| f3dv | abc383_d@2109 | F3-verify | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0193 | 96.0 | 0.0 | OK | pass | pass | candidate_failure |
| f3dv | abc383_d@2110 | F3-verify | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0193 | 94.5 | 0.0 | OK | pass | pass | candidate_failure |
| f3dv | abc385_e@2109 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0254 | 33.1 | 0.0 | OK | - | - | - |
| f3dv | abc385_e@2110 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0254 | 26.7 | 0.0 | OK | - | - | - |
| f3dv | abc387_f@2110 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0214 | 37.3 | 0.0 | OK | - | - | - |
| f3dv | abc391_d@2108 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0504 | 35.4 | 0.0 | OK | - | - | - |
| f3dv | abc391_d@2109 | F3-verify | 1 | PPHF | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0639 | 64.1 | 9.4 | OK | - | - | - |
| f3dv | abc391_d@2111 | F3-verify | 1 | PPHF | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0622 | 118.5 | 10.8 | OK | - | - | - |
| f3dv | abc391_d@2113 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0504 | 28.7 | 0.0 | OK | - | - | - |
| f3dv | abc391_d@2120 | F3-verify | 1 | PPHF | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0645 | 224.6 | 11.3 | OK | - | - | - |
| f3dv | abc391_d@2121 | F3-verify | 1 | PPHF | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0636 | 56.2 | 10.5 | OK | - | - | - |
| f3dv | abc394_f@2108 | F3-verify | 1 | PPHF | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0374 | 97.9 | 13.9 | OK | - | - | - |
| f3dv | abc394_f@2110 | F3-verify | 1 | PPHF | candidate_failure:36 | candidate_failure:36/40 | both_fail | 0 | delivered | REPAIR | IMPLEMENTATION | action_limit | 8 | 1 | 0.0374 | 187.9 | 12.4 | OK | - | - | - |
| f3dv | abc394_f@2111 | F3-verify | 1 | PPHF | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0378 | 117.1 | 15.6 | OK | - | - | - |
| f3dv | abc394_f@2121 | F3-verify | 1 | PPHF | candidate_failure:38 | candidate_failure:38/40 | both_fail | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0249 | 103.1 | 0.0 | OK | - | - | - |
| f3dv | abc397_b@2109 | F3-verify | 1 | PPHF | candidate_failure:8 | candidate_failure:8/40 | both_fail | 0 | delivered | REPAIR | IMPLEMENTATION | action_limit | 17 | 1 | 0.0231 | 152.5 | 8.0 | OK | - | - | - |
| f3dv | abc397_b@2112 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0147 | 57.4 | 0.0 | OK | - | - | - |
| f3dv | abc397_b@2113 | F3-verify | 1 | PPHF | candidate_failure:8 | pass:40/40 | rescue | 32 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0237 | 46.5 | 8.2 | OK | - | - | - |
| f3dv | abc397_b@2120 | F3-verify | 1 | PPHF | candidate_failure:8 | pass:40/40 | rescue | 32 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0227 | 32.0 | 8.9 | OK | - | - | - |
| f3dv | abc397_b@2121 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0147 | 16.3 | 0.0 | OK | - | - | - |
| f3dv | abc398_g@2110 | F3-verify | 1 | PPHF | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0634 | 114.7 | 11.9 | OK | - | - | - |
| f3dv | abc398_g@2120 | F3-verify | 1 | PPHF | candidate_failure:31 | pass:40/40 | rescue | 9 | delivered | REPAIR | IMPLEMENTATION | submitted | 5 | 1 | 0.0725 | 131.6 | 38.3 | OK | - | - | - |
| f3dv | abc398_g@2121 | F3-verify | 1 | PPHF | candidate_failure:36 | pass:40/40 | rescue | 4 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0646 | 56.7 | 10.5 | OK | - | - | - |
| f3dv | abc399_e@2120 | F3-verify | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0285 | 39.9 | 0.0 | OK | - | - | - |
| f3dv | abc399_e@2121 | F3-verify | 1 | PPHF | candidate_failure:39 | candidate_failure:39/40 | both_fail | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0285 | 68.5 | 0.0 | OK | - | - | - |
| f3dv | arc191_a@2108 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0279 | 28.4 | 0.0 | OK | - | - | - |
| f3dv | arc191_d@2120 | F3-verify | 1 | PPHF | candidate_failure:39 | pass:40/40 | rescue | 1 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.1065 | 159.7 | 26.2 | OK | - | - | - |
| f3dv | arc191_d@2121 | F3-verify | 1 | PPHF | candidate_failure:39 | pass:40/40 | rescue | 1 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.1032 | 139.2 | 21.3 | OK | - | - | - |
