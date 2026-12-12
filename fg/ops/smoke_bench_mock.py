"""Mocked end-to-end smoke of the FG3 launch path: config -> fg.bench build -> provenance bind -> run_specs ->
runner_fg.run_attempt (real frozen loop, real sandbox, real judge-public) -> fg.bench evaluate (real hidden judge).

No GPU, no Ollama, no paid API: the local model is the labelled scripted test coder, B's frontier is a fake transport
on a temporary ledger, Ollama identity queries go to a fake loopback server, and the frozen runtime's Ollama telemetry
calls are stubbed. Uses Docker lightly (one sandbox + one judge-public + one judge-hidden container at a time).

    E:\\CSC2108Local\\.venv\\Scripts\\python.exe -m fg.ops.smoke_bench_mock --root E:\\CSC2108Local\\fg3-bench-smoke
"""
import argparse
import json
import os
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FAKE_PORT = 18435
os.environ['CSC2108_OLLAMA_ENDPOINT'] = f'http://127.0.0.1:{FAKE_PORT}'
os.environ['CSC2108_LEDGER_PROFILE'] = 'fg3'
os.environ.setdefault('PYTHONUTF8', '1')

REPO = Path(__file__).resolve().parents[2]
SOURCE_STUDY = Path(r'E:\CSC2108Local\fg3-study')
TASK = 'lcb-atcoder-abc387_a'
DIGEST = '56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90'


class FakeOllama(BaseHTTPRequestHandler):
    def _send(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/api/version':
            return self._send({'version': '0.40.19'})
        if self.path == '/api/tags':
            return self._send({'models': [{'name': 'qwen3.5:9b', 'digest': DIGEST,
                                           'details': {'quantization_level': 'Q4_K_M'}}]})
        return self._send({'models': []})

    do_POST = do_GET

    def log_message(self, *args):
        pass


def fence(cmd):
    return f'```mswea_bash_command\n{cmd}\n```'


def write(src):
    return fence(f"cat > /workspace/solution.py <<'PY'\n{src.rstrip()}\nPY")


def prepare(root):
    """A throwaway study root holding one built task (copied bytes; hidden tests stay local and judge-only)."""
    if root.exists():
        shutil.rmtree(root)
    for sub in ('bundles', 'judge/tasks', 'judge/hidden'):
        shutil.copytree(SOURCE_STUDY / sub / TASK, root / sub / TASK)
    built = json.loads((SOURCE_STUDY / 'tasks-manifest.json').read_text(encoding='utf-8'))
    (root / 'tasks-manifest.json').write_text(json.dumps({'tasks': {TASK: built['tasks'][TASK]}}), encoding='utf-8')
    plans = root / 'guidance' / 'smoke-plans'
    plans.mkdir(parents=True)
    for suffix in ('.plan-v1.api.json', '.plan-v1.api.json.response.json'):
        shutil.copyfile(SOURCE_STUDY / 'guidance' / 'final-plans' / (TASK + suffix), plans / (TASK + suffix))
    (root / 'manifest.json').write_text(json.dumps({'tasks': [{'task_id': TASK}]}), encoding='utf-8')
    return plans


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--root', default=r'E:\CSC2108Local\fg3-bench-smoke')
    args = p.parse_args(argv)
    root = Path(args.root)
    plans = prepare(root)
    server = ThreadingHTTPServer(('127.0.0.1', FAKE_PORT), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    sys.path.insert(0, str(REPO))
    from guided_agent import frontier_coder
    from fg import bench, ledger_fg, runner_fg

    original = frontier_coder.non_ollama_globals

    def stubbed(base_globals, coder_cls, label):  # smoke only: no Ollama telemetry call may leave the process
        g = original(base_globals, coder_cls, label)
        g['api'] = lambda port, route, payload=None, timeout=15: {'smoke_stub': route, 'models': []}
        return g
    frontier_coder.non_ollama_globals = stubbed

    good = (REPO / 'results' / 'final-main' / 'batch' / 'runs' / f'{TASK}-C-s2108' / 'submission.py').read_text(
        encoding='utf-8')
    bad = 'print(0)\n'
    ok_script = [write(good), fence('python -I /public/check.py'), fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')]
    fail_then_fix = [write(bad), fence('python -I /public/check.py'), write(good), fence('python -I /public/check.py'),
                     fence('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')]
    ledger = root / 'smoke-ledger.json'
    ledger_fg.init_ledger(ledger, max_requests=20, max_usd=5.0, note='smoke (fake transport, never sent)')
    scripted = lambda r: {'provider': 'scripted', 'responses': r}  # noqa: E731
    config = {
        'schema': bench.CONFIG_SCHEMA, 'batch_prefix': 'smoke', 'study': str(root), 'cohort': 'smoke',
        'task_manifest': str(root / 'manifest.json'), 'seeds': [2108], 'ledger_profile': 'fg3',
        'plan_dir': str(plans), 'state_prefix': 'S',
        'arms': {
            'A': {'arm': 'A', 'coder': scripted(ok_script)},
            'B': {'arm': 'B', 'lane': 'api', 'coder': {'provider': 'api', 'purpose': 'smoke B', 'max_requests': 28,
                                                       'test_transport': True, 'test_ledger': str(ledger),
                                                       'test_responses': fail_then_fix}},
            'C': {'arm': 'C', 'plan': True, 'coder': scripted(ok_script)},
            'G-sham': {'arm': 'G2-sham', 'plan': True, 'role': 'control', 'outer_timeout_extra': 330,
                       'coder': scripted(fail_then_fix)},
        }}
    (root / 'config.json').write_text(json.dumps(config, indent=1), encoding='utf-8')
    batches = bench.build(config, config_sha=bench.sha256_file(root / 'config.json'))
    report = {}
    for name, specs in batches.items():
        batch_dir = root / 'runs' / name
        batch_dir.mkdir(parents=True, exist_ok=True)
        lane_gpu = any((s.get('bench') or {}).get('lane') == 'gpu' for s in specs)
        record = bench.provenance(root / f'{name}.specs.json', specs,
                                  ollama=bench.ollama_identity(f'http://127.0.0.1:{FAKE_PORT}') if lane_gpu else None)
        problems = bench.bind_provenance(batch_dir, record, allow_dirty=True)
        assert not problems, problems

        def in_process(spec, timeout):
            return runner_fg.run_attempt(spec)
        summary = bench.run_specs(specs, run_child=in_process, gpu_wait=lambda: 0,
                                  health=lambda: bench.ollama_health(f'http://127.0.0.1:{FAKE_PORT}'),
                                  log=lambda m: print(m, flush=True))
        resumed = bench.run_specs(specs, run_child=in_process, gpu_wait=lambda: 0, log=lambda m: None)
        scored = runner_fg.evaluate(batch_dir, root)
        report[name] = {'summary': summary, 'resume_ran': resumed['ran'], 'resume_skipped': resumed['skipped'],
                        'runs': {}}
        for spec in specs:
            rec = json.loads((Path(spec['output']) / 'result.json').read_text(encoding='utf-8'))
            hidden = scored.get(spec['run_id'], {})
            report[name]['runs'][spec['run_id']] = {
                'arm': rec['arm'], 'exit': rec['exit_status'], 'setup_error': rec.get('setup_error'),
                'injection': rec.get('injection'), 'gpu_lock': rec.get('gpu_lock'),
                'coding_model': rec.get('coding_model'), 'ledger_profile': rec.get('ledger_profile'),
                'agent_config': (rec.get('agent_config') or {}).get('id'),
                'judge_container': (rec.get('judge_public') or {}).get('container'),
                'judge_image': ((rec.get('judge_public') or {}).get('image_id') or '')[:19],
                'public_trace': [t['status'] for t in rec.get('public_trace', [])],
                'coder_requests': (rec.get('coder') or {}).get('requests'),
                'guidance': rec.get('guidance'), 'hidden': (hidden.get('status'), hidden.get('passed'),
                                                            hidden.get('total'))}
    ledger_rows = json.loads(ledger.read_text(encoding='utf-8'))['requests']
    report['ledger'] = {'rows': len(ledger_rows), 'states': sorted({r['state'] for r in ledger_rows})}
    server.shutdown()
    out = root / 'smoke-report.json'
    out.write_text(json.dumps(report, indent=1), encoding='utf-8')
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
