""" Run: python tests/test_lesion.py (or python -m pytest tests, if pytest is installed) """
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from network_main import abeta_damage, lesion_scale

RULE = {'source': 'PV', 'target': 'E', 'layers': ['L23'], 'target_layers': ['L23'], 'final_scale': 0.255}


def test_damage_schedule():
    assert abeta_damage(0) == 0 and abeta_damage(2) == 0 and abeta_damage(10) == 1
    assert abs(abeta_damage(6) - 0.50) < 0.01 # Values in plans/AD_PV_lesion_plan.md, section 4
    assert abs(abeta_damage(8) - 0.91) < 0.01


def test_rule_matching():
    lesion = {'stage': 10, 'rules': [RULE]}
    assert abs(lesion_scale('L23E', 'L23PV', lesion) - 0.255) < 1e-9
    assert lesion_scale('L4E', 'L23PV', lesion) == 1 # Other target layer
    assert lesion_scale('L23E', 'L4PV', lesion) == 1 # Other source layer
    assert lesion_scale('L23PV', 'L23PV', lesion) == 1 # Other target type
    assert lesion_scale('L23E', 'L23PV', {'stage': 0, 'rules': [RULE]}) == 1 # Healthy
    assert lesion_scale('L23E', 'L23PV', None) == 1 # Old configs have no lesion block
    any_layer = {'stage': 10, 'rules': [{'source': 'PV', 'target': 'E', 'final_scale': 0.5}]}
    assert lesion_scale('L5E', 'L6PV', any_layer) == 0.5


if __name__ == '__main__':
    test_damage_schedule()
    test_rule_matching()
    print('ok')
