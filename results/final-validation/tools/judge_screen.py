"""Arm-blind, outcome-blind output-semantics screen of the 20 validation statements (registered judge policy §11).

usage: python -I -X utf8 judge_screen.py <out_json>

Runs the project's frozen public-statement classifier (guided_agent.output_semantics.classify) over each staged
public statement and its public sample outputs. It reads no hidden data, no arm identity and no outcome. A task with
any tolerance / multiple-answer / case-insensitive / interactive cue would be a *suspected* limitation needing a
blinded adjudication record; no cue means the frozen exact-match judge is appropriate for that task's statement.
Only aliases, strata and signal categories are written (no statement text).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fv_common as fc  # noqa: E402

REPO = Path(__file__).resolve().parents[3]  # committed copy; the executed copy lived beside the private campaign root


def main():
    sys.path.insert(0, str(Path(__import__('os').environ.get('CSC2108_REPO', REPO))))
    from guided_agent.output_semantics import classify
    root = fc.campaign_root()
    key = fc.key_path().read_bytes()
    scoring = fc.read_json(root / 'scoring' / 'monday_scoring_binding.json')
    alias = fc.aliases(scoring, key)
    rows = []
    for task, name in sorted(alias.items(), key=lambda item: item[1]):
        bundle = root / 'runtime' / 'b' / 'bundles' / task
        statement = fc.read_json(bundle / 'task.json')['statement']
        samples = [case['output'] for case in fc.read_json(bundle / 'public_tests.json')]
        result = classify(statement, samples)
        rows.append({'task': name, 'stratum': scoring['tasks'][task]['difficulty'],
                     'auto_category': result['auto_category'], 'needs_review': result['needs_review'],
                     'signal_categories': sorted(result['signals'])})
    doc = {'schema': 'csc2108-final-validation-judge-screen-v1', 'classifier': 'guided_agent.output_semantics.classify',
           'blinding': 'statement + public samples only; no arm identity, hidden data or outcomes read',
           'tasks': rows,
           'flagged': [r['task'] for r in rows if r['needs_review']]}
    fc.write_json(sys.argv[1], doc)
    print(json.dumps({'tasks': len(rows), 'flagged': doc['flagged'],
                      'categories': sorted({r['auto_category'] for r in rows})}))


if __name__ == '__main__':
    main()
