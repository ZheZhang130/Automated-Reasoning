# F/G extension of the original final-main benchmark

The campaign assigns F3-verify with A4 stress triggering and strict G3-replan to the 60 original AtCoder tasks.
Each condition receives seeds 2108, 2109 and 2110. The 360 new cells extend the archived 900 A–E attempts.
Task order comes from the original manifest. The GPU queue runs seeds in ascending order, alternating the first
policy by manifest task index and seed index. Each seed batch has 30 F-first and 30 G-first blocks.

## Source and runtime identity

The A–E execution commit is `bf160d8958549e2c0957b4be1034fa6905201d0f` and the immutable export is
`b4d944ce78efd53c1b712275c1c713441aac36e4`. The official manifest pins LiveCodeBench code_generation_lite
`test6.jsonl` at `0fe84c3912ea0c4d4a78037083943e8f0c4dd505`. The staged cohort copies the original raw task
bundles and judge suites. It verifies normalized statement hashes as used by plan-v1, the raw Markdown hashes,
the public and hidden suite hashes, the official manifest and guidance freeze, and all 60 original plan files.
The plan-v1 prompt SHA-256 is `f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6`.
Independent checks covered the 4,626 export files, 900 original verdicts and submission bindings, and disjointness
from the 103 reserved IDs.

Execution uses the frozen mechanisms from `736032265ab9017bf7e6f7951c7a163a0cc332cf` and the F/G
configuration from the original FG3 template. The Windows execution-file hashes and prompt hashes match the
[FG3 smoke freeze](freeze/lsmoke-freeze.json). The 63-character transcription of the F3 spec source hash in the
session runbook and FG5 narrative resolves to the 64-character digest in the original FG3 machine-readable freeze,
`d888e8179d0e74fbef25fc08ad7f6a6d25c87ac16cd98714e85277f75d35e2a9`. G3 prompt and delivery hashes are
`d518ca92d277da3c393c0ddf3074bf3789fd913264685dd919529d519c23d300` and
`c17e0e87c5f568b6beb5d55061062ebaee8ceb382fc63386a736e505bbfe6689`.

A–E used Ollama 0.40.17. The extension uses the vendored 0.40.19 binary with SHA-256
`61bb47664837c91af44e6bb0a9d3237e89ae9d87ed20ecdccf53284125db74b0`, the same Qwen3.5 9B Q4_K_M
model digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`, and the original
`frozen-v6` mini-SWE-agent 2.4.6 settings. The version change is an accepted retrospective limitation. FG1
observed trajectory differences on all five historical reproduction checks despite identical requests and model
digest. Identical seeds and weights do not guarantee identical trajectories across runtime versions.

Current-build verification checks 38 frozen runtime files, exact package pins, sampler and budgets, model quantization,
and the frozen Docker image identities. F/G use the original `csc2108-judge:0.2.1` for authoritative public and
hidden scoring. The agent verifier also checks `python:3.11-slim-bookworm` and `csc2108-lcb-judge:v2`.
A repeated synthetic request uses the original sampler on the current runtime. Scripted and mocked
integration checks exercise trigger, delivery and rollback without frontier spending.

## Artifact and retry policy

F authors fresh statement-only F3-spec-v1 artifacts lazily in this study, once per eligible task, with the frozen
two-attempt cap. Each candidate-bound F and G review has a fresh study-local identity. Caches are for exact
replay on resume. Historical C plans are reused byte-for-byte and no model input receives old outcome labels.
The agent sandbox gets only the task bundle. The hidden judge receives the private suites offline after the
seed batch completes. The batch worker seals the run sequence against changes based on partial scores.

The existing batch procedure quarantines interrupted or infrastructure-failed attempts and allows at most two
infrastructure reruns. The historical launcher also classifies confirmed transient F/G review transport faults
as infrastructure. A persisted valid submission is reused for scoring recovery. Keep all original failure
artifacts, ledger rows and any cache identities. Provider responses with unusable content or truncation, candidate
failures, context or action limits, and failed repairs are experimental outcomes.

## Resources

The isolated `fg3-historical` ledger starts at 1,600 requests and USD 5,000 conservative. These are safety
ceilings, not spend estimates. The 480-call primary maximum includes 120 spec-authoring requests, 180 F reviews
and 180 G reviews. At the ledger's maximum 60,000 input characters, four UTF-8 bytes per character, framing
overhead and the 8,000-token hard output bound, each request reserves at most USD 3.37 conservative. Three
times the whole primary bound is 1,440 requests and less than USD 4,853. Preflight checks projected headroom
for the entire pending queue. The plan authoring lane and B lane are absent.

Measured pilot rates and historical timing suggest about 3.2 hours for F and 2.5 hours for G, plus about
0.23 hours for hidden scoring. Budget about 6.3 hours including 5% startup overhead and 8 hours for overnight
planning with a practical incident allowance. Individual attempts remain bounded by the configured runner and retry
limits. Expected frontier usage is about 148 requests and USD 2.19 token-derived standard, or USD 13.14 conservative.
Token-derived costs are distinct from provider invoices.

## Launch and recovery

Use a clean Windows checkout and the pinned Python environment. Run
`python -m fg.historical_stage --source <original-study> --study <new-study>` once. Initialize only the
`fg3-historical` ledger from the isolated study and write its study-local authorization marker. Verify frontier
model access with the ledgered metadata check. Use `fg.freeze_fg3` with exactly the three generated
`fg-history-gpu-s*.specs.json` files and `F3-verify,G3-replan`. Add the config, exposure registry and
[analysis rules](historical-analysis.json) to the freeze's verified file bindings.

Queue byte-identical copies in `queue-gpu` with prefixes `010-`, `020-` and `030-`. Strictly preflight
all three before dispatch using `fg.ops.preflight_fg3` with both manifest arguments. Start the project's
detached `fg/ops/queue_bench.ps1 -Lane gpu` with explicit repo, study and manifest paths and
`-ExitWhenDrained`. The worker preflights each batch against the same freeze. Use `fg.bench status` and
the queue log to monitor. The `DONE_<batch>` markers and bound hidden verdicts jointly establish completion.

For a recoverable preflight or infrastructure interruption, recheck the runtime and live hashes, requeue only
the affected frozen specs file and resume. Existing valid runs are skipped. For a scoring fault, use
`fg.bench evaluate <batch-directory>` on the existing run artifacts after restoring the judge and reconcile
coverage before marking done. Preserve unresolved statuses for cells that hit their retry cap. The original
`final-study`, earlier FG studies and the fresh reservation are read-only inputs.

## Analysis and interpretation

Report assigned cells, scored coverage, pass@1 and the original pass@k estimator by condition and difficulty.
Summarize paired task-level differences using task-clustered uncertainty. Shared plans and task-level specs
correlate seeds. Report symmetric matched-cell sensitivity excluding unresolved infrastructure and integrity
problems, and the separate two-task judge sensitivity on `abc388_d` (output cap) and `abc392_f` (invalid
hidden inputs). Keep all 60 tasks in the primary population and report the frozen development exposure strata.
Unknown exposure and training-data contamination remain unknown.

Report reach, intervention requests, delivery, abstention, rollback, correctness, local compute, latency and costs.
Use the study ledger for actual incremental usage and the original plan costs in cold and three-seed amortized
policy cost. Gains and losses against archived C are descriptive historical contrasts. Exact pre-delivery request
matches, when verifiable, can support a narrower state-matched summary. The chronology, known runtime drift and
development exposure limit causal interpretation and generalization.
