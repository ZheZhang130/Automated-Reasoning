"""Lower-cost statement-only specification authoring, compilation, and lazy bank loading for F2.

Design principles (see ``fg/docs/fg2/F2_DESIGN.md``):
- Statement-only independence: the spec author NEVER sees ``plan-v1``, candidate code,
  solution algorithms, or hidden tests (avoids common-mode errors; Endres et al. FSE 2024).
- Strict arm separation: pure-property specs (``F2_SPEC_PROP_V1``) never author or enable
  ``reference_small``; bounded-oracle specs (``F2_SPEC_ORACLE_V1``) are explicitly labelled
  and never mix with pure-property checks.
- Lean, high-yield targets: drops ``metamorphic_pairs`` (0/13 unique catches overnight,
  ~10% of bank tokens, ~2x gate runtime) and tightens contract prose + module length to cut
  per-bank completion tokens by ~55-65% vs ``D2_BUNDLE_V1``.
- Lazy authoring: ``LazyBankProvider`` authors and compiles a bank only on the task's FIRST
  authoritative public pass (skipping tasks that never reach public pass and optionally
  gating by statement-level difficulty), caching atomically by ``statement_sha256``.
- All paid calls go strictly through ``fg.ledger_fg.api_chat``; compilation runs only on
  public examples inside throwaway containers (never touching agent workspaces).
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import time
from pathlib import Path

from enhanced_de import d2_contract as d2
from guided_agent.common import sha256_file, sha256_text, utc_now, write_json

from . import compile_bank as cb
from . import f_verify as fv
from . import ledger_fg

STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')


SCHEMA_BUNDLE_F2 = 'csc2108-f2-spec-bundle-v1'

DEFAULT_F2_SPEC_MODEL = 'gpt-6.2-sol'
DEFAULT_F2_SPEC_EFFORT = 'low'
DEFAULT_F2_SPEC_MAX_TOKENS = 4000
DEFAULT_F2_SPEC_TIMEOUT = 180

# ---------------------------------------------------------------------------
# Versioned, sha256-hashed statement-only prompts
# ---------------------------------------------------------------------------

F2_SPEC_PROP_V1 = """Write a lean, statement-only executable verification spec from the problem statement alone.
Use no tools, hidden tests, candidate code, implementation plan, or solution algorithm.
Return EXACTLY these two sections and nothing else:

## Contract
Write 3 to 5 concise single-line requirements labelled POST-1, POST-2, ...
Focus on high-yield checkable requirements: exact output syntax/cardinality, exact value bounds,
conservation/structural/combinatorial invariants, exact boundary or degenerate-case implications,
and the time-limit complexity requirement. Avoid trivial type-only filler checks.
Do NOT describe a solution algorithm or data structure.

## Verification Module
Return exactly one fenced ```python code block (aim for <= 90 lines). Define pure functions
using only pure Python standard-library imports (math, itertools, collections, random, functools,
re, bisect, heapq, decimal, fractions, string, copy). No file I/O, network, subprocesses,
reflection, or third-party imports. At module level use only imports, literal constants, and
undecorated function definitions (small helper functions allowed).

Define EXACTLY these four functions:
- validate_input(inp: str) -> bool: True iff all input preconditions in the statement hold.
- gen_small(seed: int, n: int) -> list[str]: n deterministic valid small inputs (N typically <= 8)
  explicitly covering minimal boundaries (N=1, minimum/maximum values), equal/duplicate/tie cases,
  zero or degenerate cases, and diverse small random cases using random.Random(seed).
- gen_stress(seed: int) -> list[str]: two deterministic valid adversarial inputs near the stated
  bounds (or at a scale a fast solution handles within two seconds) targeting quadratic loops,
  worst-case value ranges, or recursion depth where applicable.
- check_postconditions(inp: str, out: str) -> list[tuple[str, str]]: check output syntax, bounds,
  structural/conservation invariants, and exact boundary/special-case implications without
  re-solving the general problem. Return [] if all checks pass, else (POST-k, concise reason) pairs.
  Never invent unsound checks that could reject a valid answer.
"""

F2_SPEC_ORACLE_V1 = """Write a lean, statement-only bounded small-input specification oracle from the problem statement alone.
Use no tools, hidden tests, candidate code, implementation plan, or solution algorithm.
This is an explicitly labelled bounded brute-force differential oracle for tiny inputs ONLY.
Return EXACTLY this section and nothing else:

## Verification Module
Return exactly one fenced ```python code block (aim for <= 95 lines). Define pure functions
using only pure Python standard-library imports (math, itertools, collections, random, functools,
re, bisect, heapq, decimal, fractions, string, copy). No file I/O, network, subprocesses,
reflection, or third-party imports. At module level use only imports, literal constants, and
undecorated function definitions (small helper functions allowed; @functools.cache / lru_cache
permitted on helper functions only).

Define EXACTLY these four functions:
- validate_input(inp: str) -> bool: True iff all input preconditions in the statement hold.
- gen_small(seed: int, n: int) -> list[str]: n deterministic valid tiny inputs (keep N tiny,
  typically <= 6-8, so exact brute-force evaluation finishes in < 50 ms) covering minimal
  boundaries, duplicates/ties, zeros/extremes, and diverse small random cases via random.Random(seed).
- gen_stress(seed: int) -> list[str]: two deterministic valid adversarial inputs near the stated
  bounds (or at a scale a fast solution handles within two seconds) to catch TLE/RE.
- reference_small(inp: str) -> str | None: literal, exhaustive specification evaluator for tiny
  inputs directly from the problem definition. Return the exact expected stdout string ending with
  '\\n', or return None if the input is too large for fast exact evaluation or if multiple distinct
  outputs are valid. NEVER approximate or guess.
"""

SPEC_PROMPTS: dict[str, str] = {
    'F2-spec-prop-v1': F2_SPEC_PROP_V1,
    'F2-spec-oracle-v1': F2_SPEC_ORACLE_V1,
}

SPEC_PROMPT_FOR_KIND: dict[str, str] = {
    'property': 'F2-spec-prop-v1',
    'oracle': 'F2-spec-oracle-v1',
}

SPEC_PROMPT_SHA256: dict[str, str] = {
    pid: sha256_text(text) for pid, text in SPEC_PROMPTS.items()
}

D2_BUNDLE_PROMPT_SHA256: str = sha256_text(d2.D2_BUNDLE_V1)

# Allowlist of statement-only API authoring prompts permitted for F2 banks.
ALLOWED_STATEMENT_ONLY_PROMPT_SHA256: dict[str, str] = {
    D2_BUNDLE_PROMPT_SHA256: 'D2_BUNDLE_V1',
    SPEC_PROMPT_SHA256['F2-spec-prop-v1']: 'F2-spec-prop-v1',
    SPEC_PROMPT_SHA256['F2-spec-oracle-v1']: 'F2-spec-oracle-v1',
}


def spec_messages_for(kind: str, statement: str) -> list[dict]:
    """Build exact system+user message list for statement-only F2 spec authoring."""
    if kind not in SPEC_PROMPT_FOR_KIND:
        raise ValueError(f'Unknown F2 spec kind: {kind!r} (expected property or oracle)')
    prompt_id = SPEC_PROMPT_FOR_KIND[kind]
    return [
        {'role': 'system', 'content': SPEC_PROMPTS[prompt_id]},
        {'role': 'user', 'content': f'Problem statement:\n\n{statement}'},
    ]


def spec_messages_sha256(kind: str, statement: str) -> str:
    """Compute sha256 of the exact full messages list sent to the spec author."""
    return sha256_text(json.dumps(spec_messages_for(kind, statement), sort_keys=True))


def spec_provider_config(
    *,
    model: str = DEFAULT_F2_SPEC_MODEL,
    effort: str = DEFAULT_F2_SPEC_EFFORT,
    max_completion_tokens: int = DEFAULT_F2_SPEC_MAX_TOKENS,
    fixed: bool = False,
    api_model: str | None = None,
) -> dict:
    return {
        'kind': 'fixed' if fixed else 'openai-api',
        'model': model,
        'api_model': model if fixed else (api_model or model),
        'effort': effort,
        'max_completion_tokens': int(max_completion_tokens),
    }


def is_statement_only_api_provider(provider: str | None) -> bool:
    """Return True iff bank bundle_provider came from the statement-only OpenAI API."""
    if not isinstance(provider, str):
        return False
    return provider == 'api' or provider.startswith('openai-api:')


def _module_reference_info(module_code: str) -> tuple[bool, list[str]]:
    """Inspect a verification module AST for reference_small definition and callers.

    Returns ``(has_nonstub_reference_small, non_ref_callers)``.
    """
    tree = ast.parse(module_code)
    has_nonstub_ref = False
    non_ref_callers: list[str] = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        if node.name == 'reference_small':
            # Check if body is strictly a no-op stub (optional docstring + return None / pass).
            stmts = list(node.body)
            if (stmts and isinstance(stmts[0], ast.Expr)
                    and isinstance(stmts[0].value, ast.Constant)
                    and isinstance(stmts[0].value.value, str)):
                stmts = stmts[1:]
            is_stub = (
                len(stmts) == 1
                and (
                    isinstance(stmts[0], ast.Pass)
                    or (isinstance(stmts[0], ast.Return)
                        and (stmts[0].value is None
                             or (isinstance(stmts[0].value, ast.Constant) and stmts[0].value.value is None)))
                )
            )
            if not is_stub:
                has_nonstub_ref = True
        else:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name) and sub.id == 'reference_small':
                    non_ref_callers.append(node.name)
                    break
    return has_nonstub_ref, non_ref_callers


def strip_bank_for_property_mode(bank: dict) -> dict:
    """Return a property-mode copy of ``bank`` that CANNOT execute or forward ``reference_small``.

    - Asserts via AST that no function outside ``reference_small`` references ``reference_small``.
    - Replaces ``reference_small`` in ``module_code`` with a no-op ``return None`` stub and
      re-validates the module with ``d2._check_module``.
    - Strips ``ref_output`` from every ``small_pools`` entry and sets ``oracle_enabled = False``.
    """
    module_code = bank.get('module_code') or ''
    _has_nonstub, callers = _module_reference_info(module_code)
    if callers:
        raise ValueError(
            f'Property-mode bank {bank.get("task_id")!r} must not call reference_small from {callers}'
        )

    tree = ast.parse(module_code)
    lines = module_code.replace('\r\n', '\n').splitlines(keepends=True)
    ref_nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == 'reference_small'
    ]
    if ref_nodes:
        # Replace from bottom to top so line indices remain valid.
        for node in sorted(ref_nodes, key=lambda n: n.lineno, reverse=True):
            start_idx = node.lineno - 1
            end_idx = node.end_lineno  # exclusive 0-based index
            lines[start_idx:end_idx] = ['def reference_small(inp: str) -> str | None:\n', '    return None\n']
        sanitized_code = ''.join(lines)
    else:
        sanitized_code = module_code.rstrip() + '\n' + _STUB_REFERENCE

    d2._check_module(sanitized_code)
    has_nonstub_after, callers_after = _module_reference_info(sanitized_code)
    if has_nonstub_after or callers_after:
        raise ValueError('Failed to strip reference_small for property mode')

    stripped_pools = []
    for pool in (bank.get('small_pools') or []):
        stripped_pools.append([
            {k: v for k, v in case.items() if k != 'ref_output'}
            for case in pool
        ])

    out = dict(bank)
    out['module_code'] = sanitized_code
    out['small_pools'] = stripped_pools
    out['oracle_enabled'] = False
    out['property_mode_sanitized'] = True
    return out


def verify_bank_provenance(
    bank: dict,
    *,
    expected_mode: str = 'property',
    manifest: dict | None = None,
    bank_path: str | Path | None = None,
) -> dict:
    """Verify that a bank comes from statement-only API authoring with a recorded prompt hash.

    Raises ``ValueError`` if provenance checks fail. Returns a provenance summary dict.
    """
    if expected_mode not in ('property', 'oracle'):
        raise ValueError(f'Unknown expected_mode: {expected_mode!r}')

    provider = bank.get('bundle_provider')
    if not is_statement_only_api_provider(provider):
        raise ValueError(
            f'Bank {bank.get("task_id")!r} has unverified/non-API bundle_provider={provider!r} '
            '(require statement-only API authoring)'
        )

    prompt_sha = bank.get('prompt_sha256')
    prompt_name = ALLOWED_STATEMENT_ONLY_PROMPT_SHA256.get(prompt_sha or '')
    if prompt_name is None:
        raise ValueError(
            f'Bank {bank.get("task_id")!r} has unrecognized prompt_sha256={prompt_sha!r} '
            '(must match a recorded statement-only authoring prompt)'
        )

    spec_kind = bank.get('f2_spec_kind')
    if expected_mode == 'property' and (prompt_name == 'F2-spec-oracle-v1' or spec_kind == 'oracle'):
        raise ValueError(f'Cannot use oracle-only bank {bank.get("task_id")!r} in property mode')
    if expected_mode == 'oracle' and (prompt_name == 'F2-spec-prop-v1' or spec_kind == 'property'):
        raise ValueError(f'Cannot use property-only bank {bank.get("task_id")!r} in oracle mode')

    has_nonstub_ref, non_ref_callers = _module_reference_info(bank.get('module_code') or '')
    if expected_mode == 'property' and non_ref_callers:
        raise ValueError(
            f'Property-mode bank {bank.get("task_id")!r} calls reference_small from {non_ref_callers}'
        )

    contains_ref_outputs = any(
        case.get('ref_output') is not None
        for pool in (bank.get('small_pools') or [])
        for case in pool
    )
    bank_sha = sha256_file(bank_path) if (bank_path is not None and Path(bank_path).is_file()) else None

    if manifest is not None:
        tid = bank.get('task_id')
        entries = manifest.get('banks') if isinstance(manifest.get('banks'), dict) else manifest
        entry = entries.get(tid) if isinstance(entries, dict) else None
        if entry is None and bank_path is not None and isinstance(entries, dict):
            entry = entries.get(Path(bank_path).name)
        if not isinstance(entry, dict):
            raise ValueError(f'Bank {tid!r} not found in provenance manifest')
        if entry.get('source') and entry['source'] != 'statement_only_api':
            raise ValueError(f'Manifest source for {tid!r} is {entry["source"]!r}, expected statement_only_api')
        if entry.get('prompt_sha256') and entry['prompt_sha256'] != prompt_sha:
            raise ValueError(f'Manifest prompt_sha256 mismatch for {tid!r}')
        if entry.get('bank_sha256') and bank_sha is not None and entry['bank_sha256'] != bank_sha:
            raise ValueError(f'Manifest bank_sha256 mismatch for {tid!r}')

    return {
        'source': 'statement_only_api',
        'bundle_provider': provider,
        'prompt_name': prompt_name,
        'prompt_sha256': prompt_sha,
        'reused_d2_bank': prompt_name == 'D2_BUNDLE_V1',
        'contains_reference_function': has_nonstub_ref,
        'contains_ref_outputs': contains_ref_outputs,
        'bank_sha256': bank_sha,
    }

_PROP_REQUIRED_FUNCS = frozenset({'validate_input', 'gen_small', 'gen_stress', 'check_postconditions'})
_ORACLE_REQUIRED_FUNCS = frozenset({'validate_input', 'gen_small', 'gen_stress', 'reference_small'})

_ORACLE_STUB_CONTRACT = (
    '- **POST-1** Output must match the literal problem specification on bounded tiny inputs '
    'and finish within the judge time limit on worst-case inputs.'
)

_STUB_METAMORPHIC = '\ndef metamorphic_pairs(seed: int, n: int) -> list[tuple[str, str, str, str]]:\n    return []\n'
_STUB_REFERENCE = '\ndef reference_small(inp: str) -> str | None:\n    return None\n'
_STUB_POSTCOND = '\ndef check_postconditions(inp: str, out: str) -> list[tuple[str, str]]:\n    return []\n'


# ---------------------------------------------------------------------------
# Parsing, AST validation, and stub injection
# ---------------------------------------------------------------------------

def _defined_functions(code: str) -> set[str]:
    tree = ast.parse(code)
    return {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}


def inject_lean_stubs(code: str, *, kind: str) -> str:
    """Inject no-op stubs so lean 4-function modules satisfy the 6-function bank schema.

    Hard separation invariant:
    - ``kind='property'`` rejects any authored ``reference_small`` and injects a ``None`` stub.
    - ``kind='oracle'`` rejects any authored ``check_postconditions`` and injects an ``[]`` stub.
    """
    if kind not in ('property', 'oracle'):
        raise ValueError(f'Unknown F2 spec kind: {kind!r}')
    defs = _defined_functions(code)
    out = code.rstrip() + '\n'
    if kind == 'property':
        missing = sorted(_PROP_REQUIRED_FUNCS - defs)
        if missing:
            raise ValueError(f'Lean property module missing required functions: {missing}')
        if 'reference_small' in defs:
            raise ValueError('Pure-property spec must not define reference_small (keep oracle arm separate)')
        if 'metamorphic_pairs' not in defs:
            out += _STUB_METAMORPHIC
        out += _STUB_REFERENCE
    else:
        missing = sorted(_ORACLE_REQUIRED_FUNCS - defs)
        if missing:
            raise ValueError(f'Lean oracle module missing required functions: {missing}')
        if 'check_postconditions' in defs:
            raise ValueError('Bounded-oracle spec must not define check_postconditions (keep property arm separate)')
        out += _STUB_POSTCOND
        if 'metamorphic_pairs' not in defs:
            out += _STUB_METAMORPHIC
    # Full AST safety + 6-function contract validation.
    d2._check_module(out)
    return out


def parse_prop_spec_response(text: str) -> tuple[str, str]:
    """Parse ``F2_SPEC_PROP_V1`` output into ``(contract_md, full_module_code)``."""
    match = re.fullmatch(
        r'\s*## Contract[ \t]*\n(?P<contract>.+?)\n## Verification Module[ \t]*\n'
        r'\s*```python[ \t]*\n(?P<code>.+?)\n```[ \t]*\s*',
        text.replace('\r\n', '\n'),
        re.DOTALL,
    )
    if not match:
        raise ValueError('Expected ## Contract followed by ## Verification Module with one ```python block')
    contract = match.group('contract').strip()
    raw_code = match.group('code').strip()
    if (not d2._POST_ID.search(contract) or re.search(r'^\s*```', contract, re.MULTILINE)
            or re.search(r'^\s*##\s', contract, re.MULTILINE)):
        raise ValueError('Contract section must include POST-k IDs and no nested fences or headings')
    module_code = inject_lean_stubs(raw_code, kind='property')
    return contract, module_code


def parse_oracle_spec_response(text: str) -> tuple[str, str]:
    """Parse ``F2_SPEC_ORACLE_V1`` output into ``(stub_contract_md, full_module_code)``."""
    match = re.fullmatch(
        r'\s*## Verification Module[ \t]*\n\s*```python[ \t]*\n(?P<code>.+?)\n```[ \t]*\s*',
        text.replace('\r\n', '\n'),
        re.DOTALL,
    )
    if not match:
        raise ValueError('Expected ## Verification Module with one ```python block')
    raw_code = match.group('code').strip()
    module_code = inject_lean_stubs(raw_code, kind='oracle')
    return _ORACLE_STUB_CONTRACT, module_code


def parse_f2_spec_response(text: str, *, kind: str) -> tuple[str, str]:
    if kind == 'property':
        return parse_prop_spec_response(text)
    if kind == 'oracle':
        return parse_oracle_spec_response(text)
    raise ValueError(f'Unknown F2 spec kind: {kind!r}')


# ---------------------------------------------------------------------------
# Authoring through fg.ledger_fg (statement-only)
# ---------------------------------------------------------------------------

def verify_f2_spec_bundle(
    bundle: dict,
    *,
    task_id: str,
    statement: str,
    kind: str,
    expected_provider_config: dict | None = None,
) -> dict:
    """Verify full-message binding, prompt hash, digests, and AST safety of a lean F2 spec bundle.

    Raises ``ValueError`` on any mismatch or tampering.
    """
    if not isinstance(bundle, dict):
        raise ValueError('F2 spec bundle must be a JSON object')
    if kind not in SPEC_PROMPT_FOR_KIND:
        raise ValueError(f'Unknown F2 spec kind: {kind!r}')
    prompt_id = SPEC_PROMPT_FOR_KIND[kind]
    prompt_sha = SPEC_PROMPT_SHA256[prompt_id]
    stmt_sha = sha256_text(statement)
    expected_msg_sha = spec_messages_sha256(kind, statement)

    if bundle.get('schema') != SCHEMA_BUNDLE_F2:
        raise ValueError(f'Unexpected F2 spec bundle schema: {bundle.get("schema")!r}')
    if bundle.get('task_id') != task_id:
        raise ValueError(f'F2 spec bundle task_id mismatch: {bundle.get("task_id")!r} != {task_id!r}')
    if bundle.get('spec_kind') != kind:
        raise ValueError(f'F2 spec bundle kind mismatch: {bundle.get("spec_kind")!r} != {kind!r}')
    if bundle.get('prompt_id') != prompt_id or bundle.get('prompt_sha256') != prompt_sha:
        raise ValueError(f'F2 spec bundle prompt mismatch for {task_id!r}')
    if bundle.get('statement_sha256') != stmt_sha:
        raise ValueError(f'F2 spec bundle statement_sha256 mismatch for {task_id!r}')
    if bundle.get('messages_sha256') != expected_msg_sha:
        raise ValueError(
            f'F2 spec bundle messages_sha256 mismatch for {task_id!r}: '
            f'{bundle.get("messages_sha256")!r} != {expected_msg_sha!r}'
        )
    if expected_provider_config is not None and bundle.get('provider_config') != expected_provider_config:
        raise ValueError(
            f'F2 spec bundle provider_config mismatch for {task_id!r}: '
            f'{bundle.get("provider_config")!r} != {expected_provider_config!r}'
        )

    contract_md = bundle.get('contract_md')
    module_code = bundle.get('module_code')
    if not isinstance(contract_md, str) or not isinstance(module_code, str):
        raise ValueError(f'F2 spec bundle missing contract_md or module_code for {task_id!r}')
    if bundle.get('contract_sha256') != sha256_text(contract_md):
        raise ValueError(f'F2 spec bundle contract_sha256 mismatch for {task_id!r}')
    if bundle.get('module_sha256') != sha256_text(module_code):
        raise ValueError(f'F2 spec bundle module_sha256 mismatch for {task_id!r}')
    raw_sha = bundle.get('raw_response_sha256')
    if not isinstance(raw_sha, str) or len(raw_sha) != 64:
        raise ValueError(f'F2 spec bundle missing valid raw_response_sha256 for {task_id!r}')

    d2._check_module(module_code)
    if kind == 'property':
        has_ref, callers = _module_reference_info(module_code)
        if has_ref or callers:
            raise ValueError(f'Property-mode F2 spec bundle {task_id!r} must not define/call reference_small')
    return bundle


def load_f2_spec_bundle(
    path: str | Path,
    *,
    task_id: str,
    statement: str,
    kind: str,
    expected_provider_config: dict | None = None,
) -> dict:
    """Load and verify a lean F2 spec bundle from disk (refuses on any mismatch)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return verify_f2_spec_bundle(
        data,
        task_id=task_id,
        statement=statement,
        kind=kind,
        expected_provider_config=expected_provider_config,
    )


def _existing_valid_bundle(
    path: Path,
    *,
    task_id: str,
    statement: str,
    prompt_id: str,
    prompt_sha: str,
    kind: str,
    provider_config: dict | None = None,
) -> dict | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError(f'Corrupt F2 spec bundle at {path}: {exc}') from exc
    if not isinstance(data, dict):
        raise ValueError(f'Corrupt F2 spec bundle at {path}: expected JSON object')
    stmt_sha = sha256_text(statement)
    # Different statement / prompt / provider_config => cache miss (caller may re-author).
    if (data.get('task_id') != task_id
            or data.get('spec_kind') != kind
            or data.get('statement_sha256') != stmt_sha
            or data.get('prompt_id') != prompt_id):
        return None
    if provider_config is not None and data.get('provider_config') is not None and data.get('provider_config') != provider_config:
        return None
    # Same logical target => verify full-message & response/module integrity; refuse on tampering/mismatch!
    return verify_f2_spec_bundle(
        data,
        task_id=task_id,
        statement=statement,
        kind=kind,
        expected_provider_config=provider_config,
    )


def author_f2_spec(
    *,
    statement: str,
    task_id: str,
    out_path: str | Path,
    kind: str = 'property',
    model: str = DEFAULT_F2_SPEC_MODEL,
    effort: str = DEFAULT_F2_SPEC_EFFORT,
    max_completion_tokens: int = DEFAULT_F2_SPEC_MAX_TOKENS,
    timeout: int = DEFAULT_F2_SPEC_TIMEOUT,
    ledger_path: str | Path | None = None,
    allow_noncanonical: bool = False,
    transport=None,
    fixed_response: str | None = None,
) -> dict:
    """Author a lean statement-only F2 spec bundle once at ``out_path``.

    Paid calls go strictly through ``fg.ledger_fg.api_chat`` (never directly to HTTP).
    Artifacts are bound to ``messages_sha256`` (sha256 of exact system + user messages),
    ``prompt_id`` / ``prompt_sha256``, ``provider_config`` (incl. resolved API model),
    and output digests, and verified on load. Reused artifacts report ``cost_usd=0.0``
    and keep original spend in ``historical_cost_usd``.
    """
    if kind not in SPEC_PROMPT_FOR_KIND:
        raise ValueError(f'Unknown F2 spec kind: {kind!r} (expected property or oracle)')
    prompt_id = SPEC_PROMPT_FOR_KIND[kind]
    prompt_sha = SPEC_PROMPT_SHA256[prompt_id]
    stmt_sha = sha256_text(statement)
    messages = spec_messages_for(kind, statement)
    msg_sha = sha256_text(json.dumps(messages, sort_keys=True))
    resolved_api_model = model if fixed_response is not None else (
        ledger_fg.PINNED_API_MODEL if transport is None else model
    )
    prov_cfg = spec_provider_config(
        model=model,
        effort=effort,
        max_completion_tokens=max_completion_tokens,
        fixed=fixed_response is not None,
        api_model=resolved_api_model,
    )

    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cached = _existing_valid_bundle(
        path,
        task_id=task_id,
        statement=statement,
        prompt_id=prompt_id,
        prompt_sha=prompt_sha,
        kind=kind,
        provider_config=prov_cfg,
    )
    if cached is not None:
        hist_cost = float(cached.get('historical_cost_usd', cached.get('cost_usd') or 0.0))
        return dict(cached) | {
            'reused': True,
            'cache_hit': True,
            'fresh_request': False,
            'cost_usd': 0.0,
            'historical_cost_usd': hist_cost,
        }

    t0 = time.monotonic()
    if fixed_response is not None:
        raw_text = fixed_response
        usage = {'prompt_tokens': 0, 'completion_tokens': 0}
        cost_usd = 0.0
        request_id = None
        provider_label = 'fixed'
        used_model = model
    else:
        reply = ledger_fg.api_chat(
            messages=messages,
            entry={
                'kind': f'f2-spec-{kind}',
                'task_id': task_id,
                'prompt_id': prompt_id,
                'prompt_sha256': prompt_sha,
                'statement_sha256': stmt_sha,
                'messages_sha256': msg_sha,
            },
            effort=effort,
            max_completion_tokens=max_completion_tokens,
            timeout=timeout,
            ledger_path=ledger_path if ledger_path is not None else ledger_fg.CANONICAL_LEDGER,
            allow_noncanonical=allow_noncanonical,
            transport=transport,
        )
        raw_text = reply['text']
        usage = reply['usage']
        cost_usd = float(reply['cost_usd'] or 0.0)
        request_id = reply.get('request_id')
        used_model = (reply.get('payload') or {}).get('model') or reply.get('api_model') or model
        provider_label = f'openai-api:{used_model}'

    contract_md, module_code = parse_f2_spec_response(raw_text, kind=kind)
    artifact = {
        'schema': SCHEMA_BUNDLE_F2,
        'task_id': task_id,
        'spec_kind': kind,
        'prompt_id': prompt_id,
        'prompt_sha256': prompt_sha,
        'statement_sha256': stmt_sha,
        'messages_sha256': msg_sha,
        'provider': provider_label,
        'provider_config': prov_cfg,
        'model': used_model,
        'resolved_api_model': resolved_api_model,
        'effort': effort,
        'request_id': request_id,
        'usage': usage,
        'cost_usd': cost_usd,
        'historical_cost_usd': cost_usd,
        'seconds': round(time.monotonic() - t0, 3),
        'authored_at': utc_now(),
        'contract_md': contract_md,
        'contract_sha256': sha256_text(contract_md),
        'module_code': module_code,
        'module_sha256': sha256_text(module_code),
        'raw_response_sha256': sha256_text(raw_text),
    }
    write_json(path, artifact)
    return dict(artifact) | {
        'reused': False,
        'cache_hit': False,
        'fresh_request': True,
        'historical_cost_usd': 0.0,
    }


# ---------------------------------------------------------------------------
# Compilation & public-example calibration (throwaway container only)
# ---------------------------------------------------------------------------

def compile_f2_bank(
    bundle_path: str | Path,
    task_bundle_dir: str | Path,
    out_path: str | Path,
    *,
    kind: str | None = None,
    pools: int = 3,
    per_pool: int = 15,
    stress_seed: int = 909,
    force: bool = False,
    docker_runner=None,
) -> dict:
    """Compile a statement-only F2 spec bundle into a public-calibrated bank.

    Verifies the bundle's full-message binding and digests on load before compiling.
    Enforces strict separation:
    - ``property`` banks set ``oracle_enabled=False`` and skip metamorphic generation.
    - ``oracle`` banks set ``property_enabled=False`` and skip metamorphic generation.
    """
    bpath = Path(bundle_path)
    out = Path(out_path)
    tdir = Path(task_bundle_dir)
    task = json.loads((tdir / 'task.json').read_text(encoding='utf-8'))
    raw_bundle = json.loads(bpath.read_text(encoding='utf-8'))
    spec_kind = kind or raw_bundle.get('spec_kind') or 'property'
    if spec_kind not in ('property', 'oracle'):
        raise ValueError(f'Unknown F2 spec kind: {spec_kind!r}')
    bundle = verify_f2_spec_bundle(
        raw_bundle,
        task_id=task['task_id'],
        statement=task['statement'],
        kind=spec_kind,
    )

    if out.exists() and not force:
        try:
            existing = fv.load_bank(out, task)
            if (existing.get('prompt_sha256') == bundle.get('prompt_sha256')
                    and existing.get('f2_spec_kind') == spec_kind
                    and existing.get('messages_sha256') == bundle.get('messages_sha256')):
                return existing
        except (OSError, ValueError, TypeError):
            pass

    if docker_runner is not None:
        # Offline test hook: avoid invoking Docker when a fake compiler/runner is supplied.
        bank = docker_runner(bundle, tdir, spec_kind)
    else:
        public_cases = json.loads((tdir / 'public_tests.json').read_text(encoding='utf-8'))
        pool_seeds = tuple(101 * (i + 1) for i in range(int(pools)))
        bank = d2.compile_d2_bank(
            bundle,
            public_cases,
            pool_seeds=pool_seeds,
            cases_per_pool=int(per_pool),
            stress_seed=int(stress_seed),
            docker_runner=cb._runner,
        )

    bank = dict(bank)
    bank['f2_spec_kind'] = spec_kind
    bank['f2_prompt_id'] = bundle.get('prompt_id')
    bank['messages_sha256'] = bundle.get('messages_sha256')
    bank['bundle_provider'] = bank.get('bundle_provider') or bundle.get('provider')
    bank['compiler'] = bank.get('compiler') or 'fg-aligned-builtins-v1'
    if spec_kind == 'property':
        bank['oracle_enabled'] = False
        bank['metamorphic_pairs'] = []
        bank = strip_bank_for_property_mode(bank)
    else:
        bank['property_enabled'] = False
        bank['metamorphic_pairs'] = []
    write_json(out, bank)
    return bank


# ---------------------------------------------------------------------------
# Lazy Bank Provider (authors + compiles ONLY on first authoritative public pass)
# ---------------------------------------------------------------------------

class LazyBankProvider:
    """Resolve a task's verification bank lazily on first public pass.

    Lookup order:
    1. Difficulty gate (if ``task_difficulty`` in ``skip_difficulties``) -> skip silently.
    2. In-memory cache -> return immediately.
    3. ``existing_bank_dir/<task_id>.bank.json`` (or ``bank_dir/<task_id>.bank.json``)
       verified via ``fv.load_bank`` -> reuse with 0 API calls.
    4. If ``allow_author=True``: lazily author via ``author_f2_spec`` (through ``ledger_fg``
       or injected ``fixed_response`` / ``transport``) and compile on public examples via
       ``compile_f2_bank``, persisting atomically under ``bank_dir``.
    """

    def __init__(
        self,
        *,
        task_id: str,
        statement: str,
        task_bundle_dir: str | Path,
        kind: str = 'property',
        bank_dir: str | Path | None = None,
        bundle_out_dir: str | Path | None = None,
        existing_bank_dir: str | Path | None = None,
        allow_author: bool = False,
        require_kind_match: bool = False,
        require_provenance: bool = True,
        bank_manifest: dict | None = None,
        task_difficulty: str | None = None,
        skip_difficulties: tuple[str, ...] = (),
        model: str = DEFAULT_F2_SPEC_MODEL,
        effort: str = DEFAULT_F2_SPEC_EFFORT,
        max_completion_tokens: int = DEFAULT_F2_SPEC_MAX_TOKENS,
        ledger_path: str | Path | None = None,
        allow_noncanonical: bool = False,
        transport=None,
        fixed_response: str | None = None,
        compiler_runner=None,
    ):
        if kind not in ('property', 'oracle'):
            raise ValueError(f'Unknown F2 spec kind: {kind!r}')
        self.task_id = task_id
        self.statement = statement
        self.task_bundle_dir = Path(task_bundle_dir)
        self.kind = kind
        self.bank_dir = Path(bank_dir) if bank_dir else STUDY_ROOT / 'banks' / 'f2' / kind
        self.bundle_out_dir = Path(bundle_out_dir) if bundle_out_dir else self.bank_dir / 'bundles'
        self.existing_bank_dir = Path(existing_bank_dir) if existing_bank_dir else None
        self.allow_author = bool(allow_author)
        self.require_kind_match = bool(require_kind_match)
        self.require_provenance = bool(require_provenance)
        self.bank_manifest = bank_manifest
        self.task_difficulty = (task_difficulty or '').lower() or None
        self.skip_difficulties = tuple(d.lower() for d in skip_difficulties)
        self.model = model
        self.effort = effort
        self.max_completion_tokens = int(max_completion_tokens)
        self.ledger_path = ledger_path
        self.allow_noncanonical = allow_noncanonical
        self.transport = transport
        self.fixed_response = fixed_response
        self.compiler_runner = compiler_runner

        self._bank: dict | None = None
        self._resolved = False
        self.telemetry: dict = {
            'status': 'unresolved',
            'kind': kind,
            'task_id': task_id,
            'task_difficulty': self.task_difficulty,
            'bank_path': None,
            'bank_provenance': None,
            'authored_lazily': False,
            'cache_hit': False,
            'fresh_request': False,
            'author_seconds': 0.0,
            'compile_seconds': 0.0,
            'total_seconds': 0.0,
            'usage': None,
            'cost_usd': 0.0,
            'historical_cost_usd': 0.0,
            'prompt_id': SPEC_PROMPT_FOR_KIND[kind],
            'prompt_sha256': SPEC_PROMPT_SHA256[SPEC_PROMPT_FOR_KIND[kind]],
            'error': None,
        }

    def _try_load(self, path: Path) -> tuple[dict | None, dict | None, str | None]:
        if not path.exists():
            return None, None, None
        try:
            bank = fv.load_bank(path, {'task_id': self.task_id, 'statement': self.statement})
        except (OSError, ValueError, TypeError) as exc:
            return None, None, f'load_error: {exc}'
        if self.require_kind_match and bank.get('f2_spec_kind') != self.kind:
            return None, None, None
        prov = None
        if self.require_provenance:
            try:
                prov = verify_bank_provenance(
                    bank,
                    expected_mode=self.kind,
                    manifest=self.bank_manifest,
                    bank_path=path,
                )
            except ValueError as exc:
                return None, None, f'provenance_error: {exc}'
        if self.kind == 'property':
            bank = strip_bank_for_property_mode(bank)
        return bank, prov, None

    def resolve(self) -> tuple[dict | None, dict]:
        """Resolve or lazily author/compile the bank. Never raises."""
        if self._resolved:
            return self._bank, dict(self.telemetry)
        self._resolved = True
        started = time.monotonic()

        if self.task_difficulty and self.task_difficulty in self.skip_difficulties:
            self.telemetry['status'] = 'skipped_difficulty'
            return None, dict(self.telemetry)

        # 1. Check pre-existing bank directories (existing_bank_dir first, then bank_dir).
        candidates: list[Path] = []
        if self.existing_bank_dir is not None:
            candidates.append(self.existing_bank_dir / f'{self.task_id}.bank.json')
        candidates.append(self.bank_dir / f'{self.task_id}.bank.json')
        last_err: str | None = None
        for cand in candidates:
            loaded, prov, err = self._try_load(cand)
            if loaded is not None:
                self._bank = loaded
                self.telemetry.update({
                    'status': 'reused',
                    'bank_path': str(cand),
                    'bank_provenance': prov,
                    'cache_hit': True,
                    'fresh_request': False,
                    'total_seconds': round(time.monotonic() - started, 3),
                })
                return self._bank, dict(self.telemetry)
            if err is not None:
                last_err = err

        if last_err is not None and last_err.startswith('provenance_error:'):
            self.telemetry.update({
                'status': 'provenance_error',
                'error': last_err,
                'total_seconds': round(time.monotonic() - started, 3),
            })
            return None, dict(self.telemetry)

        if not self.allow_author:
            self.telemetry.update({
                'status': 'missing_bank',
                'error': last_err or f'No compiled bank found for {self.task_id} and allow_author=False',
                'total_seconds': round(time.monotonic() - started, 3),
            })
            return None, dict(self.telemetry)

        # 2. Lazy authoring + public-example compilation.
        try:
            t_auth = time.monotonic()
            bundle_path = self.bundle_out_dir / f'{self.task_id}.{self.kind}.bundle.json'
            bundle = author_f2_spec(
                statement=self.statement,
                task_id=self.task_id,
                out_path=bundle_path,
                kind=self.kind,
                model=self.model,
                effort=self.effort,
                max_completion_tokens=self.max_completion_tokens,
                ledger_path=self.ledger_path,
                allow_noncanonical=self.allow_noncanonical,
                transport=self.transport,
                fixed_response=self.fixed_response,
            )
            auth_s = round(time.monotonic() - t_auth, 3)

            t_comp = time.monotonic()
            out_bank = self.bank_dir / f'{self.task_id}.bank.json'
            bank = compile_f2_bank(
                bundle_path,
                self.task_bundle_dir,
                out_bank,
                kind=self.kind,
                docker_runner=self.compiler_runner,
            )
            comp_s = round(time.monotonic() - t_comp, 3)
            prov = None
            if self.require_provenance and self.fixed_response is None:
                prov = verify_bank_provenance(
                    bank,
                    expected_mode=self.kind,
                    manifest=self.bank_manifest,
                    bank_path=out_bank,
                )
            self._bank = bank
            reused_bundle = bool(bundle.get('reused'))
            self.telemetry.update({
                'status': 'authored_lazy' if not reused_bundle else 'compiled_from_cached_bundle',
                'bank_path': str(out_bank),
                'bank_provenance': prov,
                'authored_lazily': not reused_bundle,
                'cache_hit': reused_bundle,
                'fresh_request': not reused_bundle,
                'author_seconds': auth_s,
                'compile_seconds': comp_s,
                'total_seconds': round(time.monotonic() - started, 3),
                'usage': bundle.get('usage'),
                'cost_usd': float(bundle.get('cost_usd') or 0.0) if not reused_bundle else 0.0,
                'historical_cost_usd': float(bundle.get('historical_cost_usd') or 0.0) if reused_bundle else 0.0,
                'request_id': bundle.get('request_id'),
            })
            return self._bank, dict(self.telemetry)
        except Exception as exc:
            self.telemetry.update({
                'status': 'error',
                'error': f'{type(exc).__name__}: {exc}',
                'total_seconds': round(time.monotonic() - started, 3),
            })
            return None, dict(self.telemetry)


# ---------------------------------------------------------------------------
# CLI (callable by lead; supports --dry-run)
# ---------------------------------------------------------------------------

def _resolve_task_ids(args) -> list[str]:
    if args.tasks:
        return [t.strip() for t in args.tasks.split(',') if t.strip()]
    if args.cohort:
        data = json.loads(Path(args.cohort).read_text(encoding='utf-8'))
        raw = data.get('tasks') if isinstance(data, dict) else data
        out: list[str] = []
        for item in raw or []:
            tid = item['task_id'] if isinstance(item, dict) else str(item)
            if tid not in out:
                out.append(tid)
        return out
    raise SystemExit('Specify --tasks or --cohort')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Author and compile lean F2 statement-only spec banks.')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_auth = sub.add_parser('author', help='Author (and optionally compile) lean F2 specs through fg.ledger_fg.')
    p_auth.add_argument('--kind', choices=('property', 'oracle'), default='property')
    p_auth.add_argument('--tasks', help='Comma-separated task_ids')
    p_auth.add_argument('--cohort', help='Cohort JSON path containing task_ids')
    p_auth.add_argument('--bundles-dir', default=str(STUDY_ROOT / 'bundles'))
    p_auth.add_argument('--out-dir', help='Bundle output directory (default: <STUDY_ROOT>/banks/f2/<kind>/bundles)')
    p_auth.add_argument('--bank-dir', help='Compiled bank directory (default: <STUDY_ROOT>/banks/f2/<kind>)')
    p_auth.add_argument('--model', default=DEFAULT_F2_SPEC_MODEL)
    p_auth.add_argument('--effort', choices=('low', 'medium', 'high'), default=DEFAULT_F2_SPEC_EFFORT)
    p_auth.add_argument('--max-completion-tokens', type=int, default=DEFAULT_F2_SPEC_MAX_TOKENS)
    p_auth.add_argument('--compile', action='store_true', help='Also compile each authored bundle on public examples.')
    p_auth.add_argument('--dry-run', action='store_true', help='Print planned API calls without executing them.')

    p_info = sub.add_parser('info', help='Print F2 spec prompt IDs and sha256 hashes.')

    args = parser.parse_args(argv)
    if args.cmd == 'info':
        for kind, pid in SPEC_PROMPT_FOR_KIND.items():
            print(f'{kind}: {pid} sha256={SPEC_PROMPT_SHA256[pid]}')
        return 0

    task_ids = _resolve_task_ids(args)
    bank_dir = Path(args.bank_dir) if args.bank_dir else STUDY_ROOT / 'banks' / 'f2' / args.kind
    out_dir = Path(args.out_dir) if args.out_dir else bank_dir / 'bundles'
    bundles_dir = Path(args.bundles_dir)
    prompt_id = SPEC_PROMPT_FOR_KIND[args.kind]
    prompt_sha = SPEC_PROMPT_SHA256[prompt_id]

    prov_cfg = spec_provider_config(
        model=args.model,
        effort=args.effort,
        max_completion_tokens=args.max_completion_tokens,
        api_model=ledger_fg.PINNED_API_MODEL,
    )
    planned = []
    for tid in task_ids:
        tdir = bundles_dir / tid
        task = json.loads((tdir / 'task.json').read_text(encoding='utf-8'))
        stmt = task['statement']
        bpath = out_dir / f'{tid}.{args.kind}.bundle.json'
        cached = _existing_valid_bundle(
            bpath, task_id=tid, statement=stmt,
            prompt_id=prompt_id, prompt_sha=prompt_sha, kind=args.kind,
            provider_config=prov_cfg,
        )
        planned.append((tid, tdir, stmt, bpath, cached is not None))

    if args.dry_run:
        to_author = [tid for tid, _, _, _, hit in planned if not hit]
        print(f'[DRY-RUN] kind={args.kind} prompt={prompt_id} sha={prompt_sha[:12]} '
              f'model={args.model} effort={args.effort} max_completion_tokens={args.max_completion_tokens}')
        print(f'  Total tasks: {len(planned)} | Cached: {len(planned) - len(to_author)} | New API calls: {len(to_author)}')
        for tid in to_author:
            print(f'    would author: {tid}')
        return 0

    for tid, tdir, stmt, bpath, _ in planned:
        art = author_f2_spec(
            statement=stmt,
            task_id=tid,
            out_path=bpath,
            kind=args.kind,
            model=args.model,
            effort=args.effort,
            max_completion_tokens=args.max_completion_tokens,
        )
        status = 'reused' if art.get('reused') else f"authored (${art.get('cost_usd', 0):.4f})"
        print(f'{tid}: {status}')
        if args.compile:
            out_bank = bank_dir / f'{tid}.bank.json'
            bank = compile_f2_bank(bpath, tdir, out_bank, kind=args.kind)
            print(f"  compiled -> {out_bank} (prop={bank.get('property_enabled')} oracle={bank.get('oracle_enabled')})")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
