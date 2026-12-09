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
