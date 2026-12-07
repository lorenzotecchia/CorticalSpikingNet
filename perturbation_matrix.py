"""Perturbation matrices of Moreni et al. (2025): in each network state, give pert_amp to one population at a time
and record how the rate of every population changes. Baseline = last `window` before the perturbation;
response = last `window` of the run, after `settle` ms that let the network reach its new steady state.

The network is compiled once; each simulation reruns the compiled program with different run_args,
several at the same time. Settings: 'sweep' in config/config.yaml. Output: metrics/perturbation_matrix_<condition>.csv
(rows: perturbed population, columns: observed population, values: % rate change) and baseline_rates.csv.
A condition is a state name, or <state>_amp<pA>_pert<pA> when sweep.amps or sweep.pert_amps is set (Figs 3D, 4C,
S13: state input amplitude; S14: perturbation amplitude).
"""
import multiprocessing
import os
import shutil

import hydra
import numpy as np
import pandas as pd
from brian2 import get_device, ms, pA, seed
from omegaconf import DictConfig

import simulate  # Sets up the C++ standalone device and time step
import network_main
from network_parameters import net_dict, neuron_dict, receptors_dict, eqs_dict, input_states
from utils.utils import save_config, create_run_folder, setup_loggers

NET = None # Built network; forked workers inherit it
CFG = None


def run_one(job):
    """ One simulation: rates of all populations before and after the perturbation switches on. """
    cond, state, amp, pert, pert_pop = job
    window = CFG.sweep.window*ms
    t_pert, t_end = CFG.sweep.warmup*ms + window, sweep_time(CFG)
    results = os.path.join('results', f'{cond}_{pert_pop}')
    NET.run_with_input(results, state, pert_pop, 0*ms, t_pert, state_amp=None if amp is None else amp*pA, amp_pops=CFG.sweep.amp_pops,
                       pert_amp=pert*pA)
    before, after = NET.window_rates(t_pert - window, t_pert), NET.window_rates(t_end - window, t_end)
    shutil.rmtree(os.path.join(get_device().project_dir, results)) # Spike files of ~1600 runs would fill the disk
    NET.log.info('Done: %s, perturbation %s', cond, pert_pop)
    return cond, pert_pop, before, after


def sweep_time(cfg):
    """ warmup | baseline window | perturbation on, settle | response window """
    return (cfg.sweep.warmup + 2*cfg.sweep.window + cfg.sweep.settle)*ms


def conditions(cfg):
    """ [(condition name, state, state amplitude pA, perturbation amplitude pA)] """
    named = cfg.sweep.amps is None and cfg.sweep.pert_amps is None
    default_pert = float(net_dict['pert_amp']/pA)
    conds = []
    for state in cfg.sweep.states:
        own = [float(a/pA) for a, _ in input_states[state].values()]
        own_amp = own[0] if own else 0. # The named states give every input population the same amplitude
        for amp in cfg.sweep.amps if cfg.sweep.amps is not None else [None]:
            for pert in cfg.sweep.pert_amps if cfg.sweep.pert_amps is not None else [default_pert]:
                a = own_amp if amp is None else float(amp)
                name = state if named else f'{state}_amp{a:g}_pert{float(pert):g}'
                conds.append((name, state, a if amp is not None else None, float(pert)))
    return conds


@hydra.main(version_base=None, config_path='config', config_name='config.yaml')
def main(cfg: DictConfig):
    global NET, CFG
    CFG = cfg
    seed(cfg.seed) # Network realisation (connectivity, initial values, Poisson input); before create()
    run_dir, _, _, metrics_dir = create_run_folder(os.environ.get('EXPERIMENT_PATH', 'runs'), cfg.experiment_type)
    save_config(cfg, run_dir)
    log = setup_loggers(run_dir)

    NET = network_main.Network_main(net_dict, neuron_dict, receptors_dict, eqs_dict, log)
    NET.create()
    NET.connect(cfg)
    # Own build: simulate.py runs can go on meanwhile. BUILD_DIR: one per concurrent sweep, e.g. node-local disk on Slurm
    NET.build(sweep_time(cfg), os.environ.get('BUILD_DIR', 'standalone_build_sweep'))

    pops = net_dict['populations']
    conds = conditions(cfg)
    pert_pops = cfg.sweep.get('pert_pops') or pops # A subset when only the baseline rates are needed
    jobs = [(name, state, amp, pert, pert_pop) for name, state, amp, pert in conds for pert_pop in pert_pops]
    changes = {name: {} for name, *_ in conds}
    baselines = {}
    # fork: workers inherit the built network; one fresh worker per job, so no state carries over between runs.
    # The parent must not write (log, print) while the pool runs: replacement workers are forked from a pool thread,
    # and a fork during a write leaves the child a held stream lock, so its first log line deadlocks.
    with multiprocessing.get_context('fork').Pool(cfg.sweep.workers, maxtasksperchild=1) as pool:
        for cond, pert_pop, before, after in pool.imap_unordered(run_one, jobs):
            changes[cond][pert_pop] = 100*(after - before)/np.where(before > 0, before, np.nan) # NaN if silent before
            baselines[cond] = before # Same seed in every run, so the baseline of a condition is the same in all its runs

    for cond, rows in changes.items():
        pd.DataFrame([rows.get(p, np.full(len(pops), np.nan)) for p in pops], index=pops, columns=pops).round(2).to_csv(
            os.path.join(metrics_dir, f'perturbation_matrix_{cond}.csv'))
    pd.DataFrame(baselines, index=pops).round(3).to_csv(os.path.join(metrics_dir, 'baseline_rates.csv'))
    log.info('Saved perturbation matrices in %s', metrics_dir)


if __name__ == "__main__":
    main()
