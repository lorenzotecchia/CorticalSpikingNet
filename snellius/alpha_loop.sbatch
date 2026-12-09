#!/bin/bash
# experiments/alpha_loop.sh (thalamic alpha loop, design E4a-c and E5) as a job array: one task per delay pair (the only
# compiled-in thalamic settings), all at the same time, each building and running on the node-local disk ($TMPDIR).
# A task runs 15-90 simulations of 11 s with thal_sweep.py, one per core.
#   jid=$(sbatch --parsable snellius/alpha_loop.sbatch)     (from the repo root, after `source snellius/env.sh` once)
# Then the analysis (~400 runs, too heavy for the login node), after every task succeeded:
#   sbatch --dependency=afterok:$jid -J csn_alpha_plots -A gisr137631 -p genoa -c 16 -t 01:00:00 -o %x-%j.out \
#     --wrap 'source snellius/env.sh && python3 plots.py --alpha runs/alpha'
# -> runs/alpha/alpha_peaks.csv and alpha_sync.png; copy those back, the run folders are ~1 GB in total.
#SBATCH -J csn_alpha
#SBATCH --account gisr137631
#SBATCH --partition genoa
#SBATCH --array 0-5
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 32
#SBATCH --time 01:00:00
#SBATCH --output %x-%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source snellius/env.sh
pairs=(40:40 42.5:42.5 2:2 2:10 2:20 2:40)
i=$SLURM_ARRAY_TASK_ID
export BUILD_DIR=${TMPDIR:-/tmp}/csn_build_${SLURM_ARRAY_JOB_ID}_$i
PAIRS=${pairs[i]} WORKERS=$SLURM_CPUS_PER_TASK PY=python3 bash experiments/alpha_loop.sh
