"""Build C-R0 specs (amendment A7): for each state, attach the cached G-refresh-v2 artifact bound to its statement
and plan (python -m fg.plan_r0 BATCH STATE[,STATE...] OUT.json). Fails loudly when an artifact is missing."""
import json
import os
import sys
from pathlib import Path

from guided_agent import guidance
from guided_agent.common import sha256_text
from guided_agent.tasks import load_statement

from .plan_runs import build

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')


def refresh_artifact(task_id):
    statement = load_statement(STUDY, task_id)
    plan_path = STUDY / 'guidance' / 'final-plans' / f'{task_id}.plan-v1.api.json'
    plan = guidance.load_for_run(plan_path, statement)[0]['text']
    hits = []
    for p in sorted((STUDY / 'artifacts' / 'g' / 'api').glob('G-refresh-v2-*.json')):
        b = json.loads(p.read_text(encoding='utf-8')).get('binding') or {}
        if b.get('statement_sha256') == sha256_text(statement) and b.get('plan_sha256') == sha256_text(plan):
            hits.append(p)
    if len(hits) != 1:
        raise RuntimeError(f'{task_id}: expected exactly one refresh artifact, found {len(hits)}')
    return hits[0]


def main(argv):
    batch, states, out = argv[0], argv[1].split(','), Path(argv[2])
    specs = build(batch, states, ['C-R0'])
    for spec in specs:
        spec['recipe_upfront'] = str(refresh_artifact(spec['task_id']))
    out.write_text(json.dumps(specs, indent=1), encoding='utf-8')
    print(out, len(specs))


if __name__ == '__main__':
    main(sys.argv[1:])
