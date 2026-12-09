"""FG3 task pool: exposure audit, shard census, holdout reservation and fresh pilot draw.

    python -I -X utf8 fg/pool_fg3.py audit|census|reserve|pilot|prepare|specs

Run in that order. ``-I`` keeps the downloaded shard directory and the current directory off ``sys.path``.

Hidden tests are used only as the existing eligibility rule uses them: the hidden test COUNT, plus one boolean from
the output-size pre-screen (largest expected output <= 512 KiB). No hidden contents are stored or printed.
``pilot`` refuses to draw until the holdout reservation is committed in git.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enhanced_de import tasks_v2  # noqa: E402
from guided_agent import output_semantics  # noqa: E402
from guided_agent.common import LCB_REVISION, REPO, read_json, sha256_file, utc_now, write_json  # noqa: E402
from guided_agent.tasks import build_data_module, public_metadata  # noqa: E402

ROOT = Path(r'E:\CSC2108Local')
STUDY = ROOT / 'fg3-study'
POOL = STUDY / 'pool'
PLANS = STUDY / 'plans'
DOCS = REPO / 'fg' / 'docs' / 'fg3'
CONSUMED = POOL / 'consumed.json'
CENSUS = POOL / 'census.json'
RESERVATION = PLANS / 'holdout-reservation.json'
RESERVATION_COPY = DOCS / 'holdout-reservation.json'
PILOT = PLANS / 'pilot-cohort-fg3.json'

SHARDS = ('test3.jsonl', 'test4.jsonl', 'test5.jsonl', 'test6.jsonl')
SHA256 = tasks_v2.SHARD_SHA256
TEST3_MEDIUM_RESERVED = 10  # 6 primary for 20-medium manifests + 4 replacements; leaves 5 for the pilot
JUDGE_CAP_BYTES = 1024 * 1024
DIFFS = ('easy', 'medium', 'hard')
MIN_HIDDEN = 10
MAX_OUT_BYTES = 512 * 1024
PILOT_COUNTS = {'easy': 2, 'medium': 5, 'hard': 6}
ID_RE = re.compile(r'(?:abc|arc|agc)\d{3}_[a-h]')


def full_id(short):
    return 'lcb-atcoder-' + short


def ids_in(text):
    return {full_id(m) for m in ID_RE.findall(text)}


def order_key(stage, difficulty, task_id):
    return hashlib.sha256(f'2108:{stage}:{difficulty}:{task_id}'.encode()).hexdigest()


# --------------------------------------------------------------------------- 1. exposure audit
def audit():
    if RESERVATION.exists():
        raise SystemExit('consumed.json is the snapshot the reservation was built from; not overwriting it')
    sources = {}

    def add(name, ids):
        if ids:
            sources.setdefault(name, set()).update(ids)

    # Committed repository records (structured lists of tasks that were run or reserved for a run).
    for name in ('pilot', 'main', 'final'):
        add(f'repo:judge/manifests/{name}.json',
            {t['task_id'] for t in read_json(REPO / f'judge/manifests/{name}.json')['tasks']})
    add('repo:evaluation/data/exposure-registry.json',
        set().union(*(ids_in(k) for k in read_json(REPO / 'evaluation/data/exposure-registry.json')['tasks'])))
    val16 = read_json(REPO / 'enhanced_de/manifests/test5_val16.json')
    add('repo:enhanced_de/manifests/test5_val16.json (tasks)', {t['task_id'] for t in val16['tasks']})
    add('repo:enhanced_de/manifests/test5_val16.json (replacements)',
        {i for v in val16.get('replacements', {}).values() for i in v})
    for name in ('dev_cohorts.json', 'mutant_pool_final_main.json'):
        add(f'repo:enhanced_de/manifests/{name}',
            ids_in((REPO / 'enhanced_de/manifests' / name).read_text(encoding='utf-8')))
    pilot2 = ROOT / 'fg2-study/plans/pilot-cohort.json'
    add('local:fg2-study/plans/pilot-cohort.json', {t['task_id'] for t in read_json(pilot2)['tasks']})

    # Every study root on this host: task manifests and the names of prepared/run/dataset directories.
    for study in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        if study.name in ('cache', 'vendor', 'tools', 'tmp', 'backups', 'config'):
            continue
        for current, dirs, files in os.walk(study):
            rel = Path(current).relative_to(ROOT).as_posix()
            if rel.startswith('fg3-study/pool'):
                dirs[:] = []
                continue
            parts = Path(rel).parts
            kind = next((k for k in ('runs', 'bundles', 'hidden', 'tasks', 'public', 'evaluator_private',
                                     'guidance', 'banks') if k in parts[1:]), None)
            if kind:
                for entry in dirs + files:
                    add(f'local:{parts[0]} ({kind} entry names)', ids_in(entry))
            for entry in files:
                if entry == 'tasks-manifest.json':
                    add(f'local:{rel}/tasks-manifest.json',
                        set().union(set(), *(ids_in(k) for k in read_json(Path(current) / entry).get('tasks', {}))))
            if 'hidden' in parts:  # never descend into per-task hidden test directories
                dirs[:] = []

    consumed = set().union(*sources.values())

    # Cross-check: any ID mentioned anywhere else (reports, specs, selection files) that the structured set misses.
    mentions = {}

    def sweep(base, label):
        for current, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ('.git', 'hidden', 'cache', '.cache', 'vendor', 'node_modules',
                                                     'pool', 'tools', 'tmp', 'backups', '__pycache__')]
            for entry in files:
                path = Path(current) / entry
                if entry.startswith(('holdout-reservation', 'pilot-cohort-fg3', '02_TASK_POOL')):
                    continue
                if path.suffix not in ('.json', '.md', '.jsonl', '.log', '.py', '.txt', '.csv'):
                    continue
                try:
                    if path.stat().st_size > 20_000_000:
                        continue
                    found = ids_in(path.read_text(encoding='utf-8', errors='replace'))
                except OSError:
                    continue
                for task_id in found - consumed:
                    mentions.setdefault(task_id, set()).add(f'{label}/{path.relative_to(base).as_posix()}')

    sweep(REPO, 'repo')
    for study in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        if study.name not in ('cache', 'vendor', 'tools', 'tmp', 'backups', 'config'):
            sweep(study, f'local:{study.name}')

    doc = {'schema': 'csc2108-fg3-consumed-v1', 'created_utc': utc_now(), 'count': len(consumed),
           'sources': {k: {'count': len(v), 'task_ids': sorted(v)} for k, v in sorted(sources.items())},
           'consumed': sorted(consumed),
           'mentioned_elsewhere_not_consumed': {k: sorted(v)[:6] for k, v in sorted(mentions.items())}}
    write_json(CONSUMED, doc)
    print('consumed', len(consumed))
    for k, v in sorted(sources.items()):
        print(f'  {len(v):4d}  {k}')
    print('mentioned elsewhere but not in consumed set:', len(mentions))


# --------------------------------------------------------------------------- 2. census
def census():
    bd = build_data_module()
    out = {'schema': 'csc2108-fg3-census-v1', 'created_utc': utc_now(), 'hf_revision': LCB_REVISION,
           'rule': {'min_hidden': MIN_HIDDEN, 'screen_max_output_bytes': MAX_OUT_BYTES}, 'shards': {}}
    seen = {}
    for shard in SHARDS:
        path = ROOT / 'cache/lcb' / shard
        if not path.is_file():
            path = ROOT / 'eval-v2/cache' / shard
        digest = sha256_file(path)
        if digest != SHA256[shard]:
            raise SystemExit(f'{shard}: sha256 {digest} != pinned {SHA256[shard]}')
        tasks, reasons, dates, n_rows = [], {}, [], 0
        with path.open(encoding='utf-8') as stream:
            for line in stream:
                row = json.loads(line)
                n_rows += 1
                dates.append(row['contest_date'][:10])
                if row['platform'] != 'atcoder':
                    continue
                task_id = f"lcb-atcoder-{row['question_id']}"
                seen.setdefault(task_id, []).append(shard)
                public = json.loads(row['public_test_cases'])
                reason, n_hidden, screen_ok, over_cap = None, None, None, None
                if row['difficulty'] not in DIFFS:
                    reason = 'unknown_difficulty'
                elif not public:
                    reason = 'no_public_cases'
                else:
                    auto = output_semantics.classify(row['question_content'], [c['output'] for c in public])
                    if auto['needs_review'] or auto['auto_category'] != 'exact':
                        reason = 'output_semantics_cue'
                    else:
                        private = bd.decode_private(row['private_test_cases'])
                        n_hidden = len(private)
                        if n_hidden < MIN_HIDDEN:
                            reason = 'few_hidden'
                        else:
                            largest = max(len(c['output'].encode()) for c in private)
                            screen_ok, over_cap = largest <= MAX_OUT_BYTES, largest > JUDGE_CAP_BYTES
                        del private
                if reason:
                    reasons[reason] = reasons.get(reason, 0) + 1
                    continue
                tasks.append(public_metadata(row) | {'shard': shard, 'n_hidden': n_hidden, 'screen_ok': screen_ok,
                                                    'over_judge_cap': over_cap})
        atcoder_dates = sorted(t['contest_date'][:10] for t in tasks)
        out['shards'][shard] = {'sha256': digest, 'rows': n_rows, 'all_rows_contest_dates': [min(dates), max(dates)],
                                'eligible_contest_dates': [atcoder_dates[0], atcoder_dates[-1]],
                                'excluded_atcoder': reasons, 'eligible': tasks}
        print(shard, n_rows, 'rows', min(dates), max(dates), 'eligible',
              {d: sum(t['difficulty'] == d for t in tasks) for d in DIFFS}, 'screen_fail',
              [t['task_id'] for t in tasks if not t['screen_ok']])
    out['ids_in_more_than_one_shard'] = {k: v for k, v in seen.items() if len(v) > 1}
    write_json(CENSUS, out)
    table(out)


def table(doc=None):
    doc = doc or read_json(CENSUS)
    consumed = set(read_json(CONSUMED)['consumed'])
    for shard, info in doc['shards'].items():
        rows = info['eligible']
        for label, keep in (('rule', rows),
                            ('unconsumed', [t for t in rows if t['task_id'] not in consumed]),
                            ('unconsumed+screen', [t for t in rows if t['task_id'] not in consumed and t['screen_ok']])):
            print(f"{shard:12s} {label:18s}", {d: sum(t['difficulty'] == d for t in keep) for d in DIFFS})
        bad = [t for t in rows if t['task_id'] not in consumed and not t['screen_ok']]
        print(f"{shard:12s} screen failures: {len(bad)}, of which over the 1 MiB judge cap:",
              {d: sum(t['difficulty'] == d and t['over_judge_cap'] for t in bad) for d in DIFFS}, 'of',
              {d: sum(t['difficulty'] == d for t in bad) for d in DIFFS})
    print('duplicates across shards:', len(doc['ids_in_more_than_one_shard']))
    flagged = read_json(CONSUMED)['mentioned_elsewhere_not_consumed']
    eligible = {t['task_id']: s for s, i in doc['shards'].items() for t in i['eligible']}
    print('mentioned-but-not-consumed AND eligible:',
          {k: (eligible[k], v[:3]) for k, v in flagged.items() if k in eligible})


# --------------------------------------------------------------------------- 3. holdout reservation
def available(doc, consumed, shards, stage):
    """difficulty -> unconsumed eligible tasks of the shards, in the stage's deterministic hash order."""
    out = {d: [] for d in DIFFS}
    for shard in shards:
        for t in doc['shards'][shard]['eligible']:
            if t['task_id'] not in consumed:
                out[t['difficulty']].append(t | {'order_hash': order_key(stage, t['difficulty'], t['task_id'])})
    for d in DIFFS:
        out[d].sort(key=lambda t: t['order_hash'])
    return out


def row_of(t):
    return {k: t[k] for k in ('task_id', 'difficulty', 'shard', 'contest_date', 'n_hidden', 'order_hash')}


def summarize(tasks):
    dates = sorted(t['contest_date'][:10] for t in tasks)
    return {'n': len(tasks), 'split': {d: sum(t['difficulty'] == d for t in tasks) for d in DIFFS},
            'by_shard': {s: sum(t['shard'] == s for t in tasks) for s in sorted({t['shard'] for t in tasks})},
            'contest_date_range': [dates[0], dates[-1]]}


def reserve():
    if RESERVATION.exists() or RESERVATION_COPY.exists():
        raise SystemExit('reservation already exists; it is written once')
    if PILOT.exists():
        raise SystemExit('a pilot cohort already exists; the reservation must precede the draw')
    doc, consumed = read_json(CENSUS), set(read_json(CONSUMED)['consumed'])
    fresh = available(doc, consumed, ('test5.jsonl', 'test6.jsonl'), 'fg3-holdout')
    older = available(doc, consumed, ('test4.jsonl',), 'fg3-holdout')
    oldest = available(doc, consumed, ('test3.jsonl',), 'fg3-holdout')
    t3_medium = [t for t in oldest['medium'] if t['screen_ok']][:TEST3_MEDIUM_RESERVED]
    usable = {d: [t for t in fresh[d] if t['screen_ok']] for d in DIFFS}
    old_ok = {d: [t for t in older[d] if t['screen_ok']] for d in DIFFS}
    t4 = {'medium': old_ok['medium'][:20], 'easy': old_ok['easy'][:10], 'hard': old_ok['hard'][:10]}

    manifests = {}

    def manifest(name, quota, note):
        chosen, spares = [], {}
        for d in DIFFS:
            pool = usable[d] + (t4[d] if name != 'H-fresh' else [])
            if d == 'medium' and name in ('H-balanced', 'H-hard-heavy'):
                pool += t3_medium
            if len(pool) < quota[d]:
                raise SystemExit(f'{name}: only {len(pool)} {d} tasks, need {quota[d]}')
            chosen += pool[:quota[d]]
            spares[d] = [t['task_id'] for t in pool[quota[d]:]]
        manifests[name] = {'note': note, **summarize(chosen), 'tasks': [row_of(t) for t in chosen],
                           'replacement_order': spares}

    n_em = len(usable['easy']) + len(usable['medium'])
    manifest('H-fresh', {'easy': len(usable['easy']), 'medium': len(usable['medium']), 'hard': 60 - n_em},
             'test5+test6 only: every unconsumed screen-passing easy and medium, the rest hard in hash order.')
    manifest('H-balanced', {'easy': 20, 'medium': 20, 'hard': 20},
             '20/20/20: test5/test6 first in hash order, then reserved test4, then (mediums only) reserved test3.')
    manifest('H-recent', {'easy': 20, 'medium': len(usable['medium']) + len(t4['medium']),
                          'hard': 40 - len(usable['medium']) - len(t4['medium'])},
             'No test3: test4-test6 only, as many mediums as exist there; test5/test6 first.')
    manifest('H-hard-heavy', {'easy': 10, 'medium': 20, 'hard': 30},
             '10/20/30: test5/test6 first in hash order, then reserved test4, then (mediums only) reserved test3.')

    reserved_rows = [t for d in DIFFS for t in fresh[d]] + [t for d in DIFFS for t in t4[d]] + t3_medium
    record = {
        'schema': 'csc2108-fg3-holdout-v1', 'created_utc': utc_now(), 'hf_revision': LCB_REVISION,
        'shard_sha256': {s: SHA256[s] for s in SHARDS},
        'eligibility': 'AtCoder stdin, >=1 public case, output_semantics auto_category=="exact" with needs_review=='
                       f'False, n_hidden>={MIN_HIDDEN}, not in the consumed set; manifests additionally require the '
                       f'output-size screen (largest expected hidden output <= {MAX_OUT_BYTES} bytes).',
        'order': "ascending sha256('2108:fg3-holdout:<difficulty>:<task_id>'), task_id = full 'lcb-atcoder-...' id",
        'consumed_count': len(consumed),
        'consumed_sha256': hashlib.sha256('\n'.join(sorted(consumed)).encode()).hexdigest(),
        'reserved_task_ids': sorted(t['task_id'] for t in reserved_rows),
        'reserved': {
            'test5_test6_all_unconsumed_eligible': {d: [row_of(t) | {'screen_ok': t['screen_ok']} for t in fresh[d]]
                                                    for d in DIFFS},
            'test4_medium_primary_20': [row_of(t) for t in t4['medium']],
            'test4_easy_spare_10': [row_of(t) for t in t4['easy']],
            'test4_hard_spare_10': [row_of(t) for t in t4['hard']],
            'test4_skipped_by_screen': [t['task_id'] for d in DIFFS for t in older[d] if not t['screen_ok']],
            'test3_medium_shortfall_10': [row_of(t) for t in t3_medium],
        },
        'reserved_summary': summarize(reserved_rows),
        'deviation': f"test4 has only {len(t4['medium'])} screen-passing mediums (20 were intended), so 20-medium "
                     f"manifests need test3; {len(t3_medium)} test3 mediums are reserved by the same hash rule.",
        'candidate_manifests': manifests,
        'chosen_manifest': None,
        'caveats': [
            'Unexposed means: no record of use in this repository or under E:\\CSC2108Local on this host. Work on '
            'other machines without a committed record cannot be excluded.',
            'Training contamination of qwen3.5:9b (and of the frontier model) is unknown for every shard; older '
            'contests (test4) are plausibly at higher risk than test5/test6. Project exposure and training '
            'contamination are different things.',
            'The output-size screen does not validate hidden INPUTS against statement constraints.',
        ],
        'notes': {},
    }
    write_json(RESERVATION, record)
    write_json(RESERVATION_COPY, record)
    print('reserved', record['reserved_summary'])
    print('test5/6 usable', {d: len(usable[d]) for d in DIFFS}, 'test4 screen-ok',
          {d: len(old_ok[d]) for d in DIFFS})
    for name, m in manifests.items():
        print(name, m['split'], m['by_shard'], m['contest_date_range'])


def committed_reservation():
    """Commit hash that first added the repo copy; refuses if it is uncommitted or its task lists were changed."""
    def git(*args):
        return subprocess.run(['git', '-C', str(REPO), *args], capture_output=True, text=True, check=True,
                              encoding='utf-8').stdout.strip()

    rel = RESERVATION_COPY.relative_to(REPO).as_posix()
    commits = git('log', '--format=%H', '--', rel).splitlines()
    if not commits:
        raise SystemExit('commit the holdout reservation before drawing the pilot')
    first = json.loads(git('show', f'{commits[-1]}:{rel}'))
    if first['reserved_task_ids'] != read_json(RESERVATION)['reserved_task_ids']:
        raise SystemExit('reservation differs from the committed version')
    return commits[-1]


# --------------------------------------------------------------------------- 4. pilot
def pilot():
    if PILOT.exists():
        raise SystemExit(f'{PILOT} exists; the pilot is drawn once')
    commit = committed_reservation()
    doc, consumed = read_json(CENSUS), set(read_json(CONSUMED)['consumed'])
    reserved = set(read_json(RESERVATION)['reserved_task_ids'])
    taken_out = consumed | reserved
    first = available(doc, taken_out, ('test4.jsonl',), 'fg3-pilot')
    then = available(doc, taken_out, ('test3.jsonl',), 'fg3-pilot')  # only where test4 is exhausted
    pool = {d: first[d] + then[d] for d in DIFFS}
    chosen, skipped = [], []
    for diff, n in PILOT_COUNTS.items():
        taken = 0
        for t in pool[diff]:
            if taken == n:
                break
            if not t['screen_ok']:
                skipped.append({'task_id': t['task_id'], 'reason': 'hidden output near judge cap'})
                continue
            chosen.append(row_of(t))
            taken += 1
        if taken != n:
            raise SystemExit(f'only {taken} {diff} tasks available')
    record = {'schema': 'csc2108-fg3-pilot-v1', 'created_utc': utc_now(),
              'shard_sha256': {s: SHA256[s] for s in sorted({t['shard'] for t in chosen})}, 'reservation_commit': commit,
              'order': "unreserved test4 then unreserved test3, each ascending sha256('2108:fg3-pilot:<difficulty>:<task_id>')", 'counts': PILOT_COUNTS,
              'pool_counts': {d: len(pool[d]) for d in DIFFS}, **summarize(chosen), 'tasks': chosen,
              'skipped': skipped, 'consumed': True,
              'note': 'outcome-blind; CONSUMED by the FG3 pilot; exclude from any formal benchmark'}
    write_json(PILOT, record)
    write_json(DOCS / 'pilot-cohort-fg3.json', record)
    print(record['split'], record['contest_date_range'], skipped)
    for t in chosen:
        print(' ', t['difficulty'], t['task_id'], t['shard'], t['contest_date'][:10], t['n_hidden'])


def prepare():
    chosen = read_json(PILOT)['tasks']
    ids = [t['task_id'] for t in chosen]
    for shard in sorted({t['shard'] for t in chosen}):
        manifest = tasks_v2.prepare_tasks_v2([t['task_id'] for t in chosen if t['shard'] == shard], STUDY,
                                             shard_name=shard, host_root=ROOT)
    print('prepared', sum(i in manifest['tasks'] for i in ids), 'of', len(ids), '; manifest tasks',
          len(manifest['tasks']))


# --------------------------------------------------------------------------- 5. run-spec templates for pilot A and C
def specs():
    """pilot-c / pilot-a for fg.runner_fg, plus the equivalent official guided_agent plan for A."""
    ids = [t['task_id'] for t in read_json(PILOT)['tasks']]
    out = {}
    for batch, arm in (('pilot-c', 'C'), ('pilot-a', 'A')):
        rows = []
        for task_id in ids:
            short = task_id.replace('lcb-atcoder-', '')
            for seed in (2108, 2109, 2110):
                run_id = f'{batch}-{short}-{arm}-s{seed}'
                spec = {'run_id': run_id, 'task_id': task_id, 'arm': arm, 'seed': seed,
                        'state_id': f'P3:{short}@{seed}', 'batch': batch, 'study': str(STUDY),
                        'cohort': 'fg3-pilot-v1', 'output': str(STUDY / 'runs' / batch / run_id)}
                if arm == 'C':
                    spec['plan'] = str(STUDY / 'guidance' / 'pilot-plans-fg3' / f'{task_id}.plan-v1.api.json')
                rows.append(spec)
        write_json(PLANS / f'{batch}.specs.json', rows)
        out[batch] = len(rows)
    official = {'batch': 'pilot-a-official', 'cohort': 'fg3-pilot-v1', 'frozen': True, 'outer_timeout': 1000,
                'attempts': [{'task_id': t, 'condition': 'A', 'seed': s, 'variant': f's{s}', 'agent': 'frozen-v6'}
                             for t in ids for s in (2108, 2109, 2110)]}
    from guided_agent.integrity import validate_plan
    problems = validate_plan(official)
    if problems:
        raise SystemExit(problems)
    write_json(PLANS / 'pilot-a.guided-plan.json', official)
    print(out, 'official A plan', len(official['attempts']))


# --------------------------------------------------------------------------- 6. benchmark holdout preparation
def prepare_holdout():
    """python -I -X utf8 fg/pool_fg3.py prepare-holdout <H-fresh|H-balanced|H-recent|H-hard-heavy> [STUDY_ROOT]

    Builds the user-chosen candidate manifest of the committed reservation into the benchmark study root
    (judge/tasks, judge/hidden, bundles, tasks-manifest.json) and writes <study>/freeze/task-manifest.json, the file
    bound by fg.freeze_fg3 and preflight --task-manifest. Refuses duplicates, pilot overlap and unreserved tasks.
    """
    if len(sys.argv) < 3:
        raise SystemExit('usage: pool_fg3.py prepare-holdout <manifest name> [study root]')
    name = sys.argv[2]
    study = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / 'fg3-bench-study'
    res = read_json(RESERVATION)
    cands = res['candidate_manifests']
    if name not in cands:
        raise SystemExit(f'unknown manifest {name!r}; choose one of {sorted(cands)}')
    tasks = cands[name]['tasks']
    ids = [t['task_id'] for t in tasks]
    pilot_ids = {t['task_id'] for t in read_json(PILOT)['tasks']}
    if len(ids) != 60 or len(set(ids)) != 60:
        raise SystemExit(f'{name}: expected 60 unique tasks, got {len(ids)} ({len(set(ids))} unique)')
    if set(ids) & pilot_ids:
        raise SystemExit(f'{name}: overlaps the consumed FG3 pilot: {sorted(set(ids) & pilot_ids)}')
    if not set(ids) <= set(res['reserved_task_ids']):
        raise SystemExit(f'{name}: tasks outside the committed reservation')
    study.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for shard in sorted({t['shard'] for t in tasks}):
        manifest = tasks_v2.prepare_tasks_v2([t['task_id'] for t in tasks if t['shard'] == shard], study,
                                             shard_name=shard, host_root=ROOT)
    built = manifest.get('tasks', {}) if isinstance(manifest, dict) else {}
    missing = [i for i in ids if i not in built]
    if missing:
        raise SystemExit(f'not built: {missing}')
    doc = {'schema': 'csc2108-fg3-bench-task-manifest-v1', 'created_utc': utc_now(), 'manifest': name,
           'reservation_sha256': sha256_file(RESERVATION), 'split': cands[name].get('split'),
           'contest_date_range': cands[name].get('contest_date_range'),
           'tasks': [{'task_id': t['task_id'], 'difficulty': t['difficulty'], 'shard': t['shard'],
                      'public_sha256': built[t['task_id']].get('public_sha256'),
                      'hidden_sha256': built[t['task_id']].get('hidden_sha256')} for t in tasks],
           'replacement_order': cands[name].get('replacement_order'),
           'note': 'FG3 benchmark holdout chosen by the user; replacements only by the pre-registered arm-blind rule'}
    write_json(study / 'freeze' / 'task-manifest.json', doc)
    print('prepared', len(ids), name, '->', study / 'freeze' / 'task-manifest.json', doc['split'])


if __name__ == '__main__':
    commands = {'audit': audit, 'census': census, 'table': table, 'reserve': reserve, 'pilot': pilot,
                'prepare': prepare, 'specs': specs, 'prepare-holdout': prepare_holdout}
    commands[sys.argv[1]]()
