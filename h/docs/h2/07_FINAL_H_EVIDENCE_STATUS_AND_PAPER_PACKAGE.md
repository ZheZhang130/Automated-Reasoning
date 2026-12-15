# Final-H Evidence-Status Audit & Paper-Ready Research Package

This document provides: (1) a strict claim-by-claim **Final-H Evidence-Status Audit** preventing any attribution slip between pre-unseal `H-P-Verify-EA`, replayed `H-P-Stress-EA`, and post-unseal public-only §9.5 confirmation; and (2) **paper-ready sections** covering Research Progression, Contextual Interpretation across 10 regimes, 14-point Threats to Validity, Future Work, neutral Monday placeholders, and a Claim-to-Evidence Reference Table.

---

## 1. Exact Final-H Correctness, Performance & 6-Category Evidence-Status Audit

### 1.1 Exact Artifact Binding Check on §9.5 Confirmation (`runs/h2-confirm/H-P-Stress-EA/`)

Programmatic verification across all `12` cells of the post-unseal public-only §9.5 confirmation of `H-P-Stress-EA` (`896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d`) established:
- **12 / 12** on-disk `submission.py` files hash byte-identically to their `record.json` `submission_sha256` digests and bind `policy_sha256 = 89653461...`.
- **4 / 4 local accepts** (`abc394_b`, `abc396_a`, `abc384_b`, `abc383_b`, `3E/1M`) match `Seal-1` replay byte-for-byte and bind exact previously hidden-scored **PASS** verdicts in the single sealed hidden scoring batch (`40/40` each; `csc2108-judge:0.2.1`, identical task and hidden-suite digests).
- **0 / 8 freshly generated §9.5 frontier submissions** (`abc392_d`, `arc182_d`, `abc359_c`, `abc379_g`, `abc383_d`, `abc396_e`, `abc397_f`, `abc382_d`) match any of the `35` prior hidden verdicts in `hidden_verdicts.json`. Per §9.5 *(public suite only)* and §10 Rule 3 *(single hidden scoring batch)*, those 8 new frontier submissions have **not** been evaluated on the hidden suite.
- **Reporting Rule:** Never attribute the pre-unseal `9/12` hidden pass rate (or `0` paired hidden losses) directly to `H-P-Stress-EA`'s §9.5 frontier submissions. The `9/12` hidden-scored paired outcome belongs strictly to **pre-unseal `B-live`, shadow `B-Guard`, and live `H-P-Verify-EA`**; `H-P-Stress-EA`'s H2 correctness standing rests on (a) `10/10` hidden-correct reserve accepts (`0/63` wrong), (b) exact `12/12` routing-decision & `4/4` local-hash identity with the pre-unseal path, and (c) `4/4` exposed scaling counterexamples cleared. End-to-end hidden-scored validation of `H-P-Stress-EA` happens on Monday (`60` cells across `20` untouched tasks).

### 1.2 Final-H Evidence-Status Table (Six Mandatory Categories)

| Major Claim / Quantity | Exact Value & Scope | Evidence Status Category | Source Artifact |
|---|---|---|---|
| `H-P-Stress-EA` 63-probe reserve local acceptance precision | `10/10` hidden-correct (`6E/4M/0H`), `0/63` wrong accepts | **Exact artifact-bound reconstruction** *(sealed replay + single hidden batch)* | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| `H-P-Stress-EA` §9.5 live Stage-1 routing & local-hash fidelity | `12/12` decisions, `4/4` accepted local hashes byte-identical (`4/4` sealed PASS) | **Directly measured** *(routing/hashes)* + **Exact artifact-bound reconstruction** *(4 local hidden verdicts)* | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| `H-P-Stress-EA` §9.5 8 escalated frontier submissions hidden accuracy | `0/8` evaluated on hidden suite (`5` `GuardedEarlyStop`, `3` `Submitted` on public) | **Not yet established** *(public-only confirmation; validated Monday)* | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| Pre-unseal `live12` paired hidden accuracy (`B-live` / `B-Guard` / `H-P-Verify-EA`) | `9/12` each (`0` wins, `0` losses, `9` guard fires, `0` unresolved; 1-sided 95% upper loss bound `22.09%`) | **Directly measured** (`B-live`, `H-P-Verify-EA`) / **Exact artifact-bound reconstruction** (shadow `B-Guard`) | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| `H-P-Stress-EA` matched API savings vs `B` & `B-Guard` (Monday `20/40/40`) | `25.33%` std / `21.21%` cac vs `B`; `13.52%` std / `15.10%` cac vs `B-Guard` (95% CIs `[5.42%, 30.07%]` / `[6.28%, 31.34%]`) | **Matched counterfactual estimate** *(paired `B`/`B-Guard` prefix bills on `live12`)* | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| Cost decomposition (guard-only vs marginal local collaboration, std) | Guard-only (`B - B-Guard`): `$0.001724` (`13.66%`); marginal local (`B-Guard - H`): `$0.001474` (`13.52%` of guard) | **Matched counterfactual estimate** | [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md) |
| `H-P-Stress-EA` observed §9.5 live API spend (Monday `20/40/40`) | `$0.007936` std (`-37.13%` vs `B`) / `$0.006771` cac (`-35.59%` vs `B`); residual vs matched `-$0.001490` / `-$0.001513` | **Directly measured** *(stochastic single draw; matched counterfactual preferred for comparisons)* | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| `H-P-Stress-EA` live wall latency & local GPU compute (`C5`, `live12`) | `p50 18.830 s` (`+7.669 s` vs `B`), `p90 32.195 s` (`+8.320 s` vs `B`), mean wall `20.126 s`; GPU kernel `4.352 s` (`4.466 s` weighted); HTTP inf. `8.208 s`; V1 CPU `0.0 s` (`0/4` triggered) | **Directly measured** *(RTX 4080 SUPER, sequential host)* | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| `H-P-Stress-EA` GPU break-even & `$0.10–$1.00/GPU-hr` all-in savings | Break-even **`$1.1879/GPU-hr`** vs `B-Guard` (CPU `$1/hr`); at `$0.25/hr`: `+22.87%` / `+18.26%` vs `B`, `+10.67%` / `+11.92%` vs `B-Guard`; at `$1.00/hr`: `+2.14%` / `+2.39%` vs `B-Guard` | **Modeled** *(combines measured local RTX 4080 SUPER time + matched counterfactual API bills + assumed hourly rates)* | [h2_results_sanitized.json](exports/h2_results_sanitized.json) |
| `V1` scaling-failure protection (`4/4` exposed catches, `0` reserve triggers) | `4/4` exposed component catches; `0` incremental catches/saves vs `H-P-AST` on H2 reserve (`C2(a)` unmet) | **Preliminary** *(exposed component evidence)* / **Not yet established** *(prospective incremental benefit over AST)* | [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md) |
| `H-AR` selective reasoning transfer vs direct takeover | `4/4` zero-violation parses, `3/3` exact hints, `1` active `ESCALATE`, `1` exploratory public repair (`15/40`); `0/1` primary gated rescues (`C3 = INSUFFICIENT_EVIDENCE`) | **Preliminary** *(mechanics/transfer)* / **Not yet established** *(rescue rate & net deployment ROI)* | [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md) |
| Independent 4-arm comparison (`H` vs `B`, `G`, `C+`, `B-Guard`) on untouched tasks | `20` tasks (`4E/8M/8H`) × `3` seeds (`240` cells) | **Not yet established** *(pending Monday independent validation)* | [08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md](08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md) |

---

## 2. Paper-Ready Research Progression & Contextual Interpretation

### 2.1 Research Progression (Paper-Ready Draft)
Our investigation progressed from baseline characterization (**A** unaided local `qwen3.5:9b`, `96/180`; **B** frontier `gpt-6.2-sol`, `174/180`) through structured frontier-to-local reasoning interventions (**C** upfront algorithmic planning, `129/180`; **D** prose contracts, `98/180`; **E** post-failure diagnosis, `99/180`) and executable verification / failure-informed augmentation (**F/F3** specification-driven checking and gated repair, `132/177`; **G/G3** evidence-informed replanning, `151/179`). Across C–G and their refinements (`D2`/`E2`, `FG1–FG5`), a central insight emerged: **detecting a defect, deciding when to intervene, delivering actionable guidance, and enabling a smaller model to convert that guidance into hidden-correct code are distinct bottlenecks.** Condition **C+** was constructed to control for the causal value of a second planning opportunity without execution evidence.

Condition **H** shifted the lens from maximizing aided local pass@1 to **end-to-end hybrid system efficiency** when guarded frontier implementation is permitted. In H1, bounded local acceptance paired with Action-2 guarded frontier early stopping (`H-P`) achieved strong matched API savings (`31.78%` std / `27.89%` cached vs `B` on 24 development tasks) but exposed a silent clean quadratic timeout (`abc356_e@2109`). In H2, we built and prospectively evaluated both a selective A–G reasoning-assist synthesis (**`H-AR`** paired against a `$0`-API evidence-echo control **`R0`**) and local executable verification (**`V1`** scaling checks, **`V2`** Tier-2 differential checks, and Turn-1 early abort). Under sealed pre-registered criteria, `V2` failed its recovery gate (`C2(b)`), `H-AR` received only `1/63` gated triggers (`C3 = INSUFFICIENT_EVIDENCE`), and **`H-P-Stress-EA`** emerged via the §11.2 fallback ladder and passed mandatory §9.5 confirmation for Monday's independent 4-arm comparison (`B`, `C+`, `G`, `H` + shadow `B-Guard`).

### 2.2 Contextual Interpretation & Paper-Ready Discussion
> **Core Research Thesis (Refined):** *Frontier-generated reasoning can substantially improve local coding accuracy, yet reasoning-transfer effectiveness does not automatically translate into end-to-end economic superiority when direct frontier code generation is permitted. The practical value of upfront planning, contracts, diagnosis, executable verification, reasoning augmentation, and guarded frontier takeover depends jointly on the deployment objective, task difficulty, local implementation capacity, intervention pricing, available execution evidence, and artifact reuse. Condition H demonstrates how empirical lessons from Conditions A–G inform a practical hybrid architecture—and simultaneously maps the conditions under which C, G, and selective reasoning assistance remain valuable.*

Crucially, our findings separate **two distinct research objectives**:
1. **Objective 1 — Improving reasoning-assisted local coding:** When code must be authored locally or plans are amortized across repeated attempts, upfront algorithmic planning (**C**, `+34/-1` over A) and evidence-informed augmentation (**G**, `151/179`, `38/59` hard) deliver large, statistically reliable gains.
2. **Objective 2 — Optimizing end-to-end hybrid system effectiveness and resource efficiency:** When clean frontier takeover is allowed on cold one-off tasks, paying for full frontier planning or post-failure review often approaches or exceeds the cost of letting guarded B write the solution directly—favoring bounded local execution with early abort, `$0`-API verification safeguards, and guarded takeover (`H-P-Stress-EA`).

#### Contextual Regimes (Distinguishing Empirically Observed vs Plausible Implications)

| Contextual Regime | Empirically Observed in This Study | Plausible Implication Requiring Further Validation |
|---|---|---|
| **1. Direct frontier coding permitted vs local-only authorship** | B solved `174/180` historically; `H-P-Stress-EA` escalated `8/12` on `live12` (`5` guarded). | Cheap, accurate direct frontier coding tightens the price ceiling on hints; where local authorship is mandatory, C and G solve a task takeover cannot. |
| **2. Reasoning vs local implementation gap** | C added `+33` net solves (`42/43` plans sound); yet in H2 `H-AR`, Qwen failed G1 on `2/3` reviewed exact hints. | Stronger local coders, richer editing tools, or larger repair budgets may raise hint conversion—while also raising unaided A's baseline. |
| **3. One-off cold execution vs amortized reuse** | Cold vs 3-seed amortized cost: C `$0.00951 -> $0.00317`, G `$0.01285 -> $0.00651`. | Repeated seeds, multi-language implementations, or template families favor reusable plans, invariants, and specs; cold one-off tasks penalize upfront authoring. |
| **4. Frontier pricing structure & latency** | On compact failures, a `$0.0047` hint needed `~90%` safe avoidance vs `$0.0052` guard (H2 primary needed `83.9%`). | If full coding becomes disproportionately pricier than short hints, `R2`/`H-AR`/`G` gain ground; uniform price scaling across both does not invert API rankings. |
| **5. Local GPU availability & latency budget** | `H-P-Stress-EA` used `4.466 s` weighted GPU (`$1.188/GPU-hr` break-even vs guard), adding `+7.7 s` p50 / `+8.3 s` p90 wall latency over B. | Idle local GPUs favor local trials; congested queues or strict tail-latency SLAs favor direct B. Fixed-speed hourly sensitivity is not a cloud-GPU benchmark. |
| **6. Task difficulty mix** | `H-P-Stress-EA` accepted `6/6` E, `4/14` M, `0/43` H reserve cells; `4` T2 stalls yielded `1` gated H-AR trigger. | Easy-heavy mixes amplify local savings; hard-heavy mixes push most traffic to early abort + guarded B, shrinking local-only gains. |
| **7. Actionable execution evidence & verifier coverage** | F3 caught `17/23` selected silent failures; V1 never triggered on 10 Tier-1 reserve accepts; V2 lost `2` correct Tier-2 candidates to unsupported grammar. | Rich test suites and exact validators amplify F/G/H-AR; ambiguous or multi-answer specifications weaken automated verification. |
| **8. Code privacy / visibility boundaries** | `C+` withholds local code & tracebacks; `G3-codeonly` matched `G3-replan` (`10/13` dev); `H` sends only raw statements to Stage 2. | Where local code cannot leave the host but problem statements can, statement-only planning (`C`/`C+`) remains feasible while code-visible review (`G`) is disallowed. |
| **9. Asymmetric error costs & safety assurance** | Exposed V1 caught `4/4` scaling failures; pre-unseal `0/12` paired losses still carry a `22.09%` exact upper bound. | Safety-critical domains may justify stricter thresholds (`H-P-Strict`), generated specs, or human review despite higher API spend. |
| **10. Artifact longevity beyond single-shot contest scoring** | Study measured single-submission hidden pass@1 only; no human maintainability or comprehension value measured. | In education, auditing, or team engineering, human-readable plans, contracts, and diagnoses hold intrinsic value outside single-attempt token economics. |

**Monday Independent Validation Placeholders (Strictly Neutral):**
- **H vs B:** `[PENDING MONDAY — 20 tasks × 3 seeds: hidden pass@1, discordant pairs, task-clustered 95% CI, observed/matched std & cached API cost, GPU/wall latency]`
- **H vs Shadow B-Guard:** `[PENDING MONDAY — resolvable pairs, unresolved bounds, marginal local savings, guard-only share, hardware sensitivity]`
- **H vs G:** `[PENDING MONDAY — paired pass@1 delta & CI, cold vs 3-seed amortized cost, local authorship & latency trade-off]`
- **H vs C+:** `[PENDING MONDAY — paired pass@1 delta & CI, shared-plan cost normalization, V1 telemetry]`
- **G vs C+:** `[PENDING MONDAY — paired pass@1 delta & CI, trigger/KEEP/REVISE/delivery counts, cost & causal scope note]`

---

## 3. Comprehensive 14-Point Threats to Validity & Future Work

### 3.1 Threats to Validity
1. **Task selection & historical exposure:** H2's 43-task reserve was withheld from H1/H2-prep execution, yet came from the project's 169-task consumed pool (e.g., `abc384_b` appeared in FG2); Monday's 20-task cohort provides true unconsumed-task evaluation, though upstream benchmark contamination in model pretraining remains outside study control.
2. **Small sample sizes & clustered seeds:** H2's `63` probes cover `43` tasks and `live12` covers `12` tasks at `1` seed (`0/12` paired losses still allows a `22.09%` 1-sided 95% upper bound); Monday's `240` cells represent `20` independent task clusters (`df=19`), never `60` independent tasks per arm.
3. **Difficulty distribution & transportability:** Local acceptance concentrated in easy/medium tasks (`0/43` hard accepts); `20/40/40` reweighting over `3E/4M/5H` live tasks relies on stratum representativeness.
4. **Architecture search & §11.1/§11.2 selection ambiguity:** Choosing `H-P-Stress-EA` over `H-P-AST` on an exact `C4` tie (`13.52%`) reflects the §11.2 fallback-ladder ruling; `H-P-Strict`'s `-5.54` pp gap rested on a single live medium task (`abc383_b@2108`).
5. **Event scarcity & in-sample screening:** Exposed smoke panels were enriched for known defects; the `>=950`-char H-AR gate was fit in-sample; `n=1` primary prospective H-AR trigger cannot reliably estimate rescue rates or rare harms.
6. **Sealing & evidence-class boundaries:** Exposed smoke, `$0` diagnostic replay, pre-unseal H2, and public-only §9.5 confirmation answer different questions and must never be pooled; §9.5's `8` frontier submissions remain unscored on hidden.
7. **Frozen judge limitations:** Exact `Decimal`/string matching conflicted with float tolerance (`abc392_d`, `15/40`) and multi-answer specs (`abc396_e`, `26/40`), alongside historical invalid hidden inputs and output caps; primary scores remain frozen with blinded task-symmetric sensitivity analysis defined in `08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md`.
8. **Counterfactual comparators:** Shadow `B-Guard` reconstructs API spend and scored bytes but not live wall latency or cache-warming drift; matched costs substitute paired B paths; Monday `G` vs `C+` bundles code visibility with execution diagnostics.
9. **Historical runtime drift & missing cells:** A–E ran on Ollama `0.40.17` while F/G/H ran on `0.40.19`; historical F (`3/180`) and G (`1/180`) had missing cells requiring explicit assigned-denominator bounds (`132–135/180`, `151–152/180`).
10. **Verifier grammar coverage & shared misconceptions:** `V1` checks high-work runtime only, never semantic correctness, and abstained on `2/14` unique candidates (both Tier-2 hard); `V2` and `H-AR` G3 resample the same local model and can share correlated bugs.
11. **Replay vs live fidelity:** Replay guarantees decision and accepted-hash identity (`12/12` & `4/4`), not exact wall timings or rejected pre-escalation prefixes (`10/12` raw Stage-1 hashes on `H-P-Verify-EA`).
12. **Hardware & time-basis accounting:** Ollama GPU kernel time (`4.352 s`) differs from HTTP inference elapsed (`8.208 s`), outer wall (`20.126 s`), and reserved host power; hourly cloud-rate sensitivities hold RTX 4080 SUPER speed fixed.
13. **Pricing assumptions & stochastic bills:** Standard `$2/$10`, project-cached `$0.10/M`, and `6×` conservative ledgers are analytical models, not invoices; single-run observed frontier savings include substantial stochastic residuals (`-$0.00149` on `H-P-Stress-EA`).
14. **External & procedural validity:** Findings are bounded to one local/frontier model pair (`qwen3.5:9b` / `gpt-6.2-sol`), contest Python tasks, one workstation, and a non-Claude strategic reviewer substitution (GPT-6.2 Astra) necessitated by weekly quota exhaustion.

### 3.2 Scientifically Grounded Future Work (Out of Scope Tonight)
1. **Trigger-enriched prospective `H-AR` vs `R0` study:** Accrue a large outcome-blind stream (`>=232+` tasks) to isolate conditional rescue rates, witness ablations, and `R0-N` neutral controls with matched guarded-B receipts on every triggered cell.
2. **Dedicated live selective pre-code planning (`R2`):** Pair a frozen public router with compact pre-code sketches vs no sketch, full C, and guarded B under equal local budgets and amortized vs cold accounting.
3. **Matched-cap `V1` vs `H-P-AST` verification benchmark:** Compare `H-P-AST` equipped with a `513`-token early abort directly against `H-P-Stress-EA` across scaling-enriched and representative panels with validated float/multi-answer checkers.
4. **Stronger local coders, adaptive frontier effort (`R4`), and `G3-codeonly` attribution:** Test whether stronger local models shift the reasoning-transfer vs takeover frontier, whether low-effort frontier coding (`R4`) beats Action-2 guarding, and how much of G's gain stems from code visibility alone.

---

## 4. Claim-to-Evidence Reference Table

| Claim Summary | Canonical Documentation | Machine-Readable Export / Code |
|---|---|---|
| Historical A–E pass@1, paired CIs, cold/warm costs | `results/final-main/report/report.md` | `FINALIZATION_MANIFEST.json` |
| Historical F/F3 & G/G3 pass@1, missing bounds, review costs | `results/fg-historical/report.md`, `fg/docs/fg3/03_RESULTS_FG3.md` | `results/fg-historical/summary.json`, `joined-ag.json` |
| D2/E2 refinements & provider-matched limits | `enhanced_de/docs/04_RECOMMENDATIONS_AND_HANDOFF.md` | — |
| H1 offline replay, 22% fixed-A ceiling, A failure taxonomy, C+ smoke | `h/docs/h1/02_OFFLINE_ANALYSIS.md`, `03_C_PLUS_CONTROL.md`, `08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md` | `h/docs/h1/exports/h1_master_summary.json`, `h1_ledger_sanitized.json` |
| H2-prep 232-cell census, R1–R4 screening, `h-ar-v1` smoke & `h-ar-v2` replay | `h/docs/h2-prep/01_RESEARCH_CONTINUITY_AND_ARCHITECTURE.md`, `02_IMPLEMENTATION_AND_SMOKE_RESULTS.md` | `h/verify_local.py`, `h/reasoning_assist.py` |
| Pre-opening H2 preregistration, hashes, slicing & criteria | [00_H2_PREREGISTRATION.md](00_H2_PREREGISTRATION.md), [01_DAYTIME_SEAL1_CHECKPOINT.md](01_DAYTIME_SEAL1_CHECKPOINT.md) | [preregistration_spec.json](preregistration_spec.json) |
| Prospective H2 results, corrected Tier-2/GPU, `H-AR` vs `R0`, §9.5 confirmation | [02_H2_EXPERIMENTAL_RESULTS.md](02_H2_EXPERIMENTAL_RESULTS.md), [06_RESEARCH_CONTINUITY_AND_MECHANISM_AUDIT.md](06_RESEARCH_CONTINUITY_AND_MECHANISM_AUDIT.md) | [h2_results_sanitized.json](exports/h2_results_sanitized.json), [h2_ledger_reconciled_sanitized.json](exports/h2_ledger_reconciled_sanitized.json) |
| Final Condition H (`H-P-Stress-EA`) & C+ freeze pins, attestation | [04_FINAL_H_AND_C_PLUS_FREEZE.md](04_FINAL_H_AND_C_PLUS_FREEZE.md) | [final_freeze_manifest.json](exports/final_freeze_manifest.json), `h/audit_h2_final.py` |
| Monday validation protocol, judge-defect policy, readiness & budget forecast | [05_MONDAY_VALIDATION_LAUNCH_RUNBOOK.md](05_MONDAY_VALIDATION_LAUNCH_RUNBOOK.md), [08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md](08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md) | `h/monday/analyze_monday.py`, `h/monday/test_analyze_monday.py`, [templates/monday_reporting_templates.md](templates/monday_reporting_templates.md) |
