# FG3 confirmatory benchmark protocol (F/G definitions fixed by the FG3 pilot freeze A3; task manifest, budget and benchmark freeze pending user decisions)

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
| primary | F | `F3-verify` | gpu | at the first authoritative public pass: lazy per-task statement-only spec `F3-spec-v1` (effort low, ≤ 2 authoring calls/task, reused by all seeds), dual-artifact admission, gate; only VERIFIED_PROPERTY_VIOLATION / BOUNDED_ORACLE_MISMATCH (and, under A4, STRESS_FAILURE on a validated max-size input) trigger ≤ 1 `F3-review-v1` call (KEEP/SPEC_BUG deliver nothing); ≤ 1 local recheck note; public-only rollback; **stress `trigger`** (A4, outcome-informed; the pre-registered `record` policy is a secondary F arm computed as a matched-C counterfactual: = C on cells whose gate label is STRESS_FAILURE, valid under the determinism and stable-gate assumptions; it cannot recover that policy's own latency/verifier telemetry) |
| primary | G | `G3-replan` (strict) | gpu | at the first qualifying public failure (WA/RE/TLE/CE, ≥ 2 actions, a repair group and time left): ≤ 1 `G3-replan-v1` call with statement, plan-v1, `L##` candidate and structured public-failure evidence; KEEP delivers nothing; `G3-defer` rejected (offline: 5.6 % calls saved < 25 %) |
| control (recommended) | Gcode | `G3-codeonly` | gpu | same trigger and schema as G without the execution evidence (dev: tied G 10/13) — tests whether G needs execution evidence or only failure-triggered code review |
| control (optional, low value) | G-refresh / G-sham | `G3-refresh`, `G2-sham` | gpu | refresh mostly abstains (KEEP 18/21 on dev); sham established harmful in FG2 |
| control (recommended) | Faudit | `F3-audit-pass` | gpu | deployable no-gate alternative: one abstaining blind review at every first public pass |
| control (post-hoc, triggered states only) | F-blind / F-example | `F3-blind-gate`, `F3-example` | gpu | run only on the states where the F gate fired (built from the F batch with `fg.plan_f3`); evidence vs trigger value |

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
* **A batch is never silently complete.** `fg.bench run` exits 0 only when every scheduled run has a `result.json`
  for the identical spec and classifies `done`; a missing run or a run still infra after the cap exits **8**, so the
  batch is *not* hidden-scored automatically and the queue stops for a human. The human inspects the quarantine log,
  records the decision in §12, then scores the batch with `python -m fg.bench evaluate <batch_dir>` (infra-after-cap
  rows score as failures, as above).
* **Ledger refusal / budget exhaustion is a distinct status, never an abstention.** A B coder call refused by the
  ledger, a G controller ending `budget_exhausted`, an F controller ending `ledger_refusal`, or an F3 spec authoring
  refused before sending makes the run `ledger_refused` (`bench_status`/`ledger_refusal` written into its
  `result.json`). The batch stops at once (exit **9**); after an approved raise the resumed batch quarantines the
  run as `ledger-refused` and reruns it (outcome-blind, decided before any outcome; it does not consume the infra
  rerun cap). The analysis flags any remaining `ledger_refused` cell and counts it as infra (failure in the primary,
  excluded in the infra sensitivity).
* **Hidden scoring must succeed.** `fg.bench evaluate` exits **10** when a run lacks a verdict or a verdict is a
  judge infrastructure error; `run_bench.ps1` then exits 10 without writing `DONE_<batch>`, and `queue_bench.ps1`
  moves a batch to `done\` only on exit 0 *and* an existing `DONE_<batch>` marker (removed at each batch start).
  Every other non-zero exit moves the item to `failed\` and stops the worker, except the protocol's bounded retry
  paths (3 deferred, 6 Ollama restart ≤ 3 per batch) and 7 (STOP file: item stays queued, worker exits).
* **Verdict reuse is bound.** A stored hidden verdict is reused only when it is a hidden-suite verdict for the same
  run id and task, its `submission_sha256` equals the run record's *and* the sha256 of `submission.py` read now (and
  the judge's own `code_sha256`), and its `judge_tests_sha256` equals the live hidden judge's; an
  `infrastructure_error` verdict is always re-scored. A judge `code_sha256` that differs from the submitted bytes is
  recorded as an infrastructure error.
* Ollama unhealthy → the batch stops before the next run (exit 6); the queue restarts the vendored 0.40.19 build
  (never the shared 0.40.21 install) at most 3 times per batch, then stops for a human.
* No retuning, prompt change, arm change or task change after the freeze. Every environment incident (build
  change, driver update, Docker restart) is logged with time and affected run ids; any change of Ollama build or
  model digest invalidates the matched-state assumption and requires a fresh `det` check before resuming.

## 8. Freeze contents **[FREEZE]**

`E:\CSC2108Local\fg3-bench-study\freeze\freeze-manifest.json`, written by `python -m fg.freeze_fg3` **after**
`fg.bench build` (schema `csc2108-fg3-freeze-v2`, verified by `fg/ops/preflight_fg3.py`):
`{commit, arms, files: {repo path: sha256} (every execution-path file: runner, ab_arms, bench, F/G modules, ops
scripts), prompt_ids, settings, task_manifest_sha256, specs: {specs file: sha256}, plans: {plan-v1 path: sha256},
ollama_binary_sha256, ollama_version, model_digest, images: {image: docker image ID}}`. The specs files are produced
by `python -m fg.bench build` from the frozen `bench-config.json` (its sha256 is in every spec's
`bench.config_sha256`); binding their bytes fixes the exact 60 × 3 × arm schedule. The freeze refuses a dirty
execution path and a specs file whose plan artifact is missing.

**The preflight is strict by default:** without `--freeze-manifest` (or with a manifest lacking any required
binding) it fails; `--dev` (pilot/dev only, never the benchmark) downgrades those to warnings. Strict checks, all
live: runner HEAD == `commit` (a missing commit is a failure); every `files` hash; specs arms ⊆ `arms`; the
`--task-manifest` file hashes to `task_manifest_sha256`; every frozen plan hashes as recorded and every plan a spec
uses is in `plans`; every given specs file hashes to one of `specs` (matched by content, so the queued copy is
accepted); the executable that owns the 127.0.0.1:11435 listening socket (`Get-NetTCPConnection` → `OwningProcess`
→ path) is the vendored binary and hashes to `ollama_binary_sha256` (if it cannot be determined, that is a problem);
the live qwen3.5:9b digest equals `model_digest`; the live judge/sandbox image IDs equal `images`. The Ollama checks
apply to **both lanes**: B's runtime runs the frozen `local_agent.cli.verify` against the project Ollama before its
agent starts, so the API lane needs 11435 up too (the GPU-lane queue keeps it running; an API-lane preflight fails
with exit 5 if it is down).

Every batch additionally binds commit, code hash, specs hash, freeze-manifest hash, ledger profile, Ollama version
and model digest in `bench-provenance.json` and refuses to resume with a different binding.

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
* **Preflight headroom covers all outstanding work.** Before every batch the preflight compares the ledger's
  remaining requests / conservative USD with the reservation for (a) the batch's runs that have no result, a
  retryable infra result or a `ledger_refused` result, plus (b) the same for every specs file still queued in
  `queue-gpu\` and `queue-api\` (both lanes share one ledger; de-duplicated by run id). A shortfall fails the
  preflight (exit 5) instead of letting a treatment go undelivered mid-batch.
* B's per-run ceiling is 28 coder requests, above the 4.5 requests/attempt planning allowance: the per-attempt
  reservation is an average, and the ledger's hard caps (requests and conservative USD) are the binding bound. A
  request past a cap is refused, the run becomes `ledger_refused` and the batch stops (§7).

## 10. Launch sequence (benchmark day)

```powershell
$repo='E:\VS Code Projects\CSC2108Project\ar-fg3-run'; $study='E:\CSC2108Local\fg3-bench-study'; $py='E:\CSC2108Local\.venv\Scripts\python.exe'
# 0. Freeze commit pushed; pin the runner (no GPU_BATCH_ACTIVE anywhere); record the move
git -C $repo fetch origin; git -C $repo checkout --detach <FREEZE_COMMIT>
Add-Content -Encoding utf8 "$study\ops-logs\chains.log" "$(Get-Date -Format s) bench @<FREEZE_COMMIT> pinned"
# 1. Build the user-chosen 60-task manifest into the bench study root (no model sees it; ~20 s); writes
#    $study\freeze\task-manifest.json with per-task public/hidden sha256 (bound by freeze + preflight)
Set-Location $repo; $env:PYTHONUTF8='1'
& $py -I -X utf8 fg\pool_fg3.py prepare-holdout H-balanced $study        # or H-fresh | H-recent | H-hard-heavy
# 2. Budget: only after the user approves the reservation (05_HANDOFF.md section 4) set the approved caps for
#    'fg3-bench' in fg/ledger_fg.py (part of the freeze commit), then create the ledger and the approval marker
$env:CSC2108_STUDY_ROOT=$study; $env:CSC2108_LEDGER_PROFILE='fg3-bench'; & $py -m fg ledger init
New-Item -ItemType Directory -Force "$study\ops-logs" | Out-Null; New-Item -ItemType File "$study\ops-logs\BUDGET_APPROVED"
# 2b. plan-v1 for the 60 tasks (60 paid requests on the fg3-bench ledger; write-once, statement-bound, prompt hash
#     identical to the official plans)
& $py -m fg.author_plans --cohort "$study\freeze\task-manifest.json"
# 2c. Config: copy fg\docs\fg3\bench-config.template.json to $study\freeze\bench-config.json (its task_manifest and
#     plan_dir already point into $study); a second copy with batch_prefix 'benchctl' and include ["Gcode","Faudit"]
#     builds the optional controls
Copy-Item "$repo\fg\docs\fg3\bench-config.template.json" "$study\freeze\bench-config.json"
# 3. Specs from the frozen config (primary first; controls in a second config with its own batch_prefix)
& $py -m fg.bench build "$study\freeze\bench-config.json" --out-dir "$study\plans"
# 3b. Freeze manifest (after the specs and plans exist; binds task manifest, specs, plans, Ollama binary, model
#     digest and judge/sandbox image IDs; read-only docker image inspect, no Ollama call)
& $py -m fg.freeze_fg3 --arms A,B,C,<F>,<G> --label fg3-bench --out "$study\freeze\freeze-manifest.json" --task-manifest "$study\freeze\task-manifest.json" --specs (Get-ChildItem "$study\plans\bench-*.specs.json").FullName
# 4. Preflight every batch (read-only, strict; must print "ready": true; never pass --dev here)
Get-ChildItem "$study\plans\bench-*.specs.json" | ForEach-Object { & $py -m fg.ops.preflight_fg3 --specs $_.FullName --repo $repo --freeze-manifest "$study\freeze\freeze-manifest.json" --task-manifest "$study\freeze\task-manifest.json" }
# 5. Queue: GPU lane seed-major (Williams-balanced A/C/F/G inside each task-seed block), B in the API lane
New-Item -ItemType Directory -Force "$study\queue-gpu","$study\queue-api" | Out-Null
Copy-Item "$study\plans\bench-gpu-s2108.specs.json" "$study\queue-gpu\010-bench-gpu-s2108.json"
Copy-Item "$study\plans\bench-gpu-s2109.specs.json" "$study\queue-gpu\020-bench-gpu-s2109.json"
Copy-Item "$study\plans\bench-gpu-s2110.specs.json" "$study\queue-gpu\030-bench-gpu-s2110.json"
Copy-Item "$study\plans\bench-api-s2108.specs.json" "$study\queue-api\010-bench-api-s2108.json"
Copy-Item "$study\plans\bench-api-s2109.specs.json" "$study\queue-api\020-bench-api-s2109.json"
Copy-Item "$study\plans\bench-api-s2110.specs.json" "$study\queue-api\030-bench-api-s2110.json"
& E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$repo\fg\ops\queue_bench.ps1`" -Lane gpu -Repo `"$repo`" -Study $study -FreezeManifest $study\freeze\freeze-manifest.json -TaskManifest $study\freeze\task-manifest.json"
& E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$repo\fg\ops\queue_bench.ps1`" -Lane api -Repo `"$repo`" -Study $study -FreezeManifest $study\freeze\freeze-manifest.json -TaskManifest $study\freeze\task-manifest.json"
# 6. Monitor: $study\ops-logs\queue-<lane>.log, bench-<batch>.log, bench-<batch>.python.log; status (done / infra /
#    ledger_refused / partial / remaining / quarantined per arm):
& $py -m fg.bench status "$study\plans\bench-gpu-s2108.specs.json"
# 7. Each batch is hidden-scored only when every run finished (bench exit 0) and gets DONE_<batch> only when scoring
#    succeeded; a batch in queue-<lane>\failed\ (exit 5/8/9/10/...) waits for a human (section 7). Then the analysis:
#    analyze_fg3 (pairing, eval binding, integrity flags) and bench_analysis (task-clustered, section 4), e.g.
& $py -m fg.bench_analysis bench-gpu-s2108 bench-gpu-s2109 bench-gpu-s2110 bench-api-s2108 bench-api-s2109 bench-api-s2110 --study $study --ledger "$study\api-ledger-fg3-bench.json" --task-manifest "$study\freeze\task-manifest.json" --primary F,G --out "$study\reports\bench.md" --json "$study\reports\bench.json"
```

Analysis population rules (`fg/bench_analysis.py`): a cell is (arm label, task, seed) at draw 1 and must be unique
(duplicates are an error, never overwritten); the pre-declared Holm family {F − C, G − C} is never shrunk (a missing
primary arm or a contrast without paired evaluated tasks is an error); a verdict counts only if its eval record binds
to the run (hidden suite, run/task id, submission digest equal to the record and to `submission.py`, not an infra
error — otherwise the cell is unevaluated and flagged `eval_unbound:*`); integrity flags from `analyze_fg3`
(pre-trigger prefix, request logs, trigger/judged/C hashes, non-delivered identity, ledger refusal) are carried per
cell — the primary analysis stays intention-to-treat on all cells, every integrity-failed cell is listed in the report,
and the pre-specified sensitivity `excluding_integrity_failures` drops the affected (task, seed) pairs from both arms.
On a triggered run, missing request-log, trigger-hash or judged-hash evidence is an integrity failure, never a pass.
Carry-forward is not used in FG3; for historical smoke tests only, `--carry-forward-manifest` lists the exact cells
(with source arm and reason) that may be filled. Gross latency is the runner's outer `wall_seconds` (frozen
verification, frontier waits, spec authoring/verification and the post-run F3 rollback public judging included).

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
  config). A live smoke is a dev run: pass `-Dev` to `run_bench.ps1` (preflight `--dev`) unless a smoke freeze
  manifest was written for it.
* Offline unit tests (no GPU/API/Docker/Ollama; fixtures and mocks) cover the launch hardening: strict/dev preflight
  and every freeze binding (`fg.test_bench.Preflight`, including a `fg.freeze_fg3` → preflight round trip), exit
  codes 8/9/10 and the ledger-refused status (`fg.test_bench.Launcher`), bound verdict reuse (`fg.test_bench.EvalReuse`),
  eval binding / missing trigger evidence / gross latency (`fg.test_analyze_fg3`) and the analysis population rules
  (`fg.test_bench_analysis`).

### 11.1 Responses to the Codex code audit (2026-12-09, `agent_reports/2026-12-09_codex_code_audit.md`)

1. **Complete freeze before dispatch — fixed.** `fg.freeze_fg3` binds task manifest, specs files, plans, Ollama
   binary hash, model digest and image IDs; the preflight requires the manifest (unless `--dev`) and verifies every
   binding live, including the hash of the executable actually serving 11435, for both lanes (§8).
2. **Propagate incomplete runs and evaluations — fixed.** `bench run` exits 8/9 on missing/infra/ledger-refused runs,
   `evaluate` exits 10 on unscored or infra verdicts, `run_bench.ps1` writes no DONE marker on failed scoring and the
   queue moves to `done\` only with it; `ledger_refused` is a distinct status; the reservation covers retryable rows
   and both queued lanes (§7, §9). B's 28-turn ceiling vs the 4.5-turn allowance is documented (ledger caps bind).
3. **Bind verdicts and enforce the analysis population — fixed.** Verified reuse in `runner_fg.evaluate`; eval binding
   and strict trigger evidence in `analyze_fg3`; unique cells, unshrinkable Holm family, integrity sensitivity and a
   manifest-only carry-forward in `bench_analysis` (§7, §10).
4. **Durable logical request IDs / replay after a crash — documented, deferred.** The ledger still caps spend and
   retains charges for failed/pending calls; a crash between reservation/response and cache persistence can cause one
   extra charge, and F3 review caches lack a seed/draw key. Changing request identity would touch the frozen F3/G3/B
   paid paths, so it is a known limitation; unresolved (`pending`) ledger rows are counted against headroom and are
   reported by the analysis.
5. **Trigger binding, rollback and latency parity — partly fixed.** Gross latency now uses the runner's outer wall
   time (includes the post-run F3 rollback judging). Missing judged-hash evidence on a triggered run fails pairing.
   F3's late public-only acceptance rule (it does not re-check remaining or inconclusive spec violations) is frozen
   F3 behaviour and is documented, not changed.
6. **Correlated F3 spec errors — documented, deferred.** One response authors properties, validator and bounded
   oracle, so a shared misreading can pass admission; disputed-check suspension and an explicit `STRESS_FAILURE`
   policy pin would change the F3 arm and are a known limitation (offline screen: 0/82 false alarms, 17/23
   detections; repair conversion unmeasured).
7. **Hidden-data isolation — verified;** plan provenance across resumes is now bound by the freeze `plans` map.

## 12. Deviations log

(empty at freeze)
