"""Export sanitized F/G evidence into results/fg-exploration/ (python -m fg.export_sanitized).

Exported: per-run process/outcome records (`fg.analyze_fg` rows, which carry hidden pass COUNTS only), compact per-run
F gate and G controller records, G frontier artifacts (bound to public evidence) and delivered messages, statement-only
D2 API bundles, specs/cohort files, report tables and the sanitized API ledger. NOT exported: hidden tests or expected
outputs, trajectories, Ollama logs, compiled banks (materialized inputs), submissions, host identity. Every exported
file passes `guided_agent.privacy.scan`.
"""
import json
import os
from pathlib import Path

from guided_agent import privacy
from guided_agent.common import REPO, sha256_file, utc_now, write_json

from .analyze_fg import collect

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
OUT = REPO / 'results' / 'fg-exploration'
BATCHES = ('det1', 'det2', 'census', 'census2', 'census3', 'f1', 'f2', 'g1', 'gsafe', 'probe-lb', 'g1r', 'probe-r0',
           'fext', 'fext2')
RESULT_KEYS = ('run_id', 'task_id', 'arm', 'condition', 'state_id', 'seed', 'batch', 'exit_status', 'raw_exit_status',
               'submission_sha256', 'n_actions', 'n_repairs', 'wall_seconds', 'local_coding_seconds',
               'local_coding_seconds_net', 'frontier_wait_seconds', 'verification_seconds', 'format_errors',
               'model_calls', 'model_digest', 'public_trace', 'guidance', 'interface', 'plan_provenance', 'source')


def _write(path, data, exported):
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, privacy.sanitize(data))
    exported.append(path)


def export_all():
    exported = []
    batches = [b for b in BATCHES if (STUDY / 'runs' / b).is_dir()]
    rows = collect(batches)
    _write(OUT / 'runs.analysis.json', rows, exported)
    for batch in batches:
        for rp in sorted((STUDY / 'runs' / batch).glob('*/result.json')):
            if '.incomplete-' in str(rp):
                continue
            rec = json.loads(rp.read_text(encoding='utf-8'))
            compact = {k: rec.get(k) for k in RESULT_KEYS}
            if rec.get('f_gate'):
                compact['f_gate'] = rec['f_gate']
            if rec.get('g'):
                compact['g'] = {k: v for k, v in rec['g'].items() if k != 'observations'}
            if rec.get('lb'):
                compact['lb'] = rec['lb']
            ev = rp.parent.parent / 'eval' / f"{rec['run_id']}.json"
            if ev.exists():
                e = json.loads(ev.read_text(encoding='utf-8'))
                compact['hidden'] = {k: e.get(k) for k in ('status', 'passed', 'total', 'verdict_counts',
                                                           'submission_sha256')}
            _write(OUT / 'runs' / batch / f"{rec['run_id']}.json", compact, exported)
            gj = rp.parent / 'g' / 'g.json'
            if gj.exists():
                g = json.loads(gj.read_text(encoding='utf-8'))
                _write(OUT / 'g_messages' / batch / f"{rec['run_id']}.json",
                       {k: g.get(k) for k in ('delivered_message', 'body', 'raw')}, exported)
    for src in sorted((STUDY / 'artifacts' / 'g').glob('*/*.json')):
        dst = OUT / 'g_artifacts' / src.parent.name / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        privacy.copy_sanitized_json(src, dst)
        exported.append(dst)
    for src in sorted((STUDY / 'banks' / 'd2-api-bundles').glob('*.bundle.json')):
        dst = OUT / 'd2_api_bundles' / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        privacy.copy_sanitized_json(src, dst)
        exported.append(dst)
    for src in sorted((STUDY / 'plans').glob('*.json')):
        dst = OUT / 'plans' / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        privacy.copy_sanitized_json(src, dst)
        exported.append(dst)
    for src in sorted((STUDY / 'reports').glob('*.md')) + sorted((STUDY / 'reports' / 'f-offline').glob('*.md')):
        dst = OUT / 'reports' / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(src.read_text(encoding='utf-8'), encoding='utf-8')
        exported.append(dst)
    ledger = STUDY / 'api-ledger-fg.json'
    if ledger.exists():
        dst = OUT / 'api-ledger-fg.sanitized.json'
        privacy.copy_sanitized_json(ledger, dst)
        exported.append(dst)
    leaks = []
    for f in exported + sorted((REPO / 'fg' / 'docs').rglob('*.md')) + [REPO / 'fg' / 'README.md']:
        hits = privacy.scan(f.read_text(encoding='utf-8'))
        if hits:
            leaks.append({'file': str(f), 'hits': hits[:5]})
    if leaks:
        raise RuntimeError(f'Privacy scan failed on {len(leaks)} file(s): {leaks[:3]}')
    manifest = {'schema': 'csc2108-fg-export-v1', 'created_utc': utc_now(), 'batches': batches,
                'files': {str(p.relative_to(OUT)).replace('\\', '/'): sha256_file(p) for p in exported}}
    write_json(OUT / 'MANIFEST.json', manifest)
    return manifest


if __name__ == '__main__':
    m = export_all()
    print(len(m['files']), 'files exported to', OUT)
