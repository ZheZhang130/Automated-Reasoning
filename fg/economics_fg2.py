"""Cold-start and amortized frontier economics, ledger reconciliation, and per-run latency for FG2.

Usage:
    python -m fg.economics_fg2 BATCH [BATCH ...] [--out FILE.md] [--json-out FILE.json]
                               [--seeds 3] [--fg2-study DIR] [--fg1-study DIR]

Accounting principles (2026-12-02 Codex pre-audit & 00_PLAN.md):
  1. Actual paid costs are resolved from ledger rows (``api-ledger-fg2.json``,
     ``api-ledger-fg.json``) when matched by ``request_id`` or ``ledger_index``,
     falling back to artifact/run token-derived standard USD.
  2. Cold cost per attempt = one unseen problem, single attempt: pays ALL required
     upfront artifacts (including parent ``plan-v1`` for ``C2-refined`` / ``C-R0``,
     and spec authoring for F/F2 when used) plus all triggered mid-run calls.
  3. Amortized cost per attempt = upfront per-task artifacts divided by ``SEEDS`` (3)
     plus per-attempt mid-run calls.
  4. Replays (cache hits) count **$0.00 new spend**, while their historical cost is
     reported separately AND retained in cold/amortized economic cost so caching never
     makes an arm appear artificially cheaper than a fresh problem.
  5. Unsuccessful paid ledger calls (pending / http_error / transport_error) are
     surfaced explicitly in ledger reconciliation and conservative spend (only
     ``completed`` rows release their pre-request conservative reservation).
  6. Gross vs. net latency is computed **per run first**, then summarized (median and
     mean) — never by summing marginal medians. Live and replay waits are reported
     separately.
  7. Historical B and C benchmarks from ``fg/docs/03_RESULTS.md`` §5 are explicitly
     labelled historical and unmatched (``final-main``, different cohort).
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from guided_agent import providers

from . import analyze_fg2, c2_plans, economics

SEEDS = economics.SEEDS  # 3

# Historical context from fg/docs/03_RESULTS.md §5 (final-main, n=180, 60 tasks x 3 seeds).
# Explicitly historical / UNMATCHED to FG2 dev or pilot states.
HISTORICAL_CONTEXT = [
    {
        'label': 'Official B (final-main, historical/unmatched)',
        'cohort': 'final-main (60 tasks x 3 seeds = 180; cached prompt prefix)',
        'passes': '174/180 (174/174 excl. 2 judge artifacts)',
        'cold_usd_per_attempt': round(1.8496 / 180, 5),       # 0.01028
        'amortized_usd_per_attempt': round(1.8496 / 180, 5),  # 0.01028 (no per-task artifact)
        'cold_usd_per_pass': round(1.8496 / 174, 5),          # 0.01063
        'amortized_usd_per_pass': round(1.8496 / 174, 5),     # 0.01063
        'requests_per_attempt': round(571 / 180, 2),          # 3.17
        'median_gross_cold_s': 12.0,
    },
    {
        'label': 'Official C (final-main, historical/unmatched)',
        'cohort': 'final-main (60 tasks x 3 seeds = 180)',
        'passes': '129/180',
        'cold_usd_per_attempt': 0.00951,
        'amortized_usd_per_attempt': round(0.00951 / 3, 5),   # 0.00317
        'cold_usd_per_pass': round(0.00951 * 180 / 129, 5),   # 0.01327
        'amortized_usd_per_pass': round((0.00951 / 3) * 180 / 129, 5),  # 0.00442
        'requests_per_attempt': 1.0,
        'median_gross_cold_s': None,
    },
]


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8'))


def _row_standard_cost(item: dict) -> float | None:
    if item.get('cost_usd_standard') is not None:
        return float(item['cost_usd_standard'])
    usage = item.get('usage') or {}
    pt, ct = usage.get('prompt_tokens'), usage.get('completion_tokens')
    if isinstance(pt, int) and isinstance(ct, int):
        return round((pt * providers.PRICE_STANDARD['input'] + ct * providers.PRICE_STANDARD['output']) / 1e6, 6)
    return None


def _row_conservative_cost(item: dict) -> float:
    usage = item.get('usage') or {}
    pt, ct = usage.get('prompt_tokens'), usage.get('completion_tokens')
    if (item.get('state') == 'completed'
            and isinstance(pt, int) and not isinstance(pt, bool) and pt >= 0
            and isinstance(ct, int) and not isinstance(ct, bool) and ct >= 0):
        return round((pt * providers.PRICE_CONSERVATIVE['input'] + ct * providers.PRICE_CONSERVATIVE['output']) / 1e6, 6)
    return float(item.get('bound_usd_conservative') or 0.0)


class LedgerIndex:
    """Lookup index over ``api-ledger-fg2.json`` and ``api-ledger-fg.json``."""

    def __init__(self, *, fg2_study: Path, fg1_study: Path):
        self.fg2_study = Path(fg2_study)
        self.fg1_study = Path(fg1_study)
        self.by_request_id: dict[str, dict] = {}
        self.by_index: dict[tuple[str, int], dict] = {}
        self.rows_by_ledger: dict[str, list[dict]] = {}
        self.meta_by_ledger: dict[str, dict] = {}
        self._load('fg2', self.fg2_study / 'api-ledger-fg2.json')
        self._load('fg1', self.fg1_study / 'api-ledger-fg.json')

    def _load(self, tag: str, path: Path) -> None:
        if not path.is_file():
            self.rows_by_ledger[tag] = []
            return
        data = _read_json(path)
        reqs = list(data.get('requests') or [])
        self.rows_by_ledger[tag] = reqs
        self.meta_by_ledger[tag] = {
            'path': str(path),
            'max_requests': data.get('max_requests'),
            'max_usd': data.get('max_usd'),
        }
        for i, item in enumerate(reqs):
            enriched = dict(item) | {
                '_ledger': tag,
                '_index': i,
                '_std_usd': _row_standard_cost(item),
                '_cons_usd': _row_conservative_cost(item),
            }
            self.by_index[(tag, i)] = enriched
            rid = item.get('request_id')
            if rid:
                self.by_request_id[rid] = enriched

    def lookup(self, *, request_id: str | None = None, ledger_tag: str | None = None,
               ledger_index: int | None = None) -> dict | None:
        if request_id and request_id in self.by_request_id:
            return self.by_request_id[request_id]
        if ledger_tag and ledger_index is not None:
            return self.by_index.get((ledger_tag, int(ledger_index)))
        return None

    def reconcile(self, tag: str = 'fg2') -> dict:
        reqs = self.rows_by_ledger.get(tag) or []
        by_group: dict[tuple[str, str, str], dict] = {}
        total_std = 0.0
        total_cons = 0.0
        n_completed = 0
        n_unsuccessful = 0
        unsuccessful_cons = 0.0
        for r in reqs:
            state = str(r.get('state') or 'unknown')
            std = _row_standard_cost(r) or 0.0
            cons = _row_conservative_cost(r)
            total_std += std
            total_cons += cons
            if state == 'completed':
                n_completed += 1
            else:
                n_unsuccessful += 1
                unsuccessful_cons += cons
            gk = (str(r.get('purpose') or '-'), str(r.get('arm') or r.get('kind') or '-'), str(r.get('prompt_id') or '-'))
            g = by_group.setdefault(gk, {
                'purpose': gk[0], 'arm_or_kind': gk[1], 'prompt_id': gk[2],
                'total': 0, 'completed': 0, 'unsuccessful': 0,
                'standard_usd': 0.0, 'conservative_usd': 0.0,
            })
            g['total'] += 1
            if state == 'completed':
                g['completed'] += 1
            else:
                g['unsuccessful'] += 1
            g['standard_usd'] = round(g['standard_usd'] + std, 6)
            g['conservative_usd'] = round(g['conservative_usd'] + cons, 6)

        meta = self.meta_by_ledger.get(tag) or {}
        return {
            'ledger': tag,
            'total_requests': len(reqs),
            'completed': n_completed,
            'unsuccessful': n_unsuccessful,
            'max_requests': meta.get('max_requests'),
            'max_usd': meta.get('max_usd'),
            'standard_usd': round(total_std, 6),
            'conservative_usd': round(total_cons, 6),
            'unsuccessful_conservative_usd': round(unsuccessful_cons, 6),
            'groups': sorted(by_group.values(), key=lambda x: (x['purpose'], x['arm_or_kind'], x['prompt_id'])),
        }

    def unsuccessful_for_arm(self, arm: str, tag: str = 'fg2') -> tuple[int, float]:
        """Count unsuccessful ledger calls (http_error/transport_error/pending) tagged to ``arm``."""
        cnt = 0
        cons = 0.0
        for r in self.rows_by_ledger.get(tag) or []:
            if r.get('state') != 'completed' and (r.get('arm') == arm or r.get('kind') == arm.lower()):
                cnt += 1
                cons += _row_conservative_cost(r)
        return cnt, round(cons, 6)


def _plan_v1_cost_and_latency(
    task_id: str,
    *,
    fg2_study: Path,
    fg1_study: Path,
    ledgers: LedgerIndex,
    explicit_path: str | None = None,
) -> tuple[float, float]:
    """Return ``(cost_usd, latency_seconds)`` for a task's ``plan-v1`` artifact."""
    candidates: list[Path] = []
    if explicit_path:
        candidates.append(Path(explicit_path))
    candidates.extend([
        c2_plans.plan_v1_path_for(fg2_study, task_id),
        fg2_study / 'guidance' / 'pilot-plans' / f'{task_id}.plan-v1.api.json',
        fg2_study / 'guidance' / 'final-plans' / f'{task_id}.plan-v1.api.json',
        fg1_study / 'guidance' / 'final-plans' / f'{task_id}.plan-v1.api.json',
    ])
    for p in candidates:
        if p.is_file():
            art = _read_json(p)
            row = ledgers.lookup(request_id=art.get('request_id'), ledger_tag='fg2', ledger_index=art.get('ledger_index'))
            cost = row['_std_usd'] if (row and row.get('_std_usd') is not None) else art.get('cost_usd')
            lat = row.get('latency_seconds') if (row and row.get('latency_seconds') is not None) else art.get('latency_seconds')
            return float(cost or 0.0), float(lat or 0.0)
    return 0.0, 0.0


def _spec_bank_cost_and_latency(
    task_id: str,
    rec: dict,
    *,
    fg2_study: Path,
    fg1_study: Path,
    ledgers: LedgerIndex,
) -> tuple[float, float, float, float, int]:
    """Resolve spec bank economics: ``(economic_cost, new_spend, replay_hist, author_latency_s, requests)``.

    For overnight ``F-*``: always upfront ``D2_BUNDLE_V1``.
    For ``F2-at-fail-public``: no spec bank (0 cost).
    For ``F2-*``: if lazily authored in this run, use actual ledger/telemetry cost; if reused
    from a compiled bank, look up the underlying bundle's historical authoring cost (lean F2
    bundle or ``d2-api-bundles``); if gate never ran (e.g., never reached public pass), lazy
    cold cost is 0.
    """
    arm = rec['arm']
    if arm == 'F2-at-fail-public':
        return 0.0, 0.0, 0.0, 0.0, 0

    def _lookup_d2_bundle() -> tuple[float, float]:
        for root in (fg2_study, fg1_study):
            for sub in (root / 'banks' / 'd2-api-bundles' / f'{task_id}.bundle.json',
                        root / 'reference' / 'fg-artifacts' / 'd2_api_bundles' / f'{task_id}.bundle.json'):
                if sub.is_file():
                    b = _read_json(sub)
                    row = ledgers.lookup(request_id=b.get('request_id'))
                    c = row['_std_usd'] if (row and row.get('_std_usd') is not None) else b.get('cost_usd')
                    lat = row.get('latency_seconds') if (row and row.get('latency_seconds') is not None) else b.get('latency_seconds') or b.get('seconds')
                    return float(c or 0.0), float(lat or 0.0)
        return 0.0, 0.0

    def _lookup_f2_bundle(kind: str) -> tuple[float, float] | None:
        for root in (fg2_study, fg1_study):
            bdir = root / 'banks' / 'f2' / kind / 'bundles'
            if not bdir.is_dir():
                continue
            for cand in sorted(bdir.glob(f'{task_id}*.json')):
                b = _read_json(cand)
                row = ledgers.lookup(request_id=b.get('request_id'))
                c = row['_std_usd'] if (row and row.get('_std_usd') is not None) else (
                    b.get('historical_cost_usd') if b.get('historical_cost_usd') is not None else b.get('cost_usd')
                )
                lat = row.get('latency_seconds') if (row and row.get('latency_seconds') is not None) else b.get('seconds')
                return float(c or 0.0), float(lat or 0.0)
        return None

    if arm.startswith('F-'):
        c, lat = _lookup_d2_bundle()
        return c, 0.0, c, lat, (1 if c > 0 else 0)

    f2 = rec.get('f2') or {}
    bt = f2.get('bank_telemetry') or {}
    bprov = f2.get('bank_provenance') or {}
    gate_ran = bool(f2.get('gate_runs')) or bool(bt.get('status') in ('reused', 'authored')) or bool(bprov)

    if bt.get('status') in ('skipped_difficulty', 'missing_bank') or not gate_ran:
        return 0.0, 0.0, 0.0, 0.0, 0

    if bt.get('authored_lazily'):
        row = ledgers.lookup(request_id=bt.get('request_id'))
        c = float(row['_std_usd'] if (row and row.get('_std_usd') is not None) else (bt.get('cost_usd') or 0.0))
        lat = float(bt.get('author_seconds') or bt.get('total_seconds') or 0.0)
        is_fresh = bool(bt.get('fresh_request', True)) and not bool(bt.get('cache_hit'))
        return c, (c if is_fresh else 0.0), (0.0 if is_fresh else c), lat, 1

    # Reused bank (preloaded or LazyBankProvider status == 'reused')
    kind = bt.get('kind') or ('oracle' if arm == 'F2-oracle-replan' else 'property')
    # Check if bank came from lean f2 spec or d2-api
    prompt_id = str(bprov.get('prompt_id') or '')
    if prompt_id.startswith('F2_SPEC') or 'banks/f2' in str(bt.get('bank_path') or '').replace('\\', '/'):
        found = _lookup_f2_bundle(kind)
        if found is not None:
            c, lat = found
            return c, 0.0, c, lat, 1
    c, lat = _lookup_d2_bundle()
    if c == 0.0:
        found = _lookup_f2_bundle(kind)
        if found is not None:
            c, lat = found
    return c, 0.0, c, lat, (1 if c > 0 else 0)


def _midrun_cost_from_ledger(rec: dict, row: dict, *, ledgers: LedgerIndex) -> tuple[float, float, float, int]:
    """Return ``(economic_cost, new_spend, replay_hist, requests_count)`` for mid-run calls."""
    ledger_tag = 'fg2' if row.get('study') == 'fg2' else 'fg1'
    arm = rec['arm']

    if rec.get('g'):
        g = rec['g']
        ivs = list(g.get('interventions') or [])
        if ivs:
            econ = new_spend = replay_hist = 0.0
            reqs = 0
            for iv in ivs:
                if not iv.get('frontier_requested'):
                    continue
                reqs += 1
                resp = iv.get('response') or {}
                lrow = ledgers.lookup(
                    request_id=resp.get('request_id'),
                    ledger_tag=ledger_tag,
                    ledger_index=resp.get('ledger_index'),
                )
                is_hit = bool(iv['cache_hit']) if iv.get('cache_hit') is not None else analyze_fg2._is_replay_response(resp)
                if is_hit:
                    h = lrow['_std_usd'] if (lrow and lrow.get('_std_usd') is not None) else (
                        iv.get('replayed_historical_cost_usd')
                        or resp.get('original_cost_usd')
                        or resp.get('cost_usd')
                        or 0.0
                    )
                    h = float(h or 0.0)
                    econ += h
                    replay_hist += h
                else:
                    ns = lrow['_std_usd'] if (lrow and lrow.get('_std_usd') is not None) else (
                        iv.get('new_spend_usd') if iv.get('new_spend_usd') is not None else (resp.get('cost_usd') or 0.0)
                    )
                    ns = float(ns or 0.0)
                    econ += ns
                    new_spend += ns
            return round(econ, 6), round(new_spend, 6), round(replay_hist, 6), reqs

        # Overnight G (single response)
        if g.get('frontier_requested'):
            resp = g.get('response') or {}
            lrow = ledgers.lookup(
                request_id=resp.get('request_id'),
                ledger_tag=ledger_tag,
                ledger_index=resp.get('ledger_index'),
            )
            is_hit = analyze_fg2._is_replay_response(resp)
            c = lrow['_std_usd'] if (lrow and lrow.get('_std_usd') is not None) else (
                resp.get('original_cost_usd') if is_hit and resp.get('original_cost_usd') is not None else resp.get('cost_usd')
            )
            c = float(c or 0.0)
            return round(c, 6), (0.0 if is_hit else round(c, 6)), (round(c, 6) if is_hit else 0.0), 1
        return 0.0, 0.0, 0.0, 0

    if rec.get('f2'):
        f2 = rec['f2']
        if not f2.get('frontier_requested'):
            return 0.0, 0.0, 0.0, 0
        # Resolve via request_ids if available
        rids = row.get('request_ids') or []
        lidxs = row.get('ledger_indices') or []
        lrow = None
        if rids:
            lrow = ledgers.lookup(request_id=rids[0])
        if lrow is None and lidxs:
            lrow = ledgers.lookup(ledger_tag=ledger_tag, ledger_index=lidxs[0])
        hits = int(f2.get('cache_hits') or 0)
        fresh = int(f2.get('fresh_requests') or 0)
        reqs = max(1, hits + fresh)
        if hits > 0 and fresh == 0:
            h = float(lrow['_std_usd'] if (lrow and lrow.get('_std_usd') is not None) else (f2.get('replay_historical_cost_usd') or 0.0))
            return round(h, 6), 0.0, round(h, 6), reqs
        ns = float(lrow['_std_usd'] if (lrow and lrow.get('_std_usd') is not None) else (f2.get('cost_usd') or 0.0))
        rh = float(f2.get('replay_historical_cost_usd') or 0.0)
        return round(ns + rh, 6), round(ns, 6), round(rh, 6), reqs

    return 0.0, 0.0, 0.0, 0


def compute_run_economics(
    row: dict,
    rec: dict,
    *,
    fg2_study: Path,
    fg1_study: Path,
    ledgers: LedgerIndex,
    seeds: int = SEEDS,
) -> dict:
    """Compute per-run cold cost, amortized cost, requests, and gross/net timings."""
    arm = rec['arm']
    task_id = rec['task_id']
    plan_prov = rec.get('plan_provenance') or {}
    ledger_tag = 'fg2' if row.get('study') == 'fg2' else 'fg1'

    # 1. Upfront plan cost & latency
    upfront_plan_cost = 0.0
    upfront_plan_latency = 0.0
    upfront_plan_reqs = 0
    upfront_plan_hist = 0.0

    if arm.startswith('C2-direct'):
        # C2-direct uses ONE upfront call (no parent plan-v1)
        lrow = ledgers.lookup(
            request_id=plan_prov.get('request_id'),
            ledger_tag=ledger_tag,
            ledger_index=plan_prov.get('ledger_index'),
        )
        c2_cost = float(lrow['_std_usd'] if (lrow and lrow.get('_std_usd') is not None) else (plan_prov.get('cost_usd') or 0.0))
        c2_lat = float(lrow.get('latency_seconds') if (lrow and lrow.get('latency_seconds') is not None) else (plan_prov.get('latency_seconds') or 0.0))
        if c2_cost == 0.0:
            # Fallback to c2 artifact on disk if setup_error prevented plan_provenance
            p = c2_plans.artifact_path(fg2_study / 'artifacts' / 'c2' / 'api', task_id, 'direct')
            if p.is_file():
                art = _read_json(p)
                c2_cost = float(art.get('cost_usd') or 0.0)
                c2_lat = float(art.get('latency_seconds') or 0.0)
        upfront_plan_cost = c2_cost
        upfront_plan_latency = c2_lat
        upfront_plan_reqs = 1
        upfront_plan_hist = c2_cost
    elif arm.startswith('C2-refined'):
        # C2-refined requires parent plan-v1 + C2-refined-v1 (2 upfront calls!)
        p1_cost, p1_lat = _plan_v1_cost_and_latency(
            task_id, fg2_study=fg2_study, fg1_study=fg1_study, ledgers=ledgers,
            explicit_path=plan_prov.get('plan_v1_artifact'),
        )
        lrow = ledgers.lookup(
            request_id=plan_prov.get('request_id'),
            ledger_tag=ledger_tag,
            ledger_index=plan_prov.get('ledger_index'),
        )
        c2_cost = float(lrow['_std_usd'] if (lrow and lrow.get('_std_usd') is not None) else (plan_prov.get('cost_usd') or 0.0))
        c2_lat = float(lrow.get('latency_seconds') if (lrow and lrow.get('latency_seconds') is not None) else (plan_prov.get('latency_seconds') or 0.0))
        if c2_cost == 0.0:
            p = c2_plans.artifact_path(fg2_study / 'artifacts' / 'c2' / 'api', task_id, 'refined')
            if p.is_file():
                art = _read_json(p)
                c2_cost = float(art.get('cost_usd') or 0.0)
                c2_lat = float(art.get('latency_seconds') or 0.0)
        upfront_plan_cost = p1_cost + c2_cost
        upfront_plan_latency = p1_lat + c2_lat
        upfront_plan_reqs = 2
        upfront_plan_hist = upfront_plan_cost
    elif arm == 'C-R0':
        p1_cost, p1_lat = _plan_v1_cost_and_latency(
            task_id, fg2_study=fg2_study, fg1_study=fg1_study, ledgers=ledgers,
            explicit_path=plan_prov.get('artifact'),
        )
        rec_cost = rec_lat = 0.0
        rec_path = plan_prov.get('recipe_artifact')
        if rec_path and Path(rec_path).is_file():
            rart = _read_json(Path(rec_path))
            rresp = rart.get('response') or {}
            rec_cost = float(rresp.get('cost_usd') or 0.0)
            rec_lat = float(rresp.get('latency_seconds') or 0.0)
        upfront_plan_cost = p1_cost + rec_cost
        upfront_plan_latency = p1_lat + rec_lat
        upfront_plan_reqs = 2
        upfront_plan_hist = upfront_plan_cost
    else:
        # C, G, G2, F, F2 all start from plan-v1 (1 upfront call)
        p1_cost, p1_lat = _plan_v1_cost_and_latency(
            task_id, fg2_study=fg2_study, fg1_study=fg1_study, ledgers=ledgers,
            explicit_path=plan_prov.get('artifact'),
        )
        upfront_plan_cost = p1_cost
        upfront_plan_latency = p1_lat
        upfront_plan_reqs = 1
        upfront_plan_hist = p1_cost

    # 2. Spec bank cost & latency (F / F2 arms)
    spec_econ, spec_new, spec_hist, spec_lat, spec_reqs = _spec_bank_cost_and_latency(
        task_id, rec, fg2_study=fg2_study, fg1_study=fg1_study, ledgers=ledgers
    )

    # 3. Mid-run intervention cost
    mid_econ, mid_new, mid_hist, mid_reqs = _midrun_cost_from_ledger(rec, row, ledgers=ledgers)

    # Upfront task-level artifacts are amortized across SEEDS; mid-run calls are per attempt.
    upfront_total = upfront_plan_cost + spec_econ
    cold_cost = round(upfront_total + mid_econ, 6)
    amortized_cost = round(upfront_total / seeds + mid_econ, 6)

    # Per-run gross & net timing (NEVER summed medians!)
    gross_run_s = row.get('gross_attempt_seconds')
    local_net_s = row.get('local_net_s')
    # For lazy spec authoring, spec_author_seconds is already inside local_coding_seconds (gross_run_s).
    # For pre-authored/reused spec bank (not lazily authored in-run), add spec_lat to cold end-to-end latency.
    extra_spec_cold_s = 0.0 if row.get('spec_authored_lazily') else spec_lat
    gross_cold_s = (
        round(float(gross_run_s) + upfront_plan_latency + extra_spec_cold_s, 3)
        if gross_run_s is not None else None
    )

    return {
        'run_id': row['run_id'],
        'batch': row['batch'],
        'study': row['study'],
        'task_id': task_id,
        'seed': row['seed'],
        'arm': arm,
        'evaluated': bool(row.get('evaluated')),
        'passed': row.get('hidden') == 'pass',
        'upfront_plan_usd': round(upfront_plan_cost, 6),
        'spec_usd': round(spec_econ, 6),
        'midrun_usd': round(mid_econ, 6),
        'cold_usd': cold_cost,
        'amortized_usd': amortized_cost,
        'new_spend_usd': round(mid_new + spec_new, 6),
        'replayed_historical_usd': round(mid_hist + spec_hist, 6),
        'upfront_historical_usd': round(upfront_plan_hist, 6),
        'cold_requests': upfront_plan_reqs + spec_reqs + mid_reqs,
        'midrun_requests': mid_reqs,
        'cache_hits': int(row.get('cache_hits') or 0),
        'fresh_requests': int(row.get('fresh_requests') or 0),
        'upfront_author_s': round(upfront_plan_latency + extra_spec_cold_s, 3),
        'gross_run_s': gross_run_s,
        'gross_cold_s': gross_cold_s,
        'local_net_s': local_net_s,
        'frontier_wait_live_s': float(row.get('frontier_wait_live_s') or 0.0),
        'frontier_wait_replay_s': float(row.get('frontier_wait_replay_s') or 0.0),
        'gate_s': float(row.get('gate_seconds') or 0.0),
        'spec_author_s': float(row.get('spec_author_seconds') or 0.0),
    }


def _stat_or_none(vals: list[float], fn) -> float | None:
    return round(float(fn(vals)), 2) if vals else None


def summarize(
    batches: list[str] | tuple[str, ...],
    *,
    fg2_study: Path | None = None,
    fg1_study: Path | None = None,
    seeds: int = SEEDS,
) -> dict:
    """Compute per-run and per-arm economics plus ledger reconciliation across batches."""
    s2 = Path(fg2_study) if fg2_study is not None else analyze_fg2.FG2_STUDY
    s1 = Path(fg1_study) if fg1_study is not None else analyze_fg2.FG1_STUDY
    ledgers = LedgerIndex(fg2_study=s2, fg1_study=s1)
    resolved = [analyze_fg2.resolve_batch_dir(b, fg2_study=s2, fg1_study=s1) for b in batches]
    live_c = analyze_fg2.live_c_index(fg2_study=s2, fg1_study=s1, extra_batches=resolved)

    per_run: list[dict] = []
    by_arm: dict[str, list[dict]] = defaultdict(list)
    for bname, bdir, stag in resolved:
        for rp in sorted(bdir.glob('*/result.json')):
            if '.incomplete-' in rp.parent.name:
                continue
            rec = _read_json(rp)
            row = analyze_fg2.extract_run_record(rp, batch=bname, study_tag=stag, live_c=live_c)
            econ = compute_run_economics(row, rec, fg2_study=s2, fg1_study=s1, ledgers=ledgers, seeds=seeds)
            per_run.append(econ)
            by_arm[econ['arm']].append(econ)

    arms_summary: list[dict] = []
    for arm in sorted(by_arm):
        xs = by_arm[arm]
        n = len(xs)
        n_eval = sum(x['evaluated'] for x in xs)
        passes = sum(x['passed'] for x in xs if x['evaluated'])
        cold_sum = sum(x['cold_usd'] for x in xs)
        amort_sum = sum(x['amortized_usd'] for x in xs)
        cold_eval_sum = sum(x['cold_usd'] for x in xs if x['evaluated'])
        amort_eval_sum = sum(x['amortized_usd'] for x in xs if x['evaluated'])

        gross_run_vals = [float(x['gross_run_s']) for x in xs if x['gross_run_s'] is not None]
        gross_cold_vals = [float(x['gross_cold_s']) for x in xs if x['gross_cold_s'] is not None]
        net_vals = [float(x['local_net_s']) for x in xs if x['local_net_s'] is not None]
        live_w_vals = [float(x['frontier_wait_live_s']) for x in xs if x['gross_run_s'] is not None]
        replay_w_vals = [float(x['frontier_wait_replay_s']) for x in xs if x['gross_run_s'] is not None]
        gate_vals = [float(x['gate_s']) for x in xs if x['gross_run_s'] is not None]
        spec_vals = [float(x['spec_author_s']) for x in xs if x['gross_run_s'] is not None]

        unsucc_n, unsucc_cons = ledgers.unsuccessful_for_arm(arm, tag='fg2')

        arms_summary.append({
            'arm': arm,
            'runs': n,
            'evaluated': n_eval,
            'passes': passes,
            'cold_usd_per_attempt': round(cold_sum / n, 5),
            'amortized_usd_per_attempt': round(amort_sum / n, 5),
            'cold_usd_per_pass': round(cold_eval_sum / passes, 5) if passes else None,
            'amortized_usd_per_pass': round(amort_eval_sum / passes, 5) if passes else None,
            'new_spend_usd_total': round(sum(x['new_spend_usd'] for x in xs), 5),
            'replayed_historical_usd_total': round(sum(x['replayed_historical_usd'] for x in xs), 5),
            'cold_requests_per_attempt': round(sum(x['cold_requests'] for x in xs) / n, 2),
            'midrun_requests_per_attempt': round(sum(x['midrun_requests'] for x in xs) / n, 2),
            'cache_hits_total': sum(x['cache_hits'] for x in xs),
            'fresh_requests_total': sum(x['fresh_requests'] for x in xs),
            'unsuccessful_ledger_calls': unsucc_n,
            'unsuccessful_conservative_usd': unsucc_cons,
            'median_gross_run_s': _stat_or_none(gross_run_vals, statistics.median),
            'mean_gross_run_s': _stat_or_none(gross_run_vals, statistics.mean),
            'median_gross_cold_s': _stat_or_none(gross_cold_vals, statistics.median),
            'mean_gross_cold_s': _stat_or_none(gross_cold_vals, statistics.mean),
            'median_local_net_s': _stat_or_none(net_vals, statistics.median),
            'mean_local_net_s': _stat_or_none(net_vals, statistics.mean),
            'median_frontier_wait_live_s': _stat_or_none(live_w_vals, statistics.median),
            'median_frontier_wait_replay_s': _stat_or_none(replay_w_vals, statistics.median),
            'median_gate_s': _stat_or_none(gate_vals, statistics.median),
            'median_spec_author_s': _stat_or_none(spec_vals, statistics.median),
        })

    return {
        'batches': [f'{stag}:{bname}' for bname, _, stag in resolved],
        'seeds': seeds,
        'arms': arms_summary,
        'per_run': per_run,
        'ledgers': {
            'fg2': ledgers.reconcile('fg2'),
            'fg1': ledgers.reconcile('fg1'),
        },
        'historical_context': HISTORICAL_CONTEXT,
    }


def _fmt_opt(val: float | None, fmt: str = '{:.4f}') -> str:
    return '-' if val is None else fmt.format(val)


def render_markdown(summary: dict) -> str:
    lines: list[str] = [
        '# FG2 Economics & Latency Summary',
        '',
        f"Batches: `{', '.join(summary['batches'])}` | Amortization denominator: **{summary['seeds']} seeds**.",
        '',
        '> Costs are token-derived standard USD resolved from ledger rows when matched (not invoices). '
        'Replays count **$0.00 new spend** while retaining historical authoring/call cost in Cold & Amortized '
        'economic $/attempt so cache hits never make an arm appear artificially cheaper. '
        'Gross and net latencies are computed **per run first**, then summarized (never summed medians).',
        '',
        '## Per-Arm Cost & Request Summary',
        '',
        '| Arm | Runs (eval) | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass '
        '| Cold req/att | Mid-run req/att | Cache/Fresh | New $ (mid/spec) | Replay hist $ | Unsucc. calls |',
        '|' + ' --- |' * 13,
    ]
    for a in summary['arms']:
        lines.append(
            f"| {a['arm']} | {a['runs']} ({a['evaluated']}) | {a['passes'] if a['evaluated'] else '-'} "
            f"| ${a['cold_usd_per_attempt']:.4f} | ${a['amortized_usd_per_attempt']:.4f} "
            f"| {_fmt_opt(a['cold_usd_per_pass'], '${:.4f}')} | {_fmt_opt(a['amortized_usd_per_pass'], '${:.4f}')} "
            f"| {a['cold_requests_per_attempt']:.2f} | {a['midrun_requests_per_attempt']:.2f} "
            f"| {a['cache_hits_total']}/{a['fresh_requests_total']} "
            f"| ${a['new_spend_usd_total']:.4f} | ${a['replayed_historical_usd_total']:.4f} "
            f"| {a['unsuccessful_ledger_calls']} |"
        )

    lines += [
        '',
        '## Per-Arm End-to-End Gross & Net Latency (Per-Run Medians / Means)',
        '',
        '| Arm | Runs | Median gross run s (mean) | Median gross cold s (mean) | Median local net s (mean) '
        '| Med live wait s | Med replay wait s | Med gate s | Med spec s |',
        '|' + ' --- |' * 9,
    ]
    for a in summary['arms']:
        gr = f"{_fmt_opt(a['median_gross_run_s'], '{:.1f}')} ({_fmt_opt(a['mean_gross_run_s'], '{:.1f}')})"
        gc = f"{_fmt_opt(a['median_gross_cold_s'], '{:.1f}')} ({_fmt_opt(a['mean_gross_cold_s'], '{:.1f}')})"
        ln = f"{_fmt_opt(a['median_local_net_s'], '{:.1f}')} ({_fmt_opt(a['mean_local_net_s'], '{:.1f}')})"
        lines.append(
            f"| {a['arm']} | {a['runs']} | {gr} | {gc} | {ln} "
            f"| {_fmt_opt(a['median_frontier_wait_live_s'], '{:.1f}')} "
            f"| {_fmt_opt(a['median_frontier_wait_replay_s'], '{:.1f}')} "
            f"| {_fmt_opt(a['median_gate_s'], '{:.1f}')} "
            f"| {_fmt_opt(a['median_spec_author_s'], '{:.1f}')} |"
        )

    lines += [
        '',
        '## Historical Context Only (Unmatched Cohort — `fg/docs/03_RESULTS.md` §5)',
        '',
        '> **Not matched to FG2 dev or pilot states.** Official B and C figures come from `final-main` '
        '(60 tasks × 3 seeds = 180 attempts, same frontier model `gpt-6.2-sol`) and are shown solely for scale context.',
        '',
        '| Reference | Cohort | Passes | Cold $/att | Amort $/att | Cold $/pass | Amort $/pass | Req/att | Med gross cold s |',
        '|' + ' --- |' * 9,
    ]
    for h in summary['historical_context']:
        lines.append(
            f"| {h['label']} | {h['cohort']} | {h['passes']} "
            f"| ${h['cold_usd_per_attempt']:.4f} | ${h['amortized_usd_per_attempt']:.4f} "
            f"| ${h['cold_usd_per_pass']:.4f} | ${h['amortized_usd_per_pass']:.4f} "
            f"| {h['requests_per_attempt']:.2f} | {_fmt_opt(h['median_gross_cold_s'], '{:.1f}')} |"
        )

    # Ledger Reconciliation (FG2)
    fg2_led = summary['ledgers'].get('fg2') or {}
    if fg2_led.get('total_requests'):
        lines += [
            '',
            '## FG2 Paid-API Ledger Reconciliation (`api-ledger-fg2.json`)',
            '',
            f"Requests: **{fg2_led['total_requests']}/{fg2_led.get('max_requests') or '?'}** "
            f"(completed: {fg2_led['completed']}, unsuccessful/pending: {fg2_led['unsuccessful']}) | "
            f"Standard USD: **${fg2_led['standard_usd']:.4f}** | "
            f"Conservative USD: **${fg2_led['conservative_usd']:.4f} / ${fg2_led.get('max_usd') or '?'}** "
            f"(unsuccessful reservation held: ${fg2_led['unsuccessful_conservative_usd']:.4f}).",
            '',
            '| Purpose | Arm / Kind | Prompt ID | Total | Completed | Unsuccessful | Standard USD | Conservative USD |',
            '|' + ' --- |' * 8,
        ]
        for g in fg2_led.get('groups') or []:
            lines.append(
                f"| {g['purpose']} | {g['arm_or_kind']} | {g['prompt_id']} "
                f"| {g['total']} | {g['completed']} | {g['unsuccessful']} "
                f"| ${g['standard_usd']:.4f} | ${g['conservative_usd']:.4f} |"
            )

    return '\n'.join(lines) + '\n'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='FG2 cold/amortized economics and per-run latency analysis.')
    parser.add_argument('batches', nargs='+', help='Batch names (e.g., pc g2a f2s1) or directories.')
    parser.add_argument('--out', default=None, help='Optional Markdown output path.')
    parser.add_argument('--json-out', default=None, help='Optional JSON output path.')
    parser.add_argument('--seeds', type=int, default=SEEDS, help='Amortization denominator (default 3).')
    parser.add_argument('--fg2-study', default=None, help='Override FG2 study root.')
    parser.add_argument('--fg1-study', default=None, help='Override FG1 overnight study root.')
    args = parser.parse_args(argv)

    fg2 = Path(args.fg2_study) if args.fg2_study else analyze_fg2.FG2_STUDY
    fg1 = Path(args.fg1_study) if args.fg1_study else analyze_fg2.FG1_STUDY
    summary = summarize(args.batches, fg2_study=fg2, fg1_study=fg1, seeds=args.seeds)
    md = render_markdown(summary)
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md, encoding='utf-8')
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(md)
    return 0


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    raise SystemExit(main())
