from brian2 import *
import matplotlib
matplotlib.use('Agg') # Only saves PNGs; also keeps macOS GUI libraries out of the process, which makes fork() safe
import matplotlib.pyplot as plt
import numpy as np
import os
import csv
import pandas as pd
import re
from network_parameters import input_states, thal_dict, eqs_dict


def abeta_damage(stage):
    """ Cumulative Abeta-oligomer damage in [0, 1] at disease stage 0 (healthy) .. 10 (severe AD), as in Sanchez-Todo
    et al. (2026): normalised cumulative sum of a Gaussian (mean 6, SD 1.5) that starts at stage 2. """
    x = np.linspace(0, 10, 1001)
    c = np.cumsum(np.exp(-(x - 6)**2/(2*1.5**2))*(x > 2)) # Strict: no damage up to and including stage 2
    return float(np.interp(stage, x, (c - c[0])/(c[-1] - c[0])))


def lesion_scale(target, source, lesion):
    """ Factor on the weights from population `source` onto `target` (names such as 'L23PV'). Each matching rule
    contributes 1 - (1 - final_scale)*damage(stage), so the factor is 1 at stage 0 and final_scale at stage 10.
    A rule matches on cell type (source, target) and, if given, on layer (layers = source layers, target_layers). """
    (s_layer, s_type), (t_layer, t_type) = [re.fullmatch(r'(L\d+)(E|PV|SST|VIP)', p).groups() for p in (source, target)]
    scale = 1.
    for r in (lesion or {}).get('rules') or []:
        if (r['source'] == s_type and r['target'] == t_type and s_layer in r.get('layers', [s_layer])
                and t_layer in r.get('target_layers', [t_layer])):
            scale *= 1 - (1 - r['final_scale'])*abeta_damage(lesion['stage'])
    return scale


def ifb_group(name, n):
    """ n IFB thalamic cells (Smith & Sherman 2002) of population name, 'TC' or 'TRN', at rest. """
    ns = {k: thal_dict[k] for k in ('C_m', 'g_L', 'V_L', 'V_theta', 'V_reset', 'V_T', 'tau_h_minus', 'tau_h_plus',
                                    'E_e', 'E_i', 'tau_e', 'tau_i')}
    group = NeuronGroup(n, eqs_dict['eqs_ifb'], threshold='v > V_theta', reset='v = V_reset',
                        refractory=thal_dict['tau_ref'], method='euler', namespace=ns)
    group.v = thal_dict['V_L']
    group.h = thal_dict['h_0'][name]
    group.V_h = thal_dict['V_h'][name]
    group.g_T = thal_dict['g_T']
    group.ct_gain = 1
    return group


class Network_main:
    """"
    Parameters
    ---------
    net_dict : dictionary
         Contains parameters specific to overall network (see: 'network_parameters.py').
    neuron_dict : dictionary
         Contains parameters specific to neuron used (see: 'network_parameters.py').
    receptors_dict : dictionary
         Contains parameters specific to AMPA, GABA, NMDA receptors (see: 'network_parameters.py').
    eqs_dict : dictionary
         Contains equations of neurons and specific to AMPA, GABA, NMDA receptors (see: 'network_parameters.py').
    """
    def __init__(self, net_dict, neuron_dict, receptors_dict, eqs_dict, log):
        self.net_dict = net_dict
        self.neuron_dict = neuron_dict
        self.receptors_dict = receptors_dict
        self.eqs_dict = eqs_dict
        self.log = log
        
        self.log.info('---------------------------------')
        self.log.info('      CORTICAL COLUMN MODEL')
        self.log.info('---------------------------------')
        self.num_pops = len(self.net_dict['populations']) # Number of populations
        self.log.info('Number of populations: %s', self.num_pops)
        self.num_neurons = self.net_dict['num_neurons'] # Number of neurons
        self.log.info(self.net_dict['num_neurons'])
        self.thal_cfg = None # The config's thalamus block when the thalamic module is on
        self.thal_groups, self.thal_mon, self.thal_objects = {}, {}, [] # Kept apart from the 17 cortical populations

    def create(self):
        """ Creates network populations and input.

        Neuronal populations and devices (recording and generators) are created.

        """
        self.__create_neuronal_populations()
        self.__create_poisson_bg_input()

    def connect(self, cfg):
        """ Connects the population and devices (recording and generators).

        Neuronal populations are connected between and within themselves,
        as well as generator devices and recording devices

        """
        
        self.__connect_poisson_bg_input()
        self.__connect_neuronal_populations(cfg)
        self.__connect_recording_devices()
        if cfg.get('thalamus', {}).get('enabled'): # Old configs have no thalamus block: off
            self.__add_thalamus(cfg)

    def build(self, t_sim, directory='standalone_build'):
        """ Compiles the network into a C++ program that simulates t_sim, in `directory`.

        Compiling happens once; every call of run_with_input() reuses the program. Scripts that may run at the same time
        need different directories: a build with another t_sim replaces the program while the other script uses it.
        """
        self.log.info('-----------------------------')
        self.log.info('Building')
        self.log.info('-----------------------------')
        self.net_run = Network(self.spike_mon, self.pops, self.Poisson_groups, self.S_Poisson,
                                self.S_ampa, self.S_gaba, self.S_nmda, self.thal_objects) # Every object must be listed here to be simulated
        self.net_run.run(t_sim) # With build_on_run=False this only records the run; nothing is simulated yet
        device.build(directory=directory, run=False)
        self.log.info('Finished building')

    def run_with_input(self, results_dir, state='spont', pert_pop=None, t_state=0*ms, t_pert=0*ms,
                       state_amp=None, amp_pops=None, pert_amp=None):
        """ Runs the compiled program once with the given external input.

        Parameters
        ----------
        results_dir: Folder for this run's raw results, relative to the build directory (one per parallel run).
        state: Network state, a key of input_states in network_parameters.py (spont, FF, FB, FF_FB).
        pert_pop: Name of the population that gets the perturbation (pert_amp), or None.
        t_state, t_pert: Times at which the state input and the perturbation switch on.
        state_amp: If given, replaces the state input amplitude of amp_pops (default: all of the state's populations).
        pert_amp: If given, replaces net_dict['pert_amp']. Amplitudes are run_args, so neither recompiles.
        """
        amp_pops = set(input_states[state]) if amp_pops is None else set(amp_pops)
        unknown = set(input_states[state]) | ({pert_pop} - {None}) | amp_pops
        unknown -= set(self.net_dict['populations'])
        assert not unknown, f'Unknown populations: {unknown}'
        assert amp_pops <= set(input_states[state]), f'No input to {amp_pops - set(input_states[state])} in state {state}'
        run_args = {}
        for name, pop in zip(self.net_dict['populations'], self.pops):
            run_args[pop.t_state] = t_state
            run_args[pop.t_pert] = t_pert
            if name in input_states[state]:
                amp, fraction = input_states[state][name]
                if state_amp is not None and name in amp_pops:
                    amp = state_amp
                I_state = np.zeros(len(pop))*pA
                I_state[:int(len(pop)*fraction)] = amp # First cells of the population, as in the original code
                run_args[pop.I_state] = I_state
            if name == pert_pop:
                run_args[pop.I_pert] = self.net_dict['pert_amp'] if pert_amp is None else pert_amp
        if self.thal_cfg is not None:
            th = self.thal_cfg
            run_args.update({self.retina.r_base: th.r_base*Hz, self.retina.r_state: th.r_state*Hz,
                             self.retina.t_state: t_state}) # Thalamic FF starts with the cortical state input
            for group in self.thal_groups.values():
                run_args.update({group.g_T: th.g_T*nS, group.ct_gain: th.ct_gain})
            for key, syns in self.thal_w.items():
                run_args.update({S.w: th[key] for S in syns})
            run_args.update({S.w: self.__tc_weight(target) for target, S in self.tc_syn.items()})
        self.log.info('Running: state %s, perturbation %s', state, pert_pop)
        device.run(results_directory=results_dir, run_args=run_args, with_output=False)

    def window_rates(self, t_start, t_end):
        """ Mean firing rate (Hz) of each population between t_start and t_end, as an array. """
        return np.array([np.sum((mon.t >= t_start) & (mon.t < t_end)) / (len(pop)*float(t_end - t_start))
                         for mon, pop in zip(self.spike_mon, self.pops)])


    def __create_neuronal_populations(self):
        """ Creates the neuronal populations with parameters defined in 'network_parameters.py'.

            Stores them in a list, pops
        """
        self.log.info('Creating neuronal populations')
        self.pops = []
        for m in np.arange(self.num_pops):
            Vth = self.neuron_dict['V_th'][m]
            Vrest = self.neuron_dict['V_reset'][m]
            V_L_i = self.neuron_dict['V_L'][m]
            C_m_i = self.neuron_dict['C_m'][m]
            g_L_i = self.neuron_dict['g_L'][m]
            population = NeuronGroup(self.net_dict['num_neurons'][m], model=self.eqs_dict['eqs_neuron'], threshold='v > v_th', # repr method to convert a Quantity object, which is a physical quantity with units, to a string that can be used in a string format expression.
                                    reset='v = v_rest', refractory=self.neuron_dict['tau_ref'][m], method='euler')
            population.v_th = Vth
            population.v_rest = Vrest
            population.v = self.neuron_dict['V_0'][m]
            population.V_L = V_L_i # Set V_l for each population as in network_parameters
            population.C_m = C_m_i # Set C_m for each population as in network_parameters
            population.g_L = g_L_i # Set g_L for each population as in network_parameters
            population.V_I = self.receptors_dict['V_I'][m] # V_I for GABA
            self.pops.append(population)

    def __create_poisson_bg_input(self):
        """ Creates Poisson background input ith parameters 
        as specified in 'network_parameters.py'.

            The same number of generators is created as neuronal populations.
            The number of neurons in each Poisson generator is equal to the
            number of neurons in the population it targets.

        """
        self.log.info('-----------------------------')
        self.log.info('Creating Poisson background input')
        self.log.info('-----------------------------')

        self.Poisson_groups = [] # List to hold Poisson background generators
        for n in np.arange(self.num_pops):
            Poisson_groups = PoissonGroup(self.net_dict['num_neurons'][n], rates=self.net_dict['bg_rate'][n])
            self.Poisson_groups.append(Poisson_groups)
    
    def __connect_neuronal_populations(self, cfg):
        """ Connects neuronal populations recurrently, with parameters
        as specified in 'network_parameters.py'.

            There are E-E, E-I, I-E and I-I connections.

        """
        self.log.info('-----------------------------')
        self.log.info('Connecting synapses')
        self.log.info('-----------------------------')

        self.S_ampa = []
        self.S_nmda = []
        self.S_gaba = []
        # Excitatory sources (index -> NMDA equation of their layer); all other populations are inhibitory (GABA)
        nmda_eqs = {1: 'eqs_s_nmda_l23', 5: 'eqs_s_nmda_l4', 9: 'eqs_s_nmda_l5', 13: 'eqs_s_nmda_l6'}
        for n, target_pop in enumerate(self.pops):
            for m, source_pop in enumerate(self.pops):
                p = self.net_dict['connect_probs'][n][m] * cfg.synaptic_density # Local copy: net_dict stays unchanged between runs
                strength = self.net_dict['synaptic_strength'][n][m]
                if p == 0 or strength == 0:
                    continue # No connection: skip it instead of building an empty Synapses object
                pops = self.net_dict['populations']
                scale = lesion_scale(pops[n], pops[m], cfg.get('lesion'))
                if scale != 1: # Skipped at 1 so the healthy network stays spike-identical
                    strength *= scale
                    self.log.info('Lesion: %s -> %s weights x%.3f', pops[m], pops[n], scale)
                if m in nmda_eqs: # Excitatory: AMPA and NMDA synapses, drawn with 0.8*p and 0.2*p
                    receptors = [('w : 1', 's_ampa_post += w', self.net_dict['proportion_AMPA'], self.S_ampa),
                                 (self.eqs_dict[nmda_eqs[m]], 'x += 1', self.net_dict['proportion_NMDA'], self.S_nmda)]
                else: # Inhibitory: GABA synapses
                    receptors = [('w : 1', 's_gaba_post += w', 1., self.S_gaba)]
                for model, on_pre, fraction, synapse_list in receptors:
                    S = Synapses(source_pop, target_pop, model=model, on_pre=on_pre, method='euler')
                    S.connect(condition='i != j' if m == n else None, p=fraction*p) # i != j prevents auto-synapses
                    S.w = cfg.global_g*strength/(self.net_dict['num_neurons'][m]*fraction*p) # Eq. 11 of Moreni et al. (2025)
                    S.delay = self.net_dict['delay']
                    synapse_list.append(S)
        self.log.info('Synapse objects: %s AMPA, %s NMDA, %s GABA', len(self.S_ampa), len(self.S_nmda), len(self.S_gaba))


    def __connect_poisson_bg_input(self):
        """ Connects generator devices as specified in 'network_parameters.py'.

            Connects Poisson background generator to each population.
        
        """
        self.log.info('Connecting Poisson background input')
        self.log.info('-----------------------------')

        self.S_Poisson = [] # List for Poisson background synapses
        for n in np.arange(self.num_pops):
            self.log.info('Connecting Poisson %s', n)
            S_Poisson = Synapses(self.Poisson_groups[n], self.pops[n], on_pre='s_ampa_ext += 1', method='euler')
            self.S_Poisson.append(S_Poisson)
            self.S_Poisson[n].connect(j='i') # Connects Poisson one-to-one

    def __add_thalamus(self, cfg):
        """ Thalamic module (plans/thalamic_alpha_design.md, section 5): one Poisson retinal input per TC cell,
        TC -> TRN, TRN -> TC and TRN -> TRN with Destexhe's (2009) conductance quanta in nS and no delays; the loop:
        TC -> L4E/L4PV/L6E/L6PV (AMPA, Eq. 11 weights, tc_delay) and L6E -> TC/TRN (s_ct, w_ct, ct_delay). """
        self.log.info('Adding the thalamus')
        th = self.thal_cfg = cfg.thalamus
        self.thal_groups = {name: ifb_group(name, n) for name, n in zip(thal_dict['populations'], thal_dict['num_neurons'])}
        tc, trn = self.thal_groups.values()
        # Retina: rates are shared variables, set per run, so thalamic states need no rebuild
        self.retina = NeuronGroup(len(tc), '''r_base : Hz (shared)
                                               r_state : Hz (shared)
                                               t_state : second (shared)''',
                                  threshold='rand() < (r_base + r_state*int(t >= t_state))*dt')

        def synapses(source, target, var, w, delay=0, **connect):
            S = Synapses(source, target, 'w : 1', on_pre=f'{var}_post += w')
            S.connect(**connect)
            S.w = w
            S.delay = delay*ms
            return S
        pop = dict(zip(self.net_dict['populations'], self.pops))
        self.global_g = cfg.global_g
        # Weights are set again per run (run_args), so only the delays need a rebuild: Brian2 fills the spike queues
        # with the delays before it applies run_args
        intra = [synapses(self.retina, tc, 's_e', th.w_ret, j='i'),
                 synapses(tc, trn, 's_e', thal_dict['g_e'], p=thal_dict['p_TC_TRN']),
                 synapses(trn, tc, 's_i', th.w_trn, p=thal_dict['p_TRN_TC']),
                 synapses(trn, trn, 's_i', th.w_trn, condition='i != j', p=thal_dict['p_TRN_TRN'])]
        # TC -> cortex; not lesioned: lesion_scale only knows cortical sources
        self.tc_syn = {target: synapses(tc, pop[target], 's_ampa', self.__tc_weight(target), th.tc_delay, p=p)
                       for target, p in thal_dict['p_TC_cortex'].items()}
        ct = [synapses(pop['L6E'], target, 's_ct', th.w_ct, th.ct_delay, p=thal_dict['p_CT']) for target in (tc, trn)]
        self.thal_w = {'w_ret': intra[:1], 'w_trn': intra[2:], 'w_ct': ct}
        self.thal_syn = intra + list(self.tc_syn.values()) + ct
        self.thal_mon = {name: SpikeMonitor(group) for name, group in self.thal_groups.items()}
        self.thal_objects = [*self.thal_groups.values(), self.retina, *self.thal_syn, *self.thal_mon.values()]

    def __tc_weight(self, target):
        """ Weight of TC -> target from Eq. 11 with the current tc_strength; AMPA only (fraction 1) """
        p = thal_dict['p_TC_cortex'][target]
        return self.global_g*self.thal_cfg.tc_strength[target]/(thal_dict['num_neurons'][0]*p)

    def __connect_recording_devices(self):
        """ Creates the spike/voltage recording devices for each population.

            It automatically connects to the population specified.

        """
        self.log.info('-----------------------------')
        self.log.info('Connecting recording devices')

        self.spike_mon = [SpikeMonitor(pop) for pop in self.pops] # Record from all neurons in each population
    
    def plot_spikes(self, raster_plots_dir):
        """ Plots raster graphs after simulation is run.

        """
        list_ex = [1, 5, 9 , 13] # Indexes corresponding to excitatory populations
        color = ''
        for i in range(len(self.pops)):
            pop = self.net_dict['populations'][i]
            if i in list_ex:
                color = '.r' # Red for excitatory
            else:
                color = '.b' # Blue for inhibitory
            plt.figure(i)
            plt.plot(self.spike_mon[i].t/ms, self.spike_mon[i].i, color, label=pop)
            xlabel('Time (ms)')
            ylabel('Neuron index')
            legend()
            plt.savefig(os.path.join(raster_plots_dir, f"5000_spikes_population_{i}.png"))
            plt.close()

    def firing_rates(self, t_sim, metrics_dir):
        """ Calculates and prints mean firing rates in spikes/s for each population.

        """
        avg_firing_rates = pd.DataFrame(columns=['Population', 'Avg Firing Rate Hz'])
        avg_firing_rates_path = os.path.join(metrics_dir, 'avg_firing_rates.csv')
        for i in range(self.num_pops):
            mean_rate = self.spike_mon[i].num_spikes/(self.net_dict['num_neurons'][i]*t_sim)
            self.log.info(f"Mean rate of population {self.net_dict['populations'][i]}: {mean_rate:.2f} Hz")

            new_row = [self.net_dict['populations'][i], f'{mean_rate:.2f}']
            avg_firing_rates.loc[len(avg_firing_rates)] = new_row
        for name, mon in self.thal_mon.items():
            mean_rate = mon.num_spikes/(len(mon.source)*t_sim)
            self.log.info(f'Mean rate of population {name}: {mean_rate:.2f} Hz')
            avg_firing_rates.loc[len(avg_firing_rates)] = [name, f'{mean_rate:.2f}']
        avg_firing_rates.to_csv(avg_firing_rates_path, index=False)
        self.log.info('Total spikes: %s', sum(mon.num_spikes for mon in self.spike_mon))

    def write_data(self, spike_times_dir):
        """ Creates files with spike data.
            For each population, create a csv file which has one column
            with the index of the neuron and the second column with
            a list containing the spike times (in ms) of that neuron.
            Saves them in a folder called Spike_times of the current run.
        """
        monitors = dict(zip(self.net_dict['populations'], self.spike_mon)) | self.thal_mon
        for name, mon in monitors.items():
            with open(f"{spike_times_dir}/{name}.csv", 'w') as csv_file:
                writer = csv.writer(csv_file)
                for neuron, times in mon.spike_trains().items():
                    writer.writerow([neuron, np.round(times/ms, 1).tolist()]) # Spike times in ms, as plain floats
