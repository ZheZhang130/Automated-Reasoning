# Final independent validation: B, C+, G and H on 20 unseen tasks

**Evidence class:** independent prospective validation. This cohort is separate from the original A–E benchmark,
the historical F/G extension and the H1/H2 development evidence, and none of those numbers is re-estimated here.

**Status:** complete. 240 cells assigned, 240 attempted. 237 completed through the dispatcher, 2 were
operator-classified as terminal failures under a registered rule, and 1 is unresolved. All decisions were sealed
before hidden scoring, then scored by the frozen judge and analyzed with the preregistered analyzer.

**Estimands.** Two estimands appear in the paired tables, and both were fixed in advance.

* **Primary (frozen analyzer):** the observed pass yield per assigned attempt, with an unresolved cell counted as
  not passed.
* **Conditional (written protocol, 08 §2.1):** task means over resolved seeds.

They differ only for pairs involving H, which has one unresolved cell, and every table labels which is which.

| Item | Value |
| --- | --- |
| Execution commit | `01d8e583cf846c24c62b37e7c381b1b96477f59a` (`feat/csc2108-h`) |
| Campaign (freeze manifest) SHA-256 | `5009db3869754e2b9f17dbb7394a00f7acdcd714f68e13538eb89987a14826f9` |
| Decision seal (v2) | `61888ce2142d257508f8eb74fc003583af1eeec7e24a276617853088059548dc`, sealed 2026-12-15T03:28:46Z |
| Selected manifest | `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249` |
| H policy | `H-P-Stress-EA` `896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d` |
| Judge | `csc2108-judge:0.2.1` (`sha256:c8e6c9b6aeed7dd368d682c21d147041b46d93d7d7f627802eb21d9e1682c992`), 6 s per case |
| Frontier / local models | `gpt-6.2-sol` (medium effort) / `qwen3.5:9b` on vendored Ollama 0.40.19, RTX 4080 SUPER |

## 1. Summary of findings

All rates use assigned denominators (60 per arm); task clusters are the unit of inference (20 tasks, df = 19).

1. **H matched official B on every resolved pair.** H passed 53/60 (bounds 53–54/60: one unresolved cell). B
   passed 54/60. Paired cells: 0 wins, 0 losses, 53 ties-pass, 6 ties-fail, 1 unresolved.
   * Observed-yield difference: −1.7 pp (Student-t 95% CI −5.2 to +1.8; bootstrap −5.0 to 0.0).
   * With no observed losses, the 95% upper bound on the share of tasks with any losing seed is 14.6% (19 fully
     resolved tasks). Equivalence or noninferiority is **not** established.
2. **H used less frontier API spend than B.**
   * Observed, standard prices: 31.9% lower ($0.437 vs $0.642 for 60 attempts). The per-attempt task-clustered
     difference is −$0.00341 (95% CI −$0.00445 to −$0.00237); H was cheaper on 19 of 20 tasks.
   * Matched counterfactual: 35.2% lower. Project-cached prices: 25.3% lower observed, 28.2% matched.
   * The trade is latency and local compute: +9.1 s mean / +10.1 s p50 / +11.4 s p90 wall time per attempt, plus
     4.6 GPU-seconds per attempt. This latency penalty is measured against B; B-Guard has no live latency.
3. **Most of H's saving versus B comes from frontier early termination, not local execution.**
   * Shadow B-Guard reproduced B's correctness exactly (54/60; the guard fired on 58/60 B cells, all byte-identical
     to B's final submission). It cost 26.5% less than B at standard prices.
   * Early termination accounts for about 75% of H's matched standard-price saving versus B.
   * H was 7.3% cheaper than B-Guard observed (CI on the per-attempt difference includes zero) and 11.9% cheaper
     matched. The modeled GPU break-even against B-Guard is $0.45/GPU-hour (standard) / $0.55 (cached), with
     partial CPU coverage.
   * On the registered conservative *operational* basis, which includes the held reservation of H's one failed
     request, H ($3.171) is 12.0% **above** B-Guard ($2.831), reversing the marginal ranking.
4. **H was more accurate than the reasoning-assisted local arms on this cohort.**
   * H vs G: 53 vs 46, 7 wins / 0 losses (from 3 tasks), +11.7 pp. The Student-t CI includes zero (−2.0 to
     +25.3); the bootstrap lower bound is 0.0. **Inconclusive.**
   * H vs C+: 53 vs 44, 9 wins / 0 losses (from 4 tasks), +15.0 pp. Both nominal CIs exclude zero: t +0.3 to
     +29.7; bootstrap +3.3 to +28.3. There is no multiplicity adjustment across the four primary comparisons, and
     the t lower endpoint is close to zero.
   * The gap is concentrated in hard tasks: hard-stratum passes were B 21/24, H 20/24, G 15/24, C+ 13/24.
5. **Cost ranking versus C+/G depends on plan accounting.**
   * Cold (each attempt pays for its own plan): H is cheaper per attempt than G (−29.2%) and C+ (−18.4%).
   * Plan amortized over the three seeds: G and C+ are cheaper in API dollars. H costs +57% vs G and +123% vs C+.
     Both paired per-attempt cost differences exclude zero.
   * G and C+ instead use about 4× the GPU time (17.9 and 19.5 GPU-s vs 4.6) and ~1.7–1.8× the wall time.
6. **G vs C+ is inconclusive overall but cleanly attributable.**
   * 46 vs 44, 2 wins / 0 losses, +3.3 pp, CIs include zero.
   * The two arms triggered on the same 8 cells. Of the other 52 pairs, 51 had byte-identical submissions and 1
     had no submission in either arm. Every outcome difference therefore comes from the post-trigger step.
   * C+ chose KEEP in 8/8 (no revision). G delivered 8 evidence-informed reviews and turned 2 of C+'s 5 triggered
     failures into passes, both on one hard task, with no reverse case.
7. **V1 verification never rejected a candidate on this cohort.**
   * V1 evaluated 13 local public-passing candidates, triggered on 4, and ran 3 sandbox timing checks (all passed).
   * It abstained once (unsupported input grammar), which escalated that cell to the frontier. The hidden outcome
     of accepting that candidate locally is unknown.
   * All 12 local accepts were hidden-correct. They came from 5 tasks (4 easy, 1 medium), none hard.
   * V1's incremental correctness benefit is unmeasured; none is claimed.

## 2. Design (frozen before the cohort was opened)

* **Cohort:** 20 previously unconsumed AtCoder tasks from the 103-task protected reservation (4 easy, 8 medium,
  8 hard), selected by a fixed outcome-blind rule. The other 83 reservation tasks were not opened. Seeds 2108,
  2109 and 2110 give 60 assigned attempts per arm and 240 in total. Tasks are reported by keyed opaque aliases
  (`E01–E04`, `M01–M08`, `H01–H08`).
* **Arms**
  * **B:** official frontier-only baseline; `gpt-6.2-sol`, medium effort, frozen agent and limits; no early stop.
  * **C+:** `c-plus-v1`. Shared `plan-v1` plan, local Qwen coding, and at most one replan on the strict G3
    qualifying failure. The replan sees only the statement, the plan and a generic failure notice
    (`DELIVERY_G3_MATCHED`).
  * **G:** strict frozen `G3-replan`. Same plan and trigger; the evidence-informed frontier review sees candidate
    code and diagnostics.
  * **H:** `H-P-Stress-EA`, in three stages:
    1. Bounded local Qwen coding: ≤3 actions, 0 repairs, 512-token first response, abort at 513.
    2. Clean exact-hash public pass, then the conditional zero-API V1 timing verifier.
    3. Otherwise a clean frontier takeover with the B-Guard action-2 early stop.
  * **B-Guard:** a read-only shadow reconstructed from the 60 B cells, not a paid arm.
* **Shared plans:** one `plan-v1` artifact per task (20 in total), used byte-for-byte by C+ and G across all
  seeds (120 bindings).
* **Scoring and analysis**
  * Frozen judge `0.2.1` against manifest-bound hidden suites, after the decision seal.
  * Preregistered analyzer `h/monday/analyze_monday.py`: paired task-cluster Student-t 95% CIs (df = 19) and
    stratified task-cluster bootstrap 95% CIs (20,000 resamples, seed from
    SHA-256(`csc2108-monday-bootstrap-v1`)).
  * Zero-loss bound `1 − 0.05^(1/n)` over fully resolved tasks.
  * Primary pass estimand: observed yield per assigned attempt (the frozen analyzer). Conditional estimand: task
    means over resolved seeds (the protocol text). Both are reported.
  * No multiplicity adjustment was preregistered.
* **Pricing:** standard $2/M input, $10/M output. Project-cached input is $0.10/M. Conservative is 6× the
  standard charge plus held reservations for requests without usage. All three are token-derived, not invoices.

## 3. Execution

| Phase | UTC (2026-12-15) | Notes |
| --- | --- | --- |
| Shared plans | 01:05:50–01:09:11 | 20 requests, mean latency 9.9 s |
| Dispatch start | 01:09:31 | API lane (B) in parallel with the exclusive GPU lane (C+, G, H) |
| API lane done | 01:22:04 | B 60/60, 0 retries |
| GPU lane done | 03:07:04 | Last cell; the launcher logged completion at 03:07:05. 177 dispatcher completions; 11 min 44 s halted for three operator inspections |
| Decision seal v2 | 03:28:46 | v1 sealed at 03:07:26, archived unread after a record-field correction |
| Hidden scoring v2 | 03:28:57–03:49:22 | frozen judge; 0 verdict differences vs scoring v1 (240 cells + 60 shadow) |
| Analysis | 03:49 | analyzer exit 0 |

Elapsed from operator key (01:05:04) to the unified report (03:49:24): 2 h 44 min 20 s.

**Incidents** (full evidence: [OPERATIONS_AND_DEVIATIONS.md](OPERATIONS_AND_DEVIATIONS.md)):

1. **H04, seed 2108 (H):** the frontier takeover returned HTTP 400 at turn 5. The request was structurally valid
   and the frozen ledger keeps no error body. Under frozen policy it was not retried. It is classified
   **unresolved** and reported with bounds.
2. **H05, seed 2110 (G and C+):** the local Qwen context was exhausted (16,218 and 16,384 of 16,384 tokens) in
   every attempt. Under the project's registered context-overflow rule this is a **failed attempt** with no
   submission, not an infrastructure failure. The Monday adapter had retried it as infrastructure; the retries
   reproduced the same overflow.

**Completion by arm**

| Arm | Assigned | Attempted | Dispatcher-completed | Operator-classified | Scored | Unresolved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B | 60 | 60 | 60 | 0 | 60 | 0 |
| C+ | 60 | 60 | 59 | 1 (context overflow) | 58 + 2 no-submission | 0 |
| G | 60 | 60 | 59 | 1 (context overflow) | 58 + 2 no-submission | 0 |
| H | 60 | 60 | 59 | 1 (unresolved) | 59 | 1 |

**Spend** (physical, both lanes): 334 requests.

| Price basis | Total | Of which |
| --- | ---: | --- |
| Standard | $1.383532 | — |
| Project-cached | $1.162900 | — |
| Conservative | $8.849442 | $0.548250 held reservation for the one failed request |

* **Tokens:** 373,476 input (116,122 cached), 63,658 output (8,852 reasoning).
* **By lane:** FG 219 requests, $5.518440 conservative (plans 20, B 191, G 8). H 115 requests, $3.331002
  conservative (C+ 8, H 106, failed 1).
* **Against authority and forecast:** 44.5% of the 750-request and 19.7% of the $45 authority were used. The
  registered forecast was 366 requests / $11.54 conservative expected.
* No retries beyond the registered policy, no extra arms, and no top-ups.

## 4. Correctness (frozen judge, primary)

| Arm | Passed | Pass rate | Bounds | Candidate failed | No submission | Unresolved | E (12) | M (24) | H (24) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B | 54 | 90.0% | 90.0–90.0 | 6 | 0 | 0 | 12 | 21 | 21 |
| C+ | 44 | 73.3% | 73.3–73.3 | 14 | 2 | 0 | 12 | 19 | 13 |
| G | 46 | 76.7% | 76.7–76.7 | 12 | 2 | 0 | 12 | 19 | 15 |
| H | 53 | 88.3% | 88.3–90.0 | 6 | 1† | 1 | 12 | 21 | 20 |
| B-Guard (shadow) | 54 | 90.0% | 90.0–90.0 | 6 | 0 | 0 | 12 | 21 | 21 |

† H's one no-submission cell is the unresolved cell; resolved no-submissions: 0.

* **Seed consistency (tasks at 0/3, 1/3, 3/3):**
  * B 2 / 0 / 18. C+ 4 / 2 / 14. G 4 / 1 / 15.
  * H 2 / 0 / 17, plus 1 task with an unresolved seed whose two resolved seeds passed.
  * Per-seed pass rates: B .90 / .90 / .90; C+ .70 / .75 / .75; G .75 / .80 / .75; H .85 / .90 / .90.
* **Public-pass/hidden-fail:** B 6 of 60 public passes; C+ 9 of 53; G 9 of 55; H 6 of 59. H's 12 local accepts
  had 0 hidden failures.
* **Tasks no arm solved:** two tasks (H03, M03) failed in all 12 of their cells. They account for all of B's and
  H's failures.

## 5. Paired comparisons (task clusters, df = 19)

| Pair (A − B) | W / L / tie-pass / tie-fail / unresolved | Observed-yield Δ | Student-t 95% CI | Bootstrap 95% CI | Conditional Δ (resolved pairs) | Zero-loss upper 95% |
| --- | --- | ---: | --- | --- | ---: | ---: |
| H − B | 0 / 0 / 53 / 6 / 1 | −1.7 pp | [−5.2, +1.8] | [−5.0, 0.0] | 0.0 pp | 14.6% (19 tasks) |
| H − B-Guard | 0 / 0 / 53 / 6 / 1 | −1.7 pp | [−5.2, +1.8] | [−5.0, 0.0] | 0.0 pp | 14.6% (19 tasks) |
| H − G | 7 / 0 / 46 / 6 / 1 | +11.7 pp | [−2.0, +25.3] | [0.0, +25.0] | +13.3 pp | 14.6% (19 tasks) |
| H − C+ | 9 / 0 / 44 / 6 / 1 | +15.0 pp | [+0.3, +29.7] | [+3.3, +28.3] | +16.7 pp | 14.6% (19 tasks) |
| G − C+ | 2 / 0 / 44 / 14 / 0 | +3.3 pp | [−3.6, +10.3] | [0.0, +10.0] | +3.3 pp | 13.9% (20 tasks) |
| B-Guard − B | 0 / 0 / 54 / 6 / 0 | 0.0 pp | [0.0, 0.0] | [0.0, 0.0] | 0.0 pp | 13.9% (20 tasks) |

* **Observed-yield Δ** counts the one unresolved H cell as not passed. The cell-level bounds for every H pair are
  [Δ, Δ + 1.7 pp].
* **Zero-loss upper 95%** is the bound on the task-level loss rate, `1 − 0.05^(1/n)` over fully resolved tasks
  (shown where no losses were observed).
* Zero observed losses and non-significant differences do not establish equivalence or noninferiority.

## 6. Economics

**API cost per assigned attempt** (standard; cached and conservative in brackets). *Recurring* excludes the
shared plan. *Cold* charges each attempt its task's full plan. *Amortized* shares one plan across the three seeds.

| Arm | Completed recurring requests | Recurring | Cold | Amortized (3 seeds) | Per hidden-correct (recurring / cold / amortized) |
| --- | ---: | --- | --- | --- | --- |
| B | 191 | $0.01070 [$0.00849; $0.0642] | = recurring | = recurring | $0.01189 |
| B-Guard | (shadow) | $0.00786 [$0.00703; $0.0472] | = recurring | = recurring | $0.00874 |
| H | 106 (+1 failed = 107 physical) | $0.00729 [$0.00634; $0.0437] | = recurring | = recurring | $0.00825 |
| C+ | 8 (+20 shared plans for C+ and G together) | $0.00044 [$0.00024; $0.0027] | $0.00893 [$0.00872; $0.0536] | $0.00327 [$0.00306; $0.0196] | $0.00061 / $0.01217 / $0.00446 |
| G | 8 | $0.00181 [$0.00150; $0.0108] | $0.01029 [$0.00998; $0.0617] | $0.00463 [$0.00432; $0.0278] | $0.00235 / $0.01342 / $0.00604 |

**Physical versus policy cost.** C+ and G physically bought one plan per task, 20 plans in total: $0.169628
standard, $1.017768 conservative. That purchase is counted once in physical spend. Cold and amortized rows are
policy views and must not be added to it.

H's operational conservative total includes the held reservation of its failed request ($3.171 vs $2.623
recurring).

**Savings, standard (cached in brackets).**

| Comparison | Observed | Matched counterfactual |
| --- | --- | --- |
| H vs B | −31.9% [−25.3%] | −35.2% [−28.2%] |
| B-Guard vs B | −26.5% [−17.1%] | — |
| H vs B-Guard | −7.3% [−9.9%] | −11.9% [−13.3%] |

* Gross local avoidance (B − R) is 12.6% of B.
* The observed-minus-matched residual for H is +$0.00036 per attempt.
* B − B-Guard is 75.2% of the matched B − H saving.
* Conservative operational basis (failed-request reservation included): H $3.171 vs B-Guard $2.831 (+12.0%) vs
  B $3.851.

**Paired per-attempt cost differences** (standard, Student-t 95% CI):

| Pair | Difference | 95% CI | Tasks where A is cheaper |
| --- | --- | --- | ---: |
| H − B | −$0.00341 | [−$0.00445, −$0.00237] | 19/20 |
| H − B-Guard | −$0.00058 | [−$0.00170, +$0.00055] | 11/20 |
| H − G (amortized) | +$0.00265 | [+$0.00032, +$0.00499] | — |
| H − C+ (amortized) | +$0.00401 | [+$0.00202, +$0.00601] | — |
| G − C+ (amortized) | +$0.00136 | [−$0.00017, +$0.00289] | — |

**Compute and latency per attempt** (wall mean / p50 / p90; recurring basis, cold in brackets).

| Arm | Wall mean / p50 / p90 (s) | GPU s (mean) |
| --- | --- | ---: |
| B | 12.1 / 10.9 / 16.8 | 0 |
| H | 21.2 / 21.0 / 28.2 | 4.6 (60/60 measured) |
| C+ | 38.5 / 18.5 / 86.8 [48.4 / 29.3 / 99.5] | 19.5 (59/60 measured) |
| G | 36.5 / 17.8 / 85.0 [46.4 / 28.3 / 97.8] | 17.9 (59/60 measured) |

B-Guard has no live latency. Shared plan authoring took 9.9 s per plan cold, 3.3 s amortized.

C+ and G have **lower medians** than H on the recurring basis but much higher means and p90. Their latency is
bimodal: fast when the local agent succeeds early, long when it iterates.

**Hardware sensitivity** (registered; CPU at $1/hour; CPU coverage partial).

| GPU price | H, all-in per attempt (standard) | B | B-Guard |
| --- | ---: | ---: | ---: |
| $0.10/hour | $0.00743 | $0.01071 | $0.00788 |
| $0.25/hour | $0.00762 | $0.01071 | $0.00788 |
| $0.50/hour | $0.00794 | $0.01071 | $0.00788 |
| $1.00/hour | $0.00858 | $0.01071 | $0.00788 |

GPU break-even prices:

| Pair | Standard | Cached |
| --- | ---: | ---: |
| H vs B | $2.68/GPU-hour | $1.69/GPU-hour |
| H vs B-Guard | $0.45/GPU-hour | $0.55/GPU-hour |

C+ and G hardware rows are unavailable because one cell each lacks measured GPU time; missing data is not zero.

## 7. Stage and verification telemetry

**H-P-Stress-EA routing (60 cells):**

* **Local accept, 12 (20%):** all 12 hidden-correct.
* **Stage 2, 48 (80%):**
  * The guarded frontier stopped at action 2 in 44 (91.7% of Stage 2); 39 of those were hidden-correct.
  * 4 ran the full frontier path, including the unresolved cell.
* **V1 (13 evaluated):**
  * 9 were not triggered.
  * 3 were triggered and passed the sandbox timing check (all accepted locally, all correct).
  * 1 abstained (unsupported grammar) and was escalated (frontier hidden-correct; the local alternative is unscored).
  * 0 V1 rejections; total V1 time 4.8 s.
* Mean frontier API wait: 5.9 s per attempt.

**B-Guard reconstruction:** the guard fired on 58 of 60 B cells. In all 58 the action-2 bytes equal B's final
submission, so no recovery or rescoring was needed. 2 cells did not fire, and 0 are unresolved. Shadow
correctness therefore equals B exactly.

**C+ and G**

* Both had the strict trigger on 8/60 cells, the same 8 cells. They used 8 paid replan or review requests each,
  plus the shared plans.
* Of the 52 untriggered pairs, 51 had byte-identical submissions and 1 had no submission in either arm. Per arm,
  the outcomes were 41 passes, 10 candidate failures and 1 no-submission. With the same plan and seed, the local
  trajectories matched up to the trigger.
* After the trigger:

| Arm | Frontier decision | Delivered | Hidden passes (of 8) |
| --- | --- | --- | ---: |
| C+ | KEEP 8/8 | Nothing | 3 |
| G | RETAIN 8/8 | 8 evidence-informed reviews | 5 |

  The 2 extra G passes, both on one hard task (H02), are the whole G − C+ difference.

## 8. Judge status

* **Primary results** use the unmodified frozen judge throughout.
* **Outcome-blind output-semantics screen.** It used statements and public samples only and was run after
  execution ended, before the decision seal and before any hidden scoring. All 20 tasks classified `exact`: no tolerance, multiple-answer,
  case-insensitivity or interactivity cues.
* **No judge adjudication package was produced,** so no verified judge defect exists and the registered
  sensitivity section is empty.
* **Arm-symmetric observation (unadjudicated).**
  * Every one of M03's 12 cells fails the same single hidden case (39/40), the pattern the protocol says must not
    be presumed a defect.
  * H03's 12 cells fail many cases, consistent with algorithmic difficulty.
  * Both tasks contribute zero wins and zero losses under the frozen judge. The outcome of a corrected rejudge is
    unknown, and excluding the tasks would change denominators, intervals and zero-loss bounds.
* **Determinism.** Two complete scoring passes, under seal v1 and seal v2, gave identical verdicts for all 240
  cells and 60 shadow cells.

## 9. Answers to the registered questions

* **H vs B.**
  * **Correctness:** H tied B on all 59 resolved pairs. B passed the remaining pair, on which H returned no
    submission after a provider HTTP 400. H's assigned pass bounds are 53–54/60 against B's 54/60, and
    equivalence or noninferiority is not established. The 95% upper bound on the share of tasks with any losing
    seed is 14.6%. Counting the HTTP 400 as an operational failure would give H one loss.
  * **Cost:** H used 32% less API spend observed (35% matched), and the paired cost difference excludes zero.
  * **Latency:** H was about 9–11 s slower per attempt and used 4.6 GPU-seconds.
* **H vs B-Guard (attribution).**
  * B-Guard alone saved 26.5% of B's standard API spend with no correctness change on this cohort.
  * H added a further 7.3% observed / 11.9% matched saving. The observed paired cost difference is not
    significant.
  * Guarding B alone accounts for about 75% of H's matched standard-price saving.
  * The modeled GPU break-even for H versus B-Guard is $0.45/hour (standard) or $0.55/hour (cached), with partial
    CPU coverage.
  * On the conservative operational basis, which includes the failed request's held reservation, H costs 12.0%
    more than B-Guard.
  * B-Guard has no live latency, so H's latency cost relative to it is unmeasured.
* **H vs G.**
  * **Correctness:** H passed 7 more cells (from 3 tasks) with no losses. **Inconclusive:** the Student-t CI
    includes zero and the bootstrap lower bound is 0.
  * **Cold cost:** H is cheaper than G per attempt (29%).
  * **Amortized over three seeds:** G is cheaper in API spend (H +57%) but uses about 4× the GPU time and about
    1.7× the wall time.
  * Per hidden-correct solution, amortized G ($0.0060) is cheaper in API dollars than H ($0.0082). Cold G
    ($0.0134) is more expensive.
* **H vs C+.**
  * **Correctness:** H passed 9 more cells (from 4 tasks) with no losses. Both nominal intervals exclude zero;
    there is no multiplicity adjustment, and the t lower endpoint is +0.3 pp.
  * **Cost:** C+ is the cheapest arm in API dollars once its plan is reused (amortized $0.0033 per attempt).
    Cold, it costs more than H per attempt.
* **G vs C+.** Inconclusive overall: +3.3 pp, intervals include zero. Because the two arms share pre-trigger
  trajectories, the whole difference is 2 rescues from G's evidence-informed reviews, both on one hard task,
  among 8 shared triggers. C+'s generic reconsideration rescued none and never revised the plan. This compares deployed packages: code
  visibility, diagnostics and the delivery schema differ together.

## 10. Interpretation

The results separate two objectives that the project had previously folded together.

* **Reasoning transfer into locally authored code (C+, G).**
  * On unseen tasks, shared planning plus at most one frontier replan left the local model well below frontier
    correctness on hard tasks (13–15/24 vs 21/24).
  * G's evidence-informed review rescued 2 of 8 triggered cells, both on one task, where evidence-free
    reconsideration rescued none. Overall superiority of G over C+ is not established.
  * These arms are the cheapest in recurring API dollars once a plan is reused, but they spend the most local
    compute and wall time.
* **End-to-end hybrid efficiency when frontier implementation is allowed (H).**
  * Accepting easy local successes and otherwise handing over to a guarded frontier tied B on all 59 resolved
    pairs (H 53–54/60 vs B 54/60) at about two thirds of B's API spend. Equivalence is not established.
  * The early-termination guard did about three quarters of that work.
  * Local execution added a small further saving with an interval crossing zero, worthwhile only at low GPU
    prices.
  * V1 rejected nothing; its one abstention escalated a cell.

Which design to prefer depends on the constraint.

* **When correctness on hard tasks matters and frontier coding is acceptable,** H, B-Guard and B are the
  candidates. Among them, B-Guard and H are cheaper than B. H beats B-Guard on API spend but costs latency and
  GPU time.
* **When local authorship is required,** or API dollars dominate and plans are reused across attempts, G or C+
  are cheaper in API dollars at a substantial correctness cost on this cohort. G gained two cells over C+; the
  difference is not established.

The study does not show that any single design dominates on every objective.

## 11. Relation to historical evidence (different cohorts; not same-cohort comparisons)

* **Original A–E** (60 tasks, 180 cells per condition, Ollama 0.40.17): A 53.3%, B 96.7%, C 71.7%, D 54.4%,
  E 55.0%.
* **Historical F/G extension** (same 60 tasks, Ollama 0.40.19, development exposure, 4 unresolved cells):
  F 132/177 scored, G 151/179 scored.
* **On the new cohort:** B is 90.0% and G 76.7%. C+ (73.3%) is close to historical C (71.7%), but C+ is a
  different, frozen control.
* B and G passed less often here than in their historical evaluations. The task composition changed, and
  historical G had development exposure and an unresolved cell. C+ and final H have no like-for-like historical
  run. No conclusion about A, C, D, E, F or H-AR follows from this cohort.
* **H2 development estimates stay development evidence:** 25.33% matched saving vs B and 13.52% vs B-Guard
  (standard), on the `live12` slice. The independent matched figures here are 35.2% and 11.9%.

## 12. Limitations

1. **Small sample.** There are 20 tasks; seeds are clustered within tasks. Several CIs are wide, and zero-loss
   bounds of 13.9–14.6% remain.
2. **One unresolved H cell.** It was a provider HTTP 400 whose cause is not recorded, so H's pass bounds span 1.7 pp.
3. **Operator classifications.** Two context-overflow cells were classified under the registered measurement rule.
   The frozen dispatcher's all-complete seal gate could not represent them, so the seal was written by the
   launcher in the frozen schema. Both are disclosed in full.
4. **Seal v1 superseded.** It was archived unread because of a launcher record omission. Scoring is deterministic
   across both seals.
5. **Judge.** Only a statement-level screen was run. The shared single-case failure on M03 is unadjudicated;
   absolute rates may understate every arm equally.
6. **B-Guard is counterfactual.** Its costs and correctness are reconstructed; there is no live latency.
7. **Costs are token-derived.** Invoices may differ, and cached-input rates depend on provider caching.
8. **Partial hardware coverage.** C+/G GPU time and CPU coverage are partial (C+/G hardware rows unavailable;
   CPU coverage incomplete for H), and the setting is a single local GPU and runtime.
9. **Near-deterministic local decoding.** With a shared plan and seed, local decoding made C+ and G identical
   before the trigger. Seeds are therefore weak replicates for the local arms.
10. **Context limit.** The 16K local context bound C+ and G on one task-seed.
11. **Single models.** Results cover one frontier model and one local model; pretraining contamination cannot be
    excluded.
12. **H selection and V1.** H was chosen on development data through the preregistered fallback ladder. V1's
    prospective benefit over static checks was not observable here (0 rejections). Local accepts came only from
    easy and one medium task.
13. **Multiplicity and concentration.** There are four primary comparisons with no adjustment. H's wins over G
    come from 3 tasks, over C+ from 4 tasks, and G's over C+ from 1 task.
14. **Incident sensitivity (outcome bounds, not CIs).** The HTTP 400 lets H − B and H − B-Guard range over −1.7
    to 0.0 pp. If the two context-overflow cells were instead treated as unresolved, the bounds would be:
    * H − G +10.0 to +13.3 pp
    * H − C+ +13.3 to +16.7 pp
    * G − C+ +1.7 to +5.0 pp

    Directions are unchanged. Task-level t intervals at those completions keep H − C+ above zero and leave H − G
    and G − C+ inconclusive.
15. **Seal custody.** Seal v2 was written after scoring v1 existed. That scoring was archived by file move, and
    the record correction cannot select outcomes. Its being unread is the operator's statement and cannot be
    proven from the package; the zero-difference rescoring shows the verdicts were unaffected.
