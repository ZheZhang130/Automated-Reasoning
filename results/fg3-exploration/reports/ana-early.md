# FG3 matched results: det4, cen3, pilot-b

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| det4 | 4 | 4 | 4 | 0 | 0 |
| cen3 | 14 | 13 | 0 | 1 | 13 |
| pilot-b | 23 | 23 | 0 | 0 | 23 |
* `cen3` pending: `cen3-arc192_e-C-s2120`
* `cen3` awaiting_eval: `cen3-abc391_d-C-s2108`, `cen3-abc391_d-C-s2120`, `cen3-abc391_d-C-s2121`, `cen3-abc394_f-C-s2120`, `cen3-abc394_f-C-s2121`, `cen3-abc397_b-C-s2120`, `cen3-abc397_b-C-s2121`, `cen3-abc398_g-C-s2120`, `cen3-abc398_g-C-s2121`, `cen3-abc399_b-C-s2120`, `cen3-abc399_b-C-s2121`, `cen3-arc191_d-C-s2120`, `cen3-arc191_d-C-s2121`
* `pilot-b` awaiting_eval: `pilot-b-abc356_a-B-s2108`, `pilot-b-abc356_a-B-s2109`, `pilot-b-abc357_d-B-s2108`, `pilot-b-abc357_d-B-s2109`, `pilot-b-abc359_c-B-s2108`, `pilot-b-abc359_c-B-s2109`, `pilot-b-abc360_c-B-s2108`, `pilot-b-abc360_c-B-s2109`, `pilot-b-abc360_d-B-s2108`, `pilot-b-abc360_d-B-s2109`, `pilot-b-abc361_a-B-s2108`, `pilot-b-abc361_a-B-s2109`, `pilot-b-abc363_d-B-s2108`, `pilot-b-abc363_d-B-s2109`, `pilot-b-abc366_f-B-s2108`, `pilot-b-abc366_f-B-s2109`, `pilot-b-abc370_e-B-s2108`, `pilot-b-abc370_e-B-s2109`, `pilot-b-abc372_f-B-s2108`, `pilot-b-arc181_b-B-s2108`, `pilot-b-arc182_d-B-s2108`, `pilot-b-arc182_d-B-s2109`, `pilot-b-arc182_e-B-s2108`

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| cen3 | C | 13 | 0 | 0 | 0/0 | 0/0 | +0 | 0/0 | 0/0/0 | 0 (0) | 1/0 | 0 (0) | 0 | 0.0000 | 0.0215 | 25.7 / 184.1 | 25.7 | 0.0 | 0.0 |
| det4 | C | 4 | 4 | 2 | 0/2 | 0/2 | +0 | 0/0 | 0/0/0 | 1 (1) | 4/0 | 0 (0) | 0 | 0.0000 | 0.0100 | 84.1 / 218.0 | 84.1 | 0.0 | 0.0 |
| pilot-b | B | 23 | 0 | 0 | 0/0 | 0/0 | +0 | 0/0 | 0/0/0 | 0 (0) | 0/0 | 0 (0) | 0 | 0.0000 | 0.0000 | 9.9 / 17.0 | 9.9 | 0.0 | 0.0 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| cen3 | C | C-pass | 1 | 0 | 0 | 0/0 | 0/0 | +0 |
| cen3 | C | C-unevaluated | 12 | 0 | 0 | 0/0 | 0/0 | +0 |
| det4 | C | C-fail | 2 | 2 | 0 | 0/2 | 0/0 | +0 |
| det4 | C | self-recover | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| det4 | C | C-pass | 1 | 1 | 1 | 0/0 | 0/1 | +0 |
| pilot-b | B | unpaired | 23 | 0 | 0 | 0/0 | 0/0 | +0 |

### Decisions, review status, defect classes, exits


## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 106 rows, std $0.6679, conservative $4.0075 (cap 550 req / $45.0); by kind {'f3-spec': 24, 'plan': 13, 'coder': 69}; not joined to an analyzed run: {'f3-spec': 24, 'plan': 13, 'coder': 69} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cen3 | abc391_d@2108 | C | 1 | C-pass | pass:40 | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0126 | 25.6 | 0.0 | OK | - | - | - |
| cen3 | abc391_d@2120 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0126 | 184.1 | 0.0 | - | - | - | - |
| cen3 | abc391_d@2121 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0126 | 21.4 | 0.0 | - | - | - | - |
| cen3 | abc394_f@2120 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0104 | 56.8 | 0.0 | - | - | - | - |
| cen3 | abc394_f@2121 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0104 | 95.2 | 0.0 | - | - | - | - |
| cen3 | abc397_b@2120 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0058 | 13.1 | 0.0 | - | - | - | - |
| cen3 | abc397_b@2121 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0058 | 13.4 | 0.0 | - | - | - | - |
| cen3 | abc398_g@2120 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0342 | 61.7 | 0.0 | - | - | - | - |
| cen3 | abc398_g@2121 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0342 | 25.7 | 0.0 | - | - | - | - |
| cen3 | abc399_b@2120 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0059 | 12.0 | 0.0 | - | - | - | - |
| cen3 | abc399_b@2121 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0059 | 14.2 | 0.0 | - | - | - | - |
| cen3 | arc191_d@2120 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0647 | 88.5 | 0.0 | - | - | - | - |
| cen3 | arc191_d@2121 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0647 | 83.2 | 0.0 | - | - | - | - |
| det4 | abc380_g@2110 | C | 1 | C-fail | candidate_failure:0 | candidate_failure:0/40 | both_fail | 0 | - | - | - | agent_error | - | 0 | 0.0106 | 218.0 | 0.0 | OK | pass | candidate_failure | candidate_failure |
| det4 | abc383_d@2109 | C | 1 | self-recover | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0108 | 94.1 | 0.0 | OK | pass | pass | candidate_failure |
| det4 | abc391_d@2108 | C | 1 | C-pass | pass:40 | pass:40/40 | both_pass | 0 | - | - | - | submitted | - | 0 | 0.0126 | 27.0 | 0.0 | OK | - | - | - |
| det4 | abc399_b@2108 | C | 1 | C-fail | candidate_failure:5 | candidate_failure:5/40 | both_fail | 0 | - | - | - | action_limit | - | 0 | 0.0059 | 74.1 | 0.0 | OK | pass | pass | candidate_failure |
| pilot-b | abc356_a@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.2 | 0.0 | - | - | - | - |
| pilot-b | abc356_a@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 8.8 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.9 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.1 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.5 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.6 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.3 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 8.9 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 8.2 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.2 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.5 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 12.0 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 12.0 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 9.6 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 10.0 | 0.0 | - | - | - | - |
| pilot-b | abc372_f@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 17.0 | 0.0 | - | - | - | - |
| pilot-b | arc181_b@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 16.4 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 13.4 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2109 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 14.7 | 0.0 | - | - | - | - |
| pilot-b | arc182_e@2108 | B | 1 | unpaired | none | uneval | unpaired | - | - | - | - | submitted | - | 0 | 0.0000 | 19.7 | 0.0 | - | - | - | - |
