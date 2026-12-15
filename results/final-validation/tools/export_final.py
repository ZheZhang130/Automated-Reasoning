"""Build the sanitized final-validation results package from the private campaign root (stdlib only).

usage: python -I -X utf8 export_final.py <out_dir>

Everything committed is derived from sealed, scored and analyzed campaign artifacts. Task identities are replaced
by keyed opaque aliases (E01..E04, M01..M08, H01..H08); per-task content digests that could be matched against the
public dataset (statement, suite, judge and bundle hashes) are dropped; private paths become placeholders; model
payloads, prompts, candidate source and provider request IDs are never exported.
"""
import csv
import io
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fv_common as fc  # noqa: E402

DROP_KEYS = re.compile(r'(statement|suite|judge_task|bundle|public|tests|case|problem|title|contest|question)'
                       r'(_hashes|_sha256|_digest)?$|^(request_id|payload|text|messages|raw|raw_response|prompt|'
                       r'content|stdout|stderr|source|code|submission_text|plan_text|resume_key|cache_binding|'
                       r'path|cell_dir|cache_dir|attempt_dir|result_path|judge_namespace|run_id|output|study|'
                       r'root|error|input|expected|actual|stderr_tail|report|statement)$', re.I)
KEEP_HASH_KEYS = {'submission_sha256', 'result_sha256', 'campaign_sha256', 'cohort_sha256', 'seal_sha256',
                  'bindings_sha256', 'prompt_sha256', 'artifact_sha256', 'plan_artifact_sha256',
                  'plan_text_sha256', 'schedule_sha256', 'manifest_sha256', 'ticket_sha256', 'h_policy_sha256'}


class Sanitizer:
    def __init__(self, task_ids, alias):
        self.alias = alias
        self.regex = fc.id_regex(task_ids)
        lookup = {}
        for task in task_ids:
            for token in fc.id_tokens([task]):
                lookup[token.lower()] = alias[task]
        self.lookup = lookup
        roots = [fc.campaign_root(), fc.local_root(), Path(__file__).resolve().parents[2]]
        self.paths = []
        for root, label in zip(roots, ('<MONDAY_ROOT>', '<LOCAL_ROOT>', '<REPO_PARENT>')):
            raw = str(root)
            for variant in {raw, raw.replace('\\', '/'), raw.replace('\\', '\\\\')}:
                self.paths.append((re.compile(re.escape(variant), re.I), label))

    def text(self, value):
        for pattern, label in self.paths:
            value = pattern.sub(label, value)
        value = re.sub(r'C:(\\+|/)Users(\\+|/)[^\\/"\s]+', '<USER_HOME>', value, flags=re.I)
        return self.regex.sub(lambda m: self.lookup[m.group(0).lower()], value)

    def json(self, value, *, drop=True):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                skey = self.text(str(key))
                if drop and DROP_KEYS.search(str(key)) and str(key) not in KEEP_HASH_KEYS:
                    continue
                out[skey] = self.json(item, drop=drop)
            return out
        if isinstance(value, list):
            return [self.json(item, drop=drop) for item in value]
        if isinstance(value, str):
            return self.text(value)
        return value


def load_private():
    root = fc.campaign_root()
    key = fc.key_path().read_bytes()
    manifest = fc.read_json(root / 'monday_freeze_manifest.json')
    scoring = fc.read_json(root / 'scoring' / 'monday_scoring_binding.json')
    task_ids = list(manifest['cohort']['task_ids'])
    alias = fc.aliases(scoring, key)
    return root, manifest, scoring, task_ids, alias


def cell_rows(root, manifest, scoring, alias, scores_doc):
    """One outcome row per scheduled cell from the sealed result records and the frozen-judge scores."""
    seal = fc.read_json(root / 'queue' / 'decisions_sealed.json')
    scores = scores_doc['cells']
    rows = []
    for key in manifest['schedule']['cell_keys']:
        arm, task, seed = key.split('/')
        sealed = seal['cells'][key]
        record = fc.read_json(sealed['result_path'])
        score = scores.get(key) or {}
        usage_calls = record.get('calls') or record.get('api_calls') or []
        rows.append({
            'arm': arm, 'task': alias[task], 'stratum': scoring['tasks'][task]['difficulty'], 'seed': int(seed),
            'terminal_status': record.get('terminal_status'), 'exit_status': record.get('exit_status'),
            'operator_classification': sealed.get('operator_classification'),
            'accepted_stage': record.get('accepted_stage'),
            'submission_present': sealed.get('submission_sha256') is not None,
            'submission_sha256': sealed.get('submission_sha256'),
            'hidden_status': score.get('hidden_status'), 'hidden_pass': score.get('hidden_pass'),
            'attempts': record.get('attempt'), 'infra_retries': record.get('infra_retries'),
            'wall_seconds': record.get('wall_seconds'),
            'local_inference_seconds': record.get('local_inference_seconds'),
            'api_wait_seconds': record.get('api_wait_seconds'),
            'paid_requests': len(record.get('ledger_slots') or []),
        })
    return rows


def ledger_rows(root, alias):
    out = []
    for lane in ('fg', 'h'):
        book = fc.read_json(root / 'accounting' / lane / f'api-ledger-monday-{lane}.json')
        for row in book['requests']:
            usage = row.get('usage') or {}
            details = usage.get('prompt_tokens_details') or {}
            cdetails = usage.get('completion_tokens_details') or {}
            out.append({
                'lane': lane.upper(), 'ledger_index': row['ledger_index'], 'arm': row.get('arm'),
                'task': alias.get(row.get('task_id'), row.get('task_id')), 'seed': row.get('seed'),
                'turn': row.get('turn'), 'attempt': row.get('attempt'), 'kind': row.get('kind'),
                'state': row.get('state'), 'finish_reason': row.get('finish_reason'),
                'observed_model': row.get('observed_model'), 'reasoning_effort': row.get('reasoning_effort'),
                'max_completion_tokens': row.get('max_completion_tokens'),
                'input_tokens': usage.get('prompt_tokens'), 'cached_input_tokens': details.get('cached_tokens'),
                'output_tokens': usage.get('completion_tokens'),
                'reasoning_tokens': cdetails.get('reasoning_tokens'),
                'latency_seconds': row.get('latency_seconds'),
                'bound_usd_conservative': row.get('bound_usd_conservative'),
                'cost_usd_standard': row.get('cost_usd_standard'),
                'cost_usd_project_cached': row.get('cost_usd_project_cached'),
                'cost_usd_conservative': row.get('cost_usd_conservative'),
                'reserved_utc': row.get('reserved_utc'), 'completed_utc': row.get('completed_utc'),
            })
    return out


def write_csv(path, rows):
    if not rows:
        return
    buf = io.StringIO()
    fields = list(rows[0])
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    Path(path).write_text(buf.getvalue(), encoding='utf-8', newline='\n')


def main():
    out = Path(sys.argv[1])
    root, manifest, scoring, task_ids, alias = load_private()
    san = Sanitizer(task_ids, alias)
    analysis_dir = root / 'scoring' / 'analysis'
    (out / 'analysis').mkdir(parents=True, exist_ok=True)
    (out / 'data').mkdir(parents=True, exist_ok=True)
    (out / 'provenance').mkdir(parents=True, exist_ok=True)

    # 1. Registered analyzer outputs (text-level alias/path substitution keeps them byte-comparable otherwise).
    for path in sorted(analysis_dir.iterdir()):
        if path.is_file():
            (out / 'analysis' / path.name).write_text(san.text(path.read_text(encoding='utf-8')), encoding='utf-8',
                                                     newline='\n')

    # 2. Report and scores, structurally sanitized.
    report = fc.read_json(root / 'scoring' / 'monday_report.json')
    scores_doc = fc.read_json(root / 'scoring' / 'monday_hidden_scores.json')
    fc.write_json(out / 'data' / 'monday_report_sanitized.json', san.json(report))
    fc.write_json(out / 'data' / 'monday_hidden_scores_sanitized.json', san.json(scores_doc))

    # 3. Cell-level and ledger-level tables.
    cells = cell_rows(root, manifest, scoring, alias, scores_doc)
    write_csv(out / 'data' / 'cells.csv', cells)
    fc.write_json(out / 'data' / 'cells.json', cells)
    ledger = ledger_rows(root, alias)
    write_csv(out / 'data' / 'ledger_requests.csv', ledger)

    # 4. Task-cluster summary (aliases + strata only).
    clusters = defaultdict(lambda: defaultdict(list))
    for row in cells:
        clusters[(row['task'], row['stratum'])][row['arm']].append(row['hidden_pass'])
    cluster_rows = []
    for (task, stratum), arms in sorted(clusters.items()):
        entry = {'task': task, 'stratum': stratum}
        for arm in ('B', 'C+', 'G', 'H'):
            vals = arms.get(arm, [])
            entry[f'{arm}_pass'] = sum(v is True for v in vals)
            entry[f'{arm}_unresolved'] = sum(v is None for v in vals)
        cluster_rows.append(entry)
    write_csv(out / 'data' / 'task_clusters.csv', cluster_rows)

    # 5. Provenance (digests only, no per-task content hashes, no paths).
    seal = fc.read_json(root / 'queue' / 'decisions_sealed.json')
    plans = fc.read_json(root / 'plans' / 'monday_plan_bindings.json')
    prov = {
        'campaign_sha256': manifest['campaign_sha256'], 'freeze_created_utc': manifest['created_utc'],
        'git': {'head': manifest['git']['head'], 'dirty': manifest['git']['dirty']},
        'cohort': {k: manifest['cohort'][k] for k in ('binding_sha256', 'manifest_sha256', 'ticket_sha256',
                                                      'synthetic', 'task_count')},
        'h_policy': {'name': manifest['h_policy']['name'], 'sha256': manifest['h_policy']['sha256']},
        'c_plus_definition_sha256': manifest['c_plus_definition_sha256'],
        'contracts': manifest['contracts'],
        'environment': manifest['environment'],
        'budget_authority': manifest['budget']['authority'],
        'ledger_disclosure': manifest['budget']['disclosure'],
        'schedule': {k: manifest['schedule'][k] for k in ('arms', 'seeds', 'total_cells', 'api_lane_count',
                                                          'gpu_lane_count', 'schedule_sha256')},
        'fg_exec_files_sha256': manifest['fg_exec_files_sha256'],
        'h_source_sha256': manifest['h_source_sha256'],
        'plan_bindings': {'bindings_sha256': plans['bindings_sha256'], 'prompt_sha256': plans['prompt_sha256'],
                          'model': plans['model'], 'effort': plans['effort'],
                          'max_completion_tokens': plans['max_completion_tokens'],
                          'plan_count': plans['plan_count'], 'cell_binding_count': plans['cell_binding_count']},
        'decisions_seal': {'seal_sha256': seal['seal_sha256'], 'decisions_sealed_utc': seal['decisions_sealed_utc'],
                           'total_cells': seal['total_cells'],
                           'file_sha256': fc.sha256_file(root / 'queue' / 'decisions_sealed.json')},
        'artifact_sha256': {name: fc.sha256_file(root / rel) for name, rel in (
            ('monday_freeze_manifest.json', 'monday_freeze_manifest.json'),
            ('monday_hidden_scores.json', 'scoring/monday_hidden_scores.json'),
            ('monday_report.json', 'scoring/monday_report.json'),
            ('monday_plan_bindings.json', 'plans/monday_plan_bindings.json'),
            ('api-ledger-monday-fg.json', 'accounting/fg/api-ledger-monday-fg.json'),
            ('api-ledger-monday-h.json', 'accounting/h/api-ledger-monday-h.json'))},
        'analysis_sha256': {p.name: fc.sha256_file(p) for p in sorted(analysis_dir.iterdir()) if p.is_file()},
    }
    fc.write_json(out / 'provenance' / 'campaign_attestation.json', san.json(prov, drop=False))

    # 6. Operator resolutions (keys replaced by opaque cell labels; evidence kept, paths/IDs sanitized).
    res = fc.read_json(root / 'queue' / 'operator' / 'operator_resolutions.json')
    labelled = {}
    for key, value in res['cells'].items():
        arm, task, seed = key.split('/')
        labelled[f'{arm}/{alias[task]}/{seed}'] = value
    fc.write_json(out / 'provenance' / 'operator_resolutions.json',
                  san.json({'schema': res['schema'], 'sha256_private': res['sha256'], 'cells': labelled,
                            'history': res.get('history', [])}, drop=False))
    seal_summary = {k: seal[k] for k in ('schema', 'total_cells', 'dispatcher_completed_cells', 'terminal_cells',
                                         'seal_writer', 'seal_sha256', 'decisions_sealed_utc',
                                         'operator_resolution_sha256') if k in seal}
    seal_summary['operator_classified_cells'] = {
        f"{k.split('/')[0]}/{alias[k.split('/')[1]]}/{k.split('/')[2]}": v
        for k, v in (seal.get('operator_classified_cells') or {}).items()}
    seal_summary['unresolved_cells'] = [
        f"{k.split('/')[0]}/{alias[k.split('/')[1]]}/{k.split('/')[2]}" for k in seal.get('unresolved_cells') or []]
    fc.write_json(out / 'provenance' / 'decisions_seal_summary.json', seal_summary)
    print(json.dumps({'cells': len(cells), 'ledger_rows': len(ledger), 'clusters': len(cluster_rows),
                      'outcomes': {f'{a}:{h}': n for (a, h), n in Counter((r['arm'], r['hidden_pass']) for r in cells).items()}}, default=str))


if __name__ == '__main__':
    main()
