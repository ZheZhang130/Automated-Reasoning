# FG2 Economics & Latency Summary

Batches: `fg2:pc, fg2:g2a, fg2:f2s1, fg2:f2bp, fg2:f2af, fg2:f2afl, fg2:pg, fg2:pc2, fg2:pf` | Amortization denominator: **3 seeds**.

> Costs are token-derived standard USD resolved from ledger rows when matched (not invoices). Replays count **$0.00 new spend** while retaining historical authoring/call cost in Cold & Amortized economic $/attempt so cache hits never make an arm appear artificially cheaper. Gross and net latencies are computed **per run first**, then summarized (never summed medians).

## Per-Arm Cost & Request Summary

| Arm | Runs (eval) | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Cold req/att | Mid-run req/att | Cache/Fresh | New $ (mid/spec) | Replay hist $ | Unsucc. calls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C | 30 (30) | 25 | $0.0097 | $0.0032 | $0.0116 | $0.0039 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| C2-direct [g2a] | 11 (11) | 5 | $0.0110 | $0.0037 | $0.0242 | $0.0081 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| C2-direct [pc2] | 30 (30) | 20 | $0.0086 | $0.0029 | $0.0129 | $0.0043 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| C2-refined | 11 (11) | 5 | $0.0262 | $0.0087 | $0.0576 | $0.0192 | 2.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| F2-at-fail [f2af, D2 bank] | 3 (3) | 1 | $0.0679 | $0.0326 | $0.2037 | $0.0979 | 3.00 | 1.00 | 0/3 | $0.0450 | $0.1015 | 0 |
| F2-at-fail [f2afl, lean lazy] | 11 (11) | 8 | $0.0400 | $0.0221 | $0.0550 | $0.0304 | 3.00 | 1.00 | 0/11 | $0.2826 | $0.0118 | 0 |
| F2-at-fail-public | 11 (11) | 9 | $0.0262 | $0.0174 | $0.0320 | $0.0212 | 2.00 | 1.00 | 0/11 | $0.1423 | $0.0000 | 0 |
| F2-blind | 13 (13) | 11 | $0.0504 | $0.0217 | $0.0596 | $0.0257 | 2.62 | 0.62 | 0/8 | $0.0961 | $0.4024 | 0 |
| F2-blind-pass [f2bp] | 13 (13) | 8 | $0.0243 | $0.0162 | $0.0394 | $0.0264 | 2.00 | 1.00 | 0/13 | $0.1586 | $0.0000 | 0 |
| F2-blind-pass [pf] | 25 (25) | 23 | $0.0235 | $0.0170 | $0.0256 | $0.0185 | 2.00 | 1.00 | 0/25 | $0.3437 | $0.0000 | 0 |
| F2-example | 13 (13) | 12 | $0.0500 | $0.0213 | $0.0542 | $0.0231 | 2.62 | 0.62 | 0/8 | $0.0907 | $0.4024 | 0 |
| F2-oracle-replan | 14 (14) | 12 | $0.0556 | $0.0241 | $0.0649 | $0.0281 | 2.64 | 0.64 | 0/9 | $0.1172 | $0.4399 | 0 |
| F2-replan [f2s1, D2 bank] | 13 (13) | 11 | $0.0504 | $0.0217 | $0.0596 | $0.0257 | 2.62 | 0.62 | 0/8 | $0.0958 | $0.4024 | 0 |
| F2-replan [pf, lean lazy] | 25 (25) | 25 | $0.0262 | $0.0104 | $0.0262 | $0.0104 | 2.20 | 0.20 | 0/5 | $0.2183 | $0.1921 | 0 |
| F2-sham | 13 (13) | 5 | $0.0430 | $0.0143 | $0.1119 | $0.0373 | 2.00 | 0.00 | 0/0 | $0.0000 | $0.4024 | 0 |
| G2-refresh [g2a] | 11 (11) | 7 | $0.0253 | $0.0157 | $0.0397 | $0.0246 | 2.00 | 1.00 | 0/11 | $0.1196 | $0.0000 | 0 |
| G2-refresh [pg] | 15 (15) | 12 | $0.0222 | $0.0149 | $0.0277 | $0.0187 | 2.00 | 1.00 | 8/7 | $0.0816 | $0.0885 | 0 |
| G2-replan [g2a] | 11 (11) | 8 | $0.0284 | $0.0188 | $0.0391 | $0.0259 | 2.00 | 1.00 | 0/11 | $0.1543 | $0.0000 | 0 |
| G2-replan [pg] | 15 (15) | 15 | $0.0246 | $0.0174 | $0.0246 | $0.0174 | 2.00 | 1.00 | 0/15 | $0.2063 | $0.0000 | 0 |
| G2-sham [g2a] | 11 (11) | 2 | $0.0144 | $0.0048 | $0.0792 | $0.0264 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| G2-sham [pg] | 15 (15) | 9 | $0.0109 | $0.0036 | $0.0181 | $0.0060 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |

## Pilot Full-Population Economics (30 States Joined to `pc`)

> Joins each pilot arm (`pg`, `pc2`, `pf`) to all 30 `pc` states (non-triggered states are live C by construction). **Actual 3-seed spend** charges each task-level artifact once across the 3-seed pilot (plus any failed AST-error spec call) plus all mid-run calls; **Mechanical 3-seed** applies per-run `upfront / 3 + midrun` (where non-triggered C runs pay `$0` spec share).

| Arm | Trig Runs | Passes | Cold $/att | Cold $/pass | Actual 3-seed $/att | Actual 3-seed $/pass | Mech. 3-seed $/att | Mech. 3-seed $/pass | Alt. Task-Reuse $/att (pass) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C (pc) | 30/30 | 25/30 | $0.0097 | $0.0116 | $0.0032 | $0.0039 | $0.0032 | $0.0039 | - |
| C2-direct (pc2) | 30/30 | 20/30 | $0.0086 | $0.0129 | $0.0029 | $0.0043 | $0.0029 | $0.0043 | - |
| G2-replan (pg) | 15/30 | 30/30 | $0.0166 | $0.0166 | $0.0101 | $0.0101 | $0.0101 | $0.0101 | - |
| G2-refresh (pg) | 15/30 | 27/30 | $0.0154 | $0.0171 | $0.0089 | $0.0099 | $0.0089 | $0.0099 | $0.0060 ($0.0066) |
| G2-sham (pg) | 15/30 | 24/30 | $0.0097 | $0.0121 | $0.0032 | $0.0040 | $0.0032 | $0.0040 | - |
| F2-replan (pf) | 25/30 | 25/30 | $0.0234 | $0.0281 | $0.0105 | $0.0126 | $0.0092 | $0.0111 | - |
| F2-blind-pass (pf) | 25/30 | 23/30 | $0.0212 | $0.0276 | $0.0147 | $0.0192 | $0.0147 | $0.0192 | - |

### Pilot `F2-replan` Per-State Cost Calculation & Amortization Policy Comparison

Components across the 30-state pilot: 10 `plan-v1`s **$0.097014** + 10 compiled `F2-spec-prop-v1`s **$0.138664** + 1 AST-error `F2-spec-prop-v1` (`abc385_e@2108`) **$0.014908** + 5 `F2-replan-v2` augmentations **$0.064722**.

| Policy / Amortization Assumption | Total USD (30 states) | $/attempt (`/30`) | $/pass (`/25`) |
| --- | --- | --- | --- |
| Cold single-attempt (incl. `abc385_e@2108` AST-error spec) | $0.701414 | $0.02338 | $0.02806 |
| Cold single-attempt (excl. `abc385_e@2108` AST-error spec) | $0.686506 | $0.02288 | $0.02746 |
| Actual 3-seed population spend (incl. 11th AST-error spec) | $0.315308 | $0.01051 | $0.01261 |
| Actual 3-seed population spend (excl. 11th AST-error spec) | $0.300400 | $0.01001 | $0.01202 |
| Mechanical per-run `upfront/3 + mid` (incl. `@2108` AST-error spec) | $0.276950 | $0.00923 | $0.01108 |
| Mechanical per-run `upfront/3 + mid` (excl. `@2108` AST-error spec) | $0.271981 | $0.00907 | $0.01088 |

| State | Source | Spec Status | Pass | Plan $ | Compiled Spec $ | Failed Spec $ | Mid-Run $ | Cold $ | Mech. Amort $ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abc376_a@2108 | pf | authored_lazy | PASS | $0.004700 | $0.013424 | $0.000000 | $0.000000 | $0.018124 | $0.006041 |
| abc376_a@2109 | pf | reused | PASS | $0.004700 | $0.013424 | $0.000000 | $0.000000 | $0.018124 | $0.006041 |
| abc376_a@2110 | pf | reused | PASS | $0.004700 | $0.013424 | $0.000000 | $0.000000 | $0.018124 | $0.006041 |
| abc376_c@2108 | pf | authored_lazy | PASS | $0.008212 | $0.014696 | $0.000000 | $0.000000 | $0.022908 | $0.007636 |
| abc376_c@2109 | pf | reused | PASS | $0.008212 | $0.014696 | $0.000000 | $0.000000 | $0.022908 | $0.007636 |
| abc376_c@2110 | pc(C) | no_public_pass_C | FAIL | $0.008212 | $0.000000 | $0.000000 | $0.000000 | $0.008212 | $0.002737 |
| abc379_c@2108 | pc(C) | no_public_pass_C | FAIL | $0.008290 | $0.000000 | $0.000000 | $0.000000 | $0.008290 | $0.002763 |
| abc379_c@2109 | pc(C) | no_public_pass_C | FAIL | $0.008290 | $0.000000 | $0.000000 | $0.000000 | $0.008290 | $0.002763 |
| abc379_c@2110 | pf | authored_lazy | PASS | $0.008290 | $0.013954 | $0.000000 | $0.000000 | $0.022244 | $0.007415 |
| abc380_f@2108 | pc(C) | no_public_pass_C | FAIL | $0.011330 | $0.000000 | $0.000000 | $0.000000 | $0.011330 | $0.003777 |
| abc380_f@2109 | pf | authored_lazy | PASS | $0.011330 | $0.013564 | $0.000000 | $0.000000 | $0.024894 | $0.008298 |
| abc380_f@2110 | pf | reused | PASS | $0.011330 | $0.013564 | $0.000000 | $0.000000 | $0.024894 | $0.008298 |
| abc380_g@2108 | pf | authored_lazy | PASS | $0.010610 | $0.015514 | $0.000000 | $0.000000 | $0.026124 | $0.008708 |
| abc380_g@2109 | pf | reused | PASS | $0.010610 | $0.015514 | $0.000000 | $0.000000 | $0.026124 | $0.008708 |
| abc380_g@2110 | pc(C) | no_public_pass_C | FAIL | $0.010610 | $0.000000 | $0.000000 | $0.000000 | $0.010610 | $0.003537 |
| abc382_f@2108 | pf | authored_lazy | PASS | $0.012568 | $0.017082 | $0.000000 | $0.000000 | $0.029650 | $0.009883 |
| abc382_f@2109 | pf | reused | PASS | $0.012568 | $0.017082 | $0.000000 | $0.000000 | $0.029650 | $0.009883 |
| abc382_f@2110 | pf | reused | PASS | $0.012568 | $0.017082 | $0.000000 | $0.000000 | $0.029650 | $0.009883 |
| abc383_d@2108 | pf | authored_lazy | PASS | $0.010822 | $0.009486 | $0.000000 | $0.012440 | $0.032748 | $0.019209 |
| abc383_d@2109 | pf | reused | PASS | $0.010822 | $0.009486 | $0.000000 | $0.016650 | $0.036958 | $0.023419 |
| abc383_d@2110 | pf | reused | PASS | $0.010822 | $0.009486 | $0.000000 | $0.012802 | $0.033110 | $0.019571 |
| abc384_b@2108 | pf | authored_lazy | PASS | $0.006004 | $0.014188 | $0.000000 | $0.000000 | $0.020192 | $0.006731 |
| abc384_b@2109 | pf | reused | PASS | $0.006004 | $0.014188 | $0.000000 | $0.000000 | $0.020192 | $0.006731 |
| abc384_b@2110 | pf | reused | PASS | $0.006004 | $0.014188 | $0.000000 | $0.000000 | $0.020192 | $0.006731 |
| abc385_e@2108 | pf | ast_error_spec | PASS | $0.008814 | $0.000000 | $0.014908 | $0.000000 | $0.023722 | $0.007907 |
| abc385_e@2109 | pf | authored_lazy | PASS | $0.008814 | $0.013568 | $0.000000 | $0.011036 | $0.033418 | $0.018497 |
| abc385_e@2110 | pf | reused | PASS | $0.008814 | $0.013568 | $0.000000 | $0.011794 | $0.034176 | $0.019255 |
| arc186_a@2108 | pf | authored_lazy | PASS | $0.015664 | $0.013188 | $0.000000 | $0.000000 | $0.028852 | $0.009617 |
| arc186_a@2109 | pf | reused | PASS | $0.015664 | $0.013188 | $0.000000 | $0.000000 | $0.028852 | $0.009617 |
| arc186_a@2110 | pf | reused | PASS | $0.015664 | $0.013188 | $0.000000 | $0.000000 | $0.028852 | $0.009617 |

## Excluded Invalid Runs (Omitted from Efficacy Aggregates; Costs Retained in Ledger)

| Batch | Run ID | Arm | Spec Source | Exclusion Reason | Mid/Spec New $ (in ledger) |
| --- | --- | --- | --- | --- | --- |
| f2af | f2af-abc399_b-F2-at-fail-s2108 | F2-at-fail | missing_bank | A6_missing_bank_defect | $0.0086 |
| f2af | f2af-arc192_e-F2-at-fail-s2108 | F2-at-fail | missing_bank | A6_missing_bank_defect | $0.0151 |

## Per-Arm End-to-End Gross & Net Latency (Per-Run Medians / Means)

| Arm | Runs | Median gross run s (mean) | Median gross cold s (mean) | Median local net s (mean) | Med live wait s | Med replay wait s | Med gate s | Med spec s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C | 30 | 44.3 (66.4) | 71.6 (93.6) | 44.3 (66.4) | 0.0 | 0.0 | 0.0 | 0.0 |
| C2-direct [g2a] | 11 | 55.7 (89.4) | 90.0 (111.1) | 55.7 (89.4) | 0.0 | 0.0 | 0.0 | 0.0 |
| C2-direct [pc2] | 30 | 44.4 (70.0) | 55.1 (81.6) | 44.4 (70.0) | 0.0 | 0.0 | 0.0 | 0.0 |
| C2-refined | 11 | 59.6 (98.4) | 112.1 (140.7) | 59.6 (98.4) | 0.0 | 0.0 | 0.0 | 0.0 |
| F2-at-fail [f2af, D2 bank] | 3 | 83.3 (75.8) | 142.9 (147.2) | 70.3 (62.9) | 9.3 | 0.0 | 2.8 | 0.0 |
| F2-at-fail [f2afl, lean lazy] | 11 | 74.9 (97.9) | 88.8 (117.5) | 44.9 (69.5) | 7.6 | 0.0 | 2.5 | 18.6 |
| F2-at-fail-public | 11 | 54.5 (65.0) | 71.9 (83.6) | 44.9 (56.5) | 9.4 | 0.0 | 0.0 | 0.0 |
| F2-blind | 13 | 44.5 (64.1) | 93.8 (120.8) | 33.4 (54.8) | 6.8 | 0.0 | 2.8 | 0.0 |
| F2-blind-pass [f2bp] | 13 | 74.9 (89.7) | 92.1 (106.7) | 67.4 (79.4) | 11.6 | 0.0 | 0.0 | 0.0 |
| F2-blind-pass [pf] | 25 | 61.1 (80.6) | 91.8 (108.1) | 50.1 (67.7) | 11.1 | 0.0 | 0.0 | 0.0 |
| F2-example | 13 | 50.7 (57.4) | 94.0 (114.1) | 34.7 (48.8) | 5.2 | 0.0 | 2.6 | 0.0 |
| F2-oracle-replan | 14 | 49.1 (73.1) | 98.7 (138.2) | 42.9 (64.0) | 6.5 | 0.0 | 1.9 | 0.0 |
| F2-replan [f2s1, D2 bank] | 13 | 45.7 (60.9) | 94.0 (117.6) | 34.0 (52.4) | 7.0 | 0.0 | 2.7 | 0.0 |
| F2-replan [pf, lean lazy] | 25 | 48.5 (65.5) | 81.7 (101.2) | 29.5 (51.9) | 0.0 | 0.0 | 2.3 | 0.0 |
| F2-sham | 13 | 36.9 (49.9) | 93.8 (106.6) | 32.5 (46.9) | 0.0 | 0.0 | 2.7 | 0.0 |
| G2-refresh [g2a] | 11 | 58.5 (93.4) | 73.1 (113.7) | 42.3 (79.2) | 17.0 | 0.0 | 0.0 | 0.0 |
| G2-refresh [pg] | 15 | 55.3 (67.1) | 90.8 (97.6) | 51.7 (61.5) | 0.0 | 0.0 | 0.0 | 0.0 |
| G2-replan [g2a] | 11 | 52.3 (86.2) | 71.3 (106.6) | 42.9 (77.2) | 8.3 | 0.0 | 0.0 | 0.0 |
| G2-replan [pg] | 15 | 51.8 (58.0) | 85.3 (88.6) | 45.8 (50.6) | 7.2 | 0.0 | 0.0 | 0.0 |
| G2-sham [g2a] | 11 | 104.7 (119.3) | 130.7 (139.6) | 104.7 (119.3) | 0.0 | 0.0 | 0.0 | 0.0 |
| G2-sham [pg] | 15 | 83.0 (97.9) | 113.4 (128.4) | 83.0 (97.9) | 0.0 | 0.0 | 0.0 | 0.0 |

## Historical Context Only (Unmatched Cohort — `fg/docs/03_RESULTS.md` §5)

> **Not matched to FG2 dev or pilot states.** Official B and C figures come from `final-main` (60 tasks × 3 seeds = 180 attempts, same frontier model `gpt-6.2-sol`) and are shown solely for scale context.

| Reference | Cohort | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Req/att | Med gross cold s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Official B (final-main, historical/unmatched) | final-main (60 tasks x 3 seeds = 180; cached prompt prefix) | 174/180 (174/174 excl. two judge-artifact tasks) | $0.0103 | $0.0103 | $0.0106 | $0.0106 | 3.17 | 12.0 |
| Official C (final-main, historical/unmatched) | final-main (60 tasks x 3 seeds = 180) | 129/180 | $0.0095 | $0.0032 | $0.0133 | $0.0044 | 1.00 | - |

## FG2 Paid-API Ledger Reconciliation (`api-ledger-fg2.json`)

Requests: **209/250** (completed: 209, unsuccessful/pending: 0) | Standard USD: **$2.6110** | Conservative USD: **$15.6657 / $25.0** (unsuccessful reservation held: $0.0000).

| Purpose | Arm / Kind | Prompt ID | Total | Completed | Unsuccessful | Standard USD | Conservative USD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| - | F2-at-fail-public-v2 | F2-at-fail-public-v2 | 12 | 12 | 0 | $0.1562 | $0.9372 |
| - | F2-at-fail-v2 | F2-at-fail-v2 | 16 | 16 | 0 | $0.2133 | $1.2799 |
| - | F2-blind-v2 | F2-blind-v2 | 46 | 46 | 0 | $0.5984 | $3.5901 |
| - | F2-example-v2 | F2-example-v2 | 8 | 8 | 0 | $0.0907 | $0.5443 |
| - | F2-oracle-replan-v2 | F2-oracle-replan-v2 | 9 | 9 | 0 | $0.1172 | $0.7033 |
| - | F2-replan-v2 | F2-replan-v2 | 13 | 13 | 0 | $0.1605 | $0.9632 |
| - | f2-spec-property | F2-spec-prop-v1 | 21 | 21 | 0 | $0.2915 | $1.7489 |
| fg2-c2-dev | C2-direct | C2-direct-v1 | 10 | 10 | 0 | $0.1153 | $0.6920 |
| fg2-c2-dev | C2-refined | C2-refined-v1 | 10 | 10 | 0 | $0.1228 | $0.7367 |
| fg2-c2-pilot | C2-direct | C2-direct-v1 | 10 | 10 | 0 | $0.0862 | $0.5170 |
| fg2-g2a | G2-refresh | G2-refresh-v1 | 11 | 11 | 0 | $0.1196 | $0.7173 |
| fg2-g2a | G2-replan | G2-replan-v1 | 11 | 11 | 0 | $0.1544 | $0.9261 |
| fg2-pg | G2-refresh | G2-refresh-v1 | 7 | 7 | 0 | $0.0816 | $0.4896 |
| fg2-pg | G2-replan | G2-replan-v1 | 15 | 15 | 0 | $0.2063 | $1.2380 |
| fg2-pilot-plan-v1 | plan | plan-v1 | 10 | 10 | 0 | $0.0970 | $0.5821 |
