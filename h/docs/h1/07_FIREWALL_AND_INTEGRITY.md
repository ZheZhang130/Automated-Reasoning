# Validation Firewall, Baseline Integrity & Repository Audit

## 1. Independent Validation Cohort Protection (103 Reserved Tasks)

Before any H1 development, model execution, or threshold inspection began, the 20-task independent validation cohort for Monday's final `B / C+ / G / H` benchmark (seeds `2108`, `2109`, `2110`; `240` scheduled cells) was designated outcome-blind using permitted reservation/census metadata only.

- **Protected holdout reservation:** `103` tasks (`31` easy, `25` medium, `47` hard). Sorted full-ID list SHA-256 (UTF-8, LF-joined, no trailing LF): `8d7f7332f5b1e53cb0ebeeac412fd2b076ab304b0ca2af3f24807b56a90820dd`.
- **Restricted local validation manifest:** Stored outside the Git repository and outside all development model contexts with user/SYSTEM/Administrators-only ACL. Manifest SHA-256: `efddf6e55e1232b022069c8a4d6222e5c0184be54f99c8996ac96c0e3af53249`.
- **Deterministic selection & replacement algorithm:** Intersect the 103 reserved IDs with census records having `screen_ok == true` (`99` tasks; `4` screen-failing tasks excluded). Within each difficulty, sort by shard recency (`test6.jsonl`, `test5.jsonl`, `test4.jsonl`, `test3.jsonl`), then ascending `sha256('2108:fg3-holdout:<difficulty>:<full_task_id>')`, then ascending `task_id`. Select the first `4` easy, `8` medium, and `8` hard tasks; the remaining screen-passing suffix per difficulty forms the deterministic replacement order.

| Stratum / Property | Selected Validation Cohort | Ordered Replacement Pool |
|---|---:|---:|
| Total | **20** | **79** |
| Easy / Medium / Hard | `4` / `8` / `8` | `27` / `16` / `36` |
| `test6.jsonl` / `test5.jsonl` / `test4.jsonl` / `test3.jsonl` | `3` / `15` / `2` / `0` | `0` / `43` / `26` / `10` |
| Screen pass / Screen fail | `20` / `0` | `79` / `0` |

- **Zero-overlap & zero-exposure attestation:**
  - Consumed task union across all prior project studies (`final-study`, `fg-study`, `fg2-study`, `fg3-study`, `fg4`, `fg5`, `enhanced_de`, `reasoning-effectiveness`, `eval-v2`, `lcb-v1`): **169 tasks**.
  - Overlap between all `169` consumed tasks and all `103` reserved tasks: **`0`**.
  - Overlap between all H1 manifests (`h1_phase1_disjoint_42`, `h2_disjoint_reserve_43`, `h1_phase2_live_16`, `h1_phase2_live_24`, `h1_phase2_seed2109_10`, `h1_fidelity_4`, C+ smoke) and all `103` reserved tasks: **`0`**.
  - Reserved tasks staged, queried, read, or run during H1: **`0`**.
  - Reserved task IDs appearing anywhere in `h/` or `h/docs/h1/`: **`0`** (verified by automated scan).

## 2. Canonical A–G Baseline Integrity

- **Canonical anchor preserved unchanged:** `feat/csc2108-h` branched cleanly from `feat/csc2108-fg3-final` (`aac8eb55d0e9296bb4b08effcd1a46723a547659`).
- **Zero modifications to frozen directories:** Verified `git diff aac8eb55d0e9296bb4b08effcd1a46723a547659 -- fg guided_agent local_eval_v2 local_baseline local_agent local_optimization judge planning_frontier contract_frontier enhanced_de results FINALIZATION_MANIFEST.json` is **completely empty** (all H1 additions live exclusively under `h/`).
- **Pre-existing historical archive note:** As documented in `machine_readiness.md`, all 38 `local_optimization/final_selection.json` runtime hashes, all 106 FG3 freeze execution file hashes, and all 11 prompt hashes match `aac8eb55` byte-for-byte. (Three `guided_agent` files — `providers.py`, `test_guided.py`, `test_pass3.py` — already differed at `aac8eb55` relative to the earlier official A–E commit `fcc554c2` due to FG3 additions and were untouched by H1.)
- **Regression test verification:** `61/61` H + C+ tests (`h.test_h`, `h.test_c_plus`) and `245/245` FG tests pass cleanly.

## 3. Export Sanitization & Repository Organization

- **Sanitization scan (`h/audit_h1_export.py`):** Verified zero occurrences of any of the 103 reserved IDs, zero raw local drive or user-home paths, zero API keys/secrets, zero raw hidden test suites, and zero unredacted provider payloads in `h/docs/h1/` and `h/docs/h1/exports/`.
- **Branch & worktree hygiene:**
  - Single H integration branch `feat/csc2108-h` checked out in dedicated worktree `ar-h`, leaving all prior canonical branches (`master`, `feat/csc2108-fg3-final`, `feat/csc2108-fg5-f`, `feat/csc2108-final-evaluation`) and existing study roots untouched.
  - No destructive cleanup performed. Cleanup proposal for post-benchmark archival remains unchanged from `BRANCH_INVENTORY.md`.
  - `master` updated only with a safe, non-invasive H1 progress pointer in `README.md` (explicitly noting H1 is an interim development pass, not final H or validation).
