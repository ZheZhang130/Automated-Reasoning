# FG5 Stage A1 retrospective plan audit

All **22** plan-faithful models passed all **61 public** and **480 hidden** tests at the 10-second per-test cap. **19** plans were rated correct and **3** correct with CPython runtimes above the practical 2-second threshold. No plan required a semantic or complexity correction.

**36 of 66 C runs passed.** Of the 30 nonpasses, 18 had primary local implementation bugs, 4 used slower local implementations, 6 produced no submission after repeated capped replies, and 2 ended in runner connection resets. Zero were attributed to inherited plan defects or infeasible plan complexity. Both interrupted runs also had identifiable local bugs in the scored snapshots. The snapshots establish why their submitted code failed, while the resets leave the outcome of uninterrupted runs unknown.

## Task results

| Task | Plan words | Components | 9B burden | Verdict | Public | Hidden | Max hidden (s) | Hidden tests >2 s | F3-A4 | C outcomes (passes and nonpasses) |
|---|---:|---:|---|---|---:|---:|---:|---:|---|---|
| abc356_a | 236 | 1 | low | Correct | 3/3 | 15/15 | 0.023 | 0 | Pass | 3 pass |
| abc357_d | 474 | 2 | low | Correct | 3/3 | 20/20 | 0.023 | 0 | Pass | 3 pass |
| abc357_e | 471 | 3 | moderate | Correct | 3/3 | 20/20 | 0.118 | 0 | Pass | 1 pass, 2 bug |
| abc358_e | 423 | 3 | moderate | Correct | 3/3 | 19/19 | 0.300 | 0 | Pass | 2 pass, 1 bug |
| abc359_c | 505 | 2 | moderate | Correct | 3/3 | 28/28 | 0.023 | 0 | Pass | 3 pass |
| abc360_c | 291 | 1 | low | Correct | 2/2 | 20/20 | 0.060 | 0 | Pass | 3 pass |
| abc360_d | 470 | 2 | low | Correct | 2/2 | 20/20 | 0.333 | 0 | Pass | 3 pass |
| abc360_e | 306 | 2 | low | Correct | 3/3 | 20/20 | 0.024 | 0 | Pass | 3 pass |
| abc361_a | 280 | 1 | low | Correct | 3/3 | 15/15 | 0.024 | 0 | Pass | 3 pass |
| abc361_d | 469 | 3 | moderate | Correct | 3/3 | 20/20 | 0.103 | 0 | Pass | 2 bug, 1 no submission |
| abc361_f | 422 | 2 | moderate | Correct | 2/2 | 28/28 | 0.021 | 0 | Pass | 1 pass, 2 bug |
| abc363_d | 472 | 2 | low | Correct | 3/3 | 17/17 | 0.021 | 0 | No bundle | 3 bug |
| abc365_e | 412 | 2 | low | Correct | 2/2 | 20/20 | 0.753 | 0 | Pass | 3 pass |
| abc366_f | 447 | 2 | moderate | Correct | 2/2 | 25/25 | 0.511 | 0 | Pass | 3 pass |
| abc367_g | 708 | 5 | very high | Correct, slow Python | 3/3 | 18/18 | 4.855 | 16 | Pass | 2 no submission, 1 infra |
| abc370_e | 493 | 2 | moderate | Correct | 3/3 | 25/25 | 0.108 | 0 | Pass | 1 pass, 2 bug |
| abc370_g | 1033 | 5 | very high | Correct, slow Python | 4/4 | 25/25 | 6.702 | 15 | No bundle | 3 no submission |
| abc371_f | 840 | 4 | very high | Correct, slow Python | 3/3 | 25/25 | 4.612 | 14 | Pass | 2 bug, 1 infra |
| abc372_f | 409 | 2 | moderate | Correct | 3/3 | 25/25 | 1.259 | 0 | Pass | 1 bug, 2 performance |
| arc181_b | 599 | 2 | moderate | Correct | 2/2 | 25/25 | 0.104 | 0 | Pass | 3 pass |
| arc182_d | 691 | 3 | high | Correct | 3/3 | 25/25 | 0.444 | 0 | Pass | 1 pass, 2 bug |
| arc182_e | 577 | 3 | high | Correct | 3/3 | 25/25 | 0.926 | 0 | Pass | 1 bug, 2 performance |

## What an executable specification could have exposed

- All 20 available canonical F3 banks returned `PASS` on the faithful model at the archived run's 6-second setting. There was no plan counterexample to send to a reviewer. `abc363_d` and `abc370_g` had no canonical bundle.
- For `abc371_f` and `arc182_d`, the canonical banks had admitted properties but zero admitted tiny oracle outputs. `abc371_f` also had zero admitted stress inputs. Independent movement-graph and residue-state checks agreed on 300 and 20,672 tiny instances, respectively. Independent enumerations also agreed on 1,099 palindrome ranks, 500 divisor-sum/product cases and 500 XOR-score cases.
- `abc367_g` passed the archived gate even though 16 hidden tests exceeded 2 seconds locally. The same stored bank triggered `STRESS_FAILURE` at a 2.3-second stress cutoff with a 2-second judge setting. That flag measures the runtime of this Python model. `abc370_g` and `abc371_f` also exceeded 2 seconds on some hidden cases under their stated algorithms. Tiny model agreement addresses their semantics. The runtime assessment is based on the stated algorithms and measurements of the Windows CPython renderings.

## Where correct plans were hard to implement

- The three `abc363_d` failures mixed one-based and zero-based ranks despite explicit instructions. Two `abc361_d` failures omitted legal source positions once the gap moved. Two `arc182_d` failures reduced lifted coordinates modulo M and lost the signed lift. These are concrete obligations a plan could emphasize without changing the algorithm.
- `abc367_g` combines exact and modular transforms with a parity-dependent recurrence. `abc370_g` combines quotient indexing, a residue sieve and descending weighted updates. All five missing submissions across those two tasks stopped on repeated 4,096-token replies. `abc371_f` generated submissions, but range boundaries, lazy assignment and range sums repeatedly fell out of sync.
- The five public-pass/hidden-fail runs were `abc358_e` seed 2108, `abc372_f` seeds 2109–2110 and `arc182_e` seeds 2108 and 2110. The first indexed inverse factorials beyond their allocated range. The others scanned large per-move arrays or fell back to brute force. The remaining 25 nonpasses never reached a recorded public pass, including the six missing submissions and the two connection resets.

This set shows **zero observed C rescues available from repairing an incorrect plan**. It leaves room for improving how a correct plan is implemented, particularly for bounded loops, index conventions and coupled data-structure invariants. Any advantage over informal review, and the fidelity of automatically generated plan models, remain unmeasured.

## Evidence and method

- All 66 archived C runs were from `pilot-c` or `f4v-c` and bound by SHA-256 to the audited plan artifact. The 60 available submissions matched the scored file digests. All 39 archived `pilot-b` runs for these tasks passed. No FG2 fallback was needed.
- The suite comparison strips trailing whitespace per line and ignores the terminal newline. Times include fresh Windows CPython process startup. The 2-second column is the requested practical threshold, and elapsed times near it are environment-sensitive. The JSON includes every test ID and elapsed time.
- The F3 run used the repository’s gate, namespace-restricted specification worker and verified stored banks, with local subprocesses supplying the execution backend. All 176 archived public attempts across the 22 tasks recorded a 6-second time limit. The A4 stress cutoff was 6.9 seconds. Admission and semantic verdict logic were unchanged. Gate timings and resource usage reflect the local subprocess backend. [F3 gate](<E:/VS Code Projects/CSC2108Project/Automated-Reasoning/fg/f3_gate.py>)
- The table's burden and component counts are audit judgments based on the plan text and implementation work. The source records reviewed for this audit contain no per-task difficulty labels. Every plan states an asymptotic bound and addresses edge cases. The JSON gives the component count, rationale and per-seed diagnosis for each task. Its tiny-check flag refers to whether an oracle could test the main algorithmic claim. Stored oracle coverage and supplemental checks are recorded separately.
