"""T10 探查计划：输入校验 + SELECT-only 门禁 + 默认降级。"""
import pytest
from settlement_impact.core.probe_plan import (
    ControlledProbePlan, ProbePlanRejected, parse_plan, resolve_or_default,
    validate_controlled_plan,
)

def test_valid_plan():
    p = parse_plan({"dimension":"科室×期间","target":"hrp_cost_view","expected_output":"差异清单"})
    assert p.dimension == "科室×期间" and not p.sql

def test_invalid_dimension_rejected():
    with pytest.raises(ProbePlanRejected):
        parse_plan({"dimension":"随意维度","target":"v","expected_output":"x"})

def test_missing_fields_rejected():
    with pytest.raises(ProbePlanRejected):
        parse_plan({"dimension":"科室×期间","target":"","expected_output":"x"})

def test_non_select_sql_rejected():
    with pytest.raises(ProbePlanRejected) as e:
        parse_plan({"dimension":"科室×期间","target":"v","expected_output":"x","sql":"DELETE FROM v"})
    assert "SELECT" in str(e.value)

def test_select_sql_allowed():
    p = parse_plan({"dimension":"科室×期间","target":"v","expected_output":"x","sql":"SELECT * FROM v"})
    validate_controlled_plan(p)

def test_default_degrade_not_silent():
    p, note = resolve_or_default({"dimension":"bad"})
    assert p.dimension == "全量逐行" and "降级" in note
