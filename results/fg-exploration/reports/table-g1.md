| State | live C | G-replan | G-refresh | G-diagnosis | G-sham |
| --- | --- | --- | --- | --- | --- |
| G:abc389_g@2108 | 0/40 | 9/40 (RET) | 0/40 (RET) | 9/40 | 0/40 |
| G:abc394_e@2109 | 14/40 | 14/40 (RET) | PASS (RET) | PASS | PASS |
| G:abc398_g@2108 | 31/40 | PASS (RET) | 38/40 (RET) | PASS | 23/40 |
| G:abc399_b@2108 | 5/40 | PASS (RET) | PASS (RET) | PASS | 5/40 |
| G:arc190_d@2108 | 3/40 | PASS (RET) | PASS (RET) | PASS | 3/40 |
| G:arc192_e@2108 | 3/40 | PASS (RET) | PASS (RET) | PASS | 3/40 |
| G:arc194_c@2108 | 24/40 | 24/40 (RET) | 24/40 (RET) | 12/40 | 24/40 |
| G:arc196_a@2110 | 0/40 | PASS (RET) | PASS (RET) | PASS | 25/40 |
| Gs:abc393_f@2109 | PASS | PASS (RET) | · | · | PASS |
| Gs:abc397_b@2108 | PASS | 8/40 (RET) | · | · | PASS |
| Gs:abc399_b@2109 | PASS | PASS (RET) | · | · | PASS |

| Arm | Runs | Fail-state passes | Safety kept | Rescues vs C | Regressions vs C | Hidden cases (sum) | Delivered | Decisions | Median wall s | Median local tokens | API $ (this run) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G-replan | 11 | 5/8 | 2/3 | 5 ['G:abc398_g@2108', 'G:abc399_b@2108', 'G:arc190_d@2108', 'G:arc192_e@2108', 'G:arc196_a@2110'] | 1 ['Gs:abc397_b@2108'] | 335 | 11 | {'RETAIN': 11} | 56.48 | 23413 | 0.1504 |
| G-refresh | 8 | 5/8 | 0/0 | 5 ['G:abc394_e@2109', 'G:abc399_b@2108', 'G:arc190_d@2108', 'G:arc192_e@2108', 'G:arc196_a@2110'] | 0  | 262 | 8 | {'RETAIN': 8} | 73.67 | 25810 | 0.0980 |
| G-diagnosis | 8 | 6/8 | 0/0 | 6 ['G:abc394_e@2109', 'G:abc398_g@2108', 'G:abc399_b@2108', 'G:arc190_d@2108', 'G:arc192_e@2108', 'G:arc196_a@2110'] | 0  | 261 | 8 |  | 70.49000000000001 | 25267 | 0.0989 |
| G-sham | 11 | 1/8 | 3/3 | 1 ['G:abc394_e@2109'] | 0  | 243 | 11 |  | 121.34 | 78230 | 0.0000 |
