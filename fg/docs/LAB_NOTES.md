# Lab notes (chronological, lead)

Times are local (EST), 2026-12-01 to 2026-12-02. Counts are single draws on selected development states; they are not
significance claims.

* **22:48** Session start. T3 is up: Antigravity (Gemini 4 Neon) and Codex (`gpt-6.2-sol`). Repo heads match the brief.
  Ollama 0.40.19 (previously 0.40.17); the model digest is unchanged.
* **23:05–23:18 det1 and det2.** The first Ollama request is byte-identical to the official run, and the reply diverges
  at character 862. Self-determinism holds on 0.40.19: 2/2 fresh-load replays were identical, and full multi-call runs
  were identical (20/20 and 4/4 responses). Plan amendment A1 makes live host C the C arm.
* **23:15 Codex design audit.** It found the same blocker independently. It also flagged: the ledger NaN path, pairing
  by exact trigger, the container lifetime, and a recommendation for one recipe rather than five sections (A2).
* **23:18–00:02 census.** 22 live C runs. Host-C outcomes often differ from official C. arc191_a@2108 and
  abc391_d@2108 now pass; abc399_b@2108 now fails (it was an official recovery).
* **23:30 F API banks.** 8 statement-only `D2_BUNDLE_V1` authorings cost $0.241 standard, about $0.030 per task. 7
  calibrated with every component enabled. arc191_d's module errored on every public input, so calibration disabled
  the whole bank (an artifact-quality failure, recorded).
* **F offline screen on host-C PPHF candidates:**
  * property fires on abc394_f@2108 (6 WA hidden) and abc397_b@2109 (32 WA hidden);
  * it is silent on abc388_d@2108 (2 WA), abc392_f@2108 (2 RE) and arc191_d@2109 (broken bank; the Codex bank's oracle
    alone fires);
  * there are 0 false alarms on 3 host safety passes;
  * the Codex-prior banks agree.
* **00:02–00:14 F1 (API banks).** State equivalence was verified for every run: the trigger hash equals live C's, and
  the responses diverge only after the trigger call.
  * **abc397_b@2109** (C 8/40): **F-property PASS 40/40**. F-oracle PASS. F-sham 8/40 (the agent re-checked once,
    then submitted). F-stress silent, so it equals C.
  * **abc394_f@2108** (C 34/40): F-property 38/40, a partial improvement but still a fail. The agent cat'ed the saved
    input, ran the reproduction command repeatedly and reasoned in prose until a candidate passed a fresh gate check.
    F-oracle 34 (action limit). F-sham 34 (submitted at once). F-stress silent (34).
  * **Safety:** abc387_f@2110, abc391_d@2108 and arc191_a@2108 were silent and all pass.
* **00:14 G1a, first G-replan (abc399_b@2108).** RETAIN. The diagnosis localized the bug (ranks printed in score order
  instead of input order); the recipe has 4 steps, 3 marked (FIX). The agent rewrote once, passed public 4/4 and
  submitted in 26 s; the call cost $0.009 and took 8.3 s. Live C on this state looped (13 identical consecutive
  responses) and failed hidden with 5/40.
  * **Caveat for the write-up:** on easy tasks the recipe approaches pseudocode-level prose. That is legal under the
    rules (no code), but the boundary between planning and dictation is thin, as it is for C's own numbered plan.
* **00:14–00:31 G1a** (abc399_b@2108 easy and arc192_e@2108 hard; live C fails both, 5/40 and 3/40). Prefix identity
  was verified for all 8 runs: the trigger hash equals live C's, and the responses diverge exactly at the trigger.
  * **G-replan:** PASS, PASS. Both RETAIN; both localized the bug and gave a transcribable recipe. The agent rewrote
    once, passed public and submitted. Calls cost $0.009 and $0.015.
  * **G-refresh** (no candidate or feedback): PASS, PASS. Both RETAIN; the restated recipe was concrete enough to fix
    the bug without seeing it.
  * **G-diagnosis:** PASS, PASS.
  * **G-sham:** 5/40 (an identical-rewrite loop: the agent *stated* the fix in prose but re-emitted the same program)
    and 3/40 (repair limit).
  * **Reading so far:** concrete frontier content at the failure point rescues, and a content-free checkpoint does not.
    Feedback grounding has shown no advantage over refresh yet (2/2 each).
* **00:35 Gemini reports F done** (`a289338`, merged as `89037cf`). It delivered the 4 D2 fixes and regression tests
  (19/19), in-sandbox stress (it recovered abc375_c's dropped 3000×3000 cases), witness ranking and shrinking, the
  delivery cap and cache, an offline harness, the `F-lean` prompt and design notes.
  * **Offline on official C public-pass candidates (Codex-prior banks):**
    * fixed F-property 8/13 solvable PPHF detected, 0/32 false alarms;
    * F-oracle 11/13, 0/32;
    * stress-only 4/13;
    * sham firing parity 45/45.
  * **Forensics (verified by the lead against `final-main/eval` and `judge.py:56`).** abc388_d and abc392_f are judge
    artifacts. The 1 MiB stdout cap turns abc388_d's valid N=5e5 output into WA, and abc392_f gives 2 RE in 15/15
    official runs across A–E, including B. **All 6 of B's official failures are these two tasks.** They are excluded
    from F/G rescue denominators and reported separately.
  * The arc191_d API bank failure was `bytearray` missing from the compile-time builtins. It was recompiled with
    gate-aligned builtins (`fg/compile_bank.py`, $0): the bank is now valid, property is silent on host
    arc191_d@2109, and the oracle fires.
* **census2 (00:22–00:55).** New host PPHF states: abc391_d@2109 (10 WA), abc394_f@2110 (first pass at a12 after
  WA/RE; 4 WA), abc398_g@2110 (10 WA); plus judge-artifact seeds of abc388_d and abc392_f. The API-bank screen fires
  property on all three new solvable states. F2 is queued with all four F arms on these, plus F-oracle on
  arc191_d@2109.
* **00:44–01:10 F2 (API banks; trigger and prefix equivalence verified for every run):**
  * **abc391_d@2109** (C 30): property 30, oracle 30, sham 30, stress 30 (silent).
  * **abc394_f@2110** (C 36; the first public pass comes at a12, leaving 8 actions): property 36, **oracle PASS**,
    sham 36, stress 36.
  * **abc398_g@2110** (C 30): property 30, oracle 31, sham 30, stress 30.
  * **arc191_d@2109** (oracle-only state; C 37): oracle 37 (agent_error).
* **F-property failure modes:**
  1. **Cap escape (abc391_d).** Three successive candidates were each re-flagged on POST-4, the fourth candidate went
     past `max_deliveries=3` unchecked, and the agent submitted it.
  2. **Re-test loop after the cap (abc398_g).** The agent ran the public check on one unchanged candidate 12 times
     (identical responses) until the action limit.
  3. **Late trigger (abc394_f@2110).** The gate fired at a12 with 8 actions left; the agent re-tested twice and
     submitted.

  The single property rescue (abc397_b) was a one-character witness (`o` gives 2, where at most N=1 is allowed) for
  a local defect. The partial gain on abc394_f@2108 (34 → 38) fixed the witnessed bug, but another hidden bug remained.
* **F cumulative over the 5 solvable host PPHF states where property fires** (single draws):
  * property: 1 rescue, 1 partial gain, 0 regressions;
  * oracle (labelled): 2 rescues out of 6 states, the extra state being oracle-only;
  * sham 0/5;
  * stress silent on all 5, so it equals C.

  **F-safety:** 3/3 kept, with no false alarm.
* **01:10–01:20 G-safety** (live C recovers and passes on all 3; prefix and trigger equivalence verified):
  * **G-sham:** 3/3 kept.
  * **G-replan:** 2/3 kept, with **one regression**. On abc397_b@2108, G-replan gave RETAIN with a *correct* greedy
    recipe (hand-checked on `iioo` and `o`). The agent implemented it wrongly twice (`iioo` gives 3), then abandoned
    it for its own target-position algorithm. That algorithm passes public but has the `o` → 2 bug (8/40 hidden);
    live C, left alone, recovered to 40/40.
  * **Reading:** this is an intervention perturbing a self-recovering trajectory; the guidance itself was right.
    Notably, it is exactly the defect F's gate witnesses (`o` gives 2 against the bound k ≤ N), so a G+F combination
    (H) would have flagged it. This is recorded as future work, not run.
* **01:35 Gemini's independent F process analysis (merged as `0b66cda`) corrects my notes.**
  * **abc391_d@2109:** only **2** distinct candidates were checked. The third delivery was a cached same-hash reminder
    that consumed the cap, so the third distinct candidate escaped.
  * **abc394_f@2110:** the failure was not mainly the late trigger, because F-oracle rescued from the same a12
    trigger. F-property's agent misread "cached result" as a stale verifier and submitted.
  * **Post-cap re-test loops** also occur under F-oracle.
  * **3/4 F-property non-conversions still fail the gate's own witness at the end.** Only abc394_f@2108 fixed its
    witnessed bug; its residual bug needs N ≥ 21, beyond `reference_small`.
  * **No wholesale rewrites** followed any of the 24 delivered notes.
  * **Gemini's recommendation:** do not put upfront F-property in the next formal benchmark on cost grounds
    (cold $0.0397 vs B $0.0103 per attempt). If verification stays, use a lazy, lean F-oracle; otherwise prioritize G.
  * These findings lead to plan amendment A9.
* **01:15–02:15 G1b process observations.**
  * Every G-replan decision so far is **RETAIN**: the frozen C plans were algorithmically sound, and the failures were
    implementation bugs. REVISE and REPLACE never occurred, so the decision mechanism is untested on wrong plans.
  * **abc398_g@2108:**
    * replan PASS: it localized specific bugs, the k==0 parity and the miscounted k and t;
    * refresh 38/40: blind to the program, it flagged a different risky step;
    * diagnosis PASS.

    Feedback grounding mattered where the bug was not where a blind review looks.
  * **abc389_g@2108:** replan and diagnosis reached 9/40 (C 0/40). The diagnosis was precise (a DP layer advanced by
    one instead of by the vertices placed), but the agent could not implement the DP: two identical rewrites, prose
    re-derivation, 4,096-token truncations, then RepeatedFormatError. As in prior E2 evidence, local capacity binds on
    algorithmic repairs.
  * **arc196_a@2110:** replan, refresh and diagnosis all PASS; sham reached 25/40 (C 0/40).
* **02:13 G round 1 complete.** 38 runs. All are state-equivalent to live C (trigger hash and response prefix), all
  were delivered, and there were no provider errors.

  | Arm | G-fail rescues (live C 0/8) | Not rescued | G-safety | Notes |
  | --- | --- | --- | --- | --- |
  | G-replan | **5/8** | abc389_g 9/40, abc394_e 14 (= C), arc194_c 24 (= C) | 2/3 | 1 regression (abc397_b@2108) |
  | G-refresh | **5/8** | different set: gets abc394_e, misses abc398_g (38/40) | – | |
  | G-diagnosis | **6/8** | | – | arc194_c dropped 24 → 12 |
  | G-sham | **1/8** | | 3/3 | its one pass is abc394_e |

  * Every G-replan and G-refresh decision was RETAIN.
  * **Residual differences:** median body length was replan 339, refresh 340 and diagnosis 216 words; median frontier
    wait was 10, 15 and 8 s; the sham has no frontier content.
  * **Reading:** frontier content at the failure point rescues most of these C failures (5–6/8 against 1/8 for the
    sham and 0/8 for C). Grounding (replan vs refresh, 5 vs 5) and explicit plan revision (replan vs diagnosis, 5 vs
    6) show **no separable advantage** at n=8. The states rescued differ between arms, which is consistent with
    single-draw noise around a common effect of "a concrete second dose of frontier reasoning at the failure point".
* **02:13–02:38 C+LB probe** (interface `lb-v1`, content-free loop-breaker; the 8 frozen G-fail states; live C 0/8).
  * Notes fired on 7/8 states (arc192_e had no loop, so it is silent and equals C). Prefix identity with live C held
    until the first note.
  * **Outcomes:**
    * **1/8 rescued:** arc196_a 40/40 (C 0; G-sham reached 25 there);
    * abc398_g 39/40 (C 31);
    * abc394_e 0/40 (C 14);
    * the rest unchanged.
  * **Reading:** breaking identical-rewrite loops without content recovers about 1/8, against 5–6/8 for the
    frontier-content arms. Loop-breaking alone does not explain G's effect, consistent with Gemini's arc192_e argument
    (zero loops there, yet all frontier arms passed).
* **02:39 repeat draws (A4, abc399_b@2108):** fresh API draws of G-replan and G-refresh both PASS again. The ledger
  is final at **38 requests, $0.634 standard and $3.80 conservative**; 2 requests are left unused as margin.
* **02:39–02:50 C-R0 probe** (plan-v1 plus the cached G-refresh-v2 recipe at turn 0; the 8 G-fail states; live C
  0/8): **4/8 PASS** (abc399_b, arc190_d, arc192_e, arc196_a), each on the *first* program (3 actions, 12–24 s).
  * Partial credit moved: abc398_g 31 → 37; abc394_e 14 → 4; arc194_c 24 → 5; abc389_g 0 → 0.
  * Mid-run G-refresh passed 5/8, and 4 of its 5 passes are reproduced upfront by C-R0. Only abc394_e needed the
    mid-run timing, and C-R0 lowered partial credit on two states.
  * **Reading:** on these states, most of the G-family effect looks attributable to *recipe concreteness*, which can
    be delivered upfront, rather than to failure feedback or mid-run timing.
  * **Caveat:** C-R0 changes every trajectory from turn 0, and its safety on C-passing tasks is untested. It belongs
    in the next formal benchmark as "C2: plan + recipe refinement" against G.
* **02:50–03:27 census3** (A8: live C on seeds 2111–2113 for abc394_f, abc397_b, abc391_d, abc398_g and arc191_d;
  15 runs).
  * **New host PPHF states:** abc391_d@2111 (30/40), abc394_f@2111 (34/40), abc394_f@2113 (38/40) and abc397_b@2113
    (8/40).
  * **API-bank screen:** property fires on abc391_d@2111, abc394_f@2111 and abc397_b@2113; it is silent on
    abc394_f@2113. For all four, the screened submission equals the first public-pass candidate.
  * **New F-safety states:** abc391_d@2113 and abc397_b@2112.
  * **F extension:** 20 runs, with v1 arms (property, sham, stress, oracle) and v2 arms (property-v2, sham-v2) paired
    on the 3 firing states, plus F-property on the 2 safety states. Started at 03:28.
* **03:28–03:52 F extension (A8/A9):**
  * **abc391_d@2111** (C 30): property 30, v2 30, sham 30, stress 30, oracle 25.
  * **abc394_f@2111** (C 34): property 37, v2 37, oracle 38, sham 34.
  * **abc397_b@2113** (C 8): property 8, v2 8, **oracle PASS**, sham 8.
  * **Safety:** 2/2 kept.
  * **v2 = v1 on outcomes.**
  * **Cumulative F-property:** 1/8 rescues and 2 partial gains; the oracle 3/9 with 1 partial loss; sham and stress
    0/8; safety 5/5.
* **03:54–04:15 A10 extension:**
  * **abc398_g@2109** (C 32): replan PASS, replayed refresh 37, sham 30, C-R0 PASS.
  * **arc192_e@2110** (C 0): replan PASS, refresh PASS, sham 2, C-R0 PASS.
  * **arc192_e@2109** (C 0): refresh PASS, sham 0, C-R0 PASS.
  * **C-R0 safety:** abc399_b@2109 and arc196_a@2108 both PASS (2/2 kept).
  * **abc398_g on two seeds:** replan PASS while the refresh stalls at 37–38/40, the only seed-replicated sign of
    grounding.
  * **Ledger closed at 40/40 completed, $0.661 standard and $3.96 conservative.**
