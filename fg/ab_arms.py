"""Official conditions A and B as arms of the F/G runner (FG3 benchmark parity).

* ``A`` (local only): no frontier call, the frozen ``{{task}}`` first message (no guidance block, ``injection: null``),
  the local model under the GPU lock. Identical to official ``guided_agent`` A: same frozen bytecode, verify, judge.
* ``B`` (frontier only): the frontier model replaces the coding model through the official seam
  (``guided_agent.frontier_coder.make_coder_class`` + ``non_ollama_globals``): same system prompt, regex action
  parser, observation template, sandbox, judge-public routing and 20 actions / 3 repairs / 600 s; ``gpt-6.2-sol``,
  effort medium, 8,000 completion tokens, request timeout = the frozen 180 s model timeout, full history each turn,
  ``max_requests`` 28, no retries, a provider failure aborts the run (``FrontierCoderError``). No GPU lock and no
  ``exclusive_gpu`` (it would unload the project model), so B never touches Ollama state.

Deliberate differences from official B (documented in ``fg/docs/fg3/04_BENCHMARK_PROTOCOL.md``):

1. requests go through ``fg.ledger_fg.api_chat`` (fail-closed profile ledger, pinned model check, conservative
   byte-based bound) instead of ``guided_agent.providers.api_chat`` (official ledger). The HTTP body is identical
   (model, messages, max_completion_tokens, reasoning_effort). The input cap is raised to ``B_MAX_INPUT_CHARS``.
2. every completed response is written to a write-once, run-key-bound cache outside the run directory
   (``<study>/cache/b-coder/<batch>/<task>-s<seed>/``). If an attempt is interrupted and rerun, a turn whose exact
   message list (sha256) was already answered is replayed from the cache instead of being paid again
   (``cache_hit: true``; its historical cost is kept, new spend 0). A completed run is never rerun.
"""
import json
import time
from pathlib import Path

from guided_agent.common import sha256_text, utc_now, write_json, read_json

AB_ARMS = {'A': 'local-only', 'B': 'frontier-coder'}
B_DEFAULTS = {'max_requests': 28, 'effort': 'medium', 'max_completion_tokens': 8000}
CACHE_SCHEMA = 'fg3-b-coder-cache-v1'


class BCoderCacheError(RuntimeError):
    pass


def _clean(messages):
    return [{'role': m['role'], 'content': m.get('content') or ''} for m in messages]


class FGApiCoder:
    """Condition B coder on the F/G ledger. Callable as ``coder(messages, timeout) -> (text, finish, usage)``."""
    model_label = 'gpt-6.2-sol'

    def __init__(self, *, log_dir, cache_dir, run_key, purpose, max_requests, effort='medium',
                 max_completion_tokens=8000, transport=None, ledger_path=None, entry_extra=None):
        from . import ledger_fg
        self.log_dir, self.cache_dir = Path(log_dir), Path(cache_dir)
        self.run_key, self.purpose = run_key, purpose
        self.max_requests, self.effort, self.max_completion_tokens = int(max_requests), effort, int(max_completion_tokens)
        self.transport = transport
        self.ledger_path = Path(ledger_path) if ledger_path else ledger_fg.CANONICAL_LEDGER
        self.entry_extra = dict(entry_extra or {})
        self.calls = []
        if transport is not None:
            self.model_label = 'test-model'

    # official _Coder behaviour: the per-run request cap ends the run as FrontierRequestLimit
    def _limit(self):
        if len(self.calls) >= self.max_requests:
            from minisweagent.exceptions import LimitsExceeded
            raise LimitsExceeded({'role': 'exit', 'content': 'FrontierRequestLimit',
                                  'extra': {'exit_status': 'FrontierRequestLimit', 'submission': ''}})

    def _log(self, entry):
        self.calls.append(entry)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        write_json(self.log_dir / 'coder-calls.json', self.calls)

    def binding(self, messages_sha256):
        return {'schema': CACHE_SCHEMA, 'run_key': self.run_key, 'model': self.model_label, 'effort': self.effort,
                'max_completion_tokens': self.max_completion_tokens, 'messages_sha256': messages_sha256}

    def _cache_file(self, turn, messages_sha256):
        return self.cache_dir / f'turn-{turn:02d}-{messages_sha256[:24]}.json'

    def _cached(self, turn, messages_sha256):
        path = self._cache_file(turn, messages_sha256)
        if not path.is_file():
            return None
        data = read_json(path)
        text = data.get('text')
        if (data.get('binding') != self.binding(messages_sha256) or not isinstance(text, str)
                or data.get('text_sha256') != sha256_text(text) or data.get('state') != 'completed'):
            raise BCoderCacheError(f'B cache entry {path.name} does not bind to this request; refusing to replay')
        return data

    def __call__(self, messages, timeout):
        from . import ledger_fg
        self._limit()
        clean = _clean(messages)
        msha = sha256_text(json.dumps(clean, sort_keys=True, ensure_ascii=False))
        turn = len(self.calls) + 1
        cached = self._cached(turn, msha)
        if cached is not None:
            self._log({'turn': turn, 'utc': utc_now(), 'cache_hit': True, 'messages_sha256': msha,
                       'ledger_index': cached.get('ledger_index'), 'finish_reason': cached.get('finish_reason'),
                       'usage': cached.get('usage'), 'latency_seconds': 0.0, 'cost_usd': 0.0,
                       'cost_usd_historical': cached.get('cost_usd'),
                       'latency_seconds_historical': cached.get('latency_seconds')})
            finish = 'length' if cached.get('finish_reason') == 'length' else 'stop'
            return cached['text'], finish, cached.get('usage')
        entry = {'kind': 'coder', 'condition': 'B', 'arm': 'B', 'purpose': self.purpose, 'turn': turn,
                 'run_key': self.run_key, 'messages_sha256': msha} | self.entry_extra
        try:
            result = ledger_fg.api_chat(
                messages=clean, entry=entry, ledger_path=self.ledger_path,
                max_completion_tokens=self.max_completion_tokens, effort=self.effort, timeout=timeout,
                max_input_chars=ledger_fg.B_MAX_INPUT_CHARS, transport=self.transport,
                allow_noncanonical=self.transport is not None)
        except Exception as error:
            self._log({'turn': turn, 'utc': utc_now(), 'cache_hit': False, 'messages_sha256': msha,
                       'error': f'{type(error).__name__}: {error}'[:500]})
            raise
        record = {'turn': turn, 'utc': utc_now(), 'cache_hit': False, 'messages_sha256': msha,
                  'ledger_index': result['ledger_index'], 'finish_reason': result['finish_reason'],
                  'usage': result['usage'], 'latency_seconds': result['latency_seconds'],
                  'cost_usd': result['cost_usd'], 'request_id': result.get('request_id')}
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._cache_file(turn, msha)
        if not path.exists():  # write-once
            write_json(path, {'binding': self.binding(msha), 'state': 'completed', 'text': result['text'],
                              'text_sha256': sha256_text(result['text']), 'finish_reason': result['finish_reason'],
                              'usage': result['usage'], 'cost_usd': result['cost_usd'],
                              'latency_seconds': result['latency_seconds'], 'ledger_index': result['ledger_index'],
                              'request_id': result.get('request_id'), 'created_utc': utc_now()})
        self._log(record)
        finish = 'length' if result['finish_reason'] == 'length' else 'stop'
        return result['text'], finish, result['usage']


def _test_transport(cspec):
    """Labelled test device: a fake transport that replays scripted responses (never sends anything)."""
    responses = list(cspec.get('test_responses') or [])
    state = {'i': 0}

    def transport(body, timeout):
        i = state['i']
        state['i'] += 1
        text = responses[i] if i < len(responses) else 'echo done\n'
        payload = {'model': 'test-model', 'choices': [{'finish_reason': 'stop', 'message': {'content': text}}],
                   'usage': {'prompt_tokens': 100 + i, 'completion_tokens': 20}}
        return payload, f'test-{i}', 200
    return transport


def load_plan(spec):
    """A/B carry no upfront guidance (official ``guidance.kind`` None)."""
    for key in ('plan', 'c2_plan', 'recipe_upfront', 'guidance', 'f', 'g', 'g2', 'lb'):
        if spec.get(key):
            raise ValueError(f"arm {spec['arm']!r} must not carry {key!r}")
    return None, None, {'arm': spec['arm'], 'guidance': None}


def coder_globals(spec, study, out, base, runtime, record):
    """Returns (coder or None, extra globals, model name, take GPU lock)."""
    from guided_agent import frontier_coder
    from guided_agent.common import MODEL
    arm = spec['arm']
    cspec = spec.get('coder')
    if arm == 'A':
        if cspec and cspec.get('provider') != 'scripted':
            raise ValueError('A must not substitute the coding model (scripted test coder only)')
        return None, {}, MODEL, True  # a scripted A test device is handled by the runner's labelled test path
    if not cspec:
        raise ValueError('arm B requires a coder specification')
    if cspec.get('provider') == 'scripted':
        return None, {}, MODEL, True  # labelled test device, runner path
    if cspec.get('provider') != 'api':
        raise ValueError('arm B coder provider must be "api" (fg ledger) or the scripted test device')
    if not cspec.get('purpose'):
        raise ValueError('arm B requires coder.purpose')
    opts = B_DEFAULTS | {k: cspec[k] for k in B_DEFAULTS if k in cspec}
    transport = None
    if cspec.get('test_transport'):
        if not cspec.get('test_ledger'):
            raise ValueError('a test transport needs an explicit non-canonical test_ledger')
        transport = _test_transport(cspec)
        record['test_device'] = 'fake-api-transport'
    run_key = f"{spec.get('batch')}/{spec['task_id']}-s{spec.get('seed')}"
    cache_root = Path(spec.get('b_cache_root') or (Path(study) / 'cache' / 'b-coder'))
    coder = FGApiCoder(log_dir=out / 'coder', cache_dir=cache_root / str(spec.get('batch')) /
                       f"{spec['task_id']}-s{spec.get('seed')}", run_key=run_key, purpose=cspec['purpose'],
                       transport=transport, ledger_path=cspec.get('test_ledger'),
                       entry_extra={'task_id': spec['task_id'], 'seed': spec.get('seed'), 'run_id': spec['run_id']},
                       **opts)
    extra = frontier_coder.non_ollama_globals(base.__globals__, frontier_coder.make_coder_class(runtime, coder),
                                              'frontier:' + coder.model_label)
    record['coder'] = {'provider': 'api-fg-ledger', 'model': coder.model_label, 'max_requests': coder.max_requests,
                       'effort': coder.effort, 'max_completion_tokens': coder.max_completion_tokens,
                       'cache_dir': str(coder.cache_dir)}
    record['coding_model'] = 'frontier:' + coder.model_label
    record['gpu_lock'] = False
    return coder, extra, 'frontier:' + coder.model_label, False


def finalize(record, coder):
    from . import ledger_fg
    record['coder']['calls'] = coder.calls
    record['coder']['requests'] = len(coder.calls)
    record['coder']['fresh_requests'] = sum(1 for c in coder.calls if not c.get('cache_hit'))
    record['coder']['cache_hits'] = sum(1 for c in coder.calls if c.get('cache_hit'))
    record['coder']['failed_requests'] = sum(1 for c in coder.calls if c.get('error'))
    record['coder']['ledger_profile'] = ledger_fg.PROFILE
    record['provider_fault'] = bool(coder.calls and coder.calls[-1].get('error'))
    record['usage']['coding'] = [{'prompt_tokens': (c.get('usage') or {}).get('prompt_tokens'),
                                  'completion_tokens': (c.get('usage') or {}).get('completion_tokens'),
                                  'cost_usd': c.get('cost_usd'), 'cache_hit': bool(c.get('cache_hit')),
                                  'cost_usd_historical': c.get('cost_usd_historical')}
                                 for c in coder.calls if not c.get('error')]
    record['coder_api_latency_seconds'] = round(sum(c.get('latency_seconds') or 0 for c in coder.calls), 2)


def provenance(record, spec, judge, frozen=None):
    """Official-parity provenance fields for every arm (agent config, judge image, ledger profile)."""
    from guided_agent import agent_config
    from guided_agent.common import sha256_file
    from . import ledger_fg
    if frozen is None:
        agent = spec.get('agent') or 'frozen-v6'
        if agent != 'frozen-v6':
            raise ValueError('the F/G runner runs only the frozen-v6 shared agent')
        agent_id, agent_def, agent_sha = agent_config.resolve(agent)
        record['agent_config'] = {'id': agent_id, 'definition': agent_def, 'definition_sha256': agent_sha,
                                  'module_sha256': sha256_file(Path(agent_config.__file__))}
        record['ledger_profile'] = ledger_fg.PROFILE
        if spec.get('ledger_profile') and spec['ledger_profile'] != ledger_fg.PROFILE:
            raise ValueError(f"spec requires ledger profile {spec['ledger_profile']!r}, process has {ledger_fg.PROFILE!r}")
        if spec.get('bench'):
            record['bench'] = spec['bench']
        try:
            record.setdefault('judge_public', {})['image_id'] = judge._image_id()
        except Exception as error:  # provenance only; the judge already answered up()
            record.setdefault('judge_public', {})['image_id_error'] = f'{type(error).__name__}: {error}'
        return
    record['model_identity'] = {k: (frozen.get('model_metadata') or {}).get(k) for k in ('details', 'modified_at')}
    record['agent_image'] = (frozen.get('isolation') or {}).get('image_id')
    record['gpu'] = {'before': frozen.get('gpu_before'), 'after': frozen.get('gpu_after')}
