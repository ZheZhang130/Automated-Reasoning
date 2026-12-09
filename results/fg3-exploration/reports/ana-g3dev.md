# FG3 G3 dev screen (analyzer): g3d1r, g3d1c, g3d1x, cen3, det4

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| g3d1r | 26 | 26 | 26 | 0 | 0 |
| g3d1c | 42 | 42 | 42 | 0 | 0 |
| g3d1x | 2 | 1 | 0 | 1 | 1 |
| cen3 | 37 | 37 | 37 | 0 | 0 |
| det4 | 4 | 4 | 4 | 0 | 0 |
* `g3d1x` pending: `g3d1x-abc389_g-G3-replan-s2108-d3`
* `g3d1x` awaiting_eval: `g3d1x-abc389_g-G3-replan-s2108-d2`

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| cen3 | C | 37 | 37 | 10 | 0/27 | 0/10 | +0 | 0/0 | 0/0/0 | 12 (12) | 1/0 | 0 (0) | 0 | 0.0000 | 0.0162 | 95.2 / 254.6 | 95.2 | 0.0 | 0.0 |
| det4 | C | 4 | 4 | 2 | 0/2 | 0/2 | +0 | 0/0 | 0/0/0 | 1 (1) | 4/0 | 0 (0) | 0 | 0.0000 | 0.0100 | 84.1 / 218.0 | 84.1 | 0.0 | 0.0 |
| g3d1c | G3-codeonly | 21 | 21 | 18 | 10/13 | 0/8 | +10 | 11/2 | 21/21/21 | 2 (10) | 21/0 | 21 (0) | 0 | 0.2945 | 0.0265 | 52.3 / 206.5 | 42.8 | 10.5 | 0.0 |
| g3d1c | G3-refresh | 21 | 21 | 9 | 1/13 | 0/8 | +1 | 1/0 | 21/21/3 | 9 (10) | 21/0 | 21 (0) | 0 | 0.1914 | 0.0216 | 120.5 / 230.7 | 109.8 | 7.2 | 0.0 |
| g3d1r | G3-replan | 26 | 26 | 23 | 10/13 | 0/13 | +10 | 11/2 | 26/26/26 | 2 (10) | 26/0 | 26 (0) | 0 | 0.3761 | 0.0268 | 48.8 / 180.1 | 42.1 | 7.0 | 0.0 |
| g3d1x | G3-replan | 1 | 0 | 0 | 0/0 | 0/0 | +0 | 0/0 | 1/1/1 | 0 (0) | 1/0 | 1 (0) | 0 | 0.0187 | 0.0394 | 170.6 / 170.6 | 159.8 | 10.8 | 0.0 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| cen3 | C | C-fail | 18 | 18 | 0 | 0/18 | 0/0 | +0 |
| cen3 | C | PPHF | 9 | 9 | 0 | 0/9 | 0/0 | +0 |
| cen3 | C | self-recover | 2 | 2 | 2 | 0/0 | 0/2 | +0 |
| cen3 | C | C-pass | 8 | 8 | 8 | 0/0 | 0/8 | +0 |
| det4 | C | C-fail | 2 | 2 | 0 | 0/2 | 0/0 | +0 |
| det4 | C | self-recover | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| det4 | C | C-pass | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| g3d1c | G3-codeonly | C-fail | 13 | 13 | 10 | 10/13 | 0/0 | +10 |
| g3d1c | G3-codeonly | self-recover | 8 | 8 | 8 | 0/0 | 0/8 | +0 |
| g3d1c | G3-refresh | C-fail | 13 | 13 | 1 | 1/13 | 0/0 | +1 |
| g3d1c | G3-refresh | self-recover | 8 | 8 | 8 | 0/0 | 0/8 | +0 |
| g3d1r | G3-replan | C-fail | 13 | 13 | 10 | 10/13 | 0/0 | +10 |
| g3d1r | G3-replan | self-recover | 13 | 13 | 13 | 0/0 | 0/13 | +0 |
| g3d1x | G3-replan | C-fail | 1 | 0 | 0 | 0/0 | 0/0 | +0 |

### Decisions, review status, defect classes, exits

* **g3d1c|G3-codeonly**: status {'delivered': 21}; decisions {'RETAIN': 18, 'REVISE': 3}; defects {'IMPLEMENTATION': 18, 'SPEC_MISREAD': 3}; exits {'submitted': 18, 'repair_limit': 2, 'agent_error': 1}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000
* **g3d1c|G3-refresh**: status {'keep_abstained': 18, 'delivered': 3}; decisions {'KEEP': 18, 'REVISE': 3}; defects {'NO_DEFECT': 18, 'SPEC_MISREAD': 2, 'INCOMPLETE_GUIDANCE': 1}; exits {'action_limit': 7, 'submitted': 9, 'agent_error': 3, 'repair_limit': 2}; actions after trigger (median) 11.0000; repairs after trigger (median) 2.0000
* **g3d1r|G3-replan**: status {'delivered': 26}; decisions {'RETAIN': 23, 'REVISE': 3}; defects {'IMPLEMENTATION': 23, 'SPEC_MISREAD': 2, 'INCOMPLETE_GUIDANCE': 1}; exits {'submitted': 23, 'agent_error': 1, 'action_limit': 1, 'repair_limit': 1}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000
* **g3d1x|G3-replan**: status {'delivered': 1}; decisions {'RETAIN': 1}; defects {'IMPLEMENTATION': 1}; exits {'agent_error': 1}; actions after trigger (median) 12.0000; repairs after trigger (median) 1.0000

## FG2 v1 reference on the same states (FG2 v1, one draw; draw 1 of FG3 rows only)

| batch|arm | G2-replan pass/n (resc, regr) | G2-refresh pass/n (resc, regr) | G2-sham pass/n (resc, regr) |
|---|---|---|---|
| g3d1c|G3-codeonly | 18/21 (10, 0) | 14/21 (7, 1) | 7/21 (2, 3) |
| g3d1c|G3-refresh | 18/21 (10, 0) | 14/21 (7, 1) | 7/21 (2, 3) |
| g3d1r|G3-replan | 23/26 (10, 0) | 19/26 (7, 1) | 11/26 (2, 4) |
| g3d1x|G3-replan | 0/0 (0, 0) | 0/0 (0, 0) | 0/0 (0, 0) |

## Repeated draws (per draw and pooled)

* **G3-replan** draws [1, 2]: d1: pass 23/26, rescues 10/13, regr 0/13; d2: pass 0/0, rescues 0/0, regr 0/0; pooled: pass 23/26, rescues 10/13, regr 0/13
  * abc389_g@2108: C=candidate_failure passes 0/1 decisions ['RETAIN', 'RETAIN'] outcomes ['both_fail', 'unevaluated']

## Integrity flags

None.

Informational (not integrity failures): a non-delivered run whose local transcript differs from C only in wall-clock timestamps inside observations (e.g. `ls -la` dates of a re-created workspace), with identical submission, exit and hidden verdict:

* `g3d1c-arc196_a-G3-refresh-s2110`: env_timestamp_leak_at_request_12

## Ledger

`<STUDY>\api-ledger-fg3.json`: 225 rows, std $1.7322, conservative $10.3935 (cap 550 req / $45.0); by kind {'f3-spec': 24, 'plan': 13, 'coder': 118, 'g3-replan': 28, 'g3-codeonly': 21, 'g3-refresh': 21}; not joined to an analyzed run: {'f3-spec': 24, 'plan': 13, 'coder': 118, 'g3-replan': 1} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cen3 | abc376_c@2120 | C | 1 | C-pass | pass:27 | pass:27/27 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0082 | 18.4 | 0.0 | - | - | - | - |
| cen3 | abc376_c@2121 | C | 1 | C-fail | candidate_failure:12 | candidate_failure:12/27 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0082 | 174.7 | 0.0 | - | - | - | - |
| cen3 | abc379_c@2120 | C | 1 | C-fail | candidate_failure:34 | candidate_failure:34/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0083 | 103.8 | 0.0 | - | - | - | - |
| cen3 | abc379_c@2121 | C | 1 | C-fail | candidate_failure:33 | candidate_failure:33/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0083 | 84.8 | 0.0 | - | - | - | - |
| cen3 | abc380_f@2120 | C | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0113 | 181.3 | 0.0 | - | - | - | - |
| cen3 | abc380_f@2121 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | - | - | - | agent_error | - | 0 | 0.0113 | 169.4 | 0.0 | - | - | - | - |
| cen3 | abc380_g@2120 | C | 1 | C-fail | candidate_failure:14 | candidate_failure:14/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0106 | 240.5 | 0.0 | - | - | - | - |
| cen3 | abc380_g@2121 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0106 | 25.5 | 0.0 | - | - | - | - |
| cen3 | abc389_g@2120 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | - | - | - | agent_error | - | 0 | 0.0208 | 186.2 | 0.0 | - | - | - | - |
| cen3 | abc389_g@2121 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | - | - | - | repair_limit | - | 0 | 0.0208 | 94.0 | 0.0 | - | - | - | - |
| cen3 | abc391_d@2108 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0126 | 25.6 | 0.0 | OK | - | - | - |
| cen3 | abc391_d@2120 | C | 1 | PPHF | candidate_failure:30 | candidate_failure:30/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0126 | 184.1 | 0.0 | - | - | - | - |
| cen3 | abc391_d@2121 | C | 1 | PPHF | candidate_failure:34 | candidate_failure:34/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0126 | 21.4 | 0.0 | - | - | - | - |
| cen3 | abc391_g@2120 | C | 1 | C-fail | candidate_failure:8 | candidate_failure:8/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0082 | 177.1 | 0.0 | - | - | - | - |
| cen3 | abc391_g@2121 | C | 1 | C-fail | candidate_failure:3 | candidate_failure:3/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0082 | 218.2 | 0.0 | - | - | - | - |
| cen3 | abc394_e@2120 | C | 1 | C-fail | candidate_failure:14 | candidate_failure:14/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0132 | 203.8 | 0.0 | - | - | - | - |
| cen3 | abc394_e@2121 | C | 1 | C-fail | missing_submission:0 | missing_submission:0/0 | both_fail | - | - | - | - | agent_error | - | 0 | 0.0132 | 127.4 | 0.0 | - | - | - | - |
| cen3 | abc394_f@2120 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0104 | 56.8 | 0.0 | - | - | - | - |
| cen3 | abc394_f@2121 | C | 1 | PPHF | candidate_failure:38 | candidate_failure:38/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0104 | 95.2 | 0.0 | - | - | - | - |
| cen3 | abc397_b@2120 | C | 1 | PPHF | candidate_failure:8 | candidate_failure:8/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0058 | 13.1 | 0.0 | - | - | - | - |
| cen3 | abc397_b@2121 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0058 | 13.4 | 0.0 | - | - | - | - |
| cen3 | abc398_g@2120 | C | 1 | PPHF | candidate_failure:31 | candidate_failure:31/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0342 | 61.7 | 0.0 | - | - | - | - |
| cen3 | abc398_g@2121 | C | 1 | PPHF | candidate_failure:36 | candidate_failure:36/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0342 | 25.7 | 0.0 | - | - | - | - |
| cen3 | abc399_b@2120 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0059 | 12.0 | 0.0 | - | - | - | - |
| cen3 | abc399_b@2121 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0059 | 14.2 | 0.0 | - | - | - | - |
| cen3 | abc399_e@2120 | C | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0134 | 34.4 | 0.0 | - | - | - | - |
| cen3 | abc399_e@2121 | C | 1 | PPHF | candidate_failure:39 | candidate_failure:39/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0134 | 45.8 | 0.0 | - | - | - | - |
| cen3 | arc190_d@2120 | C | 1 | C-fail | candidate_failure:3 | candidate_failure:3/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0174 | 237.0 | 0.0 | - | - | - | - |
| cen3 | arc190_d@2121 | C | 1 | C-fail | candidate_failure:3 | candidate_failure:3/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0174 | 254.6 | 0.0 | - | - | - | - |
| cen3 | arc191_d@2120 | C | 1 | PPHF | candidate_failure:39 | candidate_failure:39/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0647 | 88.5 | 0.0 | - | - | - | - |
| cen3 | arc191_d@2121 | C | 1 | PPHF | candidate_failure:39 | candidate_failure:39/40 | both_fail | 0 | - | - | - | submitted | - | 0 | 0.0647 | 83.2 | 0.0 | - | - | - | - |
| cen3 | arc192_e@2120 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0197 | 232.0 | 0.0 | - | - | - | - |
| cen3 | arc192_e@2121 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0197 | 206.1 | 0.0 | - | - | - | - |
| cen3 | arc194_c@2120 | C | 1 | C-fail | missing_submission:0 | missing_submission:0/0 | both_fail | - | - | - | - | agent_error | - | 0 | 0.0180 | 127.6 | 0.0 | - | - | - | - |
| cen3 | arc194_c@2121 | C | 1 | C-fail | candidate_failure:1 | candidate_failure:1/40 | both_fail | 0 | - | - | - | agent_error | - | 0 | 0.0180 | 315.7 | 0.0 | - | - | - | - |
| cen3 | arc196_a@2120 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0097 | 23.1 | 0.0 | - | - | - | - |
| cen3 | arc196_a@2121 | C | 1 | C-fail | candidate_failure:2 | candidate_failure:2/40 | both_fail | 0 | - | - | - | agent_error | - | 0 | 0.0097 | 229.5 | 0.0 | - | - | - | - |
| det4 | abc380_g@2110 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | - | - | - | agent_error | - | 0 | 0.0106 | 218.0 | 0.0 | OK | pass | candidate_failure | candidate_failure |
| det4 | abc383_d@2109 | C | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0108 | 94.1 | 0.0 | OK | pass | pass | candidate_failure |
| det4 | abc391_d@2108 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0126 | 27.0 | 0.0 | OK | - | - | - |
| det4 | abc399_b@2108 | C | 1 | C-fail | candidate_failure:5 | candidate_failure:5/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0059 | 74.1 | 0.0 | OK | pass | pass | candidate_failure |
| g3d1c | abc376_c@2110 | G3-codeonly | 1 | C-fail | candidate_failure:22 | pass:27/27 | rescue | 5 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0189 | 66.1 | 8.5 | OK | pass | pass | candidate_failure |
| g3d1c | abc379_c@2108 | G3-codeonly | 1 | C-fail | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0183 | 66.3 | 7.2 | OK | pass | pass | pass |
| g3d1c | abc379_c@2109 | G3-codeonly | 1 | C-fail | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0201 | 31.9 | 10.4 | OK | pass | candidate_failure | pass |
| g3d1c | abc379_c@2110 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 3 | 1 | 0.0211 | 37.4 | 9.1 | OK | pass | pass | pass |
| g3d1c | abc380_f@2108 | G3-codeonly | 1 | C-fail | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0281 | 56.1 | 12.9 | OK | pass | candidate_failure | candidate_failure |
| g3d1c | abc380_g@2109 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0289 | 63.5 | 11.4 | OK | pass | pass | candidate_failure |
| g3d1c | abc380_g@2110 | G3-codeonly | 1 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0253 | 44.0 | 10.2 | OK | pass | candidate_failure | candidate_failure |
| g3d1c | abc383_d@2108 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 11 | 1 | 0.0244 | 78.2 | 13.9 | OK | pass | pass | pass |
| g3d1c | abc383_d@2109 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 3 | 1 | 0.0266 | 46.6 | 14.6 | OK | pass | pass | candidate_failure |
| g3d1c | abc389_g@2108 | G3-codeonly | 1 | C-fail | candidate_failure:0 | candidate_failure:9/40 | both_fail | 9 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 11 | 1 | 0.0398 | 195.1 | 16.6 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1c | abc393_f@2109 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0185 | 28.8 | 7.7 | OK | pass | pass | candidate_failure |
| g3d1c | abc394_e@2109 | G3-codeonly | 1 | C-fail | candidate_failure:14 | candidate_failure:9/40 | both_fail | -5 | delivered | RETAIN | IMPLEMENTATION | agent_error | 14 | 1 | 0.0276 | 233.0 | 11.5 | OK | candidate_failure | pass | candidate_failure |
| g3d1c | abc397_b@2108 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0142 | 23.4 | 6.0 | OK | pass | candidate_failure | pass |
| g3d1c | abc398_g@2108 | G3-codeonly | 1 | C-fail | candidate_failure:31 | pass:40/40 | rescue | 9 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0504 | 83.5 | 13.3 | OK | pass | candidate_failure | candidate_failure |
| g3d1c | abc399_b@2108 | G3-codeonly | 1 | C-fail | candidate_failure:5 | pass:40/40 | rescue | 35 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0143 | 23.3 | 5.6 | OK | pass | pass | candidate_failure |
| g3d1c | abc399_b@2109 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0147 | 24.1 | 6.7 | OK | pass | pass | pass |
| g3d1c | arc186_a@2110 | G3-codeonly | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 5 | 1 | 0.0320 | 61.4 | 10.5 | OK | pass | pass | pass |
| g3d1c | arc190_d@2108 | G3-codeonly | 1 | C-fail | candidate_failure:3 | pass:40/40 | rescue | 37 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0322 | 52.3 | 10.8 | OK | pass | pass | candidate_failure |
| g3d1c | arc192_e@2108 | G3-codeonly | 1 | C-fail | candidate_failure:3 | pass:40/40 | rescue | 37 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0360 | 47.5 | 12.2 | OK | pass | pass | candidate_failure |
| g3d1c | arc194_c@2108 | G3-codeonly | 1 | C-fail | candidate_failure:24 | candidate_failure:10/40 | both_fail | -14 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 9 | 1 | 0.0397 | 206.5 | 14.3 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1c | arc196_a@2110 | G3-codeonly | 1 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0247 | 51.8 | 8.9 | OK | pass | pass | candidate_failure |
| g3d1c | abc376_c@2110 | G3-refresh | 1 | C-fail | candidate_failure:22 | candidate_failure:22/27 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0155 | 211.9 | 4.3 | OK | pass | pass | candidate_failure |
| g3d1c | abc379_c@2108 | G3-refresh | 1 | C-fail | candidate_failure:34 | candidate_failure:34/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0156 | 100.0 | 4.9 | OK | pass | pass | pass |
| g3d1c | abc379_c@2109 | G3-refresh | 1 | C-fail | candidate_failure:34 | candidate_failure:34/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0155 | 78.4 | 5.2 | OK | pass | candidate_failure | pass |
| g3d1c | abc379_c@2110 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 15 | 1 | 0.0161 | 158.6 | 5.4 | OK | pass | pass | pass |
| g3d1c | abc380_f@2108 | G3-refresh | 1 | C-fail | candidate_failure:30 | candidate_failure:30/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0198 | 197.2 | 5.9 | OK | pass | candidate_failure | candidate_failure |
| g3d1c | abc380_g@2109 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 5 | 1 | 0.0199 | 120.5 | 10.8 | OK | pass | pass | candidate_failure |
| g3d1c | abc380_g@2110 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | agent_error | 13 | 1 | 0.0206 | 220.8 | 10.4 | OK | pass | candidate_failure | candidate_failure |
| g3d1c | abc383_d@2108 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 11 | 1 | 0.0225 | 91.2 | 14.8 | OK | pass | pass | pass |
| g3d1c | abc383_d@2109 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 11 | 1 | 0.0220 | 74.9 | 13.1 | OK | pass | pass | candidate_failure |
| g3d1c | abc389_g@2108 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | agent_error | 10 | 1 | 0.0332 | 200.2 | 13.1 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1c | abc393_f@2109 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 11 | 1 | 0.0150 | 58.1 | 4.2 | OK | pass | pass | candidate_failure |
| g3d1c | abc394_e@2109 | G3-refresh | 1 | C-fail | candidate_failure:14 | candidate_failure:14/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 17 | 1 | 0.0216 | 195.4 | 5.1 | OK | candidate_failure | pass | candidate_failure |
| g3d1c | abc397_b@2108 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 9 | 1 | 0.0118 | 35.1 | 3.2 | OK | pass | candidate_failure | pass |
| g3d1c | abc398_g@2108 | G3-refresh | 1 | C-fail | candidate_failure:31 | candidate_failure:31/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0456 | 230.7 | 11.3 | OK | pass | candidate_failure | candidate_failure |
| g3d1c | abc399_b@2108 | G3-refresh | 1 | C-fail | candidate_failure:5 | candidate_failure:5/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | action_limit | 18 | 1 | 0.0124 | 61.0 | 4.3 | OK | pass | pass | candidate_failure |
| g3d1c | abc399_b@2109 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 11 | 1 | 0.0127 | 39.7 | 4.3 | OK | pass | pass | pass |
| g3d1c | arc186_a@2110 | G3-refresh | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | keep_abstained | KEEP | NO_DEFECT | submitted | 3 | 1 | 0.0245 | 55.9 | 7.2 | OK | pass | pass | pass |
| g3d1c | arc190_d@2108 | G3-refresh | 1 | C-fail | candidate_failure:3 | candidate_failure:3/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | repair_limit | 9 | 1 | 0.0280 | 147.7 | 8.7 | OK | pass | pass | candidate_failure |
| g3d1c | arc192_e@2108 | G3-refresh | 1 | C-fail | candidate_failure:3 | pass:40/40 | rescue | 37 | delivered | REVISE | INCOMPLETE_GUIDANCE | submitted | 3 | 1 | 0.0334 | 48.3 | 13.5 | OK | pass | pass | candidate_failure |
| g3d1c | arc194_c@2108 | G3-refresh | 1 | C-fail | candidate_failure:24 | candidate_failure:24/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | agent_error | 4 | 1 | 0.0285 | 262.1 | 11.2 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1c | arc196_a@2110 | G3-refresh | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | keep_abstained | KEEP | NO_DEFECT | repair_limit | 15 | 1 | 0.0187 | 136.8 | 9.3 | OK | pass | pass | candidate_failure |
| g3d1r | abc376_c@2108 | G3-replan | 1 | self-recover | pass:27 | pass:27/27 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0214 | 33.2 | 5.7 | OK | pass | pass | pass |
| g3d1r | abc376_c@2110 | G3-replan | 1 | C-fail | candidate_failure:22 | pass:27/27 | rescue | 5 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0191 | 63.0 | 5.4 | OK | pass | pass | candidate_failure |
| g3d1r | abc379_c@2108 | G3-replan | 1 | C-fail | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0192 | 64.9 | 6.1 | OK | pass | pass | pass |
| g3d1r | abc379_c@2109 | G3-replan | 1 | C-fail | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0194 | 26.5 | 4.9 | OK | pass | candidate_failure | pass |
| g3d1r | abc379_c@2110 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 9 | 1 | 0.0209 | 47.5 | 5.1 | OK | pass | pass | pass |
| g3d1r | abc380_f@2108 | G3-replan | 1 | C-fail | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0283 | 50.7 | 7.3 | OK | pass | candidate_failure | candidate_failure |
| g3d1r | abc380_g@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0301 | 58.9 | 7.6 | OK | pass | pass | candidate_failure |
| g3d1r | abc380_g@2110 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0263 | 41.5 | 7.3 | OK | pass | candidate_failure | candidate_failure |
| g3d1r | abc382_f@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0268 | 51.7 | 5.5 | OK | pass | pass | pass |
| g3d1r | abc382_f@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0264 | 45.4 | 5.6 | OK | pass | pass | pass |
| g3d1r | abc383_d@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 7 | 1 | 0.0250 | 55.4 | 9.2 | OK | pass | pass | pass |
| g3d1r | abc383_d@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | INCOMPLETE_GUIDANCE | submitted | 12 | 1 | 0.0258 | 79.1 | 7.9 | OK | pass | pass | candidate_failure |
| g3d1r | abc383_d@2110 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 3 | 1 | 0.0250 | 35.5 | 8.8 | OK | pass | pass | candidate_failure |
| g3d1r | abc389_g@2108 | G3-replan | 1 | C-fail | candidate_failure:0 | candidate_failure:9/40 | both_fail | 9 | delivered | RETAIN | IMPLEMENTATION | agent_error | 12 | 1 | 0.0397 | 180.1 | 11.8 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1r | abc393_f@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0191 | 26.6 | 5.4 | OK | pass | pass | candidate_failure |
| g3d1r | abc394_e@2109 | G3-replan | 1 | C-fail | candidate_failure:14 | candidate_failure:0/40 | both_fail | -14 | delivered | RETAIN | IMPLEMENTATION | action_limit | 17 | 1 | 0.0280 | 179.6 | 8.3 | OK | candidate_failure | pass | candidate_failure |
| g3d1r | abc397_b@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0145 | 21.9 | 4.5 | OK | pass | candidate_failure | pass |
| g3d1r | abc398_g@2108 | G3-replan | 1 | C-fail | candidate_failure:31 | pass:40/40 | rescue | 9 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0500 | 78.2 | 8.2 | OK | pass | candidate_failure | candidate_failure |
| g3d1r | abc399_b@2108 | G3-replan | 1 | C-fail | candidate_failure:5 | pass:40/40 | rescue | 35 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0154 | 23.5 | 6.0 | OK | pass | pass | candidate_failure |
| g3d1r | abc399_b@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0154 | 22.2 | 4.8 | OK | pass | pass | pass |
| g3d1r | arc186_a@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0327 | 48.3 | 6.4 | OK | pass | pass | pass |
| g3d1r | arc186_a@2110 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0324 | 45.8 | 6.8 | OK | pass | pass | pass |
| g3d1r | arc190_d@2108 | G3-replan | 1 | C-fail | candidate_failure:3 | pass:40/40 | rescue | 37 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0329 | 49.3 | 7.7 | OK | pass | pass | candidate_failure |
| g3d1r | arc192_e@2108 | G3-replan | 1 | C-fail | candidate_failure:3 | pass:40/40 | rescue | 37 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0364 | 43.3 | 8.4 | OK | pass | pass | candidate_failure |
| g3d1r | arc194_c@2108 | G3-replan | 1 | C-fail | candidate_failure:24 | candidate_failure:6/40 | both_fail | -18 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 11 | 1 | 0.0405 | 206.8 | 10.9 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1r | arc196_a@2110 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0268 | 52.0 | 7.4 | OK | pass | pass | candidate_failure |
| g3d1x | abc389_g@2108 | G3-replan | 2 | C-fail | candidate_failure:0 | uneval | unevaluated | - | delivered | RETAIN | IMPLEMENTATION | agent_error | 12 | 1 | 0.0394 | 170.6 | 10.8 | OK | candidate_failure | candidate_failure | candidate_failure |
