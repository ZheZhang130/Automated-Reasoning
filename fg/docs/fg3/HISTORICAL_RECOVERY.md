# Historical F/G recovery for a batch stopped at its retry cap

If one cell still has a genuine infrastructure failure after both permitted retries, keep the failed queue
item and all three attempt records. The batch remains incomplete. Wait for its GPU worker to exit and verify that
every other scheduled cell in the batch has a valid terminal run record.

Run `fg/ops/recover_historical_scores.py` with `--runner <pinned-runner>`, `--specs <original-specs>`,
`--freeze <freeze-manifest>` and `--task-manifest <task-manifest>`. The script verifies the unchanged
batch and live infrastructure and scores a private view containing only the genuine completions. The view
uses the same judge and copies the existing result and submission bytes. It reuses any already valid hidden
verdicts and retains replaced verdicts. Copying verified scores back into the batch does not create a
`DONE_<batch>` marker.

After selective scoring, resume the untouched queued seeds with the same frozen runner and preflight. Keep the
failed item and `partial-score-<batch>.json` receipt as the record of unresolved cells. Report all assigned
cells, coverage, and a symmetric matched-cell sensitivity. An incomplete batch stays visibly incomplete
in the combined release even when every eligible submission has been scored.
