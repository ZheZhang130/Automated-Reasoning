# `fg/` — FG2: Feedback-Driven Plan Augmentation (Code Map, Reproducibility & Handoff)

This README documents the **FG2 follow-up session (2026-12-02)** built on top of the overnight FG exploration (`fg/README.md`, `fg/docs/03_RESULTS.md`).
- **Results & interpretation:** [`03_RESULTS_FG2.md`](03_RESULTS_FG2.md)
- **Protocol & amendments (A1–A6):** [`00_PLAN.md`](00_PLAN.md)
- **Design specs & process analyses:** [`G2_DESIGN.md`](G2_DESIGN.md), [`G2_ANALYSIS.md`](G2_ANALYSIS.md), [`F2_DESIGN.md`](F2_DESIGN.md), [`ANALYSIS_TOOLING.md`](ANALYSIS_TOOLING.md), [`agent_reports/2026-12-02_codex_preaudit.md`](agent_reports/2026-12-02_codex_preaudit.md), [`agent_reports/2026-12-02_gemini_fg2_dev_process_analysis.md`](agent_reports/2026-12-02_gemini_fg2_dev_process_analysis.md)

---

## 1. Code Map (All New & Modified FG2 Modules)

| File | Lines | Role in FG2 |
|---|---:|---|
| `fg/g2_replan.py` | 1,608 | Condition G2: frozen v1 prompts (`G2-replan-v1`, `G2-refresh-v1`, `G2-diagnosis-v1`), delivery templates, `PROCEDURE_TAIL_V2`, line-numbered (`L001:`) structured public-failure packet builder, attempt-history & comment-bloat telemetry, 4-class defect taxonomy & decision renderer, full-message + response-digest bound cache (`g2-cache-v2`), `GController2` (`strict`, `defer` + stall guard, `multi2`). |
| `fg/c2_plans.py` | 544 | Upfront controls `C2-direct` (`C2-direct-v1`) and `C2-refined` (`C2-refined-v1`), `plan_v1_path_for` resolver across `final-plans` and `pilot-plans`, `c2-binding-v2` cache/load verification, CLI authoring through `fg.ledger_fg`. |
| `fg/plan_g2.py` | 135 | Batch spec builder CLI for `g2a`, `pg`, `pc2`, and optional `G2-defer`/`G2x`/`C2+G2` matrices. |
| `fg/f2_augment.py` | 2,104 | Condition F2 augmentation: v2 prompts importing G2 shared blocks verbatim from `fg/g2_replan.py` (v1 retained as versioned reference), mode-filtered sanitized nonce-delimited packet builder (`max_packet_witnesses=1`), public-pass byte binding (`candidate_sha256 == judged_sha256`), `F2CachedProvider` (full-message + response-digest verified), `single_intervention` flag, `F2Controller` (supports `replan`, `oracle-replan`, `example`, `blind` [`gate_fail` or `first_public_pass`], `sham`, `at-fail`, `at-fail-public`). |
| `fg/f2_specs.py` | 1,088 | Statement-only lean spec authoring (`F2-spec-prop-v1`, `F2-spec-oracle-v1`, `effort='low'`, `max_completion_tokens=4000`), full-message bundle digest verification, `verify_bank_provenance`, `strip_bank_for_property_mode` (AST zero-caller check + `reference_small` stubbing + `ref_output` removal), `LazyBankProvider`, CLI authoring/compilation. |
| `fg/f2_offline.py` | 179 | Offline batched-gate detection & speedup evaluator (`use_batched_worker=True`, guarded by `GPU_BATCH_ACTIVE`). |
| `fg/plan_f2.py` | 538 | Batch spec builder CLI for `f2s1` (`--stage1`), `f2bp`, `f2af`/`f2afl` (`--at-fail-contrast`), and `pf` (`--pilot`), verifying parent plans and bank provenance. |
| `fg/f_verify.py` | 2,482 | Preserves `c8361f5` legacy per-case dispatchers byte-for-byte for frozen overnight F arms (`use_batched_worker=False` default); adds opt-in `use_batched_worker=True` persistent `BatchClient` worker (per-request re-exec into fresh module namespace, per-case wall timeouts, `SIGKILL` cleanup, auto-respawn) and `include_metamorphic` option. |
| `fg/pilot_fg2.py` | 84 | Outcome-blind fresh pilot cohort selector (`test5` minus `val16` + 8 replacements, `sha256(2108:'fg2-pilot':difficulty:task_id)`, hidden-output-size pre-screen only) → `plans/pilot-cohort.json`. |
| `fg/author_plans.py` | 67 | Authors official `plan-v1` artifacts for fresh pilot tasks through `fg.ledger_fg` into `guidance/pilot-plans/`. |
| `fg/analyze_fg2.py` | 1,033 | Per-run analyzer across FG2 + overnight FG1 batches: live-C pairing (pilot → `pc`, dev → overnight live C), prefix-equality, trigger-hash, non-triggered exact-C reproduction checks, cache/fresh & new/historical spend separation, per-run gross/net/wait/gate/spec timings. |
| `fg/report_fg2.py` | 532 | Matched Markdown report generator (dev G2/C2, dev F2, matched F-vs-G contrast, pilot cohort, pairing audit). *Note: when two batches share the same arm name on overlapping states (`f2af` + `f2afl` both have `F2-at-fail`), run per batch rather than pooling into one contrast column.* |
| `fg/economics_fg2.py` | 757 | Ledger-backed cold & 3-seed amortized cost/attempt, cost/pass, request rates, per-run gross/cold/net latency summaries, historical unmatched B/C context, and full ledger reconciliation. |
| `fg/export_fg2.py` | 371 | Sanitized evidence exporter (`results/fg2-exploration/` + `MANIFEST.json` SHA-256s), running `guided_agent.privacy.scan` across all exported files and `fg/docs/fg2/*.md` and enforcing exclusion of forbidden artifacts. |
| `fg/ledger_fg.py` | 250 | Fail-closed paid-API ledger with two profiles: `fg` (`40` req / `$10.0` conservative → `fg-study/api-ledger-fg.json`) and **`fg2`** (`250` req / `$25.0` conservative, raised from `150 / $15` in A5 → `fg2-study/api-ledger-fg2.json`). Uses conservative UTF-8-byte upper bound rounded up, pins `gpt-6.2-sol`, and releases reservations only on `completed` rows. |
| `fg/runner_fg.py` | 653 | Shared `frozen-v6` runner with isolated `# --- G2/C2 arms ---` and `# --- F2 arms ---` blocks, strict arm-to-trigger-policy binding, `C2` turn-0 plan replacement, hook ordering (`legacy gate → evidence/budget → G/G2 → F2`), and gross/net clock tracking. |
| `fg/ops/run_batch.ps1` | 37 | Single-batch sequential GPU runner enforcing `GPU_BATCH_ACTIVE` lock, `CSC2108_LEDGER_PROFILE`, pinned `-Repo` worktree, and `DONE_<batch>` marker. |
| `fg/ops/queue_worker.ps1` | 40 | Durable detached GPU queue worker with Ollama keep-alive and `STOP_QUEUE` halt check. |
| *Offline & integration tests* | 4,056 | `fg/test_g2_and_c2.py` (1,001), `fg/test_f2.py` (1,706), `fg/test_analyze_fg2.py` (890), `fg/test_f_verify.py` (1,281), `fg/test_g_and_ledger.py` (268), `fg/test_g2_integration.py` (161), `fg/test_f2_integration.py` (149). |

---

## 2. Exact Prompt IDs & SHA-256 Registry (Computed Directly From Code)

### 2.1 Condition G2 (`fg/g2_replan.py`) & C2 (`fg/c2_plans.py`) — Frozen v1

| Module & Registry Key | Exact SHA-256 |
|---|---|
| `fg.g2_replan.PROMPTS['G2-replan-v1']` | `0a4bc7c3e8b6a7cf3d5021f414306e0014207f8c35b748db52c49ba1674d1cae` |
| `fg.g2_replan.PROMPTS['G2-refresh-v1']` | `50a03a9546de53f03c9090acad531d150c4cad3b9b197e069f0ddd042abe6eee` |
| `fg.g2_replan.PROMPTS['G2-diagnosis-v1']` | `356a093d82f3e6a3f14ddebd094717de5cb90340654234171bd1a03f31db1653` |
| `fg.g2_replan.DELIVERY['replan']` | `1b4fb75d44fa4880a456fe5476718bc7ef86ff142e743731612158199d3e5b3b` |
| `fg.g2_replan.DELIVERY['refresh']` | `8e4a6d47d869f6ced50dc609d0ca11200e086855443411ffb91896eecd3a21ed` |
| `fg.g2_replan.DELIVERY['diagnosis']` | `f13c8cb04ab512904edc79acc8fc436f7d9a35c4d2aeb7990ecef075649b16a0` |
| `fg.g2_replan.DELIVERY['sham']` | `12cfd6925d3f7dbd8c7158a654a4da9ec637e83fc45ab1ab2fec0865f7a9c4c6` |
| `fg.g2_replan.PROCEDURE_TAIL_V2` | `81bbf221282365b0c29d7e0f37587292650127cb7a2c2ebf72094f98315c591f` |
| `fg.c2_plans.PROMPTS['C2-direct-v1']` | `2351f078c0624579140b0f6682fa04e49a0e7ed006c8a57267875e39b8fa4100` |
| `fg.c2_plans.PROMPTS['C2-refined-v1']` | `2a4a3f91846a3b27ebd5154581908e3f1de3f01c3d57ab4eac202fe8ecec6d7b` |

### 2.2 Condition F2 Augmentation (`fg/f2_augment.py`) — Default v2 (G2 Parity) & Retained v1

| Module & Registry Key | Exact SHA-256 |
|---|---|
| `fg.f2_augment.F2_PROMPTS['F2-replan-v2']` *(used in `f2s1`, `pf`)* | `bb90df85fa16894750a91b82994bb443eb27413e8a0b095c9bdfb5fb4cbf262a` |
| `fg.f2_augment.F2_PROMPTS['F2-oracle-replan-v2']` *(used in `f2s1`)* | `bbfe4a2f884eb3066b482463b6de6e52d27af72e7fecbe46cefba74a4f527b52` |
| `fg.f2_augment.F2_PROMPTS['F2-example-v2']` *(used in `f2s1`)* | `bd61b741b67c534ee45c64ace50ab172764187b53cb26927ba3e43f3c2aa936e` |
| `fg.f2_augment.F2_PROMPTS['F2-blind-v2']` *(used in `f2s1`, `f2bp`, `pf`)* | `8fddf617393417f22b177bddfc5184f20a612028e7ec87f3a55a93049f3f7dec` |
| `fg.f2_augment.F2_PROMPTS['F2-at-fail-v2']` *(used in `f2af`, `f2afl`)* | `e5dd2c2c6a1965793b777724dbf5351d9bc50f1438adc4106ce6f8b02670cf08` |
| `fg.f2_augment.F2_PROMPTS['F2-at-fail-public-v2']` *(used in `f2af`)* | `464018d12a49e07dfa5236dc8d01631d6a7ba983f3ed54bd8b008229f6e85a4c` |
| `fg.f2_augment.F2_DELIVERY_SHA256['replan']` | `03bcc60ea9d33787e7d8d2a563d858a4eacf76e661fbb390da50f7027b8dc666` |
| `fg.f2_augment.F2_DELIVERY_SHA256['oracle-replan']` | `ba13fe42d4e4a1a275442fafbb9a5bf43759ab4ae3d1684ccc690985bbb7e67d` |
| `fg.f2_augment.F2_DELIVERY_SHA256['example']` | `b7234a8f73eb71903fd3c5d233e1af2aa2dccc7ba159a863f47b81684156f798` |
| `fg.f2_augment.F2_DELIVERY_SHA256['blind']` | `1f2d98e661476377a9d00776adc60de9c718df6b8df3d04a1cfb6051a11bdaf5` |
| `fg.f2_augment.F2_DELIVERY_SHA256['sham']` | `6434a384fce9f8b0ceeee13eb7ee9e5988926ad880d7d69dfea2c79b53bf7ac3` |
| `fg.f2_augment.F2_DELIVERY_SHA256['at-fail']` | `c09ab5a2fb3c865c276eebc29fa30cddc863272e0bfb207c889421f59d511215` |
| `fg.f2_augment.F2_DELIVERY_SHA256['at-fail-public']` | `3b38d91f086bd6a656729b9e34b9d320049affd95ce6823cf075e754c7f8a493` |
| *Retained v1 reference:* `F2-replan-v1` | `a8213585111f08c67de95e9103d5377c2027b3d3a59b3f0d059b0bc5523cae58` |
| *Retained v1 reference:* `F2-oracle-replan-v1` | `a3f721a95907fb79ef5f97bb381fb05f6475c9af469f4b205ff7d337705cd05d` |
| *Retained v1 reference:* `F2-example-v1` | `ea17609cd90816981c6f92d05001fac1e655343504515342d35d93b4e9ae6dbc` |
| *Retained v1 reference:* `F2-blind-v1` | `dfff68f41ab47d0fa7ea01af87a167825fce981364695fc1c69b218c521e5388` |
| *Retained v1 reference:* `F2-at-fail-v1` | `8cdec47280c4ad3d1d3694a3f4c82ae49e6622baa33340763c2d2d3cc5fe3fac` |
| *Retained v1 reference:* `F2-at-fail-public-v1` | `4c3419d37e5a50afe104e7869af33617b98bc89a985eccfc7386e0f7a5bb33ce` |

### 2.3 Condition F2 Spec Authoring (`fg/f2_specs.py`)

| Module & Registry Key | Exact SHA-256 |
|---|---|
| `fg.f2_specs.SPEC_PROMPTS['F2-spec-prop-v1']` *(used in `f2afl`, `pf`)* | `1768337d2ab7f51d5b5f844ce1d23abc8ff31932ccab28d38aed7ca01f2fb4c3` |
| `fg.f2_specs.SPEC_PROMPTS['F2-spec-oracle-v1']` *(implemented, not run live)* | `1efa14ec54361b7190264c16c5a9b3d621b5bdf43eb76779569d795ce6373bf6` |
| `fg.f2_specs.D2_BUNDLE_PROMPT_SHA256` *(reused overnight `D2_BUNDLE_V1` allowlist)* | `ed4757974cef12b60537de1e65cfdf9dcd2c83415216e59d259dad5737dc4fbf` |

---

## 3. Registered FG2 Arm Definitions

| Arm | Trigger | Frontier Input | Frontier Calls / Run | Status in FG2 |
|---|---|---|---:|---|
| **`G2-replan`** | 1st qualifying public failure (`strict`, `actions_left >= 2`) | Statement, `plan-v1`, `L##` code, structured public failure, per-case table, attempt history, static/comment/context telemetry, budget | `≤ 1` | Run (`g2a`, `pg`) |
| **`G2-refresh`** | Same `strict` trigger | Statement + `plan-v1` ONLY (cached per task across seeds) | `≤ 1` (reused) | Run (`g2a`, `pg`) |
| **`G2-sham`** | Same `strict` trigger | None (zero-paid active failure-checkpoint procedural cue + `PROCEDURE_TAIL_V2`) | `0` | Run (`g2a`, `pg`) |
| **`G2-diagnosis`**, **`G2-defer-replan`**, **`G2-defer-sham`**, **`G2x-replan`** | `strict` / `defer` (2nd fail or stall on `H_1`) / `multi2` (`≤ 2` reviews) | Structured public failure packet (`defer-sham`: 0 API) | `0–2` | Implemented & unit-tested; not run live |
| **`C2-direct`** | Upfront (turn 0, replaces `plan-v1`) | Statement ONLY (`C2-direct-v1`) | `1` upfront (reused) | Run (`g2a`, `pc2`) |
| **`C2-refined`** | Upfront (turn 0, supersedes `plan-v1`) | Statement + verified `plan-v1` (`C2-refined-v1`) | `2` cold (`plan-v1` + refine) | Run (`g2a`) |
| **`C2-{direct,refined}+G2-*`** | Upfront C2 + mid-run G2 on C2's public failures | C2 upfront plan + mid-run G2 packet | `1–2` upfront + `≤ 1–2` | Implemented & unit-tested; not run live |
| **`F2-replan`** | Authoritative public pass rejected by `property` gate (`reference_small` stripped, batched worker) | Statement, `plan-v1`, `L##` code, violated `POST-k` + diagnostic + 1 minimized witness + output/stderr + `/workspace/.verify/case1.in` | `≤ 1` aug (+ bank) | Run (`f2s1` D2 banks; `pf` lean lazy) |
| **`F2-oracle-replan`** | Public pass rejected by labelled bounded `oracle` gate | Same + labelled small-input brute-force oracle expected output (no `POST-k` prose) | `≤ 1` aug (+ bank) | Run (`f2s1` D2 banks) |
| **`F2-example`** | Same `property` gate failure (`max_packet_witnesses=1`) | Statement, `plan-v1`, `L##` code + bare counterexample + observed output ONLY (no `POST-k`/diagnostic) | `≤ 1` aug (+ bank) | Run (`f2s1` D2 banks) |
| **`F2-blind`** | Same `property` gate failure (`blind_trigger='gate_fail'`; **not deployable**) | Statement, `plan-v1`, `L##` code + static facts + budget ONLY (0 check evidence) | `≤ 1` aug (+ bank) | Run (`f2s1` D2 banks) |
| **`F2-blind-pass`** | **1st authoritative public pass, no gate** (`blind_trigger='first_public_pass'`; deployable) | Same `F2-blind-v2` prompt (0 check evidence, 0 bank) | `1` per passing run | Run (`f2bp`, `pf`) |
| **`F2-sham`** | Same `property` gate failure | None (matched content-free verification checkpoint) | `0` (+ bank) | Run (`f2s1` D2 banks) |
| **`F2-at-fail`** | 1st qualifying public failure (`property` gate evaluated on failing candidate) | Statement, `plan-v1`, `L##` code, public failure report + spec violation (if gate fires) | `≤ 1` aug (+ bank) | Run (`f2af` 3 valid D2; `f2afl` 11 lean lazy) |
| **`F2-at-fail-public`** | 1st qualifying public failure (no gate) | Statement, `plan-v1`, `L##` code, public failure report ONLY (`F2-at-fail-public-v2`) | `≤ 1` aug | Run (`f2af` 11 runs) |

---

## 4. Pinned-Runner Policy & Batch Reproduction Commands

### 4.1 Pinned-Runner Worktree Policy (Enacted in A4)

Never run live GPU batches directly from an active development worktree: `fg batch` spawns a fresh Python process per run, so mid-batch merges change code mid-batch (as happened during `g2a`, A4).
- Maintain a dedicated detached worktree **`E:\VS Code Projects\CSC2108Project\ar-fg2-run`**.
- Update `ar-fg2-run` (`git -C E:\VS Code Projects\CSC2108Project\ar-fg2-run checkout --detach <COMMIT>`) **only between batches** when no `GPU_BATCH_ACTIVE` lock exists.
- Log the exact commit hash in `E:\CSC2108Local\fg2-study\ops-logs\chains.log` at the start of every chain (`chain1`: `41296b5cf9189abcd37165835cfce8d31ba4afaa`; `chain2` & `chain3`: `503f11525dbdc1364e911198733cfdc38d696b6f`).

### 4.2 Environment & Commands to Reproduce Every Batch

```powershell
# Common environment
$repo  = 'E:\VS Code Projects\CSC2108Project\ar-fg2-run'
$study = 'E:\CSC2108Local\fg2-study'
$py    = 'E:\CSC2108Local\.venv\Scripts\python.exe'
$rb    = "$repo\fg\ops\run_batch.ps1"
$env:PYTHONUTF8 = '1'
$env:CSC2108_STUDY_ROOT = $study
$env:CSC2108_LEDGER_PROFILE = 'fg2'

# 0. Unit tests (offline; no GPU, API, or Docker)
Set-Location $repo
& $py -m unittest fg.test_g_and_ledger fg.test_g2_and_c2 fg.test_f_verify fg.test_f2 fg.test_analyze_fg2

# 1. Determinism check (det3, 2 specs) & pilot cohort + live-C census (pc, 30 specs)
& $rb -Specs "$study\plans\det3.json"     -Batch det3 -Repo $repo -Study $study -LedgerProfile fg2
& $rb -Specs "$study\plans\pc.specs.json" -Batch pc   -Repo $repo -Study $study -LedgerProfile fg2

# 2. Chain 1 (pinned @ 41296b5; ops-logs\chain1.ps1): dev G2/C2 (55) + dev F2 (66)
& $rb -Specs "$study\plans\g2a.specs.json"  -Batch g2a  -Repo $repo -Study $study -LedgerProfile fg2
& $rb -Specs "$study\plans\f2s1.specs.json" -Batch f2s1 -Repo $repo -Study $study -LedgerProfile fg2

# 3. Chain 2 (pinned @ 503f115; ops-logs\chain2.ps1): f2af (partial, see A6) + f2bp (13) + pilot pg (45), pc2 (30), pf (50)
& $rb -Specs "$study\plans\f2bp.specs.json" -Batch f2bp -Repo $repo -Study $study -LedgerProfile fg2
& $rb -Specs "$study\plans\pg.specs.json"   -Batch pg   -Repo $repo -Study $study -LedgerProfile fg2
& $rb -Specs "$study\plans\pc2.specs.json"  -Batch pc2  -Repo $repo -Study $study -LedgerProfile fg2
& $rb -Specs "$study\plans\pf.specs.json"   -Batch pf   -Repo $repo -Study $study -LedgerProfile fg2

# 4. Chain 3 (pinned @ 503f115; ops-logs\chain3.ps1): valid f2af remainder (14 specs: 11 public + 3 D2-banked) + lean lazy f2afl (11)
& $rb -Specs "$study\plans\f2af-rest.specs.json" -Batch f2af  -Repo $repo -Study $study -LedgerProfile fg2
& $rb -Specs "$study\plans\f2afl.specs.json"     -Batch f2afl -Repo $repo -Study $study -LedgerProfile fg2

# 5. Reports, economics, ledger summary & sanitized export
& $py -m fg.report_fg2 det3 pc g2a f2s1 f2bp f2af f2afl pg pc2 pf --include-overnight --out "$study\reports\r-full.md"
& $py -m fg.economics_fg2 pc g2a f2s1 f2bp f2af f2afl pg pc2 pf --seeds 3 --out "$study\reports\econ-full.md"
& $py -m fg ledger summary
& $py -m fg.export_fg2 --batches det3 pc g2a f2s1 f2bp f2af f2afl pg pc2 pf
```

*(Note: Re-running `f2af` cleanly from scratch uses `plans\f2af-rest.specs.json` [14 valid specs: 11 `F2-at-fail-public` + 3 D2-banked `F2-at-fail`] rather than the superseded pre-A6 `plans\f2af.specs.json` [22 specs].)*

---

## 5. Restart Checklist

1. **Services:** Start Docker Desktop, then start project Ollama on `127.0.0.1:11435` (via `local_baseline\env.ps1` + `E:\CSC2108Local\ops\detach.ps1`). Verify `GET http://127.0.0.1:11435/api/version` returns **`0.40.19`** and `ollama list` shows `qwen3.5:9b` digest **`56671c2a…3c90`**.
2. **Determinism gate:** If Ollama version, GPU driver, or model digest changed, re-run `det3` (`plans\det3.json`) and verify byte-identical responses/submissions against `runs\det3\`. Never pair interventions across differing Ollama builds.
3. **Pinned worktree & locks:** Confirm `git -C E:\VS Code Projects\CSC2108Project\ar-fg2-run status` is clean at the intended commit. Confirm no `fg batch` process is alive before deleting any stale `ops-logs\GPU_BATCH_ACTIVE`, `ops-logs\STOP_CHAIN`, or `ops-logs\STOP_<batch>` marker.
4. **Ledger & caches:** Set `CSC2108_LEDGER_PROFILE=fg2` (or create a fresh profile for a formal benchmark). Run `& $py -m fg ledger summary` to verify remaining request/conservative-USD headroom before queueing. Cached artifacts under `artifacts\{c2,g2,f2}\` and `banks\f2\` replay at `$0.00` only when full `messages_sha256` and `response_sha256` match.

---

## 6. Where Raw & Sanitized Data Live

| Location | Git Status | Contents |
|---|---|---|
| `E:\CSC2108Local\fg2-study\` | **Uncommitted (private local data)** | Raw FG2 runs (`runs/{det3,pc,g2a,f2s1,f2bp,f2af,f2afl,pg,pc2,pf}` + `_infra_failed/` + `_interrupted/`), hidden tests/judge data (copied byte-identically from `fg-study`), compiled banks (`banks/f2/`), full trajectories & Ollama logs, `guidance/{final-plans,pilot-plans}/`, `artifacts/{c2,g2,f2}/`, `plans/*.specs.json`, `ops-logs/{batch-*.log,chain*.ps1,chains.log}`, `reports/`, and canonical `api-ledger-fg2.json`. **Read-only archive once session closes.** |
| `E:\CSC2108Local\fg-study\` & `E:\CSC2108Local\final-study\` | **Uncommitted (read-only archives)** | Overnight FG1 reference study and official A–E `final-main` study. Never modified by FG2. |
| `results/fg2-exploration/` | **Committed (sanitized evidence)** | Produced by `python -m fg.export_fg2`: `runs.analysis.json`, `economics.json`, compact allowlisted per-run JSONs (hidden pass counts only), sanitized G2/F2 messages & artifacts, pilot `plan-v1`s, statement-only `f2_spec_bundles/`, sanitized plans/reports, `api-ledger-fg2.sanitized.json`, and `MANIFEST.json` with SHA-256 checksums. Strictly excludes hidden tests, expected outputs, trajectories, Ollama logs, compiled `*.bank.json`, candidate submissions, and `host_identity`. |
