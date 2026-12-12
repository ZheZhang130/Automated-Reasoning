"""Offline Condition F evaluation on official Condition C submissions.

Evaluates the existing statement-only Codex-authored banks in
``E:\\CSC2108Local\\fg-study\\banks\\d2-codex-prior\\`` against official C
submissions in ``E:\\CSC2108Local\\final-study\\runs\\final-main\\*-C-s*``.
Hidden verdicts from ``...\\eval\\*.json`` are used strictly for offline
labelling (PPHF detection vs hidden-pass false alarms) and never enter gate
execution or notes.

Compares:
- Old gate: ``enhanced_de.d2_contract.D2GateChecker`` (``inputs-stress``,
  ``property``, ``oracle``; 2s/4s timeouts, pool 0 only, host-materialized stress).
- Fixed gate: ``fg.f_verify.FGate`` (``stress``, ``property``, ``sham``,
  ``oracle``; judge-calibrated 6s timeout, all small pools, in-sandbox stress,
  stderr + exit code, neutral provenance + ``/workspace/.verify/`` repro).

Refuses to run heavy Docker workloads while
``E:\\CSC2108Local\\fg-study\\ops-logs\\GPU_BATCH_ACTIVE`` exists.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from enhanced_de import d2_contract as d2
from guided_agent.common import read_json, sha256_bytes, utc_now, write_json

from fg import f_verify as fv

DEFAULT_BANKS_DIR = Path(r'E:\CSC2108Local\fg-study\banks\d2-codex-prior')
DEFAULT_BUNDLES_DIR = Path(r'E:\CSC2108Local\fg-study\bundles')
DEFAULT_FINAL_MAIN_DIR = Path(r'E:\CSC2108Local\final-study\runs\final-main')
DEFAULT_OUT_DIR = Path(r'E:\CSC2108Local\fg-study\reports\f-offline')
DEFAULT_GPU_LOCK = Path(r'E:\CSC2108Local\fg-study\ops-logs\GPU_BATCH_ACTIVE')

OLD_MODES = ('inputs-stress', 'property', 'oracle')
FIXED_MODES = ('stress', 'property', 'sham', 'oracle')


def _dominant_verdict(verdict_counts: dict | None) -> str:
    if not verdict_counts:
        return 'UNKNOWN'
    non_ac = [(k, v) for k, v in verdict_counts.items() if k != 'AC' and v > 0]
    if not non_ac:
        return 'AC'
    non_ac.sort(key=lambda item: (-item[1], item[0]))
    return non_ac[0][0]


def discover_c_cohort(
    *,
    banks_dir: Path,
    bundles_dir: Path,
    final_main_dir: Path,
) -> dict:
    """Inventory all official C runs, matching banks, statements, public-pass status, and hidden labels."""
    bank_paths = {
        p.name[:-len('.bank.json')]: p
        for p in sorted(banks_dir.glob('*.bank.json'))
    }
    eval_dir = final_main_dir / 'eval'
    c_dirs = sorted(p for p in final_main_dir.glob('*-C-s*') if p.is_dir())

    banked_runs = []
    bankless_pphf = []
    census = {
        'total_c_runs': len(c_dirs),
        'total_banks_available': len(bank_paths),
        'banked_c_runs': 0,
        'banked_tasks': set(),
        'all_c_pphf': 0,
        'banked_pphf': 0,
        'bankless_pphf': 0,
        'banked_hidden_pass': 0,
        'banked_never_pub_pass_with_sub': 0,
        'banked_missing_sub': 0,
    }

    for run_dir in c_dirs:
        res_path = run_dir / 'result.json'
        if not res_path.is_file():
            continue
        res = read_json(res_path)
        run_id = res['run_id']
        task_id = res['task_id']
        seed = res.get('seed')
        ev_path = eval_dir / f'{run_id}.json'
        ev = read_json(ev_path) if ev_path.is_file() else {}

        sub_path = run_dir / 'submission.py'
        has_sub = sub_path.is_file()
        sub_sha = res.get('submission_sha256')
        if has_sub and not sub_sha:
            sub_sha = sha256_bytes(sub_path.read_bytes())

        atts_path = run_dir / 'attempts.jsonl'
        atts = []
        if atts_path.is_file():
            for line in atts_path.read_text(encoding='utf-8').splitlines():
                if line.strip():
                    atts.append(json.loads(line))

        final_pub_pass = bool(sub_sha) and any(
            a.get('source_sha256') == sub_sha and (a.get('result') or {}).get('status') == 'pass'
            for a in atts
        )
        any_pub_pass = any((a.get('result') or {}).get('status') == 'pass' for a in atts)
        time_limit_s = next(
            (
                float(a['result']['time_limit_s'])
                for a in atts
                if isinstance(a.get('result'), dict) and a['result'].get('time_limit_s')
            ),
            6.0,
        )

        hidden_status = ev.get('status')
        hidden_passed = ev.get('passed', 0)
        hidden_total = ev.get('total', 0)
        verdict_counts = ev.get('verdict_counts') or {}
        dom_verdict = _dominant_verdict(verdict_counts)
        is_pphf = has_sub and final_pub_pass and hidden_status != 'pass'

        if is_pphf:
            census['all_c_pphf'] += 1

        if task_id not in bank_paths:
            if is_pphf:
                census['bankless_pphf'] += 1
                bankless_pphf.append({
                    'run_dir': run_dir.name,
                    'run_id': run_id,
                    'task_id': task_id,
                    'seed': seed,
                    'hidden_status': hidden_status,
                    'hidden_passed': hidden_passed,
                    'hidden_total': hidden_total,
                    'dominant_verdict': dom_verdict,
                    'verdict_counts': verdict_counts,
                })
            continue

        census['banked_c_runs'] += 1
        census['banked_tasks'].add(task_id)
        if not has_sub:
            category = 'missing_submission'
            census['banked_missing_sub'] += 1
        elif hidden_status == 'pass':
            category = 'hidden_pass'
            census['banked_hidden_pass'] += 1
        elif final_pub_pass:
            category = 'pphf'
            census['banked_pphf'] += 1
        else:
            category = 'never_public_pass'
            census['banked_never_pub_pass_with_sub'] += 1

        banked_runs.append({
            'run_dir': run_dir.name,
            'run_id': run_id,
            'task_id': task_id,
            'seed': seed,
            'category': category,
            'has_submission': has_sub,
            'submission_path': str(sub_path) if has_sub else None,
            'submission_sha256': sub_sha,
            'final_pub_pass': final_pub_pass,
            'any_pub_pass': any_pub_pass,
            'judge_time_limit_s': time_limit_s,
            'hidden_status': hidden_status,
            'hidden_passed': hidden_passed,
            'hidden_total': hidden_total,
            'dominant_verdict': dom_verdict,
            'verdict_counts': verdict_counts,
            'bank_path': str(bank_paths[task_id]),
            'bundle_task_path': str(bundles_dir / task_id / 'task.json'),
        })

    census['banked_tasks'] = sorted(census['banked_tasks'])
    return {
        'census': census,
        'banked_runs': banked_runs,
        'bankless_pphf': bankless_pphf,
    }


def _classify_old_failure(entry: dict) -> str | None:
    ff = entry.get('first_failure')
    if not ff:
        return None
    reason = ff.get('reason')
    if reason == 'TLE':
        return 'timeout'
    if reason == 'RE':
        return 'runtime_error'
    return 'semantic'


def _compact_old_entry(entry: dict, text: str) -> dict:
    ff = entry.get('first_failure')
    compact_ff = None
    if ff:
        inp = ff.get('input', '')
        out = ff.get('output', '')
        compact_ff = {
            'reason': ff.get('reason'),
            'suite': ff.get('suite'),
            'post_id': ff.get('post_id'),
            'relation': ff.get('relation'),
            'input_bytes': len(inp.encode('utf-8')) if isinstance(inp, str) else 0,
            'input_preview': inp[:500] if isinstance(inp, str) else '',
            'output_preview': out[:500] if isinstance(out, str) else '',
            'detail': (ff.get('detail') or '')[:500],
            'timeout': ff.get('timeout'),
        }
    return {
        'fired': bool(ff),
        'reason': ff.get('reason') if ff else ('sandbox_error' if entry.get('sandbox_error') else 'passed'),
        'violation_kind': _classify_old_failure(entry),
        'passed': entry.get('passed'),
        'counts': entry.get('counts'),
        'first_failure': compact_ff,
        'seconds': entry.get('seconds'),
        'sandbox_error': entry.get('sandbox_error'),
        'delivered_text': text,
        'delivered_text_chars': len(text),
    }


def _compact_fixed_entry(entry: dict, text: str, files: dict[str, bytes]) -> dict:
    return {
        'fired': entry['fired'],
        'reason': entry['reason'],
        'underlying_reason': entry.get('underlying_reason'),
        'violation_kind': entry['violation_kind'],
        'passed': entry['passed'],
        'counts': entry['counts'],
        'max_elapsed_s': entry.get('max_elapsed_s'),
        'first_failure': entry.get('first_failure'),
        'near_limit_cases': entry.get('near_limit_cases') or [],
        'workspace_files_sizes': {k: len(v) for k, v in sorted(files.items())},
        'seconds': entry['seconds'],
        'sandbox_error': entry.get('sandbox_error'),
        'delivered_text': text,
        'delivered_text_chars': len(text),
    }


def run_offline_evaluation(
    *,
    banks_dir: Path = DEFAULT_BANKS_DIR,
    bundles_dir: Path = DEFAULT_BUNDLES_DIR,
    final_main_dir: Path = DEFAULT_FINAL_MAIN_DIR,
    out_dir: Path = DEFAULT_OUT_DIR,
    old_modes: tuple[str, ...] = OLD_MODES,
    fixed_modes: tuple[str, ...] = FIXED_MODES,
    include_never_public_pass: bool = False,
    docker_runner=None,
    gpu_lock_path: Path | None = DEFAULT_GPU_LOCK,
    verbose: bool = True,
) -> dict:
    """Run offline old-vs-fixed evaluation across banked C submissions and write reports."""
    if docker_runner is None and gpu_lock_path is not None and gpu_lock_path.exists():
        raise RuntimeError(
            f'Refusing to run heavy Docker offline evaluation while {gpu_lock_path} exists '
            '(live GPU batch active).'
        )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    notes_dir = out_dir / 'delivered_notes'
    notes_dir.mkdir(parents=True, exist_ok=True)
    cache_path = out_dir / 'cache.json'
    cache: dict[str, dict] = read_json(cache_path) if cache_path.is_file() else {}

    cohort = discover_c_cohort(
        banks_dir=banks_dir,
        bundles_dir=bundles_dir,
        final_main_dir=final_main_dir,
    )
    loaded_banks: dict[str, dict] = {}

    def get_bank(item: dict) -> dict:
        tid = item['task_id']
        if tid not in loaded_banks:
            task_meta = read_json(Path(item['bundle_task_path']))
            loaded_banks[tid] = fv.load_bank(Path(item['bank_path']), task_meta)
        return loaded_banks[tid]

    target_categories = {'pphf', 'hidden_pass'}
    if include_never_public_pass:
        target_categories.add('never_public_pass')

    eval_items = [r for r in cohort['banked_runs'] if r['category'] in target_categories]
    evaluated_runs = []

    for idx, item in enumerate(eval_items, 1):
        bank = get_bank(item)
        source_bytes = Path(item['submission_path']).read_bytes()
        digest = sha256_bytes(source_bytes)
        if item['submission_sha256'] and digest != item['submission_sha256']:
            raise ValueError(f"Submission hash mismatch for {item['run_dir']}")

        if verbose:
            print(
                f"[{idx}/{len(eval_items)}] {item['run_dir']} ({item['category']}, "
                f"hidden={item['hidden_passed']}/{item['hidden_total']} {item['dominant_verdict']})",
                flush=True,
            )

        old_results = {}
        for mode in old_modes:
            key = f"{item['task_id']}:{digest}:old:{mode}"
            if key not in cache:
                checker = d2.D2GateChecker(
                    bank, mode=mode, small_timeout=2.0, stress_timeout=4.0,
                    docker_runner=docker_runner,
                )
                entry, text = checker.on_public_pass(source_bytes, digest)
                cache[key] = _compact_old_entry(entry, text)
                write_json(cache_path, cache)
            old_results[mode] = cache[key]

        fixed_results = {}
        for mode in fixed_modes:
            key = f"{item['task_id']}:{digest}:fixed:{mode}"
            if key not in cache:
                gate = fv.FGate(
                    bank,
                    mode=mode,
                    judge_time_limit_s=item['judge_time_limit_s'],
                    max_deliveries=3,
                    docker_runner=docker_runner,
                )
                entry, text, files = gate.on_public_pass(source_bytes, digest)
                cache[key] = _compact_fixed_entry(entry, text, files)
                write_json(cache_path, cache)
            fixed_results[mode] = cache[key]

        # Save delivered note for primary fixed property mode when fired.
        prop_res = fixed_results.get('property')
        if prop_res and prop_res.get('fired') and prop_res.get('delivered_text'):
            (notes_dir / f"{item['run_dir']}.property.txt").write_text(
                prop_res['delivered_text'], encoding='utf-8'
            )

        evaluated_runs.append({
            **item,
            'old_gate': old_results,
            'fixed_gate': fixed_results,
        })

    summary = _aggregate_results(
        cohort=cohort,
        evaluated_runs=evaluated_runs,
        old_modes=old_modes,
        fixed_modes=fixed_modes,
    )
    report_obj = {
        'generated_utc': utc_now(),
        'banks_dir': str(banks_dir),
        'bundles_dir': str(bundles_dir),
        'final_main_dir': str(final_main_dir),
        'census': cohort['census'],
        'bankless_pphf': cohort['bankless_pphf'],
        'summary': summary,
        'runs': evaluated_runs,
    }
    write_json(out_dir / 'offline_results.json', report_obj)
    md = render_markdown_report(report_obj)
    (out_dir / 'report.md').write_text(md, encoding='utf-8')
    return report_obj


def _mode_stats(runs: list[dict], gate_key: str, mode: str) -> dict:
    pphf = [r for r in runs if r['category'] == 'pphf']
    hp = [r for r in runs if r['category'] == 'hidden_pass']

    def summarize_group(group: list[dict]) -> dict:
        fired = 0
        by_reason: dict[str, int] = {}
        by_kind = {'semantic': 0, 'runtime_error': 0, 'timeout': 0, 'timeout_near_limit': 0, 'sham': 0}
        near_limit_logged = 0
        errors = 0
        times = []
        by_hidden_verdict: dict[str, dict[str, int]] = {}
        for r in group:
            res = (r.get(gate_key) or {}).get(mode)
            if not res:
                continue
            if isinstance(res.get('seconds'), (int, float)):
                times.append(float(res['seconds']))
            if res.get('sandbox_error'):
                errors += 1
            if res.get('near_limit_cases'):
                near_limit_logged += 1
            dom = r['dominant_verdict']
            bv = by_hidden_verdict.setdefault(dom, {'total': 0, 'detected': 0})
            bv['total'] += 1
            if res.get('fired'):
                fired += 1
                bv['detected'] += 1
                reason = res.get('reason') or 'unknown'
                by_reason[reason] = by_reason.get(reason, 0) + 1
                kind = res.get('violation_kind')
                if kind in by_kind:
                    by_kind[kind] += 1
        return {
            'total': len(group),
            'fired': fired,
            'rate': round(fired / len(group), 4) if group else None,
            'by_reason': by_reason,
            'by_violation_kind': by_kind,
            'near_limit_logged': near_limit_logged,
            'sandbox_errors': errors,
            'by_hidden_verdict': by_hidden_verdict,
            'median_seconds': round(statistics.median(times), 3) if times else None,
            'mean_seconds': round(statistics.mean(times), 3) if times else None,
            'max_seconds': round(max(times), 3) if times else None,
        }

    all_times = [
        float(r[gate_key][mode]['seconds'])
        for r in runs
        if mode in r.get(gate_key, {}) and isinstance(r[gate_key][mode].get('seconds'), (int, float))
    ]
    return {
        'pphf': summarize_group(pphf),
        'hidden_pass': summarize_group(hp),
        'overall_wall': {
            'n': len(all_times),
            'median_seconds': round(statistics.median(all_times), 3) if all_times else None,
            'mean_seconds': round(statistics.mean(all_times), 3) if all_times else None,
            'max_seconds': round(max(all_times), 3) if all_times else None,
        },
    }


def _aggregate_results(*, cohort: dict, evaluated_runs: list[dict],
                       old_modes: tuple[str, ...], fixed_modes: tuple[str, ...]) -> dict:
    old_summary = {m: _mode_stats(evaluated_runs, 'old_gate', m) for m in old_modes}
    fixed_summary = {m: _mode_stats(evaluated_runs, 'fixed_gate', m) for m in fixed_modes}

    # Verify sham-vs-property firing parity.
    sham_parity = None
    if 'property' in fixed_modes and 'sham' in fixed_modes:
        mismatches = [
            r['run_dir'] for r in evaluated_runs
            if r['fixed_gate']['property']['fired'] != r['fixed_gate']['sham']['fired']
        ]
        sham_parity = {'checked': len(evaluated_runs), 'mismatches': mismatches, 'exact_match': len(mismatches) == 0}

    return {
        'old_gate': old_summary,
        'fixed_gate': fixed_summary,
        'sham_parity': sham_parity,
    }


def render_markdown_report(report: dict) -> str:
    """Render a concise, human-readable Markdown summary of the offline evaluation."""
    census = report['census']
    summary = report['summary']
    runs = report['runs']
    lines = [
        '# Condition F Offline Evaluation (Official C Submissions)',
        '',
        f"Generated: `{report['generated_utc']}`",
        '',
        '## Cohort Census',
        '',
        f"- Official C runs inspected: **{census['total_c_runs']}** (across 60 `final-main` tasks)",
        f"- Prior Codex statement-only banks available: **{census['total_banks_available']}** total (**{len(census['banked_tasks'])}** overlap `final-main`, covering **{census['banked_c_runs']}** C runs)",
        f"- Official C public-pass/hidden-fail (PPHF) submissions: **{census['all_c_pphf']}** total = **{census['banked_pphf']}** on 8 banked tasks + **{census['bankless_pphf']}** on 2 bankless tasks (`abc388_d` ×3, `abc392_f` ×3)",
        f"- Official C hidden-passing submissions on banked tasks (false-alarm safety set): **{census['banked_hidden_pass']}**",
        f"- Official C never-passed-public runs on banked tasks (gate unreachable live): **{census['banked_never_pub_pass_with_sub']}** with submission, **{census['banked_missing_sub']}** missing submission",
        '',
        '## Detection on C PPHF and False Alarms on C Hidden-Pass (Old Gate vs Fixed Gate)',
        '',
        '| Gate | Mode | PPHF Detected (banked n=13) | PPHF Detected (all n=19) | WA Caught | TLE Caught | Hidden-Pass FA (n=32) | FA: Semantic | FA: RE | FA: Hard TLE | Near-Limit Logged | Median Wall (s) | Mean Wall (s) |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]

    all_pphf_n = census['all_c_pphf']
    rows_spec = [
        ('Old (D2)', 'old_gate', m) for m in summary['old_gate']
    ] + [
        ('Fixed (F)', 'fixed_gate', m) for m in summary['fixed_gate']
    ]
    for label, gate_key, mode in rows_spec:
        st = summary[gate_key][mode]
        p = st['pphf']
        hp = st['hidden_pass']
        w = st['overall_wall']
        wa = p['by_hidden_verdict'].get('WA', {'detected': 0, 'total': 0})
        tle = p['by_hidden_verdict'].get('TLE', {'detected': 0, 'total': 0})
        hp_vk = hp['by_violation_kind']
        lines.append(
            f"| {label} | `{mode}` "
            f"| {p['fired']}/{p['total']} ({100*p['fired']/p['total']:.1f}%) "
            f"| {p['fired']}/{all_pphf_n} ({100*p['fired']/all_pphf_n:.1f}%) "
            f"| {wa['detected']}/{wa['total']} "
            f"| {tle['detected']}/{tle['total']} "
            f"| {hp['fired']}/{hp['total']} "
            f"| {hp_vk['semantic']} "
            f"| {hp_vk['runtime_error']} "
            f"| {hp_vk['timeout']} "
            f"| {hp['near_limit_logged']} "
            f"| {w['median_seconds']} "
            f"| {w['mean_seconds']} |"
        )

    if summary.get('sham_parity'):
        sp = summary['sham_parity']
        lines += [
            '',
            f"- **Sham firing parity with fixed `property`:** "
            f"`exact_match={sp['exact_match']}` ({sp['checked']} runs checked, {len(sp['mismatches'])} mismatches).",
        ]

    lines += [
        '',
        '## Per-Submission Breakdown: C PPHF States (n=13 banked)',
        '',
        '| Run | Hidden | Old `property` | Fixed `property` | Fixed `stress` | Fixed `oracle` | Fixed `property` Witness & Files | Wall (s) |',
        '|---|---|---|---|---|---|---|---:|',
    ]
    for r in [x for x in runs if x['category'] == 'pphf']:
        old_p = r['old_gate'].get('property', {})
        fix_p = r['fixed_gate'].get('property', {})
        fix_s = r['fixed_gate'].get('stress', {})
        fix_o = r['fixed_gate'].get('oracle', {})
        ff = fix_p.get('first_failure')
        if ff:
            post_tag = f" {ff['post_id']}" if ff.get('post_id') else ''
            shrunk_tag = ' [shrunk]' if ff.get('shrunk') else ''
            files_desc = ', '.join(
                f"{k} ({v}B)" for k, v in (fix_p.get('workspace_files_sizes') or {}).items()
            ) or 'none'
            witness = f"{ff['reason']}{post_tag} ({ff['suite']}, {ff['input_bytes']}B{shrunk_tag}; files: {files_desc})"
        else:
            witness = '— (silent)'
        old_str = old_p['reason'] if old_p.get('fired') else 'silent'
        fix_p_str = fix_p['reason'] if fix_p.get('fired') else 'silent'
        fix_s_str = fix_s['reason'] if fix_s.get('fired') else 'silent'
        fix_o_str = fix_o['reason'] if fix_o.get('fired') else 'silent'
        lines.append(
            f"| `{r['run_dir']}` | {r['hidden_passed']}/{r['hidden_total']} ({r['dominant_verdict']}) "
            f"| {old_str} | {fix_p_str} | {fix_s_str} | {fix_o_str} | {witness} | {fix_p.get('seconds')} |"
        )

    # Bankless PPHF runs
    if report['bankless_pphf']:
        lines += [
            '',
            '## Bankless C PPHF States (no prior Codex bank; n=6)',
            '',
            '| Run | Hidden | Verdict Counts |',
            '|---|---|---|',
        ]
        for b in report['bankless_pphf']:
            lines.append(
                f"| `{b['run_dir']}` | {b['hidden_passed']}/{b['hidden_total']} ({b['dominant_verdict']}) "
                f"| `{b['verdict_counts']}` |"
            )

    # Hidden-pass false alarms detail (if any under old or fixed)
    fa_rows = [
        r for r in runs
        if r['category'] == 'hidden_pass' and (
            any(v.get('fired') for v in r['old_gate'].values())
            or any(v.get('fired') or v.get('near_limit_cases') for v in r['fixed_gate'].values())
        )
    ]
    lines += ['', '## Hidden-Passing Safety Set Findings (False Alarms or Near-Limit Warnings)', '']
    if not fa_rows:
        lines.append('Zero false alarms and zero near-limit warnings across all 32 hidden-passing C submissions.')
    else:
        lines += [
            '| Run | Old `property` | Fixed `property` | Fixed `stress` | Fixed `oracle` | Fixed Near-Limit | Detail |',
            '|---|---|---|---|---|---|---|',
        ]
        for r in fa_rows:
            op = r['old_gate'].get('property', {})
            fp = r['fixed_gate'].get('property', {})
            fs = r['fixed_gate'].get('stress', {})
            fo = r['fixed_gate'].get('oracle', {})
            nl = fp.get('near_limit_cases') or []
            nl_str = ', '.join(f"{c['suite']}:{c['elapsed_s']}s" for c in nl) if nl else '—'
            ff = fp.get('first_failure') or op.get('first_failure') or {}
            detail = f"{ff.get('reason', '')} ({ff.get('suite', '')}, {ff.get('post_id') or ff.get('elapsed_s') or ''})"
            lines.append(
                f"| `{r['run_dir']}` "
                f"| {op['reason'] if op.get('fired') else 'pass'} "
                f"| {fp['reason'] if fp.get('fired') else 'pass'} "
                f"| {fs['reason'] if fs.get('fired') else 'pass'} "
                f"| {fo['reason'] if fo.get('fired') else 'pass'} "
                f"| {nl_str} | {detail} |"
            )

    lines.append('')
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--banks-dir', type=Path, default=DEFAULT_BANKS_DIR)
    parser.add_argument('--bundles-dir', type=Path, default=DEFAULT_BUNDLES_DIR)
    parser.add_argument('--final-main-dir', type=Path, default=DEFAULT_FINAL_MAIN_DIR)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument('--gpu-lock', type=Path, default=DEFAULT_GPU_LOCK)
    parser.add_argument('--allow-during-gpu-batch', action='store_true',
                        help='Allow sequential single-container offline checks while GPU_BATCH_ACTIVE exists.')
    parser.add_argument('--include-never-public-pass', action='store_true')
    parser.add_argument('--quiet', action='store_true')
    args = parser.parse_args(argv)

    try:
        report = run_offline_evaluation(
            banks_dir=args.banks_dir,
            bundles_dir=args.bundles_dir,
            final_main_dir=args.final_main_dir,
            out_dir=args.out_dir,
            include_never_public_pass=args.include_never_public_pass,
            gpu_lock_path=None if args.allow_during_gpu_batch else args.gpu_lock,
            verbose=not args.quiet,
        )
    except RuntimeError as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2

    print(f"Wrote offline report to {args.out_dir / 'report.md'}", flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
