"""Condition F contract-guided active verification gate.

Builds on ``enhanced_de.d2_contract`` with four required harness fixes and
targeted improvements for local-agent repair uptake:

1. Judge-calibrated timeouts (``judge_time_limit_s``, default 6.0 s) with
   explicit separation of hard timeouts, near-limit timeouts, runtime errors,
   and semantic contract violations.
2. In-sandbox stress generation: runs the bank's ``gen_stress`` inside a
   throwaway Docker container and pipes each generated input directly to the
   candidate, eliminating the 8 MB host-materialization drop (e.g. abc375_c).
3. Runtime-error diagnostics: preserves exit codes, signal diagnostics (e.g.
   SIGKILL/OOM, SIGSEGV, SIGXFSZ), and bounded stderr traceback tails.
4. Neutral provenance, quoted violated contract clauses, bounded clean previews,
   and reproducible ``/workspace/.verify/`` input data files (never check code).

Supported modes:
- ``property`` (primary Condition F): postconditions, metamorphic relations,
  RE, and judge-calibrated TLE; never reveals expected outputs.
- ``stress`` (control): crash/timeout only across the same inputs, no contract
  semantics.
- ``sham`` (control): runs the same ``property`` checks to decide whether to
  fire (matching repair opportunity), but delivers a neutral, content-free
  review note of similar length and writes no counterexample files.
- ``oracle`` (optional, labelled): bounded small-input differential oracle plus
  RE/TLE.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import signal
import subprocess
import time
import uuid
from pathlib import Path

from enhanced_de import d2_contract as d2
from guided_agent.checkers import outputs_match
from guided_agent.common import read_json, sha256_bytes, sha256_text

F_MODES = ('property', 'stress', 'sham', 'oracle')
F_DELIVERY_POLICIES = ('v1', 'v2')
V2_CAP_EXHAUSTED_NOTE = (
    '[Verification check] No further checks will be run in this attempt; '
    'the public tests remain authoritative.'
)

# Extend D2's safe builtins with pure value types/converters permitted by _check_module
# (notably `bytearray`, whose omission from d2._SAFE_BUILTINS broke arc191_d's API bank).
_F_SAFE_BUILTINS = d2._SAFE_BUILTINS + ' bytearray bin hex oct ascii complex hash'

_SUPPORTED_BANK_SCHEMAS = frozenset({'csc2108-d2-bank-v1', 'csc2108-f-bank-v1'})
_DEFAULT_STRESS_INPUT_CAP_BYTES = 32 << 20   # 32 MiB inside sandbox
_DEFAULT_MAX_WORKSPACE_FILE_BYTES = 12 << 20  # 12 MiB cap for /workspace/.verify/*.in
_DEFAULT_PREVIEW_CHARS = 2000
_DEFAULT_RENDER_CHARS = 450
_DEFAULT_RENDER_LINES = 12
_DEFAULT_STDERR_TAIL_BYTES = 4096
_DEFAULT_STDERR_RENDER_LINES = 20
_DEFAULT_STDERR_RENDER_CHARS = 1200
_DEFAULT_SMALL_WITNESS_BYTES = 4096
_DEFAULT_TLE_MARGIN = 1.15
_DEFAULT_MAX_TLE_PER_SUITE = 2
_DEFAULT_MAX_SHRINK_CANDIDATES = 8
_POST_HEADER_RE = re.compile(
    r'^\s*(?:[-*+]\s+|\d+[.)]\s+)?(?:\*\*|`)?(POST-[1-9][0-9]*)(?:\*\*|`)?[\s.:—–-]+(.*)$'
)


def load_bank(path: str | Path, statement: str | dict, *, task_id: str | None = None) -> dict:
    """Load a verification bank JSON and verify task identity, statement sha256, and AST safety.

    ``statement`` may be either the raw problem statement string or a task dict
    containing ``'statement'`` (and optionally ``'task_id'``).
    """
    bank_path = Path(path)
    bank = read_json(bank_path)
    if not isinstance(bank, dict):
        raise ValueError(f'Verification bank must be a JSON object: {bank_path}')

    schema = bank.get('schema')
    if schema not in _SUPPORTED_BANK_SCHEMAS:
        raise ValueError(f'Unsupported verification bank schema: {schema!r}')

    bank_task_id = bank.get('task_id')
    if not isinstance(bank_task_id, str) or not bank_task_id.strip():
        raise ValueError(f'Verification bank missing valid task_id: {bank_path}')

    if isinstance(statement, dict):
        stmt_text = statement.get('statement')
        expected_task = task_id if task_id is not None else statement.get('task_id')
    else:
        stmt_text = statement
        expected_task = task_id

    if not isinstance(stmt_text, str) or not stmt_text:
        raise ValueError('statement must be a non-empty string or task dict with "statement"')

    if expected_task is not None and bank_task_id != expected_task:
        raise ValueError(f'Bank task_id {bank_task_id!r} does not match expected task {expected_task!r}')

    expected_sha = sha256_text(stmt_text)
    bank_sha = bank.get('statement_sha256')
    if not isinstance(bank_sha, str) or bank_sha != expected_sha:
        raise ValueError(
            f'Bank statement_sha256 mismatch for {bank_task_id}: '
            f'bank={bank_sha!r} != statement={expected_sha!r}'
        )

    module_code = bank.get('module_code')
    if not isinstance(module_code, str) or not module_code.strip():
        raise ValueError(f'Verification bank missing module_code: {bank_path}')
    d2._check_module(module_code)

    if not isinstance(bank.get('contract_md'), str):
        raise ValueError(f'Verification bank missing contract_md: {bank_path}')

    return bank


def extract_post_clauses(contract_md: str) -> dict[str, str]:
    """Parse ``POST-k`` requirement clauses from a bank's semi-formal contract markdown."""
    clauses: dict[str, list[str]] = {}
    current_id: str | None = None
    for raw_line in (contract_md or '').replace('\r\n', '\n').splitlines():
        line = raw_line.rstrip()
        match = _POST_HEADER_RE.match(line)
        if match:
            current_id = match.group(1)
            body = match.group(2).strip()
            clauses[current_id] = [body] if body else []
            continue
        if current_id is not None:
            stripped = line.strip()
            if not stripped or stripped.startswith('#') or stripped.startswith('---'):
                current_id = None
            elif re.match(r'^\s*(?:[-*+]\s+|\d+[.)]\s+)', line):
                # New unrelated bullet ends the current POST clause.
                current_id = None
            else:
                clauses[current_id].append(stripped)
    return {
        post_id: ' '.join(parts).strip()
        for post_id, parts in clauses.items()
        if any(parts)
    }


def _run_sandbox(script_code: str, stdin_payload: dict, *, timeout: float = 30.0,
                 memory: str = '512m', tmpfs_mb: int = 64) -> object:
    """Run a trusted JSON dispatcher in a fresh throwaway container with no host mounts."""
    name = 'csc2108-f-' + uuid.uuid4().hex
    command = [
        'docker', 'run', '--rm', '-i', '--name', name, '--pull', 'never', '--network', 'none',
        '--read-only', '--user', '65534:65534', '--memory', memory, '--pids-limit', '64',
        '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
        '--tmpfs', f'/tmp:rw,noexec,nosuid,size={int(tmpfs_mb)}m',
        d2._IMAGE, 'python', '-I', '-c', script_code,
    ]
    payload = json.dumps(stdin_payload).encode('utf-8')
    try:
        result = subprocess.run(command, input=payload, capture_output=True, timeout=timeout)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        try:
            subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass
        raise
    except OSError as exc:
        raise d2.D2SandboxError(f'Could not start the F Docker dispatcher: {exc}') from exc
    if result.returncode:
        detail = result.stderr[-2000:].decode('utf-8', 'replace').strip()
        raise d2.D2SandboxError(f'F Docker dispatcher failed ({result.returncode}): {detail}')
    try:
        return json.loads(result.stdout)
    except (UnicodeError, ValueError) as exc:
        raise d2.D2SandboxError('F Docker dispatcher returned invalid JSON') from exc


def _dispatch(docker_runner, script_code: str, payload: dict, *, timeout: float,
              memory: str = '512m', tmpfs_mb: int = 64):
    if docker_runner is not None:
        return docker_runner(script_code, payload, timeout=timeout)
    return _run_sandbox(script_code, payload, timeout=timeout, memory=memory, tmpfs_mb=tmpfs_mb)


# ---------------------------------------------------------------------------
# Trusted container dispatchers (untrusted code travels ONLY over stdin JSON)
# ---------------------------------------------------------------------------

_F_CONTAINER_SUPPORT = r'''
import json
import math
import os
import resource
import signal
import subprocess
import sys
import tempfile
import time


def make_limits(fsize_bytes=32 << 20, cpu_seconds=None):
    def apply():
        resource.setrlimit(resource.RLIMIT_FSIZE, (fsize_bytes, fsize_bytes))
        if cpu_seconds is not None:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    return apply


def read_tail(handle, cap=4096):
    handle.seek(0, os.SEEK_END)
    size = handle.tell()
    handle.seek(max(0, size - cap))
    return handle.read(cap)


def read_capped(handle, cap=1 << 20):
    handle.seek(0)
    data = handle.read(cap + 1)
    return data[:cap], len(data) > cap


def capture_bytes(argv, data, timeout, cwd=None, fsize_bytes=32 << 20, out_cap=1 << 20, err_cap=4096):
    cpu_lim = max(2, int(math.ceil(timeout)) + 2)
    with tempfile.TemporaryFile(dir='/tmp') as stdout, tempfile.TemporaryFile(dir='/tmp') as stderr:
        started = time.monotonic()
        with subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
            cwd=cwd, start_new_session=True, preexec_fn=make_limits(fsize_bytes, cpu_lim),
        ) as proc:
            timed_out = False
            try:
                proc.communicate(data, timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
            elapsed = time.monotonic() - started
            rc = proc.returncode
            if timed_out or rc == -signal.SIGXCPU:
                return 'timeout', rc, elapsed, b'', read_tail(stderr, err_cap), False
        out_bytes, overflow = read_capped(stdout, out_cap)
        err_bytes = read_tail(stderr, err_cap)
        status = 'ok' if rc == 0 else 'error'
        return status, rc, elapsed, out_bytes, err_bytes, overflow
'''

_F_CANDIDATE_DISPATCHER = _F_CONTAINER_SUPPORT + r'''
import base64
from pathlib import Path

req = json.load(sys.stdin)
source = base64.b64decode(req['source_b64'], validate=True)
max_tle = int(req.get('max_tle_per_suite', 2))
tle_by_suite = {}
response = []
for case in req['cases']:
    suite = case.get('suite', 'small')
    if max_tle > 0 and tle_by_suite.get(suite, 0) >= max_tle:
        response.append({
            'status': 'skipped_tle_cap',
            'returncode': None,
            'elapsed_s': 0.0,
            'output': '',
            'stderr': '',
            'output_overflow': False,
        })
        continue
    with tempfile.TemporaryDirectory(dir='/tmp') as work:
        path = Path(work) / 'solution.py'
        path.write_bytes(source)
        status, rc, elapsed, out_b, err_b, overflow = capture_bytes(
            [sys.executable, '-I', str(path)],
            case['input'].encode('utf-8'),
            float(case['timeout']),
            cwd=work,
        )
    if status == 'timeout':
        tle_by_suite[suite] = tle_by_suite.get(suite, 0) + 1
    response.append({
        'status': status,
        'returncode': rc,
        'elapsed_s': round(elapsed, 4),
        'output': out_b.decode('utf-8', 'replace'),
        'stderr': err_b.decode('utf-8', 'replace'),
        'output_overflow': overflow,
    })
json.dump(response, sys.stdout)
'''

_F_STRESS_GEN_WORKER = (
    f'SAFE_IMPORTS = {d2._SAFE_IMPORTS!r}\nSAFE_BUILTINS = {_F_SAFE_BUILTINS!r}\n' + r'''
import __future__
import builtins
import hashlib
import importlib
import json
import os
import sys
from types import SimpleNamespace


def pure_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in SAFE_IMPORTS:
        raise ImportError(name)
    module = importlib.import_module(name)
    return SimpleNamespace(**{key: getattr(module, key) for key in SAFE_IMPORTS[name].split()})


req = json.load(sys.stdin)
allowed = {name: getattr(builtins, name) for name in SAFE_BUILTINS.split()}
allowed['__import__'] = pure_import
namespace = {'__builtins__': allowed, '__name__': 'd2_verification'}
out_dir = req['out_dir']
cap_bytes = int(req['stress_input_cap_bytes'])
max_cases = int(req['max_stress_cases'])
validate_stress = bool(req['validate_stress'])
preview_chars = int(req['preview_chars'])

try:
    exec(compile(req['module_code'], '<d2-module>', 'exec', flags=__future__.annotations.compiler_flag), namespace)
    raw = namespace['gen_stress'](int(req['stress_seed']))
    if not isinstance(raw, list):
        sys.stdout.write(json.dumps({'generator_status': 'invalid_result', 'generated': 0,
                                     'accepted': 0, 'dropped_too_large': 0, 'dropped_invalid': 0, 'cases': []}))
        sys.exit(0)
    accepted = []
    seen = set()
    dropped_large = 0
    dropped_invalid = 0
    validate_fn = namespace.get('validate_input') if validate_stress else None
    for item in raw[:8]:
        if len(accepted) >= max_cases:
            break
        if not isinstance(item, str) or not item.strip():
            dropped_invalid += 1
            continue
        try:
            raw_bytes = item.encode('utf-8')
        except UnicodeEncodeError:
            dropped_invalid += 1
            continue
        if len(raw_bytes) > cap_bytes:
            dropped_large += 1
            continue
        digest = hashlib.sha256(raw_bytes).hexdigest()
        if digest in seen:
            continue
        if validate_fn is not None:
            try:
                ok = validate_fn(item) is True
            except BaseException:
                ok = False
            if not ok:
                dropped_invalid += 1
                continue
        seen.add(digest)
        idx = len(accepted)
        file_path = os.path.join(out_dir, f'stress_in_{idx}.txt')
        with open(file_path, 'wb') as handle:
            handle.write(raw_bytes)
        accepted.append({
            'index': idx,
            'path': file_path,
            'bytes': len(raw_bytes),
            'sha256': digest,
            'preview': item[:preview_chars],
            'truncated': len(item) > preview_chars,
        })
    sys.stdout.write(json.dumps({
        'generator_status': 'ok',
        'generated': len(raw),
        'accepted': len(accepted),
        'dropped_too_large': dropped_large,
        'dropped_invalid': dropped_invalid,
        'cases': accepted,
    }))
except BaseException as error:
    sys.stdout.write(json.dumps({
        'generator_status': 'error',
        'error': type(error).__name__,
        'generated': 0,
        'accepted': 0,
        'dropped_too_large': 0,
        'dropped_invalid': 0,
        'cases': [],
    }))
'''
)

_F_STRESS_POST_WORKER = (
    f'SAFE_IMPORTS = {d2._SAFE_IMPORTS!r}\nSAFE_BUILTINS = {_F_SAFE_BUILTINS!r}\n' + r'''
import __future__
import builtins
import importlib
import json
import sys
from types import SimpleNamespace


def pure_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in SAFE_IMPORTS:
        raise ImportError(name)
    module = importlib.import_module(name)
    return SimpleNamespace(**{key: getattr(module, key) for key in SAFE_IMPORTS[name].split()})


req = json.load(sys.stdin)
with open(req['input_path'], 'r', encoding='utf-8', errors='replace') as fh:
    inp = fh.read()
with open(req['output_path'], 'r', encoding='utf-8', errors='replace') as fh:
    out = fh.read()

allowed = {name: getattr(builtins, name) for name in SAFE_BUILTINS.split()}
allowed['__import__'] = pure_import
namespace = {'__builtins__': allowed, '__name__': 'd2_verification'}
try:
    exec(compile(req['module_code'], '<d2-module>', 'exec', flags=__future__.annotations.compiler_flag), namespace)
    value = namespace['check_postconditions'](inp, out)
    response = json.dumps({'status': 'ok', 'value': value}, allow_nan=False)
except BaseException as error:
    response = json.dumps({'status': 'error', 'error': type(error).__name__})
sys.stdout.write(response)
'''
)

_F_STRESS_DISPATCHER = (
    _F_CONTAINER_SUPPORT
    + f'\nGEN_WORKER = {_F_STRESS_GEN_WORKER!r}\n'
    + f'POST_WORKER = {_F_STRESS_POST_WORKER!r}\n'
    + r'''
import base64
from pathlib import Path

req = json.load(sys.stdin)
source = base64.b64decode(req['source_b64'], validate=True)
stress_timeout = float(req['stress_timeout'])
judge_limit = float(req['judge_time_limit_s'])
gen_timeout = float(req.get('gen_timeout', 10.0))
postcond_timeout = float(req.get('postcond_timeout', 4.5))
check_post = bool(req.get('check_postconditions', False))
preview_chars = int(req.get('preview_chars', 2000))
max_return_input_bytes = int(req.get('max_return_input_bytes', 12 << 20))
fsize_bytes = int(req.get('fsize_bytes', 32 << 20))

with tempfile.TemporaryDirectory(dir='/tmp') as stress_dir:
    gen_payload = json.dumps({
        'module_code': req['module_code'],
        'stress_seed': req['stress_seed'],
        'out_dir': stress_dir,
        'stress_input_cap_bytes': req.get('stress_input_cap_bytes', 32 << 20),
        'max_stress_cases': req.get('max_stress_cases', 2),
        'validate_stress': req.get('validate_stress', True),
        'preview_chars': preview_chars,
    }).encode('utf-8')
    g_status, g_rc, _, g_out, _g_err, _ = capture_bytes(
        [sys.executable, '-I', '-c', GEN_WORKER],
        gen_payload,
        gen_timeout,
        fsize_bytes=max(fsize_bytes, int(req.get('stress_input_cap_bytes', 32 << 20)) + (4 << 20)),
    )
    if g_status != 'ok':
        json.dump({
            'generator_status': g_status,
            'generated': 0,
            'accepted': 0,
            'dropped_too_large': 0,
            'dropped_invalid': 0,
            'cases': [],
        }, sys.stdout)
        sys.exit(0)
    try:
        gen_meta = json.loads(g_out.decode('utf-8', 'replace'))
    except ValueError:
        json.dump({
            'generator_status': 'error',
            'generated': 0,
            'accepted': 0,
            'dropped_too_large': 0,
            'dropped_invalid': 0,
            'cases': [],
        }, sys.stdout)
        sys.exit(0)

    out_cases = []
    cpu_lim = max(2, int(math.ceil(stress_timeout)) + 2)
    for item in gen_meta.get('cases', []):
        in_path = Path(item['path'])
        out_path = Path(stress_dir) / f"stress_out_{item['index']}.txt"
        err_path = Path(stress_dir) / f"stress_err_{item['index']}.txt"
        with tempfile.TemporaryDirectory(dir='/tmp') as work:
            sol_path = Path(work) / 'solution.py'
            sol_path.write_bytes(source)
            with in_path.open('rb') as in_f, out_path.open('wb') as out_f, err_path.open('wb') as err_f:
                started = time.monotonic()
                with subprocess.Popen(
                    [sys.executable, '-I', str(sol_path)],
                    stdin=in_f, stdout=out_f, stderr=err_f,
                    cwd=work, start_new_session=True,
                    preexec_fn=make_limits(fsize_bytes, cpu_lim),
                ) as proc:
                    timed_out = False
                    try:
                        proc.wait(timeout=stress_timeout)
                    except subprocess.TimeoutExpired:
                        timed_out = True
                    finally:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        proc.wait()
                    elapsed = time.monotonic() - started
                    rc = proc.returncode

        if timed_out or rc == -signal.SIGXCPU:
            status = 'timeout'
        elif rc == 0:
            status = 'ok'
        else:
            status = 'error'

        out_size = out_path.stat().st_size if out_path.exists() else 0
        with out_path.open('rb') as out_f:
            out_preview = out_f.read(preview_chars * 4).decode('utf-8', 'replace')[:preview_chars]
        with err_path.open('rb') as err_f:
            err_tail = read_tail(err_f, 4096).decode('utf-8', 'replace')

        post_outcome = None
        if check_post and status == 'ok' and elapsed <= judge_limit:
            post_payload = json.dumps({
                'module_code': req['module_code'],
                'input_path': str(in_path),
                'output_path': str(out_path),
            }).encode('utf-8')
            p_status, _, _, p_out, _, _ = capture_bytes(
                [sys.executable, '-I', '-c', POST_WORKER],
                post_payload,
                postcond_timeout,
                fsize_bytes=fsize_bytes,
            )
            if p_status == 'ok':
                try:
                    post_outcome = json.loads(p_out.decode('utf-8', 'replace'))
                except ValueError:
                    post_outcome = {'status': 'error'}
            else:
                post_outcome = {'status': p_status}

        failed = (status != 'ok') or (elapsed > judge_limit) or (
            isinstance(post_outcome, dict) and post_outcome.get('status') == 'ok'
            and isinstance(post_outcome.get('value'), list) and len(post_outcome['value']) > 0
        )
        input_b64 = None
        if failed and item['bytes'] <= max_return_input_bytes and in_path.exists():
            input_b64 = base64.b64encode(in_path.read_bytes()).decode('ascii')

        for p in (in_path, out_path, err_path):
            try:
                p.unlink()
            except OSError:
                pass

        out_cases.append({
            'index': item['index'],
            'bytes': item['bytes'],
            'sha256': item['sha256'],
            'preview': item['preview'],
            'truncated': item['truncated'],
            'status': status,
            'returncode': rc,
            'elapsed_s': round(elapsed, 4),
            'output_bytes': out_size,
            'output_preview': out_preview,
            'stderr': err_tail,
            'post_outcome': post_outcome,
            'input_b64': input_b64,
        })

    json.dump({
        'generator_status': gen_meta.get('generator_status', 'ok'),
        'generated': gen_meta.get('generated', 0),
        'accepted': gen_meta.get('accepted', 0),
        'dropped_too_large': gen_meta.get('dropped_too_large', 0),
        'dropped_invalid': gen_meta.get('dropped_invalid', 0),
        'cases': out_cases,
    }, sys.stdout)
'''
)

_F_MODULE_WORKER = (
    f'SAFE_IMPORTS = {d2._SAFE_IMPORTS!r}\nSAFE_BUILTINS = {_F_SAFE_BUILTINS!r}\n'
    + d2._MODULE_WORKER.split("'\n", 2)[-1]
)

# Persistent worker for opt-in F2 batched pure-function checks inside the sandbox.
# Compiles the AST-verified module ONCE per worker process (avoiding per-case OS
# interpreter spawns), and RE-EXECUTES the compiled code object into a brand-new
# module namespace on EVERY request so zero module-level state (globals, caches,
# mutable defaults) can leak across cases. Per-case wall timeouts and SIGKILL
# process-group isolation + automatic restart are enforced by BatchClient.
# Frozen overnight F arms do NOT use this worker (use_batched_worker=False default).
_F_BATCH_MODULE_WORKER = (
    f'SAFE_IMPORTS = {d2._SAFE_IMPORTS!r}\nSAFE_BUILTINS = {_F_SAFE_BUILTINS!r}\n'
    + r'''
import __future__
import builtins
import importlib
import json
import sys
from types import SimpleNamespace


def pure_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in SAFE_IMPORTS:
        raise ImportError(name)
    module = importlib.import_module(name)
    return SimpleNamespace(**{key: getattr(module, key) for key in SAFE_IMPORTS[name].split()})


init_line = sys.stdin.readline()
if not init_line:
    sys.exit(0)
init_req = json.loads(init_line)
base_allowed = {name: getattr(builtins, name) for name in SAFE_BUILTINS.split()}
base_allowed['__import__'] = pure_import
try:
    code_obj = compile(
        init_req['module_code'], '<d2-module>', 'exec',
        flags=__future__.annotations.compiler_flag,
    )
    init_ns = {'__builtins__': dict(base_allowed), '__name__': 'd2_verification'}
    exec(code_obj, init_ns)
    sys.stdout.write(json.dumps({'status': 'ready'}) + '\n')
    sys.stdout.flush()
except BaseException as error:
    sys.stdout.write(json.dumps({'status': 'init_error', 'error': type(error).__name__}) + '\n')
    sys.stdout.flush()
    sys.exit(0)

while True:
    raw_line = sys.stdin.readline()
    if not raw_line:
        break
    try:
        item = json.loads(raw_line)
        namespace = {'__builtins__': dict(base_allowed), '__name__': 'd2_verification'}
        exec(code_obj, namespace)
        fn = namespace[item['function']]
        value = fn(*item['args'])
        reply = json.dumps({'status': 'ok', 'value': value}, allow_nan=False)
    except BaseException as error:
        reply = json.dumps({'status': 'error', 'error': type(error).__name__})
    sys.stdout.write(reply + '\n')
    sys.stdout.flush()
'''
)

_F_BATCH_CLIENT_SUPPORT = (
    _F_CONTAINER_SUPPORT
    + f'\nBATCH_WORKER = {_F_BATCH_MODULE_WORKER!r}\n'
    + r'''
import select


class BatchClient:
    """Manage one persistent isolated worker process with strict per-call timeout."""

    def __init__(self, module_code, max_line_bytes=1 << 20):
        self.module_code = module_code
        self.max_line_bytes = int(max_line_bytes)
        self.proc = None
        self.buf = b''

    def _kill(self):
        if self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                self.proc.wait(timeout=2)
            except Exception:
                pass
            for stream in (self.proc.stdin, self.proc.stdout):
                try:
                    if stream is not None:
                        stream.close()
                except Exception:
                    pass
            self.proc = None
        self.buf = b''

    def _read_line(self, timeout):
        deadline = time.monotonic() + float(timeout)
        fd = self.proc.stdout.fileno()
        while True:
            nl = self.buf.find(b'\n')
            if nl != -1:
                line = self.buf[:nl]
                self.buf = self.buf[nl + 1:]
                return 'ok', line
            if len(self.buf) > self.max_line_bytes:
                return 'overflow', b''
            rem = deadline - time.monotonic()
            if rem <= 0:
                return 'timeout', b''
            ready, _, _ = select.select([fd], [], [], rem)
            if not ready:
                return 'timeout', b''
            chunk = os.read(fd, 65536)
            if not chunk:
                return 'eof', b''
            self.buf += chunk

    def _ensure_started(self, init_timeout):
        if self.proc is not None and self.proc.poll() is None:
            return 'ok'
        self._kill()
        self.proc = subprocess.Popen(
            [sys.executable, '-I', '-c', BATCH_WORKER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=make_limits(32 << 20, None),
        )
        try:
            init_msg = (json.dumps({'module_code': self.module_code}) + '\n').encode('utf-8')
            self.proc.stdin.write(init_msg)
            self.proc.stdin.flush()
        except OSError:
            self._kill()
            return 'error'
        status, line = self._read_line(init_timeout)
        if status != 'ok':
            self._kill()
            return 'timeout' if status == 'timeout' else 'error'
        try:
            parsed = json.loads(line.decode('utf-8', 'replace'))
        except ValueError:
            self._kill()
            return 'error'
        if parsed.get('status') != 'ready':
            self._kill()
            return 'error'
        return 'ok'

    def call(self, function, args, timeout):
        per_t = float(timeout)
        st = self._ensure_started(max(per_t, 5.0))
        if st != 'ok':
            return {'status': st}
        try:
            msg = (json.dumps({'function': function, 'args': args}) + '\n').encode('utf-8')
            self.proc.stdin.write(msg)
            self.proc.stdin.flush()
        except OSError:
            self._kill()
            return {'status': 'error'}
        rstatus, line = self._read_line(per_t)
        if rstatus != 'ok':
            self._kill()
            return {'status': 'timeout' if rstatus == 'timeout' else 'error'}
        try:
            return json.loads(line.decode('utf-8', 'replace'))
        except ValueError:
            self._kill()
            return {'status': 'error'}

    def close(self):
        if self.proc is not None:
            try:
                if self.proc.stdin is not None:
                    self.proc.stdin.close()
            except Exception:
                pass
        self._kill()
'''
)

_F_PROPERTIES_DISPATCHER = (
    d2._CONTAINER_SUPPORT
    + f'\nWORKER = {_F_MODULE_WORKER!r}\n'
    + r'''
req = json.load(sys.stdin)
out = []
for case in req['cases']:
    payload = json.dumps({
        'code': req['module_code'],
        'function': 'check_postconditions',
        'args': [case['input'], case['output']],
    }).encode()
    status, raw, _ = capture([sys.executable, '-I', '-c', WORKER], payload, req['per_case_timeout'])
    if status != 'ok':
        out.append({'status': status})
    else:
        try:
            out.append(json.loads(raw))
        except (UnicodeError, ValueError):
            out.append({'status': 'error'})
json.dump(out, sys.stdout)
'''
)

_F_VALIDATE_DISPATCHER = (
    d2._CONTAINER_SUPPORT
    + f'\nWORKER = {_F_MODULE_WORKER!r}\n'
    + r'''
req = json.load(sys.stdin)
out = []
for inp in req['inputs']:
    payload = json.dumps({'code': req['module_code'], 'function': 'validate_input', 'args': [inp]}).encode()
    status, raw, _ = capture([sys.executable, '-I', '-c', WORKER], payload, req['per_case_timeout'])
    ok = False
    if status == 'ok':
        try:
            ok = json.loads(raw).get('value') is True
        except (UnicodeError, ValueError):
            ok = False
    ref = None
    if ok and req.get('with_reference'):
        rpayload = json.dumps({'code': req['module_code'], 'function': 'reference_small', 'args': [inp]}).encode()
        rstatus, rraw, _ = capture([sys.executable, '-I', '-c', WORKER], rpayload, req['per_case_timeout'])
        if rstatus == 'ok':
            try:
                parsed = json.loads(rraw)
                if parsed.get('status') == 'ok' and isinstance(parsed.get('value'), str):
                    ref = parsed['value']
            except (UnicodeError, ValueError):
                pass
    out.append({'valid': ok, 'ref_output': ref})
json.dump(out, sys.stdout)
'''
)

_F_PROPERTIES_BATCH_DISPATCHER = (
    _F_BATCH_CLIENT_SUPPORT
    + r'''
req = json.load(sys.stdin)
client = BatchClient(req['module_code'])
out = []
try:
    for case in req['cases']:
        out.append(client.call('check_postconditions', [case['input'], case['output']], req['per_case_timeout']))
finally:
    client.close()
json.dump(out, sys.stdout)
'''
)

_F_VALIDATE_BATCH_DISPATCHER = (
    _F_BATCH_CLIENT_SUPPORT
    + r'''
req = json.load(sys.stdin)
client = BatchClient(req['module_code'])
out = []
try:
    for inp in req['inputs']:
        res = client.call('validate_input', [inp], req['per_case_timeout'])
        ok = res.get('status') == 'ok' and res.get('value') is True
        ref = None
        if ok and req.get('with_reference'):
            rres = client.call('reference_small', [inp], req['per_case_timeout'])
            if rres.get('status') == 'ok' and isinstance(rres.get('value'), str):
                ref = rres['value']
        out.append({'valid': ok, 'ref_output': ref})
finally:
    client.close()
json.dump(out, sys.stdout)
'''
)


# ---------------------------------------------------------------------------
# Diagnostics, shrinking, selection, and rendering helpers
# ---------------------------------------------------------------------------

def _signal_note(returncode: int | None) -> str:
    if returncode is None:
        return ''
    if returncode >= 0:
        return ''
    sig = -returncode
    names = {
        9: 'SIGKILL (possibly out of memory)',
        11: 'SIGSEGV (segmentation fault)',
        25: 'SIGXFSZ (output size limit exceeded)',
        6: 'SIGABRT (aborted)',
        8: 'SIGFPE (floating-point exception)',
        24: 'SIGXCPU (CPU time limit exceeded)',
    }
    if sig in names:
        return f'killed by {names[sig]}'
    try:
        sig_name = signal.Signals(sig).name
        return f'killed by {sig_name}'
    except ValueError:
        return f'killed by signal {sig}'


def _stderr_tail(stderr: str, *, max_lines: int = _DEFAULT_STDERR_RENDER_LINES,
                 max_chars: int = _DEFAULT_STDERR_RENDER_CHARS) -> str:
    text = (stderr or '').replace('\r\n', '\n').strip()
    if not text:
        return ''
    lines = text.splitlines()
    clipped_lines = False
    if len(lines) > max_lines:
        lines = lines[-max_lines:]
        clipped_lines = True
    tail = '\n'.join(lines)
    if len(tail) > max_chars:
        tail = tail[-max_chars:]
        clipped_lines = True
    if clipped_lines:
        return f'... [earlier stderr omitted]\n{tail}'
    return tail


def _preview_text(text: str, *, max_chars: int = _DEFAULT_PREVIEW_CHARS) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars], True


def _format_block(text: str, *, total_bytes: int | None = None, truncated_already: bool = False,
                  saved_path: str | None = None, empty_label: str = '(empty)',
                  max_chars: int = _DEFAULT_RENDER_CHARS, max_lines: int = _DEFAULT_RENDER_LINES) -> str:
    if text == '' and not truncated_already and (total_bytes is None or total_bytes == 0):
        return empty_label
    normalized = text.replace('\r\n', '\n')
    has_unusual_ctrl = any(ord(ch) < 32 and ch not in ('\n', '\t') for ch in normalized[:max_chars])
    if not normalized.strip() or has_unusual_ctrl:
        shown = repr(normalized[:max_chars])
        if len(normalized) > max_chars or truncated_already:
            size_note = f'{total_bytes} bytes' if total_bytes is not None else f'{len(normalized)} chars'
            loc = f'; full data in {saved_path}' if saved_path else ''
            return f'{shown} ... [truncated, {size_note}{loc}]'
        return shown

    lines = normalized.splitlines()
    clipped = truncated_already
    shown_lines = lines
    if len(shown_lines) > max_lines:
        shown_lines = shown_lines[:max_lines]
        clipped = True
    body = '\n'.join(shown_lines)
    if len(body) > max_chars:
        body = body[:max_chars]
        clipped = True
    if clipped:
        size_parts = []
        if total_bytes is not None:
            size_parts.append(f'{total_bytes} bytes')
        if not truncated_already:
            size_parts.append(f'{len(lines)} lines')
        loc = f'; full input saved at {saved_path}' if saved_path else ''
        meta = ', '.join(size_parts)
        return f'{body}\n... [preview truncated: {meta}{loc}]'
    return body


def _should_run_in_sandbox_stress(bank: dict, use_in_sandbox_stress: bool | None) -> bool:
    if use_in_sandbox_stress is False:
        return False
    if not bank.get('module_code'):
        return False
    if use_in_sandbox_stress is True:
        return True
    if bank.get('stress_enabled', True):
        return True
    # Recover banks (like abc375_c) where old host materialization dropped >8 MB inputs.
    stress_stats = (bank.get('compilation_stats') or {}).get('stress') or {}
    if stress_stats.get('generator_status') in ('error', 'timeout'):
        return True
    if stress_stats.get('generated', 0) > stress_stats.get('accepted', 0):
        return True
    return False


def _generate_shrink_candidates(inp: str, *, max_candidates: int = _DEFAULT_MAX_SHRINK_CANDIDATES) -> list[str]:
    """Deterministic structural shrinks for competitive-programming stdin strings."""
    text = inp.replace('\r\n', '\n')
    lines = text.splitlines()
    candidates: list[str] = []
    seen = {text}

    def add(cand: str):
        if cand and len(cand) < len(text) and cand not in seen:
            seen.add(cand)
            candidates.append(cand)

    # 1. Leading count N followed by N lines (e.g. grid/array/edges)
    if len(lines) >= 3:
        first_tokens = lines[0].split()
        if first_tokens and re.fullmatch(r'[1-9][0-9]*', first_tokens[0]):
            n_val = int(first_tokens[0])
            if n_val == len(lines) - 1:
                for new_n in (1, 2, 3, max(1, n_val // 2)):
                    if 1 <= new_n < n_val:
                        header = ' '.join([str(new_n)] + first_tokens[1:])
                        add(header + '\n' + '\n'.join(lines[1:1 + new_n]) + '\n')
            # 2-line format: header N ..., line 2 has N tokens
    if len(lines) == 2:
        t0 = lines[0].split()
        t1 = lines[1].split()
        if t0 and re.fullmatch(r'[1-9][0-9]*', t0[0]):
            n_val = int(t0[0])
            if n_val == len(t1):
                for new_n in (1, 2, 3, max(1, n_val // 2)):
                    if 1 <= new_n < n_val:
                        header = ' '.join([str(new_n)] + t0[1:])
                        add(header + '\n' + ' '.join(t1[:new_n]) + '\n')
        # String on line 2 of length N
        if t0 and re.fullmatch(r'[1-9][0-9]*', t0[0]) and len(t1) == 1:
            n_val = int(t0[0])
            if n_val == len(t1[0]):
                for new_n in (1, 2, 3, max(1, n_val // 2)):
                    if 1 <= new_n < n_val:
                        header = ' '.join([str(new_n)] + t0[1:])
                        add(header + '\n' + t1[0][:new_n] + '\n')

    # 2. Halve large integers in short inputs
    tokens = re.findall(r'-?[0-9]+', text)
    if 1 <= len(tokens) <= 12:
        for factor in (2, 10):
            shrunk = re.sub(
                r'(?<![0-9])-?[0-9]{2,}',
                lambda m: str(int(m.group(0)) // factor),
                text,
            )
            add(shrunk + ('' if shrunk.endswith('\n') else '\n'))

    # 3. Line prefix truncation (generic fallback)
    if len(lines) >= 4:
        for keep in (2, len(lines) // 2):
            if 1 <= keep < len(lines):
                add('\n'.join(lines[:keep]) + '\n')

    candidates.sort(key=len)
    return candidates[:max_candidates]


def _failure_sort_key(failure: dict) -> tuple[int, int, str]:
    """Rank failures by actionability and interpretability, then smallest input."""
    reason = failure['reason']
    size = max(int(failure.get('input_bytes', 0)), int(failure.get('input2_bytes', 0)))
    small = size <= _DEFAULT_SMALL_WITNESS_BYTES
    has_tb = bool((failure.get('stderr_tail') or '').strip())
    if reason == 'TLE_NEAR_LIMIT':
        tier = 5
    elif reason == 'TLE':
        tier = 4
    elif small and reason == 'RE' and has_tb:
        tier = 0
    elif small and reason in ('oracle_mismatch', 'postcondition'):
        tier = 1
    elif small and reason == 'RE':
        tier = 1
    elif small and reason == 'metamorphic':
        tier = 2
    else:
        tier = 3
    return (tier, size, reason)


def _make_failure_record(*, reason: str, violation_kind: str, suite: str,
                         raw_input: bytes | None, input_preview: str, input_bytes: int,
                         input_sha256: str, input_truncated: bool,
                         output_preview: str = '', output_truncated: bool = False,
                         returncode: int | None = None, stderr: str = '',
                         elapsed_s: float | None = None, timeout: float | None = None,
                         judge_time_limit_s: float = 6.0, timeout_class: str | None = None,
                         post_id: str | None = None, post_text: str | None = None,
                         detail: str = '', relation: str | None = None,
                         raw_input2: bytes | None = None, input2_preview: str = '',
                         input2_bytes: int = 0, input2_sha256: str | None = None,
                         input2_truncated: bool = False, output2_preview: str = '',
                         expected_output: str | None = None) -> tuple[dict, dict[str, bytes | None]]:
    """Build a bounded JSON-serializable failure record plus optional raw input bytes."""
    tail = _stderr_tail(stderr) if stderr else ''
    sig_note = _signal_note(returncode)
    rec = {
        'reason': reason,
        'violation_kind': violation_kind,
        'timeout_class': timeout_class,
        'suite': suite,
        'input_bytes': input_bytes,
        'input_sha256': input_sha256,
        'input_preview': input_preview,
        'input_truncated': input_truncated,
        'output_preview': output_preview,
        'output_truncated': output_truncated,
        'returncode': returncode,
        'signal_note': sig_note,
        'stderr_tail': tail,
        'elapsed_s': elapsed_s,
        'timeout': timeout,
        'judge_time_limit_s': judge_time_limit_s,
        'post_id': post_id,
        'post_text': post_text,
        'detail': detail,
        'shrunk': False,
    }
    if relation is not None:
        rec.update({
            'relation': relation,
            'input2_bytes': input2_bytes,
            'input2_sha256': input2_sha256,
            'input2_preview': input2_preview,
            'input2_truncated': input2_truncated,
            'output2_preview': output2_preview,
        })
    if expected_output is not None:
        rec['expected_output'] = expected_output
    raw_pair = {'input1': raw_input, 'input2': raw_input2}
    return rec, raw_pair


# ---------------------------------------------------------------------------
# Core evaluation function
# ---------------------------------------------------------------------------

def evaluate_candidate(
    source_bytes: bytes,
    bank: dict,
    *,
    mode: str = 'property',
    judge_time_limit_s: float = 6.0,
    tle_margin: float = _DEFAULT_TLE_MARGIN,
    small_timeout: float | None = None,
    evaluate_all_pools: bool = True,
    pool_index: int = 0,
    use_in_sandbox_stress: bool | None = None,
    shrink_witness: bool = True,
    fire_on_near_limit: bool = False,
    include_metamorphic: bool = True,
    max_distinct_failures: int = 3,
    use_batched_worker: bool = False,
    max_tle_per_suite: int = _DEFAULT_MAX_TLE_PER_SUITE,
    max_workspace_file_bytes: int = _DEFAULT_MAX_WORKSPACE_FILE_BYTES,
    stress_input_cap_bytes: int = _DEFAULT_STRESS_INPUT_CAP_BYTES,
    docker_runner=None,
) -> dict:
    """Evaluate ``source_bytes`` against ``bank`` in isolated throwaway containers.

    Returns a dict containing ``passed``, ``first_failure``, ``first_failure_raw``,
    ``near_limit_cases``, ``counts``, ``max_elapsed_s``, and ``seconds``.
    """
    if mode not in F_MODES:
        raise ValueError(f'Unknown Condition F mode: {mode!r} (expected one of {F_MODES})')
    d2._positive_timeout(judge_time_limit_s)
    if not math.isfinite(tle_margin) or tle_margin < 1.0:
        raise ValueError('tle_margin must be finite and >= 1.0')
    if small_timeout is not None:
        d2._positive_timeout(small_timeout)

    eval_mode = 'property' if mode == 'sham' else mode
    started = time.monotonic()

    # Calibrate hard kill timeout against judge_time_limit_s.
    hard_stress_timeout = round(float(judge_time_limit_s) * float(tle_margin), 4)
    eff_small_limit = float(small_timeout) if small_timeout is not None else float(judge_time_limit_s)
    hard_small_timeout = round(eff_small_limit * float(tle_margin), 4)

    post_clauses = extract_post_clauses(bank.get('contract_md', ''))

    # Collect deduplicated small cases (all pools by default so pool 1/2 bugs aren't missed on pass 1).
    pools = bank.get('small_pools') or []
    small_cases: list[dict] = []
    seen_small: set[str] = set()
    if pools:
        selected_pools = pools if evaluate_all_pools else [pools[pool_index % len(pools)]]
        for pool in selected_pools:
            for case in pool:
                inp = case['input']
                if inp not in seen_small:
                    seen_small.add(inp)
                    small_cases.append(case)
        small_cases.sort(key=lambda c: len(c['input']))

    pairs = list(bank.get('metamorphic_pairs') or []) if (eval_mode == 'property' and include_metamorphic) else []
    run_sandbox_stress = _should_run_in_sandbox_stress(bank, use_in_sandbox_stress)
    host_stress = [] if run_sandbox_stress else (list(bank.get('stress_inputs') or []) if bank.get('stress_enabled') else [])

    # Build small + metamorphic (+ optional host-fallback stress) batch.
    cases_map: dict[str, tuple[str, float, float]] = {}  # inp -> (suite, soft_limit, hard_timeout)
    for inp in host_stress:
        cases_map[inp] = ('stress', float(judge_time_limit_s), hard_stress_timeout)
    for case in small_cases:
        cases_map[case['input']] = ('small', eff_small_limit, hard_small_timeout)
    for pair in pairs:
        for inp in (pair['input1'], pair['input2']):
            cases_map.setdefault(inp, ('metamorphic', eff_small_limit, hard_small_timeout))

    counts = {
        'small_ran': len(small_cases),
        'stress_ran': len(host_stress),
        'stress_generated': len(host_stress),
        'stress_dropped_large': 0,
        'stress_dropped_invalid': 0,
        'meta_ran': 0,
        're': 0,
        'tle': 0,
        'tle_near_limit': 0,
        'post_fail': 0,
        'meta_fail': 0,
        'oracle_mismatch': 0,
    }

    hard_failures: list[tuple[dict, dict[str, bytes | None]]] = []
    near_limit_failures: list[tuple[dict, dict[str, bytes | None]]] = []
    max_elapsed_s: float = 0.0
    results: dict[str, dict] = {}

    if cases_map:
        request_cases = [
            {'input': inp, 'timeout': hard_t, 'suite': suite}
            for inp, (suite, _soft_t, hard_t) in cases_map.items()
        ]
        payload = {
            'operation': 'candidate',
            'source_b64': base64.b64encode(source_bytes).decode('ascii'),
            'cases': request_cases,
            'max_tle_per_suite': max_tle_per_suite,
        }
        # Budget outer docker timeout conservatively (bounded by max_tle_per_suite for TLEs).
        n_suites = len({suite for suite, _, _ in cases_map.values()})
        outer_timeout = max(
            30.0,
            15.0 + min(
                sum(h + 0.15 for _, _, h in cases_map.values()),
                n_suites * max(1, max_tle_per_suite) * hard_stress_timeout + len(cases_map) * 0.5 + 15.0,
            ),
        )
        responses = d2._outcome_batch(
            _dispatch(docker_runner, _F_CANDIDATE_DISPATCHER, payload, timeout=outer_timeout),
            len(cases_map),
        )
        for (inp, (suite, soft_limit, hard_t)), res in zip(cases_map.items(), responses):
            status = res.get('status')
            if status == 'skipped_tle_cap':
                results[inp] = res
                if suite == 'small' and counts['small_ran'] > 0:
                    counts['small_ran'] -= 1
                continue
            if status not in ('ok', 'error', 'timeout'):
                raise d2.D2SandboxError(f'Unexpected F candidate status: {status!r}')
            results[inp] = res
            elapsed = res.get('elapsed_s')
            if isinstance(elapsed, (int, float)):
                max_elapsed_s = max(max_elapsed_s, float(elapsed))

            inp_bytes = inp.encode('utf-8')
            in_prev, in_trunc = _preview_text(inp)
            out_text = res.get('output', '') or ''
            out_prev, out_trunc = _preview_text(out_text)

            if status == 'timeout':
                counts['tle'] += 1
                hard_failures.append(_make_failure_record(
                    reason='TLE',
                    violation_kind='timeout',
                    timeout_class='hard_tle',
                    suite=suite,
                    raw_input=inp_bytes,
                    input_preview=in_prev,
                    input_bytes=len(inp_bytes),
                    input_sha256=sha256_bytes(inp_bytes),
                    input_truncated=in_trunc,
                    output_preview=out_prev,
                    output_truncated=out_trunc,
                    returncode=res.get('returncode'),
                    stderr=res.get('stderr', ''),
                    elapsed_s=float(elapsed) if isinstance(elapsed, (int, float)) else hard_t,
                    timeout=hard_t,
                    judge_time_limit_s=float(judge_time_limit_s),
                ))
            elif status == 'error':
                counts['re'] += 1
                hard_failures.append(_make_failure_record(
                    reason='RE',
                    violation_kind='runtime_error',
                    suite=suite,
                    raw_input=inp_bytes,
                    input_preview=in_prev,
                    input_bytes=len(inp_bytes),
                    input_sha256=sha256_bytes(inp_bytes),
                    input_truncated=in_trunc,
                    output_preview=out_prev,
                    output_truncated=out_trunc,
                    returncode=res.get('returncode'),
                    stderr=res.get('stderr', ''),
                    elapsed_s=float(elapsed) if isinstance(elapsed, (int, float)) else None,
                    timeout=hard_t,
                    judge_time_limit_s=float(judge_time_limit_s),
                ))
            elif isinstance(elapsed, (int, float)) and float(elapsed) > soft_limit:
                counts['tle_near_limit'] += 1
                near_limit_failures.append(_make_failure_record(
                    reason='TLE_NEAR_LIMIT',
                    violation_kind='timeout_near_limit',
                    timeout_class='near_limit',
                    suite=suite,
                    raw_input=inp_bytes,
                    input_preview=in_prev,
                    input_bytes=len(inp_bytes),
                    input_sha256=sha256_bytes(inp_bytes),
                    input_truncated=in_trunc,
                    output_preview=out_prev,
                    output_truncated=out_trunc,
                    returncode=res.get('returncode', 0),
                    stderr=res.get('stderr', ''),
                    elapsed_s=float(elapsed),
                    timeout=hard_t,
                    judge_time_limit_s=float(judge_time_limit_s),
                ))

    # Postconditions & metamorphic checks on small/metamorphic cases (property / sham modes).
    if eval_mode == 'property':
        if bank.get('property_enabled'):
            prop_cases = [
                {'input': inp, 'output': res['output']}
                for inp, res in results.items()
                if res.get('status') == 'ok'
            ]
            if prop_cases:
                d2._check_module(bank['module_code'])
                prop_timeout = min(eff_small_limit, 3.0)
                payload = {
                    'operation': 'properties',
                    'module_code': bank['module_code'],
                    'cases': prop_cases,
                    'per_case_timeout': prop_timeout,
                }
                prop_dispatcher = _F_PROPERTIES_BATCH_DISPATCHER if use_batched_worker else _F_PROPERTIES_DISPATCHER
                outcomes = d2._outcome_batch(
                    _dispatch(docker_runner, prop_dispatcher, payload,
                              timeout=d2._budget(len(prop_cases), prop_timeout)),
                    len(prop_cases),
                )
                for case, outcome in zip(prop_cases, outcomes):
                    violations = d2._post_violations(outcome)
                    if violations:
                        post_id, detail = violations[0]
                        counts['post_fail'] += 1
                        inp = case['input']
                        inp_bytes = inp.encode('utf-8')
                        in_prev, in_trunc = _preview_text(inp)
                        out_prev, out_trunc = _preview_text(case['output'])
                        hard_failures.append(_make_failure_record(
                            reason='postcondition',
                            violation_kind='semantic',
                            suite=cases_map[inp][0],
                            raw_input=inp_bytes,
                            input_preview=in_prev,
                            input_bytes=len(inp_bytes),
                            input_sha256=sha256_bytes(inp_bytes),
                            input_truncated=in_trunc,
                            output_preview=out_prev,
                            output_truncated=out_trunc,
                            returncode=0,
                            elapsed_s=results[inp].get('elapsed_s'),
                            judge_time_limit_s=float(judge_time_limit_s),
                            post_id=post_id,
                            post_text=post_clauses.get(post_id),
                            detail=detail,
                        ))

        for pair in pairs:
            first = results.get(pair['input1'])
            second = results.get(pair['input2'])
            if first and second and first.get('status') == 'ok' and second.get('status') == 'ok':
                counts['meta_ran'] += 1
                if not d2._relation_holds(pair['relation'], first['output'], second['output']):
                    counts['meta_fail'] += 1
                    b1 = pair['input1'].encode('utf-8')
                    b2 = pair['input2'].encode('utf-8')
                    p1, t1 = _preview_text(pair['input1'])
                    p2, t2 = _preview_text(pair['input2'])
                    o1, ot1 = _preview_text(first['output'])
                    o2, _ = _preview_text(second['output'])
                    pid = pair['post_id']
                    hard_failures.append(_make_failure_record(
                        reason='metamorphic',
                        violation_kind='semantic',
                        suite='metamorphic',
                        raw_input=b1,
                        input_preview=p1,
                        input_bytes=len(b1),
                        input_sha256=sha256_bytes(b1),
                        input_truncated=t1,
                        output_preview=o1,
                        output_truncated=ot1,
                        returncode=0,
                        judge_time_limit_s=float(judge_time_limit_s),
                        post_id=pid,
                        post_text=post_clauses.get(pid),
                        relation=pair['relation'],
                        raw_input2=b2,
                        input2_preview=p2,
                        input2_bytes=len(b2),
                        input2_sha256=sha256_bytes(b2),
                        input2_truncated=t2,
                        output2_preview=o2,
                    ))

    # Bounded differential oracle (explicitly labelled variant only).
    if eval_mode == 'oracle' and bank.get('oracle_enabled'):
        for case in small_cases:
            inp = case['input']
            expected = case.get('ref_output')
            res = results.get(inp)
            if (expected is not None and res and res.get('status') == 'ok'
                    and not outputs_match(res['output'], expected)):
                counts['oracle_mismatch'] += 1
                inp_bytes = inp.encode('utf-8')
                in_prev, in_trunc = _preview_text(inp)
                out_prev, out_trunc = _preview_text(res['output'])
                hard_failures.append(_make_failure_record(
                    reason='oracle_mismatch',
                    violation_kind='semantic',
                    suite='small',
                    raw_input=inp_bytes,
                    input_preview=in_prev,
                    input_bytes=len(inp_bytes),
                    input_sha256=sha256_bytes(inp_bytes),
                    input_truncated=in_trunc,
                    output_preview=out_prev,
                    output_truncated=out_trunc,
                    returncode=0,
                    elapsed_s=res.get('elapsed_s'),
                    judge_time_limit_s=float(judge_time_limit_s),
                    expected_output=expected,
                ))

    # Fix 2: In-sandbox stress generation & direct file-descriptor piping.
    if run_sandbox_stress:
        d2._check_module(bank['module_code'])
        stress_stats = (bank.get('compilation_stats') or {}).get('stress') or {}
        stress_seed = int(stress_stats.get('seed', 909))
        check_stress_post = bool(eval_mode == 'property' and bank.get('property_enabled'))
        gen_timeout = max(10.0, float(judge_time_limit_s) * 1.5)
        postcond_timeout = max(3.0, float(judge_time_limit_s) * 0.75)
        stress_payload = {
            'operation': 'stress',
            'module_code': bank['module_code'],
            'source_b64': base64.b64encode(source_bytes).decode('ascii'),
            'stress_seed': stress_seed,
            'validate_stress': bool(bank.get('validator_public_ok', True)),
            'max_stress_cases': 2,
            'gen_timeout': gen_timeout,
            'stress_timeout': hard_stress_timeout,
            'judge_time_limit_s': float(judge_time_limit_s),
            'check_postconditions': check_stress_post,
            'postcond_timeout': postcond_timeout,
            'stress_input_cap_bytes': int(stress_input_cap_bytes),
            'preview_chars': _DEFAULT_PREVIEW_CHARS,
            'max_return_input_bytes': int(max_workspace_file_bytes),
        }
        stress_outer = max(35.0, 15.0 + gen_timeout + 2 * (hard_stress_timeout + (postcond_timeout if check_stress_post else 0.0) + 1.0))
        stress_res = _dispatch(
            docker_runner, _F_STRESS_DISPATCHER, stress_payload,
            timeout=stress_outer, memory='1024m', tmpfs_mb=128,
        )
        if not isinstance(stress_res, dict) or not isinstance(stress_res.get('cases'), list):
            raise d2.D2SandboxError('F stress dispatcher returned an invalid response')
        counts['stress_generated'] += int(stress_res.get('generated', 0))
        counts['stress_dropped_large'] += int(stress_res.get('dropped_too_large', 0))
        counts['stress_dropped_invalid'] += int(stress_res.get('dropped_invalid', 0))
        stress_cases = stress_res['cases']
        counts['stress_ran'] += len(stress_cases)

        for item in stress_cases:
            status = item.get('status')
            if status not in ('ok', 'error', 'timeout'):
                raise d2.D2SandboxError(f'Unexpected F stress status: {status!r}')
            elapsed = item.get('elapsed_s')
            if isinstance(elapsed, (int, float)):
                max_elapsed_s = max(max_elapsed_s, float(elapsed))

            raw_b = base64.b64decode(item['input_b64']) if item.get('input_b64') else None
            in_prev = item.get('preview', '')
            in_bytes = int(item.get('bytes', len(in_prev.encode('utf-8'))))
            in_sha = item.get('sha256') or sha256_bytes(raw_b if raw_b is not None else in_prev.encode('utf-8'))
            in_trunc = bool(item.get('truncated', False))
            out_prev = item.get('output_preview', '')
            out_bytes = int(item.get('output_bytes', len(out_prev.encode('utf-8'))))
            out_trunc = out_bytes > len(out_prev.encode('utf-8'))

            if status == 'timeout':
                counts['tle'] += 1
                hard_failures.append(_make_failure_record(
                    reason='TLE',
                    violation_kind='timeout',
                    timeout_class='hard_tle',
                    suite='stress',
                    raw_input=raw_b,
                    input_preview=in_prev,
                    input_bytes=in_bytes,
                    input_sha256=in_sha,
                    input_truncated=in_trunc,
                    output_preview=out_prev,
                    output_truncated=out_trunc,
                    returncode=item.get('returncode'),
                    stderr=item.get('stderr', ''),
                    elapsed_s=float(elapsed) if isinstance(elapsed, (int, float)) else hard_stress_timeout,
                    timeout=hard_stress_timeout,
                    judge_time_limit_s=float(judge_time_limit_s),
                ))
            elif status == 'error':
                counts['re'] += 1
                hard_failures.append(_make_failure_record(
                    reason='RE',
                    violation_kind='runtime_error',
                    suite='stress',
                    raw_input=raw_b,
                    input_preview=in_prev,
                    input_bytes=in_bytes,
                    input_sha256=in_sha,
                    input_truncated=in_trunc,
                    output_preview=out_prev,
                    output_truncated=out_trunc,
                    returncode=item.get('returncode'),
                    stderr=item.get('stderr', ''),
                    elapsed_s=float(elapsed) if isinstance(elapsed, (int, float)) else None,
                    timeout=hard_stress_timeout,
                    judge_time_limit_s=float(judge_time_limit_s),
                ))
            elif isinstance(elapsed, (int, float)) and float(elapsed) > float(judge_time_limit_s):
                counts['tle_near_limit'] += 1
                near_limit_failures.append(_make_failure_record(
                    reason='TLE_NEAR_LIMIT',
                    violation_kind='timeout_near_limit',
                    timeout_class='near_limit',
                    suite='stress',
                    raw_input=raw_b,
                    input_preview=in_prev,
                    input_bytes=in_bytes,
                    input_sha256=in_sha,
                    input_truncated=in_trunc,
                    output_preview=out_prev,
                    output_truncated=out_trunc,
                    returncode=item.get('returncode', 0),
                    stderr=item.get('stderr', ''),
                    elapsed_s=float(elapsed),
                    timeout=hard_stress_timeout,
                    judge_time_limit_s=float(judge_time_limit_s),
                ))
            elif check_stress_post and isinstance(item.get('post_outcome'), dict):
                violations = d2._post_violations(item['post_outcome'])
                if violations:
                    post_id, detail = violations[0]
                    counts['post_fail'] += 1
                    hard_failures.append(_make_failure_record(
                        reason='postcondition',
                        violation_kind='semantic',
                        suite='stress',
                        raw_input=raw_b,
                        input_preview=in_prev,
                        input_bytes=in_bytes,
                        input_sha256=in_sha,
                        input_truncated=in_trunc,
                        output_preview=out_prev,
                        output_truncated=out_trunc,
                        returncode=0,
                        elapsed_s=float(elapsed) if isinstance(elapsed, (int, float)) else None,
                        judge_time_limit_s=float(judge_time_limit_s),
                        post_id=post_id,
                        post_text=post_clauses.get(post_id),
                        detail=detail,
                    ))

    # Select the most actionable, smallest witness.
    selected_pair = min(hard_failures, key=lambda pair: _failure_sort_key(pair[0]), default=None)
    if selected_pair is None and fire_on_near_limit and near_limit_failures:
        selected_pair = min(near_limit_failures, key=lambda pair: _failure_sort_key(pair[0]))

    first_failure = selected_pair[0] if selected_pair else None
    first_raw = selected_pair[1] if selected_pair else None

    # Optional deterministic witness shrinking (validated by validate_input, strictly bounded).
    if (shrink_witness and mode != 'sham' and first_failure is not None and first_raw is not None
            and first_raw.get('input1') is not None
            and first_failure['reason'] in ('RE', 'postcondition', 'oracle_mismatch')
            and 40 < first_failure['input_bytes'] <= _DEFAULT_SMALL_WITNESS_BYTES
            and bank.get('validator_public_ok') and bank.get('module_code')):
        shrunk = _try_shrink_witness(
            source_bytes=source_bytes,
            bank=bank,
            failure=first_failure,
            raw_input=first_raw['input1'],
            eval_mode=eval_mode,
            timeout=min(eff_small_limit, 2.0),
            post_clauses=post_clauses,
            use_batched_worker=use_batched_worker,
            docker_runner=docker_runner,
        )
        if shrunk is not None:
            first_failure, first_raw = shrunk

    distinct_failures: list[dict] = []
    if first_failure is not None and max_distinct_failures > 0:
        distinct_failures.append(first_failure)
        seen_keys = {(
            first_failure.get('reason'),
            first_failure.get('post_id'),
            first_failure.get('suite'),
            first_failure.get('relation'),
        )}
        for rec, _raw in sorted(hard_failures, key=lambda pair: _failure_sort_key(pair[0])):
            if len(distinct_failures) >= max_distinct_failures:
                break
            key = (rec.get('reason'), rec.get('post_id'), rec.get('suite'), rec.get('relation'))
            if key not in seen_keys:
                seen_keys.add(key)
                distinct_failures.append(rec)

    return {
        'mode': mode,
        'passed': first_failure is None,
        'first_failure': first_failure,
        'first_failure_raw': first_raw,
        'distinct_failures': distinct_failures,
        'near_limit_cases': [rec for rec, _ in near_limit_failures],
        'counts': counts,
        'max_elapsed_s': round(max_elapsed_s, 4),
        'seconds': round(time.monotonic() - started, 3),
    }


def _try_shrink_witness(*, source_bytes: bytes, bank: dict, failure: dict, raw_input: bytes,
                        eval_mode: str, timeout: float, post_clauses: dict[str, str],
                        use_batched_worker: bool = False,
                        docker_runner=None) -> tuple[dict, dict[str, bytes | None]] | None:
    """Try a small deterministic set of validated smaller inputs to localize a witness."""
    try:
        orig_text = raw_input.decode('utf-8')
    except UnicodeDecodeError:
        return None
    candidates = _generate_shrink_candidates(orig_text)
    if not candidates:
        return None

    need_ref = failure['reason'] == 'oracle_mismatch'
    val_dispatcher = _F_VALIDATE_BATCH_DISPATCHER if use_batched_worker else _F_VALIDATE_DISPATCHER
    prop_dispatcher = _F_PROPERTIES_BATCH_DISPATCHER if use_batched_worker else _F_PROPERTIES_DISPATCHER
    try:
        val_payload = {
            'operation': 'validate_batch',
            'module_code': bank['module_code'],
            'inputs': candidates,
            'per_case_timeout': min(timeout, 1.5),
            'with_reference': need_ref,
        }
        val_res = d2._outcome_batch(
            _dispatch(docker_runner, val_dispatcher, val_payload,
                      timeout=d2._budget(len(candidates) * (2 if need_ref else 1), min(timeout, 1.5))),
            len(candidates),
        )
        valid_cands = [
            (cand, item.get('ref_output'))
            for cand, item in zip(candidates, val_res)
            if item.get('valid') is True and (not need_ref or isinstance(item.get('ref_output'), str))
        ]
        if not valid_cands:
            return None

        cand_payload = {
            'operation': 'candidate',
            'source_b64': base64.b64encode(source_bytes).decode('ascii'),
            'cases': [{'input': c, 'timeout': timeout, 'suite': 'shrink'} for c, _ in valid_cands],
            'max_tle_per_suite': 1,
        }
        run_res = d2._outcome_batch(
            _dispatch(docker_runner, _F_CANDIDATE_DISPATCHER, cand_payload,
                      timeout=d2._budget(len(valid_cands), timeout)),
            len(valid_cands),
        )

        if failure['reason'] == 'RE':
            for (cand, _), res in zip(valid_cands, run_res):
                if res.get('status') == 'error':
                    b = cand.encode('utf-8')
                    p, t = _preview_text(cand)
                    op, ot = _preview_text(res.get('output', ''))
                    rec, raw_pair = _make_failure_record(
                        reason='RE', violation_kind='runtime_error', suite=failure['suite'],
                        raw_input=b, input_preview=p, input_bytes=len(b),
                        input_sha256=sha256_bytes(b), input_truncated=t,
                        output_preview=op, output_truncated=ot,
                        returncode=res.get('returncode'), stderr=res.get('stderr', ''),
                        elapsed_s=res.get('elapsed_s'), timeout=timeout,
                        judge_time_limit_s=failure['judge_time_limit_s'],
                    )
                    rec['shrunk'] = True
                    return rec, raw_pair

        elif failure['reason'] == 'oracle_mismatch' and eval_mode == 'oracle':
            for (cand, ref_out), res in zip(valid_cands, run_res):
                if res.get('status') == 'ok' and ref_out is not None and not outputs_match(res['output'], ref_out):
                    b = cand.encode('utf-8')
                    p, t = _preview_text(cand)
                    op, ot = _preview_text(res['output'])
                    rec, raw_pair = _make_failure_record(
                        reason='oracle_mismatch', violation_kind='semantic', suite=failure['suite'],
                        raw_input=b, input_preview=p, input_bytes=len(b),
                        input_sha256=sha256_bytes(b), input_truncated=t,
                        output_preview=op, output_truncated=ot,
                        returncode=0, elapsed_s=res.get('elapsed_s'),
                        judge_time_limit_s=failure['judge_time_limit_s'],
                        expected_output=ref_out,
                    )
                    rec['shrunk'] = True
                    return rec, raw_pair

        elif failure['reason'] == 'postcondition' and eval_mode == 'property':
            ok_cases = [
                {'input': cand, 'output': res['output'], 'elapsed_s': res.get('elapsed_s')}
                for (cand, _), res in zip(valid_cands, run_res)
                if res.get('status') == 'ok'
            ]
            if not ok_cases:
                return None
            prop_payload = {
                'operation': 'properties',
                'module_code': bank['module_code'],
                'cases': [{'input': c['input'], 'output': c['output']} for c in ok_cases],
                'per_case_timeout': min(timeout, 1.5),
            }
            outcomes = d2._outcome_batch(
                _dispatch(docker_runner, prop_dispatcher, prop_payload,
                          timeout=d2._budget(len(ok_cases), min(timeout, 1.5))),
                len(ok_cases),
            )
            target_post = failure.get('post_id')
            for case, outcome in zip(ok_cases, outcomes):
                violations = d2._post_violations(outcome)
                if not violations:
                    continue
                chosen = next((v for v in violations if v[0] == target_post), violations[0])
                post_id, detail = chosen
                b = case['input'].encode('utf-8')
                p, t = _preview_text(case['input'])
                op, ot = _preview_text(case['output'])
                rec, raw_pair = _make_failure_record(
                    reason='postcondition', violation_kind='semantic', suite=failure['suite'],
                    raw_input=b, input_preview=p, input_bytes=len(b),
                    input_sha256=sha256_bytes(b), input_truncated=t,
                    output_preview=op, output_truncated=ot,
                    returncode=0, elapsed_s=case.get('elapsed_s'),
                    judge_time_limit_s=failure['judge_time_limit_s'],
                    post_id=post_id, post_text=post_clauses.get(post_id), detail=detail,
                )
                rec['shrunk'] = True
                return rec, raw_pair
    except Exception:
        # Shrinking is best-effort and must never disturb the already-found witness.
        return None
    return None


# ---------------------------------------------------------------------------
# Note rendering & workspace file packaging
# ---------------------------------------------------------------------------

def _build_workspace_files(failure: dict, raw_pair: dict[str, bytes | None] | None,
                           delivery_idx: int, max_bytes: int) -> dict[str, bytes]:
    """Package failing input data only (never check code) for /workspace/.verify/."""
    if not raw_pair:
        return {}
    files: dict[str, bytes] = {}
    if failure['reason'] == 'metamorphic':
        b1, b2 = raw_pair.get('input1'), raw_pair.get('input2')
        if isinstance(b1, bytes) and len(b1) <= max_bytes and isinstance(b2, bytes) and len(b2) <= max_bytes:
            files[f'case{delivery_idx}_a.in'] = b1
            files[f'case{delivery_idx}_b.in'] = b2
    else:
        b1 = raw_pair.get('input1')
        if isinstance(b1, bytes) and len(b1) <= max_bytes:
            files[f'case{delivery_idx}.in'] = b1
    return files


def _render_failure_note(failure: dict, digest: str, saved_files: list[str], *, mode: str) -> str:
    """Render a neutral, actionable, reproducible verification note."""
    short_sha = (digest or 'unknown')[:12]
    reason = failure['reason']
    judge_limit = failure.get('judge_time_limit_s', 6.0)
    lines: list[str] = []

    if reason == 'oracle_mismatch' and mode == 'oracle':
        lines.append('[Verification check (bounded differential oracle): discrepancy detected (judge-public passed)]')
    elif reason == 'TLE':
        lines.append('[Verification check: performance timeout detected (statement-derived input; judge-public passed)]')
    elif reason == 'TLE_NEAR_LIMIT':
        lines.append('[Verification check: performance warning — near time limit (judge-public passed)]')
    elif reason == 'RE':
        lines.append('[Verification check: runtime error detected (statement-derived input; judge-public passed)]')
    else:
        lines.append('[Verification check: potential defect detected (statement-derived contract; judge-public passed)]')

    lines.append(f'Candidate: /workspace/solution.py (sha256: {short_sha})')

    if reason == 'postcondition':
        post_id = failure.get('post_id', 'POST')
        lines.append(f'Check: {post_id} (postcondition on {failure["suite"]} input)')
        if failure.get('post_text'):
            lines.append(f'Contract rule ({post_id}): {failure["post_text"][:400]}')
        lines.append(f'Diagnostic: {failure.get("detail", "")[:400]}')
    elif reason == 'metamorphic':
        post_id = failure.get('post_id', 'POST')
        rel = failure.get('relation', 'equal')
        lines.append(f'Check: {post_id} (metamorphic relation "{rel}" between input A and input B)')
        if failure.get('post_text'):
            lines.append(f'Contract rule ({post_id}): {failure["post_text"][:400]}')
        lines.append(f'Diagnostic: outputs violated required relation "{rel}" (output A vs output B).')
    elif reason == 'oracle_mismatch':
        lines.append(f'Check: bounded small-input specification oracle mismatch ({failure["suite"]} input)')
    elif reason == 'RE':
        rc = failure.get('returncode')
        sig_note = failure.get('signal_note') or ''
        rc_desc = f'exit code {rc}' if rc is not None else 'non-zero exit'
        if sig_note:
            rc_desc = f'{rc_desc} ({sig_note})'
        lines.append(f'Check: runtime error on {failure["suite"]} input ({rc_desc})')
    elif reason == 'TLE':
        t_lim = failure.get('timeout') or judge_limit
        lines.append(
            f'Check: time limit exceeded on {failure["suite"]} input '
            f'(exceeded {t_lim:g}s; judge limit {judge_limit:g}s; performance timeout, not a semantic check failure)'
        )
    elif reason == 'TLE_NEAR_LIMIT':
        elapsed = failure.get('elapsed_s')
        lines.append(
            f'Check: completed in {elapsed:g}s on {failure["suite"]} input '
            f'(judge limit {judge_limit:g}s; near-limit performance warning, not a semantic check failure)'
        )

    # Show input/output blocks.
    if reason == 'metamorphic':
        path_a = f'/workspace/.verify/{saved_files[0]}' if len(saved_files) >= 1 else None
        path_b = f'/workspace/.verify/{saved_files[1]}' if len(saved_files) >= 2 else None
        lines.append('--- input A ---')
        lines.append(_format_block(
            failure['input_preview'], total_bytes=failure['input_bytes'],
            truncated_already=failure['input_truncated'], saved_path=path_a,
        ))
        lines.append('--- your output A ---')
        lines.append(_format_block(
            failure['output_preview'], truncated_already=failure['output_truncated'],
            empty_label='(empty stdout)',
        ))
        lines.append('--- input B ---')
        lines.append(_format_block(
            failure['input2_preview'], total_bytes=failure['input2_bytes'],
            truncated_already=failure['input2_truncated'], saved_path=path_b,
        ))
        lines.append('--- your output B ---')
        lines.append(_format_block(
            failure['output2_preview'], empty_label='(empty stdout)',
        ))
    else:
        saved_path = f'/workspace/.verify/{saved_files[0]}' if saved_files else None
        lines.append('--- input ---')
        lines.append(_format_block(
            failure['input_preview'], total_bytes=failure['input_bytes'],
            truncated_already=failure['input_truncated'], saved_path=saved_path,
        ))
        if reason in ('postcondition', 'oracle_mismatch'):
            lines.append('--- your output ---')
            lines.append(_format_block(
                failure['output_preview'], truncated_already=failure['output_truncated'],
                empty_label='(empty stdout)',
            ))
        if reason == 'oracle_mismatch' and mode == 'oracle' and failure.get('expected_output') is not None:
            lines.append('--- expected output (bounded small-input oracle) ---')
            lines.append(_format_block(failure['expected_output'], empty_label='(empty stdout)'))
        if reason == 'RE':
            tail = failure.get('stderr_tail') or ''
            lines.append('--- stderr (tail) ---')
            if tail:
                lines.append(tail)
            else:
                sig_note = failure.get('signal_note') or ''
                rc = failure.get('returncode')
                lines.append(f'(no stderr output; exit code {rc}' + (f', {sig_note})' if sig_note else ')'))

    # Practical reproduction command.
    if reason == 'metamorphic' and len(saved_files) >= 2:
        lines.append(f'Reproduce A: python -I /workspace/solution.py < /workspace/.verify/{saved_files[0]}')
        lines.append(f'Reproduce B: python -I /workspace/solution.py < /workspace/.verify/{saved_files[1]}')
    elif saved_files:
        lines.append(f'Reproduce: python -I /workspace/solution.py < /workspace/.verify/{saved_files[0]}')
    else:
        lines.append(
            f'Note: input ({failure["input_bytes"]} bytes) exceeded the workspace file limit and was not saved '
            'under /workspace/.verify/; reproduce with a locally generated input of similar scale.'
        )

    lines.append(
        'Inspect the failure, edit /workspace/solution.py if needed, and retest with '
        'python -I /public/check.py as a separate command. '
        'Checks are statement-derived and fallible; if you verify your solution is correct, you may submit.'
    )
    return '\n'.join(lines)


def _render_cached_note(failure: dict, digest: str, saved_files: list[str], *, mode: str) -> str:
    """Short note for a repeated public pass on an unchanged candidate hash."""
    short_sha = (digest or 'unknown')[:12]
    if mode == 'sham':
        return (
            '[Verification check: unchanged candidate (judge-public passed)]\n'
            f'Candidate: /workspace/solution.py (sha256: {short_sha}) is unchanged since the previous check.\n'
            'No new check was run. Either edit /workspace/solution.py to fix any remaining edge-case or '
            'complexity issue and retest with python -I /public/check.py as a separate command, or submit if confident.'
        )
    reason = failure['reason']
    post_tag = f' ({failure["post_id"]})' if failure.get('post_id') else ''
    repro = ''
    if len(saved_files) == 1:
        repro = f' Saved failing input: /workspace/.verify/{saved_files[0]}.'
    elif len(saved_files) >= 2:
        repro = f' Saved failing inputs: /workspace/.verify/{saved_files[0]} and /workspace/.verify/{saved_files[1]}.'
    return (
        '[Verification check: cached result — candidate unchanged (judge-public passed)]\n'
        f'Candidate: /workspace/solution.py (sha256: {short_sha}) is unchanged since the previous check '
        f'(previous finding: {reason}{post_tag}).{repro}\n'
        'Modify /workspace/solution.py before retesting with python -I /public/check.py as a separate command, '
        'or submit if you believe the check is mistaken.'
    )


def _failure_one_liner(failure: dict) -> str:
    """Compact one-line summary of a prior failure for v2 unchanged-hash reminders."""
    reason = failure['reason']
    suite = failure.get('suite', 'small')
    if reason == 'postcondition':
        post_id = failure.get('post_id') or 'POST'
        detail = ' '.join((failure.get('detail') or '').split())
        return f'{post_id} failed on {suite} input' + (f' ({detail[:140]})' if detail else '')
    if reason == 'metamorphic':
        post_id = failure.get('post_id') or 'POST'
        rel = failure.get('relation') or 'equal'
        return f'{post_id} metamorphic relation "{rel}" failed'
    if reason == 'oracle_mismatch':
        return f'bounded small-input oracle mismatch on {suite} input'
    if reason == 'RE':
        rc = failure.get('returncode')
        sig_note = failure.get('signal_note') or ''
        rc_desc = f'exit code {rc}' if rc is not None else 'non-zero exit'
        if sig_note:
            rc_desc = f'{rc_desc}, {sig_note}'
        return f'runtime error on {suite} input ({rc_desc})'
    if reason == 'TLE':
        t_lim = failure.get('timeout') or failure.get('judge_time_limit_s', 6.0)
        return f'time limit exceeded on {suite} input (> {t_lim:g}s)'
    if reason == 'TLE_NEAR_LIMIT':
        elapsed = failure.get('elapsed_s')
        return f'near time limit on {suite} input ({elapsed:g}s)'
    return reason


def _render_v2_reminder_note(failure: dict, digest: str, saved_files: list[str], *,
                             mode: str, same_as_last: bool = True) -> str:
    """Neutral single reminder for an unchanged failing candidate under delivery_policy='v2'."""
    short_sha = (digest or 'unknown')[:12]
    ref_phrase = 'the last check' if same_as_last else 'an earlier check'
    if mode == 'sham':
        return (
            '[Verification check] '
            f'This is the same program as {ref_phrase} (sha {short_sha}); '
            'the earlier review reminder still applies: check boundary cases, indexing, and worst-case complexity '
            'against the problem statement. Edit /workspace/solution.py before retesting with '
            'python -I /public/check.py as a separate command, or submit if confident.'
        )
    summary = _failure_one_liner(failure)
    if failure['reason'] == 'metamorphic' and len(saved_files) >= 2:
        repro = (
            f'Reproduce: python -I /workspace/solution.py < /workspace/.verify/{saved_files[0]} '
            f'and python -I /workspace/solution.py < /workspace/.verify/{saved_files[1]}'
        )
    elif saved_files:
        repro = f'Reproduce: python -I /workspace/solution.py < /workspace/.verify/{saved_files[0]}'
    else:
        repro = 'Reproduce with a locally generated input of similar scale'
    return (
        '[Verification check] '
        f'This is the same program as {ref_phrase} (sha {short_sha}); '
        f'the earlier finding still applies: {summary}. '
        f'{repro}. '
        'Edit /workspace/solution.py before retesting with python -I /public/check.py as a separate command, '
        'or submit if you verify your solution is correct.'
    )


def _render_sham_note(digest: str, judge_time_limit_s: float) -> str:
    """Neutral, content-free review note of length comparable to a property-gate note."""
    short_sha = (digest or 'unknown')[:12]
    return (
        '[Verification check: independent review reminder (judge-public passed)]\n'
        f'Candidate: /workspace/solution.py (sha256: {short_sha})\n'
        'Passing the public examples does not guarantee correctness on hidden tests.\n'
        'Before submitting, carefully review /workspace/solution.py against the problem statement:\n'
        '- Verify minimum, maximum, and degenerate boundary inputs allowed by the constraints.\n'
        '- Check off-by-one indexing, tie-breaking, modular arithmetic, and output formatting.\n'
        f'- Confirm worst-case time and memory complexity fit within the {judge_time_limit_s:g}s judge time limit.\n'
        'If you find an issue, edit /workspace/solution.py and retest with python -I /public/check.py '
        'as a separate command. If you verify your solution is correct, you may submit.'
    )


# ---------------------------------------------------------------------------
# Public Gate Interface
# ---------------------------------------------------------------------------

class FGate:
    """Condition F active verification gate invoked after each authoritative public pass."""

    def __init__(
        self,
        bank: dict,
        *,
        mode: str,
        judge_time_limit_s: float = 6.0,
        max_deliveries: int = 3,
        delivery_policy: str = 'v1',
        max_fresh_deliveries: int | None = None,
        docker_runner=None,
        **options,
    ):
        if mode not in F_MODES:
            raise ValueError(f'Unknown Condition F mode: {mode!r} (expected one of {F_MODES})')
        if delivery_policy not in F_DELIVERY_POLICIES:
            raise ValueError(
                f'Unknown Condition F delivery_policy: {delivery_policy!r} '
                f'(expected one of {F_DELIVERY_POLICIES})'
            )
        d2._positive_timeout(judge_time_limit_s)
        if not isinstance(max_deliveries, int) or isinstance(max_deliveries, bool) or max_deliveries < 0:
            raise ValueError('max_deliveries must be a non-negative integer')
        if max_fresh_deliveries is not None and (
            not isinstance(max_fresh_deliveries, int)
            or isinstance(max_fresh_deliveries, bool)
            or max_fresh_deliveries < 0
        ):
            raise ValueError('max_fresh_deliveries must be a non-negative integer')

        self.bank = bank
        self.mode = mode
        self.delivery_policy = delivery_policy
        self.judge_time_limit_s = float(judge_time_limit_s)
        self.max_deliveries = int(max_deliveries)
        self.max_fresh_deliveries = (
            int(max_fresh_deliveries) if max_fresh_deliveries is not None else int(max_deliveries)
        )
        self.docker_runner = docker_runner
        self.options = dict(options)

        self._max_workspace_file_bytes = int(
            options.get('max_workspace_file_bytes', _DEFAULT_MAX_WORKSPACE_FILE_BYTES)
        )
        self._deliveries = 0
        self._fresh_deliveries = 0
        self._reminder_deliveries = 0
        self._reminded_hashes: set[str] = set()
        self._cap_notice_sent = False
        self._last_checked_digest: str | None = None
        self._cache: dict[str, dict] = {}
        self._runs: list[dict] = []

    def on_public_pass(self, source_bytes: bytes, digest: str) -> tuple[dict, str, dict]:
        """Run or reuse bounded verification after an authoritative public pass.

        Never raises into the caller: any sandbox error yields a silent gate plus
        a logged entry. Returns ``(entry, text, workspace_files)``.
        """
        seq = len(self._runs) + 1
        actual_digest = digest if isinstance(digest, str) and digest else sha256_bytes(source_bytes)
        is_v2 = self.delivery_policy == 'v2'

        # 1. Enforce delivery cap without launching containers.
        cap_reached = (
            self._fresh_deliveries >= self.max_fresh_deliveries
            if is_v2
            else self._deliveries >= self.max_deliveries
        )
        if cap_reached:
            text = ''
            cap_notice = False
            if is_v2 and not self._cap_notice_sent and self.max_fresh_deliveries > 0:
                text = V2_CAP_EXHAUSTED_NOTE
                self._cap_notice_sent = True
                cap_notice = True
            entry = {
                'seq': seq,
                'mode': self.mode,
                'delivery_policy': self.delivery_policy,
                'source_sha256': actual_digest,
                'fired': False,
                'reason': 'delivery_cap_reached',
                'violation_kind': None,
                'passed': None,
                'cached': False,
                'suppressed_by_cap': True,
                'cap_notice': cap_notice,
                'delivery_kind': 'cap_notice' if cap_notice else 'silent_cap',
                'delivery_index': None,
                'delivery_count': self._deliveries,
                'max_deliveries': self.max_deliveries,
                'fresh_delivery_index': None,
                'fresh_deliveries': self._fresh_deliveries,
                'max_fresh_deliveries': self.max_fresh_deliveries,
                'judge_time_limit_s': self.judge_time_limit_s,
                'counts': None,
                'max_elapsed_s': None,
                'first_failure': None,
                'near_limit_cases': [],
                'workspace_files_written': [],
                'delivered_text_chars': len(text),
                'seconds': 0.0,
                'sandbox_error': None,
            }
            self._runs.append(entry)
            return entry, text, {}

        # 2. Same-hash re-gate uses cached evaluation result.
        if actual_digest in self._cache:
            cached = self._cache[actual_digest]
            failure = cached['first_failure']
            same_as_last = actual_digest == self._last_checked_digest
            self._last_checked_digest = actual_digest
            if failure is None:
                entry = {
                    'seq': seq,
                    'mode': self.mode,
                    'delivery_policy': self.delivery_policy,
                    'source_sha256': actual_digest,
                    'fired': False,
                    'reason': 'passed',
                    'violation_kind': None,
                    'passed': True,
                    'cached': True,
                    'suppressed_by_cap': False,
                    'delivery_index': None,
                    'delivery_count': self._deliveries,
                    'max_deliveries': self.max_deliveries,
                    'fresh_delivery_index': None,
                    'fresh_deliveries': self._fresh_deliveries,
                    'max_fresh_deliveries': self.max_fresh_deliveries,
                    'judge_time_limit_s': self.judge_time_limit_s,
                    'counts': cached['counts'],
                    'max_elapsed_s': cached['max_elapsed_s'],
                    'first_failure': None,
                    'near_limit_cases': cached['near_limit_cases'],
                    'workspace_files_written': [],
                    'delivered_text_chars': 0,
                    'seconds': 0.0,
                    'sandbox_error': None,
                }
                self._runs.append(entry)
                return entry, '', {}

            if is_v2:
                if actual_digest in self._reminded_hashes:
                    entry = {
                        'seq': seq,
                        'mode': self.mode,
                        'delivery_policy': self.delivery_policy,
                        'source_sha256': actual_digest,
                        'fired': False,
                        'reason': 'unchanged_hash_silent',
                        'violation_kind': None,
                        'passed': False,
                        'cached': True,
                        'suppressed_by_cap': False,
                        'suppressed_reminder': True,
                        'delivery_kind': 'silent_repeat',
                        'delivery_index': None,
                        'delivery_count': self._deliveries,
                        'max_deliveries': self.max_deliveries,
                        'fresh_delivery_index': None,
                        'fresh_deliveries': self._fresh_deliveries,
                        'max_fresh_deliveries': self.max_fresh_deliveries,
                        'judge_time_limit_s': self.judge_time_limit_s,
                        'counts': cached['counts'],
                        'max_elapsed_s': cached['max_elapsed_s'],
                        'first_failure': failure,
                        'near_limit_cases': cached['near_limit_cases'],
                        'workspace_files_written': [],
                        'delivered_text_chars': 0,
                        'seconds': 0.0,
                        'sandbox_error': None,
                    }
                    if self.mode == 'sham':
                        entry['underlying_reason'] = failure['reason']
                    self._runs.append(entry)
                    return entry, '', {}

                self._reminded_hashes.add(actual_digest)
                self._reminder_deliveries += 1
                self._deliveries += 1
                saved_files = list(cached.get('saved_files') or [])
                text = _render_v2_reminder_note(
                    failure, actual_digest, saved_files, mode=self.mode, same_as_last=same_as_last,
                )
                entry = {
                    'seq': seq,
                    'mode': self.mode,
                    'delivery_policy': self.delivery_policy,
                    'source_sha256': actual_digest,
                    'fired': True,
                    'reason': 'sham' if self.mode == 'sham' else failure['reason'],
                    'violation_kind': 'sham' if self.mode == 'sham' else failure['violation_kind'],
                    'passed': False,
                    'cached': True,
                    'suppressed_by_cap': False,
                    'suppressed_reminder': False,
                    'delivery_kind': 'reminder',
                    'delivery_index': self._deliveries,
                    'delivery_count': self._deliveries,
                    'max_deliveries': self.max_deliveries,
                    'fresh_delivery_index': None,
                    'fresh_deliveries': self._fresh_deliveries,
                    'max_fresh_deliveries': self.max_fresh_deliveries,
                    'judge_time_limit_s': self.judge_time_limit_s,
                    'counts': cached['counts'],
                    'max_elapsed_s': cached['max_elapsed_s'],
                    'first_failure': failure,
                    'near_limit_cases': cached['near_limit_cases'],
                    'workspace_files_written': [],
                    'delivered_text_chars': len(text),
                    'seconds': 0.0,
                    'sandbox_error': None,
                }
                if self.mode == 'sham':
                    entry['underlying_reason'] = failure['reason']
                self._runs.append(entry)
                return entry, text, {}

            self._reminder_deliveries += 1
            self._deliveries += 1
            saved_files = list(cached.get('saved_files') or [])
            text = _render_cached_note(failure, actual_digest, saved_files, mode=self.mode)
            entry = {
                'seq': seq,
                'mode': self.mode,
                'delivery_policy': self.delivery_policy,
                'source_sha256': actual_digest,
                'fired': True,
                'reason': 'sham' if self.mode == 'sham' else failure['reason'],
                'violation_kind': 'sham' if self.mode == 'sham' else failure['violation_kind'],
                'passed': False,
                'cached': True,
                'suppressed_by_cap': False,
                'delivery_index': self._deliveries,
                'delivery_count': self._deliveries,
                'max_deliveries': self.max_deliveries,
                'fresh_delivery_index': None,
                'fresh_deliveries': self._fresh_deliveries,
                'max_fresh_deliveries': self.max_fresh_deliveries,
                'judge_time_limit_s': self.judge_time_limit_s,
                'counts': cached['counts'],
                'max_elapsed_s': cached['max_elapsed_s'],
                'first_failure': failure,
                'near_limit_cases': cached['near_limit_cases'],
                'workspace_files_written': [],
                'delivered_text_chars': len(text),
                'seconds': 0.0,
                'sandbox_error': None,
            }
            if self.mode == 'sham':
                entry['underlying_reason'] = failure['reason']
            self._runs.append(entry)
            return entry, text, {}

        # 3. Fresh candidate evaluation (strictly error-contained).
        started = time.monotonic()
        try:
            eval_kwargs = {
                k: v for k, v in self.options.items()
                if k in (
                    'tle_margin', 'small_timeout', 'evaluate_all_pools', 'pool_index',
                    'use_in_sandbox_stress', 'shrink_witness', 'fire_on_near_limit',
                    'include_metamorphic', 'max_distinct_failures', 'use_batched_worker',
                    'max_tle_per_suite', 'max_workspace_file_bytes', 'stress_input_cap_bytes',
                )
            }
            result = evaluate_candidate(
                source_bytes,
                self.bank,
                mode=self.mode,
                judge_time_limit_s=self.judge_time_limit_s,
                docker_runner=self.docker_runner,
                **eval_kwargs,
            )
        except Exception as error:
            if isinstance(error, subprocess.TimeoutExpired):
                detail = f'F Docker dispatcher exceeded its {error.timeout:g} second deadline'
            else:
                detail = f'{type(error).__name__}: {error}'
            entry = {
                'seq': seq,
                'mode': self.mode,
                'delivery_policy': self.delivery_policy,
                'source_sha256': actual_digest,
                'fired': False,
                'reason': 'sandbox_error',
                'violation_kind': None,
                'passed': None,
                'cached': False,
                'suppressed_by_cap': False,
                'delivery_index': None,
                'delivery_count': self._deliveries,
                'max_deliveries': self.max_deliveries,
                'fresh_delivery_index': None,
                'fresh_deliveries': self._fresh_deliveries,
                'max_fresh_deliveries': self.max_fresh_deliveries,
                'judge_time_limit_s': self.judge_time_limit_s,
                'counts': None,
                'max_elapsed_s': None,
                'first_failure': None,
                'near_limit_cases': [],
                'workspace_files_written': [],
                'delivered_text_chars': 0,
                'seconds': round(time.monotonic() - started, 3),
                'sandbox_error': detail,
            }
            self._runs.append(entry)
            return entry, '', {}

        self._last_checked_digest = actual_digest
        failure = result['first_failure']
        raw_pair = result['first_failure_raw']
        if failure is None:
            self._cache[actual_digest] = {
                'first_failure': None,
                'counts': result['counts'],
                'max_elapsed_s': result['max_elapsed_s'],
                'near_limit_cases': result['near_limit_cases'],
                'saved_files': [],
            }
            entry = {
                'seq': seq,
                'mode': self.mode,
                'delivery_policy': self.delivery_policy,
                'source_sha256': actual_digest,
                'fired': False,
                'reason': 'passed',
                'violation_kind': None,
                'passed': True,
                'cached': False,
                'suppressed_by_cap': False,
                'delivery_index': None,
                'delivery_count': self._deliveries,
                'max_deliveries': self.max_deliveries,
                'fresh_delivery_index': None,
                'fresh_deliveries': self._fresh_deliveries,
                'max_fresh_deliveries': self.max_fresh_deliveries,
                'judge_time_limit_s': self.judge_time_limit_s,
                'counts': result['counts'],
                'max_elapsed_s': result['max_elapsed_s'],
                'first_failure': None,
                'near_limit_cases': result['near_limit_cases'],
                'workspace_files_written': [],
                'delivered_text_chars': 0,
                'seconds': result['seconds'],
                'sandbox_error': None,
            }
            self._runs.append(entry)
            return entry, '', {}

        # Failure detected -> deliver note and (except in sham) workspace input files.
        self._fresh_deliveries += 1
        self._deliveries += 1
        file_idx = self._fresh_deliveries if is_v2 else self._deliveries
        if self.mode == 'sham':
            workspace_files: dict[str, bytes] = {}
            saved_files: list[str] = []
            text = _render_sham_note(actual_digest, self.judge_time_limit_s)
        else:
            workspace_files = _build_workspace_files(
                failure, raw_pair, file_idx, self._max_workspace_file_bytes
            )
            saved_files = sorted(workspace_files.keys())
            failure = dict(failure) | {'saved_files': saved_files}
            text = _render_failure_note(failure, actual_digest, saved_files, mode=self.mode)

        self._cache[actual_digest] = {
            'first_failure': failure,
            'distinct_failures': list(result.get('distinct_failures') or [failure]),
            'counts': result['counts'],
            'max_elapsed_s': result['max_elapsed_s'],
            'near_limit_cases': result['near_limit_cases'],
            'saved_files': saved_files,
        }

        entry = {
            'seq': seq,
            'mode': self.mode,
            'delivery_policy': self.delivery_policy,
            'source_sha256': actual_digest,
            'fired': True,
            'reason': 'sham' if self.mode == 'sham' else failure['reason'],
            'violation_kind': 'sham' if self.mode == 'sham' else failure['violation_kind'],
            'passed': False,
            'cached': False,
            'suppressed_by_cap': False,
            'delivery_kind': 'fresh',
            'delivery_index': self._deliveries,
            'delivery_count': self._deliveries,
            'max_deliveries': self.max_deliveries,
            'fresh_delivery_index': self._fresh_deliveries,
            'fresh_deliveries': self._fresh_deliveries,
            'max_fresh_deliveries': self.max_fresh_deliveries,
            'judge_time_limit_s': self.judge_time_limit_s,
            'counts': result['counts'],
            'max_elapsed_s': result['max_elapsed_s'],
            'first_failure': failure,
            'distinct_failures': list(result.get('distinct_failures') or [failure]),
            'near_limit_cases': result['near_limit_cases'],
            'workspace_files_written': saved_files,
            'delivered_text_chars': len(text),
            'seconds': result['seconds'],
            'sandbox_error': None,
        }
        if self.mode == 'sham':
            entry['underlying_reason'] = failure['reason']
        self._runs.append(entry)
        return entry, text, workspace_files

    def summary(self) -> dict:
        """Return a JSON-serializable summary of all gate checks in this session."""
        passed = sum(1 for r in self._runs if r['passed'] is True)
        failed = sum(1 for r in self._runs if r['passed'] is False)
        unavailable = sum(1 for r in self._runs if r['sandbox_error'] is not None)
        suppressed = sum(1 for r in self._runs if r.get('suppressed_by_cap'))
        suppressed_reminders = sum(1 for r in self._runs if r.get('suppressed_reminder'))
        cached = sum(1 for r in self._runs if r.get('cached'))
        fresh = sum(1 for r in self._runs if not r.get('cached') and not r.get('suppressed_by_cap'))
        near_limit = sum(1 for r in self._runs if r.get('near_limit_cases'))
        by_kind = {'semantic': 0, 'runtime_error': 0, 'timeout': 0, 'timeout_near_limit': 0, 'sham': 0}
        for r in self._runs:
            kind = r.get('violation_kind')
            if kind in by_kind:
                by_kind[kind] += 1
        return {
            'mode': self.mode,
            'delivery_policy': self.delivery_policy,
            'task_id': self.bank.get('task_id'),
            'judge_time_limit_s': self.judge_time_limit_s,
            'max_deliveries': self.max_deliveries,
            'max_fresh_deliveries': self.max_fresh_deliveries,
            'checks': len(self._runs),
            'fresh_checks': fresh,
            'cached_checks': cached,
            'suppressed_by_cap': suppressed,
            'suppressed_reminders': suppressed_reminders,
            'deliveries': self._deliveries,
            'fresh_deliveries': self._fresh_deliveries,
            'reminder_deliveries': self._reminder_deliveries,
            'cap_notice_delivered': self._cap_notice_sent,
            'passed': passed,
            'failed': failed,
            'unavailable': unavailable,
            'near_limit_warnings': near_limit,
            'by_violation_kind': by_kind,
            'total_seconds': round(sum(float(r.get('seconds') or 0.0) for r in self._runs), 3),
            'runs': list(self._runs),
        }
