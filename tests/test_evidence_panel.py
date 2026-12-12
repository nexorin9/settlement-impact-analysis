"""T43 三栏 + 抽屉 + 唯一主按钮。"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from PySide6.QtWidgets import QApplication

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])

ANCHORS = [
    {"kind":"settlement_row","label":"结算清单原始行","locator":"第6行","source_ref":"f.xlsx","excerpt":"心梗 1000元"},
    {"kind":"cost_row","label":"院内成本表对应行","locator":"第22-31行","source_ref":"cost.csv","excerpt":"床位费 880元"},
    {"kind":"policy_clause","label":"制度条款原文","locator":"§1","source_ref":"医保办发〔2021〕34号","excerpt":"14类费用分区"},
]

def test_fill_evidence_three_columns(app):
    from settlement_impact.ui.skeleton import EvidencePanel
    from settlement_impact.ui.evidence_panel import fill_evidence, anchors_from_finding
    panel = EvidencePanel()
    finding = {"anchors": ANCHORS}
    shown = fill_evidence(panel, anchors_from_finding(finding))
    assert len(shown) == 3
    assert any("第6行" in v for v in shown.values())

def test_fill_speech_shows_verdict(app):
    from settlement_impact.ui.skeleton import SpeechDrawer
    from settlement_impact.ui.speech_drawer import fill_speech
    d = SpeechDrawer()
    text = fill_speech(d, [{"analyst":"financial","text":"成本口径"}],
                       {"converged":False,"conclusion":"分歧，待核实"})
    assert "financial" in text and "待核实" in text and d.is_expanded()

def test_primary_button_enabled_only_with_confirmed(app):
    from settlement_impact.ui.skeleton import ActionBar
    from settlement_impact.ui.actions import update_primary_button
    bar = ActionBar()
    enabled, tip = update_primary_button(bar, [{"状态":"待核实"}])
    assert not enabled and "0 条" in tip
    enabled, tip = update_primary_button(bar, [{"状态":"已确认"}])
    assert enabled and "1 条" in tip
