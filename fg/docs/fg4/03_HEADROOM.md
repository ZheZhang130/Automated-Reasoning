# FG4 headroom — where could proactive spec feedback act on live C?

Generated 2026-12-09T20:58:19Z by `python -m fg.f4_headroom run` (offline: no GPU/Ollama, no API). Gate = F3 reference configuration (`F3-spec-v1` admitted banks, `stress_policy='trigger'`). Hidden outcomes of the FINAL submission are used only as research labels.

## Method

* Runs: every live-C run in `fg-study/census`, `fg-study/census2`, `fg-study/census3`, `fg2-study/pc`, `fg3-study/cen3`, `fg3-study/pilot-c`, `fg3-study/det4` whose task has an admitted F3-spec-v1 bundle (140 runs; 3 are byte-identical replays of an earlier state (det4) and are excluded from the tables, leaving 137 unique states on 35 tasks).
* Candidates: every public-tested candidate (`attempts.jsonl`, in order) plus the final `submission.py`. Bytes are rebuilt from the heredoc writes in the agent commands (`agent-*/result.json` events) and the run/agent files, and each is accepted only if its sha256 equals the recorded `source_sha256` (and the judge's `code_sha256`).
* Gate: `fg.f3_gate` cases, timeouts and `classify` (label precedence unchanged), on every distinct (task, sha) once; additionally records every component that fired: admitted `POST-k` on tiny or stress inputs, implicit `POST-EXIT` (crash/hang on a tiny input), bounded-oracle mismatches, stress TLE/RE. Banks: compiled F3 banks (`f3/specs/banks`, else `f3/offline-f3-low/banks`, binding + digest verified; the two directories agree byte-for-byte on their 12 overlapping tasks).
* **Flagged** = VERIFIED_PROPERTY_VIOLATION, BOUNDED_ORACLE_MISMATCH or STRESS_FAILURE; **semantic** = the first two. **Novel flag** = the spec flags a candidate that passed the public tests. **Can act** = at the flagged test the run still had ≥ 2 actions and ≥ 1 repair group under C's rules (20 actions / 3 repair groups; repair group index from `repair_events`). **Reactive F3** = the gate at the first authoritative public pass only (what F3-verify sees).
* Counterfactual caveat: everything is measured on C trajectories. A proactive agent would see extra feedback and diverge; these numbers bound *where* the signal exists and how much budget remained, not whether the local model would use it.

## Coverage

| Item | Count |
|---|---:|
| Runs (all / unique states) | 140 / 137 |
| Public-tested attempts reconstructed (sha256-verified) | 369/369 (100%) |
| Distinct (run, sha) tested candidates reconstructed | 240/240 (100%) |
| Judge `code_sha256` = recorded `source_sha256` | 369/369 (100%) |
| Heredoc write events whose replayed bytes match the post-action sha | 642/642 (100%) |
| Final submissions present / sha-verified | 137 / 137 |
| Finals never public-tested | 6 |
| Repair-group replay = recorded `n_repairs` | 140/140 (100%) |
| Hidden eval present | 140/140 (100%) |
| Gate's local public replay = recorded public verdict | 369/369 (100%) |
| Distinct (task, sha) candidates gated | 237 |

Gate time (per distinct candidate): execution of the tiny + stress inputs median 0.819 s, p90 2.302 s, max 123.629 s; batched gate wall share median 3.251 s, p90 6.273 s (two throwaway containers per task batch, 4 tasks in parallel; total batch wall 1174.5 s). A single-candidate gate in a live loop adds ~2 container starts.

## Overall (unique states)

Hidden-failing finals: **67**; hidden-passing finals: **70**.

### (a) Reach on hidden-failing finals

| Group | n (no final) | Final flagged (any) | semantic | stress-only | Any tested candidate flagged | any semantic | Final primary component |
|---|---:|---:|---:|---:|---:|---:|---|
| All hidden-fail | 67 (3) | 58/67 (87%) | 54 | 4 | 60/67 (90%) | 58 | oracle: 26, property: 26, stress: 4, exit: 2 |
| Ever passed public | 23 (0) | 20/23 (87%) | 16 | 4 | 22/23 (96%) | 20 | property: 9, oracle: 7, stress: 4 |
| Never passed public | 44 (3) | 38/44 (86%) | 38 | 0 | 38/44 (86%) | 38 | oracle: 19, property: 17, exit: 2 |

Reactive vs proactive on hidden-fail runs that passed public: reactive F3 (first public pass) flags 20/23 (16 semantic); a proactive gate on every public-passing candidate flags 20/23; proactive-only: none. Never-public-pass hidden-fail runs with any flagged candidate: 37/44 (public tests already fail there; see (c)). Witness size (chars) of semantic flags on hidden-fail finals: ever_public_pass n=16 median 14.0 max 34; never_public_pass n=38 median 12.0 max 34.

### (b) Earliness and remaining budget (hidden-fail runs)

| First … | Runs | On a public-failing candidate | Can act | Median action | Median actions left | Median repair groups left | Median elapsed s |
|---|---:|---:|---:|---:|---:|---:|---:|
| flag (any) | 59 | 43 | 59 | 2 | 18 | 3 | 51.0 |
| semantic flag | 57 | 43 | 57 | 2 | 18 | 3 | 51.0 |
| novel flag (public passed) | 20 | 0 | 18 | 2.0 | 18.0 | 3.0 | 56.5 |
| novel semantic flag | 16 | 0 | 15 | 2.0 | 18.0 | 3.0 | 56.5 |

Per hidden-fail run:

Cells are `action gK` (K = repair groups used at that test, 0 = initial implementation).

| State | Batch | Hidden | Exit | Tested (distinct) | 1st pub fail | 1st pub pass | 1st flag (label) | 1st novel flag | Actions / repairs left at novel | Final label |
|---|---|---|---|---:|---:|---:|---|---:|---|---|
| abc370_e@2108 | pilot-c | 0/25 | action_limit | 10 (2) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc370_e@2109 | pilot-c | 1/25 | action_limit | 10 (4) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc372_f@2108 | pilot-c | 0/25 | action_limit | 2 (1) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc372_f@2109 | pilot-c | 6/25 | submitted | 1 (1) | - | 2 g0 | 2 g0 STRESS | 2 g0 | 18 / 3 | STRESS |
| abc372_f@2110 | pilot-c | 6/25 | submitted | 1 (1) | - | 2 g0 | 2 g0 STRESS | 2 g0 | 18 / 3 | STRESS |
| abc376_c@2110 | pc | 22/27 | action_limit | 4 (4) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc376_c@2121 | cen3 | 12/27 | action_limit | 2 (2) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc379_c@2108 | pc | 34/40 | action_limit | 2 (1) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc379_c@2109 | pc | 34/40 | action_limit | 4 (3) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc379_c@2120 | cen3 | 34/40 | action_limit | 3 (1) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc379_c@2121 | cen3 | 33/40 | action_limit | 3 (1) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc380_f@2108 | pc | 30/40 | action_limit | 10 (3) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc380_f@2121 | cen3 | 0/40 | agent_error | 7 (3) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc380_g@2110 | pc | 0/40 | agent_error | 5 (3) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc380_g@2120 | cen3 | 14/40 | action_limit | 8 (3) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc389_g@2120 | cen3 | 0/40 | agent_error | 5 (4) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc389_g@2121 | cen3 | 0/40 | repair_limit | 4 (4) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc391_d@2109 | census2 | 30/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 VPV | 2 g0 | 18 / 3 | VPV |
| abc391_d@2110 | census2 | 6/40 | agent_error | 7 (4) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc391_d@2111 | census3 | 30/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 VPV | 2 g0 | 18 / 3 | VPV |
| abc391_d@2112 | census3 | 7/40 | agent_error | 5 (3) | 3 g0 | - | 3 g0 VPV | - | - | VPV |
| abc391_d@2120 | cen3 | 30/40 | submitted | 5 (3) | 2 g0 | 16 g2 | 2 g0 VPV | 16 g2 | 4 / 1 | VPV |
| abc391_d@2121 | cen3 | 34/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 BOM | 2 g0 | 18 / 3 | BOM |
| abc394_e@2108 | census | 0/0 | agent_error | 0 (0) | - | - | - | - | - | - |
| abc394_e@2109 | census | 14/40 | action_limit | 9 (3) | 3 g0 | - | 3 g0 VPV | - | - | VPV |
| abc394_e@2120 | cen3 | 14/40 | action_limit | 2 (1) | 3 g0 | - | 3 g0 VPV | - | - | VPV |
| abc394_e@2121 | cen3 | 0/0 | agent_error | 0 (0) | - | - | - | - | - | - |
| abc394_f@2108 | census | 34/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 VPV | 2 g0 | 18 / 3 | VPV |
| abc394_f@2110 | census2 | 36/40 | submitted | 6 (4) | 2 g0 | 12 g3 | 2 g0 VPV | 12 g3 | 8 / 0 | VPV |
| abc394_f@2111 | census3 | 34/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 VPV | 2 g0 | 18 / 3 | VPV |
| abc394_f@2112 | census3 | 20/40 | action_limit | 8 (2) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc394_f@2113 | census3 | 38/40 | submitted | 1 (1) | - | 2 g0 | - | - | - | PASS |
| abc394_f@2121 | cen3 | 38/40 | submitted | 5 (3) | 2 g0 | 10 g2 | 2 g0 BOM | - | - | PASS |
| abc397_b@2109 | census | 8/40 | submitted | 1 (1) | - | 3 g0 | 3 g0 VPV | 3 g0 | 17 / 3 | VPV |
| abc397_b@2111 | census3 | 8/40 | action_limit | 3 (1) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc397_b@2113 | census3 | 8/40 | submitted | 1 (1) | - | 3 g0 | 3 g0 VPV | 3 g0 | 17 / 3 | VPV |
| abc397_b@2120 | cen3 | 8/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 VPV | 2 g0 | 18 / 3 | VPV |
| abc398_g@2109 | census2 | 32/40 | repair_limit | 7 (3) | 3 g0 | - | 3 g0 BOM | - | - | BOM |
| abc398_g@2110 | census2 | 30/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 BOM | 2 g0 | 18 / 3 | BOM |
| abc398_g@2111 | census3 | 30/40 | agent_error | 0 (0) | - | - | - | - | - | BOM |
| abc398_g@2112 | census3 | 34/40 | action_limit | 7 (4) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc398_g@2113 | census3 | 25/40 | action_limit | 2 (1) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| abc398_g@2120 | cen3 | 31/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 BOM | 2 g0 | 18 / 3 | BOM |
| abc398_g@2121 | cen3 | 36/40 | submitted | 1 (1) | - | 2 g0 | 2 g0 BOM | 2 g0 | 18 / 3 | BOM |
| abc399_b@2108 | det4 | 5/40 | action_limit | 2 (1) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc399_e@2109 | census | 36/40 | agent_error | 9 (3) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| abc399_e@2110 | census2 | 37/40 | action_limit | 1 (1) | 3 g0 | - | - | - | - | PASS |
| abc399_e@2121 | cen3 | 39/40 | submitted | 3 (3) | 2 g0 | 6 g2 | 4 g1 VPV | - | - | PASS |
| arc182_d@2108 | pilot-c | 5/25 | action_limit | 5 (3) | 2 g0 | - | - | - | - | PASS |
| arc182_d@2110 | pilot-c | 5/25 | action_limit | 9 (2) | 3 g0 | - | - | - | - | PASS |
| arc182_e@2108 | pilot-c | 3/25 | submitted | 2 (2) | 2 g0 | 19 g1 | 2 g0 VPV | 19 g1 | 1 / 2 | STRESS |
| arc182_e@2109 | pilot-c | 2/25 | agent_error | 6 (3) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| arc182_e@2110 | pilot-c | 3/25 | submitted | 4 (2) | 2 g0 | 8 g1 | 2 g0 VPV | 8 g1 | 12 / 2 | STRESS |
| arc191_d@2108 | census | 0/0 | agent_error | 0 (0) | - | - | - | - | - | - |
| arc191_d@2109 | census | 37/40 | submitted | 1 (1) | - | 3 g0 | 3 g0 BOM | 3 g0 | 17 / 3 | BOM |
| arc191_d@2111 | census3 | 22/40 | action_limit | 10 (2) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| arc191_d@2112 | census3 | 22/40 | agent_error | 1 (1) | 5 g0 | - | 5 g0 VPV | - | - | VPV |
| arc191_d@2113 | census3 | 22/40 | agent_error | 1 (1) | 3 g0 | - | 3 g0 BOM | - | - | BOM |
| arc191_d@2120 | cen3 | 39/40 | submitted | 1 (1) | - | 3 g0 | 3 g0 BOM | 3 g0 | 17 / 3 | BOM |
| arc191_d@2121 | cen3 | 39/40 | submitted | 1 (1) | - | 3 g0 | 3 g0 BOM | 3 g0 | 17 / 3 | BOM |
| arc192_e@2108 | census | 3/40 | repair_limit | 4 (4) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| arc192_e@2109 | census | 0/40 | action_limit | 3 (2) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| arc192_e@2110 | census2 | 0/40 | repair_limit | 4 (4) | 2 g0 | - | 2 g0 BOM | - | - | VPV |
| arc192_e@2120 | cen3 | 0/40 | action_limit | 8 (3) | 2 g0 | - | 2 g0 BOM | - | - | VPV |
| arc192_e@2121 | cen3 | 0/40 | action_limit | 10 (4) | 2 g0 | - | 2 g0 BOM | - | - | BOM |
| arc196_a@2110 | census | 0/40 | repair_limit | 5 (4) | 2 g0 | - | 2 g0 VPV | - | - | VPV |
| arc196_a@2121 | cen3 | 2/40 | agent_error | 4 (3) | 2 g0 | - | 2 g0 VPV | - | - | VPV |

### (c) Redundancy with public tests (distinct public-failing candidates per run)

Of 141 public-failing candidates the spec also flags 132 semantically and 0 stress-only (adds no new *detection*), and passes 9 (spec weaker than public there); verifier errors 0, ungated 0.

| Public verdict | semantic | stress-only | PASS | verifier error | ungated |
|---|---:|---:|---:|---:|---:|
| CE | 1 | 0 | 0 | 0 | 0 |
| RE | 15 | 0 | 0 | 0 | 0 |
| WA | 116 | 0 | 9 | 0 | 0 |

### (d) Safety / noise on hidden-passing runs

Hidden-passing finals flagged: **0/70** (semantic 0, stress-only 0; labels PASS: 70). A flagged hidden-passing final is a false alarm (or timing noise).


Intermediate (non-final) candidates in hidden-passing runs: public-failing 28 (spec semantic 26, stress-only 0 — true defects, public agrees); public-passing 0, of which flagged semantic with a clean (unflagged) hidden-passing final 0 (plausible true intermediate defects: a hidden-passing program satisfies the same checks), semantic with the final also flagged 0 (unresolved), stress-only 0.


### (e) Runs where proactive spec feedback plausibly changes the outcome

Hidden-fail final, the spec flags a public-passing candidate (novel), and budget remained at that test.

| State | Run | Hidden | First novel flag | Component | Action | Actions / repairs left | Reactive F3 also flags |
|---|---|---|---|---|---:|---|---|
| abc394_f@2108 | census-abc394_f-C-s2108 | 34/40 | VPV | property | 2 | 18 / 3 | yes |
| abc397_b@2109 | census-abc397_b-C-s2109 | 8/40 | VPV | property | 3 | 17 / 3 | yes |
| arc191_d@2109 | census-arc191_d-C-s2109 | 37/40 | BOM | oracle | 3 | 17 / 3 | yes |
| abc391_d@2109 | census2-abc391_d-C-s2109 | 30/40 | VPV | property | 2 | 18 / 3 | yes |
| abc398_g@2110 | census2-abc398_g-C-s2110 | 30/40 | BOM | oracle | 2 | 18 / 3 | yes |
| abc391_d@2111 | census3-abc391_d-C-s2111 | 30/40 | VPV | property | 2 | 18 / 3 | yes |
| abc394_f@2111 | census3-abc394_f-C-s2111 | 34/40 | VPV | property | 2 | 18 / 3 | yes |
| abc397_b@2113 | census3-abc397_b-C-s2113 | 8/40 | VPV | property | 3 | 17 / 3 | yes |
| abc391_d@2120 | cen3-abc391_d-C-s2120 | 30/40 | VPV | property | 16 | 4 / 1 | yes |
| abc391_d@2121 | cen3-abc391_d-C-s2121 | 34/40 | BOM | oracle | 2 | 18 / 3 | yes |
| abc397_b@2120 | cen3-abc397_b-C-s2120 | 8/40 | VPV | property | 2 | 18 / 3 | yes |
| abc398_g@2120 | cen3-abc398_g-C-s2120 | 31/40 | BOM | oracle | 2 | 18 / 3 | yes |
| abc398_g@2121 | cen3-abc398_g-C-s2121 | 36/40 | BOM | oracle | 2 | 18 / 3 | yes |
| arc191_d@2120 | cen3-arc191_d-C-s2120 | 39/40 | BOM | oracle | 3 | 17 / 3 | yes |
| arc191_d@2121 | cen3-arc191_d-C-s2121 | 39/40 | BOM | oracle | 3 | 17 / 3 | yes |
| abc372_f@2109 | pilot-c-abc372_f-C-s2109 | 6/25 | STRESS | stress | 2 | 18 / 3 | yes |
| abc372_f@2110 | pilot-c-abc372_f-C-s2110 | 6/25 | STRESS | stress | 2 | 18 / 3 | yes |
| arc182_e@2110 | pilot-c-arc182_e-C-s2110 | 3/25 | STRESS | stress | 8 | 12 / 2 | yes |

Plausible changes: 18 (semantic 15, stress-only 3); not already reachable by reactive F3: none.

## Per task (unique states)

| Task | States | Hidden-fail | …ever public pass | HF final flagged (sem / stress) | HF novel & can act | Hidden-pass | HP final flagged | HP intermediate pub-pass flagged | Public-failing cands flagged | Bank (ref, props, small/labelled/stress) |
|---|---:|---:|---:|---|---:|---:|---:|---|---|---|
| abc356_a | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 4, 18/18/2 |
| abc357_d | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 3, 19/19/2 |
| abc359_c | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 4, 22/22/2 |
| abc360_c | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 4, 23/23/2 |
| abc360_d | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 4, 26/26/2 |
| abc361_a | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 4, 26/26/2 |
| abc366_f | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 4, 27/27/2 |
| abc370_e | 3 | 2 | 0 | 2 (2 / 0) | 0 | 1 | 0 | 0/0 | 6/6 | admitted, 3, 24/24/2 |
| abc372_f | 3 | 3 | 2 | 3 (1 / 2) | 2 | 0 | 0 | 0/0 | 1/1 | admitted, 3, 25/25/2 |
| abc376_a | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 4, 24/24/2 |
| abc376_c | 5 | 2 | 0 | 2 (2 / 0) | 0 | 3 | 0 | 0/0 | 7/7 | admitted, 4, 28/28/2 |
| abc379_c | 5 | 4 | 0 | 4 (4 / 0) | 0 | 1 | 0 | 0/0 | 9/9 | admitted, 5, 20/20/2 |
| abc380_f | 5 | 2 | 0 | 2 (2 / 0) | 0 | 3 | 0 | 0/0 | 7/9 | admitted, 3, 27/27/2 |
| abc380_g | 5 | 2 | 0 | 2 (2 / 0) | 0 | 3 | 0 | 0/0 | 8/8 | admitted, 3, 20/20/2 |
| abc382_f | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 2/2 | admitted, 4, 30/30/2 |
| abc383_d | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 6/6 | admitted, 3, 12/12/1 |
| abc384_b | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 5, 18/18/2 |
| abc385_e | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 3, 28/28/2 |
| abc387_f | 2 | 0 | 0 | 0 (0 / 0) | 0 | 2 | 0 | 0/0 | 0/0 | admitted, 3, 22/22/2 |
| abc389_g | 2 | 2 | 0 | 2 (2 / 0) | 0 | 0 | 0 | 0/0 | 8/8 | admitted, 4, 30/30/1 |
| abc391_d | 8 | 6 | 4 | 6 (6 / 0) | 4 | 2 | 0 | 0/0 | 9/9 | admitted, 5, 28/27/2 |
| abc393_f | 1 | 0 | 0 | 0 (0 / 0) | 0 | 1 | 0 | 0/0 | 3/3 | admitted, 4, 32/32/1 |
| abc394_e | 4 | 4 | 0 | 2 (2 / 0) | 0 | 0 | 0 | 0/0 | 4/4 | unverified, 4, 15/0/2 |
| abc394_f | 8 | 6 | 5 | 4 (4 / 0) | 2 | 2 | 0 | 0/0 | 7/7 | admitted, 4, 23/23/2 |
| abc397_b | 7 | 4 | 3 | 4 (4 / 0) | 3 | 3 | 0 | 0/0 | 3/3 | admitted, 4, 15/15/2 |
| abc398_g | 7 | 7 | 3 | 7 (7 / 0) | 3 | 0 | 0 | 0/0 | 8/8 | admitted, 3, 16/16/2 |
| abc399_b | 4 | 1 | 0 | 1 (1 / 0) | 0 | 3 | 0 | 0/0 | 4/4 | admitted, 5, 28/28/2 |
| abc399_e | 4 | 3 | 1 | 1 (1 / 0) | 0 | 1 | 0 | 0/0 | 5/7 | unverified, 5, 22/0/2 |
| arc181_b | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 0/0 | admitted, 3, 28/28/2 |
| arc182_d | 3 | 2 | 0 | 0 (0 / 0) | 0 | 1 | 0 | 0/0 | 0/5 | unverified, 5, 27/0/2 |
| arc182_e | 3 | 3 | 2 | 3 (1 / 2) | 1 | 0 | 0 | 0/0 | 5/5 | admitted, 3, 26/26/2 |
| arc186_a | 3 | 0 | 0 | 0 (0 / 0) | 0 | 3 | 0 | 0/0 | 2/2 | admitted, 3, 28/28/1 |
| arc191_d | 7 | 7 | 3 | 6 (6 / 0) | 3 | 0 | 0 | 0/0 | 4/4 | admitted, 4, 28/28/2 |
| arc192_e | 5 | 5 | 0 | 5 (5 / 0) | 0 | 0 | 0 | 0/0 | 17/17 | admitted, 3, 21/21/2 |
| arc196_a | 4 | 2 | 0 | 2 (2 / 0) | 0 | 2 | 0 | 0/0 | 7/7 | admitted, 4, 23/23/2 |

## Reading

Short, neutral reading. Development tasks only, one C draw per state; these are counts, not estimates.

* **Reach exists, but most of it duplicates the public tests.** The admitted specs flag 58/67 (87%) hidden-failing C
  finals (54 semantic, 4 stress-only), and some tested candidate in 60/67 runs. Two thirds of C's failures (44/67)
  never pass the public tests. There the spec flags 38/44 finals, all semantically, but the public tests already
  reject those candidates: on distinct public-failing candidates the spec agrees 132/141 times (94%) and is weaker
  than public 9 times (arc182_d ×5 and abc399_e ×2 have an *unverified* reference; abc380_f ×2). For these runs a
  proactive spec could only add *content* (tiny witnesses, median 12 characters, with a brute-force expected output
  when the oracle fires), not *detection*. Whether that content helps the local model where the public example
  did not cannot be read from C trajectories.
* **New detection lives only at the public pass, and reactive F3 already gates exactly there.** Among the 23
  hidden-fail runs that ever pass the public tests, the spec flags 20 (16 semantic, 4 stress-only = 20% of this
  reach). In all 20 the first public-passing candidate is already flagged, so a proactive gate on every
  public-passing candidate reaches **no state that reactive F3 (first authoritative public pass) misses**
  (proactive-only: none). Unreached: abc394_f@2113/@2121 (38/40), abc399_e@2110/@2121 (37 and 39/40, unverified
  reference), arc182_d ×2 (5/25, unverified reference), and 3 agent-error runs with no submission.
* **Budget is usually left.** At the first novel flag the median run is at action 2 with 18 actions, 3 repair
  groups and ~57 s of 600 s used; 18/20 could still act (exceptions: abc394_f@2110 has no repair group left,
  arc182_e@2108 has 1 action left). In never-pass runs the first flag also comes at action 2 (median), at the same
  test as the first public failure.
* **Plausible outcome changes: 18 runs on 7 tasks (15 semantic, 3 stress-only), all also reached by reactive F3.**
  17 of them have already been run live with reactive F3: 13 of the 14 semantic states in `f3dv` were repaired to a
  hidden pass (abc397_b@2109 stayed 8/40), and the 3 stress states were among the 4/4 repaired by the A4
  stress-trigger screen. arc191_d@2109 was not run live. On these runs proactive local feedback cannot do better
  than "repair the same candidate the reactive frontier review already repairs". The question is whether the local
  agent can do that repair without the frontier call.
* **Safety looked clean on this cohort.** 0/70 hidden-passing finals were flagged, including stress, with 4 gate
  batches running in parallel. In every hidden-passing run the final was the first public-passing candidate, so
  there was no intermediate public-passing candidate that could raise a false alarm. 26/28 public-failing
  intermediates were flagged, and the public tests confirm those are real defects. The cohort overlaps the
  F3-spec-v1 offline validation tasks, so this is not an independent safety estimate.
* **Cost of putting the gate in the agent's test loop.** Running a candidate on the tiny + stress inputs took a
  median 0.8 s (p90 2.3 s). The batched gate share was a median 3.3 s per candidate. The tail is long: one
  abc399_e candidate hung on 18 tiny inputs, which cost 124 s at the 6 s per-input timeout. A per-call cap would be
  needed in a live loop.
* **Implication for FG4 design (screen input, not a result):** on these states the headroom for *proactive* specs
  is not reach or earliness beyond reactive F3. It is (i) moving the repair from the frontier review to the local
  agent at the same trigger, and (ii) adding spec-derived witness content to the 38 never-pass failures, where
  public feedback alone was not enough for the local model. Stress-only signal is a minority of the reach overall
  (4/58 flagged finals) but a fifth of the public-passing reach.

