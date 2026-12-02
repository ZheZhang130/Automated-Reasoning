# Condition F Design Notes, Independent Critique, Offline Results, and Economics

## 1. Independent Critique of Condition F's Core Assumptions

Condition F asks whether an independently authored, statement-only executable contract gate (`D2-property` refined) provides useful correctness feedback once the local coder (`qwen3.5:9b`, frozen) already has a viable upfront plan (`plan-v1` from Condition C). Prior evidence from enhanced D/E (`02_PHASE0_AND_PHASE1_D2_FINDINGS.md`, `04_RECOMMENDATIONS_AND_HANDOFF.md`, and the 2026-11-26 trajectory analysis) forces us to challenge four assumptions:

1. **The detection-to-repair bottleneck is the primary risk, not offline detection.**
   - Offline on 18 consumed `final-main` tasks (96 references, 46 natural public-pass mutants), `D2-property` killed **38/46 (82.6%)** mutants (25/33 WA, 8/8 TLE, 5/5 RE) with **0/96** semantic false rejections.
   - Yet live on 10 selected A public-pass/hidden-fail (PPHF) states, **10/10** detections produced only **1 distinct rescue** (`abc400_c@2108`, a self-explaining TLE), while **11/18** distinct delivered trajectories looped.
   - **Hypothesis under test:** Under Condition C, the algorithm is usually sound, so residual bugs should be localized boundary/indexing/implementation bugs rather than whole-algorithm rewrites—and Fix 4 (`/workspace/.verify/case1.in` + quoted `POST-k` rule + neutral provenance) removes the harness-induced dismissal and loop traps. Early live evidence from the lead's first `F-property` run (`abc394_f`) is encouraging (the agent inspected `/workspace/.verify/case1.in`, ran the exact reproduction command repeatedly, reasoned in prose, and reached a gate-passing candidate), but hidden outcomes and matched `sham`/`stress` controls remain decisive.

2. **F's true population ceiling over C is 13/180 (+7.2 pp), not 19/180 (+10.6 pp).**
   - In the official 60-task × 3-seed benchmark, Condition C scored **129/180 (71.7%)** with **19/180** PPHF runs (`0/60` easy, `6/60` medium, `13/60` hard).
   - However, forensic inspection (§4.1) shows that **6 of those 19 runs (`abc388_d` ×3 and `abc392_f` ×3) are judge/benchmark-unsolvable artifacts** where even frontier-only Condition B (`gpt-6.2-sol`) scored **0/6** with the exact same `38/40` (`2 WA` / `2 RE`) verdicts.
   - Because F is dormant until a public pass, F's realistic solvable headroom over C is **13/180 (+7.2 pp)** overall (**10/60** on hard tasks, **3/60** on medium, **0/60** on easy). F can only deliver a compelling Pareto improvement if (a) false alarms on C's 129 passing runs stay near 0% and (b) bank authoring cost stays well below Condition B's `$1.85` budget (§6).

3. **Asymmetric false-alarm risk on passing Python solutions.**
   - The official judge enforces a **6.0 s** time limit (`judge/container/judge.py:52`), whereas D2 enforced hardcoded **4.0 s** stress and **2.0 s** small limits (causing the `abc378_e` live false alarm and the `abc390_d` 2/96 offline timeout false alarm).
   - Any false alarm on a passing C run risks pushing `qwen3.5:9b` into a full-file heredoc rewrite that regresses a passing solution. Separating **near-limit timeouts** (`6.0–6.9 s`) from hard timeouts (`>6.9 s`) and semantic violations—and staying silent on borderline jitter by default—protects passing runs.

4. **Post-public-pass `Budget` behavior invites infinite re-gating loops.**
   - `local_baseline/runner.py:86-89` clears `Budget.failed_hash = None` on `returncode == 0`, so edits after a public pass do **not** consume `repair_limit=3` (only `action_limit=20` and the `600 s` clock). In D2, **74/139 (53%)** gate runs re-checked an identical source hash. Enforcing `max_deliveries=3` plus same-hash caching with a short "candidate unchanged" note prevents runaway re-gating.

---

## 2. Evidence-Backed Changes Implemented in `fg/f_verify.py`

| Change | Prior Evidence / Failure | F Implementation (`fg/f_verify.py`) |
|---|---|---|
| **Fix 1: Judge-calibrated timeout & near-limit separation** | `abc378_e` 4 s vs 6 s false alarm; `abc390_d` 2 s small-timeout false alarm. | Calibrates soft limit from `judge_time_limit_s` (6.0 s) and hard kill to `judge_time_limit_s * 1.15` (6.9 s). Classifies `(6.0, 6.9]` completions as `TLE_NEAR_LIMIT` (`violation_kind='timeout_near_limit'`), silent by default (`fire_on_near_limit=False`). Caps TLEs at `max_tle_per_suite=2` so infinite loops stay bounded without cutting `small_timeout` below judge equivalence. |
| **Fix 2: In-sandbox stress generation & piping** | `abc375_c` dropped both 3000×3000 (~9 MB) grids at D2's 8 MB cap / 16 MB `RLIMIT_FSIZE`. | `_F_STRESS_DISPATCHER` runs `gen_stress` + `validate_input` in an isolated worker inside a throwaway container (`--network none --read-only --memory 1024m --tmpfs /tmp:size=128m`, cap 32 MiB/case), frees generator RAM on worker exit, pipes each temp file directly as `stdin` FD to `solution.py`, and runs `check_postconditions` in-sandbox. Recovers old banks whose host materialization failed (verified on real `abc375_c.bank.json`: **2/2** 3000×3000 stress grids generated & piped in **1.39 s**, `stress_dropped_large=0`). |
| **Fix 3: Preserved stderr tail & exit code** | D2 showed `RE: ''` on `abc390_d`, `abc390_e`, `abc400_c@2109`. | Preserves `returncode`, signal diagnostics (`-9` SIGKILL/possibly OOM, `-11` SIGSEGV, `-25` SIGXFSZ, etc.), and a bounded verbatim traceback tail (last 20 lines / 1,200 chars). |
| **Fix 4: Neutral provenance, POST quoting, `/workspace/.verify/` repro** | Twice (`abc390_e`, `arc195_b`) agent dismissed `"NOT verified … authoritative"` and clipped `"… (52239 characters total)"` as a display glitch. | Neutral provenance header, candidate `sha256` prefix, violated `POST-k` ID **and quoted rule text** from `contract_md`, clean `--- input ---` / `--- your output ---` blocks, and raw input data files in `workspace_files` (`/workspace/.verify/case1.in`, never check code) with `python -I /workspace/solution.py < /workspace/.verify/case1.in`. |
| **All small pools at pass #1** | D2 rotated 1 of 3 pools, missing pool 1/2 bugs on pass #1 (`abc391_d@2109` under `oracle`). | `evaluate_all_pools=True` deduplicates and runs all 3 pools (~45 tiny cases) on the first fresh check. |
| **Actionability witness ranking + deterministic shrinking** | Bare large inputs or 2-input pairs are harder for a 9B model to localize. | Ranks small `RE` (with traceback) > small `postcondition`/`oracle` > small `metamorphic` > large non-TLE > hard `TLE` > near-limit; smallest input within tier. Optional bounded shrinker (`<= 8` `validate_input`-verified candidates) shrinks mid-sized witnesses. |
| **Missing builtin fix (`_F_SAFE_BUILTINS`)** | `arc191_d` API bank used `bytearray(n + 1)`, passing AST validation but raising `NameError` on every public input in `d2._MODULE_WORKER`. | Extends `_F_SAFE_BUILTINS` with `bytearray`, `bin`, `hex`, `oct`, `ascii`, `complex`, `hash` across all F workers/dispatchers. |
| **Caching, `max_deliveries=3`, & error containment** | 53% redundant same-hash re-gates in D2. | Same-hash re-gates return cached results (0 Docker calls) with a short "candidate unchanged" note. Silent after `max_deliveries=3` (0 Docker calls). All runtime exceptions logged as `sandbox_error`, never cached, never raised. |

---

## 3. Offline Evaluation Results (Official C Submissions)

Evaluated via `fg/f_offline.py` (results in `E:\CSC2108Local\fg-study\reports\f-offline\`, sequential single-container Docker execution) across all **45 public-passing official C submissions** on the 20 `final-main` tasks covered by `d2-codex-prior`: **13 solvable PPHF submissions** (10 WA, 3 TLE across 8 tasks) and **32 hidden-passing C submissions** (safety set), plus 6 bankless C PPHF runs (`abc388_d` ×3, `abc392_f` ×3).

### 3.1 Aggregate Detection & False-Alarm Table (Old Gate vs Fixed Gate)

| Gate | Mode | PPHF Detected (banked/solvable n=13) | PPHF Detected (all C PPHF n=19) | WA Caught (n=10) | TLE Caught (n=3) | Hidden-Pass FA (n=32) | FA: Semantic | FA: RE | FA: Hard TLE | Near-Limit Logged | Median Wall (s) | Mean Wall (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Old (D2) | `inputs-stress` | 4/13 (30.8%) | 4/19 (21.1%) | 1/10 | 3/3 | **0/32** | 0 | 0 | 0 | 0 | 1.391 | 1.836 |
| Old (D2) | `property` | 8/13 (61.5%) | 8/19 (42.1%) | 5/10 | 3/3 | **0/32** | 0 | 0 | 0 | 0 | 7.234 | 7.384 |
| Old (D2) | `oracle` | 10/13 (76.9%) | 10/19 (52.6%) | 7/10 | 3/3 | **0/32** | 0 | 0 | 0 | 0 | 1.375 | 1.862 |
| Fixed (F) | `stress` | 4/13 (30.8%) | 4/19 (21.1%) | 1/10 | 3/3 | **0/32** | 0 | 0 | 0 | 0 | 2.172 | 2.799 |
| Fixed (F) | `property` | **8/13 (61.5%)** | **8/19 (42.1%)** | **5/10** | **3/3** | **0/32** | 0 | 0 | 0 | 0 | 8.296 | 8.497 |
| Fixed (F) | `sham` | **8/13 (61.5%)** | **8/19 (42.1%)** | **5/10** | **3/3** | **0/32** | 0 | 0 | 0 | 0 | 8.125 | 8.490 |
| Fixed (F) | `oracle` | **11/13 (84.6%)** | **11/19 (57.9%)** | **8/10** | **3/3** | **0/32** | 0 | 0 | 0 | 0 | 2.204 | 2.819 |

- **Sham parity:** exact match on **45/45** runs (0 mismatches).
- **Zero false alarms & zero near-limit warnings:** **0/32** across all 32 hidden-passing C submissions in every mode.
- **All-pools gain measured directly:** Fixed `oracle` caught **`abc391_d-C-s2109`** on pass #1 (`11/13` vs Old `oracle`'s `10/13`), which Old D2 missed on pool 0 alone!
- **Wall-time note:** Fixed `property` averages **8.50 s** (vs `2.82 s` for `oracle` and `2.80 s` for `stress`) because `check_postconditions` spawns one isolated `python -I` worker subprocess per case (~45 small + ~40 metamorphic = ~85 startups inside Docker). Since the runner suspends the local deadline during gate checks this does not consume coding budget, and batching `check_postconditions` inside a single worker loop per container is an easy future speedup (~8.5 s → ~2.5 s) if gate overhead ever matters.

### 3.2 Per-Submission PPHF Matrix (n=13 banked/solvable)

| Run | Hidden | Fixed `property` | Fixed `stress` | Fixed `oracle` | Fixed `property` Witness & Saved File |
|---|---|---|---|---|---|
| `abc387_f-C-s2110` | 33/40 (TLE) | **TLE** | TLE | TLE | stress TLE (8,576 B → `case1.in`) |
| `abc391_d-C-s2108` | 30/40 (WA) | **postcondition** | silent | oracle | `POST-4` small (52 B → `case1.in`, empty-column removal) |
| `abc391_d-C-s2109` | 30/40 (WA) | **postcondition** | silent | oracle | `POST-4` meta input (43 B → `case1.in`, empty-column removal) |
| `abc394_f-C-s2108` | 38/40 (WA) | silent | silent | silent | — (silent on Codex bank; API bank caught host-C `abc394_f@2108`) |
| `abc394_f-C-s2110` | 38/40 (WA) | silent | silent | silent | — |
| `abc397_b-C-s2109` | 8/40 (WA) | **postcondition** | silent | oracle | `POST-3` small (`'o'`, 1 B → `case1.in`, output `2 > len(S)`) |
| `abc398_g-C-s2108` | 28/40 (WA) | **postcondition** | TLE | oracle | `POST-3` small (8 B → `case1.in`; ranked ahead of stress TLE!) |
| `abc398_g-C-s2109` | 39/40 (WA) | **postcondition** | silent | oracle | `POST-3` small (4 B → `case1.in`) |
| `abc398_g-C-s2110` | 38/40 (WA) | silent | silent | **oracle** | oracle witness: `'6 0\n'` → got `Takahashi`, expected `Aoki` |
| `abc399_e-C-s2109` | 39/40 (WA) | silent | silent | **oracle** | oracle witness: `'3\nabc\nbaa\n'` → got `4`, expected `3` |
| `arc191_d-C-s2108` | 38/40 (WA) | silent | silent | **oracle** | oracle witness: 8-node graph → got `-1`, expected `20` |
| `arc192_e-C-s2109` | 35/40 (TLE) | **TLE** | TLE | TLE | stress TLE (44 B → `case1.in`) |
| `arc192_e-C-s2110` | 35/40 (TLE) | **TLE** | TLE | TLE | stress TLE (44 B → `case1.in`) |

Notice `abc398_g-C-s2108`: our witness ranking correctly surfaced the **8-byte `POST-3` semantic violation** instead of the slow stress TLE (`stress` mode caught only the TLE)!

---

## 4. Forensic Analysis of Silent Misses & Evidence-Based Proposal to Raise Detection

### 4.1 `abc388_d` (2 WA) and `abc392_f` (2 RE) Are Judge/Benchmark Artifacts, Not F Misses

Forensic inspection of `final-main/eval/` across **all five official conditions (A–E)** and the C submission source code reveals:

- **`abc388_d`:** Condition C (`abc388_d-C-s2108`) implements the mathematically exact difference-array simulation (`B[i] = total_stones - min(total_stones, N - 1 - i)`). **Frontier-only Condition B (`gpt-6.2-sol`) scored `38/40 {AC: 38, WA: 2}` on all 3/3 seeds—identical to C!** Why? At `N = 500,000`, the required output is 500,000 integers (~3.5 MB), which exceeds `judge/container/judge.py:56` `OUTPUT_CAP = 1 << 20` (1 MiB), causing `judge.py:313-315` to score valid output as **`WA ("output exceeded the size limit")`**!
- **`abc392_f`:** Condition C (`abc392_f-C-s2108`) implements the exact `O(N log N)` reverse Fenwick binary-lifting algorithm. **Every single run across all five conditions A, B, C, D, E (15/15 runs, including 3/3 B!) scored `38/40 {AC: 38, RE: 2}`.**
- In fact, **all 6 of Condition B's official failures in `final-main` (`174/180`) are literally `abc388_d` (×3) and `abc392_f` (×3).**

**Recommendation:** Do **NOT** spend frontier API calls trying to make F fire on `abc388_d` or `abc392_f`. Firing on a mathematically correct algorithm would be a false alarm against an unfixable judge cap/dataset artifact. Report these two tasks explicitly as judge-unsolvable (0/3 B) and exclude them from F/G rescue denominators!

### 4.2 `arc191_d` API Bank Dropout Is a `$0.00` Harness Bug

Inspection of `fg-study/banks/d2-api/lcb-atcoder-arc191_d.bank.json` revealed that all 7 other API banks compiled cleanly (`[True, True, True, True]`), and `arc191_d` failed solely because `_parse` wrote `reached = bytearray(n + 1)`—which passed `d2._check_module` AST validation, then threw `NameError: name 'bytearray' is not defined` inside `d2._MODULE_WORKER` because `bytearray` was absent from `d2._SAFE_BUILTINS`!

- **Immediate `$0.00` fix:** `fg/f_verify.py` now includes `bytearray` (plus `bin`, `hex`, `oct`, `ascii`, `complex`, `hash`) in `_F_SAFE_BUILTINS`. Recompiling the already-paid `arc191_d` API bundle with `bytearray` in `SAFE_BUILTINS` recovers `arc191_d` with **zero additional API calls**!
- **General guardrail:** During bank compilation, if `validator_public_ok` or `property_enabled` is `False` due to a module runtime error (`NameError`, `TypeError`, etc.), allow **at most 1 compile-time repair retry** sending only the statement + authoring error type back to the frontier (~1/8–1/16 tasks → `+$0.002/task` expected amortized cost).

### 4.3 Concrete, Costed Levers for the 5 Genuine `property` Silent Misses

Among the **13 solvable official C PPHF runs**, `F-property` caught **8/13 (61.5%)** and missed **5** WA runs:
- **3 single-scalar / binary-outcome edge bugs** caught on tiny inputs by `F-oracle` (`abc398_g@2110` `'6 0'` Takahashi vs Aoki; `abc399_e@2109` `'3\nabc\nbaa'` 4 vs 3; `arc191_d@2108` 8-node graph `-1` vs `20`). Consistent with Endres et al. (*nl2postcond*), pure range/format postconditions cannot distinguish `Takahashi` from `Aoki` or `4` from `3` when both satisfy structural bounds.
- **2 subtle tree-DP edge bugs** (`abc394_f@2108/2110`, 38/40 WA) missed by the Codex-prior bank—whereas the independent `d2-api` draw authored a tighter whole-tree invariant (`POST-4`) that caught host-C `abc394_f@2108`.

| Lever | Target Miss Class | Expected Solvable Detection (on official C n=13) | Extra API Cost / Task | Amortized Cost / Attempt (3 seeds) | Scientific / Engineering Trade-off |
|---|---|---:|---:|---:|---|
| **1. `bytearray` fix + 1-shot compile repair** | Broken bank modules (`arc191_d` API) | Restores disabled banks to full coverage | `$0.00`–`$0.002` | `~$0.0007` | Zero downside; pure harness reliability fix. |
| **2. Labelled `F-oracle` (bounded small-input differential oracle)** | Binary/scalar bugs (`abc398_g@2110`, `abc399_e@2109`, `arc191_d@2108`) | **11/13 (84.6%)** (+23.1 pp over `property`; 0/32 FA; `2.2 s` wall) | **`+$0.00`** (already inside `D2_BUNDLE_V1`) | `+$0.00` | Must be labelled explicitly as a statement-authored bounded differential oracle, not pure postconditions; keep alongside `F-property`. |
| **3. `k=2` independent `F-lean` bank union** | Single-draw invariant blind spots (`abc394_f`) | Est. **9–10/13 (~70–77%)** in pure `property` mode | `~$0.030` total (`2 × $0.015`, ≈ 1× `D2_BUNDLE_V1`) | `~$0.010` | Keeps strict statement-only postcondition identity (no reference solver); doubles unioned small pools & invariants at same cost as 1 full `D2_BUNDLE_V1`. |
| **4. Prompted boundary/edge generator checklist** | Small corner cases (`N=1`, `M=0`, disconnected, whole-structure, all-equal) | Incremental gain on WA/RE at zero extra call | **`+$0.00`** | `+$0.00` | Prompt-only refinement for `gen_small` and `gen_stress`. |

**Recommended priority for the lead tonight:**
1. Immediately apply the `$0.00` `bytearray` fix to recover `arc191_d`'s API bank.
2. Exclude judge-unsolvable `abc388_d` and `abc392_f` from F/G rescue denominators (report separately as 0/3 B judge artifacts).
3. Run **both** `F-property` (clean reference) and **`F-oracle`** (labelled bounded differential variant, `$0.00` extra API cost on existing `D2_BUNDLE_V1` banks, jumping solvable official-C detection from 61.5% to 84.6% with 0/32 FA!) plus `F-sham` and `F-stress` controls.
4. Only if `F-property` live uptake justifies optimizing pure non-oracle detection, test `k=2` `F-lean` union (`fg/f_lean.py`) on 2–4 tasks.

---

## 5. Proposals Considered and Not Implemented

1. **Automated code-aware fault localization inside F:** Turns F into `E2-review` / hybrid C+E and breaks statement-only attribution. Keep as a separately labelled future hybrid (`F+loc`) if live F shows high detection with low repair uptake.
2. **Blocking submission when the gate fires:** Violates public/hidden judge separation and turns any future unverified check bug into a guaranteed regression on a correct solution.
3. **Interactive coverage-guided fuzzing:** Unwarranted complexity/overhead before measuring live repair uptake on the already-detected bugs.

---

## 6. Economics Analysis & Lean/Lazy/Joint Authoring Variants

### 6.1 The Frontier Cost Inversion Problem

Using verified official costs (`results/final-main/report/report.md`) and paid-API `D2_BUNDLE_V1` costs (`02_PHASE0_AND_PHASE1_D2_FINDINGS.md`: mean `$0.0308/task`, 1,096 prompt + 2,862 completion tokens incl. 833 reasoning tokens, `43.2 s`):

| Policy | Frontier Calls (60 tasks × 3 seeds = 180 runs) | Cold Cost / Task | Amortized Cost / Attempt (3 seeds) | Total Frontier Cost (180 runs) | Notes |
|---|---:|---:|---:|---:|---|
| **B (Frontier only)** | 180 | `$0.0103` | `$0.0103` | `$1.8496` | 96.7% pass@1 (174/180); 12.0 s median E2E |
| **C (Upfront `plan-v1`)** | 60 | `$0.0095` | `$0.0032` | `$0.5707` | 71.7% pass@1; 13 solvable PPHF (`0` easy, `3` med, `10` hard) |
| **F-ref (`C + D2_BUNDLE_V1` upfront, all 60 tasks)** | 120 | `~$0.0403` | `~$0.0134` | **`~$2.42`** | **Exceeds B's total frontier cost** even with 3-seed reuse |
| **F-lean (independent, `fg/f_lean.py`, upfront)** | 120 | `~$0.0245` | `~$0.0082` | `~$1.47` | Drops `reference_small` + verbose prose (~50% fewer completion tokens → `~$0.015/task`) |
| **F-lazy (independent, on-demand at first public pass on non-trivial tasks)** | ~85–100 | `$0.0095`–`$0.0245` | `~$0.0055`–`$0.0070` | `~$1.00`–`$1.25` | Skips never-public-pass tasks (28/60 hard runs) and optionally trivial easy tasks (0/60 PPHF) |
| **F-joint (single upfront call: `plan-v1` + lean verification module)** | 60 | `~$0.019`–`$0.022` | `~$0.0063`–`$0.0073` | `~$1.14`–`$1.32` | Pays prompt + comprehension reasoning once; **breaks planner/verifier independence** |

**Takeaway:** Unconditional upfront `D2_BUNDLE_V1` (`$0.031/task`) erases C's API cost advantage over B. Preserving clean independent statement-only **F-ref** for attribution while evaluating cost variants separately is essential:

1. **`F-lean` (`fg/f_lean.py`, ready for the lead to test under the ledger):** Independent, statement-only 5-function prompt (`F_LEAN_BUNDLE_V1`) + parser (`parse_lean_bundle_response`) that omits `reference_small` (auto-injecting a `return None` stub for `compile_d2_bank`/`FGate` compatibility) and trims contract prose to 1-line `POST-k` rules. *Trade-off:* loses compile-time oracle filtering of `metamorphic_pairs` (0/18 mismatched in Phase 0) and disables `F-oracle`.
2. **`F-lazy` (conditional authoring):** Authors the statement-only bank only when the first seed reaches an authoritative public pass (reused across subsequent seeds), optionally gated on constraint scale / effort > 2 actions. *Trade-off:* adds ~25–43 s frontier latency to seed 1's live turn (excluded from local clock, included in cold E2E), while preserving full independence and cutting wasted authoring on never-public-passing runs.
3. **`F-joint` (shared upfront authoring):** One frontier call produces `## Plan`, `## Contract`, and `## Verification Module`; harness strips verification before showing only `## Plan` to the agent. *Trade-off:* best cold cost & latency, **but breaks independence** (shared statement misreadings create common-mode blind spots and can subtly perturb `plan-v1`). Must always be reported separately from clean `F-ref`.

---

## 7. Delivery Policy v2

Live process auditing of the F1 and F2 batches (`fg/docs/agent_reports/2026-12-02_gemini_F_live_process_analysis.md`, Amendment A9 in `fg/docs/00_PLAN.md`) identified three fixable gate-delivery defects in the initial policy (`delivery_policy='v1'`):

1. **Cached same-hash reminders consumed `max_deliveries=3` (`f2-abc391_d-F-property-s2109`):** Delivery #3 (`MSG[13]`) was a same-hash repeat of the second candidate, exhausting `_deliveries=3` so the third distinct candidate (`bcabe4a658c7`, `MSG[15]`) escaped unchecked.
2. **The word `"cached"` caused premature submission (`f2-abc394_f-F-property-s2110`):** After writing an identical candidate, the agent misread `[Verification check: cached result — candidate unchanged]` (`MSG[30]`, `MSG[32]`) as a stale verifier, checked `sha256sum`, and submitted a failing solution (whereas `f2-abc394_f-F-oracle-s2110` hit the same action-12 trigger and rescued to `40/40`).
3. **Silent post-cap bare public passes induced re-test loops (`f2-abc398_g-F-property-s2110`, `f2-abc391_d-F-oracle-s2109`):** After delivery #3, `delivery_cap_reached` returned empty text (`''`), mimicking a clean `PUBLIC TESTS: 2/2 passed` and triggering 12× and 13× `/public/check.py` loops respectively.

### Specification (`delivery_policy='v2'`, default remains `'v1'`)

`FGate(..., delivery_policy='v1'|'v2')` keeps `'v1'` as the default so all prior runs remain byte-for-byte reproducible. Under `delivery_policy='v2'`:

- **Cap on distinct failing candidates only:** `max_fresh_deliveries=3` (defaulting to `max_deliveries`) counts only fresh evaluations of distinct failing source hashes. Passing candidates and unchanged-hash reminders do not consume this cap; workspace files are indexed by fresh delivery count (`case1.in`–`case3.in`).
- **At most one neutral unchanged-hash reminder per hash (never saying `"cached"`):** On the first repeat of an already-failed hash while below the fresh cap, the gate delivers a neutral reminder citing the sha prefix, a one-line summary of the earlier finding, and the reproduction command (e.g., `[Verification check] This is the same program as the last check (sha …); the earlier finding still applies: <POST/witness one-liner>. Reproduce: …`), with zero Docker calls and no rewritten workspace files. Subsequent repeats of the same hash are silent.
- **Explicit one-time cap exhaustion notice:** Once `max_fresh_deliveries` is reached, the first subsequent public pass (new or repeated hash, 0 Docker calls) appends one explicit line rather than mimicking a bare pass:
  `[Verification check] No further checks will be run in this attempt; the public tests remain authoritative.`
  Further public passes after that notice are silent.
- **Matched sham v2 parity:** `F-sham-v2` runs the same underlying `property` evaluation, increments `fresh_deliveries` on the exact same candidates, delivers one neutral content-free reminder of comparable length (without `"cached"`) per repeated failing hash, goes silent on further repeats, and emits the identical one-time cap notice when the fresh cap is exhausted.

### Runner Arms and Evaluation Discipline

- **Runner arms (`fg/runner_fg.py`):** `F-property-v2`, `F-sham-v2`, and `F-oracle-v2` map to `mode='property'|'sham'|'oracle'` with `delivery_policy='v2'` (`F-stress` has no v2). Existing arms (`F-property`, `F-sham`, `F-oracle`, `F-stress`) remain on `'v1'`.
- **No re-tuning on motivating states (Amendments A8–A9):** `delivery_policy='v2'` is evaluated solely on **new** extra-seed states (local seeds `2111–2113`), alongside v1 on those same new states; it is never run on or tuned against the primary F1/F2 states where the three defects were discovered.
