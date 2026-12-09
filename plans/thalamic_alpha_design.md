# Design: a spiking thalamic module for an alpha-like rhythm in the Moreni column

Written 2026-12-09, for review. Nothing here is implemented yet. Every claim the design rests on has an ID (C1, C2,
…) in the claims register (section 4), with its source, page and how it was checked. Choices that come from no
source are marked **[call]** and collected in section 10. Zotero keys are in square brackets.

## 1. Question and what counts as success

The professor's route to alpha is a thalamo-cortical loop. The Robinson–Rennie–Wright model was rejected because it
is a neural field: its spatial scale does not match a single spiking column. So we need a **spiking thalamic module
at the column's scale** (populations of point neurons, no space), connected to the existing 17-population column.
From RRW we keep only what does not depend on space: its loop (cortex → relay and reticular nucleus → cortex) and its
loop delay t₀ (C15). Its field equations stay out.

The target is the rhythm the column's own species shows. The column is mouse V1, and mouse V1 has a **3–5 Hz
alpha-like rhythm** that needs both V1 and the visual thalamus and comes with low-threshold Ca²⁺ bursts in thalamic
cells (C1). Human-like 10 Hz is not required.

There are two candidate mechanisms, run as two arms (section 3): **A**, the corticothalamic delay loop of RRW with
its published delay t₀ = 80 ms (C15), and **B**, a loop paced by T-current rebound bursts (C1, C3).

**Success** = a peak in 2–15 Hz in the synchrony spectrum of the thalamic relay cells and of L4E or L6E that:

1. disappears when the loop is cut (no L6 → thalamus), as the rhythm disappears in mice when V1 or thalamus is
   silenced (C1). Both arms;
2. arm B: disappears when the T-type Ca²⁺ current is removed (g_T = 0), since the bursts carry it (C1).
   Arm A: disappears when the loop delay is shortened from t₀ to the column's 2 ms, since the delay carries it (C15);
3. gets weaker in the "eyes-open" condition. Arm B: under feedforward (retinal) drive, since in mice the rhythm
   appears when depolarizing drive is withdrawn (C1). Arm A: with lower corticothalamic gain (`ct_gain` < 1), which
   is how RRW produces alpha blocking (C15); retinal drive is tested too.

The two arms predict different things, which is the point of running both: A should sit near RRW's 9.5 Hz (human
alpha, C15), B near the time scale of T-current recovery (mouse 3–5 Hz?, section 5.7).

Once such a peak exists, it becomes a spectral readout for the AD lesions (`plans/AD_PV_lesion_plan.md`): does PV→E
weakening shift its frequency or power?

**Non-goals:** sleep spindles and slow waves, GABA_B, the h-current, short-term plasticity, high-threshold bursting
(HTC) cells, spatial structure, an exact 10 Hz human alpha.

**Anti-goals** (would make the work fail even if a peak appears):
- any change to the healthy column: with the thalamus switched off, `make spont` must still give 26973 spikes;
- putting the rhythm in by hand (rhythmic input);
- tuning a delay until the peak lands on a wanted frequency. Delays come from sources: t₀ = 80 ms (and the 85 ms
  of Bastiaens' eyes-closed code) for arm A (C15), the measured latency range (C2) for arm B.

## 2. Why we build our own module

- Shimoura et al. (Potjans–Diesmann group) built exactly this kind of model (V1 column + spiking LGN), but it exists
  only as conference abstracts, a poster (C11) and a 2021 PhD thesis [3H4KBDFB, no PDF in Zotero]; no code is public.
- Potjans & Diesmann 2014 has no thalamic model: its "thalamus" is 902 fixed-rate Poisson cells, feedforward only,
  silent in spontaneous activity (C7). Its wiring numbers are still useful (section 5.4).
- Destexhe 2009 has a small spiking TC + RE network with published parameters (C6), but its cells are AdEx and its
  cortex is a generic E/I network.

So we assemble the module from published pieces: the IFB neuron (C3), Destexhe's thalamic wiring (C6), Potjans &
Diesmann's thalamocortical probabilities (C7) and the cell-type targets from Ji et al. (C8).

## 3. Approaches considered

| | Mechanism | For | Against |
|---|---|---|---|
| **A. RRW delay loop** (arm A) | Non-bursting thalamic cells (IFB with g_T = 0, i.e. integrate-and-fire, C3). The loop delay sets the period: RRW's t₀ = 80 ms, split as RRW does, t₀/2 = 40 ms cortex → thalamus and 40 ms thalamus → cortex (C15) | The corticothalamic theory exactly as Bastiaens et al. parametrize it, with a published delay and no fitting; RRW gives a 9.5 Hz peak with it (C15). Costs nothing extra: same module as B with g_T = 0 | t₀ is a human EEG value for a ~10 Hz rhythm; the mouse rhythm is 3–5 Hz and comes with bursts (C1). RRW's t₀ lumps "conduction delay through thalamic nuclei and projections" (C15), not axons alone; 40 ms one way is inside the measured corticogeniculate range (1.6–49 ms, C2) but at its slow end, and the register has no source for a 40 ms thalamus → cortex latency. Shimoura's loop-only version gave a low-frequency peak "for which the mechanism is so far unclear" (C11) |
| **B. Bursting loop, IFB cells** (arm B) | TC and TRN cells are integrate-and-fire-or-burst: LIF + one T-current variable. Rebound bursts after TRN inhibition, closed through L6 | The model's T-current is the one measured in C1; TC and TRN share one equation set and differ in one parameter (C3); LIF-like, so close to the column's neurons; one extra variable per cell | Not used before in this exact loop; the frequency has to be found by simulation |
| **C. Bursting loop, AdEx cells** (fallback) | Same loop, rebound from the AdEx adaptation current (Destexhe 2009) | Published thalamic result: 2 TC + 2 RE cells oscillate at ~10–12 Hz with no delays (C6); Shimoura also used AdEx (C11) | Random TC–RE networks of 20–100 cells became aperiodic (C6); the rebound is phenomenological, not an explicit T-current |
| **D. Intracortical control** | Slower GABA on deep SST cells (Jansen–Rit / Mejias 2016 route, `plans/oscillations_reading.md`) | No thalamus needed | Does not answer the professor's question; changes the column itself |

**Choice: A and B as two arms of one module**, compared the way Shimoura et al. compared their two hypotheses (C11).
With g_T = 0 an IFB cell is a classical integrate-and-fire cell (C3), so arm A is the same code as B with g_T = 0
and RRW's delays. A third condition, B with RRW's delays, tests both mechanisms together, as Shimoura et al.
combined their loop with L5 bursting cells (C11). C is the fallback if B does not oscillate. D stays a possible comparison for the report.

## 4. Claims register

"Checked" says how I verified the claim: **PDF** = read in the paper itself (page given); **abstract** = abstract or
search summary only, to check against the full text.

| ID | Claim used in the design | Source | Where | Checked |
|---|---|---|---|---|
| C1 | Mouse V1 shows a 3–5 Hz alpha-like rhythm, highly synchronized between V1 and visual thalamus. Blocking V1 or the visual thalamus (muscimol) abolishes it. It comes with rhythmic low-threshold Ca²⁺ spike (LTS) bursts in thalamic neurons. Proposed cycle: withdrawal of depolarizing drive → hyperpolarization of thalamic cells removes LTS inactivation → rebound burst → drives V1, including thalamus-projecting L5/6 cells → LTS inactivates → hyperpolarization again. The rhythm typically follows the end of movement. | Nestvogel et al. 2021, *Neuron* [SWN3UWZB] | pp. 2, 4, 9–10, 12, 14, 16 | PDF |
| C2 | Corticogeniculate (L6 → LGN) axons have antidromic latencies of 1.6–49 ms (awake rabbit); latency correlates with depth in L6. | Stoelzel et al. 2017, *J Neurosci* 37:6342 | Results | abstract (search summary) |
| C3 | IFB equations: `C dV/dt = −I_L − I_T − I_syn`, `I_T = g_T·m∞·h·(V − V_T)`, `m∞ = H(V − V_h)`; `dh/dt = −h/τ_h⁻` if V ≥ V_h, `(1 − h)/τ_h⁺` if V < V_h; spike at V_θ, reset to V_reset with absolute refractory period t_R. Parameters (Table 1): V_θ −45 mV, V_L −65 mV, C 2 µF/cm², g_L 0.035 mS/cm², V_reset −50 mV, t_R 4 ms, V_h −70 mV (TC-like) or −60 mV (TRN-like), V_T 120 mV, τ_h⁻ 20 ms, τ_h⁺ 100 ms, g_T 0.2 mS/cm². "A subtle change in V_h … converts an IFB TC neuron model into a model that responds like TRN neurons." With g_T = 0 the model behaves as a classical integrate-and-fire neuron. With I_sag (h-current) the IFB cell bursts rhythmically at 0.5–4 Hz (delta). | Smith & Sherman 2002, *J Neurosci* 22:10242 | pp. 1–3, Eqs. 1–2, Table 1 | PDF |
| C4 | The IFB model was fitted to cat LGN relay cells recorded in slices; Smith & Sherman's parameters come from it. | Smith et al. 2000, *J Neurophysiol* 83:588 | — | abstract (journal site refused access) |
| C5 | A single parameter change turns an IFB TC cell into an RE-like cell. | Coombes 2003, *Phys Rev E* | — | abstract |
| C6 | AdEx thalamic cells: C_m 1 µF/cm², g_L 0.05 mS/cm², S = 20,000 µm², E_L −60 mV, V_T −50 mV, Δ 2.5 mV, τ_w 600 ms, refractory 2.5 ms; TC a = 0.04 µS, b = 0; RE b = 0.08 µS(sic) and a = 0.03 nA as printed — the units suggest a = 0.08 µS, b = 0.03 nA. Synapses: conductance-based, E_e 0 mV, E_i −80 mV, exponential decay 5 ms (exc.) and 10 ms (inh.), typical quanta g_e = 6 nS, g_i = 67 nS, no synaptic delays. Thalamus has 10× fewer neurons than cortex (citing Sherman & Guillery 2001); no thalamic interneurons (some rodent nuclei lack them; they are not essential for oscillations). Connection probabilities for 100 TC + 100 RE: TC→RE 2%, RE→TC 8%, RE→RE 8% (2, 8, 8 synapses per neuron), rescaled inversely to size to keep in-degree. PY→TC, PY→RE, TC→PY, TC→IN 2%; ~80% of synapses on TC cells come from cortex. A 2 TC + 2 RE circuit oscillates at ~10 Hz (text) / ~12 Hz (Fig. 2), RE firing every cycle, TC every second cycle, through TC rebound bursts. Random networks of N = 20–100 give aperiodic activity (CV 1.35–1.47, CC 0.016–0.027). Oscillations need g_e > ~4 nS and g_i > ~40 nS. | Destexhe 2009, *J Comput Neurosci* 27:493 (arXiv 0809.0654) | pp. 2–7, Table 1, Figs. 1–5 | PDF |
| C7 | Potjans–Diesmann thalamus: 902 fixed-rate Poisson cells projecting to L4 and L6 only, no feedback; silent in spontaneous activity, +15 Hz for 10 ms for evoked responses. Probabilities thalamus → L4e 0.0983, L4i 0.0619, L6e 0.0512, L6i 0.0196 (0 to L2/3 and L5). Thalamic inputs per neuron: 93 (L4e), 47 (L6e). Spontaneous activity "largely asynchronous, but exhibits fast oscillations with low amplitude"; no power spectrum or alpha reported. | Potjans & Diesmann 2014, *Cereb Cortex* [E2GXA4V8] | p. 6 (Table 3), p. 11 (Table 5, results) | PDF |
| C8 | Thalamic axons innervate E and PV cells in L2/3–L6, most strongly in L4; PV more strongly than E in the same layer. SST and VIP cells: essentially only in L4, and much more weakly. More than half of L1 interneurons are innervated. Main data from mouse A1 slices (optogenetic stimulation of medial geniculate axons); "similar innervation patterns were also observed in the primary visual cortex". | Ji et al. 2016, *Cereb Cortex* 26:2612 (PMC4869808) | abstract | abstract (Europe PMC) |
| C9 | L6 corticothalamic cells excite TC cells monosynaptically and inhibit them through TRN. At low CT firing rates the net effect is suppression; higher-frequency activity switches it to enhancement, through short-term plasticity. | Crandall et al. 2015, *Neuron* | abstract | abstract |
| C10 | In a feedforward-only thalamus → cortex spiking model, thalamic alpha does not entrain cortex; corticothalamic feedback is needed to sustain alpha-range oscillations. | Saponati et al. 2021, *Brain Topogr* | abstract | abstract |
| C11 | Shimoura et al.: 902 TC + 301 thalamic inhibitory cells, all AdEx, current-based synapses; L4 and L6 receive thalamic input, L6 projects back; TC → L4 connections doubled. Loop alone: "prominent low-frequency peak for which the mechanism is so far unclear"; loop + L5 bursting cells moves the peak towards alpha, depending on the thalamocortical and corticothalamic delays. | Shimoura, Roque, Diesmann & van Albada, CNS 2019 poster P204 | whole poster | PDF |
| C12 | L6 → first-order thalamus (e.g. LGN) is a modulator input; L5 → higher-order thalamus (e.g. pulvinar/LP) is a driver. | Sherman & Guillery (book / reviews) | — | **not read**; from `plans/oscillations_reading.md` |
| C13 | Column time scales: one synaptic delay of 2 ms, AMPA 2 ms, GABA 5 ms, NMDA decay 80 ms. Spontaneous rates (5 s protocol): L4E 1.10, L6E 0.96 Hz; FF state: L4E 17.7, L4PV 11.1, L6E 3.3 Hz. | `network_parameters.py`; `runs/run_20261201_223726_healthy_5s_protocol/metrics/baseline_rates.csv` | — | code / run output |
| C14 | Human alpha is strongest in supragranular layers and cortex leads pulvinar, which argues against a pure thalamic pacemaker in humans. | Halgren et al. 2019, *PNAS* | abstract | abstract (caveat for the report) |
| C15 | RRW (as used by Bastiaens et al.): t₀ is the "corticothalamic loop delay (Loop distance/Axonal velocity = conduction delay through thalamic nuclei and projections)", **80 ms**. It enters as t₀/2 on cortex → relay and cortex → reticular input and t₀/2 on relay → cortex input. Dendritic response rates α = 83.33 s⁻¹, β = 769.23 s⁻¹. With these parameters RRW's main frequency is 9.5 Hz (empirical ≈ 10). Eyes-open (alpha blocking) in RRW = lower cortico-thalamocortical and intrathalamic gains plus higher cortical gains and dendritic rates, "not by a direct input per se". The intrathalamic loop mainly modulates alpha amplitude, little the frequency. Their code uses t0 = 80e-3 s (`code/Generate_time_series_power_spectra.py`) and 85e-3 s (`code/Eyes_closed_eyes_open.py`). | Bastiaens et al. 2025, *PLoS CB* [J4AUTDTS]; S9 Appendix; GitHub GriffithsLab/Bastiaens2025_AlphaModels | main text p. 13 (definition), p. 14 (Eqs. 11–13, Fig. 7), p. 17 (Table 1), p. 18 (EO), p. 24; S9 Appendix p. 5 (parameter table, Eqs. 30–34) | PDF + S9 PDF + code |

## 5. Design

### 5.1 Populations

Two new populations, a first-order nucleus (LGN-like):

| Population | Cells | Neuron | Source |
|---|---|---|---|
| `TC` (thalamocortical relay) | 250 | IFB, V_h = −70 mV | size: C6 (thalamus = 1/10 of cortex, equal TC and RE numbers); model: C3 |
| `TRN` (thalamic reticular) | 250 | IFB, V_h = −60 mV | same |

`N_tot = 5000` in the column, so the thalamus has 500 cells. No thalamic interneurons (C6). No higher-order nucleus and
no L5 → thalamus projection: L5 drives higher-order thalamus, not LGN (C12). **[call]** all L6E cells act as
corticothalamic cells; in reality only a subset of L6 pyramids project to the thalamus.

### 5.2 Neuron model

IFB (C3), written for Brian2:

```
dv/dt = (-g_L*(v - V_L) - g_T*h*int(v >= V_h)*(v - V_T) - I_syn)/C : volt (unless refractory)
dh/dt = int(v >= V_h)*(-h/tau_h_minus) + int(v < V_h)*(1 - h)/tau_h_plus : 1
I_syn = 1*nS*(s_e*(v - E_e) + ct_gain*s_ct*(v - E_e) + s_i*(v - E_i)) : amp
ds_e/dt = -s_e/tau_e : 1      # retina and TC -> TRN
ds_ct/dt = -s_ct/tau_e : 1    # L6E -> thalamus, kept apart so the loop can be cut at run time
ds_i/dt = -s_i/tau_i : 1      # TRN -> TC and TRN -> TRN
g_T : siemens                 # set per run (run_args): g_T = 0 gives arm A's non-bursting cells
ct_gain : 1 (shared)          # set per run: 0 cuts the loop
threshold: v > V_theta     reset: v = V_reset     refractory: 4 ms
```

The `h` equation keeps running during the refractory period, as in C3.

Parameters per cm² (C3) converted with a membrane area of 2×10⁻⁴ cm² (= Destexhe's S = 20,000 µm², C6) **[call]**:

| Parameter | IFB value (C3) | Converted |
|---|---|---|
| C | 2 µF/cm² | 400 pF |
| g_L | 0.035 mS/cm² | 7 nS (τ_m = 57 ms) |
| g_T | 0.2 mS/cm² | 40 nS |
| V_L, V_θ, V_reset | −65, −45, −50 mV | same |
| V_T | 120 mV | same |
| V_h | −70 (TC), −60 (TRN) mV | same |
| τ_h⁻, τ_h⁺ | 20, 100 ms | same |
| t_R | 4 ms | same |

What V_h does (C3): a TC cell rests at −65 mV, above V_h = −70 mV, so its T-current is inactivated at rest. It bursts
only after being held below −70 mV long enough for `h` to recover (time constant 100 ms). A TRN cell rests below
V_h = −60 mV, so its T-current is available at rest and it bursts on depolarization. No I_sag: with it the IFB cell
bursts on its own at 0.5–4 Hz (C3), an intrinsic pacemaker this design must not have.

### 5.3 Synapses onto thalamic cells

Destexhe's thalamic synapses (C6): conductance-based, E_e = 0 mV, E_i = −80 mV, decay τ_e = 5 ms, τ_i = 10 ms, no
NMDA, no GABA_B. **[call]** these thalamic receptors are used instead of the column's AMPA 2 ms / GABA 5 ms, because
they are the values with which Destexhe's thalamic circuit oscillated. Weights are conductance quanta in nS, as in the
column (`s += w`, current `1 nS · s · (v − E)`).

### 5.4 New connections

K = mean number of inputs per target cell. For connections into the thalamus the weight is a fixed quantum (C6).
For TC → cortex the weight follows the column's Eq. 11 (`w = G·strength/(N_source·p)`), so these synapses behave
like every other input of the column.

| Connection | p | K | Receptor | Starting weight | Delay | Source |
|---|---|---|---|---|---|---|
| retina → TC | one-to-one Poisson | 1 | s_e | **[call]** calibrated (E2) | — | **[call]**; Smith & Sherman drive their IFB cell with Poisson EPSPs (C3) |
| TC → TRN | 0.008 | 2 | s_e | 6 nS | 0 | C6 (K = 2; p rescaled to 250 cells) |
| TRN → TC | 0.032 | 8 | s_i | 67 nS | 0 | C6 (K = 8) |
| TRN → TRN | 0.032 | 8 | s_i | 67 nS | 0 | C6 (K = 8) |
| L6E → TC | 0.02 | ~25 | s_ct | 6 nS | d_CT | p and quantum C6; delay: arm A t₀/2 = 40 ms (C15), arm B swept in C2's range |
| L6E → TRN | 0.02 | ~25 | s_ct | 6 nS | d_CT | same |
| TC → L4E | 0.0983 | ~25 | column AMPA (`s_ampa`) | strength calibrated (E3) | d_TC | p: C7; target: C8; delay: arm A t₀/2 = 40 ms (C15), arm B 2 ms **[call]** |
| TC → L4PV | 0.0619 | ~15 | column AMPA | calibrated, ≥ L4E's (C8) | d_TC | p: C7 (L4i → PV, C8) |
| TC → L6E | 0.0512 | ~13 | column AMPA | calibrated | d_TC | p: C7 |
| TC → L6PV | 0.0196 | ~5 | column AMPA | calibrated | d_TC | p: C7 (L6i → PV, C8) |

Notes:
- Potjans–Diesmann's inhibitory targets are mapped to PV because thalamic input to PV is strong and to SST/VIP weak
  and L4-only (C8). **[call]** the weaker inputs to SST/VIP, to L2/3 and L5, and to L1 interneurons (C8) are left out,
  as in Potjans–Diesmann.
- **[call]** TC → cortex and L6 → thalamus are AMPA only. The column splits its own E sources 0.8 AMPA / 0.2 NMDA;
  adding NMDA from TC would need a new summed NMDA variable in `eqs_neuron`, which is a later option.
- Delays. Arm A splits t₀ = 80 ms as RRW does: 40 ms on every cortex → thalamus and every thalamus → cortex
  connection (C15); 85 ms (42.5 + 42.5) is a second setting, as in Bastiaens' eyes-closed code. RRW puts no delay
  inside the thalamus, and neither do we: intrathalamic delays 0, as in Destexhe (C6). **[call]** arm B: TC → cortex
  2 ms (the column's single delay, C13); L6 → thalamus swept.
- With K ≈ 25 L6E inputs at ~1 Hz (spont, C13), each thalamic cell receives only ~25 CT spikes/s. The loop gain may be
  too low at the starting weight; `ct_gain` scales it at run time.
- No short-term plasticity on CT synapses, although it is what makes CT's net effect switch from suppression to
  enhancement (C9). A later option.

**Calibrated values (E2, E3; 2026-12-09, `runs/thal_cal2` to `runs/thal_cal4`).** Loop cut (`ct_gain = 0`), 6 s runs,
rates after 1 s. Weights are run-time arguments (`thal_sweep.py` runs a grid on one build); only delays rebuild.

| Setting | Arm A (g_T = 0) | Arm B (g_T = 40 nS) |
|---|---|---|
| w_ret | 6 nS (Destexhe's excitatory quantum, unchanged) | 6 nS |
| r_base (thalamic spont) | 70 Hz: TC 4.2 Hz, TRN 0 Hz, L4E 2.3 Hz | 30 Hz: TC 24 Hz, TRN 15 Hz, L4E 12.3 Hz |
| r_state (thalamic FF) | 200 Hz: TC 36 Hz, L4E 18.6 Hz, L4PV 42.8 Hz | 100 Hz: TC 35 Hz, L4E 17.9 Hz, L4PV 41.2 Hz |
| tc_strength | 4 for L4E, L4PV, L6E, L6PV | same |

What the calibration found (to check):
- **Arm B is bistable in thalamic spont.** Silent for r_base ≤ 20 Hz; from 25 Hz on, self-sustained aperiodic rebound
  bursting (TC 24–31 Hz with 75–80% of ISIs < 10 ms, TRN ~15 Hz), almost independent of r_base and of w_trn (40 or
  67 nS). No retinal setting gives the 2–10 Hz [call]. Each TRN burst clamps TC near E_i, and the rebound burst then
  has ~11 spikes (`tests/test_ifb.py`), more than the few spikes of a real LTS burst: worth checking C3's g_T. With
  tc_strength 4, arm B's spont cortex is driven (L4E 12.3 Hz, L6E 14.9 Hz), so its spont–FF contrast is small. No
  stable slow peak in TC or TRN with the loop cut (E2: aperiodic, as C6 predicts at this size).
- **C8 and C13 conflict.** With equal strengths L4PV fires ~2.3× L4E, so L4PV cannot be within ±20% of 11.1 Hz while
  L4E is at 17.7 Hz and TC→PV ≥ TC→E. Kept C8 (equal strengths) and matched L4E only. Weaker PV input (L4PV strength
  0.5–1 with L4E at 4) gives L4PV 13–17 Hz but L4E 29–31 Hz: matching both needs TC→PV < TC→E, against C8.
- **Arm A's TRN is silent in spont:** without the T-current, two ~5 mV TC EPSPs stay below threshold. Its TRN path works
  only through L6E (`ct_gain` > 0).

### 5.5 Inputs and network states

- **Retina:** one Poisson source per TC cell, with rate `r_base + r_state·[t ≥ t_state]`. Both rates are run-time
  arguments, so states change without rebuilding. **[call]** no rhythm in the input (anti-goal).
- **Thalamic spont:** low retinal rate (calibrated, E2). **Thalamic FF:** high retinal rate replaces the 150 pA
  current to L4E/L4PV, calibrated so L4E and L4PV rates match the column's FF state (17.7 and 11.1 Hz, C13).
- **FB states** are unchanged (top-down current into L5 or other layers).
- **TRN** gets no background input: it is driven by TC and L6, as in Destexhe (C6).
- **[call]** the existing states (`spont`, `FF`, …) keep their meaning when the thalamus is off, so the Moreni
  reproduction stays intact. With the thalamus on, the thalamic states are run as `input.state=spont` plus
  `thalamus.r_state`: 0 for thalamic spont, the calibrated value (5.4) for thalamic FF.

### 5.6 What does not change

The 17 cortical populations, their equations, connectivity, weights and background inputs. With `thalamus.enabled:
false` (the default) no thalamic object is created, so the generated program is the same as now and `make spont`
must give 26973 spikes.

With the thalamus on, the cortex is not spike-identical even if all thalamocortical weights are zero: the retinal
Poisson sources draw random numbers from the same generator as the cortical background. Firing rates should still
agree statistically.

### 5.7 Expected mechanism and frequency (hypothesis, not a claim)

TRN inhibition (−80 mV reversal) holds TC cells below −70 mV → `h` recovers with τ_h⁺ = 100 ms → when inhibition
fades, TC cells fire a rebound burst → L4 and L6 are driven → L6E excites TRN (and TC) → TRN inhibits TC again. This
is the cycle of C1. The ≥ ~100 ms recovery plus the burst and the cortical response gives my estimate of **~3–7 Hz**
for arm B. That is reasoning, not a result; Destexhe's AdEx circuit (C6) suggests that faster (~10 Hz) cycles are
also possible.

Arm A: one cycle takes the 80 ms loop delay plus the synaptic and membrane integration around the loop. RRW, with
dendritic decay 1/α = 12 ms and rise 1/β = 1.3 ms, lands at 9.5 Hz (C15). Our spiking loop integrates differently
(column AMPA 2 ms, thalamic synapses 5–10 ms, IFB τ_m = 57 ms), so its frequency is to be measured. My expectation
(reasoning, not a claim): if the excitatory path L6 → TC → L4 dominates, one cycle ≈ one loop delay plus
integration, near RRW's ~10 Hz; if the inhibitory path L6 → TRN → TC dominates, the loop is delayed negative feedback,
which can cycle in about twice the loop delay, near ~6 Hz. If the RRW loop works, it also predicts (C15) that TRN
coupling changes mainly the peak's amplitude, not its frequency.

## 6. Implementation in this codebase

| Where | Change |
|---|---|
| `config/config.yaml` | New block `thalamus:` with `enabled: false`, `ct_delay` and `tc_delay` (ms; arm A: 40 and 40), connection strengths, retinal rates, `g_T`, `ct_gain`. Probabilities and delays are compiled in (rebuild; Brian2 fills the spike queues before it applies `run_args`); weights, `tc_strength`, `g_T`, `ct_gain` and the retinal rates are run-time arguments. `thal_sweep:` lists run-time values for `thal_sweep.py`. |
| `network_parameters.py` | `thal_dict` (sizes, IFB parameters from 5.2, synapse constants from 5.3, the connection table of 5.4); `eqs_dict['eqs_ifb']`. Nothing in the existing dictionaries changes. |
| `network_main.py` | `create()` also calls `__create_thalamus()` when enabled (two IFB `NeuronGroup`s, one retina `NeuronGroup` with threshold `rand() < rate*dt` whose rates are variables). `connect()` also calls `__connect_thalamus(cfg)` (the table of 5.4; TC → cortex uses the existing `s_ampa_post += w` and the Eq. 11 weight). `build()` adds the thalamic objects to the `Network`. `run_with_input()` sets the retinal rates, `g_T` and `ct_gain` in `run_args`. Spike monitors on TC and TRN; `write_data` writes `TC.csv` and `TRN.csv`. |
| `plots.py` | `load_spikes` also reads `TC`/`TRN` when present. A low-frequency detector next to `sync_peak`: band 2–15 Hz, Welch segments of 4096 ms (~0.25 Hz bins), smoothing ~1 Hz, the same peak/contrast logic, run on `sync_spectrum` of TC, TRN, L4E, L6E. `burst_ratio` for TC bursts. |
| `tests/` | `test_ifb.py` (single-cell checks, E0) and a calibration test for the new detector, in the style of `tests/test_sync.py`. |
| `perturbation_matrix.py` | No change needed for the first experiments. Thalamic perturbation matrices are a later step. |

## 7. Verification and experiments

| Step | What | Pass criterion |
|---|---|---|
| E0 | `tests/test_ifb.py`, one cell, Brian2 runtime device | TC-like cell: a depolarizing step from rest gives tonic spikes and no burst. A hyperpolarizing step to below −70 mV for 200 ms, then release, gives a rebound burst (≥ 2 spikes with ISI < 10 ms). With g_T = 0 the same release gives no burst. TRN-like cell: a depolarizing step from rest gives a burst at onset. |
| E1 | Regression | `thalamus.enabled: false`: `make spont` (3500 ms) gives 26973 spikes. |
| E2 | Thalamus open loop (`ct_gain = 0`) | Choose the retinal weight and rates so TC fires a few Hz in thalamic spont. **[call]** No mouse LGN reference rate is in the register yet; add one. Record whether TC/TRN oscillate on their own (C6 predicts aperiodic at this size). |
| E3 | Open loop, thalamic FF | Calibrate TC → cortex strengths so L4E and L4PV rates in `ret_FF` are within ±20% of the column's FF state (C13). |
| E4a | Arm A, RRW loop | g_T = 0. Two builds: t₀ = 80 ms (d_TC = d_CT = 40 ms) and t₀ = 85 ms (42.5 + 42.5) (C15). Per build, run-time sweep of `ct_gain` ∈ {0.5, 1, 2, 4} and the retinal spont rate. Report the peak frequency next to RRW's 9.5 Hz. |
| E4b | Arm B, bursting loop | g_T = 40 nS, d_TC = 2 ms. Rebuild per CT delay d_CT ∈ {2, 10, 20, 40} ms (inside C2's range) × TRN → TC quantum ∈ {40, 67, 100} nS (C6: oscillations need g_i > ~40 nS). Same run-time sweep. |
| E4c | Both mechanisms | g_T = 40 nS with arm A's delays (40 + 40 ms). |
| — | All of E4 | 11 s runs, 1 s warmup, spectra on the last 10 s. |
| E5 | Controls, at every E4 setting with a peak | All arms: peak gone with `ct_gain = 0`. Arm A: peak gone with both delays at 2 ms. Arm B: peak gone with g_T = 0. Eyes-open: peak weaker with `ct_gain` < 1 (RRW's alpha blocking, C15) and in `ret_FF` (C1). These are the success criteria of section 1. |
| E6 | AD readout | With a working setting: stages 0–10 of Aβ (PV→E), hp-τ (P-cell loss) and both together, scored as in Sanchez-Todo's Fig 9. Design in `plans/AD_PV_lesion_plan.md` §11. |

Rough cost: E4 is 15 builds (~2 min each) and about 250 runs of 11 s; on the Mac with 8 workers, about an hour.

## 8. Simplifications to state in the report

1. No h-current (avoids an intrinsic 0.5–4 Hz pacemaker, C3).
2. No GABA_B on TRN → TC (needed for sleep spindles and slow rhythms, not modeled here).
3. No short-term plasticity on corticothalamic synapses (C9).
4. No thalamic interneurons (C6); mouse LGN has few.
5. First-order nucleus only; no L5 → higher-order thalamus (C12).
6. Thalamic cell parameters come from cat LGN slices (C4); the column is mouse V1.
7. All L6E cells are treated as corticothalamic.

## 9. Risks

- **The loop may not oscillate.** Destexhe's random TC–RE networks of 20–100 cells were aperiodic (C6). Only the
  simulation shows whether L6 feedback synchronizes 500 cells. Fallback: approach C, or stronger TRN → TC coupling.
- **Weak corticothalamic drive.** L6E fires ~1 Hz in spont (C13), so the loop gain may be low; `ct_gain` is there
  for this.
- **Parameter search can find a peak anywhere.** E4's grid is fixed before running, and all settings are reported,
  not only the ones with a peak.
- **Species mismatch.** Cat LGN cell parameters (C4), cat-based Potjans–Diesmann probabilities (C7), mouse column.
- **t₀ is a human value in a mouse column.** RRW's 80 ms was set for human EEG alpha (C15), over human loop
  distances; it lumps conduction "through thalamic nuclei and projections", not axons alone. Arm A therefore tests
  the RRW mechanism, not a measured mouse delay. 40 ms one way is inside the measured corticogeniculate range (C2),
  but no source in the register supports 40 ms from thalamus to cortex.
- **Theory caveat.** In humans, alpha seems cortical rather than thalamic (C14). A thalamic loop is one hypothesis;
  for mouse 3–5 Hz it is the one the data support (C1).
- **The AD link is a prediction.** Whether a PV→E lesion shifts the peak is exactly what E6 tests.

## 10. Calls I made (to check)

1. Membrane area 2×10⁻⁴ cm² to convert IFB parameters (taken from Destexhe's AdEx cells).
2. Destexhe's synapse kinetics and quanta (5/10 ms, 6/67 nS) for synapses onto thalamic cells.
3. AMPA only for TC → cortex and L6 → thalamus.
4. All L6E cells are corticothalamic.
5. Equal numbers of TC and TRN cells (from Destexhe's 100 + 100).
6. TC → cortex only to L4E, L4PV, L6E, L6PV (Potjans–Diesmann), not to the other cells Ji et al. report.
7. Delays in arm B: TC → cortex 2 ms, L6 → thalamus swept over 2–40 ms. (Arm A's 40 + 40 ms and the intrathalamic
   0 ms come from sources, C15 and C6.)
8. Retinal input as Poisson, rates calibrated; no TRN background.
9. The detector band (2–15 Hz) and thresholds, to be calibrated like `sync_peak`.
10. The frequency expectations of section 5.7 (arm B ~3–7 Hz; arm A ~6 or ~10 Hz).
11. Existing states unchanged; thalamic states get their own names.

## 11. References

- Bastiaens S.P. et al. 2025. A comprehensive investigation of intracortical and corticothalamic models of the alpha
  rhythm. *PLoS Comput Biol*. https://doi.org/10.1371/journal.pcbi.1012926 [J4AUTDTS]. S9 Appendix (full model
  equations and RRW parameter table):
  https://journals.plos.org/ploscompbiol/article/file?type=supplementary&id=10.1371/journal.pcbi.1012926.s009 .
  Code: https://github.com/GriffithsLab/Bastiaens2025_AlphaModels
- Nestvogel D. et al. 2021. Visual thalamocortical mechanisms of waking state-dependent activity and alpha
  oscillations. *Neuron*. [SWN3UWZB]
- Smith G.D., Sherman S.M. 2002. Detectability of excitatory versus inhibitory drive in an integrate-and-fire-or-burst
  thalamocortical relay neuron model. *J Neurosci* 22:10242–10250. https://www.jneurosci.org/content/22/23/10242
- Smith G.D., Cox C.L., Sherman S.M., Rinzel J. 2000. Fourier analysis of sinusoidally driven thalamocortical relay
  neurons and a minimal integrate-and-fire-or-burst model. *J Neurophysiol* 83:588–610.
  https://doi.org/10.1152/jn.2000.83.1.588
- Coombes S. 2003. Dynamics of synaptically coupled integrate-and-fire-or-burst neurons. *Phys Rev E*.
- Destexhe A. 2009. Self-sustained asynchronous irregular states and Up–Down states in thalamic, cortical and
  thalamocortical networks of nonlinear integrate-and-fire neurons. *J Comput Neurosci* 27:493–506.
  https://arxiv.org/abs/0809.0654
- Potjans T.C., Diesmann M. 2014. The cell-type specific cortical microcircuit. *Cereb Cortex* 24:785–806. [E2GXA4V8]
- Ji X.Y., Zingg B., Mesik L., Xiao Z., Zhang L.I., Tao H.W. 2016. Thalamocortical innervation pattern in mouse
  auditory and visual cortex: laminar and cell-type specificity. *Cereb Cortex* 26:2612–2625.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC4869808
- Stoelzel C.R., Bereshpolova Y., Alonso J.M., Swadlow H.A. 2017. Axonal conduction delays, brain state, and
  corticogeniculate communication. *J Neurosci* 37:6342–6358. https://pmc.ncbi.nlm.nih.gov/articles/PMC5490068/
- Crandall S.R., Cruikshank S.J., Connors B.W. 2015. A corticothalamic switch: controlling the thalamus with dynamic
  synapses. *Neuron* 86:768–782.
- Saponati M. et al. 2021. Thalamocortical spectral transmission relies on balanced input strengths. *Brain Topogr*.
- Shimoura R.O., Roque A.C., Diesmann M., van Albada S.J. 2019. Visual alpha generators in a spiking thalamocortical
  microcircuit model. CNS 2019 poster P204.
  https://ocns.memberclicks.net/assets/CNS_Meetings/CNS2019/Posters/P204.pdf
- Shimoura R.O. 2021. Computational study of thalamocortical interactions: simulating oscillatory activity. PhD
  thesis, Univ. São Paulo. https://doi.org/10.11606/t.59.2021.tde-06122021-160402 [3H4KBDFB]
- Halgren M. et al. 2019. The generation and propagation of the human alpha rhythm. *PNAS*.
- Sherman S.M., Guillery R.W. *Exploring the Thalamus* (2001) / *Functional Connections of Cortical Areas* (2013).
