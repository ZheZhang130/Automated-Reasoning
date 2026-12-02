# Condition F Offline Evaluation (Official C Submissions)

Generated: `2026-12-02T05:31:34Z`

## Cohort Census

- Official C runs inspected: **180** (across 60 `final-main` tasks)
- Prior Codex statement-only banks available: **35** total (**20** overlap `final-main`, covering **60** C runs)
- Official C public-pass/hidden-fail (PPHF) submissions: **19** total = **13** on 8 banked tasks + **6** on 2 bankless tasks (`abc388_d` ×3, `abc392_f` ×3)
- Official C hidden-passing submissions on banked tasks (false-alarm safety set): **32**
- Official C never-passed-public runs on banked tasks (gate unreachable live): **12** with submission, **3** missing submission

## Detection on C PPHF and False Alarms on C Hidden-Pass (Old Gate vs Fixed Gate)

| Gate | Mode | PPHF Detected (banked n=13) | PPHF Detected (all n=19) | WA Caught | TLE Caught | Hidden-Pass FA (n=32) | FA: Semantic | FA: RE | FA: Hard TLE | Near-Limit Logged | Median Wall (s) | Mean Wall (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Old (D2) | `inputs-stress` | 4/13 (30.8%) | 4/19 (21.1%) | 1/10 | 3/3 | 0/32 | 0 | 0 | 0 | 0 | 1.391 | 1.836 |
| Old (D2) | `property` | 8/13 (61.5%) | 8/19 (42.1%) | 5/10 | 3/3 | 0/32 | 0 | 0 | 0 | 0 | 7.234 | 7.384 |
| Old (D2) | `oracle` | 10/13 (76.9%) | 10/19 (52.6%) | 7/10 | 3/3 | 0/32 | 0 | 0 | 0 | 0 | 1.375 | 1.862 |
| Fixed (F) | `stress` | 4/13 (30.8%) | 4/19 (21.1%) | 1/10 | 3/3 | 0/32 | 0 | 0 | 0 | 0 | 2.172 | 2.799 |
| Fixed (F) | `property` | 8/13 (61.5%) | 8/19 (42.1%) | 5/10 | 3/3 | 0/32 | 0 | 0 | 0 | 0 | 8.296 | 8.497 |
| Fixed (F) | `sham` | 8/13 (61.5%) | 8/19 (42.1%) | 5/10 | 3/3 | 0/32 | 0 | 0 | 0 | 0 | 8.125 | 8.49 |
| Fixed (F) | `oracle` | 11/13 (84.6%) | 11/19 (57.9%) | 8/10 | 3/3 | 0/32 | 0 | 0 | 0 | 0 | 2.204 | 2.819 |

- **Sham firing parity with fixed `property`:** `exact_match=True` (45 runs checked, 0 mismatches).

## Per-Submission Breakdown: C PPHF States (n=13 banked)

| Run | Hidden | Old `property` | Fixed `property` | Fixed `stress` | Fixed `oracle` | Fixed `property` Witness & Files | Wall (s) |
|---|---|---|---|---|---|---|---:|
| `lcb-atcoder-abc387_f-C-s2110` | 33/40 (TLE) | TLE | TLE | TLE | TLE | TLE (stress, 8576B; files: case1.in (8576B)) | 23.297 |
| `lcb-atcoder-abc391_d-C-s2108` | 30/40 (WA) | postcondition | postcondition | silent | oracle_mismatch | postcondition POST-4 (small, 52B; files: case1.in (52B)) | 9.0 |
| `lcb-atcoder-abc391_d-C-s2109` | 30/40 (WA) | postcondition | postcondition | silent | oracle_mismatch | postcondition POST-4 (metamorphic, 43B; files: case1.in (43B)) | 8.828 |
| `lcb-atcoder-abc394_f-C-s2108` | 38/40 (WA) | silent | silent | silent | silent | — (silent) | 7.859 |
| `lcb-atcoder-abc394_f-C-s2110` | 38/40 (WA) | silent | silent | silent | silent | — (silent) | 7.969 |
| `lcb-atcoder-abc397_b-C-s2109` | 8/40 (WA) | postcondition | postcondition | silent | oracle_mismatch | postcondition POST-3 (small, 1B; files: case1.in (1B)) | 3.203 |
| `lcb-atcoder-abc398_g-C-s2108` | 28/40 (WA) | postcondition | postcondition | TLE | oracle_mismatch | postcondition POST-3 (small, 8B; files: case1.in (8B)) | 15.422 |
| `lcb-atcoder-abc398_g-C-s2109` | 39/40 (WA) | postcondition | postcondition | silent | oracle_mismatch | postcondition POST-3 (small, 4B; files: case1.in (4B)) | 8.516 |
| `lcb-atcoder-abc398_g-C-s2110` | 38/40 (WA) | silent | silent | silent | oracle_mismatch | — (silent) | 8.594 |
| `lcb-atcoder-abc399_e-C-s2109` | 39/40 (WA) | silent | silent | silent | oracle_mismatch | — (silent) | 6.219 |
| `lcb-atcoder-arc191_d-C-s2108` | 38/40 (WA) | silent | silent | silent | oracle_mismatch | — (silent) | 8.296 |
| `lcb-atcoder-arc192_e-C-s2109` | 35/40 (TLE) | TLE | TLE | TLE | TLE | TLE (stress, 44B; files: case1.in (44B)) | 10.375 |
| `lcb-atcoder-arc192_e-C-s2110` | 35/40 (TLE) | TLE | TLE | TLE | TLE | TLE (stress, 44B; files: case1.in (44B)) | 10.375 |

## Bankless C PPHF States (no prior Codex bank; n=6)

| Run | Hidden | Verdict Counts |
|---|---|---|
| `lcb-atcoder-abc388_d-C-s2108` | 38/40 (WA) | `{'AC': 38, 'WA': 2}` |
| `lcb-atcoder-abc388_d-C-s2109` | 38/40 (WA) | `{'AC': 38, 'WA': 2}` |
| `lcb-atcoder-abc388_d-C-s2110` | 38/40 (WA) | `{'AC': 38, 'WA': 2}` |
| `lcb-atcoder-abc392_f-C-s2108` | 38/40 (RE) | `{'AC': 38, 'RE': 2}` |
| `lcb-atcoder-abc392_f-C-s2109` | 38/40 (RE) | `{'AC': 38, 'RE': 2}` |
| `lcb-atcoder-abc392_f-C-s2110` | 38/40 (RE) | `{'AC': 38, 'RE': 2}` |

## Hidden-Passing Safety Set Findings (False Alarms or Near-Limit Warnings)

Zero false alarms and zero near-limit warnings across all 32 hidden-passing C submissions.
