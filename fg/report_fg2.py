"""Matched Markdown result tables per arm family for FG2 (and overnight FG1 reference arms).

Usage:
    python -m fg.report_fg2 BATCH [BATCH ...] [--out OUT.md] [--include-overnight]
                            [--fg2-study DIR] [--fg1-study DIR]

Generates:
  - Live C baseline & determinism summary (for ``det3``, ``pc``, or C batches)
  - G2 family vs Live C & overnight G reference (``g1``, ``gsafe``, ``g1r``, ``gext``, ``probe-r0``)
  - C2 upfront controls (and ``C2+G2``) vs Live C
  - F2 family vs Live C & overnight F reference (``f1``, ``f2``, ``fext``)
  - Matched cross-source contrast: ``F2-at-fail`` vs ``F2-at-fail-public`` vs ``G2-replan`` on G states
  - Pilot cohort matched tables (paired with ``fg2-study/runs/pc``)
  - Pairing & non-triggered C-reproduction audit (flags any prefix/hash mismatch or
    non-triggered mid-run divergence from live C)
"""
from __future__ import annotations

import argparse
import os
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from . import analyze_fg2

OVERNIGHT_G_BATCHES = ('fg1:g1', 'fg1:gsafe', 'fg1:g1r', 'fg1:gext', 'fg1:probe-r0')
OVERNIGHT_F_BATCHES = ('fg1:f1', 'fg1:f2', 'fg1:fext')

G2_SECTION_ARMS = [
    'G2-replan', 'G2-refresh', 'G2-diagnosis', 'G2-sham',
    'G2-defer-replan', 'G2-defer-sham', 'G2x-replan',
    'G-replan', 'G-refresh', 'G-diagnosis', 'G-sham', 'C-R0',
]
C2_SECTION_ARMS = [
    'C2-direct', 'C2-refined', 'C-R0',
    'C2-direct+G2-replan', 'C2-direct+G2-refresh', 'C2-direct+G2-sham',
    'C2-direct+G2-defer-replan', 'C2-direct+G2x-replan',
    'C2-refined+G2-replan', 'C2-refined+G2-refresh', 'C2-refined+G2-sham',
    'C2-refined+G2-defer-replan', 'C2-refined+G2x-replan',
]
F2_SECTION_ARMS = [
    'F2-replan', 'F2-oracle-replan', 'F2-example', 'F2-blind', 'F2-sham',
    'F-property', 'F-oracle', 'F-stress', 'F-sham',
    'F-property-v2', 'F-oracle-v2', 'F-sham-v2',
]
CROSS_SECTION_ARMS = ['F2-at-fail', 'F2-at-fail-public', 'G2-replan', 'G2-refresh', 'G2-sham']

PILOT_ARM_ORDER = [
    'C', 'C2-direct', 'C2-refined',
    'G2-replan', 'G2-refresh', 'G2-diagnosis', 'G2-sham',
    'G2-defer-replan', 'G2-defer-sham', 'G2x-replan',
    'C2-direct+G2-replan', 'C2-refined+G2-replan',
    'F2-replan', 'F2-oracle-replan', 'F2-example', 'F2-blind', 'F2-sham',
    'F2-at-fail', 'F2-at-fail-public',
]


def _is_pilot_row(r: dict) -> bool:
    sid = str(r.get('state_id') or '')
    cohort = str(r.get('cohort') or '')
    return (
        'pilot' in cohort.lower()
        or sid.startswith(('P:', 'pilot:'))
        or r.get('live_C_batch') == 'pc'
        or r.get('batch') == 'pc'
    )


def _state_role(r: dict) -> str:
    if _is_pilot_row(r):
        tc = r.get('live_C_trajectory_class')
        return f'pilot:{tc}' if tc else 'pilot'
    sid = str(r.get('state_id') or '')
    prefix = sid.split(':')[0] if ':' in sid else ''
    if prefix in ('Gs', 'Fs'):
        return 'safe'
    if prefix in ('G', 'F'):
        return 'fail'
    if r.get('live_C_hidden') == 'pass':
        return 'safe'
    if r.get('live_C_hidden') is not None:
        return 'fail'
    return 'unknown'


def _fmt_counter(counter: Counter) -> str:
    if not counter:
        return '-'
    return ', '.join(f'{k}:{v}' for k, v in sorted(counter.items()))


def _fmt_median(vals: list[float]) -> str:
    if not vals:
        return '-'
    return f'{statistics.median(vals):.1f}'


def _cell(r: dict | None) -> str:
    if r is None:
        return '·'
    if r.get('setup_error') or r.get('exit') == 'infra_error':
        return 'INFRA'
    if r.get('evaluated'):
        hp, ht = r.get('hidden_passed'), r.get('hidden_total')
        if r.get('hidden') == 'pass':
            base = 'PASS'
        elif r.get('hidden') == 'missing_submission':
            base = 'none'
        else:
            base = f'{hp}/{ht}'
        delta = r.get('partial_credit_delta')
        if delta is not None and delta != 0 and r.get('hidden') != 'pass':
            base += f' ({delta:+d})'
    else:
        ex = str(r.get('exit') or '?')
        short_ex = {'submitted': 'sub', 'action_limit': 'act', 'repair_limit': 'rep',
                    'time_limit': 'tle', 'agent_error': 'err'}.get(ex, ex[:4])
        if r.get('public_passed_last'):
            base = f'{short_ex}:pub✓'
        elif r.get('last_public_total'):
            base = f"{short_ex}:pub {r.get('last_public_passed')}/{r.get('last_public_total')}"
        else:
            base = f'{short_ex}:uneval'

    tags: list[str] = []
    if r.get('decision'):
        tags.append(r['decision'][:3])
    if r.get('defect_class'):
        tags.append(r['defect_class'][:3])
    if r.get('f_violated_post_id'):
        tags.append(str(r['f_violated_post_id']))
    elif r.get('f_gate_fired') and r.get('f_gate_reason'):
        tags.append(str(r['f_gate_reason']))
    if r.get('arm_family') not in ('C', 'C2', 'probe') and not r.get('triggered') and not r.get('delivered'):
        tags.append('notrig')
    if r.get('triggered') and not r.get('delivered'):
        tags.append('undeliv')
    if (r.get('cache_hits') or 0) > 0:
        tags.append('cache')
    if r.get('nontriggered_repro_ok') is False:
        tags.append('REPRO!=C!')
    elif r.get('pairing_ok') is False:
        tags.append('state!=C!')
    return base + (f" [{','.join(tags)}]" if tags else '')


def _arm_order(present_arms: set[str], preferred: list[str]) -> list[str]:
    ordered = [a for a in preferred if a in present_arms]
    rest = sorted(a for a in present_arms if a not in ordered)
    return ordered + rest


def _dedupe_section_rows(rows: list[dict]) -> list[dict]:
    """Keep series from distinct (batch, spec_source) separate; tag extra repeat-draw batches with ``[batch]``."""
    # Split an arm across columns before deduping if it spans multiple non-None spec sources
    # OR spans multiple FG2 batches (overnight FG1 batches like g1/gsafe or f1/f2/fext are
    # disjoint state chunks of the same frozen overnight arm, with repeat draws tagged on collision).
    fg2_batches_by_arm: dict[str, set[str]] = defaultdict(set)
    specs_by_arm: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        if r.get('study') != 'fg1':
            fg2_batches_by_arm[r['arm']].add(r['batch'])
        if r.get('spec_source'):
            specs_by_arm[r['arm']].add(str(r['spec_source']))

    seen: dict[tuple[str, str], dict] = {}
    out: list[dict] = []
    # Sort fg2 before fg1 so FG2 rows keep primary ordering
    ordered = sorted(rows, key=lambda r: (0 if r.get('study') == 'fg2' else 1, r['batch'], r['run_id']))
    for r in ordered:
        arm = r['arm']
        if len(specs_by_arm[arm]) > 1 or (r.get('study') != 'fg1' and len(fg2_batches_by_arm[arm]) > 1):
            if len(specs_by_arm[arm]) > 1 and r.get('spec_source'):
                spec_label = {'d2_bank': 'D2 bank', 'lean_f2': 'lean lazy', 'public_only': 'public-only'}.get(
                    str(r['spec_source']), str(r['spec_source'])
                )
                arm = f"{arm} [{r['batch']}, {spec_label}]"
            else:
                arm = f"{arm} [{r['batch']}]"
        key = (r['state_key'], arm)
        if key not in seen:
            item = dict(r) if arm != r['arm'] else r
            if arm != r['arm']:
                item['arm'] = arm
            seen[key] = item
            out.append(item)
        else:
            tagged = dict(r)
            tagged['arm'] = f"{arm} [{r['batch']}]" if f"[{r['batch']}]" not in arm else f"{arm} #{r['run_id']}"
            out.append(tagged)
    return out


def _arm_has_spec_gate(arm_rows: list[dict]) -> bool:
    """Return True if this series actually runs an executable spec gate."""
    for r in arm_rows:
        if (r.get('f_gate_checks') or 0) > 0:
            return True
        if r.get('spec_source') in ('d2_bank', 'lean_f2'):
            return True
    return False


def _arm_is_at_fail(arm_rows: list[dict]) -> bool:
    return any(
        r.get('trigger_policy') == 'at_fail' or str(r.get('arm') or '').startswith('F2-at-fail')
        for r in arm_rows
    )


def _render_family_section(
    title: str,
    rows: list[dict],
    preferred_arms: list[str],
    *,
    notes: list[str] | None = None,
    show_f_gate: bool = False,
    gate_is_public_pass: bool = True,
) -> list[str]:
    if not rows:
        return []
    deduped = _dedupe_section_rows(rows)
    by_state: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in deduped:
        by_state[r['state_key']][r['arm']] = r

    present_arms = {r['arm'] for r in deduped}
    arms = _arm_order(present_arms, preferred_arms)

    lines: list[str] = [f'## {title}', '']
    for note in (notes or []):
        lines.append(f'> {note}')
    if notes:
        lines.append('')

    # --- Summary Table per Arm ---
    lines.append(
        '| Arm | Runs (eval/tot) | Trig / Not-trig | Delivered (ITT) | Rescues (trig+notrig / C-fail) '
        '| Regressions (trig+notrig / C-pass) | Unchanged (pass/fail) | Partial-credit Δ (sum, mean) '
        '| Decisions | Defect classes | Cache / Fresh | New $ / Hist $ | Median gross / net s | Flags |'
    )
    lines.append('|' + ' --- |' * 14)

    for arm in arms:
        arm_rows = [r for r in deduped if r['arm'] == arm]
        tot = len(arm_rows)
        eval_rows = [r for r in arm_rows if r.get('evaluated') and r.get('live_C_hidden') is not None]
        n_eval = len(eval_rows)

        n_trig = sum(bool(r.get('triggered')) for r in arm_rows)
        n_notrig = tot - n_trig
        n_deliv = sum(bool(r.get('delivered')) for r in arm_rows)

        c_fail_eval = [r for r in eval_rows if r.get('live_C_hidden') != 'pass']
        c_pass_eval = [r for r in eval_rows if r.get('live_C_hidden') == 'pass']

        rescues_trig = sum(r.get('outcome_vs_live_C') == 'rescue' and bool(r.get('triggered')) for r in eval_rows)
        rescues_notrig = sum(r.get('outcome_vs_live_C') == 'rescue' and not r.get('triggered') for r in eval_rows)
        regr_trig = sum(r.get('outcome_vs_live_C') == 'regression' and bool(r.get('triggered')) for r in eval_rows)
        regr_notrig = sum(r.get('outcome_vs_live_C') == 'regression' and not r.get('triggered') for r in eval_rows)
        both_pass = sum(r.get('outcome_vs_live_C') == 'both_pass' for r in eval_rows)
        both_fail = sum(r.get('outcome_vs_live_C') == 'both_fail' for r in eval_rows)

        deltas = [r['partial_credit_delta'] for r in eval_rows if r.get('partial_credit_delta') is not None]
        delta_str = f'{sum(deltas):+d} ({sum(deltas) / len(deltas):+.2f})' if deltas else '-'

        dec_counts = Counter()
        def_counts = Counter()
        for r in arm_rows:
            for d in (r.get('decisions') or ([] if not r.get('decision') else [r['decision']])):
                dec_counts[d] += 1
            for df in (r.get('defect_classes') or ([] if not r.get('defect_class') else [r['defect_class']])):
                def_counts[df] += 1

        cache_hits = sum(int(r.get('cache_hits') or 0) for r in arm_rows)
        fresh_reqs = sum(int(r.get('fresh_requests') or 0) for r in arm_rows)
        new_usd = sum(float(r.get('new_spend_usd') or 0.0) + float(r.get('spec_cost_usd') or 0.0) for r in arm_rows)
        hist_usd = sum(
            float(r.get('replayed_historical_cost_usd') or 0.0) + float(r.get('spec_historical_cost_usd') or 0.0)
            for r in arm_rows
        )

        gross_vals = [float(r['gross_attempt_seconds']) for r in arm_rows if r.get('gross_attempt_seconds') is not None]
        net_vals = [float(r['local_net_s']) for r in arm_rows if r.get('local_net_s') is not None]

        n_repro_fail = sum(r.get('nontriggered_repro_ok') is False for r in arm_rows)
        n_pair_fail = sum(r.get('pairing_ok') is False and r.get('nontriggered_repro_ok') is not False for r in arm_rows)
        flag_parts = []
        if n_pair_fail:
            flag_parts.append(f'pair!={n_pair_fail}')
        if n_repro_fail:
            flag_parts.append(f'NONTRIG!=C:{n_repro_fail}')
        flag_str = ' '.join(flag_parts) if flag_parts else 'OK'

        rescue_str = f'{rescues_trig + rescues_notrig} ({rescues_trig}+{rescues_notrig})/{len(c_fail_eval)}' if c_fail_eval else '-'
        regr_str = f'{regr_trig + regr_notrig} ({regr_trig}+{regr_notrig})/{len(c_pass_eval)}' if c_pass_eval else '-'
        unchanged_str = f'{both_pass}p / {both_fail}f' if eval_rows else '-'

        lines.append(
            f'| {arm} | {n_eval}/{tot} | {n_trig} / {n_notrig} | {n_deliv}/{tot} | {rescue_str} '
            f'| {regr_str} | {unchanged_str} | {delta_str} | {_fmt_counter(dec_counts)} '
            f'| {_fmt_counter(def_counts)} | {cache_hits} / {fresh_reqs} '
            f'| ${new_usd:.4f} / ${hist_usd:.4f} | {_fmt_median(gross_vals)} / {_fmt_median(net_vals)} | {flag_str} |'
        )

    # Optional F2 / F gate details table
    if show_f_gate:
        lines += ['', '### Gate & Witness Summary', '']
        fa_header = 'Safety FA (fired on C-pass)' if gate_is_public_pass else 'Safety FA (public-pass C-pass only)'
        lines.append(f'| Arm | Gate checks | Gate fired | {fa_header} | Witness kinds | Violated POST IDs | Total interventions |')
        lines.append('|' + ' --- |' * 7)
        any_at_fail_gate = False
        for arm in arms:
            arm_rows = [r for r in deduped if r['arm'] == arm]
            checks = sum(int(r.get('f_gate_checks') or 0) for r in arm_rows)
            fired = sum(bool(r.get('f_gate_fired')) for r in arm_rows)
            safety_rows = [r for r in arm_rows if r.get('live_C_hidden') == 'pass']
            safety_fa = sum(bool(r.get('f_gate_fired')) for r in safety_rows)
            kinds = Counter(r['f_witness_kind'] for r in arm_rows if r.get('f_witness_kind'))
            posts = Counter(pid for r in arm_rows for pid in (r.get('f_violated_post_ids') or []))
            intervs = sum(int(r.get('interventions_count') or 0) for r in arm_rows)
            has_gate = _arm_has_spec_gate(arm_rows)
            is_at_fail = (not gate_is_public_pass) or _arm_is_at_fail(arm_rows)
            if not has_gate:
                sfa_str = '-'
            elif is_at_fail:
                any_at_fail_gate = True
                sfa_str = 'N/A (public-fail)'
            else:
                sfa_str = f'{safety_fa}/{len(safety_rows)}' if safety_rows else '-'
            lines.append(
                f'| {arm} | {checks} | {fired}/{len(arm_rows)} | {sfa_str} '
                f'| {_fmt_counter(kinds)} | {_fmt_counter(posts)} | {intervs} |'
            )
        if any_at_fail_gate:
            lines.append('')
            lines.append(
                '> Note: Gate firings on public-failing candidates (including C-self-recovering states) are **not** '
                'safety false alarms—the tested snapshot fails public tests and differs from live C\'s eventual passing submission.'
            )

    # --- Per-State Matrix ---
    lines += ['', '### Per-State Rows', '']
    lines.append('| State | Role | Live C | ' + ' | '.join(arms) + ' |')
    lines.append('|' + ' --- |' * (len(arms) + 3))

    def _sort_key(sk: str) -> tuple[int, str]:
        sample = next(iter(by_state[sk].values()))
        role = _state_role(sample)
        rank = {'fail': 0, 'safe': 1}.get(role, 2)
        return (rank, sk)

    for sk in sorted(by_state, key=_sort_key):
        arm_map = by_state[sk]
        sample = next(iter(arm_map.values()))
        role = _state_role(sample)
        if sample.get('live_C_hidden') == 'pass':
            lc = 'PASS'
        elif sample.get('live_C_hidden') is not None:
            lc = f"{sample.get('live_C_passed')}/{sample.get('live_C_total') or '?'}"
        else:
            lc = 'unpaired'
        cells = [_cell(arm_map.get(a)) for a in arms]
        lines.append(f'| {sk} | {role} | {lc} | ' + ' | '.join(cells) + ' |')

    lines.append('')
    return lines


def _render_c_census_section(rows: list[dict]) -> list[str]:
    c_rows = [r for r in rows if r.get('arm') == 'C']
    if not c_rows:
        return []
    lines: list[str] = ['## Live C Baseline Census & Determinism Checks', '']
    by_batch: dict[str, list[dict]] = defaultdict(list)
    for r in c_rows:
        by_batch[r['batch']].append(r)

    lines.append('| Batch | Runs (eval/tot) | Hidden PASS | Trajectory breakdown | Median actions | Median wall s | Det/repro check |')
    lines.append('|' + ' --- |' * 7)
    for batch, brows in sorted(by_batch.items()):
        ev_rows = [r for r in brows if r.get('evaluated')]
        passes = sum(r.get('hidden') == 'pass' for r in ev_rows)
        tclasses = Counter(r.get('live_C_trajectory_class') or 'unknown' for r in brows)
        acts = [float(r['actions']) for r in brows if r.get('actions') is not None]
        walls = [float(r['gross_attempt_seconds']) for r in brows if r.get('gross_attempt_seconds') is not None]
        checked = [r for r in brows if r.get('pairing_ok') is not None]
        det_str = f"{sum(bool(r['pairing_ok']) for r in checked)}/{len(checked)} exact" if checked else '-'
        lines.append(
            f'| {batch} | {len(ev_rows)}/{len(brows)} | {passes}/{len(ev_rows)} '
            f'| {_fmt_counter(tclasses)} | {_fmt_median(acts)} | {_fmt_median(walls)} | {det_str} |'
        )

    lines += ['', '### Live C Per-State Rows', '']
    lines.append('| Batch | State | Exit | Hidden | Trajectory class | Actions | Repairs | Gross s | Public trace | Det match |')
    lines.append('|' + ' --- |' * 10)
    for r in sorted(c_rows, key=lambda x: (x['batch'], x['state_key'])):
        hid = 'PASS' if r.get('hidden') == 'pass' else (
            f"{r.get('hidden_passed')}/{r.get('hidden_total')}" if r.get('evaluated') else 'uneval'
        )
        pt = f"{r.get('public_tests', 0)} tests / {r.get('distinct_tested', 0)} dist"
        det = 'EXACT' if r.get('pairing_ok') is True else ('DIFF!' if r.get('pairing_ok') is False else '-')
        lines.append(
            f"| {r['batch']} | {r['state_key']} | {r.get('exit')} | {hid} "
            f"| {r.get('live_C_trajectory_class') or '-'} | {r.get('actions')} | {r.get('repairs')} "
            f"| {r.get('gross_attempt_seconds')} | {pt} | {det} |"
        )
    lines.append('')
    return lines


def _render_audit_flags(rows: list[dict]) -> list[str]:
    flagged = [r for r in rows if r.get('pairing_ok') is False or r.get('nontriggered_repro_ok') is False]
    lines = ['## Pairing & Non-Triggered C-Reproduction Audit', '']
    if not flagged:
        checked = sum(r.get('pairing_ok') is not None for r in rows)
        lines.append(f'All {checked} checked runs passed prefix/trigger-hash pairing and non-triggered exact-C reproduction invariants (**0 flags**).')
        lines.append('')
        return lines

    lines.append(f'**WARNING: {len(flagged)} run(s) flagged for pairing or non-triggered reproduction violations!**')
    lines.append('')
    lines.append('| Batch | Run ID | Arm | Mode | Prefix OK | Trig hash OK | Non-trig repro OK | Diverge at / Trig call |')
    lines.append('|' + ' --- |' * 8)
    for r in flagged:
        lines.append(
            f"| {r['batch']} | {r['run_id']} | {r['arm']} | {r.get('pairing_mode')} "
            f"| {r.get('prefix_identical_to_live_C')} | {r.get('trigger_hash_equals_live_C')} "
            f"| {r.get('nontriggered_repro_ok')} | {r.get('responses_diverge_at')} / {r.get('trigger_model_call_index')} |"
        )
    lines.append('')
    return lines


def _cross_source_series_label(r: dict) -> str:
    """Assign an unambiguous per-(batch, spec_source) series label for the cross-source contrast."""
    arm = r['arm']
    batch = r['batch']
    ss = r.get('spec_source')
    if arm == 'F2-at-fail':
        if ss == 'd2_bank' or (ss is None and batch == 'f2af'):
            return f'F2-at-fail ({batch}, D2 bank)'
        if ss == 'lean_f2' or (ss is None and batch == 'f2afl'):
            return f'F2-at-fail ({batch}, lean lazy)'
        return f'F2-at-fail ({batch})'
    if arm == 'F2-at-fail-public':
        return f'F2-at-fail-public ({batch})'
    if arm in ('G2-replan', 'G2-refresh', 'G2-sham'):
        return f'{arm} ({batch}, overlap)'
    return f'{arm} ({batch})'


def _render_overlap_summary(series_rows: list[dict], series_order: list[str], overlap_states: set[str]) -> list[str]:
    """Render a compact summary restricted strictly to the overlapping states shared with G2."""
    ov_rows = [r for r in series_rows if r['state_key'] in overlap_states]
    if not ov_rows:
        return []
    # Count fail/safe states in overlap
    by_sk = {}
    for r in ov_rows:
        by_sk.setdefault(r['state_key'], r)
    n_fail = sum(r.get('live_C_hidden') not in (None, 'pass') for r in by_sk.values())
    n_safe = sum(r.get('live_C_hidden') == 'pass' for r in by_sk.values())
    lines = [
        f'### Matched Overlap Summary ({len(overlap_states)} Overlapping States: {n_fail} C-fail + {n_safe} C-safe)',
        '',
        '| Series | Overlap Runs | Gate Fired | Rescues (`/C-fail`) | Regressions (`/C-safe`) | Partial-Credit Δ (sum, mean) |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for arm in series_order:
        ar = [r for r in ov_rows if r['arm'] == arm]
        if not ar:
            continue
        ev = [r for r in ar if r.get('evaluated') and r.get('live_C_hidden') is not None]
        cf = [r for r in ev if r.get('live_C_hidden') != 'pass']
        cp = [r for r in ev if r.get('live_C_hidden') == 'pass']
        resc = sum(r.get('outcome_vs_live_C') == 'rescue' for r in ev)
        regr = sum(r.get('outcome_vs_live_C') == 'regression' for r in ev)
        fired = sum(bool(r.get('f_gate_fired')) for r in ar)
        gate_str = f'{fired}/{len(ar)}' if _arm_has_spec_gate(ar) else '-'
        deltas = [r['partial_credit_delta'] for r in ev if r.get('partial_credit_delta') is not None]
        dstr = f'{sum(deltas):+d} ({sum(deltas) / len(deltas):+.2f})' if deltas else '-'
        rstr = f'{resc}/{len(cf)}' if cf else '-'
        gstr = f'{regr}/{len(cp)}' if cp else '-'
        lines.append(f'| {arm} | {len(ar)} | {gate_str} | {rstr} | {gstr} | {dstr} |')
    lines.append('')
    return lines


def _render_excluded_section(excluded_rows: list[dict]) -> list[str]:
    if not excluded_rows:
        return []
    lines = [
        '## Excluded / Invalid Runs (Omitted from Efficacy Aggregates)',
        '',
        '> These runs are excluded from all efficacy tables above (per A6 / setup-error policy). '
        'Their paid API spend remains in canonical ledger totals (`api-ledger-fg2.json`).',
        '',
        '| Batch | Run ID | State | Arm | Spec Source | Exclusion Reason | Hidden | New $ (in ledger) |',
        '|' + ' --- |' * 8,
    ]
    for r in sorted(excluded_rows, key=lambda x: (x['batch'], x['run_id'])):
        hid = 'PASS' if r.get('hidden') == 'pass' else (
            f"{r.get('hidden_passed')}/{r.get('hidden_total')}" if r.get('evaluated') else 'uneval'
        )
        new_usd = float(r.get('new_spend_usd') or 0.0) + float(r.get('spec_cost_usd') or 0.0)
        lines.append(
            f"| {r['batch']} | {r['run_id']} | {r['state_key']} | {r['arm']} "
            f"| {r.get('spec_source') or '-'} | {r.get('exclusion_reason') or 'invalid'} | {hid} | ${new_usd:.4f} |"
        )
    lines.append('')
    return lines


def build_report(rows: list[dict], *, title: str = 'FG2 Matched Results Report') -> str:
    """Build complete multi-section Markdown report from ``analyze_fg2.collect`` records."""
    valid_rows = [r for r in rows if r.get('efficacy_valid', True)]
    excluded_rows = [r for r in rows if r.get('efficacy_valid') is False]

    lines: list[str] = [f'# {title}', '']
    batches = sorted({f"{r['study']}:{r['batch']}" for r in rows})
    uneval_n = sum(not r.get('evaluated') for r in valid_rows)
    excl_note = f", excluded invalid: {len(excluded_rows)}" if excluded_rows else ''
    lines.append(
        f"Batches: `{', '.join(batches)}` | Total runs: **{len(rows)}** "
        f"(valid efficacy: {len(valid_rows)}, evaluated: {len(valid_rows) - uneval_n}, unevaluated: {uneval_n}{excl_note})."
    )
    lines.append('')

    dev_rows = [r for r in valid_rows if not _is_pilot_row(r)]
    pilot_rows = [r for r in valid_rows if _is_pilot_row(r)]

    # 1. Live C census & determinism checks (pc, det3, etc.)
    lines += _render_c_census_section(valid_rows)

    # 2. G2 family vs Live C & Overnight G reference (dev states)
    g2_fg2_rows = [r for r in dev_rows if r['arm_family'] == 'G2']
    g1_ref_rows = [r for r in dev_rows if r['arm_family'] == 'G' or r['arm'] == 'C-R0']
    if g2_fg2_rows:
        g2_states = {r['state_key'] for r in g2_fg2_rows}
        matched_g1 = [r for r in g1_ref_rows if r['state_key'] in g2_states]
        notes = [
            'In-sample development cohort (G2_DESIGN.md §2.6): dev rules were motivated by these states; '
            'do not interpret dev rescue/safety counts as out-of-sample population rates.',
            'v1 G2-replan vs G2-refresh is a package comparison (evidence + frontier instructions + local framing), '
            'not an evidence-only ablation (G2_DESIGN.md §2.5). G2-sham is an active procedural cue.',
        ]
        if matched_g1:
            notes.append(f'Matched overnight G reference rows included from fg-study on {len({r["state_key"] for r in matched_g1})}/{len(g2_states)} G2 states.')
        lines += _render_family_section(
            'G2 Family vs Live C & Overnight G Reference (Dev States)',
            g2_fg2_rows + matched_g1,
            G2_SECTION_ARMS,
            notes=notes,
        )
    elif g1_ref_rows and not any(r['arm_family'] == 'C2' for r in dev_rows):
        lines += _render_family_section(
            'Overnight G Reference vs Live C',
            g1_ref_rows,
            G2_SECTION_ARMS,
        )

    # 3. C2 upfront controls (& C2+G2) vs Live C (dev states)
    c2_rows = [r for r in dev_rows if r['arm_family'] in ('C2', 'C2+G2')]
    if c2_rows:
        c2_states = {r['state_key'] for r in c2_rows}
        matched_r0 = [r for r in dev_rows if r['arm'] == 'C-R0' and r['state_key'] in c2_states]
        lines += _render_family_section(
            'C2 Upfront Controls vs Live C (Dev States)',
            c2_rows + matched_r0,
            C2_SECTION_ARMS,
            notes=[
                'Upfront arms (C2-direct, C2-refined, C-R0) change the turn-0 plan by design; '
                'same-prefix matching against live C is N/A.',
            ],
        )

    # 4. F2 family vs Live C & Overnight F reference (dev states)
    f2_natural_rows = [
        r for r in dev_rows
        if r['arm_family'] == 'F2' and r['arm'] not in ('F2-at-fail', 'F2-at-fail-public')
    ]
    f1_ref_rows = [r for r in dev_rows if r['arm_family'] == 'F']
    if f2_natural_rows:
        f2_states = {r['state_key'] for r in f2_natural_rows}
        matched_f1 = [r for r in f1_ref_rows if r['state_key'] in f2_states]
        notes = [
            'Natural-trigger F2 arms fire on authoritative public pass rejected by the statement-only executable spec gate. '
            'F2-oracle-replan uses an explicitly labelled bounded small-input brute-force oracle (kept separate from pure property mode).',
            'F2-blind (blind_trigger=gate_fail) is an evidence-content control, not a deployable policy (F2_DESIGN.md §4.2).',
        ]
        if matched_f1:
            notes.append(f'Matched overnight F reference rows included from fg-study on {len({r["state_key"] for r in matched_f1})}/{len(f2_states)} F2 states.')
        lines += _render_family_section(
            'F2 Family vs Live C & Overnight F Reference (Dev States)',
            f2_natural_rows + matched_f1,
            F2_SECTION_ARMS,
            notes=notes,
            show_f_gate=True,
        )
    elif f1_ref_rows:
        lines += _render_family_section(
            'Overnight F Reference vs Live C',
            f1_ref_rows,
            F2_SECTION_ARMS,
            show_f_gate=True,
        )

    # 5. Matched Cross-Source Contrast: strictly separated by batch and spec source (D2 vs lean vs public-only)
    at_fail_rows = [r for r in dev_rows if r['arm'] in ('F2-at-fail', 'F2-at-fail-public')]
    excluded_af = [r for r in excluded_rows if r['arm'] in ('F2-at-fail', 'F2-at-fail-public')]
    if at_fail_rows:
        af_states = {r['state_key'] for r in at_fail_rows}
        matched_g2 = [r for r in dev_rows if r['arm'] in ('G2-replan', 'G2-refresh', 'G2-sham') and r['state_key'] in af_states]
        overlap_states = {r['state_key'] for r in matched_g2}

        labeled_cross: list[dict] = []
        for r in at_fail_rows + matched_g2:
            item = dict(r)
            item['arm'] = _cross_source_series_label(r)
            labeled_cross.append(item)

        present_cross = {r['arm'] for r in labeled_cross}
        preferred_cross = [
            'F2-at-fail-public (f2af)',
            'F2-at-fail (f2afl, lean lazy)',
            'F2-at-fail (f2af, D2 bank)',
            'G2-replan (g2a, overlap)',
            'G2-refresh (g2a, overlap)',
            'G2-sham (g2a, overlap)',
        ]
        cross_order = _arm_order(present_cross, preferred_cross)
        cross_notes = [
            'Evaluated on matched G public-failure trigger states. Batches and spec sources are kept strictly separate: '
            'public-only (`f2af` F2-at-fail-public), lean lazy property specs (`f2afl` F2-at-fail), and valid D2-banked '
            'property specs (`f2af` F2-at-fail, 3 banked tasks only), alongside G2 arms on the overlapping states.',
            'Gate firings on public-failing candidates (including C-self-recovering states) are NOT safety false alarms '
            'because the tested snapshot fails public tests and differs from live C\'s eventual passing submission.',
        ]
        if excluded_af:
            excl_ids = ', '.join(f"`{r['run_id']}` ({r.get('exclusion_reason')})" for r in sorted(excluded_af, key=lambda x: x['run_id']))
            cross_notes.append(
                f'Excluded invalid runs omitted from efficacy tables (costs retained in ledger only): {excl_ids}.'
            )

        section_lines = _render_family_section(
            'Matched Cross-Source Contrast: F2-at-fail vs F2-at-fail-public vs G2-replan',
            labeled_cross,
            cross_order,
            notes=cross_notes,
            show_f_gate=True,
            gate_is_public_pass=False,
        )
        # Insert the explicit overlap table right before Per-State Rows when overlap exists
        if overlap_states:
            ov_lines = _render_overlap_summary(labeled_cross, cross_order, overlap_states)
            try:
                idx = section_lines.index('### Per-State Rows')
                section_lines = section_lines[:idx] + ov_lines + section_lines[idx:]
            except ValueError:
                section_lines += ov_lines
        lines += section_lines

    # 6. Pilot cohort intervention tables (non-C arms on pilot tasks, paired with pc)
    pilot_interventions = [r for r in pilot_rows if r['arm'] != 'C']
    if pilot_interventions:
        lines += _render_family_section(
            'Pilot Cohort Matched Results (Paired with fg2-study/runs/pc)',
            pilot_interventions,
            PILOT_ARM_ORDER,
            notes=[
                'Outcome-blind pilot cohort (A2/A3; 10 tasks, seeds 2108–2110). Paired with live C in fg2-study/runs/pc.',
            ],
            show_f_gate=any(r['arm_family'] == 'F2' for r in pilot_interventions),
        )

    # 7. Excluded / Invalid Runs (if any)
    lines += _render_excluded_section(excluded_rows)

    # 8. Pairing & Non-Triggered Reproduction Audit
    lines += _render_audit_flags(valid_rows)
    return '\n'.join(lines).rstrip() + '\n'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Generate FG2 matched Markdown tables per arm family.')
    parser.add_argument('batches', nargs='+', help='Batch names (e.g., det3 pc g2a f2s1 f2af) or directories.')
    parser.add_argument('--out', default=None, help='Optional Markdown file output path.')
    parser.add_argument('--title', default='FG2 Matched Results Report', help='Report title.')
    parser.add_argument('--include-overnight', action='store_true',
                        help='Also load existing overnight FG1 reference batches (g1/gsafe/g1r/gext/probe-r0/f1/f2/fext).')
    parser.add_argument('--fg2-study', default=None, help='Override FG2 study root.')
    parser.add_argument('--fg1-study', default=None, help='Override FG1 overnight study root.')
    args = parser.parse_args(argv)

    fg2 = Path(args.fg2_study) if args.fg2_study else analyze_fg2.FG2_STUDY
    fg1 = Path(args.fg1_study) if args.fg1_study else analyze_fg2.FG1_STUDY
    batches = list(args.batches)
    if args.include_overnight:
        for ref in OVERNIGHT_G_BATCHES + OVERNIGHT_F_BATCHES:
            bname = ref.split(':', 1)[1]
            if (fg1 / 'runs' / bname).is_dir() and ref not in batches:
                batches.append(ref)

    rows = analyze_fg2.collect(batches, fg2_study=fg2, fg1_study=fg1)
    md = build_report(rows, title=args.title)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding='utf-8')
    print(md)
    return 0


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    raise SystemExit(main())
