# FG5 — final Condition F research cycle: scope, freeze and starting state (2026-12-10 23:15 EST)

Base: `feat/csc2108-fg4-f` @ `aa2e7f0` (contains FG3 and FG4). New branch `feat/csc2108-fg5-f`. The FG3 benchmark
branch `feat/csc2108-fg3-final` (`7360322`) is preserved unchanged until the user reviews this cycle.

## 1. Frozen and preserved

* **G3 frozen** exactly as in `fg/docs/fg4/00_FREEZE_AND_SCOPE.md` §1 (`G3-replan`, strict trigger; prompt
  `d518ca92d277da3c…`, delivery `c17e0e87c5f568b6…`, `fg/g3_replan.py` `7707641048b1f55e…`). No G file changes.
* **F3-A4 reference preserved**: `F3-verify`, `stress_policy='trigger'`, `F3-spec-v1` `3652fe19…7f92`,
  `F3-review-v1` `b8786749…6ecc`, files `fg/f3_specs.py`, `fg/f3_gate.py`, `fg/f3_augment.py` unchanged.
  FG5 alternatives are new arms in new modules plus one isolated runner block (`# --- F5 arms ---`).
* Benchmark infrastructure (launcher, preflight, analysis, ledgers, the 103-task holdout reservation and the
  `fg3-bench` placeholder proposal) unchanged. No benchmark launch, no `fg3-bench` ledger, no H work.

## 2. Starting resources

| Resource | State at FG5 start |
|---|---|
| Paid frontier API (`fg3` ledger, approved 550 req / $45 conservative) | 421 used (0 failed), $4.17 standard / $25.03 conservative → **129 requests** left; no limit increase |
| Fresh tasks (eligible, screen-passing, unreserved, unconsumed) | **7 hard** (6 test3 + 1 test4) and 14 easy; no mediums. Reserved holdout untouched. |
| Consumed dev material | 43 tasks with plan-v1, hidden tests, vendored-build C runs and (mostly) F3 bundles: FG3 pilot (13), FG4 validation (9), final-main dev tasks (21) |
| Local model / server | qwen3.5:9b Q4_K_M `56671c2a…3c90`, vendored Ollama 0.40.19 on 127.0.0.1:11435, frozen-v6 |

Research-agent usage (Codex CLI `gpt-6.2-sol` / `gpt-6.2-astra`, Antigravity CLI `gemini-4-neon`) is separate from
the experimental API ledger. Research agents may read hidden tests of consumed tasks for offline analysis only; no
hidden data enters any model packet, verifier or runtime decision.

## 3. Infrastructure incidents at start

* The machine rebooted at 23:08 EST. The shared Ollama install auto-started on 11434 at version 0.40.21; it is not
  used and was not modified. The project server is the vendored 0.40.19 binary (chain runner `Ensure-Ollama`).
* Docker Desktop was not running after the reboot: the first post-reboot determinism replay (`det8`) ended in
  `infra_error` at container setup (attempts preserved at `runs/det8-nodocker-infra`). Docker Desktop 29.4.1 was
  started and `det8` requeued (replay of `det7`: `abc391_d@2108`, `abc383_d@2109`).

## 4. Ownership

| Work | Owner |
|---|---|
| Literature review | Gemini 4 Neon (independent) |
| Critical reassessment of FG1–FG4 and independent FG5 design | Codex `gpt-6.2-astra` (independent) |
| Stage A offline plan audit (plan-faithful implementations on consumed tasks, hidden tests, gate on plan models) | Codex `gpt-6.2-sol` ×2 (task halves A1/A2) |
| F5 implementation (review arms, plan model, runner block, tests) | Codex `gpt-6.2-sol` (worktree `ar-fg5-impl`) |
| Orchestration, design synthesis, pre-registration, runs, analysis | Claude (orchestrator) |
| Final independent audit | Codex `gpt-6.2-astra` (fresh session) |

## 5. Early, outcome-blind validation baseline

To use otherwise idle GPU time, the FG5 validation cohort was fixed before any FG5 review call or outcome
(`f5-validation-cohort.json`, built by `mkf5val.py` at 23:29 EST): the first 6 of the 7 remaining eligible hard tasks
by `sha256('2108:fg5-val:hard:<task>')` — `abc364_f`, `abc364_e`, `abc361_e`, `abc362_e`, `abc371_e`, `abc356_e`;
`abc359_d` stays unconsumed. Their plan-v1 artifacts were authored through the ledger (6 calls, ledger 427/550) and
C started at 23:31 EST (`f5v-c`, 18 runs, `noeval`: hidden scores sealed until every validation arm finishes). If no
FG5 candidate advances from development, these runs stay sealed and the tasks keep unseen hidden outcomes.
`det8` (post-reboot replay of `det7`) reproduced both submissions byte for byte.
