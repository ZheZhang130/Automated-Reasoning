# F/G overnight study: frozen development plan (Stage 0)

Written by the lead (Claude Opus 5.5) on 2026-12-01 at about 23:30 local, **before any F/G run**. Changes after this
point are listed under *Amendments* at the end, with their time and reason.

## Environment as found

* Repository at `origin/feat/csc2108-enhanced-d-e-v2` = `7a86e53` (as briefed); `final-evaluation` = `b4d944c`. The new
  branch `feat/csc2108-fg-exploration` (worktree `ar-fg`) and Gemini's branch `feat/csc2108-fg-f-gemini` (worktree
  `ar-fg-f`) both start from `7a86e53`.
* Study root `E:\CSC2108Local\fg-study`. Bundles, judge data and the 120 official guidance artifacts were copied from
  `final-study` (the tree sha256 of the copy equals the source, `5fcc214d…`). Hashes of the original artifacts are
  recorded in `ops-logs/integrity-before.sha256`.
* **Host change:** the project Ollama is now **0.40.19**; the official study and the enhanced D/E study used 0.40.17.
  The model digest is unchanged (`56671c2a…3c90`, Q4_K_M), and so are Docker 29.4.1 and the RTX 4080 SUPER. The
  determinism of C must therefore be re-checked before official C trajectories are used as the C arm (see below).
* T3 is connected, with Antigravity (Gemini 4 Neon) and Codex (`gpt-6.2-sol`) available as delegates. Codex CLI is
  0.172.0.

## Hypotheses (development-level; no significance claims)

| ID | Hypothesis | Primary evidence |
| --- | --- | --- |
| H-F1 | A fixed statement-only D2-property gate detects residual defects in C's public-pass/hidden-fail (PPHF) candidates, with no semantic false alarms on C's hidden-passing candidates | Offline screen of all C public-pass candidates on tasks with banks; live detection at F states |
| H-F2 | Once a viable plan exists, actionable, reproducible contract feedback is repaired more often than a matched sham gate or a stress-only gate | Live F-property vs F-sham vs F-stress vs C on the fired F states: rescues and regressions |
| H-G1 | At C's first qualifying public failure, G-replan rescues more failing states than C continuation or a neutral checkpoint | G-replan vs C vs G-sham on G-fail |
| H-G2 | Feedback grounding adds value beyond another dose of planning | G-replan vs G-refresh (statement + plan only, same format) |
| H-G3 | Explicit plan revision adds value beyond evidence-grounded diagnosis | G-replan vs G-diagnosis (same packet, diagnosis headings) |
| H-S | Neither F nor G loses C-passing states | G-safety and F-safety |

## Arms

All arms are the official C run (frozen `plan-v1` artifact, `inject-v1` template, `frozen-v6` agent, official seeds and
budgets) with hooks that stay dormant until their trigger fires.

| Arm | Trigger | Content | Frontier |
| --- | --- | --- | --- |
| C | – | none (ordinary continuation) | – |
| F-property (primary F) | every authoritative public pass of a changed candidate, at most 3 deliveries | postcondition, metamorphic and in-sandbox stress checks; neutral provenance, violated POST text, witness, stderr, reproduction file in `/workspace/.verify/` | statement-only D2 bank (one upfront call per task, reused across seeds) |
| F-stress (control) | same | crash/timeout checks only, no contract semantics | same bank |
| F-sham (control) | fires exactly when F-property fires | neutral, content-free note | same bank (used only to decide firing) |
| F-oracle (optional) | same | bounded differential oracle, labelled | same bank |
| G-replan (primary G) | first qualifying public failure (official E trigger) | Diagnosis, Decision RETAIN/REVISE/REPLACE, self-contained Current plan, Implementation changes, Verification targets | one call per attempt (`G-replan-v1`) |
| G-refresh (control) | same | same headings; sees statement + plan only, with no candidate or feedback | one call per task, reused across seeds (labelled) |
| G-diagnosis (control) | same | same packet as G-replan; diagnosis headings; must not revise the plan | one call per attempt |
| G-sham (control) | same | fixed neutral review checkpoint | none |

Every G message ends with the same procedural tail (a write-only command, then a separate test command). The G
frontier wait and the F gate time are both excluded from the local clocks, and the excluded time is recorded. No
counter is reset and no budget is granted.

## Cohort (pre-registered rules in `fg/cohort.py`; selection in `plans/cohort-v1.json`)

* **G-fail (8):** arc191_a@2108, abc387_c@2108, arc191_d@2109, arc192_e@2108, abc394_f@2109, abc389_g@2108,
  arc196_a@2110, abc394_e@2109. These are one state per task, taken at the lowest seed; both medium tasks come first,
  then the hard tasks in sha256(task_id) order. The reserve, in order, is abc387_f@2108, abc390_g@2108,
  abc395_e@2109, arc190_d@2108, arc194_c@2108, abc391_g@2108.
* **G-safety (3):** abc399_b@2108, arc196_a@2108, abc394_e@2108. In each, C hit a public failure and then recovered
  to a hidden pass on its own.
* **F-fail:** all 19 C PPHF states. An offline screen with the fixed gate decides which states fire; silent states
  equal C by determinism, and the 2–3 seeds of a task often share one candidate.
* **F-safety (6):** arc195_b@2108, abc389_d@2108, arc196_a@2108, abc394_e@2108, abc390_e@2108, abc395_e@2108. These
  are C hidden passes on tasks that have a bank. The offline screen covers every C hidden pass on such tasks.

## Determinism and state equivalence

* Before relying on official C trajectories, rerun at least 4 C states live and compare the trigger candidate hash and
  the final submission hash with the official records.
* Every F/G run records its trigger candidate sha256, which must equal the official C hash at that state; a mismatch is
  reported and the run is analysed as a different state.
* If C does not reproduce on Ollama 0.40.19, the C arm is run live on every selected state, and official outcomes are
  used only for selection.

## Frontier budget (fail-closed ledger `api-ledger-fg.json`: hard caps 40 requests and $10 conservative)

Target is at most 32 requests:

* G-replan: 11 (8 fail + 3 safety)
* G-refresh: 8 (one per task)
* G-diagnosis: 8
* F API banks for the fired F tasks: about 5

Spare requests are for one G variant round or for the smoke test. Codex replay (isolated) is used only where it is
useful and is labelled; it is never pooled with API results. Development F runs use the existing statement-only
Codex-authored D2 banks (`banks/d2-codex-prior`, 33 of 35 relevant tasks). They are labelled `codex-bank`.

## Order of work and stopping rules

1. Implement and test with mocks and the scripted coder (Docker, no GPU) the runner, the ledger and G (lead), and the F
   gate (Gemini).
2. Run the C determinism check (4 states) and a G smoke on one state with the API.
3. Run G round 1 (all arms) and the F live runs on the fired states, interleaved, so neither mechanism is starved.
4. Analyse; do at most one bounded variant round per mechanism if evidence motivates it, on reserve states where
   possible.
5. If time and budget remain, run a small fresh test5 pilot. Otherwise stop at a documented development result.

Time box: GPU work stops by 07:30 local; the documentation and push follow. An avenue that is unproductive for more
than 45 minutes of engineering is parked and documented. Neither mechanism is dropped before its round-1 matched
comparison.

**What would count as promising** (descriptive, single samples): the primary arm rescues at least 2 more failing
states than the best of its controls, with no safety losses, and its process evidence (uptake, adherence) is
consistent with the mechanism.

## Amendments

### A1, 23:15: historical C is not the C arm on this host (blocker found in the determinism check)

* **Evidence.** In det1 (5 C reruns), the first Ollama request was byte-identical to the official run, but the reply
  diverged at character 862. All 5 final submissions differed from the official ones. arc191_a@2108 went from an
  official WA/action_limit to a public and hidden pass; abc399_b@2108 went from an official recovery to a failure.
  The probable cause is the Ollama 0.40.17 → 0.40.19 upgrade (same model digest).
* **Self-determinism on 0.40.19 holds.** The first request replayed twice with a fresh load gave identical output, equal
  to det1's. det2 then reran abc399_b and abc391_d: all 20 and 4 responses were identical to det1, prompt caching
  active, and the submissions identical.
* **Consequences.**
  * The C arm is **live host C** for every state; there is no imputation from official C. The official records are
    used only to choose *candidate* states.
  * A **census** batch runs live C on 22 candidate states: the 14 official G-failure tasks, 8 official PPHF tasks and
    2 official recoveries, plus the 5 det1 states. F and G states are then selected from the **host-C**
    triggers and outcomes with the same rules as the frozen cohort: one state per task; G-fail means a G trigger and
    a hidden fail; G-safety means a G trigger and a hidden pass; F-fail means a public pass and a hidden fail.
  * Every arm is paired with the live C run of the same (task, seed). The analysis reports exact trigger-candidate
    equality and the response index where the arm first diverges from live C (it must be at or after the trigger).
* The Codex design audit, which arrived independently at 23:15, flagged the same blocker.

### A2, 23:30: G prompts v2, before any G run, after the Codex design audit

* **Change.** `G-replan-v1` produced 5 sections for the agent to reconcile: diagnosis, decision, current plan,
  implementation changes and checks. `G-replan-v2` folds the implementation changes into **one numbered recipe**
  ("Plan to implement now", with (FIX)-marked steps and exact corrections), plus a Check section. The harness renders
  the decision as one fixed instruction line (`DECISION_LINE`), so the decision word is metadata, not a second plan.
  G-refresh-v2 uses the same headings. G-diagnosis-v2 keeps the diagnosis headings and is told not to write a recipe.
* **Rationale.** The audit predicted that the local model would re-emit the same faulty rewrite while trying to
  reconcile an old plan, a new plan and an edit list. Prior evidence shows that numbered recipes are transcribed.
  **v1 was never run.**
* **Audit fixes also applied.**
  * The ledger validates every row: malformed usage is charged at its bound, a malformed bound refuses.
  * The G trigger requires a present and equal judged hash.
  * The replay cache binds the provider configuration and caches only validated text, with a text hash.
  * The clock suspension starts before the packet is built.
  * Resume checks spec equality, and hidden verdicts are bound to the submission hash.
* **Not changed (disclosed).** Armed runs get a longer sandbox container lifetime (G +330 s, F +300 s); this is a
  container lifetime only, invisible unless the agent inspects processes. The batch outer timeout is 1,100 s, against
  1,000 s for the official runs.

### A3, 23:30: API allocation (after the audit)

* G-replan and G-refresh on every G-fail and G-safety state, and G-diagnosis on the G-fail states.
* About 8–10 statement-only **API** D2 banks for the live F tasks, so F has an API-backed comparison on the same
  footing as G. The Codex-prior banks are used for offline development screening only.
* Two requests are reserved for a repeat draw on one pre-declared G state, to estimate frontier draw variance.

### A4, 23:55: host cohort and repeat-draw protocol (declared before any G run)

* **Host cohort:** `fg/host_states.py` applies the A1 rules to the live C census, giving `plans/host-cohort.json`.
* **F live states:** the host-C F-fail states on which the offline screen with **API banks** fires, plus F-property on
  the host F-safety states. The first screen covered abc394_f@2108 and abc397_b@2109, which fire (semantic
  postconditions), and abc388_d@2108 and abc392_f@2108, which are silent (2 WA and 2 RE hidden failures that the bank
  does not see). The Codex-prior banks agree on every screened candidate. census2 runs C on the remaining official
  PPHF seeds to find more F states.
* **Repeat draw:** on the **first** state of `g_fail` (host order), G-replan and G-refresh are drawn a second time with a
  separate cache (`artifacts/g/api-draw2`) in batch `g1r`. This is a single extra draw per arm, not a variance
  estimate; it is reported separately and never pooled with the primary draw.

### A5, 00:45: freezing the G cohort and choosing G-safety (after census2)

* **The G-fail cohort is frozen as selected from the first census.** Census hidden verdicts were final at 00:02:44,
  and `g1.specs.json` was built at 00:03, before the first G call at 00:14. This amendment was written at 00:45,
  after the two G1a states had outcomes; it keeps the cohort already specified at 00:03 (correction from the Codex
  final audit). The cohort has 8 states: abc399_b@2108,
  arc192_e@2108, abc398_g@2108, abc389_g@2108, arc196_a@2110, abc394_e@2109, arc190_d@2108 and arc194_c@2108.
  census2 was run for F states and G-safety candidates. Re-applying the selection rule to the larger pool would swap
  arc190_d and arc194_c for abc391_d@2110 and abc394_f@2110, so census2's G-fail states (abc391_d@2110,
  abc394_f@2110, abc398_g@2109, abc399_e@2110, arc192_e@2110) instead form an **extension pool**, used only if time
  and budget remain, in that order.
* **G-safety**, by the A1 rule on all live C states (G trigger and hidden pass; one per task; sha256 order):
  abc399_b@2109 (easy), abc397_b@2108 (medium) and abc393_f@2109 (hard). The arms are G-replan and G-sham; C is live.
* **Judge artifacts** (A6): abc388_d and abc392_f are excluded from F/G rescue denominators; see the lab notes.

### A7, 00:58: two labelled, zero-API exploratory probes (declared before running; run after G1b and G-safety)

* **`C+LB` (interface sensitivity `lb-v1`; Gemini, `fg/interface_lb.py`).** This is a content-free loop-breaker. A
  fixed note follows a byte-identical repeated response, or a rewrite that reproduces an already-failed candidate; it
  fires at most 3 times. Before its first loop event it is identical to live C. It runs on the 8 frozen G-fail states,
  and asks how much of G's rescue a loop-breaker alone achieves. It is an **interface** probe, not an F or G condition.
  Its matched A arm was not run (disclosed).
* **`C-R0` (recipe upfront).** This is plan-v1 plus the cached, statement- and plan-bound G-refresh-v2 recipe at turn
  0. It runs on the same 8 G-fail states, using each state's own refresh artifact. It asks whether G-refresh's effect
  comes from recipe *concreteness* (which could be supplied upfront at amortized cost) or from mid-run *timing* (a
  second dose after a failure). It is a labelled planning variant with two upfront statement-only calls per task, and
  **is not G**. Safety states are not covered, because it changes every trajectory from turn 0 and has no refresh
  artifacts for the safety tasks (disclosed).
* Both probes reuse existing artifacts and make no API calls. They are reported apart from the primary F/G tables.

### A8, 01:25: F extension on additional local seeds (zero API; declared before running)

* **Motivation.** F has only 5 property-firing host states. Its design reuses one statement-only bank per task across
  seeds, so extra **local** seeds on already-banked tasks add F evidence at no API cost.
* **Census.** Live C with seeds **2111, 2112 and 2113** (a labelled deviation from the official 2108–2110) on the 5
  solvable banked tasks where host C produced public-pass/hidden-fail states: abc394_f, abc397_b, abc391_d, abc398_g
  and arc191_d. That is 15 C runs.
* **F arms.** On every new state where live C fails hidden after a public pass **and** the offline API-bank screen
  fires property, run F-property, F-sham, F-stress and F-oracle. On new states where C passes hidden after a public
  pass, run F-property only (as F-safety), up to 5.
* **Reporting.** Results are reported as "F extension (extra seeds)", alongside, not pooled into, the primary F table.
  G is not extended this way, because G-replan needs a per-attempt API call and the remaining budget is 2 requests.

### A9, 01:40: F delivery policy v2 (declared before implementation results; evaluated only on A8 extra-seed states)

* **Motivation.** Gemini's independent F process analysis
  (`agent_reports/2026-12-02_gemini_F_live_process_analysis.md`) found three gate-delivery defects:
  * cached reminders consumed `max_deliveries` (abc391_d@2109);
  * the word "cached" was misread as a stale verifier (abc394_f@2110);
  * a silent cap that mimics a pass caused re-test loops (abc398_g@2110, abc391_d@2109 oracle).
* **`delivery_policy='v2'`.**
  * The cap counts distinct failing candidates only.
  * There is at most one neutral reminder per unchanged hash.
  * One explicit notice is given when checks end.
  * Sham v2 stays matched.
* **Arms.** `F-property-v2` and `F-sham-v2` (plus `F-oracle-v2` if time permits) run on the **A8 extra-seed** F-fail
  states only, next to the v1 arms on the same states. v2 is never run on, or tuned against, the 5 primary F states;
  the v1 primary results stay as they are.

### A10, 03:53: final extensions (declared before running; last 2 API requests)

* **C-R0 safety (zero API).** C-R0 runs on the only live-C-passing seeds of the 8 G tasks, abc399_b@2109 and
  arc196_a@2108. It reuses each task's statement- and plan-bound refresh recipe, so this is n=2: an existence check,
  not a safety estimate.
* **G extension on other seeds of the same tasks.** The states are abc398_g@2109 and arc192_e@2110 (A5 extension
  pool) and arc192_e@2109 (another first-census G-fail seed). Arms:
  * G-refresh as a **replay** of the task's cached artifact (`allow_new: false`), as G-refresh specifies;
  * G-sham;
  * C-R0;
  * G-replan (one new API call each) on abc398_g@2109 and arc192_e@2110 only, which uses the last 2 requests.
* These states are reported separately from the primary 8-state G table.
