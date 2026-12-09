# FG4 implementation

FG4 uses the frozen-v6 local agent, plan-v1, and C's 20 actions, 3 public repair groups and 600-second local budget. The runner calls `F4Controller` after an authoritative public verdict on the snapshotted `solution.py`. It verifies the source and public judge digests before using the verdict as evidence.

## Check loop

- `F3LazySpec` resolves the shared `<study>/f3/specs` bank on the first public check with nonempty, byte-bound source, including a public failure. It reuses an admitted `F3-spec-v1` bank or bundle and otherwise allows up to two authoring attempts. The shared store persists and counts failed attempts. Admission uses the statement and public examples.
- The controller reuses gate results by candidate SHA-256. A gate timeout or verifier error permits one retry on the next check of the same bytes. Checks still use the gate after the feedback cap.
- `F4-tdd` appends one witness for a verified property violation, bounded-oracle mismatch, or stress timeout or crash after a public pass and returns agent-visible code 1. A tiny crash or timeout uses the implicit `POST-EXIT` property. After a public failure, it appends a witness only for a failing tiny input.
- `F4-stress` runs the F3 gate on the admitted stress-input slice of the same bank. The gate evaluates candidate exits on those inputs independently of tiny failures or checker errors. It reports a timeout or crash only after a public pass. An empty stress slice is unavailable.
- Each run delivers at most three spec sections. A candidate digest and witness identity can produce at most one section. A public result without a section keeps C's exact output and return code. `Budget.tested` receives the original public return code on every check.

## Exact feedback

Every section starts with one of these two forms.

```text
[Statement-generated check]
The public tests passed. This check is reported as failed because an extra test failed.
```

```text
[Statement-generated check]
An extra test also failed.
```

The tiny-input form uses the following lines. A compact input uses `Input ({mark} U+{code:04X} marks each line break):` and substitutes the indicated marker for each newline. The entire input is included in both forms.

```text
Input:
{input}
Your program's output:
{output}
```

A tiny timeout uses `(program timed out)` for the output. A tiny crash uses `(runtime error) {error}` with a stderr tail or `no stderr`. A property report appends `Violated property {id}: {text}` followed by `Checker message: {reason}` when available, except that `POST-EXIT` uses the frozen property text alone. Whenever the admitted reference produced output for the witness input, the report includes these lines.

```text
Expected output from the brute-force reference:
{expected}
```

A large-input witness uses the form below, followed by the applicable timeout, crash or property lines. The timeout threshold is 1.15 times the configured judge time limit, 6.9 seconds by default.

```text
Large input ({size} characters); first line: {head}
Your program did not finish within about {seconds:g} s on this input.
```

A large crash uses `Your program crashed on this input: {error}`. A property violation on a large input uses `Your program's output (start): {head}` followed by the property and checker message lines. Long first lines of large inputs are previewed with ` …`.

```text
This test was generated from the statement and may be wrong. Fix the program and re-run the check.
```

The public portion is shortened with `[… public test report shortened to fit …]` if needed to keep the section visible in the frozen 6,000-character observation window. The feedback-template SHA-256 is `e35d247f496e912c4a75b6e4c7eb17d8c7f740ecb4d88214dd4edbad725af17a`.

## Escalation and acceptance

`F4-tdd` records the first public pass with a failing gate after at least one report on a public-passing candidate in `f4.escalation_point`. It records the action and candidate SHA-256 even when the new check repeats a previously reported witness. `F4-tdd-esc` makes one `F3-review-v1` request at a matching source point. It uses the frozen verify packet, cache binding and review parser. For a large witness the packet uses the size and first-line summary. A validated REPAIR is delivered as one pending user message after the check observation and may write the tiny witness to `/workspace/.verify/f3_witness.in`. KEEP, invalid replies and provider failures deliver no review message. The normal report cap and deduplication still apply to check observations.

Acceptance ranks public-passing candidates as gate-clean, unchecked, stress-only failure, then semantic failure. Unchecked evidence includes unavailable specs, verifier errors and output that the gate could not inspect. Within a rank, the latest public observation wins. The stress control ranks on stress exit evidence alone. An unjudged final snapshot can receive one public-only verdict and, if it passes, a gate check using the available bank. If there is no public pass, the final bytes are submitted as in C. When acceptance chooses a different snapshot, the runner saves the previous file as `solution.pre_f4_select.py` and submits the chosen bytes. The record includes both the final snapshot and the latest public-pass choice as the public-only comparison. The mechanism never consults hidden outcomes.

## Telemetry and planning

The hook shifts both local deadlines by its elapsed time. The result records local gross and net seconds, gate time, spec resolution and authoring telemetry, and review wait time. Finish-time public judging and gating are recorded separately from the local clock. Each check records its gate label, timeout and cache status. Each report records its kind, component, candidate SHA-256, witness digest and action. The result also records review outcomes and the acceptance decision. The analyzer shows the F4 report counts and components, escalation and acceptance, and pairs each state to C using the existing source prefixes and `f4v` for validation.

```powershell
python -m fg.plan_f4 f4dev --states-json E:\CSC2108Local\fg3-study\plans\f4-dev-states.json --cohort fg4-dev-v1
python -m fg.plan_f4 f4dev-esc --states-json E:\CSC2108Local\fg3-study\plans\f4-dev-states.json --escalation-from E:\CSC2108Local\fg3-study\runs\f4dev
```

The first invocation emits `F4-tdd` and `F4-stress`. The second emits `F4-tdd-esc` only for exact task, seed and state ID matches in completed F4-tdd results that reached the recorded point. It pins the source plan when its digest is available. Both commands generate specs without running candidates or calling a provider.

## Review fixes

- Each gate attempt has up to 300 seconds across Docker dispatches, with 10 seconds reserved for cleanup. This covers the full default candidate batch even when every tiny input times out. A later verifier timeout preserves a classified witness. F4 records gate seconds, attempts and timeouts outside the local clock and applies the caller's outer timeout as supplied.
- A gate pass with missing candidate output is recorded as `UNCHECKED` when the output was needed for verification. It earns unchecked acceptance rank and generates no report.
- Fork specs carry the source public-check actions and candidate digests through escalation. A divergent replay records `escalation_skipped` as `diverged` and skips the review request. The runner checks the pinned `plan_sha256` on every F4 arm.
- Expected and actual output previews each use at most 12 lines and 800 characters. Stderr uses at most 5 lines and 300 characters. Clipping adds `(truncated)`. Large inputs are represented by their size and first-line preview, and a review names the witness file only after the workspace write succeeds.

## Tests

`fg.test_f4` exercises the F4 controller, runner integration, planner and analyzer with mock providers and judges. It covers full tiny-input formatting, the brute-force expected value, return codes and repair accounting, output identity, gate memoization and the time limit, report caps, independent stress checks, lazy authoring failures, candidate selection, escalation delivery and KEEP, and strict isolation from C, G3-replan and F3-verify.

```powershell
$env:PYTHONUTF8 = '1'
$env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
& 'E:\CSC2108Local\.venv\Scripts\python.exe' -m unittest fg.test_f4 fg.test_f3 fg.test_g3 fg.test_bench fg.test_g2_and_c2 fg.test_g_and_ledger fg.test_f2 fg.test_f_verify fg.test_analyze_fg3
```

The suite collected 228 tests. It passed 227 and skipped the existing Docker integration test because Docker or its `python:3.11-slim-bookworm` image was unavailable. All 27 FG4 tests passed.
