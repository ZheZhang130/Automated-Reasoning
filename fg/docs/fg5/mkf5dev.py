"""FG5 development cohort (consumed tasks only), fixed before any FG5 review call.
Strata use Stage A research labels (plan verdicts from plan-faithful models on hidden tests of consumed tasks) and
archived vendored-build (Ollama 0.40.19) C runs; seeds = the first two seeds with an archived C run in the FG3 study
(pilot-c / f4v-c: 2108, 2109; cen3: 2120, 2121; det*: 2109). Hash order sha256('fg5-dev:<stratum>:<task>').
  I (implementation failure): plan CORRECT, F3 bank with admitted checks, C fails hidden on >= 1 of the two seeds -> 7
  S (safety): plan CORRECT, F3 bank, C passes hidden on both seeds, Stage A implementability not 'low'/'easy' -> 3
  D (plan defect): every DEFECT plan with a bank -> abc383_d only (instrumentation; C passes despite the defect)
Run: python -I -X utf8 fg/docs/fg5/mkf5dev.py"""
import glob, hashlib, json, os
from pathlib import Path
S = Path(r'E:\CSC2108Local\fg3-study')
VENDORED = ('pilot-c', 'f4v-c', 'cen3', 'det4', 'det5', 'det6', 'det7', 'det8')
labels = {}
for part in ('stageA-1/stageA_A1.json', 'stageA-2/stageA_A2.json'):
    for r in json.loads((S / 'f5' / part).read_text(encoding='utf-8')):
        labels[r['task']] = r
runs = {}  # task -> seed -> (batch, run_id, status, plan)
for f in sorted(glob.glob(str(S / 'runs' / '*' / 'eval' / '*.json'))):
    batch = Path(f).parts[-3]
    if batch not in VENDORED:
        continue
    d = json.loads(Path(f).read_text(encoding='utf-8'))
    if d.get('suite') != 'hidden' or d.get('arm') != 'C':
        continue
    t = d['task_id'].replace('lcb-atcoder-', '')
    spec = json.loads((S / 'runs' / batch / (d['run_id'] + '.spec.json')).read_text(encoding='utf-8'))
    runs.setdefault(t, {}).setdefault(d['seed'], (batch, d['run_id'], d['status'], spec['plan']))
has_bank = lambda t: (S / 'f3' / 'specs' / 'bundles' / f'lcb-atcoder-{t}.f3.bundle.json').exists()
rows = {'I': [], 'S': [], 'D': []}
for t, lab in sorted(labels.items()):
    seeds = sorted(runs.get(t, {}))[:2]
    if len(seeds) < 1 or not has_bank(t) or str(lab.get('gate_label_on_faithful')).startswith('NO_ADMITTED'):
        continue
    status = [runs[t][s][2] for s in seeds]
    impl = str(lab.get('implementability_rating') or '').lower()
    if lab['plan_verdict'] == 'DEFECT':
        rows['D'].append(t)
    elif len(seeds) == 2 and any(x != 'pass' for x in status):
        rows['I'].append(t)
    elif len(seeds) == 2 and all(x == 'pass' for x in status) and impl not in ('low', 'easy'):
        rows['S'].append(t)
key = lambda st, t: hashlib.sha256(f'fg5-dev:{st}:{t}'.encode()).hexdigest()
take = {'I': 7, 'S': 3, 'D': 9}
chosen = []
for st in ('I', 'S', 'D'):
    for t in sorted(rows[st], key=lambda t: key(st, t))[:take[st]]:
        seeds = sorted(runs.get(t, {}))[:2]
        chosen.append({'task_id': f'lcb-atcoder-{t}', 'stratum': st, 'selection_hash': key(st, t),
                       'plan': runs[t][seeds[0]][3] if seeds else None,
                       'seeds': seeds, 'c_runs': {str(s): {'batch': runs[t][s][0], 'run_id': runs[t][s][1]} for s in seeds}})
assert all(len(set(runs[c['task_id'][12:]][s][3] for s in c['seeds'])) == 1 for c in chosen), 'plan differs across seeds'
doc = {'schema': 'csc2108-fg5-dev-v1', 'note': __doc__, 'eligible': {k: len(v) for k, v in rows.items()},
       'tasks': chosen}
out = S / 'plans' / 'f5-dev-cohort.json'
if out.exists():
    raise SystemExit(f'{out} exists; refusing to overwrite')
out.write_text(json.dumps(doc, indent=1), encoding='utf-8')
print(doc['eligible'])
for c in chosen:
    print(c['stratum'], c['task_id'], c['seeds'], [runs[c['task_id'][12:]][s][2] for s in c['seeds']], os.path.basename(c['plan']))
