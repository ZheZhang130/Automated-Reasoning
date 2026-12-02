# Interface Sensitivity Probe: `C+LB` (`lb-v1`)

Owner: Gemini 4 Neon. Code: `fg/interface_lb.py`, additive hooks in `fg/runner_fg.py`. Tests: `fg/test_interface_lb.py` (offline) and `fg/test_integration_runner.py` (scripted coder, real Docker sandbox and `judge-public`).

## 1. What the probe isolates

In live host-C runs and in `G-sham`, `qwen3.5:9b` frequently enters **identical-rewrite loops**: it re-emits byte-identical assistant responses or repeatedly writes the exact same failing `/workspace/solution.py` bytes until `ActionLimit` is reached. Across the 8 frozen A5 `G-fail` states under live host C:

| Live host-C state | Exit | Identical consecutive responses | Post-fail writes matching a failed hash | Would `lb-v1` fire? |
| --- | --- | ---: | ---: | --- |
| `abc399_b@2108` (easy) | `action_limit` (20) | 13 | 1 (then 14× identical untested rewrite) | Yes (step 3) |
| `abc398_g@2108` (hard) | `action_limit` (20) | 9 | 13 | Yes (step 3) |
| `abc394_e@2109` (hard) | `action_limit` (20) | 0 | 7 | Yes (step 4) |
| `abc389_g@2108` (hard) | `agent_error` (12) | 1 | 4 | Yes |
| `arc194_c@2108` (hard) | `agent_error` (6) | 1 | 2 | Yes |
| `arc196_a@2110` (hard) | `repair_limit` (18) | 0 | 1 (plus 7 non-write debug/inspect steps) | Yes (step 5 only; silent on steps 11–17) |
| `arc190_d@2108` (hard) | `repair_limit` (11) | 0 | 1 | Yes |
| `arc192_e@2108` (hard) | `repair_limit` (10) | 0 | 0 | **No (silent = live C)** |

On `abc399_b@2108`, `G-sham` also looped (6 identical responses, 12 rewrites of the same failed hash `3382e4d189`, hitting `action_limit`) even after stating the correct fix in prose, while `G-replan`, `G-refresh` and `G-diagnosis` all rescued in 5 actions.

`C+LB` (`interface: 'lb-v1'`) isolates **pure, content-free loop breaking at the agent–computer interface**: how much of the rescue on looping states can be achieved simply by telling the local model that its last action repeated a prior response or an already-failed program, without supplying any task content, plan revision, diagnosis, or frontier model.

## 2. Policy and why it is content-free

`LoopBreaker` (`fg/interface_lb.py`) runs after each executed step in `FGAgent.execute_actions` with zero extra Docker snapshots (reusing `env.evidence[-1]['source_sha256']` and `attempts`):

- **Detector (a) `identical_response`:** the assistant response is byte-identical (non-empty exact string match) to the immediately previous executed assistant response.
- **Detector (b) `failed_hash_rewrite`:** the command is a write to `/workspace/solution.py` (detected syntactically via `is_solution_write`, excluding read-only inspection/debug scripts and never firing on `recognized_public_test` commands), and the resulting snapshot sha256 equals any hash that has already received a delivered `candidate_failure` from `judge-public` in this attempt.
- **Delivery:** at most **3** notes per attempt (and never when `actions >= action_limit` or when a G controller already delivered on the same step), appended as ONE fixed `role: 'user'` message right after the step's observation:
  > `[Harness note] Your last action repeated an earlier one (an identical response, or a program identical to one that already failed the public tests). Repeating it cannot change the result. Make a concrete, different change to /workspace/solution.py, then run python -I /public/check.py as a separate command.`
- **Content-free invariants:** fixed constant text (`NOTE_SHA256`), zero task or frontier content, zero frontier calls, zero clock suspension, zero action/repair/format-error counter changes, and **strictly dormant before the first loop event** (so every `C+LB` run shares a byte-identical prefix with live C up to its first loop event). Every loop event and delivery is logged in `result.json['lb']`, and the record is separately versioned with `interface: 'lb-v1'`.

Because `C+LB` modifies the shared agent–computer interface, it is an **interface sensitivity probe**, never pooled into the frozen-interface C/F/G comparison.

## 3. Interaction with G and F

- **A / C / F / G (LB off):** `loop_breaker` is `None` and `fg.interface_lb` is never imported; behavior and `result.json` keys are byte-identical to before.
- **`G-sham+LB` (optional diagnostic arm):** combines `G-sham` (fires once on the first qualifying public failure, e.g., action 2) with `lb-v1` (fires only if the agent subsequently loops, e.g., action 5+ on `abc399_b@2108`). If both ever coincided on the same step, `G-sham` delivers and LB logs `suppressed_reason='coincident_controller_delivery'` so at most one extra harness message is appended per step.
- **G-safety / F-safety note:** all 3 frozen A5 G-safety states (`abc399_b@2109`, `abc397_b@2108`, `abc393_f@2109`) contained 2–3 failed-hash rewrites in live C before self-recovering. `C+LB` *will* fire on those states, so if LB is ever considered beyond a diagnostic probe, it must also be checked on G-safety for regressions.
- **F interaction:** `lb-v1` is intentionally not combined with F here; F fires after a public pass (PPHF), where the failure mode is semantic blind spots rather than public-fail rewrite loops.

## 4. What `C+LB` does NOT test

1. **Non-looping failures:** On states where C makes distinct faulty edits until `repair_limit` (like `arc192_e@2108`, 0 loops in both C and `G-sham`), `C+LB` is completely silent and equals C by determinism.
2. **Prose-vs-code loops with minor whitespace/comment churn:** If the model rewrites semantically identical buggy code while changing one comment or blank line on every step, neither byte-identical response nor sha256 equality fires (intentional: keeping the detector strictly content-free and AST-free avoids over-engineering the probe).
3. **Why `G-refresh` rescued:** `C+LB` does *not* test whether frontier rescues come from recipe concreteness (`RECIPE_RULES` + `LOCAL_MODEL_NOTE`), mid-run recency/attention reset, or feedback grounding.
4. **Statistical significance:** Like all overnight development runs, counts are single-seed diagnostic probes.

## 5. How to read `C+LB` vs `C` vs `G-sham`

| Outcome on looping G-fail states | Interpretation |
| --- | --- |
| `C+LB` **rescues** where `C` and `G-sham` fail | Part of G's apparent gain over `C` and `G-sham` on looping states is **interface loop-breaking**, not frontier insight. `G-sham` failed on `abc399_b` because it fired *before* the loop started (action 2) and never warned the model when it actually looped. |
| `C+LB` **breaks the loop** (more distinct candidates, fewer identical responses) **but still fails** (hits `repair_limit` or WA) | The 9B model *can* be unstuck mechanically, but lacks the algorithmic/implementation clarity to fix the bug on its own; frontier content is genuinely needed for the repair itself. |
| `C+LB` **fails to break the loop** (still hits `action_limit` after 3 notes) | The repetition attractor in 9B is too strong for a content-free note; substantive new tokens (like a concrete recipe or diagnosis) are required even to shift the model's sampling trajectory out of the loop. |

Compare `C+LB` directly against `G-sham+LB` on `abc399_b@2108` if you want to check whether the `G-sham` checkpoint plus loop-breaking beats either alone.

## 6. Honest assessment: should we run `C+LB` tonight, or is there a better probe for G?

**Short answer:** Run `C+LB` **only as a cheap secondary probe ($0 API, ~6–10 min GPU on the 4 clearly looping states) AFTER the remaining 6 frozen `G-fail` states finish.** Do **not** let `C+LB` displace round-1 G or F runs, because **loop-breaking is already ruled out as the sole explanation of G**, and there is a **more urgent confound** to resolve first.

### Why loop-breaking is NOT the main interpretive threat right now

1. **`arc192_e@2108` already rules out pure loop-breaking:** Neither live C nor `G-sham` looped on `arc192_e@2108` (0 identical responses, 0 failed-hash rewrites; both hit `repair_limit` after 3 distinct buggy candidates). `C+LB` is mathematically guaranteed to be silent there. Yet `G-replan`, `G-refresh`, and `G-diagnosis` all rescued `arc192_e@2108` in 5 actions.
2. **The bigger mystery from `g1` is `G-refresh` tying `G-replan` (2/2 vs 2/2) without seeing the candidate or test failure.** Look at what `G-refresh-v2` actually delivers:
   - `plan-v1` (turn 0) is a concise abstract sketch.
   - `G-refresh-v2` (mid-run) uses Amendment A2's `RECIPE_RULES` + `LOCAL_MODEL_NOTE` — explicitly instructing the frontier model to produce a self-contained 3–8 step transcribable recipe with exact formulas, loop bounds, and `(FIX)` markers on error-prone steps — and places it right at the end of the context after a failure.
   - On `abc399_b` (easy) and `arc192_e` (where the bug was a predictable implementation trap in the plan), a hyper-concrete restated recipe was enough *without feedback*.
   - `C+LB` cannot disambiguate **`G-replan` vs `G-refresh`** at all.

### Recommended priority order tonight

1. **First (essential): Finish all 8 frozen `G-fail` states across `G-replan`, `G-refresh`, `G-diagnosis`, `G-sham` (plus G-safety and F2).** The remaining 6 `G-fail` states are all hard tasks (`abc398_g`, `abc389_g`, `arc196_a`, `abc394_e`, `arc190_d`, `arc194_c`), where blind `G-refresh` is much less likely to guess the exact local implementation failure or know when a `REVISE`/`REPLACE` is needed. That directly tests H-G2 and H-G3.
2. **Second (cheap $0 sensitivity check, ~6–10 min GPU):** Run `C+LB` on the **4 high-loop G-fail states** (`abc399_b@2108`, `abc398_g@2108`, `abc394_e@2109`, `abc389_g@2108`) — plus optionally `G-sham+LB` on `abc399_b@2108`. This cleanly bounds how much of the `C` / `G-sham` gap on looping states is just the identical-rewrite attractor, at zero API cost.
3. **Third (the better alternative if `G-refresh` STILL matches `G-replan` after all 8 states — also $0 extra API!):** Run an **upfront `plan-v2` replay probe** (`C` with the already-cached `G-refresh-v2` artifact injected at **turn 0** instead of `plan-v1`). That single $0-API experiment immediately separates the two remaining explanations of `G-refresh`'s success:
   - If **turn-0 `G-refresh-v2` passes** the same states → the gain was **better upfront plan concreteness (`RECIPE_RULES`), not mid-run replanning** (a huge, honest finding about `plan-v1` vs `plan-v2`).
   - If **turn-0 `G-refresh-v2` fails** while **mid-run `G-refresh` passes** → the gain comes specifically from **mid-run timing / recency after a failed attempt** (breaking attention decay / fixation in 9B).
