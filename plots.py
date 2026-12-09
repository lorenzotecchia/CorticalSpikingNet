"""Figures in the style of Moreni et al. (2025) from a run folder.

Usage: python plots.py <run_dir> [warmup_ms]
Saves PNGs in <run_dir>/figures/. Uses whatever the run folder contains:
  spike_times/  -> raster (Fig 1B-D, 5A, 6A), mean rates vs paper (Fig 2A), single-unit rates (Fig 2B),
                   irregularity CV (Fig 2C left, S6), power spectrum of E rates (S5)
  metrics/perturbation_matrix_<state>.csv -> perturbation matrices (Figs 3A, 4A, 5B, 6B; values as in S7, S8, S11, S12)
                   and, if spont is there, comparison matrices (Figs 3C, 4B, 6D)
  metrics/perturbation_matrix_<state>_amp<a>_pert<p>.csv (amplitude sweeps) -> marked_changes.csv, marked_vs_amp.png
                   (Figs 3D, 4C, S9, S13) and marked_vs_threshold_<state>.png (S14)
The first warmup_ms (default 500) are left out of all rate statistics while the network settles.

Lesion as the perturbation, vs drive: python plots.py --lesion <healthy sweep run> <lesioned sweep run>
  -> metrics/lesion_vs_healthy.csv and figures/lesion_vs_drive.png in the lesioned run
Over seeds: python plots.py --seeds <dir of the runs, e.g. runs/lesion_vs_drive>  (does --lesion for every pair too)
  -> lesion_seeds.csv and lesion_seeds.png in that dir (each seed thin, mean thick, per state and PV->E scale)

Usage for lesion experiments: python plots.py --stages <experiment dir, e.g. runs/E1> [warmup_ms, default 1000]
  -> stage_metrics.csv and stage_curves_<state>.png (rates and burst ratio vs disease stage, per lesion version)

Thalamic alpha loop: python plots.py --alpha <experiment dir, e.g. runs/alpha> [warmup_ms, default 1000]
  -> alpha_peaks.csv and alpha_sync.png (2-15 Hz synchrony peaks of TC, TRN, L4E, L6E in runs with the thalamus on)

Gamma control, G sweep: python plots.py --gsweep <experiment dir, e.g. runs/G_sweep> [warmup_ms, default 1000] [G to highlight]
  -> gsweep_psd.csv, gsweep_peaks.csv and gsweep_<state>.png (E and PV rate spectra per layer, one curve per G)
"""
import ast
import csv
import glob
import os
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from matplotlib.colors import ListedColormap, LogNorm
from matplotlib.patches import Patch
from scipy.signal import welch

from network_parameters import net_dict, thal_dict

POPS = net_dict['populations']
THAL_POPS = thal_dict['populations'] # Only in runs with the thalamus on
SIZES = dict(zip(POPS, net_dict['num_neurons'])) | dict(zip(THAL_POPS, thal_dict['num_neurons']))
# Paper colour code per cell type (orange darkened so all four stay distinguishable, also for colour-blind readers)
TYPE_COLOR = {'E': '#D1495B', 'PV': '#4C72B0', 'SST': '#2E933C', 'VIP': '#E59D25'}
LAYERS = ['L1', 'L23', 'L4', 'L5', 'L6']
INK, MUTED, GRID = '#222222', '#666666', '#DDDDDD'
# Model bars of Fig 2A, read off the figure (+-0.2 Hz); L1VIP is not shown there
PAPER_RATES = {'L23E': 0.3, 'L23PV': 2.9, 'L23SST': 3.3, 'L23VIP': 7.6, 'L4E': 1.1, 'L4PV': 3.8, 'L4SST': 1.7,
               'L4VIP': 0.8, 'L5E': 2.1, 'L5PV': 4.4, 'L5SST': 3.7, 'L5VIP': 6.1, 'L6E': 0.9, 'L6PV': 4.7,
               'L6SST': 6.3, 'L6VIP': 3.0}
MATRIX_POPS = POPS[1:] # The paper's matrices are 16x16, without L1VIP

plt.rcParams.update({'font.size': 9, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK, 'xtick.color': MUTED,
                     'ytick.color': MUTED, 'axes.spines.top': False, 'axes.spines.right': False,
                     'savefig.dpi': 200, 'savefig.bbox': 'tight'})


def cell_type(pop):
    return next(t for t in ('SST', 'VIP', 'PV', 'E') if pop.endswith(t))


def layer(pop):
    return next(l for l in LAYERS[::-1] if pop.startswith(l))


def label(pop):
    return pop.replace('L23', 'L2/3 ').replace('L1', 'L1 ').replace('L4', 'L4 ').replace('L5', 'L5 ').replace('L6', 'L6 ')


def load_spikes(run_dir):
    """ {population: {neuron index: array of spike times in ms}}, with TC and TRN when the run has them """
    spikes = {}
    for pop in POPS + [p for p in THAL_POPS if os.path.exists(os.path.join(run_dir, 'spike_times', f'{p}.csv'))]:
        with open(os.path.join(run_dir, 'spike_times', f'{pop}.csv')) as f:
            spikes[pop] = {int(i): np.array(ast.literal_eval(t)) for i, t in csv.reader(f)}
    return spikes


def save(fig, out_dir, name):
    fig.savefig(os.path.join(out_dir, name))
    plt.close(fig)
    print('saved', os.path.join(out_dir, name))


def raster(spikes, cfg, out_dir):
    """ Whole column, L1 on top, each layer ordered E, PV, SST, VIP (Fig 1B-D) """
    fig, ax = plt.subplots(figsize=(8, 6))
    offset, layer_start, ticks = 0, 0, []
    for pop in POPS[::-1]: # Bottom-up, so L1 ends on top
        t = np.concatenate([ts for ts in spikes[pop].values()] + [np.array([])])
        y = np.concatenate([np.full(len(ts), offset + i) for i, ts in spikes[pop].items()] + [np.array([])])
        ax.scatter(t, y, s=0.4, color=TYPE_COLOR[cell_type(pop)], linewidths=0, rasterized=True)
        offset += SIZES[pop]
        if pop.endswith('E') or pop == 'L1VIP': # Last population of its layer, going upwards
            ticks.append(((layer_start + offset)/2, label(pop).split()[0]))
            ax.axhline(offset, color=GRID, lw=0.8)
            layer_start = offset
    ax.set_yticks([y for y, _ in ticks], [l for _, l in ticks])
    ax.set_ylim(0, offset)
    ax.set_xlim(0, cfg['t_sim'])
    ax.set_xlabel('Time (ms)')
    inp = cfg.get('input', {})
    if inp.get('state', 'spont') != 'spont':
        ax.axvline(inp['t_state'], color=INK, lw=1, ls='--')
        ax.annotate(f"{inp['state']} input on", (inp['t_state'], offset), xytext=(3, 3), textcoords='offset points',
                    color=INK, fontsize=8)
    if inp.get('pert'):
        ax.axvline(inp['t_pert'], color=MUTED, lw=1, ls=':')
        ax.annotate(f"30 pA to {label(inp['pert'])}", (inp['t_pert'], offset), xytext=(3, -10),
                    textcoords='offset points', color=MUTED, fontsize=8)
    ax.legend(handles=[Patch(color=c, label=t) for t, c in TYPE_COLOR.items()], loc='upper right', ncol=4,
              frameon=False, bbox_to_anchor=(1, 1.08), fontsize=8)
    save(fig, out_dir, 'raster.png')


def neuron_rates(spikes, t0, t1):
    """ {population: array of single-neuron rates (Hz) between t0 and t1}, silent neurons included """
    return {pop: np.array([np.sum((t >= t0) & (t < t1)) for t in trains.values()]) / ((t1 - t0)/1000)
            for pop, trains in spikes.items()}


def rate_bars(rates, out_dir):
    """ Mean rate per population, this run vs the paper's model (Fig 2A) """
    pops = [p for p in POPS if p in PAPER_RATES]
    y = np.arange(len(pops))[::-1]
    fig, ax = plt.subplots(figsize=(5, 7))
    for k, pop in enumerate(pops):
        c = TYPE_COLOR[cell_type(pop)]
        ax.barh(y[k] + 0.2, rates[pop].mean(), height=0.38, color=c)
        ax.barh(y[k] - 0.2, PAPER_RATES[pop], height=0.38, color='white', edgecolor=c, hatch='////', lw=0.8)
    ax.set_yticks(y, [label(p) for p in pops])
    ax.set_xlabel('Firing rate (spikes/s)')
    ax.grid(axis='x', color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(handles=[Patch(color=MUTED, label='This run'),
                       Patch(facecolor='white', edgecolor=MUTED, hatch='////', label='Paper model (Fig 2A)')],
              frameon=False, loc='lower right')
    save(fig, out_dir, 'mean_rates_vs_paper.png')


def rate_boxplot(rates, out_dir):
    """ Single-unit rates, triangle = population mean (Fig 2B) """
    pops = POPS[1:]
    fig, ax = plt.subplots(figsize=(5, 7))
    box = ax.boxplot([rates[p] for p in pops][::-1], vert=False, patch_artist=True, widths=0.6,
                     medianprops={'color': INK}, flierprops={'markersize': 2, 'markeredgecolor': MUTED})
    for patch, pop in zip(box['boxes'], pops[::-1]):
        patch.set_facecolor(TYPE_COLOR[cell_type(pop)])
        patch.set_edgecolor(INK)
        patch.set_linewidth(0.6)
    ax.scatter([rates[p].mean() for p in pops][::-1], np.arange(1, len(pops) + 1), marker='^', color=INK, s=14,
               zorder=3, label='Mean')
    ax.set_yticks(np.arange(1, len(pops) + 1), [label(p) for p in pops][::-1])
    ax.set_xlabel('Single-unit firing rate (spikes/s)')
    ax.grid(axis='x', color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc='lower right')
    save(fig, out_dir, 'single_unit_rates.png')


def cv_bars(spikes, t0, t1, out_dir):
    """ Mean CV of inter-spike intervals per population, neurons with at least 3 spikes (Fig 2C left) """
    pops = POPS[1:]
    cvs = {}
    for pop in pops:
        vals = []
        for t in spikes[pop].values():
            isi = np.diff(t[(t >= t0) & (t < t1)])
            if len(isi) >= 2:
                vals.append(isi.std()/isi.mean())
        cvs[pop] = np.mean(vals) if vals else np.nan
    y = np.arange(len(pops))[::-1]
    fig, ax = plt.subplots(figsize=(4, 6))
    ax.barh(y, [cvs[p] for p in pops], height=0.7, color=[TYPE_COLOR[cell_type(p)] for p in pops])
    ax.axvline(0.5, color=MUTED, lw=0.8, ls='--')
    ax.set_yticks(y, [label(p) for p in pops])
    ax.set_xlabel('Irregularity (CV of ISI)')
    ax.set_xlim(0, 1)
    save(fig, out_dir, 'irregularity_cv.png')


def rate_psd(spikes, pop, t0, t1, nperseg=1024):
    """ Welch power spectrum of a population's mean rate, 1 ms bins. Returns f (Hz), power (Hz²/Hz) """
    all_t = np.concatenate([t for t in spikes[pop].values()] or [np.array([])])
    rate = np.histogram(all_t, np.arange(t0, t1 + 1, 1.0))[0] / SIZES[pop] * 1000 # Hz
    return welch(rate - rate.mean(), fs=1000, nperseg=min(nperseg, len(rate)))


def sync_spectrum(spikes, pop, t0, t1, nperseg=1024):
    """ Population-rate PSD divided by the PSD the same cells would give if they fired independently (mean single-cell
    PSD / N). About 1 at every frequency for independent cells, even regular ones; above 1 where the cells oscillate
    together. Returns f (Hz), ratio """
    n, bins = SIZES[pop], np.arange(t0, t1 + 1, 1.0)
    trains = np.zeros((n, len(bins) - 1))
    for i, t in spikes[pop].items():
        trains[i] = np.histogram(t, bins)[0] * 1000. # Hz; neurons without spikes stay 0
    f, p_cells = welch(trains - trains.mean(1, keepdims=True), fs=1000, nperseg=min(nperseg, trains.shape[1]), axis=-1)
    _, p_pop = rate_psd(spikes, pop, t0, t1, nperseg)
    with np.errstate(invalid='ignore', divide='ignore'): # A silent population gives 0/0
        return f, p_pop / (p_cells.mean(0) / n)


def sync_peak(f, sync, f_band=(15, 100), smooth=5):
    """ Gamma detector of --gsweep on a sync_spectrum: smooth over 5 bins (~5 Hz; gamma bumps are wider, bin noise is
    not), take the peak in 15-100 Hz (gamma in this column spans 15-60 Hz: Moreni, Zou et al. 2025, Fig 5B).
    Returns peak, its frequency, contrast = peak / median in the band, and gamma = peak > 2 and contrast > 2.
    Calibrated on 9 s windows (tests/test_sync.py): independent cells reach ~1.5 and ~1.5, shared broadband input
    (synchronous but no rhythm) ~5 and ~1.5, a weak 40 Hz rhythm (15% modulation) ~7 and ~7. """
    if not np.isfinite(sync).all(): # Silent population
        return np.nan, np.nan, np.nan, False
    s, band = np.convolve(sync, np.ones(smooth) / smooth, 'same'), (f >= f_band[0]) & (f <= f_band[1])
    j = np.argmax(s[band])
    peak, contrast = s[band][j], s[band][j] / np.median(s[band])
    return peak, f[band][j], contrast, bool(peak > 2 and contrast > 2)


def slow_peak(f, sync):
    """ Alpha-like detector of --alpha: sync_peak in 2-15 Hz on 2048 ms Welch segments (0.49 Hz bins), smoothed over 5 bins
    (~2.4 Hz). Returns peak, its frequency, contrast and found = peak > 2 and contrast > 2; NaN, False when silent.
    Calibrated on 10 s windows (tests/test_slow_sync.py), 12 draws each: independent cells reach peak <= 1.7 and
    contrast <= 1.9, shared broadband input (synchronous, no rhythm) peak up to ~5 but contrast <= 1.8; a 5 Hz rhythm
    with 15% modulation gives >= 10 and >= 10, a 10 Hz one with 10% >= 5.8. Smoothing over 3 bins let noise contrast
    reach 2.0, the threshold. """
    return sync_peak(f, sync, (2, 15), 5)


def power_spectrum(spikes, t0, t1, out_dir):
    """ Power spectrum of each layer's excitatory population rate, 1 ms bins (S5 Fig) """
    fig, ax = plt.subplots(figsize=(5, 3.5))
    shades = ['#E9A0AA', '#D1495B', '#9E2A3A', '#5E1622'] # One red per layer, light to dark (L2/3 -> L6)
    for pop, c in zip(['L23E', 'L4E', 'L5E', 'L6E'], shades):
        f, p = rate_psd(spikes, pop, t0, t1)
        ax.semilogy(f[1:], p[1:], color=c, lw=1.5, label=label(pop))
    ax.set_xlim(0, 150)
    ax.set_xlabel('Frequency (Hz)')
    ax.set_ylabel('Power (Hz²/Hz)')
    ax.legend(frameon=False, ncol=2, fontsize=8)
    save(fig, out_dir, 'power_spectrum_E.png')


def classes(m):
    """ +1 for a change above +20%, -1 below -20%, 0 otherwise (the paper's red/blue/white) """
    return np.where(m > 20, 1, np.where(m < -20, -1, 0))


def matrix_plot(values, colors_of, cmap, title, out_dir, name, outline=None, legend=None, vlim=1, cbar_label=None):
    """ 16x16 matrix: rows = perturbed population, columns = observed population. With cbar_label, colours are a
    continuous scale over [-vlim, vlim] (values beyond it get the end colour) instead of classes in [-1, 1]. """
    fig, ax = plt.subplots(figsize=(8.5, 8))
    im = ax.imshow(colors_of, cmap=cmap, vmin=-vlim, vmax=vlim)
    if cbar_label:
        fig.colorbar(im, ax=ax, extend='both', shrink=0.6, pad=0.02).set_label(cbar_label)
    n = len(MATRIX_POPS)
    for r in range(n):
        for c in range(n):
            v = values[r, c]
            diag = r == c
            if diag:
                ax.add_patch(plt.Rectangle((c - 0.5, r - 0.5), 1, 1, color=INK))
            if outline is not None and outline[r, c] and not diag:
                ax.add_patch(plt.Rectangle((c - 0.5, r - 0.5), 1, 1, fill=False, ec=INK, lw=1.5))
            ax.text(c, r, '' if np.isnan(v) else f'{v:.0f}', ha='center', va='center', fontsize=6,
                    color='white' if diag or (cbar_label and abs(colors_of[r, c]) > 0.6*vlim) else INK)
    for k in range(4, n, 4): # Layer boundaries
        ax.axhline(k - 0.5, color=MUTED, lw=1)
        ax.axvline(k - 0.5, color=MUTED, lw=1)
    names = [label(p) for p in MATRIX_POPS]
    ax.set_xticks(range(n), names, rotation=90)
    ax.set_yticks(range(n), names)
    ax.set_xlabel('Observed population')
    ax.set_ylabel('Perturbed population (30 pA)')
    ax.set_title(title, color=INK, loc='left')
    ax.spines[:].set_visible(False)
    if legend:
        ax.legend(handles=legend, frameon=False, loc='upper left', bbox_to_anchor=(1.01, 1), fontsize=8)
    save(fig, out_dir, name)


SWEEP_NAME = re.compile(r'^(.+)_amp(-?[\d.]+)_pert(-?[\d.]+)$') # Conditions of amplitude sweeps (perturbation_matrix.py)
THRESHOLDS = [5, 10, 20, 30, 40, 50, 70, 80, 90, 100, 150, 200] # % (S14)


def marked_counts(sweep, run_dir, out_dir):
    """ Number of marked changes per sweep condition: vs input amplitude (Figs 3D, 4C, S9, S13) and, for several
    perturbation amplitudes, vs threshold (S14). Diagonal and NaN (silent before) cells are not counted. """
    off_diag = ~np.eye(len(MATRIX_POPS), dtype=bool)
    rows = []
    for name, m in sweep.items():
        state, amp, pert = SWEEP_NAME.match(name).groups()
        v = m[off_diag]
        for th in THRESHOLDS:
            rows.append(dict(condition=name, state=state, amp=float(amp), pert=float(pert), threshold=th,
                             n_up=int(np.sum(v > th)), n_down=int(np.sum(v < -th))))
    df = pd.DataFrame(rows).sort_values(['state', 'pert', 'amp', 'threshold'])
    df.to_csv(os.path.join(run_dir, 'metrics', 'marked_changes.csv'), index=False)
    print('saved', os.path.join(run_dir, 'metrics', 'marked_changes.csv'))
    if df.groupby('state').amp.nunique().max() > 1: # Amplitude sweep
        d = df[df.threshold == 20]
        fig, (ax_n, ax_p) = plt.subplots(1, 2, figsize=(9, 3.5))
        for (state, pert), g in d.groupby(['state', 'pert']):
            n = g.n_up + g.n_down
            lbl = state if d.pert.nunique() == 1 else f'{state}, {pert:g} pA'
            ax_n.plot(g.amp, n, 'o-', ms=3, label=lbl)
            ax_p.plot(g.amp, 100*g.n_up/n.where(n > 0), 'o-', ms=3, label=lbl)
        ax_n.set(xlabel='State input amplitude (pA)', ylabel='Changes beyond ±20%', ylim=(0, None))
        ax_p.set(xlabel='State input amplitude (pA)', ylabel='Positive changes (%)', ylim=(0, 100))
        ax_n.legend(frameon=False, fontsize=8)
        save(fig, out_dir, 'marked_vs_amp.png')
    # Marked changes vs threshold, one line per swept amplitude (S14 for perturbation sweeps)
    if df.groupby('state').pert.nunique().max() > 1:
        line, fixed, title = 'pert', 'amp', 'Perturbation'
    else:
        line, fixed, title = 'amp', 'pert', 'State input'
    for (state, _), d in df.groupby(['state', fixed]):
        fig, ax = plt.subplots(figsize=(5, 3.5))
        groups = list(d.groupby(line))
        for color, (v, g) in zip(plt.cm.viridis(np.linspace(0, 0.9, len(groups))), groups):
            ax.plot(g.threshold, g.n_up + g.n_down, 'o-', ms=3, color=color, label=f'{v:g} pA')
        ax.set(xlabel='Threshold (% change)', ylabel='Marked changes', xscale='log', title=f'{state} state')
        ax.legend(frameon=False, fontsize=7, title=title, ncol=2 if len(groups) > 8 else 1)
        save(fig, out_dir, f'marked_vs_threshold_{state}.png')


def matrices(run_dir, out_dir):
    files = sorted(glob.glob(os.path.join(run_dir, 'metrics', 'perturbation_matrix_*.csv')))
    mats = {os.path.basename(f)[len('perturbation_matrix_'):-4]: pd.read_csv(f, index_col=0).loc[MATRIX_POPS, MATRIX_POPS].to_numpy()
            for f in files}
    sweep = {k: mats.pop(k) for k in list(mats) if SWEEP_NAME.match(k)}
    if sweep:
        marked_counts(sweep, run_dir, out_dir)
    for state, m in mats.items():
        # Same scale in every state so matrices can be compared; box = beyond ±20% (the paper's red/blue)
        matrix_plot(m, m, 'RdBu_r', f'Perturbation matrix, {state} state: % rate change (box = beyond ±20%)',
                    out_dir, f'matrix_{state}.png', outline=np.abs(m) > 20, vlim=100, cbar_label='% rate change')
    if 'spont' in mats:
        more, less = '#F2A8A0', '#A8D5A2'
        for state, m in mats.items():
            if state == 'spont':
                continue
            diff_class = np.sign(classes(m) - classes(mats['spont']))
            flipped = np.sign(m) * np.sign(mats['spont']) < 0
            matrix_plot(m - mats['spont'], diff_class, ListedColormap([less, 'white', more]),
                        f'{state} vs spontaneous: difference in % change (box = sign flip)', out_dir,
                        f'comparison_{state}_vs_spont.png', outline=flipped,
                        legend=[Patch(color=more, label='Class up (e.g. none → >+20%)'),
                                Patch(color=less, label='Class down'),
                                Patch(facecolor='white', edgecolor=MUTED, label='Same class')])
            print(f'Frobenius norm |{state} - spont| = {np.linalg.norm(np.nan_to_num(m - mats["spont"])):.1f}')


def burst_ratio(trains, t0, t1):
    """ Fraction of inter-spike intervals shorter than 10 ms (burst criterion of Papanikolaou et al. 2025) """
    isi = np.concatenate([np.diff(t[(t >= t0) & (t < t1)]) for t in trains.values()] + [np.array([])])
    return np.mean(isi < 10) if len(isi) else np.nan


def stage_curves(exp_dir, warmup):
    """ Lesion experiments (experiments/e1_stage_curve.sh): mean rate and burst ratio of every population vs disease
    stage, one line per lesion version; the healthy run (stage 0) starts every line. Run folders are named
    run_<time>_<E#>_<version>_s<stage>_<state>. Saves stage_metrics.csv and stage_curves_<state>.png in exp_dir. """
    rows = []
    for run_dir in sorted(glob.glob(os.path.join(exp_dir, 'run_*'))):
        with open(os.path.join(run_dir, 'config.yaml')) as f:
            cfg = yaml.safe_load(f)
        spikes = load_spikes(run_dir)
        rates = neuron_rates(spikes, warmup, cfg['t_sim'])
        for pop in POPS:
            rows.append(dict(version=cfg['experiment_type'].split('_')[1], stage=cfg['lesion']['stage'],
                             state=cfg['input']['state'], pop=pop, rate=rates[pop].mean(),
                             burst=burst_ratio(spikes[pop], warmup, cfg['t_sim'])))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(exp_dir, 'stage_metrics.csv'), index=False)
    healthy = df[df.version == 'healthy']
    versions = sorted(set(df.version) - {'healthy'})
    for state, d in df.groupby('state'):
        fig, axes = plt.subplots(3, 4, figsize=(11, 7.5), sharex=True)
        for col, lay in enumerate(['L23', 'L4', 'L5', 'L6']):
            for ax, (kind, metric) in zip(axes[:, col], [('E', 'rate'), ('PV', 'rate'), ('E', 'burst')]):
                pop = lay + kind
                for color, v in zip(plt.cm.viridis(np.linspace(0, 0.8, len(versions))), versions):
                    g = pd.concat([healthy[(healthy.state == state) & (healthy['pop'] == pop)],
                                   d[(d.version == v) & (d['pop'] == pop)]]).sort_values('stage')
                    ax.plot(g.stage, g[metric]*(100 if metric == 'burst' else 1), 'o-', ms=3, color=color, label=v)
                ax.set_title(f'{label(pop)} {"burst ISIs <10 ms (%)" if metric == "burst" else "rate (Hz)"}', fontsize=8)
                ax.set_ylim(bottom=0) # From 0, so small changes look small
                ax.set_xticks(range(0, 11, 2))
                ax.grid(color=GRID, lw=0.6)
        for ax in axes[-1]:
            ax.set_xlabel('Disease stage')
        axes[0, 0].legend(frameon=False, fontsize=7, title='Lesion version')
        fig.suptitle(f'{state} state: PV→E lesion vs disease stage')
        fig.tight_layout()
        save(fig, exp_dir, f'stage_curves_{state}.png')


def lesion_effect(df, threshold, by=('state', 'amp')):
    """ Per group of a lesion_vs_healthy table: populations beyond +-threshold %, and mean absolute change in Hz. """
    return df.assign(marked=df.pct.abs() > threshold, abs_hz=(df.lesion_hz - df.healthy_hz).abs()).groupby(
        list(by)).agg(marked=('marked', 'sum'), abs_hz=('abs_hz', 'mean')).reset_index()


LESION_RUN = re.compile(r'_PVE_x([\d.]+)_seed(\d+)$') # Lesioned runs of experiments/lesion_vs_drive.sh
HEALTHY_RUN = re.compile(r'_healthy_seed(\d+)$')


def lesion_seeds(exp_dir, threshold=20):
    """ lesion_vs_drive over seeds: pairs every finished run_*_PVE_x<scale>_seed<s> in exp_dir with run_*_healthy_seed<s>
    (the latest run wins if one was run twice), runs lesion_vs_drive on each pair (its csv and figure per pair), then
    plots, per state and PV->E scale, each seed as a thin line and the seed mean as a thick one.
    Saves lesion_seeds.csv and lesion_seeds.png in exp_dir. """
    healthy, runs = {}, {}
    for run_dir in sorted(glob.glob(os.path.join(exp_dir, 'run_*'))): # Sorted by time stamp, so later runs overwrite
        if not os.path.exists(os.path.join(run_dir, 'metrics', 'baseline_rates.csv')):
            continue # Unfinished
        if m := LESION_RUN.search(run_dir):
            runs[float(m[1]), int(m[2])] = run_dir
        elif m := HEALTHY_RUN.search(run_dir):
            healthy[int(m[1])] = run_dir
    runs = {k: d for k, d in runs.items() if k[1] in healthy}
    if not runs:
        sys.exit(f'No finished run_*_PVE_x<scale>_seed<s> with its run_*_healthy_seed<s> in {exp_dir}')
    for (_, sd), d in runs.items():
        lesion_vs_drive(healthy[sd], d, threshold)
    df = pd.concat(pd.read_csv(os.path.join(d, 'metrics', 'lesion_vs_healthy.csv')).assign(scale=sc, seed=sd)
                   for (sc, sd), d in runs.items())
    summary = lesion_effect(df, threshold, ('scale', 'seed', 'state', 'amp'))
    summary.to_csv(os.path.join(exp_dir, 'lesion_seeds.csv'), index=False)
    states, scales = sorted(summary.state.unique(), reverse=True), sorted(summary.scale.unique(), reverse=True)
    fig, axes = plt.subplots(2, len(states), figsize=(4.5*len(states), 6), sharex=True, squeeze=False)
    for col, state in enumerate(states):
        for color, sc in zip(plt.cm.viridis(np.linspace(0, 0.8, len(scales))), scales):
            g = summary[(summary.state == state) & (summary.scale == sc)]
            mean = g.groupby('amp')[['marked', 'abs_hz']].mean()
            for ax, metric in zip(axes[:, col], ('marked', 'abs_hz')):
                for _, gs in g.groupby('seed'):
                    ax.plot(gs.amp, gs[metric], '-', color=color, lw=0.8, alpha=0.35)
                ax.plot(mean.index, mean[metric], 'o-', ms=3, color=color,
                        label=f'PV→E ×{sc:g} ({g.seed.nunique()} seeds)')
        axes[0, col].set(title=f'{state} state', ylabel=f'Populations beyond ±{threshold}%', ylim=(0, len(MATRIX_POPS)))
        axes[1, col].set(xlabel='State input amplitude (pA)', ylabel='Mean |rate change| (Hz)', ylim=(0, None))
    axes[0, 0].legend(frameon=False)
    fig.suptitle('Effect of the lesion (lesioned vs healthy) vs drive: thin lines = seeds, thick = mean')
    fig.tight_layout()
    save(fig, exp_dir, 'lesion_seeds.png')
    return summary.groupby(['scale', 'state', 'amp'])[['marked', 'abs_hz']].agg(['mean', 'std']).round(2)


def lesion_vs_drive(healthy_dir, lesion_dir, threshold=20):
    """ The lesion as the perturbation (experiments/lesion_vs_drive.sh): at each state input amplitude, % rate change
    of every population, lesioned vs healthy (same seed, same protocol), from the two sweeps' baseline_rates.csv.
    Plots the number of populations beyond +-threshold (as Moreni Figs 3D/4C count marked changes) and the mean
    absolute change in Hz (% changes shrink when rates rise, so both are shown). Output in lesion_dir/figures. """
    h, les = [pd.read_csv(os.path.join(d, 'metrics', 'baseline_rates.csv'), index_col=0).loc[MATRIX_POPS]
              for d in (healthy_dir, lesion_dir)]
    rows = []
    for cond in h.columns:
        state, amp, _ = SWEEP_NAME.match(cond).groups()
        pct = 100*(les[cond] - h[cond])/h[cond].where(h[cond] > 0) # NaN if silent when healthy
        rows += [dict(state=state, amp=float(amp), pop=p, healthy_hz=h[cond][p], lesion_hz=les[cond][p], pct=pct[p])
                 for p in MATRIX_POPS]
    df = pd.DataFrame(rows)
    out_dir = os.path.join(lesion_dir, 'figures')
    os.makedirs(out_dir, exist_ok=True)
    df.to_csv(os.path.join(lesion_dir, 'metrics', 'lesion_vs_healthy.csv'), index=False)
    summary = lesion_effect(df, threshold)
    fig, (ax_n, ax_hz) = plt.subplots(1, 2, figsize=(9, 3.5))
    for state, g in summary.groupby('state'):
        ax_n.plot(g.amp, g.marked, 'o-', ms=3, label=state)
        ax_hz.plot(g.amp, g.abs_hz, 'o-', ms=3, label=state)
    ax_n.set(xlabel='State input amplitude (pA)', ylabel=f'Populations beyond ±{threshold}%', ylim=(0, len(MATRIX_POPS)))
    ax_hz.set(xlabel='State input amplitude (pA)', ylabel='Mean |rate change| (Hz)', ylim=(0, None))
    ax_n.legend(frameon=False)
    fig.suptitle('Effect of the lesion (lesioned vs healthy) vs drive')
    fig.tight_layout()
    save(fig, out_dir, 'lesion_vs_drive.png')
    return summary


def g_sweep(exp_dir, warmup, highlight=None):
    """ Gamma control (experiments/g_sweep.sh): rate spectra of E and PV in every layer for each global coupling G.
    Saves gsweep_psd.csv, gsweep_peaks.csv, gsweep_<state>.png and gsweep_sync.png in exp_dir; returns the peaks table.
    Band 15-100 Hz (gamma in this column spans 15-60 Hz with FF input: Moreni, Zou et al. 2025, Fig 5B).
    Peak = largest power in the band; ratio = peak power / median power in the band (about 1 when there is no bump).
    sync, sync_f, contrast, gamma: from sync_peak. Regular but independent firing (the FF-driven L4 E cells) raises
    `ratio` but not `sync`; shared broadband input raises `sync` but not `contrast`. """
    psd, peaks = [], []
    for run_dir in sorted(glob.glob(os.path.join(exp_dir, 'run_*'))):
        with open(os.path.join(run_dir, 'config.yaml')) as f:
            cfg = yaml.safe_load(f)
        if not all(os.path.exists(os.path.join(run_dir, 'spike_times', f'{p}.csv')) for p in POPS):
            print(f'skipping {run_dir}: no spike data (still running, or the run failed)')
            continue
        spikes = load_spikes(run_dir)
        g, state = cfg['global_g'], cfg['input']['state']
        rates = neuron_rates(spikes, warmup, cfg['t_sim'])
        for pop in [lay + kind for kind in ['E', 'PV'] for lay in ['L23', 'L4', 'L5', 'L6']]:
            f, p = rate_psd(spikes, pop, warmup, cfg['t_sim'])
            _, sync = sync_spectrum(spikes, pop, warmup, cfg['t_sim'])
            psd.append(pd.DataFrame(dict(G=g, state=state, pop=pop, f=f, power=p, sync=sync)))
            band, gamma = (f >= 15) & (f <= 100), (f >= 30) & (f <= 60)
            i = np.argmax(p[band])
            peak, peak_f, contrast, found = sync_peak(f, sync)
            peaks.append(dict(G=g, state=state, pop=pop, rate=rates[pop].mean(),
                              peak_f=f[band][i], ratio=p[band][i] / np.median(p[band]),
                              gamma_power=p[gamma].sum() * (f[1] - f[0]), sync=peak, sync_f=peak_f,
                              contrast=contrast, gamma=found))
    psd, peaks = pd.concat(psd), pd.DataFrame(peaks).sort_values(['state', 'pop', 'G'])
    psd.to_csv(os.path.join(exp_dir, 'gsweep_psd.csv'), index=False)
    peaks.to_csv(os.path.join(exp_dir, 'gsweep_peaks.csv'), index=False)
    norm = LogNorm(psd.G.min(), psd.G.max()) # Log scale: the G runs are dense at low G, sparse at high G
    for state, d in psd.groupby('state'):
        fig, axes = plt.subplots(2, 4, figsize=(11, 5), sharex=True)
        for row, kind in enumerate(['E', 'PV']):
            for col, lay in enumerate(['L23', 'L4', 'L5', 'L6']):
                ax = axes[row, col]
                for g, dg in d[d['pop'] == lay + kind].groupby('G'):
                    dg = dg.groupby('f', as_index=False).power.mean() # A G run twice: one curve, the mean
                    hl = highlight is None or g == highlight # The chosen G opaque and on top, the others faded
                    ax.semilogy(dg.f[1:], dg.power[1:], color=plt.cm.viridis(norm(g)), lw=1.6 if g == highlight else 1,
                                alpha=1 if hl else 0.25, zorder=3 if g == highlight else 2)
                ax.set_title(label(lay + kind), fontsize=8)
                ax.set_xlim(0, 150)
                ax.grid(color=GRID, lw=0.6)
        for ax in axes[-1]:
            ax.set_xlabel('Frequency (Hz)')
        for ax in axes[:, 0]:
            ax.set_ylabel('Power (Hz²/Hz)')
        fig.suptitle(f'{state} state: population-rate spectra vs global coupling G' +
                     (f' (bold: chosen G = {highlight:g})' if highlight is not None else ''))
        fig.tight_layout()
        cb = fig.colorbar(plt.cm.ScalarMappable(norm, 'viridis'), ax=axes, label='Global coupling G', fraction=0.03)
        cb.set_ticks([t for t in (5, 10, 15, 20, 30, 50, 100) if norm.vmin <= t <= norm.vmax])
        cb.ax.minorticks_off()
        cb.ax.yaxis.set_major_formatter('{x:g}')
        save(fig, exp_dir, f'gsweep_{state}.png')
    fig, axes = plt.subplots(2, 4, figsize=(11, 5), sharex=True) # Gamma detector vs G: where it leaves 1, gamma starts
    for row, kind in enumerate(['E', 'PV']):
        for col, lay in enumerate(['L23', 'L4', 'L5', 'L6']):
            ax = axes[row, col]
            for state, d in peaks[peaks['pop'] == lay + kind].groupby('state'):
                d = d.groupby('G').mean(numeric_only=True).reset_index() # Mean over seeds, if a G was run twice
                d = d[d.rate >= 0.1] # Near-silent: a handful of active cells, so sync ~1 says nothing
                ax.plot(d.G, d.sync, 'o-', ms=3, label=state)
            ax.axhline(1, color=MUTED, lw=0.8, ls='--')
            if highlight is not None:
                ax.axvline(highlight, color=MUTED, lw=0.8, ls=':')
            ax.set_title(label(lay + kind), fontsize=8)
            ax.grid(color=GRID, lw=0.6)
    for ax in axes[-1]:
        ax.set_xlabel('Global coupling G')
    for ax in axes[:, 0]:
        ax.set_ylabel('Synchrony peak, 15-100 Hz')
    axes[0, -1].legend(frameon=False, fontsize=7)
    fig.suptitle('Gamma detector: population vs independent-cell power (1 = no synchrony; rates < 0.1 Hz left out)' +
                 (f'\ndotted: chosen G = {highlight:g}' if highlight is not None else ''))
    fig.tight_layout()
    save(fig, exp_dir, 'gsweep_sync.png')
    return peaks


def alpha_scan(exp_dir, warmup):
    """ Thalamic alpha loop (experiments/alpha_loop.sh): slow_peak and burst ratio of TC, TRN, L4E and L6E in every run
    with the thalamus on; the settings come from each run's config.yaml. Runs without the thalamus are skipped.
    Saves alpha_peaks.csv and alpha_sync.png (synchrony spectra, 0-20 Hz) in exp_dir; returns the peaks table. """
    keys = ['g_T', 'ct_gain', 'tc_delay', 'ct_delay', 'w_trn', 'w_ret', 'w_ct', 'r_base', 'r_state']
    rows, curves = [], []
    for run_dir in sorted(glob.glob(os.path.join(exp_dir, 'run_*'))):
        if not os.path.exists(os.path.join(run_dir, 'config.yaml')): # thal_sweep.py writes it once the run is done
            print(f'skipping {run_dir}: no config.yaml (still running, or the run failed)')
            continue
        with open(os.path.join(run_dir, 'config.yaml')) as f:
            cfg = yaml.safe_load(f)
        th = cfg.get('thalamus') or {}
        if not th.get('enabled'): # Old run folders have no thalamus block
            continue
        if not all(os.path.exists(os.path.join(run_dir, 'spike_times', f'{p}.csv')) for p in POPS + THAL_POPS):
            print(f'skipping {run_dir}: no spike data (still running, or the run failed)')
            continue
        spikes = load_spikes(run_dir)
        rates = neuron_rates(spikes, warmup, cfg['t_sim'])
        for pop in THAL_POPS + ['L4E', 'L6E']:
            f, sync = sync_spectrum(spikes, pop, warmup, cfg['t_sim'], nperseg=2048)
            peak, f_peak, contrast, found = slow_peak(f, sync)
            rows.append(dict({k: th.get(k) for k in keys}, run=cfg['experiment_type'], state=cfg['input']['state'], pop=pop,
                             rate=rates[pop].mean(), peak=peak, f_peak=f_peak,
                             contrast=contrast, found=found, burst=burst_ratio(spikes[pop], warmup, cfg['t_sim'])))
            curves.append((pop, found, f, sync))
    peaks = pd.DataFrame(rows, columns=keys + ['run', 'state', 'pop', 'rate', 'peak', 'f_peak', 'contrast', 'found',
                                               'burst'])
    peaks.to_csv(os.path.join(exp_dir, 'alpha_peaks.csv'), index=False)
    if curves:
        fig, axes = plt.subplots(1, 4, figsize=(11, 3), sharex=True)
        for ax, pop in zip(axes, THAL_POPS + ['L4E', 'L6E']):
            for p, found, f, sync in curves:
                if p == pop:
                    ax.plot(f, sync, color=INK if found else MUTED, lw=1.2 if found else 0.6, alpha=1 if found else 0.4,
                            zorder=3 if found else 2)
            ax.axhline(1, color=MUTED, lw=0.8, ls='--')
            ax.axvspan(2, 15, color=GRID, alpha=0.35, lw=0, zorder=0) # Detector band
            ax.set_xlim(0, 20)
            ax.set_title(label(pop), fontsize=8)
            ax.set_xlabel('Frequency (Hz)')
            ax.grid(color=GRID, lw=0.6)
        axes[0].set_ylabel('Synchrony (1 = independent cells)')
        axes[-1].legend(handles=[Patch(color=INK, label='peak found (2-15 Hz)'), Patch(color=MUTED, label='no peak')],
                        frameon=False, fontsize=7)
        fig.suptitle('Thalamic loop: synchrony spectra, one line per run')
        fig.tight_layout()
        save(fig, exp_dir, 'alpha_sync.png')
    return peaks


def main():
    if sys.argv[1] == '--gsweep': # python plots.py --gsweep <experiment dir, e.g. runs/G_sweep> [warmup_ms]
        peaks = g_sweep(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1000.,
                        float(sys.argv[4]) if len(sys.argv) > 4 else None)
        print(peaks.to_string(index=False))
        for state, d in peaks.groupby('state'): # Onset: first G where a population keeps gamma at the next G run too
            d = d.groupby(['pop', 'G'], as_index=False).gamma.all() # A G run twice counts once, gamma only if in every run
            held = d.gamma & d.groupby('pop').gamma.shift(-1, fill_value=False) # sync_peak flickers near threshold
            hit = d[held] # sync_peak is calibrated on 9 s windows (10 s runs); shorter runs are noisier
            if not len(hit):
                print(f'{state}: no gamma held over two G values in a row up to G = {d.G.max():g}; probe higher G')
                continue
            first, lower = hit.G.min(), d.G[d.G < hit.G.min()]
            pops = ', '.join(sorted(set(hit[hit.G == first]['pop'])))
            n = hit.groupby('G')['pop'].nunique()
            two = f'; in 2+ populations from G = {n[n >= 2].index.min():g}' if (n >= 2).any() else ''
            print(f'{state}: gamma from G = {first:g} in {pops} (and at the next G){two}; ' +
                  (f'refine G in ({lower.max():g}, {first:g})' if len(lower) else 'already at the lowest G run: probe lower G'))
        return
    if sys.argv[1] == '--alpha': # python plots.py --alpha <experiment dir, e.g. runs/alpha> [warmup_ms]
        return print(alpha_scan(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1000.).to_string(index=False))
    if sys.argv[1] == '--lesion': # python plots.py --lesion <healthy sweep run> <lesioned sweep run>
        return print(lesion_vs_drive(sys.argv[2], sys.argv[3]).to_string(index=False))
    if sys.argv[1] == '--seeds': # python plots.py --seeds <experiment dir, e.g. runs/lesion_vs_drive>
        return print(lesion_seeds(sys.argv[2]).to_string())
    if sys.argv[1] == '--stages': # python plots.py --stages <experiment dir> [warmup_ms]
        return stage_curves(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1000.)
    run_dir = sys.argv[1]
    warmup = float(sys.argv[2]) if len(sys.argv) > 2 else 500.
    out_dir = os.path.join(run_dir, 'figures')
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(run_dir, 'config.yaml')) as f:
        cfg = yaml.safe_load(f)
    if os.path.isdir(os.path.join(run_dir, 'spike_times')) and os.listdir(os.path.join(run_dir, 'spike_times')):
        spikes = load_spikes(run_dir)
        t_end = cfg['t_sim']
        rates = neuron_rates(spikes, warmup, t_end)
        raster(spikes, cfg, out_dir)
        rate_bars(rates, out_dir)
        rate_boxplot(rates, out_dir)
        cv_bars(spikes, warmup, t_end, out_dir)
        power_spectrum(spikes, warmup, t_end, out_dir)
    matrices(run_dir, out_dir)


if __name__ == '__main__':
    main()
