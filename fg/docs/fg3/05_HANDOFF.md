# FG3 handoff — final F/G configurations and the 60-problem benchmark (2026-12-09)

Branch `feat/csc2108-fg3-final` (from FG2 head `81599a9`; earlier branches untouched). Read with
[`03_RESULTS_FG3.md`](03_RESULTS_FG3.md) (evidence), [`00_PLAN.md`](00_PLAN.md) (pre-stated screens, amendments
A1–A3), [`04_BENCHMARK_PROTOCOL.md`](04_BENCHMARK_PROTOCOL.md) (launch), [`README.md`](README.md) (code map, restart).

## 1. Executive summary

**Bottom line.** Both conditions have frozen, tested, end-to-end implementations and are **ready for measurement** in
tomorrow's benchmark; neither is shown better than B, and the evidence is small-sample screening, not inference.

* **G = `G3-replan` (strict).** Dev (13 C-fail + 13 C-pass consumed states): 10/13 rescues, 0/13 regressions, equal to
  FG2's v1. Fresh pilot (13 tasks × 3 seeds): G fired on 11 states, all C failures, and rescued 9 (0 regressions),
  35/39 vs C 26/39 and B 39/39, at ≈ $0.0067/attempt amortized ($0.0130 cold) vs B $0.0093. Matched controls: the
  same review **without** execution evidence (`G3-codeonly`) did as well (10/13 dev, 10/11 pilot), and a
  statement+plan refresh with a KEEP exit abstained almost always (0 rescues). G's effect is a failure-triggered
  frontier code review; the v2 rules and the failure report are not shown to add to it. Deferral saves only 5.6 % of
  calls (exact offline simulation) and was not adopted.
* **F = `F3-verify`.** New statement-only specs (property + brute-force reference, cross-validated locally) compiled on
  36/36 tasks (37 calls, one AST rejection retried) and raised 0 false alarms in 123 checks of hidden-passing candidates (FG2: 5/24 false alarms). Dev:
  the gate fired on 15/17 public-pass/hidden-fail states and the single review repaired 13 (new seeds on consumed tasks:
  7/9), 0 regressions on 15 safety states, with one public-only rollback working as designed. A same-trigger
  blind review repaired 14/15: F's value is the executable gate's *selection*, not its counterexample. Fresh pilot:
  all 4 PPHF states were large-input timeouts that the gate labelled `STRESS_FAILURE` but, by the pre-registered
  policy, did not act on (F = C = 26/39); a labelled, outcome-informed screen with the stress label as a trigger
  repaired 4/4. **Recommendation (A4): benchmark F with the stress trigger**, reporting the pre-registered `record` policy as a
  matched-C counterfactual secondary arm (valid under the determinism and stable-gate assumptions; it cannot recover
  that policy's own latency or verifier behaviour, so run `record` live if an exact comparison is required). The blind review at every public pass with a KEEP exit (`F3-audit-pass`) kept
  26/26 passing pilot states and repaired 4/4 PPHF — a strong deployable control.
* **Benchmark readiness.** Vendored Ollama 0.40.19 with byte-identical determinism re-checks (det4/5/6), A/B/C/F/G in
  one runner, strict freeze manifest and preflight, fail-closed ledgers and exit codes (Codex audit fixes), resumable
  queue, task-clustered analysis with Holm and explicit carry-forward rules, sanitized exporter; 245 offline tests.
  The holdout (103 tasks) was reserved before the pilot draw; **the user must pick the 60-task manifest and approve the
  benchmark budget** (§3–4). Paid FG3 spend: 373 requests, $3.49 standard / $20.94 conservative of the approved
  550 / $45 (0 failed calls). The exact launch path was smoke-tested live at `cd7a441` and at the final commit `4cc7956` (strict preflight incl. live judge-suite hashing; A/B/C/F/G all 40/40 on `abc387_a@2108`). Final `fg3` ledger: 376 requests, $3.49 standard / $20.97 conservative, 0 failed.
* **Incidents.** Windows Update rebooted the host at 03:32 (chain resumed after determinism re-check); the orchestrator
  hit a usage limit overnight; the user paused GPU work 09:47–10:38. No run was lost or double-billed.

**What changed and why.**
* **F (specification-driven) — `F3-verify`.** FG2's lean specs failed on reliability (2/21 compile errors, 5 false
  alarms on two tasks from hand-computed literals) and had no way to say "the spec is wrong". F3 requires a literal
  brute-force reference beside relational properties, forbids hand-computed answers inside properties, admits a
  property only if it accepts every public example and every (generated tiny input, reference output) pair, and
  fires only on a verified property violation or a bounded-oracle mismatch on a validated tiny input (stress
  failures and verifier errors are recorded, never triggers). The single review may answer KEEP/SPEC_BUG (nothing
  delivered); after a delivered repair the next public pass is re-gated locally once and a final candidate that
  fails the public tests is rolled back to the preserved pre-intervention bytes.
* **G (diagnosis-driven) — `G3-replan`, strict trigger.** FG2's `G2-replan-v1` core is kept (line-numbered
  candidate, structured public-failure evidence, concrete net-effect recipe, one call). v2 adds anti-anchoring and
  exact-operator rules, a first-class KEEP/NO_DEFECT exit that delivers nothing, and budget guards that skip the call
  when no repair is possible. Deferral was rejected on exact offline evidence (5.6 % calls saved).
* **Infrastructure.** Vendored Ollama 0.40.19 (the shared install auto-updated to 0.40.21); A and B arms in the fg
  runner; one benchmark launcher with strict freeze manifest, preflight, resume/quarantine and fail-closed exits;
  task-clustered analysis tooling; holdout reservation before any pilot draw; sanitized exporter.

## 2. Recommended final definitions (pilot frozen at `36f1a69`, manifest `freeze/pilot-freeze.json`; benchmark launch path smoke-tested at `cd7a441` and again at the final commit `4cc7956`, both lanes, strict preflight)

| Label | Arm | Prompt / artifact SHA-256 |
|---|---|---|
| F | `F3-verify`, `stress_policy=trigger` (A4) | spec `F3-spec-v1` `3652fe19…7f92` (effort low); review `F3-review-v1` `b8786749…6ecc`; secondary: pre-registered `record` policy as a matched-C counterfactual (= C on stress-only cells, under the determinism assumption) |
| G | `G3-replan` (strict) | `G3-replan-v1` `d518ca92…d300`; delivery `DELIVERY_G3_MATCHED` `c17e0e87…6689` |
| C | `C` | plan-v1 prompt `f4f830d2…6da6` (identical to official and FG2) |
| A, B | `A`, `B` | official definitions through `fg/ab_arms.py` (B: `gpt-6.2-sol`, effort medium, ≤ 28 turns, ledgered) |
| controls | `G3-codeonly` `93a98dd7…25cd`; `F3-audit-pass` / `F3-blind-gate` `F3-review-blind-v1` `6dd51de6…8937`; `F3-example` `a449428a…43e8`; `G3-refresh` `3be8d408…4e5f` | |

Shared: frozen-v6 agent, `qwen3.5:9b` digest `56671c2a…3c90` on vendored Ollama 0.40.19 at 127.0.0.1:11435, 20 actions /
3 repair groups / 600 s local / 180 s per request; frontier `gpt-6.2-sol`; at most one frontier augmentation call per
attempt (F additionally authors one spec per task, ≤ 2 calls, reused across seeds).

## 3. What tomorrow needs from the user (blocking decisions)

1. **Choose the 60-task manifest** (`02_TASK_POOL.md` §3): H-fresh 21/6/33 (test5/test6 only), H-balanced
   20/20/20 (14 mediums from older test3/test4 shards; medium difficulty confounded with shard age), H-recent
   20/14/26, H-hard-heavy 10/20/30. Recommendation: **H-balanced** (closest to the official 20/20/20 design) with the pre-registered sensitivity analysis dropping its 6 test3 mediums; choose **H-recent** if freshness matters more than balance.
2. **Approve the benchmark API budget** (`fg3-bench` ledger; §4). The ledger must not be created before approval.
3. **Choose optional controls** (recommended: `G3-codeonly` and `F3-audit-pass`; post-hoc `F3-blind-gate` on
   F-fired states only).
4. **Pause Windows Update for the run window** (a planned OS upgrade rebooted the host at 03:32 during FG3).

## 4. Benchmark plan (60 problems × 3 seeds; protocol `04_BENCHMARK_PROTOCOL.md`)

**Arms.** Primary (live, every cell, no imputation): A, B, C, F, G — 900 attempts. Recommended controls (separate
config `benchctl`, queued after all primary batches): `G3-codeonly` (does G need execution evidence?) and
`F3-audit-pass` (deployable no-gate review), 360 attempts; post-hoc on F-fired states only: `F3-blind-gate`
(trigger vs evidence). Optional, low value: `G3-refresh` (abstains), `G2-sham` (FG2: harmful).

**Seeds** 2108–2110. **Statistics:** unit = task; per-task mean of paired seed differences; stratified
task-cluster bootstrap CIs; exact/Monte-Carlo sign-flip tests; primary Holm family {F−C, G−C}; a primary claim needs
the Holm-adjusted sign-flip rejection (CI and test must agree); B contrasts, gap closed toward B, rescues/regressions,
reach/conversion/abstention, economics and latency are descriptive. Judge-validity sensitivity is arm-blind.
Power (final-main-like cohort): G−C ≈ 0.83–0.98 if G keeps a 50–80 % rescue rate; F−C is underpowered unless its
recall and conversion are both high (a null F−C is "not demonstrated", not "no effect").

**Resources (expected; reservation in brackets).** GPU (sequential, vendored Ollama): primary ≈ 12–13 h (A ≈ 3.6 h,
C ≈ 2.5 h, F ≈ 3.1 h, G ≈ 2.5 h + overhead; scale up for a hard-heavy manifest), recommended controls ≈ 6 h; B runs
in the API lane (≈ 1 h) concurrently. API (`gpt-6.2-sol`, token-derived standard USD, conservative = 6×):

| Item | Requests expected [reservation] | Std $ expected | Basis (measured in FG3 unless noted) |
|---|---:|---:|---|
| plan-v1 (60 tasks) | 60 [63] | 0.56 | $0.0094/plan |
| B (180 attempts) | 550 [810] | 1.67 | pilot 3.03 req/att, $0.0093/att (official 3.17) |
| G = G3-replan | 63 [90] | 0.96 | trigger 28 % pilot / 21.7 % final-main → assume 35 %; $0.0148/call |
| F = F3-verify | 85 [175] | 1.23 | specs ≈ 58 × $0.0145; reviews ≈ 15 % × $0.0144 |
| **Primary total** | **≈ 760 [≈ 1,140]** | **≈ 4.4** | conservative ≈ $27 expected, ≈ $80 reserved |
| + `G3-codeonly` | 63 [90] | 0.88 | as G |
| + `F3-audit-pass` | 135 [180] | 1.08 | review at ~75 % of attempts, $0.0080/call |
| **With recommended controls** | **≈ 960 [≈ 1,410]** | **≈ 6.4** | conservative ≈ $38 expected, ≈ $110 reserved |

**Proposed approval:** `fg3-bench` ledger caps **1,500 requests / $120 conservative** (≈ $20 standard) for primary +
recommended controls; primary-only alternative 1,150 / $85. The code currently carries a placeholder ceiling
(2,000 / $150) for the profile; set the approved values in `fg/ledger_fg.py` before `fg ledger init`.

**Launch** (details `04_BENCHMARK_PROTOCOL.md` §10): choose manifest → build the 60 tasks into
`E:\CSC2108Local\fg3-bench-study` → approve budget, set caps, `fg ledger init` → author 60 plan-v1 →
`fg.bench build` from `fg/docs/fg3/bench-config.template.json` (fill `task_manifest`) → `fg.freeze_fg3` from the
pinned runner → strict preflight (`"ready": true`) → `queue_bench.ps1` GPU and API lanes → hidden scoring per batch →
`fg.analyze_fg3` + `fg.bench_analysis`.


## 5. Independent audits and resolutions

Three independent Codex (`gpt-6.2-sol`) reviews: pre-results design review, code audit, final claims audit
(`agent_reports/`). The final audit reproduced every headline pass count (dev and pilot), confirmed the pilot was
sealed until all interventions finished, the A1–A3 ordering and the honest labelling of A4, and found no hidden data,
user paths or credentials in the export.

| Final-audit finding | Resolution |
|---|---|
| Launch commands incomplete (holdout staging, `fg3-bench` plan authoring, detach quoting); preflight compared recorded judge hashes; no schedule check | Fixed: `pool_fg3.py prepare-holdout <manifest>`; `author_plans` supports `fg3-bench`; protocol §10 rewritten step by step with explicit `-Repo`; preflight hashes live public/hidden suites against the task manifest and checks every (arm, seed) covers exactly the manifest's tasks (`9dd4c90`; 245 tests pass). |
| A4 "exact reconstruction" overstated | Reworded everywhere as a matched-C counterfactual with its assumptions; run `record` live if an exact comparison is needed (00_PLAN §10). |
| Amendment times approximate | UTC timeline added (03_RESULTS §11). |
| G dev latency medians; repeat draws unreported | Corrected to outer `wall_seconds` (49.5 / 53.0 / 121.2 s); repeat draws 6/10 (6/9 excl. the reboot-hit infra run) reported. |
| F "independent artifacts" language | Reworded: properties, validator and reference come from one response; agreement is a consistency check. |
| Disclosures (refresh infra run, post-unseal analyzer fix `40664b7`, sealed-snapshot report, B/C at earlier commits, carry-forward file not freeze-bound) | Added to 03_RESULTS §11. Bind the carry-forward list in any future pilot freeze. |
| Economics figures | Ledger counts by kind, F/F-audit cold costs and spec cost per task corrected (03_RESULTS §6, §8). |
| Claims | Results/handoff state descriptive screening only: G−C pilot +9/39, 5 discordant tasks, exact p = 0.0625, Holm 0.125 (not demonstrated); no superiority over B; the pilot analyzer's Pareto lines exclude carried cells and are not used. |
| Export `docs_path_mentions` listed absolute paths | Exporter now records placeholder classes only; export regenerated. |

Unresolved / by design: durable logical request IDs for crash-between-reservation-and-cache (documented limitation);
correlated spec errors (documented); exact `record`-policy comparison needs a live control; hidden-input validity of
the holdout is not screened (arm-blind sensitivity pre-registered); power for F−C depends on the fresh PPHF rate.

## 6. Machine state at handoff

GPU idle; no FG batch, chain or queue process; no `GPU_BATCH_ACTIVE`; the project Ollama (vendored 0.40.19, port
11435) is stopped — start it as in `README.md` §4. Docker Desktop is running (started for FG3). The user's desktop
Ollama (0.40.21, port 11434) was never touched. Runner worktree `ar-fg3-run` is clean at the final commit; agent
worktrees (`ar-fg3-f`, `-g`, `-pool`, `-bench`, `-ana`, `-api`) are kept with their pushed branches.


## 7. Addendum — FG4 bounded F investigation (2026-12-09/10, branch `feat/csc2108-fg4-f`)

* **User decisions:** G3 (`G3-replan`, strict) frozen after FG3 review; one final bounded F investigation of proactive
  uses of executable specifications (`fg/docs/fg4/` on `feat/csc2108-fg4-f`).
* **Outcome: retain `F3-verify` with A4 (stress trigger) as benchmark F.** Proactive spec feedback in the local check
  loop (`F4-tdd`) rescued 4 dev states (0 regressions) vs F3-A4's 17; with one escalation to the F3 review
  (`F4-tdd-esc`) 12; stress-only control 1. Validation (9 fresh hard tasks × 3 seeds, sealed): C 10, F3-A4 11,
  F4-tdd 12, F4-stress 10 of 27 — below the pre-registered replacement bar. Joint plan+spec authoring was 40 %
  cheaper with identical spec quality but broke 2/12 hard plans (not adopted). Audited by Codex Astra (counts
  reproduce; seal and holdout intact). Reports: `fg/docs/fg4/05_RESULTS_RECOMMENDATION.md`, `06_SPEC_REASONING_FOR_F_AND_H.md`.
* **Benchmark code:** launch from this branch (`feat/csc2108-fg3-final`, smoke-tested at `4cc7956`); FG4 adds only
  unused F4 arms behind a no-op hook and is not needed for the benchmark.
* **Infrastructure warning:** FG4 saw 17 Ollama connection resets (server-side `llama-server` reloads, clustered on
  particular states, affecting C too). Keep the launcher's two outcome-blind infra reruns, report residual infra
  cells as incomplete, and give both assigned-cell and excluding-infra results.
* FG4 paid usage: ledger `fg3` went from 376 to 421 of 550 requests (+45 incl. 9 validation plan-v1 authorings; +$0.68 standard; totals $4.17 standard / $25.03 conservative, 0 failed).
