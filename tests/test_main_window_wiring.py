"""主窗口装配后的真实选中联动：表格选行 → 三栏 + 发言抽屉。"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from settlement_impact.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _row(i: int) -> dict:
    return {
        "科室": f"测试科室{i}",
        "结算期间": "2026Q1",
        "差额（元）": f"{-120.0 * (i + 1):.2f}",
        "归因候选数": 1,
        "状态": "待核实",
        "anchors": [
            {"kind": "settlement_row", "label": "结算清单原始行", "locator": f"第{i + 6}行",
             "source_ref": "feedback.xlsx", "excerpt": "清单原始金额"},
            {"kind": "cost_row", "label": "院内成本表对应行", "locator": "第22行",
             "source_ref": "hrp.csv", "excerpt": "成本表金额"},
            {"kind": "policy_clause", "label": "制度条款原文", "locator": "§1",
             "source_ref": "医保办发〔2021〕34号", "excerpt": "条款原文"},
        ],
        "speeches": [{"analyst": "financial", "text": f"财务口径第{i}条"}],
        "verdict": {"converged": False, "conclusion": "口径分歧，交人工拍板"},
    }


def test_main_window_selection_fills_evidence_and_speech(app, monkeypatch):
    monkeypatch.setattr("settlement_impact.ui.main_window.AppConfig.from_env", lambda: type(
        "Cfg", (), {"doctor": staticmethod(lambda: {})}
    )())
    window = MainWindow()
    window.load_rows([_row(0), _row(1)])

    assert "已接线" in window.subtitle_label.text()
    assert "灰度占位" not in window.subtitle_label.text()

    index = window.table_model.index(1, 0)
    window.table.selectionModel().select(index, window.table.selectionModel().SelectionFlag.Select | window.table.selectionModel().SelectionFlag.Rows)
    app.processEvents()

    assert window._selected["科室"] == "测试科室1"
    assert "第7行" in window.evidence_panel.columns[0].findChildren(type(window.subtitle_label))[1].text()
    assert window.speech_drawer.is_expanded()
    assert "财务口径第1条" in "\n".join(
        label.text() for label in window.speech_drawer.state_host.content.findChildren(type(window.subtitle_label))
    )
