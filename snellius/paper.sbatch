#!/bin/bash
# All paper figures the model makes, for the 5000-neuron column, on one genoa node:
#   single runs: rasters/rates (Figs 1B-D, 2A-B, 5A, 6A, S5, S6)
#   perturbation matrices of 8 states (Figs 3A-C, 4A-B, 5B, 6B-D, S7, S8, S11, S12)
#   amplitude sweeps: FF (Fig 3D, S9A-B), FB (Fig 4C, S9C-D), FF with FB=150 / FB with FF=150 (S13), perturbation (S14)
# for each protocol in PROTOCOLS ("paper": warmup 500, 3 s windows; "prof": config default), then plots.py per run.
#   sbatch snellius/paper.sbatch                         (from the repo root, after `source snellius/env.sh` once)
#   sbatch --export=ALL,PROTOCOLS=paper snellius/paper.sbatch
#SBATCH -J csn_paper
#SBATCH --account gisr137631
#SBATCH --partition genoa
#SBATCH --nodes 1
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 192
#SBATCH --exclusive
#SBATCH --time 03:00:00
#SBATCH --output %x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source snellius/env.sh
# shortcut: builds are compiled with -march=native; after switching partition (genoa <-> rome) run `make clean-build`
START=$(mktemp); trap 'rm -f "$START"' EXIT
W=$SLURM_CPUS_PER_TASK
AMPS='[0,10,20,30,40,50,75,100,150,200,250,300,350,400]' # pA; the paper says 14 values in 0-400 without listing them
PERTS='[-40,-30,-20,-10,10,20,30,40]' # pA (S14)

make spont ff fb ff-fb fb-states T=3500 PY=python3

for proto in ${PROTOCOLS:-paper prof}; do
    case $proto in
        paper) P=(sweep.warmup=500 sweep.window=3000 sweep.settle=0) ;;
        prof) P=() ;;
        *) echo "Unknown protocol $proto"; exit 1 ;;
    esac
    m() { python3 perturbation_matrix.py "experiment_type=${proto}_$1" "sweep.workers=$W" "${P[@]}" "${@:2}"; }
    m states 'sweep.states=[spont,FF,FB,FF_FB,FB23,FB23_5,FB6,FB23_5_6]'
    m fig3D_ff_amp 'sweep.states=[FF]' "sweep.amps=$AMPS"
    m fig4C_fb_amp 'sweep.states=[FB]' "sweep.amps=$AMPS"
    m S13A_ff_amp_fb150 'sweep.states=[FF_FB]' "sweep.amps=$AMPS" 'sweep.amp_pops=[L4E,L4PV]'
    m S13C_fb_amp_ff150 'sweep.states=[FF_FB]' "sweep.amps=$AMPS" 'sweep.amp_pops=[L5E,L5PV]'
    m S14_pert_amp 'sweep.states=[spont,FF,FB,FF_FB]' "sweep.pert_amps=$PERTS"
done

find "$EXPERIMENT_PATH" -maxdepth 1 -name 'run_*' -newer "$START" | sort | while read -r run; do
    python3 plots.py "$run"
done
echo "Done. Figures in $EXPERIMENT_PATH/run_*/figures"
