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
from guided_agent.common import sha256_text, utc_now, write_json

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

def _existing_valid_bundle(path: Path, *, task_id: str, statement_sha: str,
                           prompt_id: str, prompt_sha: str, kind: str) -> dict | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if (data.get('schema') == SCHEMA_BUNDLE_F2
                and data.get('task_id') == task_id
                and data.get('spec_kind') == kind
                and data.get('statement_sha256') == statement_sha
                and data.get('prompt_id') == prompt_id
                and data.get('prompt_sha256') == prompt_sha
                and isinstance(data.get('module_code'), str)
                and isinstance(data.get('contract_md'), str)):
            d2._check_module(data['module_code'])
            return data
    except (OSError, ValueError, TypeError):
        return None
    return None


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
    If a valid artifact matching ``(task_id, statement_sha256, prompt_id, prompt_sha256)``
    already exists at ``out_path``, returns it immediately with zero API calls.
    """
    if kind not in SPEC_PROMPT_FOR_KIND:
        raise ValueError(f'Unknown F2 spec kind: {kind!r} (expected property or oracle)')
    prompt_id = SPEC_PROMPT_FOR_KIND[kind]
    prompt_text = SPEC_PROMPTS[prompt_id]
    prompt_sha = SPEC_PROMPT_SHA256[prompt_id]
    stmt_sha = sha256_text(statement)

    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cached = _existing_valid_bundle(
        path, task_id=task_id, statement_sha=stmt_sha,
        prompt_id=prompt_id, prompt_sha=prompt_sha, kind=kind,
    )
    if cached is not None:
        return dict(cached) | {'reused': True}

    t0 = time.monotonic()
    if fixed_response is not None:
        raw_text = fixed_response
        usage = {'prompt_tokens': 0, 'completion_tokens': 0}
        cost_usd = 0.0
        request_id = None
        provider_label = 'fixed'
        used_model = model
    else:
        messages = [
            {'role': 'system', 'content': prompt_text},
            {'role': 'user', 'content': f'Problem statement:\n\n{statement}'},
        ]
        reply = ledger_fg.api_chat(
            messages=messages,
            entry={
                'kind': f'f2-spec-{kind}',
                'task_id': task_id,
                'prompt_id': prompt_id,
                'prompt_sha256': prompt_sha,
                'statement_sha256': stmt_sha,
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
        cost_usd = reply['cost_usd']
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
        'provider': provider_label,
        'model': used_model,
        'effort': effort,
        'request_id': request_id,
        'usage': usage,
        'cost_usd': cost_usd,
        'seconds': round(time.monotonic() - t0, 3),
        'authored_at': utc_now(),
        'contract_md': contract_md,
        'module_code': module_code,
        'raw_response_sha256': sha256_text(raw_text),
    }
    write_json(path, artifact)
    return dict(artifact) | {'reused': False}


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

    Enforces strict separation:
    - ``property`` banks set ``oracle_enabled=False`` and skip metamorphic generation.
    - ``oracle`` banks set ``property_enabled=False`` and skip metamorphic generation.
    """
    bpath = Path(bundle_path)
    out = Path(out_path)
    bundle = json.loads(bpath.read_text(encoding='utf-8'))
    spec_kind = kind or bundle.get('spec_kind') or 'property'
    if spec_kind not in ('property', 'oracle'):
        raise ValueError(f'Unknown F2 spec kind: {spec_kind!r}')

    if out.exists() and not force:
        try:
            task = json.loads((Path(task_bundle_dir) / 'task.json').read_text(encoding='utf-8'))
            existing = fv.load_bank(out, task)
            if (existing.get('prompt_sha256') == bundle.get('prompt_sha256')
                    and existing.get('f2_spec_kind') == spec_kind):
                return existing
        except (OSError, ValueError, TypeError):
            pass

    if docker_runner is not None:
        # Offline test hook: avoid invoking Docker when a fake compiler/runner is supplied.
        bank = docker_runner(bundle, Path(task_bundle_dir), spec_kind)
    else:
        bank = cb.compile_bank(
            bpath,
            task_bundle_dir,
            out,
            pools=pools,
            per_pool=per_pool,
            meta_pairs=0,  # Lean F2 drops metamorphic pairs (0/13 unique catches overnight).
            stress_seed=stress_seed,
            force=True,
        )

    bank = dict(bank)
    bank['f2_spec_kind'] = spec_kind
    bank['f2_prompt_id'] = bundle.get('prompt_id')
    if spec_kind == 'property':
        bank['oracle_enabled'] = False
        bank['metamorphic_pairs'] = []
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
            'authored_lazily': False,
            'author_seconds': 0.0,
            'compile_seconds': 0.0,
            'total_seconds': 0.0,
            'usage': None,
            'cost_usd': 0.0,
            'prompt_id': SPEC_PROMPT_FOR_KIND[kind],
            'prompt_sha256': SPEC_PROMPT_SHA256[SPEC_PROMPT_FOR_KIND[kind]],
            'error': None,
        }

    def _try_load(self, path: Path) -> dict | None:
        if not path.exists():
            return None
        try:
            bank = fv.load_bank(path, {'task_id': self.task_id, 'statement': self.statement})
        except (OSError, ValueError, TypeError):
            return None
        if self.require_kind_match and bank.get('f2_spec_kind') != self.kind:
            return None
        return bank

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
        for cand in candidates:
            loaded = self._try_load(cand)
            if loaded is not None:
                self._bank = loaded
                self.telemetry.update({
                    'status': 'reused',
                    'bank_path': str(cand),
                    'total_seconds': round(time.monotonic() - started, 3),
                })
                return self._bank, dict(self.telemetry)

        if not self.allow_author:
            self.telemetry.update({
                'status': 'missing_bank',
                'error': f'No compiled bank found for {self.task_id} and allow_author=False',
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
            self._bank = bank
            self.telemetry.update({
                'status': 'authored_lazy' if not bundle.get('reused') else 'compiled_from_cached_bundle',
                'bank_path': str(out_bank),
                'authored_lazily': not bool(bundle.get('reused')),
                'author_seconds': auth_s,
                'compile_seconds': comp_s,
                'total_seconds': round(time.monotonic() - started, 3),
                'usage': bundle.get('usage'),
                'cost_usd': float(bundle.get('cost_usd') or 0.0) if not bundle.get('reused') else 0.0,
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

    planned = []
    for tid in task_ids:
        tdir = bundles_dir / tid
        task = json.loads((tdir / 'task.json').read_text(encoding='utf-8'))
        stmt = task['statement']
        bpath = out_dir / f'{tid}.{args.kind}.bundle.json'
        cached = _existing_valid_bundle(
            bpath, task_id=tid, statement_sha=sha256_text(stmt),
            prompt_id=prompt_id, prompt_sha=prompt_sha, kind=args.kind,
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
