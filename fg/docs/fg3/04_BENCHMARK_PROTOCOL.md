# FG3 confirmatory benchmark protocol (DRAFT — F/G definitions and the task manifest are filled at freeze)

Status: draft written by the benchmark agent on 2026-12-08 (branch `fg3-bench-impl`). Everything marked
**[FREEZE]** is completed by the orchestrator in the freeze commit, *before any confirmatory outcome exists*. After the
freeze nothing in sections 2–8 may change; a deviation is recorded in section 12 with its time and reason.

## 1. Question and design

Does frontier-assisted local coding with **F** (specification-driven plan augmentation) or **G** (diagnosis-driven
plan augmentation) improve on **C** (statement-only frontier plan, local implementation), and how close does it come to
**B** (frontier writes the solution) at what cost? 60 fresh tasks × 3 seeds (2108, 2109, 2110), every arm run live on
the same pinned runner, judge and model. No outcome is imputed from C or from any earlier study.

| Role | Arm label | Runner arm | Lane | Definition |
|---|---|---|---|---|
| primary | A | `A` | gpu | local Qwen alone, frozen `{{task}}` first message (official A) |
| primary | B | `B` | api | `gpt-6.2-sol` is the coder through the same agent interface (official B; `fg/ab_arms.py`) |
| primary | C | `C` | gpu | plan-v1 (one per task, shared by seeds and by C/F/G) via `inject-v1` (official C) |
| primary | F | **[FREEZE]** `F3-verify` (expected) | gpu | final F definition, prompt/config hashes, spec reuse policy |
| primary | G | **[FREEZE]** `G3-replan` or `G3-defer` (expected) | gpu | final G definition, trigger policy, prompt hashes |
| control (optional) | G-refresh / G-sham | **[FREEZE]** `G3-refresh`, `G2-sham` | gpu | evidence vs plan refresh vs interruption |
| control (optional) | F-blind / F-audit | **[FREEZE]** `F3-blind-gate`, `F3-audit-pass` | gpu | evidence value vs trigger value; deployable no-gate review |

Shared by every arm (identical to official final-main; parity audit in `E:\CSC2108Local\fg3-study\agent-status\BENCH.md`):
frozen mini-SWE-agent 2.4.6 bytecode (`frozen-v6`, 38 verified file hashes), `qwen3.5:9b` Q4_K_M digest
`56671c2a…3c90` on the vendored Ollama **0.40.19** at `127.0.0.1:11435`, profile `heredoc-v6-16k-common`, 20 actions /
3 repair groups / 600 s local / 180 s per request, judge-public during the run and judge-hidden after the batch
(`csc2108-judge:0.2.1`), outer timeout 1000 s (+ the arm's excluded frontier/verification allowance). Optional
controls are budgeted and queued separately, after all primary batches.

## 2. Task manifest **[FREEZE]**

The formal holdout was reserved before the pilot draw (`fg3-pool-impl` commit `6a987b4`,
`E:\CSC2108Local\fg3-study\plans\holdout-reservation.json`: 103 reserved tasks, 31 easy / 25 medium / 47 hard;
`chosen_manifest: null` at the time of writing). The chosen 60-task manifest (target 20/20/20; the reservation records
that 20 mediums need `test3`) is fixed at freeze with per-task public/hidden sha256 and is checked by the preflight
(`--task-manifest`). Pilot/dev tasks are consumed and excluded. Exposure (dev/pilot use) is recorded per task; unknown
training contamination is a separate, unmeasurable caveat.

## 3. Endpoints

* **Primary:** hidden-test pass@1 per attempt (all hidden tests pass), averaged per task over 3 seeds, then over tasks.
* **Primary contrasts (2, Holm):** H1 `F − C`, H2 `G − C` (two-sided, family-wise α = 0.05).
* **Secondary (descriptive, CIs, no confirmatory claim):** `F − A`, `G − A`, `C − A`; `B − F`, `B − G` and the gap
  closed toward B, `(X − C)/(B − C)`; `F − G` (different natural triggers: policy-level comparison, not mechanism);
  pass@1 by difficulty; pass@2/pass@3 across seeds; rescues/regressions vs matched C; reach (trigger rate),
  conversion, abstention (KEEP / NO_DEFECT / SPEC_BUG) and harm rates; verifier reliability (spec compile/admission,
  false alarms on public-pass states, quarantine).
* **B comparisons are descriptive.** At B ≈ 0.97 (official) no local arm is expected to be non-inferior at a useful
  margin; we report the gap with a task-bootstrap CI and the cost/latency trade-off, never “competitive” without it.

## 4. Statistical plan

* **Unit of inference = task** (60 independent clusters). Seeds within a task are not independent (shared plan,
  shared frontier artifacts where reused, deterministic local decoding), so per-attempt tests (McNemar on 180) are not
  used.
* **Paired task-level difference** `d_t = mean_seeds(pass_X) − mean_seeds(pass_C)`. Point estimate = mean `d_t`;
  95 % CI = task-cluster bootstrap (10,000 resamples of tasks, percentile). Test = exact/Monte-Carlo sign-flip
  permutation on `d_t` (exact enumeration over non-zero `d_t` when ≤ 20, else 100,000 flips), as the official
  report. Holm over {H1, H2}.
* **Matched-state structure:** F and G reproduce C byte for byte until their trigger (same seed, plan and pinned
  build; verified by `det4`/pre-trigger message hashes). Every rescue/regression is therefore attributable to the
  intervention; rescues and regressions are reported per arm with the triggering state list.
* **Exact discordance table:** per arm vs C, counts of (C fail → X pass) and (C pass → X fail) attempts and tasks.
* **Mechanism controls** (if run): same paired analysis vs the candidate on triggered states only; descriptive.
* **Missing / infra:** see section 7; the primary analysis is intention-to-treat on all 60 × 3 scheduled attempts.

### 4.1 Power (simulation on official final-main C states; script recorded in the handoff)

Resampling 60 tasks from final-main C per-attempt states (C: 28 failing attempts with a public failure, 11 passing
attempts with a public failure, 19 public-pass/hidden-fail), sign-flip test at α = 0.025 (Holm's first step):

| Scenario | Mean Δ vs C | Discordant tasks | Power |
|---|---:|---:|---:|
| G: rescues 50 % of triggered C failures, harms 2 % of triggered C passes | +0.075 | 10.0 | 0.83 |
| G: 60 % / 2 % | +0.092 | 11.2 | 0.91 |
| G: 80 % / 2 % (FG2 pilot-like) | +0.122 | 12.9 | 0.98 |
| G: 40 % / 5 % | +0.058 | 8.8 | 0.65 |
| F: gate recall 50 % of PPHF, conversion 50 %, harm 1 % | +0.018 | 5.3 | 0.04 |
| F: recall 80 %, conversion 60 %, harm 1 % | +0.041 | 7.8 | 0.26 |
| F: recall 100 %, conversion 80 %, harm 0 % | +0.083 | 8.9 | 0.81 |

Reading: G is adequately powered if it keeps FG2's rescue signal. F can only act on public-pass/hidden-fail states
(19/180 C attempts on final-main, 6 of them on the two judge-defect tasks `abc388_d`/`abc392_f`, i.e. 13 genuine), so H1 is underpowered unless
F's gate recall and conversion are both high; a null H1 is “not demonstrated”, not “no effect”. Report the minimum
detectable effect alongside the result. These numbers assume the new cohort resembles final-main; the holdout is
harder (47/103 reserved tasks hard), which raises the trigger rates and the expected discordances.

## 5. Judge-defect sensitivity

Two official tasks had judge defects (`abc388_d` output cap, `abc392_f` invalid hidden inputs); the FG3 pool applies
an output-size screen (≤ 512 KiB) and the exact-output category check before reservation. Pre-specified:
(1) primary = all 60 tasks; (2) sensitivity = excluding tasks flagged, **blind to arm outcomes**, by a judge-validity
audit (hidden input violates stated constraints, expected output exceeds the judge cap, or the reference itself
fails a hidden case); (3) a flag raised only after outcomes is reported but applied to all arms identically. Both
analyses are reported; conclusions that differ between them are stated as such.

## 6. Economics and latency (reported per arm, failed calls included)

* API: requests (fresh, cache replays, failed), tokens (input/cached/output/reasoning), **cold** USD per attempt (every
  artifact the attempt needed, priced as if new) and **actual amortized** USD per attempt and per success (ledger
  spend over 180 attempts; plan-v1 shared by C/F/G is charged to each arm's own amortization and shown separately),
  conservative ledger reservation. Prices: `gpt-6.2-sol` standard list prices as in FG2/official; token-derived, not
  invoices. Failed / interrupted / validator-rejected requests stay counted.
* Local compute is not free: GPU-seconds (`local_coding_seconds`, decode tokens and tok/s from the Ollama telemetry)
  and an illustrative modelled energy cost (stated wattage × time × stated $/kWh, labelled as modelled).
* Latency: gross per-attempt wall time including frontier waits, spec authoring and verification (measured), net local
  coding time, and reconstructed cold latency (adds plan authoring). Medians and IQR per arm and difficulty.
* Pareto statement per arm: improvement on accuracy and cost and latency vs C/B, or an explicit trade-off.

## 7. Exclusions, reruns and incidents

* **Infrastructure failures** (setup error, outer timeout, judge infrastructure error, B provider fault such as HTTP
  503) are quarantined (`<batch>/_quarantine/`, logged in `QUARANTINE_LOG.jsonl`) and rerun **before** hidden scoring
  of that batch, outcome-blind, at most 2 times (`--max-infra-reruns 2`). B replays already-paid turns from its
  cache, so a rerun never re-spends a completed API call; G/F frontier calls are bound by their own caches.
* A run still infra after the cap counts as a **failure** in the primary analysis and is excluded in a sensitivity
  analysis. Context overflow and agent errors are failures (official decision 3), never infra.
* Ollama unhealthy → the batch stops before the next run (exit 6); the queue restarts the vendored 0.40.19 build
  (never the shared 0.40.21 install) at most 3 times per batch, then stops for a human.
* No retuning, prompt change, arm change or task change after the freeze. Every environment incident (build
  change, driver update, Docker restart) is logged with time and affected run ids; any change of Ollama build or
  model digest invalidates the matched-state assumption and requires a fresh `det` check before resuming.

## 8. Freeze contents **[FREEZE]**

`E:\CSC2108Local\fg3-bench-study\freeze\freeze-manifest.json` (schema used by `fg/ops/preflight_fg3.py`):
`{commit, arms: [...], files: {repo path: sha256} (runner, ab_arms, bench, F/G modules, prompts), prompts: {...},
task_manifest_sha256, seeds, ledger_profile, budgets}`; the specs files produced by `python -m fg.bench build` from the
frozen `bench-config.json` (its sha256 is in every spec's `bench.config_sha256`); every batch binds commit, code hash,
specs hash, freeze-manifest hash, ledger profile, Ollama version and model digest in `bench-provenance.json` and
refuses to resume with a different binding.

## 9. Resource estimates (from `python -m fg.bench_estimates`; constants and sources in `fg/bench_estimates.py`)

GPU wall time uses official final-main per-attempt means (A 71.7 s, C 50.3 s; same host, 0.40.17) and FG2 pilot
population ratios for G/F-like arms (G2-replan 0.63 → conservatively 1.0 × C; F2-replan 1.20 → 1.25 × C). API figures
use official B (3.17 req/attempt, $0.01028 std/attempt, $0.0225 conservative/request) and FG2 per-request costs. F3/G3
rates are FG2-like placeholders until the frozen pilot rates replace them. “Reservation” = high request counts
(B 4.5/attempt vs 3.17 expected and a bootstrap p99.9 of 3.33; G trigger 50 % vs 21.7 %; F review 30 % vs 15 %, spec
1.1/task) × 1.5 conservative USD.

Primary arms, 60 tasks × 3 seeds:

| Arm | Lane | Attempts | Wall h (expected) | Req expected | Req reservation | Std $ expected | Cons $ expected | Cons $ reservation |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | gpu | 180 | 3.58 | 0 | 0 | 0 | 0 | 0.0 |
| B | api | 180 | 1.03 | 571 | 810 | 1.85 | 12.84 | 27.34 |
| C | gpu | 180 | 2.52 | 0 | 0 | 0 | 0 | 0.0 |
| F3-verify | gpu | 180 | 3.14 | 83 | 120 | 1.1 | 6.6 | 14.25 |
| G3-replan | gpu | 180 | 2.52 | 39 | 90 | 0.54 | 3.24 | 11.23 |
| plan-v1 (shared by C/F/G) | - | - | - | 60 | 63 | 0.57 | 3.43 | 24.48 |
| **Total** | | | GPU 11.76 / API lane 1.03 | 753 | 1083 | 4.06 | 26.11 | 77.3 |

Optional controls (each 180 attempts; F controls reuse F's per-task spec, so their spec rows are an upper bound):
G3-refresh 2.5 h / 39 req (90 res.) / $0.54 std; G2-sham 2.5 h / 0 req; F3-blind-gate and F3-example 3.1 h / 83 req
(120 res.) / $1.10 std each; F3-audit-pass 3.5 h / 148 req (180 res.) / $1.93 std; G3-defer and G3-codeonly 2.5 h /
39 req each.

* **GPU time, primary:** ~11.8 h expected (+ ~5 % child start-up/verification overhead ≈ 12.4 h); hidden scoring
  ~0.6 h; B ~1 h in the API lane (or +1 h in the GPU queue). Official final-main took 14 h 58 min for 900 attempts on
  the same host. Hard upper bound per GPU attempt: 600 s + ~60 s + the arm's excluded frontier/verification waits
  (≤ 300 s each), i.e. ≤ ~16 min per attempt in the pathological case (official max observed: 371 s).
  The holdout is harder than final-main (hard 46 % of the reservation): scale A/C/F/G by the per-difficulty means
  (hard A 123.5 s, hard C 107.9 s) once the manifest is fixed.
* **API, primary:** ~753 requests, ~$4.1 standard, ~$26 conservative expected; **reservation cap to approve:
  ~1,100 requests / ~$80 conservative** (ledger profile `fg3-bench`, proposed hard caps 2,000 / $150 in
  `fg/ledger_fg.py`, user approval required; the ledger refuses — never exceeds — a request past its cap, and that run
  becomes an infra failure to rerun after an approved raise).
* **With all optional controls:** + ~8 h GPU per control trio, + ~400 requests / ~$4 std / ~$40 conservative
  reservation; run only after the primary arms complete.

## 10. Launch sequence (benchmark day)

```powershell
$repo='E:\VS Code Projects\CSC2108Project\ar-fg3-run'; $study='E:\CSC2108Local\fg3-bench-study'; $py='E:\CSC2108Local\.venv\Scripts\python.exe'
# 0. Freeze commit pushed; pin the runner (no GPU_BATCH_ACTIVE anywhere); record the move
git -C $repo fetch origin; git -C $repo checkout --detach <FREEZE_COMMIT>
Add-Content -Encoding utf8 "$study\ops-logs\chains.log" "$(Get-Date -Format s) bench @<FREEZE_COMMIT> pinned"
# 1. Build the 60 tasks into the bench study root (pool tooling) and author the 60 plan-v1 artifacts (60 paid requests)
#    into $study\guidance\bench-plans (write-once, statement-bound; never regenerated after outcomes)
# 2. Ledger + approval
Set-Location $repo; $env:CSC2108_STUDY_ROOT=$study; $env:CSC2108_LEDGER_PROFILE='fg3-bench'; & $py -m fg ledger init
New-Item -ItemType File "$study\ops-logs\BUDGET_APPROVED"     # after the user approved section 9's reservation
# 3. Specs from the frozen config (primary first; controls in a second config with its own batch_prefix)
& $py -m fg.bench build "$study\freeze\bench-config.json" --out-dir "$study\plans"
# 4. Preflight every batch (read-only; must print "ready": true)
Get-ChildItem "$study\plans\bench-*.specs.json" | ForEach-Object { & $py -m fg.ops.preflight_fg3 --specs $_.FullName --repo $repo --freeze-manifest "$study\freeze\freeze-manifest.json" --task-manifest "$study\freeze\task-manifest.json" }
# 5. Queue: GPU lane seed-major (Williams-balanced A/C/F/G inside each task-seed block), B in the API lane
New-Item -ItemType Directory -Force "$study\queue-gpu","$study\queue-api" | Out-Null
Copy-Item "$study\plans\bench-gpu-s2108.specs.json" "$study\queue-gpu\010-bench-gpu-s2108.json"
Copy-Item "$study\plans\bench-gpu-s2109.specs.json" "$study\queue-gpu\020-bench-gpu-s2109.json"
Copy-Item "$study\plans\bench-gpu-s2110.specs.json" "$study\queue-gpu\030-bench-gpu-s2110.json"
Copy-Item "$study\plans\bench-api-s2108.specs.json" "$study\queue-api\010-bench-api-s2108.json"
Copy-Item "$study\plans\bench-api-s2109.specs.json" "$study\queue-api\020-bench-api-s2109.json"
Copy-Item "$study\plans\bench-api-s2110.specs.json" "$study\queue-api\030-bench-api-s2110.json"
& E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$repo\fg\ops\queue_bench.ps1`" -Lane gpu -Study $study -FreezeManifest $study\freeze\freeze-manifest.json -TaskManifest $study\freeze\task-manifest.json"
& E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$repo\fg\ops\queue_bench.ps1`" -Lane api -Study $study -FreezeManifest $study\freeze\freeze-manifest.json -TaskManifest $study\freeze\task-manifest.json"
# 6. Monitor: $study\ops-logs\queue-<lane>.log, bench-<batch>.log, bench-<batch>.python.log; status:
& $py -m fg.bench status "$study\plans\bench-gpu-s2108.specs.json"
# 7. Each batch is hidden-scored when it completes; then the analysis (task-clustered, section 4) and economics.
```

Running B concurrently with GPU batches: B never takes the GPU lock and never calls `exclusive_gpu` (which would
unload the project model); its judge-public container is separate (`…-api`), so judge restarts cannot interrupt GPU
runs. The residual coupling is CPU contention (judge containers use 4 CPUs each on a 20-thread host), which could
in principle flip a near-limit TLE verdict in either lane. If that risk is not accepted, queue the B batches in the
GPU lane after the primary GPU batches (+~1 h).

## 11. Smoke tests

* Mocked (done, no GPU/API): `python -m fg.ops.smoke_bench_mock` runs the real launch path (config → build →
  provenance → run → runner_fg → hidden scoring) with the scripted coder, a fake B transport on a temporary ledger and
  a fake Ollama identity, on `abc387_a`: A, B, C and G2-sham all submit, 40/40 hidden, a resume re-runs nothing, B uses
  its own judge container.
* Live (orchestrator, ~10 min GPU, ≤ 8 B requests + ≤ 2 F/G requests): one pilot-consumed task × seed 2108 × every
  primary arm, built with `fg.bench build` from a config whose `task_manifest` lists only that task and whose
  `batch_prefix` is `livesmoke`, run through `run_bench.ps1` with the `fg3` ledger profile (see BENCH.md for the exact
  config).

## 12. Deviations log

(empty at freeze)
