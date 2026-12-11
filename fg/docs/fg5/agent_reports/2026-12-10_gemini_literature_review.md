# FG5 Literature Review & Mechanism Assessment: Specification-Conditioned Planning Before Implementation

**Date:** 2026-12-10  
**Scope:** Final development cycle (FG5) for Condition F (*specification-driven reasoning*) in CSC2108 (`Automated-Reasoning`, branch `feat/csc2108-fg5-f`)  
**Budget & Operational Envelope:** 129 paid frontier requests remaining on the `fg3` ledger (421/550 used through FG4); frontier author `gpt-6.2-sol`; frozen local implementer `qwen3.5:9b` Q4 (`frozen-v6`, 16k context, 4,096-token replies, whole-file rewrites, 20 actions / 3 public repair groups / 600 s); Condition G (`G3-replan`) frozen.

---

## Executive Summary

Across FG1ΓÇôFG4, our experiments mapped a sharp empirical boundary around executable specifications in an asymmetric strong-planner / weak-implementer setting ([03_RESULTS_FG3.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg3/03_RESULTS_FG3.md), [05_RESULTS_RECOMMENDATION.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/05_RESULTS_RECOMMENDATION.md), [06_SPEC_REASONING_FOR_F_AND_H.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/06_SPEC_REASONING_FOR_F_AND_H.md)). Statement-only `F3-spec-v1` bundles (input validator, tiny/stress generators, relational postconditions forbidding hand-computed literals, and an exhaustive brute-force `reference_small`) achieved 0 false alarms across 123 checks of hidden-passing programs and detected 15/17 dev public-pass/hidden-fail (PPHF) states, enabling `F3-A4` to repair 13/15 semantic dev states and 4/4 pilot stress states. Yet three structural limitations remain unresolved:

1. **Trigger-vs.-content paradox:** Post-pass `F3-blind-gate` (14/15) matched `F3-verify` (13/15), meaning spec evidence *content* added nothing measurable once the gate selected which public-passing candidate to review.
2. **Local 9B conversion ceiling:** Moving admitted witnesses inside `qwen3.5:9b`'s loop (`F4-tdd`) yielded only 2/18 PPHF conversions on dev (16/45 vs. `F3-A4` 29/45), and delaying escalation hurt `F4-tdd-esc` (24/45).
3. **Cold-cost and reach bottleneck:** `plan-v1` ($0.0094) + `F3-spec-v1` ($0.0142) already costs >2├ù direct frontier coding B ($0.0093), while reactive post-pass gating cannot touch never-public-pass failures. Meanwhile, low-effort single-call joint authoring (`F4-joint-v1`, [04_JOINT_ECONOMY.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/04_JOINT_ECONOMY.md)) matched offline spec detection (17/23, 0/46 FA) at ΓêÆ40% cost, but broke 2/12 hard plans (`abc398_g`, `arc191_d`) and produced an impractical NTT plan on `arc192_e` because low effort and a 300-word cap starved hard reasoning.

**FG5 asks a fundamentally upstream question:** Can independently generated, machine-checkable behavioural specifications improve the *correctness and implementability of frontier-generated algorithmic plans before implementation*ΓÇöbeyond informal frontier plan self-review (`C-refined`)?

**Core verdict from the 2023ΓÇô2026 literature (23 mechanisms audited below):**
* **Informal plan self-review (`C-refined`) is strongly expected to abstain or plateau/regress**, not reliably fix algorithmic flaws. Both intrinsic self-correction surveys (Huang et al., ICLR 2024; Kamoi et al., TACL 2024) and our own `G3-refresh` control (29/32 `KEEP` abstentions) predict that without an external falsification signal, a second pass either changes nothing or induces plan drift/bloat.
* **Purely textual spec conditioning (`F5-text`) has a real but narrow ceiling**: it acts as a structured constraint/edge-case checklist (analogous to ClarifyGPT / TDD conditioning) that can surface missing boundary rules for 9B, yet still relies on the frontier LLM's fallible mental simulation ("value re-verification blind spot") to test whether a mathematical reduction actually holds.
* **Machine-checked plan verification (`F5-exec`) is the only paradigm supported by ALGO, LLM-Modulo, CRITIC, CEGIS, and PGS to genuinely falsify wrong reductions before codingΓÇöbut faces a severe base-rate and B-collapse tension in our setting.** Because `plan-v1` at `effort=medium` is already mathematically sound on ~85ΓÇô95% of AtCoder tasks (15/15 FG3 dev reviews were `IMPLEMENTATION`, not `PLAN`; 11/12 plans audited in [04_JOINT_ECONOMY.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/04_JOINT_ECONOMY.md) had sound algorithms), `F5-exec` has modest headroom on *plan math bugs* under `effort=medium` alone, and risks collapsing into a disguised, overpriced Condition B if the frontier writes a full optimized solution as its "plan model."
* **The highest-leverage FG5 bets tonight** (strictly within 129 paid requests) are: (1) a **strictly tiny-scale, unoptimized reduction-model check (`F5-PlanCheck`)** gated selectively on high-risk plans and cross-checked against `reference_small` + `POST-k`, returning `KEEP` on pass (0 regressions); (2) a clean **paired `C-refined` vs. `F5-SpecAudit` (`F5-text` + verified tiny boundary anchors)** screen with hard word-length caps to prevent `C2-direct` overflows; (3) **matched-effort (`medium`) joint plan+spec authoring with pre-coding boundary-claim verification (`F5-JointMed+Check`)** to directly test whether fixing FG4's effort/length confound recovers hard-plan quality while cutting cold cost by ~20ΓÇô27%; and (4) **selective pre-coding verification unified with cached frozen `F3-A4`** so spec authoring is paid at most once per task.

---

## Part 1: Structured Literature Review (23 Mechanisms Across 6 Domains)

Each entry follows a fixed rubric: citation, research question, actual mechanism, timing (*WHEN*), causal channel (*HOW*), empirical results & limitations, alignment with our setting (`gpt-6.2-sol` + `qwen3.5:9b` Q4, stdin/stdout CP, 4,096-token replies, single-draw), exact prompts/procedures (marked *unverified* where verbatim prompt wording was not retrieved), and realistic adaptation tonight.

---

### Domain 1: Specification-Guided Synthesis, Executable Postconditions & Intent Formalization

#### 1. `nl2postcond` ΓÇö Formal Method Postconditions from Natural Language
* **Citation:** Endres, M., Fakhoury, S., Chakraborty, S., & Lahiri, S. K. (2024). *Can Large Language Models Transform Natural Language Intent into Formal Method Postconditions?* Proc. ACM Softw. Eng. (FSE 2024), Vol. 1, pp. 1889ΓÇô1912. `arXiv:2310.01831`.
* **Research question:** Can LLMs translate informal natural language descriptions (docstrings/comments) into executable method postconditions that are both sound (accept correct implementations) and discriminative (reject buggy implementations)?
* **Actual mechanism:** Prompts LLMs (GPT-3.5/4, StarCoder, etc.) with a method signature and natural language docstring (with or without body) to emit executable Python/Java assertion postconditions. Introduces two automated evaluation metrics: *test-set correctness* (fraction of valid `(input, output)` executions acceptedΓÇöoperational soundness) and *bug-completeness* (fraction of buggy mutants discriminated from the reference implementation).
* **WHEN introduced:** After a candidate/reference implementation exists (evaluation/testing phase), though authored from NL intent alone in the spec-only variant.
* **HOW it influences reasoning/implementation:** Filtering and bug detection (post-hoc oracle); does not directly condition upfront planning.
* **Evaluated benefits & limitations:** LLM-generated postconditions caught 64 real-world historical bugs in Defects4J and showed high discriminative power on mutated benchmarks (exact per-model percentage breakdown: *unverified*). Key limitation: raw LLM postconditions are frequently **unsound** (rejecting correct code) unless filtered against valid executions; complex algorithmic properties remain hard to express as simple assertions.
* **Setting match:** Moderate. Function-level Python/Java methods with existing test suites differ from stdin/stdout competitive programming, but the statement-only authoring + soundness/discriminativeness trade-off maps directly to `F3-spec-v1`.
* **Exact prompts / procedure:** Statement/docstring + signature ΓåÆ generate symbolic boolean assertion over inputs and return value ΓåÆ filter by test-set correctness on known-good I/O pairs (verbatim prompt template: *unverified*).
* **Realistic adaptation tonight:** Already operationalized in `F3-spec-v1` admission ([f3_specs.py](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/f3_specs.py#L73-L106)). For FG5, extend `nl2postcond`'s soundness check to evaluate a *lightweight executable model of `plan-v1`* rather than waiting for 9B's final submission.

#### 2. `Clover` ΓÇö Closed-Loop Verifiable Code Generation
* **Citation:** Sun, C., Sheng, Y., Padon, O., & Barrett, C. (2024). *Clover: Closed-Loop Verifiable Code Generation.* 1st International Symposium on AI Verification (SAIV 2024), LNCS, pp. 134ΓÇô155. `arXiv:2310.17807`.
* **Research question:** Can triangular consistency checks among code, formal specifications, and natural language docstrings reliably certify correctness without ground-truth test suites?
* **Actual mechanism:** Constructs a triangle of three representationsΓÇöformal Dafny specification (annotations), executable Dafny code, and NL docstringΓÇöand enforces 6 directed consistency checks combining deductive formal verification (Dafny verifies code satisfies spec), LLM equivalence checks (regenerated spec/docstring matches original via verifier/semantic equivalence), and soundness checks.
* **WHEN introduced:** Co-generated / checked in a closed loop around code synthesis (during and after generation).
* **HOW it influences reasoning/implementation:** Acceptance filtering and iterative repair loop; rejects inconsistent triples with zero false positives.
* **Evaluated benefits & limitations:** On hand-crafted textbook Dafny benchmark *CloverBench*, achieved up to 87% acceptance of correct instances (ΓëÑ75% baseline threshold) with 0% false positives on incorrect programs. Severe limitation: restricted to small textbook functions expressible in Dafny; full deductive proof fails on complex competition algorithms (e.g., tree DP, combinatorics, flow) and requires many LLM + verifier rounds.
* **Setting match:** Low for formal Dafny mechanics; **high conceptually** for FG5. Our FG5 analogue is a **lightweight executable triangle**: *(Problem Statement ΓåÆ `reference_small` + `POST-k`)* Γåö *(Natural-Language `plan-v1`)* Γåö *(Tiny Executable Plan-Model)*.
* **Exact prompts / procedure:** Iterative reconstruction + Dafny verification across the 3-node graph (exact prompt templates: *unverified*).
* **Realistic adaptation tonight:** Replace Dafny deductive proof with bounded differential execution (`plan_model` vs. admitted `reference_small` + `POST-k` on `gen_small`). Zero Dafny/SMT tooling needed; reuses our Docker sandbox.

#### 3. `ClarifyGPT` ΓÇö Consistency-Based Ambiguity Detection & Pre-Coding Clarification
* **Citation:** Mu, F., Shi, L., Wang, S., Yu, Z., Zhang, B., Wang, C., Liu, S., & Wang, Q. (2024). *ClarifyGPT: Empowering LLM-based Code Generation with Intention Clarification.* Proc. ACM Softw. Eng. (FSE 2024). `arXiv:2310.10996`.
* **Research question:** Can an LLM detect underspecified or ambiguous requirements before final coding by testing behavioral divergence across multiple candidate solutions?
* **Actual mechanism:** (1) Samples multiple candidate solutions from the requirement; (2) generates test inputs and executes candidates to check whether they disagree; (3) if outputs diverge (ambiguity detected), prompts the LLM to ask targeted clarifying questions about the diverging cases; (4) incorporates answers into a refined requirement and regenerates the final code.
* **WHEN introduced:** *Before* final implementation (pre-coding requirement refinement).
* **HOW it influences reasoning/implementation:** Conditioning (rewriting the prompt/specification to eliminate ambiguity before final synthesis).
* **Evaluated benefits & limitations:** Raised GPT-4 `pass@1` on MBPP-sanitized from 70.96% to 80.80%, with consistent improvements on HumanEval-ET and MBPP-ET across GPT-3.5 and GPT-4. Limitation: relies on an external user/oracle to answer clarifying questions; requires sampling multiple initial code candidates.
* **Setting match:** Medium-high conceptually. AtCoder problem statements are mathematically unambiguous, *but `plan-v1` is frequently ambiguous to a weak 9B implementer* (underspecified indexing, tie-breaking, degenerate inputs like $N=1$).
* **Exact prompts / procedure:** Sample candidates ΓåÆ execute on generated inputs ΓåÆ find diverging `(input, out_A, out_B)` ΓåÆ formulate clarifying question ΓåÆ rewrite spec (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** **High value without a human user:** `reference_small` acts as the deterministic oracle answering the ambiguity! If a literal tiny implementation of `plan-v1` diverges from `reference_small` on a `gen_small` input, that input exposes *either* a plan math bug *or* a plan ambiguity that can be explicitly resolved in the revised plan before 9B sees it.

#### 4. `TiCoder` ΓÇö Interactive Test-Driven Intent Formalization
* **Citation:** Fakhoury, S., Naik, A., Sakkas, G., Chakraborty, S., & Lahiri, S. K. (2024). *LLM-Based Test-Driven Interactive Code Generation: User Study and Empirical Evaluation.* IEEE Transactions on Software Engineering (TSE 2024). `arXiv:2404.10100` (precursor: `arXiv:2208.05950`).
* **Research question:** Can lightweight interactive validation of *discriminating* inputΓÇôoutput test cases formalize user intent and prune wrong candidate programs?
* **Actual mechanism:** Generates a pool of candidate implementations and test inputs; selects the *most discriminating* test input (one that splits candidate outputs) and asks a user to approve/supply the expected output; prunes inconsistent candidates and re-ranks survivors.
* **WHEN introduced:** Iteratively before/during candidate selection.
* **HOW it influences reasoning/implementation:** Selection/pruning via minimal discriminating I/O examples.
* **Evaluated benefits & limitations:** Observed an average absolute improvement of +45.97% in `pass@1` within 5 user interactions across LLMs in simulated Python evaluations; user study confirmed reduced cognitive load vs. reading full code. Limitation: requires a human oracle and multi-candidate generation; tested on function-level Python tasks rather than competition algorithms.
* **Setting match:** Partial. We have no human-in-the-loop and run single-draw 9B trajectories, but `reference_small` automates the oracle on tiny inputs.
* **Exact prompts / procedure:** Candidate pool + test generator ΓåÆ entropy/split-maximizing query selection ΓåÆ filter candidates (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Instead of pruning a 9B candidate pool (too slow on GPU), feed 2ΓÇô4 maximally diverse, machine-verified `(gen_small_input, reference_small_output)` pairs (e.g., minimum size, ties, degenerate cases) to the **frontier plan reviewer (`F5-text`)**ΓÇöor include at most 2ΓÇô3 ultra-short verified boundary anchors (Γëñ 40 words total) in the refined plan so 9B cannot misinterpret boundary conventions.

#### 5. `SpecGen` (with comparative note on `AutoSpec`) ΓÇö Mutation- and Verifier-Guided Spec Synthesis
* **Citation:** Ma, L., Liu, S., Li, Y., Xie, X., & Bu, L. (2025). *SpecGen: Automated Generation of Formal Program Specifications via Large Language Models.* 47th IEEE/ACM ICSE 2025, pp. 16ΓÇô28. `arXiv:2401.08807`. *(Comparative: Wen, C., et al., 2024, "AutoSpec: Enchanting Program Specification Synthesis by Large Language Models using Static Analysis and Program Verification," ASE 2024, `arXiv:2404.00762`.)*
* **Research question:** How can LLMs overcome verification failures when synthesizing formal JML (or Frama-C/ACSL in AutoSpec) specifications and loop invariants?
* **Actual mechanism:** Two-phase pipeline: (1) conversational prompt with verifier error messages (OpenJML) to iteratively refine candidate specs; (2) when conversation stalls, applies systematic **mutation operators** (weakening/strengthening clauses, dropping unprovable assertions) plus heuristic spec selection to assemble a maximal verifiable subset. *AutoSpec* decomposes C programs hierarchically via static call-graph/control-flow analysis and synthesizes bottom-up invariants verified by Frama-C WP.
* **WHEN introduced:** Post-implementation (given existing source code to verify).
* **HOW it influences reasoning/implementation:** Iterative verifier-driven refinement and clause-level mutation/filtering of specifications.
* **Evaluated benefits & limitations:** SpecGen produced verifiable JML specifications for 279/385 Java benchmark programs (72.5%); AutoSpec verified 79% of Frama-C benchmark programs. Limitation: both assume *correct target code already exists* and target formal verification annotations (JML/ACSL), requiring dozens of verifier calls per function.
* **Setting match:** Low directly (post-code formal specs), medium analogically: SpecGen's clause-level quarantine/weakening parallels F3's per-`POST-k` admission quarantine ([f3_specs.py](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/f3_specs.py#L16-L21)), while AutoSpec's bottom-up decomposition highlights why checking sub-claims separately beats monolithic verification.
* **Exact prompts / procedure:** Conversational OpenJML error feedback loop ΓåÆ AST mutation operators on failing clauses ΓåÆ union of verified clauses (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Do not adopt JML/Frama-C or multi-turn mutation loops. Borrow only the principle of **checking isolated mathematical sub-claims** (or quarantining individual failing assertions) when verifying plans.

#### 6. `TDD for Code Generation` ΓÇö Upfront Executable Tests During Synthesis
* **Citation:** Mathews, N. S., & Nagappan, M. (2024). *Test-Driven Development for Code Generation.* 39th IEEE/ACM ASE 2024, DOI `10.1145/3691620.3695527`. `arXiv:2402.13521`.
* **Research question:** Does supplying executable test cases *upfront* alongside the problem prompt improve LLM code generation beyond using tests only for post-hoc verification/remediation?
* **Actual mechanism:** Compares standard problem-only prompting against TDD prompting (problem statement + unit test cases given at generation time), plus an iterative test-failure remediation loop.
* **WHEN introduced:** Before/during implementation (turn 0) and iteratively on failure.
* **HOW it influences reasoning/implementation:** Conditioning (tests anchor semantics and edge cases during generation) + execution-feedback repair.
* **Evaluated benefits & limitations:** Adding tests to the prompt solved an additional +12.0% of MBPP problems (+51 tasks) and +8.5% of HumanEval problems (+15 tasks); adding a remediation loop contributed an extra +2.8% (MBPP) and +3.0% (HumanEval). Limitation: evaluated on short function-level Python benchmarks with ground-truth/curated unit tests and stronger coders (GPT-4 / Llama-3); does not test weak 9B coders on hard AtCoder algorithmic tasks.
* **Setting match:** Directly relevantΓÇöand **partially falsified at the 9B coding layer in our FG4 (`F4-tdd`)**, where runtime witnesses gave only +2/27 validation and 2/18 dev PPHF conversions. Crucially, however, FG4 did *not* test Mathews & Nagappan's **upfront conditioning effect on the frontier *planner*** (giving the frontier planner admitted tiny `(input, reference_small_output)` test cases *before* finalizing `plan-v1`).
* **Exact prompts / procedure:** Problem docstring + explicit `assert` test cases embedded in the generation prompt ΓåÆ execute ΓåÆ feed failing assertions back (verbatim prompt: *unverified*).
* **Realistic adaptation tonight:** Apply upfront TDD conditioning to the **frontier planner** (`F5-SpecAudit` / `F5-text`), NOT to 9B's bloated turn-0 prompt: let `gpt-6.2-sol` see the admitted tiny `(input, expected)` edge cases while authoring/reviewing the plan, while keeping 9B's received plan concise (Γëñ 450 words).

---

### Domain 2: Oracle-/Brute-Force-Guided Algorithmic Synthesis, PBT & Competitive-Programming Tests

#### 7. `ALGO` ΓÇö Synthesizing Algorithmic Programs with Generated Oracle Verifiers
* **Citation:** Zhang, K., Wang, D., Xia, J., Wang, W. Y., & Li, L. (2023). *ALGO: Synthesizing Algorithmic Programs with LLM-Generated Oracle Verifiers.* NeurIPS 2023. `arXiv:2305.14591`.
* **Research question:** Can an LLM generate a slow, exhaustive brute-force reference oracle from a competitive-programming problem statement and use it to verify and guide the synthesis of fast, complex algorithmic solutions?
* **Actual mechanism:** Two-component model-agnostic framework: (1) **Oracle generation**: prompts an LLM to write a simple exhaustive/combinatorial brute-force solver directly implementing the problem definition (no algorithmic tricks), validated on public examples; (2) **Verifier-guided synthesis**: generates small random/edge inputs, labels them with the brute-force oracle, and uses the resulting oracle test suite to verify, filter, and guide search over candidate fast algorithmic solutions.
* **WHEN introduced:** *Before* algorithmic search/selection (oracle authored upfront from the statement; executed against candidate algorithms).
* **HOW it influences reasoning/implementation:** External ground-truth labeling, candidate filtering, and search guidance on small inputs where brute force is tractable.
* **Evaluated benefits & limitations:** LLM-generated brute-force oracles were correct on ~88% of problems. On CodeContests, ALGO yielded an **8├ù higher one-submission pass rate** over base Codex, **2.6├ù** over CodeT, and **1.3├ù** over ChatGPT Code Interpreter on unseen problems. Limitations: (a) brute-force oracles fail on problems with multiple valid outputs (unless paired with a relational checkerΓÇöwhich F3 adds!); (b) tiny inputs cannot detect asymptotic time/memory limit violations (TLE/MLE); (c) original ALGO filters *many* sampled full programs rather than single-draw plans.
* **Setting match:** **Extremely high.** `F3-spec-v1`'s `reference_small` is literally an ALGO oracle hardened with AST sandboxing, admission against public examples, and relational `POST-k` checks (achieving 22/23 dev + 12/12 joint admission and 0/123 false alarms).
* **Exact prompts / procedure:** Statement ΓåÆ prompt for exhaustive combinatorial search ("enumerate all possible combinations of variables") ΓåÆ verify oracle on public I/O ΓåÆ generate small test inputs ΓåÆ label via oracle ΓåÆ verify candidate solutions (verbatim prompt: *unverified*).
* **Realistic adaptation tonight:** **Direct cornerstone of `F5-exec` (`F5-PlanCheck`).** Instead of waiting until 9B produces a full `solution.py` (which F3 already does), run the ALGO oracle **against a lightweight tiny-scale Python model of `plan-v1`'s core mathematical claim** *before* 9B runsΓÇöturning ALGO from post-coding solution filtering into pre-coding *plan falsification*.

#### 8. `PGS` ΓÇö Property-Generated Solver (Property-Oriented & Structurally Minimal Feedback)
* **Citation:** He, L., Chen, Z., Zhang, Z., Gao, X., & Sheng, L. (2025/2026). *PGS: Effective LLM Code Refinement via Property-Oriented and Structurally Minimal Feedback.* ICML (preprint June 2025, revised May 2026). `arXiv:2506.18315`.
* **Research question:** Why do standard LLM TDD/debugging loops stall on auto-generated unit tests, and does switching to property-based testing with *structurally minimal* counterexamples improve code refinement?
* **Actual mechanism:** Decouples a *Generator* (writes/refines code) from a *Property Tester/Solver* that checks high-level semantic invariants (properties) and shrinks failing inputs to the **structurally minimal counterexample**, presenting property-oriented + minimal-witness feedback rather than raw noisy I/O logs.
* **WHEN introduced:** Iteratively after candidate generation (during refinement).
* **HOW it influences reasoning/implementation:** High-signal diagnostic feedback minimizing cognitive load during repair.
* **Evaluated benefits & limitations:** Achieved **1.4├ùΓÇô1.6├ù higher bug-fix rate** than prior debugging baselines, up to **+13.4% `pass@1`** over standard TDD baselines, fixed >64% of initially failed problems, and converged in fewer iterations. Limitation: evaluated with strong generator LLMs capable of reasoning from a minimal counterexample (specific model/benchmark table values beyond headline gains: *unverified*).
* **Setting match:** Crucial diagnostic contrast with our FG4 results! Our `F4-tdd` gave `qwen3.5:9b` compact tiny witnesses (median ~12 chars) and `POST-k` messages, yet 9B converted only 2/18 dev PPHF statesΓÇöconfirming that **PGS-style minimal property feedback works when the *reviser* is a strong frontier model, not a 9B local coder**.
* **Exact prompts / procedure:** Generator writes code ΓåÆ Tester derives semantic properties + input generators + shrinking ΓåÆ returns minimal failing counterexample + violated property ΓåÆ Generator refines (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Feed PGS-style **structurally minimal counterexamples** (smallest failing `gen_small` input + violated `POST-k` + `reference_small` output) to the **frontier `gpt-6.2-sol` plan reviser** in `F5-exec`, where a strong model *can* convert minimal witnesses into accurate plan repairs.

#### 9. `LLM Property-Based Testing` ΓÇö Soundness & Coverage of LLM-Synthesized PBTs
* **Citation:** Vikram, V., Lemieux, C., Sunshine, J., & Padhye, R. (2023/2024). *Can Large Language Models Write Good Property-Based Tests?* `arXiv:2307.04346`.
* **Research question:** Can frontier LLMs (GPT-4, Claude-3-Opus, Gemini-1.5-Pro) automatically synthesize valid, sound, high-coverage property-based tests (Hypothesis) from API documentation?
* **Actual mechanism:** Prompts LLMs with library API documentation to generate Hypothesis strategies (input generators) and property assertions; evaluates input validity, property soundness (verified against reference implementation, 100% precision / 97% recall vs. human judgment), and mutant-based *property coverage*.
* **WHEN introduced:** Standalone test authoring from documentation (evaluated against reference and mutated code).
* **HOW it influences reasoning/implementation:** Automated oracle construction; exposes limits of property-only specs.
* **Evaluated benefits & limitations:** Even the best model (GPT-4) achieved only **21% property coverage** for automatically generating valid, sound PBTs across extractable documentation properties. Unsound properties and invalid input generators were pervasive failure modes.
* **Setting match:** High as a cautionary constraint. Confirms why `F3-spec-v1` requires explicit `validate_input` admission and pairs relational `POST-k` properties with `reference_small` rather than trusting properties alone (FG2 property-only bundles had 6/64 false alarms; adding `reference_small` and banning literals dropped FA to 0/123).
* **Exact prompts / procedure:** Documentation + Hypothesis template ΓåÆ generate input strategy + property test ΓåÆ execute against reference + mutants (verbatim prompt: *unverified*).
* **Realistic adaptation tonight:** Reinforces our strict rule for FG5: **never** condition a frontier plan revision on an unadmitted property or unvalidated input generator. Every constraint/example passed into `F5-text` or `F5-exec` must first pass `compile_f3_bank` admission.

#### 10. `CodeT` (with comparative note on `LEVER`) ΓÇö Dual Execution Agreement & Learned Verifiers
* **Citation:** Chen, B., Zhang, F., Nguyen, A., Zan, D., Lin, Z., Lou, J.-G., & Chen, W. (2023). *CodeT: Code Generation with Generated Tests.* ICLR 2023. `arXiv:2207.10397`. *(Comparative: Ni, A., Iyer, S., Radev, D., Stoyanov, V., Yih, W.-T., Wang, S., & Lin, X. V., 2023, "LEVER: Learning to Verify Language-to-Code Generation with Execution," ICML 2023, `arXiv:2302.08468`.)*
* **Research question:** Can cross-executing $N$ LLM-generated code solutions against $M$ LLM-generated test cases (dual agreement), or training a learned execution verifier (LEVER), reliably select correct solutions without ground-truth tests?
* **Actual mechanism:** CodeT samples $N$ programs and $M$ test cases independently, builds the execution matrix, groups programs producing identical outputs on tests into consensus sets, and scores each consensus set by $|S| \times |T_S|$ (number of agreeing solutions ├ù number of passing tests). LEVER trains a dedicated verifier LLM on `(NL, code, execution result)` to rerank sampled programs.
* **WHEN introduced:** Post-generation (candidate selection / reranking).
* **HOW it influences reasoning/implementation:** Pure selection over a large sample pool; no planning or iterative repair.
* **Evaluated benefits & limitations:** CodeT raised `code-davinci-002` HumanEval `pass@1` by +18.8% (to 65.8%) and improved APPS/CodeContests selection. LEVER lifted Codex MBPP test accuracy from 62.0% to 68.9% (dev 61.1% ΓåÆ 75.4%). Limitations: both require large candidate pools ($N \gg 1$); CodeT's consensus fails when the LLM has a *correlated misconception* (all wrong solutions agree with wrong tests); LEVER requires supervised task-specific verifier training.
* **Setting match:** Low for multi-sample code reranking ($k=1$ 9B trajectory, no verifier fine-tuning). **High for the dual-agreement independence principle**: in F3, dual agreement was weakened because properties and `reference_small` came from the *same* LLM response (0/89 properties quarantined).
* **Exact prompts / procedure:** Sample $N$ codes + $M$ tests ΓåÆ execute matrix ΓåÆ rank consensus clusters by $|S| \cdot |T_S|$ (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Apply **true cross-call dual agreement** at the *plan* layer: `plan-v1` (Call 1, medium) and `F3-spec-v1` (Call 2, independent statement-only) are genuinely separate calls; checking a tiny `plan_model` (derived from `plan-v1`) against `reference_small` (derived from statement alone) achieves real dual-artifact independence without $N$-sample GPU blowup.

#### 11. `AlphaCodium` ΓÇö Staged Flow Engineering with Double-Validated AI Tests
* **Citation:** Ridnik, T., Kredo, D., & Friedman, I. (2024). *Code Generation with AlphaCodium: From Prompt Engineering to Flow Engineering.* `arXiv:2401.08500`.
* **Research question:** Does replacing monolithic prompting with a staged, test-oriented iterative flow (reflection ΓåÆ public test reasoning ΓåÆ modular coding ΓåÆ double-validated AI test iteration) substantially improve competitive-programming accuracy?
* **Actual mechanism:** Multi-stage pipeline: (1) Problem reflection (structured YAML summary of goals, I/O, edge cases); (2) Reason about public tests; (3) Generate candidate algorithmic approaches and rank/select one; (4) Generate code and iterate on public tests; (5) Generate additional AI edge/stress tests, **double-validate** them (asking the LLM to verify the test's own expected output before trusting it), and iterate with **test anchoring** (retaining previously passed tests to prevent regressions).
* **WHEN introduced:** Staged across pre-planning (reflection/public test reasoning), post-draft (public tests), and post-pass (AI-generated tests).
* **HOW it influences reasoning/implementation:** Structured pre-coding conditioning + multi-round execution-grounded repair + regression anchoring.
* **Evaluated benefits & limitations:** Lifted GPT-4 `pass@5` on CodeContests from **19% to 44%** (2.3├ù gain). Limitations: requires ~15ΓÇô25 frontier LLM calls per problem (prohibitive for our budget); double-validating AI tests via LLM text inspection still allows hand-computed literal mistakes (which F3's `reference_small` eliminates); relies on a frontier coder throughout.
* **Setting match:** Partial. Its pre-coding *problem reflection + public-test trace* step maps well to `F5-text` / `C-refined`, while its multi-round frontier code-editing loop is far outside our 1ΓÇô2 call budget and 9B coder regime.
* **Exact prompts / procedure:** Structured YAML outputs for problem reflection, public-test walkthrough, candidate solutions, and AI test generation/re-verification (exact YAML templates available in the AlphaCodium repo/paper; exact verbatim text *unverified* here).
* **Realistic adaptation tonight:** Borrow **Stage 1ΓÇô2 (structured public-test & edge-case walkthrough before finalizing the plan)** in `F5-SpecAudit`, replacing AlphaCodium's fallible LLM "double-validation" of AI tests with our already-admitted, deterministically computed `reference_small` outputs.

#### 12. `CodeContests+` (with comparative notes on `HARDTESTGEN` & `AutoCode`) ΓÇö GeneratorΓÇôValidatorΓÇôChecker Test Synthesis for Competitive Programming
* **Citation:** Wang, Z., Liu, S., Sun, Y., Ding, M., & Li, H. (2025). *CodeContests+: High-Quality Test Case Generation for Competitive Programming.* Findings of EMNLP 2025. `arXiv:2506.05817`. *(Comparative: He, Z., Choi, Y. M., Zhang, K., et al., 2025, "HARDTESTGEN / HardTests: A High-Quality RL Verifier Generation Pipeline for LLM Algorithmic Coding," `arXiv:2505.24098`; and "AutoCode: LLMs as Problem Setters for Competitive Programming," 2025, `arXiv:2510.12803`.)*
* **Research question:** How can LLM agent pipelines automatically synthesize high-precision, high-recall competitive-programming test suites (generators, input validators, custom output checkers, corner/stress cases) that eliminate false positives and false negatives?
* **Actual mechanism:** **CodeContests+** deploys a *GeneratorΓÇôValidator Agent System* that synthesizes (a) constraint-enforcing input validators, (b) dedicated random and adversarial corner-case generators (e.g., max constraints, degenerate graphs, edge values), and (c) special output checkers for multi-answer problems. **HardTests (`HARDTESTGEN`)** builds synthetic test suites and custom judges for RL reward verification. **AutoCode** adds a **closed-loop dual-verification system** cross-checking *both* optimal reference solutions and brute-force solutions across generated inputs to eliminate malformed tests/statements.
* **WHEN introduced:** Offline dataset / verifier construction (before training or evaluation).
* **HOW it influences reasoning/implementation:** High-fidelity external verifier construction (eliminating weak-test false positives and bad-test false negatives).
* **Evaluated benefits & limitations:** CodeContests+ substantially increased True Positive Rate and clean validation accuracy across millions of real contestant submissions (exact TPR percentages: *unverified*). AutoCode reported **~99% consistency with official contest judgments** vs. <81% for HardTests, with ~94% automated problem correctness. Limitation: CodeContests+ and HardTests rely on having reference solutions (or multi-round frontier generation) to label large test inputs, whereas F3/F5 operate *statement-only* at test time without ground-truth optimal code.
* **Setting match:** Very high for test-suite architecture. Notice the striking convergence: **AutoCode's ~99% verdict consistency comes precisely from cross-verifying an optimal solution against a brute-force solution through a validator and checker**ΓÇöwhich is the exact mathematical blueprint of `F5-PlanCheck` (optimal-plan model Γåö `reference_small` Γåö `validate_input` + `check_postconditions`)!
* **Exact prompts / procedure:** Multi-agent Generator + Validator + Checker synthesis with corner-case taxonomy and brute-force/optimal cross-check (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Use AutoCode's dual-verification lesson directly in `F5-exec`: cross-check the plan's tiny executable model against `reference_small` on `gen_small`, AND check algorithmic complexity against `gen_stress` (when feasible) before handing the plan to 9B.

---

### Domain 3: Verifier-in-the-Loop Planning, CEGIS & Formal Verification Loops

#### 13. `LLM-Modulo Frameworks` (with note on `LLM+P` / `VAL`) ΓÇö External Critics for LLM Planning
* **Citation:** Kambhampati, S., Valmeekam, K., Guan, L., Verma, M., Stechly, K., Bhambri, S., Saldyt, L., & Murthy, A. (2024). *LLMs Can't Plan, But Can Help Planning in LLM-Modulo Frameworks.* Position Paper, ICML 2024. `arXiv:2402.01817`. *(Related: Liu, B., et al., 2023, "LLM+P: Empowering Large Language Models with Optimal Planning Proficiency," `arXiv:2304.11477`, using PDDL + Fast Downward / VAL plan validator.)*
* **Research question:** Can autoregressive LLMs reliably plan or self-verify autonomously, and if not, what neuro-symbolic architecture makes LLMs effective in planning?
* **Actual mechanism:** Argues that LLMs operate as approximate System 1 idea generators ("universal approximate knowledge sources") that fail at autonomous planning and self-verification. Proposes the **LLM-Modulo Framework**: the LLM proposes candidate plans (or domain models/specifications), while **external sound model-based verifiers/critics** (e.g., VAL for PDDL, simulators, symbolic checkers, human critics) check correctness, executability, and constraint satisfaction, returning structured violation feedback to drive iterative LLM refinement.
* **WHEN introduced:** *During planning*, before execution/deployment of the plan.
* **HOW it influences reasoning/implementation:** Bi-directional external critique loop (falsification + targeted plan revision), plus LLM-assisted bootstrapping of the verifier model itself.
* **Evaluated benefits & limitations:** Synthesizes IPC planning benchmark evidence (e.g., Blocksworld, Logistics) showing autonomous LLM planning and LLM self-critique fail sharply, whereas coupling LLMs with external sound critics (VAL/simulators) raises valid plan rates dramatically while preserving LLMs' natural-language flexibility (exact per-domain IPC percentages in the cited companion papers: *unverified* here). Limitation: requires an external verifier; when the LLM *also* bootstraps the domain model, correlated errors between planner and model must be guarded against (via independent checking/admission).
* **Setting match:** **Exact theoretical foundation for FG5.** In our project, `plan-v1` is the LLM's approximate plan; `C-refined` is the *self-critique* anti-pattern Kambhampati et al. warn against; and `F5-exec` (`plan_model` checked by admitted `reference_small` + `POST-k` in Docker) is a literal **LLM-Modulo critic for algorithmic plans**!
* **Exact prompts / procedure:** Generate candidate plan ΓåÆ run bank of sound external critics (syntax, preconditions, invariants, simulator) ΓåÆ if any critic rejects, return exact violation trace to LLM ΓåÆ revise plan until all critics accept or budget expires (architectural loop from `arXiv:2402.01817`).
* **Realistic adaptation tonight:** Instantiate a **1-iteration LLM-Modulo loop** on `plan-v1` (bounded to Γëñ 1 revision call): the external critic is our admitted `F3-spec-v1` bank executing a tiny `plan_model` of `plan-v1`.

#### 14. `Neuro-Symbolic CEGIS Planning` ΓÇö Counterexample-Guided Inductive Synthesis with LLMs + SMT
* **Citation:** Jha, S. K., Jha, S., Lincoln, P., Bastian, N. D., Velasquez, A., Ewetz, R., & Neema, S. (2023). *Neuro Symbolic Reasoning for Planning: Counterexample Guided Inductive Synthesis using Large Language Models and Satisfiability Solving.* MILCOM 2023 / `arXiv:2309.16436`.
* **Research question:** Can pairing an LLM (as inductive learner) with an SMT solver like Z3 (as deductive verifier) in a CEGIS loop eliminate LLM planning hallucinations?
* **Actual mechanism:** Translates problem constraints into SMT formulas; prompts the LLM (GPT-4) to propose a candidate plan; checks the plan's constraints using Z3; if UNSAT/violated, extracts a formal **counterexample** from the solver and appends it to the LLM's prompt to guide the next synthesis round until a verified plan is found.
* **WHEN introduced:** During planning (iteratively until plan is formally verified).
* **HOW it influences reasoning/implementation:** Counterexample-guided inductive refinement (CEGIS feedback loop).
* **Evaluated benefits & limitations:** Demonstrated elimination of constraint violations on structured planning tasks (e.g., block-swapping/symbolic planning) where standalone GPT-4 hallucinated invalid moves (exact benchmark accuracy numbers: *unverified*). Limitation: encoding arbitrary natural-language problems into SMT formulas is brittle and restricted to theories Z3 handles cleanly (linear/bitvector arithmetic, bounded transition systems); fails on complex competitive-programming algorithms (combinatorial games, DP over trees, string algorithms).
* **Setting match:** Medium conceptually, low for SMT encoding. Competitive programming problems rarely admit clean SMT encodings of the entire specification, *except* for isolated arithmetic/index inequalities (e.g., `abc383_d`'s $p^2 q^2 \le N$ bound). However, **bounded execution against `reference_small` is an exact finite-domain analogue of CEGIS**: `reference_small` produces concrete minimal counterexamples on tiny $N \le 6$ instances where `plan_model` fails.
* **Exact prompts / procedure:** Candidate plan ΓåÆ formal verifier check ΓåÆ counterexample extraction ΓåÆ append "Your plan failed on counterexample X because Y; revise" ΓåÆ repeat (verbatim prompt: *unverified*).
* **Realistic adaptation tonight:** Use **Bounded Executable CEGIS** (1 round: `plan_model` vs. `reference_small` + `POST-k` ΓåÆ counterexample ΓåÆ plan revision) rather than Z3/SMT-LIB translation.

#### 15. `Lemur` (with comparative notes on `AutoVerus` & `AlphaVerus`) ΓÇö LLM-Assisted Formal Program Verification Loops
* **Citation:** Wu, H., Barrett, C., & Narodytska, N. (2024). *Lemur: Integrating Large Language Models in Automated Program Verification.* ICLR 2024. `arXiv:2310.04870`. *(Comparative: Yang, C., et al., 2025, "AutoVerus: Automated Proof Generation for Rust Code," OOPSLA 2025, `arXiv:2409.13082`; Aggarwal, P., Parno, B., & Welleck, S., 2025, "AlphaVerus: Bootstrapping Formally Verified Code Generation through Self-Improving Translation and Treefinement," ICML 2025, `arXiv:2412.06176`.)*
* **Research question:** How can LLMs be soundly integrated with automated formal verifiers (SMT/ESBMC/CBMC in Lemur; Verus in AutoVerus/AlphaVerus) to propose sub-goals, invariants, and proofs without compromising soundness?
* **Actual mechanism:** **Lemur** defines a sound proof calculus of derivation rules where the LLM proposes candidate sub-goals/invariants (e.g., loop invariants) and an automated reasoner checks both sufficiency and validity, backtracking or repairing unsound assumptions. **AutoVerus** orchestrates specialized LLM agents mimicking human proof engineers (preliminary proof ΓåÆ generic-tip refinement ΓåÆ verifier-error-driven debugging) on Rust/Verus. **AlphaVerus** uses cross-language translation + **Treefinement** (tree search over refinement steps guided by verifier errors) with anti-reward-hacking filters.
* **WHEN introduced:** During/after formal code-proof construction.
* **HOW it influences reasoning/implementation:** Sub-goal/invariant decomposition + soundness-preserving verifier feedback + tree search.
* **Evaluated benefits & limitations:** Lemur improved verification solve rates over standalone symbolic verifiers on synthetic and competition verification suites (exact counts: *unverified*); AutoVerus proved >90% of 150 non-trivial Rust tasks in Verus-Bench; AlphaVerus bootstrapped LLaMA-3.1-70B to generate verified Verus code without fine-tuning. Limitations: all three require *formal proof languages/verifiers* (Verus/SMT), consume many LLM + verifier iterations per task (often 10ΓÇô50+ calls), and verify *memory/functional properties of short annotated code* rather than fast competitive-programming algorithms.
* **Setting match:** Low for formal proof machinery; **medium for two transferable principles**: (1) **Lemur's sub-goal decomposition**ΓÇöchecking a *key mathematical lemma/invariant* of an algorithm (e.g., a DP state transition or game parity rule) is far easier than proving the whole implementation; (2) **AlphaVerus's anti-reward-hacking filter**ΓÇöpreventing a model from weakening/bypassing the spec to make verification trivially pass (which maps to keeping `F3-spec-v1` immutable during plan revision!).
* **Exact prompts / procedure:** Lemur calculus rules (`Propose`, `Verify`, `Repair`, `Backtrack`); AutoVerus 3-stage agent loop; AlphaVerus Treefinement (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Do **not** run Verus/Lean/Dafny or tree search. Adopt only two hard design invariants: (a) keep the admitted spec bank **frozen/immutable** during plan review (anti-reward-hacking), and (b) ask `F5-PlanCheck` to test the plan's **core mathematical lemma/reduction** directly rather than verifying full optimized code.

---

### Domain 4: Planning for Code, Weak-Strong Collaboration & Test-Time Compute

#### 16. `PlanSearch` ΓÇö Searching Over Natural Language Observations & Plans
* **Citation:** Wang, E., Cassano, F., Wu, C., Bai, Y., Song, W., Nath, V., Han, Z., Hendryx, S., Yue, S., & Zhang, H. (2025). *Planning In Natural Language Improves LLM Search For Code Generation.* ICLR 2025. `arXiv:2409.03733`.
* **Research question:** Why does repeated code sampling saturate quickly on competitive programming, and does moving search to the space of *natural language observations and solution plans* unlock stronger inference-time scaling?
* **Actual mechanism:** Instead of sampling $N$ raw programs, PlanSearch (1) prompts the LLM for diverse *first-order observations* about the problem; (2) combines subsets of observations to derive *second-order observations*; (3) synthesizes distinct *natural language algorithmic plans* from each observation subset; and (4) translates plans into code (and evaluates via public tests / selection). Note that our own `plan-v1` (`## Observations` + `## Solution sketch`) is directly descended from PlanSearch's observation-to-plan structure!
* **WHEN introduced:** Before implementation (pre-coding idea-space exploration).
* **HOW it influences reasoning/implementation:** Diversity-expanding conditioning (exploring distinct algorithmic hypotheses in NL before committing to code).
* **Evaluated benefits & limitations:** With Claude 3.5 Sonnet on **LiveCodeBench**, PlanSearch achieved **77.0% `pass@200`** vs. 60.6% for repeated sampling and 41.4% single-generation baseline. Limitation: requires huge test-time budgets (dozens to 200 samples) and assumes a verifier/test suite to pick among the resulting implementations; single-draw `pass@1` gains from one plan alone are much smaller than search gains.
* **Setting match:** High on benchmark (LiveCodeBench!) and plan representation (`Observations` ΓåÆ `Solution sketch`), low on sample budget ($k=1$ single draw, not `pass@200`).
* **Exact prompts / procedure:** Generate $k$ observations ΓåÆ form combinations ΓåÆ derive new observations ΓåÆ generate NL solution plan ΓåÆ translate to Python (detailed in `arXiv:2409.03733`; verbatim prompt strings: *unverified*).
* **Realistic adaptation tonight:** Do **not** run multi-plan search over 9B (too expensive in API + GPU). Instead, observe what PlanSearch proves about **observation-level failures**: when `plan-v1`'s `## Observations` contains a *false* mathematical claim (like `abc398_g` Obs 3 in [04_JOINT_ECONOMY.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/04_JOINT_ECONOMY.md#L93)), every downstream step and 9B edit is doomed. Checking `## Observations` / `## Solution sketch` against `reference_small` *before* coding directly prunes bad branches in PlanSearch's idea space at $k=1$.

#### 17. `Self-Planning` ΓÇö Two-Phase Plan-Then-Implement Code Generation
* **Citation:** Jiang, X., Dong, Y., Wang, L., Fang, Z., Shang, Q., Li, G., Jin, Z., & Jiao, W. (2024). *Self-Planning Code Generation with Large Language Models.* ACM Transactions on Software Engineering and Methodology (TOSEM), 2024. `arXiv:2303.06689`. *(Related: Islam, M. A., Ali, M. E., & Parvez, M. R., 2024, "MapCoder: Multi-Agent Code Generation for Competitive Problem Solving," ACL 2024, `arXiv:2405.11403`, reaching 28.5% `pass@1` on CodeContests and 22.0% on APPS via retrieval+planning+coding+debugging agents; Bairi, R., et al., 2024, "CodePlan: Repository-level Coding using LLMs and Planning," FSE 2024, `arXiv:2309.12499`.)*
* **Research question:** Does explicitly separating intent decomposition (generating a concise step-by-step plan) from code synthesis outperform direct generation and unstructured Chain-of-Thought?
* **Actual mechanism:** Two-phase prompting: Phase 1 extracts a concise, structured numbered step plan from the problem intent (few-shot prompted); Phase 2 generates the implementation strictly following the plan step by step. *MapCoder* extends this to competitive programming with 4 agents (Recall similar examples ΓåÆ Generate & rank multiple plans by confidence ΓåÆ Code ΓåÆ Debug on public tests, backtracking to alternate plans if debugging fails).
* **WHEN introduced:** Before implementation (turn 0).
* **HOW it influences reasoning/implementation:** Structural conditioning and cognitive offloading.
* **Evaluated benefits & limitations:** Self-Planning consistently outperformed direct prompting and CoT across HumanEval, MBPP, and multilingual benchmarks (exact delta percentages: *unverified*). MapCoder reached 28.5% on CodeContests and 22.0% on APPS (`pass@1`), but uses many LLM calls per problem (multiple plans + multi-round debugging). Limitation: neither verifies the plan against an executable specification before implementationΓÇöMapCoder relies on the LLM's own *self-rated confidence score* to rank plans, which suffers from miscalibration.
* **Setting match:** High (this is literally our Condition C baseline: `plan-v1` ΓåÆ 9B implementation, which already jumped pilot accuracy from A 17/39 to C 26/39!).
* **Exact prompts / procedure:** Few-shot NL intent ΓåÆ numbered steps ΓåÆ code conditioned on intent + steps (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Directly highlights FG5's opportunity: Condition C already harvests the Self-Planning gain; FG5 replaces MapCoder's *unverified self-confidence plan ranking* with *spec-grounded plan auditing/verification*.

#### 18. `Parsel` ΓÇö Compositional Helper Decomposition with Per-Function Tests
* **Citation:** Zelikman, E., Huang, Q., Poesia, G., Goodman, N. D., & Haber, N. (2023). *Parsel: Algorithmic Reasoning with Language Models by Composing Decompositions.* NeurIPS 2023. `arXiv:2212.10561`.
* **Research question:** Can decomposing complex algorithmic problems into a hierarchy of natural-language helper specifications paired with per-function unit tests enable reliable compositional synthesis?
* **Actual mechanism:** Uses an LLM to generate a *Parsel program*: a dependency graph of function names, NL descriptions, and per-function input/output assertions. The Parsel compiler decomposes the graph into strongly connected components, samples multiple implementations per helper function, tests each helper independently, and searches for a mutually passing combination.
* **WHEN introduced:** During planning/decomposition (before helper implementation) and during combinatorial search.
* **HOW it influences reasoning/implementation:** Structural decomposition + modular unit-test filtering + combinatorial search.
* **Evaluated benefits & limitations:** Substantially boosted pass rates on competition-level APPS problems (exact APPS percentages: *unverified*) and HumanEval. Severe limitations for our setup: (1) relies on sampling many implementations per helper function; (2) per-function unit tests authored by the LLM are **unverified** (prone to hand-computed literal errors, just like FG2's bad `POST-k`s); (3) forcing rigid helper boundaries onto a weak 9B model rewriting a monolithic stdin/stdout file inflates token counts toward the 4,096-token limit and causes signature drift.
* **Setting match:** Low (already ranked #5 / deferred in our FG4 memo [2026-12-09_gemini_f_designs.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/agent_reports/2026-12-09_gemini_f_designs.md#L67-L73)).
* **Exact prompts / procedure:** Statement ΓåÆ Parsel specification graph (function header, NL spec, `in -> out` tests) ΓåÆ SCC traversal ΓåÆ multi-sample codegen + constraint search (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** **Do NOT adapt helper-function decomposition for 9B.** Only one negative lesson transfers: any intermediate sub-claim or boundary test handed to a planner or coder *must* be machine-verified (by `reference_small`), never hand-computed in Parsel style.

#### 19. `S*` ΓÇö Hybrid Test-Time Scaling with Adaptive Distinguishing Inputs
* **Citation:** Li, D., Cao, S., Cao, C., Li, X., Tan, S., Keutzer, K., Xing, J., Gonzalez, J. E., & Stoica, I. (2025). *S\*: Test Time Scaling for Code Generation.* Findings of EMNLP 2025. `arXiv:2502.14382`.
* **Research question:** How should test-time compute be allocated across parallel sampling, sequential debugging, and candidate selection to maximize code generation accuracy on LiveCodeBench?
* **Actual mechanism:** Combines two phases: (1) **Hybrid generation**: parallel sampling of $N$ diverse initial solutions, each refined sequentially via iterative execution-grounded debugging on public tests; (2) **Adaptive Distinguishing Input Selection**: to choose between surviving public-passing candidates $(c_i, c_j)$, prompts an LLM to synthesize a *targeted distinguishing input* $x^*$ specifically crafted to make $c_i(x^*) \neq c_j(x^*)$, executes both, and uses execution-grounded pairwise judging to eliminate the buggy candidate.
* **WHEN introduced:** Public tests during iterative refinement; adaptive distinguishing inputs after public-passing candidates exist.
* **HOW it influences reasoning/implementation:** Parallel coverage + sequential execution debugging + targeted adversarial input synthesis for pairwise discrimination.
* **Evaluated benefits & limitations:** Evaluated across 12 LLMs/LRMs on LiveCodeBench: **GPT-4o-mini + S\*** beat **o1-preview by +3.7%**; **DeepSeek-R1-Distill-Qwen-32B + S\*** reached **85.7%**, closely approaching **o1 (high) at 88.5%**; enabled 3B models to outperform GPT-4o-mini. Limitation: relies on parallel sampling ($N$ trajectories) and multiple LLM calls per pairwise tournament; pairwise judging without a brute-force oracle still relies on LLM reasoning to decide which of $c_i(x^*)$ vs. $c_j(x^*)$ is right.
* **Setting match:** High benchmark match (LiveCodeBench!) and **high relevance of its distinguishing-input idea**, though parallel 9B sampling is too slow/expensive for our single-draw setup.
* **Exact prompts / procedure:** Parallel sample + public-test debug ΓåÆ pairwise prompt ("Given problem + code A + code B, generate a valid input where A and B differ") ΓåÆ execute both ΓåÆ judge winner (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Adapt S\*'s distinguishing-input concept in **one cheap pre-coding form**: if we compare two candidate plans (e.g., `plan-v1` vs. an audited alternative, or `plan-v1` vs. `reference_small`), a tiny input where `plan_model` and `reference_small` disagree is an *exact, oracle-labeled distinguishing input*ΓÇöwithout S\*'s unreliable LLM pairwise judge!

#### 20. `Planning-Coding Separation` ΓÇö Empirical Study of Asymmetric PlannerΓÇôCoder Pairing on LiveCodeBench
* **Citation:** Wang, W.-T., Sun, Z.-Y., Pan, R.-W., Xiao, Y.-Y., Liang, Q.-L., & Zhang, L. (2026). *Planning-Coding Separation in LLM-Based Code Generation: An Empirical Study.* `arXiv:2611.04320`.
* **Research question:** Can planning and coding be decoupled across *different* LLMsΓÇöspecifically pairing a strong/frontier planner with a small (3BΓÇô14B) local coder on stdin/stdout competitive programmingΓÇöand what governs cross-model transfer?
* **Actual mechanism:** Systematically evaluates cross-model `(Planner, Coder)` matrices across 3BΓÇô4B (`Gemma-3-4B`, `Ministral-3-3B`, `Qwen3-4B`), 8B (`Ministral-3-8B`, `Qwen3-8B`), 12BΓÇô14B (`Gemma-3-12B`, `Ministral-3-14B`, `Qwen3-14B`), and frontier planners (including `GPT-5.6-Sol`) on **LiveCodeBench (v6, 175 Python stdin/stdout problems)** and **Code2Bench**. Also studies whether instruction-tuning the coder improves plan-following.
* **WHEN introduced:** Upfront (Phase 1 planner outputs NL plan; Phase 2 separate coder implements).
* **HOW it influences reasoning/implementation:** Asymmetric cognitive delegation (frontier reasoning ΓåÆ small-model execution).
* **Evaluated benefits & limitations:** ~61.4% of cross-model pairings matched or beat same-model monolithic baselines; planner relative quality was consistent across coders (e.g., Qwen3 was strongest planner across 3BΓÇô14B); pairing a frontier planner with a small coder could occasionally match using the frontier model for both roles. Limitation: does *not* verify plans before handing them to the small coder, and notes that plan defects or mismatches directly bottleneck the small coder's ceiling (exact per-pair LiveCodeBench v6 percentages: *unverified*).
* **Setting match:** **Near-100% match to our exact CSC2108 architecture!** Same benchmark (LiveCodeBench Python stdin/stdout), same model family (`Qwen3` ~8BΓÇô9B coder paired with a frontier `Sol`-family planner).
* **Exact prompts / procedure:** Stage 1 planner generates algorithm plan ΓåÆ Stage 2 coder receives statement + plan ΓåÆ generates complete Python program (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Validates the scientific importance of FG5: in a separated `(Frontier Planner, Qwen3-9B Coder)` system, **plan quality and implementability are the primary upstream lever**ΓÇöand checking/hardening the plan *before* handing it to the 9B coder directly addresses the "plannerΓÇôcoder gap" that Wang et al. leave open.

#### 21. `COPE` (with comparative note on Gandhi et al. Strong-Weak Collaboration) ΓÇö Multi-Stage Plan-Mediated Collaboration & Routing
* **Citation:** Lee, B., Lee, J., Kim, D., Kim, J., Park, K., Lee, D., & Shin, J. (2026). *Efficient LLM Collaboration via Planning (COPE).* Transactions on Machine Learning Research (TMLR 2026). `arXiv:2506.11578`. *(Comparative: Gandhi, S., Naik, A., Xie, Y., & Rose, C., 2025, "An Empirical Study on Strong-Weak Model Collaboration for Repo-level Code Generation," EMNLP 2025, `arXiv:2505.20182`.)*
* **Research question:** How can small local models and large frontier models collaborate via lightweight plans and dynamic routing to match frontier accuracy while drastically cutting paid API cost?
* **Actual mechanism:** **COPE** alternates small and large models as *planner* (producing compact intermediate plans/abstractions) and *executor* in a confidence-routed multi-stage cascadeΓÇöescalating to the frontier planner only when needed. **Gandhi et al.** systematically compare context-based, pipeline-based (strong planner ΓåÆ weak coder), and dynamic-routing collaboration on repo-level coding, cutting API costs by up to ~40% while preserving accuracy.
* **WHEN introduced:** Upfront routing + iterative plan handoff before execution.
* **HOW it influences reasoning/implementation:** Selective frontier allocation (routing) + compact plan conditioning.
* **Evaluated benefits & limitations:** COPE matched proprietary frontier performance at sharply lower API cost across math, code, and agent benchmarks (exact per-benchmark numbers: *unverified*); Gandhi et al. highlighted that **ambiguous or flawed Stage-1 plans severely bottleneck weak implementers**, who lack the fallback reasoning to repair a broken blueprint.
* **Setting match:** High for **selective activation & economics**. Directly explains our FG3ΓÇôFG4 cold-cost crisis: paying full plan + full spec on *every* task (including easy problems where `plan-v1` is short, low-reasoning, and trivially solved) wastes frontier budget.
* **Exact prompts / procedure:** Confidence/difficulty router ΓåÆ compact plan generation ΓåÆ weak execution ΓåÆ selective escalation (verbatim prompts: *unverified*).
* **Realistic adaptation tonight:** Directly motivates **Selective Pre-Coding Activation** (Mechanism 4): trigger `F5-PlanCheck` / `F5-SpecAudit` only on high-risk tasks using zero-hidden-info pre-coding signals (e.g., `plan-v1` reasoning tokens > 300 or word count > 550), avoiding wasted API calls on easy tasks.

---

### Domain 5: Self-Review vs. External Feedback (Empirical Basis for the `C-refined` Control)

#### 22. `LLMs Cannot Self-Correct Reasoning Yet` ΓÇö Intrinsic Self-Correction Failure
* **Citation:** Huang, J., Chen, X., Mishra, S., Zheng, H. S., Yu, A. W., Song, X., & Zhou, D. (2024). *Large Language Models Cannot Self-Correct Reasoning Yet.* ICLR 2024. `arXiv:2310.01798`.
* **Research question:** Can LLMs reliably critique and correct their own reasoning outputs *intrinsically* (without external tools, ground-truth labels, or oracle feedback)?
* **Actual mechanism:** Evaluates multi-round intrinsic self-correction ("Review your previous answer and find problems with your answer" ΓåÆ "Based on the problems you found, improve your answer") across GSM8K, CommonSenseQA, and HotpotQA using GPT-3.5-Turbo and GPT-4, cleanly removing oracle stopping conditions that had confounded earlier studies.
* **WHEN introduced:** Post-draft (after an initial reasoning trace/answer is generated, with zero external signal).
* **HOW it influences reasoning/implementation:** Intrinsic self-critique and rewriting.
* **Evaluated benefits & limitations:** **Degraded reasoning accuracy consistently.** On GSM8K, **GPT-4 dropped from 95.5% (initial) ΓåÆ 91.5% (Round 1, 3 calls) ΓåÆ 89.0% (Round 2, 5 calls)**; GPT-3.5-Turbo dropped from 75.9% ΓåÆ 74.7%. Correct answers were flipped to wrong answers more often than wrong answers were fixed. Limitation: evaluated pre-RL reasoning models (GPT-3.5/4); newer RL-trained reasoning models (o1, DeepSeek-R1, `gpt-6.2-sol`) exhibit emergent *intra-trace* self-reflection, though 2025ΓÇô2026 studies still show a persistent **"value re-verification blind spot"** when auditing already-committed intermediate reasoning steps.
* **Setting match:** **Directly predicts the behavior of `C-refined`!** If `C-refined` forces a rewrite of `plan-v1` without external spec/execution evidence, Huang et al. predict **0% to negative net gain** on mathematical correctness (plus extra risk of plan bloat hurting 9B!).
* **Exact prompts / procedure:** Round 0: standard CoT answer; Round 1a: "Review your previous answer and find problems with your answer"; Round 1b: "Based on the problems you found, improve your answer" (paraphrased from `arXiv:2310.01798`).
* **Realistic adaptation tonight:** Essential design rule for `C-refined`: give `C-refined` a clean `KEEP` abstention option (mirroring `F5-text` and `F3-review-v1`), **and** enforce the exact same word-length cap as `F5-text`, so `C-refined` is neither sabotaged by forced rewrite churn nor confounded by length differences.

#### 23. `CRITIC` & `Kamoi et al. Critical Survey` ΓÇö Tool-Interactive vs. Prompted Self-Correction
* **Citation:** (a) Gou, Z., Shao, Z., Gong, Y., Shen, Y., Yang, Y., Duan, N., & Chen, W. (2024). *CRITIC: Large Language Models Can Self-Correct with Tool-Interactive Critiquing.* ICLR 2024. `arXiv:2305.11738`. (b) Kamoi, R., Zhang, Y., Zhang, N., Han, J., & Zhang, R. (2024). *When Can LLMs Actually Correct Their Own Mistakes? A Critical Survey of Self-Correction of LLMs.* Transactions of the Association for Computational Linguistics (TACL), Vol. 12, 2024. `arXiv:2406.01297`.
* **Research question:** Under what exact conditions *does* LLM self-correction succeed, and what methodological confounds explain contradictory claims in the literature?
* **Actual mechanism:** **CRITIC** equips an LLM with external verification tools (Python interpreter, search engine, calculator) to verify claims/programs and iteratively amend outputs using objective tool outputs (runtime errors, assertion failures, implausible values). **Kamoi et al.** survey the entire self-correction literature under a strict methodological checklist (no oracle stopping, fair prompt parity, explicit distinction between intrinsic vs. external-feedback vs. fine-tuned correction).
* **WHEN introduced:** Post-initial-generation, iteratively (CRITIC converges in Γëñ 3 rounds).
* **HOW it influences reasoning/implementation:** Objective external-signal-grounded refinement (CRITIC) vs. rigorous attribution taxonomy (Kamoi et al.).
* **Evaluated benefits & limitations:** On GSM8K Program-of-Thought, CRITIC raised GPT-3.5-Turbo from **72.5% ΓåÆ 78.2% (+5.7%)** and LLaMA-2-70B from **59.3% ΓåÆ 62.3% (+3.0%; 72.0% with oracle error targeting)**, and lifted TabMWP from **75.0% ΓåÆ 89.0%**. **Kamoi et al.'s three headline conclusions:** (1) *no prior work shows reliable self-correction using zero-shot/few-shot intrinsic feedback from prompted LLMs on complex reasoning*; (2) *self-correction works reliably ONLY when anchored by trustworthy external feedback (e.g., code execution)*; (3) *dedicated correction fine-tuning can help, whereas naive prompting fails*.
* **Setting match:** **Exact experimental blueprint for FG5's 3-arm contrast!** Maps 1-to-1 onto: `C-refined` (intrinsic prompted self-review ΓåÆ Kamoi et al. Category 1, expected null/abstain), `F5-text` (structured spec-prompted review without execution ΓåÆ borderline Category 1/constraint-prompting), and `F5-exec` (CRITIC/LLM-Modulo execution-grounded plan verification against `reference_small` ΓåÆ Category 2, external tool feedback!).
* **Exact prompts / procedure:** CRITIC loop: `y_0 = LLM(x)` ΓåÆ `c_i = ToolVerify(y_i)` ΓåÆ `y_{i+1} = LLM(x, y_i, c_i)` until verified or max rounds (from `arXiv:2305.11738`). Kamoi et al. checklist: match compute/prompts, forbid oracle stopping, report flip matrices (correctΓåÆwrong vs. wrongΓåÆcorrect).
* **Realistic adaptation tonight:** Adopt **Kamoi et al.'s evaluation checklist** as mandatory FG5 reporting: report the full 2├ù2 **flip matrix** (`C-pass ΓåÆ Fail` regressions vs. `C-fail ΓåÆ Pass` rescues), report `KEEP` vs. `REVISE` rates across `C-refined` / `F5-text` / `F5-exec`, and never allow oracle stopping.

---

### Summary Cross-Walk Table (Domain 6 ΓÇö Checking Algorithmic Claims Before Implementation)

Before turning to Synthesis Sections AΓÇôD, note how Domain 6 (*checking an algorithm's key claimsΓÇöreductions, invariants, greedy exchange arguments, recurrences, complexityΓÇöby executable means before full implementation*) synthesizes across the literature above:

| Algorithmic Claim Type | Executable Pre-Coding Verification Mechanism | Literature Precedent | Viability in Our Sandbox Tonight |
|---|---|---|---|
| **Core reduction / DP recurrence / greedy criterion / game parity rule** (e.g., `abc398_g`, `abc383_d`) | Write a Γëñ 45-line tiny-scale unoptimized `plan_model(inp)` strictly encoding the claimed reduction; differentially test against admitted `reference_small(inp)` on all `gen_small` ($N \le 6$) inputs | **ALGO** (2023), **AutoCode** (2025), **Clover** (2024), **LLM-Modulo** (2024), **CRITIC** (2024) | **High** ΓÇö reuses existing throwaway Docker sandbox + `F3-spec-v1` banks directly. |
| **Output invariants & structural validity** (e.g., permutation/graph/bound constraints) | Run `check_postconditions(inp, plan_model(inp))` on `gen_small` (critical when multiple valid answers exist and `reference_small` returns `None`) | **nl2postcond** (2024), **PGS** (2025/2026), **Vikram et al.** (2024) | **High** ΓÇö already built into `f3_gate.py`. |
| **Boundary & degenerate-case completeness** ($N=1$, ties, zeros, disconnected graphs) | Feed admitted shortest `(gen_small, reference_small)` examples to planner audit, OR test `plan_model` on `gen_small`'s boundary cases | **ClarifyGPT** (2024), **TiCoder** (2024), **TDD** (2024), **AlphaCodium** (2024) | **High** ΓÇö $0 extra execution tooling; guarantees zero hand-computed literal errors. |
| **Asymptotic complexity / TLE infeasibility** (e.g., `arc191_d` $O(N^2)$, `arc192_e` NTT) | Analytical constraint audit against `validate_input` max bounds (e.g., $N \le 2\cdot 10^5 \implies O(N^2)$ forbidden) rather than running a full fast solution on `gen_stress` | **CodeContests+** (2025), **AutoCode** (2025) | **Medium (Analytical only)** ΓÇö running a *fast* implementation on `gen_stress` collapses into Condition B! |
| **Small arithmetic / index / modular lemmas** | Z3/SMT solver check or exhaustive Python loop over small parameter ranges | **Jha et al. CEGIS** (2023), **Lemur** (2024) | **Low for Z3 (not in AST allowlist); High for pure Python exhaustive loops** (already permitted). |

---

## Section A: Audit of Literature-Attributed Specification Benefits vs. FG1ΓÇôFG4 Evidence

To avoid repeating solved or falsified questions in FG5, Table A maps every major benefit attributed to executable specifications, tests, and oracles in the literature onto what CSC2108 has **tested**, **only partially tested**, or **never tested**.

| Literature-Attributed Benefit | Key Citations | Status in FG1ΓÇôFG4 | Concrete CSC2108 Evidence & Gaps |
|---|---|---|---|
| **1. Passive upfront contract / spec prose improves initial coding** | Design-by-Contract; `Self-Planning` | **TESTED (Null / Harmful)** | Official `D` and enhanced `D2` passive contract prose gave no reliable gain (`D-v1` +6/ΓêÆ4 noise). Dense upfront recipes (`C2-direct`) caused 8/25 pilot regressions via 4,096-token derivation overflows. |
| **2. Post-hoc oracle/property gate selects failing public-passing candidates** | `ALGO`, `nl2postcond`, `CodeContests+` | **TESTED (Strong Positive)** | `F3-spec-v1`: 36/36 compiled, **0/123 false alarms** on hidden-passing programs, detected **15/17 dev PPHF** states (9 VPV, 6 BOM), and **13/15 converted** via 1 frontier review (`F3-A4` 29/45 dev vs. `C` 12/45). |
| **3. Counterexample / property prose improves frontier code review quality** | `PGS`, `CRITIC`, `AlphaCodium` | **TESTED (Null vs. Blind Trigger)** | On the exact 15 fired dev states, `F3-blind-gate` (no spec prose, no witness) repaired **14/15** vs. `F3-verify` **13/15** and `F3-example` **12/15**. Once the gate selects a buggy candidate, `gpt-6.2-sol` already finds the bug by reading code + plan. |
| **4. Runtime executable witnesses / TDD improve a *weak 9B* coder's local loop** | `TDD` (Mathews & Nagappan), `PGS`, `TiCoder` | **TESTED (Weak / Dominated by `F3-A4`)** | `F4-tdd` converted only **2/18 dev PPHF** states (4 rescues total: 2 PPHF, 2 never-public-pass; 16/45 vs. `F3-A4` 29/45). Delaying escalation (`F4-tdd-esc`, 24/45) *lost* 5 dev rescues vs. immediate `F3-A4` due to local budget burn. Validation: `F4-tdd` 12/27 vs. `F3-A4` 11/27, `C` 10/27 (missed preregistered bar). |
| **5. Spec-guided selection across intermediate candidates in a trajectory** | `CodeT`, `LEVER` | **PARTIALLY TESTED (Zero Live Lift)** | Implemented as spec-aware rollback in FG4 (`F4-TrajSelect` / `F4-tdd`): **0/45 dev and 0/27 validation picks changed** vs. public-only rollback. Never tested across *multi-trajectory* ($k > 1$) 9B pools (GPU-prohibitive). |
| **6. Large-input stress fuzzing catches asymptotic complexity bugs** | `CodeContests+`, `AutoCode` | **PARTIALLY TESTED (Outcome-Informed)** | A4 (`stress_policy='trigger'`) rescued **4/4** FG3 pilot stress PPHF states (post-hoc) and 1/45 dev (`F4-stress`), but **0/27** on sealed validation. Untested as a pre-registered primary effect on the holdout. |
| **7. Dual-artifact cross-validation catches spec bugs via quarantine** | `CodeT`, `Clover`, `AutoCode` | **PARTIALLY TESTED (Weakly Exercised)** | Implemented in `compile_f3_bank`, but **0/89 dev + 0/42 joint properties were ever quarantined**. Because `validate_input`, `POST-k`, and `reference_small` come from *one* LLM response, admission tests *internal consistency*, not independent confirmation. |
| **8. Single-call joint plan + spec authoring cuts cold cost without hurting quality** | `COPE`, `F4-joint-v1` | **PARTIALLY TESTED (Confounded & Offline-Only)** | `F4-joint-v1` (`effort=low`, 300-word cap) matched offline spec detection (17/23, 0/46 FA) at ΓêÆ40% cost, but broke 2/12 hard plans (`abc398_g`, `arc191_d`) and degraded `arc192_e`. **Never tested at matched `effort=medium` or in live 9B synthesis.** |
| **9. Executable oracle falsifies a *plan's core mathematical reduction* BEFORE coding** | `ALGO`, `LLM-Modulo`, `CEGIS`, `AutoCode` | **NEVER TESTED** | Neither FG1ΓÇôFG4 nor `F4-joint` ever executed a lightweight model of `plan-v1` against `reference_small` / `POST-k` before 9B ran. Would directly catch `abc398_g`'s false parity rule or `abc383_d`'s $N^{1/4}$ slip before Turn 0. |
| **10. Spec-derived verified tiny boundary examples condition *frontier planning/review*** | `ClarifyGPT`, `TiCoder`, `TDD`, `AlphaCodium` | **NEVER TESTED** | We tested conditioning *9B* with prose/witnesses, never conditioning *the frontier planner (`gpt-6.2-sol`)* with admitted `POST-k` + `validate_input` bounds + verified `(gen_small, reference_small)` boundary pairs before finalizing `plan-v1`. |
| **11. True cross-call independence (separate planner vs. separate statement-only spec)** | `CodeT`, `Clover`, `AutoCode` | **NEVER TESTED** | `plan-v1` and `F3-spec-v1` are already authored in *separate* API calls, yet FG1ΓÇôFG4 never cross-checked `plan-v1` against `F3-spec-v1`! Doing so creates genuine cross-call dual-artifact verification. |
| **12. Spec-guided plan auditing for *9B implementability* (conciseness, edge-case explicitness, avoiding heavy machinery)** | `Planning-Coding Separation`, `COPE`, `Gandhi et al.` | **NEVER TESTED** | `plan-v1` (medium) averages 619 words (up to 1,421 on `arc191_d`) and occasionally picks 9B-hostile structures (e.g., NTT on `arc192_e`) or leaves tie-breaking/indexing implicitΓÇöcausing never-public-pass and PPHF failures even when the plan is mathematically valid. |
| **13. Selective pre-coding activation based on non-hidden complexity/risk signals** | `COPE`, `Gandhi et al.` | **NEVER TESTED** | `F3-spec-v1` was authored lazily at public pass (still paid on easy tasks); pre-coding spec checks have never been gated by `plan-v1` reasoning-token count / length / complexity so easy tasks pay $0 extra. |

**Key Diagnostic Takeaway from Section A:**
FG1ΓÇôFG4 thoroughly tested specs at the **9B implementation layer** (reactive post-pass gate = success as selector; proactive local 9B witnesses = failed to beat `F3-A4`). What remains **completely untested** is deploying our already-validated `F3-spec-v1` machinery **upstream on the frontier planner**ΓÇöspecifically (a) falsifying wrong/ambiguous reductions via bounded executable models (`#9`, `#11`), (b) grounding plan audits in admitted boundary obligations (`#10`, `#12`), and (c) fixing the `effort=medium` joint-authoring economy confound (`#8`, `#13`).

---

## Section B: Evidence-Weighted Expectations for the Three FG5 Review Arms

FG5 compares three upstream pre-implementation plan-review mechanisms against baseline `C` (`plan-v1`) and frozen `F3-A4`:
* **`C-refined`**: Informal frontier plan self-review without specifications (statement + `plan-v1` ΓåÆ review/revise or `KEEP`).
* **`F5-text`**: Frontier plan review conditioned on validated specification *text* (statement + `plan-v1` + admitted `POST-k`, `validate_input` bounds, and optionally compact verified `(gen_small, reference_small)` examples, *without* executing the plan).
* **`F5-exec`**: Frontier plan review conditioned on *machine-checked execution evidence* (translating the plan's core mathematical claim into a tiny executable `plan_model`, running it in Docker against admitted `reference_small` + `POST-k` on `gen_small`, and invoking plan revision *only* if a minimal counterexample or violation is found).

### 1. Crucial Base-Rate Reality Check Before Predicting Effect Sizes

Before predicting arm deltas, we must confront an empirical fact from our own repo that sharply bounds all pre-implementation plan-review arms: **how often is `plan-v1` (medium) actually broken?**
* In FG3 dev (`f3dv`), **15/15** triggered PPHF reviews were classified by the frontier reviewer as **`IMPLEMENTATION`** defects, not `PLAN` defects ([03_RESULTS_FG3.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg3/03_RESULTS_FG3.md#L109-L111)).
* In our FG4 offline audit of 12 consumed dev tasks ([04_JOINT_ECONOMY.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/04_JOINT_ECONOMY.md#L86-L104)), **11/12** `plan-v1` (medium) plans were algorithmically sound (and the one math slip, `abc383_d`'s $N^{1/4}$ vs. $\sqrt{N}$, still passed in C). In contrast, `F4-joint-v1` at `effort=low` had **2/12 outright broken plans** (`abc398_g`, `arc191_d`) plus **1/12 9B-hostile heavy plan** (`arc192_e`).
* **Implication:** On standard `plan-v1` (`effort=medium`), *true mathematical plan bugs* probably account for only **~5ΓÇô15% of C failures** (concentrated on the hardest AtCoder E/F/G/ARC tasks). The other **~85ΓÇô95% of C failures** are **planner-to-9B transmission failures**:
  1. *Underspecified edge cases / indexing / tie-breaking / initialization* (plan assumes the coder will handle $N=1$, modulo negative numbers, empty sets, 0- vs. 1-indexing; 9B gets it wrong ΓåÆ both never-public-pass and semantic PPHF).
  2. *9B implementability / complexity overload* (plan is 700ΓÇô1,400 words or picks a delicate algorithm/data structure that causes 9B to hit the 4,096-token reply truncation or loop on bugs ΓåÆ never-public-pass).
  3. *Asymptotic Python TLE traps* (plan omits Python-specific complexity hazards like recursion depth, $O(N \log^2 N)$ constants, or $O(N^2)$ edge cases ΓåÆ stress PPHF).

Any honest prediction for `C-refined`, `F5-text`, and `F5-exec` must separate **(I) True Plan-Math Bugs** from **(II) Plan-to-9B Transmission / Implementability Gaps**!

### 2. Arm-by-Arm Evidence-Weighted Expectations

| Dimension | `C-refined` (No-Spec Self-Review) | `F5-text` (Validated Spec-Text Audit) | `F5-exec` (Machine-Checked Plan-Model Audit) |
|---|---|---|---|
| **Theoretical Grounding** | Huang et al. (ICLR 2024), Kamoi et al. (TACL 2024), Kambhampati et al. (ICML 2024), FG3 `G3-refresh` | ClarifyGPT (FSE 2024), TDD (ASE 2024), AlphaCodium Stage 1ΓÇô2 (2024) | ALGO (NeurIPS 2023), CRITIC (ICLR 2024), LLM-Modulo (ICML 2024), AutoCode (2025), PGS (2025/2026) |
| **Behavior with `KEEP` exit** | **High abstention (~75ΓÇô90% `KEEP`)**, mirroring `G3-refresh` (18/21 dev, 11/11 pilot). Frontier inspects its own medium-effort plan, judges it plausible, and changes nothing. | **Moderate abstention (~45ΓÇô70% `KEEP`)**. Admitted `POST-k` + boundary examples give concrete checklist hooks (e.g., "$N=1$?", "ties?", "multiple valid outputs?"), prompting targeted clarifications. | **Exact deterministic gating**: `KEEP` whenever `plan_model` matches 100% of public + `reference_small` + `POST-k` (expected **~70ΓÇô85% `KEEP`** on `plan-v1` medium; **~50ΓÇô70% `KEEP`** on `low`-effort or hard-only plans). |
| **Behavior if forced to rewrite (no `KEEP`)** | **High regression risk (ΓêÆ2 to +1 net cells)** via Huang et al.'s correctΓåÆwrong flip bias + `C2-direct`-style plan expansion pushing 9B over 4,096 tokens. | **Moderate regression risk** if spec obligations bloat plan prose; **low risk** if strictly length-capped (`Γëñ len(plan-v1) + 40w`) and focused on tightening edge cases. | **Near-zero regression risk** because sound plans are never touched (`KEEP` = byte-identical to C!). Revisions occur *only* when a concrete machine-checked discrepancy exists. |
| **Plausible effect on True Plan-Math Bugs** | **~0ΓÇô10% catch rate.** Hits the "value re-verification blind spot": without executing anything, `gpt-6.2-sol` rarely falsifies a subtle lemma it just endorsed. | **~15ΓÇô30% catch rate** (mainly if a verified tiny `(input, expected)` pair from `reference_small` directly contradicts a hand-traceable claim in the plan, e.g., $N=2$ or $K_{1,1}+1+1$). | **~70ΓÇô90% catch rate** on any math/logic/edge-case bug observable at tiny $N \le 6$ (e.g., `abc398_g` parity lemma, wrong DP base case, wrong greedy rule, off-by-one indexing). |
| **Plausible effect on 9B Transmission / Edge-Case Failures** | **Small (+0 to +2 cells / 30ΓÇô40 dev states)** *only* if explicitly prompted to audit for 9B implementability/edge cases (extra compute effect, not verification). | **Modest (+2 to +5 cells / 30ΓÇô40 failure-enriched dev states; +1 to +3% on fresh mixed tasks)** if prompt uses `POST-k` + 3ΓÇô4 admitted tiny `(in, out)` examples to clarify boundary rules & compress ambiguity without adding prose bloat. | **Modest-to-Good (+3 to +6 cells on failure-enriched hard dev states; +2 to +4% on fresh hard tasks)** because *underspecified* plan steps also cause a literal `plan_model` to fail `reference_small`, exposing *both* math bugs and transmission ambiguities! |
| **Plausible effect on Large-Input TLE / Complexity Bugs** | Low unless explicitly checking $N_{\max}$ bounds (~10ΓÇô20%). | LowΓÇôModerate (~20ΓÇô30%) if `validate_input` max bounds are highlighted as a complexity check. | Low on tiny `gen_small` alone; Moderate (~30ΓÇô50%) if combined with explicit complexity check against `validate_input` max bounds (without writing a full fast solution). |
| **Expected Net Lift vs. `C` on ~30ΓÇô40 Failure-Enriched Hard Dev States** | **ΓêÆ1 to +2 passes** (noise / near-zero with `KEEP`; possible negative if forced rewrite bloats plans). | **+1 to +4 passes** (concentrated on edge-case PPHF & boundary-confused never-public-pass states). | **+3 to +7 passes** on standard `plan-v1` (medium), or **+6 to +10 passes** if paired with cheaper/harder plans where plan-defect incidence is higher; **0 regressions** on C-pass states where gate passes. |
| **Expected Net Lift vs. `F3-A4`** | Strictly below `F3-A4` on PPHF (does not catch 9B coding typos). | Strictly below `F3-A4` on PPHF, but **orthogonal** (can rescue *never-public-pass* states where `F3-A4` cannot trigger!). | Strictly below `F3-A4` standalone on pure 9B coding bugs, **complementary** to `F3-A4` on plan bugs + never-public-pass states (and reuses the *same* spec bank!). |

### 3. Critical Scientific Warning: The "Disguised Condition B" Trap in `F5-exec`

We must flag a decisive validity threat before running `F5-exec`:
> **If `F5-exec` asks `gpt-6.2-sol` to translate `plan-v1` into a full, fast, production-ready Python solver and tests it against `reference_small`, then we have already paid the frontier model to write the solution (Condition B, $0.0093, 97ΓÇô100% pass), discarded that working code, and paid extra to make 9B re-implement it worse!**

To keep `F5-exec` scientifically honest and economically distinct from Condition B, the executable model (`plan_model`) **must obey three strict constraints**:
1. **Tiny-scale / unoptimized core-logic only (Γëñ 50 lines):** No Segment Trees, Fenwick trees, NTT, fast I/O, or $O(N \log N)$ optimizations. Use simple $O(N^2)$ / $O(N^3)$ lists and loops to implement *only* the plan's claimed mathematical reduction, DP transition, greedy rule, or structural characterization on tiny $N \le 6$ inputs.
2. **Literal translation ("do not fix the plan"):** Prompted at **`effort=low`** (or even tested with a weaker translator in future work) to faithfully execute what `plan-v1` literally statesΓÇöif the plan leaves a tie-break or base case ambiguous, pick the simplest literal interpretation so `reference_small` exposes the ambiguity.
3. **Never shown to 9B:** `plan_model` stays strictly inside the throwaway verification harness; 9B receives only prose `plan-v1` (or its minimally revised prose version).

### 4. Diagnostic Result Patterns: Proving Specifications (Not Extra Frontier Compute) Caused Any Gain

To avoid the confounds Kamoi et al. (TACL 2024) identify in self-correction papersΓÇöand to avoid repeating FG3's trigger-vs.-content ambiguityΓÇöFG5 should pre-register the following **4-signature attribution matrix**:

1. **Primary Causal Signature (`F5-exec` / `F5-text` > `C-refined` > `C` on paired tasks):**
   * *Spec-driven causality is supported* if `F5-exec` (or `F5-text`) beats **`C-refined`** by ΓëÑ +3ΓÇô4 net passes across ΓëÑ 2 distinct tasks at matched prompt/length constraints, with **Γëñ 1 C-pass regression** (ideally 0).
   * *Compute-only / prompt-polishing confound* is indicated if **`C-refined` Γëê `F5-text` Γëê `F5-exec` > `C`** (all three gain roughly equally, and gains occur even when `F5-exec` found *no* counterexample).
2. **Counterexample-Localized Lift (Strongest Internal Proof for `F5-exec`):**
   * Partition `F5-exec` tasks into **Falsified (`plan_model` Γëá `reference_small` or `POST-k` violated)** vs. **Confirmed (`PASS` ΓåÆ `KEEP`, identical to `C`)**.
   * Because `PASS` tasks are **byte-identical to `C`**, 100% of `F5-exec ΓêÆ C` lift *by construction* comes from counterexample-triggered plan revisions! If `F5-exec` achieves high conversion on the Falsified subset (e.g., ΓëÑ 50% of revised C-failing tasks become passes) with **0 regressions** on Confirmed C-passing tasks, while `C-refined` either abstains (`KEEP`) or fails to fix those exact Falsified tasks, that cleanly proves **machine-checked falsificationΓÇönot generic extra frontier tokensΓÇödrove the gain**.
3. **Failure-Mode Stratification (Where Specs Act):**
   * *Plan-math + boundary-ambiguity rescues* should appear in **both never-public-pass and PPHF** cohorts (breaking `F3-A4`'s PPHF-only ceiling!).
   * *Pure 9B implementation-typo failures* (where `plan-v1` is crystal clear and `plan_model` passes 100% of `gen_small`) will **not** be rescued by any pre-coding plan reviewΓÇöthose remain `G3-replan`'s (public-fail) and `F3-A4`'s (PPHF) domain. Seeing `F5` rescue plan/boundary failures while `F3-A4` rescues post-pass coding bugs confirms clean architectural complementarity.
4. **Flip-Matrix & Length-Safety Audit (Kamoi et al. Checklist):**
   * Report for every arm: `KEEP` rate, `C-fail ΓåÆ Pass` rescues, `C-pass ΓåÆ Fail` regressions, mean plan word count delta (`words(new) ΓêÆ words(plan-v1)`), and 9B 4,096-token truncation / action-limit exit counts. If any arm inflates plan length by > +15% and triggers regressions on hard C-pass tasks, that reproduces the `C2-direct` failure mode and disqualifies the prompt regardless of rescues.

---

## Section C: Concrete Mechanism Recommendations for Tonight (Γëñ 129 Paid Requests)

We have **129 paid requests remaining** on the `fg3` ledger for all of FG5. To maximize scientific clarity while avoiding wasted spend, we recommend **4 concrete, mutually compatible mechanisms**ΓÇöplus a complete 115-request experimental schedule that fits safely inside the 129-request cap with a 14-request safety buffer.

---

### Mechanism 1: `F5-PlanCheck` (`F5-exec` ΓÇö Selective Tiny Plan-Model Verification Against Admitted `reference_small` + `POST-k`)

* **Literature Basis:** ALGO (NeurIPS 2023) + LLM-Modulo (ICML 2024) + CRITIC (ICLR 2024) + AutoCode dual-verification (2025) + PGS structurally minimal counterexamples (2025/2026).
* **Core Idea:** Before 9B writes any code, translate `plan-v1`'s claimed mathematical reduction into a tiny-scale, unoptimized Python model (`Γëñ 50 lines`, `effort=low`) and execute it inside the existing throwaway Docker sandbox against the admitted `F3-spec-v1` bank (`public examples` + `gen_small` vs. `reference_small` + `check_postconditions`). **If it passes 100%, return `KEEP` (`plan-v1` unchanged, 0 revision spend, 0 regression risk).** If it fails, invoke **one** targeted frontier plan revision (`effort=medium`) anchored by the structurally minimal failing counterexample.
* **Information Flow:**
  ```text
  [Statement] ΓöÇΓöÇ(existing)ΓöÇΓöÇΓû║ plan-v1 (med) ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ
       Γöé                                                            Γû╝
       ΓööΓöÇΓöÇ(cached/lazy)ΓöÇΓöÇΓû║ F3-spec-v1 (low) ΓöÇΓöÇΓû║ compile_f3_bank     Γöé
                                (validate_input, gen_small,         Γöé
                                 POST-k, reference_small)           Γû╝
                                       Γöé               Call 1: F5-model-v1 (low)
                                       Γöé               "Translate plan-v1's core math
                                       Γöé                into Γëñ50-line unoptimized
                                       Γöé                plan_model(inp) -> str"
                                       Γû╝                            Γöé
                          [Throwaway Docker Sandbox] ΓùäΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ
                          Run plan_model on public + gen_small
                          Check: public match + reference_small + POST-k
                                       Γöé
                    ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓö┤ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ
                    Γû╝ (ALL PASS)                          Γû╝ (MISMATCH / VPV / CRASH)
               KEEP plan-v1                     Pick SMALLEST failing input x*
              ($0 revision call,                (x*, ref_out, model_out, POST-k)
               byte-identical to C)                       Γöé
                                                          Γû╝
                                               Call 2: F5-plan-revise-v1 (med)
                                               "Fix the mathematical error or
                                                underspecified edge case in plan-v1;
                                                strictly Γëñ len(plan-v1)+40 words,
                                                prose only, no code"
                                                          Γöé
                                                          Γû╝
                                              Deliver revised plan to frozen-v6 9B
  ```
* **Prompt Sketches:**
  * *Call 1 (`F5-model-v1`, `effort=low`, `max_completion_tokens=2000`):*
    > System: You are a literal plan verifier. Given a competitive-programming problem statement and a natural-language `plan-v1` (`## Observations` + `## Solution sketch`), write a single pure Python function `plan_model(inp: str) -> str` (Γëñ 50 lines, stdlib allowlist only) that **literally executes the plan's claimed reduction/algorithm on TINY inputs ($N \le 6$)**.
    > Rules: (1) Use simple $O(N^2)$/$O(N^3)$ loops/lists instead of Fenwick trees, segment trees, or fast I/OΓÇötest the **mathematical logic**, not large-$N$ optimization. (2) Follow `plan-v1` **faithfully**; do NOT silently repair a wrong formula or invent unstated tie-breaking rulesΓÇöif the plan is ambiguous on an edge case, pick the most literal naive reading so testing exposes the gap. (3) Output one fenced Python block only.
  * *Call 2 (`F5-plan-revise-v1`, `effort=medium`, `max_completion_tokens=2500`, ONLY when Docker gate fails):*
    > System: A literal tiny-input model of `plan-v1` failed machine-checked verification against an admitted brute-force specification.
    > Evidence: Input `x*` (validated), Admitted Reference Output `y_ref` (or violated `POST-k`), Plan-Model Output `y_model`.
    > First decide `## Verdict`: `KEEP` (only if the mismatch is clearly a model-translation slip and `plan-v1` is already unambiguous and mathematically exact) or `REVISE`. If `REVISE`, output an updated `## Observations` and `## Solution sketch` (prose only, NO code/pseudocode) that fixes the mathematical defect or explicitly specifies the missing edge case/indexing/tie-break. **Hard length rule:** keep total words Γëñ `max(len(plan-v1) + 40, 400)` so a small 9B coding model does not overflow its 4,096-token reply limit.
* **Expected Costs (Standard USD):**
  * Spec bank: $0 on consumed dev tasks (reuses cached `F3-spec-v1` banks!); $0.0142/task cold on fresh tasks (shared with `F3-A4`!).
  * Call 1 (`F5-model-v1`, `effort=low`, ~1,200 in / ~600ΓÇô900 out): **~$0.008ΓÇô$0.011/task**.
  * Call 2 (`F5-plan-revise-v1`, `effort=medium`, triggered on ~20ΓÇô35% of hard tasks): **~$0.012ΓÇô$0.015** when fired ΓåÆ **~$0.003ΓÇô$0.005/task expected**.
  * Total incremental cost over C+spec: **~$0.011ΓÇô$0.015 per checked task** (~1.25ΓÇô1.35 frontier calls/task).
* **Risks & Mitigations:**
  1. *Silent plan repair by Call 1:* `gpt-6.2-sol` even at `effort=low` might intuitively "fix" an ambiguity in `plan-v1` while coding `plan_model`, hiding a transmission bug. *Mitigation:* Use `effort=low`, explicit literal-faithfulness instruction, and log `plan_model` AST/source for audit. (Future follow-up: test `qwen3.5:9b` itself as the zero-API translator of `plan-v1` on tiny inputs!)
  2. *False-positive model translation bugs:* Call 1 mis-codes a valid `plan-v1`, causing spurious revision. *Mitigation:* Call 2 has an explicit `KEEP` exit ("mismatch was a translation slip, not a plan defect") and runs under strict length caps.
  3. *Low base rate of true math bugs on medium `plan-v1`:* If `plan-v1` (medium) is sound on 90% of tasks, `F5-PlanCheck` fires rarely. *Mitigation:* Evaluate on BOTH standard `plan-v1` (medium) on hard failure-enriched tasks AND as a verification guard on cheaper `low`-effort / joint plans (where `abc398_g`-class math bugs actually occur!).

---

### Mechanism 2: `F5-SpecAudit` (`F5-text` + Verified Boundary Anchors) Paired Directly With `C-refined`

* **Literature Basis:** ClarifyGPT (FSE 2024) + TDD upfront conditioning (ASE 2024) + AlphaCodium Stage 1ΓÇô2 (2024) + Kamoi et al. (TACL 2024) fair-control discipline.
* **Core Idea:** Cleanest 1-call controlled experiment separating *validated specification conditioning* (`F5-text`) from *informal frontier plan self-review* (`C-refined`). Both arms use the **exact same 1-call prompt skeleton, effort (`medium`), `KEEP`/`REVISE` schema, and strict length cap**, differing *only* in whether the admitted `F3-spec-v1` artifact block is present.
* **Information Flow:**
  * **`C-refined`:** `[Statement] + [plan-v1]` ΓåÆ 1 frontier call (`effort=medium`) ΓåÆ `KEEP` or tightened/fixed `plan-v1` (prose only, Γëñ `min(len(plan-v1)+40, 500)` words).
  * **`F5-SpecAudit` (`F5-text`):** `[Statement] + [plan-v1] + [Admitted Spec Digest: POST-1..k text + key validate_input bounds + 3ΓÇô4 shortest admitted (gen_small, reference_small) I/O pairs]` ΓåÆ 1 frontier call (`effort=medium`) ΓåÆ `KEEP` or revised `plan-v1` (same strict word cap) + optional **Γëñ 3-line `## Verified Boundary Checks`** (verbatim tiny `(input -> expected)` triples copied from `reference_small`, Γëñ 40 words total, zero unverified prose).
* **Prompt Sketch (Shared Backbone; bracketed block included ONLY in `F5-SpecAudit`):**
  > System: Audit `plan-v1` before a small 9B coding model (4,096-token reply cap, whole-file edits) implements it in Python. Check for: (1) mathematical or algorithmic errors, (2) missing edge cases, degenerate inputs ($N=1$, zeros, ties), indexing/modulo rules, or output-format ambiguities that a weak coder would misimplement, and (3) unnecessary Python complexity traps (TLE/MLE under max constraints) or excessive verbosity.
  > `[F5-SpecAudit ONLY ΓÇö Admitted Executable Specification Digest: (a) Verified Postconditions POST-1..k; (b) Input Constraints from validate_input; (c) Machine-Verified Tiny Examples from reference_small: (x_1 -> y_1), ..., (x_4 -> y_4). Mentally trace plan-v1 step by step on each verified tiny example!]`
  > Output `## Verdict` (`KEEP` or `REVISE`), `## Audit Notes` (Γëñ 60 words), and if `REVISE`, the full updated `## Observations` and `## Solution sketch` (prose only, NO code, strictly Γëñ `min(max(len(plan-v1), 350), 520)` words). Do NOT expand a concise working plan.
* **Expected Costs:**
  * Exactly **1 frontier call/task** (~$0.011ΓÇô$0.015 for `C-refined`; ~$0.012ΓÇô$0.016 for `F5-SpecAudit`, reusing cached `F3-spec-v1` banks on dev).
* **Risks & Mitigations:**
  1. *`KEEP` over-abstention (like `G3-refresh`):* In `C-refined`, high `KEEP` is actually an expected empirical result (confirming Huang et al. / Kamoi et al.); in `F5-SpecAudit`, requiring a brief mental trace of the 3ΓÇô4 verified tiny examples inside `## Audit Notes` forces genuine engagement with edge cases without forcing blind rewrites.
  2. *`C2-direct` plan bloat:* Enforced deterministically by rejecting/truncating any `REVISE` output exceeding the word cap (fail-closed back to `plan-v1` if schema/length check fails).
  3. *Confounding boundary-table injection with plan revision:* Keep `F5-text-pure` (revised prose plan only, NO boundary table appended to 9B) as the primary `F5-text` arm, and test the Γëñ 40-word `## Verified Boundary Checks` footer only if `F5-text-pure` shows zero regressionsΓÇöcleanly separating *planner conditioning* from *9B prompt conditioning*.

---

### Mechanism 3: `F5-JointMed+Check` (Matched-Effort `medium` Joint Plan + Spec Authoring with Pre-Coding Self-Consistency Verification)

* **Literature Basis:** Directly resolves the confounded FG4 offline study ([04_JOINT_ECONOMY.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/04_JOINT_ECONOMY.md)) + Clover consistency checking (SAIV 2024) + COPE cost-efficiency (TMLR 2026).
* **Core Idea:** Re-test single-call joint plan+spec authoring **without FG4's two fatal confounds** (`effort=low` and the 300-word cap that broke `abc398_g`, `arc191_d`, and `arc192_e`): run `F5-joint-med-v1` at **`reasoning_effort=medium`** with a **550-word plan budget** (plus relaxed `max_completion_tokens=8000` so hard reasoning is never truncated). Add a zero-API **PlanΓÇôSpec Consistency Check**: require the joint response to also emit a 3ΓÇô4 line `## Plan Trace Claims` section (3ΓÇô4 tiny inputs + the outputs predicted by hand-tracing `## Solution sketch`). Locally run `compile_f3_bank` and verify every claimed `(inp, claimed_out)` against `validate_input`, `reference_small`, and `check_postconditions`! Any contradiction flags a broken plan *before* 9B runs and triggers Γëñ 1 targeted plan repair call.
* **Information Flow:**
  ```text
  [Statement] ΓöÇΓöÇΓû║ Call 1: F5-joint-med-v1 (effort=medium, max_tokens=8000)
                  Emits: ## Observations, ## Solution sketch (Γëñ550w),
                         ## Plan Trace Claims (3-4 tiny input->output pairs),
                         ## Properties (POST-1..k), ## Module (F3-spec-v1)
                                       Γöé
                                       Γû╝ (0 API, throwaway Docker)
                  compile_f3_bank + verify Plan Trace Claims vs reference_small & POST-k
                                       Γöé
                    ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓö┤ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ
                    Γû╝ (ALL CONSISTENT)                    Γû╝ (CONTRADICTION!)
            Deliver joint plan to 9B             Call 2: F5-plan-revise-v1 (med)
            + cache bank for F3-A4               with exact counterexample
            (1 total call = -20 to -27% cold!)   (fixes plan before Turn 0!)
  ```
* **Expected Costs:**
  * **1 call/task** on ~85ΓÇô90% of tasks (~$0.019ΓÇô$0.024 cold vs. $0.0305 separate medium `plan-v1` + low `F3-spec-v1` on the 12-task cohort ΓåÆ **ΓêÆ20% to ΓêÆ30% cold cost** while preserving medium reasoning!).
  * Only **12ΓÇô15 paid calls** to re-run the exact 12-task `04_JOINT_ECONOMY.md` cohort (directly testing whether `abc398_g`, `arc191_d`, and `arc192_e` recover!) + live 9B synthesis parity check against `C`.
* **Risks & Mitigations:**
  1. *Correlated misreading in a single call:* If the frontier misreads the statement once, both `Solution sketch` and `reference_small` could agree on the wrong reading (mitigated by strict admission against public examples, which already caught 0/46 false alarms in `F4-joint-v1`).
  2. *Reasoning token blowup at `effort=medium` + code generation:* Combining medium reasoning with 110 lines of Python spec could occasionally increase reasoning tokens over `plan-v1` alone on easy tasks. *Mitigation:* Measure exact token/USD delta on the 12-task matched cohort before touching fresh validation.
  3. *Live 9B parity unverified offline:* Unlike FG4, we **must** run live `qwen3.5:9b` trajectories on the 12 tasks (0 API cost, local GPU only!) to verify joint plans actually match or beat `plan-v1` in live synthesis.

---

### Mechanism 4: `F5-HybridSelective` (Selective Pre-Coding Plan Verification + Frozen `F3-A4` Post-Pass Gate)

* **Literature Basis:** COPE selective routing (TMLR 2026) + Gandhi et al. pipeline routing (EMNLP 2025) + FG3ΓÇôFG4 `F3-A4` evidence.
* **Core Idea:** Do not spend extra pre-coding verification calls on easy tasks where `plan-v1` already succeeds ~95ΓÇô100% of the time. Use **zero-hidden-data pre-coding risk signals** observable right after `plan-v1` finishesΓÇöspecifically:
  $$\text{Activate } \texttt{F5-PlanCheck} \iff (\text{plan\_reasoning\_tokens} \ge 300) \;\lor\; (\text{plan\_words} \ge 550)$$
  *(Note: on the 12-task cohort in [04_JOINT_ECONOMY.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/04_JOINT_ECONOMY.md#L56-L70), this exact threshold cleanly isolates the hard-reasoning tasks `abc398_g` [1,816 reas / 931w], `arc191_d` [4,541 reas / 1,421w], `arc192_e` [708 reas / 593w], plus `abc391_d` [642w] and `abc394_f` [585w]ΓÇöfiltering out easy tasks like `abc397_b` [0 reas / 380w] and `abc399_b` [0 reas / 339w]!)*
* **Information Flow:**
  1. Author `plan-v1` (or `F5-JointMed` if Mechanism 3 passes screen).
  2. If risk trigger fires (~30ΓÇô40% of mixed tasks): author/load `F3-spec-v1` upfront and run **Mechanism 1 (`F5-PlanCheck`)** (plus optional **compression directive** if `plan_words > 700` to prevent 9B 4,096-token truncation!).
  3. Run frozen-v6 9B; at first authoritative public pass, run **frozen `F3-A4`** reusing the exact cached spec bank ($0 extra spec authoring cost!).
* **Expected Costs:**
  * Amortized across a mixed task pool: adds `F5-PlanCheck` (~$0.012) on only ~30ΓÇô40% of tasks ΓåÆ **+$0.004/task cold** (or **+$0.0013/attempt** 3-seed amortized), while reusing the exact same spec bank for `F3-A4`.
* **Risks & Mitigations:** Risk of under-triggering on a concise-but-wrong plan (e.g., `abc383_d` had 145 reasoning tokens and 469 words). Mitigation: test Mechanism 1 *unconditionally* on the dev screen first to measure true recall across all plan sizes, then simulate selective thresholds offline at $0 API cost before deploying on validation.

---

### Concrete Budget Allocation Plan for Tonight (Fits Safely Inside 129 Paid Requests)

To keep FG5 disciplined, pre-registered, and well inside the **129-request cap**, allocate calls in three gated stages (reusing cached `plan-v1` and `F3-spec-v1` banks on consumed dev tasks wherever possible!):

| Stage | Experiment & Cohort | Arms & Call Breakdown | Paid Calls | Cumulative |
|---|---|---|---:|---:|
| **Stage 0 (0 API)** | Offline audit of existing dev/validation C-failing plans + zero-API `plan-v1` defect taxonomy | Categorize consumed C failures into `PLAN_MATH`, `PLAN_EDGE/AMBIGUITY`, `9B_OVERFLOW`, `9B_CODING_BUG` (no holdout/unconsumed tasks!) | **0** | 0 |
| **Stage 1 (Dev Screen ΓÇö Consumed Tasks)** | **16 failure-enriched hard/medium tasks** (already have cached `plan-v1` + `F3-spec-v1` on disk! Include `abc398_g`, `arc191_d`, `arc192_e`, `abc394_f`, `abc391_d`, `abc389_g`, `arc194_c`, plus 4 C-pass safety tasks incl. `abc383_d`, `abc385_e`) | ΓÇó `C-refined`: 16 calls<br>ΓÇó `F5-SpecAudit` (`F5-text`): 16 calls<br>ΓÇó `F5-PlanCheck` (`F5-exec`): 16 model calls + ~5ΓÇô7 revision calls = **22 calls**<br>ΓÇó `F5-JointMed+Check` (12-task `04_JOINT_ECONOMY` cohort): 12 joint + ~2 repair = **14 calls** | **68** | 68 |
| **Stage 2 (Fresh Pre-Registered Validation)** | **6ΓÇô8 outcome-blind unreserved fresh hard/medium tasks ├ù 3 seeds** (ONLY top 1ΓÇô2 dev survivors + `C` + `C-refined` + `F3-A4`) | ΓÇó Fresh `plan-v1` (or `F5-JointMed`): 7 calls<br>ΓÇó Fresh `F3-spec-v1` (shared across `F5` & `F3-A4`): 7 calls<br>ΓÇó `C-refined` control: 7 calls<br>ΓÇó Top survivor (`F5-PlanCheck` ~9 calls OR `F5-SpecAudit` 7 calls): ~9 calls<br>ΓÇó `F3-A4` reviews on triggered seeds: ~6 calls | **~36ΓÇô42** | **~104ΓÇô110** |
| **Buffer** | AST retries / infra reruns / targeted follow-up | Fail-closed safety margin under 129 cap | **~19ΓÇô25** | **Γëñ 129** |

**Pre-Registered Stop/Go Gate Between Stage 1 and Stage 2:**
* Advance `F5-PlanCheck` or `F5-SpecAudit` to Stage 2 **only if**: (1) **0 regressions** on C-pass safety states (or Γëñ 1 with net ΓëÑ +4); (2) beats **`C-refined` by ΓëÑ +3 net passes across ΓëÑ 2 tasks** on live 9B synthesis; and (3) does not increase 9B action-limit / 4,096-token truncation exits by > +2 over `C`.
* Advance `F5-JointMed+Check` **only if**: fixes both `abc398_g` and `arc191_d` offline, achieves **live 9B C-parity** (ΓëÑ C ΓêÆ 1 across the 12-task cohort), and saves **ΓëÑ 15% cold USD** vs. separate `plan-v1` + `F3-spec-v1`.
* **Honest Kill Criterion:** If `C-refined`, `F5-text`, and `F5-exec` all cluster within ┬▒1ΓÇô2 passes of `C` on Stage 1 (confirming that `plan-v1` medium is already near its ceiling and C failures are overwhelmingly 9B coding errors), **stop early, save ~40+ requests**, report the clean null result honestly, and retain frozen `F3-A4` + `G3-replan` for the 60-task benchmark.

---

## Section D: Mechanisms That Should NOT Be Tested Tonight (and Why)

1. **Full Optimized Frontier Solution as the Executable "Plan Model" (Disguised Condition B)**
   * *Why not:* Asking `gpt-6.2-sol` to implement a fast $O(N \log N)$ Python program to verify `plan-v1` (and running it on `gen_stress`) spends Condition B's entire budget (~$0.0093) to produce a working solutionΓÇöthen throws it away so 9B can fail on it. Scientifically invalidates Condition F and loses strictly to B on both accuracy and cost.
2. **Formal Theorem-Prover / Proof-Assistant Loops (`Clover`/Dafny, `AutoVerus`/`AlphaVerus`/Verus, Lean, `SpecGen`/JML, `AutoSpec`/Frama-C)**
   * *Why not:* Require 10ΓÇô50+ frontier calls per task, heavy external toolchains not in our frozen sandbox, and formal proof encodings that fail on competitive-programming combinatorics, graph DP, and game theory. Completely unviable under a 129-request total cap and offers zero path to improving 9B's Python stdin/stdout implementation.
3. **Multi-Plan Parallel Search or Best-of-$N$ Code Selection (`PlanSearch`, `S*`, `CodeT`, `MapCoder`, `Parsel` Search)**
   * *Why not:* `PlanSearch` (`pass@200`), `S*` (parallel sampling + pairwise distinguishing tournaments), and `MapCoder` consume 10ΓÇô200 frontier/coder trajectories per problem. With 129 API calls left and single-draw local GPU constraints, multi-trajectory search is dead on arrival for both development and deployment.
4. **Upfront Helper-Signature Decomposition or Dense Plan Expansion (`Parsel`, `C2-direct`, `F4-StepSpec`, Pseudocode Recipes)**
   * *Why not:* Already empirically refuted by our own `C2-direct` regressions (8/25 pilot failures from 4,096-token derivation cutoffs) and 9B's whole-file rewrite fragility. Adding rigid helper contracts or verbose step expansions actively *harms* `qwen3.5:9b`.
5. **Multi-Round Intrinsic Self-Refinement (`C-refined` ├ù 2ΓÇô3 Rounds) or Passive Prose-Only Contracts (`D`/`D2` Revival)**
   * *Why not:* Huang et al. (ICLR 2024: GPT-4 GSM8K 95.5% ΓåÆ 91.5% ΓåÆ 89.0%), Kamoi et al. (TACL 2024), our own `G3-refresh` (29/32 `KEEP`), and official `D`/`D2` establish that ungrounded self-critique loops and passive contract prose either abstain uselessly or degrade accuracy while wasting API budget. One-round `C-refined` is needed strictly as a *control*, never as a multi-round candidate.
6. **General SMT/Z3 Encoding of Competitive-Programming Plans (`Jha et al. CEGIS`)**
   * *Why not:* Translating arbitrary AtCoder problem statements (trees, strings, DP states, modular combinatorics) into Z3 formulas is far more brittle and error-prone than pure Python `reference_small` + `POST-k`, and Z3 is outside our AST-sandboxed pure-stdlib environment. Pure Python bounded execution achieves the exact CEGIS counterexample loop at 100% compile reliability.
7. **Re-Opening Local 9B Spec-Witness Loops (`F4-tdd` Variants) or Modifying Frozen Condition G**
   * *Why not:* FG4 decisively showed `qwen3.5:9b` converts only 2/18 PPHF witnesses locally and loses 5 dev rescues when escalation is delayed (`F4-tdd-esc` 24/45 vs. `F3-A4` 29/45; [05_RESULTS_RECOMMENDATION.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/05_RESULTS_RECOMMENDATION.md)). Condition G (`G3-replan`) is frozen by project scope.

---

## References (Verified Citations)

1. Aggarwal, P., Parno, B., & Welleck, S. (2025). *AlphaVerus: Bootstrapping Formally Verified Code Generation through Self-Improving Translation and Treefinement.* ICML 2025. `arXiv:2412.06176`.
2. Bairi, R., Sonwane, A., Kanade, A., Vageesh, D. C., Iyer, A., Parthasarathy, S., Rajamani, S., & Ashok, B. (2024). *CodePlan: Repository-level Coding using LLMs and Planning.* Proc. ACM Softw. Eng. (FSE 2024). `arXiv:2309.12499`.
3. Chen, B., Zhang, F., Nguyen, A., Zan, D., Lin, Z., Lou, J.-G., & Chen, W. (2023). *CodeT: Code Generation with Generated Tests.* ICLR 2023. `arXiv:2207.10397`.
4. Endres, M., Fakhoury, S., Chakraborty, S., & Lahiri, S. K. (2024). *Can Large Language Models Transform Natural Language Intent into Formal Method Postconditions?* Proc. ACM Softw. Eng. (FSE 2024), Vol. 1, pp. 1889ΓÇô1912. `arXiv:2310.01831`.
5. Fakhoury, S., Naik, A., Sakkas, G., Chakraborty, S., & Lahiri, S. K. (2024). *LLM-Based Test-Driven Interactive Code Generation: User Study and Empirical Evaluation (TiCoder).* IEEE TSE 2024. `arXiv:2404.10100` (precursor `arXiv:2208.05950`).
6. Gandhi, S., Naik, A., Xie, Y., & Rose, C. (2025). *An Empirical Study on Strong-Weak Model Collaboration for Repo-level Code Generation.* EMNLP 2025. `arXiv:2505.20182`.
7. Gou, Z., Shao, Z., Gong, Y., Shen, Y., Yang, Y., Duan, N., & Chen, W. (2024). *CRITIC: Large Language Models Can Self-Correct with Tool-Interactive Critiquing.* ICLR 2024. `arXiv:2305.11738`.
8. He, L., Chen, Z., Zhang, Z., Gao, X., & Sheng, L. (2025/2026). *PGS: Effective LLM Code Refinement via Property-Oriented and Structurally Minimal Feedback.* ICML. `arXiv:2506.18315`.
9. He, Z., Choi, Y. M., Zhang, K., Ji, J., Zhou, J., Xu, D., Bercovich, I., Zhang, A., Zeng, Y., & Li, L. (2025). *HARDTESTGEN: A High-Quality RL Verifier Generation Pipeline for LLM Algorithmic Coding (HardTests).* `arXiv:2505.24098`.
10. Huang, J., Chen, X., Mishra, S., Zheng, H. S., Yu, A. W., Song, X., & Zhou, D. (2024). *Large Language Models Cannot Self-Correct Reasoning Yet.* ICLR 2024. `arXiv:2310.01798`.
11. Islam, M. A., Ali, M. E., & Parvez, M. R. (2024). *MapCoder: Multi-Agent Code Generation for Competitive Problem Solving.* ACL 2024. `arXiv:2405.11403`.
12. Jha, S. K., Jha, S., Lincoln, P., Bastian, N. D., Velasquez, A., Ewetz, R., & Neema, S. (2023). *Neuro Symbolic Reasoning for Planning: Counterexample Guided Inductive Synthesis using Large Language Models and Satisfiability Solving.* MILCOM 2023 / `arXiv:2309.16436`.
13. Jiang, X., Dong, Y., Wang, L., Fang, Z., Shang, Q., Li, G., Jin, Z., & Jiao, W. (2024). *Self-Planning Code Generation with Large Language Models.* ACM TOSEM 2024. `arXiv:2303.06689`.
14. Kambhampati, S., Valmeekam, K., et al. (2024). *LLMs Can't Plan, But Can Help Planning in LLM-Modulo Frameworks.* ICML 2024. `arXiv:2402.01817`.
15. Kamoi, R., Zhang, Y., Zhang, N., Han, J., & Zhang, R. (2024). *When Can LLMs Actually Correct Their Own Mistakes? A Critical Survey of Self-Correction of LLMs.* TACL, Vol. 12, 2024. `arXiv:2406.01297`.
16. Lee, B., Lee, J., Kim, D., Kim, J., Park, K., Lee, D., & Shin, J. (2026). *Efficient LLM Collaboration via Planning (COPE).* TMLR 2026. `arXiv:2506.11578`.
17. Li, D., Cao, S., Cao, C., Li, X., Tan, S., Keutzer, K., Xing, J., Gonzalez, J. E., & Stoica, I. (2025). *S\*: Test Time Scaling for Code Generation.* Findings of EMNLP 2025. `arXiv:2502.14382`.
18. Liu, B., et al. (2023). *LLM+P: Empowering Large Language Models with Optimal Planning Proficiency.* `arXiv:2304.11477`.
19. Ma, L., Liu, S., Li, Y., Xie, X., & Bu, L. (2025). *SpecGen: Automated Generation of Formal Program Specifications via Large Language Models.* ICSE 2025, pp. 16ΓÇô28. `arXiv:2401.08807`.
20. Mathews, N. S., & Nagappan, M. (2024). *Test-Driven Development for Code Generation.* ASE 2024. `arXiv:2402.13521`.
21. Mu, F., Shi, L., Wang, S., Yu, Z., Zhang, B., Wang, C., Liu, S., & Wang, Q. (2024). *ClarifyGPT: Empowering LLM-based Code Generation with Intention Clarification.* Proc. ACM Softw. Eng. (FSE 2024). `arXiv:2310.10996`.
22. Ni, A., Iyer, S., Radev, D., Stoyanov, V., Yih, W.-T., Wang, S., & Lin, X. V. (2023). *LEVER: Learning to Verify Language-to-Code Generation with Execution.* ICML 2023. `arXiv:2302.08468`.
23. Ridnik, T., Kredo, D., & Friedman, I. (2024). *Code Generation with AlphaCodium: From Prompt Engineering to Flow Engineering.* `arXiv:2401.08500`.
24. Sun, C., Sheng, Y., Padon, O., & Barrett, C. (2024). *Clover: Closed-Loop Verifiable Code Generation.* SAIV 2024, LNCS, pp. 134ΓÇô155. `arXiv:2310.17807`.
25. Vikram, V., Lemieux, C., Sunshine, J., & Padhye, R. (2023/2024). *Can Large Language Models Write Good Property-Based Tests?* `arXiv:2307.04346`.
26. Wang, E., Cassano, F., Wu, C., Bai, Y., Song, W., Nath, V., Han, Z., Hendryx, S., Yue, S., & Zhang, H. (2025). *Planning In Natural Language Improves LLM Search For Code Generation (PlanSearch).* ICLR 2025. `arXiv:2409.03733`.
27. Wang, W.-T., Sun, Z.-Y., Pan, R.-W., Xiao, Y.-Y., Liang, Q.-L., & Zhang, L. (2026). *Planning-Coding Separation in LLM-Based Code Generation: An Empirical Study.* `arXiv:2611.04320`.
28. Wang, Z., Liu, S., Sun, Y., Ding, M., & Li, H. (2025). *CodeContests+: High-Quality Test Case Generation for Competitive Programming.* Findings of EMNLP 2025. `arXiv:2506.05817`.
29. Wen, C., et al. (2024). *Enchanting Program Specification Synthesis by Large Language Models using Static Analysis and Program Verification (AutoSpec).* ASE 2024. `arXiv:2404.00762`.
30. Wu, H., Barrett, C., & Narodytska, N. (2024). *Lemur: Integrating Large Language Models in Automated Program Verification.* ICLR 2024. `arXiv:2310.04870`.
31. Yang, C., Li, X., Misu, M. R. H., Yao, J., Cui, W., Gong, Y., Hawblitzel, C., Lahiri, S., Lorch, J. R., Lu, S., Yang, F., Zhou, Z., & Lu, S. (2025). *AutoVerus: Automated Proof Generation for Rust Code.* OOPSLA 2025. `arXiv:2409.13082`.
32. Zelikman, E., Huang, Q., Poesia, G., Goodman, N. D., & Haber, N. (2023). *Parsel: Algorithmic Reasoning with Language Models by Composing Decompositions.* NeurIPS 2023. `arXiv:2212.10561`.
33. Zhang, K., Wang, D., Xia, J., Wang, W. Y., & Li, L. (2023). *ALGO: Synthesizing Algorithmic Programs with LLM-Generated Oracle Verifiers.* NeurIPS 2023. `arXiv:2305.14591`.
34. *AutoCode: LLMs as Problem Setters for Competitive Programming.* (2025). `arXiv:2510.12803` *(full author list: unverified)*.

**Project Documents Referenced:** [F3_DESIGN.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg3/F3_DESIGN.md), [03_RESULTS_FG3.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg3/03_RESULTS_FG3.md), [04_JOINT_ECONOMY.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/04_JOINT_ECONOMY.md), [05_RESULTS_RECOMMENDATION.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/05_RESULTS_RECOMMENDATION.md), [06_SPEC_REASONING_FOR_F_AND_H.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/06_SPEC_REASONING_FOR_F_AND_H.md), [2026-12-09_gemini_f_designs.md](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/agent_reports/2026-12-09_gemini_f_designs.md), [f3_specs.py](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/f3_specs.py), [f4_joint.py](file:///E:/VS%20Code%20Projects/CSC2108Project/Automated-Reasoning/fg/f4_joint.py).
