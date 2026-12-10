# FG4 results and benchmark recommendation

## Development results

| Arm | Public-pass / hidden-fail (21) | Never public-pass (12) | C-pass (12) | Hidden passes (45) | Rescue / regression / net vs C | Win / loss / net vs F3-A4 | Net vs stress |
|---|---:|---:|---:|---:|---:|---:|---:|
| C | 0 | 0 | 12 | 12 | 0 / 0 / 0 | 0 / 17 / −17 | −1 |
| F3-A4 | 17 | 0 | 12 | 29 | 17 / 0 / +17 | 0 / 0 / 0 | +16 |
| F4-stress | 1 | 0 | 12 | 13 | 1 / 0 / +1 | 0 / 16 / −16 | 0 |
| F4-tdd | 2 | 2 | 12 | 16 | 4 / 0 / +4 | 3 / 16 / −13 | +3 |
| F4-tdd-esc | 10 | 2 | 12 | 24 | 12 / 0 / +12 | 3 / 8 / −5 | +11 |

| Arm | Local reports (runs) | Review messages | Picks changed vs public-only | Action/repair-limit exits | Final infra errors |
|---|---:|---:|---:|---:|---:|
| C | 0 | 0 | — | 11 | 0 |
| F3-A4 | — | 19 | — | 14 | 0 |
| F4-stress | 9 (5) | 0 | 0 | 13 | 1 |
| F4-tdd | 65 (31) | 0 | 0 | 15 | 1 |
| F4-tdd-esc | 66 (31) | 12 | 0 | 15 | 1 |

Counts use all assigned states (ITT), with the recorded dev rerun outcomes. The cohort was hash-selected from consumed tasks and paired to archived live C by state. F3-A4 uses `f3dv` where available (no stress labels, so A4 equals recorded), `f3ds` for the four pilot stress states, and C for never-public-pass states where F3 cannot trigger. All 12 C-pass submissions were byte-identical under F3 (`f3dv` and `pilot-fv`, six each). Dev had zero zero-action or missing-submission runs. [Dev cohort](<E:/CSC2108Local/fg3-study/plans/f4-dev-states.json>) · [F4 dev](<E:/CSC2108Local/fg3-study/reports/ana-f4dev-final.json>) · [F3 dev](<E:/CSC2108Local/fg3-study/reports/ana-f3-dev-all.json>) · [Pilot F](<E:/CSC2108Local/fg3-study/reports/ana-pilot-f.md>)

F4-tdd delivered 59 semantic reports and six stress reports. All 21 public-pass/hidden-fail states received feedback, including 16 that received feedback after a public pass. Two converted. `abc372_f@2109` converted under stress-only too, and `abc397_b@2109` converted after a semantic witness. Eight of the 12 never-public-pass states received a witness, and two converted (`abc379_c@2109`, `abc380_g@2120`). Median net local time was 58.3 s for C, 61.1 s for stress, 81.4 s for TDD and 80.9 s for TDD with escalation. [Dev analyzer](<E:/CSC2108Local/fg3-study/reports/ana-f4dev-final.json>) · [Dev run records](<E:/CSC2108Local/fg3-study/runs/f4tdd>)

F4-tdd-esc substitutes 12 completed forks and carries F4-tdd outcomes for the other 33 states. All 12 forks matched the escalation point and delivered one REPAIR. Ten passed, including two that already passed under TDD, for eight additional passes on four tasks. Final TDD telemetry shows 13 escalation points. `abc372_f@2110` was excluded when the fork list was built because the source run had an infra error. Its rerun reached the point and failed hidden tests, and the fork list was already fixed. Even one more rescue would leave escalation below F3-A4. [Dev analyzer](<E:/CSC2108Local/fg3-study/reports/ana-f4dev-final.md>) · [Fork manifest](<E:/CSC2108Local/fg3-study/plans/f4esc.specs.json>) · [Ops timeline](<E:/CSC2108Local/fg3-study/ops-logs/chains.log>)

## Sealed validation results

| Arm | Hidden passes (27) | Rescue / regression / net vs C | Net vs F3-A4 | Local reports (runs) | Limit exits | Infra errors |
|---|---:|---:|---:|---:|---:|---:|
| C | 10 | 0 / 0 / 0 | −1 | 0 | 8 | 2 |
| F3-A4 | 11 | 1 / 0 / +1 | 0 | — | 8 | 1 |
| F4-stress | 10 | 0 / 0 / 0 | −1 | 0 | 7 | 2 |
| F4-tdd and F4-tdd-esc | 12 each | 2 / 0 / +2 | +1 | 25 (11) | 5 | 2 |

| State with a different hidden score | C | F3-A4 | F4-stress | F4-tdd and F4-tdd-esc |
|---|---:|---:|---:|---:|
| `abc358_e@2108` | 1/19 | **19/19** | 1/19 | **19/19** |
| `abc361_f@2108` | 3/28 | 3/28 | 3/28 | **28/28** |
| `abc361_f@2110` | 3/28 | 3/28 | 3/28 | 1/28 |

F3-A4 delivered one review, on `abc358_e@2108`. TDD's 25 reports were all semantic and followed public failures. No validation run reached escalation, and spec-aware acceptance never changed the public-only pick. All arms had the same six zero-action, missing-submission cells. Validation used nine outcome-blind, unreserved and previously unconsumed hard test3/test4 tasks at seeds 2108–2110. [Validation cohort](<E:/CSC2108Local/fg3-study/plans/f4-validation-cohort.json>) · [Validation analyzer](<E:/CSC2108Local/fg3-study/reports/ana-f4val.json>) · [Validation run records](<E:/CSC2108Local/fg3-study/runs/f4v-tdd>)

## Question, controls and preregistered screens

Could admitted statement-only tests improve local synthesis or reduce the need for frontier review? C used the frozen local agent and `plan-v1`. All F4 arms shared C's 20 actions, three public repair groups and 600 s local budget. TDD exposed compact semantic and stress witnesses during public checks, capped at three reports. Stress received only large-input timeout/crash feedback after a public pass. Escalation added one review after a further failed gate on a public-passing candidate. F3-A4 gates at the first authoritative public pass, permits one frontier review and uses public-only rollback. The validation cohort was committed at 20:42:41 UTC (`6ce775f`), the design pre-registration at 20:49:34 UTC (`283cc17`) and the dev cohort at 20:51:13 UTC (`975bb01`); validation C had started at 20:47:06 UTC (two runs finished before the design commit, hidden scores sealed), and the first F4 run started at 21:39:26 UTC. Validation was unsealed Dec 9 at 23:13:07 EST (Dec 10 04:13:07 UTC), after all live validation arms finished. The reserved benchmark holdout stayed outside FG4. [Scope](00_FREEZE_AND_SCOPE.md) · [Preregistration](01_DESIGN_PREREG.md) · [Implementation](02_F4_IMPLEMENTATION.md) · [Ops timeline](<E:/CSC2108Local/fg3-study/ops-logs/chains.log>)

| Screen (§4) | F4-tdd | F4-tdd-esc |
|---|---|---|
| Dev 1. Zero C-pass regressions | **Pass**, 0/12 | **Pass**, 0/12 |
| Dev 2. ≥+4 vs C across ≥2 tasks | **Pass**, +4 on four | **Pass**, +12 on seven |
| Dev 3. ≥+2 vs F3-A4 or tie at ≥25% lower cold cost | **Fail**, −13 | **Fail**, −5 |
| Dev 4. ≥+3 vs stress across ≥2 tasks | **Pass**, +3 on three | **Pass**, +11 on six, including review |
| Dev 5. ≤C+4 limit exits and ≤1 extra zero-action/missing run | **Pass**, 15 vs 11, zero extra | **Pass**, 15 vs 11, zero extra |
| Validation safety. ≤1 regression vs C | **Pass**, 0 | **Pass**, 0 |
| Validation gain. ≥C+3 | **Fail**, +2 | **Fail**, +2 |
| Validation comparator. ≥F3-A4+2 or ≥F3-A4 at ≥25% lower cold cost | **Fail**, +1 and 1.5% lower on analyzer accounting | **Fail**, same |

Dev criteria 1, 2 and 5 governed advancement. Validation stress contributed zero passes over C, and TDD added two over stress. The dev escalation contrast includes frontier review, and the TDD contrast also includes changes to feedback timing and exposure. [Preregistration §4](01_DESIGN_PREREG.md#4-pre-stated-screens-adoption-thresholds-small-samples-single-draws)

## Economics

| Ledger kind and purpose after Dec 9 20:45 UTC | Paid calls | Standard USD |
|---|---:|---:|
| `plan`, validation | 5 | $0.042300 |
| `f3-spec`, dev lazy authoring | 3 | $0.048064 |
| `f3-spec`, shared validation authoring | 8 | $0.099512 |
| `F3-review-v1`, dev escalation | 12 | $0.161978 |
| `F3-review-v1`, validation F3-A4 | 1 | $0.010840 |
| `f4-joint`, offline economy check | 12 | $0.219748 |
| **Total** | **41** | **$0.582442** |

| Cold standard USD per assigned attempt | Dev | Validation |
|---|---:|---:|
| F3-A4, analyzer convention | $0.0379 | $0.0266 |
| F3-A4, charging specs only when reached | $0.0338 | $0.0203 |
| F4-tdd | $0.0319 | $0.0262 |
| F4-tdd-esc | $0.0355 | $0.0262 |

Cold accounting charges a full plan and historical spec authoring per attempt, plus observed review cost. The lazy F3 row excludes the spec charge on never-public-pass cells. Four validation plans precede the ledger cutoff. Joint authoring cost 40.0% less than separate successful calls (42.8% including the separate retry), matched 17/23 offline detections and 0/46 false alarms, and produced two failing hard-task plans plus one heavier alternative. Effort and plan-length limits differed. Live savings at preserved synthesis quality were **not demonstrated**. [Ledger](<E:/CSC2108Local/fg3-study/api-ledger-fg3.json>) · [Joint assessment](04_JOINT_ECONOMY.md)

## Infrastructure and sensitivity

Matching run `started_utc`/`finished_utc` windows to server logs identified 17 resets including dev retries. Chat HTTP 500s clustered at 18.94–19.01 s and the server logs show `llama-server` reloads. `arc194_c@2108` repeated across dev arms at the same six-action point, including the TDD run from 22:41:38 to 22:46:21 UTC on Dec 9. Its preceding slot finished at 15,796 tokens, untruncated in a 16,384-token context. `abc391_d@2109` reset on all three TDD attempts. Validation `abc367_g@2109` reset in all four live arms at different action counts. `abc371_f` reset at seed 2109 in C and seed 2108 in both live F4 arms. The pattern suggests state-sensitive runner failure or timeout, with intermittent recovery. A hard context cutoff, an exact crash cause and purely environmental randomness are unproven. [Ops timeline](<E:/CSC2108Local/fg3-study/ops-logs/chains.log>) · [Ollama stderr](<E:/CSC2108Local/fg3-study/ops-logs/ollama-serve.stderr.log>) · [Ollama HTTP log](<E:/CSC2108Local/fg3-study/ops-logs/ollama-serve.stdout.log>)

Dropping any matched state with a final infra error gives dev C/F3-A4/stress/TDD/escalation **12/28/13/15/23 of 43** and validation **10/11/10/12/12 of 24**. Under that dev sensitivity, TDD is +3 over C and +2 over stress, below both thresholds. Use the 60-task launcher's two outcome-blind infra reruns with identical specs and seeds. Preserve the failed attempts, flag residual infra as incomplete, and report assigned-cell and paired excluding-infra results. Keep agent and candidate failures outside the infra retry rule. [Bench launcher](../../ops/run_bench.ps1) · [Retry implementation](../../bench.py)

## Recommendation

**Enter frozen `F3-verify` with A4 (`stress_policy='trigger'`) as benchmark F.** It led dev by five passes over escalation and 13 over local TDD. Validation favored TDD by one cell over F3-A4, below the replacement rule. Offline headroom found the same 20/23 hidden-failing public-pass states at F3's first pass as with repeated checks. Live F4 shows that compact semantic witnesses can sometimes help before a public pass, and escalation recovered eight additional dev cells. A reliable local substitute for immediate review and an advantage for delayed review on fresh tasks were **not demonstrated**. For future H, test frozen G3 on qualifying public failure and F3-A4 at the first public pass, including after G. Test bounded local witnesses for persistent public failures as a separate ablation. [Freeze](00_FREEZE_AND_SCOPE.md) · [Headroom](03_HEADROOM.md) · [Independent design review](agent_reports/2026-12-09_codex_astra_challenge.md)

These are single draws on small, task-clustered cohorts. Dev used consumed, failure-enriched tasks. Validation was hard-only with one C public-pass/hidden-fail cell. A4 followed inspection of the FG3 pilot's stress outcomes. The screens support a benchmark choice, with general safety, effect size and transfer still uncertain. [Preregistration](01_DESIGN_PREREG.md) · [Ops timeline](<E:/CSC2108Local/fg3-study/ops-logs/chains.log>)

Ledger reconciliation (orchestrator, 2026-12-10): the `fg3` ledger went from 376 requests at the FG3 close to 421 after FG4 (+45 requests, +$0.68 standard; totals $4.17 standard / $25.03 conservative of the approved 550 / $45; 0 failed). The economics section above counts 41 FG4 calls from its own time window; the difference is ledger rows written before that window (validation plan-v1 authoring).
