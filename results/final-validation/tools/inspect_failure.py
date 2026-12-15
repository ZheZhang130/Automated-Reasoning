"""Structural (content-free) inspection of the failed paid request; prints no task IDs or message text."""
import json, sys, hashlib, unicodedata
from pathlib import Path
import os
sys.path.insert(0, os.environ.get('CSC2108_REPO') or str(Path(__file__).resolve().parents[3]))
ROOT = Path(os.environ['CSC2108_LOCAL_ROOT']) / 'monday-validation-240'
state = json.loads((ROOT / 'queue' / 'monday_queue_state.json').read_text(encoding='utf-8'))
failed = [c for c in state['cells'].values() if c['state'] in ('failed', 'halted')]
print('failed cells:', len(failed), [(c['arm'], c['seed'], c['attempts'], c['error_category']) for c in failed])
cell = failed[0]
task, seed = cell['task_id'], cell['seed']
from h import runner_h
batch = f"monday-{state['campaign_sha256'][:16]}-a1"
out = runner_h.cell_path(ROOT / 'runtime' / 'h', batch, 'H-P-Stress-EA', task, seed)
files = sorted(p for p in out.rglob('*') if p.is_file())
print('cell files:', len(files), sorted({p.suffix for p in files}), [p.relative_to(out).as_posix().replace(task, '<T>') for p in files][:40])

from h.monday import digest
from h.monday.ledger_bridge import MODEL
run = next(p for p in (out / 'attempts').iterdir() if p.is_dir())
traj = json.loads((run / 'frontier' / 'agent' / 'trajectory.json').read_text(encoding='utf-8'))
msgs = traj.get('messages') if isinstance(traj, dict) else traj
print('trajectory keys:', sorted(traj)[:12] if isinstance(traj, dict) else type(traj))
print('n messages:', len(msgs), 'roles:', [m.get('role') for m in msgs])
calls = json.loads((run / 'frontier' / 'coder-calls.json').read_text(encoding='utf-8'))
print('coder calls:', [(c.get('turn'), c.get('state'), c.get('finish_reason'), (c.get('usage') or {}).get('completion_tokens'), c.get('error')) for c in calls])
led = json.loads((ROOT / 'accounting' / 'h' / 'api-ledger-monday-h.json').read_text(encoding='utf-8'))
bad = next(r for r in led['requests'] if r['state'] == 'http_error')
target = bad['request_body_sha256']
def cont(m):
    c = m.get('content')
    if isinstance(c, list):
        c = ''.join(part.get('text', '') for part in c if isinstance(part, dict))
    return c or ''
found = None
for n in range(1, len(msgs) + 1):
    clean = [{'role': m['role'], 'content': cont(m)} for m in msgs[:n]]
    body = {'model': MODEL, 'messages': clean, 'reasoning_effort': 'medium', 'max_completion_tokens': 8000}
    if digest(body) == target:
        found = clean; print('reconstructed failed body from first', n, 'messages'); break
if found:
    for i, m in enumerate(found):
        c = m['content']
        cats = {}
        for ch in c:
            cat = unicodedata.category(ch)
            if cat[0] in 'CZ' and ch not in '\n\t\r ':
                cats[cat] = cats.get(cat, 0) + 1
        print(i, m['role'], 'len', len(c), 'nonascii', sum(ord(ch) > 127 for ch in c), 'ctrl/other', cats, 'empty' if not c.strip() else '')
else:
    print('body not reconstructed from trajectory prefixes')
