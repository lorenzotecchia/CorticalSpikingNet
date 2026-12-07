#!/bin/bash
# experiments/lesion_vs_drive.sh (healthy, PV->E x0.5 and x0.25 vs FF/FB drive) for 3 network realisations, as a job
# array: one task per seed x scale, all at the same time, each building and running on the node-local disk ($TMPDIR;
# the GPFS repo folder made builds ~4x and runs ~6x slower than on a Mac). Each task: 1 build + 28 runs in one wave.
#   sbatch snellius/lesion_seeds.sbatch          (from the repo root, after `source snellius/env.sh` once)
#   sbatch --array=0-5 --export=ALL,SEEDS="58 59" snellius/lesion_seeds.sbatch      (array size = seeds x scales)
# Then, on the login node: python3 plots.py --seeds runs/lesion_vs_drive
#SBATCH -J csn_lesion_seeds
#SBATCH --account gisr137631
#SBATCH --partition genoa
#SBATCH --array 0-8
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 32
#SBATCH --output %x-%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source snellius/env.sh
seeds=(${SEEDS:-55 56 57}) scales=(${SCALES:-1 0.5 0.25})
i=$SLURM_ARRAY_TASK_ID n=${#scales[@]}
(( i < ${#seeds[@]}*n )) || { echo "Task $i: only ${#seeds[@]} seeds x $n scales"; exit 1; }
export BUILD_DIR=${TMPDIR:-/tmp}/csn_build_${SLURM_ARRAY_JOB_ID}_$i
SEEDS=${seeds[i/n]} SCALES=${scales[i%n]} WORKERS=28 PLOT=0 PY=python3 bash experiments/lesion_vs_drive.sh
