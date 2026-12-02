# Condition F Design Notes, Independent Critique, and Economics Analysis

## 1. Independent Critique of Condition F's Core Assumptions

Condition F asks whether an independently authored, statement-only executable contract gate (`D2-property` refined) provides useful correctness feedback once the local coder (`qwen3.5:9b`, frozen) already has a viable upfront plan (`plan-v1` from Condition C). Prior evidence from enhanced D/E (`02_PHASE0_AND_PHASE1_D2_FINDINGS.md`, `04_RECOMMENDATIONS_AND_HANDOFF.md`, and the 2026-11-26 trajectory analysis) forces us to challenge four optimistic assumptions before live runs:

1. **The detection-to-repair bottleneck is the binding risk, not offline detection.**
   - Offline on 18 consumed `final-main` tasks (96 references, 46 natural public-pass mutants), `D2-property` killed **38/46 (82.6%)** mutants (25/33 WA, 8/8 TLE, 5/5 RE) with **0/96** semantic false rejections.
   - Yet live on 10 selected A public-pass/hidden-fail (PPHF) states, **10/10** detections produced only **1 distinct rescue** (`abc400_c@2108`, a self-explaining TLE), while **11/18** distinct delivered trajectories entered degenerate identical-rewrite loops.
   - **Challenge:** Does having a C plan *actually* unlock local repair from a bare counterexample, or does `qwen3.5:9b` still fail to localize WA bugs under `frozen-v6`? Under C, the algorithm is usually right (only 19/180 runs are PPHF, vs 48/180 no-program truncations under A), so residual bugs should skew closer to boundary/indexing/implementation bugs than whole-algorithm rewrites. That is F's best-case hypothesis—and it is **unproven** until measured live against `sham` and `stress` controls.

2. **Upper bound on Condition F's population ceiling over C.**
   - In the official 60-task × 3-seed benchmark, Condition C scored **129/180 (71.7%)** and produced **19/180 (10.6%)** PPHF runs (`0/60` on easy, `6/60` on medium, `13/60` on hard), plus **20/180** never-passed-public runs and **5/180** missing submissions.
   - Because F is strictly dormant until an authoritative public pass, **F's hard theoretical ceiling over C on this benchmark is +10.6 pp** (19/180), and realistic gain is bounded by `detection_rate × repair_rate − regression_rate`.
   - Even if F rescues 50% of detectable C PPHF runs with zero regressions, that is ~+4–5 pp overall (~+8–10 pp on hard tasks)—meaningful **only if** F's frontier cost stays well below Condition B (`$1.85` / 180 runs) and F does not regress C's 129 passing runs.

3. **Unchecked false-alarm risk on passing programs with slow Python constant factors.**
   - `frozen-v6` uses Python 3.11 with a **6.0 s** judge time limit (`judge/container/judge.py:52`), whereas D2 used a hardcoded **4.0 s** stress limit and **2.0 s** small/metamorphic limit. That caused both the `abc378_e` live false alarm and the `abc390_d` offline timeout false alarm (2/96 references).
   - Furthermore, any false alarm on a C-passing run carries **asymmetric harm**: pushing a near-deterministic 9B model back into full-file heredoc rewrites can turn a passing submission into a broken rewrite or action-limit failure. Hence separating **near-limit timeouts** from hard timeouts and semantic violations—and keeping the gate silent on borderline `6.0–6.9 s` jitter by default—is critical for safety.

4. **The `Budget` interaction after a public pass.**
   - In `local_baseline/runner.py:63-90`, `Budget.tested(digest, returncode=0)` clears `self.failed_hash = None`. Consequently, edits made *after* a public pass (in response to F's gate note) do **not** consume the 3-group `repair_limit`; they are bounded only by `action_limit=20` and the `600 s` local clock.
   - Without a gate delivery cap and same-hash caching, an agent that loops after a gate delivery burns all remaining actions re-running identical Docker checks (53% of D2 gate runs—74/139—re-checked an already-gated hash!). Our `max_deliveries=3` bound plus cached "candidate unchanged" reminder directly targets this failure mode.

---

## 2. Evidence-Backed Changes Implemented in `fg/f_verify.py`

| Change | Prior D2 Failure Evidence | F Implementation (`fg/f_verify.py`) |
|---|---|---|
| **Fix 1: Judge-calibrated timeout & near-limit separation** | `abc378_e` false alarm (4 s gate vs 6 s judge); `abc390_d` 2/96 offline TLE false alarms (2 s small timeout on `N=12` Bell case). | Calibrates soft limit directly from `judge_time_limit_s` (6.0 s) and hard kill to `judge_time_limit_s * 1.15` (6.9 s). Classifies `(6.0, 6.9]` completions as `TLE_NEAR_LIMIT` (`violation_kind='timeout_near_limit'`), logged separately from semantic violations and silent by default (`fire_on_near_limit=False`). Caps TLEs at `max_tle_per_suite=2` so infinite loops stay bounded without shrinking `small_timeout` below judge equivalence. |
| **Fix 2: In-sandbox stress generation & piping** | `abc375_c` dropped both 3000×3000 (~9 MB) stress inputs due to host `_STRESS_LIMIT = 8 MB` and `RLIMIT_FSIZE = 16 MB` on combined JSON stdout. | `_F_STRESS_DISPATCHER` runs `gen_stress` + `validate_input` in a pure isolated worker subprocess inside a throwaway `--network none --read-only --memory 1024m --tmpfs /tmp:size=128m` container (up to 32 MiB/case), exits the generator to free RAM, pipes each temp file directly as `stdin` FD to `solution.py`, and runs `check_postconditions` in-sandbox on stress outputs. Also recovers old banks whose host materialization failed (`abc375_c`). |
| **Fix 3: Preserved stderr tail & exit code** | D2 showed `RE: ''` on `abc390_d`, `abc390_e`, `abc400_c@2109`; `capture()` dropped `proc.returncode`. | Preserves `returncode`, signal diagnostics (`-9` SIGKILL/possible OOM, `-11` SIGSEGV, `-25` SIGXFSZ, etc.), and a bounded verbatim traceback tail (last 20 lines / 1,200 chars) rather than `repr()`-escaped single-line strings. |
| **Fix 4: Neutral provenance, POST quoting, `/workspace/.verify/` repro** | Twice (`abc390_e`, `arc195_b`) `qwen3.5:9b` cited `"NOT verified … authoritative"` and clipped `"… (52239 characters total)"` to dismiss real defects as harness display glitches. | Replaces dismissive header with neutral provenance, candidate `sha256` prefix, violated `POST-k` ID **and quoted rule text** from `contract_md`, clean `--- input ---` / `--- your output ---` blocks matching judge format, and raw input data files in `workspace_files` (`/workspace/.verify/case1.in`, never check code) with an exact `python -I /workspace/solution.py < /workspace/.verify/case1.in` command. |
| **All small pools at first pass** | D2 rotated 1 of 3 pools (`pool_index = run % 3`), so a bug only in pool 1 or 2 stayed silent on pass 1 and the agent submitted immediately. | `evaluate_all_pools=True` deduplicates and runs all 3 pools (~45 tiny cases) on the first fresh check (~0.2–0.5 s overhead). |
| **Actionability witness ranking + deterministic shrinking** | Bare large inputs or two-input metamorphic pairs are harder for a 9B model to localize than a tiny postcondition or RE traceback. | Ranks small `RE` with traceback > small `postcondition`/`oracle` > small `metamorphic` > large non-TLE > hard `TLE` > near-limit; within tier picks smallest input. Optional bounded deterministic shrinker (`<= 8` candidates validated by `validate_input`) shrinks mid-sized (`40 < bytes <= 4096`) `RE`/`postcondition`/`oracle` witnesses when sound. |
| **Caching + `max_deliveries=3` + error containment** | 74/139 D2 gate runs re-checked an identical source hash; loops burned 15–20 actions. | Same-hash re-gates return a cached result (0 Docker calls) with a concise "candidate unchanged" note pointing to the saved `.verify/` file. After `max_deliveries=3` deliveries, the gate is silent (0 Docker calls). All runtime exceptions are caught, logged as `sandbox_error`, never cached, and never raised into the runner. |

---

## 3. Offline Evaluation Results (Official C Submissions)

*(Pending execution of `fg/f_offline.py` once `GPU_BATCH_ACTIVE` clears; this section will be populated with exact measured detection, false-alarm, wall-time, and witness tables.)*

---

## 4. Proposals Considered and Not Implemented

1. **Automated fault localization (line-level culprit identification or frontier code-aware diagnosis inside F).**
   - *Why deferred:* Inspecting candidate source with a frontier model turns F into `E2-review` / hybrid C+E (extra frontier call, code-aware review rather than statement-only contract verification). Even heuristic static localization risks misleading a 9B model (Chong et al., CUDAnalyst: misaligned feedback degrades every model). Keeping F purely statement-only preserves clean causal attribution; if live F shows high detection + low repair uptake, adding verified localization is a clean separately-labelled follow-up (`F+loc`).
2. **Multi-sample contract authoring (`accept@k` from Endres et al., nl2postcond).**
   - *Why deferred:* Generating `k=3–5` contract banks per task and selecting by public calibration/diversity would multiply authoring API cost by 3–5×, worsening F's already tight economics against Condition B. Worth revisiting only alongside a lean prompt (`F-lean`).
3. **Interactive/multi-round counterexample search (fuzzing guided by candidate coverage).**
   - *Why deferred:* Adds wall-time overhead and complexity inside the sandbox before we know whether `qwen3.5:9b` can even repair the bugs already detected by static statement-only banks.
4. **Blocking submission when the gate fires (turning the gate into a hard judge).**
   - *Why rejected:* Statement-derived checks are unverified and fallible. Making them blocking violates the public/hidden judge separation and turns any future semantic or timing false alarm into a guaranteed regression on a correct solution.

---

## 5. Economics Analysis & Lean/Lazy/Joint Authoring Variants

### 5.1 The Frontier Cost Inversion Problem

Using verified official benchmark costs (`results/final-main/report/report.md`) and measured paid-API `D2_BUNDLE_V1` costs (`enhanced_de/docs/02_PHASE0_AND_PHASE1_D2_FINDINGS.md`, 4 `test5` tasks averaging 1,096 prompt tokens, 2,862 completion tokens including 833 reasoning tokens, `$0.0308/task` standard USD, `43.2 s` latency):

| Policy | Frontier Calls (60 tasks, 3 seeds = 180 runs) | Cold Cost / Task | Amortized Cost / Attempt (3 seeds) | Total Frontier Cost (180 runs) | Notes |
|---|---:|---:|---:|---:|---|
| **B (Frontier only)** | 180 | `$0.0103` | `$0.0103` | `$1.8496` | 96.7% pass@1; 12.0 s median E2E |
| **C (Upfront `plan-v1`)** | 60 | `$0.0095` | `$0.0032` | `$0.5707` | 71.7% pass@1; 19/180 PPHF (`0` easy, `6` med, `13` hard) |
| **F-ref (`C + D2_BUNDLE_V1` upfront, all 60 tasks)** | 120 | `~$0.0403` | `~$0.0134` | **`~$2.42`** | **Exceeds B's total frontier cost** (`$2.42 > $1.85`) even with 3-seed reuse! |
| **F-lean (independent, no `reference_small`, upfront)** | 120 | `~$0.0245` | `~$0.0082` | `~$1.47` | Est. ~50% fewer bank completion tokens (`~$0.015/task`); preserves full independence |
| **F-lazy (independent, on-demand at first public pass on non-trivial tasks)** | ~85–100 | `$0.0095`–`$0.0245` | `~$0.0055`–`$0.0070` | `~$1.00`–`$1.25` | Skips tasks never reaching public pass (and optionally easy/trivial tasks) |
| **F-joint (single upfront call: `plan-v1` + lean verification module)** | 60 | `~$0.019`–`$0.022` | `~$0.0063`–`$0.0073` | `~$1.14`–`$1.32` | Pays prompt + comprehension reasoning once; **breaks planner/verifier independence** |

**Key takeaway:** As currently authored (`D2_BUNDLE_V1` at `$0.031/task`), unconditional upfront Condition F **cannot beat Condition B on frontier cost**—even with 3-seed amortization—unless bank authoring cost drops by at least 2× or authoring is made selective.

### 5.2 Concrete Variant Proposals (Preserve Clean Reference F Separately)

Keep **independent, statement-only `F` (`F-ref`)** as the clean scientific reference for mechanism attribution, and evaluate cost-saving changes only as explicitly labelled variants:

1. **`F-lean` (recommended first economics experiment; still independent & statement-only):**
   - **What changes:** Drop `reference_small` (never used at runtime in `property` mode; Phase 0 zero-oracle ablation kept 38/46 kills and 0/96 semantic FRR!) and replace verbose multi-sentence `## Contract` prose with terse 1-line `POST-k` assertions + a compact 5-function module (`validate_input`, `gen_small`, `gen_stress`, `check_postconditions`, `metamorphic_pairs`). At bank-compile time, stub `reference_small(inp): return None` so the bank stays 100% schema-compatible with `FGate`.
   - **Trade-off:** Loses compile-time oracle filtering of `metamorphic_pairs` (small risk: 0/18 tasks had reference-mismatched metamorphic pairs in Phase 0, though public-case calibration of `validate_input` and `check_postconditions` remains intact).
   - **Suggested `F_LEAN_BUNDLE_V1` prompt & parser:** implemented in `fg/f_lean.py` (`F_LEAN_BUNDLE_V1`, `parse_lean_bundle_response`, tested in `fg/test_f_verify.py`) so the lead can run a 2–4 task API cost/coverage pilot under the ledger without writing new parsing glue.

2. **`F-lazy` (conditional authoring; still independent & statement-only):**
   - **What changes:** Do not author the verification bank upfront. Trigger statement-only bank authoring **only** when the local agent reaches its first authoritative public pass (and reuse that bank across subsequent seeds of the same task). Optionally gate further on observable non-triviality (e.g., task input constraint scale or local effort > 2 actions), since official C had **0/60** PPHF on easy tasks and **28/60** hard runs never reached a public pass.
   - **Trade-off:** Adds ~25–43 s frontier wait inside the first seed's live turn (excluded from local coding clock, included in cold-start E2E latency), while cutting wasted authoring on never-public-passing hard runs by ~35–45%.

3. **`F-joint` (shared upfront call; explicitly labelled non-independent variant):**
   - **What changes:** Ask the frontier in one upfront call to produce `## Plan` (`plan-v1`) followed by `## Contract` and `## Verification Module` (lean 5-function module). Harness strips the verification sections before delivering only `## Plan` to the local agent.
   - **Trade-off:** Largest cost and cold-start latency win (1 call instead of 2; shared input tokens and shared problem-reading reasoning), **but introduces common-mode failure risk**—if the frontier misinterprets a subtle constraint in the statement, both the plan and the postconditions may share the exact same blind spot—and may slightly alter `plan-v1` phrasing compared to frozen C. Must therefore be measured against both frozen C and independent `F-ref`.
