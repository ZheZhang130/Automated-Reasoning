"""Per-run process/outcome records for F/G batches, matched to the official C state (python -m fg.analyze_fg B1 [B2 ...])."""
import json
import os
import sys
from collections import Counter
from pathlib import Path

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
OFFICIAL = Path(r'E:\CSC2108Local\final-study\runs\final-main')


def official_index():
    idx = {}
    evals = {}
    for f in (OFFICIAL / 'eval').glob('*.json'):
        d = json.loads(f.read_text(encoding='utf-8'))
        evals[d.get('run_id')] = d
    for d in OFFICIAL.glob('*-C-s*'):
        if not d.is_dir():
            continue
        res = json.loads((d / 'result.json').read_text(encoding='utf-8'))
        atts = [json.loads(x) for x in (d / 'attempts.jsonl').read_text(encoding='utf-8').splitlines() if x]
        ev = evals.get(res['run_id'], {})
        idx[(res['task_id'], res['seed'])] = {
            'hidden_status': ev.get('status'), 'hidden_passed': ev.get('passed'), 'submission': res.get('submission_sha256'),
            'exit': res['exit_status'], 'trace': [(a['action'], a['result'].get('status'), a.get('source_sha256'))
                                                 for a in atts]}
    return idx


def process(record, agent_dir):
    out = {}
    resp_path = agent_dir / 'ollama-responses.json'
    resp = json.loads(resp_path.read_text(encoding='utf-8')) if resp_path.exists() else []
    out['model_calls'] = len(resp)
    out['length_stops'] = sum(r.get('done_reason') == 'length' for r in resp)
    out['local_prompt_tokens'] = sum(r.get('prompt_eval_count') or 0 for r in resp)
    out['local_completion_tokens'] = sum(r.get('eval_count') or 0 for r in resp)
    out['local_eval_seconds'] = round(sum((r.get('eval_duration') or 0) for r in resp) / 1e9, 1)
    contents = [((r.get('message') or {}).get('content') or '') for r in resp]
    repeats = sum(1 for a, b in zip(contents, contents[1:]) if a and a == b)
    out['identical_consecutive_responses'] = repeats
    out['max_prompt_tokens'] = max((r.get('prompt_eval_count') or 0 for r in resp), default=0)
    trace = record.get('public_trace') or []
    out['public_tests'] = len(trace)
    out['distinct_tested'] = len({t['sha'] for t in trace})
    return out


C_REFERENCE_BATCHES = ('census', 'det1', 'det2', 'census2', 'census3')


def _responses(run_dir):
    paths = list(Path(run_dir).glob('agent-*/ollama-responses.json'))
    if not paths:
        return []
    return [((r.get('message') or {}).get('content') or '') for r in json.loads(paths[0].read_text(encoding='utf-8'))]


def live_c_index():
    """Live host-C runs (the C arm after Amendment 1): (task, seed) -> run dir, trigger hashes, responses."""
    idx = {}
    for batch in C_REFERENCE_BATCHES:
        for rp in sorted((STUDY / 'runs' / batch).glob('*/result.json')):
            rec = json.loads(rp.read_text(encoding='utf-8'))
            if rec.get('arm') != 'C' or (rec['task_id'], rec['seed']) in idx:
                continue
            atts = [json.loads(x) for x in (rp.parent / 'attempts.jsonl').read_text(encoding='utf-8').splitlines() if x]
            g = next((a.get('source_sha256') for a in atts if a['result'].get('status') == 'candidate_failure'
                      and (a['result'].get('first_failure') or {}).get('verdict') in ('WA', 'RE', 'TLE', 'CE')), None)
            f = next((a.get('source_sha256') for a in atts if a['result'].get('status') == 'pass'), None)
            ev_path = rp.parent.parent / 'eval' / f"{rec['run_id']}.json"
            ev = json.loads(ev_path.read_text(encoding='utf-8')) if ev_path.exists() else {}
            idx[(rec['task_id'], rec['seed'])] = {'dir': rp.parent, 'g_hash': g, 'f_hash': f,
                                                  'hidden': ev.get('status'), 'hidden_passed': ev.get('passed'),
                                                  'responses': _responses(rp.parent), 'run_id': rec['run_id']}
    return idx


def _trigger_calls(record, run_dir):
    """Number of model responses produced before the arm's first intervention could influence the model."""
    traj = list(Path(run_dir).glob('agent-*/trajectory.json'))
    if not traj:
        return None
    msgs = json.loads(traj[0].read_text(encoding='utf-8'))['messages']
    g = record.get('g') or {}
    if g.get('delivered_message_index') is not None:
        return sum(m.get('role') == 'assistant' for m in msgs[:g['delivered_message_index']])
    for i, m in enumerate(msgs):  # F: the first observation that carries a gate note
        if m.get('role') == 'user' and '[Verification check' in str(m.get('content')):
            return sum(mm.get('role') == 'assistant' for mm in msgs[:i])
    return None


def collect(batches):
    off = official_index()
    live = live_c_index()
    rows = []
    for batch in batches:
        bdir = STUDY / 'runs' / batch
        for rp in sorted(bdir.glob('*/result.json')):
            if '.incomplete-' in rp.parent.name:
                continue
            rec = json.loads(rp.read_text(encoding='utf-8'))
            ev_path = bdir / 'eval' / f"{rec['run_id']}.json"
            ev = json.loads(ev_path.read_text(encoding='utf-8')) if ev_path.exists() else {}
            o = off.get((rec['task_id'], rec['seed']), {})
            g = rec.get('g') or {}
            gate = rec.get('f_gate') or {}
            trig_hash = g.get('trigger_candidate_sha256')
            official_hashes = [h for _, _, h in o.get('trace', [])]
            first_public = (rec.get('public_trace') or [{}])[0].get('sha')
            row = {
                'batch': batch, 'run_id': rec['run_id'], 'state_id': rec.get('state_id'),
                'task': rec['task_id'].replace('lcb-atcoder-', ''), 'seed': rec['seed'], 'arm': rec['arm'],
                'exit': rec.get('exit_status'), 'setup_error': rec.get('setup_error'),
                'hidden': ev.get('status'), 'hidden_passed': ev.get('passed'), 'hidden_total': ev.get('total'),
                'official_C_hidden': o.get('hidden_status'), 'official_C_passed': o.get('hidden_passed'),
                'same_submission_as_official_C': rec.get('submission_sha256') == o.get('submission'),
                'first_tested_matches_official': bool(first_public) and bool(official_hashes)
                and official_hashes[0].startswith(first_public),
                'trigger_matches_official': None if not trig_hash else trig_hash in official_hashes,
                'g_triggered': g.get('trigger_observed'), 'g_delivered': g.get('delivered'),
                'g_decision': g.get('decision'), 'g_error': g.get('error_category'),
                'g_provider': (g.get('response') or {}).get('provider'), 'g_words': g.get('body_words'),
                'g_cost_usd': (g.get('response') or {}).get('cost_usd'),
                'g_distinct_after': g.get('distinct_candidates_after'), 'g_public_pass_after': g.get('public_pass_after'),
                'f_checks': gate.get('checks'), 'f_fired': gate.get('fired') if 'fired' in gate else gate.get('failed'),
                'f_deliveries': gate.get('deliveries'), 'verification_seconds': rec.get('verification_seconds'),
                'actions': rec.get('n_actions'), 'repairs': rec.get('n_repairs'), 'wall': rec.get('wall_seconds'),
                'local_net_s': rec.get('local_coding_seconds_net'), 'frontier_wait_s': rec.get('frontier_wait_seconds'),
                'format_errors': rec.get('format_errors'),
            }
            c = live.get((rec['task_id'], rec['seed']))
            if c:
                row |= {'live_C_hidden': c['hidden'], 'live_C_passed': c['hidden_passed']}
            if c and rec.get('arm') != 'C':
                mine = _responses(rp.parent)
                diverge = next((i for i, (a, b) in enumerate(zip(mine, c['responses'])) if a != b),
                               min(len(mine), len(c['responses'])))
                calls = _trigger_calls(rec, rp.parent)
                atts = [json.loads(x) for x in (rp.parent / 'attempts.jsonl').read_text(encoding='utf-8').splitlines() if x]
                f_hash = next((a.get('source_sha256') for a in atts if a['result'].get('status') == 'pass'), None)
                row |= {'live_C_run': c['run_id'],
                        'g_trigger_equals_live_C': (None if not rec['arm'].startswith('G-') or not trig_hash
                                                    else trig_hash == c['g_hash']),
                        'f_trigger_equals_live_C': (None if not rec['arm'].startswith('F-') or not f_hash
                                                    else c['f_hash'] == f_hash),  # full judged sha256
                        'responses_diverge_at': diverge, 'trigger_calls': calls,
                        'prefix_identical_to_live_C': None if calls is None else diverge >= calls}
            agent_dirs = list(rp.parent.glob('agent-*'))
            if agent_dirs:
                row |= process(rec, agent_dirs[0])
            rows.append(row)
    return rows


def main(argv):
    rows = collect(argv)
    out = STUDY / 'reports' / ('analysis-' + '+'.join(argv) + '.json')
    out.write_text(json.dumps(rows, indent=1), encoding='utf-8')
    for r in rows:
        print(f"{r['state_id'] or '':22s} {r['arm']:12s} exit={r['exit']:12s} hid={r['hidden']}:{r['hidden_passed']} "
              f"offC={r['official_C_hidden']}:{r['official_C_passed']} sameSub={r['same_submission_as_official_C']} "
              f"trigOK={r['trigger_matches_official']} first={r['first_tested_matches_official']} "
              f"dec={r['g_decision']} deliv={r['g_delivered']} err={r['g_error']} act={r['actions']} wall={r['wall']} "
              f"len={r.get('length_stops')} rep={r.get('identical_consecutive_responses')} tests={r.get('public_tests')}/"
              f"{r.get('distinct_tested')}")
    print(out)
    print(Counter((r['arm'], r['hidden']) for r in rows))


if __name__ == '__main__':
    main(sys.argv[1:])
