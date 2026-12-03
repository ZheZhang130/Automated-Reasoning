# FG2 Economics & Latency Summary

Batches: `fg2:pc, fg2:g2a, fg2:f2s1, fg2:f2bp, fg2:f2af, fg2:f2afl, fg2:pg, fg2:pc2, fg2:pf` | Amortization denominator: **3 seeds**.

> Costs are token-derived standard USD resolved from ledger rows when matched (not invoices). Replays count **$0.00 new spend** while retaining historical authoring/call cost in Cold & Amortized economic $/attempt so cache hits never make an arm appear artificially cheaper. Gross and net latencies are computed **per run first**, then summarized (never summed medians).

## Per-Arm Cost & Request Summary

| Arm | Runs (eval) | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Cold req/att | Mid-run req/att | Cache/Fresh | New $ (mid/spec) | Replay hist $ | Unsucc. calls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C | 30 (30) | 25 | $0.0097 | $0.0032 | $0.0116 | $0.0039 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| C2-direct | 41 (41) | 25 | $0.0093 | $0.0031 | $0.0152 | $0.0051 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| C2-refined | 11 (11) | 5 | $0.0262 | $0.0087 | $0.0576 | $0.0192 | 2.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |
| F2-at-fail | 16 (16) | 11 | $0.0422 | $0.0230 | $0.0614 | $0.0334 | 2.81 | 1.00 | 0/16 | $0.3337 | $0.1134 | 0 |
| F2-at-fail-public | 11 (11) | 9 | $0.0262 | $0.0174 | $0.0320 | $0.0212 | 2.00 | 1.00 | 0/11 | $0.1423 | $0.0000 | 0 |
| F2-blind | 13 (13) | 11 | $0.0504 | $0.0217 | $0.0596 | $0.0257 | 2.62 | 0.62 | 0/8 | $0.0961 | $0.4024 | 0 |
| F2-blind-pass | 38 (38) | 31 | $0.0238 | $0.0167 | $0.0291 | $0.0205 | 2.00 | 1.00 | 0/38 | $0.5023 | $0.0000 | 0 |
| F2-example | 13 (13) | 12 | $0.0500 | $0.0213 | $0.0542 | $0.0231 | 2.62 | 0.62 | 0/8 | $0.0907 | $0.4024 | 0 |
| F2-oracle-replan | 14 (14) | 12 | $0.0556 | $0.0241 | $0.0649 | $0.0281 | 2.64 | 0.64 | 0/9 | $0.1172 | $0.4399 | 0 |
| F2-replan | 38 (38) | 36 | $0.0341 | $0.0142 | $0.0360 | $0.0150 | 2.32 | 0.34 | 0/13 | $0.2992 | $0.5945 | 0 |
| F2-sham | 13 (13) | 5 | $0.0430 | $0.0143 | $0.1119 | $0.0373 | 2.00 | 0.00 | 0/0 | $0.0000 | $0.4024 | 0 |
| G2-refresh | 26 (26) | 19 | $0.0235 | $0.0153 | $0.0321 | $0.0209 | 2.00 | 1.00 | 8/18 | $0.2011 | $0.0885 | 0 |
| G2-replan | 26 (26) | 23 | $0.0262 | $0.0180 | $0.0296 | $0.0203 | 2.00 | 1.00 | 0/26 | $0.3607 | $0.0000 | 0 |
| G2-sham | 26 (26) | 11 | $0.0123 | $0.0041 | $0.0292 | $0.0097 | 1.00 | 0.00 | 0/0 | $0.0000 | $0.0000 | 0 |

## Per-Arm End-to-End Gross & Net Latency (Per-Run Medians / Means)

| Arm | Runs | Median gross run s (mean) | Median gross cold s (mean) | Median local net s (mean) | Med live wait s | Med replay wait s | Med gate s | Med spec s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C | 30 | 44.3 (66.4) | 71.6 (93.6) | 44.3 (66.4) | 0.0 | 0.0 | 0.0 | 0.0 |
| C2-direct | 41 | 47.4 (75.2) | 55.2 (89.6) | 47.4 (75.2) | 0.0 | 0.0 | 0.0 | 0.0 |
| C2-refined | 11 | 59.6 (98.4) | 112.1 (140.7) | 59.6 (98.4) | 0.0 | 0.0 | 0.0 | 0.0 |
| F2-at-fail | 16 | 73.2 (85.7) | 91.4 (114.8) | 44.5 (62.9) | 8.4 | 0.0 | 2.5 | 17.6 |
| F2-at-fail-public | 11 | 54.5 (65.0) | 71.9 (83.6) | 44.9 (56.5) | 9.4 | 0.0 | 0.0 | 0.0 |
| F2-blind | 13 | 44.5 (64.1) | 93.8 (120.8) | 33.4 (54.8) | 6.8 | 0.0 | 2.8 | 0.0 |
| F2-blind-pass | 38 | 67.9 (83.7) | 92.0 (107.6) | 54.8 (71.7) | 11.3 | 0.0 | 0.0 | 0.0 |
| F2-example | 13 | 50.7 (57.4) | 94.0 (114.1) | 34.7 (48.8) | 5.2 | 0.0 | 2.6 | 0.0 |
| F2-oracle-replan | 14 | 49.1 (73.1) | 98.7 (138.2) | 42.9 (64.0) | 6.5 | 0.0 | 1.9 | 0.0 |
| F2-replan | 38 | 48.0 (63.9) | 88.3 (106.8) | 31.7 (52.1) | 0.0 | 0.0 | 2.5 | 0.0 |
| F2-sham | 13 | 36.9 (49.9) | 93.8 (106.6) | 32.5 (46.9) | 0.0 | 0.0 | 2.7 | 0.0 |
| G2-refresh | 26 | 58.0 (78.2) | 83.9 (104.4) | 48.2 (69.0) | 8.8 | 0.0 | 0.0 | 0.0 |
| G2-replan | 26 | 52.1 (70.0) | 83.4 (96.2) | 43.6 (61.9) | 7.4 | 0.0 | 0.0 | 0.0 |
| G2-sham | 26 | 92.6 (106.9) | 124.9 (133.2) | 92.6 (106.9) | 0.0 | 0.0 | 0.0 | 0.0 |

## Historical Context Only (Unmatched Cohort — `fg/docs/03_RESULTS.md` §5)

> **Not matched to FG2 dev or pilot states.** Official B and C figures come from `final-main` (60 tasks × 3 seeds = 180 attempts, same frontier model `gpt-6.2-sol`) and are shown solely for scale context.

| Reference | Cohort | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Req/att | Med gross cold s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Official B (final-main, historical/unmatched) | final-main (60 tasks x 3 seeds = 180; cached prompt prefix) | 174/180 (174/174 excl. 2 judge artifacts) | $0.0103 | $0.0103 | $0.0106 | $0.0106 | 3.17 | 12.0 |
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
