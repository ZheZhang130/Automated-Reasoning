# FG2: feedback-driven plan augmentation (follow-up session, 2026-12-02)

Base: `feat/csc2108-fg-exploration` @ `c8361f5` (overnight F/G exploration; read `fg/docs/03_RESULTS.md` first).
Branch: `feat/csc2108-fg2-augmentation` (worktree `ar-fg2`). Study root: `E:\CSC2108Local\fg2-study`
(bundles, judge, plans and `guidance/final-plans` copied byte-identically from `fg-study`; the overnight frontier
artifacts are under `reference/fg-artifacts/`, read-only). The overnight study root `E:\CSC2108Local\fg-study`, the
official `final-study` and all A–E / enhanced D/E artifacts are **read-only**.

## 1. Framing

F and G are both **feedback-driven plan augmentation**: start from the frontier C plan (`plan-v1`), let the local
agent implement, generate feedback, then a frontier call that may **RETAIN** (keep algorithm, sharpen implementation
guidance), **REVISE** (change part of the plan) or **REPLACE** (new strategy), after which the local agent
implements the augmented plan and re-checks.

| | F2: specification-driven | G2: diagnosis-driven |
| --- | --- | --- |
| Feedback source | statement-only executable behavioural specs (postconditions, metamorphic relations, bounded stress; a *labelled* bounded oracle variant) run by the harness on the candidate | ordinary execution evidence: public-test failures, crashes, timeouts, the agent's own run output |
| Frontier input at augmentation | plan + candidate code + **violated properties + minimized counterexamples** | plan + candidate code + **structured execution evidence** |
| Natural trigger | candidate passes public tests (where G is blind) | first qualifying public failure (strict E trigger + judged code hash) |
| Claim boundary | finite executable checks, never proofs | natural-language diagnosis, no executable spec |

They must stay distinguishable: no shared mechanism that silently mixes both feedback sources. A hybrid ("H") is
future work and, if built at all, is labelled separately.

## 2. Hypotheses

* **H-F1 (conversion).** Frontier interpretation of spec violations (F2-replan) converts detected defects into
  repairs more often than delivering the witness to the local agent alone (overnight F-property: 1/8).
* **H-F2 (evidence form).** Violated property + counterexample is more useful to the frontier than the isolated
  failing example (input, got) without the property; and both beat a feedback-blind code review at the same moment.
* **H-F3 (economics).** Lazy (author at first public pass), lean, targeted specs cut F's cost to ≤ B's cold cost per
  unseen problem without losing most detection.
* **H-G1 (grounding).** Execution-conditioned augmentation adds value beyond a feedback-blind plan refresh and beyond
  a stronger upfront plan (C2). Overnight this was not separated (refresh 5/8 ≈ replan 5/8; diagnosis 6/8).
* **H-G2 (decision quality).** With explicit defect classification (implementation vs algorithm vs incomplete
  guidance) and calibrated criteria, REVISE/REPLACE are used when warranted (overnight: 19/19 RETAIN).
* **H-G3 (safety).** Selectivity/timing rules reduce regressions on runs C would recover on its own.
* **H-C2 (control).** A stronger upfront plan (C2-refined: plan-v1 + statement-only refinement call; C2-direct: one
  call producing a concrete recipe) captures much of the G-family benefit. C2 is a **control**, not the objective.

## 3. Arms (new arms get new names; overnight arms are frozen reference configurations)

Reference (frozen, overnight): C, G-replan / G-refresh / G-diagnosis / G-sham (v2 prompts), F-property / F-oracle /
F-sham (+v2 delivery), C-R0.

New (names provisional; owners design the details):

* **F2-replan** (property mode) and **F2-oracle-replan** (labelled bounded oracle) — Gemini-F.
* **F2-example** (counterexample without property text), **F2-blind** (frontier code review at the same trigger, no
  check evidence), **F2-sham** (content-free note at the same trigger) — controls, Gemini-F.
* **G2-replan** (structured evidence, defect classification, calibrated decisions), **G2-refresh** (same trigger, no
  failure evidence), optional **G2-diagnosis**, **G2-sham** — Gemini-G.
* **C2-refined**, **C2-direct** — upfront controls, Gemini-G. **C2+G2** (G2 on C2's failures) if budget permits.
* **Matched-state cross arms** (to separate feedback quality from intervention reach/timing): F2-at-fail (specs run
  on a public-failing candidate; violations fed to the same augmentation call) on G-trigger states, and G2 at F's
  trigger states (public pass, so G evidence is only "passes public") — decided after first results.

## 4. Protocol

* Host: project Ollama **0.40.19**, `qwen3.5:9b` digest `56671c2a…3c90`, frozen-v6 agent, budgets 20 actions /
  3 repair groups / 600 s. Determinism is re-checked first (`det3` = overnight `det2` states). If det3 reproduces
  det2 exactly, overnight live-host-C runs are valid matched baselines on this build.
* Pairing: every arm paired with live host C on the same (task, seed); trigger hash + response-prefix equality checked.
* Development states: overnight G cohort (8 C-failing + 3 C-passing safety) and F cohort (8 PPHF + 5 safety), plus
  new states where useful. **Safety states are mandatory for every new arm.**
* Judge artifacts: abc388_d (valid output > 1 MiB judge cap) and abc392_f (2 hidden inputs violate constraints) are
  excluded from development and reported as a separately labelled sensitivity note; the original benchmark is unchanged.
* Pilot: if budget permits, a fresh outcome-blind pilot on previously unused tasks (pre-screened for judge
  artifacts), with arms fixed **before** seeing outcomes; tasks used for tuning are kept out of any formal benchmark.
* Isolation: hidden tests, expected outputs, reference programs and research-agent knowledge never enter
  experimental inference. Prompts are task-generic. Experimental guidance comes only from the designated frontier
  API (`gpt-6.2-sol`, via the fg2 ledger). Check code never enters the agent workspace.
* GPU: sequential, one coordinator (the lead). Research agents do not run GPU inference.

## 5. Budget

* Paid API: ledger profile `fg2` (`CSC2108_LEDGER_PROFILE=fg2`), `E:\CSC2108Local\fg2-study\api-ledger-fg2.json`,
  **150 requests / $15 conservative** (user-approved 2026-12-02; target ≤ ~120). Only the lead spends it.
* Agents: Gemini Neon owns F2 (worktree `ar-fg2-f`) and G2+C2 (worktree `ar-fg2-g`), concurrently. Codex
  `gpt-6.2-sol` audits twice (pre-spend design/implementation audit; final integrity/claims audit).

## 6. Amendments

(timestamped, appended below)

* **A1 (2026-12-02 11:18 local).** Host unchanged: project Ollama 0.40.19, `qwen3.5:9b` digest `56671c2a…3c90`.
  `det3` (the overnight `det2` states, abc399_b@2108 and abc391_d@2108, live C) reproduces `det2` exactly: 20/20 and
  4/4 Ollama responses identical, submissions byte-identical. Overnight live-host-C runs are therefore valid matched
  baselines for this session; they are reused rather than re-run.
* **A2 (2026-12-02 11:40 local). Fresh pilot cohort** (`fg.pilot_fg2`, `fg2-study/plans/pilot-cohort.json`), selected
  before any outcome was seen: test5 eligible pool minus the 16 val16 tasks and their 8 listed replacements; order
  sha256(2108:'fg2-pilot':difficulty:task_id); first 2 easy / 3 medium / 5 hard; pre-screen on hidden-output size
  only (none skipped). Tasks: abc384_b, abc376_a (easy); abc383_d, abc379_c, abc376_c (medium); abc380_g, abc385_e,
  arc186_a, abc380_f, abc382_f (hard). These are consumed: exclude them from any later formal benchmark (this leaves
  7 unused eligible medium tasks in test5). plan-v1 for each was authored through the fg2 ledger with the official
  prompt and settings (`fg.author_plans`; 10 requests, $0.097). Live C census `pc`: 10 tasks × seeds 2108–2110.
  Pilot arms will be fixed in a later amendment before any pilot intervention runs.
* **A3 (2026-12-02 ~13:30 local). Pilot C census result; Codex pre-audit; dev stage started.**
  * `pc` (live C, 10 pilot tasks × seeds 2108–2110): 25/30 hidden pass. C failures: abc376_c@2110, abc379_c@2108,
    abc379_c@2109, abc380_f@2108, abc380_g@2110. **No run passed public and failed hidden (0/30)**, so F's natural
    trigger reaches no failing pilot state; pilot F is therefore a false-alarm/cost test plus matched-state arms.
  * Codex pre-spend audit (`agent_reports/2026-12-02_codex_preaudit.md`). Applied now by the lead: the ledger's input
    bound is a byte-based upper bound rounded up, only `completed` rows release their reservation, and the API model
    is pinned to `gpt-6.2-sol`. Delegated to Gemini: G2 cache binding to full messages + response digest, defer/multi2
    invariants, in-sample tuning disclosure and refresh/replan framing statement; F2 v2 prompt parity with G2 (in
    progress), then F-side fixes (legacy dispatcher for frozen F arms, pilot plan path, public-pass byte binding,
    full-message cache binding).
  * Development batch `g2a` (dev states: 8 C-failing + 3 C-self-recovering; arms G2-replan, G2-refresh, G2-sham,
    C2-direct, C2-refined; strict trigger only) started before the G2 cache fix: it makes fresh requests only
    (G2-refresh may replay its own per-task artifact across the two abc399_b seeds, which is the intended reuse).
    Results on these states are **in-sample** for G2's prompt design (rules were written after studying them).
  * Pilot intervention arms, eligibility, safety denominators and thresholds will be frozen in A4 **before** any
    pilot intervention run.
* **A4 (2026-12-02 12:55 local). Code-version incident in `g2a`; runner worktree policy.** `fg batch` starts a fresh
  process per run, so merges into the live `ar-fg2` worktree took effect mid-batch. Runs started before 12:22:47 used
  commit `8234729`-era G2/C2 code; later runs used the pre-audit-fix code (`df737a1`, then `0cb0891`+). The frozen v1
  G2/C2 prompts and delivery templates are byte-identical across these versions (verified by their sha256 tests);
  what changed is the DATA-boundary nonce (random → content-derived), cache binding and record fields. Two runs
  (`arc196_a@2110` C2-direct and C2-refined) started inside the 25 s window between `df737a1` and the legacy-artifact
  fix `0cb0891` and failed at setup (`infra_error`, no agent action, no API call); they are moved to
  `runs/g2a/_infra_failed/` and re-run with identical specs. **From now on every batch runs from the pinned, detached
  worktree `ar-fg2-run`, updated only between batches; the commit is logged per batch.** Fresh analysis tooling
  (`fg.analyze_fg2`, `fg.report_fg2`, `fg.economics_fg2`, `fg.export_fg2`) merged at `3169c29`.
* **A5 (2026-12-02 ~15:10 local; committed at `503f115`, 16:08:26 EST). Budget raise; dev results so far; PILOT FREEZE (before any pilot intervention coding run).**
  * The user approved raising the fg2 ledger to **250 requests / $25 conservative** (recorded in the ledger's
    `cap_changes`, 21:04:18Z). Pilot `C2-direct` statement-only plans were authored at 21:06:14Z before the Git freeze
    commit (`503f115`, 16:08:26 EST); all pilot intervention **coding runs** started after `503f115` (`pg` 22:19:34Z,
    `pc2` 23:18:28Z, `pf` 23:55:29Z). At freeze time: 95 requests, $1.10 standard.
  * Dev results already seen (in-sample, development only): `g2a` G2-replan 5/8 rescues, 0/3 regressions; G2-refresh
    5/8, 1/3; G2-sham 0/8, 1/3; C2-direct 2/8, 0/3; C2-refined 3/8, 1/3; every G2-replan decision RETAIN.
    `f2s1` (8 property-firing PPHF + 5 safety): F2-replan 6/8, F2-example 7/8, F2-blind (gate-fail moment) 6/8,
    F2-oracle-replan 7/9, F2-sham 0/8 (overnight F-property 1/8 on the same states); 0 regressions, 0/5 false alarms.
  * New arm **F2-blind-pass**: the frontier audits plan + code at the FIRST authoritative public pass with no gate and
    no evidence (F2-blind-v2 prompt; the deployable counterpart of F2-blind). It tests whether the spec gate's value
    is selection (when to call the frontier) rather than evidence content.
  * Remaining dev batches: `f2af` (F2-at-fail vs F2-at-fail-public on the 11 G dev states; the matched F-vs-G
    evidence comparison; G2-replan already run on the same states) and `f2bp` (F2-blind-pass on the 13 F dev states).
  * **Pilot freeze.** Prompts frozen at their current hashes (G2-*-v1, C2-direct-v1, F2-*-v2, F2-spec-prop-v1);
    runner commit logged in `ops-logs/chains.log`. Pilot = the 10 A2 tasks × seeds 2108–2110 (30 states). Eligibility
    is determined only from live-C **public** trajectories (`pc`), never hidden outcomes:
    * `pg`: **G2-replan, G2-refresh, G2-sham** (strict trigger) on the 15 states whose live-C trajectory contains a
      public failure (abc376_c@2108/2110, abc379_c@2108/2109/2110, abc380_f@2108, abc380_g@2109/2110,
      abc382_f@2108/2109, abc383_d@2108/2109/2110, arc186_a@2108/2110). States without a public failure are C by
      construction (verified on dev: 0 non-triggered reproduction flags) and are counted as C.
    * `pc2`: **C2-direct** on all 30 states (10 statement-only C2-direct plans authored at freeze time).
    * `pf`: **F2-replan** (lean lazy statement-only property spec, effort low, authored at a task's first public pass,
      reused across seeds) and **F2-blind-pass** on the 25 states whose live-C trajectory reaches a public pass; the
      5 states without one are C by construction.
    * Endpoints (descriptive; no significance claims at n=5 C failures): rescues among the 5 C-failing states;
      regressions among C-passing states (G2: the 10 self-recovering trigger states; C2: 25; F2: 25); F2 gate firings
      (any firing on a hidden-passing candidate is a false alarm); frontier requests, cold and 3-seed amortized cost
      per attempt and per pass; gross and net latency. Every pilot run is reported (intention-to-treat; missing or
      failed frontier responses count as delivered-nothing runs of their arm).
    * Pre-stated reading: G2 "useful on fresh tasks" if G2-replan rescues ≥2/5 with ≤1 regression among the 10
      self-recovering states and beats G2-sham; "evidence adds value" only if G2-replan > G2-refresh on rescues
      without more regressions. C2-direct "safe" if ≤1 regression among 25. F2 "safe" if 0 false alarms; F2 cannot
      rescue on this pilot (0 PPHF states), so pilot F2 measures reach, false alarms and cost only.
    * Order: `f2af`, `f2bp`, then `pg`, `pc2`, `pf`, sequential on the GPU from the pinned worktree.
* **A6 (2026-12-02 ~17:05 local). Pause/resume; F2-at-fail bank defect.**
  * The user paused all GPU work at **16:18:19 EST, per chains.log** (chain2 killed during `f2af`, 7/22 done; the
    interrupted run is in `runs/f2af/_interrupted/` and is re-run; resume requested at 16:57:00 EST, restarted at
    16:57:11 EST). Project Ollama was stopped and restarted (same 0.40.19 build, same `qwen3.5:9b` digest); the pinned
    runner commit is unchanged (`503f115`).
  * **Defect found:** the `f2af` builder reused only existing D2 banks with lazy authoring off. 6 of its 10 tasks
    (abc389_g, abc394_e, abc399_b, arc192_e, arc196_a, abc393_f) have no bank, so their F2-at-fail runs had
    `bank_telemetry.status = missing_bank`, no gate run and no spec evidence — i.e. they are F2-at-fail-public runs
    under another label. Those F2-at-fail runs are **invalid as a contrast** and excluded (2 had already run:
    abc399_b@2108, arc192_e@2108). `f2af` continues with only its F2-at-fail-public runs plus the F2-at-fail runs on
    the 3 banked tasks (`plans/f2af-rest.specs.json`).
  * **New batch `f2afl`:** F2-at-fail on all 11 G dev states with the lean statement-only property spec
    (`F2-spec-prop-v1`, low effort) authored lazily at the trigger and reused across seeds — the same spec recipe as
    the pilot. The primary matched contrast is `f2afl` F2-at-fail vs `f2af` F2-at-fail-public vs `g2a` G2-replan; the
    D2-bank F2-at-fail runs are a secondary reference.
  * Note: `f2af`'s states are the host-cohort `g_fail` list (incl. abc391_d@2110, abc394_f@2110), which differs from
    the `g2a` states on 2 of 8 failing states (g2a has arc190_d@2108, arc194_c@2108). F-vs-G comparisons use the
    9 overlapping states (6 failing + 3 safety); the rest are reported separately.
