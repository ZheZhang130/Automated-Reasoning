| State | live C | F-property | F-stress | F-sham | F-oracle |
| --- | --- | --- | --- | --- | --- |
| F:abc391_d@2109 | 30/40 | 30/40 | 30/40 | 30/40 | 30/40 |
| F:abc394_f@2108 | 34/40 | 38/40 | 34/40 | 34/40 | 34/40 |
| F:abc394_f@2110 | 36/40 | 36/40 | 36/40 | 36/40 | PASS |
| F:abc397_b@2109 | 8/40 | PASS | 8/40 | 8/40 | PASS |
| F:abc398_g@2110 | 30/40 | 30/40 | 30/40 | 30/40 | 31/40 |
| F:arc191_d@2109 | 37/40 | · | · | · | 37/40 |
| Fs:abc387_f@2110 | PASS | PASS | · | · | · |
| Fs:abc391_d@2108 | PASS | PASS | · | · | · |
| Fs:arc191_a@2108 | PASS | PASS | · | · | · |

| Arm | Runs | Fail-state passes | Safety kept | Rescues vs C | Regressions vs C | Hidden cases (sum) | Delivered | Decisions | Median wall s | Median local tokens | API $ (this run) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-property | 8 | 1/5 | 3/3 | 1 ['F:abc397_b@2109'] | 0  | 294 | 5 |  | 96.43 | 64518 | 0.0000 |
| F-stress | 5 | 0/5 | 0/0 | 0  | 0  | 138 | 0 |  | 59.69 | 12609 | 0.0000 |
| F-sham | 5 | 0/5 | 0/0 | 0  | 0  | 138 | 5 |  | 66.28 | 13036 | 0.0000 |
| F-oracle | 6 | 2/6 | 0/0 | 2 ['F:abc394_f@2110', 'F:abc397_b@2109'] | 0  | 212 | 6 |  | 160.33499999999998 | 154043 | 0.0000 |
