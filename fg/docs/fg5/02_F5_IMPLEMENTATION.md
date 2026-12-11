# FG5 plan review implementation

`fg/f5_plan.py` authors one translation and one review per requested arm and task. `fg/plan_f5.py` pairs delivered plans with registered local seeds. `fg/runner_fg.py` injects changed plans through `inject-v1`. `fg/analyze_f5.py` joins decisions, existing evaluations, telemetry and request costs.

## Information flow

| Arm | Frontier input before coding, after plan-v1 | Local coding input | Frontier input during coding |
| --- | --- | --- | --- |
| `C` | None | Statement, plan-v1, public checker | None |
| `C-refined` | Statement and exact plan-v1 | Statement, delivered plan, public checker | None |
| `F5-spec` | Control packet, admitted F3 properties and module, up to six validated examples | Statement, delivered plan, public checker | None |
| `F5-exec` | Translator sees statement and plan-v1. On a reproduced discrepancy, reviewer sees the F5-spec packet plus the discrepancy | Statement, delivered plan, public checker | None |
| `F5-exec+F3` | Same as F5-exec | F5-exec revision and frozen F3 feedback if triggered | Frozen F3-review-v1 packet using the revised plan |

The independent F3 spec author sees only the statement. The translation program stays in its local artifact. The discrepancy packet can contain model stdout, public or generated input, public or reference output, and up to five PLAN-GAP comments. Hidden scores enter only the offline analysis. The integrated arm is opt-in for explicit states and is outside the registered planning-arm comparison.

## Frozen prompts

Template hashes use the unrendered `{CAP}` placeholder. The rendered cap is `min(1000, plan_v1_words + 120)` and includes examples and headings. Tests compare the prompt strings to the four fenced text blocks in F5_PROMPTS.md.

| Prompt ID | Template SHA-256 | Effort |
| --- | --- | --- |
| `C-refined-v2` | `13418c6fc018fea0e673829e59b5b85929cef00116f4d4cdd1f9f65561f08d48` | medium |
| `F5-spec-v2` | `c66154b4f1f35d2b838eaa1a4ef78ad8468b6468d89bc0915e29a7cdee881fc5` | medium |
| `F5-exec-v2` | `12ee5ea6509536495af93ee6f9962a543ce18877cc6ef68663816cf1b27dfc5c` | medium |
| `F5-model-v1` | `1a2c4332637afa9083f3bdd93280e74b285212148317f340c00d8582e88f6090` | low |

## Artifacts and selection

Artifacts live under `<study>/f5/artifacts/<task_id>/`. The model artifact records code, SHA-256 and request metadata. The check artifact binds the code, bank, public file and any verified size metadata. It stores the summary and deterministic evidence of at most 2,500 characters, with their digests. The `f5-review-v2` artifact records input and prompt digests, message digests, raw response, verdict, findings, proposed and delivered text and digests, word counts, status and costs. `validated_examples_sha256` hashes the rendered example blocks without the heading. Null records omission. The selection sorts eligible small inputs by length and text, samples at the prescribed rounded indices, and preserves stored input and output text. The ledger correlation ID identifies F5 transport failures that lack provider request IDs. Prior attempts remain visible after an explicit retry.

The check covers public examples and admitted small inputs. A property violation, bounded-oracle mismatch or small crash can trigger. A small timeout requires a verified size of at most eight in `model_input_sizes`, keyed by exact stdin. A public wrong answer or crash can trigger. Public timeouts and small timeouts without confirmed sizes are recorded. The first eligible discrepancy must reproduce both exit status and the SHA-256 of raw stdout. FG5 uses full-bank evidence only after admission of the reference and every declared property. Partial and unavailable banks take the control inheritance path.

F5-exec inherits F5-spec when there is no reproduced discrepancy. With no admitted bank, both spec arms inherit C-refined. Inherited records preserve the parent status and file digest. The spec builder verifies the parent and compares delivered bytes. Plans identical to C carry forward the matched C run. Equal changed plans share one task-and-seed run, chosen in C-refined, F5-spec, F5-exec order. The runner verifies artifact, plan, statement, prompt and delivered-text hashes, then rechecks the revision format and cap. C, F3, F4, G and the official guided agent keep their established paths.

## Invocation and interpretation

Use `python -X utf8 -m fg.f5_plan model --cohort FILE`, then `check` with the same cohort. Run `review` in order for C-refined, F5-spec and F5-exec. `--dry-run` previews available packets and identifies unresolved dependencies. Resolve any manual retry before writing dependent artifacts. F5 permits one F3 authoring attempt and requires `--retry-failed` for a second attempt. The check can resolve the spec before finalizing the spec reviews. F5-exec requires the same admitted bundle as F5-spec. Interrupted authors may leave an artifact lock for inspection.

Use `python -X utf8 -m fg.plan_f5 BATCH --cohort FILE` to write specs and the carry manifest. Build the registered planning arms together to deduplicate runs. `--c-batch f5v-c` joins validation C specs without reading scores. Optional `--integrated TASK@SEED ...` requires a changed F5-exec plan at each listed state.

Use `python -X utf8 -m fg.analyze_f5 --cohort FILE --batch ARM=BATCH --out PREFIX` with a batch option per represented arm. Add `--batch C=f5v-c` for validation and `--sealed` while scores remain sealed. The helper reads existing evaluations. Missing evaluations are unscored, and infrastructure failures stay outside paired counts. Known standard costs and unknown costs are reported separately. Optional `--f3` adds F3-A4 statuses for paired comparisons. Apply F3's lazy spec charges from that arm's run and ledger records.

The frozen prompt constrains worked-example count and provenance. The parser enforces headings, nonempty steps, the fence ban and the word cap. The blinded audit verifies copied examples and distinguishes plan defects from translation errors. Local timing is reported as coding and runner wall time. These times include virtual carry-forwards by arm. Unique scheduled runs determine realized GPU expenditure.
