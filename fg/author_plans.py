"""Author official-format plan-v1 artifacts through the F/G ledger (python -m fg.author_plans TASK [...] [--dry-run]).

Identical to the official C authoring (``guided_agent.providers.api_author``: system = plan-v1 prompt, user = the
public statement only, same model/effort/token cap, same artifact schema) except that the request is reserved in the
fail-closed F/G ledger (``fg.ledger_fg``; run with ``CSC2108_LEDGER_PROFILE=fg2``). Used for the fresh FG2 pilot tasks,
which have no official plan. One call per task, no retry.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from guided_agent import providers
from guided_agent.tasks import load_statement

from . import ledger_fg

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg2-study')
OUT = STUDY / 'guidance' / 'pilot-plans'


def _ledger_api_chat(*, messages, ledger_path, max_completion_tokens, effort, timeout, entry):
    del ledger_path  # always the canonical F/G ledger of the active profile
    return ledger_fg.api_chat(messages=messages, entry=entry | {'purpose': 'fg2-pilot-plan-v1'},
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
                                      out_path=out, ledger_path=None, label='fg2-pilot-plans',
                                      purpose='fg2-pilot-plan-v1')
    finally:
        providers.api_chat = original
    return {'task_id': task_id, 'status': 'ok', 'path': str(out), 'cost_usd': record.get('cost_usd'),
            'problems': record.get('validation_problems')}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('tasks', nargs='+')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    if ledger_fg.PROFILE != 'fg2' and not a.dry_run:
        raise SystemExit('set CSC2108_LEDGER_PROFILE=fg2')
    for task in a.tasks:
        task = task if task.startswith('lcb-') else 'lcb-atcoder-' + task
        try:
            print(json.dumps(author(task, dry_run=a.dry_run)), flush=True)
        except Exception as error:
            print(json.dumps({'task_id': task, 'status': 'error', 'error': f'{type(error).__name__}: {error}'}),
                  flush=True)
    print(json.dumps(ledger_fg.ledger_summary()))


if __name__ == '__main__':
    sys.exit(main())
