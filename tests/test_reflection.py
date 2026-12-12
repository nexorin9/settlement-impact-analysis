"""T10 反思换维度重查：维度切换 + 确定性降级。"""
from settlement_impact.core.probe_plan import ControlledProbePlan
from settlement_impact.core.reflection import reflect_and_retry, REFLECTION_SEQUENCE

def base():
    return ControlledProbePlan("科室×期间","v","差异清单")

def test_switch_dimension_when_first_fails():
    r = reflect_and_retry(base(), {"科室×期间":False,"病组×收费项目":True})
    assert r.switched_dimension
    assert r.rounds[1].dimension == "病组×收费项目"
    assert not r.degraded

def test_two_rounds_fail_then_deterministic_downgrade():
    r = reflect_and_retry(base(), {d:False for d in REFLECTION_SEQUENCE})
    assert r.degraded and r.degrade_tier == "字典驱动确定性查询"
    assert r.final_plan.dimension == "全量逐行"
    assert "降级档" in r.summary()

def test_first_sufficient_no_switch():
    r = reflect_and_retry(base(), {"科室×期间":True})
    assert not r.switched_dimension and not r.degraded
