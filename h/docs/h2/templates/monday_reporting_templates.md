# Monday independent validation reporting templates

## Primary frozen-judge results

Pass rates use assigned attempts. B-Guard is a shadow of official B.

| Arm | Assigned | Attempted | Completed | Scored | Candidate passed | Candidate failed | No submission | Unresolved | Pass rate | Pass bounds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | — | — | — | — | — | — | — | — | — | — |
| C+ | — | — | — | — | — | — | — | — | — | — |
| G | — | — | — | — | — | — | — | — | — | — |
| H | — | — | — | — | — | — | — | — | — | — |
| B-Guard | — | — | — | — | — | — | — | — | — | — |

## Paired frozen-judge results

Intervals resample independent tasks within the frozen 4E/8M/8H strata. The paired point estimate is the difference in observed pass yield. Bounds allow an unresolved outcome on either side to vary.

Zero observed losses and non-significant differences do not establish equivalence or noninferiority.

| Pair | Total | Wins | Losses | Tie pass | Tie fail | Missing | Unresolved scores | Delta bounds | Tasks | Mean delta | Student-t 95% CI | Bootstrap 95% CI | Zero-loss upper 95% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H-B | — | — | — | — | — | — | — | — | — | — | — | — | — |
| H-G | — | — | — | — | — | — | — | — | — | — | — | — | — |
| H-C+ | — | — | — | — | — | — | — | — | — | — | — | — | — |
| G-C+ | — | — | — | — | — | — | — | — | — | — | — | — | — |
| H-BGuard | — | — | — | — | — | — | — | — | — | — | — | — | — |
| BGuard-B | — | — | — | — | — | — | — | — | — | — | — | — | — |

## Difficulty strata (4E / 8M / 8H)

| Arm | Stratum | Assigned | Passed | Unresolved | Pass rate |
| --- | --- | --- | --- | --- | --- |
| B | E | — | — | — | — |
| B | M | — | — | — | — |
| B | H | — | — | — | — |
| C+ | E | — | — | — | — |
| C+ | M | — | — | — | — |
| C+ | H | — | — | — | — |
| G | E | — | — | — | — |
| G | M | — | — | — | — |
| G | H | — | — | — | — |
| H | E | — | — | — | — |
| H | M | — | — | — | — |
| H | H | — | — | — | — |
| B-Guard | E | — | — | — | — |
| B-Guard | M | — | — | — | — |
| B-Guard | H | — | — | — | — |

## Three-seed consistency

| Arm | 0/3 | 1/3 | 2/3 | 3/3 | Unresolved tasks | Mean within-task sample SD | 2108 | 2109 | 2110 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | — | — | — | — | — | — | — | — | — |
| C+ | — | — | — | — | — | — | — | — | — |
| G | — | — | — | — | — | — | — | — | — |
| H | — | — | — | — | — | — | — | — | — |
| B-Guard | — | — | — | — | — | — | — | — | — |

## Public-pass/hidden-fail (PPHF)

| Arm | Scope | Public passes | Public passes with verdict | PPHF | Classified | Observed PPHF / assigned | PPHF / known public passes | Bounds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | overall | — | — | — | — | — | — | — |
| B | local | — | — | — | — | — | — | — |
| C+ | overall | — | — | — | — | — | — | — |
| C+ | local | — | — | — | — | — | — | — |
| G | overall | — | — | — | — | — | — | — |
| G | local | — | — | — | — | — | — | — |
| H | overall | — | — | — | — | — | — | — |
| H | local | — | — | — | — | — | — | — |
| B-Guard | overall | — | — | — | — | — | — | — |
| B-Guard | local | — | — | — | — | — | — | — |

## API economics

Standard rates are $2/M input and $10/M output. Project rates price cached input at $0.10/M. The conservative column combines six-times completed charges with held reservations for missing usage.

| Arm | Basis | Price | Total USD | USD per assigned | USD per hidden-correct |
| --- | --- | --- | --- | --- | --- |
| B | recurring | cold_usd | — | — | — |
| B | recurring | project_cached_usd | — | — | — |
| B | recurring | conservative_usd | — | — | — |
| B | cold_with_plan | cold_usd | — | — | — |
| B | cold_with_plan | project_cached_usd | — | — | — |
| B | cold_with_plan | conservative_usd | — | — | — |
| B | amortized_3seed_with_plan | cold_usd | — | — | — |
| B | amortized_3seed_with_plan | project_cached_usd | — | — | — |
| B | amortized_3seed_with_plan | conservative_usd | — | — | — |
| B | operational | cold_usd | — | — | — |
| B | operational | project_cached_usd | — | — | — |
| B | operational | conservative_usd | — | — | — |
| C+ | recurring | cold_usd | — | — | — |
| C+ | recurring | project_cached_usd | — | — | — |
| C+ | recurring | conservative_usd | — | — | — |
| C+ | cold_with_plan | cold_usd | — | — | — |
| C+ | cold_with_plan | project_cached_usd | — | — | — |
| C+ | cold_with_plan | conservative_usd | — | — | — |
| C+ | amortized_3seed_with_plan | cold_usd | — | — | — |
| C+ | amortized_3seed_with_plan | project_cached_usd | — | — | — |
| C+ | amortized_3seed_with_plan | conservative_usd | — | — | — |
| C+ | operational | cold_usd | — | — | — |
| C+ | operational | project_cached_usd | — | — | — |
| C+ | operational | conservative_usd | — | — | — |
| G | recurring | cold_usd | — | — | — |
| G | recurring | project_cached_usd | — | — | — |
| G | recurring | conservative_usd | — | — | — |
| G | cold_with_plan | cold_usd | — | — | — |
| G | cold_with_plan | project_cached_usd | — | — | — |
| G | cold_with_plan | conservative_usd | — | — | — |
| G | amortized_3seed_with_plan | cold_usd | — | — | — |
| G | amortized_3seed_with_plan | project_cached_usd | — | — | — |
| G | amortized_3seed_with_plan | conservative_usd | — | — | — |
| G | operational | cold_usd | — | — | — |
| G | operational | project_cached_usd | — | — | — |
| G | operational | conservative_usd | — | — | — |
| H | recurring | cold_usd | — | — | — |
| H | recurring | project_cached_usd | — | — | — |
| H | recurring | conservative_usd | — | — | — |
| H | cold_with_plan | cold_usd | — | — | — |
| H | cold_with_plan | project_cached_usd | — | — | — |
| H | cold_with_plan | conservative_usd | — | — | — |
| H | amortized_3seed_with_plan | cold_usd | — | — | — |
| H | amortized_3seed_with_plan | project_cached_usd | — | — | — |
| H | amortized_3seed_with_plan | conservative_usd | — | — | — |
| H | operational | cold_usd | — | — | — |
| H | operational | project_cached_usd | — | — | — |
| H | operational | conservative_usd | — | — | — |
| B-Guard | recurring | cold_usd | — | — | — |
| B-Guard | recurring | project_cached_usd | — | — | — |
| B-Guard | recurring | conservative_usd | — | — | — |
| B-Guard | cold_with_plan | cold_usd | — | — | — |
| B-Guard | cold_with_plan | project_cached_usd | — | — | — |
| B-Guard | cold_with_plan | conservative_usd | — | — | — |
| B-Guard | amortized_3seed_with_plan | cold_usd | — | — | — |
| B-Guard | amortized_3seed_with_plan | project_cached_usd | — | — | — |
| B-Guard | amortized_3seed_with_plan | conservative_usd | — | — | — |
| B-Guard | operational | cold_usd | — | — | — |
| B-Guard | operational | project_cached_usd | — | — | — |
| B-Guard | operational | conservative_usd | — | — | — |

## Physical ledger and matched attribution

| Ledger group | Requests | Standard USD | Cached USD | Conservative USD | Missing usage |
| --- | --- | --- | --- | --- | --- |
| Physical total | — | — | — | — | — |

| Ledger event | Count |
| --- | --- |
| plan v1 physical calls | — |
| replay requests | — |
| refused requests | — |
| operational retries total | — |

| API price | B − R | B − B-Guard | Overlap | Observed B − H | Matched B − H | Observed B-Guard − H | Matched B-Guard − H | Observed − matched H |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cold_usd | — | — | — | — | — | — | — | — |
| project_cached_usd | — | — | — | — | — | — | — | — |

## Compute and latency

CPU columns show measured candidate execution and verifier intervals. Partial coverage is visible in the counts. B-Guard wall time is unavailable.

| Arm | Timing | Measured cells | Total s | Mean s | p50 s | p90 s |
| --- | --- | --- | --- | --- | --- | --- |
| B | wall recurring | — | — | — | — | — |
| B | wall cold | — | — | — | — | — |
| B | wall amortized | — | — | — | — | — |
| B | GPU inference | — | — | — | — | — |
| B | public judge execution | — | — | — | — | — |
| B | verification | — | — | — | — | — |
| B | available CPU components | — | — | — | — | — |
| C+ | wall recurring | — | — | — | — | — |
| C+ | wall cold | — | — | — | — | — |
| C+ | wall amortized | — | — | — | — | — |
| C+ | GPU inference | — | — | — | — | — |
| C+ | public judge execution | — | — | — | — | — |
| C+ | verification | — | — | — | — | — |
| C+ | available CPU components | — | — | — | — | — |
| G | wall recurring | — | — | — | — | — |
| G | wall cold | — | — | — | — | — |
| G | wall amortized | — | — | — | — | — |
| G | GPU inference | — | — | — | — | — |
| G | public judge execution | — | — | — | — | — |
| G | verification | — | — | — | — | — |
| G | available CPU components | — | — | — | — | — |
| H | wall recurring | — | — | — | — | — |
| H | wall cold | — | — | — | — | — |
| H | wall amortized | — | — | — | — | — |
| H | GPU inference | — | — | — | — | — |
| H | public judge execution | — | — | — | — | — |
| H | verification | — | — | — | — | — |
| H | available CPU components | — | — | — | — | — |
| B-Guard | wall recurring | — | — | — | — | — |
| B-Guard | wall cold | — | — | — | — | — |
| B-Guard | wall amortized | — | — | — | — | — |
| B-Guard | GPU inference | — | — | — | — | — |
| B-Guard | public judge execution | — | — | — | — | — |
| B-Guard | verification | — | — | — | — | — |
| B-Guard | available CPU components | — | — | — | — | — |

| Shared plan latency | Plans measured | Total s | Mean s | p50 s | p90 s |
| --- | --- | --- | --- | --- | --- |
| cold | — | — | — | — | — |
| amortized_3seed | — | — | — | — | — |

## Hardware sensitivity

USD per assigned attempt at $1.00 per CPU-hour, using available CPU components. Incomplete CPU coverage yields a partial-cost scenario. A negative crossing is outside the quoted price range.

| Basis | API price | GPU USD/hr | B | C+ | G | H | B-Guard |
| --- | --- | --- | --- | --- | --- | --- | --- |
| recurring | cold_usd | 0.1 | — | — | — | — | — |
| recurring | cold_usd | 0.25 | — | — | — | — | — |
| recurring | cold_usd | 0.5 | — | — | — | — | — |
| recurring | cold_usd | 1 | — | — | — | — | — |
| recurring | project_cached_usd | 0.1 | — | — | — | — | — |
| recurring | project_cached_usd | 0.25 | — | — | — | — | — |
| recurring | project_cached_usd | 0.5 | — | — | — | — | — |
| recurring | project_cached_usd | 1 | — | — | — | — | — |
| cold_with_plan | cold_usd | 0.1 | — | — | — | — | — |
| cold_with_plan | cold_usd | 0.25 | — | — | — | — | — |
| cold_with_plan | cold_usd | 0.5 | — | — | — | — | — |
| cold_with_plan | cold_usd | 1 | — | — | — | — | — |
| cold_with_plan | project_cached_usd | 0.1 | — | — | — | — | — |
| cold_with_plan | project_cached_usd | 0.25 | — | — | — | — | — |
| cold_with_plan | project_cached_usd | 0.5 | — | — | — | — | — |
| cold_with_plan | project_cached_usd | 1 | — | — | — | — | — |
| amortized_3seed_with_plan | cold_usd | 0.1 | — | — | — | — | — |
| amortized_3seed_with_plan | cold_usd | 0.25 | — | — | — | — | — |
| amortized_3seed_with_plan | cold_usd | 0.5 | — | — | — | — | — |
| amortized_3seed_with_plan | cold_usd | 1 | — | — | — | — | — |
| amortized_3seed_with_plan | project_cached_usd | 0.1 | — | — | — | — | — |
| amortized_3seed_with_plan | project_cached_usd | 0.25 | — | — | — | — | — |
| amortized_3seed_with_plan | project_cached_usd | 0.5 | — | — | — | — | — |
| amortized_3seed_with_plan | project_cached_usd | 1 | — | — | — | — | — |

| Basis | API price | Pair | GPU break-even USD/hr | CPU coverage complete |
| --- | --- | --- | --- | --- |
| recurring | cold_usd | H vs B | — | — |
| recurring | cold_usd | H vs B-Guard | — | — |
| recurring | project_cached_usd | H vs B | — | — |
| recurring | project_cached_usd | H vs B-Guard | — | — |
| cold_with_plan | cold_usd | H vs B | — | — |
| cold_with_plan | cold_usd | H vs B-Guard | — | — |
| cold_with_plan | project_cached_usd | H vs B | — | — |
| cold_with_plan | project_cached_usd | H vs B-Guard | — | — |
| amortized_3seed_with_plan | cold_usd | H vs B | — | — |
| amortized_3seed_with_plan | cold_usd | H vs B-Guard | — | — |
| amortized_3seed_with_plan | project_cached_usd | H vs B | — | — |
| amortized_3seed_with_plan | project_cached_usd | H vs B-Guard | — | — |

## H-P-Stress-EA stages and V1 telemetry

| Event | Count or ratio | Rate |
| --- | --- | --- |
| local accepted | — | — |
| local accepted hidden pass | — | — |
| local accepted wrong | — | — |
| stage2 entered | — | — |
| frontier guard fired | — | — |
| frontier guard hidden pass | — | — |
| guard rate among stage2 | — | — |
| fallback diagnostic count | — | — |
| V1 evaluated | — | — |
| V1 triggers | — | — |
| V1 sandbox runs | — | — |
| V1 abstentions | — | — |
| V1 coverage among triggered | — | — |
| V1 coverage among evaluated | — | — |
| C+ replan trigger (— observed) | — | — |
| G replan trigger (— observed) | — | — |

## Judge-defect sensitivity

Verified task-level treatments apply across all four live arms, B-Guard and all three seeds.

| Arm | Assigned | Scored | Candidate passed | Candidate failed | No submission | Unresolved | Pass rate | Pass bounds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | — | — | — | — | — | — | — | — |
| C+ | — | — | — | — | — | — | — | — |
| G | — | — | — | — | — | — | — | — |
| H | — | — | — | — | — | — | — | — |
| B-Guard | — | — | — | — | — | — | — | — |

| Pair | Total | Wins | Losses | Tie pass | Tie fail | Missing | Unresolved scores | Delta bounds | Tasks | Mean delta | Student-t 95% CI | Bootstrap 95% CI | Zero-loss upper 95% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H-B | — | — | — | — | — | — | — | — | — | — | — | — | — |
| H-G | — | — | — | — | — | — | — | — | — | — | — | — | — |
| H-C+ | — | — | — | — | — | — | — | — | — | — | — | — | — |
| G-C+ | — | — | — | — | — | — | — | — | — | — | — | — | — |
| H-BGuard | — | — | — | — | — | — | — | — | — | — | — | — | — |
| BGuard-B | — | — | — | — | — | — | — | — | — | — | — | — | — |
