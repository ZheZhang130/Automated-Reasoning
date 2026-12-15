# Paper handoff: what the final validation fills in

This file maps the placeholders in the pre-validation paper package
([`h/docs/h2/07_FINAL_H_EVIDENCE_STATUS_AND_PAPER_PACKAGE.md`](../../h/docs/h2/07_FINAL_H_EVIDENCE_STATUS_AND_PAPER_PACKAGE.md)
§2 and §1.2) to final values, with units, denominators, evidence status and the source that backs each number.
The pre-validation package is left unchanged as a historical record.

**Conventions**

* Every rate below is over **60 assigned attempts per arm** (20 tasks × 3 seeds).
* Intervals are task-cluster 95% CIs: Student-t with df = 19, and a stratified bootstrap with 20,000 resamples.
* "Standard" means token-derived $2/M input and $10/M output. "Cached" means cached input at $0.10/M.
  "Conservative" is 6× standard plus held reservations.
* Sources: **R** = [FINAL_REPORT.md](FINAL_REPORT.md);
  **A** = [analysis/monday_analysis_report.md](analysis/monday_analysis_report.md) and `analysis/monday_analysis.json`;
  **D** = [data/derived_metrics.json](data/derived_metrics.json).

## 1. The five "PENDING MONDAY" placeholders (07 §2)

| Placeholder | Fill with (exact) | Evidence status | Source |
| --- | --- | --- | --- |
| **H vs B** | H 53/60 (88.3%, bounds 88.3–90.0%, 1 unresolved) vs B 54/60 (90.0%).<br>Pairs: 0 W / 0 L / 53 tie-pass / 6 tie-fail / 1 unresolved.<br>Observed-yield Δ −1.7 pp, t-CI [−5.2, +1.8], bootstrap [−5.0, 0.0]; conditional Δ on resolved pairs 0.0 pp.<br>Task-level zero-loss upper bound 14.6% (19 fully resolved tasks).<br>API spend: observed −31.9% standard / −25.3% cached; matched −35.2% / −28.2%. Per-attempt Δ −$0.00341 [−$0.00445, −$0.00237], 19/20 tasks cheaper.<br>Wall time: +9.1 s mean, +10.1 s p50, +11.4 s p90 (H 21.2 / 21.0 / 28.2 s vs B 12.1 / 10.9 / 16.8 s); H GPU 4.6 s per attempt. | Directly measured (correctness, observed cost, latency); matched counterfactual (matched cost) | R §1, §5–6; A "Paired", "API economics", "Compute and latency"; D |
| **H vs shadow B-Guard** | Resolvable pairs 59/60 (1 unresolved H cell); Δ bounds [−1.7, 0.0] pp; 0 W / 0 L.<br>Guard-only share (B-Guard vs B): −26.5% standard / −17.1% cached, with no correctness change (guard fired 58/60, all byte-identical to B's final submission).<br>Marginal local saving (H vs B-Guard): observed −7.3% standard (per-attempt Δ −$0.00058, CI [−$0.00170, +$0.00055], not significant) / −9.9% cached; matched −11.9% / −13.3%.<br>Hardware: GPU break-even $0.45/hour standard and $0.55 cached; at $0.25/GPU-hour H costs $0.00762 vs B-Guard $0.00788 per attempt, at $0.50/hour $0.00794 vs $0.00788. CPU coverage is partial. | Exact artifact-bound reconstruction (B-Guard); matched counterfactual; modeled (hardware) | R §6–7; A "Physical ledger and matched attribution", "Hardware sensitivity" |
| **H vs G** | H 53/60 vs G 46/60: 7 W / 0 L, observed-yield Δ +11.7 pp, t-CI [−2.0, +25.3], bootstrap [0.0, +25.0]; conditional +13.3 pp.<br>API cost per attempt (standard): H $0.00729; G cold $0.01029 (H 29.2% cheaper); G amortized $0.00463 (H +57%; paired Δ +$0.00265 [+$0.00032, +$0.00499]).<br>Per hidden-correct: H $0.00825; G cold $0.01342; G amortized $0.00604.<br>Local authorship: G code is written locally; H's accepted code is local in 12/60 cells and frontier-written in 47.<br>Latency: G 36.5 s mean (46.4 s cold with plan) vs H 21.2 s; GPU 17.9 vs 4.6 s per attempt. | Directly measured; cold/amortized are policy cost views | R §5–6, §9; A |
| **H vs C+** | H 53/60 vs C+ 44/60: 9 W / 0 L, +15.0 pp, t-CI [+0.3, +29.7], bootstrap [+3.3, +28.3]; conditional +16.7 pp.<br>Shared-plan normalization (standard per attempt): C+ recurring $0.00044, cold $0.00893 (H 18.4% cheaper), amortized $0.00327 (H +123%; paired Δ +$0.00401 [+$0.00202, +$0.00601]).<br>V1 telemetry: 13 evaluated, 4 triggered, 3 sandbox runs (all timing-pass), 1 abstention (escalated), 0 rejections; local accepts 12/12 hidden-correct. | Directly measured | R §5–7; A "H-P-Stress-EA stages and V1 telemetry" |
| **G vs C+** | G 46/60 vs C+ 44/60: 2 W / 0 L, +3.3 pp, t-CI [−3.6, +10.3], bootstrap [0.0, +10.0]; zero-loss bound 13.9% (20 tasks). **Inconclusive.**<br>Triggers 8/60 each, the same 8 cells; C+ KEEP 8/8, REVISE 0, REPLACE 0, delivered 0; G RETAIN reviews delivered 8/8.<br>Triggered-cell passes: G 5/8 vs C+ 3/8. Of the 52 untriggered pairs, 51 were byte-identical and 1 had no submission in either arm.<br>Recurring cost per attempt: G $0.00181 vs C+ $0.00044; amortized $0.00463 vs $0.00327 (Δ +$0.00136, CI includes 0).<br>Causal scope: the deployed packages differ in code visibility, diagnostics and delivery schema at once; this is not a pure isolation of diagnostic evidence. | Directly measured; descriptive trigger-level decomposition | R §7, §9 |

## 2. Evidence-status rows that change (07 §1.2)

| Row in 07 | Previous status | New status from the independent cohort |
| --- | --- | --- |
| "§9.5 8 escalated frontier submissions hidden accuracy" (0/8 evaluated) | Not yet established | **Established on the independent cohort** (not on the §9.5 `live12` slice): of 48 H Stage-2 cells, the 44 guarded action-2 stops were 39/44 hidden-correct. The 4 full-run frontier cells were 2 correct, 1 wrong and 1 unresolved. Overall: 12 local + 39 + 2 = 53/60. The §9.5 eight submissions themselves remain unscored. |
| "Independent 4-arm comparison on untouched tasks" | Not yet established | **Established** (this package). |
| "V1 scaling-failure protection … prospective incremental benefit" | Not yet established | **Still not established.** V1 made 0 rejections in 60 cells, so there is no observed incremental benefit. |
| Matched savings 25.33% / 13.52% (`live12`), break-even $1.1879/GPU-hour | Matched counterfactual (development) | **Unchanged and still development evidence.** Report the independent figures beside them, not in their place: 35.2% / 11.9% matched standard, break-even $0.45. |
| `H-AR` rows | Preliminary / not established | **Unchanged.** H-AR was not run on the independent cohort. |

## 3. Claim-to-evidence map for the final validation

| Claim (as it may appear in the paper) | Value | Status | File / section |
| --- | --- | --- | --- |
| H tied B on every resolved paired cell (not equivalence) | 0 W / 0 L / 59 resolved, 1 unresolved (B passed it) | Measured | R §5; `analysis/monday_paired_summary.csv` |
| H is not shown noninferior or equivalent to B | Zero-loss upper 14.6%; Δ CI [−5.2, +1.8] pp | Statistical bound | R §5 |
| H lowers frontier API spend vs B | −31.9% observed, −35.2% matched (standard) | Measured / matched | R §6; D |
| Most of the saving is early termination | Guard ≈ 75% of matched saving; B-Guard −26.5% vs B; H vs B-Guard −7.3% observed (n.s.) / −11.9% matched; +12.0% on the conservative operational basis | Reconstruction + matched | R §6–7 |
| Local accepts were reliable | 12/12 hidden-correct; local public-pass/hidden-fail 0 | Measured | R §7 |
| V1 rejected no candidate; its incremental benefit is unmeasured | 0 rejections; 1 abstention escalated (local alternative unscored); local accepts from 5 tasks, none hard | Measured | R §7 |
| H is more accurate than C+ | +15.0 pp, 9 W / 0 L (4 tasks), nominal CIs exclude 0, no multiplicity adjustment | Measured | R §5 |
| H vs G accuracy | +11.7 pp, 7 W / 0 L (3 tasks); t-CI includes 0; bootstrap lower bound 0 | Measured; inconclusive | R §5 |
| G vs C+ accuracy | +3.3 pp, 2 W / 0 L, inconclusive | Measured | R §5 |
| The G − C+ difference arises only on triggered cells | 51 identical submissions + 1 joint no-submission among 52 untriggered pairs; 8/8 shared triggers; both G rescues on one task | Descriptive | R §7; `data/cells.csv` |
| Reasoning-assisted local arms trail on hard tasks | Hard stratum: C+ 13/24, G 15/24 vs B 21/24, H 20/24 | Measured | R §4; `figures/fig_difficulty_pass.svg` |
| Plan amortization reverses the API-cost ranking vs H | Cold: H cheaper than G and C+. Amortized: G and C+ cheaper | Policy cost views | R §6; `figures/fig_api_cost_per_attempt.svg` |
| Physical campaign spend | 334 requests; $1.383532 standard / $1.162900 cached / $8.849442 conservative | Ledger (token-derived) | R §3; `data/ledger_requests.csv` |
| Frozen judge appears deterministic | 0/240 + 0/60 verdict changes across two scorings | Measured | `provenance/judge_determinism_v1_v2.json` |
| No verified judge defects | Screen 20/20 `exact`; no adjudication; M03 shared single-case failure unadjudicated | Policy outcome | R §8 |

**Figures for the paper.** The four supplementary SVGs each have a same-name CSV. The two registered SVGs are
drawn from `analysis/monday_arm_summary.csv` and `monday_analysis.json`.

* `analysis/fig_cost_vs_pass.svg` and `analysis/fig_hardware_sensitivity.svg` (registered).
* `figures/fig_difficulty_pass.svg`, `figures/fig_api_cost_per_attempt.svg`, `figures/fig_paired_deltas.svg` and
  `figures/fig_h_routing.svg` (supplementary, descriptive).

## 4. Still pending or unsupported. Do not fill.

* **Equivalence or noninferiority of H to B** is not supported. It would need many more tasks.
* **V1's prospective benefit over static AST checks** is unobserved (0 rejections).
* **H-AR, R2, A, C, D, E and F on the independent cohort** were not run, so there is no same-cohort statement.
* **Verified judge-defect sensitivity** is empty: no adjudication was performed.
* **Invoice-level dollars** are not provided; all costs are token-derived.
* **Hardware-inclusive C+/G costs** are not registered (one cell each lacks GPU timing). Descriptively, the mean
  is 19.5 / 17.9 GPU-s per attempt over 59 measured cells.
* **The cause of H04 seed 2108's HTTP 400** is unknown; the cell is unresolved.
* **Estimand labeling.** Always say which estimand a number uses: the analyzer's observed yield per assigned
  attempt (primary) or the protocol text's resolved-seed task means (conditional). Both are in R §5.

## 5. Suggested neutral framing (for the paper chat)

> On 20 previously unseen tasks, the verification-guided hybrid (H) tied the frontier-only baseline on all 59
> resolved paired attempts (one H attempt was unresolved after a provider error; equivalence is not established).
> It spent about a third less on frontier API calls. A
> read-only reconstruction showed that most of that saving comes from stopping the frontier agent early once its
> second action passes the public tests. Local execution and verification added a smaller, statistically
> uncertain saving at the cost of roughly 10 s of extra latency per attempt.
>
> Reasoning-assisted local coding (G, C+) was cheapest in frontier dollars when a shared plan is reused, but
> solved fewer hard tasks. Evidence-informed review (G) rescued two of the eight attempts that reached its
> trigger, both on one task, so its advantage over evidence-free reconsideration is not established.
> No design dominated on every objective, and several comparisons remain within their uncertainty.
