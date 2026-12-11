# FG5 Stage A2 plan audit

**20 of 21 plans were algorithmically correct in this audit.** The faithful models passed 59/61 public and 787/827 hidden cases. The one defective plan, `abc383_d`, passed 0/2 public and 0/40 hidden cases. Its corrected model passed 2/2 public and 40/40 hidden. No faithful or corrected test exceeded two seconds in the native replay.

**None of the 29 scored C failures inherited a plan defect.** There were 54 archived runs, with 23 hidden passes, 28 runnable implementation failures, one submission that raised runtime errors on all hidden cases, and two runs that produced no submission. Nine of the 29 scored failures had an authoritative public pass on the submitted bytes. The other 20 had no public pass. The two missing submissions followed three length-finished responses rejected by the command parser, leaving zero actions and 0/0 hidden scores.

## Task results

The C column gives run counts as hidden pass / scored hidden fail / missing. Plan ratings describe 9B implementation difficulty. The JSON records the individual run attributions, public test outcomes and exit telemetry per run, hidden case IDs and maximum runtimes, bank admission status, and the plan artifact hashes.

| Task | Plan verdict | Words | 9B difficulty / components | Faithful public | Faithful hidden | Max hidden s | Fixed hidden | F3 on faithful | C pass / fail / missing |
|---|---|---:|---|---:|---:|---:|---:|---|---:|
| [abc376_c](impl/abc376_c.py) | CORRECT | 514 | easy / 2 | 3/3 | 27/27 | 0.163 | n/a | PASS | 1 / 1 / 0 |
| [abc379_c](impl/abc379_c.py) | CORRECT | 490 | easy / 3 | 2/2 | 40/40 | 0.050 | n/a | PASS | 0 / 2 / 0 |
| [abc380_f](impl/abc380_f.py) | CORRECT | 657 | moderate / 3 | 3/3 | 40/40 | 0.026 | n/a | PASS | 1 / 1 / 0 |
| [abc380_g](impl/abc380_g.py) | CORRECT | 553 | moderate / 4 | 3/3 | 40/40 | 0.069 | n/a | PASS | 1 / 2 / 0 |
| [abc383_d](impl/abc383_d.py) | DEFECT | 469 | moderate / 3 | 0/2 | 0/40 | 0.023 | 40/40 | BOUNDED_ORACLE_MISMATCH | 4 / 0 / 0 |
| [abc385_e](impl/abc385_e.py) | CORRECT | 463 | easy / 2 | 3/3 | 40/40 | 0.030 | n/a | PASS | 3 / 0 / 0 |
| [abc389_g](impl/abc389_g.py) | CORRECT | 867 | hard / 5 | 3/3 | 40/40 | 0.865 | n/a | PASS | 0 / 2 / 0 |
| [abc391_d](impl/abc391_d.py) | CORRECT | 642 | moderate / 3 | 2/2 | 40/40 | 0.024 | n/a | PASS | 5 / 2 / 0 |
| [abc391_g](impl/abc391_g.py) | CORRECT | 565 | hard / 4 | 3/3 | 40/40 | 0.422 | n/a | PASS | 0 / 2 / 0 |
| [abc394_e](impl/abc394_e.py) | CORRECT | 635 | moderate / 4 | 2/2 | 40/40 | 0.360 | n/a | PASS (properties only) | 0 / 1 / 1 |
| [abc394_f](impl/abc394_f.py) | CORRECT | 585 | moderate / 3 | 3/3 | 40/40 | 0.023 | n/a | PASS | 1 / 1 / 0 |
| [abc397_b](impl/abc397_b.py) | CORRECT | 380 | easy / 1 | 3/3 | 40/40 | 0.022 | n/a | PASS | 1 / 1 / 0 |
| [abc398_g](impl/abc398_g.py) | CORRECT | 931 | hard / 4 | 3/3 | 40/40 | 0.341 | n/a | PASS | 0 / 2 / 0 |
| [abc399_b](impl/abc399_b.py) | CORRECT | 339 | easy / 1 | 4/4 | 40/40 | 0.339 | n/a | PASS | 2 / 1 / 0 |
| [abc399_e](impl/abc399_e.py) | CORRECT | 768 | hard / 4 | 4/4 | 40/40 | 0.022 | n/a | PASS (properties only) | 1 / 1 / 0 |
| [arc190_d](impl/arc190_d.py) | CORRECT | 752 | hard / 4 | 3/3 | 40/40 | 0.144 | n/a | NO_ADMITTED_CHECKS | 0 / 2 / 0 |
| [arc191_a](impl/arc191_a.py) | CORRECT | 681 | moderate / 3 | 3/3 | 40/40 | 0.030 | n/a | PASS | 2 / 2 / 0 |
| [arc191_d](impl/arc191_d.py) | CORRECT | 1421 | hard / 6 | 3/3 | 40/40 | 0.124 | n/a | PASS | 0 / 2 / 0 |
| [arc192_e](impl/arc192_e.py) | CORRECT | 593 | hard / 4 | 3/3 | 40/40 | 0.512 | n/a | PASS | 0 / 2 / 0 |
| [arc194_c](impl/arc194_c.py) | CORRECT | 756 | hard / 4 | 3/3 | 40/40 | 0.175 | n/a | PASS (properties only) | 0 / 1 / 1 |
| [arc196_a](impl/arc196_a.py) | CORRECT | 643 | moderate / 3 | 3/3 | 40/40 | 0.029 | n/a | PASS | 1 / 1 / 0 |

## What the spec would have exposed

- **`abc383_d` is a confirmed plan defect.** Its reduction for distinct prime pairs applies a fourth root instead of a square root. The smallest admitted F3 witness is `N=36`, where the plan gives 0 and literal divisor enumeration gives 1. The gate label was `BOUNDED_ORACLE_MISMATCH`. The oracle disagreed on 9 of 12 tiny cases, and no admitted property fired. A tiny model of the inequality alone would expose the defect. The public examples also expose it. The four C submissions are byte-identical and already use the correct square-root pair bound, so they provide no inherited-failure case. The corrected model returned F3 `PASS`. [Correction](impl/abc383_d.fixed.py)
- **Nineteen gates passed.** Sixteen checked an admitted bounded oracle and properties. The references for `abc394_e`, `abc399_e`, and `arc194_c` were unverified because they never supplied a public-example answer, so those three passes reflect admitted properties and stress execution. The archive for `arc190_d` yielded `NO_ADMITTED_CHECKS`. Its parser strips all leading zeros and then calls `int('')` on the literal zero, invalidating public admission. Literal replacement enumeration could still check the plan's tiny cases if the spec parser were fixed. None of the gates reported a stress failure on a faithful model.
- The `abc398_g` oracle stops at six vertices, below the first input size that can exercise three non-singleton odd components. An additional exact game search agreed with the plan on 18,797 feasible component-and-edge-count states up to 16 vertices. Ordered-token BFS agreed with `arc191_d` on 27,475 connected labelled graphs through six vertices with fixed endpoint labels and 5,000 seeded larger graphs. Those checks supplement the stored banks. [Independent checks](supplementary_checks.py)

## Why correct plans still failed in C

- State translation was the main difficulty in `abc389_g`, where both runs skipped the only root state, `abc391_g`, where both used incorrect old/new LCS row indices, and `abc394_e`, where one run confused completed and pending states. The faithful versions implement the given state definitions directly and passed all hidden tests.
- Case definitions were lost in `abc398_g` and `arc191_d`. Both `abc398_g` runs miscomputed the parity cases' inputs. Both `arc191_d` submissions scored 39/40 and failed the same endpoint-branch case in native replay, with outputs 2 and 4 where the faithful rule gives 6. The plan covers that case. For `abc399_e`, charging every cycle ignored the stated exception for an incoming edge. For `abc394_f`, a four-child candidate leaked into a three-child branch value.
- `arc190_d`, `arc192_e`, and `arc194_c` combine several formulas and exceptional cases. Observed errors included changing the modulus while shifting the exponent, omitting the paths starting in the forbidden rectangle, and misclassifying mandatory bit flips. Some wrong implementations also used much more time or memory than the plans. The observed C TLEs came with semantic errors. No run needed a performance-only primary attribution.
- Short plans also failed through ordinary transcription. Examples include a missing pointer increment in `abc376_c`, interleaved input parsing in `abc379_c`, and an omitted expectation toggle in `abc397_b`.

This slice provides a positive control for detecting a wrong frontier reduction before local implementation. That positive control would also fail a public-example check, and the archived local model had already repaired the reduction. There is no observed C rescue to attribute to correcting a plan in this slice. An improvement over C from editing these correct plans would test implementability, so a matched-effort informal review is important for interpreting an F5 gain. The nine public-pass/hidden-fail submissions are the cases in this audit where the frozen F3 timing could apply to an existing candidate.

## Scope and measurement

- The archive join uses FG3 `cen3`, `det4` through `det7`, and arm-C records in the named pilot and development/validation batches. It includes the available `cen3` seed-2108 replay for `abc391_d`. Older baselines referenced by FG4 dev metadata are excluded when FG3 C exists for that task. With no FG3 C for `abc385_e`, the three FG2 `pc` runs are used. No FG3 or FG2 arm-C archive was found for `arc191_a`, so its three `final-study/final-main` runs and the `fg-study/det1` rerun are disclosed fallbacks. The FG3-only subset is 18 passes, 27 scored failures and two missing submissions out of 47 runs, with zero inherited defects.
- All runs with a submitted program and a judge digest were bound to the scored bytes. Public pass on the final submission was matched by its digest. A runnable program with a specific wrong operation is classified as an implementation bug even if it never passed public. The all-runtime-error submission and the two format-exhaustion runs are classified as incomplete or never runnable. They are distinguishable from missing judge telemetry. Determinism replays appear as separate run records and repeat some identical passing program bytes. Counts are descriptive.
- Each plan was rendered directly from the statement and archived plan text. The test harness ran each case in a fresh native CPython process, with a 10-second timeout and trailing whitespace stripped per line for output comparison. Timings include process startup and measure this host. A separate statement-derived dense size-100 `arc190_d` probe at a large prime ran in about 1.0 to 1.3 seconds. No source difficulty rating was present in the task bundles. The table's difficulty and component counts are audit judgments.
- The repository's F3 classification and admission code ran through a Windows subprocess adapter with the restricted spec worker. It used the stored statement- and digest-bound banks where available and re-admitted four bundles from public examples and generated cases. A4 stress triggering used a 2-second judge setting and the repository's 1.15 margin. Native processes replace Docker timing and resource limits. Hidden cases and outcomes were used only for the retrospective replay and attribution. [Measurements](measurements/), [Replay harness](run_audit.py), [Per-task records](stageA_A2.json)
