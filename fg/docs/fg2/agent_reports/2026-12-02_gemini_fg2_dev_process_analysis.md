# FG2 Development Process Analysis (`g2a` & `f2s1`)

**Date:** 2026-12-02  
**Author:** Gemini (independent research analyst; read-only forensic review)  
**Scope:** Finished development batches `g2a` (55 runs across 11 states / 10 unique tasks) and `f2s1` (66 runs across 14 states / 6 unique tasks), cross-referenced against matched overnight `fg-study` runs (`f1`, `f2`, `fext`, `g1`, `gext`, `gsafe`, `probe-r0`) and `fg.economics_fg2 g2a f2s1`.  
**Worktree / Integration Head:** `ar-fg2-g` (`feat/csc2108-fg2-g-gemini` at `503f115`).

---

## Executive Summary & Scope Caveats

> **Honest Sample-Size & In-Sample Framing:** Every result analyzed here comes from **tiny, enriched, in-sample development cohorts**:
> - `g2a`: 11 states (**10 unique tasks**: 8 C-failing + 3 C-self-recovering; `abc399_b` appears twice). `G2-replan`, `G2-refresh`, `C2-direct`, and `C2-refined` prompt rules were authored *after* studying these exact states (`G2_DESIGN.md §2.6`).
> - `f2s1`: 13 property-mode states (**5 unique tasks**: 8 property-firing PPHF across **only 4 unique tasks**—`abc391_d` ×2, `abc394_f` ×3, `abc397_b` ×2, `abc398_g` ×1—plus 5 safety states across 4 tasks) plus 1 oracle-only state (`arc191_d@2109`).
> - No statistical significance claims are justified at `n = 8` or `n = 11`. Every number below is a **process diagnosis** on dev states, not a population estimate.

### Top 5 Process Findings

1. **F2's 6/8 vs. 1/8 conversion leap comes from frontier line-localized recipes + `DELETE` directives + co-occurring code-reading fixes—not from translating the property witness alone.** On 2/6 `F2-replan` rescues (`abc394_f@2108`, `abc398_g@2110`), the violated `POST-k` rule exposed only one bug while `gpt-6.2-sol` spotted and fixed 1–3 additional bugs by reading the candidate against `plan-v1`.
2. **Evidence-content hypothesis `H-F2` is REFUTED on dev (`F2-blind` 6/8 ≈ `F2-replan` 6/8; `F2-example` 7/8 > `F2-replan` 6/8).** On **8/8** triggered states, `F2-blind` (zero check evidence—only statement, `plan-v1`, and code) diagnosed the **exact same defects and line numbers** as `F2-replan`, `F2-example`, and `F2-oracle-replan`, even synthesizing the same minimal counterexamples mentally. All 3 divergent outcomes (`abc394_f@2110`, `abc394_f@2111`, `abc398_g@2110`) were caused by **9B transcription variance / code inertia**, not frontier diagnosis differences. On these tasks, the spec gate's primary measured value is as a **high-precision, zero-FA trigger selector** and **local reproduction oracle**, not as diagnostic information unavailable from code reading.
3. **The `decision` / `defect_class` field collapsed to 100% `RETAIN / IMPLEMENTATION` in `G2-replan` (11/11) and `F2` (17/17 across replan/oracle)—which was mostly accurate on this cohort (our strictly blinded pre-reading audit agreed on 9/9 F2 and 10/11 G2), but makes the field functionally uninformative and confounded with evidence visibility.** `G2-refresh` sees no candidate code, so it classified 7/11 hard tasks as `REVISE / INCOMPLETE_GUIDANCE`. Meanwhile, `G2_ANALYSIS.md` contains a factual error claiming `plan-v1` omitted core formulas on `arc190_d`, `arc192_e`, and `arc196_a`; direct packet inspection proves `plan-v1` already stated all three explicitly.
4. **Mid-run timing beats upfront C2 (`G2-replan` 5/8, 0/3 reg vs. `C2-direct` 2/8, 0/3 reg and `C2-refined` 3/8, 1/3 reg) because mid-run review gives 9B a focused second shot *after* a concrete failure.** C2 plans are actually *shorter* than `plan-v1` + review, so context bloat is not why C2 lags. Instead, C2 has no recovery mechanism when 9B makes a 1-line call-1 typo (`arc190_d`, `arc192_e`, `abc397_b`) and suffers directly when `C2-direct` invents a buggy (`abc398_g`, 38/40) or over-complex (`abc389_g`, `arc194_c`) upfront plan.
5. **The dominant bottleneck across both batches is 9B code inertia & single-line transcription errors—amplified by three fixable harness/prompt defects:** (a) `single_intervention=True` disables local F2 gate re-verification, allowing `F2-oracle-replan` on `abc394_f@2111` to submit after locally observing `5` on `case1.in`; (b) `G2-replan` anchored on broken candidate data structures on `abc394_e@2109` (`-5` degradation), whereas blind `G2-refresh` forced a clean rewrite (`40/40`); and (c) `F2` dev economics (`$0.0504/att` cold, `$0.1092/rescue`) are 81% dominated by reused overnight `D2_BUNDLE_V1` banks (`$0.4024` vs. only `$0.0958` for actual F2 mid-run calls).

---

## 1. F2 Conversion: `F2-replan` (6/8) vs. Overnight `F-property` (1/8)

### 1.1 What Frontier `F2-replan` Changed That 9B Could Not Derive from Raw Witness

On the exact same 8 property-gate firings (verified identical trigger hashes and violated `POST` IDs), overnight `F-property` handed 9B the raw contract rule (`POST-2`, `POST-3`, or `POST-4`) plus `/workspace/.verify/case1.in`, and rescued only **1/8** (`f1-abc397_b-F-property-s2109`, taking 18 actions). Inspecting the overnight `F-property` trajectories (`fg-study/runs/{f1,f2,fext}`) reveals why 9B failed to convert raw witnesses:

- **Severe code inertia & cached-result confusion:** On `f2-abc394_f-F-property-s2110` (36/40), `f2-abc391_d-F-property-s2109` (30/40), and `fext-abc391_d-F-property-s2111` (30/40), 9B rewrote byte-identical or near-identical files; when the gate returned `[Verification check: cached result — candidate unchanged]`, 9B misinterpreted the notice on `f2-abc394_f-F-property-s2110` (*"The solution passes all 3 public tests. The verification check is showing a cached result from a previous run"*, `msg[33]`) and submitted the buggy code unchanged.
- **Reproducing without localizing the code bug:** On `f2-abc398_g-F-property-s2110` (30/40, `ActionLimit`), 9B ran `case3.in`, saw `Aoki` on `2 1; 1 2`, yet spent 20 actions editing superficial branches while leaving `comp_odd % 2`, `comp_even == 0`, and unhalved `k` intact.
- **Partial-fix trap on multi-bug candidates:** On `f1-abc394_f-F-property-s2108` (38/40), 9B eventually made `case1.in` (`N=4` star) print `-1` (fixing the root-parent bug exposed by `POST-2`), passed the gate, and submitted—completely missing the co-occurring 4-child `branch[u]` bug (38/40).

Frontier `F2-replan` broke all three failure modes by converting the witness + code + `plan-v1` into:
1. **Exact line-number fault localization** (`L025–L027`, `L045–L052`, `L044/L046/L058`).
2. **Explicit `DELETE L##–L##` removal orders** that counter 9B's tendency to patch around dead/broken logic.
3. **Direct-net-effect concrete steps** (e.g., on `abc397_b`, explicitly instructing *"leave `expected` unchanged"* rather than toggling twice).
4. **Full-program code audit against `plan-v1`**, catching co-occurring bugs *not* implicated by the violated `POST` rule.

### 1.2 Per-State Classification of Every `F2-replan` Run (+ `arc191_d@2109` in `F2-oracle-replan`)

| State & Run ID | Violated Check & Witness | Overnight `F-property` (or `F-oracle`) | `F2-replan` Result | Classification of What Frontier Diagnosed & What 9B Fixed |
| --- | --- | --- | --- | --- |
| `abc391_d@2109` (`f2s1-abc391_d-F2-replan-s2109`) | `POST-4` (empty col prevents all removals; `3 3`, col 2 empty → `Yes No`) | 30/40 (`f2-abc391_d-F-property-s2109`, rewrote identical file, hit cached check, submitted) | **PASS 40/40** (`a5`) | **Exact property defect.** Frontier localized `L025–L027` (`min(len(col_blocks[x]) for x in col_blocks)` ignores empty columns in `defaultdict`) and ordered `DELETE L025–L027`, replace with `min_cnt = min(len(col_blocks[x]) for x in range(1, W + 1))`. 9B implemented cleanly. |
| `abc391_d@2111` (`f2s1-abc391_d-F2-replan-s2111`) | `POST-4` (same empty-col witness) | 30/40 (`fext-abc391_d-F-property-s2111`) | **PASS 40/40** (`a6`) | **Exact property defect.** Same root cause at `L034–L041` (`if len(col_blocks) < W` omitted); frontier ordered `DELETE L034–L041`, replace with full `1..W` list + `min(len(c) for c in col_blocks[1:])`. 9B implemented cleanly. |
| `abc397_b@2109` (`f2s1-abc397_b-F2-replan-s2109`) | `POST-3` (`0 <= k <= N`; `S="o"` → `2`) | **PASS 40/40** (`f1-abc397_b-F-property-s2109`, `a18`) | **PASS 40/40** (`a6`) | **Exact property defect.** Candidate incremented `insertions += 1` on mismatch AND toggled `expected` (`L014–L020`), causing double-counting (`"o"` → `2`). Frontier ordered `DELETE L012–L020` and gave direct net effect (*"leave `expected` unchanged"*). |
| `abc397_b@2113` (`f2s1-abc397_b-F2-replan-s2113`) | `POST-3` (`S="o"` → `2`) | 8/40 (`fext-abc397_b-F-property-s2113`) | **PASS 40/40** (`a6`) | **Exact property defect.** Candidate used a tangled `pos` + `expected` loop (`L006–L037`) with same mismatch double-advance. Frontier ordered `DELETE L006–L037` and supplied the 8-line direct-net-effect loop. |
| `abc394_f@2108` (`f2s1-abc394_f-F2-replan-s2108`) | `POST-2` (existence; `N=4` star → `5` instead of `-1`) | 38/40 (`f1-abc394_f-F-property-s2108`: fixed Bug 1 only!) | **PASS 40/40** (`a6`) | **Property defect + co-occurring hidden defect (via code reading).** `POST-2` only exposed **Bug 1** (`L049–L052`: root `u=1` allowed to take 3 children + nonexistent parent edge). Frontier ALSO spotted **Bug 2** (`L045–L048`: stored 4-child sum inside `branch[u]`, letting parent attach to it to form a degree-5 vertex). Fixing both rescued 34 → 40/40 (vs. overnight 38/40). |
| `abc398_g@2110` (`f2s1-abc398_g-F2-replan-s2110`) | `POST-3` (no legal opening move; `2 1; 1 2` → `Aoki` instead of `Takahashi`) | 30/40 (`f2-abc398_g-F-property-s2110`, `ActionLimit`) | **PASS 40/40** (`a5`) | **Property defect + 3 co-occurring hidden defects (via code reading).** `POST-3` only caught missing `d = (even_tot * odd_tot - M) % 2` for `k=0`. Frontier ALSO caught: `comp_odd % 2` instead of `comp_size % 2` (`L044`), impossible `comp_even == 0` singleton test (`L046`), and unhalved `k = odd_count` (`L058`). |
| `abc394_f@2110` (`f2s1-abc394_f-F2-replan-s2110`) | `POST-2` (`N=4` star → `5`); triggered late at `a12` (3/3 repairs already spent) | 36/40 (`f2-abc394_f-F-property-s2110`, misread cached check) | **FAIL 36/40** (`ActionLimit` `a20`) | **Frontier diagnosis 100% right; 9B failed to implement (code inertia).** Frontier prescribed `DELETE L036–L072` (remove `sub`/`deg`) and replace with `best` / `branch`. 9B ignored `DELETE`, kept `sub`/`deg`, wrote `if parent[u]==0 and len>=4 ... elif len>=3` (so root with 3 children fell into `elif`!), saw `case1.in` print `5` three times (`msg[33]`, `msg[39]`, `msg[43]`), and hit `ActionLimit`. |
| `abc394_f@2111` (`f2s1-abc394_f-F2-replan-s2111`) | `POST-2` (`N=4` star → `5`) | 37/40 (`fext-abc394_f-F-property-s2111`) | **FAIL 38/40** (`Submitted` `a16`) | **Frontier diagnosis 100% right; 9B fixed ONLY Bug 1 (property defect) and missed Bug 2.** Frontier diagnosed both Bug 1 (root parent edge `L067–L070`) and Bug 2 (4-child value stored in `branch[u]` at `L047–L050`). 9B fixed Bug 1 (so `case1.in` printed `-1`), left `branch[u] = 1 + sum(children_vals[:4])` at `L044`, and submitted (38/40). |
| `arc191_d@2109` (`f2s1-arc191_d-F2-oracle-replan-s2109`) *(oracle-only)* | `oracle_mismatch` (`4 3 1 2; 1 2; 1 3; 1 4` → `-1`, expected `6`) | 37/40 (`f2-arc191_d-F-oracle-s2109`, `RepeatedFormatError`) | **FAIL 39/40** (`RepeatedFormatError` `a19`, 5 len-stops, max 16,379 tok) | **Frontier diagnosis 100% right (all 4 bugs); 9B partially implemented.** Frontier diagnosed duplicate BFS enqueue, skipped `d+1` check (`L076–L077`), `check_endpoint` stepping before checking `deg(start)!=2` (`L103–L124`), and premature returns. 9B fixed `d+1` (37→39/40) but copy-pasted old `check_endpoint` verbatim, observed `case1.in` print `-1` 5×, and hit `RepeatedFormatError`. |

**Takeaway for Q1:** In **8/8** `F2-replan` runs (and **9/9** `F2-oracle-replan`), the frontier diagnosis and recipe were **completely correct**. Every single F2 failure was a **9B execution/transcription failure**, never a frontier diagnostic failure. Crucially, on the 2 multi-bug tasks (`abc394_f`, `abc398_g`), the property witness alone was *insufficient* to reveal all bugs; frontier conversion worked because `gpt-6.2-sol` audited the entire candidate against `plan-v1`.

---

## 2. Evidence Content vs. Selection (`F2-replan` 6/8, `F2-example` 7/8, `F2-blind` 6/8)

### 2.1 Did `F2-blind` Find the Same Defect Without Evidence?

**Yes—on 8/8 triggered states, `F2-blind` diagnosed the exact same defect(s) and exact same line numbers as `F2-replan`, `F2-example`, and `F2-oracle-replan`.**

Direct comparison of all four frontier replies (`f2_1.json`) across the 8 triggered states shows how `F2-blind` did it: **pure static code reading against `plan-v1` and the problem statement**:

- **`abc391_d@2109` & `@2111`:** Without seeing `POST-4` or the `3 3` witness, `F2-blind` immediately spotted *"Lines L025–L027 compute `min_blocks` only over keys present in `col_blocks` (`for x in col_blocks`), ignoring empty columns"* (`f2s1-abc391_d-F2-blind-s2109`) and even constructed its own test case mentally (*"if column 2 has no blocks, no row can ever fill all `W` columns"*).
- **`abc397_b@2109` & `@2113`:** Without seeing `POST-3` or `S="o"`, `F2-blind` identified `L015–L020` / `L006–L037` toggling `expected` on mismatch and derived the exact same counterexample (`"o"` → outputs `2`, should be `1`).
- **`abc394_f@2108`, `@2110`, `@2111`:** Without seeing `POST-2` or the `N=4` star, `F2-blind` found **both** Bug 1 (root using nonexistent parent edge) and Bug 2 (4-child candidate stored in `branch[u]` / `deg[u]`) on all three seeds! On `abc394_f@2110`, `F2-blind` actually named a **third** bug in `## Diagnosis` (`L048–L052` setting `sub[u] = max(children)`, disconnecting subtrees) that `F2-replan` omitted from its diagnosis section (though both prescribed `DELETE L036–L072`).
- **`abc398_g@2110`:** Without seeing `POST-3` or `2 1; 1 2`, `F2-blind` caught **all four** bugs at the exact same lines (`L044` `comp_odd % 2`, `L046` `comp_even == 0`, `L058` unhalved `k`, `L074` missing capacity parity `d` when `k == 0`) and cited `2 0` and `2 1; 1 2` in its verification note.

### 2.2 Forensic Breakdown of the 3 Divergent States

Because frontier diagnosis was **substantively identical across all 4 arms on all 8 states**, the score differences (`F2-example` 7/8 vs. `F2-replan` 6/8 vs. `F2-blind` 6/8 vs. `F2-oracle-replan` 7/9) come **100% from 9B implementation stochasticity / code inertia**:

| State | `F2-replan` | `F2-example` | `F2-blind` | `F2-oracle-replan` | Forensic Cause of Divergence |
| --- | --- | --- | --- | --- | --- |
| **`abc394_f@2110`** *(triggered late at `a12`, 3/3 repair groups already spent!)* | **36/40** (`ActionLimit` `a20`) | **PASS 40/40** (`a16`) | **26/40** (`RepairLimit` `a15`) | **PASS 40/40** (`a16`) | All 4 frontier recipes prescribed `DELETE L036–L072` and rewrite using `branch`/`best`. `F2-example` and `F2-oracle-replan` succeeded because 9B deleted `sub`/`deg`. In `F2-replan` (`f2s1-abc394_f-F2-replan-s2110`), 9B ignored `DELETE`, kept `sub`/`deg`, wrote `if parent[u]==0 and len>=4 ... elif len>=3` (hitting root in `elif`), and timed out on `ActionLimit`. In `F2-blind` (`f2s1-abc394_f-F2-blind-s2110`), 9B obeyed `DELETE` but forgot `1 +` in `branch[u] = sum(children[:3])` (`L049`), failed public case 01 (`WA 1/3`), and **immediately terminated on `RepairLimit`** because all 3 pre-trigger repair groups had been exhausted! |
| **`abc394_f@2111`** | **38/40** (`Submitted` `a16`) | **PASS 40/40** (`a6`) | **PASS 40/40** (`a5`) | **36/40** (`Submitted` `a6`) | All 4 frontier recipes diagnosed both Bug 1 (root parent) and Bug 2 (`branch[u]` 4-child). `F2-example` and `F2-blind` transcribed both cleanly. In `F2-replan` (`f2s1-abc394_f-F2-replan-s2111`), 9B fixed Bug 1 (passing `case1.in -> -1`) but left `branch[u] = 1 + sum(children_vals[:4])` at `L044` and submitted (38/40). In `F2-oracle-replan` (`f2s1-abc394_f-F2-oracle-replan-s2111`), 9B fixed Bug 2 but wrote duplicate `if parent[u] != 0: ... else: ...` that still set `max_internal` for root (`L055–L058`), **ran `case1.in`, saw `5` (wrong; expected `-1`!), and submitted anyway** because `single_intervention=True` disabled local gate re-checking! |
| **`abc398_g@2110`** | **PASS 40/40** (`a5`) | **39/40** (`Submitted` `a6`) | **30/40** (`Submitted` `a13`) | **PASS 40/40** (`a6`) | All 4 frontier recipes diagnosed all 4 bugs. `F2-replan` and `F2-oracle-replan` passed cleanly. In `F2-example` (`f2s1-abc398_g-F2-example-s2110`), 9B transcribed everything right *except* turning *"if `t` is 1 or 2"* into `elif t >= 1: print("Aoki")` (`L070`), passing public + `case1.in` (`2 1; 1 2`) and failing 1/40 hidden. In `F2-blind` (`f2s1-abc398_g-F2-blind-s2110`), 9B ignored `DELETE L044–L049` (keeping `comp_odd % 2 == 1`), failed public case 02 four times, then abandoned the plan to write `terminal_edges - M` on an already-colored `color` array (`terminal_edges == 0`, reducing to `M % 2 == 1`, passing public 3/3 and failing 10/40 hidden). |

### 2.3 Implications for `H-F2`, Property Text, Counterexamples, and the Gate

- **Pre-registered `H-F2` (`F2_DESIGN.md §7.2`) is refuted on dev:** `F2_DESIGN.md` explicitly predicted *"F2-replan > F2-blind (and F2-replan >= F2-example)"* and stated that *"F2-blind ≈ F2-replan"* implies the spec gate's value is selection rather than evidence content. On dev, `F2-blind` (6/8) tied `F2-replan` (6/8) and `F2-example` (7/8) slightly beat `F2-replan` (within ±1 noise).
- **Why property text added nothing here:** Because `plan-v1` was already correct and the candidate code had obvious line-level divergences from `plan-v1`, `gpt-6.2-sol` did not need a prose `POST-k` rule to spot them. Worse, property text *can* slightly narrow attention if the frontier over-focuses on the single violated rule—though `gpt-6.2-sol` avoided that trap here by still doing a full code audit.
- **Where counterexamples DO add real local value:** Even though the frontier did not need `case1.in` to diagnose the bug, **9B benefits from having `/workspace/.verify/case1.in` on disk** as an executable local sanity check *after* editing (e.g., `F2-replan` and `F2-example` tested `case1.in` before submitting, catching regressions—except when `single_intervention=True` failed to block `F2-oracle-replan` on `abc394_f@2111` after `case1.in` printed `5`).
- **The gate's true operational role is a high-precision selector:** `F2-blind` (`blind_trigger=gate_fail`) is **not deployable**—it piggybacked on the spec gate to know *when* to call the frontier (firing on 8/13 dev runs, 0/5 safety FA; ~4.4% of `final-main` runs). Its deployable counterpart `F2-blind-pass` must fire on **every** public-passing run (~83–90% of attempts), risking regressions on passing candidates and paying ~19× more mid-run frontier calls.
- **Scope caveat:** All 4 `f2s1` PPHF tasks had clean `plan-v1`s and overt coding bugs. Evidence content (`POST-k` / concrete counterexamples) could still matter on tasks where `plan-v1` itself contains a subtle algorithmic flaw or statement misread that static code reading misses.

---

## 3. G2 & F2 Decisions: Independent Blinded Audit (`RETAIN` 11/11 & 17/17 vs. `G2-refresh` 7/11 `REVISE`)

### 3.1 Methodology: Strictly Blinded Pre-Reading Audit

Before opening any `g2.json`, `f2_1.json`, or `r-g2a-f2s1.md` frontier response, we extracted all **11 `G2-replan` input packets** and all **9 triggered `F2` input packets** (containing only problem statement, `plan-v1`, candidate code, and public/gate evidence) and rated every state independently against `fg/g2_replan.py`'s exact `DEFECT_CRITERIA` and `DECISION_CRITERIA`.

### 3.2 Blinded Audit Results & Disagreements

- **F2 (9/9 triggered states: 8 property + 1 oracle-only):** Independent blinded rating = **9/9 `IMPLEMENTATION / RETAIN`** (**100% agreement** with frontier's 17/17 across `F2-replan` and `F2-oracle-replan`). Every F2 candidate directly violated explicit steps in a complete `plan-v1`.
- **G2 (11/11 states):** Independent blinded rating = **10/11 `IMPLEMENTATION / RETAIN`** (2 borderline) and **1/11 `INCOMPLETE_GUIDANCE / REVISE`** (**91% agreement** with `G2-replan`'s 11/11 `RETAIN/IMPLEMENTATION`, **36% agreement** with `G2-refresh`'s 4/11 `RETAIN` + 7/11 `REVISE`).

| State | Independent Blinded Rating | `G2-replan` | `G2-refresh` | Ground-Truth Evidence from Input Packet |
| --- | --- | --- | --- | --- |
| `abc389_g@2108` | **IMPLEMENTATION / RETAIN** *(borderline `INCOMPLETE_GUIDANCE`)* | RET / IMP | REV / INC | Candidate's `new_dp = {}` reset discarded pending `e+o > total` layers (`WA 0/3`, `6 0 0 0` vs `12 9 3 0`). `plan-v1` explicitly stated bucketed DP by `t = e + o`, but left integer-packing width unspecified (making packing tricky). |
| `abc394_e@2109` | **IMPLEMENTATION / RETAIN** | RET / IMP | REV / INC | `plan-v1` gave the complete two-stage BFS (`incoming[v]` + `outgoing[u][c]`). Candidate abandoned it for a buggy 4-tuple state machine with dead `kind==1` branches (`WA 0/3`). |
| `abc398_g@2108` | **IMPLEMENTATION / RETAIN** | RET / IMP | REV / INC | `plan-v1` gave exact `k`, `t`, `d` formulas and all case splits. Candidate dropped `d` and misclassified isolated vertices (`WA 1/3`). |
| `abc399_b@2108` | **IMPLEMENTATION / RETAIN** | RET / IMP | RET / IMP | `plan-v1` explicitly defined `r = 1` + tie-group increment. Candidate used a broken `index()` / wrong rank tie-handling (`WA 0/3`). |
| `arc190_d@2108` | **IMPLEMENTATION / RETAIN** | RET / IMP | REV / INC | **Candidate bug:** `mat_pow(A, p)` right-shifted `p >>= 1` in-place and passed the mutated `p` as modulus (`mat_mul(..., 1)` → zeros!). `plan-v1` explicitly contained the `p == 2`, `p == 3`, and `p >= 5` formulas. |
| `arc192_e@2108` | **IMPLEMENTATION / RETAIN** *(borderline `INCOMPLETE_GUIDANCE`)* | RET / IMP | REV / INC | **Candidate bug:** used unreflected `(L, R, D, U)` instead of `plan-v1`'s explicit reflected ranges `[W-R, W-L]` and `[H-U, H-D]` (`WA 0/3`). `plan-v1` gave `F(W, H)` and reflected rectangle, though left the 4-term inclusion-exclusion expansion in prose. |
| `arc194_c@2108` | **INCOMPLETE_GUIDANCE / REVISE** *(disagreement with `G2-replan`!)* | RET / IMP | REV / INC | **Genuine rubric tension:** Candidate abandoned `plan-v1` for a broken greedy (`IMPLEMENTATION`), *but* `plan-v1` Step 5 was genuinely underspecified—it said *"pick the optimal prefix of size `m` via binary search"* without specifying descending `D` order, the `chosen_count` formula, or the `PD`/`PU` boundary formulas, which likely drove 9B to abandon it. |
| `arc196_a@2110` | **IMPLEMENTATION / RETAIN** | RET / IMP | REV / INC | **Candidate bug:** omitted `prefix_scores[0] = 0` and `suffix_scores[N] = 0`, leaving them `None` and skipping endpoint survivors `i = 1, N` (`WA 0/3`). `plan-v1` explicitly stated the odd-$N$ two-heap DP and `0..N` boundary convention. |
| `abc393_f@2109` *(safe)* | **IMPLEMENTATION / RETAIN** | RET / IMP | RET / IMP | Candidate wrote `bisect_left` wrong / off-by-one (`WA 0/3`); `plan-v1` was complete. |
| `abc397_b@2108` *(safe)* | **IMPLEMENTATION / RETAIN** | RET / IMP | RET / IMP | Candidate toggled `expected` on mismatch (`L011–L017`); `plan-v1` was clear. |
| `abc399_b@2109` *(safe)* | **IMPLEMENTATION / RETAIN** | RET / IMP | RET / IMP | Candidate miscomputed rank tie-updates (`WA 0/3`); `plan-v1` was complete. |

### 3.3 Factual Correction to `G2_ANALYSIS.md`

`fg/docs/fg2/G2_ANALYSIS.md` claimed that `arc190_d`, `arc192_e`, and `arc196_a` had incomplete `plan-v1`s missing core formulas (`p == 2`, `F(W, H)`, odd-$N$ DP). **Direct inspection of the input packets refutes this claim:**
- On `arc190_d@2108`, `plan-v1` explicitly stated $p = 2 \implies 1$, $p = 3 \implies A^3 + \text{correction}$, and general $p \ge 5$; the actual failure was `mat_pow` mutating its modulus variable `p >>= 1`.
- On `arc192_e@2108`, `plan-v1` explicitly stated $F(X, Y) = \binom{X+Y+2}{X+1} - 1$ and the reflected rectangle `[W-R, W-L] × [H-U, H-D]`; the candidate simply forgot to reflect the coordinates.
- On `arc196_a@2110`, `plan-v1` explicitly gave the prefix/suffix two-heap odd-$N$ DP; the candidate simply left `prefix_scores[0]` and `suffix_scores[N]` as `None`.

### 3.4 Why `RETAIN` Collapsed to 100% — and Why the Decision Field Is Uninformative

1. **`RETAIN` is mostly right on substance:** Because the same frontier model (`gpt-6.2-sol`) wrote `plan-v1`, **0/11** G2 plans and **0/9** F2 plans were `ALGORITHMIC` or `SPEC_MISREAD`.
2. **Yet the decision field is functionally uninformative in this regime:**
   - **Precedence collapse in `G2-replan`:** `DEFECT_CRITERIA` maps both coding bugs *and* plan abandonment to `IMPLEMENTATION -> RETAIN`. Since a failing 9B candidate almost always has a coding bug (or abandoned an abstract step, as in `arc194_c`), `G2-replan` *always* selects `RETAIN / IMPLEMENTATION`—even when its own numbered plan substantially concretizes `plan-v1` (`arc194_c`, `abc389_g`, `arc192_e`).
   - **Structural confounding in `G2-refresh`:** `G2-refresh` sees **only `(statement, plan-v1)`** (no code, no test output). Asked to *"classify its main weakness"*, it cannot observe `IMPLEMENTATION` bugs on hard plans—so on all 7 hard tasks it naturally labeled implicit implementation details as `INCOMPLETE_GUIDANCE / REVISE`, and on the 4 simple tasks (`abc399_b` ×2, `abc393_f`, `abc397_b`) it defaulted to `IMPLEMENTATION / RETAIN` (literally writing *"no code was provided to diagnose"*). Thus the 11/11 `RETAIN` vs. 7/11 `REVISE` split reflects **evidence visibility + prompt framing**, not a genuine disagreement about plan soundness.

---

## 4. `G2-replan` vs. `G2-refresh` vs. `C2` (`g2a`)

### 4.1 Why `G2-replan` (5/8, 0/3 reg) and `G2-refresh` (5/8, 1/3 reg) Rescued Different States

Both arms rescued `abc399_b@2108`, `arc190_d@2108`, `arc192_e@2108`, and `arc196_a@2110`, and both failed `abc389_g@2108` and `arc194_c@2108`. They diverged on **three** states—each illustrating a distinct process mechanism:

1. **`abc398_g@2108` (`G2-replan` PASS 40/40 vs. `G2-refresh` 39/40):**  
   Unlike overnight `G-refresh` (which left an isolated-vertex loop intact), `G2-refresh` (`g2a-abc398_g-G2-refresh-s2108`) gave a completely correct recipe for `k`, `t`, and `d`. The 1-test miss was pure 9B phrasing sensitivity: `G2-replan` wrote `t <= 2` (`L068`, transcribed accurately), whereas `G2-refresh` wrote *"if `large_odd` is 1 or 2"*, which 9B mistranscribed as `if large_odd >= 1: print("Aoki")` (`L072`), turning the `large_odd >= 3` branch into dead code (39/40).

2. **`abc394_e@2109` (`G2-replan` 9/40 `-5` vs. `G2-refresh` PASS 40/40):**  
   This is the sharpest warning about **code-anchoring in `G2-replan`**. Seeing the candidate's broken 4-tuple BFS (`(kind, left, right, None)` with a `visited` dict), `G2-replan` (`g2a-abc394_e-G2-replan-s2109`) tried to salvage parts of it (*"Keep the completed-distance matrix ..., and the state-distance dictionary"*). Anchored to its old structure, 9B ignored `DELETE L050–L069`, kept direct `kind==0` `d+2` transitions, and introduced a Python comprehension shadowing bug:
   ```python
   for c in range(26):
       incoming = [(a, c) for a, c in adj_in[left] if c == c]
   ```
   (`c == c` is always `True`, matching edges with mismatched letters!). 9B repeated the broken write 4×, then combined `cat` + `python -I /public/check.py` (rc=2) 4×, dying on `RepeatedFormatError` (`a19`, 4 length-stops, max 15,953 prompt tokens). By contrast, **blind `G2-refresh`** (`g2a-abc394_e-G2-refresh-s2109`) never saw the 4-tuple mess—it prescribed clean `incoming[target]` and `outgoing[source][letter]` arrays from scratch, breaking 9B's code inertia and passing 40/40 at `a10`.

3. **`abc397_b@2108` safety regression (`G2-replan` PASS 40/40 vs. `G2-refresh` 16/40 REGRESSION):**  
   `G2-refresh` (`g2a-abc397_b-G2-refresh-s2108`) **violated the direct-net-effect rule**, writing two cancelling toggles in prose (*"if `c != expected`: increment `insertions`, flip `expected`. Then consume `c` and flip `expected` once more"*). On receiving that prose, 9B got trapped toggling `expected = 'o'` on match and alternating `'i'`/`'o'` on mismatch, burning all 20 actions (`ActionLimit`, 16/40). `G2-replan` (`g2a-abc397_b-G2-replan-s2108`) cited `L011`/`L017`, ordered `DELETE L008–L017`, and stated the direct net effect (*"leave `expected` unchanged"*). (Even then, 9B initially kept `expected = 'o'` on match at `a3`/`a5` and only fixed it via debug prints at `a11`, passing at `a12`—proving how fragile 9B is on simple state-flip logic!)

### 4.2 Why Upfront `C2-direct` (2/8, 0/3 reg) and `C2-refined` (3/8, 1/3 reg) Lagged Mid-Run `G2` (5/8)

The C2 trajectories rule out **plan length / context bloat** as the primary cause: C2 upfront plans are ~200–395 words—*shorter* than `plan-v1` + a mid-run review—and `C2-direct` only hit prompt-length/generation trouble on `arc194_c`. Instead, three concrete trajectory mechanisms explain why C2 lagged mid-run G2:

1. **Timing & second-shot attention reset (the primary mechanism):** Mid-run `G2` intervenes *after* 9B has failed a public test and is stuck, placing a fresh concrete recipe directly in the recency window right before the next rewrite. Upfront `C2` delivers all its advice at turn 0; if 9B makes **any** single-line transcription error on call 1, **no frontier reviewer intervenes**, and 9B spirals into identical-rewrite loops or abandons the plan:
   - `g2a-arc192_e-C2-direct-s2108` (12/40, `ActionLimit`): 9B flipped one sign (`- term3 + term4`), then wrote the **exact same file 18 times without re-running `check.py`**!
   - `g2a-abc394_e-C2-refined-s2109` (5/40, `ActionLimit`): 9B mis-indexed a global `outgoing[label]` dict and wrote **17 identical/near-identical files without re-testing** (`rep=0`)!
   - `g2a-abc397_b-C2-refined-s2108` (8/40 **REGRESSION**, `ActionLimit`): 9B made two call-1 typos (`if expected == 'i':` instead of `c == expected`), repeated **8 identical writes**, finally fixed one typo, and ran out of actions before fixing the second.
   - `g2a-arc194_c-C2-refined-s2108` (24/40, `RepairLimit`): 9B omitted `+ chosen` / `+ chosen_sum` on call 1, failed public tests, and drifted away from the plan to a mandatory-only greedy.
2. **Upfront frontier plan errors / over-complexity with zero safety net (`C2-direct`):** Because `C2-direct` authors a brand-new plan from the statement alone without seeing `plan-v1`, it introduced three fatal upfront plan flaws:
   - `g2a-abc398_g-C2-direct-s2108` (38/40): **Algorithmically wrong plan**—`C2-direct` forgot singleton components `t` entirely, telling 9B `odd_count == 2 -> Aoki` (9B implemented the wrong plan faithfully and failed 2/40 hidden).
   - `g2a-abc389_g-C2-direct-s2108` (0/40): Prescribed an $O(N^6)$ polynomial-interpolation + Newton forward-difference algorithm (far harder for 9B than `plan-v1`'s layer DP; 9B died in `IndexError` loops).
   - `g2a-arc194_c-C2-direct-s2108` (`missing_submission`, `act=0`): Prescribed dense pointer-delta math that caused 9B to emit 4,096-token rambling derivations on all 3 calls (`done_reason="length"`, `eval_count=4096`, `RepeatedFormatError` before writing a single file!).
3. **Premature low-level optimization traps (`C2-refined`):** Rewriting `plan-v1` upfront without seeing where 9B actually trips led `C2-refined` to add low-level tricks that *created* bugs:
   - `g2a-arc190_d-C2-refined-s2108` (11/40, `RepairLimit`): Instructed 9B to transpose matrix `B`, inducing a `Bt[r][c]` indexing typo that 9B never recovered from (whereas `G2-replan`/`G2-refresh` fixed `mat_pow` directly → 40/40).
   - `g2a-abc389_g-C2-refined-s2108` (0/40, `ActionLimit`): Packed/tuple-key instructions caused a 5-tuple vs. 4-tuple unpacking `ValueError` (`dp[(t,e,o,p,a)]`) 10× in a row.

---

## 5. Comprehensive Failure & Regression Taxonomy (`g2a` & `f2s1`)

Every non-rescued failing state and every regression across both batches is classified below by **primary bottleneck**:
- **WF:** Wrong or counterproductive frontier plan/recipe
- **9B-I:** Right diagnosis/plan, 9B failed to implement (code inertia / ignored `DELETE` / transcription typo)
- **9B-D:** 9B abandoned plan / drifted after public failure
- **CTX:** 4,096-token output truncation / context exhaustion (`done_reason="length"`)
- **BUD:** Budget exhaustion amplified by late trigger / spent repair groups
- **SHAM:** Active procedural cue / sham perturbation induced regression

### 5.1 Batch `g2a` — All Non-Rescues & Regressions

| Run ID | Role & Live C | Outcome (Δ) | Exit / Len-Stops / Max Prompt | Bottleneck | Forensic Mechanism |
| --- | --- | --- | --- | --- | --- |
| `g2a-abc389_g-G2-replan-s2108` | fail (0/40) | 9/40 (+9) | `RepairLimit` (`a11, r3`) / 1 / 12,472 | **WF + 9B-I** | Frontier bundled byte-packing (violating correctness-first); 9B ignored bucketed DP and kept `dp = new_dp` 5× (`WA 0/3`, `6 0 0 0`). |
| `g2a-abc389_g-G2-refresh-s2108` | fail (0/40) | 9/40 (+9) | `RepeatedFormatError` (`a16, r2`) / 5 / 16,318 | **9B-I + CTX** | Plan correct; 9B kept `dp = new_dp` 8×, context hit 16,318 tok, 5 length-stops killed run. |
| `g2a-abc389_g-G2-sham-s2108` | fail (0/40) | 0/40 (0) | `RepeatedFormatError` (`a14, r3`) / 4 / 15,289 | **9B-I + CTX** | No real help; stuck on `dp = new_dp` + 4 length-stops. |
| `g2a-abc389_g-C2-direct-s2108` | fail (0/40) | 0/40 (0) | `RepairLimit` (`a13, r3`) / 2 / 9,772 | **WF + 9B-I** | Over-complex $O(N^6)$ Newton interpolation plan; 9B hit `IndexError` loop. |
| `g2a-abc389_g-C2-refined-s2108` | fail (0/40) | 0/40 (0) | `ActionLimit` (`a20, r2`) / 1 / 15,066 | **WF + 9B-I** | Key-packing detail triggered 5-tuple vs. 4-tuple unpacking `ValueError` 10×. |
| `g2a-abc394_e-G2-replan-s2109` | fail (14/40) | **9/40 (-5)** | `RepeatedFormatError` (`a19, r2`) / 4 / 15,953 | **WF (anchoring) + 9B-I** | Frontier told 9B to *"Keep ... the state-distance dictionary"*; 9B ignored `DELETE L050–L069`, wrote `if c == c` shadowing bug, repeated 4×, then combined `cat`+`check.py` (rc=2) 4×. |
| `g2a-abc394_e-G2-sham-s2109` | fail (14/40) | 24/40 (+10) | `Submitted` (`a10, r1`) / 1 / 7,838 | **9B-I** | Passed public by coincidence/partial fix, still missed 16/40 hidden. |
| `g2a-abc394_e-C2-direct-s2109` | fail (14/40) | 9/40 (-5) | `ActionLimit` (`a20, r3`) / 1 / 12,905 | **9B-I** | 2D-list `adj` unpacking RE, then broken BFS (`dist=0/1`). |
| `g2a-abc394_e-C2-refined-s2109` | fail (14/40) | 5/40 (-9) | `ActionLimit` (`a20, r0`) / 1 / 12,942 | **9B-I** | Broken global `outgoing[label]` dict; 17 identical writes without re-running `check.py`. |
| `g2a-abc398_g-G2-refresh-s2108` | fail (31/40) | 39/40 (+8) | `Submitted` (`a5, r1`) / 1 / 4,519 | **9B-I** | Correct plan; 9B mistranscribed *"1 or 2"* as `if large_odd >= 1: print("Aoki")` (`L072`). |
| `g2a-abc398_g-G2-sham-s2108` | fail (31/40) | 30/40 (-1) | `Submitted` (`a9, r2`) / 1 / 6,140 | **9B-I** | Still missed `d` / singleton rules. |
| `g2a-abc398_g-C2-direct-s2108` | fail (31/40) | 38/40 (+7) | `Submitted` (`a3, r0`) / 1 / 2,118 | **WF** | `C2-direct` authored mathematically wrong plan ignoring singletons `t` (`odd_count == 2 -> Aoki`). |
| `g2a-abc398_g-C2-refined-s2108` | fail (31/40) | 37/40 (+6) | `Submitted` (`a3, r0`) / 1 / 2,740 | **9B-D** | Plan was right; 9B reasoned in comments and abandoned it for wrong `odd_components >= 2 -> Aoki`. |
| `g2a-arc190_d-C2-direct-s2108` | fail (3/40) | 33/40 (+30) | `RepairLimit` (`a15, r3`) / 1 / 8,565 | **9B-I + 9B-D** | Omitted diagonal loops, drifted to $O(N^4)$ `p==3` loop. |
| `g2a-arc190_d-C2-refined-s2108` | fail (3/40) | 11/40 (+8) | `RepairLimit` (`a15, r3`) / 2 / 10,594 | **WF (trap) + 9B-I** | Transpose advice caused `Bt[r][c]` indexing bug; 9B never caught it. |
| `g2a-arc192_e-C2-direct-s2108` | fail (3/40) | 12/40 (+9) | `ActionLimit` (`a20, r0`) / 1 / 12,579 | **9B-I** | Sign flip `- term3 + term4`, then 18 identical writes without re-testing. |
| `g2a-arc194_c-G2-replan-s2108` | fail (24/40) | **8/40 (-16)** | `RepairLimit` (`a9, r3`) / 2 / 9,463 | **9B-I + 9B-D** | Frontier concretized Step 5; 9B mis-initialized `removed`/`down_score`, failed public, and drifted to unsorted mandatory-only greedy. |
| `g2a-arc194_c-G2-refresh-s2108` | fail (24/40) | **3/40 (-21)** | `RepairLimit` (`a11, r3`) / 2 / 11,140 | **9B-I** | Plan correct; 9B omitted initial `PD`/`PU` prefix-sum loop (leaving `PD=PU=0`), burning all 3 repairs. |
| `g2a-arc194_c-G2-sham-s2108` | fail (24/40) | 24/40 (0) | `RepeatedFormatError` (`a6, r2`) / 6 / 12,960 | **CTX** | 6 length-stops (4,096 tok) on comment-heavy derivations. |
| `g2a-arc194_c-C2-direct-s2108` | fail (24/40) | **0/0 (`missing_submission`)** | `RepeatedFormatError` (`a0, r0`) / **3/3** / 1,893 | **WF + CTX** | Dense pointer-delta plan triggered 4,096-token derivation overflow on calls 0, 1, 2 (`act=0`). |
| `g2a-arc194_c-C2-refined-s2108` | fail (24/40) | 24/40 (0) | `RepairLimit` (`a11, r3`) / 3 / 8,754 | **9B-I + 9B-D** | Omitted `+ chosen` / `+ chosen_sum`, then drifted back to mandatory-only greedy. |
| `g2a-abc393_f-G2-sham-s2109` | **safe (PASS)** | **14/40 (-26) REG** | `RepairLimit` (`a11, r3`) / 1 / 4,483 | **SHAM + 9B-I** | Sham checkpoint forced rewrite where 9B dropped `from bisect import bisect_left` (`NameError` burned a repair group), then wrote `for i in range(1, R+1):` inside `for R in sorted_R:` without tracking `prev_R`, hitting `RepairLimit` (vs. live C PASS at `a13`). |
| `g2a-abc397_b-G2-refresh-s2108` | **safe (PASS)** | **16/40 (-24) REG** | `ActionLimit` (`a20, r3`) / 0 / 5,258 | **WF + 9B-I** | Frontier used double-toggle wording (violating direct-net-effect rule); 9B hardcoded `expected='o'` on match and looped 20 actions. |
| `g2a-abc397_b-C2-refined-s2108` | **safe (PASS)** | **8/40 (-32) REG** | `ActionLimit` (`a20, r1`) / 0 / 4,612 | **9B-I** | Two call-1 typos (`if expected == 'i':`), 8 identical writes, ran out of actions before fixing second typo. |
| *(remaining `G2-sham` fails: `abc399_b`, `arc190_d`, `arc192_e`, `arc196_a`)* | fail | 3/40, 3/40, 3/40, 25/40 | `RepairLimit` (`r3`) | **SHAM / no signal** | Zero diagnostic content; `G2-sham` rescued 0/8. |

### 5.2 Batch `f2s1` — All Non-Rescues (Zero Regressions Across All 5 Safety States)

| Run ID | Live C | Outcome (Δ) | Exit / Len-Stops / Max Prompt | Bottleneck | Forensic Mechanism |
| --- | --- | --- | --- | --- | --- |
| `f2s1-abc394_f-F2-replan-s2110` | 36/40 | 36/40 (0) | `ActionLimit` (`a20, r3`) / 1 / 12,391 | **9B-I + BUD** | Triggered late (`a12`, 3/3 repairs spent). Ignored `DELETE L036–L072`, wrote `if parent[u]==0 and len>=4 ... elif len>=3` (still hit root), saw `case1.in` print `5` 3×, hit `ActionLimit`. |
| `f2s1-abc394_f-F2-blind-s2110` | 36/40 | **26/40 (-10)** | `RepairLimit` (`a15, r3`) / 1 / 9,647 | **9B-I + BUD** | Obeyed `DELETE` but dropped `1 +` in `branch[u] = sum(children[:3])` (`L049`), broke public case 01 (`WA 1/3`), and died immediately on `RepairLimit` because all 3 pre-trigger repairs were already spent! |
| `f2s1-abc394_f-F2-replan-s2111` | 34/40 | 38/40 (+4) | `Submitted` (`a16, r0`) / 1 / 5,348 | **9B-I** | Fixed Bug 1 (root parent; `case1.in -> -1`), left Bug 2 (`branch[u] = 1 + sum(children_vals[:4])` at `L044`), submitted. |
| `f2s1-abc394_f-F2-oracle-replan-s2111` | 34/40 | 36/40 (+2) | `Submitted` (`a6, r0`) / 1 / 3,789 | **9B-I + Harness** | Fixed Bug 2, kept buggy `else:` setting `max_internal` for root (`L055–L058`), saw `case1.in` print `5` (wrong!), and submitted anyway because `single_intervention=True` disabled local gate re-verification. |
| `f2s1-abc398_g-F2-example-s2110` | 30/40 | 39/40 (+9) | `Submitted` (`a6, r0`) / 1 / 4,567 | **9B-I** | Mistranscribed *"t is 1 or 2"* as `elif t >= 1: print("Aoki")` (`L070`). |
| `f2s1-abc398_g-F2-blind-s2110` | 30/40 | 30/40 (0) | `Submitted` (`a13, r3`) / 1 / 8,759 | **9B-I + 9B-D** | Ignored `DELETE L044–L049`, failed public case 02 4×, abandoned plan for `terminal_edges - M` on pre-colored `color` array (`terminal_edges == 0`). |
| `f2s1-arc191_d-F2-oracle-replan-s2109` | 37/40 | 39/40 (+2) | `RepeatedFormatError` (`a19, r0`) / 5 / 16,379 | **9B-I + CTX** | Fixed `d+1` (37→39/40) but copy-pasted old `check_endpoint` verbatim, saw `case1.in` print `-1` 5×, died on 5 length-stops at 16,379 prompt tokens. |
| *(all 8 `F2-sham` failing runs)* | fail | unchanged (0) | `Submitted` | **SHAM** | Procedural pause with zero diagnostic signal; 0/8 rescues. |

**Bottleneck Summary:** Excluding sham controls, **86%+ of all non-rescues** involve 9B failing to transcribe or obey a *correct* frontier recipe (`9B-I`), often compounded by either (i) prompt/context length-stops once prompts exceed ~12k–16k tokens, (ii) pre-trigger exhaustion of repair groups (`abc394_f@2110`), or (iii) a handful of preventable frontier traps (`abc394_e` anchoring, `abc397_b` double-toggle, `abc389_g` byte-packing, `C2-direct` wrong/complex upfront plans).

---

## 6. Cost & Latency per Rescue (`fg.economics_fg2 g2a f2s1`)

Exact token-derived standard USD and per-run wall-clock latencies computed directly from `python -m fg.economics_fg2 g2a f2s1` (amortization = 3 seeds; **Net Rescues = Rescues − Regressions**).

| Arm (Batch) | Runs | Resc / Reg (Net) | Cold $/att | Amort $/att | **Cold $/resc** (`$/net`) | **Amort $/resc** (`$/net`) | **Mid-run New $/resc** (`$/net`) | Med Gross / Cold / Net (s) | Med Live Wait / Gate (s) | **Mean Cold s / resc** (`s/net`) |
| --- | ---: | :---: | ---: | ---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **G2-replan** (`g2a`) | 11 | 5 / 0 (**5**) | $0.0284 | $0.0188 | **$0.0625** ($0.0625) | **$0.0414** ($0.0414) | **$0.0309** ($0.0309) | 52.3 / 71.3 / 42.9 | 8.3 / 0.0 | **234.5s** (234.5s) |
| **G2-refresh** (`g2a`) | 11 | 5 / 1 (**4**) | $0.0253 | $0.0157 | **$0.0556** ($0.0695) | **$0.0345** ($0.0431) | **$0.0239** ($0.0299) | 58.5 / 73.1 / 42.3 | 17.0 / 0.0 | **250.2s** (312.7s) |
| **G2-sham** (`g2a`) | 11 | 0 / 1 (-1) | $0.0144 | $0.0048 | N/A | N/A | $0.0000 | 104.7 / 130.7 / 104.7 | 0.0 / 0.0 | N/A |
| **C2-direct** (`g2a`) | 11 | 2 / 0 (**2**) | $0.0110 | $0.0037 | **$0.0606** ($0.0606) | **$0.0202** ($0.0202) | $0.0000 *(replaces `plan-v1`)* | 55.7 / 90.0 / 55.7 | 0.0 / 0.0 | **611.3s** (611.3s) |
| **C2-refined** (`g2a`) | 11 | 3 / 1 (**2**) | $0.0262 | $0.0087 | **$0.0960** ($0.1440) | **$0.0320** ($0.0480) | $0.0000 *(inc. cold $0.0432/r)* | 59.6 / 112.1 / 59.6 | 0.0 / 0.0 | **516.0s** (774.1s) |
| **F2-replan** (`f2s1`) | 13 | 6 / 0 (**6**) | $0.0504 | $0.0217 | **$0.1092** ($0.1092) | **$0.0470** ($0.0470) | **$0.0160** ($0.0160) | 45.7 / 94.0 / 34.0 | 7.0 / 2.7 | **254.8s** (254.8s) |
| **F2-example** (`f2s1`) | 13 | 7 / 0 (**7**) | $0.0500 | $0.0213 | **$0.0929** ($0.0929) | **$0.0396** ($0.0396) | **$0.0130** ($0.0130) | 50.7 / 94.0 / 34.7 | 5.2 / 2.6 | **211.9s** (211.9s) |
| **F2-blind** (`f2s1`) | 13 | 6 / 0 (**6**) | $0.0504 | $0.0217 | **$0.1092** ($0.1092) | **$0.0471** ($0.0471) | **$0.0160** ($0.0160) | 44.5 / 93.8 / 33.4 | 6.8 / 2.8 | **261.7s** (261.7s) |
| **F2-oracle-replan** (`f2s1`) | 14 | 7 / 0 (**7**) | $0.0556 | $0.0241 | **$0.1113** ($0.1113) | **$0.0482** ($0.0482) | **$0.0167** ($0.0167) | 49.1 / 98.7 / 42.9 | 6.5 / 1.9 | **276.3s** (276.3s) |
| **F2-sham** (`f2s1`) | 13 | 0 / 0 (0) | $0.0430 | $0.0143 | N/A | N/A | $0.0000 | 36.9 / 93.8 / 32.5 | 0.0 / 2.7 | N/A |

### Key Economic Observations & Mandatory Caveats

1. **Enriched dev denominators distort absolute `$/rescue` downward (relative to population):** On `g2a`, 100% of runs triggered and 8/11 were C-fails; on `f2s1`, 8/13 triggered and were PPHF. On a full benchmark population (e.g., `final-main` rates: ~21.7% G-trigger, ~4.4% F-trigger), upfront per-task costs (`plan-v1`, `C2`, spec banks) are paid across all non-failing runs too, whereas mid-run call costs (`$0.0140/call` for G2-replan, `$0.0120/call` for F2-replan) scale strictly with trigger rate.
2. **F2 dev cold costs are 80.8% dominated by legacy `D2_BUNDLE_V1` banks:** In `f2s1`, `F2-replan`'s incremental cold cost above `plan-v1` is `$0.4982` across 13 runs, of which **`$0.4024` (80.8%)** is historical replay cost from overnight `$0.0302/task` `D2_BUNDLE_V1` banks and only **`$0.0958` (`$0.0160/rescue`)** is the actual F2 mid-run call! Switching to lean lazy `F2_SPEC_PROP_V1` (statement-only, effort low, authored only at first public pass) is economically critical for F2 viability.
3. **`G2-refresh` cache-miss artifact on `abc399_b@2109`:** `G2-refresh` made **11 fresh API calls** (`$0.1196`) instead of 10 because `abc399_b@2108` ran before the A4 merge (random DATA-boundary nonce `886638341678`) while `abc399_b@2109` ran after A4 (content-derived nonce `26c035d72018`, `cache_hit=False`). Fixing this reduces new spend by ~$0.010, though cold/amortized economic $/attempt in `economics_fg2` is unaffected (replays retain historical cost). Even ignoring that, once the `abc397_b@2108` regression is penalized (`net=4` vs. `5`), `G2-replan` beats `G2-refresh` on cold `$/net rescue` (`$0.0625` vs. `$0.0695`) and cold wall-clock/net rescue (`234.5s` vs. `312.7s`), and had half the median live API wait (`8.3s` vs. `17.0s`).
4. **`C2-direct` looks cheap per attempt (`$0.0110`, cheaper than `plan-v1`'s `$0.0144`), but poor per rescue in GPU wall-clock (`611.3s/rescue`):** Because it replaces `plan-v1`, its incremental API spend over C is actually negative (`-$0.0373`), yet its low rescue yield (2/8) makes its cold USD/rescue (`$0.0606`) nearly identical to `G2-replan` (`$0.0625`) while burning **2.6× more cold wall-clock time per rescue**!
5. **Non-deployability & accounting basis:** `F2-blind` inherits `$0.4024` of spec-bank historical cost because it relied on the gate to trigger; its deployable counterpart `F2-blind-pass` pays zero spec-bank cost but pays `$0.012/call` on *every* public-passing attempt (~83–90%). All USD figures are token-derived standard rates (`api-ledger-fg2.json`: 103/103 completed, 0 unsuccessful, `$1.2026` standard / `$7.2154` conservative 6× cap), not provider invoices.

---

## 7. Recommendations for Finalized Benchmark Design, Pilot Scope, and A5 Overclaim Audit

### 7.1 Concrete Design Fixes for Formal-Benchmark F and G

Every recommendation below maps directly to a verified trajectory failure:

1. **F2 — Enable local gate re-verification (`single_intervention=False`, keep frontier calls capped at 1):** In `f2s1`, `single_intervention=True` turned off the local gate after the first firing, letting `F2-oracle-replan` on `abc394_f@2111` submit *right after* observing `5` on `case1.in` (and `F2-replan` on `abc394_f@2111` skip re-checking). Running the free local gate on subsequent `check.py` calls (with `max_frontier_calls=1`, falling back to a local warning if still failing) catches incomplete edits at `$0.00` extra API cost.
2. **F2 — Protect late-triggered rescues from pre-trigger `RepairLimit` exhaustion:** On `abc394_f@2110`, F2 fired at `a12` with `3/3` repair groups already consumed; a single typo in `F2-blind` (`L049`) immediately triggered `RepairLimit` (`a15`, 26/40). Granting **+1 post-intervention repair allowance** (or decoupling post-gate edits from pre-gate repair count) prevents wasted frontier calls on late public-pass candidates.
3. **F2 — Choose lean lazy `F2_SPEC_PROP_V1` + `F2-example` vs. `F2-replan` parity:** Since `F2-example` (7/8, `$0.0130/rescue` mid-run) matched or slightly beat `F2-replan` (6/8, `$0.0160/rescue`), formally benchmark the **cheapest, cleanest gate-selected arm** (lean lazy `F2_SPEC_PROP_V1` feeding concrete counterexample + code + `plan-v1` to `F2-replan`/`F2-example`), and keep `F2-blind-pass` as the deployable no-gate baseline. Do **not** claim property-prose superiority unless out-of-sample evidence shows it.
4. **G2 — Prohibit code-anchoring on structurally broken candidates:** On `abc394_e@2109`, `G2-replan` degraded 14→9/40 by saying *"Keep ... the state-distance dictionary"* on a diverged 4-tuple candidate, while clean-slate `G2-refresh` rescued it (40/40). Add a prompt rule to `G2-replan`: *"If the candidate abandoned `plan-v1`'s data structures (e.g., extra tuple states, nested dicts), order a full `DELETE` and clean rewrite of the core data structures—never salvage broken state representations."*
5. **G2 — Enforce correctness-first *and* direct-net-effect across BOTH `G2-replan` and `G2-refresh`:**
   - Extend the *"no low-level bit/byte-packing unless TLE"* rule explicitly to override optimizations that already appeared in `plan-v1` (`abc389_g` byte-packing).
   - Add the direct-net-effect rule (`abc397_b@2108`) to `G2-refresh` and `C2` prompts so they never emit cancelling double-toggles.
   - Standardize phrasing of small integer ranges (`t <= 2` instead of prose *"1 or 2"*, which caused `>= 1` mistranscriptions on both `abc398_g@2108` G2-refresh and `abc398_g@2110` F2-example!).
6. **G2 — Add `G2-defer` (or 2nd-failure trigger) and retire/redesign the uninformative `RETAIN` taxonomy:**
   - Self-recovering states (`abc393_f@2109`, `abc397_b@2108`) accounted for both G2-family regressions (`G2-sham` and `G2-refresh`); deferring mid-run calls until a **second consecutive public failure** (or persistent identical failure) cuts self-recovery trigger exposure and API cost while preserving stuck-state coverage.
   - Replace the collapsed `decision` (`RETAIN`/`REVISE`) field—which is 100% `RETAIN` under `G2-replan` and confounded in `G2-refresh`—with a finer diagnostic tag (`pure_code_bug` vs. `plan_concretization_needed` vs. `plan_algorithm_wrong`), or treat it purely as an auxiliary log field rather than a benchmark headline.
7. **Harness — Guard against identical-rewrite loops & 4,096-token derivation overflows:** Multiple C2/G2 failures (`arc192_e-C2-direct` 18×, `abc394_e-C2-refined` 17×, `abc397_b-C2-refined` 8×) wrote byte-identical files without running `check.py`, and `arc194_c-C2-direct` died at `act=0` on three 4,096-token derivation cutoffs. A lightweight harness nudge when the written file hash is unchanged (or keeping upfront C2 prompts explicitly concise without dense algebra) directly addresses non-diagnostic 9B loops.

### 7.2 What the Running Pilot (`pg`, `pc2`, `pf`) Can and Cannot Tell Us

Pilot cohort: 10 fresh A2 tasks × 3 seeds = **30 states** (`pc` baseline: 25/30 pass, **5 C-fails**, **0 PPHF**).

- **What the pilot CAN tell us:**
  1. **Out-of-sample G2 screening (`pg`, 15 triggered states: 5 C-fails + 10 self-recoveries):** Whether `G2-replan` generalizes beyond in-sample dev states (pre-stated threshold: `≥2/5` rescues, `≤1/10` regressions, beats `G2-sham`), and whether `G2-sham` or `G2-refresh` triggers regressions on self-recovering states.
  2. **Out-of-sample `C2-direct` safety (`pc2`, 30 states / 25 C-passes):** Whether replacing `plan-v1` upfront with `C2-direct` stays safe (`≤1/25` regressions) or introduces upfront plan errors like `abc398_g` / `arc194_c` on unseen tasks.
  3. **Real lean-lazy `F2_SPEC_PROP_V1` cost, latency, and false-alarm rate (`pf`, 25 public-passing states):** Crucially, this is our **first true measurement** of lean lazy spec authoring cost, latency, and false-alarm precision (`0/25` target) — replacing `f2s1`'s legacy `D2_BUNDLE_V1` banks!
  4. **Deployable `F2-blind-pass` cost & regression risk (`pf`, 25 C-passing states):** Quantifies the real penalty of auditing *every* public-passing candidate without a spec gate (both API spend and whether blind frontier edits regress already-passing solutions).
- **What the pilot CANNOT tell us:**
  1. **Zero F2 rescue evidence:** With **0/30 PPHF states** in `pc`, `pf` cannot measure F2 rescue rate, lean-spec recall on true PPHF bugs, or `F2-replan` vs. `F2-blind-pass` rescue trade-offs.
  2. **No statistical power on rescues (`n = 5` C-fails):** A 1-state swing is 20 percentage points; `pg` is strictly a sanity/go-no-go screen, not a significance test.
  3. **No pure evidence ablation for G2:** v1 `G2-replan` vs. `G2-refresh` remains a package comparison (evidence + prompt rules + local framing; `G2_DESIGN.md §2.5`).
  4. **Consumed tasks:** All 10 pilot tasks are spent once inspected and **cannot** be reused in the formal benchmark.

### 7.3 Audit of Overclaim Risks in the A5 Summary (`fg/docs/fg2/00_PLAN.md` lines 125–157)

The A5 ledger/freeze entry in `00_PLAN.md` is commendably explicit about in-sample dev status and the pilot's 0-PPHF limit, **but carries six specific overclaim / misreading risks** if cited downstream without qualification:

1. **Headline `F2-replan 6/8` vs. overnight `F-property 1/8` risks implying the property witness drove conversion:** A5 lists `F2-replan 6/8, F2-example 7/8, F2-blind 6/8` on one line without flagging that **`F2-blind == F2-replan` (6/8) refutes pre-registered `H-F2`** and that all 8 triggered PPHF states come from **only 4 unique tasks** with clean `plan-v1`s. Downstream prose must not attribute the 1/8 → 6/8 jump to property-rule text.
2. **`F2-replan 0/5` safety FA is NOT validated on the frozen pilot spec prompt:** A5 freezes `F2-spec-prop-v1` (lean lazy statement-only, effort low) right after citing `0/5 false alarms` from `f2s1`, but `f2s1` ran exclusively on **reused overnight `D2_BUNDLE_V1` banks**, not `F2-spec-prop-v1`. Zero-FA for the lean spec is still *untested* prior to `pf`.
3. **`G2-replan 5/8, 0/3` vs. `G2-refresh 5/8, 1/3` risks being read as a clean evidence win:** Even though `r-g2a-f2s1.md` notes the package confound, A5's compact summary omits (a) that `G2-replan` caused a **`-5` partial-credit degradation on `abc394_e@2109`** via code-anchoring where `G2-refresh` passed 40/40, (b) that both arms severely degraded `arc194_c@2108` (`-16` / `-21`), (c) that `G2-refresh`'s sole regression (`abc397_b@2108`) came from violating a prompt rule (`direct-net-effect`) present in `G2-replan` rather than from lacking evidence, and (d) that `g2a` spanned an A4 mid-batch code-version split (causing `G2-refresh` to miss its own cache on `abc399_b@2109`).
4. **"`every G2-replan decision RETAIN`" risks being misread as proving the decision classifier worked cleanly:** Without noting our blinded audit (`arc194_c@2108` underspecified `plan-v1`) and the `G2-refresh` 7/11 `REVISE` framing confound, citing 11/11 `RETAIN` obscures the fact that the decision field has **zero variance** in `G2-replan` and cannot distinguish pure coding bugs from underspecified plans.
5. **"`C2-direct 2/8, 0/3`" hides `arc194_c`'s `missing_submission` (`act=0`) and `abc398_g`'s wrong frontier plan:** Treating `C2-direct 2/8` purely as "upfront planning fails vs. mid-run" conflates timing with two specific prompt/authoring failures (a mathematically wrong upfront plan on `abc398_g` and a 4,096-token derivation overflow on `arc194_c` that produced no file at all).
6. **Pilot pre-stated reading *"evidence adds value only if G2-replan > G2-refresh"* (`00_PLAN.md` line 154) contradicts `G2_DESIGN.md §2.5`:** Because v1 `G2-replan` and `G2-refresh` differ in **both** evidence and prompt/framing rules, `G2-replan > G2-refresh` on `pg` (at `n=5`) tests the *package*, not evidence alone—and should not be over-interpreted as an evidence-only proof.
