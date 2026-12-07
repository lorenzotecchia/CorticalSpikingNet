#!/bin/bash
# The exam question (plans/AD_PV_lesion_plan.md, section 1): treat the PV->E weakening as the perturbation and ask
# whether stronger FF/FB drive shrinks its effect, as it shrinks the effect of a 30 pA perturbation (Moreni Figs 3D/4C).
# Same FF/FB amplitude sweep twice, healthy and lesioned; each run gives the rates of every population at each
# amplitude (baseline window only: no perturbation). One rebuild per lesion setting and seed.
# Run from the repo root:  PY=<python> bash experiments/lesion_vs_drive.sh
#   SCALES="0.5 0.25" for more lesions, SEEDS="55 56 57" for more network realisations (runs named ..._seed<s>)
set -e
PY=${PY:-python3}
SCALES=${SCALES:-0.5} # PV->E weight factor in every layer
SEEDS=${SEEDS:-55}
export EXPERIMENT_PATH=${EXPERIMENT_PATH:-runs}/lesion_vs_drive
SWEEP=("sweep.states=[FF,FB]" "sweep.amps=[0,30,60,80,110,140,170,200,230,260,280,310,370,400]"
       "sweep.pert_pops=[L1VIP]" "sweep.pert_amps=[0]" "sweep.workers=${WORKERS:-8}")

for seed in $SEEDS; do
  $PY perturbation_matrix.py experiment_type=healthy_seed$seed seed=$seed "${SWEEP[@]}"
  healthy=$(ls -td $EXPERIMENT_PATH/run_*_healthy_seed$seed | head -1)
  for s in $SCALES; do
    # stage 10 = full damage, so the PV->E weights are exactly x$s
    $PY perturbation_matrix.py experiment_type=PVE_x${s}_seed$seed seed=$seed "${SWEEP[@]}" lesion.stage=10 \
        "lesion.rules=[{source:PV,target:E,final_scale:$s}]"
    $PY plots.py --lesion $healthy $(ls -td $EXPERIMENT_PATH/run_*_PVE_x${s}_seed$seed | head -1)
  done
done
$PY plots.py --seeds $EXPERIMENT_PATH # Summary over seeds and scales
