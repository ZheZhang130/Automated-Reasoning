"""H2 daytime campaign engine: outcome-blind slicing, offline 5-policy replay, shared verification, `R0` branches, seals.

Everything here is `$0` and fail-closed:

* `slice_h2_reserve`     deterministic cohort slicing from the attested reserve manifest (task id + stratum only).
* `replay_probe_policies` pure offline replay of H-P, H-P-Strict, H-P-AST, H-P-Stress-EA, H-P-Verify-EA from one
                         `stage1-checkpoint.json` plus a verification cache (never executes anything).
* `run_shared_verifications` the single live lane: AST -> V1 (once per unique candidate) -> V2 (once per Tier-2 candidate),
                         exclusive lock, pause sentinel before every item, atomic cache persistence after every item.
* `run_r0_branches`      zero-API `R0` repair branches from sealed checkpoints (the paid `H-AR` lane is not here).
* `seal_local`/`seal_paid`/`verify_seal`/`assert_ready_for_hidden_scoring` two-stage, hash-chained sealing gate.

Nothing in this module stages a hidden judge, imports a scorer, or touches a frontier transport.
"""
import argparse
import contextlib
import hashlib
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from guided_agent.common import read_json, sha256_bytes, sha256_text, utc_now

from . import ledger_h, policies, queue_h, reasoning_assist, runner_h, verify_local
from .firewall import DEFAULT_ALLOWLIST, DEFAULT_RESERVATION, TASK_ID, Firewall, FirewallError

SCHEMA = 'csc2108-h2-campaign-v1'
MANIFEST_SHA256 = '11395333dca58f63ff5f1949882119de452ca42e6a3e4fac3a1577006a1df23e'
STRATUM_COUNTS = {'E': 3, 'M': 7, 'H': 33}
LIVE12_COUNTS = {'E': 3, 'M': 4, 'H': 5}
SEED2109_HARD = 10
LIVE12_RUN_PATTERN = ('E', 'M', 'H', 'M', 'H', 'E', 'M', 'H', 'E', 'M', 'H', 'H')
PREFIX_SEED2109 = 'csc2108-h2-seed2109'
PREFIX_LIVE12 = 'csc2108-h2-live12'
PREFIX_BRANCH = 'csc2108-h2-branch'
PREFIX_SHADOW = 'csc2108-h2-shadow'
PREFIX_EXPLORE = 'csc2108-h2-explore'
SEED_PRIMARY, SEED_SECOND = 2108, 2109
CAP_BRANCH, CAP_SHADOW, CAP_EXPLORE = 12, 10, 6
PROBE_COUNT = 63
PAUSE_SENTINEL = queue_h.PAUSE_SENTINEL

REPLAY_POLICIES = ('H-P', 'H-P-Strict', 'H-P-AST', 'H-P-Stress-EA', 'H-P-Verify-EA')
CUT_NAME = {'H-P': 'H-R', 'H-P-Strict': 'H-P-Strict', 'H-P-AST': 'H-P-AST', 'H-P-Stress-EA': 'H-P-Stress-EA',
            'H-P-Verify-EA': 'H-P-Verify-EA'}
POLICY_TURN1_CAP = {'H-P': 4096, 'H-P-Strict': 4096, 'H-P-AST': 4096, 'H-P-Stress-EA': 513, 'H-P-Verify-EA': 1025}
CENSOR_TOKENS = 1025
BOUNDARY_BAND_SECONDS = 3.0
TIER1_MAX_TOKENS = 512
V1_BORDERLINE_RANGE = (1.5, 2.5)
V1_BORDERLINE_REPEATS = 2
H1_CLASS_D_FULL_LENGTH_FRACTION = 0.847  # H1 Class-D cells that ran to the 4096 cap (audit section 5.3, rule 3)

REPLAY_SCHEMA = 'csc2108-h2-replay-v1'
CACHE_SCHEMA = 'csc2108-h2-verification-cache-v1'
SEAL1_SCHEMA = 'csc2108-h2-seal1-local-v1'
SEAL2_SCHEMA = 'csc2108-h2-seal2-paid-v1'
SEAL1_FILE, SEAL2_FILE, SEAL_LOG_FILE = 'seal1_local.json', 'seal2_paid.json', 'seal_log.jsonl'
PINNED_FILES = ('policies.py', 'runner_h.py', 'verify_local.py', 'reasoning_assist.py', 'queue_h.py', 'firewall.py',
                'ledger_h.py', 'h2_campaign.py')


class CampaignError(RuntimeError):
    """A campaign invariant failed; the lane stops instead of guessing."""


class SliceError(CampaignError):
    pass


class CheckpointError(CampaignError):
    pass


class SealError(CampaignError):
    pass


class SealGateError(SealError):
    """Hidden scoring was requested without two valid seals."""


# --------------------------------------------------------------------------------------------------
# canonical JSON, atomic files, fingerprints
# --------------------------------------------------------------------------------------------------

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def canonical_sha256(value):
    return sha256_text(canonical(value))


def atomic_write_json(path, value):
    """Write -> fsync -> rename: a reader (or a crash) never sees a partial file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + '\n'
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', newline='\n', dir=path.parent, delete=False,
                                     prefix=path.name + '.', suffix='.tmp') as stream:
        temp = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def lf_bytes(path):
    return Path(path).read_bytes().replace(b'\r\n', b'\n')


def file_fingerprint(path):
    """LF-normalised SHA-256 and git blob id (stable across `core.autocrlf` checkouts)."""
    data = lf_bytes(path)
    return {'lf_sha256': sha256_bytes(data),
            'git_blob': hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()}


def code_pins():
    root = Path(__file__).resolve().parent
    return {name: file_fingerprint(root / name) for name in PINNED_FILES if (root / name).is_file()}


def verify_local_lf_sha():
    return file_fingerprint(Path(verify_local.__file__))['lf_sha256']


# --------------------------------------------------------------------------------------------------
# 1. deterministic, outcome-blind slicing (preregistration section 7)
# --------------------------------------------------------------------------------------------------

def task_key(prefix, task_id):
    return hashlib.sha256(f'{prefix}:{task_id}'.encode('utf-8')).hexdigest()


def ordered(ids, prefix):
    return sorted(ids, key=lambda task: (task_key(prefix, task), task))


def cell_key(prefix, task_id, seed):
    return task_key(prefix, f'{task_id}:{seed}')


def ordered_cells(cells, prefix):
    """Ascending `key(prefix, "<task>:<seed>")` order (ties broken by the cell itself)."""
    return sorted(((task, seed) for task, seed in cells), key=lambda c: (cell_key(prefix, c[0], c[1]), c))


def compute_slices(easy, medium, hard):
    """The three outcome-blind sets of section 7 from the three stratum id lists (any input order)."""
    strata = {'E': sorted(easy), 'M': sorted(medium), 'H': sorted(hard)}
    seed2109_hard = ordered(strata['H'], PREFIX_SEED2109)[:SEED2109_HARD]
    seed2109_set = strata['E'] + strata['M'] + seed2109_hard
    picks = {stratum: ordered(strata[stratum], PREFIX_LIVE12)[:count] for stratum, count in LIVE12_COUNTS.items()}
    live12 = picks['E'] + picks['M'] + picks['H']
    queues = {stratum: list(items) for stratum, items in picks.items()}
    run_order = [queues[stratum].pop(0) for stratum in LIVE12_RUN_PATTERN]
    probes = ([(task, SEED_PRIMARY) for task in strata['E'] + strata['M'] + strata['H']]
              + [(task, SEED_SECOND) for task in seed2109_set])
    return {'strata': strata, 'seed2109_set': seed2109_set, 'live12': live12, 'live12_run_order': run_order,
            'probes': probes}


def check_slices(slices):
    strata = slices['strata']
    if {s: len(v) for s, v in strata.items()} != STRATUM_COUNTS:
        raise SliceError(f'stratum counts differ from {STRATUM_COUNTS}')
    every = strata['E'] + strata['M'] + strata['H']
    if len(set(every)) != len(every) or len(every) != sum(STRATUM_COUNTS.values()):
        raise SliceError('task identifiers are not distinct')
    if len(slices['seed2109_set']) != 20 or len(set(slices['seed2109_set'])) != 20:
        raise SliceError('seed-2109 set must contain 20 distinct tasks')
    live = slices['live12']
    if len(live) != 12 or len(set(live)) != 12 or sorted(live) != sorted(slices['live12_run_order']):
        raise SliceError('live-12 set must contain 12 distinct tasks')
    by_stratum = {s: sum(task in set(strata[s]) for task in live) for s in strata}
    if by_stratum != LIVE12_COUNTS:
        raise SliceError(f'live-12 strata {by_stratum} differ from {LIVE12_COUNTS}')
    if len(slices['probes']) != PROBE_COUNT or len(set(slices['probes'])) != PROBE_COUNT:
        raise SliceError(f'probe list must contain {PROBE_COUNT} distinct cells')


_STRATUM_LABELS = {'e': 'E', 'easy': 'E', 'm': 'M', 'medium': 'M', 'med': 'M', 'h': 'H', 'hard': 'H'}
_STRATUM_FIELDS = ('stratum', 'difficulty', 'difficulty_stratum', 'level', 'tier', 'label')


def _row_stratum(row, field):
    candidates = (field,) if field else _STRATUM_FIELDS
    for name in candidates:
        value = row.get(name)
        if isinstance(value, str) and value.strip().lower() in _STRATUM_LABELS:
            return _STRATUM_LABELS[value.strip().lower()]
    raise SliceError('manifest row has no recognisable E/M/H stratum label (pass --stratum-field)')


def slice_h2_reserve(manifest_path, *, firewall=None, expected_sha256=MANIFEST_SHA256, stratum_field=None):
    """Verify the attested manifest digest, then compute every outcome-blind set (task id + stratum label only).

    The digest is checked BEFORE the bytes are parsed; the 103-task reservation (via the firewall) must not intersect.
    """
    raw = Path(manifest_path).read_bytes()
    digest = sha256_bytes(raw)
    if digest != expected_sha256:
        raise SliceError(f'reserve manifest SHA-256 mismatch: {digest}')
    manifest = json.loads(raw.decode('utf-8-sig'))
    rows = manifest.get('tasks') if isinstance(manifest, dict) else manifest
    if not isinstance(rows, list):
        raise SliceError('reserve manifest needs a tasks list')
    ids, strata = [], {'E': [], 'M': [], 'H': []}
    for row in rows:
        task_id = row.get('task_id') if isinstance(row, dict) else None
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            raise SliceError('reserve manifest row without a valid task_id')
        ids.append(task_id)
        strata[_row_stratum(row, stratum_field)].append(task_id)
    if len(ids) != len(set(ids)):
        raise SliceError('duplicate task identifiers in the reserve manifest')
    firewall = firewall or Firewall()
    reserved = getattr(firewall, '_reserved', None)
    if not reserved:
        raise SliceError('firewall exposes no reservation list: refusing to slice without the overlap check')
    overlap = set(ids) & set(reserved)
    if overlap:
        raise SliceError(f'{len(overlap)} reserve task(s) overlap the 103-task reservation')
    first = compute_slices(strata['E'], strata['M'], strata['H'])
    second = compute_slices(list(reversed(strata['E'])), list(reversed(strata['M'])), list(reversed(strata['H'])))
    if first != second:
        raise SliceError('slicing is not reproducible across input orders')
    check_slices(first)
    result = {key: first[key] for key in ('strata', 'seed2109_set', 'live12', 'live12_run_order')}
    result['probes'] = [{'task_id': task, 'seed': seed} for task, seed in first['probes']]
    result.update(schema=SCHEMA, manifest_sha256=digest, counts={s: len(v) for s, v in first['strata'].items()})
    result['set_hashes'] = {name: canonical_sha256(result[name]) for name in
                            ('strata', 'seed2109_set', 'live12', 'live12_run_order', 'probes')}
    result['slicing_sha256'] = canonical_sha256({k: v for k, v in result.items() if k != 'slicing_sha256'})
    return result


def probe_cells(slicing):
    return [(row['task_id'], row['seed']) for row in slicing['probes']]


def probe_manifest(slicing):
    """`queue_h run --mode h2-probe --zero-api --manifest <this>` runs the 63 probes in the registered order."""
    return {'tasks': [{'task_id': row['task_id'], 'seed': row['seed']} for row in slicing['probes']]}


# --------------------------------------------------------------------------------------------------
# campaign paths + pause
# --------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Campaign:
    study: Path
    batch: str
    root: Path

    @classmethod
    def open(cls, study=None, batch='h2', root=None):
        study = ledger_h.study_root(study)
        root = Path(root) if root else study / 'h2-campaign'
        root.mkdir(parents=True, exist_ok=True)
        if root.resolve() != root.absolute() or root.is_symlink():
            raise FirewallError(f'campaign root redirects: {root}')
        return cls(study, batch, root.resolve())

    def cell_dir(self, task_id, seed):
        return runner_h.cell_path(self.study, self.batch, 'h2-probe', task_id, seed)

    slicing_path = property(lambda self: self.root / 'slicing.json')
    cache_path = property(lambda self: self.root / 'verification_cache.json')
    lock_path = property(lambda self: self.root / '.campaign.lock')
    replay_path = property(lambda self: self.root / 'replay.json')
    sets_path = property(lambda self: self.root / 'branch_sets.json')
    r0_dir = property(lambda self: self.root / 'r0')
    seal1_path = property(lambda self: self.root / SEAL1_FILE)
    seal2_path = property(lambda self: self.root / SEAL2_FILE)
    seal_log_path = property(lambda self: self.root / SEAL_LOG_FILE)

    def pause_paths(self, explicit=None):
        first = Path(explicit) if explicit else self.root / PAUSE_SENTINEL
        return tuple(dict.fromkeys((first, self.study / PAUSE_SENTINEL)))


def pause_requested(paths):
    return next((path for path in paths if Path(path).exists()), None)


def load_slicing(campaign):
    slicing = read_json(campaign.slicing_path)
    if canonical_sha256({k: v for k, v in slicing.items() if k != 'slicing_sha256'}) != slicing.get('slicing_sha256'):
        raise CampaignError('slicing.json does not re-hash')
    return slicing


# --------------------------------------------------------------------------------------------------
# probe checkpoints -> stage views
# --------------------------------------------------------------------------------------------------

def load_probe_checkpoint(cell_dir, *, task_id=None, seed=None):
    """Load and verify one `stage1-checkpoint.json` (schema, zero-API, policy digest, root hash, cell identity)."""
    cell_dir = Path(cell_dir)
    path = cell_dir / 'stage1-checkpoint.json'
    if not path.is_file() or path.is_symlink():
        raise CheckpointError(f'missing probe checkpoint: {path}')
    checkpoint = read_json(path)
    if checkpoint.get('schema') != runner_h.CHECKPOINT_SCHEMA + '+probe' or checkpoint.get('mode') != 'h2-probe':
        raise CheckpointError('not an h2-probe stage-1 checkpoint')
    if checkpoint.get('zero_api') is not True:
        raise CheckpointError('probe checkpoint is not zero-API')
    if checkpoint.get('policy_sha256') != policies.policy_sha256('h2-probe'):
        raise CheckpointError('probe checkpoint was produced under a different h2-probe policy digest')
    if checkpoint.get('root_sha256') != runner_h.seal_checkpoint_root(checkpoint):
        raise CheckpointError('probe checkpoint root hash mismatch (tampered or edited)')
    if (task_id is not None and checkpoint.get('task_id') != task_id) or (seed is not None and checkpoint.get('seed') != seed):
        raise CheckpointError('probe checkpoint does not bind this cell')
    return checkpoint


def stage_view(checkpoint):
    """Rebuild the Stage-1 record the live cuts consume, plus the T2 replay (pure; no model, no sandbox)."""
    trajectory = checkpoint.get('trajectory') or {}
    early = checkpoint.get('early_abort') or {}
    turns = list(trajectory.get('turns') or ())
    checks = list(trajectory.get('public_checks') or ())
    derived = {
        'exit_status': trajectory.get('exit_status'), 'actions': trajectory.get('actions'),
        'elapsed_seconds': trajectory.get('elapsed_seconds'), 'first_reply_tokens': early.get('first_reply_tokens'),
        'truncations': early.get('truncations') or 0, 'early_aborted': early.get('early_aborted'),
        'stage1_turn1_num_predict': early.get('turn1_num_predict'),
        'format_errors': sum(bool(turn.get('is_format_error')) for turn in turns),
        'repairs': (turns[-1].get('repairs') or 0) if turns else 0,
        'public_failures': sum(1 for check in checks if check.get('authoritative') and not policies.public_pass(check)),
        'public_hash_mismatches': sum(1 for check in checks if not check.get('authoritative')),
        'submission_sha256': (checkpoint.get('candidate') or {}).get('candidate_sha256'),
        'error_category': None, 'probe_stopped_reason': checkpoint.get('probe_stopped_reason'),
    }
    summary = {key: value for key, value in (checkpoint.get('stage_summary') or {}).items()}
    stage = derived | summary
    first = checkpoint.get('first_failure') or {}
    stage.update(turns=turns, public_checks=checks, write_sha256s=list(checkpoint.get('write_sha256s') or ()),
                 first_failure_evidence=first.get('evidence'), first_failure_snapshot=first.get('snapshot'),
                 first_failure_source_sha256=first.get('source_sha256'),
                 judged_sources=list(checkpoint.get('judged_sources') or ()),
                 solution_after_turn=list(checkpoint.get('solution_after_turn') or ()))
    replay = runner_h.replay_t2_window(stage)
    stage.update(har_t2_stall=replay['stall'], har_t2_passed=replay['passed'], har_t2_gate_skipped=False)
    stage.update(runner_h.latest_failure_view(replay))
    return stage, replay


def final_solution_bytes(checkpoint, cell_dir):
    """Hash-checked bytes of `solution.py` after the last turn that had one (None if never written)."""
    for item in reversed(checkpoint.get('solution_after_turn') or ()):
        if item.get('snapshot') and item.get('sha256'):
            return runner_h._candidate(Path(cell_dir), item['snapshot'], item['sha256'])
    return None


def load_statement(firewall, study, task_id):
    """Public statement and the staged public-binding digest (never stages the hidden suite)."""
    staged = firewall.stage_task(task_id, study=study, include_hidden=False)
    statement = read_json(staged.bundle / 'task.json')['statement']
    return statement, runner_h._public_binding_sha(staged)


# --------------------------------------------------------------------------------------------------
# verification cache (key = candidate bytes x public binding x verify_local LF digest)
# --------------------------------------------------------------------------------------------------

class VerificationCache:
    def __init__(self, path, binding_vl_sha=None):
        self.path = Path(path)
        self.vl_sha = binding_vl_sha or verify_local_lf_sha()
        self.entries = {}
        if self.path.is_file():
            data = read_json(self.path)
            if data.get('schema') != CACHE_SCHEMA:
                raise CampaignError('unrecognised verification cache schema')
            self.entries = dict(data.get('entries') or {})

    def key(self, candidate_sha, binding_sha):
        return f'{candidate_sha}:{binding_sha}:{self.vl_sha}'

    def get(self, candidate_sha, binding_sha):
        return self.entries.get(self.key(candidate_sha, binding_sha))

    def ensure(self, candidate_sha, binding_sha):
        key = self.key(candidate_sha, binding_sha)
        if key not in self.entries:
            self.entries[key] = {'candidate_sha256': candidate_sha, 'statement_binding_sha256': binding_sha,
                                 'verify_local_lf_sha256': self.vl_sha, 'ast': None, 'v1': None, 'v1_repeats': [],
                                 'borderline': False, 'v2': {}, 'created_utc': utc_now()}
        return self.entries[key]

    def save(self):
        atomic_write_json(self.path, {'schema': CACHE_SCHEMA, 'entries': self.entries})

    def digest(self):
        return canonical_sha256({'schema': CACHE_SCHEMA, 'entries': self.entries})


# --------------------------------------------------------------------------------------------------
# 2. pure offline replay
# --------------------------------------------------------------------------------------------------

def _tier(tokens):
    return 1 if type(tokens) is int and tokens <= TIER1_MAX_TOKENS else 2


def _tier2_failed_view(reason, v1=None):
    view = {'verifier': 'v2_tier2_diff', 'decision': 'escalate', 'reason': reason, 'v1': v1, 'disagreement': None}
    return view


def verification_for_verify_ea(stage, candidate_sha, cache, binding, seed):
    """(status, view, needs) mirroring `runner_h._run_h2_verification` for an H-P-Verify-EA candidate.

    status: 'ready' (view is the live `local['verification']`) or 'pending' (needs lists what must still run).
    """
    tokens = policies.token_count(stage.get('first_reply_tokens'))
    entry = cache.get(candidate_sha, binding) if cache is not None else None
    v1 = (entry or {}).get('v1')
    needs = []
    if _tier(tokens) == 1:
        if v1 is None:
            return 'pending', None, [{'kind': 'v1', 'tier': 1}]
        return 'ready', v1 | {'mode': 'H-P-Verify-EA', 'tier': 1}, needs
    ok, why = verify_local.tier2_eligible(stage)
    if ok and candidate_sha != stage.get('submission_sha256'):
        ok, why = False, 'submission_hash_mismatch'
    if not ok:
        return 'ready', _tier2_failed_view(f'not_tier2_eligible:{why}') | {'mode': 'H-P-Verify-EA', 'tier': 2}, needs
    if v1 is None:
        return 'pending', None, [{'kind': 'v1', 'tier': 2}, {'kind': 'v2', 'tier': 2}]
    if v1.get('decision') != 'accept':
        return 'ready', _tier2_failed_view(f"v1_failed:{v1.get('reason')}", v1) | {'mode': 'H-P-Verify-EA', 'tier': 2}, needs
    v2 = ((entry or {}).get('v2') or {}).get(str(seed))
    if v2 is None:
        return 'pending', None, [{'kind': 'v2', 'tier': 2}]
    return 'ready', v2 | {'mode': 'H-P-Verify-EA', 'tier': 2}, needs


def _prefix_decision_turn(stage, cut):
    """Index of the turn at which a prefix replay of `cut` first fails (else the last turn)."""
    turns = list(stage.get('turns') or ())
    prefix = {'truncations': 0, 'format_errors': 0, 'public_failures': 0, 'public_hash_mismatches': 0}
    first_tokens = policies.token_count(stage.get('first_reply_tokens'))
    for index, turn in enumerate(turns):
        check = turn.get('public_check_result')
        prefix.update(actions=turn.get('actions_used', 0), repairs=turn.get('repairs', 0),
                      elapsed_seconds=turn.get('elapsed_seconds_end'), first_reply_tokens=first_tokens,
                      turns=turns[:index + 1])
        prefix['truncations'] += turn.get('finish_reason') == 'length'
        prefix['format_errors'] += bool(turn.get('is_format_error'))
        prefix['public_failures'] += bool(check and check.get('authoritative') and not policies.public_pass(check))
        prefix['public_hash_mismatches'] += bool(check and not check.get('authoritative'))
        if policies._cut_failure(prefix, cut):
            return index
    return max(0, len(turns) - 1)


def boundary_info(stage, cut):
    """Outcome-blind boundary flag: a decision-relevant turn end within +-3.0 s of the elapsed limit, or a straddle."""
    limit = float(cut.max_seconds)
    turns = list(stage.get('turns') or ())
    flagged = []
    for index, turn in enumerate(turns[:_prefix_decision_turn(stage, cut) + 1]):
        start, end = turn.get('elapsed_seconds_start'), turn.get('elapsed_seconds_end')
        near = type(end) in (int, float) and abs(end - limit) <= BOUNDARY_BAND_SECONDS
        straddle = (type(start) in (int, float) and type(end) in (int, float) and start < limit < end)
        if near or straddle:
            flagged.append({'turn_index': turn.get('turn_index', index + 1), 'elapsed_start': start, 'elapsed_end': end,
                            'reason': 'straddle' if straddle else 'within_band'})
    return {'boundary': bool(flagged), 'limit_seconds': limit, 'band_seconds': BOUNDARY_BAND_SECONDS, 'turns': flagged}


def latency_row(policy, checkpoint, stage):
    """Turn-1 latency label: `measured_probe` when the probe's request equals the policy's, else `modeled` (bounded)."""
    tokens = policies.token_count(stage.get('first_reply_tokens'))
    censored = tokens is not None and tokens >= CENSOR_TOKENS
    cap = POLICY_TURN1_CAP[policy]
    per_turn = (checkpoint.get('timing') or {}).get('per_turn') or []
    first = per_turn[0] if per_turn else {}
    responses = (checkpoint.get('ollama') or {}).get('responses') or []
    raw = responses[0] if responses else {}
    count, eval_ns, prefill_ns = raw.get('eval_count'), raw.get('eval_duration'), raw.get('prompt_eval_duration')
    rate = (eval_ns / count / 1e9) if type(count) is int and count > 0 and type(eval_ns) is int else None
    prefill = (prefill_ns / 1e9) if type(prefill_ns) is int else None
    measured = {'turn1_gpu_seconds': first.get('gpu_seconds'), 'turn1_wall_seconds': first.get('wall_seconds')}
    same_request = cap == CENSOR_TOKENS or (tokens is not None and not censored and tokens < cap)
    if same_request:
        return {'label': 'measured_probe', 'censored': censored} | measured
    row = {'label': 'modeled', 'censored': censored, 'turn1_cap': cap, 'turn1_gpu_seconds_probe': measured['turn1_gpu_seconds'],
           'modeled_turn1_gpu_seconds': None}
    if rate is None or prefill is None:
        return row
    if cap < CENSOR_TOKENS:  # early-abort cap: the live Turn 1 is cut exactly at `cap` tokens
        point = prefill + cap * rate
        row['modeled_turn1_gpu_seconds'] = {'lower': point, 'upper': point, 'point': point, 'basis': f'prefill+{cap}*rate'}
    elif censored:  # true length unknown (>=1025, <=cap): bound it
        lower, upper = prefill + CENSOR_TOKENS * rate, prefill + cap * rate
        mixture = prefill + rate * (H1_CLASS_D_FULL_LENGTH_FRACTION * cap
                                    + (1 - H1_CLASS_D_FULL_LENGTH_FRACTION) * CENSOR_TOKENS)
        row['modeled_turn1_gpu_seconds'] = {
            'lower': lower, 'upper': upper, 'basis': f'prefill+[{CENSOR_TOKENS},{cap}]*rate',
            'h1_mixture_point': mixture,
            'h1_mixture_assumption': f'{H1_CLASS_D_FULL_LENGTH_FRACTION:.1%} at {cap} tokens, remainder at {CENSOR_TOKENS}'}
    return row


def _load_code(cell_dir, snapshot, sha):
    return runner_h._candidate(Path(cell_dir), snapshot, sha)


def replay_policy(policy, checkpoint, stage, *, cell_dir, statement, cache, binding, seed):
    """Replay one policy's Stage-1 decision (+ verification from the cache only); never executes anything."""
    cut_name = CUT_NAME[policy]
    cut = policies.local_cut(cut_name)
    cut_result = policies.evaluate_local_policy_cut({'local': stage}, cut_name)
    row = {'policy': policy, 'cut': cut_name, 'stage1_accepted': bool(cut_result['accepted']),
           'stage1_reason': cut_result['reason'], 'decision': 'escalate', 'reason': cut_result['reason'],
           'candidate_sha256': None, 'candidate_snapshot': None, 'needs': [], 'verification': None,
           'turn1_cap': POLICY_TURN1_CAP[policy], 'tier': None}
    row.update(boundary_info(stage, cut))
    row['latency'] = latency_row(policy, checkpoint, stage)
    row['censored'] = row['latency']['censored']
    row['first_reply_tokens'] = stage.get('first_reply_tokens')
    if not cut_result['accepted']:
        return row
    sha, snapshot = cut_result['source_sha256'], cut_result['snapshot']
    row.update(candidate_sha256=sha, candidate_snapshot=snapshot, tier=_tier(stage.get('first_reply_tokens')))
    kind = policies.verification_kind(policy)
    if kind is None:
        row.update(decision='accept', reason='accepted')
    elif kind == 'ast_veto':
        code = _load_code(cell_dir, snapshot, sha).decode('utf-8', errors='replace')
        ast_res = verify_local.ast_nested_loop_veto(code, statement)
        row.update(verification={'verifier': 'ast_veto', 'ast': ast_res},
                   decision='escalate' if ast_res['veto'] else 'accept',
                   reason=f"ast_veto:{ast_res['reason']}" if ast_res['veto'] else 'accepted')
    elif kind == 'v1_timing':
        entry = cache.get(sha, binding) if cache is not None else None
        v1 = (entry or {}).get('v1')
        if v1 is None:
            row.update(decision='pending', reason='pending_verification', needs=[{'kind': 'v1', 'tier': 1}])
        else:
            accepted = v1.get('decision') == 'accept'
            row.update(verification={'verifier': 'v1_timing', 'v1': v1}, decision='accept' if accepted else 'escalate',
                       reason='accepted' if accepted else f"v1_timing:{v1.get('reason')}")
    else:  # v2_verify (H-P-Verify-EA)
        status, view, needs = verification_for_verify_ea(stage, sha, cache, binding, seed)
        if status == 'pending':
            row.update(decision='pending', reason='pending_verification', needs=needs)
        else:
            accepted = view.get('decision') == 'accept'
            row.update(verification=view, decision='accept' if accepted else 'escalate',
                       reason='accepted' if accepted else f"{view.get('verifier')}:{view.get('reason')}")
    return row


def branch_inputs(checkpoint, stage, *, cell_dir, cache, binding, seed):
    """(status, local, source, needs): the exact `local` + candidate bytes both arms derive their trigger from."""
    cut_result = policies.evaluate_local_policy_cut({'local': stage}, 'H-P-Verify-EA')
    local = dict(stage)
    needs = []
    if cut_result['accepted']:
        status, view, needs = verification_for_verify_ea(stage, cut_result['source_sha256'], cache, binding, seed)
        if status == 'pending':
            return 'pending', None, None, needs
        local['verification'] = view
        source = _load_code(cell_dir, cut_result['snapshot'], cut_result['source_sha256'])
    else:
        source = final_solution_bytes(checkpoint, cell_dir)
    return 'ready', local, source, needs


def _branch_row(derived):
    eligibility = derived['eligibility']
    evidence = derived['prompt_evidence']
    return {'status': 'ready', 'eligible': bool(eligibility.eligible), 'trigger_kind': eligibility.trigger_kind,
            'attempted_kind': derived['trigger_kind'], 'skip_reason': eligibility.skip_reason,
            'would_skip_by_gate': bool(eligibility.would_skip_by_gate), 'predicates': dict(eligibility.predicates),
            'stall': eligibility.stall, 'statement_chars': eligibility.statement_chars,
            'first_reply_tokens': eligibility.first_reply_tokens, 'candidate_sha256': derived['cand_sha'],
            'evidence_source_sha256': derived['evidence_source_sha256'],
            'evidence_candidate_mismatch': derived['evidence_candidate_mismatch'], 'log': list(derived['log']),
            'evidence_sha256': canonical_sha256(evidence) if evidence else None}


def replay_branch_eligibility(checkpoint, stage, *, cell_dir, statement, cache, binding, seed):
    """`H-AR-Verify-Gated` and `R0` eligibility rows through the same `derive_stage1_trigger` the live arms use."""
    status, local, source, needs = branch_inputs(checkpoint, stage, cell_dir=cell_dir, cache=cache, binding=binding,
                                                 seed=seed)
    if status == 'pending':
        pending = {'status': 'pending', 'eligible': None, 'needs': needs}
        return {'H-AR-Verify-Gated': pending, 'R0': pending, 'r0_class': None}
    latest = runner_h.load_latest_failure_source(cell_dir, local)
    common = {'local': local, 'source': source, 'statement': statement, 'latest_failure_source': latest}
    gated = _branch_row(runner_h.derive_stage1_trigger(mode='H-AR-Verify-Gated', value_gate_enabled=True, **common))
    ungated = _branch_row(runner_h.derive_stage1_trigger(mode='R0', value_gate_enabled=False, **common))
    r0_class = ('primary' if gated['eligible'] else
                'exploratory' if ungated['eligible'] and gated['skip_reason'] == 'value_gate' else None)
    return {'H-AR-Verify-Gated': gated, 'R0': ungated, 'r0_class': r0_class}


def replay_probe_policies(checkpoint, *, cell_dir, statement, verification_cache=None, binding_sha256=None,
                          policy_names=REPLAY_POLICIES):
    """Pure offline replay of the five Stage-1 policies plus `H-AR`/`R0` eligibility from one probe checkpoint."""
    if checkpoint.get('mode') != 'h2-probe':
        raise CheckpointError('replay needs an h2-probe checkpoint')
    stage, t2 = stage_view(checkpoint)
    binding = binding_sha256 or checkpoint.get('public_binding_sha256')
    seed = checkpoint['seed']
    rows = {name: replay_policy(name, checkpoint, stage, cell_dir=cell_dir, statement=statement, cache=verification_cache,
                                binding=binding, seed=seed) for name in policy_names}
    tokens = policies.token_count(stage.get('first_reply_tokens'))
    result = {
        'schema': REPLAY_SCHEMA, 'task_id': checkpoint['task_id'], 'seed': seed,
        'checkpoint_root_sha256': checkpoint['root_sha256'], 'public_binding_sha256': binding,
        'first_reply_tokens': tokens, 'censored': bool(tokens is not None and tokens >= CENSOR_TOKENS),
        'probe_stopped_reason': stage.get('probe_stopped_reason'), 'exit_status': stage.get('exit_status'),
        'probe_error': stage.get('error_category'), 't2_replay': {k: v for k, v in t2.items() if k != 'latest_failure'},
        'judged_source_sha256s': [item['source_sha256'] for item in stage.get('judged_sources') or ()],
        'policies': rows,
        'branches': replay_branch_eligibility(checkpoint, stage, cell_dir=cell_dir, statement=statement,
                                              cache=verification_cache, binding=binding, seed=seed),
    }
    result['pending'] = [{'policy': name, 'candidate_sha256': row['candidate_sha256']} | need
                         for name, row in rows.items() for need in row['needs']]
    return result


# --------------------------------------------------------------------------------------------------
# 3. shared live verification executor
# --------------------------------------------------------------------------------------------------

def collect_verification_items(campaign, firewall, replays_by_cell, *, cache):
    """Unique AST/V1/V2 work, in registered probe order, from the replay rows' `needs` (outcome-blind)."""
    items = {}
    for (task_id, seed), replay in replays_by_cell.items():
        pending_rows = [row for row in replay['policies'].values() if row['needs']]
        if not pending_rows:
            continue
        cell_dir = campaign.cell_dir(task_id, seed)
        statement, binding = load_statement(firewall, campaign.study, task_id)
        checkpoint = load_probe_checkpoint(cell_dir, task_id=task_id, seed=seed)
        stage, _ = stage_view(checkpoint)
        for row in pending_rows:
            key = (row['candidate_sha256'], binding, seed)  # V1 is shared via the cache; V2 is per cell seed
            tier = 2 if any(need['kind'] == 'v2' for need in row['needs']) else 1
            if key in items:
                items[key]['tier'] = max(items[key]['tier'], tier)
                continue
            items[key] = {'task_id': task_id, 'seed': seed, 'candidate_sha256': row['candidate_sha256'],
                          'candidate_bytes': _load_code(cell_dir, row['candidate_snapshot'], row['candidate_sha256']),
                          'statement': statement, 'binding_sha256': binding, 'tier': tier, 'stage': stage,
                          'cell_dir': cell_dir}
    return list(items.values())


class LiveVerifier:
    """Default V1/V2 runners (real Docker sandbox and local Ollama); tests inject mocks instead."""

    def __init__(self, campaign, firewall, local_transport=None):
        self.campaign, self.firewall, self.local_transport = campaign, firewall, local_transport

    def v1(self, code, statement):
        return verify_local.run_timing_verification(code, statement)

    def v2(self, item, v1_result):
        task_id, seed, cell_dir = item['task_id'], item['seed'], item['cell_dir']
        staged = self.firewall.stage_task(task_id, study=self.campaign.study, include_hidden=False)
        base = cell_dir / 'campaign-verify'
        base.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix=f'v2-s{seed}-', dir=base))
        result = verify_local.run_tier2_diff_verification(
            item['candidate_bytes'], item['statement'],
            attempt2_runner=lambda a2_seed: runner_h._run_attempt2(task_id, staged, cell_dir, work, a2_seed,
                                                                   local_transport=self.local_transport),
            stage=item['stage'], seed=seed, skip_v1=True)
        result['v1'] = v1_result
        result['exec_seconds'] = round(float(result.get('exec_seconds') or 0.0) + float(v1_result.get('exec_seconds') or 0.0), 6)
        return result


def _host_snapshot():
    snapshot = {'cpu_count': os.cpu_count()}
    with contextlib.suppress(Exception):
        import psutil  # optional: host-load diagnostics only
        snapshot['cpu_percent'] = psutil.cpu_percent(interval=None)
    return snapshot


def run_shared_verifications(items, cache, *, lock_path=None, pause_paths=(), v1_runner=None, v2_runner=None,
                             zero_api=True):
    """One exclusive lane: AST (static) -> V1 per unique candidate -> V2 per V1-passing Tier-2 candidate.

    The pause sentinel is checked before every candidate and before every executing step; the cache is persisted
    atomically after EVERY item, so a resume never repeats a completed verification (and a stale `verify_local` digest
    keys different entries, so it can never be mistaken for a current one).
    """
    if zero_api is not True:
        raise runner_h.ZeroApiViolationError('the shared verification lane is zero-API only')
    if v1_runner is None or v2_runner is None:
        raise CampaignError('v1_runner and v2_runner are required (use LiveVerifier(...).v1 / .v2)')
    summary = {'status': 'complete', 'v1_run': 0, 'v2_run': 0, 'borderline_repeats': 0, 'cached': 0, 'pending': 0,
               'paused_by': None}
    lock = runner_h.exclusive_run_lock(Path(lock_path)) if lock_path else contextlib.nullcontext()
    with lock, runner_h.zero_api_scope():
        for index, item in enumerate(items):
            sha, binding, statement = item['candidate_sha256'], item['binding_sha256'], item['statement']
            entry = cache.ensure(sha, binding)
            code = item['candidate_bytes'].decode('utf-8', errors='replace')

            def paused():
                found = pause_requested(pause_paths)
                if found is not None:
                    summary.update(status='paused', paused_by=str(found), pending=len(items) - index)
                return found is not None

            if paused():
                return summary
            if entry['ast'] is None:  # static and deterministic
                entry['ast'] = verify_local.ast_nested_loop_veto(code, statement)
                cache.save()
            if entry['v1'] is None:
                if paused():
                    return summary
                entry['v1'] = v1_runner(code, statement) | {'host': _host_snapshot()}
                cache.save()
                summary['v1_run'] += 1
            else:
                summary['cached'] += 1
            v1 = entry['v1']
            low, high = V1_BORDERLINE_RANGE
            if v1.get('sandbox_ran') and low <= float(v1.get('max_case_exec_seconds') or 0.0) <= high:
                entry['borderline'] = True  # first measurement decides; repeats are sensitivity only
                while len(entry['v1_repeats']) < V1_BORDERLINE_REPEATS:
                    if paused():
                        cache.save()
                        return summary
                    repeat = v1_runner(code, statement)
                    entry['v1_repeats'].append({key: repeat.get(key) for key in
                                                ('decision', 'reason', 'max_case_exec_seconds', 'exec_seconds')})
                    cache.save()
                    summary['borderline_repeats'] += 1
            if item['tier'] == 2 and v1.get('decision') == 'accept' and str(item['seed']) not in entry['v2']:
                if paused():
                    return summary
                result = v2_runner(item, v1)
                clock = float(result.get('attempt2_coding_s') or 0.0)
                entry['v2'][str(item['seed'])] = result | {
                    'attempt2_clock_flag': bool(12.0 <= clock), 'host': _host_snapshot()}
                cache.save()
                summary['v2_run'] += 1
    return summary


# --------------------------------------------------------------------------------------------------
# replay over the whole campaign + sets
# --------------------------------------------------------------------------------------------------

def replay_campaign(campaign, firewall, cache, *, slicing=None):
    """Replay every probe cell (offline). Missing/errored probes are reported, never guessed."""
    slicing = slicing or load_slicing(campaign)
    replays, missing = {}, []
    for task_id, seed in probe_cells(slicing):
        cell_dir = campaign.cell_dir(task_id, seed)
        try:
            checkpoint = load_probe_checkpoint(cell_dir, task_id=task_id, seed=seed)
        except CheckpointError as error:
            missing.append({'task_id': task_id, 'seed': seed, 'error': str(error)})
            continue
        statement, binding = load_statement(firewall, campaign.study, task_id)
        replays[(task_id, seed)] = replay_probe_policies(checkpoint, cell_dir=cell_dir, statement=statement,
                                                         verification_cache=cache, binding_sha256=binding)
    return replays, missing


def select_branch_sets(replays, live12):
    """Deterministic, outcome-blind branch / exploratory / shadow selection (sections 9.2-9.4)."""
    primary = [cell for cell, replay in replays.items() if replay['branches']['r0_class'] == 'primary']
    exploratory = [cell for cell, replay in replays.items() if replay['branches']['r0_class'] == 'exploratory']
    ranked = ordered_cells(primary, PREFIX_BRANCH)
    branch_run, eligible_unrun = ranked[:CAP_BRANCH], ranked[CAP_BRANCH:]
    explore_ranked = ordered_cells(exploratory, PREFIX_EXPLORE)
    explore_run, explore_unrun = explore_ranked[:CAP_EXPLORE], explore_ranked[CAP_EXPLORE:]
    live_pairs = {(task, SEED_PRIMARY) for task in live12}
    tier2_v2_accepted = [cell for cell, replay in replays.items()
                         if (row := replay['policies']['H-P-Verify-EA'])['decision'] == 'accept' and row['tier'] == 2]
    shadow_pool = [cell for cell in dict.fromkeys([*branch_run, *tier2_v2_accepted]) if cell not in live_pairs]
    shadow_ranked = ordered_cells(shadow_pool, PREFIX_SHADOW)
    return {'branch_run': branch_run, 'eligible_unrun': eligible_unrun, 'explore_run': explore_run,
            'explore_unrun': explore_unrun, 'shadow_run': shadow_ranked[:CAP_SHADOW],
            'shadow_unmatched': shadow_ranked[CAP_SHADOW:],
            'caps': {'CAP_BRANCH': CAP_BRANCH, 'CAP_SHADOW': CAP_SHADOW, 'CAP_EXPLORE': CAP_EXPLORE}}


def r0_selection(sets):
    return ([{'task_id': t, 'seed': s, 'class': 'primary'} for t, s in sets['branch_run']]
            + [{'task_id': t, 'seed': s, 'class': 'exploratory'} for t, s in sets['explore_run']])


# --------------------------------------------------------------------------------------------------
# 4. zero-API R0 batch runner
# --------------------------------------------------------------------------------------------------

def r0_result_path(campaign, task_id, seed):
    return campaign.r0_dir / f'{task_id}-s{seed}' / 'r0_result.json'


def _valid_r0_result(path, checkpoint_root):
    if not path.is_file():
        return None
    result = read_json(path)
    body = {k: v for k, v in result.items() if k != 'result_sha256'}
    if result.get('result_sha256') != canonical_sha256(body) or result.get('checkpoint_root_sha256') != checkpoint_root:
        raise CampaignError(f'R0 result does not bind its checkpoint (stale or tampered): {path}')
    return result


def run_r0_branches(campaign, firewall, selection, cache, *, zero_api=True, local_transport=None, pause_paths=()):
    """Run `R0` from sealed Stage-1 checkpoints + the verification cache (never re-running Stage 1, never paid)."""
    if zero_api is not True:
        raise runner_h.ZeroApiViolationError('the R0 batch runner is zero-API only (pass zero_api=True)')
    summary = {'status': 'complete', 'ran': 0, 'skipped_done': 0, 'paused_by': None, 'results': []}
    with runner_h.exclusive_run_lock(campaign.lock_path), runner_h.zero_api_scope():
        for index, item in enumerate(selection):
            task_id, seed = item['task_id'], item['seed']
            cell_dir = campaign.cell_dir(task_id, seed)
            checkpoint = load_probe_checkpoint(cell_dir, task_id=task_id, seed=seed)
            path = r0_result_path(campaign, task_id, seed)
            done = _valid_r0_result(path, checkpoint['root_sha256'])
            if done is not None:
                summary['skipped_done'] += 1
                summary['results'].append(done)
                continue
            found = pause_requested(pause_paths)
            if found is not None:
                summary.update(status='paused', paused_by=str(found), pending=len(selection) - index)
                return summary
            statement, binding = load_statement(firewall, campaign.study, task_id)
            stage, _ = stage_view(checkpoint)
            status, local, source, needs = branch_inputs(checkpoint, stage, cell_dir=cell_dir, cache=cache,
                                                         binding=binding, seed=seed)
            if status == 'pending':
                raise CampaignError(f'R0 needs verification that is not cached for {task_id}@{seed}: {needs}')
            staged = firewall.stage_task(task_id, study=campaign.study, include_hidden=False)
            work = Path(tempfile.mkdtemp(prefix='r0-', dir=_ensure_dir(cell_dir / 'r0-branch')))
            ok, repaired, row = runner_h.run_r0_from_stage1(
                task_id=task_id, staged=staged, out=cell_dir, work=work,
                cell={'batch': campaign.batch, 'mode': 'R0', 'task_id': task_id, 'seed': seed}, local=local,
                source=source, local_transport=local_transport, statement=statement)
            repaired_sha = sha256_bytes(repaired) if (ok and repaired is not None) else None
            if repaired_sha:
                _write_once(path.parent / 'repaired.py', repaired)
            body = {'schema': SCHEMA, 'kind': 'r0_result', 'task_id': task_id, 'seed': seed, 'class': item['class'],
                    'checkpoint_root_sha256': checkpoint['root_sha256'], 'trigger_kind': row['trigger']['kind'],
                    'ok': bool(ok and repaired_sha), 'repaired_sha256': repaired_sha,
                    'repaired_file': 'repaired.py' if repaired_sha else None, 'row': row, 'zero_api': True,
                    'finished_utc': utc_now()}
            result = body | {'result_sha256': canonical_sha256(body)}
            atomic_write_json(path, result)
            summary['ran'] += 1
            summary['results'].append(result)
    return summary


def _ensure_dir(path):
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise CampaignError(f'immutable file differs: {path}')
        return
    runner_h._write_bytes(path, data, immutable=True)


# --------------------------------------------------------------------------------------------------
# 5. two-stage seals
# --------------------------------------------------------------------------------------------------

def _policy_digests():
    return {mode: policies.policy_sha256(mode) for mode in policies.MODES}


def _assist_digests():
    definition = reasoning_assist.definition()
    return {'prompt_sha256': definition['prompt_sha256'], 'definition_sha256': definition['definition_sha256'],
            'r0_delivery_template_sha256': sha256_text(runner_h.R0_DELIVERY_TEMPLATE)}


def build_seal1_body(campaign, slicing, replays, cache, sets, r0_results, *, expected_probes=PROBE_COUNT):
    cells = probe_cells(slicing)
    if len(cells) != expected_probes:
        raise SealError(f'expected {expected_probes} probe cells, slicing has {len(cells)}')
    missing = [cell for cell in cells if cell not in replays]
    if missing:
        raise SealError(f'{len(missing)} probe cell(s) have no checkpoint: cannot seal')
    errored = [cell for cell, replay in replays.items() if replay['probe_error']]
    pending = [cell for cell, replay in replays.items() if replay['pending']]
    if errored or pending:
        raise SealError(f'{len(errored)} probe error(s), {len(pending)} cell(s) with pending verification: cannot seal')
    run_set = {(i['task_id'], i['seed']) for i in r0_selection(sets)}
    if run_set != {cell for cell in r0_results}:
        raise SealError('every R0 cell of the registered run set must have a result before sealing')
    ordered_cells_ = sorted(replays)
    probes = []
    for cell in ordered_cells_:
        replay = replays[cell]
        probes.append({
            'task_id': cell[0], 'seed': cell[1], 'checkpoint_root_sha256': replay['checkpoint_root_sha256'],
            'first_reply_tokens': replay['first_reply_tokens'], 'censored': replay['censored'],
            'probe_stopped_reason': replay['probe_stopped_reason'], 'judged_source_sha256s': replay['judged_source_sha256s'],
            'policies': {name: {key: row[key] for key in ('decision', 'reason', 'candidate_sha256', 'boundary', 'censored',
                                                          'tier', 'stage1_accepted', 'stage1_reason')}
                         | {'latency_label': row['latency']['label']}
                         for name, row in replay['policies'].items()},
            'branches': {'r0_class': replay['branches']['r0_class'],
                         'H-AR-Verify-Gated': {k: v for k, v in replay['branches']['H-AR-Verify-Gated'].items()
                                               if k not in ('predicates',)},
                         'R0': {k: v for k, v in replay['branches']['R0'].items() if k not in ('predicates',)}}})
    triggers = [{'task_id': c[0], 'seed': c[1], 'r0_class': replays[c]['branches']['r0_class'],
                 'H-AR-Verify-Gated': {k: replays[c]['branches']['H-AR-Verify-Gated'][k]
                                       for k in ('eligible', 'trigger_kind', 'skip_reason', 'stall', 'candidate_sha256',
                                                 'evidence_sha256', 'would_skip_by_gate')},
                 } for c in ordered_cells_]
    cell_list = lambda cells_: [{'task_id': t, 'seed': s} for t, s in cells_]
    return {
        'schema': SEAL1_SCHEMA, 'lane': 'local', 'zero_api': True,
        'code': {'policy_sha256': _policy_digests(), 'assist': _assist_digests(), 'files': code_pins(),
                 'verify_local_lf_sha256': verify_local_lf_sha()},
        'slicing': {'manifest_sha256': slicing['manifest_sha256'], 'set_hashes': slicing['set_hashes'],
                    'slicing_sha256': slicing['slicing_sha256'], 'counts': slicing['counts']},
        'probes': probes, 'verification_cache_sha256': cache.digest(),
        'verification': {key: {'v1': (entry.get('v1') or {}).get('decision'), 'borderline': entry.get('borderline'),
                               'ast_veto': (entry.get('ast') or {}).get('veto'),
                               'v2': {seed: result.get('decision') for seed, result in (entry.get('v2') or {}).items()}}
                         for key, entry in sorted(cache.entries.items())},
        'triggers': triggers,
        'sets': {'branch_run': cell_list(sets['branch_run']), 'eligible_unrun': cell_list(sets['eligible_unrun']),
                 'explore_run': cell_list(sets['explore_run']), 'explore_unrun': cell_list(sets['explore_unrun']),
                 'shadow_run': cell_list(sets['shadow_run']), 'shadow_unmatched': cell_list(sets['shadow_unmatched']),
                 'caps': sets['caps']},
        'r0': [{'task_id': c[0], 'seed': c[1], 'class': r0_results[c]['class'], 'trigger_kind': r0_results[c]['trigger_kind'],
                'ok': r0_results[c]['ok'], 'repaired_sha256': r0_results[c]['repaired_sha256'],
                'result_sha256': r0_results[c]['result_sha256']} for c in sorted(r0_results)],
    }


def _append_seal_log(campaign, kind, seal_sha256):
    path = campaign.seal_log_path
    previous, seq = '0' * 64, 0
    if path.is_file():
        for line in path.read_text(encoding='utf-8').splitlines():
            entry = json.loads(line)
            previous, seq = entry['entry_sha256'], entry['seq']
    entry = {'seq': seq + 1, 'kind': kind, 'seal_sha256': seal_sha256, 'prev_entry_sha256': previous, 'utc': utc_now()}
    entry['entry_sha256'] = canonical_sha256(entry)
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(entry, sort_keys=True) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    return entry


def _write_seal(campaign, path, schema, body, kind):
    digest = canonical_sha256(body)
    if path.is_file():
        existing = read_json(path)
        if existing.get('seal_sha256') != digest:
            raise SealError(f'{path.name} already exists with a different digest: a sealed lane is never re-opened')
        return existing
    seal = {'schema': schema, 'body': body, 'seal_sha256': digest, 'sealed_utc': utc_now()}
    atomic_write_json(path, seal)
    _append_seal_log(campaign, kind, digest)
    return seal


def seal_local(campaign, slicing, replays, cache, sets, r0_results, *, expected_probes=PROBE_COUNT):
    """Seal-1: every probe replay decision, candidate SHA-256, cache digest, triggers, run sets, R0 outputs, set hashes."""
    body = build_seal1_body(campaign, slicing, replays, cache, sets, r0_results, expected_probes=expected_probes)
    return _write_seal(campaign, campaign.seal1_path, SEAL1_SCHEMA, body, 'seal1_local')


def seal_paid(campaign, paid_payload):
    """Seal-2: chains SEAL1 with the paid-lane outputs (B-live/B-Guard/assist/H-AR/leading-candidate digests)."""
    state = verify_seal(campaign)
    if not state['seal1']['valid']:
        raise SealError('Seal-1 is missing or invalid: the paid lane cannot be sealed')
    if not isinstance(paid_payload, dict) or not paid_payload:
        raise SealError('paid payload must be a non-empty mapping of digests')
    if any('hidden' in str(key).lower() for key in paid_payload):
        raise SealError('hidden-suite fields are never part of a seal')
    body = {'schema': SEAL2_SCHEMA, 'lane': 'paid', 'seal1_sha256': state['seal1']['sha256'], 'paid': paid_payload}
    return _write_seal(campaign, campaign.seal2_path, SEAL2_SCHEMA, body, 'seal2_paid')


def _check_seal_file(path, schema):
    if not path.is_file():
        return {'exists': False, 'valid': False, 'sha256': None, 'error': 'missing'}
    try:
        seal = read_json(path)
        valid = (seal.get('schema') == schema and canonical_sha256(seal['body']) == seal.get('seal_sha256'))
        return {'exists': True, 'valid': bool(valid), 'sha256': seal.get('seal_sha256'),
                'error': None if valid else 'body does not re-hash', 'body': seal.get('body')}
    except (OSError, ValueError, KeyError) as error:
        return {'exists': True, 'valid': False, 'sha256': None, 'error': f'unreadable: {error}'}


def _check_seal_log(campaign):
    path = campaign.seal_log_path
    if not path.is_file():
        return {'valid': True, 'entries': []}
    previous, entries = '0' * 64, []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        entry = json.loads(line)
        body = {k: v for k, v in entry.items() if k != 'entry_sha256'}
        if (entry.get('seq') != number or entry.get('prev_entry_sha256') != previous
                or canonical_sha256(body) != entry.get('entry_sha256')):
            return {'valid': False, 'entries': entries, 'error': f'seal log broken at entry {number}'}
        previous = entry['entry_sha256']
        entries.append(entry)
    return {'valid': True, 'entries': entries}


def verify_seal(campaign):
    """Re-hash both seals, their chain (SEAL2 embeds SEAL1) and the append-only log. Never raises on invalid input."""
    one = _check_seal_file(campaign.seal1_path, SEAL1_SCHEMA)
    two = _check_seal_file(campaign.seal2_path, SEAL2_SCHEMA)
    log = _check_seal_log(campaign)
    chained = bool(one['valid'] and two['valid'] and (two.get('body') or {}).get('seal1_sha256') == one['sha256'])
    logged = bool(log['valid'] and {(e['kind'], e['seal_sha256']) for e in log['entries']}
                  >= {pair for pair, ok in ((('seal1_local', one['sha256']), one['valid']),
                                            (('seal2_paid', two['sha256']), two['valid'])) if ok})
    ready = bool(one['valid'] and two['valid'] and chained and logged)
    for item in (one, two):
        item.pop('body', None)
    return {'seal1': one, 'seal2': two, 'chained': chained, 'log_valid': log['valid'], 'logged': logged, 'ready': ready}


def assert_ready_for_hidden_scoring(campaign):
    """Fail closed unless BOTH seals exist, re-hash, chain, and appear in the append-only log."""
    state = verify_seal(campaign)
    if not state['ready']:
        raise SealGateError(f"hidden scoring refused: seal1={state['seal1']['valid']} seal2={state['seal2']['valid']} "
                            f"chained={state['chained']} log={state['logged']}")
    return state


# --------------------------------------------------------------------------------------------------
# CLI (daytime lane: every subcommand is --zero-api; there is no path to a hidden judge here)
# --------------------------------------------------------------------------------------------------

def _load_results(campaign, sets):
    results = {}
    for item in r0_selection(sets):
        cell = (item['task_id'], item['seed'])
        path = r0_result_path(campaign, *cell)
        if path.is_file():
            results[cell] = read_json(path)
    return results


def _cells_json(cells):
    return [{'task_id': t, 'seed': s} for t, s in cells]


def status(campaign, firewall):
    slicing = load_slicing(campaign) if campaign.slicing_path.is_file() else None
    out = {'campaign_root': str(campaign.root), 'sliced': slicing is not None}
    if slicing is not None:
        cache = VerificationCache(campaign.cache_path)
        replays, missing = replay_campaign(campaign, firewall, cache, slicing=slicing)
        out.update(probes_total=len(probe_cells(slicing)), probes_complete=len(replays), probes_missing=len(missing),
                   pending_verification=sum(bool(r['pending']) for r in replays.values()),
                   cache_entries=len(cache.entries))
        if not out['pending_verification'] and replays:
            sets = select_branch_sets(replays, slicing['live12'])
            results = _load_results(campaign, sets)
            out.update(branch_run=len(sets['branch_run']), eligible_unrun=len(sets['eligible_unrun']),
                       explore_run=len(sets['explore_run']), r0_done=len(results),
                       r0_total=len(r0_selection(sets)))
    seals = verify_seal(campaign)
    out['seals'] = {'seal1': seals['seal1']['valid'], 'seal2': seals['seal2']['valid'], 'ready_for_scoring': seals['ready']}
    out['pause_requested'] = pause_requested(campaign.pause_paths()) is not None
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('slice', 'verify', 'replay', 'r0', 'seal-local', 'status'):
        sub = commands.add_parser(name)
        sub.add_argument('--zero-api', action='store_true', help='required: the daytime campaign never touches the API')
        sub.add_argument('--study', type=Path)
        sub.add_argument('--batch', default='h2')
        sub.add_argument('--campaign-dir', type=Path)
        sub.add_argument('--pause-file', type=Path)
        sub.add_argument('--allowlist', default=DEFAULT_ALLOWLIST, type=Path)
        sub.add_argument('--reservation', default=DEFAULT_RESERVATION, type=Path)
        if name == 'slice':
            sub.add_argument('--manifest', required=True, type=Path)
            sub.add_argument('--stratum-field')
    args = parser.parse_args(argv)
    if not args.zero_api:
        parser.error('--zero-api is required: the daytime campaign is $0 and has no paid or hidden path')
    campaign = Campaign.open(args.study, args.batch, args.campaign_dir)
    firewall = Firewall(args.allowlist, args.reservation)
    pause = campaign.pause_paths(args.pause_file)
    if args.command == 'slice':
        slicing = slice_h2_reserve(args.manifest, firewall=firewall, stratum_field=args.stratum_field)
        atomic_write_json(campaign.slicing_path, slicing)
        atomic_write_json(campaign.root / 'probe_manifest.json', probe_manifest(slicing))
        result = {'slicing_sha256': slicing['slicing_sha256'], 'set_hashes': slicing['set_hashes'],
                  'counts': slicing['counts'], 'probes': len(slicing['probes'])}
    elif args.command == 'status':
        result = status(campaign, firewall)
    else:
        slicing = load_slicing(campaign)
        cache = VerificationCache(campaign.cache_path)
        replays, missing = replay_campaign(campaign, firewall, cache, slicing=slicing)
        if args.command == 'verify':
            items = collect_verification_items(campaign, firewall, replays, cache=cache)
            live = LiveVerifier(campaign, firewall)
            result = run_shared_verifications(items, cache, lock_path=campaign.lock_path, pause_paths=pause,
                                              v1_runner=live.v1, v2_runner=live.v2)
            result['items'] = len(items)
        else:
            sets = select_branch_sets(replays, slicing['live12'])
            if args.command == 'replay':
                atomic_write_json(campaign.replay_path, {'schema': REPLAY_SCHEMA, 'missing': missing, 'cells': [
                    replay for _, replay in sorted(replays.items())]})
                atomic_write_json(campaign.sets_path, {k: (_cells_json(v) if isinstance(v, list) else v)
                                                       for k, v in sets.items()})
                result = {'replayed': len(replays), 'missing': len(missing), 'pending': sum(bool(r['pending']) for r in replays.values()),
                          'branch_run': len(sets['branch_run']), 'explore_run': len(sets['explore_run'])}
            elif args.command == 'r0':
                if any(r['pending'] for r in replays.values()):
                    raise CampaignError('run `verify` to completion before `r0`')
                result = run_r0_branches(campaign, firewall, r0_selection(sets), cache, zero_api=True, pause_paths=pause)
                result['results'] = len(result['results'])
            else:  # seal-local
                if any(r['pending'] for r in replays.values()):
                    raise CampaignError('run `verify` to completion before `seal-local`')
                seal = seal_local(campaign, slicing, replays, cache, sets, _load_results(campaign, sets))
                result = {'seal1_sha256': seal['seal_sha256']}
    print(json.dumps(result, indent=2, sort_keys=True, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
