# 04 — Revised H2 Experimental Plan, Selection Criteria, Budgets & Reproduction

Because `V1`, `V2`, `H-P-EA`, `H-AR` (`h-ar-v2`), and all nine Monday infrastructure blockers (`M01–M09`) are **already implemented and unit/smoke-verified**, tomorrow's H2 evaluation on the **unopened 43-task H2 development reserve** (`3E / 7M / 33H`) compresses cleanly from 8 hours to **~6–7 hours**, preserving our full **Claude Opus 5.5** allowance for the strategic selection review before Monday freeze.

---

## 1. Prospective H2 Candidate Lineup (43-Task H2 Reserve — Sealed & Unopened)

| Arm / Policy | Stage-1 Cut & Early Abort | Local Verification | Selective Reasoning Assist | Role in H2 |
|---|---|---|---|---|
| **`H-P`** | `<=512` tok, `<=3` act, `<=45 s`, clean | None | None | Reference baseline |
| **`H-P-Strict`** | `<=320` tok, `<=3` act, `<=30 s`, `<=45` lines | None | None | Pre-audited conservative fallback |
| **`H-P-AST`** | `<=512` tok, `<=3` act, `<=45 s`, clean | Clean constraints-only AST veto | None | Static ablation (isolates executable `V1` value) |
| **`H-P-Stress-EA`** | `<=512` tok + **Turn-1 early abort (`513`)** | **`V1`** conditional sandboxed timing (`2.0 s`) | None | Defended Tier-1 contender |
| **`H-P-Verify-EA`** | `<=1,024` tok + **Turn-1 early abort (`1,025`)** | **`V1`** timing + **`V2`** Tier-2 diff (`8` inputs, `5.0 s`) | None | **Leading baseline contender** |
| **`H-AR-Verify-Gated`** | `<=1,024` tok + **Turn-1 early abort (`1,025`)** | **`V1`** + **`V2`** + post-repair **`G1–G4`** (`assisted_diff`) | **`h-ar-v2`** gated (`>=950` chars, `low` effort, code-free) | Controlled `C/D/E/G+F` continuity contender (paired on triggered cells only) |
| **`R0` (logged comparator)** | Same Stage-1 prefix as `H-P-Verify-EA` | Same `V1`/`V2` | None (`$0` API; `6`-act / `45 s` repair leash) | Zero-API comparator on triggered `T2` cells |

**Dropped / Deferred (not run in H2):** Statement-only upfront routing (`H-Route`), `R2` (pre-impl sketch), `R3` (paid witness gen), `R4` (adaptive frontier effort, deferred to keep `medium` effort fixed for attribution), `H-R30`, `H-R-Clean30`, `T`, `H-P-Skip`, universal `C`, full paid `G` review, full `F4/F5`, `D-Esc`, and full local `V` oracle.

---

## 2. Prospective Selection Criteria (Signed Before Opening H2 Reserve)

All criteria below must be signed off **before** opening the 43-task H2 reserve manifest:

| Criterion | Pre-Registered Gate |
|---|---|
| **1. Correctness** | **`0` wrong local accepts** across all `63` H2 probes and `0` regressions on the H1 smoke counterexamples (`abc356_e@2109`, `abc388_f@2108`, `abc400_c@2110`, `abc392_f@2110`). On the `12`-task live paired subset (`3E/4M/5H`, seed `2108`), require **`0` B-pass / H-fail losses** and **`0` losses against resolvable shadow `B-Guard`**. Report paired wins, losses, unresolved pairs, and worst-case bounds separately; any unresolved decision-critical pair blocks promotion. |
| **2. Verification Benefit (`V1` & `V2`)** | `V1` (`H-P-Stress-EA`) must catch `>=1` wrong accept or save `>=1` hidden-correct vetoed candidate relative to `H-P-AST` on H2. `V2` (`H-P-Verify-EA`) must recover **`>=2` distinct hidden-correct H2 tasks** in the `513–1,024`-token band with positive matched savings over `H-P-Stress-EA` at **both** undiscounted and cached rates. |
| **3. `H-AR-Verify-Gated` Honest Promotion Rule** | Because `H-AR-Verify-Gated` is identical to `H-P-Verify-EA` on non-triggered cells, it is evaluated **paired on triggered cells only** alongside `R0`. It is eligible for promotion over `H-P-Verify-EA` **if and only if**: (a) **`0` wrong local accepts**, (b) **`>=50%` hidden-correct G1–G4 rescue rate** across **`>=6` assisted cells** (combined smoke + H2), and (c) **competitive net economics** — positive net dollars vs `H-P-Verify-EA` at both rates with GPU priced explicitly at `$0.25/GPU-hr`, *or* within `>= -$0.0005` per assigned attempt if explicitly selected on research-coherence grounds with any measured cost shortfall transparently disclosed. **Never** conceal a cost shortfall or promote an empirically failing assist (`<50%` rescue or any wrong accept). |
| **4. Matched Cold & Cached Cost Floors** | On the fixed `12`-task live pairs (Monday-weighted `20/40/40`), require **`>=15%` savings vs `B-live`** AND **`>=5%` savings vs shadow `B-Guard`** at **both** undiscounted (`$2/$10`) and project-cached (`$0.10/M`) rates. Rank passing candidates by the smaller of the two savings over `B-Guard` (ties within `2` percentage points favor the simpler gate, then lower live `p90`). |
| **5. Latency & Local GPU Bounds** | Live `H` **`p50 <= B p50 + 25 s`**, **`p90 <= B p90 + 60 s`**, and mean local inference **`<= 30 s/attempt`** (expected **`< 15 s/attempt`** thanks to `H-P-EA` Turn-1 early abort). Include all checks, waits, and canceled work; report GPU hours, CPU seconds, and break-even hardware rates. |
| **6. Reliability, Auditability & Fallback** | Complete decision-critical cells, exact artifact/policy SHA-256 bindings, pinned model/effort, `100%` reconciled ledger receipts, zero duplicate charges, and zero leakage. `H-P-Strict` is pre-audited as the conservative fallback (carrying any measured savings shortfall transparently). Any unresolvable correctness or integrity failure triggers **`H no-go`** and blocks Monday launch. |

---

## 3. Experiment Sizes & Paid API Budget Requirements

### 3.1 Tomorrow's H2 Reserve Campaign (`43` Tasks: `3E / 7M / 33H`)

- **Stage-1 Probes (`$0` Frontier API, Single GPU Lane):**
  - `43` tasks × seed `2108` + `20` tasks (all `10` E/M + `10` outcome-blind manifest-hash-selected H) × seed `2109` = **`63` probes**.
  - With `H-P-EA` (`num_predict=1025` for `H-P-Verify-EA` / `513` for `H-P-Stress-EA`), truncated hard cells abort in `~8.5–17 s` instead of `~42 s`, cutting total Stage-1 GPU wall roughly in half relative to H1.
- **Live Paired Subset (`12` Tasks: `3E / 4M / 5H`, seed `2108`, Manifest-Hash Selected):**

| Workstream | Estimated Requests | Est. Standard USD | Est. Conservative USD (`6×`) | Notes |
|---|---:|---:|---:|---|
| `B-live` (`12` tasks, seed `2108`) | `~40` | `~$0.28–$0.45` | `~$1.70–$2.70` | Runs concurrently on API lane while GPU runs probes |
| Leading `H` arm end-to-end (`12` tasks) | `~25–35` | `~$0.20–$0.35` | `~$1.20–$2.10` | Clean guarded Stage-2 escalations only |
| Paired `H-AR-Verify-Gated` on triggered cells (`~4–6` cells) | `~6–12` | `~$0.04–$0.08` | `~$0.25–$0.50` | Only triggered cells branch; paired against `H-P-Verify-EA` & `R0` |
| Verification / rerun / contingency buffer | `~15–20` | `~$0.13–$0.22` | `~$0.85–$1.30` | Covers any secondary comparison or infra retry |
| **Total Expected H2 Spend** | **`~95–130`** | **`~$0.65–$1.10`** | **`~$4.00–$6.60`** | **Fresh isolated H2 ledger** (leaves frozen H1 ledger untouched) |

- **Recommended Tomorrow H2 Ledger Authorization:** Fresh isolated H2 ledger with hard cap **`180` requests / `$15.00` conservative** (`$0` drawn from the frozen H1 ledger).

### 3.2 Monday's 240-Cell Validation Campaign (`20` Tasks `4E/8M/8H` × `3` Seeds × `4` Arms)

- **Scope:** Official `B` (`60` cells on API lane) + `20` shared `plan-v1` calls (FG lane) + `C+` replans + `G` `G3-replan` reviews + frozen `H` Stage-2 escalations (plus gated assists if `H-AR-Verify-Gated` wins promotion).
- **Recommended Dedicated Monday Joint Authorization (authorized separately Monday after H2 freeze):** **`750` requests / `$45.00` conservative** across the coordinated `api-ledger-monday-fg.json` + `api-ledger-monday-h.json` bridge (protocol worst-case ceilings prior to reruns remain `1,740` FG + `1,760` H as disclosed in `M03`).

---

## 4. Compressed Realistic Tomorrow (H2) Schedule (`~6–7` Hours)

| Window | Phase & Concrete Deliverables |
|---|---|
| **Hour `0.0–0.5`** | Authorize fresh H2 ledger (`180` req / `$15` cons), sign prospective selection criteria & H2 reserve manifest order, verify clean preflight (`h.audit_h2_prep`, `verify_firewall.py`, `244` unit tests). |
| **Hour `0.5–2.5`** | Run **`63` H2 Stage-1 probes** (`$0` API, GPU lane, accelerated by `H-P-EA`) **concurrently** with **`12`-task `B-live`** on the API lane; reconstruct read-only `B-Guard` shadows as `B-live` finishes. |
| **Hour `2.5–3.5`** | Seal probe route decisions (`decisions_sealed.json`), run triggered-cell paired **`H-AR-Verify-Gated`** + **`R0`** branch (`~4–6` cells), score all `63` probes offline against hidden suites, and rank all candidates against the pre-signed gates. |
| **Hour `3.5–4.5`** | Execute live end-to-end **leading `H` candidate** on the `12`-task paired subset; run full cross-rate cost attribution (`standard` & `cached`), latency quantiles (`p50`/`p90`), GPU/CPU break-even, and ledger reconciliation. |
| **Hour `4.5–5.5`** | **Claude Opus 5.5 focused strategic architecture review** (using the 100% preserved Opus allowance saved tonight) to scrutinize correctness, `V1`/`V2` coverage, `H-AR-Verify-Gated` vs `H-P-Verify-EA` trade-offs, and fallback readiness. |
| **Hour `5.5–6.5`** | Independent code/claims/firewall audit (`h.audit_h2_prep`, `h.audit_h1_export`, `verify_firewall.py`), freeze final `H` & `C+` definitions + Monday campaign template, commit & push the signed Monday launch manifest. |

---

## 5. Exact Reproduction, Fingerprints, Test Commands & Recovery Instructions

Run from the repository root (`ar-h/`) using `<venv-python>` (`$0` API, `$0` Ollama/Docker):

```powershell
# 1. Automated H2-prep sanitization, 103+43 firewall, ledger, policy & frozen-baseline audit
<venv-python> -m h.audit_h2_prep

# 2. Automated H1 export sanitization & frozen-baseline audit
<venv-python> -m h.audit_h1_export

# 3. Authoritative 103-task holdout & 20-task Monday validation firewall verifier
<venv-python> <local-root>/h1-study/work/firewall/verify_firewall.py

# 4. Full H / C+ / Monday offline unit & synthetic 240-cell dry-run suite (244 tests)
<venv-python> -m unittest h.test_reasoning_assist h.test_verify_local h.test_h h.test_c_plus h.monday.test_monday

# 5. Frozen FG baseline regression suite (262 discovered: 246 pass, 16 skipped)
<venv-python> -m unittest discover -s fg -t .
```

**Crash & Resume Recovery Instructions:**
- **H2 probes / live runner (`h/runner_h.py`):** Per-cell JSON outputs and ledger slots are atomic and content-addressed by `(policy, task_binding, seed)`. On interruption, re-run with the same study root and ledger: completed cells replay at `$0` new spend, and any partial/orphan `"reserved"` ledger row must be audited before continuing.
- **Monday 240-cell dispatcher (`h/monday/dispatcher.py`):** Re-run `MondayDispatcher.run()` against the same campaign root. It resumes strictly from `monday_queue_state.json`, rejects faulted `C+` artifacts, refuses to resume across any freeze-manifest or schedule drift, detects orphan `"reserved"` ledger rows fail-closed until reconciled via `reconcile_aborted`, and will not emit `decisions_sealed.json` until `240/240` cells verify clean.

---

## 6. Sealed Untouched Cohort Confirmation

The following cryptographic digests attest that **zero** H2 development reserve tasks and **zero** Monday validation / protected holdout tasks were opened, inspected, or leaked during preliminary H2 engineering:

| Sealed Cohort | Scope & Split | Attested SHA-256 | Status |
|---|---|---|---|
| **H2 Development Reserve** (`h2_disjoint_reserve_43.json`) | `43` tasks (`3E / 7M / 33H`), disjoint from exposed `102` and reserved `103` | `11395333dca58f63ff5f1949882119de452ca42e6a3e4fac3a1577006a1df23e` | **100% Sealed & Untouched** (`0` occurrences across repo) |
| **Monday Validation Cohort** (`final_validation_20.json`) | `20` tasks (`4E / 8M / 8H`) × `3` seeds = `240` Monday cells | `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249` | **100% Sealed & Untouched** (`0` occurrences across repo) |
| **Protected Holdout Reservation** (sorted 103-ID list) | `103` tasks (`31E / 25M / 47H`), `0` overlap across all `12` exposure sources | `8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd` | **100% Protected** (verified by `verify_firewall.py` & `h.audit_h2_prep`) |
