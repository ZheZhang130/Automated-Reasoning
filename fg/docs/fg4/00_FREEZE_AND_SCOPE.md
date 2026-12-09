# FG4 — bounded F investigation: G3 freeze, F3 reference, scope (2026-12-09 15:45 EST)

Base: `feat/csc2108-fg3-final` @ `b975473`. New branch `feat/csc2108-fg4-f`.

## 1. G3 frozen (user decision after reviewing FG3)

Condition G for the benchmark is **`G3-replan`, strict trigger**, exactly as smoke-tested at `4cc7956`:
prompt `G3-replan-v1` `d518ca92d277da3c…`, delivery `DELIVERY_G3_MATCHED` `c17e0e87c5f568b6…`,
`fg/g3_replan.py` sha256 `7707641048b1f55e…`. No file that defines G (`fg/g3_replan.py`, `fg/g2_replan.py`,
the `# --- G3 arms ---` runner block, `fg/plan_g3.py`) may change in FG4. The benchmark launcher, preflight, analysis
tooling and ledgers are preserved; FG4 adds new modules and an isolated runner block only.

## 2. F3 reference configuration (preserved)

`F3-verify` with `stress_policy='trigger'` (FG3 amendment A4): `F3-spec-v1` `3652fe19…7f92` (effort low, lazy per task,
≤ 2 authoring calls), dual-artifact admission, gate at the first authoritative public pass, ≤ 1 `F3-review-v1`
`b8786749…6ecc` call, ≤ 1 local recheck note, public-only rollback. Files `fg/f3_specs.py` `d888e817…`,
`fg/f3_gate.py` `d0b093e5…`, `fg/f3_augment.py` `d333b614…`. FG4 alternatives are new arms; F3 is not edited.

## 3. Question

Can executable statement-only specifications improve *synthesis* (correctness, and/or frontier/local cost) when used
proactively — guiding and checking implementation from the start — rather than only detecting defects after a
public pass? Earlier F experiments tested reactive review evidence; FG1–FG3 do not answer this. Passive contract text
in the prompt (official D, enhanced D2) did not help and is not repeated.

## 4. Rules for this investigation

* Bounded: if no alternative clears its pre-stated screen on development states *and* holds on the validation
  cohort, F3 (with A4) enters the benchmark.
* Development on consumed tasks only (official final-main, FG2 pilot, FG3 pilot); a separate outcome-blind validation
  cohort from **unreserved, unconsumed** pool tasks (test3/test4 remainder). The 103 reserved holdout tasks and their
  hidden outcomes are never touched.
* Matched C (live, same seeds) and F3 baselines; controls that separate semantic specification value from
  stress-only performance testing and from extra local repair opportunity.
* Paid calls only through the approved `fg3` ledger (174 requests / $24 conservative remaining); mocks for
  development; no G changes, no H work, no benchmark launch.
* Independent design ownership: Gemini 4 Neon (via the local Antigravity CLI) proposes and ranks alternative F
  designs and challenges F3's assumptions; Codex (`gpt-6.2-sol` / `gpt-6.2-astra`, local CLI) reviews the design and
  audits the result.
