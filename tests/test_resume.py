"""T32 断点续跑与幂等重放。"""
from settlement_impact.core.resume import BatchProgress, apply_plan, STAGES

def test_resume_skips_completed_stages():
    p = BatchProgress("B1")
    p.mark_done("C1","探查"); p.mark_done("C1","归因")
    plan = p.resume_plan(["C1"])
    assert plan["C1"] == ["装订","回写"]

def test_replay_only_target_stage():
    p = BatchProgress("B1")
    p.mark_done("C1","探查"); p.mark_done("C1","归因")
    plan = p.replay_plan(["C1"], "归因")
    assert plan["C1"] == ["归因"]

def test_resume_equals_full_run():
    # 一次跑完的基线
    baseline = {"C1": {"探查":1,"归因":2,"装订":3,"回写":4}}
    # 中断在归因后
    p = BatchProgress("B1")
    p.mark_done("C1","探查"); p.mark_done("C1","归因")
    plan = p.resume_plan(["C1"])
    recomputed = {"C1": {"装订":3,"回写":4}}
    result = apply_plan(baseline, plan, recomputed)
    assert result == baseline

def test_invalid_stage_rejected():
    import pytest
    p = BatchProgress("B1")
    with pytest.raises(ValueError):
        p.mark_done("C1","未知阶段")
