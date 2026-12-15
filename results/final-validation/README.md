# Final independent validation: results package

This is the canonical, sanitized results package for the CSC2108 final independent validation: four frozen arms
(B, C+, G, H = `H-P-Stress-EA`) and the shadow B-Guard, on 20 unseen tasks with 3 seeds each (240 cells), run
2026-12-15 (UTC).

* **Start here:** [FINAL_REPORT.md](FINAL_REPORT.md)
* **For the paper:** [PAPER_HANDOFF.md](PAPER_HANDOFF.md)
* **Reviews:** [REVIEWS.md](REVIEWS.md)
* **Run history and every operator decision:** [OPERATIONS_AND_DEVIATIONS.md](OPERATIONS_AND_DEVIATIONS.md)

## Headline (frozen judge, assigned denominators, 60 attempts per arm)

| Arm | Hidden pass | API $ per attempt (standard) | Wall p50 | GPU s / attempt |
| --- | --- | --- | --- | --- |
| B (frontier only) | 54/60 (90.0%) | $0.01070 | 10.9 s | 0 |
| B-Guard (shadow of B) | 54/60 (90.0%) | $0.00786 | n/a | 0 |
| H (`H-P-Stress-EA`) | 53/60 (88.3%; bounds 88.3–90.0%, 1 unresolved) | $0.00729 | 21.0 s | 4.6 |
| G (strict G3-replan) | 46/60 (76.7%) | $0.00181 recurring · $0.01029 cold · $0.00463 amortized | 17.8 s | 17.9 |
| C+ (evidence-free replan) | 44/60 (73.3%) | $0.00044 recurring · $0.00893 cold · $0.00327 amortized | 18.5 s | 19.5 |

Paired, by task clusters (wins/losses; 95% bootstrap CI of the pass difference):

| Pair | Wins / losses | Difference [95% bootstrap CI] | Note |
| --- | --- | --- | --- |
| H vs B | 0/0, 1 unresolved | −1.7 pp [−5.0, 0.0] | — |
| H vs G | 7/0 | +11.7 pp [0.0, +25.0] | inconclusive; t-CI includes 0 |
| H vs C+ | 9/0 | +15.0 pp [+3.3, +28.3] | — |
| G vs C+ | 2/0 | +3.3 pp [0.0, +10.0] | inconclusive |
| B-Guard vs B | 0/0 | 0 | — |

Physical spend was 334 frontier requests: $1.3835 standard, $1.1629 project-cached and $8.8494 conservative
(6×, including one held reservation). The authority was 750 requests / $45.

## Evidence classes (never pooled)

| Class | Cohort | Where |
| --- | --- | --- |
| Original A–E benchmark | 60 tasks × 3 seeds, Ollama 0.40.17 | [immutable export `b4d944c`](https://github.com/ZheZhang130/Automated-Reasoning/tree/b4d944ce78efd53c1b712275c1c713441aac36e4/results/final-main) |
| Historical F/G extension | same 60 tasks, Ollama 0.40.19, 4 unresolved | [immutable export `aac8eb5`](https://github.com/ZheZhang130/Automated-Reasoning/tree/aac8eb55d0e9296bb4b08effcd1a46723a547659/results/fg-historical) |
| H1 development | consumed development tasks | [`h/docs/h1`](../../h/docs/h1) |
| H2 development and freeze | 43-task reserve and `live12` | [`h/docs/h2`](../../h/docs/h2) (frozen pre-validation state at `01d8e58`) |
| **Final independent validation** | **20 never-opened tasks × 3 seeds** | **this directory** |

## Files

| Path | Content |
| --- | --- |
| `analysis/` | Registered analyzer outputs: `monday_analysis.json`, `monday_analysis_report.md`, `monday_arm_summary.csv`, `monday_paired_summary.csv`, `fig_cost_vs_pass.svg`, `fig_hardware_sensitivity.svg`. Task identities are replaced by aliases; the content is otherwise unchanged. |
| `figures/` | Supplementary descriptive figures (SVG + CSV): difficulty strata, cost per attempt by plan basis, paired deltas with both CIs, H routing |
| `data/cells.csv`, `cells.json` | One row per assigned cell: arm, alias, stratum, seed, terminal status, operator classification, hidden outcome, submission SHA-256, timing, paid requests |
| `data/task_clusters.csv` | Per-task passes for each arm (the clustering unit) |
| `data/ledger_requests.csv` | All 334 frontier request records (333 completed, 1 failed with a held reservation): lane, arm, alias, seed, turn, state, tokens, latency, and the three price bases (no payloads) |
| `data/monday_report_sanitized.json`, `monday_hidden_scores_sanitized.json` | Unified report and per-cell frozen-judge verdict summaries (case verdicts and times only, no test content) |
| `data/derived_metrics.json` | Descriptive ratios used in the report (savings %, latency deltas, per-correct costs) |
| `data/independent_reproduction.json` | Headline numbers recomputed from the raw ledgers and scores without the analyzer |
| `provenance/campaign_attestation.json` | Freeze pins: commit, code and policy hashes, model and judge identities, budget, schedule, seal, plan bindings, artifact digests |
| `provenance/decisions_seal_summary.json` | Seal v2 summary: 237 dispatcher-completed, 3 operator-classified, 1 unresolved |
| `provenance/operator_resolutions.json` | The three operator classifications with evidence and history |
| `provenance/judge_screen_prescoring.json` | Outcome-blind output-semantics screen of the 20 statements |
| `provenance/judge_determinism_v1_v2.json` | Scoring v1 vs v2 comparison (0 differences) |
| `tools/` | Launcher and export, audit, reproduction, figure and screen scripts; path constants read from the environment (see `EXECUTED_LAUNCHER_SHA256.txt`) |

## Reproduction

Private inputs stay outside the repository: the staged cohort, hidden suites, model payloads, candidate source,
ledgers and the operator key. With access to them, set `CSC2108_LOCAL_ROOT` to the host data root and run from
the repository root, with the project venv and `CSC2108_STUDY_ROOT` unset:

```powershell
$env:CSC2108_LOCAL_ROOT = '<LOCAL_ROOT>'
$py = '<VENV_PYTHON>'; $t = 'results/final-validation/tools'
& $py -I -X utf8 "$t/mv240.py" status                     # outcome-free campaign state
& $py -I -X utf8 "$t/mv240.py" score                      # frozen-judge scoring after the seal (about 20 min)
& $py -X utf8 -m h.monday.analyze_monday analyze `
    --report   "<LOCAL_ROOT>/monday-validation-240/scoring/monday_report.json" `
    --scores   "<LOCAL_ROOT>/monday-validation-240/scoring/monday_hidden_scores.json" `
    --manifest "<LOCAL_ROOT>/monday-validation-240/monday_freeze_manifest.json" `
    --out-dir  "<LOCAL_ROOT>/monday-validation-240/scoring/analysis"
& $py -I -X utf8 "$t/reproduce_final.py" reproduction.json # analyzer-independent recomputation
& $py -I -X utf8 "$t/export_final.py" results/final-validation
& $py -I -X utf8 "$t/make_figures.py" results/final-validation
& $py -I -X utf8 "$t/audit_final_validation.py" results/final-validation .
```

The full launch sequence was `keygen → ticket → prepare → stage → plans → freeze → dispatch`. Operator inspection
then ran `resolve → continue` three times, followed by `seal → score → reseal → score` (see
OPERATIONS_AND_DEVIATIONS.md).

## Privacy and firewall

The package carries no task IDs, statements, titles, hidden or public test content, candidate source, model
prompts or outputs, provider request IDs, credentials or private paths. Per-task content digests that could be
matched against the public dataset are dropped. Aliases are keyed with the operator secret.

`tools/audit_final_validation.py` checks every file for the 103 protected IDs in all spellings, private paths and
secrets, the 240 per-task digests, and 4,416 hidden-test lines or files. It also checks forbidden content keys.
The remaining 83 reservation tasks were never opened.

## Verification status (2026-12-15)

| Check | Result |
| --- | --- |
| Preflight before any paid call | `h.audit_h2_final` PASS; 52/52 Monday runner, live-support and analyzer tests PASS; `preflight_monday` PASS |
| Independent reproduction (`tools/reproduce_final.py`) | Per-arm passes, unresolved counts, B-Guard, 334 requests, standard/cached/conservative USD, per-arm ledger costs and all six conditional paired means match the analyzer |
| Judge determinism | 0 verdict differences between two complete scorings (240 cells + 60 shadow) |
| Package audit (`tools/audit_final_validation.py`) | PASS on `feat/csc2108-h` and `master`: 0 protected IDs, 0 per-task digests, 0 hidden-test content, 0 private paths or secrets; frozen source invariant since `01d8e58` |
| Independent reviews | Sol: PASS WITH CORRECTIONS (applied); Astra: sound as a bounded comparison, revisions applied (see REVIEWS.md) |
| Frozen development audits (`h.audit_h2_final`, `h.audit_h2_prep`, `h.audit_h1_export`) | All checks pass except their development-era rule "no files outside `h/`". That rule now reports exactly the 41 files of this package, by design; the package audit's invariance check replaces it after the campaign. |
