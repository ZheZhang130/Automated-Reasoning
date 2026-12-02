# Condition G: feedback-conditioned replanning (design and specification)

Owner: lead (Claude Opus 5.5). Code: `fg/g_replan.py` (prompts, packet, providers, controller) and
`fg/runner_fg.py` (shared runner with the official C plan). Tests: `fg/test_g_and_ledger.py` (offline) and
`fg/test_integration_runner.py` (scripted coder, real sandbox and judge).

## Research question

Can observed execution feedback improve a frontier-generated plan and make local repair more effective than another
dose of unguided planning?

## Literature to design

| Source (verified from `papers/`) | What it says | How G uses it |
| --- | --- | --- |
| Chong, Wu, Zhang, Qu. *Towards Feedback-to-Plan Decisions for Self-Evolving LLM Agents in CUDA Kernel Generation* (CUDAnalyst), ICML 2026, PMLR 306 | (1) explicit planning is effective only when grounded in feedback; (2) the value comes from interactions of several feedback components; (3) feedback summarization helps, especially weaker models, but does not replace explicit planning; (4) plans from stronger models partly transfer to weaker ones. It analyses decisions with trajectory freezing and selective feedback injection | G-replan turns several feedback channels (the public report with stderr, per-case timing, static facts, budget) into an explicit plan decision for a weaker executor. **G-refresh** tests finding 1 (planning without feedback). **G-diagnosis** tests finding 3 (feedback summary without explicit plan revision). The deterministic C prefix is our trajectory freezing: every arm reaches a byte-identical trigger state |
| Wang et al. *Planning in Natural Language Improves LLM Search for Code Generation* (PlanSearch), ICLR 2025 | Natural-language observations and sketches improve code search | The original `plan-v1` is unchanged. G revises the plan once, conditioned on evidence; it does not search over plans |
| Yang et al. *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering* | Interface design (feedback format, edit receipts, guardrails) determines agent effectiveness | G changes nothing in the shared interface. The one procedural element (a write-only command, then a separate test command) is identical in every G arm, including the sham, so it is not a confound |
| Prior project evidence (enhanced D/E, 2026-11-26) | Numbered recipes are transcribed, while terse observations are re-derived in comments until truncation. LOCAL-FIX advice led to loops that re-emitted the old program. Dual advice led the agent to apply only the cheap patch. E-v1 diagnoses were usually correct, but seldom became passing code | G's **Current plan** is 3–8 numbered steps written to be transcribed. **Implementation changes** must name the faulty construct in the current program. One committed decision avoids dual advice, and RETAIN/REVISE/REPLACE makes the plan's status explicit, so the agent does not hold two contradictory plans |

## Primary specification: `G-replan` (prompt `G-replan-v1`)

* **Trigger:** the official E trigger (`guided_agent.diagnosis.qualifies`). This is the first judge-public failure with a
  WA/RE/TLE/CE verdict, on a non-empty candidate whose judged hash equals the harness snapshot, in the public suite
  only. It fires at most once per attempt and never on an infrastructure error.
* **Frontier input**, between nonce-delimited DATA markers:
  * the statement and submission contract;
  * the **original plan** and the **exact failed program** (sha256 bound);
  * the public report shown to the agent, including the stderr tail for RE;
  * per-case verdicts and times, with the time limit;
  * deterministic static facts (`enhanced_de.static_analyzer`);
  * the local budget state.

  It never sees hidden data, other runs or research context.
* **Frontier output**, with headings in order:
  * `## Diagnosis`
  * `## Decision`, which is `RETAIN`, `REVISE` or `REPLACE` plus a justification
  * `## Current plan`, 3–8 numbered steps marked (FIX), (CHANGED) or new; self-contained, and replacing the old plan as
    current guidance
  * `## Implementation changes`, up to 5 bullets naming faulty constructs
  * `## Verification targets`

  It may contain no code blocks, programs or multi-line code, and is limited to about 450 words. The validator (cap
  900 words) checks headings, their order, the decision word, fences and shell writes.
* **Delivery:** one user message in the same session, right after the triggering observation and before the next model
  query (`deliver` in `execute_actions`). It has a provenance header ("may be wrong; weigh it against the evidence";
  actions left), the frontier body, and the shared procedural tail. History, workspace, counters and budgets are
  preserved, and the frontier wait is excluded from both local clocks.
* **Failure handling:** a provider error, invalid format or no action left means no message is delivered; the agent
  continues as C and the error is recorded. There are no retries and no second call.
* **Cost:** one API request per triggered attempt (`gpt-6.2-sol`, effort medium, at most 6000 completion tokens),
  through the fail-closed F/G ledger.

## Controls (same trigger, timing, delivery position and procedural tail)

| Arm | Frontier input | Output | Isolates |
| --- | --- | --- | --- |
| C | – | none | baseline continuation |
| G-sham | – | fixed neutral checkpoint (re-read the statement and plan, compare, correct) | interruption and procedure |
| G-refresh | statement + original plan only | the same five headings | an extra dose of planning without feedback (CUDAnalyst finding 1) |
| G-diagnosis | the same packet as G-replan | diagnosis headings; explicitly no plan revision | explicit plan revision vs evidence summary (finding 3) |

**Residual differences, recorded and not hidden:**

* The sham is much shorter than the frontier messages, and has no frontier wait.
* G-refresh is statement- and plan-bound, so one artifact per task is generated at the first trigger and replayed on
  other seeds of the same task. This study uses one state per task, so every refresh is a fresh draw here.
* G-diagnosis keeps the E-style headings but has the same word target and token cap as G-replan.

## Bounds and integrity

* One G message per attempt. No hidden evidence, other attempts or historical outcomes are in the packet.
* Recorded artifacts are replayed only for an identical binding key: prompt hash, statement, plan, candidate and report
  hashes, and refresh on statement and plan only. Replays are labelled `replay:<provider>` at zero cost.
* The API ledger is `api-ledger-fg.json`: 40 requests and $10 conservative are hard caps. Validation happens under the
  reservation lock, there is no default-ceiling fallback, and failed requests stay counted.

## Variants (separately named; only if round 1 motivates them)

* **G-replan-delta:** targeted plan edits only, with no full restated plan. It is cheaper and tests whether
  re-transcription of the full plan matters.
* **G-replan with a verified witness:** advisory, sandbox-checked inputs, as in the E2-strict V-checks. This would
  make G hybrid, and it would be labelled as such.
* **Expanded triggers** (stall, repeated identical candidate), or a second bounded revision. These are labelled
  variants with matched controls.

## Results

See `fg/docs/03_RESULTS.md`.
