# F3 offline reliability

Generated 2026-12-09T05:03:47Z; stress policy `record` (STRESS_FAILURE is reported but does not count as a trigger unless the policy is `trigger`). Hidden verdicts label the cohorts only. Judge-defect tasks (abc388_d, abc392_f) are excluded from the summary denominators.

| Task | Source | Compile | Ref | Admitted | Quarantined | Safe (FA) | PPHF (det) | Stress safe/PPHF | Labels (public-pass states) | Author calls / $ |
|---|---|---|---|---|---|---|---|---|---|---|
| abc376_a | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | 1 / 0.01407 |
| abc376_c | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | 1 / 0.014232 |
| abc379_c | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 1 (0) | 0 (0) | 0/0 | {"PASS": 1} | 1 / 0.01654 |
| abc380_f | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | 1 / 0.01278 |
| abc380_g | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | 1 / 0.01198 |
| abc382_f | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | 1 / 0.018578 |
| abc383_d | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | 1 / 0.008432 |
| abc384_b | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 2 (0) | 0 (0) | 0/0 | {"PASS": 2} | 1 / 0.016554 |
| abc385_e | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | 1 / 0.016544 |
| abc387_f | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 5 (0) | 1 (0) | 0/1 | {"STRESS_FAILURE": 1, "PASS": 5} | 1 / 0.012482 |
| abc389_g | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | 1 / 0.015348 |
| abc391_d | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 6 (0) | 4 (4) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 4, "PASS": 6} | 2 / 0.037862 |
| abc393_f | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 6 (0) | 0 (0) | 0/0 | {"PASS": 6} | 1 / 0.0151 |
| abc394_e | F3-spec-v1 | ok | unverified | POST-1, POST-2, POST-3, POST-4 | - | 4 (0) | 0 (0) | 0/0 | {"PASS": 4} | 1 / 0.016426 |
| abc394_f | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 4 (0) | 6 (3) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3, "PASS": 7} | 1 / 0.014446 |
| abc397_b | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 6 (0) | 3 (3) | 0/0 | {"VERIFIED_PROPERTY_VIOLATION": 3, "PASS": 6} | 1 / 0.008928 |
| abc398_g | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 3 (0) | 5 (5) | 0/0 | {"BOUNDED_ORACLE_MISMATCH": 5, "PASS": 3} | 1 / 0.01532 |
| abc399_b | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 6 (0) | 0 (0) | 0/0 | {"PASS": 6} | 1 / 0.013144 |
| arc186_a | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 3 (0) | 0 (0) | 0/0 | {"PASS": 3} | 1 / 0.012694 |
| arc191_a | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4, POST-5 | - | 4 (0) | 0 (0) | 0/0 | {"PASS": 4} | 1 / 0.013062 |
| arc191_d | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 3 (0) | 2 (2) | 0/0 | {"BOUNDED_ORACLE_MISMATCH": 2, "PASS": 3} | 1 / 0.015656 |
| arc192_e | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3 | - | 3 (0) | 2 (0) | 0/2 | {"STRESS_FAILURE": 2, "PASS": 3} | 1 / 0.014612 |
| arc196_a | F3-spec-v1 | ok | admitted | POST-1, POST-2, POST-3, POST-4 | - | 6 (0) | 0 (0) | 0/0 | {"PASS": 6} | 1 / 0.013068 |

## Summary by source

| Source | Tasks | Compiled | Usable | Ref admitted | Props adm/quar | Safe states | FA (tasks) | PPHF | Detected | Stress safe/PPHF | Author calls (failed) | $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F3-spec-v1 | 23 | 23 | 23 | 22 | 89/0 | 82 | 0 (-) | 23 | 17 | 0/3 | 24 (1) | 0.347858 |
