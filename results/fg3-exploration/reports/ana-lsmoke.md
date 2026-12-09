# FG3 matched results: lsmoke-gpu-s2108, lsmoke-api-s2108

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| lsmoke-gpu-s2108 | 4 | 4 | 4 | 0 | 0 |
| lsmoke-api-s2108 | 1 | 1 | 1 | 0 | 0 |

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| lsmoke-api-s2108 | B | 1 | 1 | 1 | 0/0 | 0/1 | +0 | 0/0 | 0/0/0 | 0 (0) | 0/0 | 3 (0) | 0 | 0.0038 | 0.0038 | 11.7 / 11.7 | 10.4 | 0.0 | 0.0 |
| lsmoke-gpu-s2108 | A | 1 | 1 | 1 | 0/0 | 0/1 | +0 | 0/0 | 0/0/0 | 0 (0) | 0/0 | 0 (0) | 0 | 0.0000 | 0.0000 | 12.4 / 12.4 | 11.4 | 0.0 | 0.0 |
| lsmoke-gpu-s2108 | C | 1 | 1 | 1 | 0/0 | 0/1 | +0 | 0/0 | 0/0/0 | 0 (0) | 0/0 | 0 (0) | 0 | 0.0000 | 0.0031 | 12.0 / 12.0 | 11.3 | 0.0 | 0.0 |
| lsmoke-gpu-s2108 | F3-verify | 1 | 1 | 1 | 0/0 | 0/1 | +0 | 0/0 | 0/0/0 | 0 (0) | 1/0 | 0 (0) | 0 | 0.0000 | 0.0110 | 34.0 / 34.0 | 13.6 | 0.0 | 2.8 |
| lsmoke-gpu-s2108 | G3-replan | 1 | 1 | 1 | 0/0 | 0/1 | +0 | 0/0 | 0/0/0 | 0 (0) | 1/0 | 0 (0) | 0 | 0.0000 | 0.0031 | 12.1 / 12.1 | 11.4 | 0.0 | 0.0 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| lsmoke-api-s2108 | B | C-pass | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| lsmoke-gpu-s2108 | A | C-pass | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| lsmoke-gpu-s2108 | C | C-pass | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| lsmoke-gpu-s2108 | F3-verify | C-pass | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| lsmoke-gpu-s2108 | G3-replan | C-pass | 1 | 1 | 1 | 0/0 | 0/1 | +0 |

### Decisions, review status, defect classes, exits


## FG2 v1 reference on the same states (FG2 v1, one draw; draw 1 of FG3 rows only)

| batch|arm | G2-replan pass/n (resc, regr) | G2-refresh pass/n (resc, regr) | G2-sham pass/n (resc, regr) |
|---|---|---|---|
| lsmoke-gpu-s2108|G3-replan | 0/0 (0, 0) | 0/0 (0, 0) | 0/0 (0, 0) |

## F3 gate alerts (before abstention) and spec telemetry

* **F3-verify**: states_assigned=1; states_checked=1; labels={'PASS': 1}; alerts_states=0; alerts_snapshots=0; alerts_tasks=0; alert_truth_snapshots={}; pphf_assigned=0; pphf_checked=0; pphf_detected=0; pphf_distinct_tasks_fired=0; false_alarm_states=0; safe_checked=1; false_alarm_tasks=0; false_alarms_kept=0; true_firings_kept_miss=0; converted_among_firings=0; stress_failures=0; verifier_errors=0; no_admitted_checks=0; spec_bug=0; rolled_back=0; rechecks=0; spec_status={'authored': 1}; spec_reference_status={'admitted': 1}; note=conversion informative only with >= 4 distinct PPHF tasks among firings (Amendment A1)

## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 373 rows, std $3.4904, conservative $20.9426 (cap 550 req / $45.0); by kind {'f3-spec': 38, 'plan': 13, 'coder': 121, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 19, 'F3-review-blind-v1': 45, 'g2-replan': 11, 'F3-review-example-v1': 15}; not joined to an analyzed run: {'f3-spec': 38, 'plan': 13, 'coder': 118, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 19, 'F3-review-blind-v1': 45, 'g2-replan': 11, 'F3-review-example-v1': 15} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lsmoke-api-s2108 | abc387_a@2108 | B | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0038 | 11.7 | 0.0 | - | - | - | - |
| lsmoke-gpu-s2108 | abc387_a@2108 | A | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0000 | 12.4 | 0.0 | - | - | - | - |
| lsmoke-gpu-s2108 | abc387_a@2108 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0031 | 12.0 | 0.0 | - | - | - | - |
| lsmoke-gpu-s2108 | abc387_a@2108 | F3-verify | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0110 | 34.0 | 0.0 | OK | - | - | - |
| lsmoke-gpu-s2108 | abc387_a@2108 | G3-replan | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | not_triggered | - | - | submitted | - | 0 | 0.0031 | 12.1 | 0.0 | OK | - | - | - |
