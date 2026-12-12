"""T26 发言缓冲阈值 5 + 主持裁决 + 纯监控降级。"""
from settlement_impact.analysts.base import AnalysisNote
from settlement_impact.forum.buffer import Speech, SpeechBuffer, HOST_SPEECH_THRESHOLD
from settlement_impact.forum.moderator import moderate

def test_threshold_5_triggers():
    buf = SpeechBuffer()
    fired = [buf.add(Speech("financial","C1",f"发言{i}")) for i in range(6)]
    assert HOST_SPEECH_THRESHOLD == 5
    assert fired[4] is True and fired[5] is False
    assert buf.trigger_points["C1"] == 5

def test_converged_when_shared_anchor():
    notes = [AnalysisNote(a,"C1","x",("shared",)) for a in ("financial","clinical","policy")]
    v = moderate("C1", notes, host_available=True)
    assert v.converged

def test_divergence_goes_pending():
    notes = [AnalysisNote("financial","C1","x",("cost-1",),("缺临床证据",)),
             AnalysisNote("clinical","C1","y",("drg-1",))]
    v = moderate("C1", notes, host_available=True)
    assert not v.converged
    assert "待核实" in v.describe()

def test_host_unavailable_no_fake_convergence():
    notes = [AnalysisNote(a,"C1","x",("shared",)) for a in ("financial","clinical")]
    v = moderate("C1", notes, host_available=False)
    assert not v.converged and "不产生虚假收敛" in v.describe()
    assert v.degrade_tier == "纯监控降级"
