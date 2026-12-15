# Branch inventory

Repository organization after the final independent validation (2026-12-15). `master` is the entry point and
contains the A–E, F/G, Condition H and final-validation evidence. Branches are either **retained** (canonical or
unmerged work) or **archived**. Archived means fully contained in a retained branch: the tip was preserved as an
annotated `archive/*` tag, then the branch was deleted from `origin`. No commit was lost, and every SHA link
still resolves.

Restore an archived branch with `git push origin archive/<name>^{commit}:refs/heads/<branch>`.

## Retained branches

| Branch | Tip | Role |
| --- | --- | --- |
| `master` | `f28be04c7a9246fbc5a71442fafd3b96fcef9f41` | project entry point: README, A–E, F/G, H and final-validation results (merges `feat/csc2108-h`) |
| `feat/csc2108-h` | `02f5dab1a25d00252582a867bdc749a2df606d40` | Condition H and C+ development (H1/H2), the validation campaign code (`h/monday`), and `results/final-validation` |
| `feat/csc2108-fg3-final` | `aac8eb55d0e9296bb4b08effcd1a46723a547659` | canonical frozen F/G execution, FG3 research and the historical A–G export |
| `feat/csc2108-final-evaluation` | `b4d944ce78efd53c1b712275c1c713441aac36e4` | canonical original A–E benchmark export |
| `feat/csc2108-fg5-f` | `d851b98eda8cd5660c8da8cf7403986786be5440` | FG4/FG5 final F investigations and selection (not merged into master; its `fg/` changes postdate the frozen FG3 code) |
| `feat/csc2108-contract-diagnosis-pass2` | `900d33f7c10c6cf24dc647e12033b9dffc9024c2` | full A–E development history, passes 1–4 |
| `judge` | `fe977f75d6ea066f264e9af8f9279d55f36b7b54` | team judge development (teammate branch) |
| `orchestration` | `21a3e5f8523a4121a758b081f99499ce12da4277` | teammates' orchestration material (has commits outside the indexed evidence; left for its owners) |

`master`'s tip is the merge commit that brings in `feat/csc2108-h` (see `git log master`).

## Archived branches (tags)

| Former branch | Archive tag | Tip | Contained in | Role |
| --- | --- | --- | --- | --- |
| `fg3-ana-impl` | `archive/fg3-ana-impl` | `377241aaec22657e15ddd9d561dbdba577edf0a4` | `master` | FG3 worker branch (landed) |
| `fg3-bench-impl` | `archive/fg3-bench-impl` | `fcbff7db2da147bcbb73d2e41017824f66dbdf1a` | `master` | FG3 worker branch (landed) |
| `fg3-export` | `archive/fg3-export` | `b7847ade97abaf90c3f0ebf0ec28956c2db300af` | `master` | FG3 worker branch (landed) |
| `fg3-f-impl` | `archive/fg3-f-impl` | `e24c14752b77ae1d9ea9e476cd47a6d056ca301a` | `master` | FG3 worker branch (landed) |
| `fg3-g-impl` | `archive/fg3-g-impl` | `72d1db87431d96a6f3130ee69a759ca78c49d9ed` | `master` | FG3 worker branch (landed) |
| `fg3-launch-fix` | `archive/fg3-launch-fix` | `a13e606e81c6547b548f074d7c9654639fbd5aaf` | `master` | FG3 worker branch (landed) |
| `fg3-pool-impl` | `archive/fg3-pool-impl` | `e2af37d73c20972a8d13c3bb45514ad3813db8b7` | `master` | FG3 worker branch (landed) |
| `fg4-headroom` | `archive/fg4-headroom` | `b753d9dc4a3a2a5499d03c02ee59e14812c8f36a` | `feat/csc2108-fg5-f` | FG4 worker branch (landed in FG4/FG5) |
| `fg4-impl` | `archive/fg4-impl` | `7bed843dc89ad83c13b32c8664c74cfd672b3381` | `feat/csc2108-fg5-f` | FG4 worker branch (landed in FG4/FG5) |
| `fg4-joint` | `archive/fg4-joint` | `fcf0b7ef5c9cc35eb6ec0a7faabba34b47826de6` | `feat/csc2108-fg5-f` | FG4 worker branch (landed in FG4/FG5) |
| `fg5-impl` | `archive/fg5-impl` | `4ff9a4e2e57adfe71ec0cf83370aff1c5ef1e7c4` | `feat/csc2108-fg5-f` | FG5 worker branch (landed in FG5) |
| `feat/csc2108-eval-prep` | `archive/csc2108-eval-prep` | `46f40db96f1fbc7eec9c60806d7049d56f47d3c7` | `master` | A–E evaluation preparation |
| `feat/csc2108-fg4-f` | `archive/csc2108-fg4-f` | `aa2e7f0b9c7c3261aeaf456c0bf25ab206caf501` | `feat/csc2108-fg5-f` | FG4 research and export |
| `feat/csc2108-enhanced-d-e-v2` | `archive/csc2108-enhanced-d-e-v2` | `7a86e53d577a090df2f995c4f1a771f31757b674` | `master` | enhanced D/E research and export |
| `feat/csc2108-fg-exploration` | `archive/csc2108-fg-exploration` | `c8361f52807bdd83eb38a87b460417e3d3379f2b` | `master` | FG1 research and export |
| `feat/csc2108-fg2-augmentation` | `archive/csc2108-fg2-augmentation` | `81599a93b0b1c54dc8b86cc02b5b768de81bb948` | `master` | FG2 research and export |
| `feat/csc2108-final-agent` | `archive/csc2108-final-agent` | `6f7710d648d36ef34b191e2b8d5336c85603b263` | `master` | integrated final agent and configuration |
| `feat/csc2108-local-agent-final` | `archive/csc2108-local-agent-final` | `6caa066b5cba76ef577501f86e01fbdc139b9b57` | `master` | portable frozen local runtime |
| `feat/csc2108-local-eval-v2` | `archive/csc2108-local-eval-v2` | `d0fb8756a54e7d7fb1f136b6a5de4a2257b3a4b9` | `master` | local coding baseline |
| `feat/csc2108-mini-swe-local-pilot` | `archive/csc2108-mini-swe-local-pilot` | `b978b7f150a52563da9a5f33568136fc792ee5bb` | `master` | local coding pilot |
| `feat/csc2108-qwen-local-optimization` | `archive/csc2108-qwen-local-optimization` | `f6ba40c6f284eb27c899fce60ffa1e73cdb36e26` | `master` | local optimization and frozen control selection |
| `feat/csc2108-reasoning-effectiveness` | `archive/csc2108-reasoning-effectiveness` | `d5ec2e2a10b9d1bae5354f8407d6eb500ddff280` | `master` | reasoning-effectiveness integration |

Older archive tags (`archive/csc2108-agent-delivery-followup`, `-extended-evaluation`, `-local-pilot`,
`-one-shot-ablation`, `-qwen-optimization`) predate this cleanup and are unchanged.

## Immutable reference points

| Evidence | Commit |
| --- | --- |
| A–E execution / export | `bf160d8958549e2c0957b4be1034fa6905201d0f` / `b4d944ce78efd53c1b712275c1c713441aac36e4` |
| F/G mechanisms and initial launcher | `736032265ab9017bf7e6f7951c7a163a0cc332cf` |
| Historical A–G export | `aac8eb55d0e9296bb4b08effcd1a46723a547659` |
| Final F mechanism decision (FG5) | `d851b98eda8cd5660c8da8cf7403986786be5440` |
| H1 / H2-prep handoffs | `656ba4275267725f661a6beeb924e095fb016a39` / `f65ba81105d28a21235c43cfdd2bbec30d89b4f5` |
| H and C+ freeze; final-validation execution commit | `01d8e583cf846c24c62b37e7c381b1b96477f59a` |
| Final-validation results package | `02f5dab1a25d00252582a867bdc749a2df606d40` |
