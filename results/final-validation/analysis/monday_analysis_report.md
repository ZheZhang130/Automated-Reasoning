# Monday independent validation

## Primary frozen-judge results

Pass rates use assigned attempts. B-Guard is a shadow of official B.

| Arm | Assigned | Attempted | Completed | Scored | Candidate passed | Candidate failed | No submission | Unresolved | Pass rate | Pass bounds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | 60 | 60 | 60 | 60 | 54 | 6 | 0 | 0 | 0.9 | [0.9, 0.9] |
| C+ | 60 | 60 | 60 | 58 | 44 | 14 | 2 | 0 | 0.733333 | [0.733333, 0.733333] |
| G | 60 | 60 | 60 | 58 | 46 | 12 | 2 | 0 | 0.766667 | [0.766667, 0.766667] |
| H | 60 | 60 | 59 | 59 | 53 | 6 | 1 | 1 | 0.883333 | [0.883333, 0.9] |
| B-Guard | 60 | 60 | 60 | 60 | 54 | 6 | 0 | 0 | 0.9 | [0.9, 0.9] |

## Paired frozen-judge results

Intervals resample independent tasks within the frozen 4E/8M/8H strata. The paired point estimate is the difference in observed pass yield. Bounds allow an unresolved outcome on either side to vary.

Zero observed losses and non-significant differences do not establish equivalence or noninferiority.

| Pair | Total | Wins | Losses | Tie pass | Tie fail | Missing | Unresolved scores | Delta bounds | Tasks | Mean delta | Student-t 95% CI | Bootstrap 95% CI | Zero-loss upper 95% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H-B | 60 | 0 | 0 | 53 | 6 | 0 | 1 | [-0.0166667, 0] | 20 | -0.0166667 | [-0.0515504, 0.0182171] | [-0.05, 0] | 0.145869 |
| H-G | 60 | 7 | 0 | 46 | 6 | 0 | 1 | [0.116667, 0.133333] | 20 | 0.116667 | [-0.0198522, 0.253186] | [0, 0.25] | 0.145869 |
| H-C+ | 60 | 9 | 0 | 44 | 6 | 0 | 1 | [0.15, 0.166667] | 20 | 0.15 | [0.0026514, 0.297349] | [0.0333333, 0.283333] | 0.145869 |
| G-C+ | 60 | 2 | 0 | 44 | 14 | 0 | 0 | [0.0333333, 0.0333333] | 20 | 0.0333333 | [-0.0364341, 0.103101] | [0, 0.1] | 0.139108 |
| H-BGuard | 60 | 0 | 0 | 53 | 6 | 0 | 1 | [-0.0166667, 0] | 20 | -0.0166667 | [-0.0515504, 0.0182171] | [-0.05, 0] | 0.145869 |
| BGuard-B | 60 | 0 | 0 | 54 | 6 | 0 | 0 | [0, 0] | 20 | 0 | [0, 0] | [0, 0] | 0.139108 |

## Difficulty strata (4E / 8M / 8H)

| Arm | Stratum | Assigned | Passed | Unresolved | Pass rate |
| --- | --- | --- | --- | --- | --- |
| B | E | 12 | 12 | 0 | 1 |
| B | M | 24 | 21 | 0 | 0.875 |
| B | H | 24 | 21 | 0 | 0.875 |
| C+ | E | 12 | 12 | 0 | 1 |
| C+ | M | 24 | 19 | 0 | 0.791667 |
| C+ | H | 24 | 13 | 0 | 0.541667 |
| G | E | 12 | 12 | 0 | 1 |
| G | M | 24 | 19 | 0 | 0.791667 |
| G | H | 24 | 15 | 0 | 0.625 |
| H | E | 12 | 12 | 0 | 1 |
| H | M | 24 | 21 | 0 | 0.875 |
| H | H | 24 | 20 | 1 | 0.833333 |
| B-Guard | E | 12 | 12 | 0 | 1 |
| B-Guard | M | 24 | 21 | 0 | 0.875 |
| B-Guard | H | 24 | 21 | 0 | 0.875 |

## Three-seed consistency

| Arm | 0/3 | 1/3 | 2/3 | 3/3 | Unresolved tasks | Mean within-task sample SD | 2108 | 2109 | 2110 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | 2 | 0 | 0 | 18 | 0 | 0 | 0.9 | 0.9 | 0.9 |
| C+ | 4 | 2 | 0 | 14 | 0 | 0.057735 | 0.7 | 0.75 | 0.75 |
| G | 4 | 1 | 0 | 15 | 0 | 0.0288675 | 0.75 | 0.8 | 0.75 |
| H | 2 | 0 | 0 | 17 | 1 | 0 | 0.85 | 0.9 | 0.9 |
| B-Guard | 2 | 0 | 0 | 18 | 0 | 0 | 0.9 | 0.9 | 0.9 |

## Public-pass/hidden-fail (PPHF)

| Arm | Scope | Public passes | Public passes with verdict | PPHF | Classified | Observed PPHF / assigned | PPHF / known public passes | Bounds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | overall | 60 | 60 | 6 | 60 | 0.1 | 0.1 | [0.1, 0.1] |
| B | local | — | — | — | — | — | — | — |
| C+ | overall | 53 | 53 | 9 | 60 | 0.15 | 0.169811 | [0.15, 0.15] |
| C+ | local | 53 | 53 | 9 | 60 | 0.15 | 0.169811 | [0.15, 0.15] |
| G | overall | 55 | 55 | 9 | 60 | 0.15 | 0.163636 | [0.15, 0.15] |
| G | local | 55 | 55 | 9 | 60 | 0.15 | 0.163636 | [0.15, 0.15] |
| H | overall | 59 | 59 | 6 | 60 | 0.1 | 0.101695 | [0.1, 0.1] |
| H | local | 14 | 12 | 0 | 58 | 0 | 0 | [0, 0.0333333] |
| B-Guard | overall | 60 | 60 | 6 | 60 | 0.1 | 0.1 | [0.1, 0.1] |
| B-Guard | local | — | — | — | — | — | — | — |

## API economics

Standard rates are $2/M input and $10/M output. Project rates price cached input at $0.10/M. The conservative column combines six-times completed charges with held reservations for missing usage.

| Arm | Basis | Price | Total USD | USD per assigned | USD per hidden-correct |
| --- | --- | --- | --- | --- | --- |
| B | recurring | cold_usd | 0.641806 | 0.0106968 | 0.0118853 |
| B | recurring | project_cached_usd | 0.509178 | 0.0084863 | 0.00942922 |
| B | recurring | conservative_usd | 3.85084 | 0.0641806 | 0.0713118 |
| B | cold_with_plan | cold_usd | 0.641806 | 0.0106968 | 0.0118853 |
| B | cold_with_plan | project_cached_usd | 0.509178 | 0.0084863 | 0.00942922 |
| B | cold_with_plan | conservative_usd | 3.85084 | 0.0641806 | 0.0713118 |
| B | amortized_3seed_with_plan | cold_usd | 0.641806 | 0.0106968 | 0.0118853 |
| B | amortized_3seed_with_plan | project_cached_usd | 0.509178 | 0.0084863 | 0.00942922 |
| B | amortized_3seed_with_plan | conservative_usd | 3.85084 | 0.0641806 | 0.0713118 |
| B | operational | cold_usd | 0.641806 | 0.0106968 | 0.0118853 |
| B | operational | project_cached_usd | 0.509178 | 0.0084863 | 0.00942922 |
| B | operational | conservative_usd | 3.85084 | 0.0641806 | 0.0713118 |
| C+ | recurring | cold_usd | 0.026646 | 0.0004441 | 0.000605591 |
| C+ | recurring | project_cached_usd | 0.014178 | 0.0002363 | 0.000322227 |
| C+ | recurring | conservative_usd | 0.159876 | 0.0026646 | 0.00363355 |
| C+ | cold_with_plan | cold_usd | 0.53553 | 0.0089255 | 0.0121711 |
| C+ | cold_with_plan | project_cached_usd | 0.523062 | 0.0087177 | 0.0118878 |
| C+ | cold_with_plan | conservative_usd | 3.21318 | 0.053553 | 0.0730268 |
| C+ | amortized_3seed_with_plan | cold_usd | 0.196274 | 0.00327123 | 0.00446077 |
| C+ | amortized_3seed_with_plan | project_cached_usd | 0.183806 | 0.00306343 | 0.00417741 |
| C+ | amortized_3seed_with_plan | conservative_usd | 1.17764 | 0.0196274 | 0.0267646 |
| C+ | operational | cold_usd | 0.026646 | 0.0004441 | 0.000605591 |
| C+ | operational | project_cached_usd | 0.014178 | 0.0002363 | 0.000322227 |
| C+ | operational | conservative_usd | 0.159876 | 0.0026646 | 0.00363355 |
| G | recurring | cold_usd | 0.108306 | 0.0018051 | 0.00235448 |
| G | recurring | project_cached_usd | 0.089792 | 0.00149653 | 0.001952 |
| G | recurring | conservative_usd | 0.649836 | 0.0108306 | 0.0141269 |
| G | cold_with_plan | cold_usd | 0.61719 | 0.0102865 | 0.0134172 |
| G | cold_with_plan | project_cached_usd | 0.598676 | 0.00997793 | 0.0130147 |
| G | cold_with_plan | conservative_usd | 3.70314 | 0.061719 | 0.080503 |
| G | amortized_3seed_with_plan | cold_usd | 0.277934 | 0.00463223 | 0.00604204 |
| G | amortized_3seed_with_plan | project_cached_usd | 0.25942 | 0.00432367 | 0.00563957 |
| G | amortized_3seed_with_plan | conservative_usd | 1.6676 | 0.0277934 | 0.0362523 |
| G | operational | cold_usd | 0.108306 | 0.0018051 | 0.00235448 |
| G | operational | project_cached_usd | 0.089792 | 0.00149653 | 0.001952 |
| G | operational | conservative_usd | 0.649836 | 0.0108306 | 0.0141269 |
| H | recurring | cold_usd | 0.437146 | 0.00728577 | 0.00824804 |
| H | recurring | project_cached_usd | 0.380123 | 0.00633538 | 0.00717213 |
| H | recurring | conservative_usd | 2.62288 | 0.0437146 | 0.0494882 |
| H | cold_with_plan | cold_usd | 0.437146 | 0.00728577 | 0.00824804 |
| H | cold_with_plan | project_cached_usd | 0.380123 | 0.00633538 | 0.00717213 |
| H | cold_with_plan | conservative_usd | 2.62288 | 0.0437146 | 0.0494882 |
| H | amortized_3seed_with_plan | cold_usd | 0.437146 | 0.00728577 | 0.00824804 |
| H | amortized_3seed_with_plan | project_cached_usd | 0.380123 | 0.00633538 | 0.00717213 |
| H | amortized_3seed_with_plan | conservative_usd | 2.62288 | 0.0437146 | 0.0494882 |
| H | operational | cold_usd | 0.437146 | 0.00728577 | 0.00824804 |
| H | operational | project_cached_usd | 0.380123 | 0.00633538 | 0.00717213 |
| H | operational | conservative_usd | 3.17113 | 0.0528521 | 0.0598326 |
| B-Guard | recurring | cold_usd | 0.471798 | 0.0078633 | 0.008737 |
| B-Guard | recurring | project_cached_usd | 0.42198 | 0.007033 | 0.00781444 |
| B-Guard | recurring | conservative_usd | 2.83079 | 0.0471798 | 0.052422 |
| B-Guard | cold_with_plan | cold_usd | 0.471798 | 0.0078633 | 0.008737 |
| B-Guard | cold_with_plan | project_cached_usd | 0.42198 | 0.007033 | 0.00781444 |
| B-Guard | cold_with_plan | conservative_usd | 2.83079 | 0.0471798 | 0.052422 |
| B-Guard | amortized_3seed_with_plan | cold_usd | 0.471798 | 0.0078633 | 0.008737 |
| B-Guard | amortized_3seed_with_plan | project_cached_usd | 0.42198 | 0.007033 | 0.00781444 |
| B-Guard | amortized_3seed_with_plan | conservative_usd | 2.83079 | 0.0471798 | 0.052422 |
| B-Guard | operational | cold_usd | 0.471798 | 0.0078633 | 0.008737 |
| B-Guard | operational | project_cached_usd | 0.42198 | 0.007033 | 0.00781444 |
| B-Guard | operational | conservative_usd | 2.83079 | 0.0471798 | 0.052422 |

## Physical ledger and matched attribution

| Ledger group | Requests | Standard USD | Cached USD | Conservative USD | Missing usage |
| --- | --- | --- | --- | --- | --- |
| Physical total | 334 | 1.38353 | 1.1629 | 8.84944 | 1 |
| B | 191 | 0.641806 | 0.509178 | 3.85084 | 0 |
| C+ | 8 | 0.026646 | 0.0141782 | 0.159876 | 0 |
| G | 8 | 0.108306 | 0.0897924 | 0.649836 | 0 |
| H | 106 | 0.437146 | 0.380123 | 2.62288 | 0 |
| failed_or_aborted | 1 | 0 | 0 | 0.54825 | 1 |
| plan-v1 | 20 | 0.169628 | 0.169628 | 1.01777 | 0 |

| Ledger event | Count |
| --- | --- |
| plan v1 physical calls | 20 |
| replay requests | 0 |
| refused requests | 0 |
| operational retries total | 3 |

| API price | B − R | B − B-Guard | Overlap | Observed B − H | Matched B − H | Observed B-Guard − H | Matched B-Guard − H | Observed − matched H |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cold_usd | 0.0013472 | 0.00283347 | 0.0004104 | 0.003411 | 0.00377027 | 0.00057753 | 0.0009368 | 0.00035927 |
| project_cached_usd | 0.0013472 | 0.00145331 | 0.0004104 | 0.00215092 | 0.00239011 | 0.00069761 | 0.0009368 | 0.00023919 |

## Compute and latency

CPU columns show measured candidate execution and verifier intervals. Partial coverage is visible in the counts. B-Guard wall time is unavailable.

| Arm | Timing | Measured cells | Total s | Mean s | p50 s | p90 s |
| --- | --- | --- | --- | --- | --- | --- |
| B | wall recurring | 60 | 727.51 | 12.1252 | 10.925 | 16.766 |
| B | wall cold | 60 | 727.51 | 12.1252 | 10.925 | 16.766 |
| B | wall amortized | 60 | 727.51 | 12.1252 | 10.925 | 16.766 |
| B | GPU inference | 60 | 0 | 0 | 0 | 0 |
| B | public judge execution | 60 | 3.587 | 0.0597833 | 0.051 | 0.099 |
| B | verification | 60 | 0 | 0 | 0 | 0 |
| B | available CPU components | 60 | 3.587 | 0.0597833 | 0.051 | 0.099 |
| C+ | wall recurring | 60 | 2308.33 | 38.4722 | 18.475 | 86.757 |
| C+ | wall cold | 60 | 2904.81 | 48.4136 | 29.2885 | 99.5262 |
| C+ | wall amortized | 60 | 2507.16 | 41.786 | 21.6672 | 91.0134 |
| C+ | GPU inference | 59 | 1151.72 | 19.5206 | 6.05126 | 56.2079 |
| C+ | public judge execution | 2 | 0 | 0 | 0 | 0 |
| C+ | verification | 60 | 0 | 0 | 0 | 0 |
| C+ | available CPU components | 60 | 0 | 0 | 0 | 0 |
| G | wall recurring | 60 | 2189.83 | 36.4972 | 17.815 | 85 |
| G | wall cold | 60 | 2786.31 | 46.4386 | 28.3205 | 97.7692 |
| G | wall amortized | 60 | 2388.66 | 39.811 | 21.2552 | 89.2564 |
| G | GPU inference | 59 | 1057.5 | 17.9237 | 5.92784 | 30.8415 |
| G | public judge execution | 2 | 0 | 0 | 0 | 0 |
| G | verification | 60 | 0 | 0 | 0 | 0 |
| G | available CPU components | 60 | 0 | 0 | 0 | 0 |
| H | wall recurring | 60 | 1270.73 | 21.1788 | 20.9979 | 28.1735 |
| H | wall cold | 60 | 1270.73 | 21.1788 | 20.9979 | 28.1735 |
| H | wall amortized | 60 | 1270.73 | 21.1788 | 20.9979 | 28.1735 |
| H | GPU inference | 60 | 275.365 | 4.58942 | 5.01529 | 5.13677 |
| H | public judge execution | 0 | — | — | — | — |
| H | verification | 60 | 3.72212 | 0.0620354 | 0 | 0 |
| H | available CPU components | 60 | 3.72212 | 0.0620354 | 0 | 0 |
| B-Guard | wall recurring | 0 | — | — | — | — |
| B-Guard | wall cold | 0 | — | — | — | — |
| B-Guard | wall amortized | 0 | — | — | — | — |
| B-Guard | GPU inference | 60 | 0 | 0 | 0 | 0 |
| B-Guard | public judge execution | 60 | 3.587 | 0.0597833 | 0.051 | 0.099 |
| B-Guard | verification | 60 | 0 | 0 | 0 | 0 |
| B-Guard | available CPU components | 60 | 3.587 | 0.0597833 | 0.051 | 0.099 |

| Shared plan latency | Plans measured | Total s | Mean s | p50 s | p90 s |
| --- | --- | --- | --- | --- | --- |
| cold | 20 | 198.828 | 9.9414 | 9.961 | 14.7906 |
| amortized_3seed | 20 | 66.276 | 3.3138 | 3.32033 | 4.9302 |

## Hardware sensitivity

USD per assigned attempt at $1.00 per CPU-hour, using available CPU components. Incomplete CPU coverage yields a partial-cost scenario. A negative crossing is outside the quoted price range.

| Basis | API price | GPU USD/hr | B | C+ | G | H | B-Guard |
| --- | --- | --- | --- | --- | --- | --- | --- |
| recurring | cold_usd | 0.1 | 0.0107134 | — | — | 0.00743048 | 0.00787991 |
| recurring | cold_usd | 0.25 | 0.0107134 | — | — | 0.00762171 | 0.00787991 |
| recurring | cold_usd | 0.5 | 0.0107134 | — | — | 0.00794042 | 0.00787991 |
| recurring | cold_usd | 1 | 0.0107134 | — | — | 0.00857784 | 0.00787991 |
| recurring | project_cached_usd | 0.1 | 0.00850291 | — | — | 0.0064801 | 0.00704961 |
| recurring | project_cached_usd | 0.25 | 0.00850291 | — | — | 0.00667132 | 0.00704961 |
| recurring | project_cached_usd | 0.5 | 0.00850291 | — | — | 0.00699003 | 0.00704961 |
| recurring | project_cached_usd | 1 | 0.00850291 | — | — | 0.00762745 | 0.00704961 |
| cold_with_plan | cold_usd | 0.1 | 0.0107134 | — | — | 0.00743048 | 0.00787991 |
| cold_with_plan | cold_usd | 0.25 | 0.0107134 | — | — | 0.00762171 | 0.00787991 |
| cold_with_plan | cold_usd | 0.5 | 0.0107134 | — | — | 0.00794042 | 0.00787991 |
| cold_with_plan | cold_usd | 1 | 0.0107134 | — | — | 0.00857784 | 0.00787991 |
| cold_with_plan | project_cached_usd | 0.1 | 0.00850291 | — | — | 0.0064801 | 0.00704961 |
| cold_with_plan | project_cached_usd | 0.25 | 0.00850291 | — | — | 0.00667132 | 0.00704961 |
| cold_with_plan | project_cached_usd | 0.5 | 0.00850291 | — | — | 0.00699003 | 0.00704961 |
| cold_with_plan | project_cached_usd | 1 | 0.00850291 | — | — | 0.00762745 | 0.00704961 |
| amortized_3seed_with_plan | cold_usd | 0.1 | 0.0107134 | — | — | 0.00743048 | 0.00787991 |
| amortized_3seed_with_plan | cold_usd | 0.25 | 0.0107134 | — | — | 0.00762171 | 0.00787991 |
| amortized_3seed_with_plan | cold_usd | 0.5 | 0.0107134 | — | — | 0.00794042 | 0.00787991 |
| amortized_3seed_with_plan | cold_usd | 1 | 0.0107134 | — | — | 0.00857784 | 0.00787991 |
| amortized_3seed_with_plan | project_cached_usd | 0.1 | 0.00850291 | — | — | 0.0064801 | 0.00704961 |
| amortized_3seed_with_plan | project_cached_usd | 0.25 | 0.00850291 | — | — | 0.00667132 | 0.00704961 |
| amortized_3seed_with_plan | project_cached_usd | 0.5 | 0.00850291 | — | — | 0.00699003 | 0.00704961 |
| amortized_3seed_with_plan | project_cached_usd | 1 | 0.00850291 | — | — | 0.00762745 | 0.00704961 |

| Basis | API price | Pair | GPU break-even USD/hr | CPU coverage complete |
| --- | --- | --- | --- | --- |
| recurring | cold_usd | H vs B | 2.67514 | False |
| recurring | cold_usd | H vs B-Guard | 0.452534 | False |
| recurring | project_cached_usd | H vs B | 1.68672 | False |
| recurring | project_cached_usd | H vs B-Guard | 0.546729 | False |
| cold_with_plan | cold_usd | H vs B | 2.67514 | False |
| cold_with_plan | cold_usd | H vs B-Guard | 0.452534 | False |
| cold_with_plan | project_cached_usd | H vs B | 1.68672 | False |
| cold_with_plan | project_cached_usd | H vs B-Guard | 0.546729 | False |
| amortized_3seed_with_plan | cold_usd | H vs B | 2.67514 | False |
| amortized_3seed_with_plan | cold_usd | H vs B-Guard | 0.452534 | False |
| amortized_3seed_with_plan | project_cached_usd | H vs B | 1.68672 | False |
| amortized_3seed_with_plan | project_cached_usd | H vs B-Guard | 0.546729 | False |

## H-P-Stress-EA stages and V1 telemetry

| Event | Count or ratio | Rate |
| --- | --- | --- |
| local accepted | 12 | 0.2 |
| local accepted hidden pass | 12 | — |
| local accepted wrong | 0 | — |
| stage2 entered | 48 | 0.8 |
| frontier guard fired | 44 | 0.733333 |
| frontier guard hidden pass | 39 | — |
| guard rate among stage2 | 0.916667 | — |
| fallback diagnostic count | 0 | — |
| V1 evaluated | 13 | 0.216667 |
| V1 triggers | 4 | 0.0666667 |
| V1 sandbox runs | 3 | 0.05 |
| V1 abstentions | 1 | 0.0166667 |
| V1 coverage among triggered | — | 0.75 |
| V1 coverage among evaluated | — | 0.230769 |
| C+ replan trigger (60 observed) | 8 | 0.133333 |
| G replan trigger (60 observed) | 8 | 0.133333 |

V1 sandbox count source is sealed native verifier records.

## Judge-defect sensitivity

No judge adjudication package was supplied.
