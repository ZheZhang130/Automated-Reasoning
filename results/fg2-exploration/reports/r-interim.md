# FG2 Matched Results Report

Batches: `fg2:f2bp, fg2:f2s1, fg2:pc, fg2:pc2, fg2:pg` | Total runs: **184** (evaluated: 184, unevaluated: 0).

## Live C Baseline Census & Determinism Checks

| Batch | Runs (eval/tot) | Hidden PASS | Trajectory breakdown | Median actions | Median wall s | Det/repro check |
| --- | --- | --- | --- | --- | --- | --- |
| pc | 30/30 | 25/30 | fail_public:5, pass_direct:15, self_recover:10 | 4.5 | 44.3 | - |

### Live C Per-State Rows

| Batch | State | Exit | Hidden | Trajectory class | Actions | Repairs | Gross s | Public trace | Det match |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pc | abc376_a@2108 | submitted | PASS | pass_direct | 3 | 0 | 11.84 | 1 tests / 1 dist | - |
| pc | abc376_a@2109 | submitted | PASS | pass_direct | 3 | 0 | 11.88 | 1 tests / 1 dist | - |
| pc | abc376_a@2110 | submitted | PASS | pass_direct | 3 | 0 | 12.11 | 1 tests / 1 dist | - |
| pc | abc376_c@2108 | submitted | PASS | self_recover | 7 | 1 | 62.39 | 3 tests / 2 dist | - |
| pc | abc376_c@2109 | submitted | PASS | pass_direct | 3 | 0 | 44.59 | 1 tests / 1 dist | - |
| pc | abc376_c@2110 | action_limit | 22/27 | fail_public | 20 | 3 | 205.25 | 4 tests / 4 dist | - |
| pc | abc379_c@2108 | action_limit | 34/40 | fail_public | 20 | 0 | 92.31 | 2 tests / 1 dist | - |
| pc | abc379_c@2109 | action_limit | 34/40 | fail_public | 20 | 2 | 70.77 | 4 tests / 3 dist | - |
| pc | abc379_c@2110 | submitted | PASS | self_recover | 17 | 3 | 150.7 | 4 tests / 4 dist | - |
| pc | abc380_f@2108 | action_limit | 30/40 | fail_public | 20 | 2 | 188.98 | 10 tests / 3 dist | - |
| pc | abc380_f@2109 | submitted | PASS | pass_direct | 3 | 0 | 23.25 | 1 tests / 1 dist | - |
| pc | abc380_f@2110 | submitted | PASS | pass_direct | 3 | 0 | 29.59 | 1 tests / 1 dist | - |
| pc | abc380_g@2108 | submitted | PASS | pass_direct | 3 | 0 | 21.64 | 1 tests / 1 dist | - |
| pc | abc380_g@2109 | submitted | PASS | self_recover | 7 | 2 | 107.62 | 3 tests / 3 dist | - |
| pc | abc380_g@2110 | agent_error | 0/40 | fail_public | 15 | 2 | 207.83 | 5 tests / 3 dist | - |
| pc | abc382_f@2108 | submitted | PASS | self_recover | 6 | 1 | 43.97 | 2 tests / 2 dist | - |
| pc | abc382_f@2109 | submitted | PASS | self_recover | 6 | 1 | 37.94 | 2 tests / 2 dist | - |
| pc | abc382_f@2110 | submitted | PASS | pass_direct | 3 | 0 | 21.23 | 1 tests / 1 dist | - |
| pc | abc383_d@2108 | submitted | PASS | self_recover | 9 | 2 | 52.2 | 3 tests / 3 dist | - |
| pc | abc383_d@2109 | submitted | PASS | self_recover | 12 | 2 | 89.59 | 3 tests / 3 dist | - |
| pc | abc383_d@2110 | submitted | PASS | self_recover | 20 | 2 | 87.77 | 3 tests / 3 dist | - |
| pc | abc384_b@2108 | submitted | PASS | pass_direct | 3 | 0 | 13.16 | 1 tests / 1 dist | - |
| pc | abc384_b@2109 | submitted | PASS | pass_direct | 3 | 0 | 12.44 | 1 tests / 1 dist | - |
| pc | abc384_b@2110 | submitted | PASS | pass_direct | 3 | 0 | 12.89 | 1 tests / 1 dist | - |
| pc | abc385_e@2108 | submitted | PASS | pass_direct | 3 | 0 | 13.02 | 1 tests / 1 dist | - |
| pc | abc385_e@2109 | submitted | PASS | pass_direct | 3 | 0 | 14.3 | 1 tests / 1 dist | - |
| pc | abc385_e@2110 | submitted | PASS | pass_direct | 3 | 0 | 17.42 | 1 tests / 1 dist | - |
| pc | arc186_a@2108 | submitted | PASS | self_recover | 11 | 1 | 182.12 | 3 tests / 2 dist | - |
| pc | arc186_a@2109 | submitted | PASS | pass_direct | 4 | 0 | 106.8 | 1 tests / 1 dist | - |
| pc | arc186_a@2110 | submitted | PASS | self_recover | 5 | 1 | 46.14 | 2 tests / 2 dist | - |

## F2 Family vs Live C & Overnight F Reference (Dev States)

> Natural-trigger F2 arms fire on authoritative public pass rejected by the statement-only executable spec gate. F2-oracle-replan uses an explicitly labelled bounded small-input brute-force oracle (kept separate from pure property mode).
> F2-blind (blind_trigger=gate_fail) is an evidence-content control, not a deployable policy (F2_DESIGN.md §4.2).

| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) | Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) | Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2-replan | 13/13 | 8 / 5 | 8/13 | 6 (6+0)/8 | 0 (0+0)/5 | 5p / 2f | +104 (+8.00) | RETAIN:8 | IMPLEMENTATION:8 | 0 / 8 | $0.0958 / $0.0000 | 45.7 / 34.0 | OK |
| F2-oracle-replan | 14/14 | 9 / 5 | 9/14 | 7 (7+0)/9 | 0 (0+0)/5 | 5p / 2f | +108 (+7.71) | RETAIN:9 | IMPLEMENTATION:9 | 0 / 9 | $0.1172 / $0.0000 | 49.1 / 42.9 | OK |
| F2-example | 13/13 | 8 / 5 | 8/13 | 7 (7+0)/8 | 0 (0+0)/5 | 5p / 1f | +109 (+8.38) | RETAIN:8 | IMPLEMENTATION:8 | 0 / 8 | $0.0907 / $0.0000 | 50.7 / 34.7 | OK |
| F2-blind | 13/13 | 8 / 5 | 8/13 | 6 (6+0)/8 | 0 (0+0)/5 | 5p / 2f | +86 (+6.62) | RETAIN:8 | IMPLEMENTATION:8 | 0 / 8 | $0.0961 / $0.0000 | 44.5 / 33.4 | OK |
| F2-sham | 13/13 | 8 / 5 | 8/13 | 0 (0+0)/8 | 0 (0+0)/5 | 5p / 8f | +0 (+0.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 36.9 / 32.5 | OK |
| F2-blind-pass | 13/13 | 13 / 0 | 13/13 | 4 (4+0)/8 | 1 (1+0)/5 | 4p / 4f | +35 (+2.69) | RETAIN:13 | IMPLEMENTATION:13 | 0 / 13 | $0.1586 / $0.0000 | 74.9 / 67.4 | OK |

### Gate & Witness Summary

| Arm | Gate checks | Gate fired | Safety FA (fired on C-pass) | Witness kinds | Violated POST IDs | Total interventions |
| --- | --- | --- | --- | --- | --- | --- |
| F2-replan | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F2-oracle-replan | 14 | 9/14 | 0/5 | semantic:9 | - | 9 |
| F2-example | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F2-blind | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F2-sham | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F2-blind-pass | 0 | 0/13 | 0/5 | - | - | 13 |

### Per-State Rows

| State | Role | Live C | F2-replan | F2-oracle-replan | F2-example | F2-blind | F2-sham | F2-blind-pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abc391_d@2109 | fail | 30/40 | PASS [RET,IMP,POST-4] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-4] | PASS [RET,IMP,POST-4] | 30/40 [POST-4] | 30/40 [RET,IMP] |
| abc391_d@2111 | fail | 30/40 | PASS [RET,IMP,POST-4] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-4] | PASS [RET,IMP,POST-4] | 30/40 [POST-4] | PASS [RET,IMP] |
| abc394_f@2108 | fail | 34/40 | PASS [RET,IMP,POST-2] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | PASS [RET,IMP,POST-2] | 34/40 [POST-2] | 32/40 (-2) [RET,IMP] |
| abc394_f@2110 | fail | 36/40 | 36/40 [RET,IMP,POST-2] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | 26/40 (-10) [RET,IMP,POST-2] | 36/40 [POST-2] | 14/40 (-22) [RET,IMP] |
| abc394_f@2111 | fail | 34/40 | 38/40 (+4) [RET,IMP,POST-2] | 36/40 (+2) [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | PASS [RET,IMP,POST-2] | 34/40 [POST-2] | 36/40 (+2) [RET,IMP] |
| abc397_b@2109 | fail | 8/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-3] | PASS [RET,IMP,POST-3] | 8/40 [POST-3] | PASS [RET,IMP] |
| abc397_b@2113 | fail | 8/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-3] | PASS [RET,IMP,POST-3] | 8/40 [POST-3] | PASS [RET,IMP] |
| abc398_g@2110 | fail | 30/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | 39/40 (+9) [RET,IMP,POST-3] | 30/40 [RET,IMP,POST-3] | 30/40 [POST-3] | PASS [RET,IMP] |
| arc191_d@2109 | fail | 37/40 | · | 39/40 (+2) [RET,IMP,oracle_mismatch] | · | · | · | · |
| abc387_f@2110 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | 13/40 (-27) [RET,IMP] |
| abc391_d@2108 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [RET,IMP] |
| abc391_d@2113 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [RET,IMP] |
| abc397_b@2112 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [RET,IMP] |
| arc191_a@2108 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [RET,IMP] |

## Pilot Cohort Matched Results (Paired with fg2-study/runs/pc)

> Outcome-blind pilot cohort (A2/A3; 10 tasks, seeds 2108–2110). Paired with live C in fg2-study/runs/pc.

| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) | Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) | Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C2-direct | 30/30 | 0 / 30 | 0/30 | 3 (0+3)/5 | 8 (0+8)/25 | 17p / 2f | -123 (-4.56) | - | - | 0 / 0 | $0.0000 / $0.0000 | 44.4 / 44.4 | OK |
| G2-replan | 15/15 | 15 / 0 | 15/15 | 5 (5+0)/5 | 0 (0+0)/10 | 10p / 0f | +67 (+4.47) | REPLACE:2, RETAIN:12, REVISE:1 | ALGORITHMIC:2, IMPLEMENTATION:12, SPEC_MISREAD:1 | 0 / 15 | $0.2063 / $0.0000 | 51.8 / 45.8 | OK |
| G2-refresh | 15/15 | 15 / 0 | 15/15 | 2 (2+0)/5 | 0 (0+0)/10 | 10p / 3f | +34 (+2.27) | RETAIN:2, REVISE:13 | ALGORITHMIC:3, IMPLEMENTATION:2, INCOMPLETE_GUIDANCE:10 | 8 / 7 | $0.0816 / $0.0885 | 55.3 / 51.7 | OK |
| G2-sham | 15/15 | 15 / 0 | 15/15 | 2 (2+0)/5 | 3 (3+0)/10 | 7p / 3f | -101 (-6.73) | - | - | 0 / 0 | $0.0000 / $0.0000 | 83.0 / 83.0 | OK |

### Per-State Rows

| State | Role | Live C | C2-direct | G2-replan | G2-refresh | G2-sham |
| --- | --- | --- | --- | --- | --- | --- |
| abc376_a@2108 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc376_a@2109 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc376_a@2110 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc376_c@2108 | pilot:self_recover | PASS | PASS | PASS [RET,IMP] | PASS [RET,IMP] | PASS |
| abc376_c@2109 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc376_c@2110 | pilot:fail_public | 22/27 | PASS | PASS [RET,IMP] | PASS [RET,IMP,cache] | 19/27 (-3) |
| abc379_c@2108 | pilot:fail_public | 34/40 | PASS | PASS [RET,IMP] | PASS [REV,INC] | PASS |
| abc379_c@2109 | pilot:fail_public | 34/40 | PASS | PASS [RET,IMP] | 34/40 [REV,INC,cache] | PASS |
| abc379_c@2110 | pilot:self_recover | PASS | PASS | PASS [RET,IMP] | PASS [REV,INC,cache] | PASS |
| abc380_f@2108 | pilot:fail_public | 30/40 | 23/40 (-7) | PASS [RET,IMP] | 39/40 (+9) [REV,INC] | 30/40 |
| abc380_f@2109 | pilot:pass_direct | PASS | 23/40 (-17) | · | · | · |
| abc380_f@2110 | pilot:pass_direct | PASS | 13/40 (-27) | · | · | · |
| abc380_g@2108 | pilot:pass_direct | PASS | 14/40 (-26) | · | · | · |
| abc380_g@2109 | pilot:self_recover | PASS | PASS | PASS [RET,IMP] | PASS [REV,INC] | 10/40 (-30) |
| abc380_g@2110 | pilot:fail_public | 0/40 | none | PASS [RET,IMP] | 14/40 (+14) [REV,INC,cache] | 0/40 |
| abc382_f@2108 | pilot:self_recover | PASS | 38/40 (-2) | PASS [RET,IMP] | PASS [REV,INC] | PASS |
| abc382_f@2109 | pilot:self_recover | PASS | 19/40 (-21) | PASS [RET,IMP] | PASS [REV,INC,cache] | PASS |
| abc382_f@2110 | pilot:pass_direct | PASS | 0/40 (-40) | · | · | · |
| abc383_d@2108 | pilot:self_recover | PASS | PASS | PASS [REP,ALG] | PASS [REV,ALG] | PASS |
| abc383_d@2109 | pilot:self_recover | PASS | PASS | PASS [REP,ALG] | PASS [REV,ALG,cache] | 0/40 (-40) |
| abc383_d@2110 | pilot:self_recover | PASS | PASS | PASS [REV,SPE] | PASS [REV,ALG,cache] | 0/40 (-40) |
| abc384_b@2108 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc384_b@2109 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc384_b@2110 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc385_e@2108 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc385_e@2109 | pilot:pass_direct | PASS | PASS | · | · | · |
| abc385_e@2110 | pilot:pass_direct | PASS | PASS | · | · | · |
| arc186_a@2108 | pilot:self_recover | PASS | none | PASS [RET,IMP] | PASS [REV,INC] | PASS |
| arc186_a@2109 | pilot:pass_direct | PASS | PASS | · | · | · |
| arc186_a@2110 | pilot:self_recover | PASS | none | PASS [RET,IMP] | PASS [REV,INC,cache] | PASS |

## Pairing & Non-Triggered C-Reproduction Audit

All 124 checked runs passed prefix/trigger-hash pairing and non-triggered exact-C reproduction invariants (**0 flags**).
