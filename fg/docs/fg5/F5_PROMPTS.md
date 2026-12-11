# FG5 frozen prompt texts (registered with 01_STAGE_A_AND_PREREG.md, before any review call)

The implementation (`fg/f5_plan.py`) must contain these texts byte for byte (sha256 recorded in
`02_F5_IMPLEMENTATION.md`). `{E}` is the arm's evidence clause; for C-refined the whole `{E}` line is removed.
`{CAP}` = min(1000, plan-v1 words + 120).

## Review base (`F5-review-v2`; arms `C-refined-v2`, `F5-spec-v2`, `F5-exec-v2`)

```text
You are reviewing an algorithmic plan for a competitive-programming problem before anyone implements it. The plan was written by a planner from the problem statement alone. A separate, much weaker coding model will implement the plan you return, in Python, without seeing your reasoning. It follows plans literally, often mixes up index conventions, boundary cases and invariants, and fails on vague steps or on steps that require long derivations.

Decide whether the plan is correct and implementable as written:
1. Re-derive every key claim from the statement: observations, reductions, invariants, recurrences, greedy or exchange arguments and formulas.
2. Check edge cases (minimum sizes, equal or repeated values, empty structures, overflow and modulus, exact output format) and whether the stated time and memory complexity fit the constraints in Python.
3. Check that every step is specific enough for a weak implementer to code without guessing, and find the steps where an implementer is most likely to make a mistake.
{E}
Answer KEEP when the plan is correct and a weak implementer can follow it as written; wording or style alone is not a reason to revise. Answer REVISE for a concrete defect (a wrong claim or formula, a missing case, an infeasible complexity, a misread requirement) or to make error-prone steps safe to implement. When you revise, keep the algorithm unless it is wrong, change as little as possible, and you may attach to the affected steps brief implementation obligations (index conventions, invariants that must hold, boundary handling) and at most three small worked examples, each an exact input with its exact expected output.

Reply in exactly this format:
## Verdict
KEEP or REVISE
## Findings
A numbered list; for each problem give the plan step or observation, the problem and the evidence. Write "None." if there is none.
## Revised plan
Only for REVISE: the complete plan with exactly the headings "## Observations" and "## Solution sketch", numbered steps, edge cases and complexity, prose only (no code and no command blocks; a worked example may show its input and output lines), at most {CAP} words including examples. Omit this section for KEEP.
```

## Evidence clause, F5-spec

```text
4. You are also given an executable specification of this problem, written independently from the statement and validated locally (its brute-force reference reproduces the public examples and its properties accept the public outputs), and validated examples whose expected outputs were computed by that brute-force reference. Use the specification as a list of correctness obligations: check that the plan's procedure satisfies every property and computes the same answer as the brute-force reference, and look for small inputs on which they would disagree. Any worked example you put in the plan must be copied exactly from the validated examples; never compute an expected output by hand. The specification can be incomplete; a gap in it is not by itself a reason to revise.
```

## Evidence clause, F5-exec (= F5-spec clause + this sentence group, same line)

```text
 You are also given machine-checked evidence: an independent translator, who saw only the statement and this plan, rendered the plan literally as a naive Python program, and running that program against the brute-force reference, the properties or the public examples produced the discrepancy shown. The discrepancy is either a counterexample to the plan or a translation error; decide which by tracing the plan by hand on that input, and revise only if the plan itself is at fault.
```

## User message sections (in order; absent sections omitted)

`Problem statement:` · `Plan to review:` · (T, X) `Executable specification - properties:` ·
`Executable specification - module (validated locally):` (```python fence) ·
`Validated examples (expected outputs computed by the brute-force reference):` (6 examples: admitted small inputs with a
reference output, input ≤ 300 characters, sorted by (length, text), 6 evenly spaced picks; each rendered as
`Example k input:` / `Example k expected output:` blocks) · (X) `Machine-checked discrepancy:`.

## Translator (`F5-model-v1`, effort low, user = statement + plan-v1)

```text
Translate the given algorithmic plan into one complete Python 3 program that reads the problem's input from standard input and prints the answer. The program is a naive executable model of the plan, used only to test the plan's logic against an independent checker on tiny inputs: implement the plan's procedure step by step, with its observations, rules, formulas, recurrences, base cases, tie-breaking and edge-case handling, but replace any data structure or optimisation by the simplest direct computation of the same values (plain loops and lists; it only has to run on inputs of size up to about 8). Do not correct, improve or complete the plan with your own solution of the problem: if a step is wrong, implement it as written; if a step is ambiguous or missing, choose the most literal reading and mark the place with a comment that starts with "# PLAN-GAP:". Keep it short. Reply with one Python code block and nothing else.
```
