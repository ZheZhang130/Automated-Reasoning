"""Fail-closed paid-API ledger for the F/G study (hard caps: 40 requests, $10 conservative reservation).

Fixes the 2026-11-26 Codex audit findings on the enhanced_de v2 guard:

* the ceiling check runs under the SAME exclusive lock as the reservation (no check-then-reserve race);
* a missing ledger is never replaced by the frozen 2000/$100 defaults: ``_load`` raises instead;
* ``max_requests``/``max_usd`` must be finite, positive and within the study hard caps (NaN, bool, inf rejected);
* only one canonical ledger path is accepted for paid calls (tests may pass ``allow_noncanonical=True`` with a
  fake transport, which never sends anything);
* the input-token bound uses ~2 characters/token (more conservative than the official ~3) and every reservation,
  including failed or incomplete requests, stays counted against both ceilings.
"""
import json
import math
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from guided_agent import providers
from guided_agent.common import read_json, sha256_text, utc_now, write_json

# Ledger profiles. 'fg' is the closed overnight ledger (40 requests / $10, exhausted). 'fg2' is the follow-up
# plan-augmentation session (user-approved 2026-12-02: more API credits allowed, "just don't go crazy"):
# 150 requests / $15 conservative, raised to 250 / $25 (user-approved 2026-12-02 ~13:40). Select with CSC2108_LEDGER_PROFILE (default 'fg', so old paths are unchanged).
PROFILES = {
    'fg': (40, 10.0, Path(r'E:\CSC2108Local\fg-study\api-ledger-fg.json')),
    'fg2': (250, 25.0, Path(r'E:\CSC2108Local\fg2-study\api-ledger-fg2.json')),
}
# --- FG3 bench profiles ---
# PROPOSED hard caps (ceilings, not spend), added by the benchmark agent; they take effect only if no other FG3 block
# defines the same name, and paid launches stay gated by the orchestrator's BUDGET_APPROVED marker (preflight).
# 'fg3' = dev screens + 13-task pilot (A/B/C/F/G live); 'fg3-bench' = the 60-task x 3-seed benchmark
# (estimates: fg/docs/fg3/04_BENCHMARK_PROTOCOL.md section 9). Raising a cap is a reviewed code change.
# 'fg3' cap approved by the user 2026-12-08 ~23:40 EST (AskUserQuestion: "550 req / $45 conservative"; the user added:
# mock during development where possible, spend paid calls when confident and fully testing the conditions).
PROFILES['fg3'] = (550, 45.0, Path(r'E:\CSC2108Local\fg3-study\api-ledger-fg3.json'))
# 'fg3-bench' is a PROPOSAL for tomorrow's benchmark; its ledger must not be created before user approval.
PROFILES.setdefault('fg3-bench', (2000, 150.0, Path(r'E:\CSC2108Local\fg3-bench-study\api-ledger-fg3-bench.json')))
# Historical F/G only. Cover 480 primary calls and up to two infrastructure reruns per cell.
# The ledger pre-reserves from UTF-8 bytes (at most 4 per input char), prompt framing, and 8,000 output tokens.
PROFILES['fg3-historical'] = (1600, 5000.0, Path(
    r'E:\CSC2108Local\fg3-historical-bench-study\api-ledger-fg3-historical.json'))
# --- end FG3 bench profiles ---
PROFILE = os.environ.get('CSC2108_LEDGER_PROFILE', 'fg')
if PROFILE not in PROFILES:
    raise RuntimeError(f'Unknown CSC2108_LEDGER_PROFILE={PROFILE!r}')
HARD_MAX_REQUESTS, HARD_MAX_USD, CANONICAL_LEDGER = PROFILES[PROFILE]
MAX_INPUT_CHARS = 60000
B_MAX_INPUT_CHARS = 240000  # A/B arms: ~ official budget.WORST_INPUT_TOKENS['coder'] (30k tokens) at >= 4 chars/token
PINNED_API_MODEL = 'gpt-6.2-sol'
MAX_COMPLETION_TOKENS = 8000
SCHEMA = 'csc2108-fg-ledger-v1'


class LedgerRefusal(RuntimeError):
    """Raised before anything is sent; the request is not recorded."""


def init_ledger(path, *, max_requests=HARD_MAX_REQUESTS, max_usd=HARD_MAX_USD, note=''):
    path = Path(path)
    _check_caps(max_requests, max_usd)
    if path.exists():
        raise FileExistsError(f'Ledger already exists: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, {'schema': SCHEMA, 'max_requests': int(max_requests), 'max_usd': float(max_usd),
                      'price_standard_per_1m': dict(providers.PRICE_STANDARD),
                      'price_conservative_per_1m': dict(providers.PRICE_CONSERVATIVE),
                      'requests': [], 'metadata_calls': [], 'created_utc': utc_now(),
                      'note': note or f'CSC2108 F/G ledger (profile {PROFILE})'})
    return path


def _check_caps(max_requests, max_usd):
    if (not isinstance(max_requests, int) or isinstance(max_requests, bool) or max_requests <= 0
            or max_requests > HARD_MAX_REQUESTS):
        raise LedgerRefusal(f'max_requests={max_requests!r} outside (0, {HARD_MAX_REQUESTS}]')
    if (not isinstance(max_usd, (int, float)) or isinstance(max_usd, bool) or not math.isfinite(max_usd)
            or max_usd <= 0 or max_usd > HARD_MAX_USD):
        raise LedgerRefusal(f'max_usd={max_usd!r} outside (0, {HARD_MAX_USD}]')


class FGLedger(providers.Ledger):
    """Write-ahead ledger whose ceilings are validated under the reservation lock."""

    def __init__(self, path, *, allow_noncanonical=False):
        path = Path(path)
        if not allow_noncanonical and path.resolve() != CANONICAL_LEDGER.resolve():
            raise LedgerRefusal(f'Only the canonical F/G ledger may be used for paid calls: {CANONICAL_LEDGER}')
        super().__init__(path)

    def _locked(self):
        """Like the official lock, but a refusal while loading releases the lock (the official one would leak it)."""
        ledger = self

        class _Lock:
            def __enter__(self):
                lock = ledger.path.with_name(ledger.path.name + '.lock')
                lock.parent.mkdir(parents=True, exist_ok=True)
                deadline = time.monotonic() + ledger.LOCK_TIMEOUT
                while True:
                    try:
                        self.fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                        self.lock = lock
                        break
                    except (FileExistsError, PermissionError):
                        if time.monotonic() > deadline:
                            raise LedgerRefusal(f'ledger lock {lock} held for over {ledger.LOCK_TIMEOUT} s')
                        time.sleep(0.05)
                try:
                    ledger.data = ledger._load()
                except BaseException:
                    self.__exit__(None, None, None)
                    raise
                return ledger

            def __exit__(self, *exc):
                os.close(self.fd)
                os.unlink(self.lock)
                return False

        return _Lock()

    def _load(self):
        if not self.path.is_file():
            raise LedgerRefusal(f'F/G ledger missing at {self.path}; refusing (no default ceilings)')
        data = read_json(self.path)
        if data.get('schema') != SCHEMA:
            raise LedgerRefusal('Not an F/G ledger (schema mismatch)')
        _check_caps(data.get('max_requests'), data.get('max_usd'))
        return data

    def spent_conservative(self):
        """Every row is validated; malformed usage falls back to the row's bound, a malformed bound refuses."""
        def count(v):
            return isinstance(v, int) and not isinstance(v, bool) and v >= 0

        total = 0.0
        for item in self.data['requests']:
            bound = item.get('bound_usd_conservative') if isinstance(item, dict) else None
            if (not isinstance(bound, (int, float)) or isinstance(bound, bool) or not math.isfinite(bound)
                    or bound <= 0):
                raise LedgerRefusal('corrupt ledger row (conservative bound); refusing')
            usage = item.get('usage') or {}
            # Only a completed row's reported usage replaces its bound (2026-12-02 Codex pre-audit): pending, failed
            # or unknown rows keep the full pre-request bound even if they carry partial usage.
            if (item.get('state') == 'completed' and isinstance(usage, dict) and count(usage.get('prompt_tokens'))
                    and count(usage.get('completion_tokens'))):
                charged = (usage['prompt_tokens'] * providers.PRICE_CONSERVATIVE['input']
                           + usage['completion_tokens'] * providers.PRICE_CONSERVATIVE['output']) / 1e6
                total += max(charged, 0.0)
            else:  # pending, failed, unknown or malformed usage: the full pre-request bound stays charged
                total += float(bound)
        if not math.isfinite(total):
            raise LedgerRefusal('non-finite spend; refusing')
        return total

    def reserve(self, entry):
        bound = entry.get('bound_usd_conservative')
        if not isinstance(bound, (int, float)) or not math.isfinite(bound) or bound <= 0:
            raise LedgerRefusal('reservation needs a finite positive conservative bound')
        with self._locked():  # _load (inside the lock) re-validates the file and its caps
            max_requests = min(self.data['max_requests'], HARD_MAX_REQUESTS)
            max_usd = min(self.data['max_usd'], HARD_MAX_USD)
            if len(self.data['requests']) >= max_requests:
                raise LedgerRefusal(f'request ceiling reached ({max_requests}); no further paid calls')
            if self.spent_conservative() + bound > max_usd:
                raise LedgerRefusal('conservative spending bound would exceed the ceiling')
            self.data['requests'].append(dict(entry) | {'state': 'pending'})
            write_json(self.path, self.data)
            return len(self.data['requests']) - 1

    def summary(self):
        with self._locked():
            reqs = self.data['requests']
            std = sum(r.get('cost_usd_standard') or 0.0 for r in reqs)
            return {'requests': len(reqs), 'states': {s: sum(r.get('state') == s for r in reqs)
                                                      for s in sorted({r.get('state') for r in reqs})},
                    'standard_usd': round(std, 5), 'conservative_usd': round(self.spent_conservative(), 5),
                    'max_requests': self.data['max_requests'], 'max_usd': self.data['max_usd']}


def _transport(request, timeout):  # replaced in tests; the only network call in this module
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response), response.headers.get('x-request-id'), response.status


def api_chat(*, messages, entry, ledger_path=CANONICAL_LEDGER, max_completion_tokens=6000, effort='medium',
             timeout=300, allow_noncanonical=False, transport=None, max_input_chars=None):
    """One reserved, ledgered chat completion. No retries and no fallback; failures stay counted.

    ``max_input_chars`` (A/B arms): condition B sends the whole agent transcript each turn, as official B did, so it
    may raise the input cap up to ``B_MAX_INPUT_CHARS``; the conservative bound still prices every input byte."""
    if not isinstance(max_completion_tokens, int) or not 0 < max_completion_tokens <= MAX_COMPLETION_TOKENS:
        raise LedgerRefusal(f'max_completion_tokens must be in (0, {MAX_COMPLETION_TOKENS}]')
    cap = MAX_INPUT_CHARS if max_input_chars is None else max_input_chars
    if (not isinstance(cap, int) or isinstance(cap, bool) or not 0 < cap <= B_MAX_INPUT_CHARS):
        raise LedgerRefusal(f'max_input_chars must be in (0, {B_MAX_INPUT_CHARS}]')
    characters = sum(len(m.get('content') or '') for m in messages)
    if characters > cap:
        raise LedgerRefusal(f'input {characters} characters exceeds cap {cap}')
    if transport is None and allow_noncanonical:
        raise LedgerRefusal('non-canonical ledgers are for tests with a fake transport only')
    ledger = FGLedger(ledger_path, allow_noncanonical=allow_noncanonical)
    config, model, api_model = providers.api_config() if transport is None else ({}, 'test', 'test-model')
    if transport is None and api_model != PINNED_API_MODEL:
        raise LedgerRefusal(f'configured model {api_model!r} is not the pinned {PINNED_API_MODEL!r}')
    body = {'model': api_model, 'messages': messages, 'max_completion_tokens': max_completion_tokens,
            'reasoning_effort': effort}
    # Upper bound (2026-12-02 Codex pre-audit): a BPE token covers at least one UTF-8 byte, so prompt tokens <= bytes,
    # plus a generous per-message template overhead; the bound is rounded UP. The configured model must be the pinned
    # one, so the conservative rate applies to what is billed.
    estimated_input = sum(len((m.get('content') or '').encode('utf-8')) for m in messages) + 64 * len(messages) + 64
    bound = math.ceil((estimated_input * providers.PRICE_CONSERVATIVE['input']
                       + max_completion_tokens * providers.PRICE_CONSERVATIVE['output']) / 1e6 * 1e5) / 1e5
    index = ledger.reserve(dict(entry) | {
        'configured_model': model, 'api_model': api_model, 'reasoning_effort': effort,
        'max_completion_tokens': max_completion_tokens, 'estimated_input_tokens': estimated_input,
        'bound_usd_conservative': round(bound, 5), 'reserved_utc': utc_now(),
        'request_body_sha256': sha256_text(json.dumps(body, sort_keys=True))})
    started_utc, started = utc_now(), time.monotonic()
    try:
        if transport is None:
            request = urllib.request.Request(
                'https://api.openai.com/v1/chat/completions', data=json.dumps(body).encode(),
                headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + config['OPENAI_API_KEY']})
            del config
            payload, request_id, status = _transport(request, timeout)
        else:
            payload, request_id, status = transport(body, timeout)
    except urllib.error.HTTPError as error:
        detail = error.read()[:4000].decode('utf-8', 'replace')
        ledger.finish(index, state='http_error', http_status=error.code, error=detail,
                      latency_seconds=round(time.monotonic() - started, 2))
        raise providers.ApiRequestError(f'API HTTP {error.code}: {detail[:300]}') from None
    except Exception as error:
        ledger.finish(index, state='transport_error', error=f'{type(error).__name__}: {error}',
                      latency_seconds=round(time.monotonic() - started, 2))
        raise providers.ApiRequestError(f'API transport error: {type(error).__name__}: {error}') from None
    latency = time.monotonic() - started
    usage = payload.get('usage') or {}
    choice = payload['choices'][0]
    text = (choice['message'].get('content') or '').strip() + '\n'
    cost = None
    if usage.get('prompt_tokens') is not None and usage.get('completion_tokens') is not None:
        cost = (usage['prompt_tokens'] * providers.PRICE_STANDARD['input']
                + usage['completion_tokens'] * providers.PRICE_STANDARD['output']) / 1e6
    ledger.finish(index, state='completed', http_status=status, request_id=request_id,
                  observed_model=payload.get('model'), finish_reason=choice.get('finish_reason'), usage=usage,
                  latency_seconds=round(latency, 2), cost_usd_standard=None if cost is None else round(cost, 6),
                  completed_utc=utc_now())
    return {'payload': payload, 'text': text, 'finish_reason': choice.get('finish_reason'), 'usage': usage,
            'latency_seconds': round(latency, 2), 'cost_usd': cost, 'request_id': request_id, 'ledger_index': index,
            'api_model': api_model, 'configured_model': model, 'started_utc': started_utc}


def ledger_summary(path=CANONICAL_LEDGER):
    return FGLedger(path, allow_noncanonical=Path(path).resolve() != CANONICAL_LEDGER.resolve()).summary()


def _main():  # python -m fg.ledger_fg init|summary
    import sys
    if sys.argv[1:2] == ['init']:
        print(init_ledger(CANONICAL_LEDGER))
    else:
        print(json.dumps(ledger_summary(), indent=1))


if __name__ == '__main__':
    os.environ.setdefault('PYTHONUTF8', '1')
    _main()
