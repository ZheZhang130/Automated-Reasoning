"""Supplementary descriptive figures (SVG + CSV) from the sanitized analyzer output (stdlib only).

usage: python -I -X utf8 make_figures.py <package_dir>

Reads <package_dir>/analysis/monday_analysis.json only. Every figure is descriptive and is labelled with its
cohort (independent final validation, 20 tasks x 3 seeds). Categorical slots follow a fixed order:
B, C+, G, H, B-Guard. Values are direct-labelled and each SVG has a CSV table beside it.
"""
import csv
import io
import json
import sys
from html import escape
from pathlib import Path

ARMS = ('B', 'C+', 'G', 'H', 'B-Guard')
COLOR = {'B': '#257de0', 'C+': '#f47230', 'G': '#00b894', 'H': '#f2a600', 'B-Guard': '#ee7fac'}
TEXT, TEXT2, GRID, SURFACE = '#191919', '#666666', '#e3e3e3', '#ffffff'
FONT = "font-family='system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif'"
COHORT = 'Independent final validation: 20 unseen tasks (4E/8M/8H) x 3 seeds, frozen judge'


def svg(width, height, body, title, subtitle):
    head = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' viewBox='0 0 {width} {height}' "
            f"{FONT} role='img' aria-label='{escape(title)}'>"
            f"<rect width='{width}' height='{height}' fill='{SURFACE}'/>"
            f"<text x='16' y='26' font-size='16' font-weight='600' fill='{TEXT}'>{escape(title)}</text>"
            f"<text x='16' y='45' font-size='11.5' fill='{TEXT2}'>{escape(subtitle)}</text>")
    return head + ''.join(body) + '</svg>\n'


def bar(x, y, w, h, color):
    """Bar anchored at its baseline (bottom) with a 4px rounded data end on top."""
    if h <= 0:
        return f"<rect x='{x:.1f}' y='{y:.1f}' width='{w:.1f}' height='1' fill='{color}'/>"
    r = min(4, h, w / 2)
    return (f"<path d='M{x:.1f},{y + h:.1f} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} H{x + w - r:.1f} "
            f"Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} V{y + h:.1f} Z' fill='{color}'/>")


def legend(x, y, arms):
    out = []
    for arm in arms:
        out.append(f"<rect x='{x}' y='{y - 9}' width='10' height='10' rx='2' fill='{COLOR[arm]}'/>"
                   f"<text x='{x + 14}' y='{y}' font-size='11.5' fill='{TEXT}'>{escape(arm)}</text>")
        x += 22 + 7.2 * len(arm) + 14
    return out


def write_csv(path, header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    Path(path).write_text(buf.getvalue(), encoding='utf-8', newline='\n')


def difficulty(a, out):
    arms = a['primary_frozen_judge']['arms']
    rows = [(arm, s, arms[arm]['by_difficulty'][s]['candidate_passed'], arms[arm]['by_difficulty'][s]['assigned'],
             arms[arm]['by_difficulty'][s]['unresolved']) for s in 'EMH' for arm in ARMS]
    write_csv(out / 'fig_difficulty_pass.csv', ('arm', 'stratum', 'passed', 'assigned', 'unresolved'), rows)
    W, H, left, top, plot_h = 760, 380, 56, 92, 220
    group_w = (W - left - 24) / 3
    bw = 22
    body = legend(left, 70, ARMS)
    for i, tick in enumerate((0, .25, .5, .75, 1)):
        y = top + plot_h - tick * plot_h
        body.append(f"<line x1='{left}' x2='{W - 24}' y1='{y:.1f}' y2='{y:.1f}' stroke='{GRID}' stroke-width='1'/>"
                    f"<text x='{left - 8}' y='{y + 4:.1f}' font-size='11' fill='{TEXT2}' text-anchor='end'>{int(tick * 100)}%</text>")
    names = {'E': 'Easy (12 cells/arm)', 'M': 'Medium (24 cells/arm)', 'H': 'Hard (24 cells/arm)'}
    for g, s in enumerate('EMH'):
        gx = left + g * group_w + (group_w - (len(ARMS) * bw + (len(ARMS) - 1) * 2)) / 2
        for k, arm in enumerate(ARMS):
            p, n, u = next((r[2], r[3], r[4]) for r in rows if r[0] == arm and r[1] == s)
            h = plot_h * p / n
            x = gx + k * (bw + 2)
            body.append(bar(x, top + plot_h - h, bw, h, COLOR[arm]))
            label = f'{p}' + ('*' if u else '')
            body.append(f"<text x='{x + bw / 2:.1f}' y='{top + plot_h - h - 5:.1f}' font-size='10' fill='{TEXT}' "
                        f"text-anchor='middle'>{label}</text>")
        body.append(f"<text x='{left + g * group_w + group_w / 2:.1f}' y='{top + plot_h + 20}' font-size='12' fill='{TEXT}' "
                    f"text-anchor='middle'>{names[s]}</text>")
    body.append(f"<text x='16' y='{H - 14}' font-size='10.5' fill='{TEXT2}'>Bar labels are hidden passes. "
                "* one unresolved H cell (provider HTTP 400) counted as not passed; upper bound +1. B-Guard is a read-only shadow of B.</text>")
    (out / 'fig_difficulty_pass.svg').write_text(svg(W, H, body, 'Hidden pass rate by difficulty', COHORT),
                                                 encoding='utf-8', newline='\n')


def cost(a, out):
    arms = a['primary_frozen_judge']['arms']
    bases = (('recurring', 'Recurring (plan excluded)'), ('cold_with_plan', 'Cold: full plan charged per attempt'),
             ('amortized_3seed_with_plan', 'Plan amortized over 3 seeds'))
    rows = []
    for arm in ARMS:
        for basis, _ in bases:
            c = arms[arm]['api_costs'][basis]
            rows.append((arm, basis, c['cold_usd']['per_assigned'], c['project_cached_usd']['per_assigned'],
                         c['conservative_usd']['per_assigned']))
    write_csv(out / 'fig_api_cost_per_attempt.csv',
              ('arm', 'basis', 'standard_usd_per_assigned', 'project_cached_usd_per_assigned',
               'conservative_6x_usd_per_assigned'), rows)
    W, H, left, top = 760, 400, 250, 92
    row_h, bar_h = 15, 12
    vmax = max(r[2] for r in rows)
    scale = (W - left - 90) / vmax
    body = legend(left, 70, ARMS)
    y = top
    for basis, label in bases:
        body.append(f"<text x='16' y='{y + 2.5 * row_h:.1f}' font-size='12' fill='{TEXT}'>{escape(label)}</text>")
        for arm in ARMS:
            v = next(r[2] for r in rows if r[0] == arm and r[1] == basis)
            w = v * scale
            body.append(f"<path d='M{left},{y:.1f} H{left + w - 4:.1f} Q{left + w:.1f},{y:.1f} {left + w:.1f},{y + 4:.1f} "
                        f"V{y + bar_h - 4:.1f} Q{left + w:.1f},{y + bar_h:.1f} {left + w - 4:.1f},{y + bar_h:.1f} H{left} Z' "
                        f"fill='{COLOR[arm]}'/>")
            body.append(f"<text x='{left + w + 6:.1f}' y='{y + 10:.1f}' font-size='10.5' fill='{TEXT}'>"
                        f"{escape(arm)}  ${v * 1000:.2f}m</text>")
            y += row_h
        y += 16
    body.append(f"<line x1='{left}' x2='{left}' y1='{top - 4}' y2='{y - 12}' stroke='{TEXT2}' stroke-width='1'/>")
    body.append(f"<text x='16' y='{H - 30}' font-size='10.5' fill='{TEXT2}'>Standard token price ($2/M input, $10/M output) per assigned attempt; "
                "$m = thousandths of a dollar. C+ and G share one physical plan per task;</text>")
    body.append(f"<text x='16' y='{H - 15}' font-size='10.5' fill='{TEXT2}'>cold and amortized bases are policy costs, "
                "not physical spend. B, H and B-Guard use no plan. Cached and 6x conservative values are in the CSV.</text>")
    (out / 'fig_api_cost_per_attempt.svg').write_text(
        svg(W, H, body, 'Frontier API cost per assigned attempt', COHORT), encoding='utf-8', newline='\n')


def paired(a, out):
    pairs = a['primary_frozen_judge']['paired']
    order = ('H-B', 'H-BGuard', 'H-G', 'H-C+', 'G-C+', 'BGuard-B')
    rows = []
    for label in order:
        p = pairs[label]
        t = p['task_clustered_pass_rate']
        rows.append((label, p['wins'], p['losses'], p['unresolved_pairs'], t['mean_delta'],
                     p['conditional_resolved_pair_mean_delta'], *t['student_t_ci95'], *t['bootstrap_ci95']))
    write_csv(out / 'fig_paired_deltas.csv',
              ('pair', 'wins', 'losses', 'unresolved_pairs', 'observed_yield_mean_delta',
               'conditional_resolved_mean_delta', 't95_low', 't95_high', 'bootstrap95_low', 'bootstrap95_high'), rows)
    W, H, left, right, top, row = 760, 380, 110, 20, 84, 40
    lo, hi = -0.1, 0.52
    sx = lambda v: left + (v - lo) / (hi - lo) * (W - left - right)
    body = []
    for tick in (-0.1, 0, 0.1, 0.2, 0.3, 0.4):
        x = sx(tick)
        body.append(f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{top - 10}' y2='{top + row * len(order) - 10}' "
                    f"stroke='{TEXT2 if tick == 0 else GRID}' stroke-width='1'/>"
                    f"<text x='{x:.1f}' y='{top + row * len(order) + 6}' font-size='11' fill='{TEXT2}' text-anchor='middle'>"
                    f"{tick * 100:+.0f} pp</text>")
    for i, r in enumerate(rows):
        y = top + i * row + 6
        label, wins, losses, unres, mean, cond, tl, th, bl, bh = r
        body.append(f"<text x='{left - 12}' y='{y + 4}' font-size='12' fill='{TEXT}' text-anchor='end'>{escape(label)}</text>")
        body.append(f"<line x1='{sx(tl):.1f}' x2='{sx(th):.1f}' y1='{y - 5}' y2='{y - 5}' stroke='{TEXT2}' stroke-width='2'/>")
        body.append(f"<line x1='{sx(bl):.1f}' x2='{sx(bh):.1f}' y1='{y + 5}' y2='{y + 5}' stroke='{COLOR['B']}' stroke-width='2'/>")
        body.append(f"<circle cx='{sx(mean):.1f}' cy='{y}' r='5' fill='{TEXT}' stroke='{SURFACE}' stroke-width='2'/>")
        body.append(f"<text x='{sx(max(th, bh)) + 8:.1f}' y='{y + 4}' font-size='10.5' fill='{TEXT2}'>"
                    f"{mean * 100:+.1f} pp  (W {wins} / L {losses}{' / U ' + str(unres) if unres else ''})</text>")
    body.append(f"<line x1='16' x2='38' y1='64' y2='64' stroke='{TEXT2}' stroke-width='2'/>"
                f"<text x='44' y='68' font-size='11' fill='{TEXT}'>Student-t 95% CI (20 task clusters)</text>"
                f"<line x1='280' x2='302' y1='64' y2='64' stroke='{COLOR['B']}' stroke-width='2'/>"
                f"<text x='308' y='68' font-size='11' fill='{TEXT}'>Stratified bootstrap 95% CI (20,000 resamples)</text>")
    body.append(f"<text x='16' y='{H - 14}' font-size='10.5' fill='{TEXT2}'>Dot: observed pass-yield difference (A - B) averaged over tasks; "
                "W/L/U = cell-level wins, losses, unresolved pairs. Zero losses do not establish equivalence.</text>")
    (out / 'fig_paired_deltas.svg').write_text(svg(W, H, body, 'Paired hidden-pass differences', COHORT),
                                               encoding='utf-8', newline='\n')


def h_routing(a, out):
    t = a['h_telemetry']
    local = t['local_accepted']
    guard = t['frontier_guard_fired']
    stage2 = t['stage2_entered']
    other = stage2 - guard
    segs = [('Local accept (clean public pass; conditional V1 check)', local, '#f2a600'), ('Frontier takeover, guard stop at action 2', guard, '#257de0'),
            ('Frontier takeover, full run', other, '#6a4ce2')]
    write_csv(out / 'fig_h_routing.csv', ('route', 'cells'), [(s[0], s[1]) for s in segs] +
              [('local accepts hidden-correct', t['local_accepted_hidden_pass']),
               ('local accepts hidden-wrong', t['local_accepted_wrong']),
               ('guard stops hidden-correct', t['frontier_guard_hidden_pass']),
               ('V1 evaluated', t['v1']['evaluated']), ('V1 triggered', t['v1']['triggers']),
               ('V1 sandbox runs', t['v1']['sandbox_runs']), ('V1 abstentions', t['v1']['abstentions'])])
    W, H, left, top, bh = 760, 260, 16, 64, 34
    total = sum(s[1] for s in segs)
    scale = (W - 32 - 2 * (len(segs) - 1)) / total
    x = left
    body = []
    for i, (label, n, color) in enumerate(segs):
        w = n * scale
        body.append(f"<rect x='{x:.1f}' y='{top}' width='{w:.1f}' height='{bh}' rx='3' fill='{color}'/>")
        if w > 28:
            body.append(f"<text x='{x + w / 2:.1f}' y='{top + bh / 2 + 5:.1f}' font-size='12' font-weight='600' "
                        f"fill='{TEXT}' text-anchor='middle'>{n}</text>")
        ly = top + bh + 22 + 18 * i
        body.append(f"<rect x='16' y='{ly - 10}' width='11' height='11' rx='2' fill='{color}'/>"
                    f"<text x='33' y='{ly}' font-size='11.5' fill='{TEXT}'><tspan font-weight='600'>{n}</tspan> "
                    f"{escape(label)}</text>")
        x += w + 2
    body.append(f"<text x='16' y='{H - 30}' font-size='10.5' fill='{TEXT2}'>All {t['local_accepted_hidden_pass']}/{local} local accepts "
                f"were hidden-correct ({t['local_accepted_wrong']} wrong). V1 evaluated {t['v1']['evaluated']}, "
                f"triggered {t['v1']['triggers']}, sandbox runs {t['v1']['sandbox_runs']}, abstained {t['v1']['abstentions']}.</text>")
    body.append(f"<text x='16' y='{H - 15}' font-size='10.5' fill='{TEXT2}'>Guard stops: {t['frontier_guard_hidden_pass']}/{guard} "
                "hidden-correct. Includes the one unresolved cell (provider HTTP 400 during frontier takeover).</text>")
    (out / 'fig_h_routing.svg').write_text(svg(W, H, body, 'How H-P-Stress-EA routed its 60 attempts', COHORT),
                                           encoding='utf-8', newline='\n')


def main():
    pkg = Path(sys.argv[1])
    a = json.loads((pkg / 'analysis' / 'monday_analysis.json').read_text(encoding='utf-8'))
    out = pkg / 'figures'
    out.mkdir(exist_ok=True)
    difficulty(a, out)
    cost(a, out)
    paired(a, out)
    h_routing(a, out)
    print(sorted(p.name for p in out.iterdir()))


if __name__ == '__main__':
    main()
