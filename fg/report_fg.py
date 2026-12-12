"""Matched results tables for F and G (python -m fg.report_fg OUT.md BATCH [BATCH ...]).

C reference per state = the live C rerun when one exists in the given batches, else the official C outcome (valid only
because determinism was checked; the arm's trigger-hash match column shows the state equivalence per run).
"""
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from .analyze_fg import STUDY, collect

ARM_ORDER = ['C', 'G-replan', 'G-refresh', 'G-diagnosis', 'G-sham', 'F-property', 'F-stress', 'F-sham', 'F-oracle',
             'F-property-v2', 'F-sham-v2', 'F-oracle-v2', 'C+LB', 'G-sham+LB', 'C-R0']


def cell(r):
    if r is None:
        return '·'
    hp, ht = r.get('hidden_passed'), r.get('hidden_total')
    mark = 'PASS' if r.get('hidden') == 'pass' else ('none' if r.get('hidden') == 'missing_submission' else f'{hp}/{ht}')
    extra = []
    if r.get('g_decision'):
        extra.append(r['g_decision'][:3])
    if r.get('g_delivered') is False and r.get('g_triggered'):
        extra.append('undelivered')
    if r.get('g_trigger_equals_live_C') is False or r.get('f_trigger_equals_live_C') is False             or r.get('prefix_identical_to_live_C') is False:
        extra.append('state≠')
    return mark + (f" ({','.join(extra)})" if extra else '')


def build(rows):
    by_state = defaultdict(dict)
    for r in rows:
        by_state[r['state_id']][r['arm']] = r
    arms = [a for a in ARM_ORDER if any(a in v for v in by_state.values())]
    lines = ['| State | live C | ' + ' | '.join(arms) + ' |', '|' + ' --- |' * (len(arms) + 2)]
    summary = defaultdict(lambda: defaultdict(list))
    for sid in sorted(by_state, key=lambda s: (s.split(':')[0], s)):
        arms_here = by_state[sid]
        any_row = next(iter(arms_here.values()))
        c_pass = any_row.get('live_C_hidden') == 'pass'
        off = 'PASS' if c_pass else f"{any_row.get('live_C_passed')}/40"
        lines.append(f'| {sid} | {off} | ' + ' | '.join(cell(arms_here.get(a)) for a in arms) + ' |')
        safety = sid.split(':')[0] in ('Gs', 'Fs')
        for a, r in arms_here.items():
            s = summary[a]
            p = r['hidden'] == 'pass'
            s['states'].append(sid)
            s['pass'].append(p)
            s['safety' if safety else 'fail'].append(p)
            if not safety and p and not c_pass:
                s['rescue'].append(sid)
            if p is False and c_pass:
                s['regression'].append(sid)
            s['cases'].append(r.get('hidden_passed') or 0)
            s['wall'].append(r.get('wall') or 0)
            s['local_tokens'].append((r.get('local_prompt_tokens') or 0) + (r.get('local_completion_tokens') or 0))
            s['usd'].append(r.get('g_cost_usd') or 0.0)
            s['delivered'].append(bool(r.get('g_delivered')) or bool(r.get('f_deliveries')))
            if r.get('g_decision'):
                s['decisions'].append(r['g_decision'])
    lines += ['', '| Arm | Runs | Fail-state passes | Safety kept | Rescues vs C | Regressions vs C | Hidden cases '
                  '(sum) | Delivered | Decisions | Median wall s | Median local tokens | API $ (this run) |',
              '| --- |' * 1 + ' --- |' * 11]
    for a in arms:
        s = summary[a]
        dec = {d: s['decisions'].count(d) for d in sorted(set(s['decisions']))}
        lines.append(f"| {a} | {len(s['states'])} | {sum(s['fail'])}/{len(s['fail'])} | {sum(s['safety'])}/"
                     f"{len(s['safety'])} | {len(s['rescue'])} {s['rescue'] or ''} | {len(s['regression'])} "
                     f"{s['regression'] or ''} | {sum(s['cases'])} | {sum(s['delivered'])} | {dec or ''} | "
                     f"{statistics.median(s['wall']) if s['wall'] else '-'} | "
                     f"{int(statistics.median(s['local_tokens'])) if s['local_tokens'] else '-'} | "
                     f"{sum(s['usd']):.4f} |")
    return '\n'.join(lines)


def main(argv):
    out, batches = argv[0], argv[1:]
    rows = collect(batches)
    text = build(rows)
    Path(out).write_text(text + '\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main(sys.argv[1:])
