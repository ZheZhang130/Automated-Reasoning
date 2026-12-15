# Offline Opportunity, Trajectory, and Cost Analysis (Historical A–G & FG3 Pilot)

Offline analysis was executed on the 60 consumed historical tasks (`180` cells per arm across seeds `2108–2110`) plus the separate 13-task FG3 pilot (`39` cells), strictly excluding all 103 reserved holdout tasks. All historical comparisons are descriptive (non-causal) due to Ollama `0.40.17` (A–E) vs `0.40.19` (F/G) runtime drift, 4 unresolved F/G cells, 2 known judge-defective tasks (`abc388_d`, `abc392_f`), and prior development exposure.

## 1. Historical Arm Economics & Monday-Mix Reweighting (`4E / 8M / 8H`)

Undiscounted standard token rates: `$2/M` input, `$10/M` output including reasoning. Project cached-input rate (from original A–E report): `$0.10/M` cached input (`95%` discount).

Pass denominators use scored rows for the historical and stratum entries. Monday F/G ranges treat unresolved assignments as failures or successes. USD means use assigned cells.

| Arm | Easy Pass / Cold USD | Medium Pass / Cold USD | Hard Pass / Cold USD | Historical (20/20/20) Pass & Cold / Amort. | Monday mix (20%/40%/40%) Pass & Cold / Amort. |
|---|---:|---:|---:|---:|---:|
| **A** (local) | 59/60 · `$0.00000` | 32/60 · `$0.00000` | 5/60 · `$0.00000` | 53.3% · `$0.00000` / `$0.00000` | 44.3% · `$0.00000` / `$0.00000` |
| **B** (frontier) | 60/60 · `$0.00519` | 57/60 · `$0.00881` | 57/60 · `$0.02165` | 96.7% (100% clean) · `$0.01188` | 96.0% (100% clean) · `$0.01322` |
| **C** (plan-v1) | 60/60 · `$0.00427` | 50/60 · `$0.00791` | 19/60 · `$0.01635` | 71.7% · `$0.00951` / `$0.00317` | 66.0% · `$0.01056` / `$0.00352` |
| **D** (contract) | 60/60 · `$0.00475` | 33/60 · `$0.00615` | 5/60 · `$0.00672` | 54.4% · `$0.00587` / `$0.00196` | 45.3% · `$0.00610` / `$0.00203` |
| **E** (diagnosis) | 60/60 · `$0.00006` | 34/60 · `$0.00178` | 5/60 · `$0.00248` | 55.0% · `$0.00144` / `$0.00144` | 46.0% · `$0.00172` / `$0.00172` |
| **F** (F3-verify A4) | 58/60 · `$0.01375` | 53/59 · `$0.01990` | 21/58 · `$0.02427` | 74.6% · `$0.01931` / `$0.00735` | 68.7–70.7% · `$0.02042` / `$0.00787` |
| **G** (G3-replan) | 60/60 · `$0.00476` | 53/60 · `$0.00931` | 38/59 · `$0.02448` | 84.4% · `$0.01285` / `$0.00651` | 80.7–81.3% · `$0.01447` / `$0.00743` |

### Key Structural Findings

1. **B Cost Skew and the Historical A-to-Full-B Savings Oracle:** B averages `$0.00519` (easy, `3.00` req), `$0.00881` (medium, `3.05` req), and `$0.02165` (hard, `3.47` req, `633` reasoning tokens). Paired against archived A’s outcomes:
   - Cells where A passed hidden (`n=96`): B averaged **`$0.00615`** (`10.75 s`).
   - Cells where A was PPHF (`n=18`): B averaged **`$0.01520`** (`26.63 s`).
   - Cells where A failed at/before public (`n=66`): B averaged **`$0.01932`** (`33.46 s`).
   - A hindsight selector accepting each observed hidden-correct archived A cell and running full official B on every other cell avoids `$0.00291 / $0.01322 = 22.0%` of standard B dollars under `4E/8M/8H` reweighting. Both the observed A trajectories and the full B fallback are fixed in this calculation.
2. **Optimistic Hindsight Oracle (All A–G Observed Arms, Nondeployable):** Reaches `96.0%` (`100.0%` judge-clean) at `$0.00912` cold (`$0.00673` 3-seed amortized) on Monday weights before charging futile B attempts (`$0.00946` cold with futile B). B covers every observed F or G success (`B-only = 16` cells; `F-only ex B = 3`; `G-only ex B = 16`; `0` cells solved by any arm where B failed).
3. **Direct B Has Better Observed Economics on the Matched A-Failure Review Subset:** B passed 29/29 at $0.02272 mean. G passed 20/28 scored cells (one unresolved), with mean review-only cost $0.01693 across all 29. The hindsight G-review-then-B fallback breaks even at $0.01179 per review before plan authoring or GPU time.
4. **A's Failure Taxonomy & Early-Abort Survival:**
   - Of `180` A cells: `95` true accepts (+`1` hidden-pass without public check), **`18` PPHF false accepts (`18/113 = 15.9%` of public passes: `0` easy, `7` medium, `11` hard; `13/18` passed on first public run!)**, `17` public-fail (`192.7 s` mean wall), and `50` pre-public stalls/truncations (`0.8` mean actions, **`127.5 s` mean wall**!).
   - An action-only cap (`≤6` actions) saves only `22.3` non-public wall minutes because pre-public stalls burn time inside Turn 1. A **30–45 s interruptible time cap** saves **110.6–127.3 wall minutes** (`98.9–115.4` GPU minutes) while retaining `78–86/95` true accepts.
   - **Observable PPHF separation:** A true accepts had median `13.5 s` wall, `31` code lines (`751 B`), `3` actions, `0` repairs, `8/95` truncations; A PPHF had median `63.0 s` wall, `73` code lines (`2,267 B`), `11/18` truncations.
5. **Task-Grouped 5-Fold CV of Deployable Classifiers (No IDs, Difficulty Labels, or Hidden Metadata):**
   - Upfront statement logistic router (predicting A hidden failure): ROC AUC `0.766` overall, `0.725` judge-clean (`68.8%` precision, `42.3%` recall at `0.50`).
   - Post-pass combined statement+trajectory PPHF classifier: ROC AUC `0.860` overall, dropping sharply to **`0.634` judge-clean** (only `13` judge-clean PPHF positives across correlated task clusters; fragile). Simple frozen trajectory rules (`R` and `30 s` cascade) outperformed the trained statement router on cost, accuracy, and latency.

## 2. Frozen-B Action-2 Reconstructability & Cached Pricing Audit (Phase 0)

To verify Opus's methodological conditions for `P` (`H-R` + guarded early stop) and its free `B-Guard` ablation on Monday:

1. **Archive reconstructability:** The guard fired on 160/180 historical B cells and 39/39 pilot B cells. All 199 firings had an action-2 digest identical to the final submission and hidden-scored code digest (193 passes, six candidate failures). Of 172 historical action-2 checks, two differed from the final submission and both exceeded the 1,024-token Turn-1 cutoff. Both earlier files were recovered from Turn-1 heredocs.
2. **Undiscounted vs Project Cached-Input Pricing (`$0.10/M` cached, `95%` discount):**

| Historical Replay Mix | Pricing Model | Frozen `B` | `B-Guard` (vs B) | `R` (vs B) | `P` (vs B / vs `B-Guard`) |
|---|---|---:|---:|---:|---:|
| 20E / 20M / 20H | Undiscounted | `$0.01188` | `$0.00974` (`-18.0%`) | `$0.00971` (`-18.3%`) | `$0.00824` (`-30.6%` / `-15.4%`) |
| 20E / 20M / 20H | Project cached | `$0.01028` | `$0.00886` (`-13.8%`) | `$0.00812` (`-20.9%`) | `$0.00736` (`-28.4%` / `-16.9%`) |
| **4E / 8M / 8H (Monday)** | **Undiscounted** | **`$0.01322`** | **`$0.01098` (`-16.9%`)** | **`$0.01154` (`-12.7%`)** | **`$0.00982` (`-25.7%` / `-10.6%`)** |
| **4E / 8M / 8H (Monday)** | **Project cached** | **`$0.01129`** | **`$0.00993` (`-12.1%`)** | **`$0.00965` (`-14.6%`)** | **`$0.00876` (`-22.4%` / `-11.7%`)** |

Notably, under realistic cached-input pricing, pure collaboration **`R` beats `B-Guard`** (`-14.6%` vs `-12.1%`) because Turn-3 history re-reads on hard tasks are heavily cached whereas local acceptance eliminates uncached cold Turn-1/Turn-2 tokens completely.
