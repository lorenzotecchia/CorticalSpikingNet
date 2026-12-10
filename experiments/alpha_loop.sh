#!/bin/bash
# Thalamic alpha loop (plans/thalamic_alpha_design.md, E4a-c with the E5 controls). Delays are compiled in, so one build
# per (tc_delay, ct_delay); thal_sweep.py runs the run-time grid on each build. Each arm runs at its own calibrated
# retinal drive (design 5.4): spont (r_state 0) at full and half r_base, and thalamic FF, each at ct_gain 0 (loop cut)
# to 4. Arm A = no T-current (g_T 0), arm B = g_T 40 nS.
# Run from the repo root:  PY=<python> bash experiments/alpha_loop.sh      (~400 runs of 11 s, 6 builds: use Snellius)
# One build only:          PAIRS="2:20" bash experiments/alpha_loop.sh   (tc_delay:ct_delay)
# On Snellius, one build per array task: sbatch snellius/alpha_loop.sbatch
# Arm A only at (2, 20), (2, 40):  sbatch --array=4,5 --time=02:00:00 --export=ALL,ARMS=A snellius/alpha_loop.sbatch
# Then:                    python plots.py --alpha runs/alpha
set -e
set -f # The overrides contain [..]: no filename globbing
PY=${PY:-python3}
export EXPERIMENT_PATH=${EXPERIMENT_PATH:-runs}/alpha
export BUILD_DIR=${BUILD_DIR:-standalone_build_alpha}

arm() { # arm <A|B> <tc_delay> <ct_delay> [more overrides]
  local a=$1 tc=$2 ct=$3; shift 3
  [[ " ${ARMS:-A B} " == *" $a "* ]] || return 0 # ARMS=A: one arm only (rerun of runs that did not finish)
  if [ "$a" = A ]; then g=0; rb=70; ff=200; else g=40; rb=30; ff=100; fi
  for state in spont FF; do
    if [ $state = spont ]; then grid="thal_sweep.r_base=[$rb,$((rb/2))] thal_sweep.r_state=[0]"
    else grid="thal_sweep.r_base=[$rb] thal_sweep.r_state=[$ff]"; fi
    $PY thal_sweep.py experiment_type=${a}${state}_d${tc}-${ct} thalamus.enabled=true t_sim=11000 input.state=spont \
      input.t_state=0 sweep.workers=${WORKERS:-10} thalamus.tc_delay=$tc thalamus.ct_delay=$ct \
      thal_sweep.g_T=[$g] thal_sweep.ct_gain=[0,0.5,1,2,4] $grid "$@"
  done
}

pair() { # pair <tc_delay> <ct_delay>: every arm that runs on this build
  case "$1:$2" in
    # E4a: arm A with RRW's loop delay t0 = 80 ms and Bastiaens' eyes-closed 85 ms, split equally (C15).
    # E4c: arm B's bursting cells with arm A's delays.
    40:40) arm A 40 40; arm B 40 40 ;;
    42.5:42.5) arm A 42.5 42.5 ;;
    # E4b: arm B, CT delay within C2's range x TRN -> TC quantum, with the g_T = 0 control of every setting.
    # The (2, 2) build is also arm A's short-delay control (E5).
    2:2|2:10|2:20|2:40) arm B $1 $2 'thal_sweep.w_trn=[40,67,100]'; arm A $1 $2 'thal_sweep.w_trn=[40,67,100]' ;;
    *) echo "Unknown delay pair $1:$2"; exit 1 ;;
  esac
}
for p in ${PAIRS:-40:40 42.5:42.5 2:2 2:10 2:20 2:40}; do
  pair ${p%:*} ${p#*:}
done
