# FG5 development results and validation handoff

**Finalist Y = F5-exec (X). `dev_screen_passed = false`.** The operator recorded the exploratory choice before validation authoring and while all validation hidden outcomes were sealed. X scored 7/11, one more hidden pass than F5-spec (T), with zero regressions versus C. This selection implements the user-approved validation deviation after both candidates failed the registered screen.

## User-approved deviations from the preregistration (2026-12-11)

1. Development used the first archived seed for each task in `f5-dev-cohort-1seed.json`, for 11 cells per arm in place of 21, to save GPU time.
2. The Gemini G1 blinded revision audit was skipped at the user's request. Criterion 5 is unassessed. The later independent audits by Codex Astra A1 and Gemini A2 were also skipped at the user's request.
3. The six-task, three-seed validation proceeds for C-refined, finalist F5-exec and F3-A4 under the user-approved unconditional-validation deviation. This validation is exploratory because the development screen failed. All arms must finish before hidden scoring, and the preregistered F3-A4 replacement rule applies.

## Development outcomes

The driver evaluated all 12 scheduled runs in `f5d-plans), with zero infrastructure errors and zero reruns. Rerunning the registered analyzer from detached runner `4ff9a4e` reproduced both `f5-dev-analysis.json` and `f5-dev-analysis.md` byte for byte. All 11 cells per planning arm scored. Identical plans reused archived C outcomes or a shared changed-plan run at the same task and seed.

| Arm | Hidden passes | Stratum I | Stratum S | Stratum D |
| --- | ---: | ---: | ---: | ---: |
| C | 6/11 | 2/7 | 3/3 | 1/1 |
| C-refined (R) | 6/11 | 2/7 | 3/3 | 1/1 |
| F5-spec (T) | 6/11 | 3/7 | 3/3 | 0/1 |
| F5-exec (X) | 7/11 | 3/7 | 3/3 | 1/1 |
| F3-A4 (descriptive) | 6/11 | 2/7 | 3/3 | 1/1 |

Each paired entry is rescues / regressions / net, with 11 aligned cells overall. Every stratum S entry is 0 / 0 / 0.

| Comparison | Overall | I (7) | D (1) | Task-level differences |
| --- | --- | --- | --- | --- |
| R vs C | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | All ties |
| T vs C | 1 / 1 / 0 | 1 / 0 / +1 | 0 / 1 / −1 | `abc357_e` +1, `abc383_d` −1 |
| X vs C | 1 / 0 / +1 | 1 / 0 / +1 | 0 / 0 / 0 | `abc357_e` +1 |
| T vs R | 1 / 1 / 0 | 1 / 0 / +1 | 0 / 1 / −1 | `abc357_e` +1, `abc383_d` −1 |
| X vs R | 1 / 0 / +1 | 1 / 0 / +1 | 0 / 0 / 0 | `abc357_e` +1 |
| X vs T | 1 / 0 / +1 | 0 / 0 / 0 | 1 / 0 / +1 | `abc383_d` +1 |

The two-sided task sign-flip p-value is 1.00 for each comparison. The analyzer's descriptive task-bootstrap 95% net intervals are [0, 0] for R vs C, [−3, +3] for both T comparisons, and [0, +3] for all three X comparisons.

### Descriptive F3-A4 reconstruction

| Development state | C result | F3-A4 result | Source |
| --- | --- | --- | --- |
| `abc391_g@2120` | Fail | Fail | C carry-forward |
| `abc367_g@2108` | Missing | Missing | C carry-forward |
| `arc194_c@2120` | Missing | Missing | C carry-forward |
| `abc357_e@2108` | Fail | Fail | C carry-forward |
| `abc376_c@2120` | Pass | Pass | `f3dv` |
| `abc380_f@2120` | Pass | Pass | `f3dv` |
| `abc372_f@2108` | Fail | Fail | C carry-forward |
| `arc181_b@2108` | Pass | Pass | `pilot-fv` |
| `abc366_f@2108` | Pass | Pass | `pilot-fv` |
| `abc359_c@2108` | Pass | Pass | `pilot-fv` |
| `abc383_d@2109` | Pass | Pass | `f3dv` |

The five C carry-forwards never reached an authoritative public pass. The six archived F3 forks passed the gate with zero stress timeouts and made zero review calls. Their submissions match C byte for byte, and the recorded gate counts imply the same decision under A4's stress trigger. F3-A4 ties C in every cell, so the paired differences versus F3-A4 equal those versus C.

## Plan decisions and unblinded inspection

| Arm | Paid reviews | Inherited decisions | Delivered KEEP | Delivered REVISE | Word delta on REVISE, median [range] |
| --- | ---: | ---: | ---: | ---: | ---: |
| R | 11 | 0 | 5/11 | 6/11 | −83 [−164, −29] |
| T | 10 | 1 | 5/11 | 6/11 | −77.5 [−170, −56] |
| X | 1 | 10 | 5/11 | 6/11 | −71.5 [−170, −53] |

All direct reviews parsed. All 11 translations parsed. The check recorded nine passes, one task with no fully admitted bank, and one reproduced discrepancy. `abc383_d` was the single genuine plan discrepancy in the operator's unblinded inspection. Zero reproduced discrepancies were attributed to translator error. The `abc367_g` translator timed out on one public case and seven generated cases of unverified size, outside the frozen trigger. T and X inherited R for `arc194_c` because the reference was unverified. X inherited T on another nine tasks. See [P2 plan decisions and costs](03a_DEV_REVIEWS.md) for the task-level records.

The following cases come from unblinded comparisons of the findings, delivered plans and development run records. The user skipped the Gemini G1 blinded revision audit, so criterion 5 remains unassessed.

- **`abc357_e@2108`.** T's delivered plan ties the reachability sum to the brute-force reference and spells out the diagonal, successor-edge and component obligations. Both R and T specify zero-based indices, a deque, positive residual in-degree and a zero count sentinel. C never passed public tests. R passed at action 3 and failed two hidden cases. T passed at action 2 and scored a hidden pass, which X inherited. The shared implementation instructions leave the cause of that outcome difference unresolved.
- **`abc383_d@2109`.** The translator reproduced output `0` on generated input `36`, where the independent reference returns `1`. The original fourth-root bound wrongly excludes the prime product `2 × 3`. T's findings cited validated input `37`, and R independently derived the same square-root correction. All three revisions fixed that bound on inspection. C, R and X scored hidden passes. T reached the repair limit without a public pass. The difference between X and T is one local run on this task.
- **`abc367_g@2108`.** R and T specified exact integer butterflies for the weight transform. T also limited row construction to the largest queried row and explicitly cited POST-1 through POST-4 when discussing output and boundary obligations. All four policies produced zero actions and no submission, each with three 4,096-token truncations. X reused T's run.
- **`arc194_c@2120`.** R clarified both binary-search tie boundaries and the descending removal list. T and X inherited that revision. Archived C and the shared revised-plan run both ended with zero actions, three 4,096-token truncations and no submission.

## Local telemetry and development cost

| Arm | Public passes | First public pass action, median [range] | Public pass / hidden fail | Zero-action / missing | 4,096-token truncations | Action / repair limit exits | Coding min | Runner wall min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 6 | 2 [2, 14] | 0 | 2 / 2 | 10 | 2 / 1 | 18.225 | 18.358 |
| R | 7 | 2 [2, 14] | 1 | 2 / 2 | 8 | 1 / 1 | 14.315 | 14.446 |
| T | 6 | 2 [2, 14] | 0 | 2 / 2 | 9 | 2 / 1 | 16.193 | 16.327 |
| X | 7 | 2 [2, 14] | 0 | 2 / 2 | 9 | 2 / 0 | 16.302 | 16.433 |

Per-arm times include reused runs. Summing runner wall time once per executed development run gives 16.505 minutes across the 12 unique runs. The chain's batch wall time was 17 minutes before offline evaluation.

| Arm | Cold standard USD total | USD/attempt | USD/hidden pass | USD/attempt at three seeds |
| --- | ---: | ---: | ---: | ---: |
| C | 0.130352 | 0.011850 | 0.021725 | 0.003950 |
| R | 0.249838 | 0.022713 | 0.041640 | 0.007571 |
| T | 0.435416 | 0.039583 | 0.072569 | 0.013194 |
| X | 0.496546 | 0.045141 | 0.070935 | 0.015047 |
| F3-A4 (descriptive) | 0.211382 | 0.019217 | 0.035230 | 0.006406 |

The analyzer uses historical plan and spec costs plus each policy's applicable review and translation calls. The three-seed column shares authoring costs across three attempts per task at the observed one-seed mix. For F3-A4, the cold reconstruction adds USD 0.081030 for the six spec bundles payable at public pass to C's USD 0.130352 plan cost. This charges archived spec authoring even where the historical fork reused the bundle. All six historical F3 forks made zero review calls.

The FG5 development ledger moved from 427/550 requests and USD 4.22295 standard / 25.33768 conservative to 460/550 and USD 4.55314 standard / 27.31884 conservative. P2 spent 33 of 50 development requests and USD 0.33019 standard / 1.98116 conservative, comprising 11 R reviews, 10 T reviews, 11 translations and one X review. All 33 completed with recorded costs and zero retries. P3 verification reran only the analyzer. Its price-map fetch reported a TLS certificate error and used LiteLLM's local fallback. Both analysis outputs matched the saved files exactly.

## Preregistered development screen

| Criterion (§6) | F5-spec | F5-exec |
| --- | --- | --- |
| 1. Net ≥ +2 vs C on ≥ 2 tasks | Fail. Net 0, one improving task. | Fail. Net +1, one improving task. |
| 2. Net ≥ +1 vs R and ≥ 1 improving task | Fail. Net 0, one improving task. | Pass. Net +1 on `abc357_e`. |
| 3. Zero S/D regressions and ≤ 1 overall vs C | Fail. One D regression, one overall. | Pass. Zero regressions. |
| 4. Zero-action/missing ≤ C + 1 | Pass. Two cells, equal to C. | Pass. Two cells, equal to C. |
| 5. A decisive change traceable in the blinded audit to spec material R lacked | Unassessed. G1 skipped at user request. | Unassessed. G1 skipped at user request. |
| X-over-T preference (≥ 2 genuine reproduced discrepancy tasks, ≥ +1 net vs T and zero extra regressions) | Applies to X. | Fail. One genuine reproduced discrepancy task. Net +1 and zero extra regressions. |
| Overall advancement | Fail | Fail |

R tied C on every hidden outcome. It passed Criteria 3 and 4 and failed Criterion 1, so it did not clear the standalone informal-review screen. Its extra public pass was on `abc357_e`.

## Exploratory validation preparation

The fixed cohort contains six fresh hard tasks at seeds 2108–2110. The driver had already completed the 18 C runs in `f5v-c` with scoring deferred. P3 used their public attempt logs solely to identify the cells eligible for an F3-A4 fork. All hidden scores remain sealed.

| Task | F3 resolution in this invocation | Properties admitted | Validation spec requests | Standard USD |
| --- | --- | ---: | ---: | ---: |
| `abc364_f` | `reused_bank` | 3/3 | 1 before resume | 0.015796 |
| `abc364_e` | `compiled_cached_bundle` | 4/4 | 1 before resume | 0.014234 |
| `abc361_e` | `authored` | 4/4 | 1 | 0.016126 |
| `abc362_e` | `authored` | 4/4 | 1 | 0.012580 |
| `abc371_e` | `authored` | 4/4 | 1 | 0.011396 |
| `abc356_e` | `authored` | 3/3 | 1 | 0.012434 |

The earlier P3 session stopped during spec preparation because of host idle timeout. This invocation verified and reused the existing `abc364_f` bank and compiled `abc364_e` from its verified cached bundle. Both paths used zero new API calls, and the existing artifacts retained their checksums. All six references passed admission, and all declared properties were admitted.

| Planning stage | Paid requests | Result | Standard USD |
| --- | ---: | --- | ---: |
| Statement-only F3 spec authoring | 6 | All six banks fully admitted | 0.082566 |
| C-refined review | 6 | 4 KEEP, 2 REVISE | 0.044162 |
| F5-spec review | 6 | 5 KEEP, 1 REVISE | 0.049762 |
| F5-model translation | 6 | 6 parsed, 6 local checks passed | 0.026840 |
| F5-exec review | 0 | 6 inherited F5-spec decisions | 0.000000 |
| Total | 24 | All requests completed, with zero retries | 0.203330 |

The six checks used public and generated inputs and reproduced zero discrepancies. F5-spec supplied all six delivered decisions for the F5-exec policy. It has no separately scheduled validation arm.

| Ledger checkpoint | Requests | Standard USD | Conservative USD |
| --- | ---: | ---: | ---: |
| Before validation preparation | 460/550 | 4.55314 | 27.31884 |
| At P3 resume | 462/550 | 4.58317 | 27.49902 |
| After validation preparation | 484/550 | 4.75647 | 28.53882 |
| Validation preparation increase | 24/45 | 0.20333 | 1.21998 |

This window includes the two pre-interruption spec calls. The six sealed C baseline plans were authored earlier and are outside this incremental preparation window. The ledger's hard caps remain 550 requests and USD 45 conservative. The validation stage has 21 requests remaining before the 45-request total. Even one review per scheduled F3 fork would fit that total. Actual F3 review usage will be available after the chain.

| Batch | Unique runs queued | Carried from `f5v-c` | Queue mode |
| --- | ---: | ---: | --- |
| `f5v-plans` | 9 (6 C-refined, 3 F5-exec) | 27 (12 C-refined, 15 F5-exec) | `noeval` |
| `f5v-f3` | 13 | 5 | `noeval` |

The planning manifests cover all 36 assigned cells with one record per arm, task and seed. F3-A4 uses the exact frozen F3 block from `f4v-f3.specs.json` and forks only on a recorded public pass, giving all 18 comparator cells. Both queue entries use the 1,100-second outer timeout in `E:\CSC2108Local\fg3-study\ops-logs\queue-fg5-val.txt`. The pipeline driver owns execution. The manifest builder used LiteLLM's local price-map fallback after a TLS certificate error and completed successfully.
