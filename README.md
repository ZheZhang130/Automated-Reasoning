# CSC2108 frontier-guided local coding agents

**Research question.** When and how should a stronger (frontier) model provide reasoning to a small local coding
agent?

The original benchmark scored 900 A–E attempts on 60 AtCoder tasks, with 20 tasks per difficulty and three seeds
per task. The historical extension schedules the same task and seed grid for F and G. Condition H (a
verification-guided local/frontier hybrid) and the evidence-free control C+ were developed in H1/H2 and frozen. The
project closed with a **final independent validation** of B, C+, G and H on 20 never-opened tasks.

### Final independent validation (2026-12-15)

20 unseen tasks (4 easy / 8 medium / 8 hard) × 3 seeds = 60 attempts per arm. Results come from the frozen judge
after the decision seal. Full report: [results/final-validation/FINAL_REPORT.md](results/final-validation/FINAL_REPORT.md).

| Arm | Hidden pass | Frontier API $ per attempt (standard) | Wall p50 |
| --- | --- | --- | --- |
| B (frontier only) | 54/60 | $0.01070 | 10.9 s |
| B-Guard (read-only shadow of B, early stop at action 2) | 54/60 | $0.00786 | — |
| H (`H-P-Stress-EA`: bounded local → V1 → guarded frontier) | 53/60 (1 unresolved) | $0.00729 | 21.0 s |
| G (strict G3-replan) | 46/60 | $0.00463 with the plan amortized over 3 seeds; $0.01029 cold | 17.8 s |
| C+ (evidence-free replan) | 44/60 | $0.00327 with the plan amortized over 3 seeds; $0.00893 cold | 18.5 s |

**Findings**

* **H and B tied on all 59 resolved pairs.** Equivalence is not established.
* **H spent 31.9% less on frontier API calls than B.** About three quarters of that saving comes from the
  frontier early stop that B-Guard alone reproduces.
* **H vs C+:** H was more accurate (+15.0 pp, 9 wins / 0 losses).
* **H vs G** (+11.7 pp) and **G vs C+** (+3.3 pp) are inconclusive.
* **Cost depends on plan reuse.** Cold, H is cheaper per attempt than C+ and G; amortized, C+ and G are cheaper
  in frontier dollars, at about 4× the local GPU time.

| Evidence | Authoritative location |
| --- | --- |
| Original A–E benchmark | [Official export](https://github.com/ZheZhang130/Automated-Reasoning/tree/b4d944ce78efd53c1b712275c1c713441aac36e4/results/final-main), [report](results/final-main/report/report.md), [cohort](judge/manifests/final.json) |
| Frozen F/G implementation | [FG3 source](https://github.com/ZheZhang130/Automated-Reasoning/tree/736032265ab9017bf7e6f7951c7a163a0cc332cf/fg), [FG3 handoff](fg/docs/fg3/05_HANDOFF.md) |
| F/G historical extension | [Immutable results export](https://github.com/ZheZhang130/Automated-Reasoning/tree/aac8eb55d0e9296bb4b08effcd1a46723a547659/results/fg-historical), [A–G comparison report](results/fg-historical/report.md), [protocol](fg/docs/fg3/06_HISTORICAL_EXTENSION.md) |
| **Final independent validation (B, C+, G, H)** | [Results package](results/final-validation/README.md), [final report](results/final-validation/FINAL_REPORT.md), [paper handoff](results/final-validation/PAPER_HANDOFF.md), [reviews](results/final-validation/REVIEWS.md), [operations and deviations](results/final-validation/OPERATIONS_AND_DEVIATIONS.md) |
| Condition H & C+ final freeze (H2) | [H2 index](h/docs/h2/README.md), [preregistration](h/docs/h2/00_H2_PREREGISTRATION.md), [H2 results](h/docs/h2/02_H2_EXPERIMENTAL_RESULTS.md), [H/C+ freeze](h/docs/h2/04_FINAL_H_AND_C_PLUS_FREEZE.md), [validation protocol](h/docs/h2/08_MONDAY_VALIDATION_PROTOCOL_AND_BUDGET_FORECAST.md) *(development evidence, frozen at `01d8e58`)* |
| Condition H & C+ development (H1 interim pass) | [H1 handoff index (`feat/csc2108-h`)](https://github.com/ZheZhang130/Automated-Reasoning/tree/656ba4275267725f661a6beeb924e095fb016a39/h/docs/h1), [H1 results](https://github.com/ZheZhang130/Automated-Reasoning/blob/656ba4275267725f661a6beeb924e095fb016a39/h/docs/h1/05_DEVELOPMENT_RESULTS.md), [revised H2 addendum](https://github.com/ZheZhang130/Automated-Reasoning/blob/656ba4275267725f661a6beeb924e095fb016a39/h/docs/h1/08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md) *(interim development; not final H or validation)* |
| Condition H preliminary H2 head-start | [H2-prep handoff index (`feat/csc2108-h`)](https://github.com/ZheZhang130/Automated-Reasoning/tree/f65ba81105d28a21235c43cfdd2bbec30d89b4f5/h/docs/h2-prep), [research continuity & architecture](https://github.com/ZheZhang130/Automated-Reasoning/blob/f65ba81105d28a21235c43cfdd2bbec30d89b4f5/h/docs/h2-prep/01_RESEARCH_CONTINUITY_AND_ARCHITECTURE.md), [Monday M01–M09 infra](https://github.com/ZheZhang130/Automated-Reasoning/blob/f65ba81105d28a21235c43cfdd2bbec30d89b4f5/h/docs/h2-prep/03_MONDAY_INFRASTRUCTURE_AND_M01_M09.md), [revised H2 plan](https://github.com/ZheZhang130/Automated-Reasoning/blob/f65ba81105d28a21235c43cfdd2bbec30d89b4f5/h/docs/h2-prep/04_REVISED_H2_EXPERIMENTAL_PLAN.md) *(reserve & validation remain sealed)* |
| Branches and archived work | [Branch inventory](BRANCH_INVENTORY.md) |

## Benchmark conditions

| | Condition | Frontier role |
| --- | --- | --- |
| A | local only | none |
| B | frontier only | the frontier model is the coder, through the same agent interface |
| C | frontier plan | one upfront natural-language plan |
| D | frontier contract | one upfront behavioural contract (see `CONDITIONS.md` for the selected variant) |
| E | frontier diagnosis | one diagnosis at the first failed public test, delivered into the same session |
| F | F3-verify with A4 | original C plan, then at most one review after a verified discrepancy or qualifying stress failure at the first public pass |
| G | strict G3-replan | original C plan, then at most one review after the first qualifying public-test failure |
| C+ | evidence-free replan (`c-plus-v1`) | shared plan, then at most one replan on G's trigger, seeing only the statement, the plan and a generic failure notice |
| H | `H-P-Stress-EA` hybrid | bounded local attempt; clean public pass plus conditional zero-API V1 timing check, otherwise a clean frontier takeover with the action-2 early stop |

F/G reuse the original statements, test suites, plan-v1 artifacts, and seeds. A–E ran on Ollama 0.40.17 and F/G
use the pinned 0.40.19 environment. The seven-condition comparison is retrospective and subject to development
exposure and runtime drift. C+ and H were evaluated, with B and G, only on the separate final-validation cohort;
those results are not same-cohort comparisons with A–F.

## Research timeline

| Stage | Evidence |
| --- | --- |
| Local agent selection and A–E integration | [Frozen configuration](FINALIZATION_MANIFEST.json), [condition definitions](CONDITIONS.md), [validation](evaluation/VALIDATION.md) |
| D/E follow-up | [Enhanced D/E export](results/enhanced-de-v2/README.md) |
| FG1 and FG2 | [FG1 report](fg/docs/03_RESULTS.md), [FG2 report](fg/docs/fg2/03_RESULTS_FG2.md) |
| FG3 frozen F/G selection | [FG3 pilot report](fg/docs/fg3/03_RESULTS_FG3.md) |
| FG4 and FG5 final F investigations | [FG4 report](https://github.com/ZheZhang130/Automated-Reasoning/blob/aa2e7f0b9c7c3261aeaf456c0bf25ab206caf501/fg/docs/fg4/05_RESULTS_RECOMMENDATION.md), [FG5 decision](https://github.com/ZheZhang130/Automated-Reasoning/blob/d851b98eda8cd5660c8da8cf7403986786be5440/fg/docs/fg5/05_RESULTS_RECOMMENDATION.md) |
| F/G benchmark extension | 356/360 scored with 4 unresolved infrastructure cells. F 132/180, G 151/180. 99 frontier requests and USD 1.353238 token-derived standard expenditure. |
| Condition H development (H1, H2-prep, H2) | [H1](h/docs/h1), [H2-prep](h/docs/h2-prep), [H2 index](h/docs/h2/README.md): H-P-Stress-EA and C+ frozen at `01d8e58` |
| Final independent validation | [results/final-validation](results/final-validation/README.md): 240 cells, sealed and scored. 334 frontier requests, USD 1.383532 token-derived standard expenditure. |

**Shared components.**

* **Local agent:** mini-SWE-agent 2.4.6 with Qwen3.5 9B (Q4_K_M) on Ollama; see `CONDITIONS.md` for the selected
  shared-agent configuration.
* **Frontier:** `gpt-6.2-sol` via the OpenAI API. Isolated Codex replay is the free development substitute.
* **Judge:** the team judge `csc2108-judge:0.2.1` (LiveCodeBench exact comparison).

## Quick start

```bash
export CSC2108_STUDY_ROOT=/path/outside/checkout/study LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONIOENCODING=utf-8
python -m local_agent verify                       # frozen agent identity (38 hashes, packages, model digest)
python -m guided_agent prepare-fixture             # synthetic task; no LiveCodeBench data needed
python -m guided_agent batch PLAN.json             # attempts (see HANDOFF_TO_PETER.md for plan examples)
python -m guided_agent evaluate <study>/runs/<batch>
python -m guided_agent measure  <study>/runs/<batch>
# The final benchmark runs through `python -m evaluation` instead (tasks, judge, guidance, run, score, metrics).
python -m unittest guided_agent.test_guided guided_agent.test_pass2 guided_agent.test_pass3 guided_agent.test_pass4 local_agent.test_portable evaluation.test_evaluation
```

## Documents

| File | For |
| --- | --- |
| `HANDOFF_TO_PETER.md` | running the final evaluation: commands, boundaries, billing, resuming, fixtures |
| `ARCHITECTURE.md` | how the shared agent and the conditions fit together |
| `CONDITIONS.md` | one specification per condition: frontier calls, inputs, outputs, triggers, budgets |
| `MEASUREMENT_SCHEMA.md` | every field of `measurement.json`: type, unit, nullability, source |
| `FINALIZATION_MANIFEST.json` | commits, configuration IDs, prompt and source hashes, versions, test results |

## Layout

| Path | Role |
| --- | --- |
| `results/` | sanitized evidence exports: `final-main` (A–E), `fg-historical` (F/G), `final-validation` (B/C+/G/H), plus exploration exports |
| `h/` | Condition H and C+: runners, policies, local verifier, budget ledgers, the `h/monday/` validation campaign machinery and analyzer, and H1/H2 docs |
| `fg/` | frozen F/G (FG3) implementation and the FG1–FG3 research documents |
| `guided_agent/` | the integrated A/B/C/D/E runner, providers, measurement, tests and fixtures |
| `evaluation/` | the final evaluation: tasks, judge image, plan, guidance freeze, hidden scoring, metrics; full-run steps and why it owns task preparation and scoring in `evaluation/README.md` |
| `local_agent/` | host adapters (Windows frozen, portable macOS/Linux) and identity verification |
| `local_eval_v2/`, `local_baseline/`, `local_optimization/` | the **frozen** original agent and its selection (hash-verified; do not edit) |
| `judge/` | the team judge (public and hidden suites) |
| `planning_frontier/`, `contract_frontier/` | the teammates' plan and contract prompts and replay classes (used unchanged) |
| `orchestration/`, `timeline/`, `papers/` | teammates' material (unchanged) |
| `docs/` | host setup (`MACOS.md`, `GUIDED_AGENT_PORTABILITY.md`) and project structure |
| `evidence/local_eval_v2/benchmark_provenance.json` | the frozen system-prompt provenance read by `local_agent` tests (the rest of `evidence/` is on the development branch) |

## History

The full development history lives on `feat/csc2108-contract-diagnosis-pass2`: passes 1–4, every experiment,
diagnostic script, intermediate report and alternative configuration. This branch keeps only what the final system
needs; links inside the frozen historical folders (`local_*`) may point to reports that exist only there.
