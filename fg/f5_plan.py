"""Task-level FG5 authoring and public/spec-only checks."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import tokenize
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from guided_agent import guidance
from guided_agent.checkers import outputs_match
from guided_agent.common import read_json, sha256_bytes, sha256_file, sha256_text, utc_now, write_json
from guided_agent.tasks import load_statement

from . import c2_plans, f3_gate, f3_specs, ledger_fg

F5_ARMS = ('C-refined', 'F5-spec', 'F5-exec')
INTEGRATED_ARM = 'F5-exec+F3'
STUDY_ROOT = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg3-study')
REVIEW_SCHEMA = 'f5-review-v2'
MODEL_PROMPT_ID = 'F5-model-v1'
EVIDENCE_LIMIT = 2500
MODEL_SIZE_LIMIT = 8

REVIEW_BASE = """You are reviewing an algorithmic plan for a competitive-programming problem before anyone implements it. The plan was written by a planner from the problem statement alone. A separate, much weaker coding model will implement the plan you return, in Python, without seeing your reasoning. It follows plans literally, often mixes up index conventions, boundary cases and invariants, and fails on vague steps or on steps that require long derivations.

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
Only for REVISE: the complete plan with exactly the headings "## Observations" and "## Solution sketch", numbered steps, edge cases and complexity, prose only (no code and no command blocks; a worked example may show its input and output lines), at most {CAP} words including examples. Omit this section for KEEP."""

SPEC_CLAUSE = "4. You are also given an executable specification of this problem, written independently from the statement and validated locally (its brute-force reference reproduces the public examples and its properties accept the public outputs), and validated examples whose expected outputs were computed by that brute-force reference. Use the specification as a list of correctness obligations: check that the plan's procedure satisfies every property and computes the same answer as the brute-force reference, and look for small inputs on which they would disagree. Any worked example you put in the plan must be copied exactly from the validated examples; never compute an expected output by hand. The specification can be incomplete; a gap in it is not by itself a reason to revise."
EXEC_CLAUSE = SPEC_CLAUSE + ' You are also given machine-checked evidence: an independent translator, who saw only the statement and this plan, rendered the plan literally as a naive Python program, and running that program against the brute-force reference, the properties or the public examples produced the discrepancy shown. The discrepancy is either a counterexample to the plan or a translation error; decide which by tracing the plan by hand on that input, and revise only if the plan itself is at fault.'

MODEL_PROMPT = """Translate the given algorithmic plan into one complete Python 3 program that reads the problem's input from standard input and prints the answer. The program is a naive executable model of the plan, used only to test the plan's logic against an independent checker on tiny inputs: implement the plan's procedure step by step, with its observations, rules, formulas, recurrences, base cases, tie-breaking and edge-case handling, but replace any data structure or optimisation by the simplest direct computation of the same values (plain loops and lists; it only has to run on inputs of size up to about 8). Do not correct, improve or complete the plan with your own solution of the problem: if a step is wrong, implement it as written; if a step is ambiguous or missing, choose the most literal reading and mark the place with a comment that starts with "# PLAN-GAP:". Keep it short. Reply with one Python code block and nothing else."""

REVIEW_PROMPTS = {
    'C-refined': REVIEW_BASE.replace('{E}\n', ''),
    'F5-spec': REVIEW_BASE.replace('{E}', SPEC_CLAUSE),
    'F5-exec': REVIEW_BASE.replace('{E}', EXEC_CLAUSE),
}
PROMPTS = {f'{arm}-v2': prompt for arm, prompt in REVIEW_PROMPTS.items()} | {MODEL_PROMPT_ID: MODEL_PROMPT}
PROMPT_SHA256 = {prompt_id: sha256_text(prompt) for prompt_id, prompt in PROMPTS.items()}


def _json_sha(value):
    return sha256_text(json.dumps(value, sort_keys=True))


def normalize_task_id(task_id):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', task_id):
        raise ValueError(f'invalid task ID {task_id!r}')
    return task_id if task_id.startswith('lcb-') else 'lcb-atcoder-' + task_id


def artifact_dir(study, task_id):
    return Path(study) / 'f5' / 'artifacts' / normalize_task_id(task_id)


def review_path(study, task_id, arm):
    arm = 'F5-exec' if arm == INTEGRATED_ARM else arm
    if arm not in F5_ARMS:
        raise ValueError(f'unknown F5 review arm {arm!r}')
    return artifact_dir(study, task_id) / f'{arm}.review.json'


def _default_plan(study, task_id):
    pilot = study / 'guidance' / 'pilot-plans-fg3' / f'{task_id}.plan-v1.api.json'
    fallback = c2_plans.plan_v1_path_for(study, task_id)
    return fallback if fallback.is_file() or not pilot.is_file() else pilot


def validated_examples(bank):
    cases = sorted((case for case in bank['small_cases']
                    if case.get('ref_output') is not None and len(case['input']) <= 300),
                   key=lambda case: (len(case['input']), case['input']))
    if len(cases) > 6:
        cases = [cases[round(i * (len(cases) - 1) / 5)] for i in range(6)]
    return '\n\n'.join(f"Example {i} input:\n{case['input']}\nExample {i} expected output:\n{case['ref_output']}"
                       for i, case in enumerate(cases, 1))


def messages_for(prompt_id, statement, plan, *, spec=None, examples='', evidence=None, cap=None):
    system = PROMPTS[prompt_id]
    if prompt_id != MODEL_PROMPT_ID:
        system = system.replace('{CAP}', str(cap))
    sections = ['Problem statement:', statement, 'Plan to review:', plan]
    if spec is not None:
        code = spec['module_code']
        if not code.endswith('\n'):
            code += '\n'
        sections += ['Executable specification - properties:', spec['properties_md'],
                     'Executable specification - module (validated locally):',
                     f'```python\n{code}```']
        if examples:
            sections += ['Validated examples (expected outputs computed by the brute-force reference):', examples]
    if evidence is not None:
        sections += ['Machine-checked discrepancy:', evidence]
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': '\n\n'.join(sections)}]


def _section(text, heading, *, rest=False):
    match = re.search(rf'^## {re.escape(heading)}[ \t]*$', text, re.MULTILINE)
    if match is None:
        return ''
    body = text[match.end():]
    if not rest:
        body = re.split(r'^## .+$', body, maxsplit=1, flags=re.MULTILINE)[0]
    return body.strip()


def plan_word_cap(plan):
    return min(1000, len(plan.split()) + 120)


def valid_revision(text, cap):
    headings = re.findall(r'^## (.*?)[ \t]*$', text, re.MULTILINE)
    steps = _section(text, 'Solution sketch')
    return (headings == ['Observations', 'Solution sketch'] and '```' not in text
            and len(text.split()) <= cap and bool(_section(text, 'Observations'))
            and bool(re.search(r'^\s*\d+[.)][ \t]+\S', steps, re.MULTILINE)))


def parse_review(raw, plan_v1, cap):
    text = raw.replace('\r\n', '\n')
    verdict = re.match(r'[A-Za-z]+\b', _section(text, 'Verdict'))
    verdict = verdict[0].upper() if verdict else None
    findings = _section(text, 'Findings')
    revised = _section(text, 'Revised plan', rest=True) if verdict == 'REVISE' else None
    if verdict == 'REVISE':
        status = 'revise' if valid_revision(revised, cap) else 'invalid_revision'
    else:
        status = 'keep' if verdict == 'KEEP' else 'unparseable'
    delivered = revised if status == 'revise' else plan_v1
    return {'status': status, 'verdict': verdict, 'findings': findings, 'revised_plan_text': revised,
            'revised_plan_sha256': sha256_text(revised) if revised is not None else None,
            'revised_words': len(revised.split()) if revised is not None else None,
            'delivered_plan_text': delivered, 'delivered_plan_sha256': sha256_text(delivered)}


def parse_model(raw):
    match = re.fullmatch(r'\s*```python[ \t]*\r?\n(.*?)^```[ \t]*\s*', raw, re.DOTALL | re.MULTILINE)
    if not match or raw.count('```') != 2 or not match[1].strip():
        raise ValueError('expected exactly one non-empty Python code block')
    return match[1]


def _clip(value, cap):
    if value is None:
        return '(unavailable)'
    return value if len(value) <= cap else value[:cap - 1] + '…'


def render_evidence(summary):
    public = summary['public_examples']
    lines = [f"Public examples passed: {public['passed']}/{public['total']}."]
    witness = summary.get('discrepancy')
    if witness:
        expected_name = 'Public expected output' if witness['source'] == 'public' else 'Brute-force reference output'
        header = f"Discrepancy: {witness['kind']} ({witness['source']}, reproduced: {summary['reproduced']})."
        if witness['kind'] == 'timeout':
            header += f" Time limit: {summary['case_time_limit_s']:g} s."
        lines[:0] = [header, 'Input:\n' + _clip(witness['input'], 600),
                     expected_name + ':\n' + _clip(witness.get('expected_output'), 350),
                     'Translated-plan output:\n' + _clip(witness.get('candidate_output'), 350)]
    gaps = '\n'.join(_clip(line, 100) for line in summary.get('plan_gaps', [])[:5])
    if gaps:
        lines += [gaps]
    if witness and witness.get('violations'):
        remaining = EVIDENCE_LIMIT - len('\n\n'.join(lines)) - 2
        violations = witness['violations']
        cap = max(1, (remaining + 1) // len(violations) - 1)
        properties = witness.get('properties', {})
        lines.insert(4, '\n'.join(_clip(f"{pid}: {properties.get(pid, '')} ({why})", cap)
                                  for pid, why in violations))
    return '\n\n'.join(lines)[:EVIDENCE_LIMIT]


# Preserve a digest of stdout before UTF-8 replacement or clipping in the frozen dispatcher. Retain
# partial stdout on timeout as well, so a repeated timeout must reproduce its actual output bytes.
_BYTE_DISPATCHER = ('import hashlib\n' + f3_gate._CANDIDATES_DISPATCHER.replace(
    "            if timed_out:\n                return 'timeout', b'', b''\n", '').replace(
    "('ok' if proc.returncode == 0 else 'error')", "('timeout' if timed_out else 'ok' if proc.returncode == 0 else 'error')"
).replace("'output_bytes': len(out),", "'output_bytes': len(out), 'output_sha256': hashlib.sha256(out).hexdigest(),"))


def _check_code(code, bank, public, model_input_sizes, docker_runner):
    source = code.encode('utf-8')
    limit = f3_gate.SMALL_TIMEOUT
    bank = bank if bank and bank.get('usable') else None
    raw_small = {}
    not_checkable = []
    runner = docker_runner if docker_runner is not None else f3_gate.d2.run_in_throwaway_docker

    def run_bytes(script, payload, **kwargs):
        if script == f3_gate._CANDIDATES_DISPATCHER:
            script = _BYTE_DISPATCHER
        return runner(script, payload, **kwargs)

    def run_small(script, payload, **kwargs):
        result = run_bytes(script, payload, **kwargs)
        if script != f3_gate._CANDIDATES_DISPATCHER:
            return result
        rows, = result
        filtered = []
        for case, row in zip(payload['cases'], rows, strict=True):
            inp = case['input']
            raw_small[inp] = row
            size = model_input_sizes.get(inp)
            if row['status'] == 'timeout' and (size is None or size > MODEL_SIZE_LIMIT):
                not_checkable.append({'input': inp, 'reason': 'timeout_outside_confirmed_model_size',
                                      'model_input_size': size})
                # F3 already leaves output=None ungraded. Keep the actual timeout in FG5 telemetry.
                row = row | {'status': 'ok', 'output': None}
            filtered.append(row)
        return [filtered]

    gate = f3_gate.gate_one(source, bank | {'stress_inputs': []} if bank is not None else None,
                           docker_runner=run_small)
    if gate['label'] == 'VERIFIER_ERROR':
        raise RuntimeError(f"F5 model gate failed: {gate['reason']}")
    witness = gate.get('witness')
    if witness and 'violations' in witness:
        witness = witness | {'violations': [list(pair) for pair in witness['violations']]}
    discrepancy = first_row = None
    if bank is not None and gate['label'] in f3_gate.TRIGGER_LABELS and witness:
        inp = witness['input']
        first_row = raw_small[inp]
        ref = next(c.get('ref_output') for c in bank['small_cases'] if c['input'] == inp)
        discrepancy = witness | {'source': 'small', 'expected_output': ref}

    examples = []
    rows, = f3_gate.run_candidates([source], [{'input': c['input'], 'timeout': limit} for c in public],
                                   docker_runner=run_bytes)
    for index, (case, row) in enumerate(zip(public, rows, strict=True), 1):
        out = row.get('output')
        kind = {'timeout': 'timeout', 'error': 'runtime_error'}.get(row['status'])
        if kind is None:
            kind = 'pass' if out is not None and outputs_match(out, case['output']) else 'wrong_answer'
        examples.append({'example': index, 'status': kind, 'output_sha256': row.get('output_sha256')})
        if bank is not None and discrepancy is None and kind in ('wrong_answer', 'runtime_error'):
            first_row = row
            discrepancy = {'source': 'public', 'example': index, 'kind': kind, 'input': case['input'],
                           'expected_output': case['output'], 'candidate_output': out}

    rerun = None
    reproduced = False
    if discrepancy:
        rows, = f3_gate.run_candidates([source], [{'input': discrepancy['input'], 'timeout': limit}],
                                       docker_runner=run_bytes)
        row, = rows
        rerun = {'status': row['status'], 'output_sha256': row.get('output_sha256')}
        first_sha = first_row.get('output_sha256')
        discrepancy['output_sha256'] = first_sha
        reproduced = bool(first_sha and first_sha == rerun['output_sha256'] and row['status'] == first_row['status'])
    gaps = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(code).readline):
            if token.type == tokenize.COMMENT and token.string.startswith('# PLAN-GAP:'):
                gaps.append(token.string)
    except (SyntaxError, tokenize.TokenError):
        pass  # The dispatcher still records the malformed program's actual exit status.
    return {'label': gate['label'], 'counts': gate['counts'], 'first_witness': discrepancy or witness,
            'discrepancy': discrepancy, 'reproduced': reproduced, 'rerun': rerun,
            'case_time_limit_s': limit, 'small_not_checkable': not_checkable, 'plan_gaps': gaps[:5],
            'public_examples': {'passed': sum(c['status'] == 'pass' for c in examples), 'total': len(public),
                                'results': examples, 'error': None}}


def validate_review_binding(record, *, task_id, arm, plan_sha, statement, plan_text):
    if (record.get('schema') != REVIEW_SCHEMA or record.get('task_id') != task_id
            or record.get('arm') != arm or record.get('plan_v1_sha256') != plan_sha
            or record.get('statement_sha256') != sha256_text(statement)
            or record.get('plan_v1_text_sha256') != sha256_text(plan_text)):
        raise ValueError('F5 review does not bind to this task, arm, statement and plan-v1')
    prompt_id = f'{arm}-v2'
    if record.get('prompt_id') != prompt_id or record.get('prompt_sha256') != PROMPT_SHA256[prompt_id]:
        raise ValueError('F5 review prompt binding mismatch')
    cap = plan_word_cap(plan_text)
    if record.get('cap_words') != cap:
        raise ValueError('F5 review word cap binding mismatch')
    delivered = record.get('delivered_plan_text')
    if not isinstance(delivered, str) or record.get('delivered_plan_sha256') != sha256_text(delivered):
        raise ValueError('F5 delivered plan text sha256 mismatch')
    status = record.get('status')
    if status == 'inherited':
        parent = record.get('inherited_arm')
        if (parent not in {'F5-spec': ('C-refined',), 'F5-exec': ('C-refined', 'F5-spec')}.get(arm, ())
                or not re.fullmatch(r'[0-9a-f]{64}', record.get('inherited_from') or '')):
            raise ValueError('invalid F5 inheritance binding')
        status = record.get('inherited_status')
    if status == 'revise':
        if (delivered != record.get('revised_plan_text') or sha256_text(delivered) != record.get('revised_plan_sha256')
                or not valid_revision(delivered, cap)):
            raise ValueError('invalid F5 revised plan or text sha256')
    elif status not in ('keep', 'api_error', 'invalid_revision', 'unparseable') or delivered != plan_text:
        raise ValueError('invalid F5 fallback delivery')


def load_revision(path, digest, *, task_id, arm, plan_sha, statement, plan_text):
    data = Path(path).read_bytes()
    if sha256_bytes(data) != digest:
        raise ValueError('F5 review artifact sha256 mismatch')
    record = json.loads(data)
    validate_review_binding(record, task_id=task_id, arm=arm, plan_sha=plan_sha,
                            statement=statement, plan_text=plan_text)
    text = record['delivered_plan_text']
    if text == plan_text or not text.strip():
        raise ValueError('F5 runner requires a changed delivered plan')
    return text, record


class PlanReview:
    """One task's authoring/check artifacts, shared by every local seed."""

    def __init__(self, task_id, *, study=STUDY_ROOT, plan_path=None, model_input_sizes=None,
                 transport=None, docker_runner=None, ledger_path=None):
        self.task_id = normalize_task_id(task_id)
        self.study = Path(study)
        self.directory = artifact_dir(self.study, self.task_id)
        self.model_path = self.directory / 'model.json'
        self.check_path = self.directory / 'check.json'
        self.public_path = self.study / 'bundles' / self.task_id / 'public_tests.json'
        self.plan_path = Path(plan_path) if plan_path else _default_plan(self.study, self.task_id)
        self.statement = load_statement(self.study, self.task_id)
        generated, raw = guidance.load_for_run(self.plan_path, self.statement)
        if raw.get('kind') != 'plan' or raw.get('task_id') != self.task_id or raw.get('prompt_id') != 'plan-v1':
            raise ValueError('plan artifact does not match this task / plan-v1')
        self.plan = generated['text']
        self.cap = plan_word_cap(self.plan)
        self.binding = {'task_id': self.task_id, 'plan_v1_path': str(self.plan_path),
                        'plan_v1_sha256': sha256_file(self.plan_path), 'plan_v1_text_sha256': sha256_text(self.plan),
                        'statement_sha256': sha256_text(self.statement)}
        self.sizes = dict(model_input_sizes or {})
        if any(type(size) is not int or size < 0 for size in self.sizes.values()):
            raise ValueError('model_input_sizes must map exact stdin strings to non-negative integer sizes')
        self.docker_runner = docker_runner
        self.api_options = {'transport': transport, 'ledger_path': ledger_path or ledger_fg.CANONICAL_LEDGER,
                            'allow_noncanonical': transport is not None and ledger_path is not None}

    @contextmanager
    def _locked(self):
        # An interrupted process leaves the lock for operator inspection before any request can be repeated.
        self.directory.mkdir(parents=True, exist_ok=True)
        lock = self.directory / 'authoring.lock'
        with lock.open('x', encoding='utf-8') as stream:
            stream.write(f'{os.getpid()}\n')
        try:
            yield
        finally:
            lock.unlink()

    def _base(self, schema, prompt_id):
        return self.binding | {'schema': schema, 'prompt_id': prompt_id, 'prompt_sha256': PROMPT_SHA256[prompt_id],
                               'created_utc': utc_now(), 'messages_sha256': None, 'raw_response': None,
                               'usage': None, 'cost_usd': 0.0, 'request_id': None}

    def _verify_plan(self, record):
        if any(record.get(key) != self.binding[key] for key in self.binding if key != 'plan_v1_path'):
            raise ValueError('cached F5 artifact is bound to different task inputs')

    def _load_model(self):
        if not self.model_path.is_file():
            raise ValueError(f'{self.task_id} requires model.json; run the model command first')
        record = read_json(self.model_path)
        self._verify_plan(record)
        if (record.get('schema') != 'f5-model-v1' or record.get('prompt_id') != MODEL_PROMPT_ID
                or record.get('prompt_sha256') != PROMPT_SHA256[MODEL_PROMPT_ID]):
            raise ValueError('invalid F5 model artifact')
        if record['status'] == 'ok' and record.get('model_sha256') != sha256_text(record['code']):
            raise ValueError('F5 model code sha256 mismatch')
        return record

    def _load_review(self, arm):
        path = review_path(self.study, self.task_id, arm)
        if not path.is_file():
            raise ValueError(f'{self.task_id} requires the {arm} decision before inheriting it')
        data = path.read_bytes()
        record = json.loads(data)
        validate_review_binding(record, task_id=self.task_id, arm=arm, plan_sha=self.binding['plan_v1_sha256'],
                                statement=self.statement, plan_text=self.plan)
        if record['status'] == 'inherited':
            parent, digest = self._load_review(record['inherited_arm'])
            if (record['inherited_from'] != digest or record['inherited_status'] != parent['status']
                    or record['delivered_plan_text'] != parent['delivered_plan_text']):
                raise ValueError('F5 inherited decision no longer matches its parent artifact')
        return record, sha256_bytes(data)

    def _request(self, *, base, kind, messages, effort, prior):
        _require_profile(self.api_options['transport'])
        history = [] if prior is None else [{key: prior.get(key) for key in (
            'attempt', 'status', 'error', 'usage', 'cost_usd', 'request_id', 'f5_call_id', 'refused_before_send',
            'created_utc', 'messages_sha256')}]
        record = base | {'attempt': len(history) + 1, 'prior_attempts': history,
                         'messages_sha256': _json_sha(messages), 'system_message_sha256': sha256_text(messages[0]['content']),
                         'f5_call_id': uuid4().hex}
        entry = {key: record[key] for key in ('task_id', 'prompt_id', 'prompt_sha256', 'statement_sha256',
                                              'messages_sha256', 'attempt', 'f5_call_id')}
        try:
            reply = ledger_fg.api_chat(messages=messages, entry=entry | {'kind': kind, 'purpose': kind},
                                       effort=effort, max_completion_tokens=6000, **self.api_options)
        except Exception as exc:
            return record | {'status': 'api_error', 'error': f'{type(exc).__name__}: {exc}',
                             'refused_before_send': isinstance(exc, ledger_fg.LedgerRefusal)}
        return record | {'raw_response': reply['text'], 'usage': reply['usage'], 'cost_usd': reply['cost_usd'],
                         'request_id': reply['request_id']}

    def author_model(self, *, retry_failed=False):
        with self._locked():
            prior = self._load_model() if self.model_path.is_file() else None
            if _use_cached(prior, retry_failed):
                return prior
            result = self._request(base=self._base('f5-model-v1', MODEL_PROMPT_ID) | {'code': None, 'model_sha256': None},
                                   kind='f5-model', messages=messages_for(MODEL_PROMPT_ID, self.statement, self.plan),
                                   effort='low', prior=prior)
            if result.get('status') != 'api_error':
                try:
                    code = parse_model(result['raw_response'])
                    result.update(status='ok', code=code, model_sha256=sha256_text(code))
                except ValueError as exc:
                    result.update(status='unparseable', error=str(exc))
            write_json(self.model_path, result)
            return result

    def _resolve_spec(self, *, dry_run=False, retry_failed=False):
        if not dry_run:
            _require_profile(self.api_options['transport'])
        failures = self.study / 'f3' / 'specs' / 'bundles'
        prior_failures = len(list(failures.glob(f'{self.task_id}.f3.fail*.json')))
        max_attempts = 2 if retry_failed and prior_failures == 1 else 1
        lazy = f3_specs.F3LazySpec(task_id=self.task_id, statement=self.statement,
                                   task_bundle_dir=self.public_path.parent, spec_dir=self.study / 'f3' / 'specs',
                                   allow_author=not dry_run, max_author_attempts=max_attempts, docker_runner=self.docker_runner,
                                   **self.api_options)
        path = lazy.bundle_dir / f'{self.task_id}.f3.bundle.json'
        if dry_run:
            bank = None
            if lazy.bank_path.is_file():
                bank = f3_specs.load_f3_bank(lazy.bank_path, task_id=self.task_id, statement=self.statement)
                status = 'cached_bank'
            elif path.is_file():
                status = 'requires_admission'
            elif prior_failures >= max_attempts:
                status = 'author_failed_previously'
            else:
                status = 'requires_authoring'
            telemetry = {'new_cost_usd': 0.0, 'status': status}
        else:
            bank, telemetry = lazy.resolve()
            telemetry['new_cost_usd'] = telemetry['cost_usd']
        if not dry_run and telemetry.get('status') == 'error':
            raise RuntimeError(f"F5 spec resolution failed: {telemetry['error']}")
        if not path.is_file():
            return None, None, telemetry
        data = path.read_bytes()
        bundle = f3_specs.verify_f3_bundle(json.loads(data), task_id=self.task_id, statement=self.statement)
        telemetry.update(bundle_sha256=sha256_bytes(data), bundle_cost_usd=bundle.get('cost_usd'),
                         bundle_request_id=bundle.get('request_id'))
        if not bank or not bank.get('usable'):
            return None, None, telemetry
        if (bundle['source_prompt_id'] != f3_specs.F3_SPEC_PROMPT_ID
                or bank.get('source_prompt_id') != f3_specs.F3_SPEC_PROMPT_ID
                or bank.get('bundle_module_sha256') != bundle['module_sha256']
                or bank.get('bundle_properties_sha256') != bundle['properties_sha256']):
            raise ValueError('F5 spec bundle does not match the admitted F3-spec-v1 bank')
        telemetry['bank_sha256'] = bank['bank_sha256']
        # The frozen review prompt presents the whole bundle as validated. F3 may keep a partially
        # admitted bank for its own gate, even when one of the artifacts the reviewer sees was quarantined.
        if bank['reference_status'] != 'admitted' or bank['admitted_properties'] != bank['declared_properties']:
            return None, None, telemetry | {'status': 'partially_admitted'}
        return bundle, bank, telemetry

    def _check_binding(self, model, bank):
        return self.binding | {'schema': 'f5-check-v1', 'model_sha256': model['model_sha256'],
                               'model_status': model['status'], 'bank_sha256': bank['bank_sha256'] if bank else None,
                               'public_tests_sha256': sha256_file(self.public_path), 'model_input_sizes': self.sizes}

    def _cached_check(self, binding):
        if not self.check_path.is_file():
            return None
        record = read_json(self.check_path)
        if any(record.get(key) != value for key, value in binding.items() if key != 'plan_v1_path'):
            return None
        if (_json_sha(record['summary']) != record['summary_sha256']
                or sha256_text(record['evidence_text']) != record['evidence_sha256']
                or render_evidence(record['summary']) != record['evidence_text']):
            raise ValueError('F5 check summary or evidence sha256 mismatch')
        return record

    def _check(self, model, bank, spec_info):
        binding = self._check_binding(model, bank)
        cached = self._cached_check(binding)
        if cached is not None:
            if spec_info.get('author_attempts'):
                cached['spec'] = spec_info
                write_json(self.check_path, cached)
            return cached
        public = read_json(self.public_path)
        if model['status'] == 'ok':
            summary = _check_code(model['code'], bank, public, self.sizes, self.docker_runner)
        else:
            summary = {'label': 'NO_MODEL', 'counts': {}, 'first_witness': None, 'discrepancy': None,
                       'reproduced': False, 'plan_gaps': [], 'public_examples': {'passed': 0, 'total': len(public),
                                                                                 'results': [], 'error': 'no_model'}}
        evidence = render_evidence(summary)
        record = binding | {'summary': summary, 'summary_sha256': _json_sha(summary), 'evidence_text': evidence,
                            'evidence_sha256': sha256_text(evidence), 'spec': spec_info}
        write_json(self.check_path, record)
        return record

    def check_model(self, *, retry_failed=False):
        with self._locked():
            model = self._load_model()
            _, bank, spec_info = self._resolve_spec(retry_failed=retry_failed)
            return self._check(model, bank, spec_info)

    def review(self, arm, *, retry_failed=False):
        if arm not in F5_ARMS:
            raise ValueError(f'unknown F5 review arm {arm!r}')
        path = review_path(self.study, self.task_id, arm)
        with self._locked():
            prior = self._load_review(arm)[0] if path.is_file() else None
            if _use_cached(prior, retry_failed):
                return prior
            prompt_id = f'{arm}-v2'
            base = self._base(REVIEW_SCHEMA, prompt_id) | parse_review('', self.plan, self.cap)
            base |= {'arm': arm, 'cap_words': self.cap, 'spec_bundle_sha256': None,
                     'validated_examples_sha256': None}
            bundle = evidence = parent = None
            examples = ''
            if arm != 'C-refined':
                if arm == 'F5-exec':
                    spec_review, _ = self._load_review('F5-spec')
                bundle, bank, spec_info = self._resolve_spec(retry_failed=retry_failed and arm == 'F5-spec')
                base.update(spec=spec_info, spec_bundle_sha256=spec_info.get('bundle_sha256') if bundle else None)
                if bank is None:
                    parent = 'C-refined'
                else:
                    examples = validated_examples(bank)
                    base['validated_examples_sha256'] = sha256_text(examples) if examples else None
                if arm == 'F5-exec':
                    if (spec_review['spec_bundle_sha256'] != base['spec_bundle_sha256']
                            or spec_review['validated_examples_sha256'] != base['validated_examples_sha256']
                            or (bank is not None and spec_review['spec']['bank_sha256'] != bank['bank_sha256'])):
                        raise ValueError('F5-exec requires the same admitted spec bank and examples as F5-spec')
                    model = self._load_model() if bank is not None or self.model_path.is_file() else None
                    base.update(model_sha256=model['model_sha256'] if model else None, evidence_sha256=None,
                                model_cost_usd=model['cost_usd'] if model else 0.0,
                                model_request_id=model['request_id'] if model else None)
                    if bank is not None:
                        checked = self._check(model, bank, spec_info)
                        summary = checked['summary']
                        discrepancy = summary['discrepancy']
                        base.update(evidence_sha256=checked['evidence_sha256'], reproduced=summary['reproduced'],
                                    check_label=summary['label'],
                                    discrepancy_label=(discrepancy['kind'] if discrepancy else None))
                        if checked['summary']['reproduced']:
                            evidence = checked['evidence_text']
                        else:
                            parent = 'F5-spec'
            if parent:
                inherited, digest = self._load_review(parent)
                fields = ('verdict', 'findings', 'revised_plan_text', 'revised_plan_sha256', 'revised_words',
                          'delivered_plan_text', 'delivered_plan_sha256')
                decision = {key: inherited[key] for key in fields}
                result = base | decision | {'status': 'inherited', 'inherited_from': digest,
                                             'inherited_arm': parent, 'inherited_status': inherited['status']}
            else:
                kind = f'f5-review-{arm}'
                messages = messages_for(prompt_id, self.statement, self.plan, spec=bundle, examples=examples,
                                        evidence=evidence, cap=self.cap)
                result = self._request(base=base, kind=kind, messages=messages, effort='medium', prior=prior)
                if result['status'] != 'api_error':
                    result |= parse_review(result['raw_response'], self.plan, self.cap)
            write_json(path, result)
            return result

    def preview(self, command, arms, *, retry_failed=False):
        """Report only packets that can be built exactly from existing inputs, with no writes or execution."""
        if command == 'model':
            return [_preview_packet(MODEL_PROMPT_ID, messages_for(MODEL_PROMPT_ID, self.statement, self.plan))]
        bundle = bank = None
        spec_info = {}
        if command == 'check' or any(arm != 'C-refined' for arm in arms):
            bundle, bank, spec_info = self._resolve_spec(dry_run=True, retry_failed=retry_failed)
        if command == 'check':
            previews = [{'path': str(self.check_path), 'model_exists': self.model_path.is_file(),
                         'admitted_bank': bank is not None, 'spec': spec_info}]
        else:
            previews = []
        if spec_info.get('status') == 'requires_authoring':
            pid = f3_specs.F3_SPEC_PROMPT_ID
            previews.append(_preview_packet(pid, f3_specs.spec_messages(self.statement),
                                            prompt_sha=f3_specs.SPEC_PROMPT_SHA256[pid]))
        if command == 'check':
            return previews
        for arm in arms:
            evidence = None
            if arm != 'C-refined' and bank is None:
                unresolved = spec_info.get('status') in ('requires_authoring', 'requires_admission')
                previews.append({'arm': arm, 'status': 'requires_spec_resolution' if unresolved else 'inherited',
                                 'inherited_arm': None if unresolved else 'C-refined', 'spec': spec_info})
                continue
            if arm == 'F5-exec':
                model = self._load_model() if self.model_path.is_file() else None
                checked = self._cached_check(self._check_binding(model, bank)) if model else None
                if not checked or not checked['summary']['reproduced']:
                    previews.append({'arm': arm, 'status': 'inherited' if checked else 'requires_model_check',
                                     'inherited_arm': 'F5-spec' if checked else None})
                    continue
                evidence = checked['evidence_text']
            prompt_id = f'{arm}-v2'
            examples = validated_examples(bank) if arm != 'C-refined' else ''
            previews.append(_preview_packet(prompt_id, messages_for(prompt_id, self.statement, self.plan,
                                              spec=bundle if arm != 'C-refined' else None, examples=examples,
                                              evidence=evidence, cap=self.cap))
                            | {'validated_examples_sha256': sha256_text(examples) if examples else None})
        return previews


def _require_profile(transport=None):
    if transport is None and ledger_fg.PROFILE != 'fg3':
        raise ValueError('set CSC2108_LEDGER_PROFILE=fg3')


def _use_cached(prior, retry_failed):
    return prior is not None and not (retry_failed and prior.get('status') == 'api_error' and prior['attempt'] == 1)


def _preview_packet(prompt_id, messages, *, prompt_sha=None):
    return {'prompt_id': prompt_id, 'prompt_sha256': prompt_sha or PROMPT_SHA256[prompt_id],
            'messages_sha256': _json_sha(messages),
            'message_chars': [len(m['content']) for m in messages],
            'message_sha256': [sha256_text(m['content']) for m in messages], 'messages': messages}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('model', 'check', 'review', 'status'))
    tasks = parser.add_mutually_exclusive_group(required=True)
    tasks.add_argument('--tasks', nargs='+')
    tasks.add_argument('--cohort')
    parser.add_argument('--study', type=Path, default=STUDY_ROOT)
    parser.add_argument('--arms', nargs='+', choices=F5_ARMS, default=F5_ARMS)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--retry-failed', action='store_true')
    args = parser.parse_args(argv)
    if not args.dry_run and ledger_fg.PROFILE != 'fg3':
        parser.error('set CSC2108_LEDGER_PROFILE=fg3 or use --dry-run')
    selected = read_json(args.cohort)['tasks'] if args.cohort else [{'task_id': t} for t in args.tasks]
    arms = [arm for arm in F5_ARMS if arm in args.arms]
    if args.command == 'status':
        print('task\tartifact\tstatus\tverdict\tcost_usd\tspec_new_usd\tspec_bundle_usd')
    for task in selected:
        tid = normalize_task_id(task['task_id'])
        if args.command == 'status':
            directory = artifact_dir(args.study, tid)
            paths = [('model', directory / 'model.json'), ('check', directory / 'check.json')]
            paths += [(arm, review_path(args.study, tid, arm)) for arm in arms]
            for name, path in paths:
                record = read_json(path) if path.is_file() else {}
                spec = record.get('spec') or {}
                status = record.get('status') or (record.get('summary') or {}).get('label') or 'missing'
                print(tid, name, status, record.get('verdict') or '-',
                      record.get('cost_usd'), spec.get('new_cost_usd'), spec.get('bundle_cost_usd'), sep='\t')
            continue
        run = PlanReview(tid, study=args.study, plan_path=task.get('plan'), model_input_sizes=task.get('model_input_sizes'))
        if args.dry_run:
            for packet in run.preview(args.command, arms, retry_failed=args.retry_failed):
                print(json.dumps({'task_id': tid} | packet, ensure_ascii=False))
        elif args.command == 'model':
            record = run.author_model(retry_failed=args.retry_failed)
            print(tid, record['status'], record['cost_usd'], run.model_path)
        elif args.command == 'check':
            record = run.check_model(retry_failed=args.retry_failed)
            print(tid, record['summary']['label'], 'reproduced=' + str(record['summary']['reproduced']),
                  'spec=' + record['spec']['status'], run.check_path)
        else:
            for arm in arms:
                record = run.review(arm, retry_failed=args.retry_failed)
                print(tid, arm, record['status'], record['cost_usd'], review_path(args.study, tid, arm))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
