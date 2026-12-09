"""FG4 dev cohort (pre-registered 01_DESIGN_PREREG §3; fixed before any F4 run): 21 PPHF-type + 12 C-fail that never
pass public + 12 C-pass, hash-selected with sha256('fg4-dev:<stratum>:<state>'). Matched C = the C run each source
batch already pairs to (state_id kept from the source spec). Roles come from hidden outcomes (research labels only)."""
import hashlib, json, os
from pathlib import Path
S3 = Path(r'E:\CSC2108Local\fg3-study'); S2 = Path(r'E:\CSC2108Local\fg2-study'); S1 = Path(r'E:\CSC2108Local\fg-study')
def specs(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def key(stratum, s): return hashlib.sha256(f"fg4-dev:{stratum}:{s['task_id']}@{s['seed']}".encode()).hexdigest()
def public_statuses(run_dir):
    p = Path(run_dir) / 'attempts.jsonl'
    if not p.exists(): return None
    return [json.loads(l)['result'].get('status') for l in p.read_text(encoding='utf-8').splitlines() if l.strip()
            and json.loads(l)['result'].get('suite') == 'public']
def strip(s, role):
    return dict(task_id=s['task_id'], seed=int(s['seed']), state_id=s['state_id'], plan=s['plan'], role=role)
# 1. PPHF-type: all f3dv PPHF/late states + 4 pilot stress states
f3dv = specs(S3 / 'plans' / 'f3dv.specs.json')
pphf = [strip(s, s['role']) for s in f3dv if s['role'].startswith(('pphf', 'late'))]
pilot_c = {(s['task_id'], int(s['seed'])): s for s in specs(S3 / 'plans' / 'pilot-c.specs.json')}
for t, sd in (('abc372_f', 2109), ('abc372_f', 2110), ('arc182_e', 2108), ('arc182_e', 2110)):
    pphf.append(strip(pilot_c[(f'lcb-atcoder-{t}', sd)], 'pphf-pilot-stress'))
# 2. C-fail never public pass: g3d1 C-fail states (g2a/pg), cen3 C-fail, pilot G-trigger fails
cand = []
g3 = json.loads((S3 / 'plans' / 'g3-dev1-states.json').read_text(encoding='utf-8'))['states']
src_run = {'g2a': lambda t, sd: S1 / 'runs', 'pg': lambda t, sd: S2 / 'runs' / 'pc'}
for s in g3:
    if s['role'] != 'C-fail': continue
    short = s['task_id'].split('-')[-1]
    if s['source'] == 'pg':
        d = S2 / 'runs' / 'pc' / f"pc-{short}-C-s{s['seed']}"
    else:
        d = next((p for b in ('census', 'census2', 'census3') for p in [S1 / 'runs' / b / f"{b}-{short}-C-s{s['seed']}"] if p.exists()), None)
    st = public_statuses(d) if d else None
    if st is not None and 'pass' not in st and 'candidate_failure' in st:
        cand.append(strip(s, 'cfail-' + s['source']))
for s in specs(S3 / 'plans' / 'cen3.specs.json'):
    if s['seed'] not in (2120, 2121): continue
    st = public_statuses(Path(s['output']))
    ev = Path(s['output']).parent / 'eval' / f"{s['run_id']}.json"
    hidden_pass = json.loads(ev.read_text(encoding='utf-8'))['status'] == 'pass' if ev.exists() else None
    if st and 'pass' not in st and 'candidate_failure' in st and hidden_pass is False:
        cand.append(strip(s, 'cfail-cen3'))
for (tid, sd), s in pilot_c.items():
    st = public_statuses(Path(s['output']))
    if st and 'pass' not in st and 'candidate_failure' in st:
        cand.append(strip(s, 'cfail-pilot'))
cfail = sorted(cand, key=lambda s: key('cfail', s))[:12]
# 3. C-pass: 6 f3dv safety + 6 pilot passes (hidden pass in pilot-c; pilot-c eval is unsealed)
safety = sorted([strip(s, s['role']) for s in f3dv if s['role'].startswith('safety')], key=lambda s: key('cpass-f3dv', s))[:6]
pp = []
for (tid, sd), s in pilot_c.items():
    ev = Path(s['output']).parent / 'eval' / f"{s['run_id']}.json"
    if ev.exists() and json.loads(ev.read_text(encoding='utf-8'))['status'] == 'pass':
        pp.append(strip(s, 'cpass-pilot'))
cpass = safety + sorted(pp, key=lambda s: key('cpass-pilot', s))[:6]
states = pphf + cfail + cpass
assert len({(s['task_id'], s['seed']) for s in states}) == len(states)
(S3 / 'plans' / 'f4-dev-states.json').write_text(json.dumps({'note': __doc__, 'states': states}, indent=1), encoding='utf-8')
print(len(pphf), len(cand), len(cfail), len(cpass), len(states))
for s in cfail: print(' cfail', s['state_id'], s['role'])
for s in cpass: print(' cpass', s['state_id'], s['role'])
