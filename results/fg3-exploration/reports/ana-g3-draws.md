# FG3 matched results: g3d1r, g3d1x

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| g3d1r | 26 | 26 | 26 | 0 | 0 |
| g3d1x | 10 | 10 | 10 | 0 | 0 |
* `g3d1x` incomplete_dirs: `g3d1x-abc389_g-G3-replan-s2108-d3.incomplete-1796825430`

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| g3d1r | G3-replan | 26 | 26 | 23 | 10/13 | 0/13 | +10 | 11/2 | 26/26/26 | 2 (10) | 26/0 | 26 (0) | 0 | 0.3761 | 0.0268 | 49.5 / 180.7 | 42.1 | 7.0 | 0.0 |
| g3d1x | G3-replan | 10 | 10 | 6 | 6/10 | 0/0 | +6 | 8/2 | 10/10/10 | 1 (4) | 10/0 | 10 (0) | 1 | 0.1809 | 0.0349 | 110.1 / 313.6 | 89.4 | 21.7 | 0.0 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| g3d1r | G3-replan | C-fail | 13 | 13 | 10 | 10/13 | 0/0 | +10 |
| g3d1r | G3-replan | self-recover | 13 | 13 | 13 | 0/0 | 0/13 | +0 |
| g3d1x | G3-replan | C-fail | 10 | 10 | 6 | 6/10 | 0/0 | +6 |

### Decisions, review status, defect classes, exits

* **g3d1r|G3-replan**: status {'delivered': 26}; decisions {'RETAIN': 23, 'REVISE': 3}; defects {'IMPLEMENTATION': 23, 'SPEC_MISREAD': 2, 'INCOMPLETE_GUIDANCE': 1}; exits {'submitted': 23, 'agent_error': 1, 'action_limit': 1, 'repair_limit': 1}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000
* **g3d1x|G3-replan**: status {'delivered': 10}; decisions {'RETAIN': 10}; defects {'IMPLEMENTATION': 10}; exits {'submitted': 6, 'agent_error': 2, 'infra_error': 1, 'repair_limit': 1}; actions after trigger (median) 3.0000; repairs after trigger (median) 1.0000

## FG2 v1 reference on the same states (FG2 v1, one draw; draw 1 of FG3 rows only)

| batch|arm | G2-replan pass/n (resc, regr) | G2-refresh pass/n (resc, regr) | G2-sham pass/n (resc, regr) |
|---|---|---|---|
| g3d1r|G3-replan | 23/26 (10, 0) | 19/26 (7, 1) | 11/26 (2, 4) |
| g3d1x|G3-replan | 0/0 (0, 0) | 0/0 (0, 0) | 0/0 (0, 0) |

## Repeated draws (per draw and pooled)

* **G3-replan** draws [1, 2, 3]: d1: pass 23/26, rescues 10/13, regr 0/13; d2: pass 3/5, rescues 3/5, regr 0/0; d3: pass 3/5, rescues 3/5, regr 0/0; pooled: pass 29/36, rescues 16/23, regr 0/13
  * abc380_f@2108: C=candidate_failure passes 3/3 decisions ['RETAIN', 'RETAIN', 'RETAIN'] outcomes ['rescue', 'rescue', 'rescue']
  * abc380_g@2110: C=candidate_failure passes 3/3 decisions ['RETAIN', 'RETAIN', 'RETAIN'] outcomes ['rescue', 'rescue', 'rescue']
  * abc389_g@2108: C=candidate_failure passes 0/3 decisions ['RETAIN', 'RETAIN', 'RETAIN'] outcomes ['both_fail', 'both_fail', 'both_fail']
  * abc394_e@2109: C=candidate_failure passes 2/3 decisions ['RETAIN', 'RETAIN', 'RETAIN'] outcomes ['both_fail', 'rescue', 'rescue']
  * arc194_c@2108: C=candidate_failure passes 0/3 decisions ['RETAIN', 'RETAIN', 'RETAIN'] outcomes ['both_fail', 'both_fail', 'both_fail']

## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 373 rows, std $3.4904, conservative $20.9426 (cap 550 req / $45.0); by kind {'f3-spec': 38, 'plan': 13, 'coder': 121, 'g3-replan': 47, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 19, 'F3-review-blind-v1': 45, 'g2-replan': 11, 'F3-review-example-v1': 15}; not joined to an analyzed run: {'f3-spec': 38, 'plan': 13, 'coder': 121, 'g3-codeonly': 32, 'g3-refresh': 32, 'F3-review-v1': 19, 'g3-replan': 11, 'F3-review-blind-v1': 45, 'g2-replan': 11, 'F3-review-example-v1': 15} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| g3d1r | abc376_c@2108 | G3-replan | 1 | self-recover | pass:27 | pass:27/27 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0214 | 33.9 | 5.7 | OK | pass | pass | pass |
| g3d1r | abc376_c@2110 | G3-replan | 1 | C-fail | candidate_failure:22 | pass:27/27 | rescue | 5 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0191 | 63.7 | 5.4 | OK | pass | pass | candidate_failure |
| g3d1r | abc379_c@2108 | G3-replan | 1 | C-fail | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0192 | 65.6 | 6.1 | OK | pass | pass | pass |
| g3d1r | abc379_c@2109 | G3-replan | 1 | C-fail | candidate_failure:34 | pass:40/40 | rescue | 6 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0194 | 27.2 | 4.9 | OK | pass | candidate_failure | pass |
| g3d1r | abc379_c@2110 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 9 | 1 | 0.0209 | 48.2 | 5.1 | OK | pass | pass | pass |
| g3d1r | abc380_f@2108 | G3-replan | 1 | C-fail | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0283 | 51.4 | 7.3 | OK | pass | candidate_failure | candidate_failure |
| g3d1r | abc380_g@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0301 | 59.5 | 7.6 | OK | pass | pass | candidate_failure |
| g3d1r | abc380_g@2110 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0263 | 42.2 | 7.3 | OK | pass | candidate_failure | candidate_failure |
| g3d1r | abc382_f@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0268 | 52.4 | 5.5 | OK | pass | pass | pass |
| g3d1r | abc382_f@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0264 | 46.1 | 5.6 | OK | pass | pass | pass |
| g3d1r | abc383_d@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 7 | 1 | 0.0250 | 56.0 | 9.2 | OK | pass | pass | pass |
| g3d1r | abc383_d@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | INCOMPLETE_GUIDANCE | submitted | 12 | 1 | 0.0258 | 79.8 | 7.9 | OK | pass | pass | candidate_failure |
| g3d1r | abc383_d@2110 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | REVISE | SPEC_MISREAD | submitted | 3 | 1 | 0.0250 | 36.2 | 8.8 | OK | pass | pass | candidate_failure |
| g3d1r | abc389_g@2108 | G3-replan | 1 | C-fail | candidate_failure:0 | candidate_failure:9/40 | both_fail | 9 | delivered | RETAIN | IMPLEMENTATION | agent_error | 12 | 1 | 0.0397 | 180.7 | 11.8 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1r | abc393_f@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0191 | 27.3 | 5.4 | OK | pass | pass | candidate_failure |
| g3d1r | abc394_e@2109 | G3-replan | 1 | C-fail | candidate_failure:14 | candidate_failure:0/40 | both_fail | -14 | delivered | RETAIN | IMPLEMENTATION | action_limit | 17 | 1 | 0.0280 | 180.2 | 8.3 | OK | candidate_failure | pass | candidate_failure |
| g3d1r | abc397_b@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0145 | 22.6 | 4.5 | OK | pass | candidate_failure | pass |
| g3d1r | abc398_g@2108 | G3-replan | 1 | C-fail | candidate_failure:31 | pass:40/40 | rescue | 9 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0500 | 78.8 | 8.2 | OK | pass | candidate_failure | candidate_failure |
| g3d1r | abc399_b@2108 | G3-replan | 1 | C-fail | candidate_failure:5 | pass:40/40 | rescue | 35 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0154 | 24.2 | 6.0 | OK | pass | pass | candidate_failure |
| g3d1r | abc399_b@2109 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0154 | 22.9 | 4.8 | OK | pass | pass | pass |
| g3d1r | arc186_a@2108 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0327 | 49.0 | 6.4 | OK | pass | pass | pass |
| g3d1r | arc186_a@2110 | G3-replan | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0324 | 46.5 | 6.8 | OK | pass | pass | pass |
| g3d1r | arc190_d@2108 | G3-replan | 1 | C-fail | candidate_failure:3 | pass:40/40 | rescue | 37 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0329 | 50.0 | 7.7 | OK | pass | pass | candidate_failure |
| g3d1r | arc192_e@2108 | G3-replan | 1 | C-fail | candidate_failure:3 | pass:40/40 | rescue | 37 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0364 | 44.0 | 8.4 | OK | pass | pass | candidate_failure |
| g3d1r | arc194_c@2108 | G3-replan | 1 | C-fail | candidate_failure:24 | candidate_failure:6/40 | both_fail | -18 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 11 | 1 | 0.0405 | 207.4 | 10.9 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1r | arc196_a@2110 | G3-replan | 1 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0268 | 52.7 | 7.4 | OK | pass | pass | candidate_failure |
| g3d1x | abc380_f@2108 | G3-replan | 2 | C-fail | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0307 | 78.3 | 35.7 | OK | pass | candidate_failure | candidate_failure |
| g3d1x | abc380_f@2108 | G3-replan | 3 | C-fail | candidate_failure:30 | pass:40/40 | rescue | 10 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0292 | 68.3 | 25.3 | OK | pass | candidate_failure | candidate_failure |
| g3d1x | abc380_g@2110 | G3-replan | 2 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0260 | 52.6 | 18.6 | OK | pass | candidate_failure | candidate_failure |
| g3d1x | abc380_g@2110 | G3-replan | 3 | C-fail | candidate_failure:0 | pass:40/40 | rescue | 40 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0260 | 55.7 | 21.4 | OK | pass | candidate_failure | candidate_failure |
| g3d1x | abc389_g@2108 | G3-replan | 2 | C-fail | candidate_failure:0 | candidate_failure:9/40 | both_fail | 9 | delivered | RETAIN | IMPLEMENTATION | agent_error | 12 | 1 | 0.0394 | 171.3 | 10.8 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1x | abc389_g@2108 | G3-replan | 3 | C-fail | candidate_failure:0 | candidate_failure:9/40 | both_fail | 9 | delivered | RETAIN | IMPLEMENTATION | infra_error | 14 | 1 | 0.0620 | 210.9 | 0.0 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1x | abc394_e@2109 | G3-replan | 2 | C-fail | candidate_failure:14 | pass:40/40 | rescue | 26 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0280 | 113.0 | 22.0 | OK | candidate_failure | pass | candidate_failure |
| g3d1x | abc394_e@2109 | G3-replan | 3 | C-fail | candidate_failure:14 | pass:40/40 | rescue | 26 | delivered | RETAIN | IMPLEMENTATION | submitted | 3 | 1 | 0.0272 | 107.3 | 18.0 | OK | candidate_failure | pass | candidate_failure |
| g3d1x | arc194_c@2108 | G3-replan | 2 | C-fail | candidate_failure:24 | candidate_failure:12/40 | both_fail | -12 | delivered | RETAIN | IMPLEMENTATION | repair_limit | 9 | 1 | 0.0406 | 313.6 | 90.3 | OK | candidate_failure | candidate_failure | candidate_failure |
| g3d1x | arc194_c@2108 | G3-replan | 3 | C-fail | candidate_failure:24 | candidate_failure:3/40 | both_fail | -21 | delivered | RETAIN | IMPLEMENTATION | agent_error | 17 | 1 | 0.0402 | 301.1 | 30.9 | OK | candidate_failure | candidate_failure | candidate_failure |
