# `fg/`: Conditions F and G (overnight exploration, 2026-12-01/02)

**F, planning with contract-guided verification:** the official C plan, plus a statement-only executable bank that
the harness runs after every public pass.

**G, feedback-conditioned replanning:** the official C plan, plus one frontier review at the first qualifying public
failure. The review gives a decision and a single transcribable recipe.

Results and interpretation are in `docs/03_RESULTS.md`. The plan with timestamped amendments is in
`docs/00_PLAN.md`, and the chronological lab notes are in `docs/LAB_NOTES.md`.

## Code map

| File | Role | Owner |
| --- | --- | --- |
| `runner_fg.py` | Shared attempt runner on the frozen `frozen-v6` runtime: the official `plan-v1` + `inject-v1` C path, dormant F gate, G controller and lb-v1 hooks, the scripted test-coder path, the resumable batch, and hidden evaluation bound to the submission hash | lead |
| `g_replan.py` | G prompts (`G-replan-v2`, `G-refresh-v2`, `G-diagnosis-v2`), evidence packet, validator, decision rendering, providers (API, isolated Codex replay, fixed), the bound artifact cache, and `GController` | lead |
| `f_verify.py` | F gate `FGate` (modes property, stress, sham, oracle) with the four D2 fixes, witness ranking and shrinking, the delivery cap and cache | Gemini |
| `f_offline.py`, `f_lean.py` | Offline F evaluation harness; the lean bank prompt (an untested variant) | Gemini |
| `interface_lb.py` | `lb-v1` content-free loop-breaker (an interface sensitivity probe, not F or G) | Gemini |
| `ledger_fg.py` | Fail-closed paid-API ledger: 40 requests / $10 conservative, validated under the reservation lock, no default fallback, row validation | lead |
| `author_banks.py`, `compile_bank.py` | Statement-only `D2_BUNDLE_V1` API authoring through the ledger; compilation with gate-aligned builtins | lead |
| `cohort.py`, `host_states.py` | The official-C candidate pool (frozen rules), and host-C state selection (amendment A1) | lead |
| `plan_runs.py`, `ops/queue_worker.ps1`, `ops/run_batch.ps1` | Spec builder; a durable sequential GPU queue (detached from tool lifetimes, with Ollama keep-alive) | lead |
| `analyze_fg.py`, `report_fg.py`, `economics.py` | Per-run process records paired with live C (trigger hash and response-prefix equality), matched tables, cold/amortized cost | lead |
| `test_g_and_ledger.py`, `test_f_verify.py`, `test_interface_lb.py`, `test_integration_runner.py` | Offline tests (no GPU, API or Docker), plus end-to-end scripted-coder tests (`FG_INTEGRATION=1`: real sandbox and judge, no GPU) | lead / Gemini |

## Exact specifications (hashes are sha256 of the exact text)

* **Shared, unchanged official artifacts:**
  * `plan-v1` prompt `f4f830d2…`, `inject-v1` plan template `e5d9ff35…`, `D2_BUNDLE_V1` `ed475797…`;
  * agent `frozen-v6`, with the 38 frozen files verified per attempt;
  * `qwen3.5:9b` Q4_K_M, digest `56671c2a…3c90`;
  * budgets of 20 actions, 3 repair groups, 600 s and 180 s per request;
  * seeds 2108–2110 (the A8 extension adds 2111–2113).
* **G prompts:** `G-replan-v2` `d4c051f4…`, `G-refresh-v2` `d8bc39e1…`, `G-diagnosis-v2` `f8c0a2a4…`.
* **G delivery templates:** replan `f804c8d4…`, refresh `bf482b81…`, diagnosis `a9ac6d93…`, sham `7eec20b1…`.
* **G trigger:** the official E trigger (`guided_agent.diagnosis.qualifies`), plus a **required, equal** judged code hash.
* **G delivery:** one user message right after the triggering observation. The harness renders the decision as one
  fixed instruction line, followed by Diagnosis, Plan to implement now and Check, then the shared procedural tail.
  Nothing is reset, and the frontier wait, including packet construction, is excluded from both local clocks.
* **F trigger:** every authoritative public **pass** of a non-empty candidate.
* **F gate bounds:** judge-calibrated time limits (6.0 s soft, 6.9 s hard; near-limit results are logged, not
  delivered); all small pools at the first check; in-sandbox stress up to 32 MiB; at most 3 deliveries; same-hash
  re-gates are cached.
* **F note:** neutral provenance, candidate sha prefix, POST id and quoted rule, witness input and output (or stderr
  tail and exit code), and a reproduction command. The input is written to `/workspace/.verify/caseN.in` as data
  only; check code never enters the workspace. The gate's wall time is excluded from the local clocks and recorded as
  `verification_seconds`.
* **F bank:** one statement-only `D2_BUNDLE_V1` API call per task, reused across seeds, compiled and calibrated on
  the public examples in a throwaway sandbox (`--network none`, read-only, non-root, memory/pid caps).

## Reproducibility

* **Study root:** `E:\CSC2108Local\fg-study` (never committed: it holds hidden tests and raw logs). Its bundles, judge
  data and plans were copied byte-identically from `final-study` (tree hash `5fcc214d…`), and the original-artifact
  hashes are in `ops-logs/integrity-before.sha256`.
* **Host:** RTX 4080 SUPER, Docker 29.4.1, project **Ollama 0.40.19** on 127.0.0.1:11435 (the official study used
  0.40.17; see amendment A1).
* **Determinism:** fresh-load replays are identical, and full multi-call C reruns are identical (20/20 responses),
  while trajectories differ from the official 0.40.17 runs. Every arm is therefore paired with live host C, and the
  pairing is checked per run.
* **API:** `E:\CSC2108Local\fg-study\api-ledger-fg.json` (a sanitized copy is in `results/fg-exploration/`).
* **Integrity manifest:** `ops-logs/integrity-before.sha256` holds sha256 lines for 12 named original files, plus one
  synthetic line, `final-main-runs-tree`. That line is reconstructed in Git Bash from
  `E:\CSC2108Local\final-study\runs\final-main` with
  `find . -name result.json -o -name submission.py | sort | xargs sha256sum | sha256sum`.

```powershell
# environment
Set-Location 'E:\VS Code Projects\CSC2108Project\ar-fg'; . .\local_baseline\env.ps1
$env:CSC2108_STUDY_ROOT = 'E:\CSC2108Local\fg-study'; $env:PYTHONUTF8 = '1'
$py = 'E:\CSC2108Local\.venv\Scripts\python.exe'
# tests
& $py -m unittest fg.test_g_and_ledger fg.test_f_verify fg.test_interface_lb
$env:FG_INTEGRATION = '1'; & $py -m unittest fg.test_integration_runner      # Docker + project Ollama, no GPU inference
# start the durable GPU queue (one process; it waits for queue\*.json files)
& E:\CSC2108Local\ops\detach.ps1 "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$PWD\fg\ops\queue_worker.ps1`""
# build and enqueue a batch
& $py -m fg.plan_runs NAME --states 'G:abc399_b@2108,...' --arms G-replan,G-sham --out E:\CSC2108Local\fg-study\queue\NNN-NAME.json
# analysis
& $py -m fg.host_states; & $py -m fg.analyze_fg BATCH...; & $py -m fg.report_fg OUT.md BATCH...; & $py -m fg.economics BATCH...
& $py -m fg ledger summary
```

## Restart checklist

1. **Services.** Start Docker Desktop, then the project Ollama (`detach.ps1` with `ollama serve`, using
   `local_baseline\env.ps1`). Check that `/api/version` returns 0.40.19 and that the `qwen3.5:9b` digest is `56671c2a…`.
2. **Re-check determinism.** If the Ollama version differs, rerun `det2` (two C states) and compare full response
   lists. Never reuse live-C outcomes across Ollama builds.
3. **Queue.** Delete `ops-logs\STOP_QUEUE` and any stale `ops-logs\GPU_BATCH_ACTIVE` (only after confirming no
   `fg batch` process exists), then start `queue_worker.ps1`. Finished runs are skipped on resume when their spec is
   identical.
4. **Ledger.** `python -m fg ledger summary`. The hard caps are 40 requests and $10. Cached artifacts (`artifacts\g\`)
   are replayed only for identical evidence and cost nothing.
