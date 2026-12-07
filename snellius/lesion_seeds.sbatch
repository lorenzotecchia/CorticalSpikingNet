#!/bin/bash
# experiments/lesion_vs_drive.sh (PV->E x0.5 and x0.25 vs FF/FB drive) for 3 network realisations, seeds in turn:
# 9 builds (healthy + 2 lesions per seed, ~2-3 min each) and 9 sweeps of 28 runs (2 states x 14 amps), 28 at a time.
#   sbatch snellius/lesion_seeds.sbatch          (from the repo root, after `source snellius/env.sh` once)
#   sbatch --export=ALL,SEEDS="58 59" snellius/lesion_seeds.sbatch
# Results: $EXPERIMENT_PATH/lesion_vs_drive/run_*_{healthy,PVE_x0.5,PVE_x0.25}_seed<s>; figures in the lesioned runs.
#SBATCH -J csn_lesion_seeds
#SBATCH --account gisr137631
#SBATCH --partition genoa
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 32
#SBATCH --time 02:00:00
#SBATCH --output %x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source snellius/env.sh
# shortcut: builds are compiled with -march=native; after switching partition (genoa <-> rome) run `make clean-build`
SEEDS=${SEEDS:-55 56 57} SCALES=${SCALES:-0.5 0.25} WORKERS=28 PY=python3 bash experiments/lesion_vs_drive.sh
