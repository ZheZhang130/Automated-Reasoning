| State | live C | G-replan | G-refresh | G-diagnosis | G-sham |
| --- | --- | --- | --- | --- | --- |
| G:abc389_g@2108 | 0/40 | 9/40 (RET) | 0/40 (RET) | 9/40 | 0/40 |
| G:abc398_g@2108 | 31/40 | PASS (RET) | 38/40 (RET) | PASS | 23/40 |
| G:abc399_b@2108 | 5/40 | PASS (RET) | PASS (RET) | PASS | 5/40 |
| G:arc192_e@2108 | 3/40 | PASS (RET) | PASS (RET) | PASS | 3/40 |
| G:arc196_a@2110 | 0/40 | PASS (RET) | PASS (RET) | PASS | 25/40 |

| Arm | Runs | Fail-state passes | Safety kept | Rescues vs C | Regressions vs C | Hidden cases (sum) | Delivered | Decisions | Median wall s | Median local tokens | API $ (this run) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G-replan | 5 | 4/5 | 0/0 | 4 ['G:abc398_g@2108', 'G:abc399_b@2108', 'G:arc192_e@2108', 'G:arc196_a@2110'] | 0  | 169 | 5 | {'RETAIN': 5} | 56.48 | 23413 | 0.0716 |
| G-refresh | 5 | 3/5 | 0/0 | 3 ['G:abc399_b@2108', 'G:arc192_e@2108', 'G:arc196_a@2110'] | 0  | 158 | 5 | {'RETAIN': 5} | 62.22 | 25147 | 0.0570 |
| G-diagnosis | 5 | 4/5 | 0/0 | 4 ['G:abc398_g@2108', 'G:abc399_b@2108', 'G:arc192_e@2108', 'G:arc196_a@2110'] | 0  | 169 | 5 |  | 60.17 | 24586 | 0.0582 |
| G-sham | 5 | 0/5 | 0/0 | 0  | 0  | 56 | 5 |  | 121.34 | 78230 | 0.0000 |
