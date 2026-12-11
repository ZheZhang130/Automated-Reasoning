"""FG5 outcome-blind validation cohort (fixed 2026-12-10 23:29 EST, before any FG5 review or outcome).
Pool: eligible, output-screen-passing test3/test4 AtCoder tasks that are NOT consumed (pool/consumed.json + the 13 FG3
pilot tasks + the 9 FG4 validation tasks) and NOT in the 103-task holdout reservation. Only 7 hard tasks remain (no
mediums; 14 easy). Order: ascending sha256('2108:fg5-val:<difficulty>:<task_id>'); first 6 hard (one hard task is left
unconsumed). Seeds 2108-2110. Hidden scores sealed until every validation arm has finished.
Run: python -I -X utf8 fg/docs/fg5/mkf5val.py [--prepare]   (from the repo root)"""
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
S = Path(r'E:\CSC2108Local\fg3-study')
census = json.loads((S / 'pool' / 'census.json').read_text(encoding='utf-8'))
consumed = set(json.loads((S / 'pool' / 'consumed.json').read_text(encoding='utf-8'))['consumed'])
consumed |= {t['task_id'] for t in json.loads((S / 'plans' / 'pilot-cohort-fg3.json').read_text(encoding='utf-8'))['tasks']}
consumed |= {t['task_id'] for t in json.loads((S / 'plans' / 'f4-validation-cohort.json').read_text(encoding='utf-8'))['tasks']}
reserved = set(json.loads((S / 'plans' / 'holdout-reservation.json').read_text(encoding='utf-8'))['reserved_task_ids'])
pool = {}
for shard in ('test3.jsonl', 'test4.jsonl'):
    for t in census['shards'][shard]['eligible']:
        if t['screen_ok'] and t['task_id'] not in consumed and t['task_id'] not in reserved:
            pool.setdefault(t['difficulty'], []).append(t)
counts = {d: len(v) for d, v in pool.items()}
print(counts)
key = lambda t: hashlib.sha256(f"2108:fg5-val:{t['difficulty']}:{t['task_id']}".encode()).hexdigest()
ordered = sorted(pool['hard'], key=key)
hard, left = ordered[:6], ordered[6:]
doc = {'schema': 'csc2108-fg5-validation-v1', 'note': __doc__, 'pool_counts': counts,
       'tasks': [dict(task_id=t['task_id'], difficulty=t['difficulty'], shard=t['shard'], contest_date=t['contest_date'],
                      n_hidden=t['n_hidden'], selection_hash=key(t)) for t in hard],
       'left_unconsumed_hard': [t['task_id'] for t in left], 'seeds': [2108, 2109, 2110], 'consumed': True}
assert not ({t['task_id'] for t in doc['tasks']} & reserved) and not ({t['task_id'] for t in doc['tasks']} & consumed)
out = S / 'plans' / 'f5-validation-cohort.json'
if out.exists():
    raise SystemExit(f'{out} exists; refusing to overwrite')
out.write_text(json.dumps(doc, indent=1), encoding='utf-8')
for t in doc['tasks']:
    print(t['task_id'], t['shard'], t['contest_date'][:10], t['n_hidden'])
specs = []
for t in doc['tasks']:
    short = t['task_id'].replace('lcb-atcoder-', '')
    for seed in doc['seeds']:
        run_id = f'f5v-c-{short}-C-s{seed}'
        specs.append({'run_id': run_id, 'task_id': t['task_id'], 'arm': 'C', 'seed': seed,
                      'state_id': f'f5v:{short}@{seed}', 'batch': 'f5v-c', 'study': str(S), 'cohort': 'fg5-validation-v1',
                      'plan': str(S / 'guidance' / 'pilot-plans-fg3' / f"{t['task_id']}.plan-v1.api.json"),
                      'output': str(S / 'runs' / 'f5v-c' / run_id)})
(S / 'plans' / 'f5v-c.specs.json').write_text(json.dumps(specs, indent=1), encoding='utf-8')
print('specs', len(specs))
if '--prepare' in sys.argv:
    from enhanced_de import tasks_v2
    for shard in sorted({t['shard'] for t in doc['tasks']}):
        ids = [t['task_id'] for t in doc['tasks'] if t['shard'] == shard]
        manifest = tasks_v2.prepare_tasks_v2(ids, S, shard_name=shard, host_root=Path(r'E:\CSC2108Local'))
        print('prepared', shard, sum(i in manifest['tasks'] for i in ids), 'of', len(ids))
