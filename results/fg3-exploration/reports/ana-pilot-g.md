# FG3 matched results: pilot-gr, pilot-gc, pilot-gv1

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| pilot-gr | 11 | 11 | 11 | 0 | 0 |
| pilot-gc | 22 | 22 | 22 | 0 | 0 |
| pilot-gv1 | 11 | 11 | 11 | 0 | 0 |

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| pilot-gc | G3-codeonly | 11 | 11 | 10 | 10/11 | 0/0 | +10 | 10/0 | 11/11/11 | 1 (8) | 11/0 | 11 (0) | 0 | 0.1375 | 0.0243 | 43.8 / 127.4 | 28.0 | 11.8 | 0.0 |
| pilot-gc | G3-refresh | 11 | 11 | 0 | 0/11 | 0/0 | +0 | 0/0 | 11/11/0 | 8 (8) | 10/1 | 11 (0) | 0 | 0.0927 | 0.0203 | 157.4 / 241.1 | 148.8 | 7.5 | 0.0 |
| pilot-gr | G3-replan | 11 | 11 | 9 | 9/11 | 0/0 | +9 | 9/1 | 11/11/11 | 2 (8) | 11/0 | 11 (0) | 0 | 0.1391 | 0.0245 | 33.9 / 105.9 | 27.9 | 7.0 | 0.0 |
| pilot-gv1 | G2-replan | 11 | 11 | 8 | 8/11 | 0/0 | +8 | 9/1 | 11/11/11 | 2 (8) | 11/0 | 11 (0) | 0 | 0.1287 | 0.0235 | 35.4 / 116.9 | 27.8 | 7.4 | 0.0 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| pilot-gc | G3-codeonly | C-fail | 9 | 9 | 8 | 8/9 | 0/0 | +8 |
| pilot-gc | G3-codeonly | PPHF | 2 | 2 | 2 | 2/2 | 0/0 | +2 |
| pilot-gc | G3-refresh | C-fail | 9 | 9 | 0 | 0/9 | 0/0 | +0 |
| pilot-gc | G3-refresh | PPHF | 2 | 2 | 0 | 0/2 | 0/0 | +0 |
| pilot-gr | G3-replan | C-fail | 9 | 9 | 7 | 7/9 | 0/0 | +7 |
| pilot-gr | G3-replan | PPHF | 2 | 2 | 2 | 2/2 | 0/0 | +2 |
| pilot-gv1 | G2-replan | C-fail | 9 | 9 | 7 | 7/9 | 0/0 | +7 |
| pilot-gv1 | G2-replan | PPHF | 2 | 2 | 1 | 1/2 | 0/0 | +1 |

### Decisions, review status, defect classes, exits

* **pilot-gc|G3-codeonly**: status {'delivered': 11}; decisions {'RETAIN': 11}; defects {'IMPLEMENTATION': 11}; exits {'submitted': 10, 'action_limit': 1}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000
* **pilot-gc|G3-refresh**: status {'keep_abstained': 11}; decisions {'KEEP': 11}; defects {'NO_DEFECT': 11}; exits {'action_limit': 8, 'submitted': 2, 'infra_error': 1}; actions after trigger (median) -; repairs after trigger (median) -
* **pilot-gr|G3-replan**: status {'delivered': 11}; decisions {'RETAIN': 11}; defects {'IMPLEMENTATION': 11}; exits {'submitted': 9, 'repair_limit': 2}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000
* **pilot-gv1|G2-replan**: status {'delivered': 11}; decisions {'RETAIN': 11}; defects {'IMPLEMENTATION': 11}; exits {'submitted': 9, 'repair_limit': 2}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000

## FG2 v1 reference on the same states (FG2 v1, one draw; draw 1 of FG3 rows only)

| batch|arm | G2-replan pass/n (resc, regr) | G2-refresh pass/n (resc, regr) | G2-sham pass/n (resc, regr) |
|---|---|---|---|
| pilot-gc|G3-codeonly | 0/0 (0, 0) | 0/0 (0, 0) | 0/0 (0, 0) |
| pilot-gc|G3-refresh | 0/0 (0, 0) | 0/0 (0, 0) | 0/0 (0, 0) |
| pilot-gr|G3-replan | 0/0 (0, 0) | 0/0 (0, 0) | 0/0 (0, 0) |

## Integrity flags

* `pilot-gc-arc182_e-G3-refresh-s2109`: nondelivered_differs_from_C:replies,exit

## Ledger

`<STUDY>\api-ledger-fg3.json`: 350 rows, std $3.2170, conservative $19.3023 (cap 550 req / $45.0); by kind {'f3-spec': 37, 'plan': 13, 'coder': 118, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 15, 'F3-review-blind-v1': 45, 'g2-replan': 11}; not joined to an analyzed run: {'f3-spec': 37, 'plan': 13, 'coder': 118, 'g3-replan': 36, 'g3-codeonly': 21, 'g3-refresh': 21, 'F3-review-v1': 15, 'F3-review-blind-v1': 45} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pilot-gc | abc363_d@2108 | G3-codeonly | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0174 | 27.4 | 7.9 | OK | - | - | - |
| pilot-gc | abc363_d@2109 | G3-codeonly | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0174 | 30.0 | 10.6 | OK | - | - | - |
| pilot-gc | abc363_d@2110 | G3-codeonly | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0172 | 27.6 | 7.7 | OK | - | - | - |
| pilot-gc | abc370_e@2108 | G3-codeonly | 1 | C-fail | candidate_failure:0 | candidate_failure:0/25 | both_fail | 0 | delivered | RETAIN | IMPLEMENTATION | action_limit | 18 | 1 | 0.0188 | 127.4 | 8.0 | OK | - | - | - |
| pilot-gc | abc370_e@2109 | G3-codeonly | 1 | C-fail | candidate_failure:1 | pass:25/25 | rescue | 24 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0203 | 35.6 | 7.0 | OK | - | - | - |
| pilot-gc | abc372_f@2108 | G3-codeonly | 1 | C-fail | candidate_failure:0 | pass:25/25 | rescue | 25 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0223 | 79.3 | 15.4 | OK | - | - | - |
| pilot-gc | arc182_d@2108 | G3-codeonly | 1 | C-fail | candidate_failure:5 | pass:25/25 | rescue | 20 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0318 | 89.9 | 22.7 | OK | - | - | - |
| pilot-gc | arc182_d@2110 | G3-codeonly | 1 | C-fail | candidate_failure:5 | pass:25/25 | rescue | 20 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0274 | 84.6 | 13.7 | OK | - | - | - |
| pilot-gc | arc182_e@2108 | G3-codeonly | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0313 | 46.0 | 13.3 | OK | - | - | - |
| pilot-gc | arc182_e@2109 | G3-codeonly | 1 | C-fail | candidate_failure:2 | pass:25/25 | rescue | 23 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0326 | 43.8 | 20.3 | OK | - | - | - |
| pilot-gc | arc182_e@2110 | G3-codeonly | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0310 | 36.4 | 11.8 | OK | - | - | - |
| pilot-gc | abc363_d@2108 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/17 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0147 | 94.6 | 5.2 | OK | - | - | - |
| pilot-gc | abc363_d@2109 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/17 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0147 | 153.4 | 5.3 | OK | - | - | - |
| pilot-gc | abc363_d@2110 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/17 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0144 | 98.9 | 5.1 | OK | - | - | - |
| pilot-gc | abc370_e@2108 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0159 | 116.0 | 6.0 | OK | - | - | - |
| pilot-gc | abc370_e@2109 | G3-refresh | 1 | C-fail | candidate_failure:1 | candidate_failure:1/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0180 | 241.1 | 13.0 | OK | - | - | - |
| pilot-gc | abc372_f@2108 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0174 | 201.2 | 8.9 | OK | - | - | - |
| pilot-gc | arc182_d@2108 | G3-refresh | 1 | C-fail | candidate_failure:5 | candidate_failure:5/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0236 | 188.2 | 9.1 | OK | - | - | - |
| pilot-gc | arc182_d@2110 | G3-refresh | 1 | C-fail | candidate_failure:5 | candidate_failure:5/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 17 | 1 | 0.0232 | 177.0 | 7.5 | OK | - | - | - |
| pilot-gc | arc182_e@2108 | G3-refresh | 1 | PPHF | candidate_failure:3 | candidate_failure:3/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 18 | 1 | 0.0270 | 157.4 | 8.0 | OK | - | - | - |
| pilot-gc | arc182_e@2109 | G3-refresh | 1 | C-fail | candidate_failure:2 | candidate_failure:2/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | infra_error | 15 | 1 | 0.0265 | 239.2 | 6.8 | FAIL | - | - | - |
| pilot-gc | arc182_e@2110 | G3-refresh | 1 | PPHF | candidate_failure:3 | candidate_failure:3/25 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 7 | 1 | 0.0273 | 99.0 | 8.7 | OK | - | - | - |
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
| pilot-gv1 | abc363_d@2108 | G2-replan | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0173 | 25.8 | 6.0 | OK | - | - | - |
| pilot-gv1 | abc363_d@2109 | G2-replan | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0174 | 25.5 | 6.0 | OK | - | - | - |
| pilot-gv1 | abc363_d@2110 | G2-replan | 1 | C-fail | candidate_failure:0 | pass:17/17 | rescue | 17 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0175 | 25.9 | 6.0 | OK | - | - | - |
| pilot-gv1 | abc370_e@2108 | G2-replan | 1 | C-fail | candidate_failure:0 | candidate_failure:0/25 | both_fail | 0 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 7 | 1 | 0.0191 | 52.8 | 5.7 | OK | - | - | - |
| pilot-gv1 | abc370_e@2109 | G2-replan | 1 | C-fail | candidate_failure:1 | pass:25/25 | rescue | 24 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0206 | 34.2 | 5.8 | OK | - | - | - |
| pilot-gv1 | abc372_f@2108 | G2-replan | 1 | C-fail | candidate_failure:0 | candidate_failure:5/25 | both_fail | 5 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0224 | 75.8 | 10.8 | OK | - | - | - |
| pilot-gv1 | arc182_d@2108 | G2-replan | 1 | C-fail | candidate_failure:5 | pass:25/25 | rescue | 20 | delivered | RETAIN | IMPLEMENTATION | submitted | 12 | 1 | 0.0273 | 116.9 | 8.3 | OK | - | - | - |
| pilot-gv1 | arc182_d@2110 | G2-replan | 1 | C-fail | candidate_failure:5 | pass:25/25 | rescue | 20 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0256 | 78.4 | 7.4 | OK | - | - | - |
| pilot-gv1 | arc182_e@2108 | G2-replan | 1 | PPHF | candidate_failure:3 | candidate_failure:2/25 | both_fail | -1 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 9 | 1 | 0.0305 | 98.9 | 8.6 | OK | - | - | - |
| pilot-gv1 | arc182_e@2109 | G2-replan | 1 | C-fail | candidate_failure:2 | pass:25/25 | rescue | 23 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0297 | 30.9 | 7.6 | OK | - | - | - |
| pilot-gv1 | arc182_e@2110 | G2-replan | 1 | PPHF | candidate_failure:3 | pass:25/25 | rescue | 22 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0314 | 35.4 | 10.7 | OK | - | - | - |
