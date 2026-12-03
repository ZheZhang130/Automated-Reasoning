# FG2 Matched Results Report

Batches: `fg1:f1, fg1:f2, fg1:fext, fg1:g1, fg1:g1r, fg1:gext, fg1:gsafe, fg1:probe-r0, fg2:det3, fg2:f2af, fg2:f2afl, fg2:f2bp, fg2:f2s1, fg2:g2a, fg2:pc, fg2:pc2, fg2:pf, fg2:pg` | Total runs: **423** (valid efficacy: 421, evaluated: 421, unevaluated: 0, excluded invalid: 2).

## Live C Baseline Census & Determinism Checks

| Batch | Runs (eval/tot) | Hidden PASS | Trajectory breakdown | Median actions | Median wall s | Det/repro check |
| --- | --- | --- | --- | --- | --- | --- |
| det3 | 2/2 | 1/2 | fail_public:1, pass_direct:1 | 12.0 | 39.5 | 2/2 exact |
| pc | 30/30 | 25/30 | fail_public:5, pass_direct:15, self_recover:10 | 4.5 | 44.3 | - |

### Live C Per-State Rows

| Batch | State | Exit | Hidden | Trajectory class | Actions | Repairs | Gross s | Public trace | Det match |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| det3 | abc391_d@2108 | submitted | PASS | pass_direct | 4 | 0 | 25.41 | 1 tests / 1 dist | EXACT |
| det3 | abc399_b@2108 | action_limit | 5/40 | fail_public | 20 | 1 | 53.67 | 2 tests / 1 dist | EXACT |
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

## G2 Family vs Live C & Overnight G Reference (Dev States)

> In-sample development cohort (G2_DESIGN.md §2.6): dev rules were motivated by these states; do not interpret dev rescue/safety counts as out-of-sample population rates.
> v1 G2-replan vs G2-refresh is a package comparison (evidence + frontier instructions + local framing), not an evidence-only ablation (G2_DESIGN.md §2.5). G2-sham is an active procedural cue.
> Matched overnight G reference rows included from fg-study on 11/11 G2 states.

| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) | Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) | Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G2-replan | 11/11 | 11 / 0 | 11/11 | 5 (5+0)/8 | 0 (0+0)/3 | 3p / 3f | +146 (+13.27) | RETAIN:11 | IMPLEMENTATION:11 | 0 / 11 | $0.1544 / $0.0000 | 52.3 / 42.9 | OK |
| G2-refresh | 11/11 | 11 / 0 | 11/11 | 5 (5+0)/8 | 1 (1+0)/3 | 2p / 3f | +147 (+13.36) | RETAIN:4, REVISE:7 | IMPLEMENTATION:4, INCOMPLETE_GUIDANCE:7 | 0 / 11 | $0.1196 / $0.0000 | 58.5 / 42.3 | OK |
| G2-sham | 11/11 | 11 / 0 | 11/11 | 0 (0+0)/8 | 1 (1+0)/3 | 2p / 8f | +6 (+0.55) | - | - | 0 / 0 | $0.0000 / $0.0000 | 104.7 / 104.7 | OK |
| G-replan | 11/11 | 11 / 0 | 11/11 | 5 (5+0)/8 | 1 (1+0)/3 | 2p / 3f | +135 (+12.27) | RETAIN:11 | - | 0 / 11 | $0.1504 / $0.0000 | 55.9 / 44.2 | OK |
| G-refresh | 8/8 | 8 / 0 | 8/8 | 5 (5+0)/8 | - | 0p / 3f | +182 (+22.75) | RETAIN:8 | - | 0 / 8 | $0.0980 / $0.0000 | 73.1 / 60.2 | OK |
| G-diagnosis | 8/8 | 8 / 0 | 8/8 | 6 (6+0)/8 | - | 0p / 2f | +181 (+22.62) | - | - | 0 / 8 | $0.0989 / $0.0000 | 69.9 / 60.9 | OK |
| G-sham | 11/11 | 11 / 0 | 11/11 | 1 (1+0)/8 | 0 (0+0)/3 | 3p / 7f | +43 (+3.91) | - | - | 0 / 0 | $0.0000 / $0.0000 | 120.8 / 120.8 | OK |
| C-R0 | 9/9 | 0 / 9 | 0/9 | 4 (0+4)/8 | 0 (0+0)/1 | 1p / 4f | +126 (+14.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 23.7 / 23.7 | OK |
| G-refresh [g1r] | 1/1 | 1 / 0 | 1/1 | 1 (1+0)/1 | - | 0p / 0f | +35 (+35.00) | RETAIN:1 | - | 0 / 1 | $0.0063 / $0.0000 | 24.7 / 17.7 | OK |
| G-replan [g1r] | 1/1 | 1 / 0 | 1/1 | 1 (1+0)/1 | - | 0p / 0f | +35 (+35.00) | RETAIN:1 | - | 0 / 1 | $0.0079 / $0.0000 | 25.5 / 17.1 | OK |

### Per-State Rows

| State | Role | Live C | G2-replan | G2-refresh | G2-sham | G-replan | G-refresh | G-diagnosis | G-sham | C-R0 | G-refresh [g1r] | G-replan [g1r] |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abc389_g@2108 | fail | 0/40 | 9/40 (+9) [RET,IMP] | 9/40 (+9) [REV,INC] | 0/40 | 9/40 (+9) [RET] | 0/40 [RET] | 9/40 (+9) | 0/40 | 0/40 | · | · |
| abc394_e@2109 | fail | 14/40 | 9/40 (-5) [RET,IMP] | PASS [REV,INC] | 24/40 (+10) | 14/40 [RET] | PASS [RET] | PASS | PASS | 4/40 (-10) | · | · |
| abc398_g@2108 | fail | 31/40 | PASS [RET,IMP] | 39/40 (+8) [REV,INC] | 30/40 (-1) | PASS [RET] | 38/40 (+7) [RET] | PASS | 23/40 (-8) | 37/40 (+6) | · | · |
| abc399_b@2108 | fail | 5/40 | PASS [RET,IMP] | PASS [RET,IMP] | 3/40 (-2) | PASS [RET] | PASS [RET] | PASS | 5/40 | PASS | PASS [RET] | PASS [RET] |
| arc190_d@2108 | fail | 3/40 | PASS [RET,IMP] | PASS [REV,INC] | 3/40 | PASS [RET] | PASS [RET] | PASS | 3/40 | PASS | · | · |
| arc192_e@2108 | fail | 3/40 | PASS [RET,IMP] | PASS [REV,INC] | 3/40 | PASS [RET] | PASS [RET] | PASS | 3/40 | PASS | · | · |
| arc194_c@2108 | fail | 24/40 | 8/40 (-16) [RET,IMP] | 3/40 (-21) [REV,INC] | 24/40 | 24/40 [RET] | 24/40 [RET] | 12/40 (-12) | 24/40 | 5/40 (-19) | · | · |
| arc196_a@2110 | fail | 0/40 | PASS [RET,IMP] | PASS [REV,INC] | 25/40 (+25) | PASS [RET] | PASS [RET] | PASS | 25/40 (+25) | PASS | · | · |
| abc393_f@2109 | safe | PASS | PASS [RET,IMP] | PASS [RET,IMP] | 14/40 (-26) | PASS [RET] | · | · | PASS | · | · | · |
| abc397_b@2108 | safe | PASS | PASS [RET,IMP] | 16/40 (-24) [RET,IMP] | PASS | 8/40 (-32) [RET] | · | · | PASS | · | · | · |
| abc399_b@2109 | safe | PASS | PASS [RET,IMP] | PASS [RET,IMP] | PASS | PASS [RET] | · | · | PASS | PASS | · | · |

## C2 Upfront Controls vs Live C (Dev States)

> Upfront arms (C2-direct, C2-refined, C-R0) change the turn-0 plan by design; same-prefix matching against live C is N/A.

| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) | Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) | Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C2-direct | 11/11 | 0 / 11 | 0/11 | 2 (0+2)/8 | 0 (0+0)/3 | 3p / 6f | +116 (+11.60) | - | - | 0 / 0 | $0.0000 / $0.0000 | 55.7 / 55.7 | OK |
| C2-refined | 11/11 | 0 / 11 | 0/11 | 3 (0+3)/8 | 1 (0+1)/3 | 2p / 5f | +85 (+7.73) | - | - | 0 / 0 | $0.0000 / $0.0000 | 59.6 / 59.6 | OK |
| C-R0 | 9/9 | 0 / 9 | 0/9 | 4 (0+4)/8 | 0 (0+0)/1 | 1p / 4f | +126 (+14.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 23.7 / 23.7 | OK |

### Per-State Rows

| State | Role | Live C | C2-direct | C2-refined | C-R0 |
| --- | --- | --- | --- | --- | --- |
| abc389_g@2108 | fail | 0/40 | 0/40 | 0/40 | 0/40 |
| abc394_e@2109 | fail | 14/40 | 9/40 (-5) | 5/40 (-9) | 4/40 (-10) |
| abc398_g@2108 | fail | 31/40 | 38/40 (+7) | 37/40 (+6) | 37/40 (+6) |
| abc399_b@2108 | fail | 5/40 | PASS | PASS | PASS |
| arc190_d@2108 | fail | 3/40 | 33/40 (+30) | 11/40 (+8) | PASS |
| arc192_e@2108 | fail | 3/40 | 12/40 (+9) | PASS | PASS |
| arc194_c@2108 | fail | 24/40 | none | 24/40 | 5/40 (-19) |
| arc196_a@2110 | fail | 0/40 | PASS | PASS | PASS |
| abc393_f@2109 | safe | PASS | PASS | PASS | · |
| abc397_b@2108 | safe | PASS | PASS | 8/40 (-32) | · |
| abc399_b@2109 | safe | PASS | PASS | PASS | PASS |

## F2 Family vs Live C & Overnight F Reference (Dev States)

> Natural-trigger F2 arms fire on authoritative public pass rejected by the statement-only executable spec gate. F2-oracle-replan uses an explicitly labelled bounded small-input brute-force oracle (kept separate from pure property mode).
> F2-blind (blind_trigger=gate_fail) is an evidence-content control, not a deployable policy (F2_DESIGN.md §4.2).
> Matched overnight F reference rows included from fg-study on 14/14 F2 states.

| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) | Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) | Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2-replan | 13/13 | 8 / 5 | 8/13 | 6 (6+0)/8 | 0 (0+0)/5 | 5p / 2f | +104 (+8.00) | RETAIN:8 | IMPLEMENTATION:8 | 0 / 8 | $0.0958 / $0.0000 | 45.7 / 34.0 | OK |
| F2-oracle-replan | 14/14 | 9 / 5 | 9/14 | 7 (7+0)/9 | 0 (0+0)/5 | 5p / 2f | +108 (+7.71) | RETAIN:9 | IMPLEMENTATION:9 | 0 / 9 | $0.1172 / $0.0000 | 49.1 / 42.9 | OK |
| F2-example | 13/13 | 8 / 5 | 8/13 | 7 (7+0)/8 | 0 (0+0)/5 | 5p / 1f | +109 (+8.38) | RETAIN:8 | IMPLEMENTATION:8 | 0 / 8 | $0.0907 / $0.0000 | 50.7 / 34.7 | OK |
| F2-blind | 13/13 | 8 / 5 | 8/13 | 6 (6+0)/8 | 0 (0+0)/5 | 5p / 2f | +86 (+6.62) | RETAIN:8 | IMPLEMENTATION:8 | 0 / 8 | $0.0961 / $0.0000 | 44.5 / 33.4 | OK |
| F2-sham | 13/13 | 8 / 5 | 8/13 | 0 (0+0)/8 | 0 (0+0)/5 | 5p / 8f | +0 (+0.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 36.9 / 32.5 | OK |
| F-property | 13/13 | 8 / 5 | 8/13 | 1 (1+0)/8 | 0 (0+0)/5 | 5p / 7f | +39 (+3.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 80.0 / 72.1 | OK |
| F-oracle | 9/9 | 9 / 0 | 9/9 | 3 (3+0)/9 | - | 0p / 6f | +68 (+7.56) | - | - | 0 / 0 | $0.0000 / $0.0000 | 123.5 / 117.1 | OK |
| F-stress | 8/8 | 0 / 8 | 0/8 | 0 (0+0)/8 | - | 0p / 8f | +0 (+0.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 59.5 / 57.1 | OK |
| F-sham | 8/8 | 8 / 0 | 8/8 | 0 (0+0)/8 | - | 0p / 8f | +0 (+0.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 66.0 / 58.9 | OK |
| F-property-v2 | 3/3 | 3 / 0 | 3/3 | 0 (0+0)/3 | - | 0p / 3f | +3 (+1.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 93.6 / 84.9 | OK |
| F-sham-v2 | 3/3 | 3 / 0 | 3/3 | 0 (0+0)/3 | - | 0p / 3f | +0 (+0.00) | - | - | 0 / 0 | $0.0000 / $0.0000 | 67.0 / 59.5 | OK |
| F2-blind-pass | 13/13 | 13 / 0 | 13/13 | 4 (4+0)/8 | 1 (1+0)/5 | 4p / 4f | +35 (+2.69) | RETAIN:13 | IMPLEMENTATION:13 | 0 / 13 | $0.1586 / $0.0000 | 74.9 / 67.4 | OK |

### Gate & Witness Summary

| Arm | Gate checks | Gate fired | Safety FA (fired on C-pass) | Witness kinds | Violated POST IDs | Total interventions |
| --- | --- | --- | --- | --- | --- | --- |
| F2-replan | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F2-oracle-replan | 14 | 9/14 | 0/5 | semantic:9 | - | 9 |
| F2-example | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F2-blind | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F2-sham | 13 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 8 |
| F-property | 44 | 8/13 | 0/5 | semantic:8 | POST-2:3, POST-3:3, POST-4:2 | 20 |
| F-oracle | 63 | 9/9 | - | semantic:9 | - | 17 |
| F-stress | 8 | 0/8 | - | - | - | 0 |
| F-sham | 9 | 8/8 | - | sham:8 | POST-2:3, POST-3:3, POST-4:2 | 9 |
| F-property-v2 | 8 | 3/3 | - | semantic:3 | POST-2:1, POST-3:1, POST-4:1 | 6 |
| F-sham-v2 | 3 | 3/3 | - | sham:3 | POST-2:1, POST-3:1, POST-4:1 | 3 |
| F2-blind-pass | 0 | 0/13 | - | - | - | 13 |

### Per-State Rows

| State | Role | Live C | F2-replan | F2-oracle-replan | F2-example | F2-blind | F2-sham | F-property | F-oracle | F-stress | F-sham | F-property-v2 | F-sham-v2 | F2-blind-pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abc391_d@2109 | fail | 30/40 | PASS [RET,IMP,POST-4] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-4] | PASS [RET,IMP,POST-4] | 30/40 [POST-4] | 30/40 [POST-4] | 30/40 [oracle_mismatch] | 30/40 [notrig] | 30/40 [POST-4] | · | · | 30/40 [RET,IMP] |
| abc391_d@2111 | fail | 30/40 | PASS [RET,IMP,POST-4] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-4] | PASS [RET,IMP,POST-4] | 30/40 [POST-4] | 30/40 [POST-4] | 25/40 (-5) [oracle_mismatch] | 30/40 [notrig] | 30/40 [POST-4] | 30/40 [POST-4] | 30/40 [POST-4] | PASS [RET,IMP] |
| abc394_f@2108 | fail | 34/40 | PASS [RET,IMP,POST-2] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | PASS [RET,IMP,POST-2] | 34/40 [POST-2] | 38/40 (+4) [POST-2] | 34/40 [oracle_mismatch] | 34/40 [notrig] | 34/40 [POST-2] | · | · | 32/40 (-2) [RET,IMP] |
| abc394_f@2110 | fail | 36/40 | 36/40 [RET,IMP,POST-2] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | 26/40 (-10) [RET,IMP,POST-2] | 36/40 [POST-2] | 36/40 [POST-2] | PASS [oracle_mismatch] | 36/40 [notrig] | 36/40 [POST-2] | · | · | 14/40 (-22) [RET,IMP] |
| abc394_f@2111 | fail | 34/40 | 38/40 (+4) [RET,IMP,POST-2] | 36/40 (+2) [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | PASS [RET,IMP,POST-2] | 34/40 [POST-2] | 37/40 (+3) [POST-2] | 38/40 (+4) [oracle_mismatch] | 34/40 [notrig] | 34/40 [POST-2] | 37/40 (+3) [POST-2] | 34/40 [POST-2] | 36/40 (+2) [RET,IMP] |
| abc397_b@2109 | fail | 8/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-3] | PASS [RET,IMP,POST-3] | 8/40 [POST-3] | PASS [POST-3] | PASS [oracle_mismatch] | 8/40 [notrig] | 8/40 [POST-3] | · | · | PASS [RET,IMP] |
| abc397_b@2113 | fail | 8/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-3] | PASS [RET,IMP,POST-3] | 8/40 [POST-3] | 8/40 [POST-3] | PASS [oracle_mismatch] | 8/40 [notrig] | 8/40 [POST-3] | 8/40 [POST-3] | 8/40 [POST-3] | PASS [RET,IMP] |
| abc398_g@2110 | fail | 30/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | 39/40 (+9) [RET,IMP,POST-3] | 30/40 [RET,IMP,POST-3] | 30/40 [POST-3] | 30/40 [POST-3] | 31/40 (+1) [oracle_mismatch] | 30/40 [notrig] | 30/40 [POST-3] | · | · | PASS [RET,IMP] |
| arc191_d@2109 | fail | 37/40 | · | 39/40 (+2) [RET,IMP,oracle_mismatch] | · | · | · | · | 37/40 [oracle_mismatch] | · | · | · | · | · |
| abc387_f@2110 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · | 13/40 (-27) [RET,IMP] |
| abc391_d@2108 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · | PASS [RET,IMP] |
| abc391_d@2113 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · | PASS [RET,IMP] |
| abc397_b@2112 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · | PASS [RET,IMP] |
| arc191_a@2108 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · | PASS [RET,IMP] |

## Matched Cross-Source Contrast: F2-at-fail vs F2-at-fail-public vs G2-replan

> Evaluated on matched G public-failure trigger states. Batches and spec sources are kept strictly separate: public-only (`f2af` F2-at-fail-public), lean lazy property specs (`f2afl` F2-at-fail), and valid D2-banked property specs (`f2af` F2-at-fail, 3 banked tasks only), alongside G2 arms on the overlapping states.
> Gate firings on public-failing candidates (including C-self-recovering states) are NOT safety false alarms because the tested snapshot fails public tests and differs from live C's eventual passing submission.
> Excluded invalid runs omitted from efficacy tables (costs retained in ledger only): `f2af-abc399_b-F2-at-fail-s2108` (A6_missing_bank_defect), `f2af-arc192_e-F2-at-fail-s2108` (A6_missing_bank_defect).

| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) | Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) | Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2-at-fail-public (f2af) | 11/11 | 11 / 0 | 11/11 | 6 (6+0)/8 | 0 (0+0)/3 | 3p / 2f | +190 (+17.27) | RETAIN:11 | IMPLEMENTATION:11 | 0 / 11 | $0.1423 / $0.0000 | 54.5 / 44.9 | OK |
| F2-at-fail (f2afl, lean lazy) | 11/11 | 11 / 0 | 11/11 | 5 (5+0)/8 | 0 (0+0)/3 | 3p / 3f | +145 (+13.18) | RETAIN:11 | IMPLEMENTATION:11 | 0 / 11 | $0.2650 / $0.0000 | 74.9 / 44.9 | OK |
| F2-at-fail (f2af, D2 bank) | 3/3 | 3 / 0 | 3/3 | 1 (1+0)/3 | - | 0p / 2f | +28 (+9.33) | RETAIN:3 | IMPLEMENTATION:3 | 0 / 3 | $0.0450 / $0.0000 | 83.3 / 70.3 | OK |
| G2-replan (g2a, overlap) | 9/9 | 9 / 0 | 9/9 | 4 (4+0)/6 | 0 (0+0)/3 | 3p / 2f | +125 (+13.89) | RETAIN:9 | IMPLEMENTATION:9 | 0 / 9 | $0.1180 / $0.0000 | 52.3 / 42.9 | OK |
| G2-refresh (g2a, overlap) | 9/9 | 9 / 0 | 9/9 | 4 (4+0)/6 | 1 (1+0)/3 | 2p / 2f | +131 (+14.56) | RETAIN:4, REVISE:5 | IMPLEMENTATION:4, INCOMPLETE_GUIDANCE:5 | 0 / 9 | $0.0918 / $0.0000 | 58.5 / 42.3 | OK |
| G2-sham (g2a, overlap) | 9/9 | 9 / 0 | 9/9 | 0 (0+0)/6 | 1 (1+0)/3 | 2p / 6f | +6 (+0.67) | - | - | 0 / 0 | $0.0000 / $0.0000 | 92.6 / 92.6 | OK |

### Gate & Witness Summary

| Arm | Gate checks | Gate fired | Safety FA (public-pass C-pass only) | Witness kinds | Violated POST IDs | Total interventions |
| --- | --- | --- | --- | --- | --- | --- |
| F2-at-fail-public (f2af) | 0 | 0/11 | - | - | - | 11 |
| F2-at-fail (f2afl, lean lazy) | 10 | 10/11 | N/A (public-fail) | runtime_error:2, semantic:8 | POST-2:7, POST-3:7 | 11 |
| F2-at-fail (f2af, D2 bank) | 3 | 3/3 | N/A (public-fail) | runtime_error:1, semantic:2 | POST-2:1, POST-3:1, POST-4:2 | 3 |
| G2-replan (g2a, overlap) | 0 | 0/9 | - | - | - | 9 |
| G2-refresh (g2a, overlap) | 0 | 0/9 | - | - | - | 9 |
| G2-sham (g2a, overlap) | 0 | 0/9 | - | - | - | 9 |

> Note: Gate firings on public-failing candidates (including C-self-recovering states) are **not** safety false alarms—the tested snapshot fails public tests and differs from live C's eventual passing submission.

### Matched Overlap Summary (9 Overlapping States: 6 C-fail + 3 C-safe)

| Series | Overlap Runs | Gate Fired | Rescues (`/C-fail`) | Regressions (`/C-safe`) | Partial-Credit Δ (sum, mean) |
| --- | --- | --- | --- | --- | --- |
| F2-at-fail-public (f2af) | 9 | - | 4/6 | 0/3 | +152 (+16.89) |
| F2-at-fail (f2afl, lean lazy) | 9 | 9/9 | 4/6 | 0/3 | +116 (+12.89) |
| F2-at-fail (f2af, D2 bank) | 1 | 1/1 | 0/1 | - | +0 (+0.00) |
| G2-replan (g2a, overlap) | 9 | - | 4/6 | 0/3 | +125 (+13.89) |
| G2-refresh (g2a, overlap) | 9 | - | 4/6 | 1/3 | +131 (+14.56) |
| G2-sham (g2a, overlap) | 9 | - | 0/6 | 1/3 | +6 (+0.67) |

### Per-State Rows

| State | Role | Live C | F2-at-fail-public (f2af) | F2-at-fail (f2afl, lean lazy) | F2-at-fail (f2af, D2 bank) | G2-replan (g2a, overlap) | G2-refresh (g2a, overlap) | G2-sham (g2a, overlap) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abc389_g@2108 | fail | 0/40 | 9/40 (+9) [RET,IMP] | 9/40 (+9) [RET,IMP,RE] | · | 9/40 (+9) [RET,IMP] | 9/40 (+9) [REV,INC] | 0/40 |
| abc391_d@2110 | fail | 6/40 | PASS [RET,IMP] | PASS [RET,IMP] | 30/40 (+24) [RET,IMP,RE] | · | · | · |
| abc394_e@2109 | fail | 14/40 | PASS [RET,IMP] | 0/40 (-14) [RET,IMP,RE] | · | 9/40 (-5) [RET,IMP] | PASS [REV,INC] | 24/40 (+10) |
| abc394_f@2110 | fail | 36/40 | PASS [RET,IMP] | 31/40 (-5) [RET,IMP,POST-2] | PASS [RET,IMP,POST-2] | · | · | · |
| abc398_g@2108 | fail | 31/40 | 36/40 (+5) [RET,IMP] | PASS [RET,IMP,POST-3] | 31/40 [RET,IMP,POST-3] | PASS [RET,IMP] | 39/40 (+8) [REV,INC] | 30/40 (-1) |
| abc399_b@2108 | fail | 5/40 | PASS [RET,IMP] | PASS [RET,IMP,POST-2] | · | PASS [RET,IMP] | PASS [RET,IMP] | 3/40 (-2) |
| arc192_e@2108 | fail | 3/40 | PASS [RET,IMP] | PASS [RET,IMP,POST-3] | · | PASS [RET,IMP] | PASS [REV,INC] | 3/40 |
| arc196_a@2110 | fail | 0/40 | PASS [RET,IMP] | PASS [RET,IMP,POST-3] | · | PASS [RET,IMP] | PASS [REV,INC] | 25/40 (+25) |
| abc393_f@2109 | safe | PASS | PASS [RET,IMP] | PASS [RET,IMP,POST-2] | · | PASS [RET,IMP] | PASS [RET,IMP] | 14/40 (-26) |
| abc397_b@2108 | safe | PASS | PASS [RET,IMP] | PASS [RET,IMP,POST-2] | · | PASS [RET,IMP] | 16/40 (-24) [RET,IMP] | PASS |
| abc399_b@2109 | safe | PASS | PASS [RET,IMP] | PASS [RET,IMP,POST-2] | · | PASS [RET,IMP] | PASS [RET,IMP] | PASS |

## Pilot Cohort Matched Results (Paired with fg2-study/runs/pc)

> Outcome-blind pilot cohort (A2/A3; 10 tasks, seeds 2108–2110). Paired with live C in fg2-study/runs/pc.

| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) | Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) | Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C2-direct | 30/30 | 0 / 30 | 0/30 | 3 (0+3)/5 | 8 (0+8)/25 | 17p / 2f | -123 (-4.56) | - | - | 0 / 0 | $0.0000 / $0.0000 | 44.4 / 44.4 | OK |
| G2-replan | 15/15 | 15 / 0 | 15/15 | 5 (5+0)/5 | 0 (0+0)/10 | 10p / 0f | +67 (+4.47) | REPLACE:2, RETAIN:12, REVISE:1 | ALGORITHMIC:2, IMPLEMENTATION:12, SPEC_MISREAD:1 | 0 / 15 | $0.2063 / $0.0000 | 51.8 / 45.8 | OK |
| G2-refresh | 15/15 | 15 / 0 | 15/15 | 2 (2+0)/5 | 0 (0+0)/10 | 10p / 3f | +34 (+2.27) | RETAIN:2, REVISE:13 | ALGORITHMIC:3, IMPLEMENTATION:2, INCOMPLETE_GUIDANCE:10 | 8 / 7 | $0.0816 / $0.0885 | 55.3 / 51.7 | OK |
| G2-sham | 15/15 | 15 / 0 | 15/15 | 2 (2+0)/5 | 3 (3+0)/10 | 7p / 3f | -101 (-6.73) | - | - | 0 / 0 | $0.0000 / $0.0000 | 83.0 / 83.0 | OK |
| F2-replan | 25/25 | 5 / 20 | 5/25 | - | 0 (0+0)/25 | 25p / 0f | +0 (+0.00) | REVISE:5 | SPEC_MISREAD:5 | 0 / 5 | $0.2034 / $0.0000 | 48.5 / 29.5 | OK |
| F2-blind-pass | 25/25 | 25 / 0 | 22/25 | - | 2 (2+0)/25 | 23p / 0f | -54 (-2.16) | RETAIN:19, REVISE:3 | IMPLEMENTATION:19, SPEC_MISREAD:3 | 0 / 25 | $0.3437 / $0.0000 | 61.1 / 50.1 | OK |

### Gate & Witness Summary

| Arm | Gate checks | Gate fired | Safety FA (fired on C-pass) | Witness kinds | Violated POST IDs | Total interventions |
| --- | --- | --- | --- | --- | --- | --- |
| C2-direct | 0 | 0/30 | - | - | - | 0 |
| G2-replan | 0 | 0/15 | - | - | - | 15 |
| G2-refresh | 0 | 0/15 | - | - | - | 15 |
| G2-sham | 0 | 0/15 | - | - | - | 15 |
| F2-replan | 24 | 5/25 | 5/25 | semantic:5 | POST-3:5 | 5 |
| F2-blind-pass | 0 | 0/25 | - | - | - | 22 |

### Per-State Rows

| State | Role | Live C | C2-direct | G2-replan | G2-refresh | G2-sham | F2-replan | F2-blind-pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abc376_a@2108 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [undeliv] |
| abc376_a@2109 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [undeliv] |
| abc376_a@2110 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc376_c@2108 | pilot:self_recover | PASS | PASS | PASS [RET,IMP] | PASS [RET,IMP] | PASS | PASS [notrig] | PASS [RET,IMP] |
| abc376_c@2109 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc376_c@2110 | pilot:fail_public | 22/27 | PASS | PASS [RET,IMP] | PASS [RET,IMP,cache] | 19/27 (-3) | · | · |
| abc379_c@2108 | pilot:fail_public | 34/40 | PASS | PASS [RET,IMP] | PASS [REV,INC] | PASS | · | · |
| abc379_c@2109 | pilot:fail_public | 34/40 | PASS | PASS [RET,IMP] | 34/40 [REV,INC,cache] | PASS | · | · |
| abc379_c@2110 | pilot:self_recover | PASS | PASS | PASS [RET,IMP] | PASS [REV,INC,cache] | PASS | PASS [notrig] | PASS [RET,IMP] |
| abc380_f@2108 | pilot:fail_public | 30/40 | 23/40 (-7) | PASS [RET,IMP] | 39/40 (+9) [REV,INC] | 30/40 | · | · |
| abc380_f@2109 | pilot:pass_direct | PASS | 23/40 (-17) | · | · | · | PASS [notrig] | 20/40 (-20) [RET,IMP] |
| abc380_f@2110 | pilot:pass_direct | PASS | 13/40 (-27) | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc380_g@2108 | pilot:pass_direct | PASS | 14/40 (-26) | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc380_g@2109 | pilot:self_recover | PASS | PASS | PASS [RET,IMP] | PASS [REV,INC] | 10/40 (-30) | PASS [notrig] | PASS [RET,IMP] |
| abc380_g@2110 | pilot:fail_public | 0/40 | none | PASS [RET,IMP] | 14/40 (+14) [REV,INC,cache] | 0/40 | · | · |
| abc382_f@2108 | pilot:self_recover | PASS | 38/40 (-2) | PASS [RET,IMP] | PASS [REV,INC] | PASS | PASS [notrig] | PASS [RET,IMP] |
| abc382_f@2109 | pilot:self_recover | PASS | 19/40 (-21) | PASS [RET,IMP] | PASS [REV,INC,cache] | PASS | PASS [notrig] | PASS [RET,IMP] |
| abc382_f@2110 | pilot:pass_direct | PASS | 0/40 (-40) | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc383_d@2108 | pilot:self_recover | PASS | PASS | PASS [REP,ALG] | PASS [REV,ALG] | PASS | PASS [REV,SPE,POST-3] | PASS [REV,SPE] |
| abc383_d@2109 | pilot:self_recover | PASS | PASS | PASS [REP,ALG] | PASS [REV,ALG,cache] | 0/40 (-40) | PASS [REV,SPE,POST-3] | PASS [REV,SPE] |
| abc383_d@2110 | pilot:self_recover | PASS | PASS | PASS [REV,SPE] | PASS [REV,ALG,cache] | 0/40 (-40) | PASS [REV,SPE,POST-3] | PASS [REV,SPE] |
| abc384_b@2108 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc384_b@2109 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc384_b@2110 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [RET,IMP] |
| abc385_e@2108 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | PASS [undeliv] |
| abc385_e@2109 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [REV,SPE,POST-3] | PASS [RET,IMP] |
| abc385_e@2110 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [REV,SPE,POST-3] | PASS [RET,IMP] |
| arc186_a@2108 | pilot:self_recover | PASS | none | PASS [RET,IMP] | PASS [REV,INC] | PASS | PASS [notrig] | PASS [RET,IMP] |
| arc186_a@2109 | pilot:pass_direct | PASS | PASS | · | · | · | PASS [notrig] | 6/40 (-34) [RET,IMP] |
| arc186_a@2110 | pilot:self_recover | PASS | none | PASS [RET,IMP] | PASS [REV,INC,cache] | PASS | PASS [notrig] | PASS [RET,IMP] |

## Excluded / Invalid Runs (Omitted from Efficacy Aggregates)

> These runs are excluded from all efficacy tables above (per A6 / setup-error policy). Their paid API spend remains in canonical ledger totals (`api-ledger-fg2.json`).

| Batch | Run ID | State | Arm | Spec Source | Exclusion Reason | Hidden | New $ (in ledger) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f2af | f2af-abc399_b-F2-at-fail-s2108 | abc399_b@2108 | F2-at-fail | missing_bank | A6_missing_bank_defect | PASS | $0.0086 |
| f2af | f2af-arc192_e-F2-at-fail-s2108 | arc192_e@2108 | F2-at-fail | missing_bank | A6_missing_bank_defect | PASS | $0.0151 |

## Pairing & Non-Triggered C-Reproduction Audit

All 326 checked runs passed prefix/trigger-hash pairing and non-triggered exact-C reproduction invariants (**0 flags**).
