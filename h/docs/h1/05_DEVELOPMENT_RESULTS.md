# H1 Live Development Results, Cost Accounting & Failure Analysis

All tables below are generated directly from `exports/h1_master_summary.json`, `exports/h1_live_cells.csv`, and `exports/h1_ledger_sanitized.json` (`python -m h.analyze_h1`). All live cohorts are **disjoint consumed tasks outside the 60 historical tasks** (except the explicit 4-task historical fidelity check) and strictly disjoint from all 103 reserved tasks and all 43 H2 disjoint reserve tasks.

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
2. **Variance-reduced matched-B spend** (retaining each hybrid arm's exact live Stage-1 decision and local outcome while plugging paired `B-live` / `B-Guard` realized spend on escalated cells to isolate true collaboration and early-stop savings without frontier run noise).

### A. Full 24-Task Disjoint Live Panel (`4E / 8M / 12H`, Seed `2108`, Including 3 ARC Hard Tasks)

| Arm | Hidden Pass@1 | Paired Losses vs B | Req / att | Raw Std USD (vs B / vs BG) | Raw Cached USD (vs B / vs BG) | Monday-Reweighted Std (vs B / vs BG) | Monday-Reweighted Cached (vs B / vs BG) | Mean / p90 Wall | Mean GPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`B-live`** | 22/24 (91.7%) | — | 3.21 | `$0.01212` | `$0.01016` | `$0.01131` | `$0.00953` | 12.3 s / 15.1 s | 0.0 s |
| **`B-Guard`** (shadow) | 22/24 (91.7%) | **0** | 2.29 | `$0.00998` (-17.7%) | `$0.00896` (-11.8%) | `$0.00916` (-19.0%) | `$0.00832` (-12.7%) | — | 0.0 s |
| **`H-R` (observed live)** | 22/24 (91.7%) | **0** | 2.33 | `$0.00916` (-24.4% / -8.2%) | `$0.00787` (-22.6% / -12.2%) | `$0.00824` (-27.1% / -10.0%) | `$0.00702` (-26.4% / -15.6%) | 36.0 s / 58.9 s | 23.7 s |
| **`H-R` (matched-B VR)** | 22/24 (91.7%) | **0** | 2.50 | `$0.01042` (-14.0% / +4.5%) | `$0.00864` (-15.0% / -3.6%) | `$0.00928` (-18.0% / +1.3%) | `$0.00770` (-19.2% / **-7.4%**) | — | 23.7 s |
| **`H-P` (observed live)** | 22/24 (91.7%) | **0** | **1.63** | **`$0.00750`** (-38.1% / -24.9%) | **`$0.00696`** (-31.5% / -22.3%) | **`$0.00669`** (-40.9% / -27.0%) | **`$0.00619`** (-35.0% / -25.5%) | 34.7 s / 56.9 s | 23.6 s |
| **`H-P` (matched-B VR)** | 22/24 (91.7%) | **0** | **1.79** | **`$0.00877`** (-27.6% / -12.1%) | **`$0.00776`** (-23.6% / -13.4%) | **`$0.00772`** (**-31.8% / -15.8%**) | **`$0.00687`** (**-27.9% / -17.4%**) | — | 23.6 s |

- **Exact `4E / 8M / 8H` Monday-shaped 20-task prefix** (deterministic subset of the 24 tasks): all four arms pass **18/20 (90.0%, 0 losses)**; `H-P` variance-reduced cold USD is **`$0.00670` (-34.8% vs B `$0.01028`, -17.7% vs `B-Guard` `$0.00815`)** undiscounted and **`$0.00579` (-31.9% vs B `$0.00850`, -20.0% vs `B-Guard` `$0.00723`)** cached; live `H-P` mean wall `29.5 s` (`p90 = 53.9 s`), mean GPU `19.9 s`.
- **Pre-registered 16-task disjoint core (`4E / 6M / 6H`):** all four arms pass **14/16 (87.5%, 0 losses)**; live `H-P` `$0.00466` (-42.6% std) / `$0.00440` (-39.9% cached) vs `B-live` `$0.00812` / `$0.00732`.
- **4-task historical fidelity check (`abc387_a`, `abc392_c`, `abc387_c`, `abc398_g`, seed `2108`):** `4/4` (`40/40` AC each) across `B-live`, `B-Guard`, `H-R`, and `H-P`; `H-P` accepted `abc387_a` locally (`$0.00`) and fired live `GuardedEarlyStop` on both medium escalations (`abc392_c` `$0.00623 → $0.00434`, `abc387_c` `$0.00667 → $0.00494`).
- **Guarded Early Stop safety across entire project:** `199/199` archived (`160` historical + `39` pilot) + `48/48` live (`B-Guard` shadow + live `H-P` stops across fidelity, 24-task s2108, and 10-task s2109) = **247/247 guarded cells with 0 regressions**; on hard multi-turn ARC tasks (`arc184_e`, `arc194_e`), the guard properly declined to stop early and both passed `40/40`.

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
| `abc360_d` | medium | FAIL (PPHF) | `REPLACE` → **PASS** | 3,710 / 178 (0) | `$0.00920` | **`$0.00685`** | `H-P` 25.5% cheaper |
| `abc357_d` | medium | PASS | `KEEP` | 905 / 74 (64) | `$0.00255` | `$0.00388` | `T` saves `$0.00133` |
| `abc380_c` | medium | PASS | `KEEP` | 4,200 / 4 (0) | `$0.00844` | **`$0.00553`** | `H-P` 34.5% cheaper |
| `abc377_c` | medium | PASS | `KEEP` | 1,596 / 4 (0) | `$0.00323` | `$0.00721` | `T` saves `$0.00398` |
| `abc376_e` | hard | FAIL (PPHF) | **`KEEP` (FALSE KEEP)** | 2,417 / 4 (0) | `$0.00487` | `$0.00636` | False `KEEP` error |
| `abc388_f` | hard | FAIL (PPHF) | `REPLACE` → **PASS** | 1,152 / 565 (96) | `$0.00795` | `$0.01167` | `T` saves `$0.00372` |
| **Mean (n=6)** | — | 3 pass / 3 PPHF | 5/6 hidden pass, **1 false KEEP** | **2,330 / 138** | **`$0.00604`** | **`$0.00692`** | **KILLED (>87% of Guarded-B)** |

Opus's pre-registered kill bar (`audit > 40%` of `B-Guard` medium) was violated by more than 2× (`87%` of Guarded-B) because bloated borderline local code drove input prompt length up to `4,200` tokens. **Do not pursue `T` in H2.**

## 4. Critical Failure Analysis & Limitations

1. **The `abc356_e@2109` Naive $O(U^2)$ Brute-Force TLE (Root Cause — Key Discovery for H2!):**
   - On seed `2109`, Qwen wrote a **373-token, 44-line** quadratic double-loop (`for i in range(len(unique_nums)): for j in range(i+1, ...):`) for a hard problem with $N \le 2\times 10^5, A_i \le 10^6$. It passed all 3 tiny public samples in `9.80 s` (`3` actions, `0` repairs, `0` truncations), cleared `H-R`'s `≤512`-token gate, and failed hidden **`4/20` (`16 TLE, 4 AC`)** — whereas `B-live` passed `20/20`.
   - **Structural insight:** Small local models can emit *concise, syntactically clean* naive quadratic loops that pass tiny sample tests rapidly. Neither wall time nor a `512`-token cap alone rules out quadratic complexity on large-$N$ statements.
   - **Retrospective diagnostic for H2 (not claimed as prospective):** Across all `11` disjoint local accepts (`8` Phase 1 + `3` seed `2109`):
     * Pre-registered `H-R-Strict` (`≤320` tokens) rejected `abc356_e@2109` (`373 > 320`) with `0` wrong accepts, but also dropped `3/4` true medium accepts (`421–475` tok).
     * A zero-cost static **AST nested-loop depth `≥ 2` AND statement max constraint `≥ 10^4`** rule flagged **`abc356_e@2109` (`depth=2, log10=6.0`)** while preserving `5/5` easy accepts (`depth ≤ 1`) AND `3/4` medium accepts (including $H,W \le 1000$ grid problems `abc390_c`, `abc383_c` with `log10=3.0` and `abc394_c` with `depth=1`), flagging only `1/10` true accepts (`abc360_c`, amortized $O(N)$ nested loop). A 2-second local max-$N$ timing probe triggered *only* on flagged nested-loop/large-$N$ candidates could potentially keep `abc360_c` while still vetoing `abc356_e@2109` at `$0` frontier cost.
2. **Frontier failures on `abc375_c` (`30/33 WA`) and `abc376_e` (`34/37 WA`):** `B-live`, `H-R`, and `H-P` all produced identical hidden failure counts on both tasks (zero H-relative loss).
3. **Latency & GPU trade-off:** `H-P` adds `+22.4 s` mean wall latency (`34.7 s` vs `B-live` `12.3 s`; `p90 = 56.9 s` vs `15.1 s`, `+41.7 s`, comfortably under Opus's `+60 s` p90 screen) and consumes `23.6 s`/attempt of local GPU compute (including aborted Stage-1 probes on hard tasks).
4. **Statistical caveats:** Phase 2 used 1 seed across 24 disjoint tasks and 2 seeds across 10 tasks (`1` wrong local accept across `11` disjoint local accepts = `90.9%` live disjoint local precision; `79/80 = 98.8%` across all `36` distinct archived + disjoint accepted tasks). Small-sample screens are directional, not equivalence proofs.
