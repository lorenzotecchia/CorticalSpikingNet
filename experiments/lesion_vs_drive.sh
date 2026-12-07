#!/bin/bash
# The exam question (plans/AD_PV_lesion_plan.md, section 1): treat the PV->E weakening as the perturbation and ask
# whether stronger FF/FB drive shrinks its effect, as it shrinks the effect of a 30 pA perturbation (Moreni Figs 3D/4C).
# Same FF/FB amplitude sweep healthy and lesioned; each run gives the rates of every population at each
# amplitude (baseline window only: no perturbation). One rebuild per lesion setting and seed.
# Run from the repo root:  PY=<python> bash experiments/lesion_vs_drive.sh
#   SCALES: PV->E weight factors in every layer, 1 = healthy (runs ..._healthy_seed<s>, ..._PVE_x<scale>_seed<s>)
#   SEEDS: network realisations. PLOT=0 skips the plots (snellius/lesion_seeds.sbatch runs one seed x scale per task)
set -e
PY=${PY:-python3}
SCALES=${SCALES:-1 0.5}
SEEDS=${SEEDS:-55}
export EXPERIMENT_PATH=${EXPERIMENT_PATH:-runs}/lesion_vs_drive
SWEEP=("sweep.states=[FF,FB]" "sweep.amps=[0,30,60,80,110,140,170,200,230,260,280,310,370,400]"
       "sweep.pert_pops=[L1VIP]" "sweep.pert_amps=[0]" "sweep.workers=${WORKERS:-8}")

for seed in $SEEDS; do
  for s in $SCALES; do
    if [ "$s" = 1 ]; then
      $PY perturbation_matrix.py experiment_type=healthy_seed$seed seed=$seed "${SWEEP[@]}"
    else # stage 10 = full damage, so the PV->E weights are exactly x$s
      $PY perturbation_matrix.py experiment_type=PVE_x${s}_seed$seed seed=$seed "${SWEEP[@]}" lesion.stage=10 \
          "lesion.rules=[{source:PV,target:E,final_scale:$s}]"
    fi
  done
done
if [ "${PLOT:-1}" = 1 ]; then
  $PY plots.py --seeds $EXPERIMENT_PATH # --lesion figure per lesioned run, and the summary over seeds and scales
fi
