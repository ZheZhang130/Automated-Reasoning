# FG3 pilot (13 tasks x 3 seeds; dry run of the benchmark analysis): pilot-c, pilot-b, pilot-gr, pilot-gc, pilot-gv1, pilot-fv, pilot-fa

Unit of inference = task (per-task mean over paired seeds). CIs: stratified task-cluster percentile bootstrap (10000 resamples); p: sign-flip permutation on per-task differences; Holm over the primary family ['F-C', 'G-C'] at α = 0.05. Secondary contrasts are descriptive (unadjusted).

**130 cells carried forward from matched C (historical smoke only; not allowed by the FG3 protocol).**

## Completeness and rates

| arm | cells | evaluated | infra (ledger-refused) | integrity failed | missing vs grid | tasks | attempt pass | task-mean pass | pass@1 | pass@2 | pass@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B | 39 | 39 | 0 (0) | 0 | 0 | 13 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| C | 39 | 39 | 0 (0) | 0 | 0 | 13 | 0.667 | 0.667 | 0.667 | 0.718 | 0.769 |
| F | 39 | 39 | 0 (0) | 0 | 0 | 13 | 0.667 | 0.667 | 0.667 | 0.718 | 0.769 |
| Faudit | 39 | 39 | 0 (0) | 0 | 0 | 13 | 0.769 | 0.769 | 0.769 | 0.872 | 0.923 |
| G | 39 | 39 | 0 (0) | 0 | 0 | 13 | 0.897 | 0.897 | 0.897 | 0.974 | 1.000 |
| Gcode | 39 | 39 | 0 (0) | 0 | 0 | 13 | 0.923 | 0.923 | 0.923 | 0.974 | 1.000 |
| Grefresh | 39 | 39 | 1 (0) | 1 | 0 | 13 | 0.667 | 0.667 | 0.667 | 0.718 | 0.769 |
| Gv1 | 39 | 39 | 0 (0) | 0 | 0 | 13 | 0.872 | 0.872 | 0.872 | 0.923 | 0.923 |

## Primary contrasts (Holm)

| contrast | tasks | estimate | 95% CI | p (sign-flip) | method | p Holm | reject | X>Y / Y>X tasks | MDE (80%, Holm step 1) | CI & test agree |
|---|---:|---:|---|---:|---|---:|---|---|---:|---|
| F-C | 13 | +0.000 | [+0.000, +0.000] | 1.0000 | exact | 1.0000 | False | 0/0 | 0.000 | True |
| G-C | 13 | +0.231 | [+0.077, +0.436] | 0.0625 | exact | 0.1250 | False | 5/0 | 0.288 | False |

A primary claim needs the Holm-adjusted sign-flip rejection; when the bootstrap CI and the test disagree (few discordant tasks), the result is reported as not demonstrated.

### By difficulty (primary)

* F-C: easy: +0.000 (2 tasks; X 1.000 vs Y 1.000); hard: +0.000 (6 tasks; X 0.444 vs Y 0.444); medium: +0.000 (5 tasks; X 0.800 vs Y 0.800)
* G-C: easy: +0.000 (2 tasks; X 1.000 vs Y 1.000); hard: +0.333 (6 tasks; X 0.778 vs Y 0.444); medium: +0.200 (5 tasks; X 1.000 vs Y 0.800)

## Secondary contrasts (descriptive)

| contrast | tasks | estimate | 95% CI | p (unadjusted) |
|---|---:|---:|---|---:|
| B-C | 13 | +0.333 | [+0.128, +0.538] | 0.0625 |
| Faudit-C | 13 | +0.103 | [+0.000, +0.205] | 0.5000 |
| Gcode-C | 13 | +0.256 | [+0.077, +0.462] | 0.0625 |
| Grefresh-C | 13 | +0.000 | [+0.000, +0.000] | 1.0000 |
| Gv1-C | 13 | +0.205 | [+0.051, +0.385] | 0.1250 |
| B-F | 13 | +0.333 | [+0.128, +0.538] | 0.0625 |
| B-G | 13 | +0.103 | [+0.026, +0.205] | 0.2500 |
| F-G | 13 | -0.231 | [-0.436, -0.077] | 0.0625 |
| gap_closed_F = (X−C)/(B−C) | 13 | 0.000 | [0.000, 0.000] | undefined resamples 1 |
| gap_closed_G = (X−C)/(B−C) | 13 | 0.692 | [0.400, 0.929] | undefined resamples 1 |

## Sensitivity

* F-C: no judge-flagged tasks supplied (sensitivity = primary)
* F-C excluding infra attempts: +0.000 [+0.000, +0.000]
* F-C excluding integrity-failed (task, seed) pairs: +0.000 [+0.000, +0.000], p 1.0000 (13 tasks)
* G-C: no judge-flagged tasks supplied (sensitivity = primary)
* G-C excluding infra attempts: +0.231 [+0.077, +0.436]
* G-C excluding integrity-failed (task, seed) pairs: +0.231 [+0.077, +0.436], p 0.0625 (13 tasks)

## Integrity (matched-state pairing, eval binding, ledger refusals)

Policy: primary = all cells (ITT); integrity-failed (task, seed) pairs excluded from both arms in the sensitivity excluding_integrity_failures. Integrity-failed cells: 1.

* Grefresh: `lcb-atcoder-arc182_e@2109: nondelivered_differs_from_C:replies,exit`

## Rescues / regressions / reach vs matched C (attempt level)

| arm | attempts | rescues / C-fail | regressions / C-pass | rescue tasks | regression tasks | reach | delivered | abstained | conversion (trig C-fail) | harm (trig C-pass) | carried fwd |
|---|---:|---|---|---:|---:|---|---:|---:|---|---|---:|
| B-vs-C | 39 | 13/13 | 0/26 | 5 | 0 | 0 (0.000) | 0 | 0 | 0/0 | 0/0 | 0 |
| F-vs-C | 39 | 0/13 | 0/26 | 0 | 0 | 0 (0.000) | 0 | 0 | 0/0 | 0/0 | 9 |
| Faudit-vs-C | 39 | 4/13 | 0/26 | 2 | 0 | 30 (0.769) | 4 | 26 | 4/4 | 0/26 | 9 |
| G-vs-C | 39 | 9/13 | 0/26 | 5 | 0 | 11 (0.282) | 11 | 0 | 9/11 | 0/0 | 28 |
| Gcode-vs-C | 39 | 10/13 | 0/26 | 5 | 0 | 11 (0.282) | 11 | 0 | 10/11 | 0/0 | 28 |
| Grefresh-vs-C | 39 | 0/13 | 0/26 | 0 | 0 | 11 (0.282) | 0 | 11 | 0/11 | 0/0 | 28 |
| Gv1-vs-C | 39 | 8/13 | 0/26 | 4 | 0 | 11 (0.282) | 11 | 0 | 8/11 | 0/0 | 28 |

## Economics and latency (failed calls included; carried-forward cells excluded)

| arm | attempts | paid req (failed) | cache hits | tokens in/out | own actual $ | plan $ (shared) | spec $ | cold $/att | cold $/success | amortized $/att | amortized $/success | local net s | decode tok | gross med [IQR] s | p95 s | cold-latency med s |
|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| B | 39 | 118 (0) | 0 | 108886/14328 | 0.3611 | 0.0000 | 0.0000 | 0.00926 | 0.00926 | 0.00926 | 0.00926 | 467 | 0 | 10.8 [10.2, 15.2] | 20.3 | 10.8 |
| C | 39 | 0 (0) | 0 | 0/0 | 0.0000 | 0.1221 | 0.0000 | 0.00939 | 0.01408 | 0.00313 | 0.00469 | 2087 | 147221 | 16.1 [14.0, 87.4] | 191.9 | 26.7 |
| F | 30 | 0 (0) | 0 | 0/0 | 0.0000 | 0.1137 | 0.1625 | 0.02228 | 0.02571 | 0.00921 | 0.01063 | 736 | 36408 | 24.4 [17.3, 43.5] | 101.9 | 39.8 |
| Faudit | 30 | 30 (0) | 0 | 92638/5450 | 0.2398 | 0.1137 | 0.0000 | 0.01701 | 0.01701 | 0.01178 | 0.01178 | 735 | 37760 | 19.2 [17.2, 21.8] | 89.8 | 30.1 |
| G | 11 | 11 (0) | 0 | 44017/5110 | 0.1391 | 0.0567 | 0.0000 | 0.02448 | 0.02991 | 0.01781 | 0.02176 | 428 | 27633 | 33.9 [28.4, 57.0] | 91.9 | 51.8 |
| Gcode | 11 | 11 (0) | 0 | 39805/5788 | 0.1375 | 0.0567 | 0.0000 | 0.02433 | 0.02676 | 0.01766 | 0.01942 | 482 | 31584 | 43.8 [32.8, 82.0] | 108.7 | 65.2 |
| Grefresh | 11 | 11 (0) | 0 | 30724/3130 | 0.0927 | 0.0567 | 0.0000 | 0.02026 | - | 0.01359 | - | 1675 | 128509 | 157.4 [107.5, 194.7] | 240.1 | 178.8 |
| Gv1 | 11 | 11 (0) | 0 | 39432/4987 | 0.1287 | 0.0567 | 0.0000 | 0.02353 | 0.03235 | 0.01686 | 0.02318 | 510 | 34195 | 35.4 [28.4, 77.1] | 107.9 | 56.8 |

USD is token-derived at standard list prices (not invoices). Amortized = own fresh spend + per-task plan-v1 (shared by C/F/G, charged to each arm and shown separately) + per-task spec artifacts, over attempts. Local compute is not free: GPU seconds and decode tokens are reported; energy is not modelled here.

## Pareto / trade-off statements

A dominance claim requires every axis (accuracy, cold $/attempt, gross latency) to be CI-supported better (or exactly equal) for one arm; otherwise the statement is a trade-off or "no claim".

* **B vs C**: no dominance claim: B vs C supported only on latency_s better; inconclusive on accuracy, cost_usd — accuracy +0.333 [+0.128, +0.538]; cold $/att -0.00013 [-0.00113, +0.00107]; gross s -41.5 [-64.6, -18.6]
* **C vs B**: no dominance claim: C vs B supported only on latency_s worse; inconclusive on accuracy, cost_usd — accuracy -0.333 [-0.538, -0.128]; cold $/att +0.00013 [-0.00107, +0.00113]; gross s +41.5 [+18.6, +64.6]
* **F vs C**: no dominance claim: F vs C supported only on cost_usd worse; inconclusive on latency_s — accuracy +0.000 [+0.000, +0.000]; cold $/att +0.01354 [+0.01241, +0.01453]; gross s -5.1 [-18.3, +7.7]
* **F vs B**: no dominance claim: F vs B supported only on cost_usd worse, latency_s worse; inconclusive on accuracy — accuracy -0.333 [-0.538, -0.128]; cold $/att +0.01346 [+0.01214, +0.01472]; gross s +31.7 [+19.1, +48.9]
* **Faudit vs C**: trade-off: Faudit better on latency_s but worse on cost_usd (CI-supported) — accuracy +0.103 [+0.000, +0.205]; cold $/att +0.00870 [+0.00779, +0.00954]; gross s -15.8 [-31.1, -0.9]
* **Faudit vs B**: no dominance claim: Faudit vs B supported only on cost_usd worse, latency_s worse; inconclusive on accuracy — accuracy -0.231 [-0.410, -0.077]; cold $/att +0.00861 [+0.00708, +0.01008]; gross s +21.0 [+9.5, +38.4]
* **G vs C**: trade-off: G better on latency_s but worse on cost_usd (CI-supported) — accuracy +0.231 [+0.077, +0.436]; cold $/att +0.01267 [+0.01173, +0.01360]; gross s -65.0 [-96.2, -33.8]
* **G vs B**: no dominance claim: G vs B supported only on cost_usd worse, latency_s worse; inconclusive on accuracy — accuracy -0.103 [-0.205, -0.026]; cold $/att +0.01262 [+0.00961, +0.01493]; gross s +37.6 [+20.4, +54.7]
* **Gcode vs C**: trade-off: Gcode better on latency_s but worse on cost_usd (CI-supported) — accuracy +0.256 [+0.077, +0.462]; cold $/att +0.01274 [+0.01128, +0.01407]; gross s -53.8 [-86.9, -29.2]
* **Gcode vs B**: no dominance claim: Gcode vs B supported only on cost_usd worse, latency_s worse; inconclusive on accuracy — accuracy -0.077 [-0.179, +0.000]; cold $/att +0.01269 [+0.01011, +0.01527]; gross s +48.8 [+31.5, +60.9]
* **Grefresh vs C**: C Pareto-dominates Grefresh (all axes CI-supported) — accuracy +0.000 [+0.000, +0.000]; cold $/att +0.00852 [+0.00802, +0.00903]; gross s +51.2 [+23.5, +80.8]
* **Grefresh vs B**: no dominance claim: Grefresh vs B supported only on cost_usd worse, latency_s worse; inconclusive on accuracy — accuracy -0.333 [-0.538, -0.128]; cold $/att +0.00847 [+0.00567, +0.01035]; gross s +153.7 [+142.2, +163.7]
* **Gv1 vs C**: trade-off: Gv1 better on latency_s but worse on cost_usd (CI-supported) — accuracy +0.205 [+0.051, +0.385]; cold $/att +0.01198 [+0.01125, +0.01249]; gross s -57.9 [-86.0, -29.8]
* **Gv1 vs B**: no dominance claim: Gv1 vs B supported only on cost_usd worse, latency_s worse; inconclusive on accuracy — accuracy -0.128 [-0.282, -0.026]; cold $/att +0.01193 [+0.00986, +0.01357]; gross s +44.7 [+30.6, +59.8]
