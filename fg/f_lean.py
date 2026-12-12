"""Lean statement-only bank authoring prompt and parser for economics variant F-lean.

Drops ``reference_small`` (unused by primary ``property`` mode) and verbose prose
contract repetition to cut completion tokens by ~45-55%, while preserving
statement-only independence and full schema compatibility with ``compile_d2_bank``
and ``fg.f_verify.FGate`` (by injecting a stub ``reference_small`` returning None).

Does NOT call any paid API or Codex CLI directly; the lead invokes authoring
under the fail-closed ledger if testing ``F-lean``.
"""

from __future__ import annotations

import re

from enhanced_de import d2_contract as d2

F_LEAN_BUNDLE_V1 = """Write a concise, statement-only verification bundle from the supplied problem statement alone.
Use no tools, hidden tests, candidate code, solution algorithm, data structure,
implementation plan, or brute-force reference solver. Return exactly these two sections:

## Contract
Write 3 to 6 one-line behavioral requirements labelled POST-1, POST-2, ... covering
output syntax, bounds, structural invariants, corner cases, and complexity limits.
Do not give an algorithm or hints.

## Verification Module
Return exactly one fenced ```python code block (<120 lines). Define pure functions
using only pure standard-library operations (math, itertools, collections, random,
functools, re, bisect, heapq, decimal, fractions, string, copy), with no file I/O,
network, subprocesses, reflection, or third-party imports. At module level use only
imports, literal/arithmetic constants, and undecorated required functions (small
helpers allowed).

Define all five functions (do NOT write reference_small):
- validate_input(inp: str) -> bool: True iff all input preconditions hold.
- gen_small(seed: int, n: int) -> list[str]: n deterministic valid tiny inputs
  (typically N <= 6-8), including boundaries and corner cases.
- gen_stress(seed: int) -> list[str]: 2 deterministic valid adversarial inputs
  near the problem bounds (to expose quadratic time or recursion-depth issues).
- check_postconditions(inp: str, out: str) -> list[tuple[str, str]]: check output
  format, bounds, and structural invariants without solving the problem. Return []
  or (POST ID, short reason) pairs matching the Contract IDs.
- metamorphic_pairs(seed: int, n: int) -> list[tuple[str, str, str, str]]: up to
  n (POST ID, relation, input1, input2) tuples where relation is one of
  equal, le, ge, same_yes_no. Return [] if no sound relation applies.
"""

_LEAN_REQUIRED = frozenset({
    'validate_input', 'gen_small', 'gen_stress', 'check_postconditions', 'metamorphic_pairs',
})

_REFERENCE_STUB = '\n\ndef reference_small(inp: str) -> str | None:\n    return None\n'


def parse_lean_bundle_response(text: str) -> tuple[str, str]:
    """Parse an ``F_LEAN_BUNDLE_V1`` response into ``(contract_md, module_code)``.

    Injects a no-op ``reference_small`` stub if omitted so the resulting module
    passes ``d2_contract._check_module`` and ``compile_d2_bank`` unchanged.
    """
    match = re.fullmatch(
        r'\s*## Contract[ \t]*\n(?P<contract>.+?)\n## Verification Module[ \t]*\n'
        r'\s*```python[ \t]*\n(?P<code>.+?)\n```[ \t]*\s*',
        text.replace('\r\n', '\n'),
        re.DOTALL,
    )
    if not match:
        raise ValueError('Expected a Contract section followed by one fenced Python verification module')
    contract, code = match['contract'].strip(), match['code'].strip()
    if (not d2._POST_ID.search(contract)
            or re.search(r'^\s*```', contract, re.MULTILINE)
            or re.search(r'^\s*##\s', contract, re.MULTILINE)):
        raise ValueError('Expected one contract with POST IDs and one code fence')

    # Reject if reference_small was authored anyway? No: if omitted (expected), inject stub.
    if not re.search(r'^\s*def\s+reference_small\s*\(', code, re.MULTILINE):
        code = code + _REFERENCE_STUB

    d2._check_module(code)
    return contract, code
