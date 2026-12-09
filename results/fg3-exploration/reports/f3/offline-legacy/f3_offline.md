# F3 offline reliability

Generated 2026-12-09T04:31:10Z; stress policy `record` (STRESS_FAILURE is reported but does not count as a trigger unless the policy is `trigger`). Hidden verdicts label the cohorts only. Judge-defect tasks (abc388_d, abc392_f) are excluded from the summary denominators.

| Task | Source | Compile | Ref | Admitted | Quarantined | Safe (FA) | PPHF (det) | Stress safe/PPHF | Labels (public-pass states) | Author calls / $ |
|---|---|---|---|---|---|---|---|---|---|---|
| abc376_a | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | - / - |
| abc376_c | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | - / - |
| abc379_c | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 1 (0) | 0 (0) | 0/0 | {"PASS": 1} | - / - |
| abc380_f | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | - / - |
| abc380_g | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | - / - |
| abc382_f | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | - / - |
| abc383_d | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 3 (3) | 0 (0) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3} | - / - |
| abc384_b | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | - / - |
| abc385_e | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 3 (3) | 0 (0) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3} | - / - |
| abc387_f | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5, POST-6, POST-7, POST-8 | - | 5 (0) | 1 (0) | 0/1 | {"STRESS_FAILURE": 1, "PASS": 5} | - / - |
| abc389_g | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | - / - |
| abc391_d | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5, POST-6 | - | 6 (0) | 4 (4) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 4, "PASS": 6} | - / - |
| abc393_f | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 6 (0) | 0 (0) | 0/0 | {"PASS": 6} | - / - |
| abc394_e | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 4 (0) | 0 (0) | 0/0 | {"PASS": 4} | - / - |
| abc394_f | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 4 (0) | 6 (3) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3, "PASS": 7} | - / - |
| abc394_f | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5, POST-6 | - | 4 (0) | 6 (3) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3, "PASS": 7} | - / - |
| abc397_b | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 6 (0) | 3 (3) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3, "PASS": 6} | - / - |
| abc397_b | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 6 (0) | 3 (3) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3, "PASS": 6} | - / - |
| abc398_g | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 3 (0) | 5 (4) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 4, "PASS": 4} | - / - |
| abc398_g | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5, POST-6 | - | 3 (0) | 5 (5) | 0/0 | {"BOUNDED_ORACLE_MISMATCH": 3, "VERIFIED_PROPERTY_VIOLATION": 2, "PASS": 3} | - / - |
| abc399_b | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 6 (0) | 0 (0) | 0/0 | {"PASS": 6} | - / - |
| arc186_a | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | - / - |
| arc191_a | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5, POST-6 | - | 4 (0) | 0 (0) | 0/0 | {"PASS": 4} | - / - |
| arc191_d | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5, POST-6 | - | 3 (0) | 2 (2) | 0/0 | {"BOUNDED_ORACLE_MISMATCH": 2, "PASS": 3} | - / - |
| arc192_e | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 3 (0) | 2 (0) | 0/2 | {"STRESS_FAILURE": 2, "PASS": 3} | - / - |
| arc196_a | F2-spec-prop-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 6 (0) | 0 (0) | 1/0 | {"STRESS_FAILURE": 1, "PASS": 5} | - / - |
| abc388_d (judge defect) | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5, POST-6 | - | 0 (0) | 8 (0) | 0/0 | {"PASS": 8} | - / - |
| abc392_f (judge defect) | D2_BUNDLE_V1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 0 (0) | 8 (0) | 0/0 | {"PASS": 8} | - / - |

## Summary by source

| Source | Tasks | Compiled | Usable | Ref admitted | Props adm/quar | Safe states | FA (tasks) | PPHF | Detected | Stress safe/PPHF | Author calls (failed) | $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D2_BUNDLE_V1 | 9 | 9 | 9 | 9 | 54/0 | 31 | 0 (-) | 21 | 17 | 0/1 | 0 (0) | 0.0 |
| F2-spec-prop-v1 | 19 | 19 | 19 | 0 | 84/0 | 64 | 6 (abc383_d, abc385_e) | 16 | 10 | 1/2 | 0 (0) | 0.0 |
