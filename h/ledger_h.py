"""The H1 write-ahead ledger and response cache.

Shares the frozen provider lock, atomic writes and F/G price tables. Keeping
the response and its accounting in one row makes the reservation the durable
idempotency boundary, including if a process stops during the provider call.
"""
import argparse
import json
import math
import os
import time
import urllib.error
import urllib.request
from contextlib import ExitStack, contextmanager
from pathlib import Path

from guided_agent import providers
from guided_agent.common import REPO, read_json, sha256_text, utc_now, write_json

PROFILE = 'h1'
SCHEMA = 'csc2108-h1-ledger-v1'
DEFAULT_STUDY = Path(r'E:\CSC2108Local\h1-study')
FILENAME = 'api-ledger-h1.json'
MAX_REQUESTS = 350
MAX_CONSERVATIVE_USD = 60.0
MAX_INPUT_CHARS = 60000
MAX_COMPLETION_TOKENS = 8000
MODEL = 'gpt-6.2-sol'
PRICE_STANDARD = providers.PRICE_STANDARD
PRICE_CONSERVATIVE = providers.PRICE_CONSERVATIVE
PROTECTED_ROOTS = {'final-study', 'fg3-study', 'fg3-historical-bench-study'}


class LedgerRefusal(RuntimeError):
    """The ledger refused to authorize a provider request."""


def study_root(override=None):
    configured = os.environ.get('CSC2108_STUDY_ROOT')
    root = Path(override or configured or DEFAULT_STUDY).expanduser().resolve()
    if configured and root != Path(configured).expanduser().resolve():
        raise LedgerRefusal('H1 study differs from CSC2108_STUDY_ROOT')
    if (root.is_relative_to(REPO.resolve()) or root == root.parent
            or PROTECTED_ROOTS.intersection(part.casefold() for part in root.parts)):
        raise LedgerRefusal(f'Invalid H1 study root: {root}')
    return root


def _valid_cap(value, hard, kind):
    return type(value) in kind and 0 < value <= hard


def _validate_caps(requests, usd):
    if not _valid_cap(requests, MAX_REQUESTS, (int,)):
        raise LedgerRefusal(f'H1 max_requests must be in (0, {MAX_REQUESTS}]')
    if not _valid_cap(usd, MAX_CONSERVATIVE_USD, (int, float)):
        raise LedgerRefusal(f'H1 max_conservative_usd must be in (0, {MAX_CONSERVATIVE_USD}]')


def _tokens(value):
    return value if type(value) is int and value >= 0 else None


def _usage(raw):
    prompt = raw.get('prompt_tokens_details')
    completion = raw.get('completion_tokens_details')
    return {
        'input_tokens': _tokens(raw.get('prompt_tokens')),
        'cached_input_tokens': _tokens(prompt.get('cached_tokens')) if isinstance(prompt, dict) else None,
        'output_tokens': _tokens(raw.get('completion_tokens')),
        'reasoning_tokens': _tokens(completion.get('reasoning_tokens')) if isinstance(completion, dict) else None,
    }


def _price(input_tokens, output_tokens, rates):
    return (input_tokens * rates['input'] + output_tokens * rates['output']) / 1e6


def _charged_conservative(row):
    bound = row.get('bound_usd_conservative') if isinstance(row, dict) else None
    if not _valid_cap(bound, MAX_CONSERVATIVE_USD, (int, float)):
        raise LedgerRefusal('Invalid H1 conservative reservation')
    usage = row.get('usage')
    if row.get('state') == 'completed' and isinstance(usage, dict):
        counts = _usage(usage)
        if counts['input_tokens'] is not None and counts['output_tokens'] is not None:
            return _price(counts['input_tokens'], counts['output_tokens'], PRICE_CONSERVATIVE)
    return bound


class H1Ledger(providers.Ledger):
    def __init__(self, study=None):
        self.path = study_root(study) / FILENAME

    def _load(self):
        # The shared lock calls _load inside __enter__. Return read errors so __exit__ can release it.
        try:
            return read_json(self.path)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            return error

    @contextmanager
    def _locked(self, *, initializing=False):
        if self.path.is_symlink() or self.path.resolve() != self.path:
            raise LedgerRefusal(f'H1 ledger path redirects outside its canonical location: {self.path}')
        with ExitStack() as stack:
            try:
                stack.enter_context(super()._locked())
            except (OSError, RuntimeError) as error:
                raise LedgerRefusal(f'Cannot lock H1 ledger: {error}') from error
            if not initializing:
                data = self.data
                if (not isinstance(data, dict) or data.get('schema') != SCHEMA
                        or data.get('profile') != PROFILE or not isinstance(data.get('requests'), list)):
                    raise LedgerRefusal(f'Missing or invalid H1 ledger at {self.path}')
                _validate_caps(data.get('max_requests'), data.get('max_conservative_usd'))
                if (data.get('price_standard_per_1m') != PRICE_STANDARD
                        or data.get('price_conservative_per_1m') != PRICE_CONSERVATIVE):
                    raise LedgerRefusal('H1 ledger rates differ from the frozen rates')
            yield self

    def initialize(self, *, max_requests=MAX_REQUESTS, max_conservative_usd=MAX_CONSERVATIVE_USD):
        _validate_caps(max_requests, max_conservative_usd)
        with self._locked(initializing=True):
            if self.path.exists():
                raise FileExistsError(f'Ledger already exists: {self.path}')
            write_json(self.path, {
                'schema': SCHEMA, 'profile': PROFILE,
                'max_requests': max_requests, 'max_conservative_usd': max_conservative_usd,
                'price_standard_per_1m': PRICE_STANDARD, 'price_conservative_per_1m': PRICE_CONSERVATIVE,
                'requests': [], 'created_utc': utc_now(),
            })
        return self.path

    def spent_conservative(self):
        return math.fsum(_charged_conservative(row) for row in self.data['requests'])

    def _find(self, binding, key, slot=None):
        for row in self.data['requests']:
            if not isinstance(row, dict):
                raise LedgerRefusal('Invalid H1 request row')
            if slot is not None and row.get('request_slot') == slot and row.get('resume_key') != key:
                raise LedgerRefusal('H1 request slot is already bound to a different request')
            if row.get('resume_key') == key:
                if row.get('cache_binding') != binding:
                    raise LedgerRefusal('H1 cache binding mismatch')
                if row.get('state') == 'completed':
                    raw = row.get('text')
                    if not isinstance(raw, str) or sha256_text(raw) != row.get('raw_response_sha256'):
                        raise LedgerRefusal('H1 cached response hash mismatch')
                return row
        return None

    def cached(self, binding, key, slot=None):
        with self._locked():
            return self._find(binding, key, slot)

    def reserve_or_replay(self, entry):
        """Atomically claim a new request or return its prior row, including a pending claim."""
        with self._locked():
            replay = self._find(entry['cache_binding'], entry['resume_key'], entry.get('request_slot'))
            if replay is not None:
                return replay
            cap = self.data['max_requests']
            if len(self.data['requests']) >= cap:
                raise LedgerRefusal(f'H1 request ceiling reached ({cap})')
            bound = _charged_conservative(entry)
            if self.spent_conservative() + bound > self.data['max_conservative_usd']:
                raise LedgerRefusal('H1 conservative reservation would exceed the spending ceiling')
            row = entry | {'state': 'pending', 'ledger_index': len(self.data['requests'])}
            self.data['requests'].append(row)
            write_json(self.path, self.data)
            return row | {'fresh_reservation': True}

    def summary(self):
        with self._locked():
            rows = self.data['requests']
            return {
                'profile': PROFILE, 'requests': len(rows), 'max_requests': self.data['max_requests'],
                'max_conservative_usd': self.data['max_conservative_usd'],
                'standard_usd': math.fsum(row.get('cost_usd_standard') or 0 for row in rows),
                'conservative_usd': self.spent_conservative(),
            }


def _live_transport(body, timeout, config):
    request = urllib.request.Request(
        'https://api.openai.com/v1/chat/completions', data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + config['OPENAI_API_KEY']},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(), response.headers.get('x-request-id'), response.status


def canonical_hash(value):
    return sha256_text(json.dumps(value, sort_keys=True, ensure_ascii=False))


def _receipt(row, *, cache_hit):
    return row | {
        'cache_hit': cache_hit,
        'cache_provenance': 'h1-ledger-replay' if cache_hit else 'h1-ledger-provider',
        'new_spend_usd': 0.0 if cache_hit else row.get('cost_usd_standard'),
        'new_reservation_usd': 0.0 if cache_hit else row['bound_usd_conservative'],
    }


def api_chat(*, messages, entry, identity, study=None, max_completion_tokens, timeout,
             effort='medium', transport=None, remaining_timeout=None):
    """Issue one pinned chat request or replay its ledger row. Reserved failures are never retried."""
    if not _valid_cap(max_completion_tokens, MAX_COMPLETION_TOKENS, (int,)) or effort not in ('low', 'medium'):
        raise LedgerRefusal('Invalid H1 completion cap or reasoning effort')
    if sum(len(message['content']) for message in messages) > MAX_INPUT_CHARS:
        raise LedgerRefusal(f'H1 input exceeds {MAX_INPUT_CHARS} characters')
    body = {'model': MODEL, 'messages': messages, 'max_completion_tokens': max_completion_tokens,
            'reasoning_effort': effort}
    binding = {'identity': identity, 'body_sha256': canonical_hash(body), 'timeout': timeout,
               'transport': 'scripted' if transport is not None else 'openai-api'}
    key = canonical_hash(binding)
    ledger = H1Ledger(study)
    cached = ledger.cached(binding, key, entry.get('request_slot'))
    if cached is not None:
        return _receipt(cached, cache_hit=True)

    config, configured_model = None, MODEL
    if transport is None:
        config, configured_model, api_model = providers.api_config()
        if api_model != MODEL:
            raise LedgerRefusal(f'H1 requires the pinned API model {MODEL}')
    # Same UTF-8 byte bound, framing overhead and upward rounding as fg.ledger_fg.api_chat.
    input_bound = sum(len(message['content'].encode('utf-8')) for message in messages) + 64 * len(messages) + 64
    bound = math.ceil(_price(input_bound, max_completion_tokens, PRICE_CONSERVATIVE) * 1e5) / 1e5
    row = ledger.reserve_or_replay(entry | {
        'cache_binding': binding, 'resume_key': key, 'cache_provenance': 'h1-ledger-provider',
        'configured_model': configured_model, 'api_model': MODEL, 'reasoning_effort': effort,
        'max_completion_tokens': max_completion_tokens, 'estimated_input_tokens': input_bound,
        'bound_usd_conservative': bound, 'reserved_utc': utc_now(), 'request_body_sha256': binding['body_sha256'],
    })
    if not row.pop('fresh_reservation', False):
        return _receipt(row, cache_hit=True)

    started = time.monotonic()
    result = {'started_utc': utc_now()}
    try:
        request_timeout = min(timeout, remaining_timeout) if remaining_timeout is not None else timeout
        payload, request_id, status = (transport(body, request_timeout) if transport is not None
                                       else _live_transport(body, request_timeout, config))
        result.update(request_id=request_id, http_status=status)
        if isinstance(payload, bytes):
            payload = json.loads(payload)
        raw_usage = payload.get('usage')
        raw_usage = raw_usage if isinstance(raw_usage, dict) else {}
        usage = _usage(raw_usage)
        result.update(response_id=payload.get('id'), observed_model=payload.get('model'),
                      observed_reasoning_effort=payload.get('reasoning_effort'), usage=raw_usage, token_usage=usage)
        choice = payload['choices'][0]
        raw_text = choice['message'].get('content')
        text = raw_text if isinstance(raw_text, str) else ''
        standard = None
        if usage['input_tokens'] is not None and usage['output_tokens'] is not None:
            standard = _price(usage['input_tokens'], usage['output_tokens'], PRICE_STANDARD)
        result.update(state='completed', text=text, raw_response_sha256=sha256_text(text),
                      finish_reason=choice.get('finish_reason'), cost_usd_standard=standard)
    except urllib.error.HTTPError as error:
        result.update(state='http_error', http_status=error.code, request_id=(error.headers or {}).get('x-request-id'),
                      error=f'HTTP {error.code}')
    except Exception as error:
        result.update(state='provider_error', error=f'{type(error).__name__}: {error}')
    result.update(latency_seconds=round(time.monotonic() - started, 3), completed_utc=utc_now())
    result['cost_usd_conservative'] = _charged_conservative(row | result)
    ledger.finish(row['ledger_index'], **result)
    return _receipt(row | result, cache_hit=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('init', 'summary'))
    args = parser.parse_args(argv)
    ledger = H1Ledger()
    print(ledger.initialize() if args.command == 'init' else json.dumps(ledger.summary(), indent=2))


if __name__ == '__main__':
    main()
