"""T11 竞争性归因：两条候选 + 待核实分流 + 可解释排序。"""
from settlement_impact.core.attribution import (
    Candidate, build_attribution, generic_candidates, score_candidate,
)

def test_two_competitive_candidates_both_pending():
    cands = [Candidate("病种结构变化", supporting=("锚A",), gaps=("无历史基线",)),
             Candidate("结算口径调整", supporting=("锚B",), gaps=("缺口径对照",))]
    r = build_attribution("C1", cands, distinguishable=False)
    assert r.is_competitive and r.lane == "待核实"
    assert all(c.gaps for c in r.candidates)

def test_score_explainable():
    strong = Candidate("A", supporting=("a","b"), gaps=())
    weak = Candidate("B", supporting=(), opposing=("x",), gaps=("g",))
    assert score_candidate(strong) > score_candidate(weak)

def test_distinguishable_keeps_one():
    cands = generic_candidates()
    r = build_attribution("C1", cands, distinguishable=True)
    assert len(r.candidates) == 1 and r.lane == "可判定"
