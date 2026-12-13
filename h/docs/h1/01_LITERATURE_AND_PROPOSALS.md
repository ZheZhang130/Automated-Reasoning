# Literature Review, Independent Proposals, and Architectural Selection

## 1. Verified External Literature Synthesis

Literature work combined live web bibliographic verification (Gemini Neon) with an independent skeptical literature review by GPT-6.2 Astra. We strictly distinguish peer-reviewed papers, preprints/workshops, and open-source artifacts; reported external gains are never assumed to transfer automatically to `(qwen3.5:9b Q4_K_M, gpt-6.2-sol)` on AtCoder competitive programming.

### Peer-Reviewed Research

| Citation | Venue / Status | Core Mechanism | Actionable Lesson & Fit for H |
|---|---|---|---|
| Dekoninck, Baader & Vechev, *A Unified Approach to Routing and Cascading for LLMs* (`proceedings.mlr.press/v267/dekoninck25a.html`, `arXiv:2410.10347`) | ICML 2025 (Peer-reviewed) | Formal optimality unifying upfront routing and sequential cascading (**cascade routing**) governed by quality estimators and marginal cost. | Directly motivates local-first cascade routing and shows that the **acceptance quality estimator** (catching false accepts) is the primary bottleneck. |
| Chen, Zhu, Dolan-Gavitt, Shafique & Garg, *Model Cascading for Code* (`ieeexplore.ieee.org/abstract/document/11227916`, `arXiv:2405.15842v2`) | IJCNN 2025 (Peer-reviewed) | Black-box code cascading using functional execution / self-generated tests instead of text perplexity; ~26% avg cost reduction on studied benchmarks. | Confirms execution signals beat raw text uncertainty for code, while highlighting that self-testing on stdin/stdout contest problems faces input-validity and correlated-bug limits. |
| Zhu, Liu, He, Ren, Liu, Pan & Zhang, *AdaCoder: An Adaptive Planning and Multi-Agent Framework for Function-Level Code Generation* (`ieeexplore.ieee.org/abstract/document/11298487`, `arXiv:2504.04220`) | IEEE TSE 2026 (Peer-reviewed) | Two-phase flow: Phase 1 attempts direct code generation + script testing **without planning**; Phase 2 invokes planning/debugging only on failure. | Directly explains why our Condition C's mandatory upfront `plan-v1` tax wastes `$0.00951`/attempt on locally solvable tasks; supports dropping unconditional upfront planning. |
| Chen, Zaharia & Zou, *FrugalGPT* (`lingjiaochen.com/papers/2024_FrugalGPT_TMLR.pdf`) | TMLR 2024 (Peer-reviewed) | Ordered cascades with learned answer scoring. | Warns against fitting both a complex scorer and cascade policy on small datasets (our 60 historical tasks); favors simple frozen thresholds evaluated on disjoint cohorts. |
| Ong et al., *RouteLLM* (`arXiv:2406.18665`) | ICLR 2025 (Peer-reviewed) | Preference-trained upfront strong/weak router. | Needs substantial paired training data; exact-judge competitive-programming edge bugs differ sharply from chat preferences. |
| Ding et al., *Hybrid LLM* (ICLR 2024) | ICLR 2024 (Peer-reviewed) | Difficulty-predicted upfront routing at configurable quality target. | Static prefilter can reduce local GPU waste on hard tasks, but compact hard statements limit static accuracy; better suited as an optional compute ablation than an acceptance gate. |
| Aggarwal, Madaan et al., *AutoMix* (`arXiv:2310.12963`) | NeurIPS 2024 (Peer-reviewed) | Small-model few-shot self-verification + POMDP router handling noisy verifiers. | Highlights that weak-model self-verification is miscalibrated and must be measured against false-accept risk rather than trusted blindly. |
| Chen et al., *CodeT* (`arXiv:2207.10397`) | ICLR 2023 (Peer-reviewed) | Generates multiple programs and tests; selects via dual execution agreement. | Disagreement between independent samples is informative, but generating multiple samples on a serial local GPU can exceed B's entire wall latency (`12 s`). |
| Zhang et al., *ALGO* (NeurIPS 2023) | NeurIPS 2023 (Peer-reviewed) | Exhaustive small-instance brute-force reference oracle for algorithmic programs. | Useful conceptually for small-input semantic errors, but weak 9B models struggle to write valid oracles on hard problems and tiny oracles miss large-$N$ TLE bugs. |
| Li et al., *S\*: Test Time Scaling for Code Generation* (Findings of EMNLP 2025) | EMNLP 2025 Findings (Peer-reviewed) | Distinguishing-input generation and execution-grounded selection on LiveCodeBench. | Strong domain match, but multi-sample inference overhead works against cold latency and GPU ceilings here. |
| Hadhoud et al., *Idea First, Code Later* (Findings of ACL 2026) | ACL 2026 Findings (Peer-reviewed) | Shows even gold algorithmic editorials leave substantial implementation failures in weaker coders. | Mirrors our FG5 plan audit (`42/43` plans sound, `0/59` C failures due to plan defects): the frontier should own hard implementations directly rather than only emitting prose plans. |
| Chen et al., *PairCoder* (Findings of ACL 2026) | ACL 2026 Findings (Peer-reviewed) | Role switching / ownership transfer after repeated errors. | Motivated testing code ownership transfer (`T`), which we empirically priced and falsified against clean Guarded-B. |
| Ni et al., *LEVER* (ICML 2023); Muennighoff et al., *s1* (EMNLP 2025); Leviathan et al., *Speculative Decoding* (ICML 2023) | Peer-reviewed | Execution-trained verifiers; thinking budget forcing; token-level speculative decoding. | LEVER requires a large training corpus; speculative decoding requires token-level serving access incompatible with our black-box API seam. |

### Preprints, Workshops & Open-Source References

- **Son, Yoon, Tang, Wang, Wolf & Bogunovic, *SWE-Router: Routing in Multi-turn Agentic Software Engineering Tasks* (`arXiv:2607.00053`, June 2026; 5th DL4C Workshop at ICML 2026):** Proves a Bayes-error floor for prompt-only static routers on multi-turn coding tasks and routes temporally using partial execution trajectories. Directly motivates our bounded early-trajectory local probe with immediate escalation on observable signals (token length, truncation, repair, public failure, deadline).
- **Hu et al., *RouterBench* (`arXiv:2403.12031`, 2024):** Establishes exact paired cost–outcome offline evaluation matrices.
- **Ridnik, Kredo & Friedman, *AlphaCodium* (`arXiv:2401.08500`, Jan 2024):** Flow engineering and generated edge/stress tests for competitive programming; its pass@5 metric cannot substitute for single-file hidden selection, but its stress-test motivation informs our H2 TLE-veto hypothesis.
- Open-source references inspected conceptually (not installed): `eth-sri/cascade-routing`, `Codium-ai/AlphaCodium`, `microsoft/CodeT`, `withmartian/routerbench`, `lm-sys/RouteLLM`.

## 2. Independent Architecture Proposals (Unanchored GPT-6.2 Astra)

Prior to seeing Neon's preferences, GPT-6.2 Astra conducted an independent audit of A–G and proposed four distinct architectures (saved in `<H1_STUDY_ROOT>/work/astra-research/architecture_proposals.md`):

| Proposal | Philosophy | Historical Replay (4E/8M/8H Monday Mix) | Key Strength / Risk |
|---|---|---|---|
| **`R` (Bounded Local Cascade → Clean B)** | Pure local-frontier collaboration; zero upfront plan. Qwen gets `≤3` actions / `≤45 s`, escalates immediately on 1st reply `>512` tokens, truncation, format error, public fail, or repair; clean frozen B takeover otherwise. | `$0.01154` vs `$0.01322` (`-12.7%` std; `-14.6%` cached); `70/70` (`100%`) archived accepts across 27 tasks; `0` B-relative losses. | Cleanest collaboration attribution; limited by the `22.0%` A-vs-official-B dollar-weighted oracle ceiling because hard tasks represent `65%` of B spend. |
| **`P` (`R` + Guarded Frontier Early Stop)** | Combines `R` with host-enforced terminal stop on escalated B immediately after Action 2 when the first authoritative public check passes cleanly (2 `stop` calls aligned with 2 actions, Turn 1 `≤1,024` tokens, exact judged bytes). | `$0.00982` vs `$0.01322` (`-25.7%` std; `-22.4%` cached); `160/160` byte-identical to final B; saves `-10.6%` std / `-11.7%` cached over `B-Guard`. | Strongest practical cost–accuracy Pareto point; requires reporting `B-Guard` ablation honestly so frontier-termination savings are not misattributed to local collaboration. |
| **`V` (Broader Local + Independent Local Oracle & Stress Probe)** | `6` actions / `1` repair / `90 s` local + fresh local Qwen call generating brute-force reference, validator, tiny generator, and near-limit probe (`$0` API). | `$0.01158` scenario (`-12.4%`) assuming `80%` dollar retention and `0` wrong accepts. | Must retain `>81.8%` of correct B-dollar mass with zero wrong accepts just to beat `R`; Qwen 9B oracles are weakest exactly where PPHF sits (M/H); high engineering complexity. |
| **`T` (Selective Low-Effort Frontier Code Audit & Ownership Transfer)** | `R`-tier accepts for `$0`; borderline local public passes (`≤6` act / `90 s`) go to one low-effort `gpt-6.2-sol` audit (`KEEP` / `REPLACE` / `ABSTAIN` → clean B). | `$0.01103` scenario (`-16.6%`) assuming `$0.0045` audit cost and `75%` B avoidance. | Tight break-even vs `B-Guard` medium; bloated local code inflates audit input tokens; false `KEEP` risks hidden regressions. |

Gemini Neon also proposed two additional axes for scrutiny:
- **`R30` / `H-R-Clean30` (Time-bounded local cascade from Sol's offline analysis):** Accept local public passes within `30 s` (`-19.7%` historical Monday replay, `-1.4 pp` pass@1) — directly tests whether the `512`-token guard is genuinely needed beyond wall time.
- **`D-Esc` (Host-driven 1-shot-first frontier coder replacing B's shell loop):** Potentially cuts Turn 1–2 overhead on hard tasks, but alters frontier scaffolding and cannot be reconstructed from Monday's frozen B logs.

## 3. Focused Strategic Critique (Claude Opus 5.5) & Final H1 Shortlist Decision

One focused review with Claude Opus 5.5 (using a compact evidence pack; zero raw log ingestion) sharpened the H1 selection and methodology:

1. **Accept the 22% dollar-weighted routing ceiling as a core scientific finding:** Hard tasks represent `65%` of Monday's B dollar spend (`8 × $0.02165`), where Qwen 9B rarely succeeds. Savings beyond ~15–20% require streamlining frontier execution, not just routing.
2. **Build `H-R` (reference) and `H-P` (main contender); evaluate `H-R30`, `H-R-Clean30`, `H-R-Strict`, and `H-P-Skip` as pre-registered offline cuts on the same trajectories.**
3. **Kill `V` and `D-Esc` immediately for Monday:** `V` fails the risk/complexity/retention bar; `D-Esc` confounds collaboration with harness redesign and would require an unavailable 5th Monday arm.
4. **Defer `T` to a tiny bounded cost-only probe (`≤15` requests) and kill if one audit exceeds ~40% of `B-Guard` medium cost.** (We executed a 6-request live probe in H1: mean audit cost was `$0.00604` = **87%** of `H-P`'s Guarded-B cost `$0.00692`, with `1` false `KEEP` — empirically killing `T`.)
5. **Mandatory attribution & integrity safeguards adopted in H1:**
   - Report both `H-P` vs frozen `B` (headline) AND `H-P` vs `B-Guard` (pure local collaboration increment).
   - Report both undiscounted standard USD (`$2/M` in, `$10/M` out) AND project cached-input USD (`$0.10/M` cached in) AND conservative ledger USD.
   - Verify frozen `B` log reconstructability so `B-Guard` is a free exact ablation on Monday (verified: `199/199` archived guarded cells matched final submission hashes).
   - Test `H-R`'s acceptance precision prospectively on **disjoint consumed tasks** (`$0` API Phase 1) with pre-registered kill criteria BEFORE any threshold changes.

### What Condition H Retains, Adapts, and Rejects from A–G

- **Retained:** Frozen-v6 local coding engine, authoritative hash-matched public judge binding, fail-closed atomic API ledger accounting, write-once response caching, clean workspace/sandbox isolation, and offline hidden scoring separation.
- **Adapted:** Bounded early-trajectory local control (replacing unbounded 20-action/600 s local attempts) and host-owned guarded termination on verified clean frontier public passes.
- **Rejected:** Mandatory upfront `plan-v1` (Condition C/F/G — wastes `75–90%` of B's cost on locally solvable tasks), statement-only contracts (D), single-failure prose diagnosis/replan (E/G — dominated by direct B takeover on both cold cost and accuracy), and universal frontier spec authoring (F — low trigger yield and high cold cost).
