"""Condition F3 gate: run admitted statement-only checks on public-passing candidates and classify the outcome.

Labels (exactly one per gate run):

* ``VERIFIED_PROPERTY_VIOLATION`` - an admitted ``POST-k`` rejects the candidate's output on a validated input, or
  the candidate crashes / hangs on a validated *tiny* input (implicit property ``POST-EXIT``: a correct program exits
  normally and prints an answer on every valid input).
* ``BOUNDED_ORACLE_MISMATCH`` - the admitted brute-force reference disagrees with the candidate on a validated tiny
  input (and no admitted property fired on that input).
* ``STRESS_FAILURE`` - timeout or crash on a validated maximum-size stress input only (kept separate: timing is
  environment-sensitive and the stress inputs are not minimal witnesses).
* ``VERIFIER_ERROR`` - the sandbox failed, or an admitted check raised on the candidate output (inconclusive).
* ``NO_ADMITTED_CHECKS`` - no usable bank (authoring/compile failed, validator quarantined, nothing admitted).
* ``PASS`` - every admitted check held on every input. Finite checks are never a proof of correctness.

Only ``VERIFIED_PROPERTY_VIOLATION`` and ``BOUNDED_ORACLE_MISMATCH`` trigger a frontier review by default
(``stress_policy='record'``); ``stress_policy='trigger'`` is a separately labelled variant.

The witness is the smallest failing validated input (inputs are sorted by length).  No hidden data is used.
"""

from __future__ import annotations

import base64
import json
import time

from enhanced_de import d2_contract as d2
from guided_agent.checkers import outputs_match
from guided_agent.common import sha256_bytes

from . import f3_specs

LABELS = ('VERIFIED_PROPERTY_VIOLATION', 'BOUNDED_ORACLE_MISMATCH', 'STRESS_FAILURE', 'VERIFIER_ERROR',
          'NO_ADMITTED_CHECKS', 'PASS')
TRIGGER_LABELS = frozenset({'VERIFIED_PROPERTY_VIOLATION', 'BOUNDED_ORACLE_MISMATCH'})
STRESS_POLICIES = ('record', 'trigger')
EXIT_PROPERTY_ID = 'POST-EXIT'
EXIT_PROPERTY_TEXT = 'The program exits normally and prints an answer on every valid input (implicit).'
DEFAULT_JUDGE_TIME_LIMIT = 6.0
TLE_MARGIN = 1.15
SMALL_TIMEOUT = 6.0
MAX_OUTPUT_KEEP = 4000

# Trusted dispatcher: runs several candidate sources on several inputs, one fresh temp dir per run.
_CANDIDATES_DISPATCHER = d2._CONTAINER_SUPPORT + r'''
import base64
import time
from pathlib import Path

req = json.load(sys.stdin)
sources = [base64.b64decode(s, validate=True) for s in req['sources_b64']]
response = []
for source in sources:
    rows = []
    for case in req['cases']:
        with tempfile.TemporaryDirectory(dir='/tmp') as work:
            path = Path(work) / 'solution.py'
            path.write_bytes(source)
            t0 = time.monotonic()
            status, out, err = capture([sys.executable, '-I', str(path)], case['input'].encode(),
                                       case['timeout'], cwd=work)
            elapsed = time.monotonic() - t0
        keep = case.get('keep', 4000)
        rows.append({'status': status, 'elapsed': round(elapsed, 3),
                     'output': out.decode('utf-8', 'replace') if len(out) <= keep * 50 else None,
                     'output_bytes': len(out), 'stderr': err.decode('utf-8', 'replace')[-600:]})
    response.append(rows)
json.dump(response, sys.stdout)
'''


def run_candidates(sources: list[bytes], cases: list[dict], *, docker_runner=None) -> list[list[dict]]:
    """Execute every source on every ``{'input', 'timeout'}`` case in ONE throwaway container."""
    runner = docker_runner if docker_runner is not None else d2.run_in_throwaway_docker
    budget = 30.0 + len(sources) * sum(float(c['timeout']) + 0.3 for c in cases)
    res = runner(_CANDIDATES_DISPATCHER, {'sources_b64': [base64.b64encode(s).decode() for s in sources],
                                          'cases': cases}, timeout=budget, memory='1g')
    if not isinstance(res, list) or len(res) != len(sources) or any(
            not isinstance(r, list) or len(r) != len(cases) for r in res):
        raise d2.D2SandboxError('F3 candidate dispatcher returned an invalid batch')
    return res


def _clip(text: str | None, cap: int = MAX_OUTPUT_KEEP) -> str | None:
    if text is None:
        return None
    return text if len(text) <= cap else text[:cap] + f'\n[... truncated, {len(text)} chars ...]'


def no_checks_result(reason: str, *, seconds: float = 0.0) -> dict:
    return {'label': 'NO_ADMITTED_CHECKS', 'triggering': False, 'reason': reason, 'witness': None,
            'counts': {}, 'seconds': round(seconds, 3)}


def gate_batch(sources: list[bytes], bank: dict | None, *, judge_time_limit_s: float = DEFAULT_JUDGE_TIME_LIMIT,
               stress_policy: str = 'record', include_public: list[dict] | None = None, docker_runner=None) -> list[dict]:
    """Run the F3 gate for several candidate sources sharing one bank (2 containers total).

    ``include_public`` (offline evaluation only) adds the public examples to the candidate run so the evaluator can
    confirm each candidate is public-passing; it never influences the label.
    """
    if stress_policy not in STRESS_POLICIES:
        raise ValueError(f'unknown stress_policy {stress_policy!r}')
    started = time.monotonic()
    if not sources:
        return []
    if bank is None or not bank.get('usable'):
        reason = 'no_bank' if bank is None else 'bank_not_usable'
        return [no_checks_result(reason) | {'candidate_sha256': sha256_bytes(s)} for s in sources]

    small = list(bank.get('small_cases') or [])
    stress = list(bank.get('stress_inputs') or [])
    admitted = dict(bank.get('admitted_properties') or {})
    small_t = max(SMALL_TIMEOUT, float(judge_time_limit_s))
    stress_t = round(float(judge_time_limit_s) * TLE_MARGIN, 3)
    cases = [{'input': c['input'], 'timeout': small_t} for c in small]
    cases += [{'input': s, 'timeout': stress_t, 'keep': 400} for s in stress]
    pub = list(include_public or [])
    cases += [{'input': c['input'], 'timeout': small_t} for c in pub]

    try:
        runs = run_candidates(sources, cases, docker_runner=docker_runner)
    except Exception as exc:
        secs = time.monotonic() - started
        return [{'label': 'VERIFIER_ERROR', 'triggering': False, 'reason': f'candidate_sandbox: {exc}'[:300],
                 'witness': None, 'counts': {}, 'seconds': round(secs, 3), 'candidate_sha256': sha256_bytes(s)}
                for s in sources]

    # One module container for every admitted property call over all (input, candidate output) pairs.
    calls, call_index = [], []
    if admitted:
        for si, rows in enumerate(runs):
            for ci, row in enumerate(rows[:len(small) + len(stress)]):
                if row['status'] == 'ok' and row.get('output') is not None:
                    inp = small[ci]['input'] if ci < len(small) else stress[ci - len(small)]
                    t = f3_specs.PER_CALL_TIMEOUT if ci < len(small) else f3_specs.STRESS_CALL_TIMEOUT
                    calls.append({'f': 'check_postconditions', 'a': [inp, row['output']], 't': t})
                    call_index.append((si, ci))
    checks: dict[tuple[int, int], dict] = {}
    module_error = None
    if calls:
        try:
            outs = f3_specs.run_module_calls(bank['module_code'], calls, docker_runner=docker_runner)
            checks = dict(zip(call_index, outs))
        except Exception as exc:
            module_error = f'module_sandbox: {exc}'[:300]

    elapsed_total = time.monotonic() - started
    results = []
    for si, rows in enumerate(runs):
        res = classify(rows=rows, small=small, stress=stress, admitted=admitted, checks={ci: o for (s2, ci), o in
                                                                                         checks.items() if s2 == si},
                       module_error=module_error if admitted else None, stress_policy=stress_policy)
        res['candidate_sha256'] = sha256_bytes(sources[si])
        res['seconds'] = round(elapsed_total / len(sources), 3)
        if pub:
            prow = rows[len(small) + len(stress):]
            res['public_local'] = {
                'cases': len(pub),
                'passed': sum(r['status'] == 'ok' and r.get('output') is not None
                              and outputs_match(r['output'], c['output']) for r, c in zip(prow, pub)),
            }
        results.append(res)
    return results


def classify(*, rows, small, stress, admitted, checks, module_error, stress_policy='record') -> dict:
    """Pure classification of one candidate's runs + check outcomes (unit-testable without Docker)."""
    counts = {'small_ran': 0, 'stress_ran': 0, 'post_fail': 0, 'oracle_mismatch': 0, 'oracle_checked': 0,
              'exit_fail': 0, 'stress_tle': 0, 'stress_re': 0, 'check_error': 0, 'unadmitted_ids': 0}
    small_fail = None  # first failing small input (smallest, inputs are sorted)
    stress_fail = None
    stress_post = None
    for ci, row in enumerate(rows[:len(small) + len(stress)]):
        is_small = ci < len(small)
        inp = small[ci]['input'] if is_small else stress[ci - len(small)]
        counts['small_ran' if is_small else 'stress_ran'] += 1
        if row['status'] != 'ok':
            kind = 'timeout' if row['status'] == 'timeout' else 'runtime_error'
            if is_small:
                counts['exit_fail'] += 1
                if small_fail is None:
                    ref = small[ci].get('ref_output')
                    small_fail = {'input': inp, 'kind': kind, 'candidate_output': _clip(row.get('output')),
                                  'stderr_tail': (row.get('stderr') or '')[-400:], 'expected_output': ref,
                                  'violations': [(EXIT_PROPERTY_ID, f'program {kind.replace("_", " ")} on this input')]}
            else:
                counts['stress_tle' if kind == 'timeout' else 'stress_re'] += 1
                if stress_fail is None:
                    stress_fail = {'input_bytes': len(inp), 'input_head': inp[:300], 'kind': kind,
                                   'elapsed': row.get('elapsed'), 'stderr_tail': (row.get('stderr') or '')[-400:]}
            continue
        out = row.get('output')
        viols = []
        if admitted and out is not None:
            o = checks.get(ci)
            parsed = f3_specs.post_violations(o) if o is not None else None
            if o is not None and parsed is None:
                counts['check_error'] += 1
            for pid, why in parsed or []:
                if pid in admitted:
                    viols.append((pid, why))
                else:
                    counts['unadmitted_ids'] += 1
        ref = small[ci].get('ref_output') if is_small else None
        mismatch = False
        if ref is not None and out is not None:
            counts['oracle_checked'] += 1
            mismatch = not outputs_match(out, ref)
            counts['oracle_mismatch'] += int(mismatch)
        if viols:
            counts['post_fail'] += 1
        if is_small and (viols or mismatch) and small_fail is None:
            small_fail = {'input': inp, 'kind': 'property' if viols else 'oracle_mismatch',
                          'candidate_output': _clip(out), 'expected_output': ref if mismatch else None,
                          'violations': viols}
        if not is_small and viols and stress_post is None:
            stress_post = {'input_bytes': len(inp), 'input_head': inp[:300], 'kind': 'property',
                           'candidate_output': _clip(out, 300), 'violations': viols}

    def with_props(w):
        if w is None:
            return None
        w = dict(w)
        w['properties'] = {pid: (EXIT_PROPERTY_TEXT if pid == EXIT_PROPERTY_ID else admitted.get(pid, ''))
                           for pid, _ in w.get('violations') or []}
        return w

    if small_fail is not None:
        # property violation or crash/hang on a validated tiny input (POST-EXIT) -> verified property violation;
        # reference disagreement with no property firing -> bounded oracle mismatch.
        label = 'BOUNDED_ORACLE_MISMATCH' if small_fail['kind'] == 'oracle_mismatch' else 'VERIFIED_PROPERTY_VIOLATION'
        witness = with_props(small_fail)
        reason = small_fail['kind']
    elif stress_post is not None:
        label, witness, reason = 'VERIFIED_PROPERTY_VIOLATION', with_props(stress_post), 'property_on_stress_input'
    elif stress_fail is not None:
        label, witness, reason = 'STRESS_FAILURE', stress_fail, stress_fail['kind']
    elif module_error or counts['check_error']:
        label, witness, reason = 'VERIFIER_ERROR', None, module_error or 'check_raised_on_candidate_output'
    else:
        label, witness, reason = 'PASS', None, 'all_admitted_checks_held'
    triggering = label in TRIGGER_LABELS or (label == 'STRESS_FAILURE' and stress_policy == 'trigger')
    return {'label': label, 'triggering': triggering, 'reason': reason, 'witness': witness, 'counts': counts,
            'stress_failure': stress_fail, 'stress_policy': stress_policy}


def gate_one(source: bytes, bank: dict | None, **kwargs) -> dict:
    return gate_batch([source], bank, **kwargs)[0]


def witness_files(result: dict) -> dict[str, bytes]:
    """Workspace files for the local agent (witness input only; tiny inputs only)."""
    w = (result or {}).get('witness') or {}
    inp = w.get('input')
    if isinstance(inp, str) and len(inp) <= f3_specs.SMALL_INPUT_LIMIT:
        return {'f3_witness.in': inp.encode('utf-8')}
    return {}


def summarize(result: dict) -> dict:
    """Compact, hash-free JSON-safe summary for records."""
    keep = ('label', 'triggering', 'reason', 'counts', 'seconds', 'candidate_sha256', 'stress_policy')
    out = {k: result.get(k) for k in keep}
    w = result.get('witness') or {}
    if w:
        out['witness'] = {'kind': w.get('kind'), 'violations': w.get('violations'),
                          'input_chars': len(w.get('input') or '') if w.get('input') else w.get('input_bytes'),
                          'has_expected': w.get('expected_output') is not None}
    return json.loads(json.dumps(out, default=str))
