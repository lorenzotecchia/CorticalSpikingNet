#!/bin/bash
# Experiment E1 of plans/AD_PV_lesion_plan.md: firing rates vs disease stage for three PV->E lesion versions,
# in the spontaneous and FF states. Each lesion setting rebuilds once (~2 min); its two states reuse the build.
# Run from the repo root:  PY=<python> bash experiments/e1_stage_curve.sh
# Then:                    python plots.py --stages runs/E1 [warmup_ms]
set -e
PY=${PY:-python3}
T=${T:-6000} # ms; rates are taken after the warmup that plots.py leaves out (state input from t=0)
export EXPERIMENT_PATH=runs/E1

A='{source:PV,target:E,layers:[L23],target_layers:[L23],final_scale:0.255}' # Literal LaNMM analogue (P2 = L2/3)
B='{source:PV,target:E,final_scale:0.255}'                                    # Every PV->E connection
C='{source:PV,target:E,layers:[L5,L6],final_scale:0.255}'                     # Papanikolaou's vulnerable layers

run() { # name stage rule
  for state in spont FF; do
    $PY simulate.py t_sim=$T experiment_type=E1_$1_s$2_$state input.state=$state input.t_state=0 \
        lesion.stage=$2 "lesion.rules=[$3]"
  done
}

run healthy 0 ''
for stage in 4 5 6 7 8 10; do
  run A $stage "$A"
  run B $stage "$B"
  run C $stage "$C"
done
