# Sanitized evidence: F/G overnight exploration (2026-12-01/02)

This folder was produced by `python -m fg.export_sanitized`, and every file passed `guided_agent.privacy.scan`. The
interpretation is in `fg/docs/03_RESULTS.md`, and the code and specs are in `fg/README.md`.

| Path | Content |
| --- | --- |
| `runs.analysis.json` | One process and outcome record per live run (`fg.analyze_fg`). It includes pairing with live host C, hidden pass **counts** only, and the process telemetry |
| `runs/<batch>/<run>.json` | Compact per-run record: exit, budgets, public trace, F gate entries and witnesses, the G controller record, the lb-v1 record, and the hidden verdict counts |
| `g_messages/<batch>/<run>.json` | The exact G message delivered to the local agent (body and raw frontier text) |
| `g_artifacts/` | Frontier G artifacts, bound to the prompt, provider configuration and evidence hashes (`api` = primary draws; `api-draw2` = the A4 repeat draw) |
| `d2_api_bundles/` | The statement-only `D2_BUNDLE_V1` API authorings (contract plus verification module) |
| `plans/` | Spec lists, the official-C candidate cohort (`cohort-v1.json`) and the host-C cohort (`host-cohort.json`) |
| `reports/` | Matched tables, and Gemini's offline F evaluation report |
| `api-ledger-fg.sanitized.json` | The fail-closed ledger: 40/40 requests, all completed |
| `MANIFEST.json` | sha256 of every exported file |

**Not exported** (kept in the study root `E:\CSC2108Local\fg-study`):

* hidden tests and expected outputs;
* trajectories and raw Ollama logs;
* compiled banks with materialized inputs;
* submissions;
* host identity.
