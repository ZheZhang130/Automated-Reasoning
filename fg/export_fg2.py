"""Export sanitized FG2 evidence into ``results/fg2-exploration/`` (``python -m fg.export_fg2``).

Mirrors ``fg/export_sanitized.py`` for the FG2 session.

Exported (all passed through ``guided_agent.privacy.sanitize``, study/repo path normalization
to relocatable placeholders ``<STUDY>``/``<FG1_STUDY>``/``<REPO>``, and verified by ``privacy.scan``):
  - ``runs.analysis.json``: per-run process/pairing/outcome/validity records (``fg.analyze_fg2``, hidden pass counts only)
  - ``economics.json``: per-arm cold/amortized economics, pilot full-population breakdown & ledger reconciliation
  - ``batch_provenance.json``: per-batch runner commit/phase provenance (from ``ops-logs/chains.log`` & A4/A6),
    configured/observed models, local model digests, prompt hashes, and spec file hashes
  - ``runs/<batch>/<run_id>.json``: compact allowlisted per-run records (no ``host_identity``)
  - ``g2_messages/<batch>/<run_id>.json``: G2 delivered messages, bodies, and raw frontier responses
  - ``f2_messages/<batch>/<run_id>.json``: F2 delivered messages, bodies, and raw frontier responses
    (NOTE: ``F2-oracle-replan`` messages intentionally include frontier-authored, statement-only
    bounded-oracle example outputs; delivered reviews may quote candidate code fragments; none
    contain benchmark hidden data)
  - ``c2_artifacts/``, ``g2_artifacts/``, ``f2_artifacts/``: sanitized frontier artifacts
  - ``pilot_plans/``: sanitized FG2 pilot ``plan-v1`` artifacts
  - ``f2_spec_bundles/``: frontier-authored, statement-only lean F2 property spec bundles
    (includes statement-derived ``module_code`` with stubbed ``reference_small``; NEVER compiled ``*.bank.json``)
  - ``plans/`` & ``reports/``: sanitized FG2 specs, pilot cohort metadata, and current Markdown reports
  - ``api-ledger-fg2.sanitized.json``: sanitized FG2 paid-API ledger
  - ``MANIFEST.json``: schema, timestamp, batches, export policy, exclusion list, and sha256 checksums

Explicitly NOT exported:
  - benchmark hidden tests or hidden judge expected outputs
  - trajectories (``trajectory.json``) or Ollama response logs (``ollama-responses.json``)
  - compiled banks (``*.bank.json`` with materialized inputs)
  - standalone candidate submissions (``submission.py`` / ``solution.py``)
  - ``host_identity`` or machine-specific study/repo absolute paths
"""
from __future__ import annotations

import argparse
import json
import os
import re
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
    'hidden_judge_expected_outputs',
    'trajectories',
    'ollama_responses',
    'compiled_banks',
    'standalone_submissions',
    'host_identity',
    'absolute_machine_paths',
)

INCLUDED_DERIVED_PAYLOADS = (
    'f2_spec_bundles/property/*.bundle.json: frontier-authored, statement-only property-check source '
    '(module_code with stubbed reference_small; zero benchmark hidden data)',
    'f2_messages/f2s1/*F2-oracle-replan*.json: frontier-authored, statement-only bounded-oracle '
    'example outputs (zero benchmark hidden data)',
    'g2_messages/ and f2_messages/: delivered frontier reviews may quote candidate code fragments',
)

EXPORT_POLICY_NOTE = (
    'Excludes benchmark hidden tests, hidden judge expected outputs, trajectories, Ollama response logs, '
    'compiled banks (*.bank.json), standalone candidate submissions, host_identity, and raw host/study '
    'absolute paths (normalized to <STUDY>, <FG1_STUDY>, <REPO>, <STUDY_ROOT>). '
    'Includes frontier-authored, statement-only property-check source (f2_spec_bundles/property/, '
    'with stubbed reference_small) and frontier-authored bounded-oracle examples in F2-oracle-replan '
    'delivered messages; none contain benchmark hidden data.'
)

FORBIDDEN_FILENAMES = (
    'trajectory.json',
    'ollama-responses.json',
    'submission.py',
    'solution.py',
)

FORBIDDEN_JSON_KEYS = ('host_identity',)

# Known pre-chain / multi-phase provenance documented in 00_PLAN.md (A4, A6) and ops-logs/chains.log
_KNOWN_BATCH_PROVENANCE = {
    'det3': {
        'chain': 'pre-chain',
        'worktree': 'live ar-fg2 (pre-pin)',
        'runner_commits': ['unlogged_pre_pin'],
        'note': 'Ran before ar-fg2-run worktree pinning (A1 determinism check).',
    },
    'pc': {
        'chain': 'pre-chain',
        'worktree': 'live ar-fg2 (pre-pin)',
        'runner_commits': ['unlogged_pre_pin'],
        'note': 'Pilot live-C census ran before ar-fg2-run worktree pinning (A2/A3).',
    },
    'g2a': {
        'chain': 'pre-chain + chain1 (continuation)',
        'worktree': 'live ar-fg2 (A4 phases) -> pinned ar-fg2-run (chain1)',
        'runner_commits': ['8234729-era (pre-12:22:47 EST)', 'df737a1/0cb0891+ (post-12:22:47 EST)', '41296b5cf9189abcd37165835cfce8d31ba4afaa (chain1 from 13:35:19 EST)'],
        'note': 'A4 mid-batch code merge; chain1 resumed/completed g2a on pinned ar-fg2-run @ 41296b5.',
    },
    'f2s1': {
        'chain': 'chain1',
        'worktree': 'pinned ar-fg2-run',
        'runner_commits': ['41296b5cf9189abcd37165835cfce8d31ba4afaa'],
        'note': 'Full f2s1 batch ran under chain1 on pinned ar-fg2-run @ 41296b5.',
    },
    'f2af': {
        'chain': 'chain2 (pre-pause & resume) + chain3 (f2af-rest)',
        'worktree': 'pinned ar-fg2-run',
        'runner_commits': ['503f11525dbdc1364e911198733cfdc38d696b6f'],
        'note': 'Paused at 16:18:19 EST (chains.log), resumed 16:57:11 EST; 2 missing_bank runs excluded per A6; remainder completed in chain3 via f2af-rest.specs.json.',
    },
    'f2bp': {
        'chain': 'chain2 (post-resume)',
        'worktree': 'pinned ar-fg2-run',
        'runner_commits': ['503f11525dbdc1364e911198733cfdc38d696b6f'],
        'note': 'Ran under resumed chain2 on pinned ar-fg2-run @ 503f115.',
    },
    'pg': {
        'chain': 'chain2 (post-resume)',
        'worktree': 'pinned ar-fg2-run',
        'runner_commits': ['503f11525dbdc1364e911198733cfdc38d696b6f'],
        'note': 'Pilot G2 batch ran after A5 freeze on pinned ar-fg2-run @ 503f115.',
    },
    'pc2': {
        'chain': 'chain2 (post-resume)',
        'worktree': 'pinned ar-fg2-run',
        'runner_commits': ['503f11525dbdc1364e911198733cfdc38d696b6f'],
        'note': 'Pilot C2-direct batch ran after A5 freeze on pinned ar-fg2-run @ 503f115.',
    },
    'pf': {
        'chain': 'chain2 (post-resume)',
        'worktree': 'pinned ar-fg2-run',
        'runner_commits': ['503f11525dbdc1364e911198733cfdc38d696b6f'],
        'note': 'Pilot F2 batch ran after A5 freeze on pinned ar-fg2-run @ 503f115.',
    },
    'f2afl': {
        'chain': 'chain3',
        'worktree': 'pinned ar-fg2-run',
        'runner_commits': ['503f11525dbdc1364e911198733cfdc38d696b6f'],
        'note': 'Lean lazy F2-at-fail batch (A6) ran under chain3 on pinned ar-fg2-run @ 503f115.',
    },
}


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


def _build_path_rules(*, fg2_study: Path, fg1_study: Path, repo: Path = REPO) -> list[tuple[re.Pattern[str], str, str]]:
    """Build ordered (compiled_regex, placeholder, raw_prefix) rules, longest prefix first."""
    candidates: list[tuple[str, str]] = []
    seen_low: set[str] = set()

    def _add(p: Path | str, placeholder: str) -> None:
        raw = str(p).rstrip('\\/')
        if not raw or len(raw) < 4:
            return
        low = raw.replace('\\', '/').lower()
        if low in seen_low:
            return
        seen_low.add(low)
        candidates.append((raw, placeholder))

    # Specific study roots first (both passed paths and canonical defaults)
    _add(fg2_study, '<STUDY>')
    try:
        _add(fg2_study.resolve(), '<STUDY>')
    except OSError:
        pass
    _add(r'E:\CSC2108Local\fg2-study', '<STUDY>')

    _add(fg1_study, '<FG1_STUDY>')
    try:
        _add(fg1_study.resolve(), '<FG1_STUDY>')
    except OSError:
        pass
    _add(r'E:\CSC2108Local\fg-study', '<FG1_STUDY>')

    # Repo and sibling worktrees -> <REPO>
    _add(repo, '<REPO>')
    try:
        _add(repo.resolve(), '<REPO>')
    except OSError:
        pass
    if repo.parent and repo.parent.name.lower() == 'csc2108project':
        for wt in ('ar-fg2-run', 'ar-fg2-g', 'ar-fg2-f', 'ar-fg2'):
            _add(repo.parent / wt, '<REPO>')
        _add(repo.parent, '<REPO>')
    for fixed_repo in (
        r'E:\VS Code Projects\CSC2108Project\ar-fg2-run',
        r'E:\VS Code Projects\CSC2108Project\ar-fg2-g',
        r'E:\VS Code Projects\CSC2108Project\ar-fg2-f',
        r'E:\VS Code Projects\CSC2108Project\ar-fg2',
        r'E:\VS Code Projects\CSC2108Project',
    ):
        _add(fixed_repo, '<REPO>')

    # Study parent root (e.g., E:\CSC2108Local -> <STUDY_ROOT>) for final-study / ops / .venv
    if fg2_study.parent and fg2_study.parent != fg2_study and len(str(fg2_study.parent)) >= 6:
        # Don't accidentally add temp dir root like C:\Users\...\Temp during unit tests if it's short/generic
        if fg2_study.parent.name.lower() == 'csc2108local':
            _add(fg2_study.parent, '<STUDY_ROOT>')
    _add(r'E:\CSC2108Local', '<STUDY_ROOT>')

    # Longest raw path first so specific prefixes win over parent prefixes
    candidates.sort(key=lambda item: len(item[0]), reverse=True)
    rules: list[tuple[re.Pattern[str], str, str]] = []
    for raw, placeholder in candidates:
        variants = sorted({raw, raw.replace('\\', '\\\\'), raw.replace('\\', '/')}, key=len, reverse=True)
        pat = re.compile('|'.join(re.escape(v) for v in variants), re.I)
        rules.append((pat, placeholder, raw))
    return rules


def _normalize_text(text: str, path_rules: list[tuple[re.Pattern[str], str, str]] | None) -> str:
    if not path_rules:
        return text
    out = text
    for pat, placeholder, _ in path_rules:
        out = pat.sub(placeholder, out)
    return out


def _normalize_value(value: Any, path_rules: list[tuple[re.Pattern[str], str, str]] | None) -> Any:
    if not path_rules:
        return value
    if isinstance(value, str):
        return _normalize_text(value, path_rules)
    if isinstance(value, list):
        return [_normalize_value(v, path_rules) for v in value]
    if isinstance(value, dict):
        return {k: _normalize_value(v, path_rules) for k, v in value.items()}
    return value


def _write_json_sanitized(
    path: Path,
    data: Any,
    exported: list[Path],
    *,
    path_rules: list[tuple[re.Pattern[str], str, str]] | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = privacy.sanitize(_normalize_value(data, path_rules))
    write_json(path, clean)
    exported.append(path)


def _copy_json_sanitized(
    src: Path,
    dst: Path,
    exported: list[Path],
    *,
    path_rules: list[tuple[re.Pattern[str], str, str]] | None = None,
) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(src.read_text(encoding='utf-8'))
    clean = privacy.sanitize(_normalize_value(data, path_rules))
    text = json.dumps(clean, indent=2, ensure_ascii=False) + '\n'
    if privacy.scan(text):
        raise ValueError(f'sanitized copy of {src} still leaks: {privacy.scan(text)[:3]}')
    dst.write_text(text, encoding='utf-8', newline='\n')
    exported.append(dst)


def _write_text_sanitized(
    src: Path,
    dst: Path,
    exported: list[Path],
    *,
    path_rules: list[tuple[re.Pattern[str], str, str]] | None = None,
) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    text = privacy.sanitize_text(_normalize_text(src.read_text(encoding='utf-8'), path_rules))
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


def _scan_unnormalized_paths(text: str, path_rules: list[tuple[re.Pattern[str], str, str]] | None) -> list[tuple[str, str]]:
    if not path_rules:
        return []
    hits: list[tuple[str, str]] = []
    for pat, placeholder, _ in path_rules:
        for m in pat.finditer(text):
            hits.append(('unnormalized_path', f'{m.group(0)} (expected {placeholder})'))
            if len(hits) >= 5:
                return hits
    return hits


def _verify_exports(
    exported: list[Path],
    out_dir: Path,
    *,
    scan_docs: bool = True,
    path_rules: list[tuple[re.Pattern[str], str, str]] | None = None,
) -> None:
    leaks = []
    for p in exported:
        name = p.name.lower()
        if name in FORBIDDEN_FILENAMES or name.endswith('.bank.json'):
            raise RuntimeError(f'Refusing export of forbidden artifact: {p}')
        text = p.read_text(encoding='utf-8')
        hits = privacy.scan(text) + _scan_unnormalized_paths(text, path_rules)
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


def _parse_chains_log(chains_log: Path) -> list[dict[str, str]]:
    if not chains_log.is_file():
        return []
    entries: list[dict[str, str]] = []
    for line in chains_log.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 2)
        if len(parts) >= 3:
            entries.append({'timestamp_local': parts[0], 'chain': parts[1], 'event': parts[2]})
        else:
            entries.append({'raw': line})
    return entries


def _build_batch_provenance(
    batch_list: list[str],
    rows: list[dict],
    *,
    fg2_study: Path,
    fg1_study: Path,
) -> dict:
    """Build per-batch runner commit, model, prompt-hash, and spec-file provenance."""
    chains_entries = _parse_chains_log(fg2_study / 'ops-logs' / 'chains.log')
    by_batch: dict[str, list[dict]] = {}
    for r in rows:
        by_batch.setdefault(r['batch'], []).append(r)

    plans_dir = fg2_study / 'plans'
    batches_out: list[dict] = []
    for batch in batch_list:
        bname, bdir, stag = analyze_fg2.resolve_batch_dir(batch, fg2_study=fg2_study, fg1_study=fg1_study)
        brows = by_batch.get(bname) or []
        starts: list[str] = []
        ends: list[str] = []
        local_digests: set[str] = set()
        observed_api_models: set[str] = set()
        prompt_hashes: dict[str, set[str]] = {}

        for rp in sorted(bdir.glob('*/result.json')):
            if '.incomplete-' in rp.parent.name:
                continue
            rec = json.loads(rp.read_text(encoding='utf-8'))
            if rec.get('started_utc'):
                starts.append(rec['started_utc'])
            if rec.get('finished_utc'):
                ends.append(rec['finished_utc'])
            if rec.get('model_digest'):
                local_digests.add(rec['model_digest'])
            pp = rec.get('plan_provenance') or {}
            if pp.get('observed_model') or pp.get('api_model'):
                observed_api_models.add(pp.get('observed_model') or pp.get('api_model'))
            if pp.get('prompt_id') and (pp.get('prompt_sha256') or pp.get('system_prompt_sha256')):
                prompt_hashes.setdefault(pp['prompt_id'], set()).add(pp.get('prompt_sha256') or pp.get('system_prompt_sha256'))
            g = rec.get('g') or {}
            if g.get('prompt_id') and g.get('prompt_sha256'):
                prompt_hashes.setdefault(g['prompt_id'], set()).add(g['prompt_sha256'])
            for iv in g.get('interventions') or []:
                resp = iv.get('response') or {}
                m = resp.get('observed_model') or resp.get('model')
                if m:
                    observed_api_models.add(m)
            f2 = rec.get('f2') or {}
            if f2.get('prompt_id') and f2.get('prompt_sha256'):
                prompt_hashes.setdefault(f2['prompt_id'], set()).add(f2['prompt_sha256'])
            bt = f2.get('bank_telemetry') or {}
            if bt.get('prompt_id') and bt.get('prompt_sha256'):
                prompt_hashes.setdefault(bt['prompt_id'], set()).add(bt['prompt_sha256'])
            # Inspect f2/*.json for observed API model
            f2_dir = rp.parent / 'f2'
            if f2_dir.is_dir():
                for fp in sorted(f2_dir.glob('f2_*.json')):
                    try:
                        fd = json.loads(fp.read_text(encoding='utf-8'))
                        reply = fd.get('reply') or {}
                        m = reply.get('observed_model') or reply.get('api_model') or reply.get('model')
                        if m:
                            observed_api_models.add(m)
                    except (OSError, ValueError):
                        pass

        for r in brows:
            if r.get('api_model'):
                observed_api_models.add(r['api_model'])

        # Matching spec files under plans/
        spec_files: dict[str, str] = {}
        if plans_dir.is_dir():
            for cand_name in (f'{bname}.json', f'{bname}.specs.json', f'{bname}-rest.specs.json'):
                cp = plans_dir / cand_name
                if cp.is_file():
                    spec_files[f'plans/{cand_name}'] = sha256_file(cp)

        known = _KNOWN_BATCH_PROVENANCE.get(bname) or {
            'chain': 'unknown',
            'worktree': 'unknown',
            'runner_commits': [],
            'note': None,
        }
        valid_n = sum(1 for r in brows if r.get('efficacy_valid', True))
        excl_n = sum(1 for r in brows if r.get('efficacy_valid') is False)

        batches_out.append({
            'batch': bname,
            'study': stag,
            'runs_total': len(brows),
            'runs_valid': valid_n,
            'runs_excluded': excl_n,
            'arms': sorted({r['arm'] for r in brows}),
            'started_utc_min': min(starts) if starts else None,
            'finished_utc_max': max(ends) if ends else None,
            'chain': known['chain'],
            'worktree': known['worktree'],
            'runner_commits': list(known['runner_commits']),
            'provenance_note': known['note'],
            'local_model': 'qwen3.5:9b',
            'local_model_digests': sorted(local_digests),
            'configured_frontier_model': 'gpt-6.2-sol',
            'observed_frontier_models': sorted(observed_api_models),
            'prompt_hashes': {k: sorted(v) for k, v in sorted(prompt_hashes.items())},
            'spec_files_sha256': spec_files,
        })

    return {
        'schema': 'csc2108-fg2-batch-provenance-v1',
        'generated_utc': utc_now(),
        'chains_log': chains_entries,
        'batches': batches_out,
    }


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
    path_rules = _build_path_rules(fg2_study=s2, fg1_study=s1)
    exported: list[Path] = []

    if batch_list:
        rows = analyze_fg2.collect(batch_list, fg2_study=s2, fg1_study=s1)
        _write_json_sanitized(out / 'runs.analysis.json', rows, exported, path_rules=path_rules)

        econ = economics_fg2.summarize(batch_list, fg2_study=s2, fg1_study=s1)
        _write_json_sanitized(out / 'economics.json', econ, exported, path_rules=path_rules)

        prov = _build_batch_provenance(batch_list, rows, fg2_study=s2, fg1_study=s1)
        _write_json_sanitized(out / 'batch_provenance.json', prov, exported, path_rules=path_rules)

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
                _write_json_sanitized(out / 'runs' / bname / f'{run_id}.json', compact, exported, path_rules=path_rules)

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
                        _write_json_sanitized(out / 'g2_messages' / bname / f'{run_id}.json', payload, exported, path_rules=path_rules)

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
                        _write_json_sanitized(out / 'f2_messages' / bname / f'{run_id}.json', payload, exported, path_rules=path_rules)

    # Frontier artifacts: C2, G2, F2
    for sub, dst_sub in (('c2', 'c2_artifacts'), ('g2', 'g2_artifacts'), ('f2', 'f2_artifacts')):
        src_root = s2 / 'artifacts' / sub
        if src_root.is_dir():
            for src in sorted(src_root.glob('*/*.json')):
                _copy_json_sanitized(src, out / dst_sub / src.parent.name / src.name, exported, path_rules=path_rules)

    # Pilot plan-v1 artifacts (not raw .response.json duplicates)
    pilot_plans = s2 / 'guidance' / 'pilot-plans'
    if pilot_plans.is_dir():
        for src in sorted(pilot_plans.glob('*.plan-v1.api.json')):
            _copy_json_sanitized(src, out / 'pilot_plans' / src.name, exported, path_rules=path_rules)

    # Statement-only F2 spec bundles (explicitly exclude compiled *.bank.json)
    f2_banks_root = s2 / 'banks' / 'f2'
    if f2_banks_root.is_dir():
        for kind_dir in sorted(f2_banks_root.iterdir()):
            bdir = kind_dir / 'bundles'
            if bdir.is_dir():
                for src in sorted(bdir.glob('*.json')):
                    if src.name.endswith('.bank.json'):
                        continue
                    _copy_json_sanitized(src, out / 'f2_spec_bundles' / kind_dir.name / src.name, exported, path_rules=path_rules)

    # FG2 plans / specs (pilot cohort + FG2 batch specs)
    plans_dir = s2 / 'plans'
    if plans_dir.is_dir():
        for name in ('pilot-cohort.json', 'det3.json', 'pc.specs.json', 'g2a.specs.json',
                     'pg.specs.json', 'pc2.specs.json', 'pf.specs.json'):
            p = plans_dir / name
            if p.is_file():
                _copy_json_sanitized(p, out / 'plans' / p.name, exported, path_rules=path_rules)
        for p in sorted(plans_dir.glob('f2*.specs.json')) + sorted(plans_dir.glob('g2*.specs.json')) + sorted(plans_dir.glob('pilot*.specs.json')):
            dst = out / 'plans' / p.name
            if dst not in exported:
                _copy_json_sanitized(p, dst, exported, path_rules=path_rules)

    # Reports (markdown and F2 spec plans); omit superseded X.md when X-v2.md exists
    reports_dir = s2 / 'reports'
    if reports_dir.is_dir():
        md_files = sorted(reports_dir.glob('*.md'))
        md_names = {p.name for p in md_files}
        for src in md_files:
            superseded_by = f'{src.stem}-v2{src.suffix}'
            if superseded_by in md_names:
                stale = out / 'reports' / src.name
                if stale.is_file():
                    stale.unlink()
                continue
            _write_text_sanitized(src, out / 'reports' / src.name, exported, path_rules=path_rules)
        f2_rep = reports_dir / 'f2'
        if f2_rep.is_dir():
            for src in sorted(f2_rep.glob('*.specs.json')) + sorted(f2_rep.glob('*.md')):
                dst = out / 'reports' / 'f2' / src.name
                if src.suffix == '.json':
                    _copy_json_sanitized(src, dst, exported, path_rules=path_rules)
                else:
                    _write_text_sanitized(src, dst, exported, path_rules=path_rules)

    # Sanitized ledger
    ledger = s2 / 'api-ledger-fg2.json'
    if ledger.is_file():
        _copy_json_sanitized(ledger, out / 'api-ledger-fg2.sanitized.json', exported, path_rules=path_rules)

    _verify_exports(exported, out, scan_docs=scan_docs, path_rules=path_rules)

    manifest = {
        'schema': 'csc2108-fg2-export-v1',
        'created_utc': utc_now(),
        'batches': batch_list,
        'export_policy': EXPORT_POLICY_NOTE,
        'excluded_categories': list(EXCLUDED_CATEGORIES),
        'included_derived_payloads': list(INCLUDED_DERIVED_PAYLOADS),
        'path_placeholders': {
            '<STUDY>': 'FG2 study root (e.g. fg2-study)',
            '<FG1_STUDY>': 'Overnight FG1 study root (e.g. fg-study)',
            '<REPO>': 'Repository / worktree root',
            '<STUDY_ROOT>': 'Parent local study directory',
        },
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
