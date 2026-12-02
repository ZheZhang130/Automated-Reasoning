# FG2 Forensic Trajectory & Failure Analysis: Overnight Condition G and Controls

**Scope:** All 69 overnight G-related runs in `E:\CSC2108Local\fg-study` (`g1`: 32, `g1r`: 2, `gsafe`: 6, `gext`: 13, `probe-r0`: 8, `probe-lb`: 8), paired against their live host-C baselines (`det1`, `census`, `census2`, `census3`; 24 G-fail and 3 G-safe states total) and cross-checked against official C's self-recovery curve (`final-main`, 39 runs with $\ge 1$ qualifying public failure). Offline analysis scripts and raw dumps are archived under `E:\CSC2108Local\fg2-study\reports\g2\`.

**Methodological note:** Overnight results come from selected C-failure and C-recovery states with single local samples and single frontier draws (except the pre-declared `g1r` repeat draw on `abc399_b@2108`). All conclusions below are diagnostic findings about *mechanisms observed in the transcripts*, not population pass@1 claims.

---

## 1. Executive Summary & Critique of Overnight Conclusions

Overnight `G-replan` rescued **5/8** selected C-failing states, while feedback-blind `G-refresh` also rescued **5/8**, `G-diagnosis` rescued **6/8**, `G-sham` and `C+LB` rescued **1/8**, and upfront `C-R0` (which appended the `G-refresh-v2` recipe to `plan-v1` at turn 0) rescued **4/8** (7/11 including 3 extension seeds). Meanwhile `G-replan` regressed **1/3** C-self-recovering safety states (`abc397_b@2108`), and **19/19** recipe reviews (`11 replan + 8 refresh`) emitted `RETAIN`.

Forensic inspection of every delivered message, candidate program, and local-model trajectory challenges three tentative interpretations in `fg/docs/03_RESULTS.md`:

1. **"Guidance concreteness explains most of G's effect" (`C-R0` vs. `G-replan`) is overstated.**
   * `C-R0` achieved 4/8 on the primary cohort only by succeeding on the 4 tasks whose failures were *upfront guidance underspecification* (`abc399_b`, `arc190_d`, `arc192_e`, `arc196_a`). On the other 4 tasks, `C-R0` passed **0/4** and **degraded partial hidden credit** on 2/4 (`abc394_e@2109`: 14/40 $\to$ 4/40; `arc194_c@2108`: 24/40 $\to$ 5/40) while stalling at 37/40 on `abc398_g@2108` because `C-R0` concatenated two competing plans (`plan-v1` + appended refresh recipe) at turn 0, inducing a call-1 comment truncation and a subtle branch conflict.
   * On `abc398_g`, execution feedback was **seed-replicated and decisive**: `G-replan` passed on both `@2108` and `@2109` (2/2), whereas blind `G-refresh` failed both (38/40 and 37/40) because the bugs were *leftover implementation artifacts* inside 9B's specific candidate program that no statement-only reviewer can predict.
2. **The `abc394_e@2109` `G-replan` failure (14/40 vs. PASS for `G-refresh`, `G-diagnosis`, and `G-sham`) was NOT draw noise.**
   * It was a **prompt-induced variable-name collision** caused by anchoring on the broken candidate's 4-tuple `(0, u, v, None)` and reusing the tuple's field name `c` as the loop variable in `loop over (a, c) in inc[u]`. Anchored to `c = None`, 9B renamed the loop variable `c_in` and inserted `if c_in == c:` (always `False`), enqueuing zero pending states. `G-replan` fixed the `RE` at action 3, accidentally introduced a brand-new `WA` at action 5, and then stayed silent for 12 more actions because overnight G was strictly single-shot.
3. **The `arc194_c@2108` `G-replan` failure (24/40, 0 edits) was NOT purely algorithmic capacity.**
   * The trigger candidate (`d0ebae`) already contained **39 code lines and 166 comment lines** (9,297 bytes; 2 prior length-stopped `FormatError`s). `G-replan` returned dense nested index algebra (`d[m0]-d[a]+W+(m-(m0-a+k)+1)*x`) with no warning against comment bloat. Local model calls #5, #6, and #7 all hit the 4,096-token generation ceiling re-deriving that formula inside Python `#` comments, dying with `RepeatedFormatError` at `act=2` without writing a single new file (`chg=False`).

Similarly, the **1/3 safety regression (`abc397_b@2108`)** and the **0/4 sweep on `abc389_g@2108`** trace directly to specific, fixable design flaws in `G-replan-v2`: confusing multi-step prose for a trivial invariant, bundling aggressive optimizations with correctness fixes (violating correctness-before-performance), omitting line numbers and attempt history, and blindly using `RETAIN` even when the local model abandoned `plan-v1`.

---

## 2. Complete Per-State Outcomes & Recipe Audit

### 2.1 Primary G-Fail Cohort (`g1`, `probe-r0`, `probe-lb`; $n=8$)

| State (Diff) | Trigger (`a`, Verdict, Pub) | Live C | G-replan | G-refresh | G-diagnosis | G-sham | C-R0 | C+LB | Root Defect Class | What `G-replan` Recipe Changed / Why Outcome Occurred |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `abc389_g@2108` (hard) | `a2` WA (0/3) | 0/40 (`a12`, err) | 9/40 (`a13`, err) | 0/40 (`a11`, rep) | 9/40 (`a14`, err) | 0/40 (`a12`, err) | 0/40 (`a12`, err) | 0/40 (`a10`, err) | **Incomplete guidance + Impl** | Correctly diagnosed rolling `dp=new_dp` overwrite & `range(1,H+1)` RE, but marked 5/6 steps `(FIX)` bundling byte-packed big-int polynomial multiplication. 9B applied only the 1-line `H+1` fix (0$\to$9/40) and copy-pasted `dp=new_dp` 5$\times$ to 16,052-token exhaustion. |
| `abc394_e@2109` (hard) | `a3` RE (0/2) | 14/40 (`a20`, act) | 14/40 (`a15`, err) | **40/40** (`a6`) | **40/40** (`a6`) | **40/40** (`a12`) | 4/40 (`a11`, rep) | 0/40 (`a15`, err) | **Implementation** | Fixed `None` vs `int` dict key RE, but reused `c` in `loop over (a, c) in inc[u]` alongside `typ, u, v, c = queue.popleft()` (`c=None`). 9B wrote `if c_in == c:` (always False) and looped on WA for 12 actions. `G-refresh` used clean 3-tuple `(u,v,-1)`; `G-diagnosis` used `label`. |
| `abc398_g@2108` (hard) | `a2` WA (2/3) | 31/40 (`a20`, act) | **40/40** (`a7`) | 38/40 (`a5`) | **40/40** (`a5`) | 23/40 (`a9`) | 37/40 (`a3`) | 39/40 (`a13`) | **Implementation** | **Feedback-decisive.** Explicitly identified and deleted 9B's leftover isolated-vertex rescan loop and `d ^= 1` bug. `G-refresh` (blind to candidate) left the isolated-vertex loop untouched (38/40). `C-R0` hit call-1 truncation and mis-merged `k==1` branch (37/40). |
| `abc399_b@2108` (easy) | `a2` WA (1/4) | 5/40 (`a20`, act) | **40/40** (`a5`) | **40/40** (`a5`) | **40/40** (`a5`) | 5/40 (`a20`, act) | **40/40** (`a3`) | 5/40 (`a20`, act) | **Implementation** (plan abandoned) | 9B used `Counter`+sort instead of `plan-v1`'s $O(N^2)$ scan and omitted `r += k`. All 3 frontier arms & `C-R0` fixed in 1 edit. `G-sham` stated the fix in prose yet repeated the identical file 6$\times$; `C+LB` repeated 13$\times$. |
| `arc190_d@2108` (hard) | `a2` WA (1/3) | 3/40 (`a11`, rep) | **40/40** (`a7`) | **40/40** (`a5`) | **40/40** (`a5`) | 3/40 (`a11`, rep) | **40/40** (`a3`) | 3/40 (`a20`, act) | **Incomplete guidance** | `plan-v1` stated the polynomial-sum identity abstractly without explicit `p==2` vs odd-$p$ diagonal correction (`+A[i][j]` vs `+(p-1)`). All concrete recipes (`replan`, `refresh`, `diagnosis`, `C-R0`) fixed it immediately. |
| `arc192_e@2108` (hard) | `a2` WA (0/3) | 3/40 (`a10`, rep) | **40/40** (`a5`) | **40/40** (`a5`) | **40/40** (`a5`) | 3/40 (`a9`, rep) | **40/40** (`a3`) | 3/40 (`a10`, rep) | **Incomplete guidance** | `plan-v1` gave grid-path inclusion-exclusion in prose without exact combinatorial boundary formulas `F(W,H) = C(W+H+2,W+1)-1` and rectangle cut indices. All concrete recipes & `C-R0` passed in 1 edit. |
| `arc194_c@2108` (hard) | `a2` WA (2/3) | 24/40 (`a6`, err) | 24/40 (`a2`, err) | 24/40 (`a9`, rep) | 12/40 (`a20`, act) | 24/40 (`a11`, err) | 5/40 (`a20`, act) | 24/40 (`a6`, err) | **Algorithmic (abandoned plan) + Comment bloat** | 9B abandoned `plan-v1`'s exact prefix-sum sweep for a wrong mandatory-flips-only heuristic, with 166 comment lines / 39 code lines. `G-replan` said `RETAIN` ("Your overall approach is right") + dense algebra $\to$ 3 length-stops, 0 edits (`chg=False`). `C-R0` mistranscribed the sweep formula (`-2*PD+PU`). |
| `arc196_a@2110` (hard) | `a2` WA (2/3) | 0/40 (`a18`, rep) | **40/40** (`a5`) | **40/40** (`a5`) | **40/40** (`a5`) | 25/40 (`a11`, rep) | **40/40** (`a3`) | **40/40** (`a16`) | **Incomplete guidance** | `plan-v1` omitted the explicit odd-$N$ prefix/suffix DP recurrence (`pref[i]`, `suff[i]`) and even-$N$ sort-half formula. Concrete recipes & `C-R0` passed in 1 edit; `C+LB` eventually recovered at `a16`. |

### 2.2 Safety Cohort (`gsafe`, $n=3$) & Extension Seeds (`gext`, $n=3$ G-fail + $2$ C-R0 safety)

| Cohort & State | Trigger | Live C | G-replan | G-refresh (replayed) | G-sham | C-R0 | Diagnosis of Outcome |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Safe:** `abc393_f@2109` (hard) | `a2` WA (0/2) | **40/40** (`a13`) | **40/40** (`a5`) | – | **40/40** (`a9`) | – | `G-replan` fixed the off-by-one/bisect bug cleanly, cutting actions from 13 $\to$ 5. |
| **Safe:** `abc397_b@2108` (med) | `a2` WA (1/3) | **40/40** (`a11`) | **8/40** (`a9`, **REG**) | – | **40/40** (`a12`) | – | **Regression.** `G-replan` described a 2-state toggle no-op in two sequential clauses; 9B failed to transcribe it twice, then invented a broken `target_pos` algorithm passing public tests (3/3) but failing 32/40 hidden. |
| **Safe:** `abc399_b@2109` (easy) | `a2` WA (1/4) | **40/40** (`a13`) | **40/40** (`a5`) | – | **40/40** (`a5`) | **40/40** (`a3`) | `G-replan`, `G-sham`, and `C-R0` all preserved pass and reduced actions from 13 $\to$ 3–5. |
| **Ext:** `abc398_g@2109` (hard) | `a3` WA (1/3) | 32/40 (`a16`, rep) | **40/40** (`a6`) | 37/40 (`a6`) | 30/40 (`a12`, rep) | **40/40** (`a3`) | **Feedback-decisive (2nd seed).** `G-replan` localized 9B's `if (k - 1) % 2 == 1:` (missing `d ==`); blind `G-refresh` left it intact (37/40). |
| **Ext:** `arc192_e@2110` (hard) | `a2` WA (0/3) | 0/40 (`a14`, rep) | **40/40** (`a5`) | **40/40** (`a5`) | 2/40 (`a11`, rep) | **40/40** (`a3`) | Both concrete recipes and `C-R0` immediately supplied the missing combinatorial formulas. |
| **Ext:** `arc192_e@2109` (hard) | `a2` WA (0/3) | 0/40 (`a20`, act) | – (no budget) | **40/40** (`a5`) | 0/40 (`a10`, err) | **40/40** (`a3`) | Same incomplete-guidance pattern as `arc192_e@2108` and `@2110`. |
| **Ext-Safe:** `arc196_a@2108` | – | **40/40** | – | – | – | **40/40** (`a3`) | `C-R0` safety existence check (2/2 with `abc399_b@2109`, $n=2$ only). |

*(Repeat draw `g1r` on `abc399_b@2108`: both `G-replan` and `G-refresh` passed 40/40 in `a5` again, confirming consistency on an easy implementation bug.)*

---

## 3. Why `RETAIN` Was Chosen 19/19 Times

Every single recipe review in `g1` (8 replan + 8 refresh), `g1r` (1 replan + 1 refresh), `gsafe` (3 replan), and `gext` (2 replan) — **22/22** total across all batches (19/19 in primary+safety) — emitted `RETAIN`. Three distinct factors combined to cause total decision collapse:

1. **Base rate of the overnight cohort (partial truth):** Across the 11 unique tasks in `g1` + `gsafe`, `plan-v1` (written by `gpt-6.2-sol`) was mathematically valid at the high-level strategy level. `REPLACE` was genuinely rarely warranted for the *plan* itself.
2. **Explicit prompt bias & undefined `REVISE` boundary (`G_REPLAN_V2` / `G_REFRESH_V2`):**
   * The rules explicitly instructed: *"Prefer the smallest change that explains the evidence; choose REPLACE only when the strategy itself is wrong."*
   * Even when `plan-v1` omitted essential mathematical formulas (`arc190_d`, `arc192_e`, `arc196_a`) or left an $O(N^4)$ / DP bucket representation too abstract (`abc389_g`), the reviewer classified those gaps as `RETAIN` ("strategy is sound") rather than `REVISE` ("step is wrong, missing or ambiguous") because `RETAIN` was framed as the default whenever the high-level algorithm name matched.
   * For example, on `arc190_d`, `arc192_e`, and `arc196_a`, `G-refresh` had to *invent* explicit closed-form recurrences and edge-case formulas absent from `plan-v1`, yet still labelled all three `RETAIN`!
3. **Semantic contradiction when the local model abandoned `plan-v1`:**
   * `G_REPLAN_V2` defined `Decision` purely with respect to `plan-v1` (*"the plan's strategy is correct and the program implements it wrongly"*), while `DECISION_LINE['RETAIN']` told the local agent: **`"Decision: RETAIN. Your overall approach is right: rewrite the program following the plan below and apply every (FIX) step."`**
   * On `arc194_c@2108`, 9B's candidate program `d0ebae` did **not** implement `plan-v1` at all — it implemented a completely wrong mandatory-flips-only heuristic. Telling 9B *"Your overall approach is right"* directly contradicted the diagnosis that its program's algorithm had to be discarded and rewritten from scratch! The same mismatch occurred on `abc399_b@2108` (9B used `Counter`+sort instead of `plan-v1`'s `O(N^2)` loop).
   * **Takeaway:** The frontier must separately classify the **defect type** (including distinguishing whether *the candidate diverged from a sound plan* vs. *the plan itself was incomplete/underspecified* vs. *the plan's algorithm is wrong*), and the rendered decision line must refer cleanly to the *plan* vs. the *program* without falsely validating a broken candidate!

---

## 4. Deep Forensic Breakdown of the Six Critical Cases

### 4.1 Where Execution Feedback Demonstrably Mattered: `abc398_g@2108` & `@2109`
* **Task:** Bipartite graph game (count parity of `N*(N-1)/2 - M` or component-parity invariants for $k$ components / isolated vertices).
* **On `@2108`:** 9B's trigger candidate (`ce183c`, 2/3 public, WA) had two concrete bugs invisible from the statement alone: (i) an extra post-BFS loop `for i in range(1, N+1): if color[i] != -1 and len(adj[i]) == 0: t += 1` that double-counted isolated vertices; and (ii) XORing `d ^= 1` on `c0 == 1 and c1 == 0` instead of incrementing `t`.
  * `G-replan` (40/40) and `G-diagnosis` (40/40) inspected `ce183c` and explicitly instructed **deleting the extra isolated-vertex loop** and fixing `t`.
  * `G-refresh` (38/40, blind to `ce183c`) wrote a correct standalone recipe, but 9B **patched its existing file incrementally**, leaving the extra isolated-vertex rescan intact and failing 2/40 hidden cases.
  * `C-R0` (37/40) concatenated `plan-v1` (which explicitly branched on `k == 1`) with the `G-refresh-v2` recipe. On call #1, 9B tried to reconcile both sections in comments, hit the 4,096-token limit (`lenS=1`), and then wrote `t = 1`/`t = 0` overwrites plus `elif k == 1: print("Aoki")` (missing `t > 0`).
* **On `@2109`:** 9B's trigger candidate (`6e9978`, 1/3 public, WA) had a different candidate-specific bug: `if (k - 1) % 2 == 1:` (omitting `d ==`).
  * `G-replan` (40/40) pinpointed that exact line; replayed `G-refresh` (37/40) missed it and 9B kept the broken condition.
* **Mechanism insight:** Even when a statement-only recipe is mathematically sound, a 9B model editing an existing file suffers from **code inertia / leftover-artifact retention** unless the review explicitly cites the faulty lines and instructs deleting/replacing them.

### 4.2 Variable-Name Collision & Single-Shot Blindness: `abc394_e@2109`
* **Trigger (`a3`, RE, `123a3f`):** Shortest palindromic walk via BFS over `(u, v)` and half-step pending states. 9B used a 4-tuple queue entry `(0, u, v, None)` and `(1, a, v, c)` and indexed a dict with `(u, v, None)` causing a `TypeError`/`KeyError` RE.
* **Why `G-replan` failed (14/40, `act=15`, `calls=20`, `lenS=5`) while `G-refresh`, `G-diagnosis`, and `G-sham` all passed (40/40):**
  * `G-replan` preserved 9B's 4-tuple `(typ, u, v, c)` (where `c` is `None` when `typ == 0`), and in step 4 wrote: *"loop over `(a, c)` in `inc[u]`"*.
  * Because `c` was already bound to `None` from `typ, u, v, c = queue.popleft()`, 9B avoided shadowing by renaming the loop variable to `c_in` — and then mistakenly wrote **`if c_in == c:`** (comparing a character against `None`, always `False`!).
  * That single line prevented ANY pending `(1, a, v, c_in)` state from ever being enqueued. The `RE` disappeared, turning into a `WA` at `a5` (`1/2` public).
  * Because overnight G fired at most once (`a3`), `G-replan` never saw the brand-new `WA` at `a5`. 9B then spent 10 more actions (`a5`–`a15`, 5 length-stops) mutating unrelated lines until context exhaustion (`15,632` prompt tokens).
  * By contrast, `G-refresh` switched to a clean 3-tuple `(u, v, -1)` with separate tables `D[u][v]` and `P[a][v][c]` (no `c=None` variable to collide with), and `G-diagnosis` named the edge character `label`.
* **Mechanism insight:** (1) Recipes must never reuse an outer unpacked variable name for an inner loop variable (especially sentinel `None` fields); (2) A single-shot trigger at an early `RE` leaves the agent blind when the first edit resolves the crash and uncovers (or introduces) a clean `WA`.

### 4.3 Comment-Bloat Truncation & Zero-Edit Death: `arc194_c@2108`
* **Trigger (`a2`, WA, `d0ebae`, 2/3 public):** 9B abandoned `plan-v1` and wrote a 9,297-byte file with **39 code lines and 166 comment lines** (comment:code ratio **4.26:1**), having already suffered 2 length-stopped `FormatError`s before `a2`.
* **What happened after `G-replan`:**
  * `G-replan` emitted `RETAIN` (telling 9B *"Your overall approach is right"* despite its wrong algorithm) and packed dense nested index algebra into step 4 (`d[m0]-d[a]+W+(m-(m0-a+k)+1)*x` with multiple index shifts).
  * Nothing warned 9B to drop its 166 lines of `#` essay comments. On calls #5, #6, and #7, 9B began writing a full Python file with multi-paragraph inline `#` derivations of `G-replan`'s formula, hit the 4,096-token output cap 3 times in a row, and terminated via `RepeatedFormatError` at `act=2` with **`chg=False`** (0 new files written!).
  * Under `C-R0` (5/40), 9B successfully wrote code, but mistranscribed the dense algebraic step as `cost = (d + u + k) * S - 2 * PD + PU` and burned all 20 actions failing to debug it.
* **Mechanism insight:** High comment-to-code ratio and prior length-stops are **observable static/trajectory telemetry** at trigger time. Dense one-line algebra should be decomposed into 2–3 named scalar intermediates, and the delivery tail must explicitly tell 9B to write **concise, comment-free code** (no inline derivation essays) when comment bloat or truncation is detected.

### 4.4 Bundled Optimization Overload: `abc389_g@2108`
* **Trigger (`a2`, WA, `ea9ae1`, 0/3 public):** 9B's DP had two critical correctness bugs: `range(1, H)` off-by-one (causing `IndexError` / missed states) and an in-place rolling update `dp = new_dp` that clobbered earlier distance layers instead of bucketing by parity/size.
* **Why ALL arms failed (`C`: 0/40, `G-replan`: 9/40, `G-diagnosis`: 9/40, `G-refresh`: 0/40, `C-R0`: 0/40):**
  * `G-replan` marked **5 of 6 steps `(FIX)`**, bundling the essential correctness fixes together with aggressive performance optimizations (byte-packed big-integer polynomial multiplication, precomputed inclusion-exclusion transition tables).
  * Overwhelmed by 5 simultaneous `(FIX)` steps, 9B applied only the simplest 1-line edit (`range(1, H+1)`, raising hidden score 0$\to$9/40) and **copy-pasted `dp = new_dp` verbatim across 5 subsequent edits** until hitting 16,052-token context exhaustion!
* **Literature link:** This directly exemplifies **CUDAnalyst Principle 2 (Chong et al., ICML 2026, Appendix E.2)**: *separate correctness fixes from performance optimizations; never bundle non-essential speedups when the candidate is failing correctness (WA/RE)*.

### 4.5 The Safety Regression: `abc397_b@2108`
* **Live C trajectory (40/40, `act=11`):** Triggered at `a2` (`a95308`, WA 1/3) with an off-by-one `expected` toggle bug; failed again at `a4` (`bf34c4`) and `a6`; self-recovered at `a10` (`172206`) and passed 40/40 hidden.
* **`G-replan` trajectory (8/40, `act=9`, REGRESSION):**
  * The trigger bug was a 2-line state-machine bug: on mismatch (`ch != expected`), you insert the missing character, so `ch` itself matches the *other* parity, meaning `expected` should remain unchanged (a net no-op on a 2-state `'i'`/`'o'` toggle!).
  * Instead of stating that directly (*"if `ch == expected`: flip `expected`; else: `ans += 1` and keep `expected` unchanged"*), `G-replan` described it as two sequential mutations (*"increment `ans` and toggle `expected` for the inserted char, then toggle `expected` again for `ch`"*).
  * 9B implemented the original buggy `if/else` twice, failed public tests twice, and then **drifted completely off the recipe** to invent its own `target_pos` heuristic (missing `target_pos += 1` on mismatch), which accidentally passed all 3 public samples (`a8`) and failed 32/40 hidden cases!
* **Mechanism insight:** Safety regressions arise from two interacting causes: (a) **ambiguous / double-stepped phrasing** that causes 9B to fail transcription and drift onto an ad-hoc heuristic; and (b) **premature interruption** on runs where C would self-recover without intervention.

### 4.6 Guidance-Gap Rescues & Sham/Loop-Breaker Limits (`abc399_b`, `arc190_d`, `arc192_e`, `arc196_a`)
* On `arc190_d`, `arc192_e`, and `arc196_a`, `plan-v1` stated the mathematical strategy correctly in high-level prose (typical of PlanSearch-style observations), leaving the 9B model to derive concrete recurrences, base cases, and edge-case signs (`p==2`, rectangle cuts, odd-$N$ prefix/suffix DP). Consistent with PlanSearch Section 4.3.3 (Wang et al., ICLR 2025: *translation error* from high-level plan to code), the 9B model failed to bridge that gap on its own (0/3 in live C, 0/3 in `G-sham`, 1/3 in `C+LB`).
* Once *any* frontier call supplied concrete step-by-step formulas (`G-replan`, `G-refresh`, `G-diagnosis`, or `C-R0`), 9B passed all four tasks in **1 edit** (`a5` mid-run or `a3` upfront).
* On `abc399_b@2108`, `G-sham` verbally identified the exact bug (`r += k`) in its reasoning trace and still emitted the unchanged buggy file 6 times — confirming Olausson et al. (ICLR 2024) that without crisp external error localization + concrete edit instructions, weaker models fail to convert prose self-critique into actual code edits.

---

## 5. Timing, Selectivity & Self-Recovery Curves

To evaluate timing/selectivity rules for **H-G3 (safety)** without overfitting to the 3 `gsafe` runs, we analyzed both the **official `final-main` C runs** ($n=39$ runs with $\ge 1$ qualifying public failure) and all **host-C live census runs** ($n=27$ runs with $\ge 1$ qualifying public failure: 24 G-fail + 3 G-safe):

| Public Failures Before First Public Pass (or Exit) | Official `final-main` C Self-Recoveries (Hidden PASS, $n=11$) | Official `final-main` C Hidden Failures ($n=28$) | Host-C Live G-Safe ($n=3$) | Host-C Live G-Fail ($n=24$) |
| --- | ---: | ---: | ---: | ---: |
| **1 public failure only** | **5 / 11 (45.5%)** | 2 / 28 (7.1%) | 0 / 3 | 3 / 24 (12.5%) — *all 3 stalled!* |
| **2 public failures** | 3 / 11 (27.3%) | 3 / 28 (10.7%) | 0 / 3 | 6 / 24 (25.0%) |
| **$\ge 3$ public failures** | 3 / 11 (27.3%) | 23 / 28 (82.1%) | 3 / 3 (4–6 fails) | 15 / 24 (62.5%) |

**Key quantitative takeaways for G2 timing:**
1. **A naive "wait for 2nd public failure" rule has a real safety upside *and* a real catch:**
   * On `final-main`, deferring past the 1st public failure would have **spared 5/11 (45.5%) of C's self-recoveries** (saving API calls and eliminating interruption risk on quick 1-retry fixes) while missing only 2/28 failing runs.
   * **Catch:** On the host-C census, 3/24 G-fail runs (`abc399_e@2110`, `arc191_d@2112`, `arc191_d@2113`) **never reached a 2nd public test** — after failing test #1, 9B got stuck in identical-rewrite loops (5–16 repeats) or consecutive `FormatError` length-stops until hitting the action/error limit!
2. **Solution — 1-Attempt Deferral *with Stall Guard* (as a separate arm `G2-defer-replan`):**
   * Do not interrupt on failure #1 immediately; give 9B **one clean self-repair attempt**.
   * Fire the frontier review on the **earliest** of: (a) the **2nd qualifying public failure**, OR (b) an observable **post-failure stall** (an identical candidate rewrite / repeated failed hash, $\ge 2$ consecutive non-test actions after failure #1, or a post-failure `FormatError`/truncation).
   * This preserves the ~45% safety/cost savings on quick 1-retry self-recoveries while **100% catching** the 3/24 host-C stallers (`abc399_e@2110`, `arc191_d@2112`, `arc191_d@2113`).
   * Note: because all 3 overnight `gsafe` runs failed $\ge 4$ times before recovering, deferral alone would *not* skip `abc397_b@2108` — which proves **both** levers are needed: (i) **cleaner, unambiguous, non-overloaded recipes** under the strict trigger (`G2-replan`), and (ii) **deferred + stall-guarded triggering** (`G2-defer-replan`) to protect the broad population of 1-retry self-recoveries.
3. **Bounded 2nd intervention (`G2x-replan`, separately named arm):**
   * On `abc394_e@2109`, a 1st review fixed the `RE` at `a3`, introduced a `WA` at `a5`, and ran blind for 12 actions. Allowing at most **1 bounded follow-up review** (total $\le 2$) ONLY when the candidate actually changed after review #1 AND still fails public tests (verdict-class transition e.g. `RE`$\to$`WA`, or $\ge 2$ post-review public failures on changed code, with $\ge 3$ actions left) directly targets post-fix regressions and two-stage bugs while capping worst-case API spend at $2\times$ on failing states only.

---

## 6. Inventory of Unused / Under-Used Evidence Available at Trigger

All items below are strictly **ordinary execution evidence** already produced by the public judge, workspace snapshot, and agent trajectory (zero hidden-test data, zero executable contracts/specs):

| Evidence Signal | Status in Overnight `G-replan-v2` | Forensic Value & Proposed Use in G2 |
| --- | --- | --- |
| **Structured failing-case breakdown** (case name, verdict, input, expected public output, actual output, stderr/traceback, exit/timeout) | Dumped as a single raw `report` string (`MAX_REPORT_CHARS=6000`) | Parse into explicit, individually size-capped fields (`failing_case`, `verdict`, `input`, `expected_output`, `actual_output`, `stderr_or_error`, `timing`) so the frontier immediately sees the exact discrepancy even when stdout/stderr is noisy. |
| **Line-numbered candidate source** (`L001: ...`) | Raw unnumbered text | Prefix lines with `L001:` so `## Diagnosis` cites exact lines (`L42–L47`) and gives unambiguous delete/replace targets (fixes `abc398_g` leftover-loop inertia). |
| **Comment-bloat & truncation telemetry** (`comment_lines / code_lines`, prior `FormatError`/length-stops, approximate context usage vs. 16k) | `comment_lines` buried in 1 prose string; prior `FormatError`s & context pressure **completely absent** | Surface explicit warning flags (e.g. `HIGH COMMENT BLOAT (4.3x)`, `PRIOR LENGTH-STOP TRUNCATIONS: 2`) and instruct 9B via the delivery tail to write concise, comment-free code (prevents `arc194_c` 0-edit death). |
| **Attempt history ("what the agent already tried")** | **Absent** (even if trigger happened after multiple actions/writes, or on a 2nd review) | Include a compact chronological list of prior tested candidate hashes, verdicts, passed/total counts, identical-rewrite counts, and (for 2nd review) the prior review's decision + whether the candidate changed. |
| **Trigger model-call index** | **Not recorded** in `result.json` / `g.json` (flagged by Codex overnight audit) | Record exact `trigger_model_call_index` (assistant turns completed prior to each delivery) in `g2` records to enable exact trajectory-prefix auditing and paired analysis. |
| **Remaining action / context guard** | Only checked `actions >= action_limit` (`0` left) | Require $\ge 2$ actions left for a 1st review (writing + running `check.py` needs at least 2 actions) and $\ge 3$ actions left for a 2nd review; never spend an API call when the local agent cannot even write and test once. |

---

## 7. Direct Design Implications for G2 and C2

1. **For G2 (`G2-replan`, `G2-refresh`, `G2-diagnosis`, `G2-sham`, plus separately named `G2-defer-replan` and `G2x-replan`):**
   * Replace biased `RETAIN`-defaulting with an explicit **4-class defect classification** (`IMPLEMENTATION`, `INCOMPLETE_GUIDANCE`, `ALGORITHMIC`, `SPEC_MISREAD`) paired with **calibrated, unbiased `RETAIN` / `REVISE` / `REPLACE` rules** and a decision line that never tells a plan-abandoning candidate *"Your overall approach is right"*.
   * Enforce **correctness-first, unbundled recipes**: fix correctness bugs first (never bundle non-essential optimizations on WA/RE), avoid variable-name collisions with existing unpacked names, explicitly name leftover constructs to **DELETE**, decompose dense nested algebra into short named scalar variables, and keep total length tight ($\le 380$ words target) to protect the 16k local context.
   * Add an **anti-comment-bloat instruction** in the shared procedural tail (`PROCEDURE_TAIL_V2`) across ALL G2 arms (including `G2-sham`) so procedure stays matched across arms while preventing 4,096-token comment-essay truncations.
2. **For C2 upfront controls (`C2-refined`, `C2-direct`) and `C2+G2`:**
   * `C-R0`'s failure on `abc398_g@2108` (37/40) and regressions on `abc394_e`/`arc194_c` showed that **naively appending** a refresh recipe after `plan-v1` creates two competing plans for 9B to reconcile.
   * **C2-refined** should take `(statement, plan-v1)` in one statement-only refinement call and replace/supersede the implementation section with **one authoritative, self-contained, concrete recipe** delivered cleanly at turn 0 (eliminating two-plan conflict).
   * **C2-direct** should take `(statement)` alone in a single frontier call (same cold API count as C!) to produce a concrete, transcribable recipe directly — directly testing whether C's abstract `plan-v1` prompt style was the bottleneck (H-C2), and whether `G2` still delivers execution-grounded rescues on top of strong upfront plans (`C2+G2`, H-G1).
