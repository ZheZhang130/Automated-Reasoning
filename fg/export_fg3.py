"""Export sanitized FG3 evidence into ``results/fg3-exploration/`` (``python -m fg.export_fg3``).

Modelled on ``fg/export_fg2.py`` (whose value normalization, forbidden-key and path-leak helpers it reuses) and
``guided_agent.privacy`` (``sanitize`` / ``scan``). Batches that do not exist yet are tolerated and listed as
missing in ``MANIFEST.json``; half-written runs are skipped and listed as unreadable.

Exported (study/repo paths normalized to ``<STUDY>`` / ``<FG2_STUDY>`` / ``<FG1_STUDY>`` / ``<REPO>`` /
``<STUDY_ROOT>``, provider request/response ids dropped or redacted, ``privacy.sanitize`` applied, then every file
re-scanned):
  - ``runs/<batch>/<run_id>.json``: compact allowlisted per-run records (ids, arm, seed, state, exit, actions,
    timings, hidden pass counts only, trigger/decision/verdict/gate labels, costs, cache hits, rollback)
  - ``runs/<batch>/_bench-provenance.json``: bench batch binding (commit, specs hash), when present
  - ``batches.json``: per-batch inventory (scheduled / with result / evaluated / pending / awaiting eval)
  - ``g3_messages/``, ``g2_messages/``, ``f3_messages/`` ``<batch>/<run_id>.json``: frontier packets (user message:
    statement, plan, candidate, public evidence), raw responses, delivered messages; F3 gate witnesses
  - ``g3_artifacts/``, ``g2_artifacts/``, ``f3_artifacts/``: frontier response caches
  - ``f3_spec_bundles/``: frontier-authored, statement-only F3 property/reference/generator source
    (``module_code``) and rejected-attempt records; NEVER compiled ``*.bank.json``
  - ``pilot_plans/``: FG3 pilot ``plan-v1`` artifacts
  - ``plans/``: batch specs, state lists, holdout reservation, pilot cohort (+ ``plans/f3/states-dev.json``)
  - ``reports/``: study reports, ``reports/f3/<offline-dir>/f3_offline.*``, ``reports/g3/defer-sim-*``
  - ``api-ledger-fg3.sanitized.json``: allowlisted ledger rows (no request ids)
  - ``ops_logs/chains.log`` and ``ops_logs/batch_done_lines.json`` (RUN/DONE lines only, not full logs)
  - ``MANIFEST.json``: policy, batches, counts per category, sha256 per exported file

Explicitly NOT exported: hidden tests (``judge/hidden``), hidden eval expected outputs, benchmark task bundles and
reference solutions, compiled banks, trajectories, Ollama request/response/server logs, full batch logs,
standalone submissions, B-coder response caches, workspace snapshots, ``host_identity``, provider request ids,
user-home paths, credentials.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

from guided_agent import privacy
from guided_agent.common import REPO, sha256_file, sha256_text, utc_now, write_json

from . import analyze_fg3
from .export_fg2 import _normalize_text, _normalize_value, _scan_unnormalized_paths

DEFAULT_OUT = REPO / 'results' / 'fg3-exploration'
SCHEMA = 'csc2108-fg3-export-v1'

# ------------------------------------------------------------------------------------------------ policy
RESULT_KEYS = (
    'run_id', 'task_id', 'arm', 'condition', 'state_id', 'cohort', 'seed', 'batch', 'difficulty',
    'exit_status', 'raw_exit_status', 'setup_error', 'submission_sha256',
    'n_actions', 'n_repairs', 'public_attempts', 'format_errors', 'model_calls', 'model_digest',
    'profile', 'budgets', 'injection', 'ledger_profile',
    'started_utc', 'finished_utc', 'wall_seconds', 'elapsed_seconds',
    'local_coding_seconds', 'local_coding_seconds_net', 'frontier_wait_seconds',
    'verification_seconds', 'spec_author_seconds', 'coder_api_latency_seconds',
    'public_trace', 'guidance', 'plan_provenance', 'source', 'bench', 'provider_fault',
)
INFERENCE_KEYS = ('calls_captured', 'prompt_eval_count', 'eval_count', 'prompt_eval_duration', 'eval_duration',
                  'load_duration')
HIDDEN_KEYS = ('status', 'passed', 'total', 'verdict_counts', 'submission_sha256', 'judge_version', 'evaluated_utc')
LEDGER_META_KEYS = ('schema', 'max_requests', 'max_usd', 'price_standard_per_1m', 'price_conservative_per_1m',
                    'created_utc', 'note')
LEDGER_ROW_KEYS = (
    'kind', 'prompt_id', 'prompt_sha256', 'purpose', 'task_id', 'arm', 'seed', 'draw_index', 'condition', 'turn',
    'run_id', 'attempt', 'intervention_index', 'configured_model', 'api_model', 'observed_model', 'reasoning_effort',
    'max_completion_tokens', 'estimated_input_tokens', 'bound_usd_conservative', 'state', 'http_status',
    'finish_reason', 'usage', 'latency_seconds', 'cost_usd_standard', 'reserved_utc', 'completed_utc',
    'messages_sha256', 'statement_sha256', 'candidate_sha256', 'evidence_sha256', 'code_sha256',
)
# Keys dropped wherever they occur (provider/account-correlatable ids, machine identity, raw cache locations).
DROP_KEYS = frozenset({
    'request_id', 'request_ids', 'x_request_id', 'host_identity', 'organization', 'openai_organization',
    'headers', 'authorization', 'api_key', 'cache_path', 'cache_dir', 'system_fingerprint',
})
FORBIDDEN_JSON_KEYS = ('host_identity', 'request_id', 'request_ids', 'api_key', 'authorization')
FORBIDDEN_FILENAMES = ('trajectory.json', 'ollama-requests.json', 'ollama-responses.json', 'ollama-server.log',
                       'submission.py', 'solution.py', 'check.py', 'public_tests.json', 'attempts.jsonl')
FORBIDDEN_SUFFIXES = ('.bank.json', '.in', '.out', '.py')
ID_PATTERNS = (
    (re.compile(r'req_[0-9a-fA-F]{20,}'), '<REQUEST_ID>'),
    (re.compile(r'chatcmpl-[A-Za-z0-9]{10,}'), '<RESPONSE_ID>'),
)
# Any absolute drive path (``X:\...`` / ``X:/...``); evaluated on parsed JSON strings, since raw JSON text would
# turn ``"Q:" + newline`` into ``Q:\n``.
DRIVE_PATH_RE = re.compile(r'(?<![A-Za-z0-9_])[A-Za-z]:[\\/]+[A-Za-z0-9_.$()-]')
POSIX_DRIVE_RE = re.compile(r'(?<![A-Za-z0-9_./])/[a-z]/(?:CSC2108Local|VS Code Projects|Users)\b', re.I)

EXCLUDED_CATEGORIES = (
    'hidden_tests (judge/hidden *.in/*.out)',
    'hidden_eval_expected_outputs',
    'benchmark_task_bundles_and_reference_solutions (bundles/, reference/)',
    'compiled_banks (*.bank.json, f3/specs/banks, f3/offline-*/banks)',
    'trajectories (trajectory.json, attempts.jsonl)',
    'ollama_request_response_server_logs',
    'full_batch_and_run_logs (only RUN/DONE lines exported)',
    'standalone_submissions (submission.py, solution.py)',
    'b_coder_response_cache (cache/b-coder)',
    'workspace_snapshots',
    'host_identity',
    'provider_request_and_response_ids',
    'absolute_machine_paths (normalized to placeholders)',
    'credentials',
)
INCLUDED_DERIVED_PAYLOADS = (
    'f3_spec_bundles/*.json: frontier-authored, statement-only F3-spec-v1 property / generator / small-reference '
    'source (module_code) and rejected-attempt records; zero benchmark hidden data; compiled banks excluded',
    'f3_messages/: gate witnesses (inputs generated by the F3 spec generator, expected outputs from its '
    'statement-derived small reference) and F3 review packets; zero benchmark hidden data',
    'g3_messages/, g2_messages/, f3_messages/: frontier packet user messages (statement, plan, candidate code, '
    'public-test evidence) and raw frontier responses / delivered messages, which may quote candidate code',
    'g3_artifacts/, g2_artifacts/, f3_artifacts/: frontier response caches (response text + binding hashes)',
)
EXPORT_POLICY_NOTE = (
    'Excludes benchmark hidden tests and hidden eval expected outputs, benchmark task bundles and reference '
    'solutions, compiled banks (*.bank.json), trajectories, Ollama logs, full batch logs, standalone submissions, '
    'B-coder response caches, workspace snapshots, host_identity, provider request/response ids, user-home paths '
    'and credentials. Absolute study/repo paths are normalized to <STUDY>, <FG2_STUDY>, <FG1_STUDY>, <REPO>, '
    '<STUDY_ROOT>. Includes frontier-authored statement-only F3 spec source (f3_spec_bundles/) and F3 gate '
    'witnesses derived from it, and frontier packets/responses as FG2 did; none contain benchmark hidden data.'
)
PATH_PLACEHOLDERS = {
    '<STUDY>': 'FG3 study root (fg3-study)',
    '<FG2_STUDY>': 'FG2 study root (fg2-study)',
    '<FG1_STUDY>': 'Overnight FG1 study root (fg-study)',
    '<REPO>': 'Repository / worktree root',
    '<STUDY_ROOT>': 'Parent local study directory (other study roots, venv, vendored tools)',
}
BATCH_NAME_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*')
RUN_LINE_RE = re.compile(r'^\[(\d+)/(\d+)\]\s+RUN\s+(\S+)')
DONE_LINE_RE = re.compile(r'^\s*DONE\s+(.*)$')

PathRules = list  # list[tuple[re.Pattern[str], str, str]] (same shape as export_fg2's rules)


# ------------------------------------------------------------------------------------------------ path rules
def _path_regex(raw: str, tail: str = '') -> str:
    """Regex for an absolute path in any separator style (``\\``, ``\\\\`` JSON-escaped, ``/``, git-bash ``/e/``),
    optionally followed by ``tail`` (a regex), and not continuing into a longer path component."""
    parts = [p for p in re.split(r'[\\/]+', str(raw).strip().rstrip('\\/')) if p]
    if not parts:
        raise ValueError(f'empty path: {raw!r}')
    m = re.fullmatch(r'([A-Za-z]):', parts[0])
    head = f'(?:{m.group(1)}:|/{m.group(1)})' if m else re.escape(parts[0])
    body = ''.join(r'[\\/]+' + re.escape(p) for p in parts[1:])
    return head + body + tail + r'(?![A-Za-z0-9_-])'


def build_path_rules(*, fg3_study: Path, fg2_study: Path, fg1_study: Path, repo: Path = REPO) -> PathRules:
    """Ordered (regex, placeholder, raw) rules: study roots, then repo/worktrees, then the parent study root."""
    groups: list[tuple[str, list[str], list[str]]] = []  # (placeholder, literal paths, extra regexes)

    def _variants(p: Path | str) -> list[str]:
        out = [str(p)]
        try:
            out.append(str(Path(p).resolve()))
        except OSError:
            pass
        return out

    groups.append(('<STUDY>', _variants(fg3_study) + [r'E:\CSC2108Local\fg3-study'], []))
    groups.append(('<FG2_STUDY>', _variants(fg2_study) + [r'E:\CSC2108Local\fg2-study'], []))
    groups.append(('<FG1_STUDY>', _variants(fg1_study) + [r'E:\CSC2108Local\fg-study'], []))
    repo_paths = _variants(repo) + _variants(REPO)
    # the main checkout (Automated-Reasoning) and every sibling worktree (ar-fg3-run, ar-fg3-api, ...)
    repo_regexes = [_path_regex(r'E:\VS Code Projects\CSC2108Project',
                                r'(?:[\\/]+(?:ar-[A-Za-z0-9_.-]+|Automated-Reasoning))?')]
    if Path(repo).parent.name.lower() == 'csc2108project':
        repo_paths.append(str(Path(repo).parent))
    groups.append(('<REPO>', repo_paths, repo_regexes))
    root_paths = [r'E:\CSC2108Local']
    if Path(fg3_study).parent.name.lower() == 'csc2108local':
        root_paths.append(str(Path(fg3_study).parent))
    groups.append(('<STUDY_ROOT>', root_paths, []))

    rules: PathRules = []
    seen: set[str] = set()
    for placeholder, literals, regexes in groups:
        uniq = []
        for raw in literals:
            raw = str(raw).rstrip('\\/')
            key = raw.replace('\\', '/').lower()
            if len(raw) < 4 or key in seen:
                continue
            seen.add(key)
            uniq.append(raw)
        for rx in regexes:  # broader patterns (e.g. checkout + worktree name) before their literal prefixes
            rules.append((re.compile(rx, re.I), placeholder, rx))
        for raw in sorted(uniq, key=len, reverse=True):
            rules.append((re.compile(_path_regex(raw), re.I), placeholder, raw))
    return rules


# ------------------------------------------------------------------------------------------------ sanitizing
def _redact_ids(text: str) -> str:
    for rx, placeholder in ID_PATTERNS:
        text = rx.sub(placeholder, text)
    return text


def _strip(value: Any) -> Any:
    """Drop account-correlatable / identity keys recursively and redact provider ids inside strings."""
    if isinstance(value, dict):
        return {k: _strip(v) for k, v in value.items() if k not in DROP_KEYS}
    if isinstance(value, list):
        return [_strip(v) for v in value]
    if isinstance(value, str):
        return _redact_ids(value)
    return value


def _clean(value: Any, rules: PathRules) -> Any:
    return privacy.sanitize(_normalize_value(_strip(value), rules))


class Exporter:
    def __init__(self, out: Path, rules: PathRules):
        self.out, self.rules = out, rules
        self.files: list[Path] = []

    def json(self, rel: str, data: Any) -> Path:
        dst = self.out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        write_json(dst, _clean(data, self.rules))
        self.files.append(dst)
        return dst

    def copy_json(self, src: Path, rel: str) -> Path:
        return self.json(rel, json.loads(Path(src).read_text(encoding='utf-8-sig')))

    def text(self, rel: str, text: str) -> Path:
        dst = self.out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        clean = privacy.sanitize_text(_normalize_text(_redact_ids(text), self.rules))
        dst.write_text(clean, encoding='utf-8', newline='\n')
        self.files.append(dst)
        return dst

    def copy_text(self, src: Path, rel: str) -> Path:
        return self.text(rel, read_text_any(src))


def read_text_any(path: Path) -> str:
    """UTF-8 (with or without BOM); some PowerShell-written reports are cp1252."""
    data = Path(path).read_bytes()
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('cp1252', errors='replace')


# ------------------------------------------------------------------------------------------------ per-run compaction
def _compact_response(resp: Any) -> Any:
    if not isinstance(resp, dict):
        return resp
    return {k: v for k, v in resp.items() if k not in ('text', 'raw', 'content', 'choices', 'id')}


def _compact_intervention(iv: Any) -> Any:
    if not isinstance(iv, dict):
        return iv
    out = {k: v for k, v in iv.items() if k not in ('packet', 'observations', 'response')}
    if isinstance(iv.get('response'), dict):
        out['response'] = _compact_response(iv['response'])
    if isinstance(iv.get('packet'), dict):
        out['packet_messages_sha256'] = iv['packet'].get('messages_sha256')
    return out


def compact_g(g: dict) -> dict:
    """G3 / G2 run block without packets, observations or response text."""
    out = _compact_intervention(g)
    if isinstance(g.get('interventions'), list):
        out['interventions'] = [_compact_intervention(iv) for iv in g['interventions']]
    if isinstance(g.get('observations'), list):
        out['n_observations'] = len(g['observations'])
    return out


def compact_f3(f3: dict) -> dict:
    """F3 run block: labels, verdicts, costs, cache hits, rechecks and rollback; no witnesses or observations."""
    skip = {'observations', 'spec_telemetry', 'gate', 'skipped_public_passes', 'packet', 'reply', 'witness'}
    out = {k: v for k, v in f3.items() if k not in skip}
    tel = f3.get('spec_telemetry')
    if isinstance(tel, dict):
        t = {k: v for k, v in tel.items() if k not in ('usage', 'bank_path', 'admitted_properties',
                                                         'quarantined_properties')}
        t['requests'] = len(tel.get('usage') or [])
        for key in ('admitted_properties', 'quarantined_properties'):
            vals = tel.get(key)
            if isinstance(vals, list):
                t[key] = [v if isinstance(v, str) else (v.get('id') if isinstance(v, dict) else None) for v in vals]
        out['spec_telemetry'] = t
    gate = f3.get('gate')
    if isinstance(gate, dict):
        gg = {k: v for k, v in gate.items() if k != 'witness'}
        w = gate.get('witness')
        if isinstance(w, dict):
            gg['witness'] = {'kind': w.get('kind'), 'input_chars': w.get('input_chars'),
                             'has_expected': w.get('has_expected'), 'n_violations': len(w.get('violations') or [])}
        out['gate'] = gg
    out['n_skipped_public_passes'] = len(f3.get('skipped_public_passes') or [])
    out['n_observations'] = len(f3.get('observations') or [])
    return out


def compact_coder(coder: dict) -> dict:
    out = {k: v for k, v in coder.items() if k not in ('calls', 'cache_dir')}
    calls = coder.get('calls')
    if isinstance(calls, list):
        out['calls'] = [{k: c.get(k) for k in ('turn', 'utc', 'cache_hit', 'messages_sha256', 'ledger_index',
                                                'finish_reason', 'usage', 'latency_seconds', 'cost_usd',
                                                'cost_usd_historical', 'state', 'error') if k in c}
                        for c in calls if isinstance(c, dict)]
    return out


def usage_summary(usage: Any) -> dict | None:
    if not isinstance(usage, dict):
        return None
    out = {}
    for lane in ('coding', 'guidance'):
        rows = [u for u in usage.get(lane) or [] if isinstance(u, dict)]
        out[lane] = {
            'calls': len(rows),
            'prompt_tokens': sum(int(u.get('prompt_tokens') or 0) for u in rows),
            'completion_tokens': sum(int(u.get('completion_tokens') or 0) for u in rows),
            'cost_usd': round(sum(float(u.get('cost_usd') or 0.0) for u in rows), 6),
            'cache_hits': sum(1 for u in rows if u.get('cache_hit')),
        }
    return out


def compact_source(src: Any) -> Any:
    """Runner provenance with the per-file hash map collapsed to one digest (+ file count)."""
    if not isinstance(src, dict):
        return src
    out = {k: v for k, v in src.items() if not isinstance(v, dict)}
    for k, v in src.items():
        if isinstance(v, dict):
            out[f'{k}_digest'] = sha256_text(json.dumps(v, sort_keys=True, ensure_ascii=False))
            out[f'{k}_files'] = len(v)
    return out


def compact_run(rec: dict, ev: dict | None) -> dict:
    out: dict[str, Any] = {k: rec.get(k) for k in RESULT_KEYS if k in rec}
    if 'source' in out:
        out['source'] = compact_source(out['source'])
    inf = rec.get('inference')
    if isinstance(inf, dict):
        out['inference'] = {k: inf.get(k) for k in INFERENCE_KEYS if k in inf}
    out['usage_summary'] = usage_summary(rec.get('usage'))
    if isinstance(rec.get('g'), dict):
        out['g'] = compact_g(rec['g'])
    if isinstance(rec.get('f3'), dict):
        out['f3'] = compact_f3(rec['f3'])
    if isinstance(rec.get('coder'), dict):
        out['coder'] = compact_coder(rec['coder'])
    out['hidden'] = {k: ev.get(k) for k in HIDDEN_KEYS} if ev else None
    return out


# ------------------------------------------------------------------------------------------------ per-run review payloads
def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def _slot_dirs(base: Path) -> list[tuple[Any, Path]]:
    out = [(1, base)] if base.is_dir() else []
    if base.is_dir():
        for rev in sorted(base.glob('rev*')):
            if rev.is_dir():
                out.append((rev.name, rev))
    return out


def g_messages(run_dir: Path, sub: str) -> list[dict]:
    """G3 (``g3/``) or G2 (``g2/``) slots: packet (incl. user message), raw response, body, delivered message."""
    msgs = []
    for slot, d in _slot_dirs(run_dir / sub):
        main = d / f'{sub}.json'
        if not main.is_file():
            continue
        gd = _read(main)
        entry = gd.get('entry') or {}
        packet = _read(d / 'packet.json') if (d / 'packet.json').is_file() else gd.get('packet')
        prov = None
        if (d / 'provider' / 'response.json').is_file():
            pr = _read(d / 'provider' / 'response.json')
            ch = (pr.get('choices') or [{}])[0] if isinstance(pr, dict) else {}
            prov = {'model': pr.get('model'), 'finish_reason': ch.get('finish_reason'), 'usage': pr.get('usage'),
                    'service_tier': pr.get('service_tier')} if isinstance(pr, dict) else None
        msgs.append({
            'slot': slot,
            'packet': packet,
            'delivered_message': gd.get('delivered_message'),
            'body': gd.get('body'),
            'raw': gd.get('raw'),
            'entry': _compact_intervention(entry) if entry else None,
            'provider_response': prov,
        })
    return msgs


def f3_messages(run_dir: Path) -> dict | None:
    d = run_dir / 'f3'
    if not d.is_dir():
        return None
    out: dict[str, Any] = {}
    for p in sorted(d.glob('gate_*.json')):
        out[p.stem] = _read(p)
    for p in sorted(d.glob('packet_*.json')):
        out[p.stem] = _read(p)
    for p in sorted(d.glob('review_*.json')):
        out[p.stem] = _read(p)
    return out or None


# ------------------------------------------------------------------------------------------------ logs
def done_lines(log: Path) -> list[dict]:
    """``[i/N] RUN <run_id>`` lines paired with their ``DONE ...`` line; everything else is dropped."""
    out: list[dict] = []
    cur: dict | None = None
    for line in read_text_any(log).splitlines():
        m = RUN_LINE_RE.match(line.strip())
        if m:
            cur = {'index': int(m.group(1)), 'total': int(m.group(2)), 'run_id': m.group(3), 'done': None}
            out.append(cur)
            continue
        d = DONE_LINE_RE.match(line)
        if d:
            if cur is not None and cur['done'] is None:
                cur['done'] = d.group(1).strip()
            else:
                out.append({'index': None, 'total': None, 'run_id': None, 'done': d.group(1).strip()})
    return out


def batch_logs(ops: Path, batch: str) -> list[Path]:
    rx = re.compile(r'(?:batch|bench)-' + re.escape(batch) + r'(?:\.[A-Za-z0-9_.-]+)?\.log', re.I)
    return sorted(p for p in ops.glob('*.log') if rx.fullmatch(p.name)) if ops.is_dir() else []


# ------------------------------------------------------------------------------------------------ verification
def _scan_strings(value: Any, rx: re.Pattern[str], hits: list[str]) -> None:
    if isinstance(value, str):
        hits.extend(m.group(0) for m in rx.finditer(value))
    elif isinstance(value, list):
        for v in value:
            _scan_strings(v, rx, hits)
    elif isinstance(value, dict):
        for k, v in value.items():
            _scan_strings(k, rx, hits)
            _scan_strings(v, rx, hits)


def file_findings(path: Path, rules: PathRules) -> list[tuple[str, str]]:
    """Privacy, unnormalized-path, drive-path and provider-id findings for one exported file."""
    text = path.read_text(encoding='utf-8')
    hits: list[tuple[str, str]] = list(privacy.scan(text)) + _scan_unnormalized_paths(text, rules)
    for rx, placeholder in ID_PATTERNS:
        hits += [('provider_id', m.group(0)[:12] + '...') for m in rx.finditer(text)]
    hits += [('posix_drive_path', m.group(0)) for m in POSIX_DRIVE_RE.finditer(text)]
    drive: list[str] = []
    if path.suffix.lower() == '.json':
        parsed = json.loads(text)
        _scan_strings(parsed, DRIVE_PATH_RE, drive)
        bad = _contains_any_key(parsed, FORBIDDEN_JSON_KEYS)
        if bad:
            hits.append(('forbidden_key', bad))
    else:
        drive = [m.group(0) for m in DRIVE_PATH_RE.finditer(text)]
    hits += [('drive_path', d) for d in drive]
    return hits


def _contains_any_key(obj: Any, keys: tuple[str, ...]) -> str | None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys:
                return k
            found = _contains_any_key(v, keys)
            if found:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _contains_any_key(v, keys)
            if found:
                return found
    return None


def forbidden_name(path: Path) -> bool:
    name = path.name.lower()
    return name in FORBIDDEN_FILENAMES or name.endswith(FORBIDDEN_SUFFIXES)


def verify_exports(files: list[Path], *, rules: PathRules, scan_docs: bool = True,
                   docs_dir: Path | None = None) -> dict:
    """Fail loudly (RuntimeError) on any forbidden artifact or finding; return docs path notes."""
    leaks = []
    for p in files:
        if forbidden_name(p):
            raise RuntimeError(f'Refusing export of forbidden artifact: {p}')
        hits = file_findings(p, rules)
        if hits:
            leaks.append({'file': str(p), 'hits': hits[:5]})
    docs_notes: dict[str, list[str]] = {}
    if scan_docs:
        ddir = docs_dir if docs_dir is not None else REPO / 'fg' / 'docs' / 'fg3'
        if ddir.is_dir():
            for doc in sorted(list(ddir.rglob('*.md')) + list(ddir.rglob('*.json'))):
                text = doc.read_text(encoding='utf-8')
                hits = list(privacy.scan(text))
                hits += [('provider_id', m.group(0)[:12] + '...') for rx, _ in ID_PATTERNS for m in rx.finditer(text)]
                if hits:
                    leaks.append({'file': str(doc), 'hits': hits[:5]})
                # Committed docs intentionally name the study / runner locations: reported, not fatal.
                # FG3 final audit: record only the placeholder classes, never the absolute paths themselves
                raw = [repl for pat, repl, _ in rules if pat.search(text)]
                if raw:
                    docs_notes[str(doc.relative_to(ddir)).replace('\\', '/')] = sorted(set(map(str, raw)))[:10]
    if leaks:
        raise RuntimeError(f'Privacy / path-leak scan failed on {len(leaks)} file(s): {leaks[:5]}')
    return docs_notes


# ------------------------------------------------------------------------------------------------ export
def _check_out_dir(out: Path, studies: list[Path]) -> None:
    o = out.resolve()
    for s in studies:
        try:
            sr = Path(s).resolve()
        except OSError:
            continue
        if o == sr or o.is_relative_to(sr):
            raise ValueError(f'Refusing to write the export inside a study root: {out}')
    if o.is_relative_to(Path(r'E:\CSC2108Local')):
        raise ValueError(f'Refusing to write the export under the local study root: {out}')


def _clear_previous(out: Path) -> None:
    """Remove files listed by a previous FG3 export manifest so a re-export leaves no stale files."""
    mf = out / 'MANIFEST.json'
    if not mf.is_file():
        return
    try:
        old = json.loads(mf.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return
    if old.get('schema') != SCHEMA:
        return
    root = out.resolve()
    for rel in old.get('files') or {}:
        p = (out / rel).resolve()
        if p.is_relative_to(root) and p.is_file():
            p.unlink()


def discover_batches(fg3_study: Path) -> list[str]:
    runs = fg3_study / 'runs'
    if not runs.is_dir():
        return []
    return [p.name for p in sorted(runs.iterdir())
            if p.is_dir() and not p.name.startswith(('.', 'fg-int-')) and any(p.glob('*/result.json'))]


def export_all(
    *,
    batches: list[str] | tuple[str, ...] | None = None,
    fg3_study: Path | None = None,
    fg2_study: Path | None = None,
    fg1_study: Path | None = None,
    out_dir: Path | None = None,
    scan_docs: bool = True,
    docs_dir: Path | None = None,
) -> dict:
    s3 = Path(fg3_study) if fg3_study is not None else analyze_fg3.FG3_STUDY
    s2 = Path(fg2_study) if fg2_study is not None else analyze_fg3.FG2_STUDY
    s1 = Path(fg1_study) if fg1_study is not None else analyze_fg3.FG1_STUDY
    out = Path(out_dir) if out_dir is not None else DEFAULT_OUT
    if not s3.is_dir():
        raise FileNotFoundError(f'FG3 study root not found: {s3}')
    _check_out_dir(out, [s3, s2, s1])
    batch_list = list(batches) if batches is not None else discover_batches(s3)
    for b in batch_list:
        if not BATCH_NAME_RE.fullmatch(b):
            raise ValueError(f'invalid batch name: {b!r}')
    out.mkdir(parents=True, exist_ok=True)
    _clear_previous(out)

    rules = build_path_rules(fg3_study=s3, fg2_study=s2, fg1_study=s1)
    ex = Exporter(out, rules)
    present, missing, unreadable = [], [], []
    inventory: dict[str, Any] = {}

    # ---- runs and per-run review payloads
    for batch in batch_list:
        bdir = s3 / 'runs' / batch
        if not bdir.is_dir():
            missing.append(batch)
            inventory[batch] = {'missing': True}
            continue
        present.append(batch)
        inventory[batch] = analyze_fg3.batch_inventory(bdir)
        for rp in sorted(bdir.glob('*/result.json')):
            run_dir = rp.parent
            if '.incomplete-' in run_dir.name:
                continue
            try:
                rec = _read(rp)
                run_id = rec['run_id']
                if not BATCH_NAME_RE.fullmatch(str(run_id)):
                    raise ValueError(f'unexpected run id {run_id!r}')
                ev_path = bdir / 'eval' / f'{run_id}.json'
                ev = _read(ev_path) if ev_path.is_file() else None
                ex.json(f'runs/{batch}/{run_id}.json', compact_run(rec, ev))
                for sub, dst in (('g3', 'g3_messages'), ('g2', 'g2_messages')):
                    msgs = g_messages(run_dir, sub)
                    if msgs:
                        ex.json(f'{dst}/{batch}/{run_id}.json', msgs[0] if len(msgs) == 1 else {'slots': msgs})
                fm = f3_messages(run_dir)
                if fm:
                    ex.json(f'f3_messages/{batch}/{run_id}.json', fm)
            except (OSError, ValueError, KeyError, TypeError) as exc:  # half-written runs must not kill the export
                unreadable.append(f'{batch}/{run_dir.name}: {type(exc).__name__}: {exc}')
        prov = bdir / 'bench-provenance.json'
        if prov.is_file():
            ex.copy_json(prov, f'runs/{batch}/_bench-provenance.json')
    ex.json('batches.json', {'schema': 'csc2108-fg3-batches-v1', 'requested': batch_list, 'present': present,
                             'missing': missing, 'inventory': inventory, 'unreadable_runs': unreadable})

    # ---- frontier caches
    for src_root, dst in ((s3 / 'artifacts' / 'g3', 'g3_artifacts'), (s3 / 'artifacts' / 'g2', 'g2_artifacts'),
                          (s3 / 'f3' / 'artifacts' / 'review', 'f3_artifacts/review')):
        if src_root.is_dir():
            for src in sorted(src_root.glob('*/*.json')):
                ex.copy_json(src, f'{dst}/{src.parent.name}/{src.name}')

    # ---- statement-only F3 spec bundles (never compiled banks)
    bundles = s3 / 'f3' / 'specs' / 'bundles'
    if bundles.is_dir():
        for src in sorted(bundles.glob('*.json')):
            if not src.name.endswith('.bank.json'):
                ex.copy_json(src, f'f3_spec_bundles/{src.name}')

    # ---- pilot plan-v1 artifacts
    pp = s3 / 'guidance' / 'pilot-plans-fg3'
    if pp.is_dir():
        for src in sorted(pp.glob('*.plan-v1.api.json')):
            ex.copy_json(src, f'pilot_plans/{src.name}')

    # ---- plans / states / holdout / cohort
    plans = s3 / 'plans'
    if plans.is_dir():
        for src in sorted(plans.glob('*.json')):
            ex.copy_json(src, f'plans/{src.name}')
    if (s3 / 'f3' / 'states-dev.json').is_file():
        ex.copy_json(s3 / 'f3' / 'states-dev.json', 'plans/f3/states-dev.json')

    # ---- offline and study reports
    for off in sorted((s3 / 'f3').glob('offline-*')) if (s3 / 'f3').is_dir() else []:
        for name in ('f3_offline.md', 'f3_offline.json'):
            if (off / name).is_file():
                (ex.copy_json if name.endswith('.json') else ex.copy_text)(off / name, f'reports/f3/{off.name}/{name}')
    if (s3 / 'g3').is_dir():
        for src in sorted((s3 / 'g3').glob('defer-sim-*')):
            if src.suffix in ('.md', '.json'):
                (ex.copy_json if src.suffix == '.json' else ex.copy_text)(src, f'reports/g3/{src.name}')
    if (s3 / 'reports').is_dir():
        for src in sorted((s3 / 'reports').iterdir()):
            if src.is_file() and src.suffix in ('.md', '.json'):
                (ex.copy_json if src.suffix == '.json' else ex.copy_text)(src, f'reports/{src.name}')

    # ---- ledger
    ledger = s3 / 'api-ledger-fg3.json'
    if ledger.is_file():
        data = _read(ledger)
        rows = [{k: r.get(k) for k in LEDGER_ROW_KEYS if k in r}
                for r in data.get('requests') or [] if isinstance(r, dict)]
        ex.json('api-ledger-fg3.sanitized.json', {k: data.get(k) for k in LEDGER_META_KEYS if k in data}
                | {'requests': rows, 'n_requests': len(rows),
                   'sanitization': 'allowlisted rows; request ids and request body digests removed'})

    # ---- ops logs: chains.log and RUN/DONE lines only
    ops = s3 / 'ops-logs'
    if (ops / 'chains.log').is_file():
        ex.copy_text(ops / 'chains.log', 'ops_logs/chains.log')
    done: dict[str, list[dict]] = {}
    for batch in batch_list:
        for log in batch_logs(ops, batch):
            done[log.name] = [x for x in done_lines(log) if x.get('done') or x.get('run_id')]
    ex.json('ops_logs/batch_done_lines.json', {'schema': 'csc2108-fg3-done-lines-v1', 'logs': done})

    docs_notes = verify_exports(ex.files, rules=rules, scan_docs=scan_docs, docs_dir=docs_dir)

    rel_files = sorted({str(p.relative_to(out)).replace('\\', '/') for p in ex.files})
    counts: dict[str, int] = {}
    for rel in rel_files:
        cat = rel.split('/', 1)[0] if '/' in rel else '(root)'
        counts[cat] = counts.get(cat, 0) + 1
    listed = set(rel_files) | {'MANIFEST.json'}
    unlisted = sorted(str(p.relative_to(out)).replace('\\', '/') for p in out.rglob('*')
                      if p.is_file() and str(p.relative_to(out)).replace('\\', '/') not in listed)
    manifest = {
        'schema': SCHEMA,
        'created_utc': utc_now(),
        'batches': batch_list,
        'batches_present': present,
        'batches_missing': missing,
        'unreadable_runs': unreadable,
        'export_policy': EXPORT_POLICY_NOTE,
        'excluded_categories': list(EXCLUDED_CATEGORIES),
        'included_derived_payloads': list(INCLUDED_DERIVED_PAYLOADS),
        'path_placeholders': PATH_PLACEHOLDERS,
        'counts': counts,
        'docs_path_mentions': docs_notes,
        'unlisted_files': unlisted,
        'files': {rel: sha256_file(out / rel) for rel in rel_files},
    }
    write_json(out / 'MANIFEST.json', manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Export sanitized FG3 evidence and write MANIFEST.json.')
    parser.add_argument('--batches', nargs='*', default=None,
                        help='Batch names under fg3-study/runs (default: all with results); missing ones are tolerated.')
    parser.add_argument('--out', default=None, help=f'Output directory (default: {DEFAULT_OUT}).')
    parser.add_argument('--fg3-study', default=None, help='Override FG3 study root.')
    parser.add_argument('--fg2-study', default=None, help='Override FG2 study root (path normalization only).')
    parser.add_argument('--fg1-study', default=None, help='Override FG1 study root (path normalization only).')
    parser.add_argument('--no-scan-docs', action='store_true', help='Skip scanning repo fg/docs/fg3.')
    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else DEFAULT_OUT
    manifest = export_all(
        batches=args.batches,
        fg3_study=Path(args.fg3_study) if args.fg3_study else None,
        fg2_study=Path(args.fg2_study) if args.fg2_study else None,
        fg1_study=Path(args.fg1_study) if args.fg1_study else None,
        out_dir=out,
        scan_docs=not args.no_scan_docs,
    )
    print(f"{len(manifest['files'])} files exported to {out}")
    print(f"batches present={manifest['batches_present']} missing={manifest['batches_missing']}")
    print('counts: ' + ', '.join(f'{k}={v}' for k, v in sorted(manifest['counts'].items())))
    if manifest['unreadable_runs']:
        print(f"unreadable runs ({len(manifest['unreadable_runs'])}): {manifest['unreadable_runs'][:5]}")
    if manifest['unlisted_files']:
        print(f"WARNING unlisted files in output dir: {manifest['unlisted_files'][:10]}")
    if manifest['docs_path_mentions']:
        print(f"note: fg/docs/fg3 names study paths in {len(manifest['docs_path_mentions'])} file(s) (not exported)")
    return 0


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    raise SystemExit(main())
