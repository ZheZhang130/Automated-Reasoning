"""Amendment A1: select F/G states from LIVE host-C runs (python -m fg.host_states [OUT.json]).

Same rules as the frozen cohort, applied to the live C census (census, census2, det1, det2):
* G-fail: live C has a G trigger (first qualifying public failure) and fails hidden; one state per task (lowest seed);
  medium tasks first, then hard tasks in sha256(task_id) order; at most G_FAIL_N.
* G-safety: live C has a G trigger and passes hidden; one per task (lowest seed); sha256 order; at most G_SAFE_N.
* F-fail: live C has a public pass and fails hidden (all such states; the offline gate screen decides live firing).
* F-safety: live C has a public pass and passes hidden; one per task.
Hidden outcomes are used for development selection only (never inside inference).
"""
import hashlib
import json
import os
import sys
from pathlib import Path

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
C_BATCHES = ('census', 'census2', 'det1', 'det2')
G_FAIL_N, G_SAFE_N = 8, 3
QUAL = ('WA', 'RE', 'TLE', 'CE')


def _h(text):
    return hashlib.sha256(text.encode()).hexdigest()


def live_c_states():
    manifest = json.loads((STUDY / 'tasks-manifest.json').read_text(encoding='utf-8'))['tasks']
    seen, states = set(), []
    for batch in C_BATCHES:
        for rp in sorted((STUDY / 'runs' / batch).glob('*/result.json')):
            rec = json.loads(rp.read_text(encoding='utf-8'))
            key = (rec['task_id'], rec['seed'])
            if rec.get('arm') != 'C' or key in seen:
                continue
            ev_path = rp.parent.parent / 'eval' / f"{rec['run_id']}.json"
            if not ev_path.exists():
                continue
            seen.add(key)
            ev = json.loads(ev_path.read_text(encoding='utf-8'))
            trace = rec.get('public_trace') or []
            g = next((t for t in trace if t['status'] == 'candidate_failure' and t['verdict'] in QUAL), None)
            f = next((t for t in trace if t['status'] == 'pass'), None)
            states.append({'task_id': rec['task_id'], 'seed': rec['seed'], 'live_c_run': rec['run_id'],
                           'difficulty': manifest[rec['task_id']]['difficulty'], 'hidden': ev.get('status'),
                           'hidden_passed': ev.get('passed'), 'exit': rec.get('exit_status'),
                           'g_trigger': g, 'f_trigger': f})
    return states


def select(states):
    def per_task(pool):
        best = {}
        for s in sorted(pool, key=lambda s: (s['task_id'], s['seed'])):
            best.setdefault(s['task_id'], s)
        return list(best.values())

    short = lambda s: f"{s['task_id'].replace('lcb-atcoder-', '')}@{s['seed']}"
    g_fail = per_task([s for s in states if s['g_trigger'] and s['hidden'] != 'pass'])
    g_fail = (sorted((s for s in g_fail if s['difficulty'] != 'hard'), key=lambda s: _h(s['task_id']))
              + sorted((s for s in g_fail if s['difficulty'] == 'hard'), key=lambda s: _h(s['task_id'])))
    g_safe = sorted(per_task([s for s in states if s['g_trigger'] and s['hidden'] == 'pass']),
                    key=lambda s: _h(s['task_id']))
    f_fail = [s for s in states if s['f_trigger'] and s['hidden'] != 'pass']
    f_safe = per_task([s for s in states if s['f_trigger'] and s['hidden'] == 'pass'])
    return {'rules': __doc__, 'n_live_c': len(states),
            'g_fail': ['G:' + short(s) for s in g_fail[:G_FAIL_N]],
            'g_fail_reserve': ['G:' + short(s) for s in g_fail[G_FAIL_N:]],
            'g_safe': ['Gs:' + short(s) for s in g_safe[:G_SAFE_N]],
            'f_fail': ['F:' + short(s) for s in f_fail], 'f_safe': ['Fs:' + short(s) for s in f_safe],
            'states': states}


def main(argv):
    sel = select(live_c_states())
    out = Path(argv[0]) if argv else STUDY / 'plans' / 'host-cohort.json'
    out.write_text(json.dumps(sel, indent=1), encoding='utf-8')
    for k in ('g_fail', 'g_fail_reserve', 'g_safe', 'f_fail', 'f_safe'):
        print(k, sel[k])
    print('live C states:', sel['n_live_c'])


if __name__ == '__main__':
    main(sys.argv[1:])
