"""FG3 freeze manifest, written after ``fg.bench build`` and before any confirmatory run:

    python -m fg.freeze_fg3 --arms A,B,C,F3-verify,G3-replan --out <json> --task-manifest <task-manifest.json>
        --specs <study>/plans/bench-*.specs.json [--label ...] [--settings JSON]
        [--ollama-exe E:\\CSC2108Local\\vendor\\ollama-0.40.19\\ollama.exe] [--model-digest SHA]
        [--image csc2108-judge:0.2.1 ...] [--image-id IMAGE=ID ...]

Binds, in the schema verified live by ``fg.ops.preflight_fg3`` (strict unless ``--dev``):

* ``commit`` and ``files`` (SHA-256 of every execution-path file of the runner checkout; refused when dirty);
* ``arms``; ``prompt_ids`` (registered prompt/delivery hashes, informational);
* ``task_manifest_sha256`` (the chosen benchmark task manifest file);
* ``specs`` {specs file path: sha256 of its bytes} for every generated specs file, and ``plans`` {plan path: sha256}
  for every plan-v1 artifact those specs use (write-once, statement-bound);
* ``ollama_binary_sha256`` of the vendored Ollama executable, ``ollama_version`` and ``model_digest``;
* ``images`` {image: docker image ID} for the judge and sandbox images.

Run it from the checkout that will be pinned. Docker is queried read-only (``image inspect``); Ollama is not contacted
(the pinned digest is recorded and preflight checks the live server against it).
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
VENDORED_OLLAMA = Path(r'E:\CSC2108Local\vendor\ollama-0.40.19\ollama.exe')
FROZEN_IMAGES = ('csc2108-judge:0.2.1', 'python:3.11-slim-bookworm')
SCHEMA = 'csc2108-fg3-freeze-v2'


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


def docker_image_id(image):
    p = subprocess.run(['docker', 'image', 'inspect', image, '--format', '{{.Id}}'], capture_output=True, text=True,
                       timeout=60)
    return p.stdout.strip() if p.returncode == 0 else None


def specs_bindings(specs_paths):
    """({specs path: sha256}, {plan path: sha256}) for the generated specs files and every plan they reference."""
    specs, plans = {}, {}
    for path in specs_paths:
        specs[str(Path(path))] = sha256_file(path)
        for spec in json.loads(Path(path).read_text(encoding='utf-8')):
            if spec.get('plan'):
                if not Path(spec['plan']).is_file():
                    raise SystemExit(f"{path}: plan artifact missing: {spec['plan']}")
                plans[spec['plan']] = sha256_file(spec['plan'])
    return specs, plans


def build_manifest(*, arms, specs_paths, task_manifest, label='', settings=None, commit, ollama_exe=VENDORED_OLLAMA,
                   model_digest=None, image_ids, repo=REPO, include_prompt_ids=True):
    from fg import bench
    if not specs_paths:
        raise SystemExit('at least one generated specs file (--specs) is required')
    missing_images = [k for k, v in image_ids.items() if not v]
    if missing_images:
        raise SystemExit(f'docker image ID not available for {missing_images}')
    if not Path(ollama_exe).is_file():
        raise SystemExit(f'Ollama executable not found: {ollama_exe}')
    specs, plans = specs_bindings(specs_paths)
    return {'schema': SCHEMA, 'label': label, 'commit': commit, 'arms': list(arms), 'files': exec_files(repo),
            'prompt_ids': prompt_ids() if include_prompt_ids else {}, 'settings': settings or {},
            'task_manifest': str(task_manifest), 'task_manifest_sha256': sha256_file(task_manifest),
            'specs': specs, 'plans': plans,
            'ollama_exe': str(ollama_exe), 'ollama_binary_sha256': sha256_file(ollama_exe),
            'ollama_version': bench.EXPECTED_OLLAMA, 'model_digest': model_digest or bench.EXPECTED_DIGEST,
            'images': dict(image_ids)}


def main(argv=None):
    p = argparse.ArgumentParser(prog='fg.freeze_fg3')
    p.add_argument('--arms', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--task-manifest', required=True)
    p.add_argument('--specs', nargs='+', required=True, help='every generated <batch>.specs.json of the benchmark')
    p.add_argument('--label', default='')
    p.add_argument('--settings', default='{}', help='JSON object of frozen run settings (informational)')
    p.add_argument('--ollama-exe', default=str(VENDORED_OLLAMA))
    p.add_argument('--model-digest', default=None, help='default: the pinned qwen3.5:9b digest (fg.bench)')
    p.add_argument('--image', action='append', default=None, help=f'default: {", ".join(FROZEN_IMAGES)}')
    p.add_argument('--image-id', action='append', default=[], help='IMAGE=ID (skips docker inspect for IMAGE)')
    a = p.parse_args(argv)
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(['git', 'status', '--porcelain', '--', 'fg', 'guided_agent', 'local_eval_v2', 'local_agent',
                            'local_baseline', 'planning_frontier', 'judge', 'enhanced_de'], cwd=REPO,
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit(f'refusing to freeze a dirty execution path:\n{dirty}')
    given = dict(x.split('=', 1) for x in a.image_id)
    image_ids = {img: given.get(img) or docker_image_id(img) for img in (a.image or list(FROZEN_IMAGES))}
    image_ids.update({k: v for k, v in given.items() if k not in image_ids})
    doc = build_manifest(arms=[x.strip() for x in a.arms.split(',') if x.strip()], specs_paths=a.specs,
                         task_manifest=a.task_manifest, label=a.label, settings=json.loads(a.settings), commit=commit,
                         ollama_exe=a.ollama_exe, model_digest=a.model_digest, image_ids=image_ids)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True), encoding='utf-8')
    print(a.out, commit, len(doc['files']), 'files', len(doc['prompt_ids']), 'prompt ids', len(doc['specs']),
          'specs files', len(doc['plans']), 'plans', len(doc['images']), 'images')


if __name__ == '__main__':
    main()
