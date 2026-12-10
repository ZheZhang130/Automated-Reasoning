<!-- Independent read-only final audit by Codex CLI 0.172 (gpt-6.2-astra, reasoning high) of feat/csc2108-fg4-f @ 3dcab00. The chronology error it found was corrected in 05_RESULTS_RECOMMENDATION.md and 01_DESIGN_PREREG.md. -->
# FG4 final audit

**Verdict — Retain F3-A4.** The raw pass counts reproduce, the pre-registered rule selects F3-A4, and validation scoring stayed sealed. The report gives the wrong pre-registration time.

1. **Minor chronology error.** On Dec 9, Git records the validation cohort at **20:42:41 UTC** (`6ce775f`), the design at **20:49:34** (`283cc17`), and the dev cohort at **20:51:13** (`975bb01`). The report dates the design to about 21:20 UTC. Validation C started at **20:47:06**. Two C runs had finished by the design commit, but hidden scoring was still sealed. Both cohort manifests match their committed versions. The dev cohort and design preceded the first F4 intervention at **21:39:26**, including archived attempts. The dev C and F3 comparator outcomes were already known. [Results](<E:/VS Code Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/05_RESULTS_RECOMMENDATION.md>) · [Pre-registration](<E:/VS Code Projects/CSC2108Project/Automated-Reasoning/fg/docs/fg4/01_DESIGN_PREREG.md>)

2. **Infrastructure affects the dev screen.** Both TDD variants passed advancement criteria 1, 2 and 5 on all 45 assigned states. Dropping the two states with a final infrastructure error reduces local TDD’s gain over C from **+4 to +3**, below the advancement threshold. The report discloses this sensitivity, the resets and retries, and the eligible dev escalation fork omitted after a retry. It also discloses A4’s selection after inspecting pilot stress outcomes, the consumed and failure-enriched dev tasks, and single draws on small, task-clustered cohorts. Retention is supported as a benchmark decision. Validation itself favored TDD by one cell.

3. **All hidden-pass counts match.** I counted `status == "pass"` in the raw eval records and paired by task and seed.

   | Cohort | C | F3-A4 | F4-stress | F4-tdd | F4-tdd-esc |
   |---|---:|---:|---:|---:|---:|
   | Dev, 45 states | 12 | 29 | 13 | 16 | 24 |
   | Validation, 27 states | 10 | 11 | 10 | 12 | 12 |

   Dev F3-A4 reconstructs as **19/23** from `f3dv`, **4/4** from `f3ds`, **6/6** from `pilot-fv`, and **0/12** carried from C where F3 could never trigger. Dev escalation combines 12 forks with 33 TDD carryovers. Validation had zero escalation points. Both TDD variants had **zero regressions**, but gained only **+2 over C** (required +3) and **+1 over F3-A4** (required +2, or at least matching passes at 25% lower cold cost). The analyzer’s cold-cost saving was **1.5%**. [Dev analyzer](<E:/CSC2108Local/fg3-study/reports/ana-f4dev-final.json>) · [Validation analyzer](<E:/CSC2108Local/fg3-study/reports/ana-f4val.json>)

4. **Seal, holdout and code checks pass.** On Dec 10 UTC, the last live validation arm finished at **04:12:51**, `chains.log` records unsealing at **04:13:07**, and the earliest validation `evaluated_utc` is **04:13:13**. None of the nine validation tasks overlap the 103 reserved IDs or the prior consumed and pilot task lists. All six specified G3/F3 definition files are identical between `db82a38` and audited HEAD `3dcab00`, with no intervening branch commits touching them. [Chain log](<E:/CSC2108Local/fg3-study/ops-logs/chains.log>) · [Holdout reservation](<E:/CSC2108Local/fg3-study/plans/holdout-reservation.json>)
