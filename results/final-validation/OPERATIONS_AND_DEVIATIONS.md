# Campaign operations, incidents and operator resolutions

This file records how the final independent validation (`monday-validation-240`) actually ran, every incident,
and every operator decision. All times are UTC on 2026-12-15 (local evening of 2026-12-14). The campaign
identifier stays `monday` although it ran on Monday night.

## Launch state

| Item | Value |
| --- | --- |
| Execution commit | `01d8e583cf846c24c62b37e7c381b1b96477f59a` (`feat/csc2108-h`, clean worktree, equal to `origin`) |
| Selected manifest | `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249` (20 tasks, 4E/8M/8H) |
| Protected reservation | `8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd` (103 IDs; the other 83 were not opened) |
| Signed ticket | HMAC-SHA256 `MondayAuthorizationTicket`; ticket file digest `59433e06c6d63196dbcb0ac87214dea048ab46dc3ceb97df979ce24dc92cbbef` |
| Cohort binding | `f39925e23b38e1ea36a262ffae6316c3436f1a3262040be07ec4d2d0fc931de4` |
| Shared plans | 20 `plan-v1` artifacts, bindings `188135cd738ddfcbeaf692bf67b25876ef09e4e71ef3dac372bae0e088591d98` (120 C+/G cell bindings) |
| Freeze manifest | campaign `5009db3869754e2b9f17dbb7394a00f7acdcd714f68e13538eb89987a14826f9`, schedule `9364e9914e96c9d288f86c6a6b87ad5f9f5dfdcbe4ea8bd41c406c2c5c37be84` |
| H policy | `H-P-Stress-EA`, `896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d` |
| Budget authority | joint 750 requests / $45 conservative; FG 450 / $27; H 300 / $18 |
| Preflight | `preflight_monday` PASS (240 cells, 60 API + 180 GPU, 20 plans, 120 plan bindings) |

Preflight before any paid call: final H2 audit PASS; 52/52 Monday runner, live-support and analyzer tests PASS;
both Docker image IDs present (`csc2108-judge:0.2.1` `sha256:c8e6c9b6…`, `python:3.11-slim-bookworm`
`sha256:a83ba18a…`); vendored Ollama 0.40.19 serving `127.0.0.1:11435` from the hashed vendored binary with the
pinned `qwen3.5:9b` digest; RTX 4080 SUPER idle; `CSC2108_STUDY_ROOT` unset; provider model resolves to
`gpt-6.2-sol`; no prior Monday root. Two idle, mount-less judge containers left from the H2 closure were stopped
(not removed).

## Discretionary operational steps (none change an arm's behavior)

1. **Operator signing key.** No operator key existed on the host. With the operator's explicit approval, a
   32-byte random HMAC key was generated locally outside the repository, with a user-only ACL. It was never
   printed, committed or transmitted. Ticket verification was not bypassed.
2. **Prepared source root.** No prepared bundles existed for the 20 never-opened tasks. They were built with the
   project's existing `enhanced_de.tasks_v2.prepare_tasks_v2` from the pinned LiveCodeBench shards. The judge
   `task.json` was normalized to `{task_id, time_limit_s: 6.0}`, the same normalization as
   `h.firewall._copy_public`. Bundle, public-suite and hidden-suite hashes were verified against the raw build.
3. **Launcher.** `tools/mv240.py` is nonbehavioral glue that calls the frozen `h.monday` APIs. It ran from
   outside the repository so the frozen worktree stayed clean. The committed copy differs only in path constants.

## Timeline

| UTC | Event |
| --- | --- |
| 01:05:04 | Operator key and signed ticket; ticket verified (4E/8M/8H) |
| 01:05:24 | 20 tasks prepared (679 hidden cases) |
| 01:05:39 | Cohort staged; runtime contains 0 hidden directories and 0 difficulty labels |
| 01:05:50–01:09:11 | 20/20 shared `plan-v1` artifacts authored (20 requests, $1.017768 conservative) |
| 01:09:20–01:09:21 | Freeze manifest written; preflight PASS |
| 01:09:31 | Dispatcher started (dual lane) |
| 01:22:04 | API lane finished: official B 60/60, 0 retries |
| 02:04:47 | **Incident 1** (H, seed 2108): Stage-2 frontier coder turn 5 returned HTTP 400 → dispatcher halted fail-closed |
| 02:09:06–02:09:15 | Incident 1 resolved by operator inspection; continuation started |
| 02:34:59–02:36:19 | **Incident 2** (G, seed 2110): local request failure, registered infrastructure retry, then integrity halt on the already-paid replan slot |
| 02:41:06–02:41:18 | Incident 2 inspected; integrity halt archived and cleared; continuation #2 |
| 02:45:45–02:53:23 | **Incident 3** (C+, same task and seed): three attempts, each refused by Ollama as "prompt longer than the context length" → retry cap reached |
| 02:55:22–02:55:31 | Incidents 2–3 classified under the registered context-overflow rule; continuation #3 |
| 03:07:05 | All other cells complete: 237 dispatcher-completed + 3 operator-classified |
| 03:07 (after 03:07:05) | Outcome-blind judge screen of the 20 statements: 20/20 `exact`, 0 flagged |
| 03:07:26 | Seal v1 |
| 03:07:35–03:27:31 | Hidden scoring v1 and report v1 |
| 03:27:31–03:28:45 | Analyzer refused seal-v1 records (missing plan binding in two launcher-written records; see below) |
| 03:28:46 | Seal v1 artifacts archived **unread**; seal v2 `61888ce2142d257508f8eb74fc003583af1eeec7e24a276617853088059548dc` |
| 03:28:57–03:49:24 | Hidden scoring v2 and report v2; analyzer exit 0 |

## Incident classifications

All three affected cells share one property: none was retried outside the frozen policy, and nothing was
re-billed. Each keeps its full assigned denominator.

### Incident 1: H Stage-2 HTTP 400 → `unresolved_provider_failure`

* Ledger: H lane index 67, turn 5, `http_error` / HTTP 400 after 5.8 s. Four earlier turns completed. The failed
  request keeps its full $0.54825 conservative reservation.
* Inspection was automated and content-free. The request body was rebuilt byte-exactly (SHA-256 match) from the
  first 10 frontier trajectory messages: alternating system/user/assistant roles, pure ASCII, no control
  characters, 4,983 characters, 8,000-token cap. The frozen ledger does not keep provider error bodies, so the
  cause cannot be attributed to the system under test.
* Frozen policy: billed provider failures are never retried, and the failed slot would collide anyway.
* Classification: **unresolved** (assigned and attempted, no outcome). It is reported with pass bounds, not as a
  failure or an exclusion.

### Incidents 2–3: local context overflow → `terminal_failure_context_overflow`

* The same task and seed failed for G and C+. Every attempt met the project's registered context-overflow
  criterion (`CONDITIONS.md` open decision 3, `MEASUREMENT_SCHEMA.md` "Context overflow",
  `guided_agent/measurement.py`). That criterion is a local Ollama `APIConnectionError` when the last prompt
  plus output is within 1,024 tokens of `num_ctx`.
  * G: 16,218/16,384 tokens in both attempts (connection closed by the server).
  * C+: 16,384/16,384 in all three attempts ("prompt longer than the context length").
* The registered rule makes this a deterministic **failed attempt, not an infrastructure failure**.
  `h.monday.live_runners._adapt_native_record` maps the native `infra_error` to a retryable infrastructure error
  without that carve-out. The registered retries therefore just reproduced the identical overflow.
* G additionally hit a coordinator integrity halt on retry. Its re-run local stage produced a different
  evidence packet, and the slot binding correctly refused to rebind the already-paid replan; $0 new spend. The
  halt file was archived, not deleted unseen.
* G was first recorded as `unresolved_infrastructure_failure`. It was reclassified once the C+ evidence showed
  the shared deterministic cause; both classifications are in the history.
* Outcome: first attempt is terminal; no submission; frozen scoring counts it as a hidden failure. Both cells'
  paid replans are retained in the accounts.

### Seal v1 → v2 (record correction before any outcome was read)

The fail-closed analyzer requires every C+/G run record to bind the frozen plan. The two launcher-written
context-overflow records omitted `plan_artifact_sha256`, which the frozen adapter copies from the native
`plan_provenance`.

Seal v1, its scores and its report were archived **without being read**, and the records were regenerated with
that field and a per-call ledger view. Seal v2 was written before rescoring. No submission, decision, schedule
entry or outcome classification changed. The verdict-level comparison of scoring v1 and v2 (a judge-determinism
check) is in `provenance/judge_determinism_v1_v2.json`: 0 differences across 240 cells and 60 shadow cells.

## Limits of the operator path

The frozen dispatcher writes `decisions_sealed.json` only when all 240 cells are `completed`, so it cannot
represent an unresolved or operator-classified terminal state. The launcher therefore wrote the seal with the
frozen schema. It validates every dispatcher-completed cell with the frozen `_validate_completed_cell` and
records `dispatcher_completed_cells = 237`, `operator_classified_cells` (3) and `unresolved_cells` (1). It never
claims 240/240 dispatcher completion.

All decisions were sealed before any hidden verdict was computed. The frozen scorer, report builder and analyzer
already handle sealed unresolved cells: `hidden_pass = None` and assigned-denominator bounds.

## Halted time and budget

Execution was halted for operator inspection three times, about 11.6 minutes in total: 02:04:48–02:09:15,
02:36:19–02:41:18 and 02:53:13–02:55:31. GPU-lane wall time was 117.5 min including those halts; the registered
forecast was 103.5 min active.

No ceiling was approached: 334/750 requests and $8.849442/$45 conservative. The FG lane used 219/450 requests
($5.518440/$27); the H lane used 115/300 ($3.331002/$18). No amendment, top-up or reallocation occurred.
