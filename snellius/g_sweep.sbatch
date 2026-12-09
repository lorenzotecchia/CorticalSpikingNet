#!/bin/bash
# experiments/g_sweep.sh (gamma control: global coupling G vs rate spectra) as a job array: one task per G x state,
# all at the same time, each building and running on the node-local disk ($TMPDIR; GPFS builds and runs are slow).
# Every task compiles its own build, so the whole sweep takes about one build + one run.
#   sbatch snellius/g_sweep.sbatch               (from the repo root, after `source snellius/env.sh` once)
#   sbatch --array=0-5 --export=ALL,GS="13 14 15" snellius/g_sweep.sbatch      (array size = G values x states)
# Then, on the login node: python3 plots.py --gsweep runs/G_sweep
#SBATCH -J csn_g_sweep
#SBATCH --account gisr137631
#SBATCH --partition genoa
#SBATCH --array 0-15
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 16
#SBATCH --time 01:00:00
#SBATCH --output %x-%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source snellius/env.sh
gs=(${GS:-5 6 7 8 9 10 11 12}) states=(${STATES:-spont FF})
i=$SLURM_ARRAY_TASK_ID n=${#states[@]}
(( i < ${#gs[@]}*n )) || { echo "Task $i: only ${#gs[@]} G values x $n states"; exit 1; }
export BUILD_DIR=${TMPDIR:-/tmp}/csn_build_${SLURM_ARRAY_JOB_ID}_$i
GS=${gs[i/n]} STATES=${states[i%n]} PY=python3 bash experiments/g_sweep.sh
