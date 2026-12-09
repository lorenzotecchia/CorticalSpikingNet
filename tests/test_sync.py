""" Run: python tests/test_sync.py (or python -m pytest tests, if pytest is installed) """
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from plots import SIZES, sync_peak, sync_spectrum

N, T = SIZES['L4E'], 9000. # ms; the window of a 10 s --gsweep run after its 1 s warmup
rng = np.random.default_rng(0)
t_ms = np.arange(0, T, 1.)


def detect(spikes):
    """ (gamma?, synchrony peak, its frequency, contrast) as plots.py --gsweep computes them """
    peak, f, contrast, found = sync_peak(*sync_spectrum({'L4E': spikes}, 'L4E', 0., T))
    return found, peak, f, contrast


def shared_rate(p): # Every cell fires with the same time-varying probability per 1 ms bin
    return {i: t_ms[rng.random(len(t_ms)) < p] for i in range(N)}


def test_independent_cells_give_no_gamma():
    poisson = {i: np.sort(rng.uniform(0, T, rng.poisson(5 * T / 1000))) for i in range(N)} # 5 Hz each
    regular = {i: np.cumsum(rng.normal(16, 2, 700)) + rng.uniform(0, 16) for i in range(N)} # ~62 Hz, CV 0.13, like
    regular = {i: t[t < T] for i, t in regular.items()} # the FF-driven L4 E cells, each with its own phase
    for spikes in (poisson, regular):
        found, peak, _, _ = detect(spikes)
        assert not found and peak < 2


def test_shared_rhythm_is_gamma():
    found, peak, f, _ = detect(shared_rate(0.005 * (1 + 0.8 * np.sin(2 * np.pi * 40 * t_ms / 1000)))) # 40 Hz
    assert found and peak > 10 and abs(f - 40) < 3
    assert detect(shared_rate(0.005 * (1 + 0.15 * np.sin(2 * np.pi * 40 * t_ms / 1000))))[0] # Weak rhythm too


def test_shared_broadband_input_is_not_gamma():
    p = np.clip(0.005 * (1 + 0.8 * rng.standard_normal(len(t_ms))), 0, None) # Common white-noise drive, no rhythm
    found, peak, _, contrast = detect(shared_rate(p))
    assert peak > 2 and contrast < 2 and not found # Synchronous, but flat across the band


if __name__ == '__main__':
    test_independent_cells_give_no_gamma()
    test_shared_rhythm_is_gamma()
    test_shared_broadband_input_is_not_gamma()
    print('ok')
