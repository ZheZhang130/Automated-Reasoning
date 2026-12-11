# FG5 development plan reviews (P2)

P2 used the frozen review and translator prompts from detached runner `4ff9a4e2e57adfe71ec0cf83370aff1c5ef1e7c4`. The operator ran C-refined, F5-spec, the translator, the Docker check and selective F5-exec in that order. This report covers plan artifacts and translator checks before the development coding runs.

## User-approved deviations from the preregistration (December 11, 2026)

- Development uses the first archived seed per task from `f5-dev-cohort-1seed.json` (11 cells per arm in place of 21) to save GPU time. The task list, strata and selected archive pointers were verified against the original manifest.
- The Gemini G1 blinded revision audit is skipped at the user's request. The user also skipped the later Codex Astra A1 and Gemini A2 independent audits.
- The later validation phase will compare C-refined, the better of F5-spec and F5-exec, and F3-A4 across six fresh tasks and three seeds, with scores sealed until every arm finishes. If the preregistered development screen fails, validation proceeds as an exploratory deviation. The preregistered F3-A4 replacement rule governs adoption.

## Review and translator results

| Arm | Paid reviews | Direct KEEP | Direct REVISE | Inherited decisions | KEEP across 11 tasks |
| --- | ---: | ---: | ---: | ---: | ---: |
| C-refined | 11 | 5/11 | 6 | 0 | 5/11 (45.5%) |
| F5-spec | 10 | 5/10 | 5 | 1 | 5/11 (45.5%) |
| F5-exec | 1 | 0/1 | 1 | 10 | 5/11 (45.5%) |

Every direct review yielded a valid KEEP or REVISE. F5-spec and F5-exec inherited C-refined for `arc194_c` because the stored bank had four admitted properties and an unverified reference. The other ten banks were fully admitted. F5-exec inherited F5-spec for nine tasks and reviewed `abc383_d` directly.

All 11 translators parsed. The Docker check recorded nine `PASS`, one `NO_ADMITTED_CHECKS` (`arc194_c`), and one reproduced `BOUNDED_ORACLE_MISMATCH` (`abc383_d`). On generated input `36`, the translation prints `0` and the reference prints `1`. The translator faithfully applies `isqrt(isqrt(36))` and gets a bound of 2. The qualifying integer `36 = 2^2 * 3^2` requires admitting prime product 6, which is within `isqrt(36)`. The discrepancy comes from the original plan's fourth-root bound, with no reproduced discrepancy attributed to translation error. The same translator returned wrong answers on both public examples for `abc383_d`.

The `abc367_g` translator timed out on one public example and seven small cases with unverified sizes. Under the frozen check those timeouts did not trigger a review.

## Ledger and realized review costs

| Ledger summary | Requests | Completed | Standard USD | Conservative USD |
| --- | ---: | ---: | ---: | ---: |
| Before P2 | 427 | 427 | 4.22295 | 25.33768 |
| After P2 | 460 | 460 | 4.55314 | 27.31884 |
| P2 increase | 33 | 33 | 0.33019 | 1.98116 |

P2 used 33 of the 50 development requests. The ledger cap is 550 requests and USD 45 conservative. The ledger records USD 0.119486 for C-refined reviews, USD 0.135112 for F5-spec reviews, USD 0.014292 for the F5-exec review and USD 0.061304 for the 11 translators (including `arc194_c`). All 33 requests have recorded usage costs. There were zero retries and zero new spec authoring calls.

## Plan-level records

Words count the delivered plan. Delta is relative to the archived plan-v1. Findings count numbered entries in each artifact, including inherited entries. The discrepancy column shows the selected translator witness for F5-exec. `inherited_from` gives the parent arm and the first 12 hex characters of its artifact SHA-256. Cost is the standard USD charged for the review in P2. An inherited review costs zero in that row. Translator costs are included in the ledger totals above.

| Task | Stratum | Arm | Status | Verdict | Words | Delta words | Findings count | Discrepancy label | inherited_from | Review cost (USD) |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- | --- | ---: |
| abc391_g | I | C-refined | revise | REVISE | 525 | -40 | 1 | - | - | 0.013080 |
| abc391_g | I | F5-spec | revise | REVISE | 490 | -75 | 1 | - | - | 0.017476 |
| abc391_g | I | F5-exec | inherited | REVISE | 490 | -75 | 1 | - | F5-spec / e254d2fd8f41 | 0.000000 |
| abc367_g | I | C-refined | revise | REVISE | 544 | -164 | 2 | - | - | 0.026968 |
| abc367_g | I | F5-spec | revise | REVISE | 538 | -170 | 2 | - | - | 0.023766 |
| abc367_g | I | F5-exec | inherited | REVISE | 538 | -170 | 2 | - | F5-spec / c70da794ca50 | 0.000000 |
| arc194_c | I | C-refined | revise | REVISE | 620 | -136 | 1 | - | - | 0.017430 |
| arc194_c | I | F5-spec | inherited | REVISE | 620 | -136 | 1 | - | C-refined / 8bd280c6c295 | 0.000000 |
| arc194_c | I | F5-exec | inherited | REVISE | 620 | -136 | 1 | - | C-refined / 8bd280c6c295 | 0.000000 |
| abc357_e | I | C-refined | revise | REVISE | 442 | -29 | 1 | - | - | 0.011168 |
| abc357_e | I | F5-spec | revise | REVISE | 415 | -56 | 2 | - | - | 0.013980 |
| abc357_e | I | F5-exec | inherited | REVISE | 415 | -56 | 2 | - | F5-spec / 38a601504f03 | 0.000000 |
| abc376_c | I | C-refined | keep | KEEP | 514 | +0 | 0 | - | - | 0.003998 |
| abc376_c | I | F5-spec | keep | KEEP | 514 | +0 | 0 | - | - | 0.007328 |
| abc376_c | I | F5-exec | inherited | KEEP | 514 | +0 | 0 | - | F5-spec / eb788c2cc929 | 0.000000 |
| abc380_f | I | C-refined | keep | KEEP | 657 | +0 | 0 | - | - | 0.005408 |
| abc380_f | I | F5-spec | keep | KEEP | 657 | +0 | 0 | - | - | 0.009870 |
| abc380_f | I | F5-exec | inherited | KEEP | 657 | +0 | 0 | - | F5-spec / bc036b1fab49 | 0.000000 |
| abc372_f | I | C-refined | keep | KEEP | 409 | +0 | 0 | - | - | 0.004130 |
| abc372_f | I | F5-spec | keep | KEEP | 409 | +0 | 0 | - | - | 0.009170 |
| abc372_f | I | F5-exec | inherited | KEEP | 409 | +0 | 0 | - | F5-spec / 9104a7549bf1 | 0.000000 |
| arc181_b | S | C-refined | revise | REVISE | 473 | -126 | 1 | - | - | 0.015288 |
| arc181_b | S | F5-spec | revise | REVISE | 531 | -68 | 1 | - | - | 0.023076 |
| arc181_b | S | F5-exec | inherited | REVISE | 531 | -68 | 1 | - | F5-spec / a8c63efeac50 | 0.000000 |
| abc366_f | S | C-refined | keep | KEEP | 447 | +0 | 0 | - | - | 0.004242 |
| abc366_f | S | F5-spec | keep | KEEP | 447 | +0 | 0 | - | - | 0.007414 |
| abc366_f | S | F5-exec | inherited | KEEP | 447 | +0 | 0 | - | F5-spec / 3ba0fe97460d | 0.000000 |
| abc359_c | S | C-refined | keep | KEEP | 505 | +0 | 0 | - | - | 0.005026 |
| abc359_c | S | F5-spec | keep | KEEP | 505 | +0 | 0 | - | - | 0.008566 |
| abc359_c | S | F5-exec | inherited | KEEP | 505 | +0 | 0 | - | F5-spec / af5851548018 | 0.000000 |
| abc383_d | D | C-refined | revise | REVISE | 432 | -37 | 1 | - | - | 0.012748 |
| abc383_d | D | F5-spec | revise | REVISE | 389 | -80 | 2 | - | - | 0.014466 |
| abc383_d | D | F5-exec | revise | REVISE | 416 | -53 | 1 | BOUNDED_ORACLE_MISMATCH (small) | - | 0.014292 |
