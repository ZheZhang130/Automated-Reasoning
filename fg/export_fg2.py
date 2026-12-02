"""Export sanitized FG2 evidence into ``results/fg2-exploration/`` (``python -m fg.export_fg2``).

Mirrors ``fg/export_sanitized.py`` for the FG2 session.

Exported (all passed through ``guided_agent.privacy.sanitize`` and verified by ``privacy.scan``):
  - ``runs.analysis.json``: per-run process/pairing/outcome records (``fg.analyze_fg2``, hidden pass counts only)
  - ``economics.json``: per-arm cold/amortized economics & ledger reconciliation (``fg.economics_fg2``)
  - ``runs/<batch>/<run_id>.json``: compact allowlisted per-run records (no ``host_identity``)
  - ``g2_messages/<batch>/<run_id>.json``: G2 delivered messages, bodies, and raw frontier responses
  - ``f2_messages/<batch>/<run_id>.json``: F2 delivered messages, bodies, and raw frontier responses
  - ``c2_artifacts/``, ``g2_artifacts/``, ``f2_artifacts/``: sanitized frontier artifacts
  - ``pilot_plans/``: sanitized FG2 pilot ``plan-v1`` artifacts
  - ``f2_spec_bundles/``: statement-only lean F2 spec bundles (NEVER compiled ``*.bank.json``)
  - ``plans/`` & ``reports/``: sanitized FG2 specs, pilot cohort metadata, and Markdown reports
  - ``api-ledger-fg2.sanitized.json``: sanitized FG2 paid-API ledger
  - ``MANIFEST.json``: schema, timestamp, batches, exclusion list, and sha256 checksums

Explicitly NOT exported:
  - hidden tests or expected outputs
  - trajectories (``trajectory.json``) or Ollama response logs (``ollama-responses.json``)
  - compiled banks (``*.bank.json`` with materialized inputs)
  - candidate submissions (``submission.py`` / ``solution.py``)
  - ``host_identity``
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from guided_agent import privacy
from guided_agent.common import REPO, sha256_file, utc_now, write_json

from . import analyze_fg2, economics_fg2

DEFAULT_OUT = REPO / 'results' / 'fg2-exploration'

RESULT_KEYS = (
    'run_id', 'task_id', 'arm', 'condition', 'state_id', 'cohort', 'seed', 'batch',
    'exit_status', 'raw_exit_status', 'setup_error', 'submission_sha256',
    'n_actions', 'n_repairs', 'wall_seconds', 'local_coding_seconds',
    'local_coding_seconds_net', 'frontier_wait_seconds', 'verification_seconds',
    'spec_author_seconds', 'format_errors', 'model_calls', 'model_digest',
    'public_trace', 'guidance', 'interface', 'plan_provenance', 'source',
)

EXCLUDED_CATEGORIES = (
    'hidden_tests',
    'expected_outputs',
    'trajectories',
    'ollama_responses',
    'compiled_banks',
    'submissions',
    'host_identity',
)

FORBIDDEN_FILENAMES = (
    'trajectory.json',
    'ollama-responses.json',
    'submission.py',
    'solution.py',
)

FORBIDDEN_JSON_KEYS = ('host_identity',)


def _discover_batches(fg2_study: Path) -> list[str]:
    runs_dir = fg2_study / 'runs'
    if not runs_dir.is_dir():
        return []
    out: list[str] = []
    for p in sorted(runs_dir.iterdir()):
        if not p.is_dir():
            continue
        if p.name.startswith('fg-int-') or p.name.startswith('.'):
            continue
        if any(p.glob('*/result.json')):
            out.append(p.name)
    return out


def _compact_g(g: dict) -> dict:
    out = {k: v for k, v in g.items() if k != 'observations'}
    if isinstance(out.get('interventions'), list):
        out['interventions'] = [
            {k: v for k, v in iv.items() if k != 'packet'} if isinstance(iv, dict) else iv
            for iv in out['interventions']
        ]
    return out


def _compact_f2(f2: dict) -> dict:
    skip = {'observations'}
    out = {k: v for k, v in f2.items() if k not in skip}
    if isinstance(out.get('gate_runs'), list):
        compact_runs = []
        for gr in out['gate_runs']:
            if not isinstance(gr, dict):
                continue
            item = {k: gr.get(k) for k in (
                'seq', 'mode', 'delivery_policy', 'source_sha256', 'candidate_sha256', 'judged_sha256',
                'fired', 'reason', 'violation_kind', 'passed', 'cached', 'suppressed_by_cap',
                'delivery_kind', 'delivery_index', 'delivery_count', 'counts', 'max_elapsed_s',
                'workspace_files_written', 'seconds', 'sandbox_error',
            ) if k in gr}
            ff = gr.get('first_failure')
            if isinstance(ff, dict):
                item['first_failure'] = {
                    k: ff.get(k) for k in (
                        'reason', 'violation_kind', 'suite', 'post_id', 'post_text', 'detail',
                        'relation', 'shrunk', 'elapsed_s', 'returncode', 'input_bytes', 'input_sha256',
                    ) if k in ff
                }
            compact_runs.append(item)
        out['gate_runs'] = compact_runs
    return out


def _write_json_sanitized(path: Path, data: Any, exported: list[Path]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = privacy.sanitize(data)
    write_json(path, clean)
    exported.append(path)


def _copy_json_sanitized(src: Path, dst: Path, exported: list[Path]) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    privacy.copy_sanitized_json(src, dst)
    exported.append(dst)


def _write_text_sanitized(src: Path, dst: Path, exported: list[Path]) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    text = privacy.sanitize_text(src.read_text(encoding='utf-8'))
    dst.write_text(text, encoding='utf-8', newline='\n')
    exported.append(dst)


def _contains_forbidden_key(obj: Any) -> str | None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_JSON_KEYS:
                return k
            found = _contains_forbidden_key(v)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _contains_forbidden_key(item)
            if found:
                return found
    return None


def _verify_exports(exported: list[Path], out_dir: Path, *, scan_docs: bool = True) -> None:
    leaks = []
    for p in exported:
        name = p.name.lower()
        if name in FORBIDDEN_FILENAMES or name.endswith('.bank.json'):
            raise RuntimeError(f'Refusing export of forbidden artifact: {p}')
        text = p.read_text(encoding='utf-8')
        hits = privacy.scan(text)
        if hits:
            leaks.append({'file': str(p), 'hits': hits[:5]})
        if p.suffix.lower() == '.json':
            parsed = json.loads(text)
            bad_key = _contains_forbidden_key(parsed)
            if bad_key:
                raise RuntimeError(f'Exported JSON {p} contains forbidden key {bad_key!r}')
    if scan_docs:
        docs_dir = REPO / 'fg' / 'docs' / 'fg2'
        if docs_dir.is_dir():
            for md in sorted(docs_dir.rglob('*.md')):
                hits = privacy.scan(md.read_text(encoding='utf-8'))
                if hits:
                    leaks.append({'file': str(md), 'hits': hits[:5]})
    if leaks:
        raise RuntimeError(f'Privacy scan failed on {len(leaks)} file(s): {leaks[:3]}')


def export_all(
    *,
    fg2_study: Path | None = None,
    fg1_study: Path | None = None,
    out_dir: Path | None = None,
    batches: list[str] | tuple[str, ...] | None = None,
    scan_docs: bool = True,
) -> dict:
    """Export all sanitized FG2 artifacts and write ``MANIFEST.json`` with sha256 checksums."""
    s2 = Path(fg2_study) if fg2_study is not None else analyze_fg2.FG2_STUDY
    s1 = Path(fg1_study) if fg1_study is not None else analyze_fg2.FG1_STUDY
    out = Path(out_dir) if out_dir is not None else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)

    batch_list = list(batches) if batches is not None else _discover_batches(s2)
    exported: list[Path] = []

    if batch_list:
        rows = analyze_fg2.collect(batch_list, fg2_study=s2, fg1_study=s1)
        _write_json_sanitized(out / 'runs.analysis.json', rows, exported)

        econ = economics_fg2.summarize(batch_list, fg2_study=s2, fg1_study=s1)
        _write_json_sanitized(out / 'economics.json', econ, exported)

        for batch in batch_list:
            bname, bdir, _ = analyze_fg2.resolve_batch_dir(batch, fg2_study=s2, fg1_study=s1)
            for rp in sorted(bdir.glob('*/result.json')):
                if '.incomplete-' in rp.parent.name:
                    continue
                rec = json.loads(rp.read_text(encoding='utf-8'))
                run_id = rec['run_id']
                compact: dict[str, Any] = {k: rec.get(k) for k in RESULT_KEYS}
                if rec.get('g'):
                    compact['g'] = _compact_g(rec['g'])
                if rec.get('f2'):
                    compact['f2'] = _compact_f2(rec['f2'])
                if rec.get('f_gate'):
                    compact['f_gate'] = rec['f_gate']
                if rec.get('lb'):
                    compact['lb'] = rec['lb']

                ev_path = bdir / 'eval' / f'{run_id}.json'
                if ev_path.is_file():
                    e = json.loads(ev_path.read_text(encoding='utf-8'))
                    compact['hidden'] = {
                        k: e.get(k) for k in ('status', 'passed', 'total', 'verdict_counts', 'submission_sha256')
                    }
                _write_json_sanitized(out / 'runs' / bname / f'{run_id}.json', compact, exported)

                # G2 delivered messages (rev 1 + any rev2+)
                g2_dir = rp.parent / 'g2'
                if g2_dir.is_dir():
                    g2_files = []
                    if (g2_dir / 'g2.json').is_file():
                        g2_files.append((1, g2_dir / 'g2.json'))
                    for rev_dir in sorted(g2_dir.glob('rev*')):
                        if (rev_dir / 'g2.json').is_file():
                            g2_files.append((rev_dir.name, rev_dir / 'g2.json'))
                    if g2_files:
                        msgs = []
                        for slot, gp in g2_files:
                            gd = json.loads(gp.read_text(encoding='utf-8'))
                            msgs.append({
                                'slot': slot,
                                'delivered_message': gd.get('delivered_message'),
                                'body': gd.get('body'),
                                'raw': gd.get('raw'),
                                'decision': (gd.get('entry') or {}).get('decision'),
                                'defect_class': (gd.get('entry') or {}).get('defect_class'),
                            })
                        payload = msgs[0] if len(msgs) == 1 else {'interventions': msgs}
                        _write_json_sanitized(out / 'g2_messages' / bname / f'{run_id}.json', payload, exported)

                # F2 delivered messages
                f2_dir = rp.parent / 'f2'
                if f2_dir.is_dir():
                    f2_arts = sorted(f2_dir.glob('f2_*.json'))
                    if f2_arts:
                        f2_msgs = []
                        for fp in f2_arts:
                            fd = json.loads(fp.read_text(encoding='utf-8'))
                            reply = fd.get('reply') or {}
                            f2_msgs.append({
                                'file': fp.name,
                                'prompt_id': fd.get('prompt_id'),
                                'prompt_sha256': fd.get('prompt_sha256'),
                                'decision': fd.get('decision'),
                                'defect_class': fd.get('defect_class'),
                                'delivered_message': fd.get('delivered_message'),
                                'delivered_body': fd.get('delivered_body'),
                                'raw': reply.get('text'),
                                'raw_sha256': fd.get('raw_sha256'),
                                'message_sha256': fd.get('message_sha256'),
                                'cache_hit': fd.get('cache_hit'),
                            })
                        payload = f2_msgs[0] if len(f2_msgs) == 1 else {'augmentations': f2_msgs}
                        _write_json_sanitized(out / 'f2_messages' / bname / f'{run_id}.json', payload, exported)

    # Frontier artifacts: C2, G2, F2
    for sub, dst_sub in (('c2', 'c2_artifacts'), ('g2', 'g2_artifacts'), ('f2', 'f2_artifacts')):
        src_root = s2 / 'artifacts' / sub
        if src_root.is_dir():
            for src in sorted(src_root.glob('*/*.json')):
                _copy_json_sanitized(src, out / dst_sub / src.parent.name / src.name, exported)

    # Pilot plan-v1 artifacts (not raw .response.json duplicates)
    pilot_plans = s2 / 'guidance' / 'pilot-plans'
    if pilot_plans.is_dir():
        for src in sorted(pilot_plans.glob('*.plan-v1.api.json')):
            _copy_json_sanitized(src, out / 'pilot_plans' / src.name, exported)

    # Statement-only F2 spec bundles (explicitly exclude compiled *.bank.json)
    f2_banks_root = s2 / 'banks' / 'f2'
    if f2_banks_root.is_dir():
        for kind_dir in sorted(f2_banks_root.iterdir()):
            bdir = kind_dir / 'bundles'
            if bdir.is_dir():
                for src in sorted(bdir.glob('*.json')):
                    if src.name.endswith('.bank.json'):
                        continue
                    _copy_json_sanitized(src, out / 'f2_spec_bundles' / kind_dir.name / src.name, exported)

    # FG2 plans / specs (pilot cohort + FG2 batch specs)
    plans_dir = s2 / 'plans'
    if plans_dir.is_dir():
        for name in ('pilot-cohort.json', 'det3.json', 'pc.specs.json', 'g2a.specs.json'):
            p = plans_dir / name
            if p.is_file():
                _copy_json_sanitized(p, out / 'plans' / p.name, exported)
        for p in sorted(plans_dir.glob('f2*.specs.json')) + sorted(plans_dir.glob('g2*.specs.json')) + sorted(plans_dir.glob('pilot*.specs.json')):
            dst = out / 'plans' / p.name
            if dst not in exported:
                _copy_json_sanitized(p, dst, exported)

    # Reports (markdown and F2 spec plans)
    reports_dir = s2 / 'reports'
    if reports_dir.is_dir():
        for src in sorted(reports_dir.glob('*.md')):
            _write_text_sanitized(src, out / 'reports' / src.name, exported)
        f2_rep = reports_dir / 'f2'
        if f2_rep.is_dir():
            for src in sorted(f2_rep.glob('*.specs.json')) + sorted(f2_rep.glob('*.md')):
                dst = out / 'reports' / 'f2' / src.name
                if src.suffix == '.json':
                    _copy_json_sanitized(src, dst, exported)
                else:
                    _write_text_sanitized(src, dst, exported)

    # Sanitized ledger
    ledger = s2 / 'api-ledger-fg2.json'
    if ledger.is_file():
        _copy_json_sanitized(ledger, out / 'api-ledger-fg2.sanitized.json', exported)

    _verify_exports(exported, out, scan_docs=scan_docs)

    manifest = {
        'schema': 'csc2108-fg2-export-v1',
        'created_utc': utc_now(),
        'batches': batch_list,
        'excluded_categories': list(EXCLUDED_CATEGORIES),
        'files': {str(p.relative_to(out)).replace('\\', '/'): sha256_file(p) for p in sorted(set(exported))},
    }
    write_json(out / 'MANIFEST.json', manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Export sanitized FG2 evidence and write MANIFEST.json.')
    parser.add_argument('--batches', nargs='*', default=None, help='Explicit batch names (defaults to all FG2 batches).')
    parser.add_argument('--out', default=None, help=f'Output directory (default: {DEFAULT_OUT}).')
    parser.add_argument('--fg2-study', default=None, help='Override FG2 study root.')
    parser.add_argument('--fg1-study', default=None, help='Override FG1 overnight study root.')
    parser.add_argument('--no-scan-docs', action='store_true', help='Skip scanning repo fg/docs/fg2/*.md.')
    args = parser.parse_args(argv)

    manifest = export_all(
        fg2_study=Path(args.fg2_study) if args.fg2_study else None,
        fg1_study=Path(args.fg1_study) if args.fg1_study else None,
        out_dir=Path(args.out) if args.out else DEFAULT_OUT,
        batches=args.batches,
        scan_docs=not args.no_scan_docs,
    )
    print(f"{len(manifest['files'])} files exported to {args.out or DEFAULT_OUT} (batches={manifest['batches']})")
    return 0


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    raise SystemExit(main())
