# FG5 exploratory validation results

The preregistered outcome is **retain F3-A4**. The development screen failed for both candidates. On the
one-seed development cohort, F5-exec passed 7/11, versus 6/11 each for C, C-refined and F5-spec. P3 named
F5-exec as the exploratory finalist and recorded `dev_screen_passed=false` while validation was sealed.
The validation results below are **exploratory under a user-approved deviation from
`01_STAGE_A_AND_PREREG.md`**. The adoption thresholds are those in §6. See the
[preregistration](01_STAGE_A_AND_PREREG.md) and [development results](03_DEV_RESULTS.md).

F5-exec tied C and F3-A4 at **13/18** and led C-refined by one cell, with a positive difference on
one task. It failed V1 and V2 and passed V3. Its cold cost per hidden pass was USD 0.048714 versus
USD 0.026513 for F3-A4. Neither path in the replacement rule cleared.

## User-approved deviations

- Development used the first archived seed per task to save GPU time, yielding 11 cells per arm instead of 21.
- Validation proceeded after the development screen failed. The validation arms are C, C-refined, the
  selected F5-exec policy and F3-A4, on six fresh hard tasks with seeds 2108–2110. F5-spec contributed
  the inherited review decisions for F5-exec. It had no separately scheduled validation arm.
- The Gemini G1 blinded revision audit and final independent audits by Codex Astra A1 and Gemini A2 were
  skipped. Development criterion 5 therefore remains unassessed. The case notes below use operator
  inspection of recorded reviews and run telemetry.

## Run completion and unsealing

Validation C ran outcome-blind on the unchanged C path at `0f2168a`. The intervention batches ran at
the detached runner's `4ff9a4e`. All three driver batches used `noeval`. Before unsealing, P4 verified
all three completion markers, the manifest-to-result identities, terminal statuses, absence of evaluation
directories and zero infrastructure errors or archived retries. P4 logged unsealing at
`2026-12-11T11:05:52.4257499-05:00` and used the frozen `fg evaluate` command from `ar-fg5-run`.
The hidden judge ran offline after coding. Plan authoring, translator checks and F3-A4 decisions had
already finished when hidden scoring began.

| Batch | Unique runs | Arm cells carried from C | Recorded runner wall minutes |
| --- | ---: | ---: | ---: |
| `f5v-c` | 18 | 0 | 16.399 |
| `f5v-plans` | 9 | 27 | 8.421 |
| `f5v-f3` | 13 | 5 | 8.334 |
| Total | 40 | 32 | 33.153 |

The planning batch executed six changed C-refined plans and three changed F5-exec plans at the
task–seed level. The F3-A4 batch forked all 13 cells where C reached an authoritative public pass. Each
fork matched C's first-pass action and candidate SHA-256. All 12 nontriggered forks also matched C's
final submission bytes. The five cells without an authoritative C public pass carry forward C's scores.
The standard analyzer joins the planning outcomes and the explicit 18-cell F3-A4 status map,
`f5/f5-validation-f3-status.json`, and writes `f5/f5-validation-analysis.{json,md}` in the study root.
All 40 evaluation records used the same hidden-suite hash and matched their scheduled task, seed and
run. The evaluator and analyzer used LiteLLM's local price-map fallback after a certificate
verification error. The cost calculations use the stored ledger values.

## Hidden outcomes

Each entry is the exact-output judge's pass or candidate failure. The comparator source marks
whether F3-A4 used its evaluated fork or carried forward the paired C score.

| Task@seed | C | C-refined | F5-exec | F3-A4 | F3-A4 source |
| --- | --- | --- | --- | --- | --- |
| `abc364_f@2108` | Fail | Fail | Fail | Fail | Fork |
| `abc364_f@2109` | Fail | Fail | Fail | Fail | C carry |
| `abc364_f@2110` | Fail | Fail | Fail | Fail | C carry |
| `abc364_e@2108` | Pass | Fail | Pass | Pass | Fork |
| `abc364_e@2109` | Fail | Fail | Fail | Fail | C carry |
| `abc364_e@2110` | Pass | Fail | Pass | Pass | C carry |
| `abc361_e@2108` | Pass | Pass | Pass | Pass | Fork |
| `abc361_e@2109` | Pass | Pass | Pass | Pass | Fork |
| `abc361_e@2110` | Pass | Pass | Pass | Pass | Fork |
| `abc362_e@2108` | Pass | Pass | Pass | Pass | Fork |
| `abc362_e@2109` | Pass | Pass | Pass | Pass | Fork |
| `abc362_e@2110` | Fail | Pass | Fail | Fail | C carry |
| `abc371_e@2108` | Pass | Pass | Pass | Pass | Fork |
| `abc371_e@2109` | Pass | Pass | Pass | Pass | Fork |
| `abc371_e@2110` | Pass | Pass | Pass | Pass | Fork |
| `abc356_e@2108` | Pass | Pass | Pass | Pass | Fork |
| `abc356_e@2109` | Pass | Pass | Pass | Pass | Fork |
| `abc356_e@2110` | Pass | Pass | Pass | Pass | Fork |

| Arm | Hidden passes | Candidate failures | Scored / assigned | Pass rate |
| --- | ---: | ---: | ---: | ---: |
| C | 13 | 5 | 18/18 | 72.2% |
| C-refined | 12 | 6 | 18/18 | 66.7% |
| F5-exec | 13 | 5 | 18/18 | 72.2% |
| F3-A4 | 13 | 5 | 18/18 | 72.2% |

## Paired results

Each task contributes three paired seeds. Entries show rescues / regressions / net for the
first-named policy against the second. A rescue is a pass against a failed baseline, and a regression
is a failure against a passing baseline.

| Task | C-refined vs C | F5-exec vs C | F5-exec vs C-refined | F5-exec vs F3-A4 | F3-A4 vs C |
| --- | ---: | ---: | ---: | ---: | ---: |
| `abc364_f` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `abc364_e` | 0 / 2 / −2 | 0 / 0 / 0 | 2 / 0 / +2 | 0 / 0 / 0 | 0 / 0 / 0 |
| `abc361_e` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `abc362_e` | 1 / 0 / +1 | 0 / 0 / 0 | 0 / 1 / −1 | 0 / 0 / 0 | 0 / 0 / 0 |
| `abc371_e` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `abc356_e` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Total | 1 / 2 / −1 | 0 / 0 / 0 | 2 / 1 / +1 | 0 / 0 / 0 | 0 / 0 / 0 |

| Comparison | Scored pairs | Tasks with positive net | Two-sided task sign-flip p | Task bootstrap 95% net interval |
| --- | ---: | ---: | ---: | ---: |
| C-refined vs C | 18 | 1 | 1.00 | [−6, +3] |
| F5-exec vs C | 18 | 0 | 1.00 | [0, 0] |
| F5-exec vs C-refined | 18 | 1 | 1.00 | [−3, +6] |
| F5-exec vs F3-A4 | 18 | 0 | 1.00 | [0, 0] |
| F3-A4 vs C | 18 | 0 | 1.00 | [0, 0] |

Sign flips and the 2,000 bootstrap draws use the six task clusters and are descriptive. A `[0, 0]`
interval arises when every observed task-level net is zero. The F5-exec advantage over C-refined
comes from preserving two C passes on `abc364_e`, offset by the C-refined rescue on `abc362_e`.

There were zero run or judge infrastructure errors, zero reruns and zero missing evaluations.
Sensitivity excluding residual infrastructure therefore leaves all 18 cells per arm, all paired
results and the decision identical.

## Local telemetry

| Arm | First public pass reached | First pass action, median [range] | Public pass / hidden fail | Zero-action / missing | 4,096-token truncations | Action / repair limit exits | Coding min | Runner wall min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 13 | 2 [2, 8] | 1 | 0 / 0 | 4 | 4 / 1 | 16.181 | 16.399 |
| C-refined | 13 | 2 [2, 8] | 1 | 0 / 0 | 4 | 4 / 1 | 17.345 | 17.566 |
| F5-exec | 13 | 2 [2, 8] | 1 | 0 / 0 | 4 | 4 / 1 | 16.129 | 16.349 |
| F3-A4 | 13 | 2 [2, 8] | 1 | 0 / 0 | 4 | 4 / 2 | 17.488 | 19.016 |

All remaining exits were submissions. Arm totals include carry-forwards, and coding minutes use
net local coding time. Unique executed runs account for the 33.153 runner wall minutes above,
which measure run time on the GPU chain including setup and verification.

## Plan and gate telemetry

| Task | C-refined verdict and word delta | F5-spec verdict inherited by F5-exec and word delta | Translator public / small checks passed | F3-A4 spec-payable cells |
| --- | --- | --- | ---: | ---: |
| `abc364_f` | KEEP / 0 | KEEP / 0 | 3 / 26 | 1 |
| `abc364_e` | REVISE / −40 | KEEP / 0 | 4 / 26 | 1 |
| `abc361_e` | KEEP / 0 | KEEP / 0 | 2 / 26 | 3 |
| `abc362_e` | REVISE / −135 | KEEP / 0 | 3 / 21 | 2 |
| `abc371_e` | KEEP / 0 | KEEP / 0 | 2 / 23 | 3 |
| `abc356_e` | KEEP / 0 | REVISE / −133 | 3 / 26 | 3 |
| Total | 4 KEEP, 2 REVISE | 5 KEEP, 1 REVISE | 17 / 148 | 13 |

Word deltas use the exact delivered plan relative to plan-v1. All six statement-only spec banks passed
reference and full property admission. All six translations parsed, and every small check had a
reference comparison. The translator ran the public and small suites, with zero reproduced
discrepancies, zero false discrepancies to classify and zero direct F5-exec reviews. The one inherited
revision cited POST-1 and a validated example. F3-A4 ran 13 first-pass gates with 12 PASS and one
`STRESS_FAILURE`. All 13 reused the banks authored during validation preparation. The stress failure
triggered one fresh frontier review, delivered as REPAIR, followed by one public-only rollback.

## Representative cases

- **`abc356_e`**. The spec-conditioned review used POST-1 and a validated example to flag that Python
  true division could produce a decimal output where the task expects an integer. It made integer
  division explicit in the plan. The translator had already passed its checks on the original plan.
  All three C submissions used integer division, and both C and F5-exec passed all three seeds.
- **`abc364_e`**. C-refined added reachable-range bounds and an unreachable-state sentinel to the
  dynamic-programming scan. All three revised runs reached the action limit without a public pass.
  Hidden passes fell from two to zero, including a 27/28 hidden-test result at seed 2108. At seed
  2110 the C submission passed hidden scoring after the action limit, with no authoritative public pass
  recorded during coding. F5-exec inherited KEEP and retained both C hidden passes.
- **`abc362_e`**. C-refined specified the arithmetic-subsequence DP's one-based array layout and
  inclusive length bounds. Its seed-2110 run reached a public pass at action 2 and passed hidden
  scoring. C and F5-exec failed on that seed. Both earlier seeds passed in all three planning arms.
- **`abc364_f@2108`**. F3-A4 detected a stress timeout on the shared first public pass at action 8.
  The reviewed run reached the repair limit without regaining a public pass after the review, and
  public-only rollback restored the exact baseline submission. C and the F3-A4 fork each passed
  13/28 hidden tests. This was the sole public-pass/hidden-fail cell in every arm.

## Ledger reconciliation

All dollar figures are standard USD unless marked conservative. The policy costs use
`api-ledger-fg3.json`, matched by task, prompt and request ID to the plan, spec, review and
translator artifacts. The F3-review-v1 match also uses the message and candidate hashes from the
fork. All 31 validation-linked requests completed with recorded costs. There were zero failed
requests, retries, cached F3 reviews or unknown costs in this cohort. The 31 calls include the six
baseline plans authored before the registered 45-request preparation and intervention budget.

| Ledger component | Actual requests | Actual standard USD |
| --- | ---: | ---: |
| plan-v1 | 6 | 0.051926 |
| F3-spec-v1 | 6 | 0.082566 |
| C-refined-v2 | 6 | 0.044162 |
| F5-spec-v2 | 6 | 0.049762 |
| F5-model-v1 | 6 | 0.026840 |
| F5-exec-v2 | 0 | 0.000000 |
| F3-review-v1 | 1 | 0.013836 |
| Total including the early baseline | 31 | 0.269092 |

| Ledger checkpoint | Requests | Standard USD | Conservative USD |
| --- | ---: | ---: | ---: |
| P3 baseline, after development | 460/550 | 4.553140 | 27.318840 |
| P3 close, before intervention chain | 484/550 | 4.756470 | 28.538820 |
| P4 opening and close | 485/550 | 4.770306 | 28.621836 |
| Validation budget use since P3 baseline | 25/45 | 0.217166 | 1.302996 |

The stage used 24 preparation requests and one F3-A4 review, within both the 45-request validation
budget and six-review F3-A4 allocation. The hard ledger caps were 550 requests and USD 45
conservative. P4 evaluation and analysis made zero paid API requests.

Cold cost charges each task–seed attempt its applicable authoring costs even if the experiment
reused an artifact. C-refined pays for plan-v1 and its own review. F5-exec pays for plan-v1, the spec,
the inherited F5-spec review and the translator on every attempt. No direct F5-exec call was made.
F3-A4 pays for plan-v1 on each attempt and for a spec only on each of the 13 cells with an
authoritative first public pass. Its USD 0.344672 cold total comprises USD 0.155778 for plans,
USD 0.175058 for eligible specs and USD 0.013836 for the one actual review.

For each policy, the three-seed amortisation shares a task's plan and preimplementation calls across
its three seeds. F3-A4 pays once for the task's reusable bank if any seed reached a first public pass,
and adds the actual triggered-review cost to the reviewed seed. Every task had at least one
F3-A4-payable seed. Each row prices the policy independently. The replacement rule uses cold costs.

| Arm | Cold total USD | Cold USD/attempt | Cold USD/hidden pass | Three-seed total USD | Three-seed USD/attempt | Three-seed USD/hidden pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 0.155778 | 0.008654 | 0.011983 | 0.051926 | 0.002885 | 0.003994 |
| C-refined | 0.288264 | 0.016015 | 0.024022 | 0.096088 | 0.005338 | 0.008007 |
| F5-exec | 0.633282 | 0.035182 | 0.048714 | 0.211094 | 0.011727 | 0.016238 |
| F3-A4 | 0.344672 | 0.019148 | 0.026513 | 0.148328 | 0.008240 | 0.011410 |

## Preregistered criteria applied to the exploratory data

The strict preregistered decision remains **retain F3-A4** because neither development
candidate advanced. The following applies the unchanged validation and replacement thresholds
to the exploratory data.

| Criterion (§6) | Required | Observed | Result |
| --- | --- | --- | --- |
| V1 | Net ≥ +2 vs C on ≥ 2 tasks | Net 0 on 0 improving tasks | Fail |
| V2 | Net ≥ +1 vs C-refined and positive task net on ≥ 2 tasks | Net +1, with positive net on 1 task | Fail |
| V3 | ≤ 1 regression vs C | 0 regressions | Pass |
| F3-A4 replacement, first path | Net ≥ +2 vs F3-A4 and cold USD/hidden pass ≤ 1.25× F3-A4 | Net 0. USD 0.048714 vs the USD 0.033142 ceiling | Fail |
| F3-A4 replacement, second path | Net ≥ 0 vs F3-A4 and cold USD/attempt ≥ 20% lower | Net 0. USD 0.035182 vs the USD 0.015319 ceiling, a cost 83.7% above F3-A4 | Fail |

F5-exec failed the joint V1–V3 screen and both replacement paths, so the exploratory data also
support retaining F3-A4. The registered complementary-mechanism criterion requires all of V1–V3
and was unmet. In these six tasks the translator triggered zero direct reviews and F5-exec delivered
the F5-spec decisions, so the cohort contains no activation of discrepancy-conditioned review.
