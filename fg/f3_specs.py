"""Condition F3: statement-only executable specification authoring, hardened compilation and admission.

F3 keeps the FG2 "Option F-A" direction (explicit machine-checkable verification) and adds the reliability
mechanism FG2 lacked: **cross-validation between two independently written statement-only artifacts** before any
check is allowed to trigger a frontier review.

* ``F3-spec-v1`` asks for ONE compact bundle: ``validate_input``, ``gen_small``, optional ``gen_stress``,
  ``check_postconditions`` (relational / structural / output-format properties labelled ``POST-k``) and
  ``reference_small`` (literal exhaustive brute force for tiny inputs; ``None`` when too large or when several
  outputs are valid).  Hand-computed literal answers inside properties are forbidden (the two FG2 pilot false
  alarms, ``abc383_d`` POST-3 and ``abc385_e`` POST-3, were exactly that).
* Admission (deterministic, no API, public examples only):
  - ``validate_input`` must accept every public input, else no generated input is trusted;
  - ``reference_small`` is admitted only if it reproduces every public example where it returns non-``None``
    (and at least one);
  - each ``POST-k`` is admitted only if it accepts every public ``(input, expected output)`` pair and, when the
    reference is admitted, every ``(gen_small input, reference output)`` pair;
  - if the admitted reference conflicts with a strict majority (>=2) of the publicly admitted properties, the
    reference (not the properties) is quarantined: two independent artifacts disagree and the property set is the
    larger body of evidence;
  - quarantined artifacts are recorded as ``SPEC_BUG`` with reasons and never trigger anything.
* The AST sandbox of ``enhanced_de.d2_contract._check_module`` is reused with three narrowly scoped relaxations
  that caused build failures without adding capability: read-only container dunders ``__getitem__`` /
  ``__contains__`` / ``__len__`` as attribute names (FG2 failure ``Unsafe attribute: __getitem__``; every further
  ``_``-prefixed attribute stays blocked, so ``x.__getitem__.__self__`` is still rejected), the walrus operator,
  and opaque module constants ``float('inf')`` / ``math.inf`` / ``string.<constant>``.
  Execution still happens only inside the throwaway, network-less, read-only Docker container with the restricted
  builtins and import shim of ``fg.f_verify``.

Nothing here ever sees plan-v1, candidate code, hidden tests or hidden verdicts.
"""

from __future__ import annotations

import ast
import json
import os
import re
import time
from pathlib import Path

from enhanced_de import d2_contract as d2
from guided_agent.checkers import outputs_match
from guided_agent.common import sha256_text, utc_now, write_json

from . import f_verify as fv
from . import ledger_fg

STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg3-study')

SCHEMA_BUNDLE_F3 = 'csc2108-f3-spec-bundle-v1'
SCHEMA_BANK_F3 = 'csc2108-f3-bank-v1'
SCHEMA_FAILED_F3 = 'csc2108-f3-spec-failure-v1'

DEFAULT_F3_SPEC_MODEL = 'gpt-6.2-sol'
DEFAULT_F3_SPEC_EFFORT = 'low'
DEFAULT_F3_SPEC_MAX_TOKENS = 6000
DEFAULT_F3_SPEC_TIMEOUT = 180
DEFAULT_MAX_AUTHOR_ATTEMPTS = 2

# Admission / materialisation sizes (fixed; part of the frozen F3 configuration).
POOL_SEEDS = (101, 202, 303)
CASES_PER_POOL = 12
MAX_SMALL_CASES = 36
SMALL_INPUT_LIMIT = 4_000
STRESS_INPUT_LIMIT = 8_000_000
MAX_STRESS_INPUTS = 2
STRESS_SEED = 909
PER_CALL_TIMEOUT = 2.0
STRESS_CALL_TIMEOUT = 20.0

# ---------------------------------------------------------------------------------------------- prompt
F3_SPEC_V1 = """Write a compact, statement-only executable specification for the competitive-programming problem below.
Use the problem statement alone: no tools, hidden tests, candidate code, implementation plan, or efficient solution.
Return EXACTLY these two sections and nothing else:

## Properties
3 to 6 single-line properties labelled POST-1, POST-2, ... Each must be a relation that EVERY correct output
satisfies for EVERY valid input, checkable from the input and the output alone: exact output format and token count,
value ranges implied by the input, structural validity of a printed object (permutation, path, assignment, ...),
consistency between printed parts (e.g. a printed count equals the number of printed items), certificate checks
(e.g. a printed construction really achieves the printed value), and monotone/conservation relations.
FORBIDDEN in properties: any expected answer you computed by hand for a particular input or input family ("for N=255
the answer is 3", "a path needs N-5 deletions"); re-solving the general problem; time limits. Specific expected
answers belong ONLY in reference_small, computed by brute force.

## Module
Exactly one fenced ```python code block (aim for <= 110 lines) of pure functions using only these standard-library
imports: math, itertools, collections, random, functools, re, bisect, heapq, decimal, fractions, string, copy.
No file I/O, printing, network, subprocesses, classes, reflection, or third-party imports. Module level holds only
imports, literal constants and undecorated function definitions (@functools.cache / lru_cache allowed on helpers).
Define exactly these functions (small helpers allowed):
- validate_input(inp: str) -> bool: True iff every input format rule and constraint in the statement holds.
- gen_small(seed: int, n: int) -> list[str]: n deterministic valid TINY inputs (sizes so small that brute force
  finishes in milliseconds, typically N <= 6) covering minimum sizes, boundary values, duplicates/ties, zeros or
  degenerate structures, and diverse random cases via random.Random(seed). Each input ends with a newline.
- gen_stress(seed: int) -> list[str]: up to two deterministic valid inputs at the maximum constraints that stress
  worst-case running time (return [] if unsure what is valid).
- check_postconditions(inp: str, out: str) -> list[tuple[str, str]]: evaluate every POST-k on (input, output);
  return [] if all hold, else ("POST-k", short reason) pairs. Never raise: if the output cannot be parsed, report the
  format property. Never reject an output that some correct program could print (accept any valid answer when
  several are allowed; compare numbers with the tolerance the statement allows).
- reference_small(inp: str) -> str | None: a literal, exhaustive brute-force evaluator of the statement's definition
  for tiny inputs (enumerate all candidates; no clever algorithm). Return the exact expected output text ending with a
  newline, or None if the input is too large to enumerate quickly or if more than one output is accepted.
"""

F3_SPEC_PROMPT_ID = 'F3-spec-v1'
SPEC_PROMPTS: dict[str, str] = {F3_SPEC_PROMPT_ID: F3_SPEC_V1}
SPEC_PROMPT_SHA256: dict[str, str] = {pid: sha256_text(text) for pid, text in SPEC_PROMPTS.items()}

# Legacy statement-only sources that can be re-admitted with the F3 rules (offline evaluation only).
LEGACY_SOURCES = ('F2-spec-prop-v1', 'D2_BUNDLE_V1')


def spec_messages(statement: str) -> list[dict]:
    return [
        {'role': 'system', 'content': F3_SPEC_V1},
        {'role': 'user', 'content': f'Problem statement:\n\n{statement}'},
    ]


def spec_messages_sha256(statement: str) -> str:
    return sha256_text(json.dumps(spec_messages(statement), sort_keys=True))


def spec_provider_config(*, model=DEFAULT_F3_SPEC_MODEL, effort=DEFAULT_F3_SPEC_EFFORT,
                         max_completion_tokens=DEFAULT_F3_SPEC_MAX_TOKENS, kind='openai-api') -> dict:
    return {'kind': kind, 'model': model, 'api_model': model if kind != 'openai-api' else ledger_fg.PINNED_API_MODEL,
            'effort': effort, 'max_completion_tokens': int(max_completion_tokens)}


# ---------------------------------------------------------------------------------------------- AST rules
F3_REQUIRED_FUNCS = frozenset({'validate_input', 'gen_small', 'check_postconditions', 'reference_small'})
F3_OPTIONAL_FUNCS = frozenset({'gen_stress', 'metamorphic_pairs'})
F3_KNOWN_FUNCS = F3_REQUIRED_FUNCS | F3_OPTIONAL_FUNCS
SAFE_DUNDER_ATTRS = frozenset({'__getitem__', '__contains__', '__len__'})
_F3_SAFE_AST = d2._SAFE_AST + (ast.NamedExpr,)
_STUB_GEN_STRESS = '\n\ndef gen_stress(seed: int) -> list[str]:\n    return []\n'


class _Opaque:
    """A safe module constant whose value is not needed for bounding arithmetic (e.g. float('inf'))."""

    def __init__(self, label):
        self.label = label


def _f3_constant(node, constants, imported):
    """Like ``d2._eval_constant_expr`` but also accepts a few opaque, side-effect-free constants."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'float' \
            and len(node.args) == 1 and not node.keywords and isinstance(node.args[0], ast.Constant) \
            and isinstance(node.args[0].value, str) \
            and node.args[0].value.strip().lower() in ('inf', '-inf', '+inf', 'infinity', '-infinity'):
        return _Opaque('float-inf')
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _f3_constant(node.operand, constants, imported)
        if isinstance(inner, _Opaque):
            return inner
        return d2._eval_constant_expr(node, constants)
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in imported:
        allowed = d2._SAFE_IMPORTS.get(node.value.id, '').split()
        if node.attr in allowed and node.value.id in ('math', 'string'):
            return _Opaque(f'{node.value.id}.{node.attr}')
        raise ValueError(f'Unsupported module constant attribute: {node.value.id}.{node.attr}')
    if isinstance(node, ast.Name) and isinstance(constants.get(node.id), _Opaque):
        return constants[node.id]
    return d2._eval_constant_expr(node, constants)


def check_f3_module(code: str) -> list[str]:
    """Validate an F3 verification module; returns the list of defined required/optional functions.

    Raises ``ValueError`` with a specific reason on any violation (recorded as a failed authoring).
    """
    tree = ast.parse(code)
    definitions: list[str] = []
    constants: dict = {}
    imported: set[str] = set()
    for index, node in enumerate(tree.body):
        if isinstance(node, ast.FunctionDef):
            definitions.append(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if any((alias.asname or alias.name) in F3_KNOWN_FUNCS for alias in node.names):
                raise ValueError('Imports cannot replace required functions')
            if isinstance(node, ast.Import):
                imported.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(not isinstance(t, ast.Name) or t.id in F3_KNOWN_FUNCS for t in targets):
                raise ValueError('Module constants must have simple names')
            if node.value is None:
                raise ValueError('Module constant annotation requires a value')
            val = _f3_constant(node.value, constants, imported)
            for target in targets:
                constants[target.id] = val
        elif not (index == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                  and isinstance(node.value.value, str)):
            raise ValueError('Module scope permits only imports, literal constants and functions')

    missing = sorted(F3_REQUIRED_FUNCS.difference(definitions))
    if missing:
        raise ValueError(f'Missing required verification functions: {missing}')
    if len(set(definitions)) != len(definitions):
        raise ValueError('Duplicate function definitions')

    for node in ast.walk(tree):
        if not isinstance(node, _F3_SAFE_AST):
            raise ValueError(f'Unsafe verification syntax: {type(node).__name__}')
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in d2._SAFE_IMPORTS:
                    raise ValueError(f'Unsafe import: {alias.name}')
        if isinstance(node, ast.ImportFrom):
            allowed = d2._SAFE_IMPORTS.get(node.module, '').split()
            if node.level or any(alias.name not in allowed for alias in node.names):
                raise ValueError(f'Unsafe import from {node.module}')
        if isinstance(node, ast.Attribute):
            if node.attr in SAFE_DUNDER_ATTRS:
                pass  # bound read-only container method; any further `_` attribute is still rejected
            elif node.attr.startswith('_') or node.attr == 'format':
                raise ValueError(f'Unsafe attribute: {node.attr}')
            elif node.attr != 'compile':
                d2._check_identifier(node.attr)
        if isinstance(node, ast.FunctionDef) and node.decorator_list:
            if node.name in F3_KNOWN_FUNCS or not all(d2._is_safe_cache_decorator(dec) for dec in node.decorator_list):
                raise ValueError('Verification function decorators are unsupported')
        for node_type, field in ((ast.Name, 'id'), (ast.FunctionDef, 'name'), (ast.arg, 'arg'),
                                 (ast.alias, 'asname'), (ast.ExceptHandler, 'name')):
            if isinstance(node, node_type):
                d2._check_identifier(getattr(node, field))
    compile(tree, '<f3-module>', 'exec')
    return definitions


def normalize_module(code: str) -> str:
    """Validate and inject a ``gen_stress`` stub when the optional function is absent."""
    defs = check_f3_module(code)
    out = code.rstrip() + '\n'
    if 'gen_stress' not in defs:
        out += _STUB_GEN_STRESS
        check_f3_module(out)
    return out


# ---------------------------------------------------------------------------------------------- parsing
_POST_LINE = re.compile(r'^\s*[-*]?\s*\**\s*(POST-[1-9][0-9]*)\s*\**\s*[:.)\-–—]\s*(.+?)\s*$', re.MULTILINE)


def parse_properties(properties_md: str) -> dict[str, str]:
    """Map POST-k -> one-line text from the Properties section (first occurrence wins)."""
    out: dict[str, str] = {}
    for pid, text in _POST_LINE.findall(properties_md or ''):
        out.setdefault(pid, text.strip())
    return out


def parse_f3_spec_response(text: str) -> tuple[str, str]:
    """Parse an ``F3-spec-v1`` reply into ``(properties_md, module_code)``; raises ValueError."""
    norm = (text or '').replace('\r\n', '\n')
    p_at = norm.find('## Properties')
    m_at = norm.find('## Module')
    if p_at < 0 or m_at < 0 or m_at < p_at:
        raise ValueError('Expected "## Properties" followed by "## Module"')
    properties_md = norm[p_at + len('## Properties'):m_at].strip()
    fence = re.search(r'```(?:python|py)?[ \t]*\n(?P<code>.*?)\n```', norm[m_at:], re.DOTALL)
    if not fence:
        raise ValueError('Module section must contain one fenced python block')
    if len(re.findall(r'```(?:python|py)[ \t]*\n', norm[m_at:])) > 1:
        raise ValueError('Module section must contain exactly one python block')
    if not parse_properties(properties_md):
        raise ValueError('Properties section has no POST-k lines')
    module_code = normalize_module(fence.group('code').strip())
    return properties_md, module_code


# ---------------------------------------------------------------------------------------------- bundles
def _bundle_core(*, task_id, statement, properties_md, module_code, source_prompt_id, raw_text) -> dict:
    return {
        'schema': SCHEMA_BUNDLE_F3,
        'task_id': task_id,
        'source_prompt_id': source_prompt_id,
        'prompt_sha256': SPEC_PROMPT_SHA256.get(source_prompt_id),
        'statement_sha256': sha256_text(statement),
        'messages_sha256': spec_messages_sha256(statement) if source_prompt_id == F3_SPEC_PROMPT_ID else None,
        'properties_md': properties_md,
        'properties': parse_properties(properties_md),
        'properties_sha256': sha256_text(properties_md),
        'module_code': module_code,
        'module_sha256': sha256_text(module_code),
        'raw_response_sha256': sha256_text(raw_text) if isinstance(raw_text, str) else None,
    }


def verify_f3_bundle(bundle: dict, *, task_id: str, statement: str, expected_provider_config: dict | None = None) -> dict:
    """Fail-closed binding check of a stored bundle (statement, prompt, full messages, digests, AST)."""
    if not isinstance(bundle, dict) or bundle.get('schema') != SCHEMA_BUNDLE_F3:
        raise ValueError('not an F3 spec bundle')
    if bundle.get('task_id') != task_id:
        raise ValueError(f'F3 bundle task_id mismatch: {bundle.get("task_id")!r} != {task_id!r}')
    if bundle.get('statement_sha256') != sha256_text(statement):
        raise ValueError('F3 bundle statement_sha256 mismatch')
    src = bundle.get('source_prompt_id')
    if src == F3_SPEC_PROMPT_ID:
        if bundle.get('prompt_sha256') != SPEC_PROMPT_SHA256[F3_SPEC_PROMPT_ID]:
            raise ValueError('F3 bundle prompt_sha256 mismatch')
        if bundle.get('messages_sha256') != spec_messages_sha256(statement):
            raise ValueError('F3 bundle messages_sha256 mismatch')
        if expected_provider_config is not None and bundle.get('provider_config') != expected_provider_config:
            raise ValueError('F3 bundle provider_config mismatch')
    elif src not in LEGACY_SOURCES:
        raise ValueError(f'F3 bundle has unknown source prompt {src!r}')
    if bundle.get('properties_sha256') != sha256_text(bundle.get('properties_md') or ''):
        raise ValueError('F3 bundle properties_sha256 mismatch')
    if bundle.get('module_sha256') != sha256_text(bundle.get('module_code') or ''):
        raise ValueError('F3 bundle module_sha256 mismatch')
    check_f3_module(bundle['module_code'])
    return bundle


def bundle_from_legacy(legacy: dict, *, task_id: str, statement: str) -> dict:
    """Wrap an FG1 ``D2_BUNDLE_V1`` or FG2 ``F2-spec-prop-v1`` bundle for offline re-admission (labelled)."""
    if legacy.get('statement_sha256') not in (None, sha256_text(statement)):
        raise ValueError('legacy bundle statement mismatch')
    contract = legacy.get('contract_md') or ''
    code = legacy.get('module_code') or ''
    src = 'F2-spec-prop-v1' if legacy.get('prompt_id') == 'F2-spec-prop-v1' else 'D2_BUNDLE_V1'
    module = normalize_module(code)
    bundle = _bundle_core(task_id=task_id, statement=statement, properties_md=contract, module_code=module,
                          source_prompt_id=src, raw_text=None)
    bundle.update(provider=legacy.get('provider') or legacy.get('bundle_provider'), legacy=True,
                  legacy_effort=legacy.get('effort'), historical_cost_usd=float(legacy.get('cost_usd') or 0.0))
    return bundle


def author_f3_spec(*, statement: str, task_id: str, out_dir: str | Path, model=DEFAULT_F3_SPEC_MODEL,
                   effort=DEFAULT_F3_SPEC_EFFORT, max_completion_tokens=DEFAULT_F3_SPEC_MAX_TOKENS,
                   timeout=DEFAULT_F3_SPEC_TIMEOUT, ledger_path=None, allow_noncanonical=False, transport=None,
                   fixed_response: str | None = None, attempt: int = 1) -> dict:
    """One statement-only authoring call through ``fg.ledger_fg`` (or a fixed test response).

    Always returns a dict with ``status`` in {'ok', 'rejected', 'api_error'}; every call that reached the API is
    reported with its usage/cost so failed authorings are counted.  The bundle (or failure record) is persisted under
    ``out_dir`` (``<task>.f3.bundle.json`` / ``<task>.f3.fail<attempt>.json``).
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    messages = spec_messages(statement)
    msg_sha = sha256_text(json.dumps(messages, sort_keys=True))
    prov_cfg = spec_provider_config(model=model, effort=effort, max_completion_tokens=max_completion_tokens,
                                    kind='fixed' if fixed_response is not None else 'openai-api')
    t0 = time.monotonic()
    usage, cost, request_id, provider_label = {'prompt_tokens': 0, 'completion_tokens': 0}, 0.0, None, 'fixed'
    try:
        if fixed_response is not None:
            raw = fixed_response
        else:
            reply = ledger_fg.api_chat(
                messages=messages,
                entry={'kind': 'f3-spec', 'task_id': task_id, 'prompt_id': F3_SPEC_PROMPT_ID,
                       'prompt_sha256': SPEC_PROMPT_SHA256[F3_SPEC_PROMPT_ID],
                       'statement_sha256': sha256_text(statement), 'messages_sha256': msg_sha, 'attempt': attempt},
                effort=effort, max_completion_tokens=max_completion_tokens, timeout=timeout,
                ledger_path=ledger_path if ledger_path is not None else ledger_fg.CANONICAL_LEDGER,
                allow_noncanonical=allow_noncanonical, transport=transport)
            raw = reply['text']
            usage, cost, request_id = reply['usage'], float(reply['cost_usd'] or 0.0), reply.get('request_id')
            provider_label = 'openai-api:' + str((reply.get('payload') or {}).get('model') or reply.get('api_model')
                                                 or model)
    except Exception as exc:  # ledger refusal, network error: counted, nothing persisted as a bundle
        rec = {'schema': SCHEMA_FAILED_F3, 'task_id': task_id, 'status': 'api_error', 'attempt': attempt,
               'error': f'{type(exc).__name__}: {exc}', 'messages_sha256': msg_sha, 'provider_config': prov_cfg,
               'seconds': round(time.monotonic() - t0, 3), 'cost_usd': 0.0, 'usage': None, 'at': utc_now(),
               'refused_before_send': isinstance(exc, ledger_fg.LedgerRefusal)}
        write_json(out_dir / f'{task_id}.f3.fail{attempt}.json', rec)
        return rec
    seconds = round(time.monotonic() - t0, 3)
    try:
        properties_md, module_code = parse_f3_spec_response(raw)
    except (ValueError, SyntaxError) as exc:
        rec = {'schema': SCHEMA_FAILED_F3, 'task_id': task_id, 'status': 'rejected', 'attempt': attempt,
               'error': f'{type(exc).__name__}: {exc}', 'messages_sha256': msg_sha, 'provider_config': prov_cfg,
               'provider': provider_label, 'request_id': request_id, 'usage': usage, 'cost_usd': cost,
               'seconds': seconds, 'raw_response': raw, 'raw_response_sha256': sha256_text(raw or ''),
               'at': utc_now()}
        write_json(out_dir / f'{task_id}.f3.fail{attempt}.json', rec)
        return rec
    bundle = _bundle_core(task_id=task_id, statement=statement, properties_md=properties_md, module_code=module_code,
                          source_prompt_id=F3_SPEC_PROMPT_ID, raw_text=raw)
    bundle.update(status='ok', attempt=attempt, provider=provider_label, provider_config=prov_cfg, model=model,
                  effort=effort, request_id=request_id, usage=usage, cost_usd=cost, historical_cost_usd=cost,
                  seconds=seconds, authored_at=utc_now(), raw_response=raw)
    write_json(out_dir / f'{task_id}.f3.bundle.json', bundle)
    return bundle


# ---------------------------------------------------------------------------------------------- sandbox
_F3_SAFE_BUILTINS = fv._F_SAFE_BUILTINS

_F3_MODULE_WORKER = (
    f'SAFE_IMPORTS = {d2._SAFE_IMPORTS!r}\nSAFE_BUILTINS = {_F3_SAFE_BUILTINS!r}\n' + r'''
import __future__
import builtins
import importlib
import json
import sys
from types import SimpleNamespace
sys.setrecursionlimit(10000)


def pure_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in SAFE_IMPORTS:
        raise ImportError(name)
    module = importlib.import_module(name)
    return SimpleNamespace(**{key: getattr(module, key) for key in SAFE_IMPORTS[name].split()})


request = json.load(sys.stdin)
allowed = {name: getattr(builtins, name) for name in SAFE_BUILTINS.split()}
allowed['__import__'] = pure_import
namespace = {'__builtins__': allowed, '__name__': 'f3_verification'}
try:
    exec(compile(request['code'], '<f3-module>', 'exec', flags=__future__.annotations.compiler_flag), namespace)
    value = namespace[request['function']](*request['args'])
    if isinstance(value, tuple):
        value = list(value)
    response = json.dumps({'status': 'ok', 'value': value}, allow_nan=False)
except BaseException as error:
    response = json.dumps({'status': 'error', 'error': type(error).__name__})
sys.stdout.write(response)
''')

# Trusted dispatcher: executes a list of calls, each in a fresh isolated subprocess with its own timeout.
F3_MODULE_DISPATCHER = (
    d2._CONTAINER_SUPPORT + f'\nWORKER = {_F3_MODULE_WORKER!r}\n' + r'''
req = json.load(sys.stdin)
out = []
for call in req['calls']:
    payload = json.dumps({'code': req['module_code'], 'function': call['f'], 'args': call['a']}).encode()
    status, raw, _ = capture([sys.executable, '-I', '-c', WORKER], payload, call.get('t', req['timeout']))
    if status != 'ok':
        out.append({'status': status})
        continue
    try:
        out.append(json.loads(raw))
    except (UnicodeError, ValueError):
        out.append({'status': 'error', 'error': 'bad_json'})
json.dump(out, sys.stdout)
''')


def run_module_calls(module_code: str, calls: list[dict], *, docker_runner=None, timeout=PER_CALL_TIMEOUT) -> list[dict]:
    """Run ``[{'f': name, 'a': [args], 't': seconds?}]`` against the module in one throwaway container."""
    if not calls:
        return []
    runner = docker_runner if docker_runner is not None else d2.run_in_throwaway_docker
    budget = 20.0 + sum(float(c.get('t', timeout)) + 0.15 for c in calls)
    res = runner(F3_MODULE_DISPATCHER, {'module_code': module_code, 'calls': calls, 'timeout': timeout},
                 timeout=budget)
    if not isinstance(res, list) or len(res) != len(calls) or any(not isinstance(r, dict) for r in res):
        raise d2.D2SandboxError('F3 module dispatcher returned an invalid batch')
    return res


def post_violations(outcome: dict) -> list[tuple[str, str]] | None:
    """Return validated (POST-k, reason) pairs, or None when the check errored / returned garbage."""
    if not isinstance(outcome, dict) or outcome.get('status') != 'ok':
        return None
    value = outcome.get('value')
    if not isinstance(value, list):
        return None
    out = []
    for item in value:
        if not (isinstance(item, (list, tuple)) and len(item) == 2 and isinstance(item[0], str)
                and d2._POST_ID.fullmatch(item[0].strip()) and isinstance(item[1], str)):
            return None
        out.append((item[0].strip(), item[1].strip()[:300]))
    return out


def _ref_text(outcome: dict) -> str | None:
    if isinstance(outcome, dict) and outcome.get('status') == 'ok' and isinstance(outcome.get('value'), str):
        val = outcome['value']
        return val if val.strip() else None
    return None


_TOO_LARGE_ERRORS = ('MemoryError', 'RecursionError', 'OverflowError')


# ---------------------------------------------------------------------------------------------- admission
def compile_f3_bank(bundle: dict, public_cases: list[dict], *, docker_runner=None, task_meta: dict | None = None) -> dict:
    """Deterministic admission of one bundle on public examples + generated tiny inputs (no API)."""
    t0 = time.monotonic()
    code = bundle['module_code']
    check_f3_module(code)
    declared = dict(bundle.get('properties') or parse_properties(bundle.get('properties_md') or ''))
    public = [{'input': c['input'], 'output': c['output']} for c in public_cases]

    # Round 1: public calibration + generators.
    calls = []
    for c in public:
        calls += [{'f': 'validate_input', 'a': [c['input']]},
                  {'f': 'check_postconditions', 'a': [c['input'], c['output']]},
                  {'f': 'reference_small', 'a': [c['input']], 't': 4.0}]
    calls += [{'f': 'gen_small', 'a': [s, CASES_PER_POOL]} for s in POOL_SEEDS]
    calls.append({'f': 'gen_stress', 'a': [STRESS_SEED], 't': STRESS_CALL_TIMEOUT})
    r1 = run_module_calls(code, calls, docker_runner=docker_runner)
    pub_out, gen_out = r1[:3 * len(public)], r1[3 * len(public):]

    spec_bugs: list[dict] = []
    quarantined: dict[str, dict] = {}
    all_quarantine_reason: str | None = None
    validator_public = [o.get('status') == 'ok' and o.get('value') is True for o in pub_out[0::3]]
    validator_ok = bool(public) and all(validator_public)
    if not validator_ok:
        spec_bugs.append({'artifact': 'validate_input', 'reason': 'rejects_public_input',
                          'public_rejected': validator_public.count(False)})

    ref_stats = {'matched': 0, 'mismatched': 0, 'none': 0, 'timeout': 0, 'too_large_error': 0, 'error': 0}
    for case, o_chk, o_ref in zip(public, pub_out[1::3], pub_out[2::3]):
        viols = post_violations(o_chk)
        if viols is None:
            all_quarantine_reason = all_quarantine_reason or 'check_error_on_public_example'
        else:
            for pid, why in viols:
                quarantined.setdefault(pid, {'id': pid, 'reason': 'rejects_public_example', 'detail': why})
        ref = _ref_text(o_ref)
        if ref is not None:
            ref_stats['matched' if outputs_match(ref, case['output']) else 'mismatched'] += 1
        elif o_ref.get('status') == 'timeout':
            ref_stats['timeout'] += 1
        elif o_ref.get('status') == 'ok' and o_ref.get('value') is None:
            ref_stats['none'] += 1
        elif o_ref.get('error') in _TOO_LARGE_ERRORS:
            ref_stats['too_large_error'] += 1
        else:
            ref_stats['error'] += 1
    if ref_stats['matched'] >= 1 and ref_stats['mismatched'] == 0 and ref_stats['error'] == 0:
        ref_status = 'admitted'
    elif ref_stats['matched'] == 0 and ref_stats['mismatched'] == 0 and ref_stats['error'] == 0:
        ref_status = 'unverified'  # never returned an answer on any public example -> cannot be validated
    else:
        ref_status = 'quarantined'
        spec_bugs.append({'artifact': 'reference_small', 'reason': 'mismatches_public_example'
                          if ref_stats['mismatched'] else 'error_on_public_example', **ref_stats})

    # Generated tiny inputs (validated, deduplicated, size-capped, sorted by length).
    seen, raw_inputs, gen_status = set(), [], []
    for o in gen_out[:len(POOL_SEEDS)]:
        vals = o.get('value') if o.get('status') == 'ok' else None
        gen_status.append(o.get('status') if vals is not None else (o.get('error') or o.get('status')))
        for inp in (vals if isinstance(vals, list) else [])[:CASES_PER_POOL]:
            if isinstance(inp, str) and inp.strip() and len(inp) <= SMALL_INPUT_LIMIT and inp not in seen:
                seen.add(inp)
                raw_inputs.append(inp)
    stress_raw = gen_out[-1].get('value') if gen_out[-1].get('status') == 'ok' else None
    stress_raw = [s for s in (stress_raw if isinstance(stress_raw, list) else [])
                  if isinstance(s, str) and s.strip() and len(s) <= STRESS_INPUT_LIMIT][:4]

    small_inputs: list[str] = []
    stress_inputs: list[str] = []
    dropped_invalid = 0
    if validator_ok:
        r2 = run_module_calls(code, [{'f': 'validate_input', 'a': [i]} for i in raw_inputs]
                              + [{'f': 'validate_input', 'a': [s], 't': STRESS_CALL_TIMEOUT} for s in stress_raw],
                              docker_runner=docker_runner)
        for inp, o in zip(raw_inputs, r2[:len(raw_inputs)]):
            if o.get('status') == 'ok' and o.get('value') is True:
                small_inputs.append(inp)
            else:
                dropped_invalid += 1
        for s, o in zip(stress_raw, r2[len(raw_inputs):]):
            if o.get('status') == 'ok' and o.get('value') is True and s not in stress_inputs:
                stress_inputs.append(s)
        stress_inputs = stress_inputs[:MAX_STRESS_INPUTS]
    small_inputs = sorted(small_inputs, key=lambda s: (len(s), s))[:MAX_SMALL_CASES]

    # Round 3: reference labels on generated inputs.
    refs: dict[str, str | None] = {}
    ref_gen = {'labelled': 0, 'none': 0, 'error': 0, 'timeout': 0}
    if ref_status == 'admitted' and small_inputs:
        r3 = run_module_calls(code, [{'f': 'reference_small', 'a': [i]} for i in small_inputs],
                              docker_runner=docker_runner)
        for inp, o in zip(small_inputs, r3):
            ref = _ref_text(o)
            refs[inp] = ref
            if ref is not None:
                ref_gen['labelled'] += 1
            elif o.get('status') == 'timeout':
                ref_gen['timeout'] += 1
            elif o.get('status') == 'ok':
                ref_gen['none'] += 1
            else:
                ref_gen['error'] += 1

    # Round 4: properties vs reference outputs on generated inputs (cross-validation).
    public_admitted = set(declared) - set(quarantined) if all_quarantine_reason is None else set()
    ref_conflicts: dict[str, dict] = {}
    if all_quarantine_reason is None and refs and public_admitted:
        labelled = [(i, r) for i, r in refs.items() if r is not None]
        r4 = run_module_calls(code, [{'f': 'check_postconditions', 'a': [i, r]} for i, r in labelled],
                              docker_runner=docker_runner)
        check_errors = 0
        for (inp, ref), o in zip(labelled, r4):
            viols = post_violations(o)
            if viols is None:
                check_errors += 1
                continue
            for pid, why in viols:
                ref_conflicts.setdefault(pid, {'id': pid, 'reason': 'rejects_reference_output', 'detail': why,
                                               'witness_input': inp[:400], 'reference_output': ref[:200]})
        if check_errors:
            # The check raised on an output the admitted reference produced for a valid input.
            all_quarantine_reason = 'check_error_on_reference_output'
    conflicted_public = [pid for pid in ref_conflicts if pid in public_admitted]
    if len(public_admitted) >= 2 and len(conflicted_public) * 2 > len(public_admitted):
        ref_status = 'quarantined'
        spec_bugs.append({'artifact': 'reference_small', 'reason': 'conflicts_with_majority_of_properties',
                          'conflicted': sorted(conflicted_public), 'public_admitted': sorted(public_admitted)})
        refs = {i: None for i in refs}
    else:
        for pid, info in ref_conflicts.items():
            quarantined.setdefault(pid, info)

    if all_quarantine_reason is not None:
        for pid in declared:
            quarantined.setdefault(pid, {'id': pid, 'reason': all_quarantine_reason})
        spec_bugs.append({'artifact': 'check_postconditions', 'reason': all_quarantine_reason})
    admitted = {pid: txt for pid, txt in declared.items() if pid not in quarantined} if validator_ok else {}
    for pid, info in quarantined.items():
        spec_bugs.append({'artifact': pid, **info})

    small_cases = [{'input': i, 'ref_output': refs.get(i) if ref_status == 'admitted' else None}
                   for i in small_inputs] if validator_ok else []
    usable = validator_ok and bool(small_cases or stress_inputs) and (
        bool(admitted) or any(c['ref_output'] is not None for c in small_cases) or bool(stress_inputs))
    bank = {
        'schema': SCHEMA_BANK_F3,
        'task_id': bundle['task_id'],
        'statement_sha256': bundle['statement_sha256'],
        'source_prompt_id': bundle.get('source_prompt_id'),
        'prompt_sha256': bundle.get('prompt_sha256'),
        'messages_sha256': bundle.get('messages_sha256'),
        'bundle_module_sha256': bundle['module_sha256'],
        'bundle_properties_sha256': bundle['properties_sha256'],
        'legacy': bool(bundle.get('legacy')),
        'properties_md': bundle.get('properties_md'),
        'module_code': code,
        'declared_properties': declared,
        'admitted_properties': admitted,
        'quarantined_properties': sorted(quarantined.values(), key=lambda q: q['id']),
        'validator_ok': validator_ok,
        'reference_status': ref_status,
        'reference_public': ref_stats,
        'reference_generated': ref_gen,
        'small_cases': small_cases,
        'stress_inputs': stress_inputs,
        'spec_bugs': spec_bugs,
        'usable': usable,
        'admission': {
            'public_cases': len(public),
            'declared': len(declared),
            'admitted': len(admitted),
            'quarantined': len(quarantined),
            'generated_raw': len(raw_inputs),
            'dropped_invalid': dropped_invalid,
            'small_cases': len(small_cases),
            'labelled_small': sum(c['ref_output'] is not None for c in small_cases),
            'stress_inputs': len(stress_inputs),
            'generator_status': gen_status,
        },
        'compile_seconds': round(time.monotonic() - t0, 3),
        'compiled_at': utc_now(),
    }
    bank['bank_sha256'] = sha256_text(json.dumps({k: v for k, v in bank.items()
                                                   if k not in ('compile_seconds', 'compiled_at')}, sort_keys=True))
    return bank


def load_f3_bank(path: str | Path, *, task_id: str, statement: str) -> dict:
    bank = json.loads(Path(path).read_text(encoding='utf-8'))
    if bank.get('schema') != SCHEMA_BANK_F3 or bank.get('task_id') != task_id \
            or bank.get('statement_sha256') != sha256_text(statement):
        raise ValueError(f'F3 bank binding mismatch at {path}')
    body = {k: v for k, v in bank.items() if k not in ('compile_seconds', 'compiled_at', 'bank_sha256')}
    if bank.get('bank_sha256') != sha256_text(json.dumps(body, sort_keys=True)):
        raise ValueError(f'F3 bank digest mismatch at {path}')
    check_f3_module(bank['module_code'])
    return bank


# ---------------------------------------------------------------------------------------------- lazy provider
class F3LazySpec:
    """Per-task lazy spec resolution at the first authoritative public pass, reused across seeds.

    Order: compiled bank on disk (bound to statement + digest) -> stored bundle (re-admitted) -> author (at most
    ``max_author_attempts`` calls, each counted, failures persisted so later seeds never re-pay) -> admission.
    ``resolve()`` never raises.
    """

    def __init__(self, *, task_id: str, statement: str, task_bundle_dir: str | Path, spec_dir: str | Path,
                 allow_author: bool = False, model=DEFAULT_F3_SPEC_MODEL, effort=DEFAULT_F3_SPEC_EFFORT,
                 max_completion_tokens=DEFAULT_F3_SPEC_MAX_TOKENS, max_author_attempts=DEFAULT_MAX_AUTHOR_ATTEMPTS,
                 ledger_path=None, allow_noncanonical=False, transport=None, fixed_responses: list[str] | None = None,
                 docker_runner=None, allowed_sources: tuple[str, ...] = (F3_SPEC_PROMPT_ID,)):
        self.task_id, self.statement = task_id, statement
        self.task_bundle_dir = Path(task_bundle_dir)
        self.spec_dir = Path(spec_dir)
        self.allow_author = bool(allow_author)
        self.model, self.effort, self.max_completion_tokens = model, effort, int(max_completion_tokens)
        self.max_author_attempts = max(1, int(max_author_attempts))
        self.ledger_path, self.allow_noncanonical, self.transport = ledger_path, allow_noncanonical, transport
        self.fixed_responses = list(fixed_responses) if fixed_responses is not None else None
        self.docker_runner = docker_runner
        self.allowed_sources = tuple(allowed_sources)
        self._resolved = False
        self._bank: dict | None = None
        self.telemetry: dict = {'status': 'unresolved', 'task_id': task_id, 'prompt_id': F3_SPEC_PROMPT_ID,
                                'prompt_sha256': SPEC_PROMPT_SHA256[F3_SPEC_PROMPT_ID], 'effort': effort,
                                'author_attempts': 0, 'author_failures': [], 'fresh_requests': 0,
                                'cost_usd': 0.0, 'usage': [], 'author_seconds': 0.0, 'compile_seconds': 0.0,
                                'total_seconds': 0.0, 'bank_path': None, 'bank_sha256': None, 'admission': None,
                                'error': None}

    @property
    def bank_path(self) -> Path:
        return self.spec_dir / 'banks' / f'{self.task_id}.f3.bank.json'

    @property
    def bundle_dir(self) -> Path:
        return self.spec_dir / 'bundles'

    def _prov_cfg(self) -> dict:
        return spec_provider_config(model=self.model, effort=self.effort,
                                    max_completion_tokens=self.max_completion_tokens,
                                    kind='fixed' if self.fixed_responses is not None else 'openai-api')

    def _finish(self, status, started, **extra):
        self.telemetry.update(status=status, total_seconds=round(time.monotonic() - started, 3), **extra)
        if self._bank is not None:
            self.telemetry.update(bank_sha256=self._bank.get('bank_sha256'), admission=self._bank.get('admission'),
                                  reference_status=self._bank.get('reference_status'),
                                  admitted_properties=sorted(self._bank.get('admitted_properties') or {}),
                                  quarantined_properties=[q['id'] for q in self._bank.get('quarantined_properties')
                                                          or []], usable=self._bank.get('usable'))
        return self._bank, dict(self.telemetry)

    def _compile(self, bundle: dict) -> dict:
        t = time.monotonic()
        public_cases = json.loads((self.task_bundle_dir / 'public_tests.json').read_text(encoding='utf-8'))
        bank = compile_f3_bank(bundle, public_cases, docker_runner=self.docker_runner)
        self.telemetry['compile_seconds'] = round(self.telemetry['compile_seconds'] + time.monotonic() - t, 3)
        self.bank_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.bank_path, bank)
        self.telemetry['bank_path'] = str(self.bank_path)
        return bank

    def resolve(self) -> tuple[dict | None, dict]:
        if self._resolved:
            return self._bank, dict(self.telemetry)
        self._resolved = True
        started = time.monotonic()
        try:
            if self.bank_path.exists():
                bank = load_f3_bank(self.bank_path, task_id=self.task_id, statement=self.statement)
                self.telemetry['bank_path'] = str(self.bank_path)
                if bank.get('source_prompt_id') not in self.allowed_sources:
                    # e.g. a legacy-derived bank in a frozen F3-spec-v1 run: refuse (fail closed, no gate)
                    return self._finish('source_not_allowed', started,
                                        error=f"bank source {bank.get('source_prompt_id')!r} not allowed")
                self._bank = bank
                return self._finish('reused_bank', started)
            bpath = self.bundle_dir / f'{self.task_id}.f3.bundle.json'
            if bpath.exists():
                bundle = verify_f3_bundle(json.loads(bpath.read_text(encoding='utf-8')), task_id=self.task_id,
                                          statement=self.statement)
                if bundle.get('source_prompt_id') not in self.allowed_sources:
                    return self._finish('source_not_allowed', started,
                                        error=f"bundle source {bundle.get('source_prompt_id')!r} not allowed")
                self._bank = self._compile(bundle)
                return self._finish('compiled_cached_bundle', started)
            prior_failures = sorted(self.bundle_dir.glob(f'{self.task_id}.f3.fail*.json'))
            if len(prior_failures) >= self.max_author_attempts:
                return self._finish('author_failed_previously', started,
                                    error=f'{len(prior_failures)} earlier failed authoring(s); not retried')
            if not self.allow_author:
                return self._finish('missing_spec', started, error='no F3 bank/bundle and allow_author=False')
            for attempt in range(len(prior_failures) + 1, self.max_author_attempts + 1):
                fixed = None
                if self.fixed_responses is not None:
                    fixed = self.fixed_responses[min(attempt - 1, len(self.fixed_responses) - 1)]
                t = time.monotonic()
                res = author_f3_spec(statement=self.statement, task_id=self.task_id, out_dir=self.bundle_dir,
                                     model=self.model, effort=self.effort,
                                     max_completion_tokens=self.max_completion_tokens, ledger_path=self.ledger_path,
                                     allow_noncanonical=self.allow_noncanonical, transport=self.transport,
                                     fixed_response=fixed, attempt=attempt)
                self.telemetry['author_seconds'] = round(self.telemetry['author_seconds'] + time.monotonic() - t, 3)
                self.telemetry['author_attempts'] += 1
                if not res.get('refused_before_send'):
                    self.telemetry['fresh_requests'] += 1 if fixed is None else 0
                self.telemetry['cost_usd'] = round(self.telemetry['cost_usd'] + float(res.get('cost_usd') or 0.0), 6)
                if res.get('usage'):
                    self.telemetry['usage'].append({'usage': res['usage'], 'cost_usd': res.get('cost_usd'),
                                                    'request_id': res.get('request_id'), 'attempt': attempt,
                                                    'status': res.get('status')})
                if res.get('status') == 'ok':
                    self._bank = self._compile(res)
                    return self._finish('authored', started)
                self.telemetry['author_failures'].append({'attempt': attempt, 'status': res.get('status'),
                                                          'error': res.get('error')})
                if res.get('refused_before_send'):
                    break
            return self._finish('author_failed', started, error='all authoring attempts failed')
        except Exception as exc:  # compile/sandbox failure: never break the run
            return self._finish('error', started, error=f'{type(exc).__name__}: {exc}')
