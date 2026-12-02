# F and G: results of the overnight development study (2026-12-01/02)

**Status:** development evidence on **selected** states, with single local samples and single frontier draws. These are
not significance claims, not population pass@1, and not a head-to-head comparison with B. All live results use
**host-live C** as the reference (plan amendment A1), and every arm is paired with the live C run of the same
(task, seed). The trigger-candidate hash and the response prefix are checked per run.

<!-- G_HEADLINE -->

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
   * abc392_f: 2 RE in 15/15 official runs across A–E, **including all 3 B runs**.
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

API banks (8 tasks, $0.030 each on average) agree with the Codex-prior banks on every host candidate screened.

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
| arc191_d@2109 (oracle-only) | 37/40 | (silent) | – | – | 37/40 |
| *Safety:* abc387_f@2110, abc391_d@2108, arc191_a@2108 | PASS ×3 | PASS ×3 (silent) | – | – | – |

**Summary over the 5 solvable host PPHF states where property fires:**

| Arm | Rescues | Partial gain | Regressions |
| --- | --- | --- | --- |
| F-property | 1/5 | +4 cases on abc394_f@2108 | 0 |
| F-sham | 0/5 | – | – |
| F-stress | 0/5 (silent) | – | – |
| F-oracle (labelled) | 2/6 | – | – |

* **Safety:** 3/3 kept, with no false alarm live or offline.
* **Not detected:** abc388_d and abc392_f (judge artifacts; excluded).
* **Gate wall time** (excluded from the local clock): median 11 s for property.

<!-- F_EXT -->

### 2.3 F process (Gemini's independent analysis, `agent_reports/2026-12-02_gemini_F_live_process_analysis.md`)

* **Uptake is real.** No delivered note led to a wholesale rewrite. All 5 real logic improvements came from the agent
  reproducing the witness (`/workspace/.verify/caseN.in`) and tracing it in prose. The prior D2 agent almost never ran
  the counterexample.
* **Conversion is the limit.** 3 of 4 F-property non-conversions still fail the gate's own witness at the end. The
  agent fixes local, one-line defects (abc397_b: `o` gives 2) but not algorithmic ones.
* **v1 delivery defects** led to plan amendment A9 and delivery policy v2:
  * cached reminders consumed the cap;
  * the word "cached" was read as a stale verifier;
  * a silent cap mimicked a bare pass, which triggered re-test loops.
* **Oracle versus property.** The timing is identical; the oracle's extra rescues come from expected-output clarity
  and smaller witnesses. It is a statement-authored, bounded, small-input brute-force oracle and must be labelled as
  such: it leaves pure contract verification.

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

* **Decisions:** 11/11 G-replan and 8/8 G-refresh decisions were RETAIN. The frozen C plans were sound, and the
  failures were implementation bugs, so REVISE and REPLACE were never exercised.
* **Length and wait** (medians): replan 339 words and 10 s; refresh 340 words and 15 s; diagnosis 216 words and 8 s;
  the sham is a fixed 72-word checkpoint. The diagnosis arm under-used its word target, a residual difference.
* **Cost:** $0.150 for 11 replan calls, $0.098 for 8 refresh calls and $0.099 for 8 diagnosis calls; about $0.012 to
  $0.014 per call.

### 3.2 What the G evidence shows (and does not)

* **H-G1 (supported on this development cohort).** A frontier message at C's first qualifying failure rescues most
  of these C failures: G-replan 5/8, against 0/8 for live C and 1/8 for a matched, content-free checkpoint at the
  same moment. The sham fails mainly through identical-rewrite loops. In abc399_b, the agent stated the correct fix
  in prose and re-emitted the same program 12 times.
* **H-G2 (feedback grounding beats another planning dose) is not supported at n=8.** G-refresh, which saw the
  statement and plan only, also rescued 5/8 states, though not the same ones. Grounding visibly mattered on abc398_g:
  the replan localized program-specific bugs, while the blind refresh flagged a different step and reached 38/40. It
  visibly did not matter on abc394_e, which the refresh passed and the replan did not. With single draws, these
  per-state differences are not separable from local-trajectory noise.
* **H-G3 (explicit plan revision beats evidence-grounded diagnosis) is not supported.** G-diagnosis rescued 6/8,
  despite shorter messages. Its one regression in partial credit was arc194_c, 24 → 12.
* **Safety.** G-replan lost 1 of 3 C-recovering states (abc397_b@2108). The guidance was correct (hand-checked), but
  the agent implemented it wrongly twice, then wrote its own algorithm, which passes public and fails hidden 8/40.
  The sham lost none. An early intervention can derail a run that would have self-recovered.
* **Limits.** Where the repair is algorithmically heavy (abc389_g, arc194_c), the 9B agent cannot implement it even
  from a correct diagnosis, which matches the prior E2 evidence.
* **Interpretation.** The robust effect is *a concrete second dose of frontier reasoning delivered at the failure
  point*. These data do not support a claim that feedback-conditioning specifically, or the RETAIN/REVISE/REPLACE
  framing, is the active ingredient. The C-R0 probe (§4) asks whether the same recipe works upfront.

<!-- PROBES -->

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

| Arm | Cold $/attempt | Amortized $/attempt | Median wall s (excl. frontier wait) | Median frontier wait s | Median gate s |
| --- | ---: | ---: | ---: | ---: | ---: |
| C (live, selected states) | 0.0152 | 0.0051 | 59 | – | – |
| G-replan | 0.0281 | 0.0185 | 57 | 10 | – |
| G-refresh | 0.0296 | 0.0180 | 74 | 15 | – |
| G-diagnosis | 0.0297 | 0.0181 | 70 | 8 | – |
| G-sham | 0.0144 | 0.0048 | 121 | – | – |
| F-property | 0.0456 | 0.0152 | 96 | – | 11 |
| F-oracle | 0.0553 | 0.0184 | 160 | – | 4 |

### 5.3 Hypothetical population projection

These figures are **hypothetical arithmetic, not results**. They apply tonight's unit costs to the official C trigger
frequencies on `final-main`.

* **C** (official): $0.0095 per task, so $0.0032 per attempt amortized and $0.0095 cold.
* **G-replan:** C plus one call ($0.0137) on the 39/180 = 21.7% of C attempts that reach a qualifying public failure.
  That gives **$0.0062 per attempt amortized** (60% of official B's $0.0103) and **$0.0125 cold** (121% of B).
* **F-property** (upfront bank): C plus $0.0302 per task. That gives **$0.0133 per attempt amortized** (129% of B)
  and **$0.0397 cold** (385% of B).
  * Lazy authoring (only after a first public pass) barely helps on `final-main`: 148/180 C runs pass public.
  * Skipping easy tasks (C is 100% on easy) would remove a third of bank cost.
* **Accuracy side:**
  * B solved every solvable `final-main` task (174/174 when the two judge-artifact tasks are excluded) at a median
    of 12 s end-to-end. Neither F nor G is near that.
  * G's candidate value is that its rescue rate on C's failure states (5–6/8 here, on a selected hard-dominated
    cohort) is large and its per-trigger cost small.
  * F's ceiling is bounded by C's solvable PPHF rate (13/180 officially) multiplied by its detection rate (8/13 for
    property, 11/13 for oracle) and its conversion rate (1/5 live for property).

<!-- ASSESSMENT -->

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
* **API ledger:** 38 requests in total, 0 failed and 0 retries, all served by `gpt-6.2-sol`:
  * 11 G-replan, 8 G-refresh, 8 G-diagnosis, 9 F bundles, plus 2 repeat-draw calls (A4).
  * $0.62 standard and about $3.7 conservative, against hard caps of 40 requests and $10.
* **Integrity:** `final-study` and `enhanced-de-v2-study` hashes are unchanged (`ops-logs/integrity-before.sha256`,
  re-checked at 01:15 and at the end). The original checkout is clean at `7a86e53`. All new code is under `fg/`; the
  frozen files are verified on every attempt.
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
