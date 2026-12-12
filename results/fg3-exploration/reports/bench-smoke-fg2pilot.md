# Bench-analysis smoke on FG2 pilot (historical, carry-forward): fg2:pc, fg2:pg, fg2:pf

Unit of inference = task (per-task mean over paired seeds). CIs: stratified task-cluster percentile bootstrap (10000 resamples); p: sign-flip permutation on per-task differences; Holm over the primary family ['F-C', 'G-C'] at α = 0.05. Secondary contrasts are descriptive (unadjusted).

**55 cells carried forward from matched C (historical smoke only; not allowed by the FG3 protocol).**

## Completeness and rates

| arm | cells | evaluated | infra | tasks | attempt pass | task-mean pass | pass@1 | pass@2 | pass@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C | 30 | 30 | 0 | 10 | 0.833 | 0.833 | 0.833 | 0.967 | 1.000 |
| F | 30 | 30 | 0 | 10 | 0.833 | 0.833 | 0.833 | 0.967 | 1.000 |
| F2-blind-pass | 30 | 30 | 0 | 10 | 0.767 | 0.767 | 0.767 | 0.933 | 1.000 |
| G | 30 | 30 | 0 | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| G2-refresh | 30 | 30 | 0 | 10 | 0.900 | 0.900 | 0.900 | 1.000 | 1.000 |
| G2-sham | 30 | 30 | 0 | 10 | 0.800 | 0.800 | 0.800 | 0.933 | 1.000 |

## Primary contrasts (Holm)

| contrast | tasks | estimate | 95% CI | p (sign-flip) | method | p Holm | reject | X>Y / Y>X tasks | MDE (80%, Holm step 1) | CI & test agree |
|---|---:|---:|---|---:|---|---:|---|---|---:|---|
| F-C | 10 | +0.000 | [+0.000, +0.000] | 1.0000 | exact | 1.0000 | False | 0/0 | 0.000 | True |
| G-C | 10 | +0.167 | [+0.067, +0.267] | 0.1250 | exact | 0.2500 | False | 4/0 | 0.183 | False |

A primary claim needs the Holm-adjusted sign-flip rejection; when the bootstrap CI and the test disagree (few discordant tasks), the result is reported as not demonstrated.

### By difficulty (primary)

* F-C: easy: +0.000 (2 tasks; X 1.000 vs Y 1.000); hard: +0.000 (5 tasks; X 0.867 vs Y 0.867); medium: +0.000 (3 tasks; X 0.667 vs Y 0.667)
* G-C: easy: +0.000 (2 tasks; X 1.000 vs Y 1.000); hard: +0.133 (5 tasks; X 1.000 vs Y 0.867); medium: +0.333 (3 tasks; X 1.000 vs Y 0.667)

## Secondary contrasts (descriptive)

| contrast | tasks | estimate | 95% CI | p (unadjusted) |
|---|---:|---:|---|---:|
| F2-blind-pass-C | 10 | -0.067 | [-0.133, +0.000] | 0.5000 |
| G2-refresh-C | 10 | +0.067 | [+0.000, +0.100] | 0.5000 |
| G2-sham-C | 10 | -0.033 | [-0.233, +0.167] | 1.0000 |
| F-G | 10 | -0.167 | [-0.267, -0.067] | 0.1250 |

## Sensitivity

* F-C excluding judge-flagged tasks ['lcb-atcoder-abc376_d'] (all arms): +0.000 [+0.000, +0.000], p 1.0000; conclusion differs from primary: False
* F-C excluding infra attempts: +0.000 [+0.000, +0.000]
* G-C excluding judge-flagged tasks ['lcb-atcoder-abc376_d'] (all arms): +0.167 [+0.067, +0.267], p 0.1250; conclusion differs from primary: False
* G-C excluding infra attempts: +0.167 [+0.067, +0.267]

## Rescues / regressions / reach vs matched C (attempt level)

| arm | attempts | rescues / C-fail | regressions / C-pass | rescue tasks | regression tasks | reach | delivered | abstained | conversion (trig C-fail) | harm (trig C-pass) | carried fwd |
|---|---:|---|---|---:|---:|---|---:|---:|---|---|---:|
| F-vs-C | 30 | 0/5 | 0/25 | 0 | 0 | 0 (0.000) | 0 | 0 | 0/0 | 0/0 | 5 |
| F2-blind-pass-vs-C | 30 | 0/5 | 2/25 | 0 | 2 | 0 (0.000) | 0 | 0 | 0/0 | 0/0 | 5 |
| G-vs-C | 30 | 5/5 | 0/25 | 4 | 0 | 0 (0.000) | 0 | 0 | 0/0 | 0/0 | 15 |
| G2-refresh-vs-C | 30 | 2/5 | 0/25 | 2 | 0 | 0 (0.000) | 0 | 0 | 0/0 | 0/0 | 15 |
| G2-sham-vs-C | 30 | 2/5 | 3/25 | 1 | 2 | 0 (0.000) | 0 | 0 | 0/0 | 0/0 | 15 |

## Economics and latency (failed calls included; carried-forward cells excluded)

| arm | attempts | paid req (failed) | cache hits | tokens in/out | own actual $ | plan $ (shared) | spec $ | cold $/att | cold $/success | amortized $/att | amortized $/success | local net s | decode tok | gross med [IQR] s | p95 s | cold-latency med s |
|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| C | 30 | 0 (0) | 0 | 0/0 | 0.0000 | 0.0970 | 0.0000 | 0.00970 | 0.01164 | 0.00323 | 0.00388 | 1992 | 150005 | 44.3 [15.1, 91.6] | 197.9 | 71.6 |
| F | 25 | 0 (0) | 0 | 0/0 | 0.0000 | 0.0970 | 0.0000 | 0.00977 | 0.00977 | 0.00388 | 0.00388 | 1298 | 90492 | 48.5 [32.2, 89.5] | 164.4 | 79.8 |
| F2-blind-pass | 25 | 0 (0) | 0 | 0/0 | 0.0000 | 0.0970 | 0.0000 | 0.00977 | 0.01062 | 0.00388 | 0.00422 | 1693 | 119722 | 61.1 [25.7, 108.5] | 203.5 | 91.8 |
| G | 15 | 0 (0) | 0 | 0/0 | 0.0000 | 0.0775 | 0.0000 | 0.01085 | 0.01085 | 0.00517 | 0.00517 | 759 | 53061 | 51.8 [44.0, 65.4] | 97.8 | 85.3 |
| G2-refresh | 15 | 0 (0) | 0 | 0/0 | 0.0000 | 0.0775 | 0.0000 | 0.01085 | 0.01357 | 0.00517 | 0.00646 | 923 | 65603 | 55.3 [46.1, 69.8] | 136.5 | 90.8 |
| G2-sham | 15 | 0 (0) | 0 | 0/0 | 0.0000 | 0.0775 | 0.0000 | 0.01085 | 0.01809 | 0.00517 | 0.00861 | 1468 | 112943 | 83.0 [50.8, 146.7] | 179.1 | 113.4 |

USD is token-derived at standard list prices (not invoices). Amortized = own fresh spend + per-task plan-v1 (shared by C/F/G, charged to each arm and shown separately) + per-task spec artifacts, over attempts. Local compute is not free: GPU seconds and decode tokens are reported; energy is not modelled here.

## Pareto / trade-off statements

A dominance claim requires every axis (accuracy, cold $/attempt, gross latency) to be CI-supported better (or exactly equal) for one arm; otherwise the statement is a trade-off or "no claim".

* **F vs C**: no CI-supported difference between F and C on any axis — accuracy +0.000 [+0.000, +0.000]; cold $/att +0.00000 [+0.00000, +0.00000]; gross s +6.2 [-12.8, +24.4]
* **F2-blind-pass vs C**: no dominance claim: F2-blind-pass vs C supported only on latency_s worse; inconclusive on accuracy — accuracy -0.067 [-0.133, +0.000]; cold $/att +0.00000 [+0.00000, +0.00000]; gross s +21.3 [+1.7, +39.6]
* **G vs C**: no dominance claim: G vs C supported only on latency_s better; inconclusive on accuracy, cost_usd — accuracy +0.167 [+0.067, +0.267]; cold $/att -0.00000 [-0.00000, +0.00000]; gross s -32.5 [-49.5, -13.1]
* **G2-refresh vs C**: no dominance claim: G2-refresh vs C supported only on latency_s better; inconclusive on accuracy, cost_usd — accuracy +0.067 [+0.000, +0.100]; cold $/att -0.00000 [-0.00000, +0.00000]; gross s -22.8 [-46.0, -0.2]
* **G2-sham vs C**: no CI-supported difference between G2-sham and C on any axis — accuracy -0.033 [-0.233, +0.167]; cold $/att -0.00000 [-0.00000, +0.00000]; gross s +14.7 [-18.8, +47.5]
