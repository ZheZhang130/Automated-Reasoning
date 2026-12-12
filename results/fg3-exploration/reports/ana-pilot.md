# FG3 pilot (analyzer): pilot-c, pilot-b

Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas (hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same states (not re-run). Small samples: screening, not statistics.

## Batch inventory

| batch | scheduled | with result | evaluated | pending | awaiting eval |
|---|---:|---:|---:|---|---|
| pilot-c | 39 | 39 | 0 | 0 | 39 |
| pilot-b | 39 | 39 | 0 | 0 | 39 |
* `pilot-c` awaiting_eval: `pilot-c-abc356_a-C-s2108`, `pilot-c-abc356_a-C-s2109`, `pilot-c-abc356_a-C-s2110`, `pilot-c-abc357_d-C-s2108`, `pilot-c-abc357_d-C-s2109`, `pilot-c-abc357_d-C-s2110`, `pilot-c-abc359_c-C-s2108`, `pilot-c-abc359_c-C-s2109`, `pilot-c-abc359_c-C-s2110`, `pilot-c-abc360_c-C-s2108`, `pilot-c-abc360_c-C-s2109`, `pilot-c-abc360_c-C-s2110`, `pilot-c-abc360_d-C-s2108`, `pilot-c-abc360_d-C-s2109`, `pilot-c-abc360_d-C-s2110`, `pilot-c-abc361_a-C-s2108`, `pilot-c-abc361_a-C-s2109`, `pilot-c-abc361_a-C-s2110`, `pilot-c-abc363_d-C-s2108`, `pilot-c-abc363_d-C-s2109`, `pilot-c-abc363_d-C-s2110`, `pilot-c-abc366_f-C-s2108`, `pilot-c-abc366_f-C-s2109`, `pilot-c-abc366_f-C-s2110`, `pilot-c-abc370_e-C-s2108`, `pilot-c-abc370_e-C-s2109`, `pilot-c-abc370_e-C-s2110`, `pilot-c-abc372_f-C-s2108`, `pilot-c-abc372_f-C-s2109`, `pilot-c-abc372_f-C-s2110`, `pilot-c-arc181_b-C-s2108`, `pilot-c-arc181_b-C-s2109`, `pilot-c-arc181_b-C-s2110`, `pilot-c-arc182_d-C-s2108`, `pilot-c-arc182_d-C-s2109`, `pilot-c-arc182_d-C-s2110`, `pilot-c-arc182_e-C-s2108`, `pilot-c-arc182_e-C-s2109`, `pilot-c-arc182_e-C-s2110`
* `pilot-b` awaiting_eval: `pilot-b-abc356_a-B-s2108`, `pilot-b-abc356_a-B-s2109`, `pilot-b-abc356_a-B-s2110`, `pilot-b-abc357_d-B-s2108`, `pilot-b-abc357_d-B-s2109`, `pilot-b-abc357_d-B-s2110`, `pilot-b-abc359_c-B-s2108`, `pilot-b-abc359_c-B-s2109`, `pilot-b-abc359_c-B-s2110`, `pilot-b-abc360_c-B-s2108`, `pilot-b-abc360_c-B-s2109`, `pilot-b-abc360_c-B-s2110`, `pilot-b-abc360_d-B-s2108`, `pilot-b-abc360_d-B-s2109`, `pilot-b-abc360_d-B-s2110`, `pilot-b-abc361_a-B-s2108`, `pilot-b-abc361_a-B-s2109`, `pilot-b-abc361_a-B-s2110`, `pilot-b-abc363_d-B-s2108`, `pilot-b-abc363_d-B-s2109`, `pilot-b-abc363_d-B-s2110`, `pilot-b-abc366_f-B-s2108`, `pilot-b-abc366_f-B-s2109`, `pilot-b-abc366_f-B-s2110`, `pilot-b-abc370_e-B-s2108`, `pilot-b-abc370_e-B-s2109`, `pilot-b-abc370_e-B-s2110`, `pilot-b-abc372_f-B-s2108`, `pilot-b-abc372_f-B-s2109`, `pilot-b-abc372_f-B-s2110`, `pilot-b-arc181_b-B-s2108`, `pilot-b-arc181_b-B-s2109`, `pilot-b-arc181_b-B-s2110`, `pilot-b-arc182_d-B-s2108`, `pilot-b-arc182_d-B-s2109`, `pilot-b-arc182_d-B-s2110`, `pilot-b-arc182_e-B-s2108`, `pilot-b-arc182_e-B-s2109`, `pilot-b-arc182_e-B-s2110`

## Per batch × arm

| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | cold $/att | gross med / p95 s | net med s | wait med s | gate med s |
|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|
| pilot-b | B | 39 | 0 | 0 | 0/0 | 0/0 | +0 | 0/0 | 0/0/0 | 0 (8) | 0/0 | 118 (0) | 0 | 0.3611 | 0.0093 | 10.0 / 19.7 | 10.0 | 0.0 | 0.0 |
| pilot-c | C | 39 | 0 | 0 | 0/0 | 0/0 | +0 | 0/0 | 0/0/0 | 8 (8) | 0/0 | 0 (0) | 0 | 0.0000 | 0.0094 | 15.5 / 213.8 | 15.5 | 0.0 | 0.0 |

### By role (paired-C research role)

| batch | arm | role | n | eval | pass | rescues | regressions | net |
|---|---|---|---:|---:|---:|---:|---:|---:|
| pilot-b | B | C-unevaluated | 39 | 0 | 0 | 0/0 | 0/0 | +0 |
| pilot-c | C | C-unevaluated | 39 | 0 | 0 | 0/0 | 0/0 | +0 |

### Decisions, review status, defect classes, exits


## Integrity flags

None.

## Ledger

`<STUDY>\api-ledger-fg3.json`: 225 rows, std $1.7322, conservative $10.3935 (cap 550 req / $45.0); by kind {'f3-spec': 24, 'plan': 13, 'coder': 118, 'g3-replan': 28, 'g3-codeonly': 21, 'g3-refresh': 21}; not joined to an analyzed run: {'f3-spec': 24, 'plan': 13, 'g3-replan': 28, 'g3-codeonly': 21, 'g3-refresh': 21} (spec authoring and plan rows are priced per task, not per run).

## Per-run rows

| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | exit | act after trig | paid req | cold $ | gross s | wait s | pairing | G2-replan (FG2 v1) | G2-refresh (FG2 v1) | G2-sham (FG2 v1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pilot-b | abc356_a@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0051 | 9.2 | 0.0 | - | - | - | - |
| pilot-b | abc356_a@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0054 | 8.8 | 0.0 | - | - | - | - |
| pilot-b | abc356_a@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0054 | 8.5 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0059 | 9.9 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0059 | 9.1 | 0.0 | - | - | - | - |
| pilot-b | abc357_d@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0061 | 9.6 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0087 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0083 | 9.5 | 0.0 | - | - | - | - |
| pilot-b | abc359_c@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0083 | 10.0 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0073 | 9.6 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0072 | 9.3 | 0.0 | - | - | - | - |
| pilot-b | abc360_c@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0070 | 9.5 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0088 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0089 | 10.3 | 0.0 | - | - | - | - |
| pilot-b | abc360_d@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0087 | 12.0 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0049 | 8.9 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0049 | 8.2 | 0.0 | - | - | - | - |
| pilot-b | abc361_a@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0049 | 8.5 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0055 | 9.2 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0055 | 9.5 | 0.0 | - | - | - | - |
| pilot-b | abc363_d@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0058 | 10.0 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0102 | 12.0 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0103 | 12.0 | 0.0 | - | - | - | - |
| pilot-b | abc366_f@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0098 | 13.0 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0079 | 9.6 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0081 | 10.0 | 0.0 | - | - | - | - |
| pilot-b | abc370_e@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0081 | 10.0 | 0.0 | - | - | - | - |
| pilot-b | abc372_f@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0140 | 17.0 | 0.0 | - | - | - | - |
| pilot-b | abc372_f@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0150 | 19.6 | 0.0 | - | - | - | - |
| pilot-b | abc372_f@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0140 | 19.0 | 0.0 | - | - | - | - |
| pilot-b | arc181_b@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0129 | 16.4 | 0.0 | - | - | - | - |
| pilot-b | arc181_b@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0119 | 14.2 | 0.0 | - | - | - | - |
| pilot-b | arc181_b@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0133 | 15.6 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0129 | 13.4 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0131 | 14.7 | 0.0 | - | - | - | - |
| pilot-b | arc182_d@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0135 | 15.1 | 0.0 | - | - | - | - |
| pilot-b | arc182_e@2108 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0161 | 19.7 | 0.0 | - | - | - | - |
| pilot-b | arc182_e@2109 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 3 | 0.0131 | 15.7 | 0.0 | - | - | - | - |
| pilot-b | arc182_e@2110 | B | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 4 | 0.0181 | 20.4 | 0.0 | - | - | - | - |
| pilot-c | abc356_a@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0046 | 12.3 | 0.0 | - | - | - | - |
| pilot-c | abc356_a@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0046 | 12.4 | 0.0 | - | - | - | - |
| pilot-c | abc356_a@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0046 | 12.9 | 0.0 | - | - | - | - |
| pilot-c | abc357_d@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0093 | 13.3 | 0.0 | - | - | - | - |
| pilot-c | abc357_d@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0093 | 15.5 | 0.0 | - | - | - | - |
| pilot-c | abc357_d@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0093 | 13.4 | 0.0 | - | - | - | - |
| pilot-c | abc359_c@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0099 | 13.3 | 0.0 | - | - | - | - |
| pilot-c | abc359_c@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0099 | 13.4 | 0.0 | - | - | - | - |
| pilot-c | abc359_c@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0099 | 14.1 | 0.0 | - | - | - | - |
| pilot-c | abc360_c@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0047 | 12.8 | 0.0 | - | - | - | - |
| pilot-c | abc360_c@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0047 | 13.2 | 0.0 | - | - | - | - |
| pilot-c | abc360_c@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0047 | 12.8 | 0.0 | - | - | - | - |
| pilot-c | abc360_d@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0089 | 14.9 | 0.0 | - | - | - | - |
| pilot-c | abc360_d@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0089 | 16.0 | 0.0 | - | - | - | - |
| pilot-c | abc360_d@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0089 | 15.1 | 0.0 | - | - | - | - |
| pilot-c | abc361_a@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0044 | 12.0 | 0.0 | - | - | - | - |
| pilot-c | abc361_a@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0044 | 11.7 | 0.0 | - | - | - | - |
| pilot-c | abc361_a@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0044 | 12.4 | 0.0 | - | - | - | - |
| pilot-c | abc363_d@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0083 | 85.9 | 0.0 | - | - | - | - |
| pilot-c | abc363_d@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0083 | 144.9 | 0.0 | - | - | - | - |
| pilot-c | abc363_d@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0083 | 90.3 | 0.0 | - | - | - | - |
| pilot-c | abc366_f@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0094 | 14.2 | 0.0 | - | - | - | - |
| pilot-c | abc366_f@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0094 | 14.3 | 0.0 | - | - | - | - |
| pilot-c | abc366_f@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0094 | 14.4 | 0.0 | - | - | - | - |
| pilot-c | abc370_e@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0085 | 107.0 | 0.0 | - | - | - | - |
| pilot-c | abc370_e@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0085 | 225.2 | 0.0 | - | - | - | - |
| pilot-c | abc370_e@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0085 | 34.4 | 0.0 | - | - | - | - |
| pilot-c | abc372_f@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0090 | 188.8 | 0.0 | - | - | - | - |
| pilot-c | abc372_f@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0090 | 53.3 | 0.0 | - | - | - | - |
| pilot-c | abc372_f@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0090 | 19.3 | 0.0 | - | - | - | - |
| pilot-c | arc181_b@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0139 | 16.8 | 0.0 | - | - | - | - |
| pilot-c | arc181_b@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0139 | 16.3 | 0.0 | - | - | - | - |
| pilot-c | arc181_b@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0139 | 17.5 | 0.0 | - | - | - | - |
| pilot-c | arc182_d@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0136 | 175.2 | 0.0 | - | - | - | - |
| pilot-c | arc182_d@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0136 | 19.5 | 0.0 | - | - | - | - |
| pilot-c | arc182_d@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | action_limit | - | 0 | 0.0136 | 161.1 | 0.0 | - | - | - | - |
| pilot-c | arc182_e@2108 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0173 | 146.0 | 0.0 | - | - | - | - |
| pilot-c | arc182_e@2109 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | agent_error | - | 0 | 0.0173 | 213.8 | 0.0 | - | - | - | - |
| pilot-c | arc182_e@2110 | C | 1 | C-unevaluated | None:None | uneval | unevaluated | - | - | - | - | submitted | - | 0 | 0.0173 | 87.4 | 0.0 | - | - | - | - |
