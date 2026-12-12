# Bench-analysis dry run on FG3 pilot (hidden eval sealed): pilot-c, pilot-b

Unit of inference = task (per-task mean over paired seeds). CIs: stratified task-cluster percentile bootstrap (10000 resamples); p: sign-flip permutation on per-task differences; Holm over the primary family ['F-C', 'G-C'] at α = 0.05. Secondary contrasts are descriptive (unadjusted).

## Completeness and rates

| arm | cells | evaluated | infra | tasks | attempt pass | task-mean pass | pass@1 | pass@2 | pass@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B | 39 | 0 | 0 | 13 | - | - | - | - | - |
| C | 39 | 0 | 0 | 13 | - | - | - | - | - |

## Primary contrasts (Holm)

| contrast | tasks | estimate | 95% CI | p (sign-flip) | method | p Holm | reject | X>Y / Y>X tasks | MDE (80%, Holm step 1) | CI & test agree |
|---|---:|---:|---|---:|---|---:|---|---|---:|---|

A primary claim needs the Holm-adjusted sign-flip rejection; when the bootstrap CI and the test disagree (few discordant tasks), the result is reported as not demonstrated.

### By difficulty (primary)


## Secondary contrasts (descriptive)

| contrast | tasks | estimate | 95% CI | p (unadjusted) |
|---|---:|---:|---|---:|
| B-C | 0 | - | - | - |

## Sensitivity


## Rescues / regressions / reach vs matched C (attempt level)

| arm | attempts | rescues / C-fail | regressions / C-pass | rescue tasks | regression tasks | reach | delivered | abstained | conversion (trig C-fail) | harm (trig C-pass) | carried fwd |
|---|---:|---|---|---:|---:|---|---:|---:|---|---|---:|
| B-vs-C | 0 | 0/0 | 0/0 | 0 | 0 | 0 (-) | 0 | 0 | 0/0 | 0/0 | 0 |

## Economics and latency (failed calls included; carried-forward cells excluded)

| arm | attempts | paid req (failed) | cache hits | tokens in/out | own actual $ | plan $ (shared) | spec $ | cold $/att | cold $/success | amortized $/att | amortized $/success | local net s | decode tok | gross med [IQR] s | p95 s | cold-latency med s |
|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| B | 39 | 118 (0) | 0 | 108886/14328 | 0.3611 | 0.0000 | 0.0000 | 0.00926 | - | 0.00926 | - | 467 | 0 | 10.0 [9.5, 14.5] | 19.6 | 10.0 |
| C | 39 | 0 (0) | 0 | 0/0 | 0.0000 | 0.1221 | 0.0000 | 0.00939 | - | 0.00313 | - | 2087 | 147221 | 15.5 [13.3, 86.7] | 191.3 | 26.0 |

USD is token-derived at standard list prices (not invoices). Amortized = own fresh spend + per-task plan-v1 (shared by C/F/G, charged to each arm and shown separately) + per-task spec artifacts, over attempts. Local compute is not free: GPU seconds and decode tokens are reported; energy is not modelled here.

## Pareto / trade-off statements

A dominance claim requires every axis (accuracy, cold $/attempt, gross latency) to be CI-supported better (or exactly equal) for one arm; otherwise the statement is a trade-off or "no claim".

* **B vs C**: no dominance claim: B vs C supported only on latency_s better; inconclusive on accuracy, cost_usd — accuracy - -; cold $/att -0.00013 [-0.00113, +0.00107]; gross s -41.5 [-64.6, -18.7]
* **C vs B**: no dominance claim: C vs B supported only on latency_s worse; inconclusive on accuracy, cost_usd — accuracy - -; cold $/att +0.00013 [-0.00107, +0.00113]; gross s +41.5 [+18.7, +64.6]
