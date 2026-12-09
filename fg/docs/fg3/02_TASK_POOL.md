# FG3 task pool: exposure audit, census, holdout reservation and pilot (2026-12-08)

Code: `fg/pool_fg3.py` (`python -I -X utf8 fg/pool_fg3.py audit|census|reserve|pilot|prepare|specs`).
Local data: `E:\CSC2108Local\fg3-study\pool\{consumed,census}.json`, `plans\holdout-reservation.json`,
`plans\pilot-cohort-fg3.json`. Repo copies: `holdout-reservation.json`, `pilot-cohort-fg3.json` next to this file.

**Order of events.** The reservation was committed and pushed first (`6a987b4553432766f7ff88d5682372018e7a45d7`,
2026-12-09T04:10:47Z); the pilot was drawn afterwards, and `pool_fg3.py pilot` refuses to draw otherwise.

**Source.** LiveCodeBench `code_generation_lite` at the pinned revision `0fe84c39…`. `test3.jsonl` and `test4.jsonl`
were downloaded and verified against the HuggingFace LFS sha256 (`28ed26cc…`, `d711138d…`). There is no newer release.

## 1. Consumed (exposed) tasks: 141

Snapshot taken before the reservation (it excludes the 13 FG3 pilot tasks, which are now consumed as well).

A task counts as consumed if any of these records it (counts overlap):

| Source | Tasks |
|---|---|
| `judge/manifests/final.json`, `main.json`, `pilot.json` | 60, 60, 8 |
| `evaluation/data/exposure-registry.json` | 70 (AtCoder ids) |
| `enhanced_de/manifests/test5_val16.json` tasks + listed replacements | 16 + 8 |
| `enhanced_de/manifests/dev_cohorts.json`, `mutant_pool_final_main.json` | 26, 28 |
| FG2 pilot (`fg2-study\plans\pilot-cohort.json`) | 10 |
| `final-study`, `enhanced-de-v2-study`, `fg-study`, `fg2-study`, `fg3-study` (dev copies): task manifests, bundles, judge dirs, runs | 60 to 76 each |
| `reasoning-effectiveness` and pass2/3/4/4-b: same record types | 12 to 19 each |
| `eval-v2`, `optimization`, `one-shot-ablation`, `agent-delivery-pilot`, `lcb-v1`, `final-eval-smoke`: dataset and run dirs | 3 to 19 each |

Cross-check: every `.json/.md/.jsonl/.log/.py/.txt/.csv` file under the repo and the study roots was also swept for
AtCoder ids. Three eligible tasks appear only in candidate-pool listings and were never prepared or run
(`abc392_g`, `abc396_g`, `abc397_g`, all test6 hard). They are treated as **unexposed**; this is the whole test6
remainder.

Limit: "unexposed" means no record in this repository or under `E:\CSC2108Local` on this host. It says nothing about
other machines, and nothing about **training contamination** of `qwen3.5:9b` or the frontier model, which is unknown
for every shard.

## 2. Census

Rule (unchanged from `enhanced_de`): AtCoder stdin, at least one public case, output-semantics class `exact` with no
review cue, at least 10 hidden tests. "Screen": largest expected hidden output at most 512 KiB.
Cells are easy / medium / hard. No task id occurs in two shards.

| Shard | Eligible contest dates | Median hidden tests | Rule | Unconsumed | Unconsumed + screen |
|---|---|---|---|---|---|
| test3 | 2024-06-01 to 08-03 | 20 | 16 / 15 / 16 | 16 / 15 / 16 | 16 / 15 / 12 |
| test4 | 2024-08-04 to 09-28 | 25 | 10 / 15 / 29 | 10 / 15 / 29 | 10 / 8 / 20 |
| test5 | 2024-09-22 to 12-28 | 40 | 23 / 22 / 51 | 21 / 7 / 34 | 21 / 6 / 31 |
| test6 | 2025-01-04 to 04-06 | 40 | 25 / 23 / 48 | 0 / 0 / 3 | 0 / 0 / 3 |

**Mediums are the binding constraint.** test4 to test6 hold only 14 unconsumed screen-passing mediums.

### Screen limits

* The 512 KiB screen is half the 1 MiB judge output cap. It covers the `abc388_d` defect (output cap). Of the screen
  failures, those actually over 1 MiB are: test3 2 of 4, test4 13 of 16, test5 2 of 4. Relaxing the screen to the cap
  would give back at most 3 mediums in test4 and test5 together, so it would not reach 20.
* It does **not** cover the `abc392_f` class (hidden inputs that violate the statement's constraints). That cannot be
  screened without a per-task input validator, and none was run. Both known defective tasks are official test6 tasks,
  already consumed.
* Proposed cheapest defensible check (needs approval, because it reads hidden inputs): before the freeze, an isolated
  script runs a statement-derived input validator per holdout task inside the sandbox and emits only pass/fail per task.
  A failing task is replaced by the next id in the manifest's `replacement_order`. Without that approval: pre-register
  an arm-blind rule, "a hidden test that every arm including B fails is audited", and report with and without it.
* Hidden suites differ in strength: test3 and test4 have about half to two thirds as many hidden tests as test5 and test6, so a
  wrong program is somewhat more likely to pass there.

## 3. Holdout reservation (103 tasks)

Order: ascending `sha256('2108:fg3-holdout:<difficulty>:<task_id>')` with the full `lcb-atcoder-…` id.

| Reserved block | Count |
|---|---|
| Every unconsumed eligible test5 task | 62 |
| Every unconsumed eligible test6 task | 3 |
| test4 screen-passing mediums (all that exist; 20 were intended) | 8 |
| test4 easy spares, hard spares | 10 + 10 |
| test3 mediums covering the shortfall | 10 |

Total 103 (31 easy, 25 medium, 47 hard).

**Deviation from the brief.** The intended "first 20 test4 mediums" does not exist. The 20-medium manifests therefore
take 6 test3 mediums (plus 4 replacements), reserved by the same hash rule.

### Candidate 60-task manifests (the user chooses one before any holdout run)

| Manifest | Easy / medium / hard | test3 / 4 / 5 / 6 | Contest dates | Replacements left (E / M / H) |
|---|---|---|---|---|
| H-fresh | 21 / 6 / 33 | 0 / 0 / 57 / 3 | 2024-09-22 to 2025-03-15 | 0 / 0 / 1 |
| H-balanced | 20 / 20 / 20 | 6 / 8 / 45 / 1 | 2024-06-01 to 2025-02-08 | 11 / 4 / 24 |
| H-recent | 20 / 14 / 26 | 0 / 8 / 49 / 3 | 2024-08-04 to 2025-03-15 | 11 / 0 / 18 |
| H-hard-heavy | 10 / 20 / 30 | 6 / 8 / 43 / 3 | 2024-06-01 to 2025-03-15 | 21 / 4 / 14 |

* **H-fresh.** For: newest contests only, mostly 40-test hidden suites, likely the least contamination. Against: only 6
  mediums, so no useful medium-stratum estimate; mostly easy and hard, where C is likely near ceiling or floor, which would
  lower the expected number of discordant pairs; almost no replacements.
* **H-balanced.** For: the requested 20/20/20 and comparable in shape to the official study. Against: 14 of 20 mediums
  come from older shards, so **medium difficulty is confounded with shard age** (contamination risk and weaker hidden
  suites); easy and hard are all test5/test6.
* **H-recent.** For: no test3; keeps most of the freshness. Against: not balanced; no medium replacement at all.
* **H-hard-heavy.** For: more medium and hard tasks, where F and G can act, so probably more power per run. Against:
  same test3 confound as H-balanced; the difficulty mix differs from the official study; likely longer runs and more
  paid calls.

Recommendation: **H-balanced** if the 20/20/20 shape matters most, with a pre-registered sensitivity analysis that
drops the 6 test3 mediums; otherwise **H-recent**. None of these is comparable to official A–E numbers task for task.
Rerunning the original 60 remains a separate, labelled historical-cohort option and is not a fresh holdout.

## 4. FG3 pilot (13 tasks, consumed)

Order: `sha256('2108:fg3-pilot:<difficulty>:<task_id>')` over unreserved test4, then unreserved test3 where test4 has
none left. The reservation holds every test4 easy and medium, so those strata come from test3. Tasks failing the
output screen were skipped in favour of the next.

| Difficulty | Tasks (shard) |
|---|---|
| easy | `abc356_a`, `abc361_a` (test3) |
| medium | `abc360_c`, `abc360_d`, `abc357_d`, `abc363_d`, `abc359_c` (test3) |
| hard | `abc366_f`, `arc182_d`, `abc370_e`, `arc182_e`, `abc372_f`, `arc181_b` (test4) |

Contest dates 2024-06-01 to 2024-09-21: older than every holdout manifest's test5/test6 part, with 15 to 28 hidden
tests. Pilot rates should not be carried over to the holdout. No unreserved medium is left in test3 or test4, so a
defective pilot medium has no replacement from those shards.

Prepared in `fg3-study` (`judge\tasks`, `judge\hidden`, `bundles`, `tasks-manifest.json`) with
`prepare_tasks_v2`; layout, hashes and metadata keys match an FG2 pilot task, and the 70 earlier manifest entries are
unchanged. Some test3/test4 `problem.md` files carry CRLF because the source statements do; bundle statements are LF.

## 5. Pilot plans and run specs

Plan-v1 authoring (paid, 13 requests; not run here). Prompt sha256
`f4f830d2f2fba0f664778577e06dd6a60d61215b54445ced792b2c67d8f74da6` equals the one recorded in all 60 official plans
and all 10 FG2 pilot plans; model `gpt-6.2-sol`, effort medium, 8,000 completion tokens. The command refuses to run if
the prompt differs. It needs the `fg3` ledger profile, which is defined on the benchmark branch, not on this one.

```powershell
$env:PYTHONUTF8 = '1'; $env:CSC2108_LEDGER_PROFILE = 'fg3'
E:\CSC2108Local\.venv\Scripts\python.exe -m fg ledger init      # once, only if api-ledger-fg3.json is absent
E:\CSC2108Local\.venv\Scripts\python.exe -m fg.author_plans --cohort E:\CSC2108Local\fg3-study\plans\pilot-cohort-fg3.json
```

Specs in `fg3-study\plans\` (13 tasks × seeds 2108–2110 = 39 runs each):

* `pilot-c.specs.json`: `fg` runner, arm `C`, plans from `guidance\pilot-plans-fg3\`.
* `pilot-a.specs.json`: `fg` runner, arm `A`. **The runner on this branch has no arm `A`** (`ARMS` lacks it and a plan
  is required). The file works only once the benchmark branch's A/B arms are merged and tested.
* `pilot-a.guided-plan.json`: the same 39 A runs for the official runner, which supports A today:
  `python -m guided_agent --study E:\CSC2108Local\fg3-study batch E:\CSC2108Local\fg3-study\plans\pilot-a.guided-plan.json`.
