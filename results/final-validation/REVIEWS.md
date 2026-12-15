# Independent reviews and scientific synthesis

## How the reviews were run

* **When:** after sealing, scoring and analysis, against the draft package. Two independent read-only reviews
  ran in parallel through the local Codex CLI, on the user's ChatGPT subscription; no separately billed
  experimental API calls were made.
  * **GPT-6.2 Sol:** numerical and technical audit.
  * **GPT-6.2 Astra:** scientific interpretation.
* **Inputs:** the repository only (the sanitized package, frozen code and the H2 docs). Reviewers had no access to
  the private campaign root, task identities, statements, hidden tests or candidate code. Neither model played
  any part in execution, routing or scoring.
* **Disposition:** Claude Opus 5.5 (campaign supervisor) verified each finding against the data before applying
  it. The reviews below are verbatim, except that private absolute paths are rewritten as relative links and
  headings are demoted.

## Disposition of findings

| # | Finding (reviewer) | Verified? | Action |
| --- | --- | --- | --- |
| 1 | Double rounding: 35.3% → **35.2%** matched, 25.4% → **25.3%** cached observed (Sol) | Yes (35.247%, 25.346%) | Fixed in FINAL_REPORT and PAPER_HANDOFF |
| 2 | Request column should be "completed recurring"; H physical 107; 20 shared plans in total (Sol) | Yes | Fixed |
| 3 | H no-submission shown as 0 while the analyzer counts 1 (the unresolved cell) (Sol) | Yes | Shown as 1† with a note |
| 4 | "52 byte-identical": actually 51 identical + 1 joint no-submission (Sol, Astra) | Yes | Fixed everywhere |
| 5 | Judge screen ran before seal v1, not after (Sol) | Yes (03:07:05 < screen < 03:07:26) | Fixed |
| 6 | Halt total 11 min 44 s; elapsed 2 h 44 min 20 s; 03:07:04 vs 03:07:05 (Sol) | Yes | Fixed and explained |
| 7 | "V1 never changed a decision" is wrong: the abstention escalated a cell (Sol, Astra) | Yes | Rephrased; local alternative noted as unscored |
| 8 | Tied tasks can still change denominators and intervals if excluded (Sol, Astra) | Yes | Rephrased |
| 9 | Registered SVGs lack same-name CSVs; "334 paid requests" includes 1 failed; REVIEWS.md missing; `__pycache__` (Sol) | Yes | Fixed; cache removed and excluded from commit |
| 10 | "Frontier-level correctness" overstates; say tied on 59 resolved pairs (Astra) | Yes | Rephrased throughout |
| 11 | Label the two estimands (assigned yield vs resolved-seed task means) (Astra) | Yes | Added to the status block, §2 and the handoff |
| 12 | Guard ≈ 75% of matched saving; latency penalty measured vs B only; conservative operational basis makes H 12.0% dearer than B-Guard (Astra) | Yes (75.2%; $3.171 vs $2.831) | Added to §1, §6, §9 |
| 13 | "G is the stronger of the two" not supported; both G rescues on one task (Astra) | Yes (both on H02) | Rephrased |
| 14 | "Cohort harder for every arm" not supported for C+/H (Astra) | Yes | Rephrased |
| 15 | Concentration (H>G: 3 tasks; H>C+: 4 tasks); no multiplicity adjustment (Astra) | Yes | Added to §1 and limitations |
| 16 | Incident-sensitivity bounds (Astra) | Recomputed: H−C+ t lower bound stays > 0 (+0.5 / +0.3 pp at the extreme completions); H−G, G−C+ include 0 | Added as limitation 14 |
| 17 | Local accepts came from 5 tasks, none hard (Astra) | Yes (E01–E04, M08) | Added |
| 18 | The unread status of scoring v1 cannot be proven from the package (Sol, Astra) | Agreed | Added as limitation 15 |

No reviewer finding was rejected. Neither reviewer found an outcome-motivated classification or a path by which
hidden outcomes could have influenced any execution decision, classification or submission.

## Opus synthesis

* **H vs B (the strongest result).** H tied official B on all 59 resolved paired attempts and spent about a third
  less on frontier API calls. That spend difference is the most robust result in the study: 19 of 20 tasks were
  cheaper, and the paired CI excludes zero.
* **What it does not establish.** It does not establish equivalence. A 14.6% task-level loss bound remains, and
  one H attempt is unresolved after a provider error.
* **Where the saving comes from.** The read-only B-Guard reconstruction attributes about three quarters of the
  saving to stopping the frontier agent once its second action passes the public tests. The marginal saving from
  local execution and verification is small, statistically uncertain, and reverses under the conservative
  operational accounting that charges the failed request's reservation.
* **V1.** It rejected nothing on this cohort, so the project's verification mechanism has no observed benefit
  here.
* **H vs C+.** H was more accurate than evidence-free replanning (+15 pp, nominal CIs exclude zero, 4 tasks).
* **H vs G.** H was probably more accurate than evidence-informed augmentation (+11.7 pp), but that comparison is
  inconclusive.
* **G vs C+.** G's edge over C+ is two rescues on one task. The shared pre-trigger trajectories make the
  attribution clean but the evidence thin.
* **Cost depends on plan reuse.** Charging each attempt its own plan makes H cheaper than C+ and G. Sharing plans
  across three seeds makes the local-authorship arms the cheapest in frontier dollars, at roughly 4× the GPU time
  and with lower hard-task correctness.

These results answer the registered questions within a 20-task setting. They support a deployment-oriented
reading: guarded frontier execution is an efficient default when frontier implementation is acceptable, and
reasoning transfer into locally authored code remains the right tool when local authorship is required or plans
are reused heavily. They do not support a universal ranking.

---

## Review 1: GPT-6.2 Sol (numerical and technical audit), verbatim

#### VERIFIED

The 240 cells reconcile to 20 task clusters and 60 assigned attempts per arm. All headline pass counts, paired counts, and physical spend totals reproduce from the CSVs. I also reproduced the paired confidence intervals and the B-Guard cost reconstruction.

| Arm | Hidden passes | Unresolved | No submission, resolved | Easy / Medium / Hard passes |
|---|---:|---:|---:|---:|
| B | 54/60 | 0 | 0 | 12/12 · 21/24 · 21/24 |
| C+ | 44/60 | 0 | 2 | 12/12 · 19/24 · 13/24 |
| G | 46/60 | 0 | 2 | 12/12 · 19/24 · 15/24 |
| H | 53/60 | 1 | 0 | 12/12 · 21/24 · 20/24 |

H’s unresolved cell also had no submission. The analyzer therefore counts **one** H cell without a submission when unresolved cells are included. H’s pass bounds are **53–54/60**.

| Pair | Wins | Losses | Tie-pass | Tie-fail | Unresolved |
|---|---:|---:|---:|---:|---:|
| H–B | 0 | 0 | 53 | 6 | 1 |
| H–G | 7 | 0 | 46 | 6 | 1 |
| H–C+ | 9 | 0 | 44 | 6 | 1 |
| G–C+ | 2 | 0 | 44 | 14 | 0 |

**Ledger:** 334 requests, comprising B 191, C+ 8, G 8, H 107, and 20 shared plans. H had 106 completed requests and one HTTP error. The 333 completed rows total **$1.383532 standard**, **$1.1629002 cached**, and **$8.301192 conservative**. The held **$0.548250** raises physical conservative spend to **$8.849442**. FG had 219 requests and $5.518440 conservative spend. The H lane had 115 and $3.331002. [Ledger](../../results/final-validation/data/ledger_requests.csv)

| Savings | Observed standard / cached | Matched standard / cached |
|---|---:|---:|
| H vs B | 31.888% / 25.346% | 35.247% / 28.164% |
| B-Guard vs B | 26.489% / 17.125% | — |
| H vs B-Guard | 7.345% / 9.919% | 11.914% / 13.320% |

At standard prices, H was **29.172% cheaper than G** and **18.371% cheaper than C+** on the cold basis. With plans amortized over three seeds, H cost **57.284% more than G** and **122.722% more than C+**. Gross local avoidance was **12.594%** of B’s standard spend. [Analyzer output](../../results/final-validation/analysis/monday_analysis.json)

#### DISCREPANCIES (exact)

| File and quoted text | Correct value or wording |
|---|---|
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) §§1, 6, 11 and [PAPER_HANDOFF.md](../../results/final-validation/PAPER_HANDOFF.md) §§1–3 — “35.3%” matched standard and “25.4%” observed cached for H vs B | Round directly from full precision to **35.2%** and **25.3%**, respectively. The published values round twice. |
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) — “Requests”, H “106”, C+ and G each “8 + 20 plans” | Label the column **completed recurring requests** and show **B 191, C+ 8, G 8, H 106**. Physical H requests are **107**. There were **20 shared plan requests in total**. |
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) — H “No submission” = “0” | Use **1**, as in the analyzer, or label the column **resolved no-submission**, for which **0** is correct. |
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) §§1, 7 and [PAPER_HANDOFF.md](../../results/final-validation/PAPER_HANDOFF.md) §§1, 3 — “byte-identical submissions on the other 52” and “52/60 identical submissions” | Of the **52** untriggered pairs, **51** had identical submissions and **one** had no submission in either arm. The untriggered outcomes were **41 passes, 10 candidate failures, and one no-submission per arm**. |
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) — judge screen “was run after the decision seal, before scoring” | The operations timeline places the screen **before seal v1 at 03:07:26 UTC**, and before hidden scoring. |
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) — “~11.6 min halted” and “2 h 45 min” elapsed | The three recorded halt intervals sum to **11 min 44 s**. The key-to-report interval was **2 h 44 min 20 s**. The GPU completion timestamps differ by one second across the report and operations timeline, **03:07:04** versus **03:07:05**. |
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) — “V1 itself never changed a decision here”; [PAPER_HANDOFF.md](../../results/final-validation/PAPER_HANDOFF.md) — “V1 contributed no observed decision change” | V1 had **zero rejections and one abstention that escalated to the frontier**. Its incremental correctness benefit remains unmeasured. |
| [FINAL_REPORT.md](../../results/final-validation/FINAL_REPORT.md) — “neither can change a paired comparison” | H03 and M03 contribute **zero wins or losses**. Removing them would change denominators and can change estimated differences, intervals, and zero-loss bounds. |
| [PAPER_HANDOFF.md](../../results/final-validation/PAPER_HANDOFF.md) — “All are SVG with a CSV beside each” | The **four supplementary SVGs** have same-name CSVs. The **two registered analysis SVGs** lack same-name CSVs. |
| [README.md](../../results/final-validation/README.md) — “All 334 paid requests” | **334 request records**, including **one failed request with a held reservation**. The ledger establishes token-derived spend and the held amount. |
| [README.md](../../results/final-validation/README.md) — “no … private paths” and “checks every file”; [README.md](../../results/final-validation/README.md) — `REVIEWS.md` | The local results tree contains **one ignored Python cache file with an embedded absolute workspace path**. The shipped audit skips `__pycache__`. The `REVIEWS.md` link has no target in the bundle. |

The C+/G GPU means use **59 measured cells per arm**, as disclosed in the report and handoff. The headline tables should retain that denominator. Historical benchmark and development figures, private task identities, and individual KEEP/RETAIN receipts could only be checked against the in-scope attestations.

#### CONCERNS

- **Operator classifications.** All three final classifications are consistent with the registered rules. C+ and G at H05/2110 had `APIConnectionError` with 16,384 and 16,218 tokens against a 16,384-token context, both above the 15,360 threshold. The adapter misclassified the errors for retry, leading to **two C+ retries and one G retry**. G’s changed request binding was refused, with no second charge. H at H04/2108 appropriately remained **unresolved** after the turn-5 HTTP 400. The ledger retained the failed slot and the reservation, and the provider error body was unavailable. **None of the final classifications looks outcome-motivated.** [Operator resolutions](../../results/final-validation/provenance/operator_resolutions.json) · [Dispatcher](../../h/monday/dispatcher.py) · [Ledger bridge](../../h/monday/ledger_bridge.py)
- **Seal correction.** Seal v1 preceded hidden scoring. The v1 analyzer loaded the scores programmatically and failed on the missing frozen-plan binding. The reseal code regenerates the operator records from the frozen plan, queue, native records, and ledger. It has no path that uses hidden verdicts to choose a classification or submission. The disclosed comparison reports **zero verdict changes across 240 live and 60 shadow cells**. Hidden outcomes already existed when v2 was written, so the sanitized bundle cannot independently prove the operator’s unread-access claim. I found **no evidence that hidden outcomes influenced the correction**. The seal counts are **237 dispatcher completions, two operator-classified terminal failures, and one unresolved cell**. [Operations](../../results/final-validation/OPERATIONS_AND_DEVIATIONS.md) · [Reseal code](../../results/final-validation/tools/mv240.py) · [Verdict comparison](../../results/final-validation/provenance/judge_determinism_v1_v2.json)
- **Sanitization.** Across 40 text artifacts and one ignored bytecode file, I found no task identifiers matching the requested patterns, credentials, hidden test inputs or outputs, or model payloads. The ignored `tools/__pycache__/fv_common.cpython-311.pyc` contains the absolute workspace path. Exact matching against private hidden-test strings and protected digests was outside the permitted inputs. [Audit implementation](../../results/final-validation/tools/audit_final_validation.py)

#### VERDICT

**PASS WITH CORRECTIONS.** The sealed correctness and physical spend results reconcile. The report and handoff need the corrections above, and any distribution of the local results directory should exclude the Python cache. No files were modified.

---

## Review 2: GPT-6.2 Astra (scientific interpretation), verbatim

#### STRENGTHS

The independent cohort supports two clear findings. **H and B had identical frozen-judge verdicts on all 59 resolved pairs. H used 31.9% less standard-price frontier API spend than B**, saving money on 19 of 20 tasks, while adding 9.1 seconds of mean wall time per attempt. I reproduced the paired cost difference from the exported ledger at −$0.00341 per attempt, with a task-clustered 95% interval of −$0.00445 to −$0.00237. [Request ledger](../../results/final-validation/data/ledger_requests.csv) · [Paired results](../../results/final-validation/analysis/monday_paired_summary.csv)

The package also gets two important distinctions right. It counts the 20 shared plans once in physical campaign spend. Charging a full plan per attempt makes H cheaper than G and C+ in API dollars; sharing each plan across three seeds reverses both rankings. Historical A–E, the F/G extension on those historical tasks, and H1/H2 development results are clearly labeled and never pooled with the 20 independent tasks. The handoff correctly leaves H2’s eight public-only frontier submissions unscored. [Analysis](../../results/final-validation/analysis/monday_analysis_report.md) · [Evidence classes](../../results/final-validation/README.md)

#### PROBLEMS

| Exact quote | Suggested replacement |
|---|---|
| “kept frontier-level correctness” (Final Report §10) | “H tied B on 59 resolved pairs. B passed the remaining pair, for which H returned no submission after an HTTP 400. H’s assigned pass bounds were 53–54/60 versus B’s 54/60. Equivalence and noninferiority remain unestablished.” The 14.6% upper bound concerns a task having **any losing seed**, based on 19 fully resolved tasks. |
| “analyzed with the preregistered analyzer” (Final Report, opening) | “The frozen analyzer computed intervals for observed passes per assigned seed. The written protocol specified task means over resolved seeds.” Both were fixed prospectively, but they give different estimates. In H–B, H–G and H–C+ order, assigned-yield differences are −1.7, +11.7 and +15.0 percentage points; resolved-seed task means give 0.0, +13.3 and +16.7. Label the intervals by estimand. [Protocol §2.1](../../h/docs/h2/08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md) · [Analyzer](../../h/monday/analyze_monday.py) |
| “Local execution and verification only pay off below roughly $0.45–$0.55 per GPU-hour.” (Final Report §9) | “Guarding B alone accounts for about 75% of the matched standard-dollar saving. H’s additional observed saving versus shadow B-Guard was 7.3%, with a paired interval crossing zero. The modeled GPU break-even was $0.45/hour at standard API prices and $0.55/hour at cached prices, with partial CPU coverage.” The roughly 10-second latency penalty is measured against **B**. B-Guard has no live latency measurement. |
| “V1 contributed no observed decision change” (Paper Handoff §3) | “V1 caused one escalation by abstaining on unsupported grammar. All three sandbox checks passed, and V1 rejected no candidate. The hidden outcome of accepting the abstained candidate locally is unknown.” The 12 correct local accepts came from just five tasks, none hard. |
| “G is the stronger of the two.” / “produced byte-identical submissions on the other 52” (Final Report §§10, 1) | “G gained two passes over C+, both on one hard task, among eight shared triggers. Overall superiority remains uncertain. Of 52 untriggered pairs, 51 had matching submission hashes and one had no submission from either arm.” The observed difference is localized to the post-trigger package, which changes code visibility, diagnostics and delivery together. [Cell records](../../results/final-validation/data/cells.csv) |
| “The new cohort is harder for every arm that was run” (Final Report §11) | “B and G had lower observed pass rates on the independent cohort than in their historical evaluations. The task composition changed, and historical G had development exposure and an unresolved cell.” C+ and final H lack a like-for-like historical comparison. |
| “Both tasks are ties in every pair, so neither can change a paired comparison.” (Final Report §8) | “M03 and H03 contribute zero paired difference under the frozen judge. The outcome of a corrected rejudge is unknown.” Even excluding tied tasks would change the denominator and potentially the intervals. |

#### MISSING CAVEATS

- **Statistical concentration.** H’s seven wins over G came from three tasks. Both 95% intervals include zero. H’s nine wins over C+ came from four tasks. Both nominal intervals exclude zero, although the Student-t lower endpoint is only +0.3 points. That is positive evidence for H over C+ under the reported analysis. The four primary comparisons have no reported multiplicity adjustment, and the two interval methods reuse the same tasks. [Task counts](../../results/final-validation/data/task_clusters.csv)
- **Incident sensitivity.** Keeping all 60 assignments, the HTTP 400 permits H–B and H–B-Guard differences from **−1.7 to 0.0 points**. Counting it as an operational failure gives H one loss to each. The two H05 overflow classifications are defensible under the earlier project measurement rule, although the Monday adapter treated them as infrastructure errors. If both are instead unresolved and all three unknown outcomes vary independently, the bounds are **H–G +10.0 to +13.3**, **H–C+ +13.3 to +16.7**, and **G–C+ +1.7 to +5.0** points. These are outcome bounds, not confidence intervals. The directions survive, and recomputing the task-level t intervals at those completions leaves H–C+ above zero and H–G and G–C+ inconclusive. The HTTP error body was unavailable, so responsibility for it remains unknown. [Operator records](../../results/final-validation/provenance/operator_resolutions.json)
- **Seal integrity.** The deviations log adequately discloses 237 dispatcher completions, three operator classifications, the launcher-written seal, and the plan-binding and ledger-field correction. Seal v1 preceded scoring. Seal v2 followed the first scoring and preceded rescoring. The operator reports that the first results were unread. The recorded comparison shows zero verdict changes across 240 live and 60 shadow cells; it cannot independently establish who saw the outputs or validate the judge itself. [Operations timeline](../../results/final-validation/OPERATIONS_AND_DEVIATIONS.md) · [Verdict comparison](../../results/final-validation/provenance/judge_determinism_v1_v2.json)
- **Economic sensitivity.** The failed H call has missing usage. Including its held reservation on the registered conservative operational basis puts H at **$3.171**, below B’s **$3.851** but **12.0% above** B-Guard’s **$2.831**. This reverses the marginal cost ranking on that accounting basis. Also, G and C+ had higher *mean* recurring latency than H but lower *median* recurring latency. [Economics and timing](../../results/final-validation/analysis/monday_analysis_report.md)

#### VERDICT

**Scientifically sound as a bounded comparison of frozen systems on these 20 tasks, with revisions needed before paper use.** The strongest result is lower metered API cost versus official B with agreement on all resolved verdicts. The shadow reconstruction credits most of the matched saving to early termination. H’s accuracy advantage over C+ has nominal statistical support; H–G and G–C+ remain inconclusive. The operational deviations are documented well enough to assess their effect. The paper should reconcile the two estimands and remove claims of frontier parity, V1 decision neutrality, and general G superiority.
