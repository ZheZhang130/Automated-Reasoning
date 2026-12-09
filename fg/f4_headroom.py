"""FG4 headroom: where could PROACTIVE F3 spec feedback act in recorded live-C runs? (offline; no GPU, no API)

For every recorded live-C run on a task that has an admitted ``F3-spec-v1`` bundle, this module

1. reconstructs the bytes of every candidate the agent public-tested (``attempts.jsonl``), in order, from the
   heredoc writes in the agent's commands (plus ``submission.py`` / the agent dir's ``solution.py``), verifying
   each reconstruction by sha256 against the recorded ``source_sha256`` and the judge's ``code_sha256``;
2. runs the F3 gate (``stress_policy='trigger'``, the FG4 reference configuration) on every distinct candidate and
   on the final submission, recording the label, every component that fired (admitted POST ids, implicit
   POST-EXIT on tiny inputs, bounded-oracle mismatches, stress TLE/RE) and execution time;
3. joins hidden outcomes of the FINAL submission only, strictly as research labels, and reports reach, earliness,
   redundancy with public tests and safety/noise.

Nothing here reaches a model.  Hidden verdicts never influence a gate input or label.

Usage::

    python -m fg.f4_headroom run [--out DIR] [--workers 4]        # reconstruct + gate (Docker) + report
    python -m fg.f4_headroom reconstruct                          # coverage only (no Docker)
    python -m fg.f4_headroom report [--out DIR]                   # re-render from DIR/headroom.json
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from guided_agent.common import sha256_bytes, utc_now, write_json

from . import f3_gate
from . import f3_specs
from .f3_offline import ROOT, F3_DIR, task_meta

BATCHES = (('fg', 'fg-study', 'census'), ('fg', 'fg-study', 'census2'), ('fg', 'fg-study', 'census3'),
           ('fg2', 'fg2-study', 'pc'), ('fg3', 'fg3-study', 'cen3'), ('fg3', 'fg3-study', 'pilot-c'),
           ('fg3', 'fg3-study', 'det4'))
BUNDLE_DIR = F3_DIR / 'specs' / 'bundles'
BANK_SOURCES = ((F3_DIR / 'specs' / 'banks', '{task}.f3.bank.json'),
                (F3_DIR / 'offline-f3-low' / 'banks', '{task}.F3-spec-v1.bank.json'))
DEFAULT_OUT = F3_DIR.parent / 'f4' / 'headroom'
STRESS_POLICY = 'trigger'
SEMANTIC_LABELS = frozenset({'VERIFIED_PROPERTY_VIOLATION', 'BOUNDED_ORACLE_MISMATCH'})
FLAG_LABELS = SEMANTIC_LABELS | {'STRESS_FAILURE'}
MIN_ACTIONS_TO_ACT = 2  # one edit + one test
MIN_REPAIRS_TO_ACT = 1


def short(task: str) -> str:
    return task.replace('lcb-atcoder-', '')


def _read_json(p: Path):
    return json.loads(Path(p).read_text(encoding='utf-8'))


# ---------------------------------------------------------------------------------------------- reconstruction
_TARGET = r"(?:/workspace/|\./)?solution\.py"
_HEREDOC = re.compile(r"<<(?P<dash>-?)\s*(?P<q>['\"]?)(?P<delim>[A-Za-z_][A-Za-z0-9_]*)(?P=q)")
_REDIRECT = re.compile(r"(?P<op>>>?)\s*(?P<path>\S+)")


def parse_solution_writes(command: str) -> list[tuple[str, bytes, bool]]:
    """Bash heredoc writes to ``solution.py`` in one command: ``[(op, body_bytes, delimiter_quoted)]``.

    Handles ``cat > PATH <<'D'`` and ``cat <<'D' > PATH`` (``>`` or ``>>``, ``<<-`` tab stripping).  Unquoted
    delimiters are returned verbatim with ``quoted=False`` (bash would expand them); callers verify every
    reconstruction by sha256, so an unsupported expansion shows up as a coverage miss, never as wrong bytes.
    """
    lines = command.split('\n')
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _HEREDOC.search(line)
        if not m:
            i += 1
            continue
        rest = line[:m.start()] + ' ' + line[m.end():]
        target = None
        for r in _REDIRECT.finditer(rest):
            if re.fullmatch(_TARGET, r.group('path').strip('\'"')):
                target = r.group('op')
        delim, dash = m.group('delim'), m.group('dash') == '-'
        body, j = [], i + 1
        while j < len(lines):
            cand = lines[j].lstrip('\t') if dash else lines[j]
            if cand == delim:
                break
            body.append(cand)
            j += 1
        if target is not None and re.match(r'\s*(?:cat|tee)\b', line.split('&&')[0].split(';')[0].lstrip()
                                            ) is not None:
            text = ''.join(b + '\n' for b in body)
            out.append((target, text.encode('utf-8'), bool(m.group('q'))))
        i = j + 1
    return out


def _agent_dir(run_dir: Path) -> Path | None:
    ds = sorted(p for p in run_dir.glob('agent-*') if p.is_dir())
    return ds[0] if ds else None


def reconstruct_run(run_dir: Path) -> dict:
    """Ordered public-tested candidates (+ final) of one live-C run, each verified by sha256."""
    rec = _read_json(run_dir / 'result.json')
    ag = _agent_dir(run_dir)
    ag_res = _read_json(ag / 'result.json') if ag and (ag / 'result.json').is_file() else {}
    events = list(ag_res.get('events') or [])
    attempts = [json.loads(x) for x in (run_dir / 'attempts.jsonl').read_text(encoding='utf-8').splitlines()
                if x.strip()] if (run_dir / 'attempts.jsonl').is_file() else []
    pool: dict[str, bytes] = {}
    writes = write_hits = 0
    cur: bytes | None = None
    for ev in events:
        for op, body, _q in parse_solution_writes(ev.get('command') or ''):
            cur = body if op == '>' or cur is None else cur + body
            pool[sha256_bytes(cur)] = cur
        if parse_solution_writes(ev.get('command') or ''):
            writes += 1
            write_hits += int(cur is not None and sha256_bytes(cur) == ev.get('source_sha256'))
    for extra in ([run_dir / 'submission.py'] + ([ag / 'solution.py'] if ag else [])):
        if extra.is_file():
            b = extra.read_bytes()
            pool.setdefault(sha256_bytes(b), b)

    repair_starts = sorted(int(e['action']) for e in ag_res.get('repair_events') or []
                           if e.get('event') == 'repair_start')
    t_start = _ts(rec.get('started_utc'))
    budgets = rec.get('budgets') or {}
    a_lim, r_lim = int(budgets.get('actions') or 20), int(budgets.get('repairs') or 3)
    cands = []
    for k, att in enumerate(attempts):
        res = att.get('result') or {}
        sha = att.get('source_sha256')
        b = pool.get(sha) if sha else None
        action = int(att.get('action') or 0)
        used = sum(a <= action for a in repair_starts)
        ff = res.get('first_failure') or {}
        cands.append({
            'seq': k + 1, 'action': action, 'sha256': sha, 'code_sha256': res.get('code_sha256'),
            'reconstructed': b is not None and sha256_bytes(b) == sha,
            'judge_hash_agrees': res.get('code_sha256') == sha,
            'public_status': res.get('status'), 'public_pass': res.get('status') == 'pass',
            'public_verdict': ff.get('verdict'), 'public_passed': res.get('passed'), 'public_total': res.get('total'),
            'repairs_used': used, 'actions_left': a_lim - action, 'repairs_left': r_lim - used,
            'elapsed_s': (round(_ts(att.get('time')) - t_start, 1) if t_start and att.get('time') else None),
            'time_limit_s': res.get('time_limit_s'),
        })
    sub = run_dir / 'submission.py'
    sub_b = sub.read_bytes() if sub.is_file() else None
    final = {'sha256': rec.get('submission_sha256'),
             'present': sub_b is not None,
             'reconstructed': sub_b is not None and sha256_bytes(sub_b) == rec.get('submission_sha256'),
             'last_tested': bool(cands) and cands[-1]['sha256'] == rec.get('submission_sha256'),
             'ever_tested': any(c['sha256'] == rec.get('submission_sha256') for c in cands)}
    return {'rec': rec, 'pool': pool, 'candidates': cands, 'final': final, 'writes': writes,
            'write_hits': write_hits, 'repair_starts': repair_starts, 'action_limit': a_lim, 'repair_limit': r_lim}


def _ts(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').timestamp()
    except ValueError:
        return None


def discover_runs(bundled: set[str]) -> list[dict]:
    rows = []
    for tag, study, batch in BATCHES:
        bdir = ROOT / study / 'runs' / batch
        evals = {}
        for ef in (bdir / 'eval').glob('*.json'):
            try:
                ev = _read_json(ef)
            except (OSError, ValueError):
                continue
            if ev.get('suite') in (None, 'hidden') and ev.get('run_id'):
                evals[ev['run_id']] = ev
        for rp in sorted(bdir.glob('*/result.json')):
            rd = rp.parent
            if '.incomplete-' in rd.name or rd.name.startswith('_'):
                continue
            rec = _read_json(rp)
            if rec.get('arm') != 'C' or rec.get('task_id') not in bundled:
                continue
            rows.append({'study': tag, 'batch': batch, 'run_dir': rd, 'run_id': rec['run_id'],
                         'hidden': evals.get(rec['run_id'])})
    return rows


# ---------------------------------------------------------------------------------------------- banks
def load_bank(task: str, statement: str) -> tuple[dict, str]:
    errs = []
    for d, pat in BANK_SOURCES:
        p = d / pat.format(task=task)
        if p.is_file():
            try:
                return f3_specs.load_f3_bank(p, task_id=task, statement=statement), str(p)
            except Exception as exc:  # noqa: BLE001 - try the next source
                errs.append(f'{p.name}: {exc}')
    raise RuntimeError(f'no verifiable bank for {task}: {errs}')


# ---------------------------------------------------------------------------------------------- gate
def gate_detailed(sources: list[bytes], bank: dict, public: list[dict], *, judge_time_limit_s: float = 6.0,
                  docker_runner=None) -> list[dict]:
    """``f3_gate.gate_batch`` (same cases, timeouts, label via ``f3_gate.classify``) plus every component that fired."""
    started = time.monotonic()
    small = list(bank.get('small_cases') or [])
    stress = list(bank.get('stress_inputs') or [])
    admitted = dict(bank.get('admitted_properties') or {})
    small_t = max(f3_gate.SMALL_TIMEOUT, float(judge_time_limit_s))
    stress_t = round(float(judge_time_limit_s) * f3_gate.TLE_MARGIN, 3)
    cases = [{'input': c['input'], 'timeout': small_t} for c in small]
    cases += [{'input': s, 'timeout': stress_t, 'keep': 400} for s in stress]
    cases += [{'input': c['input'], 'timeout': small_t} for c in public]
    n_sp = len(small) + len(stress)
    try:
        runs = f3_gate.run_candidates(sources, cases, docker_runner=docker_runner)
    except Exception as exc:  # noqa: BLE001 - recorded as VERIFIER_ERROR like the live gate
        secs = round((time.monotonic() - started) / max(1, len(sources)), 3)
        return [{'label': 'VERIFIER_ERROR', 'reason': f'candidate_sandbox: {exc}'[:300], 'components': [],
                 'seconds_share': secs, 'candidate_sha256': sha256_bytes(s)} for s in sources]
    calls, idx = [], []
    if admitted:
        for si, rows in enumerate(runs):
            for ci, row in enumerate(rows[:n_sp]):
                if row['status'] == 'ok' and row.get('output') is not None:
                    inp = small[ci]['input'] if ci < len(small) else stress[ci - len(small)]
                    t = f3_specs.PER_CALL_TIMEOUT if ci < len(small) else f3_specs.STRESS_CALL_TIMEOUT
                    calls.append({'f': 'check_postconditions', 'a': [inp, row['output']], 't': t})
                    idx.append((si, ci))
    checks, module_error = {}, None
    if calls:
        try:
            checks = dict(zip(idx, f3_specs.run_module_calls(bank['module_code'], calls, docker_runner=docker_runner)))
        except Exception as exc:  # noqa: BLE001
            module_error = f'module_sandbox: {exc}'[:300]
    share = round((time.monotonic() - started) / len(sources), 3)
    out = []
    for si, rows in enumerate(runs):
        mine = {ci: o for (s2, ci), o in checks.items() if s2 == si}
        res = f3_gate.classify(rows=rows, small=small, stress=stress, admitted=admitted, checks=mine,
                               module_error=module_error if admitted else None, stress_policy=STRESS_POLICY)
        det = {'small_post_ids': Counter(), 'stress_post_ids': Counter(), 'small_post_inputs': 0,
               'stress_post_inputs': 0, 'exit_timeout': 0, 'exit_re': 0, 'oracle_mismatch': 0, 'oracle_checked': 0,
               'stress_tle': 0, 'stress_re': 0, 'check_error': 0}
        small_secs = stress_secs = 0.0
        stress_elapsed = []
        for ci, row in enumerate(rows[:n_sp]):
            is_small = ci < len(small)
            el = float(row.get('elapsed') or 0.0)
            if is_small:
                small_secs += el
            else:
                stress_secs += el
                stress_elapsed.append(round(el, 3))
            if row['status'] != 'ok':
                tle = row['status'] == 'timeout'
                if is_small:
                    det['exit_timeout' if tle else 'exit_re'] += 1
                else:
                    det['stress_tle' if tle else 'stress_re'] += 1
                continue
            o = mine.get(ci)
            viols = f3_specs.post_violations(o) if o is not None else None
            if o is not None and viols is None:
                det['check_error'] += 1
            ids = [pid for pid, _ in viols or [] if pid in admitted]
            if ids:
                det['small_post_inputs' if is_small else 'stress_post_inputs'] += 1
                det['small_post_ids' if is_small else 'stress_post_ids'].update(set(ids))
            ref = small[ci].get('ref_output') if is_small else None
            if ref is not None and row.get('output') is not None:
                det['oracle_checked'] += 1
                det['oracle_mismatch'] += int(not f3_gate.outputs_match(row['output'], ref))
        comps = []
        if det['small_post_inputs'] or det['stress_post_inputs']:
            comps.append('property')
        if det['exit_timeout'] or det['exit_re']:
            comps.append('exit')
        if det['oracle_mismatch']:
            comps.append('oracle')
        if det['stress_tle'] or det['stress_re']:
            comps.append('stress')
        prow = rows[n_sp:]
        w = res.get('witness') or {}
        out.append({
            'candidate_sha256': sha256_bytes(sources[si]), 'label': res['label'], 'reason': res.get('reason'),
            'components': comps, 'primary': primary_component(res['label'], res.get('reason')),
            'witness_ids': [v[0] for v in (w.get('violations') or [])],
            'witness_chars': len(w['input']) if isinstance(w.get('input'), str) else None,
            'small_post_ids': dict(det['small_post_ids']), 'stress_post_ids': dict(det['stress_post_ids']),
            **{k: det[k] for k in ('small_post_inputs', 'stress_post_inputs', 'exit_timeout', 'exit_re',
                                   'oracle_mismatch', 'oracle_checked', 'stress_tle', 'stress_re', 'check_error')},
            'n_small': len(small), 'n_stress': len(stress),
            'exec_small_s': round(small_secs, 3), 'exec_stress_s': round(stress_secs, 3),
            'stress_elapsed': stress_elapsed, 'seconds_share': share,
            'public_local': {'cases': len(public), 'passed': sum(
                r['status'] == 'ok' and r.get('output') is not None and f3_gate.outputs_match(r['output'], c['output'])
                for r, c in zip(prow, public))},
        })
    return out


def primary_component(label: str, reason: str | None) -> str:
    if label == 'VERIFIED_PROPERTY_VIOLATION':
        return 'exit' if reason in ('timeout', 'runtime_error') else 'property'
    return {'BOUNDED_ORACLE_MISMATCH': 'oracle', 'STRESS_FAILURE': 'stress',
            'VERIFIER_ERROR': 'verifier_error', 'NO_ADMITTED_CHECKS': 'none'}.get(label, 'pass')


def flagged(g: dict | None) -> bool:
    return bool(g) and g['label'] in FLAG_LABELS


def semantic(g: dict | None) -> bool:
    return bool(g) and g['label'] in SEMANTIC_LABELS


# ---------------------------------------------------------------------------------------------- per-run analysis
def analyze_run(run: dict, gates: dict[str, dict]) -> dict:
    """Earliness / budget / labels for one run (hidden outcome attached as a label only)."""
    cands = run['candidates']
    for c in cands:
        g = gates.get(c['sha256'])
        c['gate'] = slim_gate(g)
    fin = run['final']
    fin['gate'] = slim_gate(gates.get(fin['sha256']))
    first = lambda pred: next((c for c in cands if pred(c)), None)  # noqa: E731
    ff = first(lambda c: not c['public_pass'])
    fp = first(lambda c: c['public_pass'])
    fl = first(lambda c: flagged(c['gate']))
    fs = first(lambda c: semantic(c['gate']))
    fn = first(lambda c: c['public_pass'] and flagged(c['gate']))  # novel: public silent, spec flags
    fns = first(lambda c: c['public_pass'] and semantic(c['gate']))

    def at(c):
        if c is None:
            return None
        return {'seq': c['seq'], 'action': c['action'], 'repairs_used': c['repairs_used'],
                'actions_left': c['actions_left'], 'repairs_left': c['repairs_left'], 'elapsed_s': c['elapsed_s'],
                'label': (c.get('gate') or {}).get('label'), 'primary': (c.get('gate') or {}).get('primary'),
                'public_pass': c['public_pass'],
                'can_act': c['actions_left'] >= MIN_ACTIONS_TO_ACT and c['repairs_left'] >= MIN_REPAIRS_TO_ACT}

    h = run.get('hidden') or {}
    seen, uniq = set(), []
    for c in cands:
        if c['sha256'] not in seen:
            seen.add(c['sha256'])
            uniq.append(c)
    return {
        'first_public_fail': at(ff), 'first_public_pass': at(fp), 'first_flag': at(fl), 'first_semantic_flag': at(fs),
        'first_novel_flag': at(fn), 'first_novel_semantic_flag': at(fns),
        'reactive_f3_flag': bool(fp and flagged(fp['gate'])),  # F3 gates the first authoritative public pass only
        'reactive_f3_label': (fp['gate'] or {}).get('label') if fp else None,
        'ever_public_pass': fp is not None, 'n_tested': len(cands), 'n_distinct': len(uniq),
        'hidden_pass': h.get('status') == 'pass', 'hidden_status': h.get('status'),
        'hidden_score': f"{h.get('passed')}/{h.get('total')}" if h else None,
        'hidden_sha_agrees': (h.get('submission_sha256') or h.get('code_sha256')) == fin['sha256'] if h else None,
    }


def slim_gate(g: dict | None) -> dict | None:
    if not g:
        return None
    keep = ('label', 'reason', 'primary', 'components', 'witness_ids', 'witness_chars', 'small_post_ids',
            'stress_post_ids', 'small_post_inputs', 'stress_post_inputs', 'exit_timeout', 'exit_re',
            'oracle_mismatch', 'oracle_checked', 'stress_tle', 'stress_re', 'check_error', 'n_small', 'n_stress',
            'exec_small_s', 'exec_stress_s', 'stress_elapsed', 'seconds_share', 'public_local')
    return {k: g.get(k) for k in keep}


def state_signature(run: dict) -> tuple:
    rec = run['rec']
    return (rec['task_id'], int(rec['seed']), rec.get('submission_sha256'),
            tuple(c['sha256'] for c in run['candidates']))


# ---------------------------------------------------------------------------------------------- summary
def _pct(a: int, b: int) -> str:
    return f'{a}/{b}' + (f' ({100.0 * a / b:.0f}%)' if b else '')


def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def summarize(rows: list[dict]) -> dict:
    """Headline numbers on unique states (duplicates of a byte-identical earlier state are excluded)."""
    U = [r for r in rows if not r.get('duplicate_of')]
    hf = [r for r in U if not r['a']['hidden_pass']]
    hp = [r for r in U if r['a']['hidden_pass']]
    out: dict = {'runs': len(rows), 'unique_states': len(U), 'duplicates': len(rows) - len(U),
                 'hidden_fail': len(hf), 'hidden_pass': len(hp)}

    def fin_label(r):
        return ((r['final'].get('gate') or {}).get('label'))

    def reach(group):
        n = len(group)
        fl = [r for r in group if flagged(r['final'].get('gate'))]
        any_fl = [r for r in group if r['a']['first_flag'] or flagged(r['final'].get('gate'))]
        prim = Counter((r['final']['gate'] or {}).get('primary') for r in fl)
        return {'n': n, 'no_final': sum(not r['final']['present'] for r in group), 'final_flagged': len(fl),
                'final_semantic': sum(semantic(r['final'].get('gate')) for r in group),
                'final_stress_only': sum(fin_label(r) == 'STRESS_FAILURE' for r in group),
                'final_primary': dict(prim),
                'any_candidate_flagged': len(any_fl),
                'any_candidate_semantic': sum(bool(r['a']['first_semantic_flag']) or semantic(r['final'].get('gate'))
                                              for r in group),
                'final_verifier_error': sum(fin_label(r) == 'VERIFIER_ERROR' for r in group)}

    out['reach'] = {'all_hidden_fail': reach(hf),
                    'ever_public_pass': reach([r for r in hf if r['a']['ever_public_pass']]),
                    'never_public_pass': reach([r for r in hf if not r['a']['ever_public_pass']])}

    # Earliness / budget (hidden-fail runs).
    ear = {}
    for key in ('first_flag', 'first_semantic_flag', 'first_novel_flag', 'first_novel_semantic_flag'):
        pts = [r['a'][key] for r in hf if r['a'][key]]
        ear[key] = {'runs': len(pts), 'can_act': sum(p['can_act'] for p in pts),
                    'median_action': _med([p['action'] for p in pts]),
                    'median_actions_left': _med([p['actions_left'] for p in pts]),
                    'median_repairs_left': _med([p['repairs_left'] for p in pts]),
                    'median_elapsed_s': _med([p['elapsed_s'] for p in pts]),
                    'on_public_failing': sum(not p['public_pass'] for p in pts)}
    out['earliness'] = ear
    pphf = [r for r in hf if r['a']['ever_public_pass']]
    out['reactive_vs_proactive'] = {
        'hidden_fail_ever_public_pass': len(pphf),
        'reactive_f3_flags_first_public_pass': sum(r['a']['reactive_f3_flag'] for r in pphf),
        'reactive_f3_semantic': sum(r['a']['reactive_f3_label'] in SEMANTIC_LABELS for r in pphf),
        'proactive_novel_flag_any_public_pass': sum(bool(r['a']['first_novel_flag']) for r in pphf),
        'proactive_only_novel': [r['state'] for r in pphf if r['a']['first_novel_flag'] and not r['a']['reactive_f3_flag']],
        'hidden_fail_never_public_pass': len(hf) - len(pphf),
        'never_pass_flagged_any': sum(bool(r['a']['first_flag']) for r in hf if not r['a']['ever_public_pass']),
    }

    # Redundancy on public-failing candidates (distinct per run).
    red = Counter()
    by_verdict = defaultdict(Counter)
    for r in U:
        seen = set()
        for c in r['candidates']:
            if c['public_pass'] or c['sha256'] in seen:
                continue
            seen.add(c['sha256'])
            lab = (c.get('gate') or {}).get('label') or 'UNGATED'
            cls = 'semantic' if lab in SEMANTIC_LABELS else 'stress_only' if lab == 'STRESS_FAILURE' else \
                'pass' if lab == 'PASS' else 'verifier_error' if lab == 'VERIFIER_ERROR' else 'ungated'
            red[cls] += 1
            red['total'] += 1
            by_verdict[c.get('public_verdict') or '?'][cls] += 1
    out['redundancy'] = {'public_failing_candidates': dict(red), 'by_public_verdict': {k: dict(v) for k, v in
                                                                                       sorted(by_verdict.items())}}

    # Safety / noise.
    fa = Counter((r['final']['gate'] or {}).get('label') for r in hp)
    inter = Counter()
    inter_list = []
    for r in hp:
        fsha = r['final']['sha256']
        fin_flag = flagged(r['final'].get('gate'))
        seen = set()
        for c in r['candidates']:
            if c['sha256'] == fsha or c['sha256'] in seen:
                continue
            seen.add(c['sha256'])
            g = c.get('gate') or {}
            lab = g.get('label')
            if c['public_pass']:
                inter['public_pass_total'] += 1
                if lab in FLAG_LABELS:
                    kind = ('stress_only' if lab == 'STRESS_FAILURE' else
                            'semantic_final_clean' if not fin_flag else 'semantic_final_also_flagged')
                    inter['public_pass_' + kind] += 1
                    inter_list.append({'state': r['state'], 'seq': c['seq'], 'label': lab, 'primary': g.get('primary'),
                                       'kind': kind, 'witness_ids': g.get('witness_ids')})
            else:
                inter['public_fail_total'] += 1
                if lab in SEMANTIC_LABELS:
                    inter['public_fail_semantic'] += 1
                elif lab == 'STRESS_FAILURE':
                    inter['public_fail_stress_only'] += 1
    out['safety'] = {'hidden_pass_finals': len(hp), 'final_labels': dict(fa),
                     'final_flagged': sum(flagged(r['final'].get('gate')) for r in hp),
                     'final_semantic': sum(semantic(r['final'].get('gate')) for r in hp),
                     'final_stress_only': fa.get('STRESS_FAILURE', 0),
                     'final_flagged_states': [{'state': r['state'], 'label': (r['final']['gate'] or {}).get('label'),
                                               'primary': (r['final']['gate'] or {}).get('primary'),
                                               'stress_elapsed': (r['final']['gate'] or {}).get('stress_elapsed')}
                                              for r in hp if flagged(r['final'].get('gate'))],
                     'intermediate': dict(inter), 'intermediate_flags': inter_list}

    # Plausible outcome changes.
    pl = []
    for r in hf:
        p = r['a']['first_novel_flag']
        if p and p['can_act']:
            pl.append({'state': r['state'], 'run_id': r['run_id'], 'hidden': r['a']['hidden_score'],
                       'label': p['label'], 'primary': p['primary'], 'action': p['action'],
                       'actions_left': p['actions_left'], 'repairs_left': p['repairs_left'],
                       'semantic': p['label'] in SEMANTIC_LABELS, 'reactive_f3_flag': r['a']['reactive_f3_flag']})
    out['witness_chars_semantic_hf_finals'] = {
        k: {'n': len(w), 'median': _med(w), 'max': max(w) if w else None}
        for k, w in (('ever_public_pass', [r['final']['gate'].get('witness_chars') for r in hf if r['a']['ever_public_pass']
                                           and semantic(r['final'].get('gate')) and r['final']['gate'].get('witness_chars')]),
                     ('never_public_pass', [r['final']['gate'].get('witness_chars') for r in hf
                                            if not r['a']['ever_public_pass'] and semantic(r['final'].get('gate'))
                                            and r['final']['gate'].get('witness_chars')]))}
    out['plausible_changes'] = pl
    out['plausible_semantic'] = sum(p['semantic'] for p in pl)
    out['plausible_stress_only'] = sum(not p['semantic'] for p in pl)
    out['plausible_proactive_only'] = [p['state'] for p in pl if not p['reactive_f3_flag']]
    return out


def per_task(rows: list[dict]) -> list[dict]:
    U = [r for r in rows if not r.get('duplicate_of')]
    by = defaultdict(list)
    for r in U:
        by[r['task']].append(r)
    out = []
    for t, rs in sorted(by.items()):
        hf = [r for r in rs if not r['a']['hidden_pass']]
        hp = [r for r in rs if r['a']['hidden_pass']]
        pubfail = [(r, c) for r in rs for c in _distinct(r['candidates']) if not c['public_pass']]
        inter_pp = [(r, c) for r in hp for c in _distinct(r['candidates'])
                    if c['public_pass'] and c['sha256'] != r['final']['sha256']]
        out.append({
            'task': short(t), 'states': len(rs), 'hidden_fail': len(hf),
            'hf_ever_public_pass': sum(r['a']['ever_public_pass'] for r in hf),
            'hf_final_flagged': sum(flagged(r['final'].get('gate')) for r in hf),
            'hf_final_semantic': sum(semantic(r['final'].get('gate')) for r in hf),
            'hf_final_stress_only': sum((r['final'].get('gate') or {}).get('label') == 'STRESS_FAILURE' for r in hf),
            'hf_novel_can_act': sum(bool(r['a']['first_novel_flag'] and r['a']['first_novel_flag']['can_act'])
                                    for r in hf),
            'hidden_pass': len(hp), 'hp_final_flagged': sum(flagged(r['final'].get('gate')) for r in hp),
            'hp_inter_pp_flagged': f"{sum(flagged(c.get('gate')) for _, c in inter_pp)}/{len(inter_pp)}",
            'pubfail_flagged': f"{sum(flagged(c.get('gate')) for _, c in pubfail)}/{len(pubfail)}",
            'labels_final': dict(Counter((r['final'].get('gate') or {}).get('label') for r in rs)),
        })
    return out


def _distinct(cands):
    seen = set()
    for c in cands:
        if c['sha256'] not in seen:
            seen.add(c['sha256'])
            yield c


# ---------------------------------------------------------------------------------------------- driver
def collect(*, log=print) -> tuple[list[dict], dict]:
    bundled = {p.name.split('.f3.')[0] for p in BUNDLE_DIR.glob('*.f3.bundle.json')}
    runs = []
    cov = Counter()
    for meta in discover_runs(bundled):
        rr = reconstruct_run(meta['run_dir'])
        rec = rr['rec']
        row = {'run_id': meta['run_id'], 'study': meta['study'], 'batch': meta['batch'], 'task': rec['task_id'],
               'seed': int(rec['seed']), 'state': f"{short(rec['task_id'])}@{rec['seed']}",
               'run_dir': str(meta['run_dir']), 'exit_status': rec.get('exit_status'),
               'n_actions': rec.get('n_actions'), 'n_repairs': rec.get('n_repairs'),
               'repair_starts': rr['repair_starts'], 'action_limit': rr['action_limit'],
               'repair_limit': rr['repair_limit'], 'candidates': rr['candidates'], 'final': rr['final'],
               'hidden': meta['hidden'], '_pool': rr['pool'], '_rec': rec,
               'writes': rr['writes'], 'write_hits': rr['write_hits']}
        cov['runs'] += 1
        cov['tested_attempts'] += len(rr['candidates'])
        cov['tested_reconstructed'] += sum(c['reconstructed'] for c in rr['candidates'])
        cov['judge_hash_agrees'] += sum(c['judge_hash_agrees'] for c in rr['candidates'])
        d = {c['sha256'] for c in rr['candidates']}
        cov['distinct_tested'] += len(d)
        cov['distinct_reconstructed'] += len({c['sha256'] for c in rr['candidates'] if c['reconstructed']})
        cov['finals_present'] += int(rr['final']['present'])
        cov['finals_reconstructed'] += int(rr['final']['reconstructed'])
        cov['finals_untested'] += int(rr['final']['present'] and not rr['final']['ever_tested'])
        cov['heredoc_write_events'] += rr['writes']
        cov['heredoc_write_events_sha_match'] += rr['write_hits']
        nrep = int(rec.get('n_repairs') or 0)
        # a repair_limit exit logs the (limit+1)-th repair_start that raised RepairLimit
        cov['n_repairs_agree'] += int(len(rr['repair_starts']) == nrep or (
            rec.get('exit_status') == 'repair_limit' and len(rr['repair_starts']) == nrep + 1))
        cov['hidden_eval_present'] += int(meta['hidden'] is not None)
        runs.append(row)
    # Duplicates: byte-identical replays of an earlier state (det4 etc.).
    first_of: dict[tuple, str] = {}
    for r in runs:
        sig = (r['task'], r['seed'], r['final']['sha256'], tuple(c['sha256'] for c in r['candidates']))
        if sig in first_of:
            r['duplicate_of'] = first_of[sig]
        else:
            first_of[sig] = r['run_id']
    cov['duplicates'] = sum(bool(r.get('duplicate_of')) for r in runs)
    log(f'coverage: {dict(cov)}')
    return runs, dict(cov)


def gate_all(runs: list[dict], out_dir: Path, *, workers: int = 4, log=print) -> tuple[dict, dict]:
    """Gate every distinct (task, sha) once; per-task results cached in ``out_dir/gates``."""
    by_task: dict[str, dict[str, bytes]] = defaultdict(dict)
    tl: dict[str, float] = {}
    for r in runs:
        for c in r['candidates']:
            if c['reconstructed']:
                by_task[r['task']][c['sha256']] = r['_pool'][c['sha256']]
            if c.get('time_limit_s'):
                tl[r['task']] = float(c['time_limit_s'])
        f = r['final']
        if f['reconstructed']:
            by_task[r['task']][f['sha256']] = r['_pool'][f['sha256']]
    (out_dir / 'gates').mkdir(parents=True, exist_ok=True)
    bank_info: dict[str, dict] = {}

    def one(task: str) -> tuple[str, dict]:
        cache = out_dir / 'gates' / f'{task}.json'
        srcs = by_task[task]
        statement, public = task_meta(task)
        bank, bank_path = load_bank(task, statement)
        info = {'bank_path': bank_path, 'bank_sha256': bank['bank_sha256'], 'usable': bank['usable'],
                'reference_status': bank['reference_status'], 'admitted': sorted(bank['admitted_properties']),
                'quarantined': [q['id'] for q in bank['quarantined_properties']],
                'small_cases': len(bank['small_cases']), 'labelled_small': bank['admission']['labelled_small'],
                'stress_inputs': len(bank['stress_inputs']), 'public_cases': len(public),
                'judge_time_limit_s': tl.get(task, 6.0)}
        if cache.is_file():
            c = _read_json(cache)
            if c.get('bank_sha256') == bank['bank_sha256'] and set(c['results']) >= set(srcs):
                return task, {'info': info | {'batch_seconds': c.get('batch_seconds'), 'cached': True},
                              'results': c['results']}
        shas = sorted(srcs)
        t0 = time.monotonic()
        res = gate_detailed([srcs[s] for s in shas], bank, public, judge_time_limit_s=tl.get(task, 6.0)) \
            if bank['usable'] else [{'label': 'NO_ADMITTED_CHECKS', 'components': [], 'primary': 'none',
                                     'candidate_sha256': s} for s in shas]
        secs = round(time.monotonic() - t0, 2)
        results = {s: g for s, g in zip(shas, res)}
        write_json(cache, {'task_id': task, 'bank_sha256': bank['bank_sha256'], 'batch_seconds': secs,
                           'stress_policy': STRESS_POLICY, 'created_utc': utc_now(), 'results': results})
        log(f'{short(task)}: {len(shas)} candidates gated in {secs}s '
            f'{dict(Counter(g["label"] for g in res))}')
        return task, {'info': info | {'batch_seconds': secs, 'cached': False}, 'results': results}

    gates: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for task, got in ex.map(one, sorted(by_task)):
            gates[task] = got['results']
            bank_info[task] = got['info']
    return gates, bank_info


def build(out_dir: Path, *, workers: int = 4, log=print) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    runs, cov = collect(log=log)
    gates, bank_info = gate_all(runs, out_dir, workers=workers, log=log)
    rows = []
    for r in runs:
        run_view = {'candidates': r['candidates'], 'final': r['final'], 'hidden': r['hidden']}
        r['a'] = analyze_run(run_view, gates.get(r['task'], {}))
        rows.append({k: v for k, v in r.items() if not k.startswith('_')})
    cov['public_replay_checked'] = sum(bool(c.get('gate')) for r in rows for c in r['candidates'])
    cov['public_replay_agrees'] = sum(
        bool(c.get('gate')) and _local_public_pass(c['gate']) == c['public_pass'] for r in rows for c in r['candidates'])
    gate_secs = [g.get('seconds_share') for t in gates.values() for g in t.values() if g.get('seconds_share')]
    exec_secs = [round((g.get('exec_small_s') or 0) + (g.get('exec_stress_s') or 0), 3)
                 for t in gates.values() for g in t.values() if 'exec_small_s' in g]
    timing = {'distinct_candidates_gated': sum(len(t) for t in gates.values()),
              'candidate_exec_s_median': _med(exec_secs), 'candidate_exec_s_p90': _q(exec_secs, 0.9),
              'candidate_exec_s_max': max(exec_secs) if exec_secs else None,
              'gate_share_s_median': _med(gate_secs), 'gate_share_s_p90': _q(gate_secs, 0.9),
              'batch_seconds_total': round(sum(b.get('batch_seconds') or 0 for b in bank_info.values()), 1),
              'workers': workers}
    result = {'schema': 'csc2108-f4-headroom-v1', 'created_utc': utc_now(), 'stress_policy': STRESS_POLICY,
              'batches': [f'{s}/{b}' for _, s, b in BATCHES], 'coverage': cov, 'banks': bank_info,
              'timing': timing, 'summary': summarize(rows), 'per_task': per_task(rows), 'runs': rows,
              'wall_seconds': round(time.monotonic() - t0, 1),
              'definitions': {
                  'flagged': sorted(FLAG_LABELS), 'semantic': sorted(SEMANTIC_LABELS),
                  'novel_flag': 'spec flags a candidate that passed the public tests (public silent)',
                  'can_act': f'actions_left >= {MIN_ACTIONS_TO_ACT} and repairs_left >= {MIN_REPAIRS_TO_ACT} '
                             'at the flagged test (C budget rules: 20 actions / 3 repair groups)',
                  'reactive_f3': 'F3 reference gate = first authoritative public pass only'}}
    write_json(out_dir / 'headroom.json', result)
    (out_dir / 'HEADROOM.md').write_text(render_markdown(result, _reading(out_dir)), encoding='utf-8')
    return result


def _local_public_pass(g: dict) -> bool:
    pl = g.get('public_local') or {}
    return pl.get('cases') is not None and pl.get('passed') == pl.get('cases')


def _reading(out_dir: Path) -> str | None:
    p = out_dir / 'reading.md'
    return p.read_text(encoding='utf-8') if p.is_file() else None


def _q(xs, q):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


# ---------------------------------------------------------------------------------------------- markdown
def render_markdown(res: dict, reading: str | None = None) -> str:
    s, cov, tm = res['summary'], res['coverage'], res['timing']
    rows = res['runs']
    U = [r for r in rows if not r.get('duplicate_of')]
    L = ['# FG4 headroom — where could proactive spec feedback act on live C?', '',
         f"Generated {res['created_utc']} by `python -m fg.f4_headroom run` (offline: no GPU/Ollama, no API). "
         f"Gate = F3 reference configuration (`F3-spec-v1` admitted banks, `stress_policy='{res['stress_policy']}'`). "
         'Hidden outcomes of the FINAL submission are used only as research labels.', '']
    L += ['## Method', '',
          f"* Runs: every live-C run in {', '.join('`' + b + '`' for b in res['batches'])} whose task has an admitted "
          f"F3-spec-v1 bundle ({cov['runs']} runs; {cov['duplicates']} are byte-identical replays of an earlier state "
          f"(det4) and are excluded from the tables, leaving {s['unique_states']} unique states on "
          f"{len(res['per_task'])} tasks).",
          '* Candidates: every public-tested candidate (`attempts.jsonl`, in order) plus the final `submission.py`. '
          'Bytes are rebuilt from the heredoc writes in the agent commands (`agent-*/result.json` events) and the '
          'run/agent files, and each is accepted only if its sha256 equals the recorded `source_sha256` (and the '
          "judge's `code_sha256`).",
          '* Gate: `fg.f3_gate` cases, timeouts and `classify` (label precedence unchanged), on every distinct '
          '(task, sha) once; additionally records every component that fired: admitted `POST-k` on tiny or stress '
          'inputs, implicit `POST-EXIT` (crash/hang on a tiny input), bounded-oracle mismatches, stress TLE/RE. '
          f"Banks: compiled F3 banks (`f3/specs/banks`, else `f3/offline-f3-low/banks`, binding + digest verified; "
          'the two directories agree byte-for-byte on their 12 overlapping tasks).',
          '* **Flagged** = VERIFIED_PROPERTY_VIOLATION, BOUNDED_ORACLE_MISMATCH or STRESS_FAILURE; **semantic** = the '
          'first two. **Novel flag** = the spec flags a candidate that passed the public tests. **Can act** = at the '
          f"flagged test the run still had ≥ {MIN_ACTIONS_TO_ACT} actions and ≥ {MIN_REPAIRS_TO_ACT} repair group under "
          "C's rules (20 actions / 3 repair groups; repair group index from `repair_events`). **Reactive F3** = the "
          'gate at the first authoritative public pass only (what F3-verify sees).',
          '* Counterfactual caveat: everything is measured on C trajectories. A proactive agent would see extra '
          'feedback and diverge; these numbers bound *where* the signal exists and how much budget remained, not '
          'whether the local model would use it.', '']
    L += ['## Coverage', '',
          '| Item | Count |', '|---|---:|',
          f"| Runs (all / unique states) | {cov['runs']} / {s['unique_states']} |",
          f"| Public-tested attempts reconstructed (sha256-verified) | {_pct(cov['tested_reconstructed'], cov['tested_attempts'])} |",
          f"| Distinct (run, sha) tested candidates reconstructed | {_pct(cov['distinct_reconstructed'], cov['distinct_tested'])} |",
          f"| Judge `code_sha256` = recorded `source_sha256` | {_pct(cov['judge_hash_agrees'], cov['tested_attempts'])} |",
          f"| Heredoc write events whose replayed bytes match the post-action sha | {_pct(cov['heredoc_write_events_sha_match'], cov['heredoc_write_events'])} |",
          f"| Final submissions present / sha-verified | {cov['finals_present']} / {cov['finals_reconstructed']} |",
          f"| Finals never public-tested | {cov['finals_untested']} |",
          f"| Repair-group replay = recorded `n_repairs` | {_pct(cov['n_repairs_agree'], cov['runs'])} |",
          f"| Hidden eval present | {_pct(cov['hidden_eval_present'], cov['runs'])} |",
          f"| Gate's local public replay = recorded public verdict | {_pct(cov.get('public_replay_agrees', 0), cov.get('public_replay_checked', 0))} |",
          f"| Distinct (task, sha) candidates gated | {tm['distinct_candidates_gated']} |", '']
    L += ['Gate time (per distinct candidate): execution of the tiny + stress inputs median '
          f"{tm['candidate_exec_s_median']} s, p90 {tm['candidate_exec_s_p90']} s, max {tm['candidate_exec_s_max']} s; "
          f"batched gate wall share median {tm['gate_share_s_median']} s, p90 {tm['gate_share_s_p90']} s "
          f"(two throwaway containers per task batch, {tm['workers']} tasks in parallel; total batch wall "
          f"{tm['batch_seconds_total']} s). A single-candidate gate in a live loop adds ~2 container starts.", '']

    # Overall table
    L += ['## Overall (unique states)', '',
          f"Hidden-failing finals: **{s['hidden_fail']}**; hidden-passing finals: **{s['hidden_pass']}**.", '',
          '### (a) Reach on hidden-failing finals', '',
          '| Group | n (no final) | Final flagged (any) | semantic | stress-only | Any tested candidate flagged | any semantic | Final primary component |',
          '|---|---:|---:|---:|---:|---:|---:|---|']
    for key, name in (('all_hidden_fail', 'All hidden-fail'), ('ever_public_pass', 'Ever passed public'),
                      ('never_public_pass', 'Never passed public')):
        g = s['reach'][key]
        L.append(f"| {name} | {g['n']} ({g['no_final']}) | {_pct(g['final_flagged'], g['n'])} | {g['final_semantic']} | "
                 f"{g['final_stress_only']} | {_pct(g['any_candidate_flagged'], g['n'])} | {g['any_candidate_semantic']} | "
                 f"{_fmt_counter(g['final_primary'])} |")
    rp = s['reactive_vs_proactive']
    L += ['', f"Reactive vs proactive on hidden-fail runs that passed public: reactive F3 (first public pass) flags "
          f"{rp['reactive_f3_flags_first_public_pass']}/{rp['hidden_fail_ever_public_pass']} "
          f"({rp['reactive_f3_semantic']} semantic); a proactive gate on every public-passing candidate flags "
          f"{rp['proactive_novel_flag_any_public_pass']}/{rp['hidden_fail_ever_public_pass']}; proactive-only: "
          f"{', '.join(rp['proactive_only_novel']) or 'none'}. Never-public-pass hidden-fail runs with any flagged "
          f"candidate: {rp['never_pass_flagged_any']}/{rp['hidden_fail_never_public_pass']} (public tests already fail "
          'there; see (c)). Witness size (chars) of semantic flags on hidden-fail finals: '
          + '; '.join(f"{k} n={v['n']} median {v['median']} max {v['max']}"
                      for k, v in s.get('witness_chars_semantic_hf_finals', {}).items()) + '.', '']
    L += ['### (b) Earliness and remaining budget (hidden-fail runs)', '',
          '| First … | Runs | On a public-failing candidate | Can act | Median action | Median actions left | Median repair groups left | Median elapsed s |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key, name in (('first_flag', 'flag (any)'), ('first_semantic_flag', 'semantic flag'),
                      ('first_novel_flag', 'novel flag (public passed)'),
                      ('first_novel_semantic_flag', 'novel semantic flag')):
        e = s['earliness'][key]
        L.append(f"| {name} | {e['runs']} | {e['on_public_failing']} | {e['can_act']} | {e['median_action']} | "
                 f"{e['median_actions_left']} | {e['median_repairs_left']} | {e['median_elapsed_s']} |")
    L += ['', 'Per hidden-fail run:', '',
          'Cells are `action gK` (K = repair groups used at that test, 0 = initial implementation).', '',
          '| State | Batch | Hidden | Exit | Tested (distinct) | 1st pub fail | 1st pub pass | 1st flag (label) | 1st novel flag | Actions / repairs left at novel | Final label |',
          '|---|---|---|---|---:|---:|---:|---|---:|---|---|']
    for r in sorted((r for r in U if not r['a']['hidden_pass']), key=lambda r: (r['task'], r['seed'])):
        a = r['a']
        ff, fp, fl, fn = a['first_public_fail'], a['first_public_pass'], a['first_flag'], a['first_novel_flag']
        L.append(f"| {r['state']} | {r['batch']} | {a['hidden_score']} | {r['exit_status']} | {a['n_tested']} "
                 f"({a['n_distinct']}) | {_ag(ff)} | {_ag(fp)} | "
                 f"{(_ag(fl) + ' ' + _abbr(fl['label'])) if fl else '-'} | {_ag(fn)} | "
                 f"{(str(fn['actions_left']) + ' / ' + str(fn['repairs_left'])) if fn else '-'} | "
                 f"{_abbr((r['final'].get('gate') or {}).get('label'))} |")
    red = s['redundancy']
    pf = red['public_failing_candidates']
    L += ['', '### (c) Redundancy with public tests (distinct public-failing candidates per run)', '',
          f"Of {pf.get('total', 0)} public-failing candidates the spec also flags {pf.get('semantic', 0)} semantically "
          f"and {pf.get('stress_only', 0)} stress-only (adds no new *detection*), and passes "
          f"{pf.get('pass', 0)} (spec weaker than public there); verifier errors {pf.get('verifier_error', 0)}, "
          f"ungated {pf.get('ungated', 0)}.", '',
          '| Public verdict | semantic | stress-only | PASS | verifier error | ungated |', '|---|---:|---:|---:|---:|---:|']
    for v, c in red['by_public_verdict'].items():
        L.append(f"| {v} | {c.get('semantic', 0)} | {c.get('stress_only', 0)} | {c.get('pass', 0)} | "
                 f"{c.get('verifier_error', 0)} | {c.get('ungated', 0)} |")
    sf = s['safety']
    it = sf['intermediate']
    L += ['', '### (d) Safety / noise on hidden-passing runs', '',
          f"Hidden-passing finals flagged: **{sf['final_flagged']}/{sf['hidden_pass_finals']}** "
          f"(semantic {sf['final_semantic']}, stress-only {sf['final_stress_only']}; labels "
          f"{_fmt_counter(sf['final_labels'])}). A flagged hidden-passing final is a false alarm (or timing noise).", '']
    for x in sf['final_flagged_states']:
        L.append(f"* {x['state']}: {x['label']} ({x['primary']}), stress elapsed {x['stress_elapsed']}")
    L += ['', f"Intermediate (non-final) candidates in hidden-passing runs: public-failing "
          f"{it.get('public_fail_total', 0)} (spec semantic {it.get('public_fail_semantic', 0)}, stress-only "
          f"{it.get('public_fail_stress_only', 0)} — true defects, public agrees); public-passing "
          f"{it.get('public_pass_total', 0)}, of which flagged semantic with a clean (unflagged) hidden-passing final "
          f"{it.get('public_pass_semantic_final_clean', 0)} (plausible true intermediate defects: a hidden-passing "
          f"program satisfies the same checks), semantic with the final also flagged "
          f"{it.get('public_pass_semantic_final_also_flagged', 0)} (unresolved), stress-only "
          f"{it.get('public_pass_stress_only', 0)}.", '']
    for x in sf['intermediate_flags']:
        L.append(f"* {x['state']} candidate #{x['seq']}: {x['label']} ({x['primary']}; {x['kind']}; "
                 f"witness {x['witness_ids']})")
    L += ['', '### (e) Runs where proactive spec feedback plausibly changes the outcome', '',
          'Hidden-fail final, the spec flags a public-passing candidate (novel), and budget remained at that test.', '',
          '| State | Run | Hidden | First novel flag | Component | Action | Actions / repairs left | Reactive F3 also flags |',
          '|---|---|---|---|---|---:|---|---|']
    for p in s['plausible_changes']:
        L.append(f"| {p['state']} | {p['run_id']} | {p['hidden']} | {_abbr(p['label'])} | {p['primary']} | "
                 f"{p['action']} | {p['actions_left']} / {p['repairs_left']} | {'yes' if p['reactive_f3_flag'] else 'no'} |")
    L += ['', f"Plausible changes: {len(s['plausible_changes'])} (semantic {s['plausible_semantic']}, stress-only "
          f"{s['plausible_stress_only']}); not already reachable by reactive F3: "
          f"{', '.join(s['plausible_proactive_only']) or 'none'}.", '']
    L += ['## Per task (unique states)', '',
          '| Task | States | Hidden-fail | …ever public pass | HF final flagged (sem / stress) | HF novel & can act | Hidden-pass | HP final flagged | HP intermediate pub-pass flagged | Public-failing cands flagged | Bank (ref, props, small/labelled/stress) |',
          '|---|---:|---:|---:|---|---:|---:|---:|---|---|---|']
    for t in res['per_task']:
        b = res['banks'].get('lcb-atcoder-' + t['task']) or {}
        L.append(f"| {t['task']} | {t['states']} | {t['hidden_fail']} | {t['hf_ever_public_pass']} | "
                 f"{t['hf_final_flagged']} ({t['hf_final_semantic']} / {t['hf_final_stress_only']}) | "
                 f"{t['hf_novel_can_act']} | {t['hidden_pass']} | {t['hp_final_flagged']} | {t['hp_inter_pp_flagged']} | "
                 f"{t['pubfail_flagged']} | {b.get('reference_status')}, {len(b.get('admitted') or [])}, "
                 f"{b.get('small_cases')}/{b.get('labelled_small')}/{b.get('stress_inputs')} |")
    L += ['', '## Reading', '', (reading or '_(see `reading.md`; not written yet)_').strip(), '']
    return '\n'.join(L) + '\n'


def _ag(p: dict | None) -> str:
    return f"{p['action']} g{p['repairs_used']}" if p else '-'


def _abbr(label: str | None) -> str:
    return {'VERIFIED_PROPERTY_VIOLATION': 'VPV', 'BOUNDED_ORACLE_MISMATCH': 'BOM', 'STRESS_FAILURE': 'STRESS',
            'VERIFIER_ERROR': 'VERR', 'NO_ADMITTED_CHECKS': 'NOCHK', 'PASS': 'PASS'}.get(label or '', label or '-')


def _fmt_counter(c: dict) -> str:
    return ', '.join(f'{k}: {v}' for k, v in sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0])))) or '-'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p_r = sub.add_parser('run')
    p_r.add_argument('--out', default=str(DEFAULT_OUT))
    p_r.add_argument('--workers', type=int, default=4)
    sub.add_parser('reconstruct')
    p_m = sub.add_parser('report')
    p_m.add_argument('--out', default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)
    if args.cmd == 'reconstruct':
        runs, cov = collect()
        miss = [(r['run_id'], c['seq']) for r in runs for c in r['candidates'] if not c['reconstructed']]
        print(json.dumps({'coverage': cov, 'misses': miss[:40]}, indent=1))
        return 0
    if args.cmd == 'run':
        res = build(Path(args.out), workers=args.workers)
        print(json.dumps({k: res['summary'][k] for k in ('unique_states', 'hidden_fail', 'hidden_pass', 'reach')},
                         indent=1))
        return 0
    if args.cmd == 'report':
        res = _read_json(Path(args.out) / 'headroom.json')
        (Path(args.out) / 'HEADROOM.md').write_text(render_markdown(res, _reading(Path(args.out))), encoding='utf-8')
        return 0
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
