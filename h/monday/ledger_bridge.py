"""One write-ahead boundary for the Monday FG and H request ledgers."""

import math
import time
from pathlib import Path

from fg import ledger_fg
from guided_agent import providers
from guided_agent.common import read_json, sha256_text, utc_now, write_json
from h import ledger_h, reasoning_assist
from h.ledger_h import _live_transport as _coordinated_https

from . import ARMS, SEEDS, MondayIntegrityError, canonical_path, cell_key, digest, file_lease

MODEL = ledger_h.MODEL
LEDGERS = {'FG': ledger_fg.SCHEMA, 'H': ledger_h.SCHEMA}
ARM_LEDGER = {'B': 'FG', 'G': 'FG', 'C+': 'H', 'H': 'H'}
FINAL_STATES = {'completed', 'http_error', 'provider_error', 'aborted'}
PENDING_STATES = {'reserved', 'pending'}
H_CODER_CAP = ledger_fg.B_MAX_INPUT_CHARS
# One dedicated H-AR reasoning-assist slot per cell, disjoint from frontier turns 1..28.
H_ASSIST_TURN = 29


def _turn_limit(arm):
    return {'B': 28, 'H': H_ASSIST_TURN}.get(arm, 1)


class MondayBudgetRefusal(MondayIntegrityError):
    """The joint or allocated request ceiling refused a reservation."""


def request_costs(row):
    usage = row.get('usage') or {}
    counts = ledger_h._usage(usage)
    inp, out, cached = (counts[key] for key in ('input_tokens', 'output_tokens', 'cached_input_tokens'))
    if inp is not None and cached is not None and cached > inp:
        raise MondayIntegrityError('Cached input exceeds provider input usage')
    complete = row['state'] == 'completed' and inp is not None and out is not None
    cold = (2 * inp + 10 * out) / 1e6 if complete else None
    project = (2 * (inp - (cached or 0)) + .1 * (cached or 0) + 10 * out) / 1e6 if complete else None
    return {'cold_usd': cold, 'project_cached_usd': project,
            'conservative_usd': cold * 6 if complete else row['bound_usd_conservative']}


class MondayBudgetCoordinator:
    """Both schemas are isolated from dev. Only this bridge may write Monday rows.

    Input is bounded by UTF-8 bytes plus framing on both ledgers. The cold
    input rate is $2/M, the reservation rate is $12/M. H Stage 2 and official
    B share the 240k-character coder cap. Planning/replanning retain 60k.
    """

    def __init__(self, cohort, *, joint_requests, joint_usd, allocations, transport=None):
        self.cohort = cohort
        self.root = canonical_path(cohort.root / 'accounting')
        self.paths = {lane: self.root / lane.lower() / f'api-ledger-monday-{lane.lower()}.json' for lane in LEDGERS}
        self.lock = self.root / 'budget.lock'
        self.halt_path = self.root / 'budget_refusal.json'
        if (set(allocations) != set(LEDGERS) or type(joint_requests) is not int or joint_requests <= 0
                or type(joint_usd) not in (int, float) or not math.isfinite(joint_usd) or joint_usd <= 0
                or any(type(req) is not int or req <= 0 or type(usd) not in (int, float)
                       or not math.isfinite(usd) or usd <= 0 for req, usd in allocations.values())):
            raise MondayBudgetRefusal('Explicit positive FG, H and joint budget ceilings are required')
        if sum(req for req, _ in allocations.values()) > joint_requests or sum(
                usd for _, usd in allocations.values()) > joint_usd:
            raise MondayBudgetRefusal('Allocated ceilings exceed joint authority')
        self.budget = {'joint_requests': joint_requests, 'joint_usd': joint_usd,
                       'allocations': {lane: list(limits) for lane, limits in allocations.items()}}
        self.transport = transport
        self._active = set()
        if cohort._payload['synthetic'] != (transport is not None):
            raise MondayIntegrityError('Synthetic Monday requires an explicit scripted transport')

    def _header(self, lane):
        requests, usd = self.budget['allocations'][lane]
        return {'schema': LEDGERS[lane], 'profile': f'monday-{lane.lower()}',
                'monday_cohort_sha256': self.cohort.binding_sha256, 'max_requests': requests,
                ('max_usd' if lane == 'FG' else 'max_conservative_usd'): usd,
                'price_standard_per_1m': providers.PRICE_STANDARD,
                'price_conservative_per_1m': providers.PRICE_CONSERVATIVE}

    def initialize(self):
        with file_lease(self.lock):
            for lane, path in self.paths.items():
                canonical_path(path)
                if not path.exists():
                    extra = {'metadata_calls': []} if lane == 'FG' else {}
                    write_json(path, self._header(lane) | extra | {'requests': [], 'created_utc': utc_now()})
            self._read()

    def disclosure(self):
        return {
            'model': MODEL,
            'input_char_caps': {
                'B': H_CODER_CAP,
                'H': H_CODER_CAP,
                'H_reasoning_assist': ledger_h.MAX_INPUT_CHARS,
                'G': ledger_fg.MAX_INPUT_CHARS,
                'C+': ledger_fg.MAX_INPUT_CHARS,
                'plan-v1': ledger_fg.MAX_INPUT_CHARS,
            },
            'dev_h1_input_char_cap': ledger_h.MAX_INPUT_CHARS,
            'input_cap_alignment': (
                'Monday H Stage-2 frontier coder aligns with official B at 240,000 characters '
                '(fg.ledger_fg.B_MAX_INPUT_CHARS) instead of dev H1 60,000; G, C+, and plan-v1 '
                'retain 60,000 characters. Both ledgers reserve conservatively by UTF-8 byte length '
                'plus framing at $12/M input and $60/M output.'
            ),
            'plan_v1_designated_ledger': 'FG',
            'price_standard_per_1m': dict(providers.PRICE_STANDARD),
            'price_project_cached_input_per_1m': 0.10,
            'price_conservative_per_1m': dict(providers.PRICE_CONSERVATIVE),
        }

    def summary(self, *, allow_pending=False):
        with file_lease(self.lock):
            books = self._read(allow_pending=allow_pending)
            lanes = {}
            for lane, data in books.items():
                reqs = data['requests']
                cold = math.fsum((request_costs(r)['cold_usd'] or 0.0) for r in reqs)
                cached = math.fsum((request_costs(r)['project_cached_usd'] or 0.0) for r in reqs)
                cons = math.fsum(request_costs(r)['conservative_usd'] for r in reqs)
                req_cap, usd_cap = self.budget['allocations'][lane]
                lanes[lane] = {
                    'requests': len(reqs), 'max_requests': req_cap,
                    'conservative_usd': round(cons, 6), 'max_conservative_usd': usd_cap,
                    'cold_usd': round(cold, 6), 'project_cached_usd': round(cached, 6),
                    'pending_or_reserved': sum(r.get('state') in PENDING_STATES for r in reqs),
                    'failed': sum(r.get('state') in ('http_error', 'provider_error') for r in reqs),
                    'aborted': sum(r.get('state') == 'aborted' for r in reqs),
                }
            return {
                'joint_requests': sum(v['requests'] for v in lanes.values()),
                'joint_max_requests': self.budget['joint_requests'],
                'joint_conservative_usd': round(math.fsum(v['conservative_usd'] for v in lanes.values()), 6),
                'joint_max_usd': self.budget['joint_usd'],
                'halted': self.halt_path.exists(),
                'lanes': lanes,
                'disclosure': self.disclosure(),
            }

    def _read(self, *, allow_pending=False):
        if (providers.PRICE_STANDARD != {'input': 2.0, 'output': 10.0}
                or providers.PRICE_CONSERVATIVE != {'input': 12.0, 'output': 60.0}):
            raise MondayIntegrityError('Frozen provider rates no longer match Monday')
        books = {}
        slots, provider_ids = set(), set()
        for lane, path in self.paths.items():
            data = read_json(canonical_path(path))
            if any(data.get(key) != value for key, value in self._header(lane).items()):
                raise MondayIntegrityError(f'{lane} ledger authority or cohort changed')
            for index, row in enumerate(data['requests']):
                slot = row.get('request_slot')
                if not isinstance(slot, str) or slot in slots or row.get('ledger_index') != index:
                    raise MondayIntegrityError('Missing, duplicate or misindexed Monday request slot')
                slots.add(slot)
                owner, task, seed, turn = (row.get(field) for field in ('arm', 'task_id', 'seed', 'turn'))
                self.cohort.require(task)
                if ((owner == 'plan-v1' and (lane != 'FG' or seed is not None or turn != 1))
                        or (owner != 'plan-v1' and (ARM_LEDGER.get(owner) != lane or seed not in SEEDS))
                        or type(turn) is not int or not 1 <= turn <= _turn_limit(owner)
                        or (owner == 'H' and (turn == H_ASSIST_TURN) != (row.get('kind') == 'reasoning_assist'))
                        or slot != self._slot(owner, task, seed, turn)
                        or row.get('cohort_sha256') != self.cohort.binding_sha256):
                    raise MondayIntegrityError('FG/H request ownership or shared-plan slot is invalid')
                request_id = row.get('request_id')
                if request_id:
                    if request_id in provider_ids:
                        raise MondayIntegrityError('Duplicate provider receipt across Monday ledgers')
                    provider_ids.add(request_id)
                bound = row.get('bound_usd_conservative')
                if type(bound) not in (int, float) or not math.isfinite(bound) or bound <= 0:
                    raise MondayIntegrityError('Invalid conservative reservation')
                state = row.get('state')
                if (state in PENDING_STATES or row.get('status') in PENDING_STATES):
                    if not allow_pending and slot not in self._active:
                        raise MondayIntegrityError(f'Unreconciled in-flight request {slot}')
                elif state not in FINAL_STATES:
                    raise MondayIntegrityError(f'Unknown ledger state for {slot}')
                if state == 'completed' and (not isinstance(row.get('text'), str)
                                              or sha256_text(row['text']) != row.get('raw_response_sha256')):
                    raise MondayIntegrityError(f'Response digest mismatch for {slot}')
            books[lane] = data
        return books

    def rows(self, *, allow_pending=False):
        with file_lease(self.lock):
            return {lane: data['requests'] for lane, data in self._read(allow_pending=allow_pending).items()}

    def verify(self):
        with file_lease(self.lock):
            if self.halt_path.exists():
                raise MondayBudgetRefusal(read_json(self.halt_path)['error'])
            books = self._read()
            self._check_spend(books)

    def _check_spend(self, books, *, target=None, bound=0):
        counts, spends = {}, {}
        for lane, data in books.items():
            counts[lane] = len(data['requests']) + int(target == lane)
            spends[lane] = math.fsum([request_costs(row)['conservative_usd'] for row in data['requests']]
                                    + ([bound] if target == lane else []))
            req, usd = self.budget['allocations'][lane]
            if counts[lane] > req or spends[lane] > usd:
                raise MondayBudgetRefusal(f'{lane} Monday ceiling refused a request')
        if sum(counts.values()) > self.budget['joint_requests'] or sum(spends.values()) > self.budget['joint_usd']:
            raise MondayBudgetRefusal('Joint Monday ceiling refused a request')

    def _slot(self, arm, task, seed, turn):
        return f'{self.cohort.binding_sha256}/{cell_key(arm, task, seed)}/{turn}'

    def request(self, *, arm, task, seed, turn, attempt, campaign, messages, effort, cap, timeout, entry=None,
                remaining_timeout=None):
        try:
            return self._request(arm, task, seed, turn, attempt, campaign, messages, effort, cap, timeout,
                                 entry or {}, remaining_timeout)
        except MondayIntegrityError as error:
            with file_lease(self.lock):
                if not self.halt_path.exists():
                    write_json(self.halt_path, {'error': str(error), 'type': type(error).__name__, 'utc': utc_now()})
            raise

    def _request(self, arm, task, seed, turn, attempt, campaign, messages, effort, cap, timeout, entry,
                 remaining_timeout):
        self.cohort.require(task)
        plan = arm == 'plan-v1'
        if (plan and (seed is not None or attempt != 0 or campaign != self.cohort.binding_sha256)
                or not plan and (arm not in ARMS or seed not in SEEDS or type(attempt) is not int or attempt < 1)
                or type(turn) is not int or not 1 <= turn <= _turn_limit(arm)):
            raise MondayIntegrityError('Invalid Monday request identity')
        lane = 'FG' if plan else ARM_LEDGER[arm]
        expected_cap = 6000 if arm in ('G', 'C+') else 8000
        expected_timeout = 600 if plan else (300 if arm in ('C+', 'G') else 180)
        expected_effort = 'medium'
        cap_chars = H_CODER_CAP if arm in ('B', 'H') else ledger_fg.MAX_INPUT_CHARS
        if arm == 'H' and turn == H_ASSIST_TURN:
            if entry.get('kind') != 'reasoning_assist':
                raise MondayIntegrityError('The final H request slot is reserved for reasoning assist')
            expected_cap = reasoning_assist.ASSIST_MAX_COMPLETION_TOKENS
            expected_effort = reasoning_assist.EFFORT
            expected_timeout = reasoning_assist.ASSIST_TIMEOUT_S
            cap_chars = ledger_h.MAX_INPUT_CHARS
        elif entry.get('kind') == 'reasoning_assist':
            raise MondayIntegrityError('Reasoning assist may only use the dedicated H assist slot')
        if (cap != expected_cap or effort != expected_effort or timeout != expected_timeout
                or sum(len(message['content']) for message in messages) > cap_chars):
            raise MondayBudgetRefusal('Monday request differs from the frozen model or input/clock cap')
        if remaining_timeout is not None and (
                type(remaining_timeout) not in (int, float)
                or not math.isfinite(remaining_timeout) or remaining_timeout <= 0):
            raise MondayBudgetRefusal('Monday request has no finite positive time remaining')
        body = {'model': MODEL, 'messages': messages, 'reasoning_effort': effort, 'max_completion_tokens': cap}
        slot = self._slot(arm, task, seed, turn)
        binding = {'body_sha256': digest(body), 'campaign_sha256': campaign, 'timeout': timeout}
        estimate = sum(len(message['content'].encode('utf-8')) for message in messages) + 64 * len(messages) + 64
        bound = math.ceil((12 * estimate + 60 * cap) / 10) / 1e5
        with file_lease(self.lock):
            if self.halt_path.exists():
                raise MondayBudgetRefusal(read_json(self.halt_path)['error'])
            books = self._read()
            self._check_spend(books)
            data = books[lane]
            prior = next((row for row in data['requests'] if row['request_slot'] == slot), None)
            if prior is not None:
                if prior['cache_binding'] != binding or prior['state'] != 'completed':
                    raise MondayIntegrityError(f'Monday slot is uncertain, failed, or bound to different input: {slot}')
                return ledger_h._receipt(prior, cache_hit=True)
            if self.transport is None:
                config, _, model = providers.api_config()
                if model != MODEL:
                    raise MondayBudgetRefusal('Configured provider model does not match Monday')
            self._check_spend(books, target=lane, bound=bound)
            import json

            row = json.loads(json.dumps(
                entry | {'state': 'reserved', 'ledger_index': len(data['requests']), 'arm': arm, 'task_id': task,
                         'seed': seed, 'turn': turn, 'attempt': attempt, 'request_slot': slot,
                         'cohort_sha256': self.cohort.binding_sha256, 'campaign_sha256': campaign,
                         'cache_binding': binding, 'resume_key': digest(binding | {'slot': slot}),
                         'api_model': MODEL, 'reasoning_effort': effort, 'max_completion_tokens': cap,
                         'request_body_sha256': binding['body_sha256'], 'estimated_input_tokens': estimate,
                         'bound_usd_conservative': bound, 'reserved_utc': utc_now()},
                default=str,
            ))
            data['requests'].append(row)
            write_json(self.paths[lane], data)
            self._active.add(slot)
        started = time.monotonic()
        result = {'started_utc': utc_now()}
        import urllib.error

        try:
            try:
                limit = timeout if remaining_timeout is None else min(timeout, remaining_timeout)
                payload, request_id, status = (self.transport(body, limit) if self.transport else
                                               _coordinated_https(body, limit, config))
                result.update(request_id=request_id, http_status=status)
                if not 200 <= status < 300:
                    raise ValueError(f'Unexpected provider HTTP status {status}')
                if isinstance(payload, bytes):
                    payload = json.loads(payload)
                choice = payload['choices'][0]
                raw = choice['message'].get('content')
                raw = raw if isinstance(raw, str) else ''
                usage = payload.get('usage') or {}
                completed = dict(state='completed', text=raw, raw_response_sha256=sha256_text(raw), payload=payload,
                                 usage=usage, token_usage=ledger_h._usage(usage), observed_model=payload.get('model'),
                                 finish_reason=choice.get('finish_reason'))
                request_costs(row | completed)
                result.update(completed)
            except urllib.error.HTTPError as error:
                result.update(state='http_error', error=f'HTTP {error.code}', http_status=error.code)
            except Exception as error:
                result.update(state='provider_error', error=f'{type(error).__name__}: {error}')
            costs = request_costs(row | result)
            result.update(latency_seconds=round(time.monotonic() - started, 3), completed_utc=utc_now(),
                          cost_usd_standard=costs['cold_usd'],
                          cost_usd_project_cached=costs['project_cached_usd'],
                          cost_usd_conservative=costs['conservative_usd'])
            with file_lease(self.lock):
                books = self._read()
                data = books[lane]
                if data['requests'][row['ledger_index']] != row:
                    raise MondayIntegrityError('Reserved row changed while the provider request was in flight')
                data['requests'][row['ledger_index']] = row | result
                write_json(self.paths[lane], data)
                self._check_spend(books)
            observed = result.get('observed_model')
            if self.transport is None and result['state'] == 'completed' and (
                    not isinstance(observed, str) or not (observed == MODEL or observed.startswith(MODEL + '-'))):
                raise MondayIntegrityError(f'Provider model mismatch for {slot}')
            return ledger_h._receipt(row | result, cache_hit=False)
        finally:
            with file_lease(self.lock):
                self._active.discard(slot)

    def reconcile_aborted(self, slot, *, evidence):
        """Close an operator-investigated reservation while retaining its full bound and slot."""
        if not isinstance(evidence, str) or not evidence.strip():
            raise MondayIntegrityError('Operator reconciliation evidence is required')
        with file_lease(self.lock):
            for lane, book in self._read(allow_pending=True).items():
                for row in book['requests']:
                    if row['request_slot'] == slot and row['state'] in PENDING_STATES and slot not in self._active:
                        row.update(state='aborted', status='aborted', reconciliation_evidence=evidence,
                                   completed_utc=utc_now())
                        write_json(self.paths[lane], book)
                        return
            raise MondayIntegrityError('Slot is missing, active or already reconciled')
