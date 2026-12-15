# H2 Preregistration — Prospective Evaluation of Verified Local Acceptance and Selective Reasoning Assist

**Document status** — Finalized on the pre-opening working tree. The reserve opens only after the pre-opening checks in §16 and the preregistration commit. Later edits follow the amendment log.
**Pre-reserve base HEAD** `f65ba81105d28a21235c43cfdd2bbec30d89b4f5`. Section 3.4 pins the implementation prepared for the preregistration commit.
**Document SHA-256** `6b334fcc2a3b7087842119f3cffb5d39902083e918e6c6ff2af720f036dc0fbc` (UTF-8 with LF, excluding this entire line).
**Campaign:** CSC2108 Condition H, development phase "H2", run on the untouched 43-task development reserve (3 easy / 7 medium / 33 hard) before any reserve task is opened.

---

## 1. Purpose, research continuity and fair-evaluation framing

Conditions A–G established that (i) local Qwen3.5-9B alone is cheap but silently wrong on a measurable fraction of its public passes (A: 96/180, 18/113 public-pass/hidden-fail), (ii) the frontier reference B is accurate but costly (174/180), (iii) post-evidence interventions dominated pre-start ones (G vs A `+55/-0`, E vs A `+3/-0`, D vs A `+6/-4`), and (iv) post-pass verification detected most silent failures when authored by a frontier model but not at an affordable price (F3: 17/23 detected, 0/82 false alarms, about $0.0145/task). H1 reduced the programme to a guarded cascade (`H-P`: clean local accept, otherwise guarded frontier takeover) that saved 31.78% (standard) / 27.89% (project-cached) of B's Monday-weighted bill with zero paired losses on 24 live pairs.

H2 asks whether **zero-API local execution evidence**, and then **one selective post-evidence frontier reasoning hint**, add value on top of that reference — without forcing any mechanism that does not pay for itself.

| Role | Arm | Why it is in H2 |
|---|---|---|
| Preferred continuity candidate | `H-AR-Verify-Gated` | Integrates the surviving content of A–G: local-first (A), guarded takeover (B), root-cause diagnosis (E), invariant/bound (D), 3-5 step plan with explicit `ESCALATE` exit (C/G), optional witness (F), triggered only by concrete execution evidence and gated by `E[K] < E[I·G]`. |
| Leading verification-focused comparator | `H-P-Verify-EA` | Same Stage 1 and verification as the continuity candidate, **no** assist. Identical on every non-triggered cell, so the assist is tested *paired on triggered cells only*. |
| Component-level fallbacks (kept even if V2 or the assist fails) | `H-P-Stress-EA` (V1 only), `H-P-Strict`, `H-P` (with decision-identical `H-P-EA`), `H-P-AST` (static ablation) | Isolate each component and preserve a pre-audited conservative fallback. |
| Zero-API comparator | `R0` | Same trigger set and checkpoint as the continuity candidate, local repair only, `$0` API (§6). |
| Dropped / deferred (not run) | statement-only router, selective pre-implementation sketch (`R2`), paid witness generator (`R3`), adaptive frontier effort (`R4`), `H-R30`, `H-R-Clean30`, `T`, `H-P-Skip`, universal `plan-v1`, paid post-failure `G` review, full `F4/F5`, `D-Esc`, full local verifier | Rejected or deferred in H1/H2-prep (§15). |

**No forcing.** An arm is promoted only if the criteria in §11 are met. An insufficient-evidence outcome is reported with the same prominence as a pass. Results are reported for all arms, including those that fail.

---

## 2. Evidence classes (strictly separated; never pooled for promotion)

| Class | Name | Cells | Status | Permitted use |
|---|---|---|---|---|
| (a) | **Exposed smoke, `h-ar-v1`** | 10 exposed cells, 5 assist calls, 5/40 requests, $0.023184 standard / $0.023184 cached / $0.139104 conservative | As-run, pre-registered at the time. Verdict `FAIL_EMPIRICALLY_REJECTED` (1/6 ASSIST-role G1-G4 hidden-correct accepts vs the pre-registered threshold 2/6; 0 wrong accepts). Root causes: parser defects (word budget, Unicode math, Unicode quotes) and an unassisted G3 that timed out on an 857-token problem. | Motivation and defect discovery only. |
| (b) | **Post-fix diagnostic replay, `h-ar-v2`** | Same 5 cached frontier replies replayed at $0 new spend | Post-hoc diagnostic on exposed cells after the fixes: 5/5 parsed `ASSIST`, 2/5 (2/6 ASSIST-role) G1-G4 hidden-correct accepts, 3/5 G1+G2 hidden-correct, 0 wrong accepts; ungated net `-35.26%` vs paired guarded B. | Evidence that the `h-ar-v1` defects were fixed and that the ungated arm loses money. **Not** a prospective test. |
| (c) | **Prospective H2 reserve evidence** | 63 probes + 12 live pairs + all eligible triggered branches (§§7-9) | Generated after this commit, under the sealing rule (§10). | The **only** class that enters promotion denominators. Classes (a) and (b) may be reported next to it, labelled, never summed with it. |

The `h2-prep` documents' wording "combined smoke + H2" in the promotion gate is **superseded**: the rescue-rate denominator in §11 is class (c) only.

---

## 3. Candidate policies and implementation hashes

### 3.1 Frozen H1 policies (canonical `policies.policy_sha256`, invariant)

| Policy | SHA-256 |
|---|---|
| `H-R` | `a2e1c666549f76db924bd11532bdae4267f15b9ede84c27ba2a894b1795b25cc` |
| `H-P` | `23411ad1c4e8d2348073b59d7f374ce7f5279b46db67b8b5618aad0300851768` |
| `B-live` | `5dc7a0bfba9c1fd85a7e00e42221c2857b122838a88dfc8ddb7dd305cfc8e9f0` |
| `local-probe` | `7768abcf967eca95d2a8a737f81db45faade75324b52f7a509965a26c6d0911b` |
| `H-R-Strict` | `f7fc742668adbd52aed8578f54ff0b6811afec64cc97b87c5336e99ab82c272f` |
| `H-R30` | `df2ef6d302308b338097b02987d0f90e2cb7df7438ec4c4349f89831a9eec68d` |
| `H-R-Clean30` | `2438e710d93dfbbc4b7c5d010da171149de91f854763b33da858262e4b4b724b` |
| `H-P-Skip` | `12906694590aa1c71ae51421be1097c7844b81c2dee49cc9dca48a25d64e7081` |

### 3.2 H2 policies

| Policy | Definition (summary) | SHA-256 |
|---|---|---|
| `H-P` | frozen H1; Stage-1 cut `<=512` tok, `<=3` actions, `<=45 s`, clean first pass, `Submitted` + exact authoritative public pass; Turn-1 `num_predict` default (4096); guarded B takeover | (frozen, §3.1) |
| `H-P-EA` | `H-P` + Turn-1 `num_predict=513`; **decision-identical** to `H-P` by construction (replayed with `H-P`) | `ccb77bab7159f7ea4f2219d2cf3d47217d8195892b62275b5a896654228d43c0` |
| `H-P-Strict` | `H-P` with `<=320` tok, `<=30 s`, `<=45` judged-source lines | `619f3b458469a724a26ca77cfa008be38c030eb04003ae3e701783148d2579d0` |
| `H-P-AST` | `H-P` + unconditional constraints-only AST nested-loop veto (loop depth >=2, constraint log10 >=4.0); no early abort (Turn-1 default cap) | `c091c07fa3c959685d4bbbaf4c5b91229553acf1e8790bff5ba1a1a13fcc1d05` |
| `H-P-Stress` | `H-P` + V1 | `bd920e6751755acbcd794338279c3dba155c4b3a5f74c702702f204f2c257826` |
| `H-P-Stress-EA` | `H-P-Stress` + Turn-1 `num_predict=513` | `896534615bf44759a79d969602744651c9381ad84bb8bcef32378eff4ed8848d` |
| `H-P-Verify` | `H-P` with `<=1,024` tok + V1 + V2 | `02fb4e9af68c754d5f5d4136ec68bfd524b5b009d8cb2cd1cc7656ece1489b5d` |
| `H-P-Verify-EA` | `H-P-Verify` + Turn-1 `num_predict=1025` | `fd68696697b5185e8496e3b7b55f37240379b8c473d0b95f0aad6f96881ef273` |
| `H-AR-Verify` | `H-P-Verify-EA` + ungated `h-ar-v2` assist | `54b2d3c9d65a6de2b6471a9d4d7d1126195402754cfd45025ec18fa5eefb2ab2` |
| `H-AR-Verify-Gated` | `H-P-Verify-EA` + `h-ar-v2` assist gated at statement `>=950` characters | `ebe506cca9c468b5372e01edeeeb21cd9f484d01cfc98618eb3f376d2f1c26fe` |
| `h2-probe` | shared Stage-1 probe, `<=6` actions, `<=60 s`, Turn-1 `num_predict=1025`, `$0` API | `1288b9bbc4b6b26d8d1f042bce8a4e9567a6ee2ac2a118717dcfce70f861afca` |
| `R0` | zero-API comparator (§6) | `0c7d156eda973873a35c04a6bb454cfc40c89809a77f42bcbb847a388c5d2077` |

The 8 H1 and 8 documented H2 digests were recomputed from the working-tree code at audit time and reproduced exactly. The preregistration commit must reproduce these policy digests and the implementation pins in §3.4. `H-AR-Verify` (ungated) is run only as the exploratory tier of §9.4.

### 3.3 `h-ar-v2` assist

| Artifact | SHA-256 |
|---|---|
| `prompt_sha256` (system prompt) | `3b3985d915a783065d7ccddeeef3e1797562030b387eaaf3d8a3043e69ce9a7e` |
| `definition_sha256` (constants, templates, parser rules) | `3cd7f57c1d62a9e5fa53e67521a92738106c16df0af8f64ec4c9f982e620868d` |
| archived `h-ar-v1` `prompt_sha256` (audit trail only) | `63978df8b24ce3798026769c45e03f69d2414ff6bb9893e673f1b6dfbb35e4d1` |

Fixed parameters: model `gpt-6.2-sol`, reasoning effort `low`, `<=400` completion tokens, 60 s timeout, 9,000-character input cap, one call per cell, no retry, value gate `>=950` statement characters (measured without title, submission section and samples), validator `h-ar-v2` (fail-closed anti-code-dump with 11 logged violation tags). The frontier reference B is `gpt-6.2-sol`, `medium` effort, 8,000 completion-token cap, 180 s timeout, 28 requests, with the action-2 B-Guard (Turn-1 `<=1,024` tokens, two `stop` calls, exact judged-source SHA-256).

### 3.4 Implementation file hashes (LF-normalized SHA-256 and Git blob ID)

| File | SHA-256 (LF-normalized) | Git blob ID |
|---|---|---|
| `h/policies.py` | `1467dbaa3e7a23e4f13c38ec7508c5692556e232529b6377609f2fbcdc88df6a` | `c38e560e43edad7b6f65db63a0883439f4b61e4f` |
| `h/runner_h.py` | `d8017743cb36a34bc52d4f5a09b1d1d04872e75181ebdcde481658b2db398714` | `e7806fed234b14fe7e484a141458d4b62ff02569` |
| `h/verify_local.py` | `8590f0ab2cde681e6b64a71614deeab9353a84cf9694fee56203555e12ce32d6` | `0a003c32714d097bc31572b21d319e94ed9f9ef9` |
| `h/reasoning_assist.py` | `70b2bb092c3b29bfc751bb68b08775921442e40c82d5d516e9f1a772b04d42c6` | `747d172b0e1b3661252bc88c1a3834ceef2553fe` |
| `h/queue_h.py` | `ebcbebbf06bb22144ba28832eb5d909404c6cb79d1854d243c071c3ce33e0fcc` | `384c39448712264c425b38e577480c713bbbe67f` |
| `h/firewall.py` | `17b65457b46a0db0cec6208ad39ce9185ef49085fd6517b23d4822422835427a` | `89cf5414c17784a4a82b9e30088f0764bf45e465` |
| `h/ledger_h.py` | `677018b170b816de01a406126ff6e5b9885d252d1eb9e5b9a8478eac2283f737` | `d5c1cc14fdde338907943138d31a65b8749a092c` |
| `h/h2_campaign.py` | `01396599744f1882e9d3be454df0b0235612bf3a3d17e32480d0b162b9abb2e9` | `660b5fbd522ce82ba97b47fea6d2ceebe28c8bd3` |

The table pins the exact LF-normalized working-tree code. Blob IDs were computed with `git hash-object --stdin`. The replay and sealing code shares `h/h2_campaign.py`.

Frozen runtime pins: Ollama `0.40.19` (vendored) on the project's pinned port, model `qwen3.5:9b`, judge image `csc2108-judge:0.2.1`, sandbox image `python:3.11-slim-bookworm` (`--network none --memory 1g`).

### 3.5 `verify_local.py` — schema and supported input grammars

* Schema string: `csc2108-h2-verify-local-v1`. Parser reads **Constraints only** (never sample outputs).
* Recognised deterministic grammar kinds (output of `infer_grammar`): `single_int`, `few_scalars`, `n_and_array`, `n_and_two_arrays`, `n_and_arrays`, `n_pairs`, `n_tuples`, `tree_or_graph_edges`, `grid`, `string_or_strings`, `multi_testcase`. Everything else (relational constraints the model cannot express, unrecognised constraints, samples that do not parse or violate the inferred model, input generation failure) **abstains and escalates fail-closed**.
* `V2` additionally requires a deterministic single-answer statement; the phrases flagged as unsupported include interactive, special judge / checker, float tolerance / decimal places / floating point / real number, "print any", "any valid", "in any order", "if there are multiple", "any one of", "are accepted", "will be accepted".
* Grammar coverage on the reserve is **measured prospectively** and reported (§12); it is not assumed.
* Hash of the grammar/trigger code: covered by `8590f0ab2cde681e6b64a71614deeab9353a84cf9694fee56203555e12ce32d6`.
* **Operation order (post-fix, pinned):** Tier 1 (`<=512` tok) = static trigger -> grammar (`require_deterministic=False`) -> stress-input generation -> V1. Tier 2 (`513-1,024` tok) = tier eligibility -> **V1 (own grammar)** -> deterministic-grammar check -> diff-input generation -> Attempt-2 -> 8-input differential. `order_fix_applied = true`. A V2-only grammar rejection therefore leaves the preceding V1 decision available for `T1-V1`.
* **Post-fix regression evidence** (exposed cells only, `$0` API). The recorded 15-cell V1 smoke caught 4/4 scaling failures, accepted 8/8 supported false-veto traps and abstained on 3 relational grammars. The recorded 3-cell V2 smoke accepted 2 cells with 8/8 matching differential inputs each and escalated 1 at V1 before Attempt-2. The offline census on the pinned trigger code flagged 10/81 clean H-R accepts, including the single hidden failure. Five flags were added and five removed relative to the historical broad trigger. Regression summary SHA-256 `65e94e4a16cffa6a53972ff869e836c112fd8bbb25a2024c70c5db693e166abb`.

### 3.6 Verifier definitions

* **V1** — conditional sandboxed timing. Trigger: broad static complexity risk (large Constraints-only scale **and** a suspicious scaling pattern, or a single loop over a large bound). Execution: a deterministic, legal, high-work input built from the recognised grammar, run in the already-started sandbox, **2.0 s** cap on execution time (container start-up excluded). Timeout, error, unsupported grammar, invalid input or missing evidence -> escalate. A finish within the cap keeps existing eligibility.
* **V2** — bounded Tier-2 differential. Eligible: clean, exact authoritative public pass, first reply `513-1,024` tokens, `V1` passed. One clean no-history Qwen sample, seed `seed + 10007`, `<=3` actions, `<=15 s` coding clock (45 s outer wall), `0` repairs, which must itself earn a hash-bound public pass; then 8 deterministic boundary/small inputs compared on judge-equivalent normalised output with a 5.0 s cap. Any disagreement, unsupported/invalid input, timeout, error, failed check or non-determinism escalates.
* **AST veto (`H-P-AST` only):** loop depth >=2 and constraint log10 >=4.0, constraints-only.

---

## 4. Shared Stage-1 probe and fidelity rules

### 4.1 Probe

`h2-probe`: Turn-1 `num_predict=1025`, `<=6` actions, `<=60 s`, zero API (any frontier/ledger contact is a fatal error), one GPU lane. It stops after Turn 1 when the reply exceeds 1,024 tokens or ends at the length limit and records `early_aborted=true` and `probe_stopped_reason=first_reply_over_1024`. It persists per cell: raw Ollama requests/responses (including duration fields), every per-turn record, **every judged source (pass and fail)** with its judge result, `solution.py` after every turn, per-command `(sha_before, sha_after, is_write)`, the latest and first authoritative-failure evidence bound to the judged bytes, and Ollama timing fields (root-hashed checkpoint schema `csc2108-h2-stage1-checkpoint-v1+probe`). The companion run record identifies the host adapter and carries frozen runtime provenance. Seeds: all 43 tasks at seed 2108; the 20-task subset of §7.2 at seed 2109.

### 4.2 What is replayed and what is measured

| Quantity | Treatment |
|---|---|
| Stage-1 accept/escalate, accepted-candidate SHA-256, first-reply token class | **Replayed** from the probe for `H-P`, `H-P-Strict`, `H-P-AST`, `H-P-Stress-EA`, `H-P-Verify-EA` via the same cut functions the live runner uses; `H-P-EA` is decision-identical to `H-P` |
| V1 timing verdict, V2 Attempt-2 and differential, all G1-G4 gates, R0 and H-AR repair sessions | **Executed live once**, on the exact candidate bytes, shared across arms by `(candidate_sha, statement_binding_sha, verify_local_sha)` |
| Turn-1 latency and GPU seconds | **Measured** for the probe's own request (equal to the live arm only for `H-P-Verify-EA` Turn 1); **modeled** for `H-P`, `H-P-Strict`, `H-P-AST` (4096 cap) and `H-P-Stress-EA` (513 cap) on first replies above their cap. Modeled values are labelled and **non-decision-bearing**. |
| Latency/GPU promotion gate (§11 C5) | Evaluated **only** on the measured live run of the leading candidate (§9.5) |

Reporting uses four labels, never mixed in one column: `replayed`, `measured_probe`, `measured_live`, `modeled`. First-reply token counts are right-censored at 1,025. No claim may treat a probe-truncated reply as an exact length.

### 4.3 Fidelity safeguards (outcome-blind)

1. **Boundary band:** any (cell, policy) whose decision-relevant per-turn elapsed time lies within **±3.0 s** of the 30 s or 45 s limit, or whose model call straddles the live deadline, is re-executed live for the affected policy.
2. **Determinism check:** the 12 live pairs (§7.3) double as a Stage-1 decision/hash identity check for the leading candidate. Any disagreement on decision or accepted SHA-256 forces live re-execution of that policy on that task and is reported as a fidelity failure, not averaged away.
3. **V1 near the cap:** the first measurement decides; if the maximum single-case time is within [1.5 s, 2.5 s] two additional timing repeats are logged for sensitivity only and the cell is flagged `borderline`.
4. **Load control:** V1, V2, and every G-gate execution run under an exclusive Docker/CPU lease; host load is logged; frontier-lane Docker judging does not overlap them.
5. **Pre-commit regression.** Verified on the exposed 24-cell Phase-2 set (`$0` API): `h2-probe` replay achieved **24/24** decision identity against archived H1 Phase-2 live `H-P` and `H-R` runs and **6/6** byte-identical accepted candidate SHA-256s (`0` mismatches, `0` boundary cells; `13` hard cells early-aborted after Turn 1, `15.83 s` mean outer wall). Shared live verification (`9` V1 + `2` V2 + `2` borderline repeats) confirmed `H-P-Verify-EA` recovered both Tier-2 medium solves, caught the V1 scaling failure with `0 s` Attempt-2 GPU, abstained fail-closed on unsupported grid grammars, and surfaced exact `T1-V1`/`T2` primary and exploratory trigger rows with zero evidence-candidate mismatch.

---

## 5. Branch definitions (H-AR and R0)

### 5.1 Triggers and checkpoint

A cell is **H-AR-eligible** iff its sealed Stage-1 checkpoint satisfies the deployable `E0` predicate (first reply `1-1,024` tokens, finish `stop`, solution written, <3,500 characters, no format error, no frontier started, assist slot unused), **and** one trigger holds, **and** the value gate holds (`>=950` statement characters), **and** the evidence is bound to the candidate (`candidate_sha == evidence.source_sha256`):

| Trigger | Checkpoint candidate | Evidence delivered to the frontier |
|---|---|---|
| `T1-V1` | the accepted Stage-1 submission (clean public pass, any tier) | V1 failure: input shape, outcome (`timeout`/`error`), traceback head |
| `T1-V2` | the accepted Tier-2 submission | V2 disagreement: input, first output, second output (Attempt-2 earned its own public pass) |
| `T2` | latest `solution.py` at the stall turn, with the **latest** authoritative public-failure evidence for the same bytes | verdict (`WA`/`RE`/`TLE`), input, expected/actual or stderr tail; stall in {identical rewrite, second public failure, six actions / 30 s} |

`stall_definition = corrected_identical_rewrite`. Turn telemetry records changed bytes and recognized writes to `solution.py`, including identical-byte writes. Plain reads (`cat`) and executions (`python solution.py`) leave the write history unchanged. The gated live arm checks the statement-length threshold before opening the T2 window and escalates at the first failure when the gate skips the cell.

### 5.2 Delivery / session mode (pinned as implemented)

For **all three triggers** the repair is a **fresh reopen**: a new local session whose task text is `statement + previous program + message`, started from the checkpoint candidate. **No arm uses in-session continuation**, including `T2` (earlier design text describing `T2` as in-session is superseded). Repair budget: `<=4` actions, 1 repair group, 45 s coding clock (75 s outer wall), cell seed.

### 5.3 Post-repair gates (identical for both arms except where §6 lists)

`G1` exact-hash authoritative public pass of the repaired bytes -> `G2` V1 on the repaired bytes (forced for `T1-V1`) -> `G3` second sample, seed `seed + 20011`, `<=4` actions / `30 s` (60 s outer), 8-input differential on judge-equivalent output -> `G4` added local budget `<= 45 + 30 + 5 = 80 s`. Any failure escalates to guarded B; the failed branch is charged.

---

## 6. Exact R0 comparator

`R0` is the **zero-API twin** of `H-AR-Verify-Gated`:

* **Same trigger set and same sealed checkpoint** — the branch runner consumes the *same* checkpoint file; Stage 1 is never re-run for either arm.
* **No frontier call, no witness, `$0` API**; any frontier or ledger contact is a fatal error.
* **Same local repair budget:** `<=4` actions, 1 repair group, 45 s coding clock (75 s outer), same seed, same fresh-reopen mechanism (`checkpoint-reopen-v1`) and reopen prompt structure. The delivery message differs: the frontier analysis is replaced by an **evidence-echo** message — the *same* capped evidence block the frontier receives (`PUBLIC_FAIL`, `V1_TIMEOUT` or `V2_DISAGREE`, built by the same formatter) wrapped in a fixed template with **no outside analysis** (exact text below, SHA-256 `c5bfc93ec1b8e43687962f94d1c4e307abd50c90a4b17ceaa6696d6399577069`). `H-AR` vs `R0` therefore isolates **frontier reasoning over identical raw evidence at an identical local budget**.
* **Same gates G1-G4**, same seeds and limits; "assisted" G3 means the second sample receives the arm's own delivery message (hint for H-AR, evidence-echo for R0).
* Stage-2 cost basis for both arms is the paired B-Guard bill `G`; neither branch dispatches Stage 2 during branch evaluation.

The delivery template uses UTF-8 and LF with no trailing newline.

```text
Concrete evidence from your last program (no outside analysis is available):
{evidence}
Diagnose the failure yourself, revise /workspace/solution.py, then run the public check again.
```

**Disclosed unavoidable differences (reported with every R0 result):**

1. **G3 is message-conditioned in both arms.** The second sample sees the same message as the first, so agreement is a weaker independence check than a message-free sample in *both* arms (shared misconceptions can agree). The mechanism is symmetric; the content differs (analysis vs raw evidence). Wrong-accept counts are the central safety statistic.
2. **Witness asymmetry.** The frontier's optional `WITNESS` line is added to H-AR's G2/G3 inputs; R0 has none. A `$0` witness-ablated re-evaluation of G2/G3 on H-AR cells is reported as sensitivity.
3. **Session-mode consequence.** A fresh reopen is not the in-session delivery of condition E (the Stage-1 session is closed at escalation), for `T2` as for `T1`; Qwen sees the statement, the exact candidate and the message only.
4. **Local budget stacking.** Stage 1 may already have used up to 45 s before the branch; the branch clocks are fresh for both arms.
5. R0 results are reported **per trigger kind**, never pooled.

Optional secondary arm `R0-N` ($0, non-promotional, hash-capped): identical to `R0` but with a fixed neutral message and no evidence; `R0` vs `R0-N` measures the value of raw evidence itself (the analogue of the Monday `C+` control).

---

## 7. Deterministic, outcome-blind cohort slicing (fixed before the reserve manifest is opened)

All formulas use only the **task identifier and its stratum label** (E/M/H) from the manifest. No statement text, hidden verdict, probe outcome, token count or cost enters any ordering. The reserve manifest's attested digest is `11395333dca58f63ff5f1949882119de452ca42e6a3e4fac3a1577006a1df23e`; the opening step verifies it before reading identifiers. The reserve identifiers are withheld. The named regression cells are already exposed.

Hash rule: `key(prefix, id) = hex(SHA-256(UTF-8(prefix + ":" + id)))`, lowercase, 64 characters; order ascending by `(key, id)` (ties impossible in practice, broken by identifier).

```python
import hashlib
def key(prefix, task_id):
    return hashlib.sha256(f"{prefix}:{task_id}".encode("utf-8")).hexdigest()
def ordered(ids, prefix):
    return sorted(ids, key=lambda t: (key(prefix, t), t))

# E, M, H = lists of identifiers of the 43-task reserve by stratum (3, 7, 33)
seed2109_set = E + M + ordered(H, "csc2108-h2-seed2109")[:10]          # 3 + 7 + 10 = 20 tasks
live12       = (ordered(E, "csc2108-h2-live12")[:3] + ordered(M, "csc2108-h2-live12")[:4]
                + ordered(H, "csc2108-h2-live12")[:5])                   # 3E / 4M / 5H = 12 tasks
probes       = [(t, 2108) for t in E + M + H] + [(t, 2109) for t in seed2109_set]   # 43 + 20 = 63
```

### 7.1 Counts and checks (asserted by code before any probe starts)
`|E|,|M|,|H| = 3,7,33`; `|seed2109_set| = 20`; `|live12| = 12` with strata `3/4/5`; `|probes| = 63`; all identifiers distinct; the three sets are recomputed twice and compared; the output order is written to a file whose SHA-256 is committed in the first seal.

### 7.2 Seed-2109 subset
All 3 easy + all 7 medium + the first 10 hard in `ordered(H, "csc2108-h2-seed2109")`.

### 7.3 Live paired subset (seed 2108)
All 3 easy, the first 4 medium and the first 5 hard in `ordered(·, "csc2108-h2-live12")` are selected. Within each stratum, take the next selected identifier in ascending (key, identifier) order using prefix csc2108-h2-live12. Visit strata in this exact sequence: E, M, H, M, H, E, M, H, E, M, H, H.

### 7.4 Known-answer test vectors (synthetic identifiers; unit-tested before the manifest is opened)
`key("csc2108-h2-seed2109","synthetic-A") = c65884794193efa583c396f38c2345304e6887a492a56e3ca702bbbd8c6b4aa2`
`key("csc2108-h2-live12","synthetic-A") = 4256d61e9af74f9e327eacf6313fe94764e20480b660734ec4b83206116e83e2`
Ascending `seed2109` order of `synthetic-{A..H}`: `E, H, B, D, A, G, C, F`. Ascending `live12` order: `E, B, H, A, D, F, C, G`.

### 7.5 Monday-weight reweighting and matched-B variance reduction
Weights `w = (E 0.20, M 0.40, H 0.40)` (the Monday mix). For any per-attempt metric `X`:

1. Cluster by task: `X_task = mean over the task's cells`.
2. Stratum mean `X_s = mean over tasks in stratum s`.
3. `X_w = sum_s w_s * X_s`.

For paired cost comparisons use **matched** costs (H1 §2): with `A_i` the local-accept indicator of the sealed decision, `B_i` the paired full-B bill, `G_i` the paired B-Guard prefix bill, the matched cost of an H arm is
`P_i = (1 - A_i) * G_i + K_i`, where `K_i` is that arm's added intervention charge (assist API dollars, plus GPU and CPU charges when the all-in view is reported). Savings `S = 1 - X_w(P) / X_w(B)` (versus B) or `1 - X_w(P) / X_w(G)` (versus B-Guard). Using paired `P_i`, `B_i`, `G_i` instead of independent realised means removes frontier-path and cache-warming variance; the observed-minus-matched residual is reported separately. Uncertainty: stratified task-cluster bootstrap, 20,000 resamples, RNG seed derived from `SHA-256("csc2108-h2-bootstrap") = 9419fc969723a4315638d8c5d69148dee57073df032ded827fbc07d3dcfe7f41`, percentile 95% intervals. Zero-loss claims use the exact one-sided 95% upper bound `1 - 0.05^(1/n)` (n=12: 22.1%).

---

## 8. Probe campaign and sealing-independent execution order

1. Pre-commit: freeze code, hashes, slicing, criteria, ledger, fallback (this document).
2. Open the manifest under the digest check; compute the three sets (§7); commit the set hashes in Seal-1.
3. GPU lane: 63 `h2-probe` cells (single lane, exclusive lock).
4. Verification lane (exclusive Docker/CPU lease): AST (static), V1 per unique candidate, V2 per Tier-2 candidate (once), AST/V1/V2 verdicts into the verification cache.
5. Replay the five policies over the sealed probes; emit triggers.
6. Run `R0` (and optional `R0-N`) on the eligible triggered set (§9) — `$0`.
7. **Seal-1** (§10).
8. Paid lane (`B-live` on the 12 live tasks; shadow supplements; `H-AR-Verify-Gated` branches; the leading-candidate live run). **Seal-2** (§10).
9. Hidden scoring in one batch; analysis.

---

## 9. Triggered-cell selection and anti-cherry-picking rules

### 9.1 Inclusion
**100% of H-AR-eligible triggered cells run** (§5.1 defines eligibility; eligibility is computed from the sealed checkpoint by one deterministic function and does not depend on hidden verdicts, costs or task difficulty). Seeds 2108 and 2109 of one task are two cells; analysis is task-clustered.

### 9.2 Predeclared cap (only if triggers exceed budget)
`CAP_BRANCH = 12` assist calls. If the number of eligible cells exceeds the cap, the run set is the first `CAP_BRANCH` cells in ascending `key("csc2108-h2-branch", f"{task_id}:{seed}")` order; the rest are logged `eligible_unrun` and appear in every denominator as unrun. No cell may be added or removed for any other reason. `R0` runs on exactly the same set (plus the capped exploratory set of §9.4).

### 9.3 Shadow supplement (matched cost needs a paired bill)
Matched economics need a paired `B-live` bill. For every decision-critical cell outside the 12 live pairs — each `H-AR` branch cell and each Tier-2 candidate accepted by V2 — the frozen B is run once (public suite only) in ascending `key("csc2108-h2-shadow", f"{task_id}:{seed}")` order up to `CAP_SHADOW = 10` cells. The list is derived from **Seal-1 local decisions only**. Cells beyond the cap keep their correctness and count contributions but are excluded from matched-savings computations and are reported as such.

### 9.4 Exploratory tier (never used for promotion)
Cells that are triggered but skipped by the value gate may, budget permitting, receive (i) `R0` ($0) and (ii) the ungated assist, up to `CAP_EXPLORE = 6` calls in ascending `key("csc2108-h2-explore", f"{task_id}:{seed}")` order. Labelled `exploratory`; excluded from §11.

### 9.5 Leading candidate for the live run
The live end-to-end run on the 12 pairs is **`H-P-Verify-EA`**, fixed now and independent of any hidden result. `H-AR-Verify-Gated` equals it on non-triggered cells and is evaluated by the branch lane. If, after unsealing, the pre-registered ranking selects a different candidate, that candidate is run live on the same 12 pairs as a **post-unseal confirmatory run** (public suite only) and must reproduce its replayed decisions and hashes to be promoted; the confirmation is labelled as such.

### 9.6 Insufficient-evidence rule for `H-AR-Verify-Gated`
Let `n` be the number of prospective (class c) cells in which an assist call was made, and `t` the number of distinct tasks among them.

| Condition | Status | Consequence |
|---|---|---|
| any wrong local accept among H-AR local accepts (assisted or not) | `FAILED_SAFETY` | not promotable |
| `n = 0` | `NOT_TRIGGERED` | not promotable; descriptive only |
| `1 <= n < 6` or `t < 4` | **`INSUFFICIENT_EVIDENCE`** | not promoted over `H-P-Verify-EA`; **no negative claim**; remains a documented continuity candidate; any Monday use needs a separately pre-declared rule |
| `n >= 6` and `t >= 4` | evaluable | apply §11 C3(b),(c) |

**Expected yield (stated up front).** From the 232-cell exposed pool (19/232 assist-eligible ungated, 6/232 gated), the expected number of gated eligible cells on 63 probes is about **1.6** (reserve composition is more hard-heavy, so likely fewer), i.e. `INSUFFICIENT_EVIDENCE` is the modal outcome (about 99% under a Poisson approximation). H2 is therefore designed to establish the *safety, mechanics and cost accounting* of the branch, not to prove its benefit; the benefit claim, if any, needs additional prospective cells.

---

## 10. Two-stage sealing rule

**Principle:** no hidden verdict for any reserve candidate exists until **all** candidate bytes and **all** routing decisions — local *and* paid — are sealed.

| Seal | Created when | Contents | Hash |
|---|---|---|---|
| **Seal-1 (local)** | after all probes, AST/V1/V2 executions, replays and `R0`/`R0-N` branches (daytime, `$0` API) | per (cell, policy): decision, reason, accepted-candidate SHA-256; verification cache; trigger/eligibility table; branch run set; shadow-supplement list; `R0` (and optional `R0-N`) repaired-candidate SHA-256s; set hashes of §7; every judged-source snapshot SHA-256 | `SEAL1 = SHA-256(canonical JSON body, cells sorted by (task_id, seed))` |
| **Seal-2 (paid lane)** | after every outcome that touches the frontier API | `B-live` final SHA-256s, B-Guard shadow SHA-256s, assist replies (SHA-256 of text), H-AR branch decisions and repaired-candidate SHA-256s, leading-candidate live decisions and submissions, ledger reconciliation digest | `SEAL2 = SHA-256(canonical JSON body containing seal1_sha256)` |

Rules:
1. Both seals are written to an append-only, hash-chained log with UTC timestamps and published (digest only) before any scoring.
2. The scoring entry point refuses to run unless `SEAL1` and `SEAL2` re-hash correctly; the hidden judge cannot be staged from any module in the local, verification, branch or paid lanes (code-level guard + firewall verification before and after each lane).
3. Hidden scoring runs **once**, over the union of sealed candidate SHA-256s. Re-runs after unsealing are allowed only for infrastructure errors (§14) and are labelled.
4. No decision rule, trigger predicate, cap or threshold may change after Seal-1; amendments after Seal-1 are limited to clerical corrections that provably do not affect any sealed decision.
5. Evidence class (a)/(b) numbers are fixed before the commit and are never re-scored.

---

## 11. Selection and promotion criteria (reconciled; signed before the reserve is opened)

Definitions. *Wrong local accept:* a candidate locally accepted by a policy (including a post-repair accept) whose bytes fail the hidden suite. *Paired loss:* B-live hidden pass with the arm's final submission failing. *Resolvable shadow:* B-Guard shadow whose bytes are recoverable and scorable. *Matched cost:* §7.5. Pricing: §13.

| # | Criterion | Gate |
|---|---|---|
| **C1** | **Correctness** (per policy) | `0` wrong local accepts across all 63 probes; `0` regressions on the 4 exposed counterexamples (`abc356_e@2109`, `abc388_f@2108`, `abc400_c@2110`, `abc392_f@2110`, checked pre-commit, `$0`); on the 12 live pairs `0` B-pass/H-fail losses and `0` losses against resolvable shadow B-Guard. Wins, losses, unresolved pairs and worst-case bounds are reported separately; **any unresolved decision-critical pair blocks promotion**. A policy failing C1 is disqualified (other policies continue). |
| **C2** | **Verification benefit** | (a) `V1`: `H-P-Stress-EA` catches `>=1` wrong accept **or** saves `>=1` hidden-correct vetoed candidate relative to `H-P-AST`. (b) `V2`: `H-P-Verify-EA` recovers `>=2` distinct hidden-correct tasks in the `513-1,024`-token band with positive matched savings over `H-P-Stress-EA` at **both** undiscounted and cached rates (recovered cells outside the live set use the shadow supplement; uncovered cells cannot be counted toward this gate). Unmet component gates do not falsify a policy; they leave the component unproven and the ladder in §11.2 applies. |
| **C3** | **`H-AR-Verify-Gated` promotion over `H-P-Verify-EA`** (evaluated paired on triggered cells with `R0`) | status per §9.6; if evaluable, **all** of: (a) `0` wrong local accepts; (b) hidden-correct G1-G4 rescue rate `>=50%` among the `n>=6` prospective assisted cells (point estimate; Wilson 95% interval reported); (c) net economics `>0` at both undiscounted and cached rates with GPU priced at **$0.25/GPU-hour** and CPU at $1.00/CPU-hour, **or** within `>= -$0.0005` per assigned attempt (Monday-weighted) if — and only if — (a) and (b) hold and selection on research-coherence grounds is explicitly recorded with the measured shortfall disclosed. `Net_i = a_i*G_i - K_i` with `a_i` the G1-G4 accept indicator and `K_i` assist + extra GPU + CPU charges (all charged, including declines, unusable replies and failed repairs). An empirically failing assist (`<50%` or any wrong accept) is never promoted and never concealed. |
| **C4** | **Matched cost floors** (fixed 12 pairs, Monday 20/40/40) | `>=15%` savings versus `B-live` **and** `>=5%` versus shadow `B-Guard`, at **both** $2/$10 and project-cached $0.10/M, on API dollars (H1 convention); the all-in view (GPU+CPU priced) is reported alongside, not gating. Rank passing candidates by `min(S_BG,std, S_BG,cached)`; a gap `<2` percentage points favours the simpler gate (order: `H-P` < `H-P-Strict` < `H-P-AST` < `H-P-Stress-EA` < `H-P-Verify-EA` < `H-AR-Verify-Gated`), then the lower live `p90`. |
| **C5** | **Latency and local compute** (measured live run of the leading candidate) | live `p50 <= B p50 + 25 s`, `p90 <= B p90 + 60 s`, mean local inference `<= 30 s` per assigned attempt (expected `< 15 s` with early abort). All checks, waits and cancelled work included; `p50/p90` by linear interpolation between order statistics (`(n-1)p`, the H1 `percentile` convention). |
| **C6** | **Reliability and auditability** | complete decision-critical cells; exact artifact/policy SHA-256 bindings; pinned model/effort; `100%` reconciled ledger receipts; zero duplicate charges; zero leakage (synthetic sentinels for task id, difficulty, hidden, archive fields). Any unresolvable correctness or integrity failure -> **H no-go**. |

### 11.1 Procedure
1. Compute C1 and C6 per policy; disqualify failures.
2. Compute C2(a), C2(b), C3 status.
3. Among surviving policies compute C4 and C5 (C5 only for the live-run candidate; others modeled, non-decision-bearing).
4. Rank by C4; apply the 2-point simplicity rule.

### 11.2 Fallback ladder (component-level fallbacks preserved)
`H-AR-Verify-Gated` (requires C3 = PASS) -> `H-P-Verify-EA` (requires C2(b) PASS) -> `H-P-Stress-EA` -> `H-P-Strict` -> `H-P`(`-EA`). A failed or insufficient component never removes the policies below it. `H-P-Strict` is pre-audited as the conservative fallback and carries any measured savings shortfall transparently. If C1 or C6 fails for every candidate, or evidence is inadequate: **H no-go**, Monday launch blocked.

---

## 12. Reporting commitments

* One table per class (a)/(b)/(c); never pooled.
* Replayed decisions, measured latency and modeled latency in separate tables (§4.2).
* Per-trigger-kind results for `H-AR` and `R0`; paired counts per cell; interval estimates are descriptive for `n < 6`.
* Grammar coverage for V1 and V2, including the fraction of candidates evaluated, the fraction that abstained, and reasons for abstention.
* Boundary/borderline counts and live-vs-replay agreement.
* Unrun eligible cells, unmatched cells, unresolved shadows.
* GPU hours, CPU seconds, Docker overhead, GPU break-even prices (`H-P` itself breaks even near $0.233/GPU-hour).

---

## 13. Cost, latency and compute accounting

| Item | Rule |
|---|---|
| Standard price | `$2.00/M` input, `$10.00/M` output (including reasoning) |
| Project-cached price | `$0.10/M` cached input; uncached input and output at standard |
| Conservative bound | `6x` standard (ledger reservation convention) |
| Per-call caps | assist `<=400` completion tokens, 60 s; B `<=8,000` tokens, 180 s, 28 requests |
| Ledger | fresh isolated H2 ledger, hard cap **180 requests / $15.00 conservative**; the frozen H1 ledger is untouched. Planned: B-live on 12 tasks (~40 requests), live leading-candidate run (~25-35), assist calls `<= CAP_BRANCH`, shadow supplements `<= CAP_SHADOW` cells, contingency (~15-20). Expected standard spend $0.65-$1.10 (conservative $4.00-$6.60) before supplements. |
| Charges | every request (including assist declines, unusable replies, failed repairs, failed gates) |
| GPU | all local Ollama inference seconds in every session (Stage 1, Attempt-2, repair, G3, cancelled work); priced `$0.25/GPU-hour` primary, sensitivity `$0.10 / $0.50 / $1.00` |
| CPU | Docker execution seconds of V1, differential and post-repair V1 (container start-up excluded, reported separately); priced `$1.00/CPU-hour` primary (illustrative) |
| Wall | outer wall per attempt including checks, waits, cancelled work; replayed (cached) API waits are added back so replay does not distort latency |
| Quantiles | `p50`, `p90`, linear interpolation between order statistics |
| Weights | Monday 20/40/40 (§7.5), task-clustered |
| Reconciliation | per-request ledger index, receipt, cache-hit flag, new-spend vs replay, standard / cached / conservative views, missing-usage count; zero tolerance for unreconciled receipts |

---

## 14. Pause / resume invariance

1. **Atomic cells.** A cell's record is content-addressed by `(policy, task_binding, seed)` plus the policy and code digests; a completed record is immutable. On resume completed cells replay at `$0` new spend and reproduce the same decision and hash.
2. **First-complete-wins.** An interrupted cell restarts from the beginning (no mid-session resume). The first completed record is authoritative; a later re-execution may never replace it. Infrastructure retries are allowed only for the registered retryable categories (`ollama_connection_reset`, `docker_transport`), at most 2, and every attempt is retained in the retry history. A divergent re-execution of a completed cell is logged as nondeterminism evidence, not used.
3. **Checkpoint reuse.** Branch arms consume the sealed checkpoint; resuming never regenerates it. Verification cache keys include the code digest, so a stale cache cannot survive a code change.
4. **Ledger.** One durable slot per `(cell, stage, turn)`; any `reserved`/`pending` row without a receipt is audited and reconciled **before** resumption; duplicate charges are impossible by slot identity and are checked.
5. **Time accounting is pause-invariant.** Elapsed/clock quantities come from per-cell monotonic measurements and recorded API waits, never from wall-clock gaps across pauses; replayed API waits are re-added to the cell's clock. Logical (cell) cost and operational (new) spend are reported separately.
6. **Order independence.** Execution order is fixed by the hash rules; pausing may not reorder cells, change the branch run set, or change a cap.
7. **Seal gating.** Resuming after a seal may not re-open a sealed lane; the seal files are verified on every start.

---

## 15. Threats, limitations and known gaps (registered up front)

* Small samples (a few dozen decisions); the exposed rates used for planning are in-sample; the `>=950`-character gate was chosen in-sample and is a prospective hypothesis.
* One-sided 95% upper bound for zero losses on 12 pairs is about 22.1%.
* Probe replay assumes same-seed determinism of the pinned Ollama build; verified, not assumed, by §4.3.
* V1 timing and V2/G3 clocks are host-load sensitive; mitigations in §4.3.
* Unsupported relational grammars abstain fail-closed (3 of 15 in the exposed V1 smoke); coverage on the reserve is measured prospectively.
* `V2` as a *semantic* disagreement witness is unproven offline (0/3 sibling-seed proxy).
* Fresh-reopen repair is not the in-session delivery used in condition E; G3 is message-conditioned in both arms; `H-AR` vs `R0` differ in message content and witness only (§6).
* The leading-candidate live run is fixed before any hidden result; a different winner is confirmed post-unseal (§9.5).
* Qwen's public-pass/hidden-fail behaviour on hard tasks remains the dominant uncovered risk.

---

## 16. Amendment log and pre-opening checks

Amendments after the commit require a dated entry, reason, SHA-256 of the diff, prior document digest and a statement about the effect on sealed decisions. After Seal-1, amendments may cover only clerical corrections that leave every sealed decision intact.

The pre-opening verification completed all pre-commit checks at `$0` paid API spend: the 307-test H/verifier/assist/C+/H2-campaign suite, the 40-test Monday real-runner suite plus Windows live-host Docker/lock/litellm verification, the 262-test frozen FG regression (`16` skipped, `0` failures), the 24-cell exposed `h2-probe` fidelity & shared-verification regression (§4.3), `h.audit_h2_prep`, `h.audit_h1_export`, and `verify_firewall.py` (all exit `0`, zero reserved or H2-reserve ID leaks, zero private path leaks, zero frozen file edits, all 8 frozen H1 and 8 prior H2 policy hashes invariant, and both prior ledgers byte-unchanged). Opening the 43-task H2 development reserve follows this preregistration commit.
