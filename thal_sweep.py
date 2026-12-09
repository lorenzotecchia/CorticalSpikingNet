"""Thalamic sweeps (plans/thalamic_alpha_design.md, E2-E5): build the network once, then run every combination of the
run-time thalamus settings listed in thal_sweep (config/config.yaml), several at the same time, as perturbation_matrix.py
does. Delays are compiled in: one call per (thalamus.tc_delay, thalamus.ct_delay), see experiments/alpha_loop.sh.

Each run gets its own folder $EXPERIMENT_PATH/run_<experiment_type>_<nnn> with config.yaml (that run's thalamus
settings) and spike_times/, so plots.py --alpha reads it like a simulate.py run.
Example: python thal_sweep.py experiment_type=cal thalamus.enabled=true t_sim=6000 'thal_sweep.r_base=[20,30,40]'
"""
import itertools
import multiprocessing
import os
import shutil

import hydra
from brian2 import get_device, ms, seed
from omegaconf import DictConfig, OmegaConf

import simulate  # Sets up the C++ standalone device and time step
import network_main
from network_parameters import net_dict, neuron_dict, receptors_dict, eqs_dict
from utils.utils import save_config, setup_loggers

NET = None # Built network; forked workers inherit it


def jobs(cfg):
    """ [(run folder, config of that run)], one per combination of the thal_sweep lists (unset keys keep their value) """
    swept = {k: v for k, v in cfg.thal_sweep.items() if v is not None}
    out = []
    for i, values in enumerate(itertools.product(*swept.values())):
        run_cfg = OmegaConf.merge(cfg, {'thalamus': dict(zip(swept, values))})
        run_cfg.experiment_type = f'{cfg.experiment_type}_{i:03d}'
        out.append((os.path.join(os.environ.get('EXPERIMENT_PATH', 'runs'), f'run_{run_cfg.experiment_type}'), run_cfg))
    return out


def run_one(job):
    run_dir, cfg = job
    NET.thal_cfg = cfg.thalamus # run_with_input reads the thalamic settings from here
    results = os.path.join('results', os.path.basename(run_dir))
    NET.run_with_input(results, cfg.input.state, None, cfg.input.t_state*ms)
    os.makedirs(os.path.join(run_dir, 'spike_times'), exist_ok=True)
    NET.write_data(os.path.join(run_dir, 'spike_times'))
    save_config(cfg, run_dir)
    shutil.rmtree(os.path.join(get_device().project_dir, results)) # Raw results of hundreds of runs fill the disk
    return run_dir


@hydra.main(version_base=None, config_path='config', config_name='config.yaml')
def main(cfg: DictConfig):
    global NET
    assert cfg.thalamus.enabled, 'thal_sweep.py needs thalamus.enabled=true'
    seed(cfg.seed) # Same network realisation and input noise in every run
    todo = jobs(cfg)
    os.makedirs(os.path.dirname(todo[0][0]), exist_ok=True)
    log = setup_loggers(os.path.dirname(todo[0][0]))
    NET = network_main.Network_main(net_dict, neuron_dict, receptors_dict, eqs_dict, log)
    NET.create()
    NET.connect(cfg)
    NET.build(cfg.t_sim*ms, os.environ.get('BUILD_DIR', 'standalone_build_thal'))
    log.info('%s runs of %s', len(todo), cfg.experiment_type)
    # As in perturbation_matrix.py: fresh fork per job, and the parent must not write while the pool runs
    with multiprocessing.get_context('fork').Pool(cfg.sweep.workers, maxtasksperchild=1) as pool:
        done = list(pool.imap_unordered(run_one, todo))
    log.info('Done: %s runs in %s', len(done), os.path.dirname(todo[0][0]))


if __name__ == '__main__':
    main()
