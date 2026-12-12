# FG3 — Final F/G development cycle: results and readiness (2026-12-08/09)

**Status:** development screens on consumed tasks plus a fresh 13-task × 3-seed pilot, all on the vendored Ollama
0.40.19 build (`qwen3.5:9b` digest `56671c2a…3c90`, frozen-v6, 20 actions / 3 repair groups / 600 s / 180 s), frontier
`gpt-6.2-sol` through the fail-closed `fg3` ledger (user-approved 550 requests / $45 conservative). Counts are small;
no statistical significance or population pass@1 is claimed. Plan, pre-stated screens and amendments:
[`00_PLAN.md`](00_PLAN.md) (A1 before any intervention outcome, A2 before any F3 live or pilot intervention outcome).

<!-- SECTIONS FILLED IN ORDER OF EVIDENCE; see the end of the file for what is still pending. -->

## 1. Environment and integrity

* The desktop Ollama app had auto-updated the shared install to 0.40.21. FG3 vendors the official `v0.40.19`
  Windows release (asset sha256 `0114b9f1…a308`) under `E:\CSC2108Local\vendor\ollama-0.40.19` and serves it on
  `127.0.0.1:11435`; the user's app (0.40.21, port 11434) was not touched.
* `det4` reproduced four FG1/FG2 C states byte-for-byte (55 replies + submissions); after the 03:32 Windows Update
  reboot `det5` reproduced two of them again. Earlier C states are therefore valid matched baselines on this build,
  and FG2's v1 results on the same states serve as a (one-draw) v1 reference.
* Incident (A2): Windows Update rebooted the host at 03:32:16 EST; the chain died inside `g3d1x`, the orchestration
  session stopped until 09:05 (it had also hit the Claude usage limit). The resumable runner renamed the partial run
  aside and reran it; its review was served from the bound cache.
* The G3 dev screen passed the analyzer's integrity checks on 67/68 runs (byte-identical local prefix to the paired
  C run up to the trigger, judged-candidate binding); the 68th, a KEEP run, differs from its FG1 C run only in the
  `ls -la` dates printed after the trigger (workspace re-created on a different day), with identical submission,
  exit and hidden verdict. Replayed states are byte-identical only until a timestamp is printed.

## 2. Task pool and holdout (`02_TASK_POOL.md`)

No LiveCodeBench release is newer than the pinned revision. test6 is exhausted by the official study; test5 has
21 easy / 7 medium / 34 hard unconsumed eligible tasks (6 mediums after the 512 KiB output screen). The holdout
reservation (103 tasks: all 65 test5/test6 remainders + test4/test3 supplements) was committed (`6a987b4`,
04:10:47Z) before the pilot draw. Candidate 60-task manifests: **H-fresh** 21/6/33 (test5/test6 only),
**H-balanced** 20/20/20 (14 mediums from test3/test4: medium difficulty confounded with shard age),
**H-recent** 20/14/26, **H-hard-heavy** 10/20/30. The user chooses one before any holdout run. The 13 pilot tasks
(2 E / 5 M from test3, 6 H from test4) are disjoint from the reservation and now consumed. Hidden-input validity
(the `abc392_f` defect class) is not screened; the protocol pre-registers an arm-blind judge-validity sensitivity.

## 3. Condition F — specification reliability (offline, paid authoring only)

`F3-spec-v1` (statement-only, effort low; properties may not contain hand-computed answers; a literal brute-force
`reference_small` is required) was authored once per task for 23 consumed dev tasks and admitted locally
(reference must reproduce every public example it answers; each property must accept every public pair and every
(generated input, reference output) pair). The gate was then run on every hidden-evaluated public-passing C/B
candidate available for those tasks (FG1/FG2 live C, official C and B).

| Source | Tasks | Compiled | Ref admitted | Props admitted / quarantined | Hidden-pass states (false alarms) | PPHF states (detected) | Stress-only safe / PPHF | Calls (failed) | $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **F3-spec-v1 (FG3)** | 23 | 23 | 22 | 89 / 0 | **82 (0)** | **23 (17)** | 0 / 3 | 24 (1) | 0.348 |
| FG2 `F2-spec-prop-v1` re-gated under F3 rules | 19 | 19 | 0 | 84 / 0 | 64 (6, on 2 tasks) | 16 (10) | 1 / 2 | — | — |
| FG1 `D2_BUNDLE_V1` (medium, with reference) | 9 | 9 | 9 | 54 / 0 | 31 (0) | 21 (17) | 0 / 1 | — | — |

* The two FG2 false-alarm tasks (`abc383_d`, `abc385_e`) gave 0/6 false alarms under F3-spec-v1. The FG2
  `__getitem__` AST failures are fixed; the one F3 rejection (`abc391_d`, an `__import_placeholder` name) recovered on
  the second authoring call, which is counted.
* No property was quarantined, so the cross-validation rule never had to act on these tasks: the gain over FG2 cannot
  be attributed to admission versus the prompt's reference requirement and no-literal rule.
* Mean authoring cost ≈ $0.0145 per task (vs $0.0139 FG2 lean, $0.0302 FG1 D2). Screen (00_PLAN §3): compile
  ≥ 90 % ✓ (23/23 tasks), false alarms ≤ 5 % ✓ (0/82), detection ≥ 50 % ✓ (17/23). Low effort kept (A2).

## 4. Condition G — dev screen (consumed FG2 states; in-sample for the v2 rules)

States: FG2 `g2a` (8 C-fail + 3 C-pass) and FG2 `pg` (5 C-fail + 10 self-recovering), all det-verified; v1 reference
= FG2's own runs on the same states (one draw each). Matched controls ran on all 13 C-fail states + 8 pass states
(3 `g2a` + 5 `pg` self-recoverers chosen by hash). One paid draw per attempt; no cross-seed reuse.

| Arm | Rescues / 13 C-fail | Regressions / C-pass | Decisions | Paid calls | Med gross s |
|---|---:|---:|---|---:|---:|
| **`G3-replan`** (v2 rules, strict) | **10/13** | **0/13** | RETAIN 23, REVISE 3, KEEP 0 | 26 | 49.5 |
| `G3-codeonly` (code, no execution evidence) | 10/13 | 0/8 | RETAIN 18, REVISE 3 | 21 | 53.0 |
| `G3-refresh` (statement + plan only) | 1/13 | 0/8 | **KEEP 18**, REVISE 3 | 21 | 121.2 |
| FG2 `G2-replan-v1` (same states, FG2 draw) | 10/13 | 0/13 | — | — | — |
| FG2 `G2-refresh-v1` | 7/13 | 1/8 | — | — | — |
| FG2 `G2-sham` | 2/13 | 4/13 | — | — | — |

* **Screen (00_PLAN §3):** `G3-replan` ≥ `G2-replan` − 1 with ≤ 1 regression ✓. The v2 rules neither helped nor hurt
  measurably on these in-sample states; the two persistent non-rescues (`abc389_g@2108` 9/40, `arc194_c@2108`)
  and the anchoring case `abc394_e@2109` (C 14/40; G3-replan draw 1 0/40) were not fixed on the first draw.
* **Repeat draws (pre-selected, A1):** two extra G3-replan draws on 5 states rescued 6/10 scheduled (6/9 excluding the
  reboot-hit `g3d1x-abc389_g-...-d3`, which replayed its paid review and ended `infra_error`). `abc394_e@2109`
  failed on draw 1 but passed 40/40 on both repeats; `abc389_g@2108` and `arc194_c@2108` failed on all three draws;
  `abc380_f@2108` and `abc380_g@2110` passed on all three. Single-draw contrasts between arms are therefore noisy at
  the level of one or two states. Median gross seconds use the runner's outer `wall_seconds`.
* **Evidence vs code visibility:** `G3-codeonly` matched `G3-replan` on every C-fail state. On these states the
  rescue signal is reproduced by reviewing the failing candidate code against the plan, without the failure
  report: the public-failure *trigger* still selects the state, but the execution *evidence* added nothing
  measurable. This is a dev, in-sample, n = 13 contrast.
* **Refresh with an abstention exit mostly abstains:** asked only for statement + plan, the frontier judged the plan
  sound and returned KEEP on 18/21 states (nothing delivered, trajectory = C). FG2's v1 refresh, which had to
  rewrite, rescued 7/13 here; part of that earlier effect therefore looks like a re-delivery/reset effect rather
  than new information. Matched refresh is a cheap but nearly inert control in this form.
* **Defer:** the exact offline simulation over 159 deterministic C states saves 4/71 calls (5.6 %), below the 25 %
  bar; `G3-defer` was not run live and strict stays (A2).

## 5. Condition F — live dev screen (`f3dv`, F3-verify on 32 states; defect-enriched, reported separately from the pilot)

States: the 8 FG2 `f2s1` PPHF states, 5 `f2s1` safety states, 5 FG2-pilot states of the two false-alarm tasks
(`abc383_d` ×3, `abc385_e` ×2), and from the fixed `cen3` census 6 pass-first PPHF states, 3 late-public-pass
hidden-fail states and 5 hash-chosen pass/pass safety states. Roles come from hidden outcomes (research labels only).
Specs were the offline-authored F3-spec-v1 bundles (one lazy authoring for `abc399_e`). One review per run.

| Cohort | States | Gate fired | Repaired (rescue) | Regressions | False alarms | Rollbacks |
|---|---:|---:|---:|---:|---:|---:|
| FG2 `f2s1` PPHF | 8 | 8 | **6** | — | — | 1 |
| `cen3` pass-first PPHF (new seeds) | 6 | 6 | **6** | — | — | 0 |
| `cen3` late-public-pass hidden-fail | 3 | 1 | 1 | — | — | 0 |
| Safety (FG2 + FG2 FA tasks + cen3) | 15 | 0 | — | **0** | **0** | 0 |
| **All** | 32 | 15 | **13/17** (13/15 fired) | 0/15 | 0/15 | 1 |

* Firing labels: 9 VERIFIED_PROPERTY_VIOLATION, 6 BOUNDED_ORACLE_MISMATCH. All 15 reviews returned REPAIR
  (IMPLEMENTATION class); no KEEP was needed because every firing was a true defect. Distinct PPHF tasks among firings:
  5 (`abc391_d`, `abc394_f`, `abc397_b`, `abc398_g`, `arc191_d`).
* Non-conversions: `abc397_b@2109` (8/40 kept) and `abc394_f@2110`, where the repaired program failed the public tests
  and the public-only rollback restored the pre-intervention candidate (36/40, = C). Gate misses: two late-pass
  states (`abc394_f@2121` 38/40, `abc399_e@2121` 39/40) whose remaining defects the tiny-input checks did not expose.
* Same FG2 states: FG2 `F2-replan` 6/8 → F3-verify 6/8 (same six rescued). The new evidence is the new-seed
  `cen3` states (new seeds on consumed tasks): 7/9 hidden-fail public-pass states repaired, 6/6 of the pass-first ones.
* Screen (00_PLAN §3 + A1): detection 15/17 ≥ 50 % ✓, conversion 13/15 ≥ 50 % with 5 tasks ✓, 0 regressions ✓,
  0 false alarms ✓. Integrity: 32/32 pairing checks (byte-identical prefix to C through the first public pass).
* Economics: 15 reviews, $0.0144 mean (11.3 s median latency); specs $0.0145 per authoring call ($0.0151 per task offline incl. the retried AST rejection), authored once per task.
* Mechanism controls (`F3-blind-gate`, `F3-example` on the same 15 fired states) are reported in §7.

## 6. Fresh pilot (13 outcome-blind tasks × 3 seeds = 39 attempts; frozen at `36f1a69`, hidden scores sealed until all intervention batches finished)

Tasks: 2 easy / 5 medium (test3) and 6 hard (test4), disjoint from the reserved holdout. Every arm that changes
behaviour ran live on the states where its trigger can fire (G: 11 states with a qualifying public failure; F: 30
states with a public pass); the other cells are identical to C by construction and are carried forward, listed in
`fg3-study\plans\pilot-carry-forward.json`. Pairing: every delivered G/F run reproduced C byte-for-byte up to its
trigger; one non-delivered `G3-refresh` run hit an Ollama connection reset on its final call (submission and hidden
result identical to C; logged as an infra incident).

| Arm | Full-pilot passes | Δ vs C | Rescues / C-fail | Regressions / C-pass | Paid calls | Actual amortized $/att | Cold $/att |
|---|---:|---:|---:|---:|---:|---:|---:|
| B (frontier writes code) | **39/39** | +13 | 13/13 | 0/26 | 118 | 0.0093 | 0.0093 |
| C (plan-v1) | 26/39 | — | — | — | 0 (+13 plans) | 0.0031 | 0.0094 |
| **G = `G3-replan`** | **35/39** | **+9** | 9/11 triggered (9/13) | 0/0 triggered | 11 | **0.0067** | 0.0130 |
| `G3-codeonly` | 36/39 | +10 | 10/11 | 0/0 | 11 | 0.0067 | 0.0129 |
| `G2-replan-v1` (fresh draws) | 34/39 | +8 | 8/11 | 0/0 | 11 | 0.0064 | 0.0127 |
| `G3-refresh` | 26/39 | 0 | 0/11 (KEEP 11/11) | 0 | 11 | 0.0055 | 0.0118 |
| **F = `F3-verify`** | **26/39** | **0** | 0/4 PPHF (gate: STRESS_FAILURE on all 4, not a trigger) | 0/26 | 0 (+12 specs) | 0.0073 | 0.0196 |
| `F3-audit-pass` | 30/39 | +4 | 4/4 PPHF | **0/26** (KEEP 26/26) | 30 | 0.0093 | 0.0155 |

Amortized = actual pilot spend (plan-v1 once per task, specs once per task, every review) / 39; cold = every attempt
pays its task's full artifacts. Token-derived standard USD. A (local alone) is reported in §6.2 when scored.

### 6.1 Reading against the pre-stated pilot screens (00_PLAN §3)

* **G — ready.** G3-replan rescued 9/11 triggered C failures (≥ 50 % and ≥ 2 ✓); no eligible C-pass state triggered,
  so the regression bar is vacuously met (0/0) and pilot harm is unmeasured beyond the 28 untouched states; it beat
  G3-refresh on net passes (35 vs 26 ✓). G2-sham was not re-run (FG2 established it as harmful). The two
  non-rescues hit the repair limit (`abc370_e@2108`, `arc182_d@2108`).
* **v1 vs v2 on fresh draws:** G3-replan 9/11 vs G2-replan-v1 8/11 — a one-state difference, within draw noise.
* **Execution evidence vs code review:** G3-codeonly 10/11 vs G3-replan 9/11 on the pilot and 10/13 vs 10/13 on dev.
  Across 24 triggered states, withholding the failure report did not reduce rescues. G's effect is reproduced by a
  failure-*triggered* frontier code review; the execution *details* are not shown to matter.
* **F — reliable but did not act on the pilot.** Specs compiled for 12/12 public-passing tasks (12 calls, 0
  failures), 0 false alarms on 26 hidden-passing states (✓), 0 regressions (✓). All 4 pilot PPHF states were
  timeouts on large inputs (`abc372_f` ×2, `arc182_e` ×2: C 6/25 and 3/25 hidden); the gate labelled exactly these 4
  `STRESS_FAILURE`, which the pre-registered `record` policy does not act on. Semantic PPHF detection on the fresh
  pilot is therefore 0/4 and F3-verify's pilot conversion is unmeasured (no firing).
* **The deployable no-gate review behaved well with its abstention exit:** `F3-audit-pass` returned KEEP on 26/26
  passing states (FG2's blind-pass without KEEP regressed 2/25) and repaired 4/4 PPHF states, at 30 calls.

### 6.2 Local-only A on the pilot

A (local Qwen alone, live, sealed until scored): **17/39**. Pilot ordering: A 17 < C 26 = F3-verify 26 < F3-audit-pass
30 < G2-replan-v1 34 < G3-replan 35 < G3-codeonly 36 < B 39. The pilot tasks are older contests (test3/test4,
2024-06 to 2024-09) than the holdout; B's ceiling and A/C levels need not transfer.

## 7. Mechanism controls

* **F evidence vs trigger (dev, 15 F3-verify-fired states, same trigger, one draw each):** `F3-blind-gate`
  (statement, plan and code only; no property, witness or oracle output) repaired 14/15 vs `F3-verify` 13/15.
  `F3-example` (witness input + observed output only) repaired 12/15. The three variants differ by 1–2 states in single draws (verify misses `abc394_f@2110`, `abc397_b@2109`; blind misses `arc191_d@2121`; example misses `abc391_d@2111`, `abc394_f@2110`, `abc398_g@2121`), so no evidence-content ordering is supported. As in FG2, on these tasks F's
  measurable value is the *selection* of which public-passing candidates to review — the executable specification
  decides when to spend the call — not the counterexample content.
* **F stress trigger (outcome-informed, A4):** `F3-verify` with `stress_policy='trigger'` on the 4 pilot stress states
  repaired 4/4 (C 6/25, 6/25, 3/25, 3/25 → 25/25).
* **G evidence vs code visibility:** `G3-codeonly` 10/13 dev, 10/11 pilot vs `G3-replan` 10/13, 9/11 (§4, §6).
* **G plan refresh:** with a KEEP exit the statement+plan-only refresh abstained on 18/21 dev and 11/11 pilot states.
* **Deployable no-gate F review:** `F3-audit-pass` with KEEP: pilot 4/4 PPHF repaired, 26/26 passing states kept,
  30 calls (vs F3-verify's 12 spec calls and 0 reviews on the pilot). It is a control/fallback, not the F definition.

## 8. Economics, latency and ledger

* **Ledger `fg3`** (approved 550 / $45 conservative): at the end of the pilot and controls, 373 completed requests
  after the F controls and the launch smoke, 0 failed or pending, **$3.49 standard / $20.94 conservative** (`f3-spec` 38 incl. 1 AST rejection and 1 smoke spec; F3 reviews 79 = 19 verify + 45 blind/audit + 15 example;
  G3/G2 reviews 122; B coder turns 121 incl. 3 smoke; plan-v1 13). Token-derived standard prices, not invoices.
* **Per call (standard):** plan-v1 $0.0094; F3 spec $0.0142 per call (≈ one per task); F3 review $0.0142; F3 blind/audit review
  $0.0100; G3-replan $0.0148; G3-codeonly $0.0135; G3-refresh $0.0089; B $0.0031 per coder turn
  (3.03 turns/attempt, $0.0093/attempt).
* **Pilot per attempt (population, §6):** C $0.0031 amortized / $0.0094 cold; G3-replan $0.0067 / $0.0130;
  F3-verify $0.0073 / $0.0196 (spec authoring with no review); F3-audit-pass $0.0093 / $0.0155; B $0.0093 / $0.0093.
  On this pilot G3-replan reached 35/39 at about 72 % of B's per-attempt API cost (amortized) but at higher cold cost
  and lower accuracy than B's 39/39: an accuracy–cost trade-off, not Pareto dominance; local GPU time is extra
  (triggered G runs: median gross 34 s, p95 92 s; B median 11 s).
* **Latency:** analyzer reports per run (`fg3-study\reports\*.md`); gross includes frontier waits, spec authoring
  and gate time; local clocks exclude them.

## 9. Readiness decision

| Condition | Screen | Status |
|---|---|---|
| **G = `G3-replan` (strict)** | dev 10/13 rescues, 0/13 regressions (= v1); pilot 9/11, 0 regressions, beats refresh | **Ready for measurement.** No evidence that v2 beats v1 (dev tie; pilot 9 vs 8) or that execution evidence beats failure-triggered code review (G3-codeonly ≥ G3-replan). |
| **F = `F3-verify`** | specs 24/24 dev + 12/12 pilot tasks compiled, 0 false alarms in 123 checks of hidden-passing candidates (82 offline + 15 dev live + 26 pilot; the offline and dev sets overlap); dev 13/15 fired repaired (independent cen3 seeds 7/9), 0 regressions; pilot: 0 firings under `record` (all 4 PPHF stress-labelled) | **Ready for measurement with the A4 stress trigger** (outcome-informed, 4/4 on consumed pilot states). Fresh-task conversion under the frozen `record` policy: 0/4 detected; the trigger variant is untested on fresh tasks. Evidence content adds nothing measurable over the trigger (blind-gate 14/15). |
| Infrastructure | det4/det5/det6 byte identity; 245 offline tests; strict freeze/preflight; analysis tooling | **Launch path smoke-tested** at `cd7a441` (14:50): config → `fg.bench build` → `fg.freeze_fg3` → strict preflight (`ready: true`, both lanes) → `run_bench.ps1` GPU + API lanes → hidden scoring; A, B, C, F (lazy spec authored, gate PASS), G all submitted and passed on `abc387_a@2108`; provenance bound commit, clean tree, freeze-manifest hash, Ollama 0.40.19 + digest. |

Neither condition is shown better than B; G shows a fresh-task gain over C on 13 tasks (Holm-adjusted sign-flip
p = 0.125 with 5 discordant tasks: not demonstrated at this size) and the benchmark is powered for G−C.

## 10. Limitations and what was not run

* Small samples: dev states are in-sample for the G v2 rules; the pilot has 13 older tasks (11 G-triggered states,
  4 PPHF states on 2 tasks); one frontier draw per attempt except 10 repeat draws on 5 dev states.
* F's benchmark definition (stress trigger) was chosen after seeing pilot outcomes (A4).
* Not run: `G3-defer` live (rejected offline), `G2-sham` and F3-example on the pilot, medium-effort specs, C+G/C+F
  combinations, other local models, Ollama builds other than 0.40.19.
* Environment: the host rebooted for a Windows Update at 03:32; the user paused GPU work 09:47–10:38; both were
  resumed from clean stop points with determinism re-checks. One pilot control run had an Ollama connection reset
  on its last call (no outcome effect).
* Hidden-input validity of the holdout is not screened (pre-registered arm-blind sensitivity instead).

## 11. Timeline (UTC) and disclosures from the final audit

Times from git commits, `ops-logs\chains.log` and run records (Codex final audit, `agent_reports/2026-12-09_codex_final_audit.md`):

| Event | UTC (2026-12-09) |
|---|---|
| Holdout reservation committed (`6a987b4`) | 04:10:47 |
| A1 committed | 04:50:50 |
| `pilot-b` started (sealed) / G dev screen started | 04:52:51 / 06:03:59 |
| Windows Update reboot (host local 03:32 EST) | 08:32 |
| A2 committed / F dev screen started | 14:12:02 / 14:33:05 |
| Pilot freeze manifest written / A3 committed / first pilot intervention | 16:02:01 / 16:14:27 / 16:14:35 |
| Last pilot intervention finished / unseal logged / first pilot hidden verdict | 18:16:21 / 18:16:56 / 18:17:26 |
| A4 committed (after unsealing and the stress screen) | 19:25:56 |

Disclosures: pilot B and C ran before the pilot freeze on earlier commits (`e9ab5da`, `9bc51c5`), with hidden scores
sealed; the carry-forward list was written before the interventions but is not bound in the freeze manifest; the
analyzer's G2-extraction/pairing/ledger-join fix (`40664b7`) was made after unsealing (it changed G2-v1's displayed
pairing flags, not any pass count); `reports/ana-pilot.md` in the export is an earlier snapshot taken while the
pilot was sealed; the A4 "record" secondary is a matched-C counterfactual, not an exact reconstruction; the G dev
gross medians were corrected to outer `wall_seconds`.
