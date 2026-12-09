# Condition F3 — specification-gated plan augmentation with explicit verification (design, FG3)

Branch `fg3-f-impl` (base `9b5a7de`). Code: `fg/f3_specs.py`, `fg/f3_gate.py`, `fg/f3_augment.py`, the
`# --- F3 arms ---` blocks in `fg/runner_fg.py`, `fg/plan_f3.py`, `fg/f3_offline.py`; tests `fg/test_f3.py`
(mocked, always on) and `fg/test_f3_integration.py` (Docker + judge, `FG_INTEGRATION=1`).

F3 is the FG2 report's **Option F-A** direction: keep explicit, machine-checkable verification as the thing that
decides *when* the frontier is consulted, make the checks reliable before they may trigger anything, and give the
frontier a first-class way to say "the check is wrong / nothing to fix". It is **not** ordinary blind LLM review; the
abstaining blind review at every public pass (`F3-audit-pass`) is a separately labelled control.

## 1. Mechanism

1. **Local implementation (= C).** frozen-v6 agent, plan-v1 (`inject-v1`), 20 actions / 3 repair groups / 600 s /
   180 s per request. Nothing changes until the first authoritative public pass.
2. **Lazy per-task spec at the first public pass** (`f3_specs.F3LazySpec`). The exact bytes the public judge hashed
   are gated (byte binding as in F2). The spec is authored once per task from the statement alone
   (`F3-spec-v1`, `gpt-6.2-sol`, `fg.ledger_fg`), compiled and admitted, and reused across seeds. At most two
   authoring calls per task; every call (including AST-rejected ones and ledger refusals) is persisted
   (`<task>.f3.fail<k>.json`) and counted, and a task whose authorings all failed is never re-paid by later seeds.
   Spec authoring, compilation and gate wall time are excluded from the local clock (deadline and agent start move
   forward) and recorded as `spec_author_seconds` / `verification_seconds`.
3. **Admission (deterministic, public examples only, §3).** Two statement-only artifacts written in the same authoring response —
   relational properties and a literal brute-force reference — must agree with the public examples and with each
   other before either may trigger anything.
4. **Gate (§4)** classifies the candidate into exactly one of six labels; only verified property violations and
   bounded-oracle mismatches on validated inputs trigger the review.
5. **One frontier review** (`F3-review-v1` family) gets statement, plan-v1, `L##` code and the arm's evidence (§5),
   and must answer `KEEP` or `REPAIR`. `KEEP` delivers nothing. `REPAIR` delivers localized guidance once (the
   witness input is written to `/workspace/.verify/f3_witness.in` for the verify/example arms).
6. **Local recheck** of the next authoritative public pass with the same gate (no frontier call); the verify and
   example arms get at most one short recheck note (example: input + new output only; blind arms: silent).
7. **Acceptance / rollback (public tests only).** If a review was delivered and the final candidate does not pass
   the public tests (or none exists), `agent_dir/solution.py` is restored to the preserved pre-intervention candidate
   (which passed them); the replaced file is kept as `solution.pre_f3_rollback.py`. A final candidate that was
   never public-judged is judged once on the public suite after the run. Hidden outcomes are never consulted.
   No extra repair allowance is granted (budgets untouched), so no matching allowance control is needed.

## 2. Arms (names fixed in `00_PLAN.md` §2)

| Arm | Trigger | Frontier evidence | Spec cost | Recheck note | Prompt |
|---|---|---|---|---|---|
| `F3-verify` (candidate) | first authoritative public pass, gate label ∈ {VPV, BOM} | admitted property text(s) + checker message, ONE minimal witness input, candidate output/status, brute-force reference output when available | lazy per task | property + output (+ reference) | `F3-review-v1` |
| `F3-blind-gate` (control) | identical to `F3-verify` | none (statement, plan, `L##` code, budget) | identical | none | `F3-review-blind-v1` |
| `F3-example` (control) | identical to `F3-verify` | witness input + candidate output/status only (no POST text, no expected output) | identical | input + output | `F3-review-example-v1` |
| `F3-audit-pass` (deployable no-gate) | every first authoritative public pass | none (as blind-gate) | none | none | `F3-review-blind-v1` |

All arms: ≤ 1 frontier review per run (`max_reviews != 1` is rejected), same schema, same G2 shared blocks, same
delivery tail, same rollback rule. Blind-gate vs verify isolates evidence value from trigger value; example vs verify
isolates the property/oracle text from the bare witness; audit-pass measures the deployable no-spec alternative.

### Prompt / delivery SHA-256 (frozen candidates)

| Artifact | SHA-256 |
|---|---|
| `F3-spec-v1` (statement-only spec author) | `3652fe19b06af619eea8ec436461fd0026b46e01fb587f50147d21037a507f92` |
| `F3-review-v1` (verify) | `b8786749ca360403bcc8f96384083ec1e8c710516f09b4177708ca316dc96ecc` |
| `F3-review-example-v1` | `a449428a934d69f389f9073804600e6f240b51a23cac8cd00934ebffaed343e8` |
| `F3-review-blind-v1` (blind-gate, audit-pass) | `6dd51de6606043cd92583608309047395f287a69fbb47d9636838d50cdbd8937` |
| delivery template verify / example / blind | `c46cc6d2…c1e7` / `77c64e14…b58f` / `e1592197…5b0b` |

`python -c "from fg import f3_augment as a, f3_specs as s; print(s.SPEC_PROMPT_SHA256, a.F3_PROMPT_SHA256)"`
reprints them; `plan_f3` pins them into every spec and the runner refuses a mismatch. FG2 prompts are untouched.

## 3. Spec format and admission rules

`F3-spec-v1` returns `## Properties` (3–6 one-line `POST-k` relations) and `## Module` (one python block):
`validate_input`, `gen_small` (tiny valid inputs incl. boundaries), optional `gen_stress` (≤ 2 max-size inputs;
stub injected when absent), `check_postconditions(inp, out) -> [(POST-k, reason)]` (never raises; accepts every
valid answer) and `reference_small(inp) -> str | None` (literal exhaustive enumeration; `None` when too large or
when several outputs are accepted). Properties must be relations computable from (input, output); **hand-computed
literal answers for specific inputs are forbidden** — those belong only in the brute force (the FG2 pilot false
alarms `abc383_d` POST-3 "N=255 → 3" and `abc385_e` POST-3 "a path needs N−5 deletions" were exactly that).

**AST sandbox** (`check_f3_module`, reusing `enhanced_de.d2_contract`): same import/builtin allowlists, module-scope
rules, decorator rule and identifier blocklist, with three narrow relaxations that caused build failures without
adding capability: (1) attribute names `__getitem__`, `__contains__`, `__len__` (FG2's 2/21 failures were
`key=arr.__getitem__`; every other `_`-prefixed attribute is still rejected, so `x.__getitem__.__self__`,
`__class__`, `__globals__` remain blocked); (2) the walrus operator; (3) opaque module constants `float('inf')`,
`-float('inf')`, `math.<const>`, `string.<const>`. `str.format` (format-string attribute traversal), classes,
`getattr`/`open`/`eval`, non-allowlisted imports and computed module constants stay rejected. All 28 historical
statement-only bundles (19 FG2 lean + 9 FG1 D2) pass the new checker. Execution happens only inside the throwaway,
network-less, read-only, non-root Docker container with restricted builtins and the pure-import shim, one fresh
subprocess (with its own timeout) per call.

**Admission** (`compile_f3_bank`, ~3–4 short container calls, no API):

| Artifact | Admitted iff | Otherwise (`SPEC_BUG`, recorded with reason) |
|---|---|---|
| `validate_input` | accepts every public input | no generated input is trusted → bank unusable → `NO_ADMITTED_CHECKS` |
| generated inputs | `validate_input` accepts them (≤ 36 tiny, ≤ 2 stress, deduplicated, sorted by length) | dropped |
| `reference_small` | returns non-`None` on ≥ 1 public input and reproduces every public output where it answers (timeouts / Memory/Recursion errors count as "too large") | quarantined (`mismatches_public_example` / `error_on_public_example`); `unverified` if it never answers on public |
| each `POST-k` | accepts every public (input, expected) pair and, when the reference is admitted, every (generated input, reference output) pair | quarantined (`rejects_public_example` / `rejects_reference_output`); an exception on any admission pair quarantines every property |
| reference vs properties | — | if the admitted reference conflicts with a strict majority (≥ 2 properties) of the publicly admitted properties, the **reference** is quarantined instead (two independent artifacts disagree; the property set is the larger body of evidence) |

This dual-artifact cross-validation is our core reliability hypothesis. Note (FG3 final audit): validator, properties and reference come from one model response, so their agreement checks internal consistency, not independent confirmation; a shared misreading of the statement can pass admission. It is *motivated by*, not established by,
prior work (§8). Quarantine never deletes anything: banks keep `declared`, `admitted`, `quarantined` with reasons
and witnesses, so a SPEC_BUG is auditable.

## 4. Gate taxonomy (`fg/f3_gate.py`)

| Label | Meaning | Triggers review |
|---|---|---|
| `VERIFIED_PROPERTY_VIOLATION` | an admitted `POST-k` rejects the candidate output on a validated input, or the candidate crashes / hangs on a validated **tiny** input (implicit `POST-EXIT`) | yes |
| `BOUNDED_ORACLE_MISMATCH` | the admitted brute force disagrees on a validated tiny input (no property fired there) | yes |
| `STRESS_FAILURE` | timeout (> 1.15 × 6 s) or crash on a validated max-size stress input only | **no** by default (`stress_policy='record'`; `'trigger'` is a separately labelled variant) |
| `VERIFIER_ERROR` | sandbox failure, or an admitted check raised on the candidate output | no |
| `NO_ADMITTED_CHECKS` | no usable bank (author/compile failed, validator quarantined, nothing admitted) | no |
| `PASS` | every admitted check held on every input — finite evidence, **never a proof** | no |

The witness is the smallest failing validated input (inputs sorted by length); stress inputs are never shown as
witnesses. Quarantined or undeclared POST ids returned by the checker are ignored (counted as `unadmitted_ids`).
Stress handling rationale: timing is environment-sensitive (Docker on a shared GPU host), stress inputs are not
minimal witnesses, and no review prompt can be grounded by a 300 k-line input; we therefore record stress failures
as a distinct label and decide from the offline evidence (§7) whether a labelled `trigger` variant is worth screening.

## 5. Review prompt `F3-review-v1` and abstention

Shared blocks imported verbatim from `fg.g2_replan`: `LOCAL_MODEL_NOTE_G2`, `DEFECT_CRITERIA`,
`DECISION_CRITERIA`, `RECIPE_RULES_G2` (line-numbered `L##` code, DELETE orders, concrete net-effect steps,
distinct names, focused (FIX) tags, correctness-first), `PROCEDURE_TAIL_V2` and `render_decision_line`.
Only the opening evidence framing differs between the three prompts. Headings: `## Verdict` (KEEP | REPAIR),
`## Diagnosis`, `## Defect class` (KEEP: `NONE` | `SPEC_BUG`; REPAIR: the four G2 classes), `## Decision`
(KEEP: `NONE`; REPAIR: RETAIN | REVISE | REPLACE — allowed, never forced), `## Plan to implement now` (localized
repair guidance; never a complete replacement program), `## Check`.

Interpretation (`f3_augment.interpret`) is abstention-first: any `KEEP` (also bare `## Verdict KEEP`, a
`NONE`/`NO_DEFECT`/`SPEC_BUG` class, or decision `NONE`) is always accepted and delivers nothing (FG2 rejected
`NONE` three times); `REPAIR` with an abstention class resolves to KEEP (flag `repair_with_abstain_class`); a
`REPAIR` must pass the G2 schema and no-code validation or nothing is delivered (`validation_failed`, fail-silent,
no fallback to raw evidence). `KEEP`, `SPEC_BUG`, validation failure, provider error, no-budget, verifier error,
compile failure and quarantine are all distinct recorded outcomes.

## 6. Economics and telemetry

Per run record (`result.json` → `f3`): `spec_telemetry` (status, attempts, failures, fresh requests, cost, author
and compile seconds, admission summary, reference status, admitted/quarantined ids), `gate` (label, counts,
witness summary), `verification_seconds`, `frontier_wait_seconds`, `verdict`/`abstained`/`defect_class`/`decision`,
`delivered`, `rechecks`, `recheck_notes_delivered`, `rollback`, `cost_usd`, cache hits. Spec cost is paid only on a
task's first public pass (tasks that never pass public cost nothing) and reused by all seeds/arms of that task
(spec dir `fg3-study/f3/specs`). Review artifacts are cached with full-message + prompt + provider-config + evidence
binding (`F3CachedProvider`, fail-closed on mismatch/tamper).

## 7. Offline reliability (no API spent by this agent)

**Status: the paid F3-spec-v1 authoring has NOT been run** — `fg3-study/BUDGET_APPROVED` was absent and the
`fg3` ledger profile did not yet exist on `origin/feat/csc2108-fg3-final`, so no ledger was touched and $0 was spent.
What was run (no API): all **28 historical statement-only bundles** re-admitted under the F3 rules and gated on every
hidden-evaluated, locally public-passing C/B submission for those tasks (FG1/FG2 live C, official C and official B
from `final-study`; ≤ 6 hidden-pass + ≤ 8 hidden-fail candidates per task; stress policy `record`).
Artifacts: `E:\CSC2108Local\fg3-study\f3\offline-legacy\f3_offline.{json,md}` (+ compiled banks).
Command: `python -m fg.f3_offline evaluate --tasks <25 tasks> --sources F2-spec-prop-v1,D2_BUNDLE_V1
--out E:\CSC2108Local\fg3-study\f3\offline-legacy` (~12 min of sequential light Docker).

| Source (re-admitted under F3 rules) | Tasks | Compile + admission | Ref admitted | Props admitted / quarantined | Hidden-pass states (FA) | PPHF states (detected) | Stress-only labels safe / PPHF |
|---|---:|---:|---:|---:|---:|---:|---:|
| FG1 `D2_BUNDLE_V1` (medium, with brute-force reference) | 9 (7 clean + 2 judge-defect) | 9/9 | 9/9 | 54 / 0 | **31 (0)** | **21 (17)** | 0 / 1 |
| FG2 `F2-spec-prop-v1` (low, property-only, no reference) | 19 | 19/19 | 0 (`unverified`) | 84 / 0 | 64 (**6**: abc383_d 3/3, abc385_e 3/3) | 16 (10) | 1 / 2 |

Judge-defect tasks (abc388_d, abc392_f; D2 source) are excluded above: all 16 of their "hidden-fail" candidates
(including all three official B submissions at 38/40) gate `PASS`, consistent with the known judge artifacts.

Reading (screening evidence, not population estimates):

* **Compile reliability:** 28/28 historical bundles pass the hardened AST checker and admission (FG2 build failures
  were 2/21 `__getitem__`; the failing raw responses were not persisted, so the fix is covered by unit tests).
* **False alarms come from specs without an admitted reference.** With a public-validated brute force (D2 source)
  the gate raised 0 false alarms on 31 hidden-passing states while detecting 17/21 PPHF states (misses: abc394_f
  three 38/40 near-pass states; one abc387_f TLE-only state recorded as `STRESS_FAILURE`). The property-only lean
  bundles reproduce FG2's two bad specs exactly (abc383_d "N ≤ 256" literal and abc385_e "path ⇒ N−5"): admission
  cannot catch a hand-computed literal without a separately written reference, which is why `F3-spec-v1` requires
  `reference_small` and forbids literals in properties. On this cohort the D2 references never conflicted with a
  D2 property, so **the quarantine path itself is exercised only by unit tests** (synthetic abc383_d-like case) —
  its real-world value is the main open question for the F3-spec-v1 authoring run.
* **Stress policy (decided from evidence):** stress-only failures flagged 3 PPHF states (abc387_f 33/40, arc192_e
  35/40 ×2) and 1 hidden-passing state (arc196_a 40/40, a Docker-timing TLE). Combined with FG1's live
  `F-stress` conversion of 0/8 and the absence of a minimal witness, `STRESS_FAILURE` stays non-triggering
  (`record`); `stress_policy='trigger'` is an implemented, unscreened, separately labelled variant.
* Against the pre-stated spec-reliability screen (00_PLAN §3: compile ≥ 90 %, FA ≤ 5 % of checked states and on
  ≤ 1 task): the reference-bearing D2 source passes (100 %, 0/31); the property-only source fails (6/64 = 9.4 % on
  2 tasks). **F3-spec-v1 itself is unmeasured until the authoring run below.**

### Pending paid step (orchestrator; ≤ 45 calls, ~$0.5–0.9 expected at FG2 lean-to-D2 unit costs)

Requires `E:\CSC2108Local\fg3-study\BUDGET_APPROVED` and the `fg3` ledger profile/ledger from the integration branch
(the CLI refuses otherwise and never creates a ledger). Low effort on 23 dev tasks (≤ 2 attempts each, every call
counted, hard cap 45 via `fg3-study\f3\offline_author_calls.json`), medium on 6 for the effort comparison:

```
set CSC2108_LEDGER_PROFILE=fg3
set T23=abc376_a,abc376_c,abc379_c,abc380_f,abc380_g,abc382_f,abc383_d,abc384_b,abc385_e,abc387_f,abc389_g,abc391_d,abc393_f,abc394_e,abc394_f,abc397_b,abc398_g,abc399_b,arc186_a,arc191_a,arc191_d,arc192_e,arc196_a
set T6=abc383_d,abc385_e,abc391_d,abc394_f,abc397_b,abc398_g
python -m fg.f3_offline author --tasks %T23% --effort low --max-attempts 2
python -m fg.f3_offline author --tasks %T6% --effort medium --max-attempts 1 --spec-root E:\CSC2108Local\fg3-study\f3\specs-medium
python -m fg.f3_offline evaluate --tasks %T23% --sources F3-spec-v1 --out E:\CSC2108Local\fg3-study\f3\offline-f3-low
python -m fg.f3_offline evaluate --tasks %T6% --sources F3-spec-v1 --spec-root E:\CSC2108Local\fg3-study\f3\specs-medium --out E:\CSC2108Local\fg3-study\f3\offline-f3-medium
```

Choose effort from evidence: keep `low` unless `medium` removes a false alarm or a compile/admission failure on the
6-task overlap at < 2× cost. Low-effort bundles land in `fg3-study\f3\specs\bundles` and are reused by the live
screen (cost already paid; the live record reports `reused_bank`/`compiled_cached_bundle` with cost 0 and the bundle
keeps its historical cost).

## 8. Literature notes (motivation only; our claims are hypotheses)

* **CodeT** (Chen et al., ICLR 2023, *CodeT: Code Generation with Generated Tests*): generated tests and generated
  programs are executed against each other and solutions are ranked by dual-execution agreement. We borrow only the
  idea that agreement between independently generated artifacts is more trustworthy than either alone; we apply it
  to *specification* artifacts (properties vs. brute force), not to solution selection, and on tiny inputs only.
* **nl2postcond** (Endres et al., FSE 2024, *Can LLMs transform natural language intent into formal method
  postconditions?*): evaluates LLM postconditions by *test-set correctness* (accept every correct output) and
  *bug-completeness/discriminative power*; it reports that unsound postconditions are common. Our admission rule is
  the operational analogue of the soundness criterion restricted to public examples and brute-force-labelled tiny
  inputs; it cannot establish soundness on the full input space.
* **QuickCheck / property-based testing** (Claessen & Hughes, ICFP 2000) and **differential testing**
  (McKeeman, Digital Technical Journal 1998) motivate the generator + property + reference structure. None of these works evaluates
  conversion of a violation into a repair by a small local model; that is what the live F3 screen measures.

## 9. Known limitations

* Admission can only catch a wrong property if the reference is admitted and exercises it (property-only
  specs cannot cross-validate; the legacy FG2 lean `abc383_d` POST-3 therefore survives admission — see §7).
* A wrong-but-publicly-consistent reference plus a wrong validator could still produce false alarms; the review's
  `KEEP/SPEC_BUG` path and the 0-regression screen are the backstops.
* `POST-EXIT` (crash/hang on a validated tiny input) relies on `validate_input`; an over-permissive validator that
  admits out-of-constraint tiny inputs can cause a false alarm.
* The gate runs once (first public pass); a later different candidate is only rechecked after a delivered review.
* Finite checks are never proof of correctness; `PASS` means "no admitted evidence of a defect".
* The live F screen (orchestrator GPU runs) is still required for conversion, regressions and calibration of KEEP.

## 10. Live F screen launch (orchestrator)

States: `E:\CSC2108Local\fg3-study\f3\states-dev.json` (FG2 f2s1 8 PPHF + 5 safety states, plus the 5 FG2 pilot
FA-task safety states abc383_d@2108–2110 / abc385_e@2109–2110 to test KEEP on wrong specs); `role` is a research
label only. Build and run (after the authoring step, or with lazy authoring inside the runs):

```
python -m fg.plan_f3 f3dev --states-json E:\CSC2108Local\fg3-study\f3\states-dev.json --study E:\CSC2108Local\fg3-study --out E:\CSC2108Local\fg3-study\plans\f3dev.specs.json
set CSC2108_LEDGER_PROFILE=fg3
python -m fg batch E:\CSC2108Local\fg3-study\plans\f3dev.specs.json --outer-timeout 1600
```

72 specs (18 states × 4 arms). `--outer-timeout 1600` because excluded wall time (≤ 2 spec authorings × 180 s, gate,
≤ 300 s review, ≤ 3 recheck gates) can push a worst-case run past the default 1100 s. Use `--arms` to subset
(e.g. `F3-verify,F3-blind-gate` first). Integration smoke (no GPU/API): `set FG_INTEGRATION=1 &&
set CSC2108_STUDY_ROOT=E:\CSC2108Local\fg3-study && python -m unittest -v fg.test_f3_integration` (3/3 OK).
