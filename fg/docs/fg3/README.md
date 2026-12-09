# FG3 — code map, reproduction and restart checklist

Results: [`03_RESULTS_FG3.md`](03_RESULTS_FG3.md) · plan and amendments: [`00_PLAN.md`](00_PLAN.md) · designs:
[`F3_DESIGN.md`](F3_DESIGN.md), [`G3_DESIGN.md`](G3_DESIGN.md) · task pool: [`02_TASK_POOL.md`](02_TASK_POOL.md) ·
benchmark protocol: [`04_BENCHMARK_PROTOCOL.md`](04_BENCHMARK_PROTOCOL.md) · audits: `agent_reports/`.

## 1. Code map (new in FG3)

| File | Role |
|---|---|
| `fg/f3_specs.py` | `F3-spec-v1` statement-only spec author (lazy, per task, ≤ 2 calls), hardened AST sandbox rules, dual-artifact admission (`compile_f3_bank`) |
| `fg/f3_gate.py` | Gate taxonomy: VERIFIED_PROPERTY_VIOLATION / BOUNDED_ORACLE_MISMATCH (trigger) vs STRESS_FAILURE / VERIFIER_ERROR / NO_ADMITTED_CHECKS / PASS |
| `fg/f3_augment.py` | `F3-review-v1` / `-example-v1` / `-blind-v1`, abstention-first interpretation (KEEP/NONE/SPEC_BUG deliver nothing), one review per run, recheck note, public-only rollback, bound review cache |
| `fg/f3_offline.py` | Offline spec authoring + reliability evaluator (false alarms on hidden-passing candidates, detection on PPHF candidates) |
| `fg/plan_f3.py` | F3 batch-spec builder (`F3-verify`, `F3-blind-gate`, `F3-example`, `F3-audit-pass`) |
| `fg/g3_replan.py` | `G3-replan-v1` / `G3-codeonly-v1` / `G3-refresh-v1`, matched delivery, KEEP/NO_DEFECT zero-delivery exit, `GController3` (strict/defer), budget guards, per-(arm, seed, draw) cache |
| `fg/g3_defer_sim.py` | Exact offline strict-vs-defer trigger simulation over deterministic C trajectories (public data only) |
| `fg/plan_g3.py` | G3/G2 batch-spec builder with repeated independent draws |
| `fg/ab_arms.py` | Official A (local alone) and B (frontier coder, ledgered, turn-cached) arms in the fg runner |
| `fg/runner_fg.py` | Shared frozen-v6 runner; FG3 blocks `# --- G3 arms ---`, `# --- F3 arms ---`, `# --- A/B arms ---`, `# --- bench provenance ---` |
| `fg/bench.py`, `fg/bench_estimates.py` | Benchmark launcher (config → balanced specs, resume/quarantine, provenance binding) and GPU/API estimates |
| `fg/ops/preflight_fg3.py`, `run_bench.ps1`, `queue_bench.ps1`, `fg3_common.ps1` | Read-only preflight, detached batch runner, sequential queue (restarts only the vendored 0.40.19 Ollama) |
| `fg/freeze_fg3.py` | Freeze manifest (commit, arms, execution-file hashes, prompt ids) read by the preflight |
| `fg/pool_fg3.py` | Consumed-task audit, shard census, holdout reservation, pilot draw and preparation |
| `fg/analyze_fg3.py` | Per-run analyzer: pairing to matched C, prefix/trigger/candidate integrity, outcomes, arm fields, ledger economics |
| `fg/bench_analysis.py` | Benchmark statistics: task-clustered bootstrap, sign-flip + Holm, discordance, economics, Pareto statements |
| `fg/author_plans.py` | plan-v1 authoring (prompt hash identical to official/FG2) for the fg3 profile |
| tests | `fg/test_f3.py`, `test_f3_integration.py` (FG_INTEGRATION=1), `test_g3.py`, `test_bench.py`, `test_analyze_fg3.py`, `test_bench_analysis.py` |

## 2. Environment

* Ollama: **vendored 0.40.19** `E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe serve` with `OLLAMA_MODELS=E:\OllamaModels`,
  `OLLAMA_HOST=127.0.0.1:11435` (detached via `E:\CSC2108Local\ops\detach.ps1`). Never use the shared install
  (`AppData\Local\Programs\Ollama`, auto-updates; 0.40.21 on 2026-12-09) for study runs.
* Python `E:\CSC2108Local\.venv\Scripts\python.exe`, `PYTHONUTF8=1`; Docker Desktop (judge `csc2108-judge:0.2.1`).
* Study roots: `E:\CSC2108Local\fg3-study` (FG3 dev + pilot, raw, private); `fg-study`, `fg2-study`, `final-study`
  read-only. Benchmark study root (proposed): `E:\CSC2108Local\fg3-bench-study`.
* Ledgers: `fg3` (`fg3-study\api-ledger-fg3.json`, 550 req / $45 conservative, user-approved); `fg3-bench` is a
  proposal in `fg/ledger_fg.py` and its ledger must not be created before the user approves the benchmark budget.

## 3. Runner policy

All GPU batches run sequentially from the detached worktree `E:\VS Code Projects\CSC2108Project\ar-fg3-run`,
moved only between chains (logged in `fg3-study\ops-logs\chains.log`). FG3 used `fg3-study\ops-logs\fg3_chain.ps1`
(queue file of `classic|specs|batch|outer|eval` or `bench|specs|batch|gpu|eval` lines; `STOP_CHAIN` stops between
batches; refuses if the runner HEAD moves; restarts only the vendored Ollama). The benchmark uses
`fg/ops/queue_bench.ps1` (see `04_BENCHMARK_PROTOCOL.md` §10).

## 4. Restart checklist

1. Docker Desktop up; start the vendored Ollama; `GET http://127.0.0.1:11435/api/version` = `0.40.19`; `/api/tags`
   shows `qwen3.5:9b` digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`.
2. After any reboot, driver or build change: rerun a det batch (e.g. `plans\det5.specs.json`) and compare with
   `fg3-study\tools\detcmp.py` against `runs\det4`; require byte identity before pairing new runs with old C runs.
3. No live `fg batch` / `fg.bench run` process → delete a stale `ops-logs\GPU_BATCH_ACTIVE`.
4. `git -C ar-fg3-run status` clean at the intended commit; `python -m fg.ops.preflight_fg3 --specs <file> --repo
   <runner> [--freeze-manifest ...]` prints `"ready": true`.
5. `python -m fg ledger summary` with the right `CSC2108_LEDGER_PROFILE` shows headroom ≥ the planned reservation.
6. Windows Update can reboot the host overnight (it did at 03:32 on 2026-12-09): pause updates for the benchmark
   window or schedule active hours before launching a multi-hour queue.
