# FG2 Matched Results Report

Batches: `fg1:f1, fg1:f2, fg1:fext, fg1:g1, fg1:g1r, fg1:gext, fg1:gsafe, fg1:probe-r0, fg2:f2s1, fg2:g2a` | Total runs: **226** (evaluated: 226, unevaluated: 0).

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

### Per-State Rows

| State | Role | Live C | F2-replan | F2-oracle-replan | F2-example | F2-blind | F2-sham | F-property | F-oracle | F-stress | F-sham | F-property-v2 | F-sham-v2 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abc391_d@2109 | fail | 30/40 | PASS [RET,IMP,POST-4] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-4] | PASS [RET,IMP,POST-4] | 30/40 [POST-4] | 30/40 [POST-4] | 30/40 [oracle_mismatch] | 30/40 [notrig] | 30/40 [POST-4] | · | · |
| abc391_d@2111 | fail | 30/40 | PASS [RET,IMP,POST-4] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-4] | PASS [RET,IMP,POST-4] | 30/40 [POST-4] | 30/40 [POST-4] | 25/40 (-5) [oracle_mismatch] | 30/40 [notrig] | 30/40 [POST-4] | 30/40 [POST-4] | 30/40 [POST-4] |
| abc394_f@2108 | fail | 34/40 | PASS [RET,IMP,POST-2] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | PASS [RET,IMP,POST-2] | 34/40 [POST-2] | 38/40 (+4) [POST-2] | 34/40 [oracle_mismatch] | 34/40 [notrig] | 34/40 [POST-2] | · | · |
| abc394_f@2110 | fail | 36/40 | 36/40 [RET,IMP,POST-2] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | 26/40 (-10) [RET,IMP,POST-2] | 36/40 [POST-2] | 36/40 [POST-2] | PASS [oracle_mismatch] | 36/40 [notrig] | 36/40 [POST-2] | · | · |
| abc394_f@2111 | fail | 34/40 | 38/40 (+4) [RET,IMP,POST-2] | 36/40 (+2) [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-2] | PASS [RET,IMP,POST-2] | 34/40 [POST-2] | 37/40 (+3) [POST-2] | 38/40 (+4) [oracle_mismatch] | 34/40 [notrig] | 34/40 [POST-2] | 37/40 (+3) [POST-2] | 34/40 [POST-2] |
| abc397_b@2109 | fail | 8/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-3] | PASS [RET,IMP,POST-3] | 8/40 [POST-3] | PASS [POST-3] | PASS [oracle_mismatch] | 8/40 [notrig] | 8/40 [POST-3] | · | · |
| abc397_b@2113 | fail | 8/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | PASS [RET,IMP,POST-3] | PASS [RET,IMP,POST-3] | 8/40 [POST-3] | 8/40 [POST-3] | PASS [oracle_mismatch] | 8/40 [notrig] | 8/40 [POST-3] | 8/40 [POST-3] | 8/40 [POST-3] |
| abc398_g@2110 | fail | 30/40 | PASS [RET,IMP,POST-3] | PASS [RET,IMP,oracle_mismatch] | 39/40 (+9) [RET,IMP,POST-3] | 30/40 [RET,IMP,POST-3] | 30/40 [POST-3] | 30/40 [POST-3] | 31/40 (+1) [oracle_mismatch] | 30/40 [notrig] | 30/40 [POST-3] | · | · |
| arc191_d@2109 | fail | 37/40 | · | 39/40 (+2) [RET,IMP,oracle_mismatch] | · | · | · | · | 37/40 [oracle_mismatch] | · | · | · | · |
| abc387_f@2110 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · |
| abc391_d@2108 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · |
| abc391_d@2113 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · |
| abc397_b@2112 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · |
| arc191_a@2108 | safe | PASS | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | PASS [notrig] | · | · | · | · | · |

## Pairing & Non-Triggered C-Reproduction Audit

All 191 checked runs passed prefix/trigger-hash pairing and non-triggered exact-C reproduction invariants (**0 flags**).
