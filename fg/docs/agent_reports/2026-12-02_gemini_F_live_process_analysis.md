# Condition F Live Process Analysis (F1 & F2, Host Ollama 0.40.19)

*Author: Gemini 4 Neon (read-only audit) · 2026-12-02 · Sources: `runs/f1`, `runs/f2`, matched live host C (`census`, `census2`, `det1`), `banks/d2-api`, and sequential offline `fg.f_verify.evaluate_candidate` checks on all 11 final `F-property`/`F-oracle` submissions.*

## Summary & Disagreements with `LAB_NOTES.md`

On the 5 solvable host-C PPHF states where `F-property` fired, `F-property` rescued **1/5** (`abc397_b`, +1 partial `34→38` on `abc394_f@2108`), `F-oracle` rescued **2/6** (`abc397_b`, `abc394_f@2110`, +1 partial `30→31` on `abc398_g`; `0/1` on oracle-only `arc191_d@2109`), `F-sham` rescued **0/5**, `F-stress` was silent **5/5**, and `F-safety` had **0/3** false alarms or regressions.

Four process findings **disagree with or revise** `LAB_NOTES.md`:

1. **`abc391_d@2109` was NOT "three candidates flagged before a fourth escaped."** In `f2-abc391_d-F-property-s2109`, only **2** distinct candidates (`b1dba2761002` `MSG[5]`, `e70504c0c1b6` `MSG[9]`, 2-comment diff) were checked; delivery #3 (`MSG[13]`) was a **cached same-hash reminder** that consumed slot 3 (`_deliveries += 1`, `fg/f_verify.py:1813`). The **3rd** distinct candidate (`bcabe4a658c7` `MSG[15]`, comment-stripped after a 4,096-token `length` stop at `call[6]`) escaped unchecked with **0 logic edits**.
2. **`abc394_f@2110` did NOT fail merely from "late trigger" (a12, 8 actions left).** `f2-abc394_f-F-oracle-s2110` hit the identical a12 trigger (`MSG[26]`, `79a06e8e3e91`) and rescued to **40/40**. `F-property` failed because after an identical write (`MSG[27]`) it misread `[Verification check: cached result — candidate unchanged]` (`MSG[30],[32]`) as a stale verifier, ran `sha256sum` (`MSG[33]`), and submitted (`MSG[35]`).
3. **Post-cap `/public/check.py` looping was NOT unique to `abc398_g@2110`.** `f2-abc391_d-F-oracle-s2109` looped `/public/check.py` **13×** (`MSG[16..40]`, 12 identical responses) after `delivery_cap_reached` silently returned bare `PUBLIC TESTS: 2/2 passed`—matching `f2-abc398_g-F-property-s2110`'s **12×** loop (`MSG[19..41]`).
4. **Omitting expected output caused active hallucination in `abc391_d@2109` (`F-property`).** In `call[6]`, `qwen3.5:9b` misread `--- your output --- Yes\nNo` as *expected* output and tried to rationalize block 2 vanishing despite empty column 2.

---

## 1. Uptake Taxonomy per Delivered Note (24 Notes: 13 Property, 11 Oracle)

All edits used full-file `cat > /workspace/solution.py` heredocs (0 wholesale algorithmic rewrites).

| Run ID | Deliv (`MSG`) | Witness | `.verify`/Repro | Prose | Behavior (vs C) |
|---|---|---|---|---|---|
| `f1-abc394_f-F-property-s2108` | 1 (`[6]`) | `POST-2` star (`5`) | No | No | Identical `[7]`, re-test `[9]` |
| `f1-abc394_f-F-property-s2108` | 2 (`[10]`) | Cached `POST-2` | `cat[11]`, repro`[13..25]` | `[15,19,23]` | 2 no-ops → targeted `degree_u>=4` `[23]` (**38/40, +4**) |
| `f1-abc394_f-F-oracle-s2108` | 1–2 (`[6,16]`) | Oracle star (`5` vs `-1`) | repro`[9]`, `cat[11]` | `[13,17]` | Comment-only `[13,17]` (**say-fix-emit-same**) |
| `f1-abc394_f-F-oracle-s2108` | 3 (`[20]`) | Oracle star | repro`[23]`, `py -c[25]` | `[21..39]` | 5× identical + 4 post-cap re-tests → `ActionLimit` (34/40) |
| `f1-abc397_b-F-property-s2109` | 1 (`[7]`) | `POST-3` (`o`→`2`) | No | No | Unused `count_i/o` `[8]`, same bug |
| `f1-abc397_b-F-property-s2109` | 2 (`[11]`) | `POST-3` (`o`→`2`) | repro`[14,32]`, `cat[16]` | `[28]` | 5× identical `[18..26]` → 4-line fix `[28]` (**40/40, +32**) |
| `f1-abc397_b-F-oracle-s2109` | 1 (`[7]`) | Oracle (`o`→`2` vs `1`) | inline `<<< "o"` `[10,16]` | `[14]` | 2 identical → 4-line fix `[14]` (**40/40, +32**) |
| `f2-abc391_d-F-property-s2109` | 1–2 (`[5,9]`) | `POST-4` empty col | No | No | Comment edit `[6]`, identical `[10]` |
| `f2-abc391_d-F-property-s2109` | 3 (`[13]`) | Cached `POST-4` | No | `call[6]` trunc | Hallucinated expected; strip `[15]`; cap escape `[18]` (30/40) |
| `f2-abc391_d-F-oracle-s2109` | 1–2 (`[5,9]`) | Oracle (`Yes\nNo` vs `Yes\nYes`) | No | No | Comment edit `[6]`, identical `[10]` |
| `f2-abc391_d-F-oracle-s2109` | 3 (`[13]`) | Cached oracle | No | `[14]` | Mislocalized, identical `[14]`, **13× `/public/check.py` loop** (30/40) |
| `f2-abc394_f-F-property-s2110` | 1–3 (`[26,30,32]`) | `POST-2` + 2× cached | No | `[31,33,35]` | Identical `[27]`, `sha256sum[33]`, **dismissed cached note** (36/40) |
| `f2-abc394_f-F-oracle-s2110` | 1 (`[26]`) | Oracle star (`5` vs `-1`) | inline `[29,33,37]` | `[35]` | 2 identical → 1-line fix `parent[u]!=0` `[35]` (**40/40, +4**) |
| `f2-abc398_g-F-property-s2110` | 1–2 (`[6,10]`) | `POST-3` (`2 1\n1 2`, `Aoki`) | No | No | `max_edges` BFS `[7]` omitted `color` reset (`max_edges==0`); strip `[11]` |
| `f2-abc398_g-F-property-s2110` | 3 (`[14]`) | `POST-3` (`2 1\n1 2`) | repro`[15]` | `[17]` | Identical `[17]`, **12× `/public/check.py` loop** (30/40) |
| `f2-abc398_g-F-oracle-s2110` | 1 (`[6]`) | Oracle (`2 0`, `Tak.` vs `Aoki`) | repro`[9..29]`, `cat[11,21]` | `[17,23,27]` | `DEBUG` print `[23]`, targeted fixes `[17,27,34]` (**31/40, +1**) |
| `f2-abc398_g-F-oracle-s2110` | 2 (`[37]`) | Oracle (`6 0`, `Tak.` vs `Aoki`) | `cat`+repro`[38,42]` | No | Identical `[40]` → `ActionLimit` (31/40) |
| `f2-arc191_d-F-oracle-s2109` | 1 (`[8]`) | Oracle star (`-1` vs `6`) | repro`[11..37]`, `cat[13]` | No | 7× identical write+repro, 3× 16K `length` stops → `agent_error` (37/40) |

Every real fix (5/5) paired **witness reproduction with prose tracing**, but prose alone did not stop say-fix-emit-same heredoc loops (3 runs).

---

## 2. Offline Gate Verification on Final Submissions (`fg.f_verify.evaluate_candidate`)

Sequential throwaway-container runs (`judge_time_limit_s=6.0`, `banks/d2-api`) on all 11 final `submission.py` files:

| Final Submission | Hidden | Offl. `property` | Offl. `oracle` | Witnessed Defect Status |
|---|---:|---|---|---|
| `f1-abc397_b-F-property-s2109` | **40/40** | **PASS** | **PASS** | **Fixed:** 1-byte `o`→`2` + bound `0≤k≤1` implied `k=1` (4-line fix). |
| `f1-abc394_f-F-property-s2108` | 38/40 | **PASS** | **PASS** | **Fixed** (+4 AC); residual bug (`branch[u]=1+sum(children[:4])`) needs `N≥21`, invisible to `POST` and `N≤14` oracle. |
| `f2-abc391_d-F-property-s2109` | 30/40 | **FAIL (`POST-4`)** | **FAIL** | **Unfixed:** `for x in col_blocks:` skipped empty col 2. |
| `f2-abc394_f-F-property-s2110` | 36/40 | **FAIL (`POST-2`)** | **FAIL** | **Unfixed:** dismissed cached note. |
| `f2-abc398_g-F-property-s2110` | 30/40 | **FAIL (`POST-3`)** | **FAIL (`2 0`)** | **Unfixed:** unreset `color` left `max_edges==0`. |
| `f1-abc394_f-F-oracle-s2108` | 34/40 | FAIL (`POST-2`) | **FAIL** | **Unfixed:** 6× say-fix-emit-same loop. |
| `f1-abc397_b-F-oracle-s2109` | **40/40** | **PASS** | **PASS** | **Fixed** in 10 actions (1 delivery). |
| `f2-abc391_d-F-oracle-s2109` | 30/40 | FAIL (`POST-4`) | **FAIL** | **Unfixed:** missed `col_blocks` bug; 13× loop. |
| `f2-abc394_f-F-oracle-s2110` | **40/40** | **PASS** | **PASS** | **Fixed** in 8 post-trigger actions (1-line fix). |
| `f2-abc398_g-F-oracle-s2110` | 31/40 | FAIL (`POST-3`) | **FAIL (`6 0`)** | **1st witness (`2 0`) fixed** (+1 AC); 2nd (`6 0`) hit `ActionLimit`. |
| `f2-arc191_d-F-oracle-s2109` | 37/40 | PASS (silent) | **FAIL** | **Unfixed:** 7× identical write+repro → 16K overflow. |

**3/4** `F-property` non-conversions were local repair failures where the original witness still fails; only `abc394_f@2108` fixed the witness and hit a hidden bug beyond bank reach.

---

## 3. Delivery Cap and Caching

`max_deliveries=3` suppressed **30** checks: **29/30 were already-cached identical hashes** (`f1-abc394_f` oracle 4×, `f2-abc391_d` oracle 13×, `f2-abc398_g` property 12×) and only **1/30** (`f2-abc391_d` property `seq=4`, `bcabe4a658c7`) was a new (logic-identical) hash.

* **Verdict:** **Neutral on outcomes**, **redundant for Docker savings on repeats** (same-hash caching already takes `0.0 s`), and **harmful in UX**: cached notes consumed `_deliveries`, while post-cap silence (`text=''`) mimicked a clean pass, triggering premature submission (`abc391_d` property) and 12–13× `/public/check.py` loops (`abc398_g` property, `abc391_d` oracle).
* **Silent post-cap check:** Would change **0 outcomes** (no agent-visible text), only fixing telemetry (`passed=None→False`). Even *active* post-cap delivery would change **0 outcomes** here (all 4 runs were already stuck in logic-unchanged loops).
* **Better bound:** Cap **fresh** failing hashes at **`max_fresh_deliveries=3`** (0/4 runs converted at fresh #3), allow ≤**1** unchanged-hash reminder per hash reworded without *"cached"* (`"Unchanged file — still fails <rule> on /workspace/.verify/caseK.in; edit or submit"`), and print an explicit 1-line cap footer (`[Verification check skipped: 3/3 limit reached; earlier failure unresolved]`).

---

## 4. Oracle vs Property

Timing was identical across all 5 shared states. `F-oracle`'s edge (2/6 vs 1/5) came from: (a) **expected-output contrast** on identical witnesses (`abc397_b@2109`: 10 vs 18 actions; `abc394_f@2110`: inline trace & fix vs cached-note dismissal—though `F-property` beat `F-oracle` on `abc394_f@2108`, `38/40` vs `34/40`), and (b) **smaller witness choice** on `abc398_g@2110` (`2 0` 4B vs `POST-3` `2 1\n1 2` 8B → `DEBUG`-print fix, `+1` AC).

Inspecting all 5 `d2-api` `reference_small` functions confirms they are bounded brute-force specifications (`N≤6..14`: combinations, memoized game tree, state BFS, step simulation), not asymptotic solvers. Still, `F-oracle` **crosses out of pure contract verification** by supplying frontier-computed exact answers (+23.1 pp offline detection on official C: 11/13 vs 8/13). Label it separately as **`F-oracle (statement-authored bounded brute-force oracle, small inputs only)`**; never pool with `F-property`.

---

## 5. Sham and Stress Controls

After `F-sham`, **4/5** runs submitted immediately (`f1-abc394_f` `[7]`, `f2-abc391_d` `[6]`, `f2-abc394_f` `[27]`, `f2-abc398_g` `[7]`); `f1-abc397_b` rewrote identically (`[8]`), re-tested (`[10]`), saw the cached sham (`[11]`), and submitted (`[12]`)—**0/5 edits, 0/5 rescues, 0/5 regressions**. Firing parity (**5/5 live, 45/45 offline**), position, and length (**722 c** vs 759–998 c `F-property`, 614–658 c `F-oracle`) are fair, though `"independent review reminder"` is softer than `"potential defect detected"`. `F-stress` was silent **5/5** live (all 5 WA, 0 TLE/RE), matching C.

---

## 6. Economics and Benchmark Recommendation

From `d2-api-bundles` (9 banks: `$0.2721`, mean **`$0.0302/task`**), official C plan (`$0.0095/task`), official B (`$0.0103/attempt`, 174/180), and official C's solvable PPHF rate (`13/180 = 7.22%`, excluding `abc388_d`/`abc392_f`):

| Policy (60 tasks × 3 seeds = 180 runs) | Cold $/att | Amort. $/att | Offl. Det. | Live Conv. | Est. Gain vs C | Est. $/Rescue |
|---|---:|---:|---:|---:|---:|---:|
| **C (`plan-v1`)** | `$0.0095` | `$0.0032` | — | — | `0.0 pp` | — |
| **B (frontier-only context)** | `$0.0103` | `$0.0103` | — | — | `+25.0 pp` | `$0.028` |
| **F-property (upfront `D2_BUNDLE_V1`)** | `$0.0397` | `$0.0132` | 61.5% | 20.0% | **~+0.9 pp** | `~$1.13` |
| **F-oracle (upfront `D2_BUNDLE_V1`)** | `$0.0397` | `$0.0132` | 84.6% | 33.3% | **~+2.0 pp** | `~$0.49` |
| **F-lean (upfront, property-only)** | `$0.0245` | `$0.0082` | ~61.5% | ~20.0% | ~+0.9 pp | `~$0.56` |
| **F-oracle-lazy-lean** *(~28 med/hard PP tasks, `~$0.016/bank`)* | `$0.0095–$0.0255` | **`~$0.0057`** | **84.6%** | **33.3%** | **~+2.0 pp** | **`~$0.12`** |

*(Observed F1+F2 batch costs via `fg.economics`: `F-property` `$0.0456` cold / `$0.0152` amortized; `F-oracle` `$0.0553` / `$0.0184`.)*

**Recommendation:**
1. **Drop upfront `F-property` (`D2_BUNDLE_V1`)** from the next formal benchmark: it missed the Stage-0 promise rule (+1 vs best control, <2), yields ~+0.9 pp, and costs **more amortized (`$0.0132`) than Condition B (`$0.0103`)**.
2. **Only if a verification slot is kept, run `F-oracle-lazy-lean`** (labelled *bounded small-input brute-force oracle*, lazy-authored on medium/hard first public pass, dropping `contract_md`/`check_postconditions`/`metamorphic_pairs` to halve cost to `~$0.016/task` and cut gate time `8.5 s → ~2.2 s`), paired with live **C**, **`F-sham`**, the decoupled cap footer, and loop-breaking (`C+LB`); fold stress TLE/RE into the oracle gate and drop standalone `F-stress`.
3. **If slots are scarce, prioritize G over F:** G addresses a 2.2× larger failure pool (`28/180` vs `13/180` solvable PPHF) with higher live conversion and failure-conditional API cost (`$0.009–$0.015`).
