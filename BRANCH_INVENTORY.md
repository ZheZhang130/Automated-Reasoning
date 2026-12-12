# Branch inventory

Snapshot of local and fetched remote refs before historical F/G consolidation. The remote advertised `master` as its default.
A zero unique count means the tip is reachable from at least one indexed evidence branch. Existing branches remain available.

| Ref | Head | Upstream | Commits outside indexed evidence | Role |
| --- | --- | --- | ---: | --- |
| `feat/csc2108-contract-diagnosis-pass2` | `900d33f7c10c6cf24dc647e12033b9dffc9024c2` | `origin/feat/csc2108-contract-diagnosis-pass2` | 0 | completed archive, diagnosis and contract investigation |
| `feat/csc2108-dv2-ev2-research` | `b4d944ce78efd53c1b712275c1c713441aac36e4` | `?` | 0 | local alias of the official A?E export, locked worktree |
| `feat/csc2108-enhanced-d-e-v2` | `7a86e53d577a090df2f995c4f1a771f31757b674` | `origin/feat/csc2108-enhanced-d-e-v2` | 0 | completed archive, enhanced D/E research and export |
| `feat/csc2108-fg-exploration` | `c8361f52807bdd83eb38a87b460417e3d3379f2b` | `origin/feat/csc2108-fg-exploration` | 0 | completed archive, FG1 research and export |
| `feat/csc2108-fg-f-gemini` | `24561960436007c546b58cd38756e2de8741a1a1` | `?` | 0 | landed worker history, preserve as archive |
| `feat/csc2108-fg2-augmentation` | `81599a93b0b1c54dc8b86cc02b5b768de81bb948` | `origin/feat/csc2108-fg2-augmentation` | 0 | completed archive, FG2 research and export |
| `feat/csc2108-fg2-f-gemini` | `f585f7f3c3836cd1dbb781b3471bef13d2ed4d58` | `?` | 0 | landed worker history, preserve as archive |
| `feat/csc2108-fg2-g-gemini` | `81599a93b0b1c54dc8b86cc02b5b768de81bb948` | `?` | 0 | landed worker history, preserve as archive |
| `feat/csc2108-fg3-final` | `736032265ab9017bf7e6f7951c7a163a0cc332cf` | `origin/feat/csc2108-fg3-final` | 0 | canonical frozen F/G execution and FG3 research |
| `feat/csc2108-fg4-f` | `aa2e7f0b9c7c3261aeaf456c0bf25ab206caf501` | `origin/feat/csc2108-fg4-f` | 0 | completed archive, FG4 research and export |
| `feat/csc2108-fg5-f` | `d851b98eda8cd5660c8da8cf7403986786be5440` | `origin/feat/csc2108-fg5-f` | 0 | completed research, final F selection |
| `feat/csc2108-final-agent` | `6f7710d648d36ef34b191e2b8d5336c85603b263` | `origin/feat/csc2108-final-agent` | 0 | completed archive, integrated final agent and configuration |
| `feat/csc2108-final-evaluation` | `b4d944ce78efd53c1b712275c1c713441aac36e4` | `origin/feat/csc2108-final-evaluation` | 0 | canonical historical evidence, original A?E |
| `feat/csc2108-local-agent-final` | `6caa066b5cba76ef577501f86e01fbdc139b9b57` | `origin/feat/csc2108-local-agent-final` | 0 | completed archive, portable frozen runtime |
| `feat/csc2108-local-eval-v2` | `d0fb8756a54e7d7fb1f136b6a5de4a2257b3a4b9` | `origin/feat/csc2108-local-eval-v2` | 0 | completed archive, local coding baseline |
| `feat/csc2108-mini-swe-local-pilot` | `b978b7f150a52563da9a5f33568136fc792ee5bb` | `origin/feat/csc2108-mini-swe-local-pilot` | 0 | completed archive, local coding pilot |
| `feat/csc2108-qwen-local-optimization` | `f6ba40c6f284eb27c899fce60ffa1e73cdb36e26` | `origin/feat/csc2108-qwen-local-optimization` | 0 | completed archive, local optimization and frozen control selection |
| `feat/csc2108-reasoning-effectiveness` | `d5ec2e2a10b9d1bae5354f8407d6eb500ddff280` | `origin/feat/csc2108-reasoning-effectiveness` | 0 | completed archive, reasoning-effectiveness integration |
| `fg3-ana-impl` | `377241aaec22657e15ddd9d561dbdba577edf0a4` | `origin/fg3-ana-impl` | 0 | landed worker history, preserve as archive |
| `fg3-bench-impl` | `fcbff7db2da147bcbb73d2e41017824f66dbdf1a` | `origin/fg3-bench-impl` | 0 | landed worker history, preserve as archive |
| `fg3-export` | `b7847ade97abaf90c3f0ebf0ec28956c2db300af` | `origin/fg3-export` | 0 | landed worker history, preserve as archive |
| `fg3-f-impl` | `e24c14752b77ae1d9ea9e476cd47a6d056ca301a` | `origin/fg3-f-impl` | 0 | landed worker history, preserve as archive |
| `fg3-g-impl` | `72d1db87431d96a6f3130ee69a759ca78c49d9ed` | `origin/fg3-g-impl` | 0 | landed worker history, preserve as archive |
| `fg3-launch-fix` | `a13e606e81c6547b548f074d7c9654639fbd5aaf` | `origin/fg3-launch-fix` | 0 | landed worker history, preserve as archive |
| `fg3-pool-impl` | `e2af37d73c20972a8d13c3bb45514ad3813db8b7` | `origin/fg3-pool-impl` | 0 | landed worker history, preserve as archive |
| `fg4-headroom` | `b753d9dc4a3a2a5499d03c02ee59e14812c8f36a` | `origin/fg4-headroom` | 0 | landed worker history, preserve as archive |
| `fg4-impl` | `7bed843dc89ad83c13b32c8664c74cfd672b3381` | `origin/fg4-impl` | 0 | landed worker history, preserve as archive |
| `fg4-joint` | `fcf0b7ef5c9cc35eb6ec0a7faabba34b47826de6` | `origin/fg4-joint` | 0 | landed worker history, preserve as archive |
| `fg5-impl` | `4ff9a4e2e57adfe71ec0cf83370aff1c5ef1e7c4` | `?` | 0 | landed worker history, preserve as archive |
| `master` | `e68d33d885f6d2bab15b32ab32cd6c21ead88b16` | `origin/master` | 0 | project entry point |
| `orchestration` | `a42aaff85ff43f18e51d4a7ff2e770e4095b4637` | `origin/orchestration` | 0 | historical development, tip reachable from indexed evidence |
| `bundle/fg4-impl` | `bff0810c58f1f11df222873e70127509b63ec43a` | `?` | 0 | historical development, tip reachable from indexed evidence |
| `origin/feat/csc2108-contract-diagnosis-pass2` | `900d33f7c10c6cf24dc647e12033b9dffc9024c2` | `?` | 0 | completed archive, diagnosis and contract investigation |
| `origin/feat/csc2108-enhanced-d-e-v2` | `7a86e53d577a090df2f995c4f1a771f31757b674` | `?` | 0 | completed archive, enhanced D/E research and export |
| `origin/feat/csc2108-eval-prep` | `46f40db96f1fbc7eec9c60806d7049d56f47d3c7` | `?` | 0 | historical development, tip reachable from indexed evidence |
| `origin/feat/csc2108-fg-exploration` | `c8361f52807bdd83eb38a87b460417e3d3379f2b` | `?` | 0 | completed archive, FG1 research and export |
| `origin/feat/csc2108-fg2-augmentation` | `81599a93b0b1c54dc8b86cc02b5b768de81bb948` | `?` | 0 | completed archive, FG2 research and export |
| `origin/feat/csc2108-fg3-final` | `736032265ab9017bf7e6f7951c7a163a0cc332cf` | `?` | 0 | canonical frozen F/G execution and FG3 research |
| `origin/feat/csc2108-fg4-f` | `aa2e7f0b9c7c3261aeaf456c0bf25ab206caf501` | `?` | 0 | completed archive, FG4 research and export |
| `origin/feat/csc2108-fg5-f` | `d851b98eda8cd5660c8da8cf7403986786be5440` | `?` | 0 | completed research, final F selection |
| `origin/feat/csc2108-final-agent` | `6f7710d648d36ef34b191e2b8d5336c85603b263` | `?` | 0 | completed archive, integrated final agent and configuration |
| `origin/feat/csc2108-final-evaluation` | `b4d944ce78efd53c1b712275c1c713441aac36e4` | `?` | 0 | canonical historical evidence, original A?E |
| `origin/feat/csc2108-local-agent-final` | `6caa066b5cba76ef577501f86e01fbdc139b9b57` | `?` | 0 | completed archive, portable frozen runtime |
| `origin/feat/csc2108-local-eval-v2` | `d0fb8756a54e7d7fb1f136b6a5de4a2257b3a4b9` | `?` | 0 | completed archive, local coding baseline |
| `origin/feat/csc2108-mini-swe-local-pilot` | `b978b7f150a52563da9a5f33568136fc792ee5bb` | `?` | 0 | completed archive, local coding pilot |
| `origin/feat/csc2108-qwen-local-optimization` | `f6ba40c6f284eb27c899fce60ffa1e73cdb36e26` | `?` | 0 | completed archive, local optimization and frozen control selection |
| `origin/feat/csc2108-reasoning-effectiveness` | `d5ec2e2a10b9d1bae5354f8407d6eb500ddff280` | `?` | 0 | completed archive, reasoning-effectiveness integration |
| `origin/fg3-ana-impl` | `377241aaec22657e15ddd9d561dbdba577edf0a4` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg3-bench-impl` | `fcbff7db2da147bcbb73d2e41017824f66dbdf1a` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg3-export` | `b7847ade97abaf90c3f0ebf0ec28956c2db300af` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg3-f-impl` | `e24c14752b77ae1d9ea9e476cd47a6d056ca301a` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg3-g-impl` | `72d1db87431d96a6f3130ee69a759ca78c49d9ed` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg3-launch-fix` | `a13e606e81c6547b548f074d7c9654639fbd5aaf` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg3-pool-impl` | `e2af37d73c20972a8d13c3bb45514ad3813db8b7` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg4-headroom` | `b753d9dc4a3a2a5499d03c02ee59e14812c8f36a` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg4-impl` | `7bed843dc89ad83c13b32c8664c74cfd672b3381` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg4-joint` | `fcf0b7ef5c9cc35eb6ec0a7faabba34b47826de6` | `?` | 0 | landed worker history, preserve as archive |
| `origin/fg5-impl` | `4ff9a4e2e57adfe71ec0cf83370aff1c5ef1e7c4` | `?` | 0 | landed worker history, preserve as archive |
| `origin/judge` | `fe977f75d6ea066f264e9af8f9279d55f36b7b54` | `?` | 0 | historical development, tip reachable from indexed evidence |
| `origin/master` | `e68d33d885f6d2bab15b32ab32cd6c21ead88b16` | `?` | 0 | project entry point |
| `origin/orchestration` | `21a3e5f8523a4121a758b081f99499ce12da4277` | `?` | 1 | unmerged history, preserve for review |

## Immutable reference points

A?E executed at `bf160d8958549e2c0957b4be1034fa6905201d0f` and exported at `b4d944ce78efd53c1b712275c1c713441aac36e4`.
F/G mechanisms and the initial launcher are preserved at `736032265ab9017bf7e6f7951c7a163a0cc332cf`. The final mechanism decision is at `d851b98eda8cd5660c8da8cf7403986786be5440`.

## Candidates for later physical cleanup

Review landed worker refs and duplicate local aliases after checking each worktree, upstream, and any detached-only commits.
Retain canonical source and evidence refs. Keep refs with unique commits or uncertain ownership until their owners review them.
The archive labels here are the complete cleanup for this campaign.
