""" Single-cell checks of the IFB thalamic neuron (design E0). Run: python tests/test_ifb.py
Brian2's default runtime device. Membrane time constant C/g_L = 400 pF / 7 nS = 57 ms. """
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from brian2 import Network, SpikeMonitor, ms, nS, pA, start_scope
from network_main import ifb_group


def spikes(name, protocol, g_T=40*nS):
    """ Spike times (ms) of one cell under a step protocol [(start ms, amplitude pA), ...]; the last entry marks the end. """
    start_scope()
    cell = ifb_group(name, 1)
    cell.g_T = g_T
    mon = SpikeMonitor(cell)
    net = Network(cell, mon)
    for (t0, amp), (t1, _) in zip(protocol[:-1], protocol[1:]):
        cell.I_inj = amp*pA
        net.run((t1 - t0)*ms, namespace={}) # Constants come from ifb_group; g_T above is not one
    return np.asarray(mon.t/ms)


def test_tc_tonic_without_burst(): # From rest h = 0: plain integrate-and-fire firing
    t = spikes('TC', [(0, 0), (100, 200), (600, 0)])
    assert len(t) >= 5 and np.diff(t).min() > 10


def test_tc_rebound_burst(): # 300 ms at about -80 mV recovers h; release gives a burst (V crosses -70 ~60 ms later)
    t = spikes('TC', [(0, -105), (300, 0), (600, 0)])
    assert not (t < 300).any()
    b = t[(t >= 300) & (t < 450)]
    assert len(b) >= 2 and np.diff(b).min() < 10


def test_tc_no_rebound_without_t_current():
    assert len(spikes('TC', [(0, -105), (300, 0), (600, 0)], g_T=0*nS)) == 0


def test_trn_burst_on_depolarization(): # TRN rests below V_h = -60 mV; 100 pA stays below tonic threshold
    t = spikes('TRN', [(0, 0), (500, 100), (1000, 0)])
    b = t[(t >= 500) & (t < 600)]
    assert len(b) >= 2 and np.diff(b).min() < 10
    assert not ((t >= 700) & (t < 1000)).any() # h inactivated: one burst, then silence


if __name__ == '__main__':
    test_tc_tonic_without_burst()
    test_tc_rebound_burst()
    test_tc_no_rebound_without_t_current()
    test_trn_burst_on_depolarization()
    print('ok')
