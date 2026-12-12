"""依据三栏并排：结算清单原始行 / 院内成本表对应行 / 制度条款原文（含文号）。

选中一行差异后，三栏填入该差异的三处锚点，每栏可点回行号与条款号。
"""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from .skeleton import EVIDENCE_COLUMNS, EvidencePanel
from .theme import token_value, load_tokens
from .skeleton import px


def fill_evidence(panel: EvidencePanel, anchors: dict[str, dict[str, str]]) -> dict[str, str]:
    """按锚点 kind 填三栏。每栏显示 label + 定位 + 原文摘录。"""
    kind_by_column = {
        EVIDENCE_COLUMNS[0]: "settlement_row",
        EVIDENCE_COLUMNS[1]: "cost_row",
        EVIDENCE_COLUMNS[2]: "policy_clause",
    }
    panel.state_host.set_state("default")  # 显示三栏内容，隐藏覆盖层
    shown: dict[str, str] = {}
    for column, label_text in zip(panel.columns, EVIDENCE_COLUMNS):
        # 清掉骨架期占位提示，以及上一次选中留下的正文，避免重复堆叠
        for i in reversed(range(column.layout().count())):
            child = column.layout().itemAt(i).widget()
            if not isinstance(child, QLabel):
                continue
            if child.property("state") == "empty" or child.property("role") == "evidence-body":
                child.setParent(None)
                child.deleteLater()
        a = anchors.get(kind_by_column[label_text], {})
        text = (
            f"{a.get('label', '缺依据')}\n"
            f"定位：{a.get('locator', '—')}\n"
            f"来源：{a.get('source_ref', '—')}\n"
            f"{a.get('excerpt', '（该处依据缺失，条目已标待核实）')}"
        )
        body = QLabel(text)
        body.setWordWrap(True)
        body.setProperty("role", "evidence-body")
        body.setProperty("state", "loading" if not a else "default")
        column.layout().insertWidget(1, body)
        shown[label_text] = text
    return shown


def anchors_from_finding(finding: dict) -> dict[str, dict[str, str]]:
    """从一条差异 dict 提取三处锚点（键为 kind）。"""
    out: dict[str, dict[str, str]] = {}
    for a in finding.get("anchors", []):
        kind = a.get("kind", "")
        out[kind] = {
            "label": a.get("label", ""),
            "locator": a.get("locator", ""),
            "source_ref": a.get("source_ref", ""),
            "excerpt": a.get("excerpt", ""),
        }
    return out
