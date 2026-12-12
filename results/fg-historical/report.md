# Historical A–G benchmark comparison

F uses frozen F3-verify with A4 stress triggering. G uses frozen strict G3-replan.
This retrospective extension reused the original 60 AtCoder tasks, public and hidden suites, and task-specific plan-v1 artifacts. Seeds were 2108, 2109 and 2110.

A4 stress triggering was chosen after the FG3 pilot and frozen before this extension.

Original A–E archive at b4d944ce78efd53c1b712275c1c713441aac36e4 (bf160d8958549e2c0957b4be1034fa6905201d0f execution). [Official A–E report](https://github.com/ZheZhang130/Automated-Reasoning/blob/b4d944ce78efd53c1b712275c1c713441aac36e4/results/final-main/report/report.md)

The historical F/G campaign is incomplete.

- 4 scheduled F/G cells lack valid hidden scores.
- fg-history-gpu-s2108 stopped with 1 capped infrastructure cells and used selective scoring.
- fg-history-gpu-s2110 stopped with 3 capped infrastructure cells and used selective scoring.

Selective offline scoring recovered 119 valid outcomes from fg-history-gpu-s2108. Unresolved states at the retry cap were `fg-history-gpu-s2108-arc194_c-F-s2108`.

Selective offline scoring recovered 117 valid outcomes from fg-history-gpu-s2110. Unresolved states at the retry cap were `fg-history-gpu-s2110-abc391_d-F-s2110`, `fg-history-gpu-s2110-arc191_d-F-s2110`, `fg-history-gpu-s2110-arc191_d-G-s2110`.

## Correctness

| Condition | Assigned | Scored | Pass | Pass@1 on scored | Pass@2 | Pass@3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 180 | 180 | 96 | 53.3% | 56.1% | 56.7% |
| B | 180 | 180 | 174 | 96.7% | 96.7% | 96.7% |
| C | 180 | 180 | 129 | 71.7% | 76.1% | 78.3% |
| D | 180 | 180 | 98 | 54.4% | 57.2% | 58.3% |
| E | 180 | 180 | 99 | 55.0% | 57.8% | 58.3% |
| F | 180 | 177 | 132 | 74.6% | 82.5% | 86.0% |
| G | 180 | 179 | 151 | 84.4% | 91.0% | 91.5% |

Pass@2 and pass@3 use the original combinatorial estimator on tasks with all assigned seeds scored. Attempts share task-specific plans and, for F, a task-specific specification bank. An oracle is implicit in the any-pass metric. Task-cluster intervals and assigned-denominator bounds are in the machine-readable summary.

| Difficulty | A | B | C | D | E | F | G |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| easy | 59/60 | 60/60 | 60/60 | 60/60 | 60/60 | 58/60 | 60/60 |
| medium | 32/60 | 57/60 | 50/60 | 33/60 | 34/60 | 53/59 | 53/60 |
| hard | 5/60 | 57/60 | 19/60 | 5/60 | 5/60 | 21/58 | 38/59 |

## Sensitivity

The symmetric judge sensitivity drops all cells for abc388_d (output cap) and abc392_f (invalid hidden cases). Primary scoring preserves both tasks and the historical judge.

| Condition | Assigned | Scored | Pass | Pass@1 on scored | Pass@2 | Pass@3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 174 | 174 | 96 | 55.2% | 58.0% | 58.6% |
| B | 174 | 174 | 174 | 100.0% | 100.0% | 100.0% |
| C | 174 | 174 | 129 | 74.1% | 78.7% | 81.0% |
| D | 174 | 174 | 98 | 56.3% | 59.2% | 60.3% |
| E | 174 | 174 | 99 | 56.9% | 59.8% | 60.3% |
| F | 174 | 171 | 132 | 77.2% | 85.5% | 89.1% |
| G | 174 | 173 | 151 | 87.3% | 94.2% | 94.7% |

The all-seven-scored view removes unresolved task/seed cells symmetrically.

| Condition | Assigned | Scored | Pass | Pass@1 on scored | Pass@2 | Pass@3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 177 | 177 | 96 | 54.2% | 56.1% | 59.6% |
| B | 177 | 177 | 171 | 96.6% | 96.7% | 96.5% |
| C | 177 | 177 | 128 | 72.3% | 75.0% | 80.7% |
| D | 177 | 177 | 98 | 55.4% | 57.2% | 61.4% |
| E | 177 | 177 | 99 | 55.9% | 57.8% | 61.4% |
| F | 177 | 177 | 132 | 74.6% | 81.7% | 86.0% |
| G | 177 | 177 | 150 | 84.7% | 89.4% | 93.0% |

| Additional development exposure | A | B | C | D | E | F | G |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| documented development | 64/147 | 141/147 | 96/147 | 66/147 | 67/147 | 99/144 | 118/146 |
| no additional development recorded | 32/33 | 33/33 | 33/33 | 32/33 | 32/33 | 33/33 | 33/33 |

## Task-matched historical differences

| Comparison | Common pairs | Gains | Losses | Task mean Δ [95% interval] |
| --- | ---: | ---: | ---: | ---: |
| F vs C | 177 | 13 | 9 | 0.031 [-0.028, 0.092] |
| G vs C | 177 | 25 | 3 | 0.125 [0.064, 0.192] |
| F vs G | 177 | 4 | 22 | -0.094 [-0.161, -0.033] |
| F vs B | 177 | 0 | 39 | -0.225 [-0.286, -0.161] |
| G vs B | 177 | 0 | 21 | -0.131 [-0.194, -0.072] |

These are descriptive changes in archived task/seed outcomes. The percentile intervals resample whole tasks within difficulty. The matching identifies corresponding cells. Runtime and chronology still confound interpretation of intervention effects.

## Frontier expenditure and latency

This campaign reserved 99 API requests in the ledger. Known token-derived spend was $1.353238, and conservative ledger accounting was $8.119428. 0 ledger entries lacked usage. The standard figure applies the frozen ledger rates to total input and output usage. It does not deduct cached-input discounts. Invoice totals are unavailable here.

The provider reports 279,794 input tokens (55,266 cached) and 79,365 completion tokens (5,430 reasoning).

| Arm | Requests | Frontier tokens | Token-derived USD | USD/pass | Cold USD/attempt | 3-seed amortized USD/attempt | Median wall s | Local inference h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 0 | 0 | 0.00000 | 0.00000 | 0.00000 | 0.00000 | 42.0 | 3.05 |
| B | 571 | 650978 | 2.13879 | 0.01229 | 0.01188 | 0.01188 | 12.0 | 0.00 |
| C | 60 | 84463 | 0.57071 | 0.00442 | 0.00951 | 0.00317 | 15.8 | 1.87 |
| D | 60 | 65993 | 0.35241 | 0.00360 | 0.00587 | 0.00196 | 29.5 | 3.09 |
| E | 33 | 81944 | 0.25943 | 0.00262 | 0.00144 | 0.00144 | 39.3 | 3.04 |
| F | 60 | 147038 | 0.75184 | 0.00570 | 0.01931 | 0.00735 | 34.5 | 1.93 |
| G | 39 | 212121 | 0.60140 | 0.00398 | 0.01285 | 0.00651 | 16.6 | 1.28 |

F/G cold estimates charge a full archival plan to each seed and F specification authoring to each F attempt that reached its first authoritative public pass. The amortized estimates share these one-off artifacts across the three seeds. Measured wall time includes observed pipeline waits and excludes offline hidden scoring and original plan generation. The inference-duration sum uses captured local runner telemetry. GPU energy is unmeasured. Original report latency definitions and original study accounting remain available in the archival report. The Windows runner reads its historical server log path for context events. The isolated 0.40.19 process logs separately, so per-run context-event counts can be incomplete. Reply-cap truncations come from captured responses and explicit context errors from exit records.

Recovery preserved 9 set-aside attempts, including 9 with an Ollama connection reset. Their captured local inference adds 26.34 minutes to the primary-attempt totals above. A connection reset near the context limit does not establish the underlying cause.

## Intervention behavior

| Arm | Reached public evidence | Triggers | Reviews requested | Delivered | Abstained | Delivered and hidden pass | Public pass after delivery | F rollbacks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| F | 140 | 7 | 7 | 7 | 0 | 4 | 7 | 0 |
| G | 37 | 37 | 37 | 37 | 0 | 29 | 29 | 0 |

F reviews selected programs after public success and admitted verification evidence. G reviews selected programs after a qualifying public failure under the frozen budget guards. Delivery-subset outcomes reflect different selection policies. Gate and admission labels, candidate-hash validity, delivery decisions, rechecks, limits and token counts are in the summary and F/G cells.

- F had 0 delivered cells with identical captured pre-delivery request prefixes and 6 with divergent prefixes. 0 scored pairs also shared aligned responses and trigger-candidate bytes, with 0 gains and 0 losses relative to archived C. Even this prefix-matched subset spans different Ollama runtimes.
- G had 0 delivered cells with identical captured pre-delivery request prefixes and 35 with divergent prefixes. 0 scored pairs also shared aligned responses and trigger-candidate bytes, with 0 gains and 0 losses relative to archived C. Even this prefix-matched subset spans different Ollama runtimes.

## Comparability and reproducibility

Original A–E local execution used Ollama 0.40.17. F/G used the isolated pinned 0.40.19 runtime. Identical seeds, model weights and sampling configuration can yield different trajectories across runtime versions. FG1 observed divergent trajectories on all five tested historical C cases. The separate execution dates, prior development exposure, shared artifacts and known judge defects limit the retrospective comparison. The original 60 were previously evaluated. Exposure labels record further documented experimental use. Training-data contamination and undocumented exposure remain unknown. B is a historical frontier reference.

The export manifest hashes each released file. The bindings file records the pinned source, prompt, suite, plan, config and environment fingerprints. Private suites, raw model and provider payloads, code submissions, full logs and workspace snapshots stay in the campaign study root under judge, runs, ops-logs and artifacts. The sanitized ledger preserves request indexes, recorded usage and charges. The original A–E export contains the original aggregate verification evidence.
