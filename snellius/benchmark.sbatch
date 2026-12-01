#!/bin/bash
# Timing run: compile time, single-run time, time per perturbation run when 17 run side by side, and an estimate of
# snellius/paper.sbatch. Also prints the spont spike count (Mac reference: 26973; x86 may differ, -ffast-math).
#   sbatch snellius/benchmark.sbatch            (from the repo root, after `source snellius/env.sh` once)
#SBATCH -J csn_benchmark
#SBATCH --account gisr137631
#SBATCH --partition genoa
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 48
#SBATCH --time 00:45:00
#SBATCH --output %x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source snellius/env.sh
export EXPERIMENT_PATH=$PWD/runs/benchmark_$SLURM_JOB_ID
rm -rf standalone_build standalone_build_sweep # Time a full compile

log_s() { date -d "$(grep -m1 "$2" "$1/info.log" | cut -c1-19)" +%s; } # Seconds of the first log line matching $2
latest() { ls -td "$EXPERIMENT_PATH"/run_* | head -1; }

t0=$(date +%s)
python3 simulate.py t_sim=3500 experiment_type=spont
t1=$(date +%s); R=$(latest)
compile=$(( $(log_s "$R" 'Finished building') - $(log_s "$R" 'Building') ))
echo "spont 3.5 s: wall $((t1 - t0)) s, of which compile $compile s; $(grep -o 'Total spikes: [0-9]*' "$R/info.log")"

python3 perturbation_matrix.py experiment_type=bench_matrix 'sweep.states=[spont]' sweep.workers=17
R=$(latest)
wave=$(( $(date -d "$(grep 'Done:' "$R/info.log" | tail -1 | cut -c1-19)" +%s) - $(log_s "$R" 'Finished building') ))
sim_s=$(python3 -c "print((1000 + 2*5000 + 1000)/1000)") # Default (professor) protocol length
echo "Perturbation runs (${sim_s} s simulated, 17 in parallel): $wave s per run"

# paper.sbatch runs per protocol: 8 states x 17 + 4 amp sweeps x 14 x 17 + 4 states x 8 perts x 17 = 1632. Estimate is rough:
# a full 192-core node shares memory bandwidth among more runs than this 17-run test.
python3 - "$wave" <<'PY'
import math, sys
per_run, cores, runs = float(sys.argv[1]), 192, 8*17 + 4*14*17 + 4*8*17
for name, length in (('professor', 12.), ('paper', 6.5)):
    t = math.ceil(runs/cores) * per_run * length/12.
    print(f'{name} protocol: {runs} runs, ~{t/60:.0f} min on one {cores}-core genoa node (+ ~1 min codegen per sweep)')
PY
