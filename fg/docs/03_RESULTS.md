# F and G: results of the overnight development study (2026-12-01/02)

**Status:** development evidence on **selected** states, with single local samples and single frontier draws. These are
not significance claims, not population pass@1, and not a head-to-head comparison with B. All live results use
**host-live C** as the reference (plan amendment A1), and every arm is paired with the live C run of the same
(task, seed). Pairing is checked per run by `fg.analyze_fg`, which compares the full judged trigger hash and the
response prefix. It was verified more strictly by the independent Codex audit (§8): all 24 primary F runs and all 38
primary G runs match live C on the full judged hash and on the request and model-message bytes through the trigger
call, and all 8 silent F runs match live C's full message sequence and final submission.

## Headline (one page)

**G, feedback-conditioned replanning: promising. On these states, the evidence points to the concrete recipe rather than the failure feedback as the main ingredient (single draws; not established).**

* On 8 selected C-failure states (7 hard; live C 0/8), one frontier message at C's first qualifying public failure
  passed **5/8 (G-replan)**, **5/8 (G-refresh, no feedback)** and **6/8 (G-diagnosis)**, against **1/8** for a
  matched content-free checkpoint.
* A content-free loop-breaker probe passed 1/8.
* G-replan failed 1 of 3 states that live C recovered by itself (the sham failed none).
* On 3 further seeds of the same tasks, G-replan passed 2/2 and the replayed refresh 2/3. On abc398_g, replan beat
  the blind refresh on both seeds: the one seed-replicated sign of feedback grounding.
* All 19 recipe reviews chose RETAIN.
* **Recipe upfront.** Delivering the refresh recipe at turn 0 instead (probe C-R0) passed 4/8, on the first program
  (7/11 including 3 extension seeds, and 2/2 C-passing states kept).
  On these single-draw states, then, most of the effect is consistent with a *more concrete, transcribable recipe*,
  which can be given upfront, rather than with failure feedback.
* **Cost:** about $0.013 per triggered call. Projected at about $0.006 per attempt amortized, that is roughly 60% of
  official B's API cost (a hypothetical estimate).

**F, contract-guided verification: a real but narrow mechanism, not cost-competitive as specified.**

* The fixed gate detected 8/13 of official C's solvable public-pass/hidden-fail candidates offline (the labelled
  oracle 11/13), with zero alerts on 32 hidden-passing candidates.
* Live, on 8 host states where property fires (5 primary plus 3 on extra seeds): F-property passed **1/8** (plus 2
  partial gains), the labelled F-oracle **3/9**, and sham and stress 0/8. F-property had no regressions, and there
  were no live false alarms on 5 safety states. Gemini's delivery-policy v2 fix changed no outcome on its 3 paired
  states.
* The agent did reproduce witnesses; conversion was rare, and it did not repeat across seeds (abc397_b converted at
  seed 2109, not at 2113).
* An upfront bank costs about 3× a C plan, which makes F dearer per attempt than B even when amortized.

**Methodological findings.**

* **Official C does not reproduce on this host** (Ollama 0.40.17 → 0.40.19; same model digest; self-determinism
  holds). Every arm is therefore paired with live host C.
* **Two official tasks are judge artifacts**, and they account for all 6 of B's official failures.

**Recommendation.**

* Take the G family **and an upfront "C2" (plan + recipe refinement)** into a fresh, multi-seed formal benchmark,
  with sham, regression and cost reporting.
* Drop upfront F-property as a primary arm. If verification stays, use a lazy, labelled F-oracle or a G+F safety
  net (H, future work).

## 1. What changed from the brief, and why it matters

1. **Official C trajectories do not reproduce on this host (A1).**
   * The project Ollama is now 0.40.19; the official study used 0.40.17, with the same model digest. The first request
     is byte-identical, yet the reply diverges at character 862, and all 5 det1 reruns end differently from official
     C.
   * Self-determinism holds: fresh-load replays are identical, and full multi-call reruns are identical (20/20
     responses).
   * So the C arm is **live host C**, and states were re-selected from a live C census using the frozen selection
     rules (A1, A4, A5). Official outcomes were used only to nominate candidates.
2. **Two official tasks are judge artifacts (found by Gemini, verified).**
   * abc388_d: the judge keeps 1 MiB of stdout per case, so valid N=5·10^5 outputs score WA.
   * abc392_f: two hidden inputs violate the statement's own constraint `1 ≤ Pᵢ ≤ i` (found by the Codex audit), and
     every one of the 15 official A–E runs got 2 RE, **including all 3 B runs**.
   * **All 6 of B's official failures are these two tasks.** They are excluded from F/G rescue denominators.
3. **G prompts v2 before any G run (A2).** After the Codex design audit, five sections became **one transcribable
   recipe**, with the decision rendered by the harness as a single instruction line.
4. **API budget.** 40 requests and $10 conservative, enforced by a new fail-closed ledger. There was not enough
   budget for a fresh test5 pilot, which would need a plan, a bank and G calls per new task, so this is a
   development result only.

## 2. Condition F: planning with contract-guided verification

### 2.1 Offline detection (Gemini; official C public-pass candidates; statement-only Codex-prior banks)

| Gate mode | Solvable PPHF detected (n=13) | False alarms on hidden-passing C (n=32) | Median gate wall s |
| --- | ---: | ---: | ---: |
| stress (control) | 4/13 | 0/32 | 2.2 |
| **property (F primary)** | **8/13** | **0/32** | 8.3 |
| sham (control; fires when property fires) | 8/13 (parity 45/45) | 0/32 | 8.1 |
| oracle (labelled bounded brute-force variant) | 11/13 | 0/32 | 2.2 |

**Fixes validated offline:**

* judge-calibrated limits (6.0 s soft, 6.9 s hard; near-limit results logged, not delivered);
* in-sandbox stress, which recovered abc375_c's dropped 3000×3000 cases;
* stderr and exit code in RE reports;
* a neutral provenance note with the POST rule and a reproduction file.

**API vs Codex-prior banks.** API banks cost $0.030 per task on average (9 authored). In the lead's interactive
offline screens of 6 host candidates (abc394_f@2108, abc397_b@2109, abc387_f@2110, abc391_d@2108, arc191_d@2109,
plus arc191_a with an API bank only), the two bank sources gave the same fire or silent verdict for property and
oracle. Only the last screen (arc191_d) survives as a saved report (`reports/f-screen-*.json`); the others are
recorded in the session transcript and the lab notes. This is not a systematic provider-parity test.

### 2.2 Live F on host-C PPHF states (API banks; single draws)

**State equivalence:** every F arm's trigger candidate equals live C's first public pass, and the responses diverge
only after the gate's first note (`reports/analysis-f1.json`, `analysis-f2.json`). Silent F-stress runs reproduce
live C.

| State (host) | live C | F-property | F-stress | F-sham | F-oracle (labelled) |
| --- | --- | --- | --- | --- | --- |
| abc391_d@2109 | 30/40 | 30/40 | 30/40 (silent) | 30/40 | 30/40 |
| abc394_f@2108 | 34/40 | 38/40 | 34/40 (silent) | 34/40 | 34/40 |
| abc394_f@2110 | 36/40 | 36/40 | 36/40 (silent) | 36/40 | **PASS** |
| abc397_b@2109 | 8/40 | **PASS** | 8/40 (silent) | 8/40 | **PASS** |
| abc398_g@2110 | 30/40 | 30/40 | 30/40 (silent) | 30/40 | 31/40 |
| arc191_d@2109 (oracle-only) | 37/40 | (offline silent; not run live) | – | – | 37/40 |
| *Safety:* abc387_f@2110, abc391_d@2108, arc191_a@2108 | PASS ×3 | PASS ×3 (silent) | – | – | – |

**Summary over the 5 solvable host PPHF states where property fires:**

| Arm | Rescues | Partial gain | Regressions |
| --- | --- | --- | --- |
| F-property | 1/5 | +4 cases on abc394_f@2108 | 0 |
| F-sham | 0/5 | – | – |
| F-stress | 0/5 (silent) | – | – |
| F-oracle (labelled) | 2/6 | – | – |

* **Safety:** 3/3 kept. There were zero observed alerts in 3 live safety runs and in 32 offline hidden-passing C
  candidates.
* **Not detected:** abc388_d and abc392_f (judge artifacts; excluded).
* **Gate wall time** (excluded from the local clock): median 11 s for property.

### 2.3 F extension on extra local seeds (A8) and delivery policy v2 (A9)

This is reported separately and not pooled. It uses the same API banks (one per task, reused across seeds as F
specifies) and live C at seeds 2111–2113. The property screen fired on 3 of the 4 new PPHF states; abc394_f@2113
(38/40) was silent. Trigger and prefix equivalence held for all 20 runs.

| State | live C | F-property | F-property-v2 | F-sham | F-sham-v2 | F-stress | F-oracle (labelled) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| abc391_d@2111 | 30/40 | 30/40 | 30/40 | 30/40 | 30/40 | 30/40 (silent) | 25/40 |
| abc394_f@2111 | 34/40 | 37/40 | 37/40 | 34/40 | 34/40 | 34/40 (silent) | 38/40 |
| abc397_b@2113 | 8/40 | 8/40 | 8/40 | 8/40 | 8/40 | 8/40 (silent) | **PASS** |
| *Safety:* abc391_d@2113, abc397_b@2112 | PASS ×2 | PASS ×2 (silent) | – | – | – | – | – |

**Reading.**

* **F-property** rescued 0/3, with partial +3 on abc394_f. On abc397_b@2113 the same POST-3 witness (the class of
  defect it converted at seed 2109) did not convert, so conversion varies with the local trajectory.
* **Delivery policy v2 made no outcome difference** on these 3 states. Its notes and cap behaviour differed from v1's,
  but every hidden outcome is identical.
* **F-oracle** rescued 1/3 and lowered abc391_d by 5 cases (a 12-repeat loop to the action limit).
* **Cumulative F over all 8 property-firing states** (primary plus extension; single draws):

  | Arm | Rescues | Partial gains | Regressions |
  | --- | --- | --- | --- |
  | F-property | **1/8** | 2 | 0 |
  | F-oracle (labelled) | **3/9** | – | 1 |
  | F-sham | 0/8 | – | – |
  | F-stress | 0/8 (silent) | – | – |

  **F-safety:** 5/5 kept, with no live alert.

### 2.4 F process (Gemini's independent analysis, `agent_reports/2026-12-02_gemini_F_live_process_analysis.md`)

* **Uptake was observed.** No delivered note was followed by a wholesale rewrite. In the 5 runs with a real logic
  change, the agent reproduced the witness (via `/workspace/.verify/caseN.in` or inline) and traced it in prose
  before a targeted fix. In the prior D2 study, the agent almost never ran the counterexample.
* **Conversion was the observed limit.** In 3 of 4 F-property non-conversions, the final submission still fails the
  gate's own witness. The one rescue (abc397_b: `o` gives 2) was a local defect.
* **v1 delivery sequences that motivated A9 (observed, not causal claims):**
  * a cached same-hash reminder consumed one of the 3 deliveries before a third distinct candidate was submitted
    unchecked (abc391_d@2109);
  * after a "cached result" note, the agent ran `sha256sum` and submitted (abc394_f@2110);
  * after the cap, a bare public pass was followed by 12–13 identical re-tests (abc398_g@2110 property, abc391_d@2109
    oracle).
* **Oracle versus property.** Both arms reached their first note at the same trigger position. Their gate times,
  witnesses and feedback differed: the oracle shows an expected output and often a smaller witness. The oracle is a
  statement-authored, bounded, small-input brute-force oracle, must be labelled as such, and leaves pure contract
  verification.

## 3. Condition G: feedback-conditioned replanning

### 3.1 Matched results (API, `gpt-6.2-sol` effort medium; single draws; live host C)

**State equivalence:** all 38 G runs have a trigger candidate identical to live C's first qualifying failure, and
their responses diverge only after the G message. All 38 were delivered, with 0 provider errors and 0 invalid
artifacts.

| State (host; selection A1/A5) | live C | G-replan | G-refresh | G-diagnosis | G-sham |
| --- | --- | --- | --- | --- | --- |
| abc389_g@2108 (hard) | 0/40 | 9/40 | 0/40 | 9/40 | 0/40 |
| abc394_e@2109 (hard) | 14/40 | 14/40 | **PASS** | **PASS** | **PASS** |
| abc398_g@2108 (hard) | 31/40 | **PASS** | 38/40 | **PASS** | 23/40 |
| abc399_b@2108 (easy) | 5/40 | **PASS** | **PASS** | **PASS** | 5/40 |
| arc190_d@2108 (hard) | 3/40 | **PASS** | **PASS** | **PASS** | 3/40 |
| arc192_e@2108 (hard) | 3/40 | **PASS** | **PASS** | **PASS** | 3/40 |
| arc194_c@2108 (hard) | 24/40 | 24/40 | 24/40 | 12/40 | 24/40 |
| arc196_a@2110 (hard) | 0/40 | **PASS** | **PASS** | **PASS** | 25/40 |
| **G-fail rescues** | **0/8** | **5/8** | **5/8** | **6/8** | **1/8** |
| *Safety:* abc393_f@2109 | PASS | PASS | – | – | PASS |
| *Safety:* abc397_b@2108 | PASS | **8/40 (regression)** | – | – | PASS |
| *Safety:* abc399_b@2109 | PASS | PASS | – | – | PASS |

**Process:**

* **Decisions:** all 19 recipe reviews (11 replan, 8 refresh) chose RETAIN, so REVISE and REPLACE remain untested.
  On these states the reviewers judged the frozen C plans sound and the failures to be implementation bugs.
* **Length and wait** (medians): replan 339 words and 10 s; refresh 340 words and 15 s; diagnosis 216 words and 8 s;
  the sham is a fixed 72-word checkpoint. The diagnosis arm under-used its word target, a residual difference.
* **Cost:** $0.150 for 11 replan calls, $0.098 for 8 refresh calls and $0.099 for 8 diagnosis calls; about $0.012 to
  $0.014 per call.

### 3.1b G extension: other seeds of the same tasks (A10; reported separately, not pooled)

Live C fails all three states. G-refresh is a **replay** of the task's own statement- and plan-bound artifact,
reused across seeds as G-refresh specifies. G-replan used the last 2 API requests.

| State | live C | G-replan | G-refresh (replayed) | G-sham | C-R0 |
| --- | --- | --- | --- | --- | --- |
| abc398_g@2109 | 32/40 | **PASS** | 37/40 | 30/40 | **PASS** |
| arc192_e@2110 | 0/40 | **PASS** | **PASS** | 2/40 | **PASS** |
| arc192_e@2109 | 0/40 | – (no budget) | **PASS** | 0/40 | **PASS** |

* **abc398_g, two seeds.** On both seeds, G-replan passed while the blind refresh stalled just short (38/40 at 2108,
  37/40 at 2109). This is the one *seed-replicated* case where feedback grounding appears to matter; it is still a
  single task.
* **C-R0** passed all 3 extension states, and kept both C-passing states it was run on (abc399_b@2109 and
  arc196_a@2108, both PASS). That is n=2, an existence check rather than a safety estimate.



### 3.2 What the G evidence shows (and does not)

* **H-G1 (consistent with these single draws).** With one frontier message at C's first qualifying failure,
  G-replan passed 5/8 of these selected C-failure states (7 of them hard). Live C passed 0/8, and a matched,
  content-free checkpoint at the same moment passed 1/8.
  * The sham's exits were an identical-rewrite loop to the action limit (abc399_b: the agent stated the correct fix
    in prose and re-emitted the same program 12 times), repair-limit exits, and one pass (abc394_e).
* **H-G2 (feedback grounding beats another planning dose) is not supported at n=8.** G-refresh, which saw the
  statement and plan only, also passed 5/8, on a different set of states. These are case observations:
  * on abc398_g, the replan named program-specific bugs, while the refresh flagged a different step and reached
    38/40;
  * on abc394_e, the refresh passed and the replan did not.

  With single draws, per-state differences cannot be separated from trajectory noise.
* **H-G3 (explicit plan revision beats evidence-grounded diagnosis) is not supported.** G-diagnosis passed 6/8 with
  shorter messages. On arc194_c its partial credit fell from 24 to 12.
* **Safety.** G-replan failed 1 of 3 states where live C recovered by itself (abc397_b@2108). The recipe was correct
  (hand-checked on two inputs). The agent implemented it wrongly twice, then wrote its own algorithm, which passes
  public and fails hidden (8/40). The sham failed none of the 3.
* **Limits.** On abc389_g and arc194_c, the agent did not complete the repair in these runs, even after a specific
  diagnosis. This matches the prior E2 evidence on algorithmically heavy repairs.
* **Interpretation.** In these single-draw observations, the three frontier arms passed 5–6/8 and the sham 1/8.
  They do not show that feedback conditioning or the RETAIN/REVISE/REPLACE framing is the active ingredient.
  C-R0 (§4) delivers a refresh recipe upfront instead. It changes both timing and message composition, so it is a
  probe rather than a clean decomposition.

## 4. Exploratory probes (labelled; zero or minimal API; not F or G conditions)

All probes ran on the same 8 frozen G-fail states, with live C as the reference (0/8).

| Probe | What it changes | Rescues | Other movements |
| --- | --- | --- | --- |
| **C+LB** (`lb-v1`, Gemini) | content-free loop-breaker note after an identical response or a rewrite to an already-failed program (≤3 notes; prefix = C until the first) | **1/8** (arc196_a) | abc398_g 31 → 39; abc394_e 14 → 0; silent on arc192_e (no loop) |
| **C-R0** (recipe upfront) | plan-v1 plus the cached, statement- and plan-bound G-refresh-v2 recipe at turn 0 (a changed trajectory from the start) | **4/8** (abc399_b, arc190_d, arc192_e, arc196_a), each on the first program (3 actions, 12–24 s) | abc398_g 31 → 37; abc394_e 14 → 4; arc194_c 24 → 5; abc389_g 0 |
| **C-R0 safety** (A10; C-passing seeds of the G tasks) | the same recipe-upfront treatment on states where live C passes | – | abc399_b@2109 PASS, arc196_a@2108 PASS (2/2 kept; n=2) |
| **Repeat draw** (A4, pre-declared on abc399_b@2108) | a fresh API draw for G-replan and G-refresh | both PASS again | consistent with the first draws on this easy state; it says nothing about harder states |

**Reading.**

* **C+LB.** Breaking identical-rewrite loops without content recovers about 1/8 states, against 5–6/8 for the
  frontier-content arms. So loop-breaking alone does not account for G. On arc192_e there were no loops, yet every
  frontier arm passed.
* **C-R0.** The mid-run G-refresh passed 5/8, and C-R0 passes 4 of those 5 states with the same recipe given upfront, before any failure. Only abc394_e passed under mid-run refresh and not upfront; C-R0 also lowered partial credit on two states. So on these states most of the G-family effect looks attributable to *recipe concreteness*, which can be supplied upfront at amortized cost, rather than to failure feedback or timing. Caveats: these are single draws on selected C-failure states. C-R0 changes every trajectory from turn 0, so its behaviour on C-passing tasks (safety) is unmeasured. It needs two upfront statement-only calls per task.

## 5. Economics (token-derived USD; not invoices)

### 5.1 Actual spend tonight (`api-ledger-fg.json`)

The full ledger reconciliation is in §7.

* **F banks:** 9 statement-only `D2_BUNDLE_V1` authorings at $0.0302 each on average (9 API requests). Each bank is
  reused across seeds.
* **G calls:** 11 replan at $0.0137 each on average; 8 refresh at $0.0123; 8 diagnosis at $0.0124.
* **C plans:** the official `plan-v1` artifacts, reused (counted as $0.0095 per task on average; no new spend).

### 5.2 Per attempt on the selected states (`fg.economics`)

* **Cold** means one attempt pays the whole upfront artifact. **Amortized** shares upfront artifacts across the 3
  official seeds.
* These states are hard-dominated, so their plans cost more than the official average.

The wall-time column is net: total wall time minus the excluded frontier wait and gate time. Add the last two
columns back for gross end-to-end time.

| Arm | Cold $/attempt | Amortized $/attempt | Median net wall s | Median frontier wait s | Median gate s |
| --- | ---: | ---: | ---: | ---: | ---: |
| C (live, selected states) | 0.0152 | 0.0051 | 59.0 | – | – |
| G-replan | 0.0281 | 0.0185 | 44.8 | 10.3 | – |
| G-refresh | 0.0296 | 0.0180 | 60.8 | 14.8 | – |
| G-diagnosis | 0.0297 | 0.0181 | 61.5 | 8.0 | – |
| G-sham | 0.0144 | 0.0048 | 121.3 | – | – |
| F-property | 0.0456 | 0.0152 | 82.0 | – | 11.4 |
| F-oracle | 0.0553 | 0.0184 | 155.3 | – | 3.9 |

### 5.3 Hypothetical population projection

These figures are **hypothetical arithmetic, not results**. They apply tonight's unit costs to the official C trigger
frequencies on `final-main`.

* **C** (official): $0.0095 per task, so $0.0032 per attempt amortized and $0.0095 cold.
* **G-replan:** C plus one call ($0.0137) on the 39/180 = 21.7% of C attempts that reach a qualifying public failure.
  That gives **$0.0062 per attempt amortized** (60% of official B's $0.0103) and **$0.0125 cold** (121% of B).
* **F-property** (upfront bank): C plus $0.0302 per task. That gives **$0.0133 per attempt amortized** (129% of B)
  and **$0.0397 cold** (385% of B).
  * Lazy authoring (author only at a task's first public pass) would still have authored banks on 54/60
    `final-main` tasks, so it saves little.
  * Skipping easy tasks (official C passed 60/60 on easy) would remove a third of bank cost.
* **Accuracy context** (historical, a different cohort, not matched):
  * Official B passed 174/180, or 174/174 after excluding the two judge-artifact tasks, at a median of 12 s cold.
  * Official C passed 129/180.
  * Tonight's F and G numbers come from selected states and are not comparable population rates.

## 6. Assessment and recommendations

### 6.1 G: the stronger candidate

**Observed.**

* On 8 selected C-failure states (7 hard), the frontier arms passed 5–6/8, live C 0/8 and the sham 1/8.
* On 3 states where C self-recovers, G-replan failed 1.
* The cost is about $0.013 per triggered attempt. Frontier waits were about 8–15 s, excluded from the local clock.

**Mechanism.**

* What these data support is "a concrete frontier recipe or diagnosis at the moment of failure".
* Grounding and explicit replanning are not separated from a plan refresh at n=8, and all 19 recipe reviews chose
  RETAIN.
* The bottlenecks are: local implementation capacity for algorithmic repairs (abc389_g, arc194_c); derailing a run
  that would have self-recovered (abc397_b@2108); and identical-rewrite loops in the non-content arms.

**Versus C and B.**

* G keeps C's upfront plan and adds a per-failure call only on the roughly 22% of C attempts that fail public. The
  hypothetical projection is about $0.006 per attempt amortized, against official B's $0.0103.
* Whether G's rescue rate holds outside a selected, hard-dominated failure cohort is unknown. So is its net effect
  after regressions on C's self-recovering runs.
* **A formal benchmark is warranted**, and it must include the upfront alternative suggested by C-R0 ("C2": plan-v1 plus a statement-only recipe refinement). On these states C2 matched most of G's rescues at first-program latency. If C2 holds on fresh tasks *and* on C-passing tasks, it is the cheaper and faster design, and G's distinctive value would reduce to the residual failures C2 does not prevent.

### 6.2 F: a real but narrow mechanism; not cost-competitive as specified

**Observed.**

* Detection is good offline (8/13 property, 11/13 oracle; 0/32 false alarms).
* Uptake was observed live: the agent reproduces witnesses. Conversion was rare: property rescued 1/8 states in
  total (primary plus extension), the labelled oracle 3/9, and sham and stress 0.
* F-property had no regressions, and there were no live false alarms (5/5 safety).
* The v2 delivery fix did not change outcomes on its 3 paired states.

**Structural limits.**

* F can act only on public-pass/hidden-fail states (13/180 solvable in official C).
* One bank per task costs about 3.2× a C plan, which makes upfront F dearer than B per attempt, even amortized.
* The oracle variant converts better, but it is a bounded brute-force solver for small inputs and must be labelled.

**Recommendation.**

* Do not run upfront F-property as a primary arm in the next formal benchmark.
* If verification is kept, use a lazy, labelled F-oracle on medium and hard tasks only, with the v2 delivery policy
  and the sham control. Or use it as a safety net inside a combined G+F policy ("H", future work). Notably, the one
  G-replan regression (abc397_b@2108) is exactly the defect F's gate witnesses.

### 6.3 Next formal benchmark (proposal)

* **Tasks.** Fresh test5 tasks: about 40, stratified 13 easy, 13 medium, 14 hard. Exclude the val16 tasks and every
  consumed task. Use exact-output tasks only, and pre-screen against judge artifacts (output size against the 1 MiB
  cap; input validity).
* **Host.** Pin the Ollama build, run a determinism check first, and run every arm live (no imputation).
* **Arms:**
  * A;
  * C (`plan-v1`);
  * **C2** (plan-v1 plus a statement-only recipe refinement upfront; from the C-R0 probe);
  * G-replan, G-diagnosis and G-refresh (all API, strict trigger);
  * G-sham;
  * optionally C2+G (G on C2's failures, an "H-lite").
  * B as the matched reference.
  * Optional: F-oracle-lazy (labelled).
* **Analysis.** Paired by (task, seed) against C, with Holm correction over the G arms. Report rescues **and
  regressions** (C-passing attempts that trigger), trigger rates, costs (cold and amortized) and latency.
* **Budget.** About 40 plans, about 3 × 26 G calls (assuming 22% of 120 C attempts trigger) and B at about 3.2 calls
  per attempt. That is roughly 450 requests and about $6–8 token-derived.

<!-- ASSESSMENT_PROBES -->

## 7. Provenance, integrity and incidents

**Agents** (all via T3; T3 and both providers connected all night):

| Agent | Contribution |
| --- | --- |
| Claude Opus 5.5 (lead) | Design and plan (A1–A9); shared runner; G (prompts v1 → v2, controller, providers, cache); fail-closed ledger; cohort and host-state selection; F API bank authoring and compile wrapper; C-R0 probe; queue and ops; determinism investigation; all GPU coordination; analysis and these documents |
| Gemini 4 Neon (Antigravity), 4 tasks | **(1)** the F gate `fg/f_verify.py` (four D2 fixes, in-sandbox stress, witness ranking and shrinking, cap and cache, error containment), the offline harness and the official-C detection table, the lean prompt, design notes, and the **judge-artifact forensics** (abc388_d, abc392_f) and the `bytearray` bank bug; **(2)** the `lb-v1` loop-breaker probe, plus the recommendation that led to C-R0; **(3)** an independent live F process analysis, which corrected the lead's notes; **(4)** F delivery policy v2 |
| Codex `gpt-6.2-sol`, 2 checkpoints | **(1)** a pre-results design audit: it found the host-determinism blocker independently, a ledger NaN path, exact-trigger pairing, resume and verdict binding, container-lifetime asymmetry, and recommended a single recipe (A2); **(2)** the final integrity and claims audit (§8) |

* **Frontier isolation:** every experimental frontier artifact came from the paid API (`gpt-6.2-sol`, effort medium)
  with a statement-only or public-evidence packet. No Codex replay was used for experimental artifacts. Research
  agents never wrote text that reached a local agent.
* **API ledger** (reconciled by the Codex audit request by request):
  * Before the repeat draws: **36 completed requests**, with 0 failed, 0 pending, 0 retries and no duplicates, all
    served by `gpt-6.2-sol`.
    * 11 G-replan ($0.150406), 8 G-refresh ($0.097952), 8 G-diagnosis ($0.098894) and 9 F bundles ($0.272056).
    * Total $0.619308 standard and $3.715848 conservative. The highest pre-send conservative exposure was $4.07,
      against hard caps of 40 requests and $10.
  * **Final ledger:** 40/40 requests, all completed (+2 A4 repeat draws, +2 A10 G-replan). Totals are $0.661
    standard and $3.96 conservative; the request cap was reached exactly and never exceeded.
* **Integrity.**
  * The 12 named files in `ops-logs/integrity-before.sha256` match: the final-study report and runs.csv, both
    ledgers, and the enhanced-de-v2 reports. This was re-checked at 01:15 and at the end, and independently by Codex.
  * The copied judge and bundle trees match the originals file for file.
  * The synthetic `final-main-runs-tree` line is the sha256 of `sha256sum` over every official
    `runs/final-main/**/{result.json,submission.py}`, sorted by path. The command is in `README.md`.
  * The original checkout is clean at `7a86e53`. All new code is under `fg/`, and the frozen files are verified on
    every attempt.
* **Incidents:**
  1. The queue worker selected a held batch file before I moved it (23:16). The batch failed at once, with no run and
     no API call.
  2. A ledger lock leak, found by a unit test before any paid call.
  3. The arc191_d API bank failed calibration because `bytearray` was missing from the compile-time builtins. It was
     recompiled at $0.
  4. No Ollama or Docker outage occurred; the queue worker's keep-alive never had to restart Ollama.
* **Deviations (all disclosed in `00_PLAN.md`):**
  * live host C instead of official C (A1);
  * the G v2 prompts (A2);
  * the frozen G cohort with an extension pool (A5);
  * extra local seeds 2111–2113 for the F extension (A8);
  * F delivery policy v2 (A9);
  * longer sandbox lifetimes for armed runs (container only);
  * an outer timeout of 1,100 s.

## 8. Independent audits (Codex `gpt-6.2-sol`, two checkpoints)

* **Design audit (23:15, before any F or G result).**
  * It found the host-determinism blocker independently.
  * It also found a ledger NaN path, a pairing rule ("trigger hash anywhere in official C"), unchecked resume and
    verdict reuse, a container-lifetime asymmetry and a missing judged-hash requirement.
  * It recommended delivering one recipe instead of five sections.
  * All of these were fixed or disclosed (A1, A2, ledger and runner commits) before the first G call.
* **Final audit (02:15–02:25, after the primary results).**
  * It independently verified all 62 primary F/G runs against live C: full judged trigger hash, plus request and
    model-message bytes through the trigger call; silent F runs matched C's full message sequence and submission.
  * It reproduced the table values from the eval JSONs and reconciled the ledger request by request.
  * It confirmed both judge-artifact exclusions, found no leakage in the inspected packets, notes and cache, and
    confirmed that the clock suspension works as intended.
  * Its corrections were applied:
    * the spend wording;
    * F pairing on the full hash;
    * net-of-wait wall times;
    * the A5 timestamp;
    * a qualified bank-agreement claim;
    * a documented integrity-hash method;
    * claim wording throughout.
  * Its verdict: the results "establish observed repairs and a safety failure. Feedback grounding, timing, plan
    revision, and population-level benefit remain unresolved."

## 9. Open issues, incomplete phases and restart notes

* **No fresh outcome-blind pilot.** The API budget (40 requests) could not cover new plans, banks and G calls for new
  tasks. Every live result here comes from development states selected on host-C outcomes.
* **Single draws.** Each (state, arm) is one local trajectory and one frontier draw. The only repeat draw was on an
  easy state, which is uninformative about variance on hard states.
* **Untested parts of G.** REVISE and REPLACE (all 19 reviews chose RETAIN); expanded triggers; a second revision.
* **Untested safety.** C-R0's safety on C-passing tasks is unmeasured. The F-v2 delivery policy has only the small
  A9 comparison in §2.3.
* **Missing matched arms.** A was not run on this host, so the interface probe (C+LB) has no matched A arm. B was not
  rerun, so B figures are historical context only.
* **Known code limitations.**
  * The analyzer's F trigger-call count uses the first `[Verification check` user message. Codex recommends
    recording the model-call index at each trigger in the runner; the stricter Codex check passed on all runs.
  * The `property` gate spawns one worker per case (about 8 s per fresh check). Gemini notes that batching would cut
    this to about 2.5 s.
  * `enhanced_de/d2_contract.py` still lacks `bytearray`; `fg/compile_bank.py` is the aligned compiler.
* **Restart:** see `fg/README.md`, "Restart checklist".
