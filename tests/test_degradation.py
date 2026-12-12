"""T27 四段降级：每段有产物且不推进状态。"""
from settlement_impact.core.degrade import (
    ALL_TIERS, degrade_forum, degrade_json, degrade_missing_data, degrade_probe,
)

def test_four_tiers_all_artifacts():
    arts = [degrade_probe(), degrade_forum(3), degrade_json(), degrade_missing_data("心血管内科")]
    assert {a.tier for a in arts} == set(ALL_TIERS)
    assert all(a.artifact for a in arts)

def test_no_state_advanced():
    for a in [degrade_probe(), degrade_forum(1), degrade_json(), degrade_missing_data()]:
        assert a.state == "待核实" and a.state_advanced is False

def test_missing_data_no_guess():
    a = degrade_missing_data("骨科")
    assert "不猜成本" in a.describe() and "缺数据" in a.tier
