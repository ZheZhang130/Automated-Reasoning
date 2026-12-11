# FG5 results and research handoff

**Retain F3-A4 as the benchmark Condition F.** Both FG5 candidates missed the preregistered development screen. In exploratory validation, F5-exec, C and F3-A4 each passed 13/18 cells. C-refined passed 12/18. F5-exec used more frontier resources than F3-A4 and cleared neither replacement path.

## 1. Literature review and independent design proposals

Gemini 4 Neon reviewed specification synthesis, property-based and oracle tests, verifier-guided planning, weak–strong collaboration and self-correction. The review drew on work including ALGO, CRITIC, LLM-Modulo, Parsel and TiCoder. It proposed comparing informal review with spec-conditioned review, then using tiny executable plan models to falsify concrete claims. It also proposed a matched-effort joint authoring check and selective pre-coding verification paired with the post-pass gate. These were design hypotheses for this setting. Gemini warned that a translator supplied with the spec or asked for an optimized full-scale solver would contaminate the comparison with direct frontier coding. [Gemini literature review and bibliography](agent_reports/2026-12-10_gemini_literature_review.md)

Codex Astra independently proposed a matched informal review control, separate plan and spec authoring, a selective machine-evidence arm that inherits the spec-text decision without a discrepancy, and independent measurements of plan correctness, local implementability and policy cost. Astra recommended pricing reused artifacts explicitly and including all assigned cells, including never-public-pass states. Its proposal informed the design. The committed preregistration governs the actual comparisons. [Astra reassessment and proposal](agent_reports/2026-12-10_codex_astra_reassessment.md) · [FG5 preregistration](01_STAGE_A_AND_PREREG.md)

## 2. Reassessment of earlier F cycles

| Cycle | What the evidence supports | Main limitation |
| --- | --- | --- |
| Official D / enhanced D2 | Passive D passed 98/180 versus A 96/180. Active D2 property and oracle checks detected 38/46 and 40/46 offline mutants. A and each D2 policy passed 7/16 on fresh validation. | Detection did not translate reliably into 9B repair. D2 also missed all three validation public-pass/hidden-fail states and raised one harmless stress alert. |
| FG1 | On 13 archived defective public-passing candidates, stress, property and oracle detected 4, 8 and 11. Raw live property witnesses repaired 1/8. | Runtime drift changed some live candidates. Delivery changes had little paired evidence. |
| FG2 | On eight shared property firings, frontier full, example and blind review rescued 6, 7 and 6, with sham 0. | The lean bank had false alerts and the fresh pilot had no defective public-passing candidates. Mandatory audit incurred regressions and delivery failures. Adding specs at public failure showed no gain over a public-evidence control on the common states. |
| FG3 | Dual admission and statement-only authoring supported selective post-pass review. Development gate fired on 15/17 eligible failures. Verify, blind and example review repaired 13, 14 and 12 of the 15 firings. | The 0/123 false-alert count on hidden-passing candidates pools overlapping checks. Evidence content showed no incremental repair advantage on the common firings. A4 repaired 4/4 pilot timeout cells across two tasks after unsealing, so that estimate is outcome-informed. |
| FG4 | Development C/F3-A4/stress-only/TDD/TDD-escalation passed 12/29/13/16/24 of 45. Fresh validation passed 10/11/10/12/12 of 27, and the TDD replacement bar was unmet. Low-effort joint authoring saved 40% and matched offline bank detection. | Semantic and stress feedback differed in timing and reach. No fresh escalation fired. Joint authoring produced two faulty hard-task plans in a 12-task mixed cohort, with effort and plan length confounded. |
| FG5 | Stage A judged 42/43 original plans algorithmically correct, including three slow CPython renderings. It attributed 0/59 archived C failures to an inherited plan defect. A faithful model and the bank exposed the sole defect, which archived C implementations had already corrected. | Stage A used consumed tasks and researcher-written models. The live FG5 contrasts found sparse discrepancy triggers and no gain over C on six fresh hard tasks. |

Astra reconciled earlier reported outcome rows with saved evaluations. The earlier experiments primarily measured detection and repair on candidate programs. FG5 adds an upstream plan-level test with an informal review control. A gate's ability to select a defective candidate, the reviewer's ability to repair it, and the cost advantage of buying selection are separate empirical questions. [Astra evidence ledger](agent_reports/2026-12-10_codex_astra_reassessment.md) · [Stage A1](agent_reports/2026-12-10_codex_sol_stageA1_plan_audit.md) · [Stage A2](agent_reports/2026-12-10_codex_sol_stageA2_plan_audit.md) · [FG3 results](../fg3/03_RESULTS_FG3.md) · [FG4 results](../fg4/05_RESULTS_RECOMMENDATION.md)

## 3. Hypotheses, criteria and user-approved deviations

H-R predicted that informal review would meet or exceed C, H-T predicted that admitted spec material would beat informal review, and H-X predicted incremental gains from machine evidence where a discrepancy reproduced. The safety hypothesis was preservation of C passes. The development screen required at least +2 net cells on two tasks versus C, at least +1 versus R on one improving task, no S/D regressions and at most one overall, missing submissions at most C + 1, and blinded attribution of a decisive change to spec material R lacked. Preference for X also required two genuine reproduced discrepancy tasks, at least +1 over T and no extra regression. Validation V1/V2/V3 required +2 versus C on two tasks, +1 versus R with positive net on at least two tasks, and at most one C regression. The F3-A4 replacement rule in §6 was kept verbatim and applied in §11. [Preregistration, §§2 and 6](01_STAGE_A_AND_PREREG.md)

The user approved three deviations on 2026-12-11.

1. Use one development seed per task, the first archived seed in `f5-dev-cohort-1seed.json`, to save GPU time. This reduced each arm from 21 to 11 assigned cells while preserving the 11 tasks and strata.
2. Run six-task, three-seed validation for R, the better observed spec candidate and F3-A4 alongside C even if the development screen fails. Both failed. F5-exec was selected before unsealing and validation is **exploratory**. All arms completed before hidden scoring.
3. Skip the Gemini G1 blinded revision audit and the final independent Codex Astra A1 and Gemini A2 audits. Development criterion 5 remains unassessed. The two retrospective Stage A plan audits were completed earlier.

## 4. Implemented mechanisms and controls

| Arm | Frontier information and timing | Local 9B delivery |
| --- | --- | --- |
| C | Statement-only plan-v1 authoring | Original plan and public checker |
| C-refined (R) | Pre-coding review of statement and exact plan-v1 | Original plan on KEEP, revised plan on REVISE |
| F5-spec (T) | R packet plus independently authored, fully admitted F3 spec properties, module and up to six reference-computed examples | Same plan interface as R |
| F5-exec (X) | Separate low-effort translator sees statement and plan-v1. On a reproduced discrepancy, reviewer sees T's packet plus one discrepancy. Otherwise X inherits T | Same plan interface as R |
| F3-A4 | Frozen gate at first authoritative public pass. At most one frontier review after a verified discrepancy or stress timeout | Original plan, then frozen F3 review delivery and public-only rollback when applicable |

R, T and X match reviewer model, medium effort, 6,000 completion tokens, KEEP/REVISE schema, and revision cap `min(1000, plan-v1 words + 120)`. T/X worked examples must come from the validated packet. T/X inherit R when full admission fails. The naive translator runs only on public and small cases, and its code stays local. Planning arms use original C injection and stop at ordinary C submission. The local runner uses frozen-v6 and qwen3.5:9b Q4_K_M with 16k context, 4,096-token replies, whole-file rewrites, 20 actions, three public repair groups and 600 seconds. KEEP reuses the archived C outcome with identical local inputs. Identical changed plans share runs at the same task and seed. [Implementation and prompt hashes](02_F5_IMPLEMENTATION.md) · [Frozen prompt text](F5_PROMPTS.md) · [Scope and determinism replay](00_SCOPE_AND_FREEZE.md)

## 5. Development and exploratory validation results

| Cohort | C | C-refined | F5-spec | F5-exec | F3-A4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development, 11 consumed tasks × one seed | 6/11 | 6/11 | 6/11 | 7/11 | 6/11 reconstructed |
| Exploratory validation, six fresh hard tasks × three seeds | 13/18 | 12/18 | Inherited by X, no separate arm | 13/18 | 13/18 |

Development C-refined tied C cell for cell. T rescued one C failure and regressed one stratum D pass. X inherited T's rescue and preserved the D pass through a separate revised plan. X netted +1 versus both C and R on one task, missed criterion 1, and had only one genuine reproduced discrepancy against the two-task preference requirement. T missed criteria 1–3. Both cleared the missing-submission check. Criterion 5 was unassessed. X was named exploratory finalist while hidden validation results were sealed. [Development review records](03a_DEV_REVIEWS.md) · [Development outcomes and screen](03_DEV_RESULTS.md)

All validation cells scored after all 40 unique runs reached completion. X had zero rescues and regressions versus C or F3-A4, and two rescues and one regression versus R, with positive net on one task. V1 and V2 failed. V3 passed. The six translators reproduced zero discrepancies, so X delivered T's decisions on every task. All task-level sign-flip p-values were 1.00 in both cohorts. The exploratory X versus R task-bootstrap 95% net interval was [−3, +6]. Seeds share plan artifacts, and the six task clusters limit inference about generalization. [Exploratory validation outcomes, pairing and seal](04_VALIDATION_RESULTS.md)

## 6. Correctness, safety and resources

Stage A's gate caught the one known logical error and gave zero alerts on 39 checked correct plan models. In development, 11 translators parsed and one genuine discrepancy reproduced. One bank lacked an admitted reference, and inconclusive timeouts for one translator never qualified. In validation, all six banks passed full admission and the translations passed 17 public and 148 generated checks. Bounded agreement can miss logic defects and does not certify full-scale feasibility. The skipped audits limit attribution and assessment of revision quality. Hidden judge results entered offline scoring after intervention decisions were fixed. Final model input isolation followed the flow in §4. [Stage A and preregistration](01_STAGE_A_AND_PREREG.md) · [Development review records](03a_DEV_REVIEWS.md) · [Validation run and gate records](04_VALIDATION_RESULTS.md)

**Actual FG5 frontier use.** Counts and prompt/completion tokens come from `E:\CSC2108Local\fg3-study\api-ledger-fg3.json`. Completion includes reasoning. USD is token-derived standard spend, with a 6× conservative charge. All 64 incremental requests completed. The 33 development requests comprised 11 R reviews, 10 T reviews, 11 translations and one X review. After six early validation plans, validation spent 25/45 budgeted requests on six specs, six R reviews, six T reviews, six translations and one F3 review. Development spent 33/50. P6 issued zero paid requests.

| Actual window | Requests | Prompt tokens | Completion tokens | Standard USD | Conservative USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Early validation C plans | 6 | 3,463 | 4,500 | 0.051926 | 0.311556 |
| Development reviews and translations | 33 | 73,227 | 18,374 | 0.330194 | 1.981164 |
| Validation preparation and intervention | 25 | 46,988 | 12,319 | 0.217166 | 1.302996 |
| FG5 total | 64 | 123,678 | 35,193 | 0.599286 | 3.595716 |

The final ledger has **485/550 completed requests**, **USD 4.770306 standard and USD 28.621836 conservative** against the USD 45 cap. It has 65 requests and about USD 16.38 conservative headroom. The TLS error fetching the LiteLLM price map led to its local fallback. The cost reconciliation uses stored request usage and archived artifact prices. The P3 interruption after two spec calls resumed from verified cache and did not repeat those calls. [Development ledger and restart](03_DEV_RESULTS.md) · [Validation reconciliation](04_VALIDATION_RESULTS.md)

**Policy cost.** Each row prices an arm independently. Cold charges applicable calls separately per attempt. Three-seed amortisation shares task-level artifacts and keeps candidate-specific F3 reviews charged to the triggered cell. For F3-A4, specs become payable at the first authoritative public pass. Development includes archived plan and spec costs, including the partial spec used to resolve the fallback. Five development plans had no matching `fg3` ledger row for the delivered artifact and use archived plan usage and cost. X counts the translator even when it inherits T and counts the direct X review on the activated development task. Experimental calls used to measure other policies remain in the actual spending table.

| Development arm | Cold calls for 11 cells | Prompt / completion tokens | Cold USD total | Cold USD/attempt | Cold USD/hidden pass | Three-seed USD/attempt / pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 11 | 7,606 / 11,514 | 0.130352 | 0.011850 | 0.021725 | 0.003950 / 0.007242 |
| R | 22 | 28,134 / 19,357 | 0.249838 | 0.022713 | 0.041640 | 0.007571 / 0.013880 |
| T | 33 | 56,093 / 32,323 | 0.435416 | 0.039583 | 0.072569 | 0.013194 / 0.024190 |
| X | 44 | 73,943 / 34,866 | 0.496546 | 0.045141 | 0.070935 | 0.015047 / 0.023645 |
| F3-A4, reconstructed | 17 | 14,851 / 18,168 | 0.211382 | 0.019217 | 0.035230 | 0.006406 / 0.011743 |

The development amortisation projects the observed one-seed mix across three seeds. The same task-level calls and tokens are shared across 33 attempts in that scenario. Validation has actual three-seed denominators. [Development cost assumptions](03_DEV_RESULTS.md) · [Validation cost assumptions](04_VALIDATION_RESULTS.md)

| Validation arm | Calls cold / shared | Cold prompt / completion tokens | Shared prompt / completion tokens | USD total cold / shared | Cold USD/attempt / pass | Shared USD/attempt / pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 18 / 6 | 10,389 / 13,500 | 3,463 / 4,500 | 0.155778 / 0.051926 | 0.008654 / 0.011983 | 0.002885 / 0.003994 |
| R | 36 / 12 | 39,297 / 20,967 | 13,099 / 6,989 | 0.288264 / 0.096088 | 0.016015 / 0.024022 | 0.005338 / 0.008007 |
| X | 72 / 24 | 110,196 / 41,289 | 36,732 / 13,763 | 0.633282 / 0.211094 | 0.035182 / 0.048714 | 0.011727 / 0.016238 |
| F3-A4 | 32 / 13 | 28,811 / 28,705 | 14,339 / 11,965 | 0.344672 / 0.148328 | 0.019148 / 0.026513 | 0.008240 / 0.011410 |

The 12 unique development runs took 16.505 runner wall minutes on the GPU chain. C/R/T/X used 18.225/14.315/16.193/16.302 net local coding minutes with carry-forwards. Their zero-action and missing-submission counts were both two per arm. Validation ran 40 unique trajectories for 33.153 runner wall minutes, including setup and verification. C/R/X/F3-A4 used 16.181/17.345/16.129/17.488 net coding minutes with carry-forwards. Each reached 13 public passes, had one public-pass/hidden-fail and recorded four reply-cap truncations, with zero missing submissions. There were no run or judge infrastructure errors or reruns in the FG5 comparison batches. For historical context, the FG3 pilot's mean B call cost about USD 0.0031 and a full B attempt averaged 3.03 calls and USD 0.0093. [Development telemetry](03_DEV_RESULTS.md) · [Validation telemetry](04_VALIDATION_RESULTS.md) · [FG3 pilot economics](../fg3/03_RESULTS_FG3.md)

## 7. Representative cases

- `abc357_e@2108` was the development rescue. T clarified reachability via the reference and specified diagonal, successor-edge and component obligations. R shared several implementation instructions, passed public tests and failed hidden scoring. T passed hidden and X inherited it. One paired run and unblinded inspection leave the decisive instruction unresolved. [Development case notes](03_DEV_RESULTS.md)
- `abc383_d@2109` shows a successful plan check and a mixed implementation result. The translator reproduced a wrong fourth-root bound on generated input 36. All three reviews corrected the bound, including R independently. C, R and X passed. T exhausted its public repair allowance. X's advantage over T here is one local trajectory. [Development case notes](03_DEV_RESULTS.md)
- `abc367_g@2108` had zero actions across all planning policies after three 4,096-token truncations each. Shorter plans and explicit integer butterfly guidance still left a demanding implementation. [Development case notes](03_DEV_RESULTS.md)
- In validation, X's inherited KEEP preserved two C passes on `abc364_e` that R lost. R rescued `abc362_e@2110` after clarifying DP indexing and length bounds. On `abc356_e` the spec review clarified integer division and both C and X passed all seeds. [Validation case notes](04_VALIDATION_RESULTS.md)
- `abc364_f@2108` supplied validation's sole stress-triggered F3 review. Repair failed to regain a public pass, so rollback restored the baseline bytes and the same hidden score. [Validation case notes](04_VALIDATION_RESULTS.md)

## 8. Mechanisms considered and not tested

| Mechanism | Reason omitted |
| --- | --- |
| Executable step-level helper contracts | They require a stable mapping from plan steps to 9B helper interfaces. Prescribing decompositions changes local code structure and risks the derivation burden seen in C2. |
| Separate turn-0 verified obligations | An extra local packet would mix planner conditioning with direct coder conditioning. FG5 allowed brief obligations within the matched replacement plans. |
| Tiered authoring and checking ladders | Escalation tiers change who receives evidence and when. Calibrating those decisions requires a separate cohort and accounting for authoring at every tier. |
| SMT or proof-assistant encoding | General AtCoder plan semantics and Python performance need separate formal encodings and a toolchain beyond the frozen bounded-Python checker. |
| Full-plan CEGIS loops | Repeated frontier translation and repair exceed the single-review design and risk paying for a full frontier solution. |
| Integrated F5 + F3-A4 | The opt-in runner branch exists. Live forks on candidates produced by the revised plans would be needed to measure interaction, attribution and cost. |
| F3 repair-plan augmentation | This acts after a public pass and needs a fork at the same trigger with only the repair-plan editing instruction varied. |
| Matched-effort joint plan and spec authoring | The optional offline check was skipped to wrap up quickly at user direction. FG4's low-effort cost and plan-quality tradeoff therefore remains unresolved at matched effort. |
| Selective routing to pre-coding spec authoring or translators | An outcome-blind routing rule and independent validation would be needed to price selection. X tested selective discrepancy review after translation on every task. |

[Design alternatives and scope](agent_reports/2026-12-10_codex_astra_reassessment.md) · [Gemini mechanism proposals](agent_reports/2026-12-10_gemini_literature_review.md) · [FG4 joint economy assessment](../fg4/04_JOINT_ECONOMY.md)

## 9. Independent final audit and resolutions

**Independent audit skipped at user request**. The Codex Astra A1 and Gemini A2 independent final audits and the Gemini G1 blinded revision audit were all skipped at user request. There are no audit findings or resolutions. The completed Stage A1/A2 retrospective plan audits answer a separate question.

## 10. Implications for Condition H

Plan correctness rarely limited C on the 43 audited consumed tasks. The observed failure modes included indexing, state and invariant errors, slow Python implementations and replies truncated before any executed action. Implementability remains a plausible target, but FG5 did not show that the tested spec packet improves it reliably beyond informal review. F3-A4 supplies a mechanism for selecting which public-passing submissions get frontier attention. It cannot act on trajectories that fail before the first authoritative public pass. Any H combination with pre-pass help, post-pass selection or cost-sensitive routing requires direct evaluation of interactions and trigger rates. FG5 tested no H policy. [Stage A findings](01_STAGE_A_AND_PREREG.md) · [FG4 F and H design memo](../fg4/06_SPEC_REASONING_FOR_F_AND_H.md) · [Exploratory validation](04_VALIDATION_RESULTS.md)

## 11. Final Condition F recommendation

**Retain F3-A4.** Under the strict preregistration, neither development candidate advanced. Applying the same adoption rule to the exploratory data, X also failed V1 and V2 and cleared only V3. The replacement rule is quoted verbatim below. [Preregistration, §6](01_STAGE_A_AND_PREREG.md)

> **Replace F3-A4** only if additionally Y's net ≥ F3-A4 + 2 cells with cold USD per hidden pass ≤ 1.25 × F3-A4's, or Y's net ≥ F3-A4 at ≥ 20 % lower cold USD per attempt. F3 is charged a spec only where its first public pass makes it payable; Y is charged plan + spec + every review/translator call.

X tied F3-A4 at 13/18 with net 0. Cold USD/hidden pass was 0.048714 against a 0.033142 ceiling for the accuracy path. Cold USD/attempt was 0.035182 against a 0.015319 ceiling for the economy path, 83.7% above F3-A4's actual cold cost. Neither path cleared, and the V1–V3 complementary-mechanism criterion was unmet. [Replacement and sensitivity table](04_VALIDATION_RESULTS.md)

## 12. Frozen benchmark configuration

Use the existing `F` template entry for `F3-verify` with `stress_policy=trigger`. The frozen low-effort `F3-spec-v1` is lazy per task with at most two authoring attempts and dual-artifact admission. The 6.0 s judge time limit, first-authoritative-public-pass gate, single medium-effort `F3-review-v1` call, one local recheck note and public-only rollback are the configured reference. The A4 counterfactual reporting rule is retained. G remains strict `G3-replan`. The final benchmark configuration uses the existing launcher and template without an FG5 integration step. [FG4 freeze, §§1–2](../fg4/00_FREEZE_AND_SCOPE.md) · [Benchmark config template](../fg3/bench-config.template.json)

| Frozen item | SHA-256 |
| --- | --- |
| `F3-spec-v1` | `3652fe19b06af619eea8ec436461fd0026b46e01fb587f50147d21037a507f92` |
| `F3-review-v1` | `b8786749ca360403bcc8f96384083ec1e8c710516f09b4177708ca316dc96ecc` |
| `fg/f3_specs.py` | `d888e8179d0e74fbe25fc08ad7f6a6d25c87ac16cd98714e85277f75d35e2a9` |
| `fg/f3_gate.py` | `d0b093e542d49afb4772b737fe1d7455bc7cffba16ab93352016efe19c63f42c` |
| `fg/f3_augment.py` | `d333b61490c947cdef93e4851697b86af29ce7ebe740343403b1475a8746b2dc` |
| `fg/g3_replan.py` | `7707641048b1f55e4340c3951e7d90210cd133834dcd4a61aeb198399b6825a7` |

The FG4 freeze also records the G3-replan-v1 and matched delivery hash prefixes `d518ca92d277da3c` and `c17e0e87c5f568b6`. The file hashes above were checked in the FG5 checkout. [FG4 freeze](../fg4/00_FREEZE_AND_SCOPE.md)

## 13. Benchmark resources and launch instructions

The retained 60-task, three-seed A/B/C/F/G design has 900 live attempts. The pilot-updated FG3 handoff estimates **12–13 h GPU**, about **1 h in the concurrent B API lane**, plus roughly **0.6 h hidden scoring**. For the primary arms budget about **760 requests**, **USD 4.4 standard / 27 conservative** expected, with a planning reservation of about **1,140 requests / USD 80 conservative**. With the two recommended controls, add about six GPU hours and expect about **960 requests and USD 6.4 standard / 38 conservative** in total, with about **1,410 requests / USD 110 conservative** reserved. These estimates supersede the protocol's preliminary FG2-like F/G assumptions. [Protocol, §9](../fg3/04_BENCHMARK_PROTOCOL.md) · [Pilot-updated handoff, §4](../fg3/05_HANDOFF.md)

As an FG5 sensitivity calculation, 19.016 F3-A4 runner wall minutes over 18 validation cells scales to 3.17 h for 180 attempts. Sharing one spec per task, extrapolating all six spec-payable tasks and one review in 18 cells gives 60 specs and 10 reviews at approximately USD 0.964 standard for F alone, excluding shared plans. This small hard-only extrapolation is close to the earlier F wall estimate and below the pilot-updated F call and spend estimate. Keep the handoff reserve given uncertainty in trigger rates, authoring retries, cohort difficulty and runtime. [FG5 validation time and cost](04_VALIDATION_RESULTS.md) · [FG3 handoff estimates](../fg3/05_HANDOFF.md)

Decisions needed before benchmark launch.

1. Select the 60-task holdout manifest. **H-balanced** is recommended for 20/20/20 difficulty balance, with the preregistered sensitivity dropping its six test3 mediums. H-recent is available if freshness is the priority.
2. Approve separate `fg3-bench` ledger caps. The handoff proposes **1,150 requests / USD 85 conservative** for primary only, or **1,500 / USD 120** with recommended controls. Set the approved ceilings before creating the ledger or approval marker.
3. Decide on optional controls `G3-codeonly` and `F3-audit-pass` after all primary batches. The later `F3-blind-gate` diagnostic is limited to F-fired states.
4. Pause Windows Update for the run window. After any reboot, start Docker Desktop, verify Docker readiness and the pinned vendored Ollama path and model, then run strict preflight before resuming.

After approval and with both lanes idle, pin the benchmark runner to the approved freeze commit, prepare the selected manifest, initialize the approved ledger, author the 60 plan-v1 artifacts, build primary specs from the existing template, and bind tasks, plans, specs, binary, model and images with `fg.freeze_fg3`. Require `"ready": true` on strict preflight for each batch. Queue the seed-major GPU lane and concurrent B API lane under `queue_bench.ps1`. Score only after each complete batch and analyze using `fg.analyze_fg3` and `fg.bench_analysis`. The benchmark branch and ledger creation are outside P6. [Protocol launch sequence, §10](../fg3/04_BENCHMARK_PROTOCOL.md#10-launch-sequence-benchmark-day) · [Handoff decisions and launch, §§3–4](../fg3/05_HANDOFF.md)

## 14. Holdout firewall verification

The P6 script read only the `reserved_task_ids` array from `E:\CSC2108Local\fg3-study\plans\holdout-reservation.json`. It checked exact ID tokens in names and contents, including short and dataset-prefixed forms. Scope included repository FG5 docs and cohort sources, study FG5 artifacts and Stage A material, FG5 cohorts and run specs, FG5 and linked archived run records, linked plan and F3 bank artifacts, FG5 ops log records and the 64 FG5 ledger rows. It checked the task sets for overlap before following their archived references. No reserved task bundle or judge file was opened, and the benchmark study directory was never accessed. Prepublication output with this handoff included follows.

```text
reserved IDs 103 | distinct FG5 and Stage A task IDs 49 | cohort overlap 0
files scanned by group: FG5 operations 16, FG5 runs 887, cohorts and run specs 9, linked archive run records 1822, linked plans and banks 189, repo FG5 16, study FG5 255
files scanned 3194 | linked archive run directories 129 | FG5 ledger rows 64
path or content matches 0
```

P6 also ran full FG unittest discovery. The supplied `-s fg/tests` path is absent, and `-s fg` alone loses the package context of a relative import. The package-root invocation `python -X utf8 -m unittest discover -s fg -t .` passed with 319 collected and 16 skipped after two runs hit the existing frozen G timing assertion at 0.187 s against a 0.190 s threshold. The passing run used unchanged code and no timing override.
