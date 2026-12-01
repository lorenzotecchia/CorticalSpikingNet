# CorticalSpikingNet
Implementation of a cell-type specific laminar cortical column spiking network model, as presented in [Giulia Moreni, **Rares A. Dorcioman**, et al. (2025). Cell-type-specific firing patterns in a V1 cortical column model depend on feedforward and feedback-driven states. *PLOS Computational Biology*](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1012036).<br>

This repository contains an independent implementation of the model described above, intended to simplify simulation, analysis, and extension. The maintainer of this repository is a co-author of the referenced publication. This is not the official code release associated with the study.

## Installation and Use

Clone the repository:

```bash
git clone https://github.com/Rares-Andrei/CorticalSpikingNet.git
cd CorticalSpikingNet
```
Create conda environment:
```bash
conda env create -f environment.yml
```
Activate conda environment:
```bash
conda activate CorticalSpikingNet
```
Define environment variable (usually the path is a *runs* folder in the model directory):
```bash
export EXPERIMENT_PATH=/path/to/run_folder_where_to_save_outputs
```
Run main simulation:
```
python3 simulate.py t_sim=1000 experiment_type=experiment_name
```
The simulation runs as compiled C++ (Brian2 `cpp_standalone` mode). The first run compiles about 1200 C++ files (a few minutes, kept in `standalone_build/`); later runs only recompile what changed. A 500 ms simulation then takes about 1-2 s. Brian2's OpenMP option is deliberately not used: on this model it made runs about 85x slower.

### Make targets
The usual runs have `make` shortcuts (run `make` to list them). Use them with the conda environment active:
```
make spont                      # spontaneous activity, 3.5 s (Fig 2)
make ff T=2000                  # feedforward input from 700 ms (Fig 1C)
make matrices STATES=spont,FF   # perturbation matrices (Fig 3)
```
Variables: `T` (ms), `NAME` (run folder suffix), `STATE`, `PERT`, `T_PERT`, `STATES`, `WORKERS`, `PY`, `EXPERIMENT_PATH`.

### External input (Iext)
Each run can give the network a state input and a perturbation, as in Moreni et al. (2025). Positive currents excite. They are set in `config/config.yaml` under `input`, and changing them does not recompile anything:
```
python3 simulate.py t_sim=2000 input.state=FF input.t_state=700           # Fig 1C: 150 pA to 25% of E4 and 5% of PV4 from 700 ms
python3 simulate.py t_sim=2000 input.pert=L23E input.t_pert=1000          # 30 pA to all L2/3 E cells from 1000 ms
```
States (`spont`, `FF`, `FB`, `FF_FB`) are defined in `input_states` in `network_parameters.py`.

### Perturbation matrices
```
python3 perturbation_matrix.py experiment_type=matrices
```
For every state in `sweep.states` it perturbs each population in turn and saves, per state, the % change of every population's rate (last `sweep.window` before the perturbation vs the last `sweep.window` of the run). The network is compiled once and the runs reuse it, `sweep.workers` at a time.

Amplitude sweeps need no recompiling. `sweep.amps` replaces the state input amplitude (of `sweep.amp_pops`, default all of the state's populations), and `sweep.pert_amps` replaces the 30 pA perturbation. Matrices are then named `<state>_amp<pA>_pert<pA>`, and `plots.py` counts the changes beyond ±20% (Figs 3D, 4C, S9, S13) or beyond each threshold (S14):
```
python3 perturbation_matrix.py 'sweep.states=[FF]' 'sweep.amps=[0,50,150,400]'                       # Fig 3D
python3 perturbation_matrix.py 'sweep.states=[FF_FB]' 'sweep.amps=[0,150]' 'sweep.amp_pops=[L4E,L4PV]' # S13A
python3 perturbation_matrix.py 'sweep.states=[spont,FF]' 'sweep.pert_amps=[-30,30]'                   # S14
```

### Snellius
Scripts in `snellius/` (account `gisr137631`, partition `genoa`). Run them from the repository root:
```bash
source snellius/env.sh               # once on a login node: newest module stack + venv with brian2 2.9.0 (STACK=2025 to pin)
sbatch snellius/benchmark.sbatch     # quarter node, under 45 min: compile time, time per run, estimate for paper.sbatch
sbatch snellius/paper.sbatch         # one node: every paper figure, paper and professor protocols, then plots.py
sbatch --export=ALL,PROTOCOLS=paper snellius/paper.sbatch   # one protocol only
```
Results go to `runs/` (or `$EXPERIMENT_PATH`), each run with its `figures/`. Copy them back with `rsync -av snellius:<repo>/runs/ runs/`. The C++ is compiled with `-march=native`: after switching partition, run `make clean-build`.

## Structure of the repository:
```text
├── config
│   ├── config.yaml
├── utils
│   ├── utils.py
├── environment.yml
├── Makefile
├── network_main.py
├── network_parameters.py
├── README.md
├── perturbation_matrix.py
├── run_simulations.sh
└── simulate.py
```

### config/config.yaml

Defines the configuration parameters to identify a particular run, such as simulation time, expertiment type etc. The project uses [Hydra](https://hydra.cc/) to manage configurations.

### utils/utils.py

Functions to set up run folder, logger, save config etc.

### network_main.py

File that defines the network class and its specific functions: sets up neural network, creates neuronal populations, connections and prepares simulation.

### network_parameters.py

File to define parameters relevant to the cortical column: number of neurons, fractions of each population, firing thresholds, membrane time constants, neuron equation (leaky integrate-and-fire), synaptic equations, receptor equations (AMPA, GABA, NMDA) etc.

### run_simulations.sh

Bash script to run potential parameter sweeps.

### simulate.py

Defines the time resolution of the simulation, creates run folder, sets up loggers, creates the network object (with its specific neural populations and connections) and runs the simulation according to specifications. Lastly, it saves relevant data in the run folder.

### Results

Results will be saved in the run folder as indicated by the EXPERIMENT_PATH variable (usually called *runs*). It will contain the config file used at run time, the logger outputs and three folders: metrics, raster_plots and spike_times (one CSV per population: neuron index, list of spike times in ms), which can be used to analyze results.

**Note**, the code might take longer to run the first time, however, Brian2 will usually keep information in cache for subsequent runs and shorten the simulation time significantly.

