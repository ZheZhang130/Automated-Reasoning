"""Author official-format plan-v1 artifacts through the F/G ledger
(python -m fg.author_plans TASK [...] [--cohort FILE] [--dry-run]).

Identical to the official C authoring (``guided_agent.providers.api_author``: system = plan-v1 prompt, user = the
public statement only, same model/effort/token cap, same artifact schema) except that the request is reserved in the
fail-closed F/G ledger (``fg.ledger_fg``; run with ``CSC2108_LEDGER_PROFILE=fg2``). Used for the fresh FG2 pilot tasks,
which have no official plan. One call per task, no retry.

FG3: with ``CSC2108_LEDGER_PROFILE=fg3`` the study root is ``fg3-study`` and the artifacts go to
``guidance/pilot-plans-fg3``; ``--cohort plans/pilot-cohort-fg3.json`` names the tasks. Prompt, model, effort and token
cap are unchanged: the command refuses to run if the plan-v1 prompt differs from the one behind the official plans.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from guided_agent import guidance, providers
from guided_agent.common import read_json, sha256_text
from guided_agent.tasks import load_statement

from . import ledger_fg

# profile -> (default study root, artifact directory under guidance/)
PROFILE_LAYOUT = {'fg2': (r'E:\CSC2108Local\fg2-study', 'pilot-plans'),
                  'fg3': (r'E:\CSC2108Local\fg3-study', 'pilot-plans-fg3'),
                  # FG3 benchmark (only after the user approves the fg3-bench ledger): 60 holdout plan-v1 artifacts
                  'fg3-bench': (r'E:\CSC2108Local\fg3-bench-study', 'bench-plans')}
TAG = ledger_fg.PROFILE if ledger_fg.PROFILE in PROFILE_LAYOUT else 'fg2'
STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or PROFILE_LAYOUT[TAG][0])
OUT = STUDY / 'guidance' / PROFILE_LAYOUT[TAG][1]
# system_prompt_sha256 recorded in the official final-study plans and the FG2 pilot plans
PLAN_V1_SHA256 = 'f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6'


def _ledger_api_chat(*, messages, ledger_path, max_completion_tokens, effort, timeout, entry):
    del ledger_path  # always the canonical F/G ledger of the active profile
    return ledger_fg.api_chat(messages=messages, entry=entry | {'purpose': f'{TAG}-pilot-plan-v1'},
                              max_completion_tokens=max_completion_tokens, effort=effort, timeout=timeout)


def author(task_id, *, dry_run=False):
    out = OUT / f'{task_id}.plan-v1.api.json'
    if out.exists():
        return {'task_id': task_id, 'status': 'exists', 'path': str(out)}
    statement = load_statement(STUDY, task_id)
    if dry_run:
        return {'task_id': task_id, 'status': 'dry-run', 'statement_chars': len(statement)}
    OUT.mkdir(parents=True, exist_ok=True)
    original = providers.api_chat
    providers.api_chat = _ledger_api_chat
    try:
        record = providers.api_author(kind='plan', prompt_id='plan-v1', statement=statement, task_id=task_id,
                                      out_path=out, ledger_path=None, label=f'{TAG}-pilot-plans',
                                      purpose=f'{TAG}-pilot-plan-v1')
    finally:
        providers.api_chat = original
    return {'task_id': task_id, 'status': 'ok', 'path': str(out), 'cost_usd': record.get('cost_usd'),
            'problems': record.get('validation_problems')}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('tasks', nargs='*')
    p.add_argument('--cohort', help='cohort JSON with a tasks[].task_id list')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    if ledger_fg.PROFILE not in PROFILE_LAYOUT and not a.dry_run:
        raise SystemExit('set CSC2108_LEDGER_PROFILE=fg2, fg3 or fg3-bench')
    if sha256_text(guidance.PROMPTS['plan-v1'][1]) != PLAN_V1_SHA256:
        raise SystemExit('plan-v1 prompt differs from the frozen prompt of the official plans')
    tasks = a.tasks + ([t['task_id'] for t in read_json(a.cohort)['tasks']] if a.cohort else [])
    if not tasks:
        p.error('give task ids or --cohort')
    for task in tasks:
        task = task if task.startswith('lcb-') else 'lcb-atcoder-' + task
        try:
            print(json.dumps(author(task, dry_run=a.dry_run)), flush=True)
        except Exception as error:
            print(json.dumps({'task_id': task, 'status': 'error', 'error': f'{type(error).__name__}: {error}'}),
                  flush=True)
    print(json.dumps(ledger_fg.ledger_summary()))


if __name__ == '__main__':
    sys.exit(main())
