"""Per-run analysis, integrity checks, outcomes and economics for FG3 batches (G3 / F3 / C census / pilot).

Usage:
    python -m fg.analyze_fg3 BATCH [BATCH ...] --out REPORT.md --json REPORT.json
        [--fg3-study DIR] [--fg2-study DIR] [--fg1-study DIR] [--no-fg2-reference]

Batches are names under ``fg3-study/runs`` (or ``fg2:<b>`` / ``fg1:<b>`` / a directory). Batches still in
progress are tolerated: scheduled runs without ``result.json`` are listed as *pending*, runs with a result but no
hidden eval record are kept (outcome ``unevaluated``) and listed as *awaiting eval*.

Pairing to matched live C by (task, seed), reusing ``fg.analyze_fg2.live_c_index``:
  1. FG2's own pairing (dev states -> overnight FG1 live C in fg-study; FG2 pilot ``pg`` states -> fg2-study ``pc``;
     fg2 ``det3``) has priority, so ``g2a:`` / ``pg:`` states pair exactly as in FG2;
  2. new FG3 states pair to fg3-study ``cen3`` (``cen3:`` states) and ``pilot-c`` (pilot states).
The expected source by ``state_id`` prefix is checked and a mismatch is flagged.

Integrity per run (all flags are listed in the report):
  * triggered + delivered (G3: first qualifying public failure; F3: first authoritative public pass): the local
    Ollama request message lists *and* replies are byte-identical to paired C for every model call before the
    trigger call; the trigger candidate sha256 equals the judged sha256 and equals C's candidate at that point;
  * not triggered / abstained (KEEP, NO_DEFECT, SPEC_BUG-abstain, gate PASS, validation failure, provider error):
    replies, submission, exit and hidden verdict identical to C end to end.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from . import analyze_fg, analyze_fg2
from .economics_fg2 import _row_conservative_cost, _row_standard_cost

FG3_STUDY = Path(os.environ.get('CSC2108_FG3_STUDY_ROOT') or r'E:\CSC2108Local\fg3-study')
FG2_STUDY = analyze_fg2.FG2_STUDY if 'fg3' not in str(analyze_fg2.FG2_STUDY) else Path(r'E:\CSC2108Local\fg2-study')
FG1_STUDY = analyze_fg2.FG1_STUDY

FG3_C_BATCHES = ('cen3', 'pilot-c')  # new FG3 live-C states (lower priority than FG2's pairing)
G3_ARMS = ('G3-replan', 'G3-defer', 'G3-refresh', 'G3-codeonly')
F3_ARMS = ('F3-verify', 'F3-blind-gate', 'F3-example', 'F3-audit-pass')
F4_ARMS = ('F4-tdd', 'F4-stress', 'F4-tdd-esc')
F3_GATE_ARMS = ('F3-verify', 'F3-blind-gate', 'F3-example')
F3_TRIGGER_LABELS = ('VERIFIED_PROPERTY_VIOLATION', 'BOUNDED_ORACLE_MISMATCH')
FG2_REFERENCE_ARMS = ('G2-replan', 'G2-refresh', 'G2-sham')
FG2_REFERENCE_BATCHES = ('g2a', 'pg')
LIMIT_EXITS = ('action_limit', 'repair_limit', 'time_limit', 'limits_exceeded')
DRAW_RE = re.compile(r'-d(\d+)$')


# --------------------------------------------------------------------------------------------- small helpers
def _read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def _median(vals):
    vals = [float(v) for v in vals if v is not None]
    return round(statistics.median(vals), 3) if vals else None


def _p95(vals):
    vals = sorted(float(v) for v in vals if v is not None)
    if not vals:
        return None
    k = max(0, math.ceil(0.95 * len(vals)) - 1)  # nearest-rank
    return round(vals[k], 3)


def arm_kind(arm: str) -> str:
    if arm in G3_ARMS:
        return 'G3'
    if arm in F3_ARMS:
        return 'F3'
    if arm in F4_ARMS:
        return 'F4'
    if arm == 'C':
        return 'C'
    if arm in ('A', 'B'):
        return arm
    return analyze_fg2.arm_family(arm)


def draw_index(rec: dict) -> int:
    for src in (rec.get('g') or {}, rec.get('g3') or {}, rec):
        if src.get('draw_index') is not None:
            return int(src['draw_index'])
    m = DRAW_RE.search(str(rec.get('run_id') or ''))
    return int(m.group(1)) if m else 1


def state_source(state_id: str | None) -> str:
    """Expected matched-C source for a state id prefix."""
    prefix = str(state_id or '').split(':', 1)[0] if ':' in str(state_id or '') else ''
    if prefix == 'cen3':
        return 'fg3:cen3'
    if prefix == 'f4v':
        return 'fg3:f4v-c'
    if prefix in ('P3', 'pilot3', 'pilot-fg3') or prefix.startswith('P3'):
        return 'fg3:pilot-c'
    if prefix in ('pg', 'pilot', 'P'):
        return 'fg2:pc'
    if prefix in ('g2a', 'G', 'Gs', 'F', 'g2'):
        return 'fg1'
    return 'any'


def _c_source_tag(c: dict) -> str:
    if c['study'] == 'fg3':
        return f"fg3:{c['batch']}"
    if c['study'] == 'fg2' and c['batch'] == 'pc':
        return 'fg2:pc'
    if c['study'] == 'fg2':
        return f"fg2:{c['batch']}"
    return 'fg1'


# --------------------------------------------------------------------------------------------- batch resolution
def resolve_batch(spec: str, *, fg3_study: Path, fg2_study: Path, fg1_study: Path) -> tuple[str, Path, str]:
    s = str(spec)
    if s.startswith('fg3:'):
        return s[4:], fg3_study / 'runs' / s[4:], 'fg3'
    if s.startswith(('fg2:', 'fg1:')):
        return analyze_fg2.resolve_batch_dir(s, fg2_study=fg2_study, fg1_study=fg1_study)
    direct = Path(s)
    if direct.is_dir():
        tag = 'fg3' if str(direct.resolve()).lower().startswith(str(fg3_study.resolve()).lower()) else 'custom'
        return direct.name, direct, tag
    if (fg3_study / 'runs' / s).is_dir():
        return s, fg3_study / 'runs' / s, 'fg3'
    return analyze_fg2.resolve_batch_dir(s, fg2_study=fg2_study, fg1_study=fg1_study)


def build_c_index(*, fg3_study: Path, fg2_study: Path, fg1_study: Path,
                  analyzed: list[tuple[str, Path, str]] = ()) -> dict:
    extra = [(b, fg3_study / 'runs' / b, 'fg3') for b in FG3_C_BATCHES]
    extra += [x for x in analyzed if x[2] in ('fg3', 'custom')]
    index = analyze_fg2.live_c_index(fg2_study=fg2_study, fg1_study=fg1_study, extra_batches=extra)
    # F4 spans several C cohorts. Preserve an entry by source when task/seed also appears in another cohort.
    sources = [(b, fg3_study / 'runs' / b, 'fg3') for b in (*FG3_C_BATCHES, 'f4v-c')]
    sources += [(b, fg1_study / 'runs' / b, 'fg1') for b in analyze_fg.C_REFERENCE_BATCHES]
    for batch, directory, study in sources:
        entries = {}
        analyze_fg2._index_c_batch(directory, batch, study, entries)
        for (task, seed), entry in entries.items():
            index.setdefault((task, seed, _c_source_tag(entry)), entry)
    return index


# --------------------------------------------------------------------------------------------- local transcripts
def _requests(run_dir: Path) -> list[dict]:
    paths = list(Path(run_dir).glob('agent-*/ollama-requests.json'))
    if not paths:
        return []
    try:
        return [r for r in _read_json(paths[0]) if isinstance(r, dict)]
    except (OSError, ValueError):
        return []


def request_hashes(run_dir: Path) -> list[str]:
    """sha256 of each local Ollama request's message list (the exact bytes the model saw)."""
    return [_sha(r.get('messages')) for r in _requests(run_dir)]


TIMESTAMP_RES = (
    re.compile(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2}\s+(?:\d{1,2}:\d{2}|\d{4})\b'),
    re.compile(r'\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?\b'),
    re.compile(r'\b\d{2}:\d{2}:\d{2}\b'),
)


def _strip_timestamps(text: str) -> str:
    for rx in TIMESTAMP_RES:
        text = rx.sub('<TS>', text)
    return text


def first_divergence(run_dir: Path, c_dir: Path) -> dict:
    """First differing local request vs paired C and whether it differs only in wall-clock timestamps (e.g. the
    agent ran `ls -la` on files created at a different date: environment leakage, not an intervention effect)."""
    a, b = _requests(run_dir), _requests(c_dir)
    for i, (x, y) in enumerate(zip(a, b)):
        mx, my = x.get('messages') or [], y.get('messages') or []
        if mx == my:
            continue
        same_shape = len(mx) == len(my) and all(
            isinstance(p, dict) and isinstance(q, dict) and p.get('role') == q.get('role') for p, q in zip(mx, my))
        ts_only = same_shape and all(
            _strip_timestamps(str(p.get('content'))) == _strip_timestamps(str(q.get('content'))) for p, q in zip(mx, my))
        return {'request_index': i, 'timestamp_only': bool(ts_only)}
    return {'request_index': None, 'timestamp_only': False}


def first_request_with_message(run_dir: Path, message_sha256: str | None) -> int | None:
    """Index of the first Ollama call whose request contains the delivered intervention message (by content sha)."""
    if not message_sha256:
        return None
    for i, r in enumerate(_requests(run_dir)):
        for m in r.get('messages') or []:
            c = m.get('content') if isinstance(m, dict) else None
            if isinstance(c, str) and hashlib.sha256(c.encode('utf-8')).hexdigest() == message_sha256:
                return i
    return None


def _attempts(run_dir: Path) -> list[dict]:
    return analyze_fg2._read_attempts(run_dir)


# --------------------------------------------------------------------------------------------- arm extractors
def extract_g3(rec: dict, run_dir: Path) -> dict:
    g = rec.get('g') or {}
    base = analyze_fg2._extract_g_metrics(rec, run_dir)
    ivs = list(g.get('interventions') or [])
    first = ivs[0] if ivs else {}
    resp = first.get('response') or g.get('response') or {}
    err = g.get('error_category')
    if g.get('delivered'):
        status = 'delivered'
    elif g.get('abstained'):
        status = 'keep_abstained'
    elif err in ('invalid_format', 'empty_response'):
        status = 'validation_failed'
    elif err:
        status = 'error:' + str(err)
    elif g.get('trigger_observed'):
        status = 'triggered_not_requested'
    else:
        status = 'not_triggered'
    n_actions = rec.get('n_actions')
    trig_action = g.get('trigger_action')
    trig_repairs = g.get('repairs_used_at_trigger')
    out = base | {
        'arm_version': g.get('version'),
        'g_mode': g.get('mode'),
        'trigger_policy': g.get('trigger_policy'),
        'trigger_action': trig_action,
        'trigger_verdict': g.get('trigger_verdict'),
        'trigger_candidate_sha256': g.get('trigger_candidate_sha256') or base.get('trigger_candidate_sha256'),
        # recorded evidence only: never fall back to the trigger hash (analyze_fg2 does), so a missing judged hash
        # stays missing and fails pairing (Codex audit #3)
        'judged_candidate_sha256': first.get('last_judged_sha256') or (g.get('packet') or {}).get('judge_code_sha256'),
        'review_status': status,
        'abstained': bool(g.get('abstained')),
        'abstention_reason': g.get('abstention_reason'),
        'decision': g.get('decision'),
        'defect_class': g.get('defect_class'),
        'error_category': err,
        'actions_left_at_trigger': g.get('actions_left_at_trigger'),
        'seconds_left_at_trigger': g.get('local_seconds_left_at_trigger'),
        'actions_after_trigger': (n_actions - trig_action) if (n_actions is not None and trig_action is not None
                                                               and g.get('trigger_observed')) else None,
        'repairs_after_trigger': (rec.get('n_repairs') - trig_repairs) if (
            rec.get('n_repairs') is not None and trig_repairs is not None) else None,
        'local_actions_after_delivery': g.get('local_actions_after'),
        'public_tests_after_delivery': g.get('public_tests_after'),
        'candidate_changed_after': g.get('candidate_changed_after'),
        'body_words': g.get('body_words'),
        'soft_code_flags': g.get('soft_code_flags'),
        'request_usage': resp.get('usage'),
        'later_public_failures': g.get('later_public_failures'),
    }
    return out


def _f3_trigger_action(f3: dict) -> int | None:
    sha = f3.get('candidate_sha256')
    for obs in f3.get('observations') or []:
        if sha and obs.get('candidate_sha256') == sha and obs.get('status') == 'pass' and not obs.get('skipped'):
            return obs.get('action')
    return None


def extract_f3(rec: dict, run_dir: Path) -> dict:
    f3 = rec.get('f3') or {}
    tel = f3.get('spec_telemetry') or {}
    gate = f3.get('gate') or {}
    rb = f3.get('rollback') or {}
    label = f3.get('gate_label')
    err = f3.get('error_category')
    if f3.get('delivered'):
        status = 'delivered'
    elif f3.get('abstained'):
        status = 'keep_abstained'
    elif err == 'validation_failed':
        status = 'validation_failed'
    elif err:
        status = 'error:' + str(err)
    elif f3.get('triggered'):
        status = 'triggered_not_requested'
    elif label:
        status = 'gate_not_firing'
    else:
        status = 'no_public_pass'
    trig_idx = analyze_fg2._f2_trigger_call_index(f3, run_dir) if f3.get('delivered') else None
    flags = list(f3.get('review_flags') or [])
    spec_bug = (f3.get('verdict') == 'SPEC_BUG' or f3.get('defect_class') == 'SPEC_BUG'
                or f3.get('decision') == 'SPEC_BUG' or any('SPEC_BUG' in str(x) for x in flags))
    adm = tel.get('admission') or {}
    usage = (rec.get('usage') or {}).get('guidance') or []
    rids = [u.get('request_id') for u in usage if isinstance(u, dict) and u.get('request_id')]
    rids += [u.get('request_id') for u in (tel.get('usage') or []) if u.get('request_id')]
    trig_action = _f3_trigger_action(f3)
    rechecks = list(f3.get('rechecks') or [])
    return {
        'arm_version': f3.get('version'),
        'f_mode': f3.get('mode'),
        'trigger_policy': 'first_public_pass',
        'triggered': bool(f3.get('triggered')),
        'requested': bool(f3.get('frontier_requested')),
        'delivered': bool(f3.get('delivered')),
        'review_status': status,
        'abstained': bool(f3.get('abstained')),
        'trigger_reason': f3.get('trigger_source'),
        'trigger_action': trig_action,
        'trigger_verdict': label,
        'trigger_candidate_sha256': f3.get('candidate_sha256'),
        'judged_candidate_sha256': f3.get('judged_sha256'),
        'trigger_model_call_index': trig_idx,
        'trigger_model_call_indices': [trig_idx] if trig_idx is not None else [],
        'decision': f3.get('verdict') or f3.get('decision'),
        'decisions': [f3.get('verdict')] if f3.get('verdict') else [],
        'defect_class': f3.get('defect_class'),
        'spec_bug': bool(spec_bug),
        'review_flags': flags,
        'validation_problems': f3.get('validation_problems') or [],
        'error_category': err,
        'prompt_id': f3.get('prompt_id'),
        'prompt_sha256': f3.get('prompt_sha256'),
        'messages_sha256': f3.get('messages_sha256'),
        'response_sha256': f3.get('response_sha256'),
        'cache_hits': int(f3.get('cache_hits') or 0),
        'fresh_requests': int(f3.get('fresh_requests') or 0),
        'new_spend_usd': round(float(f3.get('cost_usd') or 0.0), 6),
        'replayed_historical_cost_usd': round(float(f3.get('replay_historical_cost_usd') or 0.0), 6),
        'request_ids': rids,
        'ledger_indices': [],
        'gate_label': label,
        'gate_reason': gate.get('reason'),
        'gate_counts': gate.get('counts'),
        'gate_fired': label in F3_TRIGGER_LABELS,
        'gate_witness_kind': (gate.get('witness') or {}).get('kind'),
        'skipped_public_passes': len(f3.get('skipped_public_passes') or []),
        'spec_status': tel.get('status'),
        'spec_reused': (tel.get('status') in ('reused', 'loaded', 'cached')) if tel else None,
        'spec_author_attempts': tel.get('author_attempts'),
        'spec_fresh_requests': tel.get('fresh_requests'),
        'spec_cost_usd': round(float(tel.get('cost_usd') or 0.0), 6) if tel else 0.0,
        'spec_admitted': len(tel.get('admitted_properties') or []) if tel else None,
        'spec_quarantined': len(tel.get('quarantined_properties') or []) if tel else None,
        'spec_admission': adm if isinstance(adm, dict) else None,
        'spec_reference_status': tel.get('reference_status'),
        'spec_bank_sha256': tel.get('bank_sha256'),
        'rechecks': len([r for r in rechecks if r.get('label') is not None]),
        'recheck_labels': [r.get('label') for r in rechecks if r.get('label') is not None],
        'recheck_notes_delivered': int(f3.get('recheck_notes_delivered') or 0),
        'rollback_applies': rb.get('applies'),
        'rolled_back': bool(rb.get('rolled_back')),
        'rollback_reason': rb.get('reason'),
        'actions_after_trigger': (rec.get('n_actions') - trig_action) if (
            rec.get('n_actions') is not None and trig_action is not None and f3.get('triggered')) else None,
        'repairs_after_trigger': None,
    }


# --------------------------------------------------------------------------------------------- ledger
class Ledger:
    """Canonical FG3 ledger: join paid requests (incl. failed/refused) to runs."""

    def __init__(self, path: Path | None):
        self.path = Path(path) if path else None
        self.rows: list[dict] = []
        self.meta: dict = {}
        if self.path and self.path.is_file():
            data = _read_json(self.path)
            self.meta = {k: data.get(k) for k in ('max_requests', 'max_usd', 'schema')}
            for i, item in enumerate(data.get('requests') or []):
                self.rows.append(dict(item) | {'_index': i, '_std': _row_standard_cost(item) or 0.0,
                                               '_cons': _row_conservative_cost(item)})
        self.claimed: set[int] = set()
        self.by_rid = {r['request_id']: r for r in self.rows if r.get('request_id')}

    def _take(self, rows: list[dict]) -> list[dict]:
        out = []
        for r in rows:
            if r['_index'] in self.claimed:
                continue
            self.claimed.add(r['_index'])
            out.append(r)
        return out

    def g3_rows(self, row: dict, purpose: str | None, rids: list[str]) -> list[dict]:
        hits = [self.by_rid[x] for x in rids if x in self.by_rid]
        if purpose:
            hits += [r for r in self.rows if str(r.get('kind', '')).startswith('g3-') and r.get('purpose') == purpose
                     and r.get('task_id') == row['task_id'] and r.get('arm') == row['arm']
                     and r.get('seed') == row['seed'] and int(r.get('draw_index') or 1) == row['draw_index']]
        return self._take(sorted({r['_index']: r for r in hits}.values(), key=lambda r: r['_index']))

    def f3_rows(self, row: dict, msg_sha: str | None, rids: list[str]) -> list[dict]:
        hits = [self.by_rid[x] for x in rids if x in self.by_rid and self.by_rid[x].get('kind') != 'f3-spec']
        if msg_sha:
            hits += [r for r in self.rows if r.get('messages_sha256') == msg_sha
                     and str(r.get('kind', '')).startswith('F3-review') and r.get('task_id') == row['task_id']]
        return self._take(sorted({r['_index']: r for r in hits}.values(), key=lambda r: r['_index']))

    def run_rows(self, run_id: str) -> list[dict]:
        """Rows that carry the run id (B coder turns, incl. failed/refused)."""
        return self._take([r for r in self.rows if r.get('run_id') == run_id])

    def spec_rows_for_task(self, task_id: str) -> list[dict]:
        return [r for r in self.rows if r.get('kind') == 'f3-spec' and r.get('task_id') == task_id]

    def unclaimed(self) -> list[dict]:
        return [r for r in self.rows if r['_index'] not in self.claimed]


# --------------------------------------------------------------------------------------------- role
def c_role(c: dict | None) -> str:
    if not c:
        return 'unpaired'
    cls = c.get('c_trajectory_class')
    return {'pass_direct': 'C-pass', 'self_recover': 'self-recover', 'pphf': 'PPHF', 'fail_public': 'C-fail',
            'other_fail': 'C-fail', 'unevaluated': 'C-unevaluated'}.get(cls, str(cls))


# --------------------------------------------------------------------------------------------- per-run record
def _expected_c_hash(kind: str, row: dict, c: dict) -> str | None:
    if kind in ('G3', 'G2'):
        fails = c.get('g_fail_hashes') or []
        if row.get('trigger_action') is not None:
            for act, sha in fails:
                if act == row['trigger_action']:
                    return sha
        if row.get('trigger_policy') == 'defer' and str(row.get('trigger_reason') or '').startswith('deferred_second'):
            return fails[1][1] if len(fails) >= 2 else None
        return c.get('g_hash')
    if kind == 'F3':
        passes = c.get('f_pass_hashes') or []
        if row.get('trigger_action') is not None:
            for act, sha in passes:
                if act == row['trigger_action']:
                    return sha
        return c.get('f_hash')
    return None


def extract_f4(rec: dict) -> dict:
    f4 = rec.get('f4') or {}
    reports = f4.get('reports') or []
    point = f4.get('escalation_point')
    review = f4.get('escalation') or {}
    spec = f4.get('spec_telemetry') or {}
    return {
        'triggered': bool(reports or point), 'requested': bool(review.get('requested')),
        'delivered': bool(reports or review.get('delivered')),
        'abstained': bool(review.get('abstained')), 'decision': review.get('decision'),
        'defect_class': review.get('defect_class'),
        'review_status': review.get('error_category') or review.get('verdict'),
        'reports_delivered': f4.get('reports_delivered', len(reports)),
        'report_components': dict(Counter(r['component'] for r in reports)),
        'escalation_point': point, 'escalation_delivered': bool(review.get('delivered')),
        'escalation_matches_source': review.get('matches_source_point'),
        'acceptance': f4.get('acceptance'), 'messages_sha256': review.get('messages_sha256'),
        'request_ids': [review['request_id']] if review.get('request_id') else [],
        'cache_hits': int(bool(review.get('cache_hit'))),
        'fresh_requests': int(bool(review.get('requested') and not review.get('cache_hit')
                                   and (review.get('request_id') or review.get('error_category') == 'api_error'))),
        'new_spend_usd': float(review.get('cost_usd') or 0.0),
        'replayed_historical_cost_usd': float(review.get('historical_cost_usd') or 0.0),
        'spec_cost_usd': float(spec.get('cost_usd') or 0.0),
    }


def extract_run(result_path: Path, *, batch: str, study_tag: str, live_c: dict, ledger: Ledger,
                c_req_cache: dict) -> dict:
    run_dir = result_path.parent
    rec = _read_json(result_path)
    arm = rec['arm']
    kind = arm_kind(arm)
    spec = {}
    if (run_dir / 'spec.json').is_file():
        try:
            spec = _read_json(run_dir / 'spec.json')
        except (OSError, ValueError):
            spec = {}
    task_id, seed = rec['task_id'], int(rec['seed'])
    short = task_id.replace('lcb-atcoder-', '')
    ev_path = run_dir.parent / 'eval' / f"{rec['run_id']}.json"
    ev = _read_json(ev_path) if ev_path.is_file() else {}
    eval_problem = eval_binding_problem(ev, rec, run_dir) if ev else None
    if eval_problem:
        ev = {}  # an unbound or infrastructure-error verdict is never scored (flagged below)
    hidden = ev.get('status')
    hp, ht = ev.get('passed'), ev.get('total')

    if kind in ('G3', 'G2'):  # G2 arms re-run inside FG3 batches write the same 'g' record as G3
        ctrl = extract_g3(rec, run_dir)
    elif kind == 'F3':
        ctrl = extract_f3(rec, run_dir)
    elif kind == 'F4':
        ctrl = extract_f4(rec)
    else:
        ctrl = {'triggered': False, 'requested': False, 'delivered': False, 'review_status': None,
                'abstained': False, 'trigger_model_call_index': None, 'request_ids': [], 'cache_hits': 0,
                'fresh_requests': 0, 'new_spend_usd': 0.0, 'replayed_historical_cost_usd': 0.0}
    plan = rec.get('plan_provenance') or {}
    row: dict[str, Any] = {
        'study': study_tag, 'batch': batch, 'run_id': rec['run_id'], 'arm': arm, 'kind': kind,
        'task_id': task_id, 'task': short, 'seed': seed, 'state_key': f'{short}@{seed}',
        'state_id': rec.get('state_id') or spec.get('state_id'), 'cohort': rec.get('cohort'),
        'draw_index': draw_index(rec | {'g3': spec.get('g3') or {}}),
        'spec_role': spec.get('role') or spec.get('census_group'),
        'exit': rec.get('exit_status'), 'setup_error': rec.get('setup_error'),
        'evaluated': bool(ev), 'hidden': hidden, 'hidden_passed': hp, 'hidden_total': ht,
        'hidden_pass': hidden == 'pass' if ev else None,
        'hidden_frac': round(hp / ht, 4) if (hp is not None and ht) else None,
        'submission_sha256': rec.get('submission_sha256'),
        'actions': rec.get('n_actions'), 'repairs': rec.get('n_repairs'),
        'model_calls': rec.get('model_calls'),
        'limit_exit': rec.get('exit_status') in LIMIT_EXITS,
        'plan_cost_usd': float(plan.get('cost_usd') or 0.0),
        'plan_latency_s': float(plan.get('latency_seconds') or 0.0),
        'gross_s': gross_seconds(rec),
        'net_s': rec.get('local_coding_seconds_net'),
        'wall_s': rec.get('wall_seconds'),
        'frontier_wait_s': float(rec.get('frontier_wait_seconds') or (rec.get('f3') or {}).get('frontier_wait_seconds')
                                 or (rec.get('g') or {}).get('frontier_wait_seconds') or 0.0),
        'gate_s': float((rec.get('f4') or {}).get('gate_seconds') or rec.get('verification_seconds')
                        or (rec.get('f3') or {}).get('verification_seconds') or 0.0),
        'spec_author_s': float(rec.get('spec_author_seconds') or (rec.get('f3') or {}).get('spec_author_seconds')
                               or 0.0),
    }
    row |= {k: v for k, v in ctrl.items() if k not in row or row[k] is None}
    row['purpose'] = ((spec.get('g3') or {}).get('provider') or {}).get('purpose')

    # ---- ledger join
    if kind in ('G3', 'G2'):
        lrows = ledger.g3_rows(row, row['purpose'], list(ctrl.get('request_ids') or []))
    elif kind in ('F3', 'F4'):
        lrows = ledger.f3_rows(row, ctrl.get('messages_sha256'), list(ctrl.get('request_ids') or []))
    else:
        lrows = ledger.run_rows(rec['run_id'])
    row['ledger_requests'] = len(lrows)
    row['ledger_failed'] = sum(1 for r in lrows if r.get('state') != 'completed')
    row['ledger_std_usd'] = round(sum(r['_std'] for r in lrows), 6)
    row['ledger_cons_usd'] = round(sum(r['_cons'] for r in lrows), 6)
    row['ledger_tokens_in'] = sum(int((r.get('usage') or {}).get('prompt_tokens') or 0) for r in lrows)
    row['ledger_tokens_out'] = sum(int((r.get('usage') or {}).get('completion_tokens') or 0) for r in lrows)
    row['ledger_indices'] = [r['_index'] for r in lrows]
    # spec cost for cold accounting: every f3-spec ledger row of this task (incl. failed), priced at historical cost
    if arm in (*F3_GATE_ARMS, *F4_ARMS):
        srows = ledger.spec_rows_for_task(task_id)
        row['spec_cold_usd'] = round(sum(r['_std'] for r in srows), 6) if srows else round(
            float(row.get('spec_cost_usd') or 0.0), 6)
        row['spec_ledger_requests'] = len(srows)
    else:
        row['spec_cold_usd'] = 0.0
        row['spec_ledger_requests'] = 0
    if kind == 'B':
        coding = [u for u in (rec.get('usage') or {}).get('coding') or [] if isinstance(u, dict)]
        row['cache_hits'] = sum(1 for u in coding if u.get('cache_hit'))
        row['fresh_requests'] = sum(1 for u in coding if not u.get('cache_hit'))
        row['new_spend_usd'] = round(sum(float(u.get('cost_usd') or 0.0) for u in coding if not u.get('cache_hit')), 6)
        row['replayed_historical_cost_usd'] = round(sum(float(u.get('cost_usd_historical') or 0.0)
                                                        for u in coding if u.get('cache_hit')), 6)
        if not lrows:
            row['ledger_tokens_in'] = sum(int(u.get('prompt_tokens') or 0) for u in coding)
            row['ledger_tokens_out'] = sum(int(u.get('completion_tokens') or 0) for u in coding)
    review_hist = float(row.get('replayed_historical_cost_usd') or 0.0)
    review_new = row['ledger_std_usd'] if lrows else float(row.get('new_spend_usd') or 0.0)
    row['review_cold_usd'] = round(review_new + review_hist, 6)
    row['cold_usd'] = round(row['plan_cost_usd'] + row['spec_cold_usd'] + row['review_cold_usd'], 6)
    row['actual_new_usd'] = round(review_new + (ctrl['spec_cost_usd'] if kind == 'F4' else 0.0), 6)

    agent_dirs = sorted(run_dir.glob('agent-*'))
    if agent_dirs:
        proc = analyze_fg.process(rec, agent_dirs[0])
        row |= {'local_decode_tokens': proc.get('local_completion_tokens'),
                'local_prompt_tokens': proc.get('local_prompt_tokens'),
                'local_eval_s': proc.get('local_eval_seconds'), 'length_stops': proc.get('length_stops')}
    from .bench import ledger_refusal
    row['ledger_refused'] = ledger_refusal(rec)
    row['infra'] = bool(rec.get('setup_error')) or rec.get('exit_status') == 'infra_error' \
        or rec.get('raw_exit_status') == 'OuterTimeout' or bool(rec.get('provider_fault')) or bool(row['ledger_refused'])
    row['bench_label'] = (rec.get('bench') or {}).get('label')
    row['difficulty'] = rec.get('difficulty')

    # ---- pairing to live C
    c = live_c.get((task_id, seed))
    expected_src = state_source(row['state_id'])
    if kind == 'F4' and expected_src != 'any':
        c = live_c.get((task_id, seed, expected_src)) or (c if c and _c_source_tag(c) == expected_src else None)
    row |= {'c_run': c['run_id'] if c else None, 'c_batch': c['batch'] if c else None,
            'c_source': _c_source_tag(c) if c else None, 'c_source_expected': expected_src,
            'c_hidden': c['hidden'] if c else None, 'c_passed': c['hidden_passed'] if c else None,
            'c_total': c['hidden_total'] if c else None, 'c_exit': c['exit'] if c else None,
            'c_actions': c['actions'] if c else None, 'c_submission': c.get('submission_sha256') if c else None,
            'c_gross_s': c['wall_seconds'] if c else None, 'c_net_s': c['local_net_s'] if c else None,
            'c_role': c_role(c), 'flags': []}
    if eval_problem:
        row['flags'].append('eval_unbound:' + eval_problem)
    if row['ledger_refused']:
        row['flags'].append('ledger_refused')
    if row.get('escalation_matches_source') is False:
        row['flags'].append('f4_escalation_point_differs_from_source')
    if c and expected_src not in ('any', row['c_source']) and not (expected_src == 'fg1' and c['study'] == 'fg1'):
        row['flags'].append(f"pairing_source:{row['c_source']}!={expected_src}")
    row['outcome_vs_c'] = 'unpaired'
    row['partial_delta'] = None
    if not c:
        if kind not in ('A', 'B'):
            row['flags'].append('no_paired_C')
        return row

    mine = analyze_fg._responses(run_dir)
    theirs = c['responses']
    diverge = next((i for i, (a, b) in enumerate(zip(mine, theirs)) if a != b), min(len(mine), len(theirs)))
    row['replies_diverge_at'] = diverge
    row['replies_identical'] = mine == theirs
    row['submission_equals_c'] = rec.get('submission_sha256') == c.get('submission_sha256')
    if ev and c['hidden'] is not None:
        a, b = hidden == 'pass', c['hidden'] == 'pass'
        row['outcome_vs_c'] = ('rescue' if a and not b else 'regression' if b and not a
                               else 'both_pass' if a else 'both_fail')
        if hp is not None and c['hidden_passed'] is not None and ht and c['hidden_total'] == ht:
            row['partial_delta'] = int(hp) - int(c['hidden_passed'])
    else:
        row['outcome_vs_c'] = 'unevaluated'

    if kind == 'F4':
        row['pairing_mode'] = 'matched_state'
        row['pairing_ok'] = True
        return row

    if kind == 'C' or kind in ('A', 'B'):
        if kind == 'C' and c['run_id'] != rec['run_id']:
            row['pairing_mode'] = 'C_redraw'
            ok = bool(row['replies_identical'] and row['submission_equals_c']
                      and (not ev or c['hidden'] is None or (hidden == c['hidden'] and hp == c['hidden_passed'])))
            row['determinism_ok'] = ok
            row['pairing_ok'] = ok
            if not ok:
                row['flags'].append('C_not_reproduced')
        else:
            row['pairing_mode'] = 'self' if kind == 'C' else 'different_arm'
        return row

    # mid-run intervention arms (G3/F3 and any FG2 arm)
    if row.get('delivered'):
        row['pairing_mode'] = 'triggered'
        msg_sha = (rec.get('g') or {}).get('message_sha256') or (rec.get('f3') or {}).get('message_sha256')
        t_req = first_request_with_message(run_dir, msg_sha)
        row['trigger_request_index'] = t_req
        t = t_req if t_req is not None else row.get('trigger_model_call_index')
        if t_req is None and msg_sha:
            row['flags'].append('intervention_message_not_found_in_requests')
        if c['run_id'] not in c_req_cache:
            c_req_cache[c['run_id']] = request_hashes(c['dir'])
        reqs_c = c_req_cache[c['run_id']]
        reqs_m = request_hashes(run_dir)
        if t is None:
            row['flags'].append('trigger_index_missing')
            row['prefix_ok'] = None
        else:
            replies_ok = diverge >= t and len(mine) >= t and len(theirs) >= t
            req_ok = (reqs_m[:t] == reqs_c[:t] and len(reqs_m) >= t and len(reqs_c) >= t) if (reqs_m and reqs_c) else None
            row['request_prefix_ok'] = req_ok
            # missing request-log evidence is an integrity failure, not a pass
            row['prefix_ok'] = bool(replies_ok and req_ok is True)
            if not replies_ok:
                row['flags'].append(f'reply_prefix_diverges_at_{diverge}<{t}')
                if first_divergence(run_dir, c['dir'])['timestamp_only']:
                    row['flags'].append('pre_trigger_env_timestamp_leak')
            if req_ok is False:
                row['flags'].append('request_prefix_bytes_differ')
            if req_ok is None:
                row['flags'].append('request_log_missing')
            # the request at call t must contain the intervention (differs from C) unless C ended earlier
            if reqs_m and reqs_c and len(reqs_m) > t and len(reqs_c) > t and reqs_m[t] == reqs_c[t]:
                row['flags'].append('intervention_not_visible_at_trigger_call')
        th, jh = row.get('trigger_candidate_sha256'), row.get('judged_candidate_sha256')
        ch = _expected_c_hash(kind, row, c)
        row['c_trigger_sha256'] = ch
        row['judged_equals_trigger'] = (th == jh) if (th and jh) else None
        row['trigger_equals_c'] = (th == ch) if (th and ch) else (False if th else None)
        if row['judged_equals_trigger'] is False:
            row['flags'].append('judged_hash!=trigger_hash')
        elif row['judged_equals_trigger'] is None:
            row['flags'].append('trigger_or_judged_hash_missing')
        if row['trigger_equals_c'] is not True:
            row['flags'].append('trigger_hash!=C_candidate')
        # every piece of trigger evidence must be present and match (missing evidence is a failure)
        row['pairing_ok'] = bool(row.get('prefix_ok') and row['trigger_equals_c'] is True
                                 and row['judged_equals_trigger'] is True)
    else:
        row['pairing_mode'] = 'not_delivered'
        exit_eq = rec.get('exit_status') == c.get('exit')
        eval_eq = (not ev or c['hidden'] is None or (hidden == c['hidden'] and hp == c['hidden_passed']))
        ok = bool(row['replies_identical'] and row['submission_equals_c'] and exit_eq and eval_eq)
        row['nondelivered_identical'] = ok
        if not row['replies_identical']:
            div = first_divergence(run_dir, c['dir'])
            row['first_divergent_request'] = div['request_index']
            if div['timestamp_only']:
                row['nondelivered_identical'] = 'timestamp_leak'
                row['notes'] = row.get('notes', []) + [
                    f"env_timestamp_leak_at_request_{div['request_index']}"]
                outcome_same = bool(row['submission_equals_c'] and exit_eq and eval_eq)
                ok = outcome_same
                if not outcome_same:
                    row['flags'].append('timestamp_leak_changed_outcome')
        row['pairing_ok'] = ok
        if not ok and 'timestamp_leak_changed_outcome' not in row['flags']:
            why = [n for n, v in (('replies', row['replies_identical']), ('submission', row['submission_equals_c']),
                                  ('exit', exit_eq), ('hidden', eval_eq)) if not v]
            row['flags'].append('nondelivered_differs_from_C:' + ','.join(why))
        if row.get('triggered'):
            th, jh = row.get('trigger_candidate_sha256'), row.get('judged_candidate_sha256')
            ch = _expected_c_hash(kind, row, c) if th else None
            row['c_trigger_sha256'] = ch
            row['trigger_equals_c'] = th == ch if (th and ch) else False
            row['judged_equals_trigger'] = (th == jh) if (th and jh) else None
            if not th or not jh:
                row['flags'].append('trigger_or_judged_hash_missing')
            elif row['judged_equals_trigger'] is False:
                row['flags'].append('judged_hash!=trigger_hash')
            if th and row['trigger_equals_c'] is False:
                row['flags'].append('trigger_hash!=C_candidate')
            if not (row['trigger_equals_c'] and row['judged_equals_trigger'] is True):
                row['pairing_ok'] = False
    return row


def gross_seconds(rec: dict) -> float | None:
    """Gross per-attempt latency = the runner's outer wall time (``wall_seconds``: frozen verification, frontier
    waits, spec authoring/verification and any post-run F3 rollback public judging included). A run killed by the
    outer timeout has no wall time of its own and counts the timeout it reached."""
    if rec.get('wall_seconds') is not None:
        return float(rec['wall_seconds'])
    if rec.get('raw_exit_status') == 'OuterTimeout' and rec.get('outer_timeout_seconds') is not None:
        return float(rec['outer_timeout_seconds'])
    return rec.get('local_coding_seconds')


def eval_binding_problem(ev: dict, rec: dict, run_dir: Path) -> str | None:
    """None when the hidden verdict binds to this run and its submission bytes, else the reason: the verdict must be
    a hidden-suite verdict for this run id and task, its submission digest must equal the run record's and the
    sha256 of submission.py on disk (when present), and it must not be a judge infrastructure error."""
    if ev.get('status') in (None, 'infrastructure_error'):
        return 'infrastructure_error' if ev.get('status') else 'no_status'
    if ev.get('suite') != 'hidden':
        return 'suite'
    if ev.get('run_id') != rec.get('run_id') or ev.get('task_id') != rec.get('task_id'):
        return 'run_or_task'
    if ev.get('submission_sha256') != rec.get('submission_sha256'):
        return 'submission_digest'
    sub = Path(run_dir) / 'submission.py'
    if sub.is_file():
        actual = hashlib.sha256(sub.read_bytes()).hexdigest()
        if actual != rec.get('submission_sha256') or ev.get('code_sha256') not in (None, actual):
            return 'submission_file'
    elif rec.get('submission_sha256') is not None:
        return 'submission_file_missing'
    return None


# --------------------------------------------------------------------------------------------- collection
def batch_inventory(batch_dir: Path) -> dict:
    """Scheduled runs (from <run>.spec.json files) vs runs with result.json / eval."""
    scheduled = sorted(p.name[:-len('.spec.json')] for p in batch_dir.glob('*.spec.json'))
    with_result = sorted(p.parent.name for p in batch_dir.glob('*/result.json') if '.incomplete-' not in p.parent.name)
    evals = {p.stem for p in (batch_dir / 'eval').glob('*.json')} if (batch_dir / 'eval').is_dir() else set()
    pending = [r for r in scheduled if r not in with_result]
    awaiting = [r for r in with_result if r not in evals]
    return {'scheduled': len(scheduled), 'with_result': len(with_result), 'evaluated': len(evals & set(with_result)),
            'pending': pending, 'awaiting_eval': awaiting,
            'incomplete_dirs': sorted(p.name for p in batch_dir.glob('*.incomplete-*'))}


def collect(batches, *, fg3_study: Path = FG3_STUDY, fg2_study: Path = FG2_STUDY, fg1_study: Path = FG1_STUDY,
            ledger_path: Path | None = None) -> tuple[list[dict], dict, Ledger]:
    resolved = [resolve_batch(b, fg3_study=fg3_study, fg2_study=fg2_study, fg1_study=fg1_study) for b in batches]
    live_c = build_c_index(fg3_study=fg3_study, fg2_study=fg2_study, fg1_study=fg1_study, analyzed=resolved)
    ledger = Ledger(ledger_path if ledger_path is not None else fg3_study / 'api-ledger-fg3.json')
    rows, inventory, cache = [], {}, {}
    for name, bdir, tag in resolved:
        inventory[name] = batch_inventory(bdir) if bdir.is_dir() else {'missing': True}
        for rp in sorted(bdir.glob('*/result.json')):
            if '.incomplete-' in rp.parent.name:
                continue
            try:
                rows.append(extract_run(rp, batch=name, study_tag=tag, live_c=live_c, ledger=ledger, c_req_cache=cache))
            except Exception as exc:  # a half-written run must not kill the report
                inventory[name].setdefault('unreadable', []).append(f'{rp.parent.name}: {type(exc).__name__}: {exc}')
    return rows, inventory, ledger


def fg2_reference(fg2_study: Path = FG2_STUDY) -> dict:
    """(task_id, seed) -> {arm: {hidden, passed, total, delivered, decision}} for FG2 v1 G2 arms (one draw)."""
    ref: dict = defaultdict(dict)
    for b in FG2_REFERENCE_BATCHES:
        bdir = Path(fg2_study) / 'runs' / b
        for rp in sorted(bdir.glob('*/result.json')):
            if '.incomplete-' in rp.parent.name:
                continue
            rec = _read_json(rp)
            if rec.get('arm') not in FG2_REFERENCE_ARMS:
                continue
            ev_path = bdir / 'eval' / f"{rec['run_id']}.json"
            ev = _read_json(ev_path) if ev_path.is_file() else {}
            g = rec.get('g') or {}
            ref[(rec['task_id'], int(rec['seed']))][rec['arm']] = {
                'hidden': ev.get('status'), 'passed': ev.get('passed'), 'total': ev.get('total'),
                'delivered': bool(g.get('delivered')), 'decision': g.get('decision'), 'batch': b,
                'run_id': rec['run_id']}
    return dict(ref)


# --------------------------------------------------------------------------------------------- summaries
ROLE_ORDER = ('C-fail', 'PPHF', 'self-recover', 'C-pass', 'C-unevaluated', 'unpaired')


def _outcome_counts(rows: list[dict]) -> dict:
    ev = [r for r in rows if r['outcome_vs_c'] not in ('unevaluated', 'unpaired')]
    oc = Counter(r['outcome_vs_c'] for r in ev)
    c_fail = [r for r in ev if r['c_hidden'] != 'pass']
    c_pass = [r for r in ev if r['c_hidden'] == 'pass']
    pd = [r['partial_delta'] for r in ev if r.get('partial_delta') is not None]
    return {
        'n': len(rows), 'evaluated': len(ev), 'pass': sum(1 for r in ev if r['hidden'] == 'pass'),
        'c_pass': len(c_pass), 'rescues': oc['rescue'], 'rescue_den_c_fail': len(c_fail),
        'regressions': oc['regression'], 'regression_den_c_pass': len(c_pass),
        'net': oc['rescue'] - oc['regression'],
        'partial_up': sum(1 for x in pd if x > 0), 'partial_down': sum(1 for x in pd if x < 0),
        'partial_sum': sum(pd),
    }


def _arm_summary(rows: list[dict]) -> dict:
    out = _outcome_counts(rows)
    out['by_role'] = {role: _outcome_counts([r for r in rows if r['c_role'] == role])
                      for role in ROLE_ORDER if any(r['c_role'] == role for r in rows)}
    out['by_spec_role'] = {role: _outcome_counts([r for r in rows if r.get('spec_role') == role])
                           for role in sorted({str(r.get('spec_role')) for r in rows if r.get('spec_role')})}
    out['triggered'] = sum(1 for r in rows if r.get('triggered'))
    out['requested'] = sum(1 for r in rows if r.get('requested'))
    out['delivered'] = sum(1 for r in rows if r.get('delivered'))
    out['review_status'] = dict(Counter(str(r.get('review_status')) for r in rows))
    out['decisions'] = dict(Counter(str(r.get('decision')) for r in rows if r.get('requested')))
    out['defect_classes'] = dict(Counter(str(r.get('defect_class')) for r in rows if r.get('requested')))
    out['exits'] = dict(Counter(str(r.get('exit')) for r in rows))
    out['limit_exits'] = sum(1 for r in rows if r.get('limit_exit'))
    out['c_limit_exits'] = sum(1 for r in rows if r.get('c_exit') in LIMIT_EXITS)
    trig = [r for r in rows if r.get('delivered')]
    out['actions_after_trigger_median'] = _median([r.get('actions_after_trigger') for r in trig])
    out['repairs_after_trigger_median'] = _median([r.get('repairs_after_trigger') for r in trig])
    out['flags'] = sum(1 for r in rows if r['flags'])
    out['timestamp_leak_nondelivered'] = sum(1 for r in rows if r.get('nondelivered_identical') == 'timestamp_leak')
    out['pairing_ok'] = sum(1 for r in rows if r.get('pairing_ok') is True)
    out['pairing_fail'] = sum(1 for r in rows if r.get('pairing_ok') is False)
    # economics
    out['paid_requests'] = sum(r.get('ledger_requests') or 0 for r in rows)
    out['failed_requests'] = sum(r.get('ledger_failed') or 0 for r in rows)
    out['fresh_requests_record'] = sum(int(r.get('fresh_requests') or 0) for r in rows)
    out['cache_hits'] = sum(int(r.get('cache_hits') or 0) for r in rows)
    out['actual_new_usd'] = round(sum(r.get('actual_new_usd') or 0.0 for r in rows), 6)
    out['ledger_cons_usd'] = round(sum(r.get('ledger_cons_usd') or 0.0 for r in rows), 6)
    n = max(1, len(rows))
    out['cold_usd_per_attempt'] = round(sum(r.get('cold_usd') or 0.0 for r in rows) / n, 6)
    out['review_cold_usd_per_attempt'] = round(sum(r.get('review_cold_usd') or 0.0 for r in rows) / n, 6)
    out['spec_cold_usd_per_attempt'] = round(sum(r.get('spec_cold_usd') or 0.0 for r in rows) / n, 6)
    for key in ('gross_s', 'net_s', 'frontier_wait_s', 'gate_s', 'spec_author_s'):
        vals = [r.get(key) for r in rows]
        out[key + '_median'] = _median(vals)
        out[key + '_p95'] = _p95(vals)
    out['c_gross_s_median'] = _median([r.get('c_gross_s') for r in rows])
    if rows and rows[0].get('kind') == 'F4':
        components = Counter()
        for row in rows:
            components.update(row['report_components'])
        out['f4'] = {
            'reports_delivered': sum(r['reports_delivered'] for r in rows),
            'components': dict(components), 'escalation_points': sum(bool(r['escalation_point']) for r in rows),
            'escalations_requested': out['requested'],
            'escalations_delivered': sum(r['escalation_delivered'] for r in rows),
            'acceptance_differs_from_public_only': sum(
                bool((r['acceptance'] or {}).get('differs_from_public_only')) for r in rows),
        }
    return out


def f3_alerts(rows: list[dict]) -> dict:
    """Gate alerts before abstention, per snapshot (candidate), state and task; truth from paired C when the
    snapshot is C's own final submission (else unknown)."""
    out = {}
    for arm in sorted({r['arm'] for r in rows if r['arm'] in F3_GATE_ARMS}):
        rs = [r for r in rows if r['arm'] == arm]
        checked = [r for r in rs if r.get('gate_label')]
        fired = [r for r in checked if r.get('gate_fired')]

        def truth(r):
            if r.get('c_hidden') is None:
                return 'unknown'
            if r.get('trigger_candidate_sha256') and r.get('trigger_candidate_sha256') == r.get('c_submission'):
                return 'hidden_pass' if r['c_hidden'] == 'pass' else 'hidden_fail'
            return 'C_final_pass' if r['c_hidden'] == 'pass' else 'C_final_fail'
        snaps = {r['trigger_candidate_sha256']: truth(r) for r in fired if r.get('trigger_candidate_sha256')}
        pphf = [r for r in checked if r['c_role'] == 'PPHF']
        safe = [r for r in checked if r['c_role'] in ('C-pass', 'self-recover')]
        out[arm] = {
            'states_assigned': len(rs), 'states_checked': len(checked),
            'labels': dict(Counter(r['gate_label'] for r in checked)),
            'alerts_states': len(fired), 'alerts_snapshots': len(snaps), 'alerts_tasks': len({r['task'] for r in fired}),
            'alert_truth_snapshots': dict(Counter(snaps.values())),
            'pphf_assigned': sum(1 for r in rs if r['c_role'] == 'PPHF'), 'pphf_checked': len(pphf),
            'pphf_detected': sum(1 for r in pphf if r.get('gate_fired')),
            'pphf_distinct_tasks_fired': len({r['task'] for r in pphf if r.get('gate_fired')}),
            'false_alarm_states': sum(1 for r in safe if r.get('gate_fired')), 'safe_checked': len(safe),
            'false_alarm_tasks': len({r['task'] for r in safe if r.get('gate_fired')}),
            'false_alarms_kept': sum(1 for r in safe if r.get('gate_fired') and r.get('abstained')),
            'true_firings_kept_miss': sum(1 for r in pphf if r.get('gate_fired') and r.get('abstained')),
            'converted_among_firings': sum(1 for r in pphf if r.get('gate_fired') and r['outcome_vs_c'] == 'rescue'),
            'stress_failures': sum(1 for r in checked if r['gate_label'] == 'STRESS_FAILURE'),
            'verifier_errors': sum(1 for r in checked if r['gate_label'] == 'VERIFIER_ERROR'),
            'no_admitted_checks': sum(1 for r in checked if r['gate_label'] == 'NO_ADMITTED_CHECKS'),
            'spec_bug': sum(1 for r in rs if r.get('spec_bug')),
            'rolled_back': sum(1 for r in rs if r.get('rolled_back')),
            'rechecks': sum(r.get('rechecks') or 0 for r in rs),
            'spec_status': dict(Counter(str(r.get('spec_status')) for r in rs)),
            'spec_reference_status': dict(Counter(str(r.get('spec_reference_status')) for r in rs)),
            'note': ('conversion informative only with >= 4 distinct PPHF tasks among firings (Amendment A1)'),
        }
    return out


def draws_summary(rows: list[dict]) -> dict:
    """Repeated draws: per draw index and pooled, plus per-state any/all-draw rescue."""
    out = {}
    for arm in sorted({r['arm'] for r in rows}):
        rs = [r for r in rows if r['arm'] == arm]
        draws = sorted({r['draw_index'] for r in rs})
        if len(draws) < 2:
            continue
        per_draw = {d: _outcome_counts([r for r in rs if r['draw_index'] == d]) for d in draws}
        by_state = defaultdict(list)
        for r in rs:
            by_state[r['state_key']].append(r)
        multi = {k: v for k, v in by_state.items() if len({x['draw_index'] for x in v}) > 1}
        states = {}
        for k, v in sorted(multi.items()):
            ev = [x for x in v if x['outcome_vs_c'] not in ('unevaluated', 'unpaired')]
            states[k] = {'draws': len(v), 'evaluated': len(ev), 'passes': sum(1 for x in ev if x['hidden'] == 'pass'),
                         'c_hidden': v[0].get('c_hidden'),
                         'decisions': [x.get('decision') for x in sorted(v, key=lambda x: x['draw_index'])],
                         'outcomes': [x['outcome_vs_c'] for x in sorted(v, key=lambda x: x['draw_index'])]}
        out[arm] = {'draws': draws, 'per_draw': per_draw, 'pooled': _outcome_counts(rs), 'multi_draw_states': states}
    return out


def summarize(rows: list[dict], inventory: dict, ledger: Ledger, *, fg2_ref: dict | None = None) -> dict:
    by_batch_arm = defaultdict(list)
    for r in rows:
        by_batch_arm[(r['batch'], r['arm'])].append(r)
    by_arm = defaultdict(list)
    for r in rows:
        by_arm[r['arm']].append(r)
    summ = {
        'inventory': inventory,
        'by_batch_arm': {f'{b}|{a}': _arm_summary(rs) for (b, a), rs in sorted(by_batch_arm.items())},
        'by_arm_all_batches': {a: _arm_summary(rs) for a, rs in sorted(by_arm.items())},
        'f3_alerts': f3_alerts(rows),
        'draws': draws_summary(rows),
        'flags': [{'run_id': r['run_id'], 'flags': r['flags']} for r in rows if r['flags']],
        'notes': [{'run_id': r['run_id'], 'notes': r['notes']} for r in rows if r.get('notes')],
        'ledger': {'path': str(ledger.path) if ledger.path else None, **ledger.meta, 'rows': len(ledger.rows),
                   'std_usd_total': round(sum(r['_std'] for r in ledger.rows), 6),
                   'cons_usd_total': round(sum(r['_cons'] for r in ledger.rows), 6),
                   'by_kind': dict(Counter(str(r.get('kind')) for r in ledger.rows)),
                   'unclaimed_by_kind': dict(Counter(str(r.get('kind')) for r in ledger.unclaimed()))},
    }
    if fg2_ref is not None:
        comp = {}
        for (b, a), rs in sorted(by_batch_arm.items()):
            if arm_kind(a) != 'G3':
                continue
            cell = Counter()
            for arm in FG2_REFERENCE_ARMS:
                ev = [(r, (fg2_ref.get((r['task_id'], r['seed'])) or {}).get(arm)) for r in rs if r['draw_index'] == 1]
                ev = [(r, x) for r, x in ev if x and x.get('hidden') is not None and r['c_hidden'] is not None]
                cell[arm + ':n'] = len(ev)
                cell[arm + ':pass'] = sum(1 for _, x in ev if x['hidden'] == 'pass')
                cell[arm + ':rescue'] = sum(1 for r, x in ev if x['hidden'] == 'pass' and r['c_hidden'] != 'pass')
                cell[arm + ':regression'] = sum(1 for r, x in ev if x['hidden'] != 'pass' and r['c_hidden'] == 'pass')
            comp[f'{b}|{a}'] = dict(cell)
        summ['fg2_v1_reference'] = comp
    return summ


# --------------------------------------------------------------------------------------------- markdown
def _f(v, fmt='{:.4f}'):
    return '-' if v is None else (fmt.format(v) if isinstance(v, float) else str(v))


def _cell_row(r: dict, ref: dict | None) -> str:
    hid = f"{r['hidden']}:{r['hidden_passed']}/{r['hidden_total']}" if r['evaluated'] else 'uneval'
    c = f"{r['c_hidden']}:{r['c_passed']}" if r.get('c_run') else 'none'
    refs = ''
    if ref is not None:
        x = ref.get((r['task_id'], r['seed'])) or {}
        refs = ' | ' + ' | '.join((x.get(a) or {}).get('hidden') or '-' for a in FG2_REFERENCE_ARMS)
    return (f"| {r['batch']} | {r['state_key']} | {r['arm']} | {r['draw_index']} | {r['c_role']} | {c} | {hid} | "
            f"{r['outcome_vs_c']} | {_f(r.get('partial_delta'))} | {r.get('review_status') or '-'} | "
            f"{r.get('decision') or '-'} | {r.get('defect_class') or r.get('gate_label') or '-'} | {r.get('exit')} | "
            f"{_f(r.get('actions_after_trigger'))} | {r.get('ledger_requests', 0)} | {_f(r.get('cold_usd'))} | "
            f"{_f(r.get('gross_s'), '{:.1f}')} | {_f(r.get('frontier_wait_s'), '{:.1f}')} | "
            f"{'OK' if r.get('pairing_ok') else ('FAIL' if r.get('pairing_ok') is False else '-')}{refs} |")


def render_markdown(rows: list[dict], summ: dict, *, fg2_ref: dict | None, title: str) -> str:
    L = [f'# {title}', '',
         'Outcomes are hidden-test pass (binary) vs matched live C on the same (task, seed); partial-credit deltas '
         '(hidden tests passed minus C) are separate. Roles are research labels from paired C (hidden outcomes); they '
         'never enter packets or triggers. FG2 v1 columns are **FG2 v1, one draw**, a package contrast on the same '
         'states (not re-run). Small samples: screening, not statistics.', '']
    L += ['## Batch inventory', '', '| batch | scheduled | with result | evaluated | pending | awaiting eval |',
          '|---|---:|---:|---:|---|---|']
    for b, inv in summ['inventory'].items():
        if inv.get('missing'):
            L.append(f'| {b} | missing | | | | |')
            continue
        L.append(f"| {b} | {inv['scheduled']} | {inv['with_result']} | {inv['evaluated']} | "
                 f"{len(inv['pending'])} | {len(inv['awaiting_eval'])} |")
    for b, inv in summ['inventory'].items():
        for k in ('pending', 'awaiting_eval', 'incomplete_dirs', 'unreadable'):
            if inv.get(k):
                L.append(f"* `{b}` {k}: " + ', '.join(f'`{x}`' for x in inv[k][:40])
                         + (' …' if len(inv[k]) > 40 else ''))
    L += ['', '## Per batch × arm', '',
          '| batch | arm | n | eval | pass | rescues / C-fail | regressions / C-pass | net | partial ↑/↓ | '
          'trig / req / deliv | limit exits (C) | pairing ok / fail | paid req (failed) | cache hits | new $ | '
          'cold $/att | gross med / p95 s | net med s | wait med s | gate med s |',
          '|---|---|---:|---:|---:|---|---|---:|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|']
    for key, s in summ['by_batch_arm'].items():
        b, a = key.split('|')
        L.append(f"| {b} | {a} | {s['n']} | {s['evaluated']} | {s['pass']} | {s['rescues']}/{s['rescue_den_c_fail']} | "
                 f"{s['regressions']}/{s['regression_den_c_pass']} | {s['net']:+d} | {s['partial_up']}/{s['partial_down']} | "
                 f"{s['triggered']}/{s['requested']}/{s['delivered']} | {s['limit_exits']} ({s['c_limit_exits']}) | "
                 f"{s['pairing_ok']}/{s['pairing_fail']} | {s['paid_requests']} ({s['failed_requests']}) | "
                 f"{s['cache_hits']} | {s['actual_new_usd']:.4f} | {s['cold_usd_per_attempt']:.4f} | "
                 f"{_f(s['gross_s_median'], '{:.1f}')} / {_f(s['gross_s_p95'], '{:.1f}')} | "
                 f"{_f(s['net_s_median'], '{:.1f}')} | {_f(s['frontier_wait_s_median'], '{:.1f}')} | "
                 f"{_f(s['gate_s_median'], '{:.1f}')} |")
    L += ['', '### By role (paired-C research role)', '',
          '| batch | arm | role | n | eval | pass | rescues | regressions | net |', '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for key, s in summ['by_batch_arm'].items():
        b, a = key.split('|')
        for role, o in s['by_role'].items():
            L.append(f"| {b} | {a} | {role} | {o['n']} | {o['evaluated']} | {o['pass']} | {o['rescues']}/{o['rescue_den_c_fail']} | "
                     f"{o['regressions']}/{o['regression_den_c_pass']} | {o['net']:+d} |")
    L += ['', '### Decisions, review status, defect classes, exits', '']
    for key, s in summ['by_batch_arm'].items():
        if s['requested'] or s['triggered']:
            L.append(f"* **{key}**: status {s['review_status']}; decisions {s['decisions']}; defects {s['defect_classes']}; "
                     f"exits {s['exits']}; actions after trigger (median) {_f(s['actions_after_trigger_median'])}; "
                     f"repairs after trigger (median) {_f(s['repairs_after_trigger_median'])}")
    if summ.get('fg2_v1_reference'):
        L += ['', '## FG2 v1 reference on the same states (FG2 v1, one draw; draw 1 of FG3 rows only)', '',
              '| batch|arm | ' + ' | '.join(f'{a} pass/n (resc, regr)' for a in FG2_REFERENCE_ARMS) + ' |',
              '|---|' + '---|' * len(FG2_REFERENCE_ARMS)]
        for key, cell in summ['fg2_v1_reference'].items():
            L.append(f'| {key} | ' + ' | '.join(
                f"{cell.get(a + ':pass', 0)}/{cell.get(a + ':n', 0)} ({cell.get(a + ':rescue', 0)}, "
                f"{cell.get(a + ':regression', 0)})" for a in FG2_REFERENCE_ARMS) + ' |')
    if summ['f3_alerts']:
        L += ['', '## F3 gate alerts (before abstention) and spec telemetry', '']
        for arm, a in summ['f3_alerts'].items():
            L.append(f'* **{arm}**: ' + '; '.join(f'{k}={v}' for k, v in a.items()))
    f4 = {arm: s['f4'] for arm, s in summ['by_arm_all_batches'].items() if 'f4' in s}
    if f4:
        L += ['', '## F4 feedback and acceptance', '',
              '| arm | reports | components | escalation points / requests / messages | picks differing from public-only |',
              '|---|---:|---|---|---:|']
        for arm, s in f4.items():
            components = ', '.join(f'{k} × {v}' for k, v in sorted(s['components'].items()))
            L.append(f"| {arm} | {s['reports_delivered']} | {components} | {s['escalation_points']} / "
                     f"{s['escalations_requested']} / {s['escalations_delivered']} | "
                     f"{s['acceptance_differs_from_public_only']} |")
    if summ['draws']:
        L += ['', '## Repeated draws (per draw and pooled)', '']
        for arm, d in summ['draws'].items():
            L.append(f"* **{arm}** draws {d['draws']}: " + '; '.join(
                f"d{k}: pass {o['pass']}/{o['evaluated']}, rescues {o['rescues']}/{o['rescue_den_c_fail']}, "
                f"regr {o['regressions']}/{o['regression_den_c_pass']}" for k, o in d['per_draw'].items())
                + f"; pooled: pass {d['pooled']['pass']}/{d['pooled']['evaluated']}, rescues {d['pooled']['rescues']}"
                f"/{d['pooled']['rescue_den_c_fail']}, regr {d['pooled']['regressions']}/{d['pooled']['regression_den_c_pass']}")
            for st, x in d['multi_draw_states'].items():
                L.append(f"  * {st}: C={x['c_hidden']} passes {x['passes']}/{x['evaluated']} decisions {x['decisions']} "
                         f"outcomes {x['outcomes']}")
    L += ['', '## Integrity flags', '']
    if summ['flags']:
        for f in summ['flags']:
            L.append(f"* `{f['run_id']}`: {', '.join(f['flags'])}")
    else:
        L.append('None.')
    if summ.get('notes'):
        L += ['', 'Informational (not integrity failures): a non-delivered run whose local transcript differs from C '
              'only in wall-clock timestamps inside observations (e.g. `ls -la` dates of a re-created workspace), with '
              'identical submission, exit and hidden verdict:', '']
        for n in summ['notes']:
            L.append(f"* `{n['run_id']}`: {', '.join(n['notes'])}")
    led = summ['ledger']
    L += ['', '## Ledger', '',
          f"`{led['path']}`: {led['rows']} rows, std ${led['std_usd_total']:.4f}, conservative ${led['cons_usd_total']:.4f} "
          f"(cap {led.get('max_requests')} req / ${led.get('max_usd')}); by kind {led['by_kind']}; not joined to an "
          f"analyzed run: {led['unclaimed_by_kind']} (spec authoring and plan rows are priced per task, not per run).", '']
    ref_hdr = (' | ' + ' | '.join(f'{a} (FG2 v1)' for a in FG2_REFERENCE_ARMS)) if fg2_ref is not None else ''
    L += ['## Per-run rows', '',
          '| batch | state | arm | draw | C role | C hidden | hidden | vs C | Δpartial | review | decision | defect/gate | '
          'exit | act after trig | paid req | cold $ | gross s | wait s | pairing' + ref_hdr + ' |',
          '|' + '---|' * (19 + (len(FG2_REFERENCE_ARMS) if fg2_ref is not None else 0))]
    for r in sorted(rows, key=lambda r: (r['batch'], r['arm'], r['state_key'], r['draw_index'])):
        L.append(_cell_row(r, fg2_ref))
    return '\n'.join(L) + '\n'


# --------------------------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description='FG3 per-run analyzer and report.')
    ap.add_argument('batches', nargs='+')
    ap.add_argument('--out', help='Markdown report path')
    ap.add_argument('--json', dest='json_out', help='JSON (rows + summary) path')
    ap.add_argument('--fg3-study', default=None)
    ap.add_argument('--fg2-study', default=None)
    ap.add_argument('--fg1-study', default=None)
    ap.add_argument('--ledger', default=None)
    ap.add_argument('--no-fg2-reference', action='store_true')
    ap.add_argument('--title', default='FG3 matched results')
    args = ap.parse_args(argv)
    s3 = Path(args.fg3_study) if args.fg3_study else FG3_STUDY
    s2 = Path(args.fg2_study) if args.fg2_study else FG2_STUDY
    s1 = Path(args.fg1_study) if args.fg1_study else FG1_STUDY
    rows, inv, ledger = collect(args.batches, fg3_study=s3, fg2_study=s2, fg1_study=s1,
                                ledger_path=Path(args.ledger) if args.ledger else None)
    ref = None if args.no_fg2_reference else fg2_reference(s2)
    summ = summarize(rows, inv, ledger, fg2_ref=ref)
    md = render_markdown(rows, summ, fg2_ref=ref, title=args.title + ': ' + ', '.join(args.batches))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(md, encoding='utf-8')
        print(f'wrote {args.out}')
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps({'rows': rows, 'summary': summ}, indent=1, default=str) + '\n',
                                       encoding='utf-8')
        print(f'wrote {args.json_out}')
    for key, s in summ['by_batch_arm'].items():
        print(f"{key:28s} n={s['n']:3d} eval={s['evaluated']:3d} pass={s['pass']:3d} rescues={s['rescues']}/"
              f"{s['rescue_den_c_fail']} regr={s['regressions']}/{s['regression_den_c_pass']} "
              f"deliv={s['delivered']} pairing ok/fail={s['pairing_ok']}/{s['pairing_fail']} flags={s['flags']}")
    if summ['flags']:
        print(f"FLAGS ({len(summ['flags'])}):", [f['run_id'] for f in summ['flags']])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
