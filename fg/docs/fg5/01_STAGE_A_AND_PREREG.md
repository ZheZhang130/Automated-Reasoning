# FG5 — Stage A findings, hypotheses and pre-registration

Written and committed before any FG5 review call or any FG5 intervention run. Validation C (`f5v-c`) is running
sealed (see `00_SCOPE_AND_FREEZE.md` §5). Inputs: Stage A audit (Codex `gpt-6.2-sol` ×2,
`E:\CSC2108Local\fg3-study\f5\stageA-{1,2}\`), the independent reassessment by Codex `gpt-6.2-astra` and the
literature review by Gemini 4 Neon (`agent_reports/`).

## 1. Stage A — how often is plan-v1 wrong, and would a spec have shown it?

Method: for each of 43 consumed tasks with plan-v1, hidden tests and vendored-build C runs (FG3 pilot 13, FG4
validation 9, final-main development tasks 21), a research agent wrote a **plan-faithful** Python model (implement the
plan literally, do not repair it), ran it on public and hidden tests, ran the task's F3 bank on it with the frozen
gate, and attributed every failing C run (plan defect inherited / implementation bug / performance / missing
submission / infra). Research labels only; hidden tests never enter a model packet.

| | A1 (pilot + FG4 val, 22 tasks) | A2 (final-main dev, 21 tasks) | Total |
|---|---:|---:|---:|
| plan-v1 algorithmically correct | 22 (3 slow in CPython) | 20 | **42 / 43** |
| plan-v1 defective | 0 | 1 (`abc383_d`: fourth root where a square root is needed) | 1 |
| C failures attributable to an inherited plan defect | 0 of 30 | 0 of 29 | **0 of 59** |
| F3 gate on the faithful plan model | 20 PASS, 2 no bank | 19 PASS, 1 `BOUNDED_ORACLE_MISMATCH` (= `abc383_d`, at `N=36`), 1 no admitted checks | detects 1/1 defect, 0/39 alarms on correct plans |

`abc383_d`'s defect was harmless: every archived C run used the correct bound and passed. C failures are
implementation failures of correct plans: index conventions (`abc363_d`), lost legal positions (`abc361_d`), lost
signed lifts (`arc182_d`), desynchronised lazy-tree invariants (`abc371_f`), 4,096-token reply caps on very heavy
plans (`abc367_g`, `abc370_g` missing submissions), slow local implementations (`abc372_f`, `arc182_e`).

**Consequence for FG5.** Specification-conditioned *correction* of plan-v1 has essentially no headroom on this task
distribution: the frontier plan at medium effort is almost always right, and the one wrong plan did not hurt. The
executable plan-model check itself works (it caught the only defect, with no false alarm on 39 correct plans using a
research-agent translator). The live question becomes whether a review — informal or specification-conditioned —
makes correct plans **easier for the 9B to implement**, and whether validated specification material (properties
and examples whose outputs come from the brute-force reference) does this better than informal review. Plan length
must stay controlled (C2's derivation overflows).

## 2. Hypotheses

* **H-R (informal review):** C-refined ≥ C. Literature (intrinsic self-correction) and G3-refresh's abstention rate
  predict mostly KEEP and little change.
* **H-T (specification text, primary):** F5-spec > C-refined on downstream hidden passes, via validated worked
  examples and property-derived obligations attached to error-prone steps.
* **H-X (machine-checked evidence):** F5-exec > F5-spec only where a reproduced discrepancy exists. Stage A predicts
  ~0 discrepancies on correct plans, so X ≈ T; X measures the operational reliability of a frontier translator
  (false discrepancies) and its cost.
* **Safety:** no arm regresses C-pass cells (stratum S, and C passes in stratum I).

## 3. Arms (one review draw per task, shared by its seeds; `gpt-6.2-sol`, effort medium, 6,000 completion tokens)

| Arm | Frontier sees (review call) | Local 9B sees |
|---|---|---|
| C | (plan-v1 authoring only) | statement + plan-v1 (frozen injection) |
| **C-refined** (R) | statement + plan-v1; review prompt F5-review base | plan-v1 on KEEP; else the revised plan, same injection |
| **F5-spec** (T) | R's packet + admitted F3 bank: properties, module code, and 6 validated examples (inputs from the admitted small set, outputs computed by `reference_small`) | as R |
| **F5-exec** (X, selective) | T's packet + one reproduced discrepancy from a naive literal plan model (translator `F5-model-v1`, effort low, sees statement + plan only; its code is never shown to anyone) — review call only when a discrepancy exists, otherwise X inherits T's decision and plan bytes | as R |
| F3-A4 | frozen | frozen (reference comparator) |

Matching: the three review prompts are byte-identical except for one evidence clause; the same decision options
(KEEP / REVISE; a revision keeps the algorithm unless wrong and may attach brief implementation obligations and at most
three worked examples); the same word cap (plan-v1 words + 120, at most 1,000, examples included); the same parsing and
validation (both plan headings, no code fences; an invalid or unparseable reply delivers plan-v1 and is counted). The
only allowed difference besides evidence: T and X must copy worked examples from the validated examples, R may give
examples it computes itself. When a task has no admitted bank, T and X inherit R (logged). All local conditions equal
C (frozen-v6, 20 actions / 3 repair groups / 600 s, same seeds). All planning-arm scores end at the ordinary C
submission: no downstream gate, so planning gains are not mixed with downstream repair.

Carry-forward: a KEEP (or inherited identical plan) has byte-identical local inputs to C; with determinism re-confirmed
after the reboot (`det8`), its outcome is the archived C outcome. Only changed plans run live. Equal plans across arms
share one run.

## 4. Cohorts

* **Development** (`f5-dev-cohort.json`, `mkf5dev.py`, consumed tasks): 11 tasks / 21 cells. Stratum I (correct plan,
  C fails on ≥ 1 of two seeds, admitted bank) 7 by hash of 27 eligible: `abc391_g`, `abc367_g`, `arc194_c`, `abc357_e`,
  `abc376_c`, `abc380_f`, `abc372_f`; stratum S (C passes both seeds, non-trivial plan) 3 of 3: `arc181_b`, `abc366_f`,
  `abc359_c`; stratum D 1 of 1: `abc383_d` (defective plan, C passes; instrumentation and safety). C passes 9/21 cells.
* **Validation** (`f5-validation-cohort.json`): 6 fresh hard tasks × seeds 2108–2110 = 18 cells, outcome-blind,
  sealed until all validation arms finish. Arms: C, F3-A4 (deterministic forks where the frozen gate fires at C's first
  authoritative public pass; carry-forward elsewhere), R, T, X. Validation runs only if a candidate advances.

## 5. Metrics

Primary: hidden pass per cell; paired rescues/regressions/net vs C, vs R, vs T (task-clustered; sign-flip permutation
and bootstrap reported descriptively only). Plan level: verdict rates, revised-plan word delta, findings that cite
spec material, discrepancies found/reproduced, false discrepancies (translator errors), and a blinded research-agent
audit of every revised plan (still correct? defect introduced? obligations/examples correct?). Local: first public pass,
public-pass/hidden-fail, zero-action/missing submissions, 4,096-token truncations, limit exits, local time. Cost:
every paid call (including failed, inherited-path translator and unused artifacts), cold per-attempt and per-pass USD,
amortised three-seed scenario, GPU minutes.

## 6. Pre-stated screens

**Development advancement** (Y ∈ {T, X}; at most one advances):
1. Net vs C ≥ +2 cells on ≥ 2 distinct tasks.
2. Net vs R ≥ +1 cell, with Y better than R on ≥ 1 task.
3. No regression on stratum S/D cells, and ≤ 1 regression overall vs C.
4. Zero-action/missing submissions ≤ C's + 1.
5. At least one revision whose decisive change is traceable (blinded audit) to spec material that R's revision lacked.
X is preferred over T only with reproduced, genuine discrepancies on ≥ 2 tasks and ≥ +1 cell over T with no extra
regression; otherwise T if it qualifies. If neither qualifies, no further review spending: validation stays sealed
(only C exists there), F3-A4 is retained, and R's result is reported as the informal-review finding. If R alone clears
1, 3 and 4 against C, that is reported as a non-specification planning effect and is not adopted into F.

**Validation adoption** (finalist named before unsealing; 18 cells, 6 task clusters):
* V1 net vs C ≥ +2 cells on ≥ 2 tasks; V2 net vs R ≥ +1 and the per-task difference favours Y on ≥ 2 tasks;
  V3 ≤ 1 regression vs C.
* **Replace F3-A4** only if additionally Y's net ≥ F3-A4 + 2 cells with cold USD per hidden pass ≤ 1.25 × F3-A4's, or
  Y's net ≥ F3-A4 at ≥ 20 % lower cold USD per attempt. F3 is charged a spec only where its first public pass makes it
  payable; Y is charged plan + spec + every review/translator call.
* If Y clears V1–V3 but not the replacement rule, F3-A4 stays the benchmark F and Y is recorded as a validated
  complementary mechanism for H (an integrated Y + F3-A4 policy is not adopted untested).

## 7. Budget and stopping

Paid requests (ledger 427/550 at registration, cap unchanged): dev ≤ 50 (R, T, X-translator 11 each, X reviews only
on discrepancies, missing banks ≤ 2 each); validation ≤ 45 (specs ≤ 12, R/T/translator 18, X reviews ≤ 6, F3-A4
reviews ≤ 6); offline matched-effort joint plan+spec economy check (3 tasks, ≤ 9) only if ≥ 15 requests remain after
validation authoring. No retries beyond one manual retry of a failed call; a failed call stays counted. GPU: dev ≤ 3 h
(if exceeded, drop seed two of stratum S first); infra errors get the launcher's two outcome-blind reruns; residual
infra is reported, not imputed. Stop and document if the server or Docker cannot be kept healthy.
