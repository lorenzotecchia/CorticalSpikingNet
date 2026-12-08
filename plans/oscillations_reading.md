# Oscillations: reading list (gamma control, then alpha)

Written 2026-12-08 after the professor meeting (`new.md`). Gamma: sweep G (`experiments/g_sweep.sh`,
`plots.py --gsweep`). Alpha: the professor's route is a thalamo-cortical loop; the design waits for this reading.

## Points to carry

- Sanchez-Todo et al. 2026: alpha in the LaNMM is **intracortical**: Jansen–Rit loop (P1–SST–SS, slow SST
  inhibition, deep layers), ~10 Hz. Gamma is the PING loop (P2–PV, superficial). A thalamic loop is an addition to
  their model, not a copy of it. Say so in the report.
- The column's time scales: one 2 ms delay, AMPA 2 ms, GABA 5 ms (all interneurons), NMDA decay 80 ms. Nothing gives
  a ~100 ms period, so no intrinsic alpha is expected. "NADA time scale" in the notes is probably NMDA: check.
- Moreni p. 22: G = 5 was chosen to stay below over-synchronization, so a gamma bump is expected above 5.
- The column is mouse V1. Mouse V1's alpha-like rhythm is 3–5 Hz (Nestvogel 2021), not 10 Hz.

## Gamma (background for the G sweep)

- Brunel & Hakim 1999, *Neural Comput*; Brunel 2000, *J Comput Neurosci*: stronger coupling in sparse LIF networks
  takes asynchronous irregular activity to synchronous irregular fast oscillations.
- Brunel & Wang 2003, *J Neurophysiol*: what sets the frequency (delays and synaptic time constants).
- Buzsáki & Wang 2012, *Annu Rev Neurosci*: mechanisms of gamma (PING, ING). Tiesinga & Sejnowski 2009, *Neuron*.
- Bos, Diesmann & Helias 2016, *PLoS CB*: which loops of a laminar microcircuit make which spectral peak.
- Moreni, Zou, Pennartz & Mejias 2025, *Front Comput Neurosci* (in Zotero): ~26 Hz gamma in this column with STDP,
  from L4, dependent on L4 PV.
- Mazzoni et al. 2015, *PLoS CB*: an LFP proxy for LIF networks, closer to Sanchez-Todo's dipole than rates.

## Alpha: thalamo-cortical loop

1. Bastiaens et al. 2025, *PLoS CB*, "A comprehensive investigation of intracortical and corticothalamic models of
   the alpha rhythm". Compares Jansen–Rit, Moran–David–Friston, Robinson–Rennie–Wright and Liley–Wright.
   **Read first.**
2. Hughes & Crunelli 2005, *Neuroscientist*: thalamic alpha from high-threshold bursting TC cells with gap junctions.
   Less depolarisation gives theta (pathological slowing).
3. Lopes da Silva et al. 1974, *Kybernetik*: the classic TC + RE alpha model.
4. Robinson, Rennie & Wright 1997/2001, *Phys Rev E*: corticothalamic mean field. Alpha comes from the loop delay
   (~80 ms).
5. Vijayan & Kopell 2012, *PNAS*; Li et al. 2017, *PLoS CB*: conductance-based thalamic alpha (TC, HTC, RE).
6. Lőrincz et al. 2009, *Neuron*: LGN interneurons frame relay output at alpha.
7. Nestvogel et al. 2021, *Neuron*: mouse V1 3–5 Hz rhythm needs both V1 and the visual thalamus; T-type Ca spikes in
   TC cells.
8. Halgren et al. 2019, *PNAS*: human alpha is supragranular and cortex leads pulvinar. Counts against a pure thalamic
   pacemaker.
9. Sherman & Guillery, driver/modulator: L6 → LGN (first-order, modulator), L5 → pulvinar (higher-order, driver).
   In the column: L6E → TC/RE, TC → L4E/L4PV.
10. Smith et al. 2000, *J Neurophysiol*: integrate-and-fire-or-burst neuron for LGN TC cells (LIF + T-current).

## Alpha in AD, and the laminar view

- Bhattacharya, Coyle & Maguire 2011, *Neural Netw*: thalamo-cortico-thalamic neural mass model of AD alpha slowing.
- Li et al. 2020, *PLoS ONE*: in that model, synapse loss turns the thalamic limit cycle into a fixed point.
- van Kerkoerle et al. 2014, *PNAS*: gamma travels feedforward in superficial layers, alpha travels feedback in deep
  layers (monkey V1).
- Mejias et al. 2016, *Sci Adv* (Mejias co-authored Moreni): alpha from slow time constants in deep layers. This is
  the intracortical alternative.
