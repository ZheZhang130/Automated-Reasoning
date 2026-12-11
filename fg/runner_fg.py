"""One F/G-study attempt on the frozen runtime: official C plan injection plus dormant F gate / G controller hooks.

Invariants (tested in ``fg.test_runner_fg``):

* With no gate and no controller the classes behave exactly like ``guided_agent.backend.make_classes`` for C: the same
  ``inject-v1`` plan template, the same judge-public interception, no extra snapshots, no container-time change.
  Live C reruns through this runner are compared with the official C submissions (determinism check).
* The F gate runs only after an authoritative public PASS of a non-empty candidate, in its own throwaway sandbox. Its
  wall time is excluded from the local clocks (deadline and agent start time move forward together) and recorded as
  ``verification_seconds``; the public returncode stays 0 and the public report is unchanged above the note.
* The G controller arms at the first qualifying public failure and delivers one message after that observation, before
  the next model query. The frontier wait is excluded from the local clocks (as for official E).
* Nothing resets action, repair or format-error counters; no budget is granted.
"""
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from guided_agent import backend, guidance
from guided_agent.common import (ACTIONS, MODEL, PROFILE, REPAIRS, REPO, SECONDS, SEED, host_identity, read_json,
                                 sha256_bytes, sha256_file, sha256_text, settings, study_root, utc_now, write_json)
from guided_agent.runner import coding_usage, exit_status
from guided_agent.tasks import load_statement

ARMS = {
    # arm: (gate mode or None, g mode or None, loop breaker bool)
    'C': (None, None, False),
    'C+LB': (None, None, True),
    'C-R0': (None, None, False),  # labelled exploratory: plan-v1 + cached G-refresh-v2 recipe at turn 0
    'F-property': ('property', None, False), 'F-stress': ('stress', None, False), 'F-sham': ('sham', None, False),
    'F-oracle': ('oracle', None, False),
    'F-property-v2': ('property', None, False), 'F-sham-v2': ('sham', None, False), 'F-oracle-v2': ('oracle', None, False),
    'G-replan': (None, 'replan', False), 'G-refresh': (None, 'refresh', False), 'G-diagnosis': (None, 'diagnosis', False),
    'G-sham': (None, 'sham', False),
    'G-sham+LB': (None, 'sham', True),
    # --- G2/C2 arms ---
    'G2-replan': (None, None, False), 'G2-refresh': (None, None, False),
    'G2-diagnosis': (None, None, False), 'G2-sham': (None, None, False),
    'G2-defer-replan': (None, None, False), 'G2-defer-sham': (None, None, False),
    'G2x-replan': (None, None, False),
    'C2-refined': (None, None, False), 'C2-direct': (None, None, False),
    'C2-refined+G2-replan': (None, None, False), 'C2-refined+G2-refresh': (None, None, False),
    'C2-refined+G2-sham': (None, None, False), 'C2-refined+G2-defer-replan': (None, None, False),
    'C2-refined+G2x-replan': (None, None, False),
    'C2-direct+G2-replan': (None, None, False), 'C2-direct+G2-refresh': (None, None, False),
    'C2-direct+G2-sham': (None, None, False), 'C2-direct+G2-defer-replan': (None, None, False),
    'C2-direct+G2x-replan': (None, None, False),
    # --- end G2/C2 arms ---
}
# --- G2/C2 arms ---
# arm -> (c2_mode or None, g2_mode or None, g2_trigger_policy or None)
G2_C2_ARMS = {
    'G2-replan': (None, 'replan', 'strict'),
    'G2-refresh': (None, 'refresh', 'strict'),
    'G2-diagnosis': (None, 'diagnosis', 'strict'),
    'G2-sham': (None, 'sham', 'strict'),
    'G2-defer-replan': (None, 'replan', 'defer'),
    'G2-defer-sham': (None, 'sham', 'defer'),
    'G2x-replan': (None, 'replan', 'multi2'),
    'C2-refined': ('refined', None, None),
    'C2-direct': ('direct', None, None),
    'C2-refined+G2-replan': ('refined', 'replan', 'strict'),
    'C2-refined+G2-refresh': ('refined', 'refresh', 'strict'),
    'C2-refined+G2-sham': ('refined', 'sham', 'strict'),
    'C2-refined+G2-defer-replan': ('refined', 'replan', 'defer'),
    'C2-refined+G2x-replan': ('refined', 'replan', 'multi2'),
    'C2-direct+G2-replan': ('direct', 'replan', 'strict'),
    'C2-direct+G2-refresh': ('direct', 'refresh', 'strict'),
    'C2-direct+G2-sham': ('direct', 'sham', 'strict'),
    'C2-direct+G2-defer-replan': ('direct', 'replan', 'defer'),
    'C2-direct+G2x-replan': ('direct', 'replan', 'multi2'),
}
# --- end G2/C2 arms ---

# --- G3 arms ---
# arm -> (g3_mode, g3_trigger_policy)
G3_ARMS = {
    'G3-replan': ('replan', 'strict'),
    'G3-defer': ('replan', 'defer'),
    'G3-refresh': ('refresh', 'strict'),
    'G3-codeonly': ('codeonly', 'strict'),
}
ARMS |= {arm: (None, None, False) for arm in G3_ARMS}
# --- end G3 arms ---

# --- F2 arms ---
F2_ARMS = {
    'F2-replan': 'replan',
    'F2-oracle-replan': 'oracle-replan',
    'F2-example': 'example',
    'F2-blind': 'blind',
    'F2-blind-pass': 'blind',  # deployable blind audit at the first public pass (no gate); A5
    'F2-sham': 'sham',
    'F2-at-fail': 'at-fail',
    'F2-at-fail-public': 'at-fail-public',
}
ARMS |= {arm: (None, None, False) for arm in F2_ARMS}
# --- end F2 arms ---
# --- F3 arms ---
# F3 (FG3): spec-gated review with KEEP abstention, local recheck and public-only rollback (fg/f3_augment.py).
F3_ARMS = {'F3-verify': 'verify', 'F3-blind-gate': 'blind-gate', 'F3-example': 'example',
           'F3-audit-pass': 'audit-pass'}
ARMS |= {arm: (None, None, False) for arm in F3_ARMS}
# --- end F3 arms ---
# --- F4 arms ---
# Statement-only spec feedback in the local check loop.
from .f4_tdd import F4_ARMS, wait_allowance as f4_wait_allowance  # noqa: E402
ARMS |= {arm: (None, None, False) for arm in F4_ARMS}
# --- end F4 arms ---
# --- A/B arms ---
from .ab_arms import AB_ARMS  # noqa: E402  official A (local only) and B (frontier coder), see fg/ab_arms.py
ARMS |= {arm: (None, None, False) for arm in AB_ARMS}
# --- end A/B arms ---
F_DELIVERY_POLICY = {'F-property-v2': 'v2', 'F-sham-v2': 'v2', 'F-oracle-v2': 'v2'}
VERIFY_DIR = '/workspace/.verify'


def source_state():
    try:
        head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(['git', 'status', '--porcelain', '--', 'fg', 'guided_agent', 'enhanced_de', 'local_eval_v2',
                                'local_baseline', 'local_agent', 'judge', 'planning_frontier'],
                               cwd=REPO, capture_output=True, text=True).stdout.strip()
    except OSError:
        return {'commit': None, 'dirty': None}
    files = {p.name: sha256_file(p) for p in sorted((REPO / 'fg').glob('*.py'))}
    return {'commit': head, 'dirty': bool(dirty), 'dirty_paths': dirty.splitlines()[:20], 'fg_sha256': files}


def write_workspace_files(container_id, files, timeout=20):
    """Write harness data files (never check code) into the agent container; returns the written paths."""
    written = []
    for name, data in (files or {}).items():
        safe = Path(name).name
        if not safe or safe.startswith('.') or safe != name:
            raise ValueError(f'unsafe workspace file name {name!r}')
        path = f'{VERIFY_DIR}/{safe}'
        script = ("import os,sys,base64; os.makedirs('/workspace/.verify', exist_ok=True); "
                  f"open({path!r},'wb').write(base64.b64decode(sys.stdin.read()))")
        subprocess.run(['docker', 'exec', '-i', container_id, 'python', '-I', '-c', script],
                       input=base64.b64encode(data).decode('ascii'), capture_output=True, text=True,
                       timeout=timeout, check=True)
        written.append(path)
    return written


def make_classes(runtime, *, judge, task_id, attempts, guidance_text, template, gate=None, controller=None,
                 loop_breaker=None, f2_controller=None, f4_controller=None):
    v3 = runtime.v3

    class FGAgent(runtime.Agent):
        def __init__(self, *args, instance_template, **kwargs):
            if guidance_text is not None:
                instance_template = template
            super().__init__(*args, instance_template=instance_template, **kwargs)
            self.instance_template_used = instance_template
            self.env.fg_agent = self

        def run(self, task='', **kwargs):
            if guidance_text is not None:
                kwargs = kwargs | {'guide': guidance_text}
            return super().run(task, **kwargs)

        def execute_actions(self, message):
            track_ev = loop_breaker is not None or hasattr(controller, 'observe_non_test_step')
            before_ev = len(self.env.evidence) if track_ev else 0
            observations = super().execute_actions(message)
            ev = self.env.evidence[-1] if (track_ev and len(self.env.evidence) > before_ev) else None
            # --- G2/C2 arms ---
            if (controller is not None and hasattr(controller, 'observe_non_test_step')
                    and not (ev and ev.get('recognized_public_test'))):
                controller.observe_non_test_step(self)
            # --- end G2/C2 arms ---
            g_added = None
            if controller is not None and controller.pending is not None:
                g_added = controller.deliver(self) or []
                observations = observations + g_added
            # --- F2 arms ---
            if f2_controller is not None:
                f2_added = f2_controller.deliver(
                    self, write_files_fn=lambda wf: write_workspace_files(self.env.container_id, wf)
                ) or []
                if f2_added:
                    observations = observations + f2_added
            # --- end F2 arms ---
            # --- F4 arms ---
            if f4_controller is not None and f4_controller.pending is not None:
                additions = f4_controller.deliver(
                    self, write_files_fn=lambda wf: write_workspace_files(self.env.container_id, wf))
                observations = observations + (additions or [])
            # --- end F4 arms ---
            if loop_breaker is not None:
                lb_added = loop_breaker.after_step(self, message, attempts=attempts, evidence_event=ev,
                                                   suppress_delivery=bool(g_added))
                if lb_added:
                    observations = observations + lb_added
            return observations

        # --- G3 arms ---
        def add_messages(self, *messages):
            added = super().add_messages(*messages)
            if (controller is not None
                    and getattr(controller, 'handle_format_error_inline', False)
                    and not any(isinstance(m, dict) and m.get('role') == 'exit' for m in messages)
                    and any(isinstance(m, dict) and (m.get('extra') or {}).get('interrupt_type') == 'FormatError'
                            for m in messages)):
                if controller.observe_format_error(self) and controller.pending is not None:
                    g_added = controller.deliver(self) or []
                    if g_added:
                        added = added + g_added
            return added
        # --- end G3 arms ---

    class FGEnvironment(runtime.Environment):
        def __init__(self, *args, **kwargs):
            extra = 0
            if controller is not None:
                extra += int(controller.max_wait_seconds) + 30
            if gate is not None:
                extra += 300  # gate wall time is excluded from the local clock, so the container must outlive it
            # --- F2 arms ---
            if f2_controller is not None:
                extra += int(f2_controller.max_wait_seconds) + 300
            # --- end F2 arms ---
            # --- F4 arms ---
            if f4_controller is not None:
                extra += f4_wait_allowance(f4_controller.arm) + 300
            # --- end F4 arms ---
            if extra and isinstance(kwargs.get('container_timeout'), str):
                seconds = int(kwargs['container_timeout'].rstrip('s'))
                kwargs['container_timeout'] = f'{seconds + extra}s'
            super().__init__(*args, **kwargs)
            self.fg_agent = None
            self.verification = []

        def execute(self, action, cwd='', *, timeout=None):
            command = action.get('command', '')
            if isinstance(command, str) and runtime.TEST_PATTERN.fullmatch(command):
                return self._public_judge(command)
            return super().execute(action, cwd, timeout=timeout)

        def _run_gate(self, source, digest):
            started_mono, started_wall = time.monotonic(), time.time()
            entry, text, files = {}, '', {}
            try:
                entry, text, files = gate.on_public_pass(source, digest)
                if text and files:
                    entry['workspace_files'] = write_workspace_files(self.container_id, files)
            except Exception as error:  # the gate must never break the run: silent + logged
                entry = dict(entry or {}) | {'runner_error': f'{type(error).__name__}: {error}'}
                text = ''
            finally:
                waited = time.monotonic() - started_mono
                self.deadline += waited
                if self.fg_agent is not None and hasattr(self.fg_agent, '_start_time'):
                    self.fg_agent._start_time += time.time() - started_wall
                entry = dict(entry or {}) | {'verification_seconds': round(waited, 3), 'action': self.budget.actions,
                                             'delivered_note': bool(text)}
                self.verification.append(entry)
            return entry, text

        # --- F4 arms ---
        def _f4_check(self, result, source, digest, returncode):
            """One F4 call: ``(extra_text, agent_returncode)``; its wall time is excluded from the local clocks."""
            from .f4_tdd import compose_output
            started = time.perf_counter()
            try:
                extra, visible = f4_controller.on_public_check(
                    result=result, source=source, digest=digest, budget=self.budget, deadline=self.deadline)
                return compose_output(result.get('report', ''), extra), visible, bool(extra)
            except Exception as error:  # never break the run: C's output, logged
                f4_controller.record['errors'].append(f'runner: {type(error).__name__}: {error}'[:300])
                return result.get('report', ''), returncode, False
            finally:
                elapsed = time.perf_counter() - started
                f4_controller.hook_seconds += elapsed
                self.deadline += elapsed
                if isinstance(getattr(self.fg_agent, '_start_time', None), (int, float)):
                    self.fg_agent._start_time += elapsed
        # --- end F4 arms ---

        def _public_judge(self, command):
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise v3.limits('Deadline')
            self.budget.before()
            source = self.snapshot()
            started = time.monotonic()
            digest = hashlib.sha256(source).hexdigest() if source is not None else None
            result = judge.run(task_id, source or b'', timeout=max(10.0, min(120.0, remaining)))
            attempts.append({'seq': len(attempts) + 1, 'time': utc_now(), 'result': result, 'delivered': True,
                             'action': self.budget.actions, 'source_sha256': digest})
            self.last_candidate = source
            if result.get('status') == 'infrastructure_error' or result.get('task_id') != task_id \
                    or result.get('suite') != 'public':
                attempts[-1]['delivered'] = False
                self.evidence.append({'command': command, 'action': self.budget.actions, 'source_sha256': digest,
                                      'judge_infrastructure_error': result.get('error') or result.get('status')})
                if controller is not None:
                    controller.observe_infrastructure_error(action=self.budget.actions,
                                                            error=result.get('error') or result.get('status'))
                # --- F2 arms ---
                if f2_controller is not None:
                    f2_controller.observe_infrastructure_error(action=self.budget.actions,
                                                               error=result.get('error') or result.get('status'))
                # --- end F2 arms ---
                raise v3.limits('InfrastructureError')
            returncode = 0 if result['status'] == 'pass' else 1
            report = result.get('report', '')
            gate_entry = None
            if gate is not None and result['status'] == 'pass' and source and source.strip():
                gate_entry, text = self._run_gate(source, digest)
                if text:
                    report = report.rstrip() + '\n\n' + text.strip() + '\n'
            visible_returncode, f4_info = returncode, None
            # --- F4 arms ---
            if f4_controller is not None:
                report, visible_returncode, delivered = self._f4_check(result, source, digest, returncode)
                f4_info = {'public_returncode': returncode, 'agent_returncode': visible_returncode,
                           'report': delivered}
            # --- end F4 arms ---
            output = {'output': report, 'returncode': visible_returncode, 'exception_info': ''}
            event = {'command': command, 'action': self.budget.actions, 'elapsed_seconds': time.monotonic() - started,
                     'source_sha256': digest, 'recognized_public_test': True, 'public_status': result['status'],
                     'judge': {k: result.get(k) for k in ('status', 'passed', 'total', 'verdict_counts', 'code_sha256',
                                                          'tests_sha256', 'judge_version')}, **output}
            if gate_entry is not None:
                event['f_gate'] = {k: gate_entry.get(k) for k in ('fired', 'reason', 'verification_seconds',
                                                                  'delivered_note', 'runner_error')}
            if f4_info is not None:
                event['f4'] = f4_info
            self.evidence.append(event)
            self.budget.tested(digest, returncode)  # always the PUBLIC returncode (F4 never consumes repair groups)
            if controller is not None:
                controller.on_public_result(result=result, source=source, digest=digest, budget=self.budget,
                                            deadline=self.deadline)
            # --- F2 arms ---
            if f2_controller is not None:
                f2_controller.on_public_result(result=result, source=source or b'', digest=digest or '',
                                               budget=self.budget, deadline=self.deadline)
            # --- end F2 arms ---
            return output

    return FGAgent, FGEnvironment


RECIPE_UPFRONT_HEADER = ('## Refined recipe from a second review\nA stronger model re-read the problem statement and '
                         'the plan above (it saw no program or test result) and wrote this concrete recipe. It has not '
                         'been verified; check it against the statement and the public tests.')


def _recipe_upfront(spec, statement, plan_text):
    """C-R0 (labelled exploratory variant): append a cached, statement+plan-bound G-refresh-v2 recipe at turn 0."""
    from . import g_replan
    art = read_json(spec['recipe_upfront'])
    binding = art.get('binding') or {}
    text = (art.get('response') or {}).get('text') or ''
    if (binding.get('prompt_id') != 'G-refresh-v2' or binding.get('statement_sha256') != sha256_text(statement)
            or binding.get('plan_sha256') != sha256_text(plan_text) or art.get('text_sha256') != sha256_text(text)
            or g_replan.validate('G-refresh-v2', text)):
        raise ValueError('recipe artifact does not bind to this statement and plan (or is invalid)')
    parts = [RECIPE_UPFRONT_HEADER]
    for heading in ('## Plan to implement now', '## Check'):
        parts.append(heading.replace('## ', '### ') + '\n' + g_replan.section(text, heading, g_replan.RECIPE_HEADINGS))
    return '\n\n'.join(parts), {'recipe_artifact': str(spec['recipe_upfront']),
                                'recipe_artifact_sha256': sha256_file(spec['recipe_upfront']),
                                'recipe_text_sha256': art.get('text_sha256')}


# --- F5 arms ---
from .f5_plan import F5_ARMS, INTEGRATED_ARM  # noqa: E402

F5_RUN_ARMS = (*F5_ARMS, INTEGRATED_ARM)
ARMS |= {arm: ARMS['C'] for arm in F5_RUN_ARMS}


def _load_f5_plan(spec, statement, task_id):
    from .f5_plan import load_revision

    if not all(spec.get(key) for key in ('plan', 'f5_review', 'f5_review_sha256')):
        raise ValueError('F5 arms require plan, f5_review and f5_review_sha256')
    plan, template, provenance = _load_plan(spec | {'arm': 'C'}, statement, task_id)
    arm = 'F5-exec' if spec['arm'] == INTEGRATED_ARM else spec['arm']
    text, review = load_revision(spec['f5_review'], spec['f5_review_sha256'], task_id=task_id, arm=arm,
                                 plan_sha=provenance['artifact_sha256'], statement=statement, plan_text=plan)
    provenance |= {'f5_review': str(spec['f5_review']), 'f5_review_sha256': spec['f5_review_sha256'],
                   'f5_arm': arm, 'f5_status': review['status'], 'f5_prompt_id': review.get('prompt_id'),
                   'f5_prompt_sha256': review.get('prompt_sha256'), 'f5_messages_sha256': review.get('messages_sha256'),
                   'f5_revised_plan_sha256': review['revised_plan_sha256'],
                   'f5_spec_bundle_sha256': review.get('spec_bundle_sha256'),
                   'f5_validated_examples_sha256': review.get('validated_examples_sha256'),
                   'f5_inherited_from': review.get('inherited_from'),
                   'f5_model_sha256': review.get('model_sha256'), 'f5_evidence_sha256': review.get('evidence_sha256')}
    return text, template, provenance


def _f5_f3_spec(spec):
    f3 = dict(spec.get('f3') or {})
    if f3.get('stress_policy', 'trigger') != 'trigger':
        raise ValueError('F5-exec+F3 requires F3 stress_policy=trigger')
    return spec | {'arm': 'F3-verify', 'f3': f3 | {'stress_policy': 'trigger'}}
# --- end F5 arms ---


def _load_plan(spec, statement, task_id):
    if spec.get('arm') in F5_RUN_ARMS:
        return _load_f5_plan(spec, statement, task_id)
    # --- A/B arms ---
    if spec.get('arm') in AB_ARMS:
        from . import ab_arms
        return ab_arms.load_plan(spec)
    # --- end A/B arms ---
    # --- G2/C2 arms ---
    c2_mode = G2_C2_ARMS.get(spec.get('arm'), (None, None, None))[0]
    if c2_mode is not None:
        from . import c2_plans
        if not spec.get('c2_plan'):
            raise ValueError(f"arm {spec.get('arm')!r} requires c2_plan")
        plan_v1_text = plan_v1_raw = plan_v1_path = None
        if c2_mode == 'refined':
            if not spec.get('plan'):
                raise ValueError(f"arm {spec.get('arm')!r} requires plan (plan-v1) to verify refined binding")
            plan_v1_path = spec['plan']
            generated, plan_v1_raw = guidance.load_for_run(plan_v1_path, statement)
            if plan_v1_raw['kind'] != 'plan' or plan_v1_raw['task_id'] != task_id or plan_v1_raw.get('prompt_id') != 'plan-v1':
                raise ValueError('plan artifact does not match this task / plan-v1')
            plan_v1_text = generated['text']
        return c2_plans.load_c2_plan(
            spec['c2_plan'], statement, task_id, expected_mode=c2_mode,
            plan_v1_text=plan_v1_text, plan_v1_raw=plan_v1_raw, plan_v1_path=plan_v1_path,
        )
    # --- end G2/C2 arms ---
    generated, raw = guidance.load_for_run(spec['plan'], statement)
    if raw['kind'] != 'plan' or raw['task_id'] != task_id or raw.get('prompt_id') != 'plan-v1':
        raise ValueError('plan artifact does not match this task / plan-v1')
    provenance = {k: raw.get(k) for k in ('provider', 'label', 'prompt_id', 'requested_model', 'observed_model',
                                          'reasoning_effort', 'statement_sha256', 'system_prompt_sha256',
                                          'latency_seconds', 'cost_usd', 'word_count', 'created_utc')}
    provenance |= {'artifact': str(spec['plan']), 'artifact_sha256': sha256_file(spec['plan']),
                   'usage': raw.get('usage')}
    # --- F4 arms ---
    if spec.get('arm') in F4_ARMS and provenance['artifact_sha256'] != spec.get('plan_sha256'):
        raise ValueError('F4 plan_sha256 does not match the plan artifact')
    # --- end F4 arms ---
    text = generated['text']
    if spec.get('recipe_upfront'):
        if spec.get('arm') != 'C-R0':
            raise ValueError('recipe_upfront is only valid for the labelled C-R0 arm')
        extra, info = _recipe_upfront(spec, statement, text)
        text = text.rstrip() + '\n\n' + extra
        provenance |= info
    elif spec.get('arm') == 'C-R0':
        raise ValueError('C-R0 requires recipe_upfront')
    return text, guidance.INJECTION['inject-v1']['plan'], provenance


def _build_hooks(spec, study, out, statement, plan_text, task_id):
    gate_mode, g_mode, lb_enabled = ARMS[spec['arm']]
    gate = controller = loop_breaker = None
    if gate_mode:
        from . import f_verify
        fspec = spec.get('f') or {}
        bank = f_verify.load_bank(fspec['bank_path'], statement)
        fopts = dict(fspec.get('options') or {})
        arm_policy = F_DELIVERY_POLICY.get(spec['arm'])
        if arm_policy is not None:
            if 'delivery_policy' in fopts and fopts['delivery_policy'] != arm_policy:
                raise ValueError(f"arm {spec['arm']!r} requires delivery_policy={arm_policy!r}")
            fopts['delivery_policy'] = arm_policy
        gate = f_verify.FGate(bank, mode=gate_mode, **fopts)
    if g_mode:
        from . import g_replan
        gspec = spec.get('g') or {}
        provider = None if g_mode == 'sham' else g_replan.make_provider(gspec.get('provider') or {}, study, mode=g_mode)
        controller = g_replan.GController(mode=g_mode, provider=provider, statement=statement, plan_text=plan_text,
                                          task_id=task_id, out_dir=out / 'g', max_wait_seconds=gspec.get('timeout', 300))
    # --- G2/C2 arms ---
    _, g2_mode, g2_policy = G2_C2_ARMS.get(spec['arm'], (None, None, None))
    if g2_mode:
        from . import g2_replan
        g2spec = spec.get('g2') or spec.get('g') or {}
        if 'trigger_policy' in g2spec and g2spec['trigger_policy'] != g2_policy:
            raise ValueError(f"arm {spec['arm']!r} requires trigger_policy={g2_policy!r}")
        provider = None if g2_mode == 'sham' else g2_replan.make_provider(
            g2spec.get('provider') or {}, study, mode=g2_mode, arm=spec['arm'])
        controller = g2_replan.GController2(
            mode=g2_mode, provider=provider, statement=statement, plan_text=plan_text, task_id=task_id,
            out_dir=out / 'g2', trigger_policy=g2_policy,
            max_wait_seconds=g2spec.get('timeout', 300),
        )
    # --- end G2/C2 arms ---
    # --- G3 arms ---
    g3_arm_cfg = G3_ARMS.get(spec['arm'])
    if g3_arm_cfg is not None:
        from . import g3_replan
        g3_mode, g3_policy = g3_arm_cfg
        g3spec = spec.get('g3') or spec.get('g2') or spec.get('g') or {}
        if 'trigger_policy' in g3spec and g3spec['trigger_policy'] != g3_policy:
            raise ValueError(f"arm {spec['arm']!r} requires trigger_policy={g3_policy!r}")
        draw_index = int(g3spec.get('draw_index', spec.get('draw_index', 1)))
        seed = int(spec.get('seed', SEED))
        provider = g3_replan.make_provider(
            g3spec.get('provider') or {}, study, mode=g3_mode, arm=spec['arm'],
            seed=seed, draw_index=draw_index,
        )
        controller = g3_replan.GController3(
            mode=g3_mode, provider=provider, statement=statement, plan_text=plan_text, task_id=task_id,
            out_dir=out / 'g3', trigger_policy=g3_policy, arm=spec['arm'],
            seed=seed, draw_index=draw_index,
            max_wait_seconds=g3spec.get('timeout', 300),
        )
    # --- end G3 arms ---
    if lb_enabled:
        from . import interface_lb
        lbspec = spec.get('lb') or {}
        loop_breaker = interface_lb.LoopBreaker(**lbspec)
    return gate, controller, loop_breaker


# --- F2 arms ---
def _build_f2_hook(spec, study, out, statement, plan_text, task_id):
    f2_mode = F2_ARMS.get(spec['arm'])
    if not f2_mode:
        return None
    from . import f2_augment
    return f2_augment.build_controller_from_spec(
        f2_mode=f2_mode, spec=spec, study=study, out_dir=out / 'f2',
        statement=statement, plan_text=plan_text, task_id=task_id,
    )
# --- end F2 arms ---


# --- F3 arms ---
def _build_f3_hook(spec, study, out, statement, plan_text, task_id):
    """F3 controller (duck-typed like the F2 controller, so it rides the F2 hook points unchanged)."""
    if spec['arm'] == INTEGRATED_ARM:
        spec = _f5_f3_spec(spec)
    if spec['arm'] not in F3_ARMS:
        return None
    from . import f3_augment
    return f3_augment.build_controller_from_spec(arm=spec['arm'], spec=spec, study=study, out_dir=out / 'f3',
                                                 statement=statement, plan_text=plan_text, task_id=task_id)


def _f3_finish(record, f3c, agent_dir, judge, task_id):
    """Relabel the F3 record and apply the public-tests-only rollback to agent_dir/solution.py."""
    prev = record.pop('f2', None) or {}
    solution = agent_dir / 'solution.py'
    final = solution.read_bytes() if solution.exists() else None
    chosen, rb = f3c.choose_submission(final, public_judge=lambda b: judge.run(task_id, b, timeout=120.0))
    if rb.get('rolled_back') and chosen:
        if final is not None:
            shutil.copyfile(solution, agent_dir / 'solution.pre_f3_rollback.py')
        solution.write_bytes(chosen)
    record['f3'] = f3c.finalize() | {k: prev.get(k) for k in ('trajectory_message_count', 'event_count')}
    record['guidance'] = dict(record.get('guidance') or {}) | {
        'kind': 'f3:' + f3c.arm, 'gate_label': f3c.record['gate_label'], 'verdict': f3c.record['verdict'],
        'abstained': f3c.record['abstained'], 'rolled_back': bool(rb.get('rolled_back'))}
# --- end F3 arms ---


# --- F4 arms ---
def _build_f4_hook(spec, study, out, statement, plan_text, task_id):
    if spec['arm'] not in F4_ARMS:
        return None
    from . import f4_tdd
    return f4_tdd.build_controller_from_spec(arm=spec['arm'], spec=spec, study=study, out_dir=out / 'f4',
                                             statement=statement, plan_text=plan_text, task_id=task_id)


def _f4_finish(record, f4c, agent_dir, judge, task_id):
    """Apply public and spec acceptance before the runner writes submission.py."""
    solution = agent_dir / 'solution.py'
    final = solution.read_bytes() if solution.exists() else None
    chosen, acc = f4c.choose_submission(final, public_judge=lambda b: judge.run(task_id, b, timeout=120.0))
    if acc['replaced'] and chosen is not None:
        if final is not None:
            shutil.copyfile(solution, agent_dir / 'solution.pre_f4_select.py')
        solution.write_bytes(chosen)
    f4 = record['f4'] = f4c.finalize(gross=record.get('local_coding_seconds'),
                                    net=record.get('local_coding_seconds_net'))
    esc = f4['escalation'] or {}
    record.update(gate_seconds=f4['gate_seconds'], spec_author_seconds=f4['spec_author_seconds'],
                  frontier_wait_seconds=f4['frontier_wait_seconds'])
    record['guidance'] = {
        'kind': 'f4:' + f4c.arm, 'reports_delivered': f4['reports_delivered'], 'components': f4['components'],
        'escalation_reached': bool(f4['escalation_point']), 'escalated': bool(esc.get('requested')),
        'delivered': bool(f4['reports_delivered'] or esc.get('delivered')),
        'replaced_by_acceptance': acc['replaced'], 'differs_from_public_only': acc['differs_from_public_only']}
    record['usage']['guidance'] = f4c.usage_guidance
# --- end F4 arms ---


def run_attempt(spec):
    host = settings(spec.get('backend', 'auto'))
    study = study_root(host, spec.get('study'))
    task_id, arm = spec['task_id'], spec['arm']
    if arm not in ARMS:
        raise ValueError(f'Unknown arm {arm!r}')
    out = Path(spec['output'])
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / 'spec.json', spec)
    statement = load_statement(study, task_id)
    record = {'run_id': spec['run_id'], 'task_id': task_id, 'arm': arm, 'condition': arm.split('-')[0],
              'state_id': spec.get('state_id'), 'cohort': spec.get('cohort'), 'batch': spec.get('batch'),
              'coding_model': MODEL, 'exit_status': 'infra_error', 'raw_exit_status': None, 'submission_sha256': None,
              'n_actions': 0, 'n_repairs': 0, 'seed': spec.get('seed', SEED), 'profile': PROFILE,
              'budgets': {'actions': ACTIONS, 'repairs': REPAIRS, 'seconds': SECONDS, 'request_seconds': 180},
              'usage': {'coding': [], 'guidance': []}, 'host_identity': host_identity(), 'host_backend': host.backend,
              'started_utc': utc_now(), 'source': source_state(), 'injection': 'inject-v1'}
    attempts = []
    gate = controller = loop_breaker = f4_controller = None
    if ARMS[arm][2]:
        record['interface'] = 'lb-v1'
    # --- A/B arms ---
    b_coder = None
    if arm in AB_ARMS:
        record['injection'] = None  # official A/B: no guidance block
        record['guidance'] = {'kind': None, 'triggered': False, 'delivered': False, 'error': None}
    # --- end A/B arms ---
    started = time.monotonic()
    agent_dir = out / ('agent-' + spec['run_id'])
    try:
        from local_agent.cli import verify
        record['frozen_verification'] = {k: v for k, v in verify(settings=host).items()
                                         if k in ('frozen_files_verified', 'model_digest', 'selection_sha256',
                                                  'system_prompt_sha256', 'packages', 'ollama', 'image_ids')}
        plan_text, template, record['plan_provenance'] = _load_plan(spec, statement, task_id)
        gate, controller, loop_breaker = _build_hooks(spec, study, out, statement, plan_text, task_id)
        f2_controller = _build_f2_hook(spec, study, out, statement, plan_text, task_id)
        # --- F3 arms ---
        if f2_controller is None:
            f2_controller = _build_f3_hook(spec, study, out, statement, plan_text, task_id)
        # --- end F3 arms ---
        # --- F4 arms ---
        f4_controller = _build_f4_hook(spec, study, out, statement, plan_text, task_id)
        # --- end F4 arms ---
        runtime = backend.frozen_runtime(host)
        base, adapter = backend.host_base_function(runtime, host)
        judge = backend.judge_client(study, 'public')
        # --- A/B arms ---
        if (spec.get('bench') or {}).get('lane') == 'api':
            # API lane (B beside a GPU batch): its own judge-public container (same image, same suite bytes), so
            # its up()/recreate can never kill a GPU run's in-flight judgement.
            judge.name += '-api'
        # --- end A/B arms ---
        info = judge.up()
        if task_id not in info.get('tasks', []):
            raise RuntimeError('judge-public does not hold this task')
        record['judge_public'] = {k: info.get(k) for k in ('judge_version', 'suite', 'tests_sha256', 'fingerprint')}
        # --- bench provenance ---
        record['judge_public']['container'] = judge.name
        from . import ab_arms
        ab_arms.provenance(record, spec, judge)
        # --- end bench provenance ---
        agent_cls, env_cls = make_classes(runtime, judge=judge, task_id=task_id, attempts=attempts,
                                          guidance_text=plan_text, template=template, gate=gate, controller=controller,
                                          loop_breaker=loop_breaker, f2_controller=f2_controller,
                                          f4_controller=f4_controller)
        extra, model_name, lock = {}, MODEL, True
        # --- A/B arms ---
        if arm in AB_ARMS:
            b_coder, extra, model_name, lock = ab_arms.coder_globals(spec, study, out, base, runtime, record)
        elif (spec.get('coder') or {}).get('provider') not in (None, 'scripted'):
            raise ValueError('only arm B may substitute a frontier coder')
        # --- end A/B arms ---
        if spec.get('coder') and b_coder is None:
            # Labelled TEST DEVICE only: a scripted coder replaces the local model (no GPU) to exercise the hooks
            # end to end in the real sandbox and judge. Never used for experimental runs.
            if spec['coder'].get('provider') != 'scripted':
                raise ValueError('only the scripted test coder may replace the local model in the F/G study')
            from guided_agent import frontier_coder
            coder = frontier_coder.make_coder(spec['coder'], study, out / 'coder')
            extra = frontier_coder.non_ollama_globals(base.__globals__, frontier_coder.make_coder_class(runtime, coder),
                                                      'frontier:' + coder.model_label)
            model_name, lock = 'frontier:' + coder.model_label, False
            record['coding_model'] = model_name
            record['test_device'] = 'scripted-coder'
        run = backend.bound_run(base, agent_cls, env_cls, extra)
        record['host_adapter'] = adapter
        from local_agent.platform_support import model_lock
        import contextlib
        coding_started = time.monotonic()
        with (model_lock(host) if lock else contextlib.nullcontext()):
            frozen = run(study / 'bundles' / task_id, agent_dir, model_name, PROFILE, seed=record['seed'],
                         actions=ACTIONS, repairs=REPAIRS, seconds=SECONDS)
        record['local_coding_seconds'] = round(time.monotonic() - coding_started, 2)
        events = frozen.get('events') or []
        excluded = 0.0
        if gate is not None:
            record['f_gate'] = gate.summary()
            gate_events = [e for e in events if e.get('f_gate')]
            record['verification_seconds'] = round(sum((e['f_gate'] or {}).get('verification_seconds') or 0
                                                       for e in gate_events), 3)
            excluded += record['verification_seconds']
            record['guidance'] = {'kind': 'f:' + gate.mode, 'triggered': bool(gate_events),
                                  'delivered': any((e['f_gate'] or {}).get('delivered_note') for e in gate_events)}
        if controller is not None:
            trajectory = agent_dir / 'trajectory.json'
            messages = read_json(trajectory)['messages'] if trajectory.exists() else []
            record['g'] = controller.finalize(messages, events)
            record['g']['observations'] = controller.observations
            wait = float(record['g'].get('frontier_wait_seconds') or 0.0)
            record['frontier_wait_seconds'] = wait
            excluded += wait
            resp = record['g'].get('response') or {}
            # --- G2/C2 arms ---
            if record['g'].get('version') == 'g2-v1':
                record['guidance'] = {
                    'kind': 'g2:' + controller.mode,
                    'trigger_policy': record['g'].get('trigger_policy'),
                    'triggered': record['g']['trigger_observed'],
                    'requested': record['g']['frontier_requested'],
                    'delivered': record['g']['delivered'],
                    'delivered_count': record['g'].get('delivered_count', 0),
                    'trigger_model_call_index': record['g'].get('trigger_model_call_index'),
                    'trigger_model_call_indices': record['g'].get('trigger_model_call_indices') or [],
                    'decision': record['g'].get('decision'),
                    'defect_class': record['g'].get('defect_class'),
                    'error': record['g']['error_category'],
                }
                g2_usage = []
                for iv in record['g'].get('interventions') or []:
                    iv_resp = iv.get('response') or {}
                    if iv_resp:
                        g2_usage.append({'usage': iv_resp.get('usage'), 'cost_usd': iv_resp.get('cost_usd'),
                                         'latency_seconds': iv_resp.get('latency_seconds'),
                                         'provider': iv_resp.get('provider'), 'intervention_index': iv.get('index')})
                if g2_usage:
                    record['usage']['guidance'] = g2_usage
            else:
                record['guidance'] = {'kind': 'g:' + controller.mode, 'triggered': record['g']['trigger_observed'],
                                      'requested': record['g']['frontier_requested'], 'delivered': record['g']['delivered'],
                                      'error': record['g']['error_category']}
                if resp:
                    record['usage']['guidance'] = [{'usage': resp.get('usage'), 'cost_usd': resp.get('cost_usd'),
                                                    'latency_seconds': resp.get('latency_seconds'),
                                                    'provider': resp.get('provider')}]
            # --- end G2/C2 arms ---
            # --- G3 arms ---
            if record['g'].get('version') == 'g3-v1':
                record['guidance'] = {
                    'kind': 'g3:' + controller.mode,
                    'arm': record['g'].get('arm'),
                    'trigger_policy': record['g'].get('trigger_policy'),
                    'triggered': record['g']['trigger_observed'],
                    'requested': record['g']['frontier_requested'],
                    'delivered': record['g']['delivered'],
                    'abstained': record['g'].get('abstained', False),
                    'abstention_reason': record['g'].get('abstention_reason'),
                    'delivered_count': record['g'].get('delivered_count', 0),
                    'trigger_model_call_index': record['g'].get('trigger_model_call_index'),
                    'trigger_model_call_indices': record['g'].get('trigger_model_call_indices') or [],
                    'decision': record['g'].get('decision'),
                    'defect_class': record['g'].get('defect_class'),
                    'draw_index': record['g'].get('draw_index'),
                    'error': record['g']['error_category'],
                }
                g3_usage = []
                for iv in record['g'].get('interventions') or []:
                    iv_resp = iv.get('response') or {}
                    if iv_resp:
                        g3_usage.append({'usage': iv_resp.get('usage'), 'cost_usd': iv_resp.get('cost_usd'),
                                         'latency_seconds': iv_resp.get('latency_seconds'),
                                         'provider': iv_resp.get('provider'), 'intervention_index': iv.get('index')})
                record['usage']['guidance'] = g3_usage
            # --- end G3 arms ---
        if loop_breaker is not None:
            record['interface'] = loop_breaker.interface
            record['lb'] = loop_breaker.summary()
        # --- F2 arms ---
        if f2_controller is not None:
            trajectory = agent_dir / 'trajectory.json'
            messages = read_json(trajectory)['messages'] if trajectory.exists() else []
            record['f2'] = f2_controller.finalize(messages, events)
            record['verification_seconds'] = f2_controller.verification_seconds
            record['spec_author_seconds'] = f2_controller.spec_author_seconds
            record['frontier_wait_seconds'] = f2_controller.frontier_wait_seconds
            excluded += (f2_controller.verification_seconds + f2_controller.spec_author_seconds
                         + f2_controller.frontier_wait_seconds)
            record['guidance'] = {
                'kind': 'f2:' + f2_controller.mode,
                'triggered': record['f2']['triggered'],
                'requested': record['f2']['frontier_requested'],
                'delivered': record['f2']['delivered'],
                'decision': record['f2']['decision'],
                'defect_class': record['f2'].get('defect_class'),
                'cache_hits': record['f2'].get('cache_hits', 0),
                'fresh_requests': record['f2'].get('fresh_requests', 0),
                'error': record['f2']['error_category'],
            }
            if f2_controller.usage_guidance:
                record['usage']['guidance'] = list(f2_controller.usage_guidance)
        # --- end F2 arms ---
        # --- F3 arms ---
        if f2_controller is not None and getattr(f2_controller, 'is_f3', False):
            _f3_finish(record, f2_controller, agent_dir, judge, task_id)
        # --- end F3 arms ---
        # --- F4 arms ---
        if f4_controller is not None:
            excluded += f4_controller.hook_seconds
        # --- end F4 arms ---
        record['local_coding_seconds_net'] = round(record['local_coding_seconds'] - excluded, 2)
        # --- F4 arms ---
        if f4_controller is not None:
            _f4_finish(record, f4_controller, agent_dir, judge, task_id)
        # --- end F4 arms ---
        record['frozen_result'] = str(agent_dir / 'result.json')
        record['raw_exit_status'] = frozen.get('status')
        record['exit_status'] = exit_status(frozen)
        record['frozen_error'] = {k: frozen.get(k) for k in ('error_type', 'error') if frozen.get(k)}
        record['n_actions'], record['n_repairs'] = frozen.get('actions', 0), frozen.get('repairs', 0)
        record['usage']['coding'] = coding_usage(agent_dir)
        # --- A/B arms ---
        if b_coder is not None:
            ab_arms.finalize(record, b_coder)
        ab_arms.provenance(record, spec, judge, frozen)
        if arm in AB_ARMS:
            record['guidance']['delivered'] = False
        # --- end A/B arms ---
        for key in ('format_errors', 'model_calls', 'token_telemetry_complete', 'sampler_wire_verified', 'inference',
                    'context_events', 'elapsed_seconds', 'profile_config'):
            record[key] = frozen.get(key)
        record['model_digest'] = next((m.get('digest') for m in (frozen.get('tags') or {}).get('models', [])
                                       if m.get('name') == MODEL), None)
        solution = agent_dir / 'solution.py'
        if solution.exists():
            shutil.copyfile(solution, out / 'submission.py')
            record['submission_sha256'] = sha256_file(out / 'submission.py')
    except Exception as error:
        record['setup_error'] = f'{type(error).__name__}: {error}'
        # --- F4 arms ---
        if f4_controller is not None and 'f4' not in record:
            record['f4'] = f4_controller.finalize()
            record['usage']['guidance'] = f4_controller.usage_guidance
        # --- end F4 arms ---
    finally:
        record['wall_seconds'] = round(time.monotonic() - started, 2)
        record['finished_utc'] = utc_now()
        # --- A/B arms ---
        if b_coder is not None and 'requests' not in (record.get('coder') or {}):
            from . import ab_arms
            ab_arms.finalize(record, b_coder)  # a run that raised still accounts every paid call
        # --- end A/B arms ---
        (out / 'attempts.jsonl').write_text(''.join(json.dumps(a) + '\n' for a in attempts), encoding='utf-8')
        record['public_attempts'] = len(attempts)
        record['public_trace'] = [{'action': a['action'], 'status': a['result'].get('status'),
                                   'verdict': (a['result'].get('first_failure') or {}).get('verdict'),
                                   'passed': a['result'].get('passed'), 'total': a['result'].get('total'),
                                   'sha': (a.get('source_sha256') or '')[:12]} for a in attempts]
        write_json(out / 'result.json', record)
    return record


def run_child(spec, timeout=1100):
    out = Path(spec['output'])
    out.parent.mkdir(parents=True, exist_ok=True)
    spec_path = out.parent / (out.name + '.spec.json')
    write_json(spec_path, spec)
    command = [sys.executable, '-m', 'fg', 'run-one', str(spec_path)]
    try:
        proc = subprocess.run(command, cwd=REPO, timeout=timeout, capture_output=True, text=True, encoding='utf-8',
                              errors='replace')
        (out.parent / (out.name + '.log')).write_text(proc.stdout[-20000:] + '\n--- stderr ---\n' + proc.stderr[-20000:],
                                                       encoding='utf-8')
    except subprocess.TimeoutExpired:
        label = 'csc2108.eval-v2.run=agent-' + spec['run_id']
        ids = subprocess.run(['docker', 'ps', '-aq', '--filter', 'label=' + label], capture_output=True,
                             text=True).stdout.split()
        for cid in ids:
            subprocess.run(['docker', 'rm', '-f', cid], capture_output=True)
        record = read_json(out / 'result.json') if (out / 'result.json').exists() else {'run_id': spec['run_id']}
        record.update(exit_status='infra_error', raw_exit_status='OuterTimeout', outer_timeout_seconds=timeout,
                      removed_containers=ids)
        write_json(out / 'result.json', record)
    return read_json(out / 'result.json') if (out / 'result.json').exists() else {'run_id': spec['run_id'],
                                                                                  'exit_status': 'infra_error'}


def run_batch(specs, *, outer_timeout=1100, stop_file=None, log=print):
    """Sequential, resumable: finished runs are skipped; an interrupted run directory is renamed aside, then rerun."""
    results = []
    for idx, spec in enumerate(specs, 1):
        if stop_file and Path(stop_file).exists():
            log(f'STOP file present ({stop_file}); stopping before {spec["run_id"]}')
            break
        out = Path(spec['output'])
        if (out / 'result.json').is_file():
            rec = read_json(out / 'result.json')
            same_spec = (out / 'spec.json').is_file() and read_json(out / 'spec.json') == spec
            if same_spec and (rec.get('raw_exit_status') != 'OuterTimeout' or rec.get('setup_error')):
                log(f"[{idx}/{len(specs)}] SKIP {spec['run_id']} ({rec.get('exit_status')})")
                results.append(rec)
                continue
            if not same_spec:
                log(f"[{idx}/{len(specs)}] spec changed for {spec['run_id']}; moving the old run aside")
        if out.exists():
            out.rename(out.with_name(out.name + f'.incomplete-{int(time.time())}'))
        log(f"[{idx}/{len(specs)}] RUN  {spec['run_id']}")
        rec = run_child(spec, timeout=outer_timeout)
        g = rec.get('g') or {}
        log(f"         DONE exit={rec.get('exit_status')} act={rec.get('n_actions')} wall={rec.get('wall_seconds')} "
            f"sub={'yes' if rec.get('submission_sha256') else 'no'} guidance={rec.get('guidance')} "
            f"decision={g.get('decision')} setup_error={rec.get('setup_error')}")
        results.append(rec)
    return results


def reusable_verdict(cached, *, record, run_id, actual_sha, judge_tests_sha256):
    """A stored hidden verdict is reused only when it binds to this exact run and these exact bytes: same run id and
    task id, hidden suite, the submission digest recorded by the run == the sha256 of submission.py on disk now ==
    the digest in the verdict (and the judge's own ``code_sha256`` when present), the current hidden judge tests
    digest, and never an infrastructure-error verdict (always re-scored)."""
    if not isinstance(cached, dict) or cached.get('status') in (None, 'infrastructure_error'):
        return False
    if cached.get('run_id') != run_id or cached.get('task_id') != record.get('task_id') \
            or cached.get('suite') != 'hidden':
        return False
    if cached.get('submission_sha256') != record.get('submission_sha256') or record.get('submission_sha256') != actual_sha:
        return False
    if actual_sha is not None and cached.get('code_sha256') not in (None, actual_sha):
        return False
    return bool(judge_tests_sha256) and cached.get('judge_tests_sha256') == judge_tests_sha256


def evaluate(batch_dir, study):
    """Hidden scoring after attempts finish; never inside an agent process; results never reach a model."""
    judge = backend.judge_client(Path(study), 'hidden')
    info = judge.up()
    eval_dir = Path(batch_dir) / 'eval'
    eval_dir.mkdir(exist_ok=True)
    results = {}
    for result_path in sorted(Path(batch_dir).glob('*/result.json')):
        if '.incomplete-' in result_path.parent.name:
            continue
        record = read_json(result_path)
        run_id = record['run_id']
        ev_file = eval_dir / f'{run_id}.json'
        submission = result_path.parent / 'submission.py'
        code = submission.read_bytes() if submission.is_file() else None
        actual_sha = sha256_bytes(code) if code is not None else None
        if ev_file.exists():
            cached = read_json(ev_file)
            if reusable_verdict(cached, record=record, run_id=run_id, actual_sha=actual_sha,
                                judge_tests_sha256=info.get('tests_sha256')):
                results[run_id] = cached
                continue  # a verdict is reused only for the identical, verified submission bytes and suite
        if record.get('submission_sha256') is None or code is None:
            outcome = {'status': 'missing_submission', 'passed': 0, 'total': 0}
        else:
            if actual_sha != record['submission_sha256']:
                outcome = {'status': 'infrastructure_error', 'error': 'submission hash mismatch'}
            else:
                res = judge.run(record['task_id'], code)
                outcome = {k: res.get(k) for k in ('status', 'passed', 'total', 'verdict_counts', 'judge_version',
                                                   'tests_sha256', 'code_sha256', 'error')}
                if outcome.get('code_sha256') not in (None, actual_sha):
                    outcome = {'status': 'infrastructure_error', 'error': 'judge code_sha256 != submission sha256',
                               'judge_code_sha256': outcome.get('code_sha256')}
        outcome |= {'run_id': run_id, 'task_id': record['task_id'], 'arm': record.get('arm'),
                    'submission_sha256': record.get('submission_sha256'), 'submission_file_sha256': actual_sha,
                    'state_id': record.get('state_id'), 'seed': record.get('seed'), 'suite': 'hidden',
                    'judge_tests_sha256': info.get('tests_sha256'), 'evaluated_utc': utc_now()}
        write_json(ev_file, outcome)
        results[run_id] = outcome
    return results
