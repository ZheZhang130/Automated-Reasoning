| State | live C | G-replan | G-refresh | G-diagnosis | G-sham | F-property | F-stress | F-sham | F-oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F:abc394_f@2108 | 34/40 | · | · | · | · | 38/40 | 34/40 | 34/40 | 34/40 |
| F:abc397_b@2109 | 8/40 | · | · | · | · | PASS | 8/40 | 8/40 | PASS |
| Fs:abc387_f@2110 | PASS | · | · | · | · | PASS | · | · | · |
| Fs:abc391_d@2108 | PASS | · | · | · | · | PASS | · | · | · |
| Fs:arc191_a@2108 | PASS | · | · | · | · | PASS | · | · | · |
| G:abc399_b@2108 | 5/40 | PASS (RET) | PASS (RET) | PASS | 5/40 | · | · | · | · |
| G:arc192_e@2108 | 3/40 | PASS (RET) | PASS (RET) | PASS | 3/40 | · | · | · | · |

| Arm | Runs | Fail-state passes | Safety kept | Rescues vs C | Regressions vs C | Hidden cases (sum) | Delivered | Decisions | Median wall s | Median local tokens | API $ (this run) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G-replan | 2 | 2/2 | 0/0 | 2 ['G:abc399_b@2108', 'G:arc192_e@2108'] | 0  | 80 | 2 | {'RETAIN': 2} | 36.955 | 16418 | 0.0242 |
| G-refresh | 2 | 2/2 | 0/0 | 2 ['G:abc399_b@2108', 'G:arc192_e@2108'] | 0  | 80 | 2 | {'RETAIN': 2} | 35.19 | 16169 | 0.0185 |
| G-diagnosis | 2 | 2/2 | 0/0 | 2 ['G:abc399_b@2108', 'G:arc192_e@2108'] | 0  | 80 | 2 |  | 35.585 | 16356 | 0.0184 |
| G-sham | 2 | 0/2 | 0/0 | 0  | 0  | 8 | 2 |  | 106.805 | 73799 | 0.0000 |
| F-property | 5 | 1/2 | 3/3 | 1 ['F:abc397_b@2109'] | 0  | 198 | 2 |  | 37.23 | 13733 | 0.0000 |
| F-stress | 2 | 0/2 | 0/0 | 0  | 0  | 42 | 0 |  | 39.735 | 10104 | 0.0000 |
| F-sham | 2 | 0/2 | 0/0 | 0  | 0  | 42 | 2 |  | 46.32 | 12905 | 0.0000 |
| F-oracle | 2 | 1/2 | 0/0 | 1 ['F:abc397_b@2109'] | 0  | 74 | 2 |  | 89.335 | 70456 | 0.0000 |
