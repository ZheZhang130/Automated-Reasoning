"""FG4 Economy line: single-call joint plan + executable specification authoring (offline assessment only).

Produces BOTH (a) a concise implementation plan in ``plan-v1`` style (``## Observations``, ``## Solution sketch``,
~300 words, prose only) and (b) an ``F3-spec-v1`` executable specification (``## Properties``, ``## Module``) in one
statement-only frontier call (``F4-joint-v1``).

The parsed specification uses the exact ``csc2108-f3-spec-bundle-v1`` bundle schema so ``fg.f3_specs.compile_f3_bank``
admits it unchanged, while recording ``source_prompt_id='F4-joint-v1'``, prompt SHA-256, full-message SHA-256,
plan metadata, and usage/cost.

Safety rails (paid authoring):
* Refuses unless ``E:\\CSC2108Local\\fg3-study\\BUDGET_APPROVED`` exists.
* Requires ``CSC2108_LEDGER_PROFILE=fg3`` with an existing canonical ledger through ``fg.ledger_fg``.
* Hard cap of 12 paid calls total (persisted in ``joint_author_calls.json``, incremented before every call so failures
  and rejections count).
* Model pinned to ``gpt-6.2-sol``, effort pinned to ``low``.
* Never writes into ``f3/specs``; outputs live under ``E:\\CSC2108Local\\fg3-study\\f4\\joint\\``.

Usage::

    python -m fg.f4_joint author --tasks abc383_d,...
    python -m fg.f4_joint evaluate --tasks abc383_d,... --match-baseline E:\\CSC2108Local\\fg3-study\\f3\\offline-f3-low\\f3_offline.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

from guided_agent import guidance
from guided_agent.common import sha256_text, utc_now, write_json

from . import f3_gate
from . import f3_offline
from . import f3_specs
from . import ledger_fg

FG3_ROOT = Path(os.environ.get('CSC2108_FG3_ROOT') or r'E:\CSC2108Local\fg3-study')
DEFAULT_JOINT_ROOT = FG3_ROOT / 'f4' / 'joint'
FORBIDDEN_F3_SPECS = FG3_ROOT / 'f3' / 'specs'
BUDGET_MARKER = FG3_ROOT / 'BUDGET_APPROVED'

SCHEMA_JOINT_FAILED = 'csc2108-f4-joint-failure-v1'
SCHEMA_JOINT_PLAN = 'csc2108-f4-joint-plan-v1'
SCHEMA_JOINT_OFFLINE = 'csc2108-f4-joint-offline-v1'

DEFAULT_F4_JOINT_MODEL = 'gpt-6.2-sol'
DEFAULT_F4_JOINT_EFFORT = 'low'
DEFAULT_F4_JOINT_MAX_TOKENS = 6000
DEFAULT_F4_JOINT_TIMEOUT = 180
JOINT_AUTHOR_CAP = 12

DEV_12_TASKS = (
    'abc383_d', 'abc385_e', 'abc391_d', 'abc394_f', 'abc397_b', 'abc398_g',
    'arc191_d', 'abc387_f', 'arc192_e', 'abc376_c', 'abc380_g', 'abc399_b',
)

# ---------------------------------------------------------------------------------------------- prompt
F4_JOINT_V1 = """Write BOTH (a) a concise implementation plan for a separate coding agent and (b) a compact,
statement-only executable specification for the competitive-programming problem below.
Use the problem statement alone: no tools, hidden tests, or candidate code.
Return EXACTLY these four sections in this order and nothing else:

## Observations
Give numbered, useful observations derived from the problem specification.

## Solution sketch
Describe one coherent algorithm as numbered steps. Before each step quote the relevant observation, then explain how
that observation supports the step. Cover edge cases and time/space complexity in the sketch.
PLAN RULES (Observations + Solution sketch combined): keep this plan concise (hard cap ~300 words total across both
plan sections); prose only, with NO Python code, pseudocode blocks, fenced code blocks, or command blocks.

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
No file I/O, printing, network, subprocesses, classes, reflection, or third-party imports (and no double-underscore
names). Module level holds only imports, literal constants and undecorated function definitions (@functools.cache /
lru_cache allowed on helpers). Define exactly these functions (small helpers allowed):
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
  for tiny inputs (enumerate all candidates; no clever algorithm, and do NOT reuse the efficient algorithm from
  Solution sketch). Return the exact expected output text ending with a newline, or None if the input is too large to
  enumerate quickly or if more than one output is accepted.
"""

F4_JOINT_PROMPT_ID = 'F4-joint-v1'
JOINT_PROMPTS: dict[str, str] = {F4_JOINT_PROMPT_ID: F4_JOINT_V1}
JOINT_PROMPT_SHA256: dict[str, str] = {pid: sha256_text(text) for pid, text in JOINT_PROMPTS.items()}


def joint_messages(statement: str) -> list[dict]:
    return [
        {'role': 'system', 'content': F4_JOINT_V1},
        {'role': 'user', 'content': f'Problem statement:\n\n{statement}'},
    ]


def joint_messages_sha256(statement: str) -> str:
    return sha256_text(json.dumps(joint_messages(statement), sort_keys=True))


def joint_provider_config(*, model=DEFAULT_F4_JOINT_MODEL, effort=DEFAULT_F4_JOINT_EFFORT,
                          max_completion_tokens=DEFAULT_F4_JOINT_MAX_TOKENS, kind='openai-api') -> dict:
    return {
        'kind': kind,
        'model': model,
        'api_model': model if kind != 'openai-api' else ledger_fg.PINNED_API_MODEL,
        'effort': effort,
        'max_completion_tokens': int(max_completion_tokens),
    }


# ---------------------------------------------------------------------------------------------- parsing
_H_OBS = re.compile(r'^## Observations[ \t]*$', re.MULTILINE)
_H_SKETCH = re.compile(r'^## Solution sketch[ \t]*$', re.MULTILINE)
_H_PROPS = re.compile(r'^## Properties[ \t]*$', re.MULTILINE)
_H_MOD = re.compile(r'^## Module[ \t]*$', re.MULTILINE)


def parse_f4_joint_response(text: str) -> tuple[str, str, str]:
    """Parse an ``F4-joint-v1`` reply into ``(plan_text, properties_md, module_code)``.

    Raises ``ValueError`` (or ``SyntaxError`` via AST check) on structural, plan-code, or module violations.
    """
    norm = (text or '').replace('\r\n', '\n')
    m_obs = _H_OBS.search(norm)
    m_sketch = _H_SKETCH.search(norm)
    m_props = _H_PROPS.search(norm)
    m_mod = _H_MOD.search(norm)
    if not (m_obs and m_sketch and m_props and m_mod):
        raise ValueError('Expected headings "## Observations", "## Solution sketch", "## Properties", "## Module"')
    if not (m_obs.start() < m_sketch.start() < m_props.start() < m_mod.start()):
        raise ValueError('Headings must appear in order: Observations, Solution sketch, Properties, Module')

    obs_body = norm[m_obs.end():m_sketch.start()].strip()
    sketch_body = norm[m_sketch.end():m_props.start()].strip()
    if not obs_body:
        raise ValueError('Observations section is empty')
    if not sketch_body:
        raise ValueError('Solution sketch section is empty')

    plan_text = norm[m_obs.start():m_props.start()].strip() + '\n'
    plan_problems = guidance.validate('plan', plan_text)
    if plan_problems:
        raise ValueError('Plan section failed validation: ' + '; '.join(plan_problems))

    spec_part = norm[m_props.start():]
    properties_md, module_code = f3_specs.parse_f3_spec_response(spec_part)
    return plan_text, properties_md, module_code


# ---------------------------------------------------------------------------------------------- bundles
def build_joint_bundle(*, task_id: str, statement: str, plan_text: str, properties_md: str, module_code: str,
                       raw_text: str | None) -> dict:
    """Build an F3-compatible spec bundle carrying the parsed joint plan metadata."""
    return {
        'schema': f3_specs.SCHEMA_BUNDLE_F3,
        'task_id': task_id,
        'source_prompt_id': F4_JOINT_PROMPT_ID,
        'prompt_sha256': JOINT_PROMPT_SHA256[F4_JOINT_PROMPT_ID],
        'statement_sha256': sha256_text(statement),
        'messages_sha256': joint_messages_sha256(statement),
        'properties_md': properties_md,
        'properties': f3_specs.parse_properties(properties_md),
        'properties_sha256': sha256_text(properties_md),
        'module_code': module_code,
        'module_sha256': sha256_text(module_code),
        'raw_response_sha256': sha256_text(raw_text) if isinstance(raw_text, str) else None,
        'plan_text': plan_text,
        'plan_sha256': sha256_text(plan_text),
        'plan_word_count': len(plan_text.split()),
        'plan_validation_problems': guidance.validate('plan', plan_text),
        'plan_soft_code_flags': guidance.soft_flags(plan_text),
    }


def verify_joint_bundle(bundle: dict, *, task_id: str, statement: str,
                        expected_provider_config: dict | None = None) -> dict:
    """Fail-closed binding check of a stored ``F4-joint-v1`` bundle."""
    if not isinstance(bundle, dict) or bundle.get('schema') != f3_specs.SCHEMA_BUNDLE_F3:
        raise ValueError('not an F3-compatible spec bundle')
    if bundle.get('task_id') != task_id:
        raise ValueError(f'joint bundle task_id mismatch: {bundle.get("task_id")!r} != {task_id!r}')
    if bundle.get('statement_sha256') != sha256_text(statement):
        raise ValueError('joint bundle statement_sha256 mismatch')
    if bundle.get('source_prompt_id') != F4_JOINT_PROMPT_ID:
        raise ValueError(f'joint bundle source_prompt_id mismatch: {bundle.get("source_prompt_id")!r}')
    if bundle.get('prompt_sha256') != JOINT_PROMPT_SHA256[F4_JOINT_PROMPT_ID]:
        raise ValueError('joint bundle prompt_sha256 mismatch')
    if bundle.get('messages_sha256') != joint_messages_sha256(statement):
        raise ValueError('joint bundle messages_sha256 mismatch')
    if expected_provider_config is not None and bundle.get('provider_config') != expected_provider_config:
        raise ValueError('joint bundle provider_config mismatch')
    if bundle.get('properties_sha256') != sha256_text(bundle.get('properties_md') or ''):
        raise ValueError('joint bundle properties_sha256 mismatch')
    if bundle.get('module_sha256') != sha256_text(bundle.get('module_code') or ''):
        raise ValueError('joint bundle module_sha256 mismatch')
    plan_text = bundle.get('plan_text') or ''
    if bundle.get('plan_sha256') != sha256_text(plan_text):
        raise ValueError('joint bundle plan_sha256 mismatch')
    plan_problems = guidance.validate('plan', plan_text)
    if plan_problems:
        raise ValueError('joint bundle plan failed validation: ' + '; '.join(plan_problems))
    f3_specs.check_f3_module(bundle['module_code'])
    return bundle


def _assert_not_f3_specs(path: Path) -> None:
    resolved = path.resolve()
    forbidden = FORBIDDEN_F3_SPECS.resolve()
    if resolved == forbidden or forbidden in resolved.parents:
        raise ValueError(f'refused: joint artifacts must never be written under {forbidden}')


# ---------------------------------------------------------------------------------------------- authoring
def author_f4_joint(*, statement: str, task_id: str, out_dir: str | Path, model=DEFAULT_F4_JOINT_MODEL,
                    effort=DEFAULT_F4_JOINT_EFFORT, max_completion_tokens=DEFAULT_F4_JOINT_MAX_TOKENS,
                    timeout=DEFAULT_F4_JOINT_TIMEOUT, ledger_path=None, allow_noncanonical=False, transport=None,
                    fixed_response: str | None = None, attempt: int = 1) -> dict:
    """One statement-only joint authoring call through ``fg.ledger_fg`` (or a fixed test response).

    Returns a dict with ``status`` in {'ok', 'rejected', 'api_error'} and persists either
    ``<task>.f4joint.bundle.json`` (+ ``<task>.f4joint.plan.json``) or ``<task>.f4joint.fail<attempt>.json``.
    """
    out_dir = Path(out_dir)
    _assert_not_f3_specs(out_dir)
    if model != DEFAULT_F4_JOINT_MODEL:
        raise ValueError(f'model must be {DEFAULT_F4_JOINT_MODEL!r}, got {model!r}')
    if effort != DEFAULT_F4_JOINT_EFFORT:
        raise ValueError(f'effort must be {DEFAULT_F4_JOINT_EFFORT!r}, got {effort!r}')
    out_dir.mkdir(parents=True, exist_ok=True)

    messages = joint_messages(statement)
    msg_sha = sha256_text(json.dumps(messages, sort_keys=True))
    prov_cfg = joint_provider_config(model=model, effort=effort, max_completion_tokens=max_completion_tokens,
                                     kind='fixed' if fixed_response is not None else 'openai-api')
    t0 = time.monotonic()
    usage, cost, request_id, provider_label = {'prompt_tokens': 0, 'completion_tokens': 0}, 0.0, None, 'fixed'
    finish_reason = 'stop'
    try:
        if fixed_response is not None:
            raw = fixed_response
        else:
            reply = ledger_fg.api_chat(
                messages=messages,
                entry={'kind': 'f4-joint', 'task_id': task_id, 'prompt_id': F4_JOINT_PROMPT_ID,
                       'prompt_sha256': JOINT_PROMPT_SHA256[F4_JOINT_PROMPT_ID],
                       'statement_sha256': sha256_text(statement), 'messages_sha256': msg_sha, 'attempt': attempt},
                effort=effort, max_completion_tokens=max_completion_tokens, timeout=timeout,
                ledger_path=ledger_path if ledger_path is not None else ledger_fg.CANONICAL_LEDGER,
                allow_noncanonical=allow_noncanonical, transport=transport)
            raw = reply['text']
            usage, cost, request_id = reply['usage'], float(reply['cost_usd'] or 0.0), reply.get('request_id')
            finish_reason = reply.get('finish_reason')
            provider_label = 'openai-api:' + str((reply.get('payload') or {}).get('model') or reply.get('api_model')
                                                 or model)
    except Exception as exc:
        rec = {
            'schema': SCHEMA_JOINT_FAILED, 'task_id': task_id, 'source_prompt_id': F4_JOINT_PROMPT_ID,
            'prompt_sha256': JOINT_PROMPT_SHA256[F4_JOINT_PROMPT_ID], 'status': 'api_error', 'attempt': attempt,
            'error': f'{type(exc).__name__}: {exc}', 'messages_sha256': msg_sha, 'provider_config': prov_cfg,
            'seconds': round(time.monotonic() - t0, 3), 'cost_usd': 0.0, 'usage': None, 'at': utc_now(),
            'refused_before_send': isinstance(exc, ledger_fg.LedgerRefusal),
        }
        write_json(out_dir / f'{task_id}.f4joint.fail{attempt}.json', rec)
        return rec

    seconds = round(time.monotonic() - t0, 3)
    try:
        plan_text, properties_md, module_code = parse_f4_joint_response(raw)
    except (ValueError, SyntaxError) as exc:
        rec = {
            'schema': SCHEMA_JOINT_FAILED, 'task_id': task_id, 'source_prompt_id': F4_JOINT_PROMPT_ID,
            'prompt_sha256': JOINT_PROMPT_SHA256[F4_JOINT_PROMPT_ID], 'status': 'rejected', 'attempt': attempt,
            'error': f'{type(exc).__name__}: {exc}', 'messages_sha256': msg_sha, 'provider_config': prov_cfg,
            'provider': provider_label, 'request_id': request_id, 'finish_reason': finish_reason,
            'usage': usage, 'cost_usd': cost, 'seconds': seconds, 'raw_response': raw,
            'raw_response_sha256': sha256_text(raw or ''), 'at': utc_now(),
        }
        write_json(out_dir / f'{task_id}.f4joint.fail{attempt}.json', rec)
        return rec

    bundle = build_joint_bundle(task_id=task_id, statement=statement, plan_text=plan_text,
                                properties_md=properties_md, module_code=module_code, raw_text=raw)
    bundle.update(status='ok', attempt=attempt, provider=provider_label, provider_config=prov_cfg, model=model,
                  effort=effort, request_id=request_id, finish_reason=finish_reason, usage=usage, cost_usd=cost,
                  historical_cost_usd=cost, seconds=seconds, authored_at=utc_now(), raw_response=raw)
    write_json(out_dir / f'{task_id}.f4joint.bundle.json', bundle)

    plan_doc = {
        'schema': SCHEMA_JOINT_PLAN,
        'task_id': task_id,
        'source_prompt_id': F4_JOINT_PROMPT_ID,
        'prompt_sha256': JOINT_PROMPT_SHA256[F4_JOINT_PROMPT_ID],
        'statement_sha256': bundle['statement_sha256'],
        'messages_sha256': bundle['messages_sha256'],
        'text': plan_text,
        'plan_sha256': bundle['plan_sha256'],
        'word_count': bundle['plan_word_count'],
        'validation_problems': bundle['plan_validation_problems'],
        'soft_code_flags': bundle['plan_soft_code_flags'],
        'provider': provider_label,
        'model': model,
        'effort': effort,
        'request_id': request_id,
        'usage': usage,
        'cost_usd': cost,
        'authored_at': bundle['authored_at'],
    }
    write_json(out_dir / f'{task_id}.f4joint.plan.json', plan_doc)
    return bundle


def _calls_used(counter_path: Path) -> int:
    if not counter_path.exists():
        return 0
    return int(json.loads(counter_path.read_text(encoding='utf-8')).get('calls', 0))


def author_batch(tasks: list[str], *, out_root: Path = DEFAULT_JOINT_ROOT, effort: str = DEFAULT_F4_JOINT_EFFORT,
                 max_attempts: int = 1, cap: int = JOINT_AUTHOR_CAP, budget_marker: Path = BUDGET_MARKER,
                 ledger_path=None, allow_noncanonical: bool = False, transport=None,
                 fixed_responses: dict[str, str] | None = None, meta_loader=None, log=print) -> list[dict]:
    """Paid offline joint authoring with strict budget-marker, fg3-ledger, and 12-call hard cap enforcement."""
    out_root = Path(out_root)
    _assert_not_f3_specs(out_root)
    if not Path(budget_marker).exists():
        raise SystemExit(f'refused: {budget_marker} does not exist (no paid authoring without approval)')
    if effort != DEFAULT_F4_JOINT_EFFORT:
        raise SystemExit(f'refused: effort must be {DEFAULT_F4_JOINT_EFFORT!r}')
    if not isinstance(cap, int) or cap <= 0 or cap > JOINT_AUTHOR_CAP:
        raise SystemExit(f'refused: cap={cap!r} outside [1, {JOINT_AUTHOR_CAP}]')
    if transport is None and fixed_responses is None:
        if ledger_fg.PROFILE != 'fg3' or not ledger_fg.CANONICAL_LEDGER.exists():
            raise SystemExit('refused: CSC2108_LEDGER_PROFILE=fg3 with an existing canonical ledger is required')

    bundles_dir = out_root / 'bundles'
    bundles_dir.mkdir(parents=True, exist_ok=True)
    counter_path = out_root / 'joint_author_calls.json'
    loader = meta_loader if meta_loader is not None else f3_offline.task_meta

    out = []
    for t in tasks:
        task = f3_offline.full_task(t)
        meta = loader(task)
        if meta is None:
            log(f'{task}: no task bundle')
            continue
        if (bundles_dir / f'{task}.f4joint.bundle.json').exists():
            log(f'{task}: joint bundle exists, skipped (no new call)')
            continue
        prior = len(list(bundles_dir.glob(f'{task}.f4joint.fail*.json')))
        if prior >= max_attempts:
            log(f'{task}: {prior} prior failure(s) >= max_attempts={max_attempts}, skipped')
            continue
        for attempt in range(prior + 1, max_attempts + 1):
            used = _calls_used(counter_path)
            if used >= cap:
                raise SystemExit(f'refused: joint authoring cap reached ({used}/{cap})')
            write_json(counter_path, {'calls': used + 1, 'cap': cap, 'updated_utc': utc_now()})
            fixed = fixed_responses.get(task) if fixed_responses is not None else None
            res = author_f4_joint(
                statement=meta[0], task_id=task, out_dir=bundles_dir, model=DEFAULT_F4_JOINT_MODEL, effort=effort,
                ledger_path=ledger_path, allow_noncanonical=allow_noncanonical, transport=transport,
                fixed_response=fixed, attempt=attempt,
            )
            out.append({
                'task_id': task, 'attempt': attempt, 'status': res.get('status'),
                'cost_usd': res.get('cost_usd'), 'plan_word_count': res.get('plan_word_count'),
                'error': res.get('error'),
            })
            log(f"{task} attempt {attempt}: {res.get('status')} words={res.get('plan_word_count')} "
                f"${res.get('cost_usd')} {res.get('error') or ''}")
            if res.get('status') == 'ok' or res.get('refused_before_send'):
                break
    return out


# ---------------------------------------------------------------------------------------------- offline evaluation
def load_joint_bundle(task: str, bundles_dir: Path, statement: str) -> tuple[dict | None, str | None]:
    try:
        p = bundles_dir / f'{task}.f4joint.bundle.json'
        if not p.exists():
            fails = sorted(bundles_dir.glob(f'{task}.f4joint.fail*.json'))
            return None, ('author_failed' if fails else 'absent')
        return verify_joint_bundle(json.loads(p.read_text(encoding='utf-8')), task_id=task, statement=statement), None
    except Exception as exc:
        return None, f'compile_rejected: {type(exc).__name__}: {exc}'[:200]


def joint_author_cost(task: str, bundles_dir: Path) -> dict:
    total, n, fails = 0.0, 0, 0
    for p in sorted(bundles_dir.glob(f'{task}.f4joint.*.json')):
        if p.name.endswith('.plan.json'):
            continue
        try:
            rec = json.loads(p.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        n += 1
        fails += rec.get('status') != 'ok'
        total += float(rec.get('cost_usd') or 0.0)
    return {'calls': n, 'failed': fails, 'cost_usd': round(total, 6)}


def _candidates_for_tasks(tasks: list[str], *, match_baseline: Path | None = None,
                          candidates_override: list[dict] | None = None) -> list[dict]:
    if candidates_override is not None:
        return list(candidates_override)
    discovered = f3_offline.discover_candidates(set(tasks))
    if match_baseline is None:
        return f3_offline.select_candidates(discovered)
    base = json.loads(Path(match_baseline).read_text(encoding='utf-8'))
    by_task = {r['task_id']: r for r in base.get('rows') or [] if r.get('source') == 'F3-spec-v1'}
    lookup = {(c['task_id'], c['sha256'][:12]): c for c in discovered}
    matched: list[dict] = []
    for task in tasks:
        row = by_task.get(task)
        if not row:
            matched.extend(f3_offline.select_candidates([c for c in discovered if c['task_id'] == task]))
            continue
        for s in row.get('states') or []:
            cand = lookup.get((task, s['sha12']))
            if cand is None:
                raise RuntimeError(f'Baseline candidate missing on disk: {task} {s["sha12"]}')
            matched.append(cand)
    return matched


def evaluate_joint(tasks: list[str], *, out_root: Path = DEFAULT_JOINT_ROOT, eval_out: Path | None = None,
                   stress_policy: str = 'record', match_baseline: Path | None = None,
                   docker_runner=None, meta_loader=None, candidates_override: list[dict] | None = None,
                   log=print) -> dict:
    """Evaluate joint specs offline using ``f3_specs.compile_f3_bank`` and ``f3_gate.gate_batch`` unchanged."""
    out_root = Path(out_root)
    bundles_dir = out_root / 'bundles'
    eval_dir = Path(eval_out) if eval_out is not None else out_root / 'offline'
    eval_dir.mkdir(parents=True, exist_ok=True)

    full_tasks = [f3_offline.full_task(t) for t in tasks]
    cands = _candidates_for_tasks(full_tasks, match_baseline=match_baseline, candidates_override=candidates_override)
    loader = meta_loader if meta_loader is not None else f3_offline.task_meta

    rows = []
    for task in full_tasks:
        meta = loader(task)
        if meta is None:
            log(f'{task}: no task bundle')
            continue
        statement, public = meta
        tc = [c for c in cands if c['task_id'] == task]
        sources_bytes = [Path(c['path']).read_bytes() for c in tc]
        bundle, err = load_joint_bundle(task, bundles_dir, statement)
        row = {
            'task_id': task,
            'source': F4_JOINT_PROMPT_ID,
            'judge_defect_task': task in f3_offline.JUDGE_DEFECT_TASKS,
            'compile': 'ok' if bundle else err,
            'candidates': len(tc),
            'author': joint_author_cost(task, bundles_dir),
        }
        if bundle is not None:
            row['effort'] = bundle.get('effort')
            row['plan_word_count'] = bundle.get('plan_word_count')
            row['usage'] = bundle.get('usage')
        if bundle is None:
            rows.append(row)
            log(f'{task} {F4_JOINT_PROMPT_ID}: {err}')
            continue
        t0 = time.monotonic()
        try:
            bank = f3_specs.compile_f3_bank(bundle, public, docker_runner=docker_runner)
        except Exception as exc:
            row['compile'] = f'admission_error: {type(exc).__name__}: {exc}'[:200]
            rows.append(row)
            continue
        write_json(eval_dir / 'banks' / f'{task}.{F4_JOINT_PROMPT_ID}.bank.json', bank)
        row.update(
            admission=bank['admission'],
            reference_status=bank['reference_status'],
            admitted=sorted(bank['admitted_properties']),
            quarantined=[(q['id'], q['reason']) for q in bank['quarantined_properties']],
            usable=bank['usable'],
            validator_ok=bank['validator_ok'],
            compile_seconds=bank['compile_seconds'],
        )
        results = f3_gate.gate_batch(sources_bytes, bank, stress_policy=stress_policy, include_public=public,
                                     docker_runner=docker_runner) if tc else []
        row['gate_seconds'] = round(time.monotonic() - t0 - bank['compile_seconds'], 2)
        states = []
        for c, r in zip(tc, results):
            pub = r.get('public_local') or {}
            states.append({
                'sha12': c['sha256'][:12], 'arm': c['arm'], 'study': c['study'], 'run_id': c['run_id'],
                'hidden_pass': c['hidden_pass'], 'hidden': f"{c['hidden_passed']}/{c['hidden_total']}",
                'public_pass': pub.get('cases') is not None and pub.get('passed') == pub.get('cases'),
                'label': r['label'], 'triggering': r['triggering'], 'reason': r.get('reason'),
                'violations': ((r.get('witness') or {}).get('violations') or [])[:3],
                'stress': (r.get('stress_failure') or {}).get('kind'),
            })
        row['states'] = states
        safe = [s for s in states if s['hidden_pass'] and s['public_pass']]
        pphf = [s for s in states if not s['hidden_pass'] and s['public_pass']]
        row.update(
            n_safe=len(safe),
            false_alarms=sum(s['triggering'] for s in safe),
            safe_stress=sum(s['label'] == 'STRESS_FAILURE' for s in safe),
            n_pphf=len(pphf),
            detected=sum(s['triggering'] for s in pphf),
            pphf_stress=sum(s['label'] == 'STRESS_FAILURE' for s in pphf),
            labels=dict(Counter(s['label'] for s in states if s['public_pass'])),
        )
        rows.append(row)
        log(f"{task} {F4_JOINT_PROMPT_ID}: ref={row['reference_status']} adm={len(row['admitted'])} "
            f"q={len(row['quarantined'])} safe={row['n_safe']} FA={row['false_alarms']} "
            f"pphf={row['n_pphf']} det={row['detected']} labels={row['labels']}")

    summary = f3_offline.summarize(rows)
    result = {
        'schema': SCHEMA_JOINT_OFFLINE,
        'created_utc': utc_now(),
        'prompt_id': F4_JOINT_PROMPT_ID,
        'prompt_sha256': JOINT_PROMPT_SHA256[F4_JOINT_PROMPT_ID],
        'tasks': full_tasks,
        'sources': [F4_JOINT_PROMPT_ID],
        'stress_policy': stress_policy,
        'matched_baseline': str(match_baseline) if match_baseline else None,
        'rows': rows,
        'summary': summary,
    }
    write_json(eval_dir / 'f4_joint_offline.json', result)
    (eval_dir / 'f4_joint_offline.md').write_text(f3_offline.render_markdown(result), encoding='utf-8')
    return result


# ---------------------------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_a = sub.add_parser('author')
    p_a.add_argument('--tasks', required=True)
    p_a.add_argument('--effort', default=DEFAULT_F4_JOINT_EFFORT, choices=(DEFAULT_F4_JOINT_EFFORT,))
    p_a.add_argument('--max-attempts', type=int, default=1)
    p_a.add_argument('--cap', type=int, default=JOINT_AUTHOR_CAP)
    p_a.add_argument('--out-root', default=str(DEFAULT_JOINT_ROOT))

    p_e = sub.add_parser('evaluate')
    p_e.add_argument('--tasks', required=True)
    p_e.add_argument('--out-root', default=str(DEFAULT_JOINT_ROOT))
    p_e.add_argument('--eval-out', help='Evaluation output dir (default <out-root>/offline)')
    p_e.add_argument('--stress-policy', default='record', choices=f3_gate.STRESS_POLICIES)
    p_e.add_argument('--match-baseline', help='Optional f3_offline.json to match exact candidate submissions')

    args = ap.parse_args(argv)
    tasks = [t.strip() for t in args.tasks.split(',') if t.strip()]
    if args.cmd == 'author':
        author_batch(tasks, out_root=Path(args.out_root), effort=args.effort, max_attempts=args.max_attempts,
                     cap=args.cap)
        return 0
    if args.cmd == 'evaluate':
        res = evaluate_joint(
            tasks,
            out_root=Path(args.out_root),
            eval_out=Path(args.eval_out) if args.eval_out else None,
            stress_policy=args.stress_policy,
            match_baseline=Path(args.match_baseline) if args.match_baseline else None,
        )
        print(json.dumps(res['summary'], indent=1))
        return 0
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
