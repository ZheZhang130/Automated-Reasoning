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

<!-- G_SECTION -->

<!-- PROBES -->

<!-- ECONOMICS -->

<!-- ASSESSMENT -->
