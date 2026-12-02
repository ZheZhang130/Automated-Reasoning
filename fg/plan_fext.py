"""A8/A9 F extension: select states from the census3 live C runs, screen them offline with the API banks, and build
the F arm specs (python -m fg.plan_fext OUT.json).

Rules (declared in 00_PLAN.md A8/A9 before running):
* F-fail: live C passes public at least once and fails hidden; if the API-bank `property` screen fires, run
  F-property, F-sham, F-stress, F-oracle (v1) and F-property-v2, F-sham-v2 (A9).
* F-safety: live C passes public and passes hidden -> F-property only (at most 5, census order).
"""
import json
import os
import sys
from pathlib import Path

from guided_agent.common import sha256_bytes
from guided_agent.tasks import load_statement

from . import f_verify
from .plan_runs import build

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
BANKS = STUDY / 'banks' / 'd2-api'
FAIL_ARMS = ['F-property', 'F-sham', 'F-stress', 'F-oracle', 'F-property-v2', 'F-sham-v2']


def main(argv):
    out = Path(argv[0])
    screen, fail_states, safe_states = [], [], []
    for rp in sorted((STUDY / 'runs' / 'census3').glob('*/result.json')):
        rec = json.loads(rp.read_text(encoding='utf-8'))
        ev_path = rp.parent.parent / 'eval' / f"{rec['run_id']}.json"
        if not ev_path.exists():
            continue
        ev = json.loads(ev_path.read_text(encoding='utf-8'))
        passed_public = any(t['status'] == 'pass' for t in rec.get('public_trace') or [])
        if not passed_public:
            continue
        sid_core = f"{rec['task_id'].replace('lcb-atcoder-', '')}@{rec['seed']}"
        if ev.get('status') == 'pass':
            safe_states.append('Fs:' + sid_core)
            continue
        atts = [json.loads(x) for x in (rp.parent / 'attempts.jsonl').read_text(encoding='utf-8').splitlines() if x]
        first_pass = next(a for a in atts if a['result'].get('status') == 'pass')
        # the judged bytes of the first public pass are the live-C submission only if C submitted it unchanged;
        # screen the exact submission and record whether it equals the first-pass hash
        src = (rp.parent / 'submission.py').read_bytes()
        bank = f_verify.load_bank(BANKS / f"{rec['task_id']}.bank.json", load_statement(STUDY, rec['task_id']))
        entry, text, _ = f_verify.FGate(bank, mode='property').on_public_pass(src, sha256_bytes(src))
        row = {'state': 'F:' + sid_core, 'hidden_passed': ev.get('passed'), 'fired': entry.get('fired'),
               'reason': entry.get('reason'), 'submission_is_first_pass': sha256_bytes(src) == first_pass['source_sha256']}
        screen.append(row)
        print(json.dumps(row), flush=True)
        if entry.get('fired'):
            fail_states.append(row['state'])
    specs = build('fext', fail_states, FAIL_ARMS, bank_dir=BANKS) if fail_states else []
    specs += build('fext', safe_states[:5], ['F-property'], bank_dir=BANKS) if safe_states else []
    out.write_text(json.dumps(specs, indent=1), encoding='utf-8')
    (STUDY / 'reports' / 'fext-screen.json').write_text(json.dumps({'screen': screen, 'fail_fired': fail_states,
                                                                     'safety': safe_states[:5]}, indent=1),
                                                         encoding='utf-8')
    print('fail fired:', fail_states, 'safety:', safe_states[:5], 'specs:', len(specs))


if __name__ == '__main__':
    main(sys.argv[1:])
