""" Calibration of the --alpha detector (slow_peak, 2-15 Hz). Run: python tests/test_slow_sync.py """
import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import yaml
from plots import SIZES, alpha_scan, slow_peak, sync_spectrum

N, T = SIZES['L4E'], 10000. # ms; the last 10 s of an 11 s --alpha run
rng = np.random.default_rng(0)
t_ms = np.arange(0, T, 1.)


def detect(spikes):
    """ (rhythm?, synchrony peak, its frequency, contrast) as plots.py --alpha computes them """
    peak, f, contrast, found = slow_peak(*sync_spectrum({'L4E': spikes}, 'L4E', 0., T, nperseg=2048))
    return found, peak, f, contrast


def shared_rate(p): # Every cell fires with the same time-varying probability per 1 ms bin
    return {i: t_ms[rng.random(len(t_ms)) < p] for i in range(N)}


def test_independent_cells_give_no_slow_peak(): # 5 Hz Poisson, each cell on its own
    found, peak, _, _ = detect({i: np.sort(rng.uniform(0, T, rng.poisson(5 * T / 1000))) for i in range(N)})
    assert not found and peak < 2


def test_shared_5hz_rhythm_is_found(): # Every cell's rate modulated 15% at 5 Hz, in phase
    found, _, f, _ = detect(shared_rate(0.005 * (1 + 0.15 * np.sin(2 * np.pi * 5 * t_ms / 1000))))
    assert found and abs(f - 5) < 0.5


def test_shared_broadband_input_is_not_a_rhythm(): # Common white noise, no frequency: synchronous but flat
    found, _, _, contrast = detect(shared_rate(0.005 * (1 + 0.15 * rng.standard_normal(len(t_ms)))))
    assert not found and contrast < 2


def test_silent_population(): # Review Focus 1
    silent = {'L4E': {i: np.array([]) for i in range(N)}}
    assert slow_peak(*sync_spectrum(silent, 'L4E', 0., T, nperseg=2048))[3] is False


def test_alpha_scan_skips_runs_without_thalamus(): # Review Focus 3: old run folders
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'run_old'))
    with open(os.path.join(d, 'run_old', 'config.yaml'), 'w') as f:
        yaml.safe_dump({'t_sim': 1000, 'input': {'state': 'spont'}}, f) # No thalamus key, no spikes
    assert len(alpha_scan(d, 0.)) == 0


def test_alpha_scan_skips_runs_in_progress(): # thal_sweep.py writes config.yaml after the spikes
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'run_cal_000', 'spike_times'))
    assert len(alpha_scan(d, 0.)) == 0


if __name__ == '__main__':
    test_independent_cells_give_no_slow_peak()
    test_shared_5hz_rhythm_is_found()
    test_shared_broadband_input_is_not_a_rhythm()
    test_silent_population()
    test_alpha_scan_skips_runs_without_thalamus()
    test_alpha_scan_skips_runs_in_progress()
    print('ok')
