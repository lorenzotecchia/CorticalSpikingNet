#!/bin/bash
# Gamma control: sweep the global coupling G (Eq. 11) and look for the first spectral bump (professor, 2026-12-08).
# Each G rebuilds once (~2 min); both states reuse that build.
# Run from the repo root:  PY=<python> bash experiments/g_sweep.sh      (GS="5 8" T=3000 for a quick check)
# On Snellius, all G x states at once: sbatch snellius/g_sweep.sbatch
# Then:                    python plots.py --gsweep runs/G_sweep [warmup_ms]
set -e
PY=${PY:-python3}
T=${T:-10000} # ms; long enough for ~1 Hz Welch resolution after the warmup
GS=${GS:-5 6 7 8 9 10 11 12}
export EXPERIMENT_PATH=${EXPERIMENT_PATH:-runs}/G_sweep

for g in $GS; do
  for state in ${STATES:-spont FF}; do
    $PY simulate.py t_sim=$T experiment_type=G_g${g}_$state global_g=$g input.state=$state input.t_state=0
  done
done
