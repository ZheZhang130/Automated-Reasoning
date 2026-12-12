"""Statement-only D2 bundle authoring through the F/G ledger (python -m fg.author_banks TASK [TASK ...] [--dry-run]).

Clean F reference: the unchanged ``enhanced_de.d2_contract.D2_BUNDLE_V1`` prompt, system = prompt, user = the public
statement only (no plan, candidate, hidden data or research context). One call per task, no retry; a response that
does not parse is recorded as an invalid artifact (it still counts against the ledger). Compilation into a bank is a
separate, offline step (Docker sandbox), so authoring never touches the GPU.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from enhanced_de import d2_contract
from guided_agent.common import sha256_text, utc_now, write_json
from guided_agent.tasks import load_statement

from . import ledger_fg

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
OUT = STUDY / 'banks' / 'd2-api-bundles'


def author(task_id, *, dry_run=False, effort='medium', max_completion_tokens=8000):
    out = OUT / f'{task_id}.bundle.json'
    if out.exists():
        return {'task_id': task_id, 'status': 'exists', 'path': str(out)}
    statement = load_statement(STUDY, task_id)
    messages = [{'role': 'system', 'content': d2_contract.D2_BUNDLE_V1}, {'role': 'user', 'content': statement}]
    if dry_run:
        return {'task_id': task_id, 'status': 'dry-run', 'input_chars': sum(len(m['content']) for m in messages)}
    OUT.mkdir(parents=True, exist_ok=True)
    result = ledger_fg.api_chat(messages=messages, entry={'kind': 'f-d2-bundle', 'prompt_id': 'D2_BUNDLE_V1',
                                                          'task_id': task_id, 'purpose': 'fg-f-banks'},
                                max_completion_tokens=max_completion_tokens, effort=effort, timeout=300)
    write_json(out.with_name(out.name + '.response.json'), result['payload'])
    artifact = {'schema': 'csc2108-d2-bundle-v1', 'task_id': task_id, 'provider': 'api', 'prompt_id': 'D2_BUNDLE_V1',
                'statement_sha256': sha256_text(statement), 'prompt_sha256': sha256_text(d2_contract.D2_BUNDLE_V1),
                'response_sha256': sha256_text(result['text']), 'created_utc': utc_now(),
                'api_model': result['api_model'], 'observed_model': result['payload'].get('model'),
                'usage': result['usage'], 'latency_seconds': result['latency_seconds'], 'cost_usd': result['cost_usd'],
                'ledger_index': result['ledger_index'], 'request_id': result['request_id'],
                'finish_reason': result['finish_reason']}
    try:
        if result['finish_reason'] != 'stop':
            raise ValueError(f"finish_reason={result['finish_reason']}")
        contract, code = d2_contract.parse_bundle_response(result['text'])
        artifact |= {'contract_md': contract, 'module_code': code, 'valid': True}
    except Exception as error:
        artifact |= {'valid': False, 'invalid_reason': f'{type(error).__name__}: {error}', 'raw_text': result['text']}
    write_json(out, artifact)
    return {'task_id': task_id, 'status': 'valid' if artifact['valid'] else 'invalid', 'path': str(out),
            'cost_usd': result['cost_usd'], 'usage': result['usage']}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('tasks', nargs='+')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    for task in a.tasks:
        task = task if task.startswith('lcb-') else 'lcb-atcoder-' + task
        try:
            print(json.dumps(author(task, dry_run=a.dry_run)), flush=True)
        except Exception as error:  # a refusal or transport error: recorded by the ledger, never retried
            print(json.dumps({'task_id': task, 'status': 'error', 'error': f'{type(error).__name__}: {error}'}),
                  flush=True)
    print(json.dumps(ledger_fg.ledger_summary()))


if __name__ == '__main__':
    sys.exit(main())
