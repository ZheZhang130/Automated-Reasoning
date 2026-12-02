"""Outcome-blind fresh pilot cohort for the FG2 follow-up (python -m fg.pilot_fg2 select|prepare).

Pool: AtCoder stdin tasks of the pinned test5.jsonl shard that pass the enhanced_de eligibility rule (exact-output,
no output-semantics cues, n_hidden >= 10, no overlap with final.json / the exposure registry), MINUS the 16 test5_val16
tasks and their listed replacements. Selection: sha256(2108:'fg2-pilot':difficulty:task_id) order, the first
2 easy / 3 medium / 5 hard. Judge-artifact pre-screen (uses only hidden-output SIZES, never contents): a task whose
largest expected hidden output exceeds 512 KiB (half the 1 MiB judge output cap) is skipped in favour of the next one.
Pilot tasks are recorded as consumed and must be excluded from any later formal benchmark.
"""
import hashlib
import sys
from pathlib import Path

from enhanced_de import tasks_v2
from guided_agent.common import REPO, read_json, utc_now, write_json
from guided_agent.tasks import build_data_module, rows_by_id

STUDY = Path(r'E:\CSC2108Local\fg2-study')
OUT = STUDY / 'plans' / 'pilot-cohort.json'
COUNTS = {'easy': 2, 'medium': 3, 'hard': 5}
SALT = 'fg2-pilot'
MAX_OUT_BYTES = 512 * 1024


def select():
    base = tasks_v2.select_test5_cohort(n_medium=10 ** 6, n_hard=10 ** 6)  # full eligible lists (medium/hard)
    val16 = read_json(REPO / 'enhanced_de' / 'manifests' / 'test5_val16.json')
    used = {t['task_id'] for t in val16['tasks']}
    used |= set(val16.get('replacements', {}).get('medium', [])) | set(val16.get('replacements', {}).get('hard', []))
    shard = tasks_v2.locate_shard_v2('test5.jsonl')
    rows = rows_by_id(shard)
    bd = build_data_module()
    # easy tasks are not returned by select_test5_cohort; re-apply the same rule for them.
    from guided_agent import output_semantics
    import json
    final_ids = {t['task_id'] for t in read_json(REPO / 'judge/manifests/final.json')['tasks']}
    exposure = REPO / 'evaluation/data/exposure-registry.json'
    exposed = set(read_json(exposure).get('tasks', {}).keys()) if exposure.exists() else set()
    pool = {'easy': [], 'medium': [], 'hard': []}
    for task_id, row in sorted(rows.items()):
        if row['platform'] != 'atcoder' or task_id in final_ids or task_id in exposed or task_id in used:
            continue
        public = json.loads(row['public_test_cases'])
        if not public:
            continue
        auto = output_semantics.classify(row['question_content'], [c['output'] for c in public])
        if auto['needs_review'] or auto['auto_category'] != 'exact':
            continue
        private = bd.decode_private(row['private_test_cases'])
        if len(private) < 10 or row['difficulty'] not in pool:
            continue
        h = hashlib.sha256(f'2108:{SALT}:{row["difficulty"]}:{task_id}'.encode()).hexdigest()
        max_out = max(len(c['output'].encode()) for c in private)
        pool[row['difficulty']].append((h, task_id, len(private), max_out))
    chosen, skipped = [], []
    for diff, n in COUNTS.items():
        for h, task_id, n_hidden, max_out in sorted(pool[diff]):
            if sum(1 for c in chosen if c['difficulty'] == diff) >= n:
                break
            if max_out > MAX_OUT_BYTES:
                skipped.append({'task_id': task_id, 'reason': 'hidden output near judge cap'})
                continue
            chosen.append({'task_id': task_id, 'difficulty': diff, 'n_hidden': n_hidden, 'selection_hash': h})
    doc = {'schema': 'csc2108-fg2-pilot-v1', 'created_utc': utc_now(), 'shard_sha256': tasks_v2.SHARD_SHA256['test5.jsonl'],
           'salt': SALT, 'counts': COUNTS, 'excluded_val16_and_replacements': sorted(used),
           'eligible_counts': {k: len(v) for k, v in pool.items()},
           'base_rule_eligible_counts': base['eligible_counts'], 'tasks': chosen, 'skipped': skipped,
           'note': 'outcome-blind; consumed by the FG2 pilot; exclude from any later formal benchmark'}
    write_json(OUT, doc)
    return doc


def prepare():
    doc = read_json(OUT)
    return tasks_v2.prepare_tasks_v2([t['task_id'] for t in doc['tasks']], STUDY, shard_name='test5.jsonl')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'select'
    res = select() if cmd == 'select' else prepare()
    if cmd == 'select':
        print(res['eligible_counts'], [(t['task_id'], t['difficulty']) for t in res['tasks']], res['skipped'])
    else:
        print('prepared', len(res) if hasattr(res, '__len__') else res)
