# FG4 Economy Line — Single-Call Joint Plan + Spec Authoring (`F4-joint-v1`, Offline Assessment)

Date: 2026-12-09  
Branch: `fg4-joint`  
Code: `fg/f4_joint.py`, `fg/test_f4_joint.py`  
Artifacts: `E:\CSC2108Local\fg3-study\f4\joint\` (bundles, plans, offline banks, `f4_joint_offline.{json,md}`, `joint_author_calls.json`)  
Baseline compared against: `E:\CSC2108Local\fg3-study\f3\offline-f3-low\f3_offline.json` (`F3-spec-v1`, low effort) and frozen `plan-v1` artifacts (`guidance/final-plans/`, `guidance/pilot-plans/`, medium effort).

> **Scope & honesty note:** As pre-registered in `fg/docs/fg4/01_DESIGN_PREREG.md` (§1), this is an **offline economy and spec-reliability feasibility check only**. No live local-model synthesis runs (`fg batch` / Ollama) were executed with joint plans; offline auditing can catch outright mathematical or constraint-scale defects in a plan, **not** measure whether a 9B coder implements a joint plan as effectively as `plan-v1`.

---

## 1. Setup and Spend Accounting

* **Prompt:** `F4-joint-v1` (SHA-256 `16b329564f1a92d277f9c4fcefb8ee58a913684e1aa3156f9be6354da8c94979`), statement-only system prompt requesting four ordered sections in one response:
  1. `## Observations` + `## Solution sketch` (frozen `plan-v1` style, hard cap ~300 words combined, prose only, validated via `guided_agent.guidance.validate('plan', ...)`), and
  2. `## Properties` + `## Module` (`F3-spec-v1` rules verbatim: 3–6 relational `POST-k` checks with no hand-computed literals, allowlisted stdlib AST checked via `f3_specs.check_f3_module`, literal exhaustive brute-force `reference_small` explicitly instructed not to reuse the `Solution sketch` algorithm).
* **Bundle compatibility:** Parsed into the exact `csc2108-f3-spec-bundle-v1` schema (`source_prompt_id='F4-joint-v1'`, prompt/message/plan/properties/module SHA-256 digests, usage, standard USD) and admitted by `fg.f3_specs.compile_f3_bank` **unchanged**.
* **Cohort:** 12 consumed dev tasks (`abc383_d`, `abc385_e`, `abc391_d`, `abc394_f`, `abc397_b`, `abc398_g`, `arc191_d`, `abc387_f`, `arc192_e`, `abc376_c`, `abc380_g`, `abc399_b`).
* **Paid calls & ledger:** Exactly **12 / 12** paid calls through `fg.ledger_fg` (`CSC2108_LEDGER_PROFILE=fg3`, `BUDGET_APPROVED` present, model `gpt-6.2-sol`, `reasoning_effort=low`, `max_completion_tokens=6000`, `max_attempts=1`, hard cap 12 enforced in `joint_author_calls.json`). All 12 calls succeeded on attempt 1 (0 API errors, 0 parse/AST rejections); total spend **$0.219748** standard USD (`fg3` ledger now at 397 / 550 requests).
* **Offline evaluation:** Exact submission-for-submission match to the candidate cohort recorded in `E:\CSC2108Local\fg3-study\f3\offline-f3-low\f3_offline.json` (`--match-baseline`, 46 hidden-passing public-pass states + 23 public-pass/hidden-fail states across the 12 tasks; stress policy `record`; executed in throwaway Docker via `f3_specs.compile_f3_bank` and `f3_gate.gate_batch`).

---

## 2. Offline Spec Reliability: `F4-joint-v1` (low) vs `F3-spec-v1` (low)

Every joint bundle compiled, passed admission, and yielded an admitted literal brute-force `reference_small` (manual inspection confirmed all 12 `reference_small` implementations are genuine exhaustive enumerators/simulators — none reused the efficient algorithm from `## Solution sketch`).

| Task | `F3-spec-v1` Compile / Ref / Props (adm/q) | `F4-joint-v1` Compile / Ref / Props (adm/q) | Safe states (FA): F3 vs Joint | PPHF states (det): F3 vs Joint | Stress safe/PPHF: F3 vs Joint | Gate label diff on public-pass states |
|---|---|---|---|---|---|---|
| `abc383_d` | ok / admitted / 3/0 | ok / admitted / 3/0 | 3 (0) vs 3 (0) | 0 (0) vs 0 (0) | 0/0 vs 0/0 | identical |
| `abc385_e` | ok / admitted / 3/0 | ok / admitted / 4/0 | 3 (0) vs 3 (0) | 0 (0) vs 0 (0) | 0/0 vs 0/0 | identical |
| `abc391_d` | ok (2 calls) / admitted / 5/0 | ok (1 call) / admitted / 4/0 | 6 (0) vs 6 (0) | 4 (4) vs 4 (4) | 0/0 vs 0/0 | 4 PPHF: `VPV` → `BOM` (same 4 caught) |
| `abc394_f` | ok / admitted / 4/0 | ok / admitted / 4/0 | 4 (0) vs 4 (0) | 6 (3) vs 6 (3) | 0/0 vs 0/0 | identical |
| `abc397_b` | ok / admitted / 4/0 | ok / admitted / 4/0 | 6 (0) vs 6 (0) | 3 (3) vs 3 (3) | 0/0 vs 0/0 | identical |
| `abc398_g` | ok / admitted / 3/0 | ok / admitted / 3/0 | 3 (0) vs 3 (0) | 5 (5) vs 5 (5) | 0/0 vs 0/0 | identical |
| `arc191_d` | ok / admitted / 4/0 | ok / admitted / 3/0 | 3 (0) vs 3 (0) | 2 (2) vs 2 (2) | 0/0 vs 0/0 | identical |
| `abc387_f` | ok / admitted / 3/0 | ok / admitted / 3/0 | 5 (0) vs 5 (0) | 1 (0) vs 1 (0) | 0/1 vs 0/1 | identical |
| `arc192_e` | ok / admitted / 3/0 | ok / admitted / 3/0 | 3 (0) vs 3 (0) | 2 (0) vs 2 (0) | 0/2 vs 0/2 | identical |
| `abc376_c` | ok / admitted / 4/0 | ok / admitted / 4/0 | 2 (0) vs 2 (0) | 0 (0) vs 0 (0) | 0/0 vs 0/0 | identical |
| `abc380_g` | ok / admitted / 3/0 | ok / admitted / 3/0 | 2 (0) vs 2 (0) | 0 (0) vs 0 (0) | 0/0 vs 0/0 | identical |
| `abc399_b` | ok / admitted / 5/0 | ok / admitted / 4/0 | 6 (0) vs 6 (0) | 0 (0) vs 0 (0) | 0/0 vs 0/0 | identical |
| **Total (12)** | **12/12, 12 ref, 44/0 props** | **12/12, 12 ref, 42/0 props** | **46 (0) vs 46 (0)** | **23 (17) vs 23 (17)** | **0/3 vs 0/3** | **100% detection & FA parity** |

Key spec takeaways:
* **Zero degradation in offline spec reliability:** `F4-joint-v1` achieved exact parity with `F3-spec-v1` on compile/admission (12/12 vs 12/12; 0 authoring failures vs F3's 1 AST failure on `abc391_d`), reference admission (12/12; 279/279 generated small cases labelled vs F3's 268/269), false alarms (0/46 vs 0/46), PPHF detection (exact same 17/23 submissions caught), and stress-only PPHF labels (exact same 3/23: `abc387_f` ×1, `arc192_e` ×2).
* The only public-pass label difference was on `abc391_d`: `F3-spec-v1` caught all 4 PPHF candidates via `VERIFIED_PROPERTY_VIOLATION` (its 5th property checked `T >= Y`), while `F4-joint-v1` (4 properties) caught the exact same 4 candidates via `BOUNDED_ORACLE_MISMATCH`.
* Module sizes were essentially unchanged (mean 101.8 lines vs F3's 99.2 lines).

---

## 3. Economics: `F4-joint-v1` (low) vs Separate `plan-v1` (medium) + `F3-spec-v1` (low)

Standard OpenAI API pricing (`$2.00 / 1M` input, `$10.00 / 1M` output). Note that `abc391_d` required 2 `F3-spec-v1` calls (`$0.018216` failed AST attempt + `$0.019646` ok attempt = `$0.037862`), so both **ok-call** and **all-call** totals are reported.

| Task | `plan-v1` (med) p / c (reas) / $ | `F3-spec-v1` (low, ok) p / c (reas) / $ | Separate total (ok / all) $ | `F4-joint-v1` (low) p / c (reas) / $ | Delta vs Sep (ok) | Delta vs Sep (all) |
|---|---:|---:|---:|---:|---:|---:|
| `abc383_d` | 256 / 1031 (145) / $0.01082 | 811 / 681 (56) / $0.00843 | $0.01925 / $0.01925 | 950 / 1124 (0) / $0.01314 | -31.8% | -31.8% |
| `abc385_e` | 612 / 759 (54) / $0.00881 | 1167 / 1421 (91) / $0.01654 | $0.02536 / $0.02536 | 1306 / 1442 (0) / $0.01703 | -32.8% | -32.8% |
| `abc391_d` | 813 / 1096 (152) / $0.01259 | 1368 / 1691 (0) / $0.01965 | $0.03223 / $0.05045 | 1507 / 1979 (76) / $0.02280 | -29.2% | -54.8% |
| `abc394_f` | 628 / 918 (117) / $0.01044 | 1183 / 1208 (0) / $0.01445 | $0.02488 / $0.02488 | 1322 / 1554 (0) / $0.01818 | -26.9% | -26.9% |
| `abc397_b` | 449 / 491 (0) / $0.00581 | 1004 / 692 (0) / $0.00893 | $0.01474 / $0.01474 | 1143 / 947 (0) / $0.01176 | -20.2% | -20.2% |
| `abc398_g` | 700 / 3278 (1816) / $0.03418 | 1255 / 1281 (95) / $0.01532 | $0.04950 / $0.04950 | 1394 / 1890 (284) / $0.02169 | -56.2% | -56.2% |
| `arc191_d` | 723 / 6330 (4541) / $0.06475 | 1278 / 1310 (0) / $0.01566 | $0.08040 / $0.08040 | 1417 / 2761 (1033) / $0.03044 | -62.1% | -62.1% |
| `abc387_f` | 461 / 798 (0) / $0.00890 | 1016 / 1045 (47) / $0.01248 | $0.02138 / $0.02138 | 1155 / 1255 (0) / $0.01486 | -30.5% | -30.5% |
| `arc192_e` | 601 / 1854 (708) / $0.01974 | 1156 / 1230 (45) / $0.01461 | $0.03435 / $0.03435 | 1295 / 1835 (115) / $0.02094 | -39.0% | -39.0% |
| `abc376_c` | 781 / 665 (39) / $0.00821 | 1336 / 1156 (0) / $0.01423 | $0.02244 / $0.02244 | 1475 / 1400 (43) / $0.01695 | -24.5% | -24.5% |
| `abc380_g` | 735 / 914 (59) / $0.01061 | 1290 / 940 (12) / $0.01198 | $0.02259 / $0.02259 | 1429 / 1473 (0) / $0.01759 | -22.1% | -22.1% |
| `abc399_b` | 752 / 435 (0) / $0.00585 | 1307 / 1053 (0) / $0.01314 | $0.01900 / $0.01900 | 1446 / 1147 (0) / $0.01436 | -24.4% | -24.4% |
| **Total (12)** | **7,511 / 18,569 (7,531) / $0.20071** | **14,171 / 13,708 (346) / $0.16542** *(all 13 calls: 15,539 / 15,256 / $0.18364)* | **$0.36613 / $0.38435** | **15,839 / 18,807 (1,551) / $0.21975** | **-40.0%** | **-42.8%** |
| **Mean / task** | 626 / 1,547 / $0.01673 | 1,181 / 1,142 / $0.01379 | $0.03051 / $0.03203 | 1,320 / 1,567 / $0.01831 | -40.0% | -42.8% |

### Economic interpretation (decomposing the savings honestly)

1. **Effort confound accounts for more than half of the dollar savings:** `plan-v1` was authored at `reasoning_effort=medium` with no word cap (mean 619 words, up to 1,421 words and 4,541 reasoning tokens on `arc191_d`), whereas `F4-joint-v1` ran at `reasoning_effort=low` with a ~300-word cap (mean 241 words).
   * On the **3 heavy-reasoning tasks** (`abc398_g`, `arc191_d`, `arc192_e`), joint saved **-55.5%** (`$0.07307` vs `$0.16426` separate ok) mainly by throttling reasoning tokens from 7,065 down to 1,432 — and as Section 4 shows, **all 3 suffered plan degradation**.
   * On the **9 remaining tasks** (where `plan-v1` needed ≤ 152 reasoning tokens), joint still saved **-27.3%** (`$0.14668` vs `$0.20188` separate ok; **-33.4%** vs `$0.22009` all calls) via shared statement input (-5,843 prompt tokens across 12 tasks = -$0.0117) and tighter plan prose (~241 vs ~619 words).
2. **Upfront vs lazy amortization:** In F3/F4 live runs, specs are authored **lazily** only when a task produces a runnable / public-passing candidate, whereas joint pays spec tokens upfront on every task. Even so, `F4-joint-v1` (low) costs only **+9.5%** more than `plan-v1` (medium) alone (`$0.21975` vs `$0.20071`), and **+32.8%** more than `F3-spec-v1` (low, ok) alone (`+$0.00453/task`).

---

## 4. Plan Audit: `F4-joint-v1` vs `plan-v1` (Offline Read-Through)

Every joint plan obeyed the ~300-word cap (mean **240.6 words**, range **138–282**, vs `plan-v1` mean **618.9**, range **339–1,421**) with zero `guidance.validate('plan', ...)` problems and zero `soft_code_flags`. Reading both plans alongside every problem statement reveals a stark split between the 9 low-reasoning tasks and the 3 hard reasoning tasks:

| Task | Words (`plan-v1` → Joint) | Approach vs `plan-v1` | Contradicts statement / constraints? | One-line audit summary |
|---|---:|---|---|---|
| `abc383_d` | 469 → 258 | **Matches** | No | Both sieve primes and count $p^8$ + two-pointer $p^2 q^2 \le N$; joint actually fixes a $N^{1/4}$ vs $\sqrt{N}$ error present in `plan-v1`. |
| `abc385_e` | 463 → 200 | **Matches** | No | Both enumerate every vertex as center, sort neighbor capacities $\deg(v)-1$ descending, and maximize $1+x(1+y)$ in $O(N\log N)$. |
| `abc391_d` | 642 → 274 | **Matches** | No | Both sort blocks per column by height, set rank-$k$ removal time to $\max_c Y_{c,k}$ for $k \le \min_c |col_c|$, and answer `No` iff $\le T$. |
| `abc394_f` | 585 → 263 | **Matches** | No | Both run iterative bottom-up rooted tree DP tracking top-4 child branch sizes/counts in $O(N)$ time and space. |
| `abc397_b` | 380 → 189 | **Matches** | No | Both do an $O(\|S\|)$, $O(1)$-space greedy left-to-right scan matching alternating `io` with a trailing `o` check. |
| `abc398_g` | 931 → 281 | **DIFFERS (WRONG)** | **YES — wrong game rule** | Joint Obs 3 falsely claims merging *any* 2 odd components can choose either parity; false for two singletons (always parity 1), breaking Steps 3–4 (e.g. predicts wrong winner on $K_{1,1}+1+1$ and on 6 singletons). |
| `arc191_d` | 1421 → 251 | **DIFFERS (INFEASIBLE)** | **YES — violates scale ($N \le 2\cdot 10^5$)** | `plan-v1` gives the $O(N+M)$ shortest-path/bypass/branch-chain case analysis; joint explicitly gives up and writes $O(NM)$ time / $O(N^2+M)$ space pair-BFS, admitting it TLEs/MLEs on large inputs. |
| `abc387_f` | 537 → 218 | **Matches** | No | Both peel indegree-0 vertices, contract directed cycles, and run $O(NM)$ tree DP with prefix sums mod $998244353$. |
| `arc192_e` | 593 → 282 | **Differs (heavier valid alt)** | No (practically risky) | `plan-v1` uses simple $O(W+H)$ border-entry subtraction; joint uses an 8-rectangle DP with $O((W+H)\log(W+H))$ NTT convolutions (mathematically consistent, but likely TLE in Python at $10^6$ and hard for a 9B coder). |
| `abc376_c` | 514 → 260 | **Matches** | No | Both sort toys and boxes descending and run $O(N\log N)$ greedy two-pointer matching reserving the purchased box at the first mismatch. |
| `abc380_g` | 553 → 273 | **Matches** | No | Both use Fenwick trees for total inversions $T$ and sliding-window sum $S$, outputting $T - S/W + K(K-1)/4 \pmod{998244353}$ in $O(N\log N)$. |
| `abc399_b` | 339 → 138 | **Matches (minor variant)** | No | Both compute $1 + \#\{\text{strictly higher scores}\}$; `plan-v1` uses $O(N^2)$ pairwise scan, joint uses $O(N+100)$ frequency suffix sum. |

Summary of plan audit:
* **9/12** match `plan-v1`'s approach cleanly with no statement contradictions.
* **1/12** (`arc192_e`) is a mathematically valid but much heavier alternative (NTT across 8 rectangles vs linear closed-form subtraction).
* **2/12** (`abc398_g`, `arc191_d`) **fail** — one has a false mathematical claim yielding wrong answers, and one explicitly surrenders to $O(N^2)$ brute force violating $N \le 2\times 10^5$. Both failures occurred on the exact two hardest tasks where `plan-v1` (medium) spent 1,816 and 4,541 reasoning tokens.

---

## 5. Recommendation

**Do NOT adopt `F4-joint-v1` (`effort=low`, ~300-word cap) as a replacement for `plan-v1` (`effort=medium`) + lazy `F3-spec-v1` (`effort=low`).**

1. **What works:** Asking a single frontier call to write both a plan and an executable specification does **not** harm offline spec reliability or cause `reference_small` to copy the efficient algorithm. `F4-joint-v1` matched `F3-spec-v1` 100% on admission (12/12), brute-force reference validity (12/12), false alarms (0/46), and PPHF detection (17/23), while cutting combined API calls in half (12 vs 24–25) and reducing combined cost by 27% on easy/medium tasks (40% overall).
2. **Why `effort=low` + 300w cap is not deployable:** The bulk of the headline cost reduction came from starving the plan of reasoning effort and length on hard problems. On the 3 hard tasks (`abc398_g`, `arc191_d`, `arc192_e`), `F4-joint-v1` (low) produced 1 mathematically wrong plan, 1 explicitly infeasible $O(N^2)$ BFS plan, and 1 impractical NTT plan. Replacing `plan-v1` with this would likely hurt Condition C's base solve rate on hard tasks (and would confound the FG4 benchmark against C).
3. **Next step if revisiting joint authoring later:** Keep `plan-v1` (medium) + lazy `F3-spec-v1` (low) for the current FG4 cycle. If single-call economy is revisited in a future study, test **`F4-joint` at `effort=medium`** with a relaxed plan word budget (so hard-task reasoning is preserved, keeping the ~20–27% shared-prompt/single-call saving without breaking hard plans), and validate it in a **live** synthesis screen before adopting.
