# FG3 matched results: pilot-c, pilot-gr, pilot-b

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| pilot-c | 39 | 39 | 39 | 0 | 0 |
| pilot-gr | 11 | 11 | 11 | 0 | 0 |
| pilot-b | 39 | 39 | 39 | 0 | 0 |

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| pilot-b | B | 39 | 39 | 39 | 13/13 | 0/26 | +13 | 13/0 | 0/0/0 | 0 (8) | 0/0 | 118 (0) | 0 | 0.3611 | 0.0093 | 10.8 / 20.4 | 10.0 | 0.0 | 0.0 |
| pilot-c | C | 39 | 39 | 26 | 0/13 | 0/26 | +0 | 0/0 | 0/0/0 | 8 (8) | 0/0 | 0 (0) | 0 | 0.0000 | 0.0094 | 16.1 / 214.5 | 15.5 | 0.0 | 0.0 |
| pilot-gr | G3-replan | 11 | 11 | 9 | 9/11 | 0/0 | +9 | 9/1 | 11/11/11 | 2 (8) | 11/0 | 11 (0) | 0 | 0.1391 | 0.0245 | 33.9 / 105.9 | 27.9 | 7.0 | 0.0 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| pilot-b | B | C-fail | 9 | 9 | 9 | 9/9 | 0/0 | +9 |
| pilot-b | B | PPHF | 4 | 4 | 4 | 4/4 | 0/0 | +4 |
| pilot-b | B | C-pass | 26 | 26 | 26 | 0/0 | 0/26 | +0 |
| pilot-c | C | C-fail | 9 | 9 | 0 | 0/9 | 0/0 | +0 |
| pilot-c | C | PPHF | 4 | 4 | 0 | 0/4 | 0/0 | +0 |
| pilot-c | C | C-pass | 26 | 26 | 26 | 0/0 | 0/26 | +0 |
| pilot-gr | G3-replan | C-fail | 9 | 9 | 7 | 7/9 | 0/0 | +7 |
| pilot-gr | G3-replan | PPHF | 2 | 2 | 2 | 2/2 | 0/0 | +2 |

### Decisions, review status, defect classes, exits

* **pilot-gr|G3-replan**: status {'delivered': 11}; decisions {'RETAIN': 11}; defects {'IMPLEMENTATION': 11}; exits {'submitted': 9, 'repair_limit': 2}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000

## FG2 v1 reference on the same states (FG2 v1, one draw; draw 1 of FG3 rows only)

| batch|arm | G2-replan pass/n (resc, regr) | G2-refresh pass/n (resc, regr) | G2-sham pass/n (resc, regr) |
|---|---|---|---|
| pilot-gr|G3-replan | 0/0 (0, 0) | 0/0 (0, 0) | 0/0 (0, 0) |

## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 350 rows, std $3.2170, conservative $19.3023 (cap 550 req / $45.0); by kind {'f3-spec': 37, 'plan': 13, 'coder': 118, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 15, 'F3-review-blind-v1': 45, 'g2-replan': 11}; not joined to an analyzed run: {'f3-spec': 37, 'plan': 13, 'g3-replan': 36, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 15, 'F3-review-blind-v1': 45, 'g2-replan': 11} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pilot-b | abc356_a@2108 | B | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0051 | 10.5 | 0.0 | - | - | - | - |
| pilot-b | abc356_a@2109 | B | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0054 | 9.5 | 0.0 | - | - | - | - |
| pilot-b | abc356_a@2110 | B | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0054 | 9.2 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2108 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0059 | 10.7 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2109 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0059 | 9.8 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2110 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0061 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2108 | B | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0087 | 11.0 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2109 | B | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0083 | 10.1 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2110 | B | 1 | C-pass | pass:28 | pass:28/28 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0083 | 10.7 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2108 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0073 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2109 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0072 | 10.0 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2110 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0070 | 10.2 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2108 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0088 | 11.1 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2109 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0089 | 11.0 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2110 | B | 1 | C-pass | pass:20 | pass:20/20 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0087 | 12.7 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2108 | B | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0049 | 9.6 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2109 | B | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0049 | 8.9 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2110 | B | 1 | C-pass | pass:15 | pass:15/15 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0049 | 9.2 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2108 | B | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | - | - | - | submitted | - | 3 | 0.0055 | 10.0 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2109 | B | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | - | - | - | submitted | - | 3 | 0.0055 | 10.2 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2110 | B | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | - | - | - | submitted | - | 3 | 0.0058 | 10.7 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2108 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0102 | 12.7 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2109 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0103 | 12.7 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2110 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0098 | 13.7 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2108 | B | 1 | C-fail | candidate_failure:0 | pass:25/25 | rescue | 25 | - | - | - | submitted | - | 3 | 0.0079 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2109 | B | 1 | C-fail | candidate_failure:1 | pass:25/25 | rescue | 24 | - | - | - | submitted | - | 3 | 0.0081 | 10.6 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2110 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0081 | 10.8 | 0.0 | - | - | - | - |
| pilot-b | abc372_f@2108 | B | 1 | C-fail | candidate_failure:0 | pass:25/25 | rescue | 25 | - | - | - | submitted | - | 3 | 0.0140 | 17.8 | 0.0 | - | - | - | - |
| pilot-b | abc372_f@2109 | B | 1 | PPHF | candidate_failure:6 | pass:25/25 | rescue | 19 | - | - | - | submitted | - | 3 | 0.0150 | 20.3 | 0.0 | - | - | - | - |
| pilot-b | abc372_f@2110 | B | 1 | PPHF | candidate_failure:6 | pass:25/25 | rescue | 19 | - | - | - | submitted | - | 3 | 0.0140 | 19.8 | 0.0 | - | - | - | - |
| pilot-b | arc181_b@2108 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0129 | 17.1 | 0.0 | - | - | - | - |
| pilot-b | arc181_b@2109 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0119 | 14.9 | 0.0 | - | - | - | - |
| pilot-b | arc181_b@2110 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0133 | 16.3 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2108 | B | 1 | C-fail | candidate_failure:5 | pass:25/25 | rescue | 20 | - | - | - | submitted | - | 3 | 0.0129 | 14.1 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2109 | B | 1 | C-pass | pass:25 | pass:25/25 | both_pass | 0 | - | - | - | submitted | - | 3 | 0.0131 | 15.4 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2110 | B | 1 | C-fail | candidate_failure:5 | pass:25/25 | rescue | 20 | - | - | - | submitted | - | 3 | 0.0135 | 15.8 | 0.0 | - | - | - | - |
| pilot-b | arc182_e@2108 | B | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | - | - | - | submitted | - | 3 | 0.0161 | 20.4 | 0.0 | - | - | - | - |
| pilot-b | arc182_e@2109 | B | 1 | C-fail | candidate_failure:2 | pass:25/25 | rescue | 23 | - | - | - | submitted | - | 3 | 0.0131 | 16.3 | 0.0 | - | - | - | - |
| pilot-b | arc182_e@2110 | B | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | - | - | - | submitted | - | 4 | 0.0181 | 21.1 | 0.0 | - | - | - | - |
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
| pilot-gr | abc363_d@2108 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0184 | 25.9 | 6.3 | OK | - | - | - |
| pilot-gr | abc363_d@2109 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0179 | 26.4 | 7.0 | OK | - | - | - |
| pilot-gr | abc363_d@2110 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0184 | 25.8 | 6.0 | OK | - | - | - |
| pilot-gr | abc370_e@2108 | G3-replan | 1 | C-fail | candidate_failure:0 | candidate_failure:0/25 | both_fail | 0 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 7 | 1 | 0.0199 | 40.9 | 5.7 | OK | - | - | - |
| pilot-gr | abc370_e@2109 | G3-replan | 1 | C-fail | candidate_failure:1 | pass:25/25 | rescue | 24 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0212 | 33.8 | 5.2 | OK | - | - | - |
| pilot-gr | abc372_f@2108 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:25/25 | rescue | 25 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0213 | 71.4 | 7.0 | OK | - | - | - |
| pilot-gr | arc182_d@2108 | G3-replan | 1 | C-fail | candidate_failure:5 | candidate_failure:4/25 | both_fail | -1 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 7 | 1 | 0.0292 | 105.9 | 8.7 | OK | - | - | - |
| pilot-gr | arc182_d@2110 | G3-replan | 1 | C-fail | candidate_failure:5 | pass:25/25 | rescue | 20 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0264 | 77.9 | 7.1 | OK | - | - | - |
| pilot-gr | arc182_e@2108 | G3-replan | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0329 | 42.5 | 9.8 | OK | - | - | - |
| pilot-gr | arc182_e@2109 | G3-replan | 1 | C-fail | candidate_failure:2 | pass:25/25 | rescue | 23 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0309 | 30.4 | 6.8 | OK | - | - | - |
| pilot-gr | arc182_e@2110 | G3-replan | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0329 | 33.9 | 9.7 | OK | - | - | - |
