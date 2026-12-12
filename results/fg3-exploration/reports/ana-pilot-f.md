# FG3 matched results: pilot-c, pilot-fv, pilot-fa

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| pilot-c | 39 | 39 | 39 | 0 | 0 |
| pilot-fv | 30 | 30 | 30 | 0 | 0 |
| pilot-fa | 30 | 30 | 30 | 0 | 0 |

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| pilot-c | C | 39 | 39 | 26 | 0/13 | 0/26 | +0 | 0/0 | 0/0/0 | 8 (8) | 0/0 | 0 (0) | 0 | 0.0000 | 0.0094 | 16.1 / 214.5 | 15.5 | 0.0 | 0.0 |
| pilot-fa | F3-audit-pass | 30 | 30 | 30 | 4/4 | 0/26 | +4 | 4/0 | 30/30/4 | 1 (0) | 30/0 | 30 (0) | 0 | 0.2398 | 0.0170 | 19.2 / 106.2 | 15.0 | 3.8 | 0.0 |
| pilot-fv | F3-verify | 30 | 30 | 26 | 0/4 | 0/26 | +0 | 0/0 | 0/0/0 | 0 (0) | 30/0 | 0 (0) | 0 | 0.0000 | 0.0223 | 24.4 / 107.2 | 15.5 | 0.0 | 3.2 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| pilot-c | C | C-fail | 9 | 9 | 0 | 0/9 | 0/0 | +0 |
| pilot-c | C | PPHF | 4 | 4 | 0 | 0/4 | 0/0 | +0 |
| pilot-c | C | C-pass | 26 | 26 | 26 | 0/0 | 0/26 | +0 |
| pilot-fa | F3-audit-pass | PPHF | 4 | 4 | 4 | 4/4 | 0/0 | +4 |
| pilot-fa | F3-audit-pass | C-pass | 26 | 26 | 26 | 0/0 | 0/26 | +0 |
| pilot-fv | F3-verify | PPHF | 4 | 4 | 0 | 0/4 | 0/0 | +0 |
| pilot-fv | F3-verify | C-pass | 26 | 26 | 26 | 0/0 | 0/26 | +0 |

### Decisions, review status, defect classes, exits

* **pilot-fa|F3-audit-pass**: status {'keep_abstained': 26, 'delivered': 4}; decisions {'KEEP': 26, 'REPAIR': 4}; defects {'NONE': 26, 'IMPLEMENTATION': 4}; exits {'submitted': 29, 'action_limit': 1}; actions after trigger (median) 3.0000; repairs after trigger (median) -

## F3 gate alerts (before abstention) and spec telemetry

* **F3-verify**: states_assigned=30; states_checked=30; labels={'PASS': 26, 'STRESS_FAILURE': 4}; alerts_states=0; alerts_snapshots=0; alerts_tasks=0; alert_truth_snapshots={}; pphf_assigned=4; pphf_checked=4; pphf_detected=0; pphf_distinct_tasks_fired=0; false_alarm_states=0; safe_checked=26; false_alarm_tasks=0; false_alarms_kept=0; true_firings_kept_miss=0; converted_among_firings=0; stress_failures=4; verifier_errors=0; no_admitted_checks=0; spec_bug=0; rolled_back=0; rechecks=0; spec_status={'authored': 12, 'reused_bank': 18}; spec_reference_status={'admitted': 29, 'unverified': 1}; note=conversion informative only with >= 4 distinct PPHF tasks among firings (Amendment A1)

## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 350 rows, std $3.2170, conservative $19.3023 (cap 550 req / $45.0); by kind {'f3-spec': 37, 'plan': 13, 'coder': 118, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 15, 'F3-review-blind-v1': 45, 'g2-replan': 11}; not joined to an analyzed run: {'f3-spec': 37, 'plan': 13, 'coder': 118, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 15, 'F3-review-blind-v1': 15, 'g2-replan': 11} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pilot-c | abc356_a@2108 | C | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0046 | 13.0 | 0.0 | - | - | - | - |
| pilot-c | abc356_a@2109 | C | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0046 | 13.1 | 0.0 | - | - | - | - |
| pilot-c | abc356_a@2110 | C | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0046 | 13.6 | 0.0 | - | - | - | - |
| pilot-c | abc357_d@2108 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0093 | 14.0 | 0.0 | - | - | - | - |
| pilot-c | abc357_d@2109 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0093 | 16.1 | 0.0 | - | - | - | - |
| pilot-c | abc357_d@2110 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0093 | 14.1 | 0.0 | - | - | - | - |
| pilot-c | abc359_c@2108 | C | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0099 | 14.0 | 0.0 | - | - | - | - |
| pilot-c | abc359_c@2109 | C | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0099 | 14.1 | 0.0 | - | - | - | - |
| pilot-c | abc359_c@2110 | C | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0099 | 14.8 | 0.0 | - | - | - | - |
| pilot-c | abc360_c@2108 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0047 | 13.5 | 0.0 | - | - | - | - |
| pilot-c | abc360_c@2109 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0047 | 13.9 | 0.0 | - | - | - | - |
| pilot-c | abc360_c@2110 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0047 | 13.5 | 0.0 | - | - | - | - |
| pilot-c | abc360_d@2108 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0089 | 15.6 | 0.0 | - | - | - | - |
| pilot-c | abc360_d@2109 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0089 | 16.7 | 0.0 | - | - | - | - |
| pilot-c | abc360_d@2110 | C | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0089 | 15.8 | 0.0 | - | - | - | - |
| pilot-c | abc361_a@2108 | C | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0044 | 12.7 | 0.0 | - | - | - | - |
| pilot-c | abc361_a@2109 | C | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0044 | 12.4 | 0.0 | - | - | - | - |
| pilot-c | abc361_a@2110 | C | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0044 | 13.1 | 0.0 | - | - | - | - |
| pilot-c | abc363_d@2108 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/17 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0083 | 86.6 | 0.0 | - | - | - | - |
| pilot-c | abc363_d@2109 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/17 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0083 | 145.6 | 0.0 | - | - | - | - |
| pilot-c | abc363_d@2110 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/17 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0083 | 91.0 | 0.0 | - | - | - | - |
| pilot-c | abc366_f@2108 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0094 | 14.9 | 0.0 | - | - | - | - |
| pilot-c | abc366_f@2109 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0094 | 15.0 | 0.0 | - | - | - | - |
| pilot-c | abc366_f@2110 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0094 | 15.1 | 0.0 | - | - | - | - |
| pilot-c | abc370_e@2108 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/25 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0085 | 107.7 | 0.0 | - | - | - | - |
| pilot-c | abc370_e@2109 | C | 1 | C-fail | candidate_failure:1 | candidate_failure:1/25 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0085 | 225.9 | 0.0 | - | - | - | - |
| pilot-c | abc370_e@2110 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0085 | 35.0 | 0.0 | - | - | - | - |
| pilot-c | abc372_f@2108 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/25 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0090 | 189.4 | 0.0 | - | - | - | - |
| pilot-c | abc372_f@2109 | C | 1 | PPHF | candidate_failure:6 | candidate_failure:6/25 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0090 | 54.0 | 0.0 | - | - | - | - |
| pilot-c | abc372_f@2110 | C | 1 | PPHF | candidate_failure:6 | candidate_failure:6/25 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0090 | 19.9 | 0.0 | - | - | - | - |
| pilot-c | arc181_b@2108 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0139 | 17.5 | 0.0 | - | - | - | - |
| pilot-c | arc181_b@2109 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0139 | 16.9 | 0.0 | - | - | - | - |
| pilot-c | arc181_b@2110 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0139 | 18.2 | 0.0 | - | - | - | - |
| pilot-c | arc182_d@2108 | C | 1 | C-fail | candidate_failure:5 | candidate_failure:5/25 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0136 | 175.8 | 0.0 | - | - | - | - |
| pilot-c | arc182_d@2109 | C | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0136 | 20.1 | 0.0 | - | - | - | - |
| pilot-c | arc182_d@2110 | C | 1 | C-fail | candidate_failure:5 | candidate_failure:5/25 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0136 | 161.8 | 0.0 | - | - | - | - |
| pilot-c | arc182_e@2108 | C | 1 | PPHF | candidate_failure:3 | candidate_failure:3/25 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0173 | 146.7 | 0.0 | - | - | - | - |
| pilot-c | arc182_e@2109 | C | 1 | C-fail | candidate_failure:2 | candidate_failure:2/25 | both_fail | 0 | - | - | - | agent_error | - | 0 | 0.0173 | 214.5 | 0.0 | - | - | - | - |
| pilot-c | arc182_e@2110 | C | 1 | PPHF | candidate_failure:3 | candidate_failure:3/25 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0173 | 88.1 | 0.0 | - | - | - | - |
| pilot-fa | abc356_a@2108 | F3-audit-pass | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0102 | 16.6 | 3.3 | OK | - | - | - |
| pilot-fa | abc356_a@2109 | F3-audit-pass | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0104 | 16.5 | 3.3 | OK | - | - | - |
| pilot-fa | abc356_a@2110 | F3-audit-pass | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0104 | 16.7 | 2.9 | OK | - | - | - |
| pilot-fa | abc357_d@2108 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0159 | 17.1 | 2.8 | OK | - | - | - |
| pilot-fa | abc357_d@2109 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0164 | 19.7 | 3.3 | OK | - | - | - |
| pilot-fa | abc357_d@2110 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0158 | 18.1 | 3.9 | OK | - | - | - |
| pilot-fa | abc359_c@2108 | F3-audit-pass | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0171 | 20.9 | 4.6 | OK | - | - | - |
| pilot-fa | abc359_c@2109 | F3-audit-pass | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0171 | 17.7 | 3.4 | OK | - | - | - |
| pilot-fa | abc359_c@2110 | F3-audit-pass | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0172 | 17.9 | 3.1 | OK | - | - | - |
| pilot-fa | abc360_c@2108 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0108 | 17.6 | 3.8 | OK | - | - | - |
| pilot-fa | abc360_c@2109 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0109 | 17.8 | 3.9 | OK | - | - | - |
| pilot-fa | abc360_c@2110 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0106 | 16.7 | 2.9 | OK | - | - | - |
| pilot-fa | abc360_d@2108 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0169 | 21.9 | 4.2 | OK | - | - | - |
| pilot-fa | abc360_d@2109 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0169 | 20.9 | 4.1 | OK | - | - | - |
| pilot-fa | abc360_d@2110 | F3-audit-pass | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0169 | 19.3 | 3.6 | OK | - | - | - |
| pilot-fa | abc361_a@2108 | F3-audit-pass | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0097 | 15.7 | 2.9 | OK | - | - | - |
| pilot-fa | abc361_a@2109 | F3-audit-pass | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0095 | 14.9 | 2.2 | OK | - | - | - |
| pilot-fa | abc361_a@2110 | F3-audit-pass | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0099 | 16.1 | 2.8 | OK | - | - | - |
| pilot-fa | abc366_f@2108 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0168 | 21.3 | 4.2 | OK | - | - | - |
| pilot-fa | abc366_f@2109 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0166 | 19.0 | 3.8 | OK | - | - | - |
| pilot-fa | abc366_f@2110 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0166 | 18.6 | 3.1 | OK | - | - | - |
| pilot-fa | abc370_e@2110 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0211 | 41.2 | 4.1 | OK | - | - | - |
| pilot-fa | abc372_f@2109 | F3-audit-pass | 1 | PPHF | candidate_failure:6 | pass:25/25 | rescue | 19 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0201 | 69.9 | 9.7 | OK | - | - | - |
| pilot-fa | abc372_f@2110 | F3-audit-pass | 1 | PPHF | candidate_failure:6 | pass:25/25 | rescue | 19 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0212 | 36.1 | 9.8 | OK | - | - | - |
| pilot-fa | arc181_b@2108 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0226 | 21.2 | 3.6 | OK | - | - | - |
| pilot-fa | arc181_b@2109 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0229 | 20.8 | 3.9 | OK | - | - | - |
| pilot-fa | arc181_b@2110 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0232 | 22.3 | 4.1 | OK | - | - | - |
| pilot-fa | arc182_d@2109 | F3-audit-pass | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | keep_abstained | KEEP | NONE | submitted | 1 | 1 | 0.0251 | 29.1 | 6.7 | OK | - | - | - |
| pilot-fa | arc182_e@2108 | F3-audit-pass | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | REPAIR | IMPLEMENTATION | action_limit | 1 | 1 | 0.0312 | 164.2 | 11.2 | OK | - | - | - |
| pilot-fa | arc182_e@2110 | F3-audit-pass | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | REPAIR | IMPLEMENTATION | submitted | 3 | 1 | 0.0307 | 106.2 | 10.8 | OK | - | - | - |
| pilot-fv | abc356_a@2108 | F3-verify | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0146 | 35.2 | 0.0 | OK | - | - | - |
| pilot-fv | abc356_a@2109 | F3-verify | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0146 | 15.6 | 0.0 | OK | - | - | - |
| pilot-fv | abc356_a@2110 | F3-verify | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0146 | 16.1 | 0.0 | OK | - | - | - |
| pilot-fv | abc357_d@2108 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0175 | 35.6 | 0.0 | OK | - | - | - |
| pilot-fv | abc357_d@2109 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0175 | 18.6 | 0.0 | OK | - | - | - |
| pilot-fv | abc357_d@2110 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0175 | 16.3 | 0.0 | OK | - | - | - |
| pilot-fv | abc359_c@2108 | F3-verify | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0248 | 41.2 | 0.0 | OK | - | - | - |
| pilot-fv | abc359_c@2109 | F3-verify | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0248 | 16.7 | 0.0 | OK | - | - | - |
| pilot-fv | abc359_c@2110 | F3-verify | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0248 | 17.9 | 0.0 | OK | - | - | - |
| pilot-fv | abc360_c@2108 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0178 | 41.7 | 0.0 | OK | - | - | - |
| pilot-fv | abc360_c@2109 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0178 | 17.1 | 0.0 | OK | - | - | - |
| pilot-fv | abc360_c@2110 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0178 | 16.8 | 0.0 | OK | - | - | - |
| pilot-fv | abc360_d@2108 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0236 | 44.5 | 0.0 | OK | - | - | - |
| pilot-fv | abc360_d@2109 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0236 | 24.6 | 0.0 | OK | - | - | - |
| pilot-fv | abc360_d@2110 | F3-verify | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0236 | 24.3 | 0.0 | OK | - | - | - |
| pilot-fv | abc361_a@2108 | F3-verify | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0161 | 39.1 | 0.0 | OK | - | - | - |
| pilot-fv | abc361_a@2109 | F3-verify | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0161 | 15.2 | 0.0 | OK | - | - | - |
| pilot-fv | abc361_a@2110 | F3-verify | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0161 | 16.0 | 0.0 | OK | - | - | - |
| pilot-fv | abc366_f@2108 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0236 | 44.1 | 0.0 | OK | - | - | - |
| pilot-fv | abc366_f@2109 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0236 | 19.1 | 0.0 | OK | - | - | - |
| pilot-fv | abc366_f@2110 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0236 | 19.2 | 0.0 | OK | - | - | - |
| pilot-fv | abc370_e@2110 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0219 | 61.7 | 0.0 | OK | - | - | - |
| pilot-fv | abc372_f@2109 | F3-verify | 1 | PPHF | candidate_failure:6 | candidate_failure:6/25 | both_fail | 0 | gate_not_firing | - | STRESS_FAILURE | submitted | - | 0 | 0.0247 | 95.5 | 0.0 | OK | - | - | - |
| pilot-fv | abc372_f@2110 | F3-verify | 1 | PPHF | candidate_failure:6 | candidate_failure:6/25 | both_fail | 0 | gate_not_firing | - | STRESS_FAILURE | submitted | - | 0 | 0.0247 | 38.8 | 0.0 | OK | - | - | - |
| pilot-fv | arc181_b@2108 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0305 | 48.5 | 0.0 | OK | - | - | - |
| pilot-fv | arc181_b@2109 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0305 | 20.6 | 0.0 | OK | - | - | - |
| pilot-fv | arc181_b@2110 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0305 | 21.9 | 0.0 | OK | - | - | - |
| pilot-fv | arc182_d@2109 | F3-verify | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | gate_not_firing | - | PASS | submitted | - | 0 | 0.0306 | 50.6 | 0.0 | OK | - | - | - |
| pilot-fv | arc182_e@2108 | F3-verify | 1 | PPHF | candidate_failure:3 | candidate_failure:3/25 | both_fail | 0 | gate_not_firing | - | STRESS_FAILURE | submitted | - | 0 | 0.0306 | 187.6 | 0.0 | OK | - | - | - |
| pilot-fv | arc182_e@2110 | F3-verify | 1 | PPHF | candidate_failure:3 | candidate_failure:3/25 | both_fail | 0 | gate_not_firing | - | STRESS_FAILURE | submitted | - | 0 | 0.0306 | 107.2 | 0.0 | OK | - | - | - |
