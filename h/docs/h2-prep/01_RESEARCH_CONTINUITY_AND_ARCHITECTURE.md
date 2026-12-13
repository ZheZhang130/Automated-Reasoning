# 01 — Research Continuity (`A–G` & `C+` → `H`), Trigger-Pool Economics & Routing Architecture

All analyses below were conducted read-only on the **102 already-exposed consumed tasks** (`60` historical + `42` Phase-1; `232` distinct exposed cells) with **zero paid API, Ollama, or Docker calls** and **zero access** to the 43-task H2 development reserve or the 103-task Monday validation reservation.

---

## 1. Research Continuity Mandate & Scientific Narrative

Conditions `A–G` executed a systematic scientific progression:

1. **Baselines (`A`, `B`):** Pure local execution (`A`, Qwen3.5-9B, `96/180` = `53.3%`, `$0`, silent public-pass/hidden-fail `18/113`) versus pure frontier execution (`B`, `gpt-6.2-sol`, `174/180` = `96.7%`, `$0.01188` cold / `$0.01322` Monday-weighted).
2. **Pre-Start Reasoning (`C`, `D`):** Supply frontier guidance *before* Qwen writes code — full algorithmic plan (`C`, `129/180`, `+$34` rescues over `A`, `-1` regression, `$0.00791` medium plan alone) or code-free contract (`D`, `98/180`, `+6/-4` vs `A`).
3. **Post-Failure Reasoning (`E`, `G`, `C+`):** Intervene *after* local execution fails — single diagnosis (`E`, `99/180`, `+3/-0` vs `A`), full plan+code replan (`G`, `151/179`, `+55/-0` vs `A`, `+25/-3` vs `C`), or evidence-free replan control (`C+`, Monday control arm).
4. **Post-Pass Verification (`F`):** Author frontier specs and stress inputs *after* a public pass (`F`, `132/177`, low-effort `F3` detected `17/23` PPHF with `0/82` false alarms at `$0.0145`/task; full `F4` TDD / `F5` execution pipelines did not justify cost).

**Why H1 alone left a continuity gap:** Measured across 180 cells, **post-evidence interventions dominated** (`G` vs `A` `+55/-0`, `E` vs `A` `+3/-0`), whereas pre-start `D` added only `+2` net and universal `C` paid upfront across all cells even when Qwen solved unaided or when a guarded frontier takeover was cheaper than authoring a plan. Removing every economically or empirically falsified mechanism in H1 left `H-P` as essentially `A + B-Guard` — strong on cost (`-31.78%` std / `-27.89%` cached vs `B` on Monday-weighted 24 paired cells), yet retaining `C–G` only as discarded priors.

**How Condition H restores continuity honestly without forcing inferior mechanisms:** Condition H carries forward only the exact mechanisms from `C–G` that survive their own cost and execution-evidence tests:
- **From `F` + `D` (at `$0` API):** Executable local verification — `V1` conditional sandboxed timing on public-constraint-derived legal high-work inputs (`2.0 s` cap) and `V2` bounded Tier-2 (`513–1,024` tokens) differential agreement on `8` deterministic inputs (`5.0 s` cap).
- **From `A` + telemetry (at `$0` API):** Decision-identical Stage-1 early abort (`H-P-EA`, capping Turn 1 at `513` or `1,025` tokens), replacing statement-only upfront routing after offline CV showed upfront routing sacrifices easy/medium accepts for minimal incremental GPU savings.
- **From `E` + `D` + `C/G` + `F` (selective, gated, code-free):** `H-AR`, a single post-evidence, code-free frontier reasoning hint combining `E`'s root-cause `DIAGNOSIS`, `D`'s one-line `INVARIANT` / complexity bound, `C/G`'s 3–5 step `PLAN` plus explicit `ESCALATE` exit (the exit `G3` lacked), and `F`'s optional one-line `WITNESS`, triggered only by concrete local execution evidence (`T1-V1`, `T1-V2`, or stalled `T2`), enforced by a fail-closed anti-code-dump validator and mandatory post-repair gates (`G1–G4`), and held strictly to `E[K] < E[I·G]`.

---

## 2. Mechanism-Level Mapping (`A, B, C, C+, D, E, F, G, H-P` → `H`)

Pricing conventions: undiscounted `$2/M` input, `$10/M` output (including reasoning); project-cached `$0.10/M` cached input. Historical pass rates cover `180` cells (`60` tasks × seeds `2108–2110`) unless noted.

| Cond. | Mechanism Tested | Measured Performance & Cost | Primary Bottleneck | Disposition in Condition H |
|---|---|---|---|---|
| **A** | Local Qwen3.5-9B alone (`20` actions, `600 s`) | `96/180` (`53.3%`; E/M/H `59/32/5`); `$0`; `18/113` PPHF; `48` truncated w/o submission; median wall `42 s`; `3.05` local inference hrs | `4,096`-token first-turn truncations on hards; silent PPHF | **Retained** as Stage 1 (`H-R`/`H-P`); `H-P-EA` adds decision-identical Turn-1 early abort (`513`/`1,025` tok). Historical H-R replay `70/70` correct; Phase-1 `8/8` correct |
| **B** | Frontier `gpt-6.2-sol` (`medium`, full agent loop) | `174/180` (`96.7%`); `$0.01188` cold (E `$0.00519`, M `$0.00881`, H `$0.02165`), Monday mix `$0.01322`; median wall `12 s`; live `22/24` | Hard-task bills (`65.5%` of weighted B spend) | **Retained** as clean Stage-2 takeover with Action-2 `B-Guard` (`T1 <= 1,024` tok, 2 `stop` calls, exact SHA): `$0.006961` M / `$0.014059` H std (`$0.006705` / `$0.012206` cached) |
| **C** | One upfront frontier `plan-v1` before local coding | `129/180` (`71.7%`; E/M/H `60/50/19`); `$0.00951` cold, `$0.00317` amortized; plan `$0.00791` M / `$0.01635` H; `+34/-1` vs A | Pays upfront before knowing if local solves; medium plan exceeds guarded medium B bill | **Universal C economically rejected.** Algorithmic `PLAN` **selectively adapted** into `H-AR` conditioned on execution evidence |
| **C+** | Evidence-free replan after local failure (Monday control) | H1 smoke (`3` tasks): `2` triggers, `2` `KEEP`, `0` delivered, `$0.008954`, `0` rescues | Evidence-free replan defaults to `KEEP` | **Retained as Monday control arm.** `C+` vs `H-AR` isolates the exact value of concrete execution evidence |
| **D** | Pre-start contract (pre/postconditions + tests, no algo) | `98/180` (`54.4%`; E/M/H `60/33/5`); `$0.00587` cold; `+6/-4` vs A | No algorithmic content; redistributes rather than adds passes | **Empirically rejected** as standalone stage. Only one-line `INVARIANT` / complexity bound survives inside `H-AR` |
| **E** | Single post-failure diagnosis delivered in-session | `99/180` (`55.0%`); `+3/-0` vs A; `33` triggers at `~$0.00786`/call (`$0.00144`/attempt); frozen-state check `6/11` vs `3/11` none vs `2/11` neutral | Standalone call (`$0.00786`) exceeds medium guarded bill (`$0.006961`); `9%` net rescue | **Standalone E economically rejected.** Root-cause `DIAGNOSIS` + in-session delivery **adapted** into `H-AR` at lower cost |
| **F** | Frontier-authored spec/stress verification after public pass | `132/177` (`74.6%`); `$0.01931` cold, `$0.00735` amort.; `+13/-9` vs C; low-effort F3 caught `17/23` PPHF (`0/82` FAs) at `$0.0145`/task; FG4 TDD `12/27` vs `11/27`; FG5 `13/18` at `$0.03518` | Spec authoring costs `~2×` a guarded bill per task | **Full F4/F5 pipelines empirically rejected.** Verification idea **retained at `$0` API** as `V1` timing + `V2` Tier-2 diff, plus optional 1-line `WITNESS` in `H-AR` |
| **G** | Strict `G3-replan` review after qualifying public failure | `151/179` (`84.4%`; E/M/H `60/53/38`); `$0.01285` cold, `$0.00651` amort.; `+25/-3` vs C, `+55/-0` vs A; `37` triggers, `29` hidden passes | Review `$0.01693` > `$0.01179` fallback break-even on `29` matched A-non-public cells (`B 29/29` vs `G 20/28`); no hopeless exit | **Paid full review economically rejected.** Replan + decision **selectively adapted** in `H-AR` with an explicit `ASSIST` vs `ESCALATE` exit |
| **H-P** | `A` clean Stage-1 gate + guarded `B` Stage-2 takeover | Live `22/24` (`0` paired losses vs `B-live`); matched saving `31.78%` std / `27.89%` cached on Monday-weighted 24; `1` two-seed loss (`abc356_e@2109`, V1 timing) | Unchecked scaling PPHF; Stage-1 `4,096`-token burn on hards; `513–1,024`-token medium recall left on table | **Reference & fallback** (`H-P` / `H-P-Strict`); extended in H2 by `V1`, `V2`, `H-P-EA`, and `H-AR-Verify-Gated` |

---

## 3. 232-Cell Exposed Trigger-Pool Audit

Re-parsed directly from raw trajectories and Ollama logs across Historical `A` (`180` cells), Phase 1 (`42` cells, seed `2108`), and Phase-2 seed-`2109` live (`10` cells). The `24` Phase-2 live seed-`2108` cells are a strict subset of Phase 1 (replaying `24/24` decisions) and are flagged rather than double-counted.

### Exclusive First-Reply Classes (`232` Distinct Cells)

| Cohort | Cells | A: Tier-1 Pass (`<=512`) | B: Compact Public Fail (`<=1,024`) | C: Tier-2 Pass (`513–1,024`) | D: Hopeless (`>1,024` / trunc / no code / `>=3,500` ch) | E: Other (No Public Check) |
|---|---:|---:|---:|---:|---:|---:|
| Historical `A` | 180 | 72 | 12 | 6 | 90 | 0 |
| Phase 1 (seed `2108`) | 42 | 8 | 3 | 3 | 28 | 0 |
| Phase-2 live (seed `2109`) | 10 | 3 | 0 | 0 | 6 | 1 |
| **All Distinct Exposed** | **232** | **83** | **15** | **9** | **124** | **1** |
| *(Phase-2 live 24, subset of P1)* | *24* | *6* | *2* | *3* | *13* | *0* |

### Pool-by-Pool Findings

- **Class A — Tier-1 Passes (`83` cells; `81` clean H-R accepts, `80/81` hidden-correct):** Broad V1 static trigger flags `10/81` clean accepts — `9` hidden-correct programs cleared in `<2 s` and **`1` true failure (`abc356_e@2109`)** (`373` tok, `16` TLE / `4` AC, times out at `2.008 s`, paired `G = $0.00616`). That is `1.2%` of clean accepts; `V1` catches it at `$0` API.
- **Class B — Compact Public Failures (`15` cells / `9` tasks; `14` WA, `1` RE; `2E/9M/4H`):**
  - Every cell has a concrete sample witness or traceback (`11/15` observable within `<=512` tokens; `4/15` need Tier-2 observation).
  - **Qwen self-repairs `12/15` for free** within its recorded budget (`9` hidden-correct, `3` `abc400_c` seeds repairing to TLE/RE PPHF). Only **`3/15` never repair** (`abc398_a@2108`, `abc356_e@2108`, `abc370_e@2108`).
  - A `$0`-API `6`-action / `45 s` local-repair extension (**`R0`**) fixes `5/15` (`11/15` pass before `45 s` with no paid help).
  - `12/15` display a stall signal (identical rewrite, second failure, or `>=6` actions / `>=30 s`), yet `8/12` stalled cells still self-repaired before `45 s`.
  - **Paired `B-Guard` bills are cheap:** strict pool mean **`$0.005207` std / `$0.004933` cached** (sum `$0.07811` / `$0.07399`), `25%` below the live medium guarded mean.
- **Class C — Tier-2 Passes (`9` cells: `6` hidden-correct + `3` PPHF):**
  - Hidden-correct (`6`): `abc357_d`, `abc377_c`, `abc390_b`, `abc393_b`, `abc396_d`, `abc397_c`.
  - PPHF (`3`): `abc388_f@2108` (`572` tok, TLE+RE, `G = $0.01099`, caught by V1), `abc398_g@2109` (`609` tok, semantic WA `38 AC / 2 WA`, `G = $0.05221`), and `abc398_g@2110` (`949` tok, semantic WA, `G = $0.04625`). Mean PPHF `G = $0.03648` std / `$0.03111` cached.
  - **Unfavorable V2 semantic-proxy result:** Offline sibling-seed disagreement proxy is `0/3` (no sibling seed produced a hidden-correct public pass on those 3 tasks), so V2 semantic-PPHF recall remains unproven offline.
- **Class D — Hopeless Drafts (`124` cells, `53.4%`; `79H/44M/1E`):** `105` truncated at `4,096` tokens + `19` bloated (`1,025–4,095` tok). Stage 1 burns **`39.6 s` mean** before cutting them (`G = $0.01345` std / `$0.01200` cached). Immediate guarded-B escalation is strictly dominant.
- **Total Assist-Eligible Pool (`19` cells = `15` B + `3` C-PPHF + `1` A V1-fail):** Mean `G = $0.010195`, sum `$0.1937`. **`abc398_g` alone is `$0.0984` (`50.8%`) of the entire pool's guarded dollars.** Applying the stall rule plus value gate (`statement >= 950 chars`) yields **`6` cells** with mean `G = $0.02220`.

---

## 4. Economic Break-Even Analysis (`E[K] < E[I·G]`) for `R1–R4`

Every dollar spent on an intervention (`K`) — including `ESCALATE` declines, `UNUSABLE` parser rejects, failed local repairs, and full fallback `G` on failure — is charged:

$$\text{Net Saving} = p \cdot G - K - \text{GPU charge} - \text{CPU charge}, \qquad p^* = \frac{K}{G}$$

where $p = P(\text{assist} \rightarrow \text{local repair} \rightarrow \text{G1–G4 pass} \rightarrow \text{hidden-correct accept})$. Low-effort assist call scenarios (undiscounted / `300`-token cached prefix): **min** (`900/150` tok) `$0.0033 / $0.00273`, **typical** (`1,100/250`) `$0.0047 / $0.00413`, **max** (`1,300/300`) `$0.0056 / $0.00503`, **decline** (`1,100/20`) `$0.0024 / $0.00183`.

### 4.1 `R1`: Post-Evidence Selective Reasoning Assist (`H-AR`)

| Reference Pool / Stratum | $n$ | Paired `B-Guard` $G$ (Std / Cached) | Break-Even $p^*$ at Min $K$ (Std / Cached) | Break-Even $p^*$ at Typical $K$ (Std / Cached) | Break-Even $p^*$ at Max $K$ (Std / Cached) |
|---|---:|---|---|---|---|
| Live medium guarded stratum | — | `$0.006961 / $0.006705` | `47.4% / 40.7%` | **`67.5% / 61.6%`** | `80.4% / 75.0%` |
| Live hard guarded stratum | — | `$0.014059 / $0.012206` | `23.5% / 22.4%` | **`33.4% / 33.8%`** | `39.8% / 41.2%` |
| Compact public-fail pool (Class B) | 15 | `$0.005207 / $0.004933` | `63.4% / 55.3%` | **`90.3% / 83.7%`** | `107.5% / 102.0%` |
| Never-self-repaired Class B subset | 3 | `$0.005239` | `63.0% / 52.1%` | `89.7% / 78.8%` | `106.9% / 96.0%` |
| Tier-2 PPHF pool | 3 | `$0.036480 / $0.031110` | `9.0% / 8.8%` | **`12.9% / 13.3%`** | `15.4% / 16.2%` |
| Execution-witness only (`V1` fail + Tier-2 PPHF) | 4 | `$0.028900` | — | **`16% / 17%`** | — |
| **All assist-eligible (ungated)** | **19** | **`$0.010195`** | — | **`46% / 45%`** | — |
| Stall rule only (`12` B stalled + `4` exec witness) | 16 | `$0.011280` | — | `42% / 41%` | — |
| **Stall rule + value gate (`>=950` chars)** | **6** | **`$0.022200`** | — | **`21% / 22%`** | — |

**Per-attempt impact & honest caveats:**
- Across all `232` cells, the hard dollar ceiling at `p = 1, K = 0` is `$0.000835`/attempt (`9.1%` of `H-P`'s `$0.00913`). At `p = 0.5` and typical `K`, **gated** `H-AR` saves `$0.000166`/attempt (`+1.8%` of `H-P`; sum `+$0.0384`), while **ungated** `H-AR` saves only `$0.000033`/attempt (`+0.4%`, and loses `-$0.000176`/attempt at `p = 0.25`).
- **GPU break-even:** Adding `25–60` local GPU seconds per triggered cell gives break-even GPU pricing at `p = 0.5` of **`$0.92/h` (`25 s`) to `$0.38/h` (`60 s`) gated** versus **`$0.057/h` to `$0.024/h` ungated** (`H-P` itself breaks even at `~$0.233/GPU-hr`). At `$1.00/GPU-hr`, even gated `H-AR` is slightly negative.
- **Concentration & in-sample caveat:** The `>=950`-char value gate was chosen in-sample on `19` exposed cells (`4/6` gated cells belong to `abc395_e` and `abc398_g`, and `abc398_g` drives `50.8%` of pool dollars). It is treated strictly as a prospective H2 hypothesis, never as proven savings.
- **`R0` zero-API comparator:** Because Qwen self-repairs `12/15` Class-B failures free (`5/15` within `6` actions / `45 s`), `R0` (longer zero-API repair leash) must be logged head-to-head on triggered cells in H2.

### 4.2 `R2`, `R3`, and `R4` Dispositions

| Option | Design | Economic Screen | Disposition |
|---|---|---|---|
| **R2** | Selectively routed pre-implementation compact `C+D` sketch | Even transferring full `C`'s 20-action lift (`+30.0` pts M, `+23.3` pts H) with a perfect router caps affordable `K = Δ·G` at **`$0.00209` M / `$0.00328` H** std (`$0.00201 / $0.00285` cached) — below `$0.0033–$0.0047` required (`47–68%` Δ needed on M vs `30%` available) | **Economically rejected** (no prototype) |
| **R3** | Paid `F`-style witness generator (`3–5` inputs) on V1-flagged accepts | Costs `+$0.00041`/local accept (`$0.0033 × 12.3%` trigger rate = `$0.00012`/attempt) to hunt `1/81` wrong accept that `$0`-API `V1` already catches (`abc356_e@2109`, `2.008 s`) | **Economically rejected** (keep single optional `WITNESS` line inside `H-AR`) |
| **R4** | Adaptive frontier effort (`low -> medium`) inside guarded takeover | Live T1 reasoning tokens (`0 / 70.4 / 297.6` E/M/H) cap savings at `<= $0.001472`/attempt (`13.0%` of live Monday B before escalation conditioning); tolerates `10.1%` M / `21.2%` H std (`24.4%` H cached) extra restarts. Pure frontier optimization; zero `C–G` continuity | **Deferred** (keep `medium` effort fixed for clean H2 attribution) |

---

## 5. Conservative Upfront Routing (`H-Route`) Offline Feasibility vs `H-P-EA` Early Abort

Evaluated on **102 exposed tasks / 222 cells** (`180` historical + `42` Phase-1; `78` Stage-1 accepts: `58E / 20M / 0H`, zero ID/difficulty/hidden features) using **10-rep task-grouped 5-fold CV** and **leave-one-study-out** (`hist -> P1` and `P1 -> hist`).

### 5.1 Stage-1 Waste Baseline (`H-P`, Monday `20/40/40` Weights)

- **`H-P` baseline:** `26.5 GPU s/attempt`, wall mean `45.2 s` (`p50 51.7 s`, `p90 78.9 s`), `$0.00913` std / `$0.00816` cached.
- Non-accept cells burn `34.5 s` of Stage 1; **`91%` (`131/144`)** are cut solely by `first_completion_tokens > 512` *after* generating a full `4,096`-token reply.
- **Decision-identical Early Abort (`H-P-EA`, cap Turn 1 at `513` tokens):** saves **`18.9 GPU s/attempt`** (`26.2 s`/non-accept), **`-18.9 s` wall mean**, and **`-34.8 s` wall `p90`** at **`$0` API and `0` accept loss** — capturing **76% of the `24.7 GPU s` perfect non-deployable oracle router ceiling** (`-24.8 s` wall mean, `-43.3 s` `p90`).

### 5.2 Task-Grouped 5-Fold CV (`10` Repetitions; $\tau$ Chosen on Training Accepts Only)

| Model @ Target Retention | OOF Retention (Worst Rep) | Hard Skip | Accepts Lost (Mean / Worst) | Total GPU s Saved | Incremental GPU s Over `H-P-EA` | Incremental `p90` Over `H-P-EA` | `$` Penalty Std / Cached (`%` of H-P) |
|---|---:|---:|---:|---:|---:|---:|---|
| `logit_l2@retain100` | `89.0%` (`80.8%`) | `65.5%` | `8.6 / 15` | `13.86 s` | `+3.55 s` | `+6.42 s` | `+$0.00023 / +$0.00023` (`+2.6%`) |
| `logit_l2@retain90` | `74.5%` (`69.2%`) | `93.0%` | `19.9 / 24` | `20.53 s` | `+5.27 s` | `+7.11 s` | `+$0.00048 / +$0.00048` (`+5.3%`) |
| `tree_d2@retain100` | `98.5%` (`94.9%`) | `1.3%` | `1.2 / 4` | `0.43 s` | `+0.14 s` | `+0.05 s` | `+$0.00003 / +$0.00003` (`+0.4%`) |
| `tree_d2@retain90` | `90.0%` (`82.1%`) | `62.9%` | `7.8 / 14` | `14.02 s` | `+3.48 s` | `+6.75 s` | `+$0.00023 / +$0.00023` (`+2.5%`) |
| `threshold_rule@retain100` | `96.9%` (`92.3%`) | `1.1%` | `2.4 / 6` | `0.61 s` | `+0.27 s` | `+0.00 s` | `+$0.00008 / +$0.00008` (`+0.9%`) |
| `threshold_rule@retain90` | `90.6%` (`87.2%`) | `21.0%` | `7.3 / 10` | `6.53 s` | `+1.94 s` | `+2.51 s` | `+$0.00019 / +$0.00019` (`+2.1%`) |

### 5.3 Decision: Drop `H-Route`, Deploy `H-P-EA`

1. **No deployable conservative point exists:** `100%`-on-train thresholds retain only `89.0%` OOF for `logit_l2` (losing `8.6` easy/medium accepts on average, up to `15`), while `tree_d2` and `threshold_rule` protect accepts only by skipping `1.3%` and `1.1%` of hard cells.
2. **Leave-one-study-out confirms instability:** Although `hist -> P1` `logit_l2@retain100` lost `0/8` accepts (one-sided 95% upper bound `31%`), the reverse `P1 -> hist` direction lost **`12/70`** medium accepts (`+$0.00042`/attempt, `+4.3%` of H-P).
3. **Marginal economics on top of `H-P-EA`:** The best router adds at most **`+3.55 GPU s`** for **`+$0.00023`/attempt**, breaking even only above **`$0.238/GPU-hr`** (virtually identical to `H-P`'s own `~$0.233/GPU-hr` break-even). **`H-P-EA` strictly dominates statement-only upfront routing.**

---

## 6. Four-Category Mechanism Classification

| Category | Mechanism | Evidence Basis |
|---|---|---|
| **Empirically Rejected** | `D` contract as a standalone stage | `98/180`; `+6/-4` vs A |
| | `H-R30`, `H-R-Clean30`, `T` low-effort code audit, `H-P-Skip` (`600`-char cut) | Fast cuts admitted 2 hard failures; `T` mean `$0.006042` (`87.4%` of H-P vs `40%` screen); `600`-char skip lost `4/4` P1 medium wins |
| | Full `F4` TDD / `F5` execution pipelines | `12/27` vs `11/27`; `F5-exec` tied `13/18` at `$0.03518` vs `$0.01915` |
| | Statement-only upfront router (`H-Route`) | `89.0%` OOF logit retention; `1.1–1.3%` hard skip for conservative tree/rule; `+3.55 GPU s` over `H-P-EA` at `+$0.00023`/attempt |
| | `V2` as a *disagreement* witness for semantic Tier-2 PPHF (offline proxy) | `0/3` hidden-correct sibling candidates offline (unproven; not relied upon for PPHF rescue) |
| **Economically Rejected** | Universal upfront `plan-v1` (`C`) | `$0.00791` M authoring > `$0.006961` guarded M bill |
| | Paid post-failure full `G` review | `$0.01693` > `$0.01179` break-even on `29` matched A-non-public cells (`B 29/29` vs `G 20/28`) |
| | Standalone `E` diagnosis call | `~$0.00786`/call > `$0.006961` guarded M bill; `9%` net rescue |
| | `R2` selective pre-implementation `C+D` sketch | Max affordable `K` `$0.00209` M / `$0.00328` H < `$0.0033–$0.0047` required |
| | `R3` paid `F`-style witness generator | `+$0.00041`/accept to hunt `1/81` failure that `$0`-API `V1` catches |
| | Ungated `R1` (`H-AR`) on cheap compact public failures | Needs `p* = 90%`; Qwen self-repairs `12/15` free (further confirmed by `-35.26%` ungated smoke replay) |
| | Full local `V` oracle & `D-Esc` harness replacement | Structural and break-even rejections from H1 critical assessment |
| **Implemented & Ready for Controlled H2 Evaluation** | `H-P` (reference) & `H-P-Strict` (pre-audited fallback) | Live `22/24`, `0` paired losses vs `B-live` |
| | `H-P-AST` (clean constraints-only static AST veto ablation) | Clean baseline to isolate executable `V1` value |
| | **`V1` conditional sandboxed timing** (`H-P-Stress-EA`) | `$0` API; `4/4` scaling failures caught, `8/8` supported false-veto traps saved in Docker smoke |
| | **`V2` bounded Tier-2 differential** (`H-P-Verify-EA`) | `$0` API; `abc388_f` rejected at V1 (`0 s` Att-2 GPU), `abc357_d` & `abc377_c` accepted `8/8` |
| | **`H-P-EA` Stage-1 Turn-1 early abort (`513` / `1,025` tok)** | `$0` API, `0` accept loss; `-18.9 GPU s/attempt`, `-34.8 s p90` (`-79.8%` GPU verified live) |
| | **`H-AR-Verify-Gated` (`h-ar-v2`)** + `R0` logged comparator | Genuine `C/D/E/G+F` post-evidence assist (`p* = 21%` gated); paired on triggered cells only |
| **Deferred to Future Work** | `R4` adaptive frontier effort (`low -> medium`) | Frontier-only optimization; keep `medium` fixed for H2 attribution |
| | Targeted kernel / implementation handoff | Needs `72%` safe completion at `$0.005`; separate paired study needed |
| | Evidence-free cheap hint | Superseded by `H-AR` and isolated by Monday `C+` control |
| | Statement-only upfront routing with richer features | Reopen only if GPU pricing exceeds `~$0.24/GPU-hr` and `H-P-EA` proves insufficient |
