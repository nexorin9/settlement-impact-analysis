"""T24 业务状态机：合法/非法迁移 + 模型不得推进状态。"""
import pytest
from settlement_impact.core.statemachine import (
    BusinessStateMachine, StateMachineError, UNVERIFIED, PENDING,
    CONFIRMED, EXCLUDED, WRITTEN_BACK, legal_paths,
)

def test_legal_happy_path():
    sm = BusinessStateMachine()
    sm.transition(PENDING, "system", "规则判定")
    sm.transition(CONFIRMED, "医保办专员", "逐条人工确认")
    sm.transition(WRITTEN_BACK, "系统", "回写回执")
    assert sm.state == WRITTEN_BACK and len(sm.history)==3

def test_illegal_jump_rejected_no_history():
    sm = BusinessStateMachine()
    with pytest.raises(StateMachineError) as e:
        sm.transition(WRITTEN_BACK, "system", "跳级")
    assert e.value.code == "ILLEGAL_TRANSITION"
    assert sm.state == UNVERIFIED and len(sm.history)==0

def test_unverified_to_confirmed_rejected():
    sm = BusinessStateMachine()
    with pytest.raises(StateMachineError):
        sm.transition(CONFIRMED, "x", "无依据")

def test_model_can_only_reach_pending():
    sm = BusinessStateMachine()
    sm.transition(PENDING, "model", "归因", actor_kind="model")
    assert sm.state == PENDING
    with pytest.raises(StateMachineError) as e:
        sm.transition(CONFIRMED, "model", "模型确认", actor_kind="model")
    assert "人工确认" in str(e.value)

def test_operator_required():
    sm = BusinessStateMachine()
    with pytest.raises(StateMachineError):
        sm.transition(PENDING, "", "依据")

def test_legal_paths_documented():
    paths = legal_paths()
    assert set(paths[UNVERIFIED]) == {PENDING, EXCLUDED}
    assert paths[WRITTEN_BACK] == []
