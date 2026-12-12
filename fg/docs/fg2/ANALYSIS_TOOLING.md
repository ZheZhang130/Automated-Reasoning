# FG2 Analysis, Reporting, Economics, and Sanitized Export Tooling

This document describes the FG2-session analysis stack extending the overnight FG tools (`fg/analyze_fg.py`, `fg/report_fg.py`, `fg/economics.py`, `fg/export_sanitized.py`) without modifying them. All tools read `E:\CSC2108Local\fg2-study` (via `CSC2108_STUDY_ROOT`) and the read-only overnight reference root `E:\CSC2108Local\fg-study` (via `CSC2108_FG1_STUDY_ROOT`).

## Environment Setup

```powershell
$env:PYTHONUTF8 = '1'
$env:CSC2108_STUDY_ROOT = 'E:\CSC2108Local\fg2-study'
$PY = 'E:\CSC2108Local\.venv\Scripts\python.exe'
```

## 1. Per-Run Analysis (`fg/analyze_fg2.py`)

Produces one normalized record per run across any combination of FG2 and overnight FG1 batches.

```powershell
# Inspect FG2 batches (det3, pc, g2a)
& $PY -m fg.analyze_fg2 det3 pc g2a

# Save JSON records and include overnight FG1 batches explicitly
& $PY -m fg.analyze_fg2 g2a f2s1 f2af fg1:g1 fg1:f1 --out E:\CSC2108Local\fg2-study\reports\analysis-fg2.json
```

**Batch resolution:** Bare names check `fg2-study/runs/<batch>` first, then `fg-study/runs/<batch>`. Prefix with `fg1:` or `fg2:` to disambiguate, or pass a direct directory path. Incomplete directories (`.incomplete-*`) are ignored, and unevaluated in-flight runs (missing `eval/<run_id>.json`) are handled gracefully (`evaluated=False`, showing public-test progress).

**Live-C pairing & invariants (A1):**
- Pilot runs pair with `fg2-study/runs/pc` on `(task_id, seed)`.
- Dev runs pair with overnight live-C runs in `fg-study/runs/<batch>` (`census`, `det1`, `det2`, `census2`, `census3`), reusing `fg.analyze_fg.C_REFERENCE_BATCHES` and `fg.analyze_fg._responses` / `process`.
- **Triggered mid-run arms** (`G`, `G2`, `G2x`, `F`, `F2`): record `trigger_model_call_index` (and `trigger_model_call_indices`), check `responses_diverge_at >= trigger_model_call_index` (`prefix_identical_to_live_C`), and verify `trigger_candidate_sha256` equals live C's judged candidate hash at the same trigger point (`trigger_hash_equals_live_C`).
- **Non-triggered mid-run arms** (e.g., silent F2 safety states, self-recovering `G2-defer-*`, or undelivered triggers): checked for exact reproduction of live C (`nontriggered_repro_ok`: identical Ollama responses, submission hash, exit status, and hidden score). Any violation sets `nontriggered_repro_ok=False` and `pairing_ok=False`.
- **Upfront arms** (`C2-direct`, `C2-refined`, `C-R0`, `C2-*+G2-*`): alter turn-0 guidance by design and are labelled `pairing_mode='upfront_different_prefix'` (`prefix_identical_to_live_C=None`).
- **Extracted fields:** hidden pass/total/rate, exit, actions, repairs, triggered/requested/delivered, intervention & augmentation counts, decision(s), defect class(es), `prompt_id`/`prompt_sha256`/`messages_sha256`/`response_sha256`, `cache_hits` vs `fresh_requests`, `new_spend_usd` vs `replayed_historical_cost_usd`, per-run gross and net times (`gross_attempt_seconds`, `local_net_s`, `frontier_wait_live_s`, `frontier_wait_replay_s`, `gate_seconds`, `spec_author_seconds`), and F/F2 gate outcomes (`f_gate_checks`, `f_gate_fired`, `f_gate_reason`, `f_witness_kind`, `f_violated_post_id`, `f_violated_post_ids`).

## 2. Matched Markdown Reports (`fg/report_fg2.py`)

Builds matched Markdown tables grouped by arm family with explicit triggered vs. not-triggered denominators, rescues (`C fail -> arm pass`), regressions (`C pass -> arm fail`), unchanged counts, partial-credit Δ, decision and defect-class distributions, per-state rows, and a dedicated Pairing & Non-Triggered C-Reproduction Audit.

```powershell
# Report on det3, pc, and g2a alongside matched overnight FG1 reference arms
& $PY -m fg.report_fg2 det3 pc g2a --include-overnight

# Full FG2 session report written to Markdown
& $PY -m fg.report_fg2 det3 pc g2a f2s1 f2af --include-overnight --out E:\CSC2108Local\fg2-study\reports\fg2_matched.md
```

**Sections emitted automatically when matching data is present:**
1. **Live C Baseline Census & Determinism Checks** (`det3`, `pc`, trajectory classes: `pass_direct`, `self_recover`, `pphf`, `fail_public`, `other_fail`).
2. **G2 Family vs Live C & Overnight G Reference** (`g1`, `gsafe`, `g1r`, `gext`, `probe-r0` matched to G2 states; includes in-sample dev disclosure and v1 package-comparison note).
3. **C2 Upfront Controls (& C2+G2) vs Live C** (`C2-direct`, `C2-refined`, `C-R0`, `C2-*+G2-*`).
4. **F2 Family vs Live C & Overnight F Reference** (`f1`, `f2`, `fext`, plus Gate & Witness summary with safety false alarms and violated `POST-k` IDs).
5. **Matched Cross-Source Contrast** (`F2-at-fail` vs `F2-at-fail-public` vs `G2-replan` on matched G trigger states).
6. **Pilot Cohort Matched Results** (pilot intervention arms paired with `fg2-study/runs/pc`).
7. **Pairing & Non-Triggered C-Reproduction Audit** (lists every `pairing_ok=False` or `nontriggered_repro_ok=False` run, or confirms 0 flags).

## 3. Economics & Per-Run Latency (`fg/economics_fg2.py`)

Computes cold-start and 3-seed amortized cost, cost per successful solution, frontier requests per attempt, per-run gross/net latency, and paid-API ledger reconciliation.

```powershell
# Economics for pilot C and g2a
& $PY -m fg.economics_fg2 pc g2a

# Full session economics with JSON dump
& $PY -m fg.economics_fg2 pc g2a f2s1 f2af --seeds 3 --out E:\CSC2108Local\fg2-study\reports\fg2_economics.md --json-out E:\CSC2108Local\fg2-study\reports\fg2_economics.json
```

**Accounting rules:**
- **Ledger-backed actuals:** Resolves costs from `api-ledger-fg2.json` (and `api-ledger-fg.json`) by `request_id` or `ledger_index`, falling back to artifact/run token-derived standard USD.
- **Cold vs. 3-seed amortized:**
  - `C2-direct`: 1 upfront call (`C2-direct-v1`).
  - `C2-refined`: 2 upfront calls (parent `plan-v1` + `C2-refined-v1`).
  - `C`, `G2-*`, `F2-*`: parent `plan-v1` + spec authoring when used (`F2-*` lazy or reused bank; `$0` when skipped/unreached on cold attempt; `$0` for `F2-at-fail-public`) + mid-run calls.
  - Amortized divides task-level upfront artifacts by `--seeds` (default `3`); mid-run calls stay per attempt.
- **Replays vs. new spend:** Cache hits count `$0.00` in `New $`, report historical cost separately in `Replay hist $`, and retain historical cost in `Cold $/att` and `Amort $/att` so replays never make an arm appear artificially cheaper than an unseen problem.
- **Unsuccessful paid calls:** Non-`completed` ledger rows (`http_error`, `transport_error`, `pending`) retain their full pre-request conservative reservation and are reported in both the per-arm table (`Unsucc. calls`) and the ledger reconciliation table.
- **Per-run timings:** Gross run latency, cold end-to-end latency (including upfront authoring latency), and local net coding time are computed **per run first**, then summarized (median and mean) — never by summing marginal medians. Live and replay waits are reported separately.
- **Historical context:** Official B (`$0.0103`/att) and C (`$0.0095` cold / `$0.0032` amortized) from `fg/docs/03_RESULTS.md` §5 are displayed in a separate, explicitly labelled **historical / unmatched** table.

## 4. Sanitized Export (`fg/export_fg2.py`)

Exports sanitized FG2 evidence to `results/fg2-exploration/` (or `--out DIR`) and writes `MANIFEST.json` with SHA-256 checksums.

```powershell
# Export all FG2 batches into results/fg2-exploration/
& $PY -m fg.export_fg2

# Dry-run export to a staging directory
& $PY -m fg.export_fg2 --batches det3 pc g2a --out E:\CSC2108Local\fg2-study\reports\export-staging
```

- **Exported (sanitized via `guided_agent.privacy.sanitize`):** `runs.analysis.json`, `economics.json`, compact allowlisted `runs/<batch>/<run_id>.json` (hidden pass counts only), `g2_messages/`, `f2_messages/`, `c2_artifacts/`, `g2_artifacts/`, `f2_artifacts/`, `pilot_plans/`, statement-only `f2_spec_bundles/`, `plans/`, `reports/`, `api-ledger-fg2.sanitized.json`, and `MANIFEST.json`.
- **Strictly excluded (and checked before writing `MANIFEST.json`):** hidden tests and expected outputs, `trajectory.json`, `ollama-responses.json`, compiled `*.bank.json`, `submission.py`/`solution.py`, and `host_identity`. Every exported file and `fg/docs/fg2/*.md` must pass `guided_agent.privacy.scan` with 0 findings.

## 5. Tests

```powershell
& $PY -m unittest fg.test_analyze_fg2 fg.test_g_and_ledger
```
