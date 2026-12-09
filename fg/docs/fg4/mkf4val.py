"""FG4 outcome-blind validation cohort (fixed 2026-12-09 ~15:55 EST, before any FG4 outcome).
Pool: eligible, output-screen-passing test3/test4 AtCoder tasks that are NOT consumed (pool/consumed.json + the 13 FG3
pilot tasks) and NOT in the 103-task holdout reservation. Only hard tasks remain in usable numbers (mediums are all
reserved or consumed). Order: ascending sha256('2108:fg4-val:<difficulty>:<task_id>'); first 9 hard. Consumed after use."""
import hashlib, json
from pathlib import Path
S = Path(r'E:\CSC2108Local\fg3-study')
census = json.loads((S / 'pool' / 'census.json').read_text(encoding='utf-8'))
consumed = set(json.loads((S / 'pool' / 'consumed.json').read_text(encoding='utf-8'))['consumed'])
consumed |= {t['task_id'] for t in json.loads((S / 'plans' / 'pilot-cohort-fg3.json').read_text(encoding='utf-8'))['tasks']}
reserved = set(json.loads((S / 'plans' / 'holdout-reservation.json').read_text(encoding='utf-8'))['reserved_task_ids'])
pool = {}
for shard in ('test3.jsonl', 'test4.jsonl'):
    for t in census['shards'][shard]['eligible']:
        if t['screen_ok'] and t['task_id'] not in consumed and t['task_id'] not in reserved:
            pool.setdefault(t['difficulty'], []).append(t)
print({d: len(v) for d, v in pool.items()})
key = lambda t: hashlib.sha256(f"2108:fg4-val:{t['difficulty']}:{t['task_id']}".encode()).hexdigest()
hard = sorted(pool['hard'], key=key)[:9]
doc = {'schema': 'csc2108-fg4-validation-v1', 'note': __doc__, 'pool_counts': {d: len(v) for d, v in pool.items()},
       'tasks': [dict(task_id=t['task_id'], difficulty=t['difficulty'], shard=t['shard'], contest_date=t['contest_date'],
                      n_hidden=t['n_hidden'], selection_hash=key(t)) for t in hard], 'consumed': True}
(S / 'plans' / 'f4-validation-cohort.json').write_text(json.dumps(doc, indent=1), encoding='utf-8')
for t in doc['tasks']: print(t['task_id'], t['shard'], t['contest_date'][:10], t['n_hidden'])
assert not ({t['task_id'] for t in doc['tasks']} & reserved)
