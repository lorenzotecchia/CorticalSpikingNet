# hp-τ lesion, thalamic alpha module and full AD replication: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Sanchez-Todo's hp-τ lesion (pyramidal cell loss) and a spiking thalamic module (TC + TRN, IFB neurons)
to the Moreni column, then score Aβ, hp-τ and both together against the AD biomarker trajectories.

**Architecture:** Three parts that each work on their own.
- **Part A, hp-τ:** silences a nested random subset of `L23E`/`L5E`/`L6E` cells through `run_args` on `v_th`, on a
  new damage schedule. No rebuild per stage.
- **Part B, thalamus:** adds two IFB `NeuronGroup`s, a Poisson retina and their synapses inside
  `Network_main.connect`, behind `thalamus.enabled` (default off). Alpha detection is a low-frequency twin of the
  existing gamma detector.
- **Part C:** runs the stage sweeps with the thalamus on and reduces them to a Fig 9-style ✓/✗ table.

**Tech Stack:** Python 3.10, Brian2 2.9.0 (`cpp_standalone`), Hydra/OmegaConf, NumPy/SciPy/pandas/matplotlib.

**Spec:** `plans/thalamic_alpha_design.md` (thalamic module, claims C1–C15) and `plans/AD_PV_lesion_plan.md`
(§3.2 hp-τ row, §4 hp-τ curve, §5 step 3, §11 full replication). Read both before starting.

## Global Constraints

- Interpreter: `PY=/opt/homebrew/anaconda3/envs/CorticalSpikingNet/bin/python3`. Tests are plain scripts run as
  `$PY tests/<file>.py`; each prints `ok`. pytest is not installed.
- Defaults leave the model unchanged: `thalamus.enabled: false`, `lesion.tau.final_loss: 0.0`. With them,
  `$PY simulate.py t_sim=3500` must log `Total spikes: 26973`.
- `cpp_standalone`, `build_on_run=False`. Whatever varies per run without recompiling goes through `run_args`;
  compiled-in settings (weights, probabilities, delays) rebuild, ~2 min incremental.
- Brian2's `seed()` seeds the generated code. Lost-cell selection is outside the generated code and uses
  `np.random.default_rng([cfg.seed, population index])`.
- Lesions scale weights `w`, never probabilities `p` (Eq. 11 would compensate).
- Thalamic values exactly as in `plans/thalamic_alpha_design.md` §5.2–5.4: C 400 pF, g_L 7 nS, V_L −65 mV,
  V_θ −45 mV, V_reset −50 mV, refractory 4 ms, V_T 120 mV, V_h −70 mV (TC) / −60 mV (TRN), τ_h⁻ 20 ms,
  τ_h⁺ 100 ms, g_T 40 nS, E_e 0 mV, E_i −80 mV, τ_e 5 ms, τ_i 10 ms, 250 TC + 250 TRN.
  Probabilities: TC→TRN 0.008, TRN→TC 0.032, TRN→TRN 0.032, L6E→TC/TRN 0.02, TC→L4E 0.0983, TC→L4PV 0.0619,
  TC→L6E 0.0512, TC→L6PV 0.0196.
- hp-τ curve: normalised cumulative Gaussian, mean 9.15, SD 1.6, counted from stage > 6. Populations
  `L23E`, `L5E`, `L6E`; `L4E` is spared.
- Run folders `E#_<version>_s<stage>_<state>`, with no underscore inside `<version>` (`plots.stage_curves` parses
  `split('_')[1]`).
- Scripts that run at the same time need different `BUILD_DIR`s.
- Commit only when the user says so. `CLAUDE.md` and `.claude/` are never committed.

## Review Focus

1. **Silent populations.** Stage 10 of hp-τ silences `L23E`/`L5E`/`L6E`, and a thalamic population may never fire.
   Every readout must return NaN/False for them, not raise. Tested in Task 7 (`slow_peak`) and Task 9
   (`ad_signature`).
2. **Code that loops over the 17 cortical populations** (`window_rates`, `firing_rates`, `plot_spikes`, perturbation
   matrices) must still see exactly 17 with the thalamus on. Thalamic monitors live apart. Tested in Task 5
   (perturbation-matrix smoke run).
3. **Old configs** (run folders from before this plan) have no `thalamus` or `lesion.tau` key, and must read as
   "thalamus off, no hp-τ". Tested in Task 1 (`tau=None`) and Task 7 (`alpha_scan` skips them).
4. **The same lost cells in every process.** Forked Pool workers and separate `simulate.py` calls must silence the
   same cells for the same seed and stage. Tested in Task 1 (determinism).
5. **The thalamic FF state must switch on at `input.t_state`.** If the retina's `t_state` is not set through
   `run_args`, FF silently never starts. Tested in Task 5 (TC rate before vs after `t_state`).

---

## Part A — hp-τ pyramidal loss

### Task 1: hp-τ damage schedule and lost-cell selection

**Files:**
- Modify: `network_main.py:13-31` (`abeta_damage`, `lesion_scale`)
- Test: `tests/test_lesion.py`

**Interfaces:**
- Produces:
  - `damage(stage: float, mean: float, sd: float, start: float) -> float` (`abeta_damage` = `damage(stage, 6, 1.5, 2)`,
    values unchanged).
  - `tau_damage(stage: float) -> float` = `damage(stage, 9.15, 1.6, 6)`.
  - `lesion_scale(target, source, lesion)`: a rule may carry `schedule: 'abeta' | 'tau'` (default `'abeta'`).
  - `tau_lost_cells(sizes: dict[str, int], tau: Mapping | None, stage: float, seed: int) -> dict[str, np.ndarray]`:
    a boolean mask per population with at least one lost cell; `{}` when nothing is lost.

- [ ] **Step 1: Write the failing tests** (add to `tests/test_lesion.py`, and call them in `__main__`)

```python
from network_main import tau_damage, tau_lost_cells
from network_parameters import net_dict

SIZES = dict(zip(net_dict['populations'], net_dict['num_neurons']))
TAU = {'pops': ['L23E', 'L5E', 'L6E'], 'final_loss': 1.0}


def test_tau_schedule():
    assert tau_damage(0) == 0 and tau_damage(6) == 0 and tau_damage(10) == 1
    assert abs(tau_damage(7.09) - 0.108) < 0.01 # Sanchez-Todo Fig 8, MCI panel (AD plan section 4)
    assert abs(tau_damage(9.08) - 0.676) < 0.01 # AD panel
    assert all(tau_damage(x) <= tau_damage(x + 0.5) for x in range(10))


def test_rule_on_tau_schedule():
    rule = {'source': 'E', 'target': 'PV', 'layers': ['L5'], 'final_scale': 0, 'schedule': 'tau'}
    assert abs(lesion_scale('L5PV', 'L5E', {'stage': 8, 'rules': [rule]}) - (1 - tau_damage(8))) < 1e-9
    assert lesion_scale('L5PV', 'L5E', {'stage': 6, 'rules': [rule]}) == 1 # No hp-tau damage before stage 6


def test_lost_cells():
    assert tau_lost_cells(SIZES, TAU, 6, 55) == {} # Nothing lost: no run_args, healthy stays spike-identical
    assert tau_lost_cells(SIZES, {**TAU, 'final_loss': 0.0}, 9, 55) == {} # The config default switches it off
    assert tau_lost_cells(SIZES, None, 9, 55) == {} # Old configs have no lesion.tau
    lost9 = tau_lost_cells(SIZES, TAU, 9, 55)
    assert set(lost9) == {'L23E', 'L5E', 'L6E'} # L4E (SS) is spared
    for pop, mask in lost9.items():
        assert mask.dtype == bool and len(mask) == SIZES[pop]
        assert mask.sum() == round(tau_damage(9) * SIZES[pop])
    lost8 = tau_lost_cells(SIZES, TAU, 8, 55)
    assert all((lost8[p] <= lost9[p]).all() for p in lost8) # Nested: lost at stage 8 => lost at stage 9
    again = tau_lost_cells(SIZES, TAU, 9, 55)
    assert all((again[p] == lost9[p]).all() for p in lost9) # Same cells in every process
    assert all(tau_lost_cells(SIZES, TAU, 10, 55)[p].all() for p in lost9) # Stage 10, final_loss 1: all lost
```

- [ ] **Step 2: Run to verify it fails.** `$PY tests/test_lesion.py` → `ImportError: cannot import name 'tau_damage'`.

- [ ] **Step 3: Implement** `damage`, `tau_damage`, the `schedule` key in `lesion_scale`, and `tau_lost_cells` in
  `network_main.py`. `damage` is the body of today's `abeta_damage`, with `mean`, `sd` and `start` as parameters
  (keep the strict `x > start`). `tau_lost_cells` draws one permutation per population with
  `np.random.default_rng([seed, list(sizes).index(pop)])` and loses its first `round(final_loss·tau_damage(stage)·N)`
  cells. That makes the loss nested across stages.

- [ ] **Step 4: Run to verify it passes.** `$PY tests/test_lesion.py` → `ok`. The old `test_damage_schedule` still
  passes, so the Aβ values are unchanged.

- [ ] **Step 5: Commit** `network_main.py tests/test_lesion.py`: "hp-tau damage schedule and nested lost-cell
  selection".

### Task 2: Silence the lost cells in the network

**Files:**
- Modify: `config/config.yaml` (block `lesion:`), `network_main.py` (`connect`, `run_with_input`)

**Interfaces:**
- Consumes: `tau_lost_cells` (Task 1).
- Produces: config `lesion.tau: {pops: [L23E, L5E, L6E], final_loss: 0.0}`; attribute
  `Network_main.lost: dict[str, np.ndarray]`, set in `connect(cfg)`.

- [ ] **Step 1: Add the config block** under `lesion:` with a one-line comment: hp-τ cell loss (AD plan §3.2, §4),
  fraction at stage 10, 0 = off, run-time (no rebuild).
- [ ] **Step 2: Implement.** In `connect(cfg)`, set `self.lost = tau_lost_cells(sizes, cfg.lesion.get('tau'),
  cfg.lesion.stage, cfg.seed)` and log the count lost per population. In `run_with_input`, for each population in
  `self.lost`, pass a per-neuron `v_th` array through `run_args`: the population's `neuron_dict['V_th']` value
  everywhere, `+100 mV` on the lost cells.
- [ ] **Step 3: Regression.** `$PY simulate.py t_sim=3500 experiment_type=regress` → `Total spikes: 26973`.
- [ ] **Step 4: Lost cells are silent.** Run `$PY simulate.py t_sim=2000 experiment_type=taucheck lesion.stage=9
  lesion.tau.final_loss=1`, then:

  ```
  $PY -c "import glob, plots, network_main as nm; from network_parameters import net_dict as d; r = sorted(glob.glob('runs/run_*_taucheck'))[-1]; s = plots.load_spikes(r); L = nm.tau_lost_cells(dict(zip(d['populations'], d['num_neurons'])), {'pops': ['L23E', 'L5E', 'L6E'], 'final_loss': 1}, 9, 55); print({p: (sum(len(s[p][i]) for i in m.nonzero()[0]), int(m.sum())) for p, m in L.items()})"
  ```

  Expected: `(0, n)` for each of `L23E`, `L5E`, `L6E` (0 spikes from n lost cells). This also closes the AD plan's
  open check on `run_args` with a per-neuron `v_th`.
- [ ] **Step 5: Commit** `config/config.yaml network_main.py`: "hp-tau: silence lost pyramidal cells via run_args".

### Task 3: hp-τ stage experiment (AD plan E2)

**Files:**
- Create: `experiments/e2_tau_stage_curve.sh`
- Modify: `plots.py` (`stage_curves` title only)

**Interfaces:**
- Consumes: `lesion.tau.*` (Task 2); a lesion rule with `schedule: tau` (Task 1); `plots.py --stages` (existing).

- [ ] **Step 1: Write the script** in the style of `experiments/e1_stage_curve.sh`. Settings:
  `EXPERIMENT_PATH=runs/E2`, `T=6000`, states `spont FF`, `input.t_state=0`. Runs:
  - `healthy` at stage 0;
  - `tau` at stages 6–10: `lesion.tau.final_loss=1`;
  - `tauSyn` at stages 6–10: four rules `{source:E, target:<E|PV|SST|VIP>, layers:[L23,L5,L6], final_scale:0,
    schedule:tau}` and no cell loss (control: synapse loss instead of cell loss);
  - `AbTau` at stages 4–10: Aβ rule A of E1 plus `lesion.tau.final_loss=1`.
  Each lesion setting rebuilds once; its two states reuse the build.
- [ ] **Step 2: Make the `stage_curves` title neutral:** `f'{state} state: lesion vs disease stage'`.
- [ ] **Step 3: Run.** `PY=$PY bash experiments/e2_tau_stage_curve.sh`, then `$PY plots.py --stages runs/E2`.
  Expected: `runs/E2/stage_metrics.csv` and `stage_curves_{spont,FF}.png`. Every version's line starts from the same
  healthy point, and the `tau` lines are flat up to stage 6.
- [ ] **Step 4: Record the outcome** in the AD plan §6 (E2 row) as a dated note: does the E rate of
  `L23E`/`L5E`/`L6E` fall with stage, and for `AbTau`, does it rise first, then fall (Sanchez-Todo Fig 8)?
- [ ] **Step 5: Commit** `experiments/e2_tau_stage_curve.sh plots.py plans/AD_PV_lesion_plan.md`: "E2: hp-tau
  stage curves".

## Part B — thalamic module

### Task 4: IFB neuron (design E0)

**Files:**
- Modify: `network_parameters.py` (add `thal_dict`, `eqs_dict['eqs_ifb']`), `network_main.py` (add `ifb_group`)
- Test: `tests/test_ifb.py`

**Interfaces:**
- Produces:
  - `thal_dict`: the Global Constraints values, plus `'populations': ['TC', 'TRN']`, `'num_neurons'`, per-population
    `'V_h'` and `'h_0'` (TC 0, TRN 1: the h values at rest), and the probabilities.
  - `eqs_dict['eqs_ifb']`: the equations below.
  - `ifb_group(name: str, n: int) -> NeuronGroup` in `network_main.py`, with `name` ∈ {`'TC'`, `'TRN'`}:
    threshold `v > V_theta`, reset `v = V_reset`, refractory 4 ms, `method='euler'`, constants passed as `namespace`.
    It sets `v = V_L`, `h = h_0`, `V_h`, `g_T = 40 nS`, `ct_gain = 1`.

The equations are fixed by the spec (design §5.2, C3):

```
dv/dt = (-g_L*(v - V_L) - g_T*h*int(v >= V_h)*(v - V_T) - I_syn + I_inj)/C : volt (unless refractory)
dh/dt = int(v >= V_h)*(-h/tau_h_minus) + int(v < V_h)*(1 - h)/tau_h_plus : 1
I_syn = nS*(s_e*(v - E_e) + ct_gain*s_ct*(v - E_e) + s_i*(v - E_i)) : amp
ds_e/dt = -s_e/tau_e : 1
ds_ct/dt = -s_ct/tau_e : 1
ds_i/dt = -s_i/tau_i : 1
g_T : siemens (shared)
ct_gain : 1 (shared)
V_h : volt (shared, constant)
I_inj : amp
```

- [ ] **Step 1: Write the failing tests.** `tests/test_ifb.py` uses Brian2's default runtime device. The helper
  `spikes(name, protocol, g_T=40*nS)` builds one `ifb_group(name, 1)` and runs `protocol`, a list of (start ms,
  amplitude pA), segment by segment: consecutive entries give the segments, and the last entry only marks the end
  time. For each segment it sets `I_inj`, then runs until the next start. It returns the spike times in ms
  (a NumPy array).

```python
def test_tc_tonic_without_burst(): # From rest h = 0: plain integrate-and-fire firing
    t = spikes('TC', [(0, 0), (100, 200), (600, 0)])
    assert len(t) >= 5 and np.diff(t).min() > 10


def test_tc_rebound_burst(): # 300 ms at about -80 mV recovers h; release gives a burst (V crosses -70 ~60 ms later)
    t = spikes('TC', [(0, -105), (300, 0), (600, 0)])
    assert not (t < 300).any()
    b = t[(t >= 300) & (t < 450)]
    assert len(b) >= 2 and np.diff(b).min() < 10


def test_tc_no_rebound_without_t_current():
    assert len(spikes('TC', [(0, -105), (300, 0), (600, 0)], g_T=0*nS)) == 0


def test_trn_burst_on_depolarization(): # TRN rests below V_h = -60 mV; 100 pA stays below tonic threshold
    t = spikes('TRN', [(0, 0), (500, 100), (1000, 0)])
    b = t[(t >= 500) & (t < 600)]
    assert len(b) >= 2 and np.diff(b).min() < 10
    assert not ((t >= 700) & (t < 1000)).any() # h inactivated: one burst, then silence
```

- [ ] **Step 2: Run to verify it fails.** `$PY tests/test_ifb.py` → `ImportError: cannot import name 'ifb_group'`.
- [ ] **Step 3: Implement** `thal_dict`, `eqs_dict['eqs_ifb']` and `ifb_group` as specified.
- [ ] **Step 4: Run to verify it passes.** `$PY tests/test_ifb.py` → `ok`. If a window misses by a few ms, check the
  protocol arithmetic in the test comments (τ_m = 57 ms) before touching any parameter: the parameters are fixed by
  the spec.
- [ ] **Step 5: Commit** `network_parameters.py network_main.py tests/test_ifb.py`: "IFB thalamic neuron
  (Smith & Sherman 2002) with single-cell tests".

### Task 5: Thalamus inside the network (open loop: retina, TC, TRN)

**Files:**
- Modify: `config/config.yaml` (new block `thalamus:`), `network_main.py` (`__init__`, `connect`, `build`,
  `run_with_input`, `firing_rates`, `write_data`)

**Interfaces:**
- Consumes: `ifb_group`, `thal_dict` (Task 4).
- Produces:
  - Config `thalamus:`
    - `enabled: false`;
    - compiled in: `tc_delay: 2` and `ct_delay: 10` (ms), `w_trn: 67`, `w_ct: 6`, `w_ret: 6` (nS),
      `tc_strength: {L4E: 1.0, L4PV: 1.0, L6E: 1.0, L6PV: 1.0}`;
    - run-time: `g_T: 40` (nS), `ct_gain: 1`, `r_base: 20`, `r_state: 0` (Hz).
  - Attributes: `Network_main.thal_groups: dict[str, NeuronGroup]`, `thal_mon: dict[str, SpikeMonitor]`,
    `thal_objects: list` (every thalamic object, `[]` when disabled), `thal_cfg` (the `thalamus` block, or None).
  - Output files `spike_times/TC.csv`, `spike_times/TRN.csv`, in the format of the cortical ones.

- [ ] **Step 1: Implement.**
  - In `__init__`: `self.thal_objects = []` and `self.thal_cfg = None`.
  - In `connect(cfg)`, when `cfg.get('thalamus', {}).get('enabled')`, call `__add_thalamus(cfg)`. It builds:
    - `TC` and `TRN` with `ifb_group`;
    - the retina: a `NeuronGroup` of N_TC cells with shared `r_base`, `r_state` (Hz) and `t_state` (second), and
      threshold `rand() < (r_base + r_state*int(t >= t_state))*dt`. It connects one-to-one to `TC` with
      `on_pre='s_e_post += w'`, `w = w_ret`;
    - TC→TRN (`s_e`, 6 nS), TRN→TC and TRN→TRN (`s_i`, `w_trn`; TRN→TRN with `i != j`), delay 0, probabilities
      from `thal_dict`;
    - the spike monitors.
  - `build()` adds `self.thal_objects` to the `Network`.
  - `run_with_input` sets, when `thal_cfg` is set: the retina's `r_base`, `r_state` and `t_state` (the same value as
    the cortex's), and `g_T` and `ct_gain` of both groups.
  - `firing_rates` also logs TC and TRN; `write_data` also writes their CSVs.
  - The 17-population lists (`self.pops`, `self.spike_mon`) do not change.
- [ ] **Step 2: Regression.** With `thalamus.enabled: false`, `$PY simulate.py t_sim=3500 experiment_type=regress`
  → `Total spikes: 26973`.
- [ ] **Step 3: Open-loop run.** `$PY simulate.py t_sim=3000 experiment_type=thalopen thalamus.enabled=true
  input.state=spont input.t_state=1500 thalamus.r_state=40`. Expected:
  - `spike_times/TC.csv` and `TRN.csv` exist;
  - the TC rate in 1500–3000 ms is above that in 0–1500 ms (Review Focus 5);
  - the cortical rates are within ±10% of the healthy reference (`runs/run_20261201_223726_healthy_5s_protocol/metrics/baseline_rates.csv`,
    spont column) for every population above 1 Hz, since nothing connects the thalamus to the cortex yet.
- [ ] **Step 4: 17 populations stay 17** (Review Focus 2). `$PY perturbation_matrix.py experiment_type=thalsmoke
  thalamus.enabled=true 'sweep.states=[spont]' 'sweep.pert_pops=[L1VIP]' 'sweep.pert_amps=[0]' sweep.warmup=200
  sweep.window=500 sweep.settle=0 sweep.workers=1` → `metrics/baseline_rates.csv` has 17 rows.
- [ ] **Step 5: Commit** `config/config.yaml network_main.py`: "Thalamic module: retina, TC, TRN behind
  thalamus.enabled".

### Task 6: Close the loop and calibrate (design E2, E3)

**Files:**
- Modify: `network_main.py` (`__add_thalamus`), `config/config.yaml` (calibrated defaults),
  `plans/thalamic_alpha_design.md` (§5.4: record the calibrated values)

**Interfaces:**
- Consumes: Task 5's objects and config.
- Produces:
  - TC→`L4E`/`L4PV`/`L6E`/`L6PV` synapses: `w : 1`, `on_pre='s_ampa_post += w'`,
    `w = global_g·tc_strength[pop]/(N_TC·p)` (Eq. 11, AMPA only), delay `tc_delay`.
  - L6E→TC and L6E→TRN synapses: `on_pre='s_ct_post += w'`, `w = w_ct`, p 0.02, delay `ct_delay`.

- [ ] **Step 1: Implement** the two connection sets in `__add_thalamus`. The thalamic source never goes through
  `lesion_scale`: its regex only knows cortical names.
- [ ] **Step 2: Calibrate the retina** (thalamic spont: `ct_gain=0`, `input.state=spont`, `t_sim=6000`). Adjust
  `w_ret` (rebuilds) and `r_base` (run-time) until the TC mean rate after a 1 s warmup is 2–10 Hz. This range is a
  [call] in the design; no source yet.
- [ ] **Step 3: Calibrate thalamic FF** (`ct_gain=0`, `thalamus.r_state` > 0 from `t_state=0`). Adjust `r_state`,
  then `tc_strength` (rebuilds; keep L4PV ≥ L4E per C8) until `L4E` and `L4PV` are within ±20% of the column's FF
  rates, 17.7 and 11.1 Hz (C13).
- [ ] **Step 4: Record** the calibrated values as config defaults and in the design §5.4 table, with the date. In
  the design §5.5, replace the example state names (`ret_spont`, `ret_FF`) with how they are run: `input.state=spont`
  plus `thalamus.r_state` (0 for thalamic spont, the calibrated value for thalamic FF).
  Regression again: `thalamus.enabled: false` → `Total spikes: 26973`.
- [ ] **Step 5: Commit** `network_main.py config/config.yaml plans/thalamic_alpha_design.md`: "Thalamocortical loop
  and calibration".

### Task 7: Low-frequency synchrony detector and thalamic readouts

**Files:**
- Modify: `plots.py` (`SIZES`, `load_spikes`, `rate_psd`, `sync_spectrum`; new `slow_peak`, `alpha_scan`, CLI
  `--alpha`)
- Test: `tests/test_slow_sync.py`

**Interfaces:**
- Consumes: `thal_dict` (Task 4); spike CSVs (Task 5).
- Produces:
  - `THAL_POPS = ['TC', 'TRN']`; `SIZES` includes them.
  - `load_spikes(run_dir)` also returns `TC`/`TRN` when their CSVs exist.
  - `rate_psd(spikes, pop, t0, t1, nperseg=1024)` and `sync_spectrum(..., nperseg=1024)`: the defaults keep
    `--gsweep` identical.
  - `slow_peak(f, sync) -> (peak, f_peak, contrast, found)`: band 2–15 Hz, smoothing over 3 bins, `found = peak > 2
    and contrast > 2`, with `(nan, nan, nan, False)` for a silent population.
  - `alpha_scan(exp_dir: str, warmup: float) -> pd.DataFrame`. It reads each `run_*` with the thalamus enabled (and
    skips the others), takes `sync_spectrum(..., nperseg=2048)` of `TC`, `TRN`, `L4E`, `L6E`, and writes
    `alpha_peaks.csv` with the columns `g_T, ct_gain, tc_delay, ct_delay, w_trn, r_base, r_state, state, pop, peak,
    f_peak, contrast, found, burst` and `alpha_sync.png` (spectra, 0–20 Hz). `burst` is the existing `burst_ratio`
    (ISIs < 10 ms): arm B should show TC bursts, arm A should not.
  - CLI: `$PY plots.py --alpha <exp_dir> [warmup_ms]`.

- [ ] **Step 1: Write the failing tests** in the style of `tests/test_sync.py`: N = `SIZES['L4E']`, T = 10000 ms,
  `t_ms = np.arange(0, T, 1.)`.
  - `detect(spikes)` is `test_sync`'s helper, with `slow_peak` and `nperseg=2048`.
  - `shared_rate(p)` is `test_sync`'s helper: every cell fires in 1 ms bin k with probability `p[k]`.

```python
def test_independent_cells_give_no_slow_peak(): # 5 Hz Poisson, each cell on its own
    found, peak, _, _ = detect({i: np.sort(rng.uniform(0, T, rng.poisson(5 * T / 1000))) for i in range(N)})
    assert not found and peak < 2


def test_shared_5hz_rhythm_is_found(): # Every cell's rate modulated 15% at 5 Hz, in phase
    found, _, f, _ = detect(shared_rate(0.005 * (1 + 0.15 * np.sin(2 * np.pi * 5 * t_ms / 1000))))
    assert found and abs(f - 5) < 0.5


def test_shared_broadband_input_is_not_a_rhythm(): # Common white noise, no frequency: synchronous but flat
    found, _, _, contrast = detect(shared_rate(0.005 * (1 + 0.15 * rng.standard_normal(len(t_ms)))))
    assert not found and contrast < 2


def test_silent_population(): # Review Focus 1
    silent = {'L4E': {i: np.array([]) for i in range(N)}}
    assert slow_peak(*sync_spectrum(silent, 'L4E', 0., T, nperseg=2048))[3] is False


def test_alpha_scan_skips_runs_without_thalamus(): # Review Focus 3: old run folders
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'run_old'))
    with open(os.path.join(d, 'run_old', 'config.yaml'), 'w') as f:
        yaml.safe_dump({'t_sim': 1000, 'input': {'state': 'spont'}}, f) # No thalamus key, no spikes
    assert len(alpha_scan(d, 0.)) == 0
```

- [ ] **Step 2: Run to verify it fails.** `$PY tests/test_slow_sync.py` → `ImportError: cannot import name
  'slow_peak'`.
- [ ] **Step 3: Implement** the interfaces above. `alpha_scan` reads the settings from each run's `config.yaml`
  (`cfg.get('thalamus', {})`, Review Focus 3), not from the folder name.
- [ ] **Step 4: Run to verify it passes.** `$PY tests/test_slow_sync.py` → `ok`, and `$PY tests/test_sync.py` →
  `ok` (gamma detector unchanged). If the 5 Hz test misses, recalibrate the smoothing or thresholds the way the
  `sync_peak` docstring documents, and write the calibration into `slow_peak`'s docstring.
- [ ] **Step 5: Commit** `plots.py tests/test_slow_sync.py`: "Slow synchrony detector and --alpha scan".

### Task 8: Alpha experiments (design E4a–c, E5)

**Files:**
- Create: `experiments/alpha_loop.sh`
- Modify: `plans/thalamic_alpha_design.md` (new §12 Results)

**Interfaces:**
- Consumes: config keys of Tasks 5–6; `plots.py --alpha` (Task 7).

- [ ] **Step 1: Write the script.** `EXPERIMENT_PATH=runs/alpha`, `thalamus.enabled=true`, `t_sim=11000`,
  `input.state=spont`, `input.t_state=0`, its own `BUILD_DIR`. Compiled settings go in the outer loops, run-time ones
  in the inner loops.
  - **E4a, arm A:** `g_T=0`; `(tc_delay, ct_delay)` ∈ {(40, 40), (42.5, 42.5)}.
  - **E4b, arm B:** `g_T=40`, `tc_delay=2`; `ct_delay` ∈ {2, 10, 20, 40} × `w_trn` ∈ {40, 67, 100}.
  - **E4c, both:** `g_T=40`, (40, 40).
  - Inner loops for every build: `ct_gain` ∈ {0, 0.5, 1, 2, 4} (0 is the loop-cut control) and `r_base` ∈ {the
    calibrated value, ×0.5}.
  - **E5 controls**, for every build: arm A with (2, 2) ms delays; `g_T=0` for each arm B build; thalamic FF
    (`r_state` from Task 6).
- [ ] **Step 2: Run** (about 1 h on the Mac): `PY=$PY bash experiments/alpha_loop.sh`, then
  `$PY plots.py --alpha runs/alpha`. Expected: `alpha_peaks.csv` with one row per run × population.
- [ ] **Step 3: Score the success criteria** of design §1 per arm from `alpha_peaks.csv`. A setting passes when
  `found` holds for TC and for L4E or L6E, and fails in each of its controls: loop cut (`ct_gain=0`), arm A at 2 ms,
  arm B at `g_T=0`, and eyes-open (`ct_gain` < 1, thalamic FF).
- [ ] **Step 4: Write design §12 Results:** per arm, pass/fail, peak frequency (arm A next to RRW's 9.5 Hz), the
  chosen working setting for Part C, and the full grid, including settings without a peak.
- [ ] **Step 5: Commit** `experiments/alpha_loop.sh plans/thalamic_alpha_design.md`: "Alpha loop experiments and
  results".

## Part C — full AD replication

### Task 9: Biomarker trajectories and the Fig 9 table (AD plan §11)

**Files:**
- Create: `experiments/e7_ad_biomarkers.sh`
- Modify: `plots.py` (new `ad_signature`, `biomarkers`, CLI `--biomarkers`)
- Test: `tests/test_biomarkers.py`

**Interfaces:**
- Consumes: Part A config; Task 8's working thalamic setting; `slow_peak`, `sync_spectrum`, `rate_psd`,
  `neuron_rates` (existing).
- Produces:
  - `ad_signature(values: dict[float, float], kind: str) -> bool`, with `kind` ∈ {`'decrease'`, `'biphasic'`}.
    - `'decrease'`: `values[9] < values[0] - 0.5` (the α peak frequency in Hz, about one frequency bin).
    - `'biphasic'`: `max(values[s] for s in 4..8) >= 1.1·values[0]` and `values[9] < values[0]`.
    - Any NaN among the stages used gives False. These thresholds are [call]s, stated in the docstring.
  - `biomarkers(exp_dir: str, warmup: float) -> pd.DataFrame` writes:
    - `biomarkers.csv` (version, stage, α frequency and power from `slow_peak` on `L4E`, γ power = 30–60 Hz
      `rate_psd` power of `L23E`, mean rate of `L23E`/`L5E`/`L6E`);
    - `biomarker_curves.png`;
    - `biomarker_table.png` (✓/✗ per version × biomarker, Sanchez-Todo Fig 9 layout).
  - CLI: `$PY plots.py --biomarkers <exp_dir> [warmup_ms]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_decrease():
    assert ad_signature({0: 5.0, 9: 4.0}, 'decrease')
    assert not ad_signature({0: 5.0, 9: 4.8}, 'decrease') # Within one bin: no slowing


def test_biphasic():
    rise_fall = {0: 1.0, 4: 1.0, 5: 1.3, 6: 1.2, 7: 0.9, 8: 0.7, 9: 0.4}
    assert ad_signature(rise_fall, 'biphasic')
    assert not ad_signature({**rise_fall, 5: 1.05, 6: 1.0}, 'biphasic') # No rise: monotone decline
    assert not ad_signature({**rise_fall, 9: 1.2}, 'biphasic') # No fall: keeps rising (Fig 9, Abeta's firing rate)


def test_nan_is_not_a_signature(): # Review Focus 1: stage 9 without a peak
    assert not ad_signature({0: 5.0, 9: float('nan')}, 'decrease')
```

- [ ] **Step 2: Run to verify it fails.** `$PY tests/test_biomarkers.py` → `ImportError`.
- [ ] **Step 3: Implement** `ad_signature`, `biomarkers` and the CLI as specified.
- [ ] **Step 4: Run to verify it passes.** `$PY tests/test_biomarkers.py` → `ok`.
- [ ] **Step 5: Write the experiment script.** `EXPERIMENT_PATH=runs/E7`, the thalamus at Task 8's working setting,
  state `spont`, `t_sim=11000`, stages {0, 4, 5, 6, 7, 8, 9, 10}. Versions:
  - `Ab`: Aβ, the E1 version named in the AD plan;
  - `tau`: `lesion.tau.final_loss=1`;
  - `AbTau`: both;
  - `tauSyn`: the synapse-loss control from Task 3.
- [ ] **Step 6: Run and score.** `PY=$PY bash experiments/e7_ad_biomarkers.sh`, then
  `$PY plots.py --biomarkers runs/E7`. Expected: the three outputs. Copy the ✓/✗ table into the AD plan §11 next to
  Sanchez-Todo's Fig 9 row, with the caveats listed there (thalamic vs intracortical α; γ needs a G with gamma).
- [ ] **Step 7: Commit** `experiments/e7_ad_biomarkers.sh plots.py tests/test_biomarkers.py
  plans/AD_PV_lesion_plan.md`: "Full AD replication: biomarker table".

## Decisions still open (not blocking Tasks 1–8)

- **The G for the γ biomarker.** At G = 5 the column has no γ; the G sweep (`runs/g_sweep`) shows FF γ from
  G ≈ 11. Task 9 runs at the config's `global_g` until this is decided.
- **The Aβ version for `Ab`/`AbTau`.** It comes from E1's result (AD plan §3.3); default A, the literal analogue.
