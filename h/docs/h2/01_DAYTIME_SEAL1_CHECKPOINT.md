# 01 — Main H2 Daytime Zero-API Checkpoint & `Seal-1` Handoff

**Status:** All authorized daytime zero-API work is **100% complete** and cryptographically sealed (`Seal-1`). Execution is **PAUSED at the paid-API authorization boundary** awaiting explicit approval to create the fresh isolated H2 ledger (`180` requests / `$15.00` conservative cap) and execute tonight's paid lane (`B-live`, `H-AR-Verify-Gated`, leading `H`, `Seal-2`, offline hidden scoring, and Opus 5.5 strategic review).

> **Strict Integrity & Firewall Notice:** Zero H2-reserve task identifiers, zero protected validation identifiers (`103` reserved / `20` Monday cohort), zero hidden verdicts, and zero private filesystem paths appear in this document. Hidden verdicts for all `63` H2 reserve cells remain **uncomputed** until both `Seal-1` (complete) and `Seal-2` (tonight's paid lane) verify.

---

## 1. Frozen Checkpoints & Cryptographic Digests

| Artifact | Value / SHA-256 |
|---|---|
| Pre-opening Hour-0 + `h2_campaign` commit | `276964a` (`307/307` H tests PASS) |
| Monday live runner + Windows host audit commit | `03f4be6` (`40/40` Monday tests PASS, `262` FG tests PASS) |
| Frozen Preregistration commit (`00_H2_PREREGISTRATION.md`) | `1f26a0a` (`Document SHA-256`: `6b334fcc2a3b7087842119f3cffb5d39902083e918e6c6ff2af720f036dc0fbc`) |
| H2 Reserve Manifest (`43` tasks, `3E/7M/33H`) | `11395333dca58f63ff5f1949882119de452ca42e6a3e4fac3a1577006a1df23e` |
| Deterministic Slicing (`slicing.json`, `63` probes) | `abf7374307a8fe811b050be0850d44c11b240bfd25beaf2fbe72434d66229a01` |
| `probes` set (`43` @ `2108` + `20` @ `2109`) | `48a8f1b5bccde8b2dbf5d99060ed60052382e3fe7b2a346cb04e494febbb8e17` |
| `seed2109_set` (`3E + 7M + 10H`) | `cfef04b006afedeca7738386266321cc5ba53c32ce9ce1c6d4c3cc7d63956bb4` |
| `live12` set (`3E + 4M + 5H`, seed `2108`) | `bff4471a0d2df6625dd476466b7057c5ae991f2dd9b989882c0b9aaef6cde097` |
| `live12_run_order` (interleaved `E,M,H,M,H,E,M,H,E,M,H,H`) | `98f1e2f37d36405d4d087a79b1f706f04305e7f71f61fd932434bbe2590b3a04` |
| **`Seal-1` (`seal1_local.json` canonical SHA-256)** | **`bc4aa4389370df2777977889bd4fda3cf98ea9a58f85b4038f338a4f7b4eff13`** |
| Paid-ready `live12_manifest.json` SHA-256 | `5486b9b354ad7827fb47fc87746387cc015a1376084472c5d77e312324ca3803` |
| Paid-ready `har_primary_manifest.json` SHA-256 | `133dc2d6aeb66abe6bbc25bf7dcd97d63620b2e04cbc840a56f865660999f4d3` |
| Paid-ready `har_explore_manifest.json` SHA-256 | `ca7fc9e734f44f7c3ef0fa7c5c037dfbcdbfeece9c37aca35f6552e0092d3b20` |
| Protected Holdout Reservation (`103` tasks, untouched) | `8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd` |
| Monday Validation Cohort (`20` tasks, untouched) | `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249` |

---

## 2. Daytime Zero-API Prospective Execution Summary (Public-Evidence-Only)

### 2.1 Stage-1 `h2-probe` Campaign (`63 / 63` Complete, `$0` API)
- **Completion:** `63 / 63` cells complete, `0` errors, `0` infra retries, `0` frontier API requests.
- **Turn-1 early abort (`num_predict = 1025`):** `45 / 63` (`71.4%`) cells early-aborted cleanly after Turn 1 (`probe_stopped_reason = first_reply_over_1024`), keeping mean outer wall time at **`15.545 s`** (`p50 15.620 s`, `p90 15.907 s`; total wall `979.363 s` = `16.3 min`).
- **Local GPU inference:** `573.024 s` total (`0.159 GPU-hr`; mean `9.096 s`, `p50 9.759 s`, `p90 9.964 s`); total coding clock `847.002 s`.
- **Clock boundary safeguard (§4.3):** **`0`** `(cell, policy)` pairs fell within `±3.0 s` of the `30 s` or `45 s` limits (zero boundary live re-runs required).

### 2.2 Shared Live Verification (`14` Unique Candidates, `$0` API)
- **V1 timing (`14` unique candidates, `0.095 s` total sandbox exec, `0` borderline `[1.5, 2.5] s` repeats):**
  - `11` `accept:not_triggered`, `1` `accept:timing_passed`, `2` `escalate:unsupported_grammar` (fail-closed abstention on Tier-2 candidates).
- **V2 bounded Tier-2 differential (`2` V1-passing Tier-2 candidates, `0.320 s` diff exec):**
  - `1` `escalate:diff_cand1_output_limit` (candidate 1 exceeded sandbox output limit on a generated diff input — fail-closed catch),
  - `1` `escalate:attempt2_rejected:truncation` (Attempt-2 truncated — fail-closed escalation).

### 2.3 Sealed Offline 5-Policy Replay (Public-Evidence-Only; Hidden Verdicts Uncomputed)

| Policy | `63`-Probe Accepts (`E / M / H`) | `live12` Accepts (`E / M / H`) | `live12` Stage-2 Escalations | Notes |
|---|---:|---:|---:|---|
| `H-P` | `10` (`6E / 4M / 0H`) | `4` (`3E / 1M / 0H`) | `8` | `51` `first_completion_tokens`, `2` `public_failure` |
| `H-P-Strict` | `6` (`6E / 0M / 0H`) | `3` (`3E / 0M / 0H`) | `9` | `57` `first_completion_tokens` |
| `H-P-AST` | `10` (`6E / 4M / 0H`) | `4` (`3E / 1M / 0H`) | `8` | Same Stage-1 accepts as `H-P` on reserve |
| `H-P-Stress-EA` | `10` (`6E / 4M / 0H`) | `4` (`3E / 1M / 0H`) | `8` | All `10` Tier-1 accepts passed V1 |
| `H-P-Verify-EA` | `10` (`6E / 4M / 0H`) | `4` (`3E / 1M / 0H`) | `8` | All `4` Tier-2 candidates escalated fail-closed (`2` V1 grammar abstain, `1` V2 output limit, `1` V2 Att-2 truncation) |

### 2.4 Triggered-Cell Branch Selection & Zero-API `R0` Evidence-Echo Comparator
- **Prospective trigger yield (closely matching §9.6 pre-opening forecast of `~1.6` gated / `~5.2` ungated):**
  - **Primary gated (`>=950` chars, `branch_run`):** **`1`** cell (`M`, `T2`, `second_failure`, already inside `live12`, so **`0` shadow supplements** required). Note: per preregistered §9.6 (`n = 1 < 6`), prospective `H-AR-Verify-Gated` promotion is already guaranteed to classify as **`INSUFFICIENT_EVIDENCE`** (unless a wrong accept triggers `FAILED_SAFETY`), establishing safety/mechanics/accounting without overclaiming benefit.
  - **Exploratory ungated (`<950` chars, `explore_run`, excluded from promotion per §9.4):** **`3`** cells (`1H`, `2M`, all `T2` stalls; `0` `evidence_candidate_mismatch`).
- **Zero-API `R0` comparator outcomes (`4 / 4` complete, `$0` API, `0` requests):**
  - **`0 / 1` primary** and **`0 / 3` exploratory** (`0 / 4` total) passed `G1` (`G1_failed` on all 4 cells; total `68.567 s` GPU, `91.716 s` coding, `102.593 s` wall).

---

## 3. Ledger & Integrity Verification

| Ledger | Requests / Cap | Standard USD | Conservative USD | SHA-256 | Status |
|---|---:|---:|---:|---|---|
| Frozen H1 ledger | `261 / 350` | `$1.125384` | `$6.752304` | `82d2bebfbaf529ece38cd944ddb307c8cb6559adcaa5c254276db15a55be43b4` | **Untouched** |
| Preliminary `h2-prep` ledger | `5 / 40` | `$0.023184` | `$0.139104` | `ebb55193ce927a6a33bd0ccd79b00e8745a66361c7d89d3f210c9a8d2ebc1389` | **Untouched** |
| Main H2 paid ledger | **Not yet created** | `$0.000000` | `$0.000000` | — | **Awaiting user authorization (`180` req / `$15.00` cons)** |

---

## 4. Tonight's Exact Resume Plan (Starts Only Upon Paid-API Authorization)

Based on sealed `Seal-1` counts (`12` `B-live` tasks + `8` Stage-2 escalations on `H-P-Verify-EA` + `1` primary gated `H-AR` call + `3` optional exploratory `H-AR` calls + `0` shadow supplements), tonight's paid lane requires an estimated **`~65–85` API requests (`~$0.45–$0.75` standard / `~$2.70–$4.50` conservative)** — well inside the proposed `180`-request / `$15.00`-conservative isolated H2 ledger.

1. **Authorize & initialize** fresh isolated H2 ledger (`180` req / `$15.00` cons) under `<h2-study>` (keeping H1 and `h2-prep` ledgers untouched).
2. **Verify `Seal-1` (`bc4aa438...`)** and run `B-live` (`12` tasks, seed `2108`, `paid_ready/live12_manifest.json`) concurrently with leading-candidate `H-P-Verify-EA` live end-to-end (`12` tasks, `4` expected local accepts + `8` Stage-2 escalations) — verifying Stage-1 live-vs-probe identity per §4.3.
3. **Run paired `H-AR-Verify-Gated` branch** on the `1` primary sealed checkpoint (`paid_ready/har_primary_manifest.json`, `1` low-effort assist call) + optional exploratory ungated `H-AR-Verify` on the `3` exploratory checkpoints (`paid_ready/har_explore_manifest.json`, `3` low-effort assist calls, labelled exploratory and excluded from promotion).
4. **Emit `Seal-2`** (`seal2_paid.json` chaining `Seal-1`), reconcile `100%` of H2 ledger receipts, and **only after both seals verify**, run the single offline hidden scoring batch over the union of sealed candidate SHA-256s (`csc2108-judge:0.2.1`).
5. **Analyze & rank** all candidates against §11 (`C1–C6`), execute the focused **Claude Opus 5.5** strategic selection review (preserved untouched during daytime), audit & freeze final Condition `H` and `C+` for Monday's 240-cell validation campaign.
