# H1 Live Development Results, Cost Accounting & Failure Analysis

The tables combine H1 sanitized exports with local development summaries. Phase 1 and Phase 2 task panels fall outside the historical 60 except for the four-cell historical fidelity panel. The 24-task Phase 2 panel is drawn from Phase 1. Its 16-task and 20-task views and ten seed-2108 cells in the stability view overlap that panel. C+ smoke separately used three historical tasks. The H1 firewall records the development/holdout separation.

## 1. Phase 1: Prospective Disjoint Precision Screen (42 Tasks, `$0` API, Seed `2108`)

42 disjoint consumed tasks (`5` easy / `14` medium / `23` hard; manifest SHA-256 `94bac3b4...3dc5`) executed live on vendored Ollama `0.40.19` (`local-probe`, `≤6` actions / `≤90 s` cap, `0` infra errors) and scored offline against hidden suites across all 4 pre-registered policy cuts:

| Pre-Registered Cut | Disjoint Accepted | Easy (Acc / Pass) | Medium (Acc / Pass) | Hard (Acc / Pass) | Prospective Precision | Wrong Accepts | Pre-Registered Kill Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| **`H-R`** (`≤3` act, `≤45 s`, clean, `≤512` tok) | **8 / 42 (19.0%)** | 4/5 (4) | 4/14 (4) | 0/23 (0) | **100.0% (8/8)** | **0** | **PASS** |
| **`H-R-Strict`** (`≤320` tok, `≤45` lines, `≤30 s`) | 5 / 42 (11.9%) | 4/5 (4) | 1/14 (1) | 0/23 (0) | **100.0% (5/5)** | **0** | PASS (drops 3/4 medium wins) |
| **`H-R30`** (`≤30 s`, no truncation) | 14 / 42 (33.3%) | 5/5 (5) | 7/14 (7) | 2/23 (**0**) | 85.7% (12/14) | **2 (hard)** | **KILLED** (`abc376_e` WA, `abc388_f` TLE/RE) |
| **`H-R-Clean30`** (clean `≤30 s`, no tok cap) | 12 / 42 (28.6%) | 4/5 (4) | 6/14 (6) | 2/23 (**0**) | 83.3% (10/12) | **2 (hard)** | **KILLED** (`abc376_e` 1875 tok, `abc388_f` 572 tok) |

- **Scientific takeaway:** All `4` disjoint PPHF false accepts (`abc360_d`, `abc388_e`, `abc376_e`, `abc388_f`) were rejected by `H-R`. Crucially, `abc388_f` (hard) passed public tests cleanly on Try 1 in `11.35 s` (`3` actions, `0` repairs, `0` truncations), fooling both `30 s` cuts — only the `512`-token complexity guard (`572 > 512`) caught it.
- **`H-P-Skip` (`600`-char statement prefilter) ablation:** Skipped `1/5` easy, `12/14` medium, and `19/23` hard tasks; **0/4 medium `H-R` wins survived** (retained `4/5` easy only). Saves local GPU time on hard tasks at the cost of sacrificing all medium API savings.

## 2. Phase 2: Live Paired End-to-End Evaluation (`B-live`, `B-Guard`, `H-R`, `H-P`)

Because live `gpt-6.2-sol` exhibits run-to-run token variance on hard tasks (e.g., `arc184_e` took `7` req in `B-live`, `4` in `H-R`, `3` in `H-P`), we report **both**:
1. **Observed live spend** (actual end-to-end ledgered calls for each arm), and
2. **Matched-B variance-reduced estimates** retain each live Stage-1 decision and verdict for local accepts. On escalations they substitute the paired B-live (H-R) or B-Guard (H-P) cost and verdict. These estimates use the paired fallback’s observed choices and budget.

### A. Full 24-Task Disjoint Live Panel (`4E / 8M / 12H`, Seed `2108`, Including 3 ARC Hard Tasks)

| Arm | Hidden Pass@1 | Paired Losses vs B | Req / att | Raw Std USD (vs B / vs BG) | Raw Cached USD (vs B / vs BG) | Monday-Reweighted Std (vs B / vs BG) | Monday-Reweighted Cached (vs B / vs BG) | Mean / p90 Wall | Mean GPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`B-live`** | 22/24 (91.7%) | — | 3.21 | `$0.01212` | `$0.01016` | `$0.01131` | `$0.00953` | 12.3 s / 15.1 s | 0.0 s |
| **`B-Guard`** (shadow) | 22/24 (91.7%) | **0** | 2.29 | `$0.00998` (-17.7%) | `$0.00896` (-11.8%) | `$0.00916` (-19.0%) | `$0.00832` (-12.7%) | — | 0.0 s |
| **`H-R` (observed live)** | 22/24 (91.7%) | **0** | 2.33 | `$0.00916` (-24.4% / -8.2%) | `$0.00787` (-22.6% / -12.2%) | `$0.00824` (-27.1% / -10.0%) | `$0.00702` (-26.4% / -15.6%) | 36.0 s / 58.9 s | 23.7 s |
| **`H-R` (matched-B VR)** | 22/24 (91.7%) | **0** | 2.46 | `$0.01042` (-14.0% / +4.5%) | `$0.00864` (-15.0% / -3.6%) | `$0.00928` (-18.0% / +1.3%) | `$0.00770` (-19.2% / **-7.4%**) | — | 23.7 s |
| **`H-P` (observed live)** | 22/24 (91.7%) | **0** | **1.63** | **`$0.00750`** (-38.1% / -24.9%) | **`$0.00696`** (-31.5% / -22.3%) | **`$0.00669`** (-40.9% / -27.0%) | **`$0.00619`** (-35.0% / -25.5%) | 34.7 s / 56.9 s | 23.6 s |
| **`H-P` (matched-B VR)** | 22/24 (91.7%) | **0** | **1.79** | **`$0.00877`** (-27.6% / -12.1%) | **`$0.00776`** (-23.6% / -13.4%) | **`$0.00772`** (**-31.8% / -15.8%**) | **`$0.00687`** (**-27.9% / -17.4%**) | — | 23.6 s |

- **Monday-shaped 20-task development subset (`4E/8M/8H`):** Each arm and the shadow passed 18/20 (90.0%), with zero paired losses vs B-live. Matched-B H-P costs $0.00670 standard (34.8% lower than B-live’s $0.01028 and 17.7% lower than B-Guard’s $0.00815) and $0.00579 cached (31.9% and 20.0% lower than $0.00850 and $0.00723). Observed H-P mean wall was 29.5 s (p90 53.9 s) and mean inference time 19.9 s.
- **Preregistered 16-task development core (`4E/6M/6H`):** Each arm and the shadow passed 14/16 (87.5%) with zero paired losses vs B-live. Observed H-P averaged $0.00466 standard (42.6% cheaper) and $0.00440 cached (39.8% cheaper), vs B-live’s $0.00812 and $0.00732.
- **4-task historical fidelity check (`abc387_a`, `abc392_c`, `abc387_c`, `abc398_g`, seed `2108`):** `4/4` (`40/40` AC each) across `B-live`, `B-Guard`, `H-R`, and `H-P`; `H-P` accepted `abc387_a` locally (`$0.00`) and fired live `GuardedEarlyStop` on both medium escalations (`abc392_c` `$0.00623 → $0.00434`, `abc387_c` `$0.00667 → $0.00494`).
- **Guard outcomes:** Live guards fired in 60 unique arm–task–seed observations across 35 task–seed pairs: 35 B-Guard shadows (3 fidelity, 22 disjoint s2108, 10 disjoint s2109) and 25 H-P stops (2, 16, 7). All 35 shadows matched the final B-live bytes and verdict, with 33 hidden passes. H-P stops passed 23/25 with zero paired losses vs B-live. The 199 historical and pilot guard firings preserved B’s submission and hidden verdict, with 193 hidden passes. Neither active guard fired on `arc184_e` or `arc194_e`; each H-P candidate passed 40/40 hidden cases.

### B. Multi-Seed Stability Check (10 Disjoint Tasks `2E/4M/4H`, Seeds `2108` + `2109` = 20 Paired Cells)

| Arm (20 Paired Cells, 2 Seeds) | Hidden Pass@1 | Local Acc / Pass | Std USD / att (vs B / vs BG) | Cached USD / att (vs B / vs BG) | Mean / p90 Wall | Mean GPU |
|---|---:|---:|---:|---:|---:|---:|
| **`B-live`** | 20/20 (100.0%) | 0 | `$0.00771` | `$0.00730` | 8.8 s / 11.3 s | 0.0 s |
| **`B-Guard`** (shadow) | 20/20 (100.0%) | 0 | `$0.00558` (-27.6%) | `$0.00558` (-23.6%) | — | 0.0 s |
| **`H-P` (observed live)** | **19/20 (95.0%)** | **5 / 4 (1 wrong!)** | **`$0.00447`** (-42.0% / -19.8%) | **`$0.00447`** (-38.7% / -19.8%) | 30.1 s / 51.2 s | 21.6 s |
| **`H-P` (matched-B VR)** | **19/20 (95.0%)** | **5 / 4** | **`$0.00448`** (-41.9% / -19.7%) | **`$0.00448`** (-38.7% / -19.7%) | — | 21.6 s |

## 3. Empirical Falsification of Deferred Candidate `T` (6 Live Low-Effort Audits)

Testing `gpt-6.2-sol` (`reasoning_effort="low"`, `max_completion_tokens=1600`) on 6 Phase-1 borderline public-passing M/H local candidates (`3` hidden-pass, `3` PPHF):

| Task | Difficulty | Orig Local Hidden | `T` Audit Verdict | Prompt / Output (Reason) Tok | `T` Audit Std USD | Live `H-P` Guarded-B Std USD | Outcome |
|---|---|---|---|---|---:|---:|---|
| `abc360_d` | medium | FAIL (PPHF) | `REPLACE` → **PASS** | 3,710 / 178 (0) | `$0.009200` | **`$0.006848`** | `H-P` 25.6% cheaper |
| `abc357_d` | medium | PASS | `KEEP` | 905 / 74 (64) | `$0.00255` | `$0.00388` | `T` saves `$0.00133` |
| `abc380_c` | medium | PASS | `KEEP` | 4,200 / 4 (0) | `$0.00844` | **`$0.00553`** | `H-P` 34.5% cheaper |
| `abc377_c` | medium | PASS | `KEEP` | 1,596 / 4 (0) | `$0.00323` | `$0.00721` | `T` saves `$0.00398` |
| `abc376_e` | hard | FAIL (stdout cap) | **`KEEP` (false under recorded verdict)** | 2,417 / 4 (0) | `$0.00487` | `$0.00636` | Confirmed judge defect |
| `abc388_f` | hard | FAIL (PPHF) | `REPLACE` → **PASS** | 1,152 / 565 (96) | `$0.00795` | `$0.01167` | `T` saves `$0.00372` |
| **Mean (n=6)** | — | 3 pass / 3 PPHF | 5/6 hidden pass, **1 false KEEP** | **2,330 / 138.2 (26.7)** | **`$0.006042`** | **`$0.006914`** | **87.4% of Guarded-B mean** |

T exceeded the pre-registered spend screen (40% of the expected ~$0.007 medium B-Guard cost, or ~$0.0028). The six T calls averaged $0.006042 and included one false KEEP. The longest prompt used 4,200 tokens. T was dropped from the H2 shortlist.

## 4. Critical Failure Analysis & Limitations

1. **The `abc356_e@2109` Naive $O(U^2)$ Brute-Force TLE (Root Cause — Key Discovery for H2!):**
   - On seed `2109`, Qwen wrote a **373-token, 44-line** quadratic double-loop (`for i in range(len(unique_nums)): for j in range(i+1, ...):`) for a hard problem with $N \le 2\times 10^5, A_i \le 10^6$. It passed all 3 tiny public samples in `9.80 s` (`3` actions, `0` repairs, `0` truncations), cleared `H-R`'s `≤512`-token gate, and failed hidden **`4/20` (`16 TLE, 4 AC`)** — whereas `B-live` passed `20/20`.
   - **Structural insight:** Small local models can emit *concise, syntactically clean* naive quadratic loops that pass tiny sample tests rapidly. Neither wall time nor a `512`-token cap alone rules out quadratic complexity on large-$N$ statements.
   - **Retrospective diagnostic:** 11 H-R-gated local accepts were reviewed (eight Phase 1 replay accepts and three live H-P seed-2109 local accepts). Two tasks contribute accepted cases at both seeds.
     * The preregistered H-R-Strict cut rejected the 373-token failure and accepted five correct Phase 1 candidates. It retained one of four Phase 1 medium passes. The three dropped first replies were 421, 453 and 475 tokens.
     * The retrospective AST rule (nested-loop depth ≥2 and parsed maximum constraint ≥10⁴) flagged the wrong `abc356_e@2109` candidate and one of ten true accepts (`abc360_c`). It preserved all six correct easy cells across four distinct easy tasks and three of four correct medium cells. The max-constraint parse and a conditional timing probe remain H2 hypotheses.
2. **Shared hidden failures at seed 2108.** All three live arms scored 30/33 cases on `abc375_c` and 34/37 on `abc376_e`. The latter is a confirmed stdout-cap judge defect, in the same class as `abc388_d`. Case 04 logged an overflow, and cases 04, 12 and 28 failed in the probe and all three live arms. Primary results preserve the recorded verdicts. [AST stress-test and sensitivity analysis](08_H1_CRITICAL_ASSESSMENT_AND_H2_ADDENDUM.md#3-ast-veto-and-local-probe-fidelity)
3. **Latency and local inference.** H-P added 22.4 s mean wall time (34.7 s versus B-live’s 12.3 s) and 41.7 s at p90 (56.9 s versus 15.1 s), within the proposed +60 s p90 screen. It averaged 23.6 s of local inference-request elapsed per attempt, including canceled work. This timer includes client and transport overhead.
4. **Statistical caveats:** On the live Phase 2 disjoint panel plus the incremental ten seed-2109 cells, H-P accepted nine locally and eight passed (8/9). The separate diagnostic was correct on 10/11 selected accepts (eight Phase 1 replay accepts plus three live seed-2109 accepts). Keep the archival R result (70/70 across 27 tasks) separate from these development estimates. The samples describe paired performance and support no equivalence conclusion.
