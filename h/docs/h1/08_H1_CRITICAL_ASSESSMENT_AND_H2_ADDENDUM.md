# H1 Critical Assessment and Revised H2 Plan

Keep H-P’s clean frontier takeover and action-2 guard as the reference for H2. On the 24 paired seed-2108 development cells, B-live, its B-Guard shadow, H-R and H-P each passed **22/24** with zero losses versus B-live. The overlapping 20-cell Monday-shaped view passed **18/20** and the 16-cell core passed **14/16**, each with zero paired losses. The overlapping two-seed view exposed one H-P loss, **19/20** versus **20/20** for B-live. H2 tests whether local execution evidence can catch that kind of failure and recover some medium solves discarded by the 512-token gate. [H1 results](05_DEVELOPMENT_RESULTS.md) · [Machine-readable panels](exports/h1_master_summary.json)

## 1. What H-P Leaves Open

The **22.0% historical routing ceiling** applies to one fixed choice on 180 archived A/B task–seed cells. A hindsight selector accepts every hidden-correct archived A submission for zero API spend and pays for its paired, unmodified full B run everywhere else. At Monday’s 20% easy / 40% medium / 40% hard weights it avoids $0.00291 of $0.01322 standard spend per assigned attempt. Mean B spend rises from $0.00615 where A already succeeds to $0.01520 after an A public pass/hidden fail and $0.01932 after failure at or before public testing. Hard tasks account for 65.5% of weighted B spend. Better recognition of the same A submissions can close the gap to this ceiling. Assisted local solves, different local trajectories and shorter or cheaper frontier execution change the attainable savings. The historical guarded H-P reconstruction already reaches 25.72%. [Historical economics](02_OFFLINE_ANALYSIS.md)

| Evidence class | Mechanism | Basis and disposition |
|---|---|---|
| Empirically falsified against its screen | H-R30 and H-R-Clean30 | Phase 1 snapshot cuts yielded 12/14 and 10/12 hidden-correct accepts. Both admitted the same two hard failures, including a clean public pass in 11.35 s. Drop. |
| Empirically falsified against its screen | T low-effort code audit | Six live calls produced three true KEEP decisions, two successful replacements and one false KEEP. Mean $0.006042 was 87.4% of the paired guarded-H-P mean, above the preregistered 40% screen. Drop this prompt. |
| Empirically falsified against its screen | H-P-Skip, 600-character cut | The offline ablation skipped 12/14 mediums and 19/23 hards and lost all four Phase 1 medium H-R wins. End-to-end latency was unmeasured. Drop this cutoff. |
| Empirically rejected for the proposed deployment | Full F4 TDD / F5 execution pipelines | Both F4 TDD variants reached 12/27 versus F3-A4’s 11/27, with zero fresh TDD escalations. F5-exec tied C and F3-A4 at 13/18 and cost $0.03518 versus F3-A4’s $0.01915. Drop the full pipelines. |
| Economically rejected | Universal upfront plan-v1 | A historical medium authoring averaged $0.00791 before Qwen ran, above the $0.006961 live medium shadow-guarded mean. Historical C passed 50/60 mediums and 19/60 hards. Drop universal deployment. |
| Economically rejected | Paid G-style review after local failure | On 29 matched A-nonpublic cells, B passed 29/29 at $0.02272. G passed 20/28 scored with one unresolved, and $0.01693 of review spend exceeded the $0.01179 fallback break-even. This was a matched observational slice. Drop. |
| Economically and structurally rejected | Full local V oracle | The six-action, 90 s branch needed more than 81.8% retention of correct B-dollar mass with zero wrong accepts to beat R. At 80% it cost $0.01158 versus R’s $0.01154. Serial validator work and shared misconceptions weaken the design. Drop. |
| Structurally rejected | D-Esc frontier harness replacement | Changes code generation, tools and termination together. Archived B supplies no matched harness control and the four Monday arms are allocated. Attainable cost and correctness remain unknown. Drop. |
| Open or partially investigated | Selective cheap reasoning hint | H1 measured full plans and audits. Conditional rescue from a short statement-only hint remains unmeasured. Defer. |
| Open or partially investigated | Adaptive frontier reasoning effort | There is no paired low- versus medium-effort first-turn coder comparison. Defer. |
| Open or partially investigated | Targeted implementation or kernel handoff | Two T replacements demonstrate possible rescues. A compact interface and isolated kernel repair remain untested. Defer. |
| Open or partially investigated | Second-tier local coverage | Some medium passes lie just above 512 tokens, alongside a known wrong pass. Test only with independent execution evidence. |
| Open or partially investigated | Selective F-style timing | Prior F experiments and six H1 timing demonstrations motivate a bounded check. Prospective grammar coverage and accuracy remain open. Test. |
| Open or partially investigated | Alternative local-success checks | Static flags, independent executable agreement and self-critique have different failure modes. Test differential execution only inside the second tier. |

For a preliminary intervention costing $K_i$ and a paired guarded fallback costing $G_i$, the clean-fallback break-even is $E[K_i] < E[I_iG_i]$, where $I_i$ marks a safely avoided takeover. Report paired costs because the hardest cells can also have the largest bills. Standard input is $2/M, project-cached input is $0.10/M, and output including reasoning is $10/M. Cold spend charges a fresh attempt, with observed prefix discounts in the project-cached view.

| Open direction | Quantitative screen |
|---|---|
| Selective hint | An 800-input / 80-output call costs $0.002400 uncached. Safe rescue must exceed 48.0% at a $0.005 takeover, 34.29% at $0.007, or 34.48% / 35.79% at the observed medium guarded rates of $0.006961 / $0.006705. A $0.0044 hint needs 62.9–88.0% across $0.007–$0.005. Even transferring C’s historical 34/84 rescue rate would support only $0.002024–$0.002833. |
| Adaptive effort | Live B Turn 1 had 0, 70.4 and 297.6 mean reasoning tokens on E/M/H. Removing all of them with other behavior fixed saves $0 / $0.000704 / $0.002976, at most $0.001472 per Monday-weighted attempt before conditioning on escalation. Those medium and hard savings tolerate about 10.1% and 21.2% extra full guarded restarts at standard prices (24.4% hard at cached prices). Historical hard B’s 632.67 reasoning tokens cover all turns. Shorter replies can also alter guard eligibility, and public failures alone miss silent errors. |
| Targeted kernel handoff | A 1,000-input / 160-output call costs $0.0036 and needs 72.0% safe completion at $0.005 or 51.7% at $0.006961. Another 1,000 uncached input tokens raises the latter threshold to 80.4%. T’s two replacements cost $0.007954 vs $0.01167 on `abc388_f` and $0.009200 vs $0.006848 on `abc360_d`. Interface and integration checks would need a separate paired study. |
| 513–1,024-token buyback | Nine of 14 Phase 1 mediums passed hidden as probes, four under H-R. Two plausible short extensions (`abc357_d`, 529 tokens, and `abc377_c`, 804 tokens, three actions each) account for $0.010738 in matched guarded bills at either rate. Recovering both gives $0.000537 per Monday-weighted attempt, about **+4.75 percentage points** of standard B savings on that pairing. The same band admits `abc388_f` at 572 tokens. |
| Selective F-style timing | Historical low-effort F3 authoring detected 17/23 public-pass/hidden failures with 0/82 false alarms at about $0.0145 per task. A deterministic local timing check uses zero frontier tokens and model GPU seconds. At an illustrative $1/CPU-hour, 2 CPU seconds cost $0.000556 per trigger, requiring more than 8.0% safe retention versus unconditional escalation at $0.006961, before setup costs. |
| Independent executable agreement | At an illustrative $1/GPU-hour, an extra 10 GPU seconds cost $0.002778 per trigger and require more than 39.9% safe avoidance at $0.006961, or 55.6% at $0.005. Spending 10 seconds on each of the two buyback examples breaks even at $1.93/GPU-hour before unsuccessful probes. Charge every trigger. Shared misconceptions can survive independent sampling and agreeing outputs. |

## 2. Matched Cost Attribution and the B-Guard Shadow

Let $B$ be paired full B spend, $G$ the B-Guard prefix bill and $A$ the indicator of local acceptance. Matched H-R costs $R=(1-A)B$ and matched H-P costs $P=(1-A)G$. The overlap is $E[A(B-G)]$. Subtract it once from local savings plus guard savings. The marginal contribution of local execution after guarding is $G-P=E[AG]$. The observed-minus-matched residual records realized frontier-path and cache variation. Its negative sign indicates lower observed spend. The archival replay has no independently run H arm for estimating a residual.

Amounts are **thousandths of a US dollar per assigned attempt**. “24 Monday” reweights the full 4E/8M/12H panel to 20%/40%/40%. “20 prefix” uses the actual 4E/8M/8H development cells. “60” is the historical 60-task, 180-cell replay. Raw rows use the assigned mix. Values use paired cell bills before stratum rounding.

| Panel | Rate | B spend | Local B−R | Guard B−G | Overlap | Combined B−P | Marginal G−P (% of G) | H-P observed−matched | H-R observed−matched |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 24 raw | Standard | 12.115583 | 1.695500 | 2.139833 | 0.492333 | 3.343000 | 1.203167 (12.06%) | −1.275167 | −1.257667 |
| 24 raw | Cached | 10.164125 | 1.524738 | 1.199729 | 0.321571 | 2.402896 | 1.203167 (13.42%) | −0.799771 | −0.772296 |
| 24 Monday | Standard | 11.309300 | 2.034600 | 2.150133 | 0.590800 | 3.593933 | 1.443800 (15.76%) | −1.026700 | −1.033567 |
| 24 Monday | Cached | 9.529982 | 1.829685 | 1.213972 | 0.385885 | 2.657772 | 1.443800 (17.36%) | −0.680457 | −0.681718 |
| 20 prefix | Standard | 10.281400 | 2.034600 | 2.134600 | 0.590800 | 3.578400 | 1.443800 (17.72%) | −1.006400 | −0.938100 |
| 20 prefix | Cached | 8.500720 | 1.829685 | 1.268865 | 0.385885 | 2.712665 | 1.443800 (19.96%) | −0.431650 | −0.404770 |
| 60 raw | Standard | 11.882156 | 2.176933 | 2.139144 | 0.676689 | 3.639389 | 1.500244 (15.40%) | — | — |
| 60 raw | Cached | 10.275663 | 2.151241 | 1.414959 | 0.650997 | 2.915204 | 1.500244 (16.93%) | — | — |
| 60 Monday | Standard | 13.220440 | 1.676673 | 2.236987 | 0.513327 | 3.400333 | 1.163347 (10.59%) | — | — |
| 60 Monday | Cached | 11.292649 | 1.645843 | 1.367965 | 0.482496 | 2.531311 | 1.163347 (11.72%) | — | — |

On 24 Monday weights, H-P removes 31.78% of B’s standard bill and 27.89% of its cached bill in the matched comparison. Live H-P used 39 requests on the raw 24 versus 43 for matched H-P and 77 for B-live. Stratum rounding in the master export can shift hundredth-percentage-point comparisons. At $0.001444 marginal standard savings over the guard and 22.3 weighted local inference seconds, the implied break-even hardware rate is about $0.233/GPU-hour before CPU and latency costs. On the raw panel H-P averaged 23.6 local inference-request seconds and raised median wall time from 10.1 s to 32.2 s. The inference timer includes client overhead and cancellation. [Development costs and latency](05_DEVELOPMENT_RESULTS.md)

**Monday uses the official frozen B runner and bills its full execution.** Derive B-Guard afterward from the first delivered authoritative public check. Require an all-pass on action 2 with two normally completed `stop` calls aligned one-to-one with executed actions, Turn 1 at or below 1,024 completion tokens including reasoning, and the judged-source SHA-256. On a fire use realized tokens and cache hits through call 2. On a nonfire use the full B bill. The prefix estimates what a serial live implementation could avoid before dispatching any later call. Already submitted or prefetched requests remain billable, and live termination can change cache warming, wall time, cleanup and scheduler behavior. Report shadow latency as unavailable.

At H1, the guard fired 60 times across 35 unique live task–seed pairs. B-Guard contributed 35 shadows (3 fidelity, 22 disjoint s2108, 10 incremental s2109), all with final-B-identical bytes and verdicts and 33 hidden passes. H-P contributed 25 active stops (2, 16, 7), with 23 hidden passes and zero paired B-live losses among the stops. The 199 archival firings (160 historical and 39 pilot) preserved B’s bytes and verdicts, with 193 hidden passes.

Frozen B logs retain action/check digests and final source. Where an action-2 digest equals final B’s digest, reuse the verdict only with matching suite and judge bindings. Two historical nonfires outside the 1,024-token cap had differing action-2 bytes recoverable from literal heredocs. Arbitrary shell edits can depend on transient state. If a fired cell differs, recover source without running archived commands, verify SHA-256 and score the exact bytes offline. Unrecoverable bytes yield an unresolved shadow and sensitivity bounds. A live H guard can snapshot those bytes at the decision. [Historical reconstruction](02_OFFLINE_ANALYSIS.md)

## 3. AST Veto and Local-Probe Fidelity

The H1 naïve rule flags explicit Python loop depth ≥2 and the maximum parsed number ≥10⁴. The analyzer scans the whole public statement, including sample outputs, rounds the maximum log10 to two decimals, and counts lexical `for`, `async for` and `while` ancestors. A bound on a value can dominate a small iteration dimension. Lexical depth also misses work inside library calls and data-dependent state growth.

| Cohort | Correct, flagged | Correct, unflagged | Hidden failure, flagged | Hidden failure, missed | Public passes |
|---|---:|---:|---:|---:|---:|
| Historical A | 12 | 83 | 13 | 5 | 113 |
| Phase 1 | 4 | 11 | 2 | 2 | 19 |
| Incremental s2109 local accepts | 0 | 2 | 1 | 0 | 3 |
| **All public specimens** | **16** | **96** | **16** | **7** | **135** |
| Historical H-R replay | 5 | 65 | 0 | 0 | 70 |
| Phase 1 H-R cut | 1 | 7 | 0 | 0 | 8 |
| **All H-R-gated accepts, including s2109** | **6** | **74** | **1** | **0** | **81** |

Of 80 hidden-correct H-R-gated accepts, six were false vetoes. Three `abc388_b` seeds had a sample output of `10400` that set the parser to 4.02 even though both loops were capped at 100. `abc395_c@2110` and `abc360_c@2108` scan disjoint buckets, and `abc399_c@2108` traverses adjacency lists with DFS. Across all 135 public passes, 23 failed hidden (12 WA-only, 5 TLE-only, 5 RE-only, 1 TLE+RE). The seven misses include single-loop enumeration on `abc400_c@2110`, quadratic indexed `list.pop(p-1)` on valid `abc392_f@2110` inputs, path-state explosion on `abc394_e@2110` and four semantic errors. The archived `abc392_f` RE cases include a documented invalid-input defect. The valid-input timing failure is independent of that label.

**Confirmed stdout-cap judge defect.** For `abc376_e@2108`, the Phase 1 log identifies an overflow at case 04, and cases **04, 12 and 28** fail the probe and all three paired live arms. The heap recurrence is sound for the objective. This is the same judge-defect class as `abc388_d`. Retain the recorded WA in primary counts. Excluding `abc376_e` and the documented `abc388_d` and `abc392_f` defect cells yields 11/17 failures flagged and leaves all 16 false vetoes on 112 correct submissions. The two fast-cut errors each comprise the stdout-cap outcome and the resource-failing `abc388_f` candidate. [Historical judge caveats](../../../results/fg-historical/report.md) · [H1 failure analysis](05_DEVELOPMENT_RESULTS.md)

A dimension-aware AST rule cut the H-R false vetoes to 3/80, while missing 11/23 failures across all public passes. A broader trigger that also looks for indexed list operations, collection scans, recursion and large ranges flagged 42/135 candidates, including 10/81 H-R-gated accepts. Its 19/23 failure flags and 23 flags on correct programs favor using it to schedule a check. Six hash-verified candidate executions on public-constraint-derived inputs used a 2 s process cap on the development host. Recorded times include process overhead.

| Candidate | Legal stress input | Elapsed | Outcome |
|---|---|---:|---|
| `abc356_e@2109` | Maximum length, all distinct | 2.008 s | Timeout |
| `abc400_c@2110` | Maximum integer | 2.006 s | Timeout |
| `abc392_f@2110` | Maximum length, all $P_i=1$ | 2.018 s | Timeout |
| `abc388_b@2108` | All four parameters at maximum | 0.028 s | Completed, output matched oracle |
| `abc360_c@2108` | Maximum length, one shared box | 0.055 s | Completed, output matched oracle |
| `abc388_e@2108` | 300,000 sorted items, equal counts of 1, 2 and 4 | 0.076 s | Completed, output disagreed with oracle |

These demonstrations support **AST as a trigger for sandboxed execution timing**. The timing check supplies evidence on a chosen workload, with coverage dependent on legal input shape and generator support. Fast execution alone leaves semantic and worst-case correctness unresolved. H2 should time inside an already-started sandbox with judge-like CPU and memory limits and a documented task time cap.

### Probe reconstruction against both live arms

| Agreement with local-probe, same 24 task–seed pairs | Live H-R | Live H-P |
|---|---:|---:|
| Accept/escalate decision | 24/24 | 24/24 |
| Cut reason | 24/24 | 24/24 |
| First reply token count | 24/24 | 24/24 |
| Actions at full probe exit | 11/24 | 11/24 |
| Actions on replayed stopping prefix | 24/24 | 24/24 |
| Compared fields on all common turns | 24/24 | 24/24 |
| Exact full or prefix elapsed seconds | 0/24 each | 0/24 each |
| Accepted source SHA-256 | 6/6 | 6/6 |
| Full probe absolute time delta, median / max | 2.800 / 64.904 s | 2.734 / 64.869 s |
| Replayed prefix absolute time delta, median / max | 0.134 / 2.655 s | 0.060 / 2.571 s |
| Joint-accept absolute time delta, median / max | 0.076 / 2.655 s | 0.095 / 2.571 s |

Each comparison covers 38 shared turns with identical token counts, raw finish reasons, actions, repairs, check metadata, source hashes, cancellation indicators and raw turn exits. Each live arm accepted six, rejected 17 on first-reply tokens and one on public failure. The probe took 90.122 s on `abc379_c`, versus 25.218 s in H-R and 25.254 s in H-P. Replay reconstructs recorded stopping decisions. It cannot replay in-flight cancellation or recover live latency.

- **Deadline.** The six-action probe starts a 90 s environment deadline. Live H-R/H-P start a 45 s deadline. The frozen query guard uses `min(180, remaining)`. HLocalModel sets the HTTP phase timeout to `min(180, max(1, remaining))` and separately applies `min(timeout, refreshed_remaining)` for the async deadline. Public judging checks the clock before and after snapshotting and uses one Docker call bounded by `min(120, remaining)`. Last-turn elapsed is sampled before telemetry publication and excludes teardown. The inclusive policy check can accept a Submitted snapshot at 45.000 s, while pre-operation checks abort at nonpositive remaining time. A cancellation before the model-call counter increments can leave only stage-level Deadline. Latest live first-turn escalations were below 43 s, leaving the 45 s boundary unverified. [Runner](../../runner_h.py) · [Frozen runtime](../../../local_eval_v2/runtime.py)
- **Submission versus snapshot.** H-R requires a clean qualifying submission within three actions and 45 s and a public pass on those exact bytes. Live ends on action 3 if it has no qualifying submission. Strict adds a 30 s cut, ≤320 first-reply tokens and ≤45 judged-source lines. R30 and Clean30 estimate eligibility of a passing snapshot at its recorded turn by 30 s and permit subsequent edits. Both reject prior truncation and require neither submission nor a token cut. Clean30 adds the action-3 and clean-prefix constraints. A pass at 30 s with submission at 31 s can qualify for both snapshot cuts while failing Strict. [Cut definitions](../../policies.py)
- **Signal precedence and infrastructure.** Live evaluates after each logged turn in token, truncation, dirty-prefix, elapsed, action order, with Deadline/TimeExceeded overriding ordinary reasons. Submission-required offline cuts see the completed probe, so late events can change reasons. Snapshot cuts use the one public check represented per turn while live uses the full accumulator. Live also gates acceptance on a clear infrastructure status. Public and hidden scoring bind immutable candidate hashes. The 6/6 match applies to Stage 1 only. [Runner](../../runner_h.py) · [Policy definitions](../../policies.py)

## 4. Monday Fairness and Readiness

Monday needs **240 assigned cells** (20 tasks × 3 seeds × 4 live arms) and a read-only B-Guard view. The H1 runners and records expose the required seams. The following launch gaps remain open.

| Gap | Required before launch |
|---|---|
| M01 · Authorized staging | Add a Monday-only adapter that verifies the pinned selection manifest and exact 20 authorized tasks. Bind statement, bundle and suite hashes, with a public-only runtime projection and scorer-only hidden projection. Keep the development firewall intact, require the launch binding for C+ entry and keep the same public bytes and six-second case convention across arms. |
| M02 · Shared C+/G plans | Author exactly one new statement-only `plan-v1` per task with authorized medium `gpt-6.2-sol`, 8,000 completion-token cap and 600 s author timeout. Verify both loaders and the frozen prompt digest `f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6`. Bind the same artifact, statement and prompt across six references per task and reconcile its one author receipt. Pin strict G3-replan, provider, timing and wrapper. |
| M03 · Frozen B and paid authority | Run official B through its frozen FG runner and preserve its contract. Provision isolated, coordinated FG and H Monday ledger profiles whose combined ceilings fit authorization. Budget for authors and both lanes, including pending and failed reservations. Protocol maxima before reruns are 1,740 FG and 1,760 H requests if H authors plans. Those are bounds. Resolve or disclose the H versus FG coder input-size cap difference. |
| M04 · Outcome-free runtime | Bind fresh caches and public artifact provenance. IDs select task, judge, logging and cache identity, which can affect admission and replay. Policy features come from public input and live telemetry. Natural titles and constraints remain common input. Exercise synthetic ID, difficulty, archive and hidden sentinels and seal decisions before scoring. |
| M05 · Common dispatcher | Require the exact 240-key expected set. Run 60 B cells in the API-only lane and 180 G/C+/H cells serially under one host-wide GPU lease, with fixed pre-outcome order, distinct judge namespaces and stable identities on retry. Exercise STOP, retry and refusal handling. |
| M06 · Staged freeze | Bind one live H policy and C+ plus the commit, execution code, digests, model, effective prompts and limits, dependencies, scheduler and judges. Pin schedule template, manifest digest and budgets during H2. At authorized Monday launch bind the actual staged inputs, specs and plan hashes to the campaign so stale terminal outputs cannot resume into it. |
| M07 · Joined scoring and B-Guard | Normalize four runner schemas, score exact selected bytes with the same manifest-bound judge and suite, and derive B-Guard read-only from official B logs. Join paired wins, losses and unresolved cells. Report task-clustered uncertainty across correlated seeds. |
| M08 · Operational reconciliation | Join both ledgers and every attempt and receipt, including failed, partial and orphaned work. Reconcile fresh, replayed, pending, refused and missing-usage events. Report physical campaign spend, observed per-cell and matched estimates, all tokens and waits, and stage timings. G/C+ cold cost includes one full plan charge per hypothetical task execution and three-seed amortized cost includes one third. Physical authoring is paid once per task. |
| M09 · Resume and completion | Use immutable campaign/cell/turn and plan slots. Mark uncertain paid work unresolved before resuming. Preserve fallback snapshots as diagnostics, enforce fail-closed behavior on budget or integrity errors, and close only after all 240 assignments and both ledgers reconcile. |

**Minimum launch sequence.** In H2, freeze code, the attested selection digest, ceilings and the 240-cell template. Dry-run synthetic fixtures across both ledgers, the dispatcher and scorer. After Monday authorization, verify and stage the cohort, author and verify the 20 shared plans, bind the concrete specs and staged hashes, then run strict preflight. Launch the API and GPU lanes, seal decisions, score offline, reconstruct the shadow, and reconcile all assignments and receipts. [C+ control](03_C_PLUS_CONTROL.md) · [Firewall attestation](07_FIREWALL_AND_INTEGRITY.md)

**H1 record corrections.** The live arm totals separate overlapping panels from 104 physical rows. H-P live disjoint precision is **8/9** across the original panel and ten incremental s2109 pairs. A separate Phase 1 replay plus s2109 diagnostic is **10/11**. Archival local R is **70/70** across 27 tasks. The C+ export records one no-trigger hidden pass and two KEEP calls with no delivery or upfront authoring. The ledger reconciles **261** completed requests (121 B-live, 65 H-R, 67 H-P, 2 C+, 6 T-probe), **$1.125384 standard / $0.946953 cached / $6.752304 conservative**. Regression evidence is 61 H/C+ passes and 246 FG passes with 16 skips out of 262 discovered using `-t .`. [Scope and accounting](00_SCOPE_AND_STATUS.md) · [C+ figures](03_C_PLUS_CONTROL.md) · [Sanitized ledger](exports/h1_ledger_sanitized.json)

## 5. H2 Preregistration and Eight-Hour Plan

Run **two nested experiments** on the untouched 43-task H2 development reserve (reported 3E/7M/33H), separate from Monday. Record **63 primary probes at $0 frontier API**: all 43 at seed 2108, plus the ten E/M tasks and ten hards at seed 2109, with outcome-blind manifest-hash order for the hard subset. Choose the **12-task live paired subset (3E/4M/5H, seed 2108)** by the same prespecified within-stratum rule. Seal route decisions before hidden scoring. Use difficulty for evaluation and stratification only. Runtime gates use public statement features, candidate bytes and live telemetry.

### Experiment 1 · Defend precision

Compare H-P, H-P-Strict, plain H-P-AST and the broad-triggered conditional timing policy on shared probes. H-P requires a clean exact submission in ≤3 actions / ≤45 s with a ≤512-token first reply. Strict uses ≤30 s, ≤320 tokens and ≤45 judged-source lines. Plain AST uses the H1 naïve rule. The conditional gate triggers on the broader public-source risk signals in section 3. Synthesize a deterministic, valid, high-work input from an explicitly supported public grammar, including diverse values where cardinality matters. Execute in an already-started sandbox under the task limit capped at **2 s**. Escalate cleanly on timeout, error, unsupported grammar, invalid input or missing evidence. Finishing within the cap retains existing H-P eligibility. Before H2, verify that the check preserves efficient `abc388_b`/`abc360_c`-like programs and escalates `abc356_e@2109`, `abc400_c@2110` and `abc392_f@2110`. Keep the guarded medium-effort frontier path fixed for attribution.

### Experiment 2 · Expand recall within a bounded tier

Only if the implementation passes smoke by **hour 2**, extend the defended gate for first replies of **513–1,024 tokens**. The first candidate still needs its own clean, exact public pass within three actions and 45 s. Run one clean, no-history Qwen sample at a fixed distinct seed with ≤3 actions / ≤15 s and require its own hash-bound public pass. On positively recognized deterministic single-answer grammars, compare normalized outputs on **eight distinct deterministic boundary/small inputs** and time the first candidate on a legal high-work input. Cap the additional host-test stage at five seconds per trigger. Any disagreement, unsupported or invalid input, timeout, error, failed check or nondeterminism escalates to clean guarded B. Submit the first candidate’s immutable bytes only if all checks qualify. Record every triggered CPU, GPU and wall-time charge, including aborted work, and allow one secondary sample per eligible cell. The gate must escalate the H1 `abc388_f` smoke counterexample. The Phase 1 buyback target is approximately +4.75 percentage points of standard B savings if both plausible medium solves are recovered.

**Drop** H-R30, H-R-Clean30, T, H-P-Skip, V, D-Esc, full F4/F5, universal plan-v1 and paid post-failure G review. Keep H-R as a matched collaboration reference. **Defer** selective hints, adaptive frontier effort and targeted kernel patches unless separately budgeted. The proposal also excludes universal dual sampling and standalone self-critique.

### Selection criteria to sign before opening H2

| Criterion | Preregistered gate |
|---|---|
| Correctness | Zero wrong local accepts on H2 probes and zero known H1 smoke regressions escaping the selected gate. On the live subset require zero B-pass/H-fail losses and zero losses against resolvable B-Guard. Report paired wins and losses separately, plus unresolved counts and worst-case bounds. An unresolved decision-critical pair blocks promotion. Even zero losses on 12 independent tasks leaves a one-sided 95% upper bound of about 22.1%. |
| Added benefit | The execution gate must catch at least one wrong accept or restore at least one hidden-correct vetoed candidate relative to its comparator on H2. Expansion must add at least two hidden-correct accepts on distinct H2 tasks and improve matched savings over its defended base at both rates. Resolve any probe/live decision or candidate-hash mismatch before promotion. |
| Matched cold spend | On fixed live pairs, use actual local decisions and paired B/G bills under Monday weights. Require ≥15% savings versus B and ≥5% versus shadow B-Guard at **both** rates. Report observed bills and requests separately. Rank passing gates by the smaller of the two savings over B-Guard. A gap under two percentage points favors the simpler gate, then the lower live p90. |
| Latency and local inference | With H1’s quantile convention, require live H p50 ≤ B p50 + 25 s, p90 ≤ B p90 + 60 s, and ≤30 local inference-request seconds per assigned attempt. Include checks, waits and canceled work. Report maxima, paired delays, GPU hours, CPU seconds and hardware break-even prices. |
| Integrity and fallback | Require complete decision-critical cells, exact artifact bindings, pinned model/effort, reconciled calls and no unaccounted errors or duplicate charges. Pre-audit H-P-Strict as the conservative fallback. A fallback that clears correctness and integrity but misses a savings or resource criterion must carry that measured shortfall. If the guard fails, consider Strict with full B continuation only with audited evidence. If the conservative configuration fails correctness or integrity, or evidence is inadequate, record **H no-go** and block its launch. |

H1 used **261/350 requests**, leaving **89** and $53.247696 conservative. The original 90–120-request estimate exceeds H1 request headroom. Paid H2 requires explicit H2 budget authorization or explicit approval to cap the work within the remaining authorized headroom. The 12-task B-live plus leading-H comparison is roughly 58 requests at H1 rates. A 75-request campaign cap would leave 14 of the 89 as contingency where authorized. Hard request, per-call reservation and dollar ceilings apply even if a run remains incomplete.

| Elapsed | Work and cutoff |
|---|---|
| 0–1 h | Sign criteria, seed/subset order, supported grammars, exact-byte scorer, ledger and fallback. Use H1 and synthetic fixtures to check guard reconstruction, C+ isolation, the Strict fallback and Monday routing template. |
| 1–2 h | Implement and smoke the two checks with forced timeout, unsupported grammar, disagreement, binding and resume cases. Freeze the rules before H2 access. Drop expansion if it misses the hour-2 cutoff. |
| 2–3 h | Start the 43 first-seed probes in one GPU lane. Record route checkpoints, hashes and abort reasons. |
| 3–4 h | Finish the 20 second-seed probes and eligible secondary samples, seal routes and score offline. At the broad 90 s cap, 63 probes take up to 94.5 min, plus up to 15.75 min of secondary model time before host overhead. Use checkpoints and record incomplete cells if the window runs out. |
| 4–5 h | With paid authority, run B-live on the fixed subset and reconstruct its shadow. Rank from sealed probe decisions and matched bills. Start the leading eligible H on the same tasks. Use the single GPU lane for H and honor the campaign caps. |
| 5–6 h | Finish live cells and scoring where time and budget allow. Reconcile receipts, shadow bytes, paired outcomes, costs and quantiles. Freeze the selection decision at hour 6. Incomplete or unauthorized paid work leaves new policies unqualified. |
| 6–7 h | **Protected independent audit.** Reproduce claims from sealed evidence, verify baseline and judge hashes, route/scorer separation, cap behavior, candidate identity, C+ wire isolation and halt/resume. Audit the fallback too. |
| 7–8 h | **Protected synthetic dry-run and freeze.** Exercise all 240 assignments with synthetic IDs, both ledgers and forced resume/refusal cases. Hand off the signed H disposition, C+ and Monday execution bindings or the explicit no-go and remaining blockers. Monday task data and plan authoring stay sealed until authorized launch. |
