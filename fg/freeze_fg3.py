"""FG3 freeze manifest (python -m fg.freeze_fg3 --arms A,B,C,F3-verify,G3-replan --out <json> [--label ...]).

Binds the commit, the frozen arm list, the SHA-256 of every execution-path file of the runner checkout and the
registered prompt/delivery hashes, in the schema read by ``fg.ops.preflight_fg3`` (``commit``, ``arms``, ``files``)
plus informational ``prompt_ids``, ``settings`` and ``label``. Run it from the checkout that will be pinned.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EXEC_GLOBS = ('fg/*.py', 'fg/ops/*.py', 'fg/ops/*.ps1', 'guided_agent/*.py', 'local_eval_v2/*.py', 'local_agent/*.py',
              'local_baseline/*.py', 'local_baseline/*.ps1', 'planning_frontier/*.py', 'enhanced_de/d2_contract.py',
              'judge/*.py')


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exec_files(repo=REPO):
    out = {}
    for pattern in EXEC_GLOBS:
        for path in sorted(repo.glob(pattern)):
            name = path.name
            if name.startswith('test_') or name == 'freeze_fg3.py':
                continue
            out[path.relative_to(repo).as_posix()] = sha256_file(path)
    return out


def prompt_ids():
    from fg import f3_augment, f3_specs, g2_replan, g3_replan
    ids = {}
    ids.update({f'g3:{k}': v for k, v in g3_replan.PROMPT_SHA256.items()} if hasattr(g3_replan, 'PROMPT_SHA256')
               else {f'g3:{k}': hashlib.sha256(v.encode()).hexdigest() for k, v in g3_replan.PROMPTS.items()})
    ids['g3:DELIVERY_G3_MATCHED'] = hashlib.sha256(g3_replan.DELIVERY_G3_MATCHED.encode()).hexdigest()
    ids.update({f'g2:{k}': hashlib.sha256(v.encode()).hexdigest() for k, v in g2_replan.PROMPTS.items()})
    ids.update({f'f3-spec:{k}': v for k, v in f3_specs.SPEC_PROMPT_SHA256.items()})
    ids.update({f'f3-review:{k}': v for k, v in f3_augment.F3_PROMPT_SHA256.items()})
    return ids


def main(argv=None):
    p = argparse.ArgumentParser(prog='fg.freeze_fg3')
    p.add_argument('--arms', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--label', default='')
    p.add_argument('--settings', default='{}', help='JSON object of frozen run settings (informational)')
    a = p.parse_args(argv)
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(['git', 'status', '--porcelain', '--', 'fg', 'guided_agent', 'local_eval_v2', 'local_agent',
                            'local_baseline', 'planning_frontier', 'judge', 'enhanced_de'], cwd=REPO,
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit(f'refusing to freeze a dirty execution path:\n{dirty}')
    doc = {'schema': 'csc2108-fg3-freeze-v1', 'label': a.label, 'commit': commit,
           'arms': [x.strip() for x in a.arms.split(',') if x.strip()], 'files': exec_files(),
           'prompt_ids': prompt_ids(), 'settings': json.loads(a.settings)}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True), encoding='utf-8')
    print(a.out, commit, len(doc['files']), 'files', len(doc['prompt_ids']), 'prompt ids')


if __name__ == '__main__':
    main()
