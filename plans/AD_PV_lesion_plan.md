# Plan: transfer the Sanchez-Todo AD lesion model onto the Moreni V1 column

Written 2026-11-29 from the PDFs in the Zotero library (keys in brackets; pages are PDF pages). Nothing here is
implemented yet. The steps marked **check** are assumptions to confirm before relying on them.

## 1. Question

Sanchez-Todo et al. show that in a laminar **neural mass** model, progressively weakening PV→pyramidal inhibition
reproduces the biphasic course of Alzheimer's disease (AD): first hyperexcitability, then slowing and hypoactivity once
pyramidal (tau) damage is added. Moreni et al. show that in a **spiking** V1 column, feedforward (FF) and feedback (FB)
drive make the column robust to small perturbations (Figs 3D, 4C).

The exam question (corrected 2026-12-02) looks at the AD process from the same point of view as Moreni's robustness
result:

> In Moreni Figs 3D/4C, stronger FF or FB input makes the column's spike changes smaller. Treat the AD weakening
> of PV→pyramidal coupling as the perturbation: does stronger FF/FB drive also shrink the effect of the PV→E
> decoupling, the way it shrinks the effect of a 30 pA perturbation?

So the x-axis is FF/FB amplitude, as in 3D/4C, and the "perturbation" is the PV→E lesion instead of a current
injection.

**The experiment for this question** is `experiments/lesion_vs_drive.sh`: the same FF/FB amplitude sweep (0–400 pA),
healthy and with PV→E ×0.5 in all layers. `plots.py --lesion` then counts, at each amplitude, the populations whose
rate changes beyond ±20% (lesioned vs healthy) and shows the mean absolute change in Hz next to it. The stages,
tau, controls and oscillation ideas in sections 4–6 are future work, for the discussion.

The spiking model adds three things the neural mass model cannot give: **which layer's** PV cells matter, a
**robustness-vs-drive** readout, and **spike-level** measures (bursts, CV, per-cell spread) that can be compared with
Papanikolaou's in vivo data.

## 2. Sources and what each one gives

| Source | Used for |
|---|---|
| Sanchez-Todo et al. 2026, *Hum Brain Mapp* [9HZ6EYTW] | The lesion and its stages, parameter ranges (Table 2, p13), healthy values (Table 3, p22), results (Figs 4–9). **Note:** page numbers refer to the bioRxiv preprint (33 pp, attachment `10.1002_hbm.70428.pdf`). The same item also holds the published PDF (19 pp, "Full Text PDF"). The schedule and ranges are the same in both, but in the published version Table 3 (healthy values) is in the online Appendix S1, not in the PDF. |
| de Palma Aristides et al. 2026, *PLoS CB* [TSTZ4Y6B] | Layer placement of the LaNMM populations (p3), bifurcation analysis of the same lesion (Sec 3.3, pp13–14), two-column FF/FB scheme (Sec 3.4, p14) |
| Moreni et al. 2025, *PLoS CB* [6MUV9N3J] | The column; "no strong oscillatory activity" in the spont/FF/FB states (p6, S5/S6 Figs); limitations: point neurons, no plasticity, high FF rates (pp15–16); "PV cells and NMDA receptors … pathology" (p17) |
| Moreni, Zou, Pennartz & Mejias 2025, *Front Comput Neurosci* 19:1568143 [HFDQSR9N] | Same column: no rhythms at baseline; STDP on E→E synapses gives ~26 Hz low-gamma, starting in L4 under strong FF and spreading to other layers (p8); stronger FF makes it faster, FB to L5 suppresses it (pp11–12); silencing PV cells (L4 PV above all) drops its power the most (pp12–14, 17); no alpha. Route to a spectral readout of the PV→E lesion. |
| Papanikolaou et al. 2025, *Neuron* [XY76NYGY] | Experimental target in V1: L5/6 fast-spiking cells fire less, lose excitatory input (NPTX2/GluA4), L5/6 regular-spiking cells burst more, L5 shows prolonged Ca transients |
| Alexandersen et al. 2026, *IEEE RBME* review | Framing: timescale separation justifies one steady-state simulation per stage (Sec IV-C1); neuron→population→whole-brain scales (Fig 4b) |

## 3. Model mapping

### 3.1 Populations

| LaNMM | Layer (de Palma p3) | Moreni column |
|---|---|---|
| P2 (pyramidal, PING/gamma circuit) | superficial | `L23E` |
| PV (fast interneurons) | with P2 | `L23PV` (main analogue); the column also has `L4PV`, `L5PV`, `L6PV` |
| P1 (pyramidal, Jansen–Rit/alpha circuit) | deep | `L5E`, `L6E` |
| SST (slow interneurons) | with P1 | `L5SST`, `L6SST` |
| SS (spiny stellate) | — | `L4E` |
| no equivalent | | all VIP populations, `L1VIP` |

In the LaNMM two-column model (de Palma Sec 3.4), FF runs superficial→superficial and FB runs deep→superficial and
deep. In Moreni, FF is current into L4 E/PV and FB is current into L5 E/PV. The correspondence is loose: say so in the
report rather than claiming the drives are equivalent.

### 3.2 Lesions

The healthy value is the top (or bottom) of each Table 2 range, which matches Table 3. In the Moreni column each lesion
becomes a factor on the weights `w` (`network_main.py:188`), never on `p` (CLAUDE.md: Eq. 11 would compensate).

| Mechanism (Sanchez-Todo) | LaNMM parameter: healthy → most damaged | Factor | Moreni implementation |
|---|---|---|---|
| **Aβ: PV dysfunction (main)** | C_PV→P2 (C₇): 550 → 140 | ×0.255 | `strength[E][PV]`, layers per §3.3 |
| Control: PV self-inhibition | C_PV→PV (C₁₀): 100 → 20 | ×0.2 | `strength[PV][PV]` |
| Control: all PV synapses | A_PV: −30 → −3 mV | ×0.1 | every weight with PV as source |
| Control: PV synapse speed | a_PV: 220 → 100 s⁻¹ (τ 4.5 → 10 ms) | — | **skip**: GABA τ is shared by all inhibitory sources in the column; a per-source τ needs new synapse equations |
| Control: SST dysfunction | C_SST→P1 (C₅): 33.75 → 5 | ×0.148 | `strength[E][SST]` in L5, L6 |
| Control: more excitation | A_exc: 3.25 → 6 mV | ×1.85 | every weight with E as source (**check** for runaway; also try ×1.3) |
| **hp-τ: pyramidal loss (late)** | φ₀ of P1, P2: 2.5 → 0 Hz | fraction lost 0 → 1 | silence a fraction of E cells (§5 step 3); stop at ≤ 50% lost, since a column with no E cells is meaningless |
| New, from Papanikolaou | (not in LaNMM) | ×0.5, ×0.25 | `strength[PV][E]` in L5, L6: excitation **onto** PV |

### 3.3 Which PV cells

The LaNMM has one PV population, so run three versions of the main lesion:

- **A: `L23PV`→`L23E` only.** The literal analogue, since P2 is superficial.
- **B: all four layers.** PV→E within each layer and across layers wherever `strength` is non-zero.
- **C: `L5PV`, `L6PV` only.** The layers Papanikolaou found vulnerable.

## 4. Disease stages

Sanchez-Todo: stage x runs from 0 (healthy) to 10 (severe AD). Aβ oligomers follow a Gaussian with mean 6 and SD 1.5,
starting at x = 2. Damage d(x) is its normalised cumulative sum (p11). Computed with that recipe:

| x | 0–2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| d(x) | 0 | 0.02 | 0.09 | 0.25 | 0.50 | 0.75 | 0.91 | 0.98 | 1 |
| PV→E factor 1 − 0.745·d | 1 | 0.99 | 0.93 | 0.81 | 0.63 | 0.44 | 0.32 | 0.27 | 0.255 |
| C_PV→P2 equivalent | 550 | 542 | 514 | 447 | 344 | 242 | 176 | 148 | 140 |

**Tau** (read off Fig 3b, approximate; the text gives no formula): zero up to x ≈ 6, then rising to its maximum at x = 10.
Use τ(x) = 0 for x ≤ 6 and τ(x) = ((x − 6)/4)² up to 1, and lose a fraction 0.5·τ(x) of E cells.

**Runs:** stages {0, 4, 5, 6, 7, 8, 10} are enough to cover the curve. Stages 0–3 are identical to healthy.

**Why one steady-state run per stage is valid:** the column settles in about a second, while the disease takes months.
The review's timescale-separation argument (Alexandersen, Sec IV-C1) treats the slow variable as a fixed parameter of the
fast system.

## 5. Implementation steps

Each step ends in a check. Steps 1–3 are code; steps 4–5 are readouts.

1. **Weight lesions in the config.** *Done 2026-12-01*: rules use `final_scale` (scale at stage 10) and optional
   `target_layers`; stage 0 regression gives 26973 spikes; rebuild ~130 s; unit test `tests/test_lesion.py`.
   Original sketch:
   ```yaml
   lesion:
     stage: 0            # 0..10; 0 = healthy
     rules: []           # e.g. [{source: PV, target: E, layers: [L23], min_scale: 0.255, schedule: abeta}]
   ```
   In `__connect_neuronal_populations`, multiply `strength` by `1 − (1 − min_scale)·d(stage)` when the source and target
   populations match the rule. `layers` refers to the source layer. Add a `cross_layer` flag only if version B needs it.
   - *Check:* with `stage: 0`, `make spont` at T = 3500 still gives 26973 spikes.
   - *Check:* with one rule at stage 10, the logged PV→E weights are ×0.255.
   - Hydra saves the config in each run folder, so plots can read the stage.
2. **One build per lesion setting.** Weights are compiled into the C++ program, so each stage needs a rebuild (incremental,
   not the full 3 minutes). Stages that run at the same time need different build directories (CLAUDE.md warning).
   Derive the directory name from the stage and rule, e.g. `standalone_build_lesion_s6_pvE_L23`.
   - *Check:* two stages running at once give different, reproducible spike counts.
3. **Cell loss (tau) with no recompiling.** `v_th` is a per-neuron variable (`network_parameters.py:181`), so it can be
   passed in `run_args` like `I_state`. Set `v_th` very high (e.g. +100 mV) for the lost cells. Pick them at random
   with a fixed seed, **not** the first cells, because the first cells are the ones that get the state input
   (`network_main.py:103`). Silent cells still count in population rates as 0 Hz, the spiking analogue of a lower φ₀.
   - *Check:* the lost cells have 0 spikes, and the population rate drops by about the lost fraction at first.
4. **Readouts that already exist** (`plots.py`): `rate_bars`/`rate_boxplot` (rates per population, per-cell spread),
   `cv_bars` (irregularity), `power_spectrum` (E population rates, 1 ms bins), `marked_counts` (marked changes vs input
   amplitude, from the `sweep.amps` matrices).
5. **New readouts**, small functions in `plots.py`:
   - **Burst ratio** for each population: the fraction of spikes with an ISI under 10 ms (Papanikolaou's definition).
   - **Stage curves**: any metric against stage x, one line per lesion version.
   - **Gamma power**: power in 30–60 Hz from `power_spectrum`.
   - *Optional:* synthetic calcium for L5E. Convolve spikes with an exponential kernel (rise ~50 ms, decay ~1 s;
     **check** jRCaMP1b values in Dana et al. 2016), add noise, and count transients > 2 SD and the prolonged ones
     (> 30 s). This needs runs of minutes, not 12 s.

## 6. Experiments

| # | Experiment | Runs | Compare with |
|---|---|---|---|
| E1 | **Reproduce.** Main lesion version A, stages {0,4,5,6,7,8,10}, spont and FF. Rates of all populations. | 7 stages × 2 states, 1 run each | Sanchez-Todo Fig 5: pyramidal rates rise steadily with PV→P2 loss |
| E2 | **Aβ + tau.** E1 plus cell loss. | 7 × 2 | Fig 8: rates rise then fall |
| E3 | **Specificity.** The controls in §3.2 at stages {0,6,10}. | 4 controls × 3 × 2 | Fig 9: only PV→P2 gives the full trajectory. In the column, ask which controls also raise E rates, and in which layers |
| E4 | **Layer.** Versions A, B, C, plus the Papanikolaou E→PV lesion in L5/6. | 4 × 7 × 2 | Papanikolaou: L5/6 FS rates fall, L5/6 RS rates about unchanged, burstiness up |
| E5 | **Robustness vs drive (new result).** Perturbation matrices with `sweep.amps` 0–400 pA, FF and FB, at stages {0,5,6,7,10}, for the best version from E4. | 5 stages × 2 states × ~8 amps × 17 jobs ≈ 1400 runs (Snellius) | Moreni Figs 3D/4C at stage 0 |
| E6 | **Spike level.** Burst ratio, CV, per-cell rate spread, gamma power across stages, from the E1–E4 runs. | none extra | Papanikolaou Figs 1, 5; de Palma Fig 10 |

**Predictions to state before running:**

- **E1:** E rates rise monotonically with stage (disinhibition), at least in the layer that was lesioned.
- **E5, from de Palma (pp13–14):** lower PV→P2 moves bifurcations to **lower** input, and "nodes with lower mean input
  … will be affected first". Expected: the robustness curve (marked changes vs drive) shifts toward higher drive.
  Low-drive states (spont) lose robustness first; strongly driven states stay robust until later stages.
- **E5, possible non-monotonic effect:** de Palma find that gamma activity first expands and then collapses as the
  lesion deepens, so the curve may move one way and then the other.
- **E6:** the column has no strong oscillations when healthy (Moreni p6). A gamma peak that appears at intermediate
  stages would be a result in itself; no peak is also a valid outcome. Don't promise an alpha rhythm: the column has
  no Jansen–Rit loop.

**What would count against the transfer:** E rates in E1 do not rise, or the controls in E3 reproduce the same
trajectory as PV→E. Either is still a reportable finding: "the neural mass result depends on its population structure".

## 7. Confounds and controls

- **Baseline normalisation.** The lesion raises baseline rates, which shrinks % changes by itself. Report absolute Hz
  changes next to %, and add a **rate-matched control**: raise E excitability (lower `v_th` via `run_args`) until rates
  match a lesion stage, then compare the robustness curves (van Nifterick 2022 idea).
- **Runaway.** Flag any stage where E rates exceed ~50 Hz or CV drops below ~0.3 (synchrony). The ×1.85 excitation
  control is the most likely case.
- **Seeds.** The paper uses one network realisation. Use ≥ 3 seeds for the stage curves in E1/E2/E4 (the open "seed
  loop" item in CLAUDE.md).
- **Protocol.** Use the professor's protocol (1 s warmup, 5 s windows, 1 s settle) throughout, and state it.

## 8. Compute

One 12 s run takes about 30 s here (scaled from 500 ms in ~1.2 s; **check**). E1–E4 are a few hundred runs: fine on the
Mac. E5 is about 1400 runs, roughly 1.5 h on 8 workers plus one rebuild per stage, so use Snellius
(`snellius/paper.sbatch` as the template).

## 9. Report structure (exam)

1. Background: PV dysfunction in AD (Papanikolaou, Hijazi, Verret), and the two model scales (neural mass vs spiking;
   Alexandersen Fig 4b).
2. Methods: column, lesion mapping table (§3.2), stage schedule (§4), protocol, readouts.
3. Results: E1/E2 (does the neural mass result transfer?), E3 (specificity), E4 (layer), E5 (robustness vs drive),
   E6 (spike level).
4. Discussion: what the spiking column adds; limitations (point neurons and no dendritic bursts; no oscillations when
   healthy; FF/FB are currents, not a second column; static lesion, no activity–pathology feedback as in de Haan 2012).

## 10. Open checks

- [ ] `run_args` with a per-neuron `v_th` array works in this standalone build, as it does for `I_state`.
- [x] Rebuild time per lesion setting: ~130 s, incremental, in the same build directory (measured with a sweep running
  alongside). Separate directories for parallel stages would each need a full first build: not tested.
- [ ] Wall time per 12 s run. (3.5 s runs: 476 in 31 min on 10 workers, so ~39 s per run per worker.)
- [x] Non-zero PV→E connections (`strength[target][source]`): L23E ← L23PV, L4PV, L6PV; L4E ← L23PV, L4PV, L6PV;
  L5E ← L23PV, L4PV, L5PV, L6PV; L6E ← L5PV, L6PV. L6PV reaches the E cells of every layer, so version C (L5/6 PV)
  also changes inhibition in L2/3 and L4. Strongest E→PV: L6E→L6PV (3.8), L5E→L6PV (2.5).
- [ ] First result: stage 10 of version A changes spont rates very little (L23E 0.30 → 0.36 Hz). L2/3 E is nearly silent
  in spont, so check FF before concluding anything.
- [ ] Sanchez-Todo tau curve: the published text (item 9HZ6EYTW) also gives no formula, only "a sigmoid … peaking later". Check its Fig 3b, or Appendix S1 online.