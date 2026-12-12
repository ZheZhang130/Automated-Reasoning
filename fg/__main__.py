"""python -m fg run-one SPEC | batch SPECS.json [--stop FILE] | evaluate BATCH_DIR | cohort OUT.json | ledger init|summary"""
import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault('PYTHONUTF8', '1')
STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')


def main(argv=None):
    p = argparse.ArgumentParser(prog='fg')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('run-one').add_argument('spec')
    b = sub.add_parser('batch')
    b.add_argument('specs')
    b.add_argument('--stop', default=None)
    b.add_argument('--outer-timeout', type=int, default=1100)
    sub.add_parser('evaluate').add_argument('batch_dir')
    sub.add_parser('cohort').add_argument('out')
    sub.add_parser('ledger').add_argument('action', choices=['init', 'summary'])
    args = p.parse_args(argv)
    if args.cmd == 'run-one':
        from .runner_fg import run_attempt
        spec = json.loads(Path(args.spec).read_text(encoding='utf-8'))
        record = run_attempt(spec)
        print(json.dumps({k: record.get(k) for k in ('run_id', 'exit_status', 'n_actions', 'wall_seconds',
                                                     'submission_sha256', 'setup_error')}))
    elif args.cmd == 'batch':
        from .runner_fg import run_batch
        specs = json.loads(Path(args.specs).read_text(encoding='utf-8'))
        run_batch(specs, outer_timeout=args.outer_timeout, stop_file=args.stop,
                  log=lambda m: print(m, flush=True))
    elif args.cmd == 'evaluate':
        from .runner_fg import evaluate
        res = evaluate(args.batch_dir, STUDY)
        print(json.dumps({k: (v.get('status'), v.get('passed'), v.get('total')) for k, v in res.items()}, indent=1))
    elif args.cmd == 'cohort':
        from . import cohort
        bank_tasks = {p.name.split('.')[0] for p in (STUDY / 'banks' / 'd2-codex-prior').glob('*.bank.json')}
        sel = cohort.select(cohort.official_c_states(manifest=STUDY / 'tasks-manifest.json'), bank_tasks)
        Path(args.out).write_text(json.dumps(sel, indent=1), encoding='utf-8')
        for key in ('g_fail', 'g_safe', 'f_fail', 'f_safe', 'g_fail_reserve'):
            print(key, [s['state_id'] for s in sel[key]])
        print('pools', sel['pools'])
    elif args.cmd == 'ledger':
        from . import ledger_fg
        if args.action == 'init':
            print(ledger_fg.init_ledger(ledger_fg.CANONICAL_LEDGER))
        else:
            print(json.dumps(ledger_fg.ledger_summary(), indent=1))


if __name__ == '__main__':
    sys.exit(main())
