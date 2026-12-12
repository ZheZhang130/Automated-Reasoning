| State | live C | F-property | F-stress | F-sham | F-oracle | F-property-v2 | F-sham-v2 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F:abc391_d@2111 | 30/40 | 30/40 | 30/40 | 30/40 | 25/40 | 30/40 | 30/40 |
| F:abc394_f@2111 | 34/40 | 37/40 | 34/40 | 34/40 | 38/40 | 37/40 | 34/40 |
| F:abc397_b@2113 | 8/40 | 8/40 | 8/40 | 8/40 | PASS | 8/40 | 8/40 |
| Fs:abc391_d@2113 | PASS | PASS | · | · | · | · | · |
| Fs:abc397_b@2112 | PASS | PASS | · | · | · | · | · |

| Arm | Runs | Fail-state passes | Safety kept | Rescues vs C | Regressions vs C | Hidden cases (sum) | Delivered | Decisions | Median wall s | Median local tokens | API $ (this run) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-property | 5 | 0/3 | 2/2 | 0  | 0  | 155 | 3 |  | 80.62 | 20932 | 0.0000 |
| F-stress | 3 | 0/3 | 0/0 | 0  | 0  | 72 | 0 |  | 60.92 | 13056 | 0.0000 |
| F-sham | 3 | 0/3 | 0/0 | 0  | 0  | 72 | 3 |  | 67.59 | 13201 | 0.0000 |
| F-oracle | 3 | 1/3 | 0/0 | 1 ['F:abc397_b@2113'] | 0  | 103 | 3 |  | 93.95 | 92777 | 0.0000 |
| F-property-v2 | 3 | 0/3 | 0/0 | 0  | 0  | 75 | 3 |  | 94.25 | 44994 | 0.0000 |
| F-sham-v2 | 3 | 0/3 | 0/0 | 0  | 0  | 72 | 3 |  | 67.55 | 13201 | 0.0000 |
