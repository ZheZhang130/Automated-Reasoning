"""Compile a D2 bundle into a bank with compile-time builtins aligned to the F gate (python -m fg.compile_bank TASK...).

`enhanced_de.d2_contract.compile_d2_bank` runs the bundle module with `d2_contract._SAFE_BUILTINS`, which lacks pure
builtins such as `bytearray`; the F gate (`fg.f_verify._F_SAFE_BUILTINS`) allows them. A bundle that uses `bytearray`
therefore failed calibration completely (arc191_d, found by Gemini). This wrapper only swaps the builtin allow-list in
the trusted dispatcher; AST checks, seeds, pools, limits and calibration rules are unchanged. Recorded per bank as
`compiler: fg-aligned-builtins-v1`. No API call.
"""
import json
import os
import sys
from pathlib import Path

from enhanced_de import d2_contract as d2

from .f_verify import _F_SAFE_BUILTINS

STUDY = Path(os.environ.get('CSC2108_STUDY_ROOT') or r'E:\CSC2108Local\fg-study')
_OLD_WORKER = d2._MODULE_WORKER
_NEW_WORKER = _OLD_WORKER.replace(f'SAFE_BUILTINS = {d2._SAFE_BUILTINS!r}', f'SAFE_BUILTINS = {_F_SAFE_BUILTINS!r}')
_NEW_DISPATCHER = d2._MODULE_DISPATCHER.replace(f'WORKER = {_OLD_WORKER!r}', f'WORKER = {_NEW_WORKER!r}')
assert _NEW_WORKER != _OLD_WORKER and _NEW_DISPATCHER != d2._MODULE_DISPATCHER


def _runner(script, payload, *, timeout=25.0, memory='512m'):
    if script == d2._MODULE_DISPATCHER:
        script = _NEW_DISPATCHER
    return d2.run_in_throwaway_docker(script, payload, timeout=timeout, memory=memory)


def compile_bundle(bundle_path, out_path):
    art = json.loads(Path(bundle_path).read_text(encoding='utf-8'))
    if not art.get('valid', True):
        raise ValueError(f"invalid bundle: {art.get('invalid_reason')}")
    task = art['task_id']
    cases = json.loads((STUDY / 'bundles' / task / 'public_tests.json').read_text(encoding='utf-8'))
    bank = d2.compile_d2_bank(art, cases, docker_runner=_runner)
    bank |= {'bundle_provider': art.get('provider'), 'compiler': 'fg-aligned-builtins-v1'}
    Path(out_path).write_text(json.dumps(bank, indent=1), encoding='utf-8')
    return bank


def main(argv):
    for task in argv:
        task = task if task.startswith('lcb-') else 'lcb-atcoder-' + task
        bank = compile_bundle(STUDY / 'banks' / 'd2-api-bundles' / f'{task}.bundle.json',
                              STUDY / 'banks' / 'd2-api' / f'{task}.bank.json')
        print(task, 'val', bank['validator_public_ok'], 'prop', bank['property_enabled'], 'oracle',
              bank['oracle_enabled'], 'stress', bank['stress_enabled'], 'meta', len(bank['metamorphic_pairs']))


if __name__ == '__main__':
    main(sys.argv[1:])
