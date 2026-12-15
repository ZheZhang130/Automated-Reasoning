# Condition C+ — Augmented-Planning Control

Condition **C+** is our deliberately lightweight, generic additional-planning control for Monday's four-arm validation (`B`, `C+`, `G`, `H`). It tests whether giving the frontier one additional statement-and-plan-only reconsideration after a local failure — with zero code, execution diagnostics, failing cases, or specification evidence — accounts for G's gains.

## 1. Provisional Frozen Definition & Exact G3-Replan Comparison

- **Implementation:** `h/c_plus.py`, `h/runner_c_plus.py`, `h/ledger_h.py`, `h/test_c_plus.py` (committed at `341aec3`; zero modifications to frozen A–G files).
- **Inspect definition CLI:** `python -m h.runner_c_plus definition`.

| Dimension | Match to Frozen `G3-replan` | Deliberate C+ Control Difference |
|---|---|---|
| Upfront plan | Frozen C `plan-v1` (`f4f830d2...6da6`) and `inject-v1`. Author uses `gpt-6.2-sol`, medium, 8,000 completion tokens. | H1 smoke reused existing plans. The H1 authoring seam uses its own ledger. Monday must authorize one fresh shared artifact per task and bind both runners to it. |
| Local execution | Exact frozen-v6 (`qwen3.5:9b`, `16k` ctx, `4,096` out, `temp=0.2`, thinking off, `20` actions, `3` repair groups, `600 s` coding, `180 s`/req). | None. |
| Trigger & guards | Exact `g3_replan.is_qualifying_public_failure` and `g3_replan.check_local_budget_guard` at first qualifying public failure; frontier wait excluded from local clocks. | None. |
| Frontier call | At most `1` call: `gpt-6.2-sol`, `medium`, `6,000` completion cap, `300 s` timeout. | **Strict prompt isolation:** `frontier_messages(statement, plan_text)` accepts ONLY raw statement, original `plan-v1`, and generic public-failure notice. Zero candidate code, line numbers, failing inputs/outputs, tracebacks, or specs. |
| Decision & delivery | Byte-identical `DELIVERY_G3_MATCHED` wrapper (`c17e0e87...6689`); `KEEP` or unusable output makes no transcript change. | `REVISE` / `REPLACE` produces a standalone numbered algorithmic plan (`≤360` words target, prose only, no code blocks). No artificial always-rewrite requirement. |
| Accounting & resume | Same standard and conservative token rates ($2/M input and $10/M output, 6× conservative). | The H1 ledger can replay an identical request binding without a fresh charge. C+ has no batch-native resume and a changed trigger can produce a different request binding. |

### Cryptographic Fingerprints (SHA-256)

| Artifact | SHA-256 |
|---|---|
| Frozen `plan-v1` system prompt | `f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6` |
| C+ system prompt (`c-plus-v1`) | `64ae0425daec79438c76f816b60e6ea45fc8ec5ff101e4e5493a8602b3642051` |
| C+ user template | `baa92a836d5d83cc32fb6a89cb8dca50d4a44dcc587aa079087e1044a8eb8a0e` |
| C+ delivery template (`DELIVERY_G3_MATCHED`) | `c17e0e87c5f568b6beb5d55061062ebaee8ceb382fc63386a736e505bbfe6689` |

## 2. Offline Verification (`h/test_c_plus.py`)

All 16 C+ and H1-ledger tests passed. The package-qualified FG regression command discovered 262 tests, of which 246 passed and 16 were skipped. Frozen source hashes remained unchanged.

- Trigger fires only on first qualifying public failure; skips on first-try public pass and budget-guard refusal; enforces strict one-call cap across subsequent failures.
- **Sentinel isolation test:** distinctive candidate code, failing I/O, traceback, and spec sentinels are injected into local hook state and verified absent from outbound C+ API payloads.
- Scripted end-to-end fixture runs confirm both `KEEP` (transcript untouched) and `REVISED` (matched delivery injected right after the first public failure, within original budget).
- Ledger tests verify `350` req / `$60` fail-closed caps, distinct ledger refusal vs provider failure vs unusable output, concurrent pending-claim locking, and zero double-billing on resume.

## 3. Live Smoke Test Results (3 Consumed Tasks, Seed `2108`)

Executed live on vendored Ollama `0.40.19` (`127.0.0.1:11435`), Docker judge `csc2108-judge:0.2.1`, and paid `gpt-6.2-sol` API reusing archived `plan-v1` artifacts (`abc400_d` substituted for `arc191_a` because historical G3 passed `arc191_a@2108` on first public check):

| Task | Difficulty | Triggered | Decision | Delivered | Actions | Public | Hidden | Wall s | Frontier Tokens (in/out/reason) | Std USD |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|
| `abc387_a` | Easy | No | — | No | 3 | 4/4 | 40/40 (PASS) | 31.88 | 0 | $0.000000 |
| `abc400_d` | Medium | Yes | `KEEP` | No | 20 | 2/4 | 15/40 (FAIL) | 134.53 | 1,999 / 4 / 0 | $0.004038 |
| `arc190_d` | Hard | Yes | `KEEP` | No | 11 | 1/3 | 3/40 (FAIL) | 139.44 | 2,178 / 56 / 46 | $0.004916 |

- **Live C+ smoke spend:** Two post-failure requests, no upfront author calls, 4,177 input tokens (0 cached), 60 output tokens (46 reasoning included), $0.008954 standard/cached and $0.053724 conservative. Decisions were one no-trigger and two KEEP, with no delivery. Hidden pass@1 was 1/3.
- **Audit:** Both submitted frontier messages matched their expected statement-and-plan-only hashes. Each hidden verdict bound its candidate and suite. The two KEEP responses describe provider behavior on these two inputs. A scripted test covers revised-plan delivery, which remains unobserved live. Freeze the C+ implementation and launch wiring during H2, then bind real shared plans at the authorized Monday launch.
