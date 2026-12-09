# FG3 — Final F/G development cycle: plan, pre-stated screens, resources (2026-12-08)

Branch `feat/csc2108-fg3-final` from FG2 head `81599a93`. Study root `E:\CSC2108Local\fg3-study` (FG1 `fg-study` and
FG2 `fg2-study` are read-only references). Pinned detached runner worktree `ar-fg3-run`; it is moved only between
batches and every move is logged in `fg3-study\ops-logs\chains.log`. Orchestrator: Claude Opus 5.5 (T3).

## 0. Environment incident (recorded before any FG3 run)

The desktop Ollama app auto-updated the shared install to **0.40.21** on 2026-12-04/05, so the pinned FG2 build
(0.40.19) was no longer on the machine. FG3 vendors the official `v0.40.19` Windows release
(`ollama-windows-amd64.zip`, sha256 `0114b9f1…a308`, GitHub release asset digest verified) into
`E:\CSC2108Local\vendor\ollama-0.40.19\` and serves it on `127.0.0.1:11435` with `OLLAMA_MODELS=E:\OllamaModels`
(qwen3.5:9b digest `56671c2a…3c90`, Q4_K_M). The user's desktop Ollama (0.40.21, port 11434) is left untouched.
Batch `det4` re-runs four previously recorded live-C states (2 FG1 dev, 2 FG2 pilot) to verify byte-identical
self-reproduction on the vendored build before any earlier C state is reused as a matched baseline.

## 1. Questions this cycle answers

* **F (specification-driven):** can a statement-only executable spec be made reliable enough (compile success, low
  false alarms, honest abstention) that a verified violation after a public pass is worth one frontier review, and does
  that review convert PPHF states without harming passing ones? Evidence value vs trigger value is separated with
  same-trigger blind and example-only controls; the deployable no-gate alternative is an abstaining review at every
  public pass.
* **G (diagnosis-driven):** do the v2 refinements (anti-anchoring, KEEP/no-defect exit, exact operators) keep the
  FG2 rescue signal with limited harm; does the one-retry deferred trigger save calls without losing rescues; and what
  part of the effect is execution evidence vs plan refresh vs mere code visibility (matched schema/framing/draws)?

## 2. Arms (names fixed here; prompts/hashes are recorded at freeze)

| Arm | Trigger | Frontier input | Calls |
|---|---|---|---|
| `F3-verify` (F candidate) | first authoritative public pass; gate = admitted (cross-validated) properties + validated bounded reference | statement, plan-v1, `L##` code, violated property / oracle mismatch, one minimal valid witness | ≤1 review (+ lazy per-task spec) |
| `F3-blind-gate` (control) | same as `F3-verify` | statement, plan-v1, `L##` code; no check evidence | ≤1 |
| `F3-example` (control) | same as `F3-verify` | + witness input and candidate output only | ≤1 |
| `F3-audit-pass` (deployable no-gate) | every first public pass | as `F3-blind-gate`, abstention allowed | 1 per public pass |
| `G3-replan` (G candidate, strict) | first qualifying public failure | G2-replan-v1 packet + v2 rules (anti-anchoring, KEEP exit, exact operators) | ≤1 |
| `G3-defer` | 2nd qualifying failure or stall after the 1st | same as `G3-replan` | ≤1 |
| `G3-refresh` (control) | same as `G3-replan` | statement + plan-v1 only; matched schema, framing, budget; independent per-attempt draw | ≤1 |
| `G3-codeonly` (control) | same as `G3-replan` | statement + plan-v1 + `L##` code; no execution evidence | ≤1 |
| `G2-replan` (v1 reference), `G2-sham` | as FG2 | as FG2 | ≤1 / 0 |

All arms: frozen-v6 local agent, 20 actions / 3 repair groups / 600 s local / 180 s per request; frontier
`gpt-6.2-sol`, one augmentation call at most. Every review schema has a first-class abstention (`KEEP` /
`NO_DEFECT` / `SPEC_BUG` for F) that delivers nothing and leaves the candidate untouched. Abstention, verifier error,
compile failure and spec quarantine are logged as distinct outcomes. F's acceptance/rollback rule may use only public
tests and admitted spec checks, never hidden outcomes. No hidden inputs, expected outputs or verdicts reach any packet,
verifier, prompt or runtime decision.

## 3. Pre-stated screening thresholds (set before any FG3 intervention outcome)

These are screens on small samples, not statistical tests.

* **Spec reliability (offline, before live F runs):** compile/admission success ≥ 90 % of authored tasks; state-level
  false alarms on hidden-passing candidates ≤ 5 % of checked states with no false alarm on more than one task;
  every remaining false alarm must be abstained on by the review in the live screen (0 regressions).
* **F live screen (dev PPHF + safety):** `F3-verify` converts ≥ 50 % of triggered PPHF states, 0 regressions on
  safety states, and is not worse than `F3-blind-gate` by more than one state. If it is tied with the blind/example
  controls, the claim is limited to trigger value (as in FG2).
* **G live screen (dev):** `G3-replan` rescues ≥ `G2-replan` − 1 on the same C-fail states with ≤ 1 regression on
  C-pass states, and gives `KEEP` without rewriting when no defect exists. `G3-defer` replaces strict only if it saves
  ≥ 25 % of calls on the combined state set with ≤ 1 lost rescue and no added regression; otherwise strict stays.
* **Fresh pilot (outcome-blind, frozen first):** G candidate rescues ≥ 50 % (and ≥ 2) of triggered C-fail states with
  ≤ 1 regression among eligible C-pass states and beats `G3-refresh` and `G2-sham` on net passes. F candidate: 0
  regressions on public-pass safety states, spec compile success ≥ 90 %; zero PPHF means conversion is *unmeasured*.

## 4. Experiment sequence

1. `det4` determinism check on 0.40.19 (no API).
2. Enriched C census on consumed dev tasks with new seeds (no API: plan-v1 artifacts exist) to create independently
   sampled PPHF / C-fail / self-recovery states. Hidden outcomes select the research cohort only.
3. Offline: spec authoring + admission on dev tasks; false alarms on known hidden-passing candidates, detection on
   known PPHF candidates; offline defer simulation from C trajectories (calls saved where defer never fires).
4. Live dev screens: G (v1 vs v2, defer, matched controls, repeated draws on informative states) and F (verify vs
   blind-gate vs example vs audit-pass on PPHF + safety states).
5. Freeze (commit + manifest) before the pilot interventions; pilot A and C may run before the freeze with hidden
   evaluation withheld until after it.
6. Fresh pilot from a task source disjoint from the reserved benchmark holdout: live A, B, C and the frozen F/G
   candidates plus essential controls.
7. Benchmark protocol, launcher smoke test, independent audit, sanitized export, handoff.

## 5. Task pool

`test6` is exhausted by the official study (3 eligible tasks left); `test5` has 21 easy / 7 medium / 34 hard unused
eligible tasks after FG2; HuggingFace has no LiveCodeBench release newer than the pinned revision `0fe84c39`
(last modified 2025-06-05). The formal holdout is reserved from the freshest remainder before any FG3 pilot task is
drawn; the pilot uses an older pinned shard disjoint from the reservation. See `02_TASK_POOL.md`.

## 6. Amendment A1 (2026-12-08 ~23:55 EST, before any FG3 intervention outcome)

Responds to the Codex pre-results review (`fg3-study/agent-status/CODEX_PREREVIEW.md`). Recorded before the first
FG3 intervention run (the G3 canary queued after `cen3`).

* **Budget.** User approved the fail-closed `fg3` ledger at 550 requests / $45 conservative (~23:40 EST), asking that
  development use mocks wherever possible and that paid calls be spent when testing the conditions for real. All
  F3/G3 code was built and tested with mocks; paid calls are limited to spec authoring for the reliability screen,
  live dev screens, the pilot and a launch smoke test.
* **Determinism.** `det4` reproduced 4/4 FG1/FG2 C states byte-for-byte (55 replies + submissions) on the vendored
  0.40.19 build; `cen3` re-checks one state on the new runner commit. FG2 results on the same states therefore serve as
  the v1 reference (`G2-replan-v1`, `G2-refresh-v1`, `G2-sham`; one draw each) — a package contrast, not re-run.
* **Census.** `cen3` (18 consumed dev tasks × seeds 2120/2121) was fixed before any FG3 gate decision or review.
* **Draw policy.** One independent paid draw per eligible attempt per matched arm. Repeated `G3-replan` draws (2 extra)
  are pre-selected now on five states chosen for FG2 informativeness (outcome-informed, labelled as such):
  `abc394_e@2109`, `arc194_c@2108`, `abc389_g@2108`, `abc380_f@2108`, `abc380_g@2110`. Task artifact reuse
  (spec bundles, plan-v1) is reported separately from review draws.
* **F reading rules.** Detection is reported over all PPHF states (assigned and checked denominators) and conversion
  among firings. The ≥ 50 % conversion bar is read as informative only with ≥ 4 distinct PPHF tasks among firings;
  otherwise "inconclusive". Minimum dev detection (gate fires) ≥ 50 % of checked PPHF states. Alerts are counted per
  snapshot, state and task before abstention; KEEP on a false alarm is the required behaviour; KEEP on a true PPHF
  firing is a miss. `STRESS_FAILURE` and `VERIFIER_ERROR` are never semantic firings. F3-blind-gate / F3-example run
  on exactly the states where F3-verify's gate fired (a deterministic, pre-review function of spec and candidate).
* **G reading rules.** `G3-defer` is not run live if the exact offline defer simulation (deterministic runs make
  non-firing states identical to C) shows < 25 % call savings on the combined C states including `cen3`; strict then
  stays by the pre-stated rule. Valid KEEP replies are tracked separately from invalid replies, timeouts and ledger
  refusals. Same eligible states for G3-refresh and G3-codeonly.
* **Operational limits recorded per arm:** action/repair-limit exits vs C, p95 gross latency, outer-timeout kills,
  validation failures. A sparse cohort (< 4 tasks in a cell) is labelled inconclusive.
* **Pilot.** Tasks from test3/test4, disjoint from the holdout reservation committed at `6a987b4` (04:10:47Z) before
  the pilot draw. Pilot A and C may run before the freeze with hidden evaluation sealed; only public trajectories may be
  inspected before the freeze (trigger census). Every pilot arm that changes behaviour runs live.

## 7. Amendment A2 (2026-12-09 ~09:25 EST, before any F3 live-screen or pilot intervention outcome)

* **Incident.** Windows Update (TrustedInstaller, planned OS upgrade) rebooted the host at 03:32:16 EST, killing the
  GPU chain during `g3d1x` (run `g3d1x-abc389_g-G3-replan-s2108-d3`, partial; rerun by the resumable runner with its
  paid review served from the bound cache) and this orchestration session; work resumed 09:05. GPU driver 610.88, OS
  build 26300 and vendored Ollama 0.40.19 were unchanged; `det5` reproduced two det4 states byte-for-byte after the
  reboot. Codex/Gemini delegation through T3 was unavailable after the restart; the local Codex CLI
  (`gpt-6.2-sol`) is used for the independent audit.
* **Decisions from dev evidence (pre-stated rules):**
  * F3 spec effort stays `low`: offline, F3-spec-v1 compiled on 23/23 dev tasks (24 calls, 1 AST rejection
    recovered), admitted a reference on 22/23, raised 0 false alarms on 82 hidden-passing candidates and detected
    17/23 PPHF candidates; the medium-effort comparison would only run if low failed the screen.
  * `G3-defer` is not run live: the exact offline simulation over 159 C states (incl. `cen3` and sealed `pilot-c`
    public trajectories) saves 4/71 calls (5.6 %) < 25 %. Strict `G3-replan` stays.
  * G dev screen (`g3d1r`/`g3d1c`) cleared the pre-stated bar: `G3-replan` 10/13 rescues, 0/13 regressions vs FG2
    `G2-replan-v1` 10/13, 0 regressions on the same states. `G3-codeonly` also rescued 10/13 (0/8); `G3-refresh`
    returned KEEP on 18/21 and rescued 1/13.
* **Pilot interventions** run on the frozen commit: G arms on the 11 pilot-C states with a qualifying public
  failure, F arms on the 30 states with a public pass (both lists derived from public trajectories only; hidden
  evaluation of `pilot-a`, `pilot-b`, `pilot-c` stays sealed until all pilot intervention batches finish).

## 8. Amendment A3 — pilot freeze (2026-12-09 ~11:20 EST, before any pilot intervention run)

* **F dev screen (`f3dv`, F3-verify on 32 states):** gate fired on 15/17 public-pass/hidden-fail states (5 distinct
  tasks; misses `abc394_f@2121` 38/40 and `abc399_e@2121` 39/40, both late-pass states), 13/15 fired states repaired,
  0/15 safety false alarms and 0/15 regressions (incl. the FG2 false-alarm tasks). Screen (§3 + A1): detection
  ≥ 50 % ✓, conversion ≥ 50 % with ≥ 4 tasks ✓, 0 regressions ✓. `F3-verify` is the F candidate.
* **Frozen pilot** at runner commit `36f1a69` (manifest `fg/docs/fg3/freeze/pilot-freeze.json`, copy of
  `fg3-study\freeze\pilot-freeze.json`): G = `G3-replan` strict; F = `F3-verify` (F3-spec-v1 low, lazy per task,
  stress `record`, ≤ 1 review, ≤ 1 recheck note, public-only rollback); pilot controls `G3-codeonly`, `G3-refresh`,
  `G2-replan` (v1, fresh draws), `F3-audit-pass`, `F3-blind-gate` on F3-verify-fired pilot states; pilot A last.
  G arms run on the 11 pilot-C states with a qualifying public failure, F arms on the 30 with a public pass; other
  cells are carried from C by construction (`fg3-study\plans\pilot-carry-forward.json`). Hidden evaluation of every
  pilot batch stays sealed until all pilot intervention batches finish.
* Dev mechanism controls `F3-blind-gate` / `F3-example` run on exactly the 15 `f3dv`-fired states at `36f1a69`
  (f3dv itself ran at `9bc51c5`; the only F3 changes between them are the per-(arm, seed, draw) review cache and the
  stricter post-run digest check; in f3dv there were 0 review cache hits and 1 rollback,
  `abc394_f@2110`, whose final candidate had an in-run public verdict (`candidate_failure`), so the digest change
  would not have altered it; correction recorded 11:20 after checking the run records).

## 9. Amendment A4 — benchmark F definition (2026-12-09 ~14:30 EST, after the pilot was unsealed; OUTCOME-INFORMED)

* Pilot: all 4 public-pass/hidden-fail states were large-input timeouts, labelled `STRESS_FAILURE` by the F3 gate and
  left alone under the pre-registered `record` policy (F3-verify 26/39 = C). Across F3-spec-v1 evidence the stress
  label has so far marked only hidden failures: offline 3 stress-only labels, all on PPHF candidates, and 0 on 82
  hidden-passing candidates; dev live 0 on 15 safety states; pilot 4/4 PPHF and 0/26 hidden-passing states.
* Outcome-informed dev screen `f3ds` (consumed pilot states, labelled, not pilot evidence): `F3-verify` with
  `stress_policy='trigger'` repaired 4/4 of those states (2 tasks).
* **Recommendation for the benchmark:** primary F = `F3-verify` with `stress_policy='trigger'` (a stress failure on a
  validated maximum-size input also triggers the single review; its packet names the timeout and the input head, never
  a full stress input). The pre-registered `record` policy is reported as a secondary F arm reconstructed *exactly* from
  the same runs: on cells whose gate label is `STRESS_FAILURE` it equals C (nothing delivered; deterministic
  identical prefix), elsewhere the runs are identical. Risks disclosed: the choice is informed by 4 states on 2 consumed
  tasks; Docker timing could raise false stress alarms on passing programs (backstops: KEEP and public-only rollback);
  stress-triggered conversion has not been seen on fresh tasks.
* No other definition changes. G stays `G3-replan` strict.

## 10. Correction to A4 (2026-12-09 ~15:10 EST, after the final Codex audit)

The A4 text calls the `record`-policy secondary "reconstructed exactly". It is a matched-C counterfactual: it assumes
deterministic, delivery-free trajectories on stress-only cells and stable gate classifications, and it cannot recover
that policy's own latency or verifier telemetry. If an exact comparison is required, run `record` live as a control.
Amendment timestamps in UTC are tabulated in `03_RESULTS_FG3.md` §11.
