# FG4 — proactive specification designs: selection and pre-registration (committed 2026-12-09 20:49:34 UTC / 15:49 EST, `283cc17`)

Recorded before any FG4 intervention run. Inputs: independent design memo by Gemini 4 Neon
(`agent_reports/2026-12-09_gemini_f_designs.md`), independent skeptic/measurement memo by Codex `gpt-6.2-astra`
(`agent_reports/2026-12-09_codex_astra_challenge.md`), offline headroom analysis (pending, `03_HEADROOM.md`).

## 1. What the two independent reviews agree on

* F3's established value is **selection** (an executable gate decides which public-passing programs deserve a call);
  review evidence content added nothing measurable (blind 14/15, verify 13/15, example 12/15, single draws).
* Untested: whether the **local implementer** benefits when admitted executable spec tests are part of its own
  check loop from its first runnable candidate — the TDD / AlphaCodium-style use (generated, validated tests during
  synthesis), rather than post-hoc detection plus frontier interpretation. FG1's 1/8 raw-witness result was after a
  public pass, without reference expected outputs, under a different policy; it does not settle this.
* Required controls: a **stress-only** arm (separates semantic specs from performance testing, the confound in A4)
  and matched repair opportunity (spec feedback must not silently consume public repair groups or receive a budget
  that controls lack).
* Main risks: 9B looping on spec feedback (action budget), prompt bloat, regressions on programs that would pass,
  false alarms without a frontier filter, stress-timing noise. Guards: compact single-witness feedback, a cap on
  spec reports, spec-aware acceptance limited to public-passing candidates, admission before use.

Rejected for this bounded cycle (reasons in the memos): step-level helper contracts (signature drift, token
pressure, helper specs not admissible against stdin/stdout examples), turn-0 obligation text (passive-contract and
C2 bloat history), tiered lazy ladders (premature before efficacy). Joint plan+spec authoring is assessed **offline
only** for economy (spec reliability and size); using a joint plan live would change C's plan and confound the screen.

## 2. Arms (new runner block `# --- F4 arms ---`; G and F3 files untouched)

All F4 arms: frozen-v6, plan-v1 (= C), same budgets (20 actions / 3 repair groups / 600 s); spec = the admitted
`F3-spec-v1` bundle of the task (shared store with F3; lazily authored at the first check with runnable bytes when
missing; ≤ 2 calls; failures counted); spec authoring and gate time excluded from the local clock.

| Arm | Spec feedback in the agent's check loop | Frontier review | Acceptance |
|---|---|---|---|
| **`F4-tdd`** (L) | On every public check: if public passes and an admitted check fails (property violation, bounded-oracle mismatch with the brute-force expected output, crash on a tiny input, or stress timeout/crash), append ONE compact witness and report the check as not passed; if public fails, append one tiny semantic witness only if it exists. At most 3 spec reports per run; no repeated (candidate, witness). Public repair-group accounting unchanged. | none | among public-passing candidates prefer gate-clean > stress-only > semantic-fail, ties → latest; no public pass → C's rule |
| **`F4-stress`** (S, control) | identical hook and caps, but only stress timeout/crash feedback, only after a public pass | none | same rule restricted to stress |
| **`F4-tdd-esc`** (L+R) | as `F4-tdd`; additionally, if a public-passing candidate still fails the gate after the agent already received ≥ 1 spec report on a public-passing candidate, ONE `F3-review-v1` call interprets it (KEEP allowed) | ≤ 1 | as `F4-tdd` |

`F4-tdd-esc` is identical to `F4-tdd` up to its escalation point, so it runs live only on states where the `F4-tdd`
run reached that point (deterministic fork, like FG3's triggered arms). The analysis also reports, for every F4 run,
which candidate public-only acceptance would have chosen (separates guidance from selection).

## 3. Cohorts

* **Dev (consumed, matched C on the vendored 0.40.19 build):** 45 states in three strata, hash-selected before any F4
  run: 21 public-pass/hidden-fail states (17 `f3dv` + 4 FG3-pilot stress states), 12 C-fail states that never pass
  public (G-trigger states from `g3d1*`, `cen3`, `pilot-c`), 12 C-pass states (6 `f3dv` safety + 6 FG3-pilot passes).
  F3-A4 on these states is known from existing runs (`f3dv`: no stress labels, so A4 = recorded; pilot stress states:
  `f3ds`; pilot passes: `pilot-fv`; never-public-pass states: F3 cannot trigger, = C).
* **Validation (outcome-blind, `f4-validation-cohort.json`):** 9 unreserved, unconsumed test3/test4 hard tasks × seeds
  2108–2110 = 27 cells; live C and live F3-A4 already queued; F4 survivors added after the dev screen; hidden scores
  of every validation batch sealed until all validation arms finish.

## 4. Pre-stated screens (adoption thresholds; small samples, single draws)

**Dev (45 states), for X ∈ {`F4-tdd`, `F4-tdd-esc`}:**
1. Safety: 0 regressions on the 12 C-pass states (1 = caution, ≥ 2 = kill).
2. Gain over C: ≥ +4 net passes spread over ≥ 2 tasks.
3. Versus F3-A4: ≥ +2 net passes, or equal net passes at ≥ 25 % lower cold API cost per attempt.
4. Semantic attribution: X − `F4-stress` ≥ +3 net over ≥ 2 tasks; otherwise any gain is reported as stress-driven.
5. Operation: action/repair-limit exits ≤ C + 4 runs; ≤ 1 extra zero-action/missing-submission run.
A variant advances to validation only if it passes 1, 2 and 5; `F4-stress` runs on validation as its control.

**Validation (27 cells): replace F3-A4 for the benchmark only if the advanced variant has** ≤ 1 regression vs C,
net ≥ C + 3, and either net ≥ F3-A4 + 2 or net ≥ F3-A4 at ≥ 25 % lower cold API cost per attempt. Otherwise F3-A4
is retained. Whatever is chosen, the stress-only and semantic contributions are reported separately.

## 5. Budget

Paid calls through the `fg3` ledger (165 requests left at registration): dev lazy specs for tasks without a bundle
(≤ 10), dev escalations (≤ 15), validation specs (9, shared with F3) and F3/escalation reviews (≤ 20), joint-spec
offline economy check (≤ 12). Expected ≤ 70 requests (≈ $1 standard). GPU ≈ 4–5 h in total.
