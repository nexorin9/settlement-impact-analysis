#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""渲染主题样张（**真实 Qt 渲染**，不是设计稿、不是概念图）。

用途：证明 ``design-system/theme.qss`` 能被 Qt 正常解析并真正落到控件上
（QSS 语法错误、令牌缺失都会在这里暴露），同时给 ``docs/screenshots/``
留下实测渲染图。

产物：
  docs/screenshots/theme-specimen-01-controls.png  控件全景（按钮/输入/下拉/勾选/表格/页签/进度）
  docs/screenshots/theme-specimen-02-states.png    状态标签 + 加载/空/错三态

运行：
  QT_QPA_PLATFORM=offscreen python3 scripts/render_theme_specimen.py

说明：这两张是**主题样张**，用于校验令牌层；产品主屏（差异清单 + 依据三栏 +
发言抽屉）的实测截图在主界面任务里采集，两者不混用。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QStyledItemDelegate,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from settlement_impact.ui import theme  # noqa: E402

SHOTS_DIR = PROJECT_ROOT / "docs" / "screenshots"

# 样张数据：脱敏占位（科室名与流水号均为样例值，非真实业务数据）。
TABLE_HEADERS = ["科室", "结算期间", "差额（元）", "归因候选", "状态"]
TABLE_ROWS = [
    ["心血管内科", "2026Q1", "-120.00", "2", "可判定-差异"],
    ["神经内科", "2026Q1", "0.00", "1", "待核实"],
    ["骨科", "2026Q1", "0.00", "1", "待核实"],
    ["肿瘤内科", "2026Q1", "0.00", "0", "可判定-一致"],
    ["心血管内科", "2026Q1", "86.50", "2", "可判定-差异"],
]
STATUS_ROLE = {
    "可判定-差异": "diff",
    "可判定-一致": "same",
    "待核实": "unverified",
    "应排除": "excluded",
}


class _DifferenceModel(QAbstractTableModel):
    """样张用的差异清单模型（列序与导出契约一致的前几列）。"""

    def __init__(self) -> None:
        super().__init__()
        self._rows = list(TABLE_ROWS)

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802 - Qt 命名
        return len(self._rows)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: N802 - Qt 命名
        return len(TABLE_HEADERS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.DisplayRole:
            return self._rows[index.row()][index.column()]
        if role == Qt.TextAlignmentRole and index.column() == 2:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802 - Qt 命名
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return TABLE_HEADERS[section]
        return None


class _NumericDelegate(QStyledItemDelegate):
    """数值列右对齐 + 等宽数字（tabular-nums）。"""

    def initStyleOption(self, option, index):  # noqa: N802 - Qt 命名
        super().initStyleOption(option, index)
        if index.isValid() and index.column() == 2:
            option.displayAlignment = Qt.AlignRight | Qt.AlignVCenter


def _label(text: str, **props) -> QLabel:
    label = QLabel(text)
    for key, value in props.items():
        label.setProperty(key, value)
    return label


def _card() -> QWidget:
    card = QWidget()
    card.setProperty("role", "card")
    return card


def _build_controls_page() -> QWidget:
    page = QWidget()
    root = QVBoxLayout(page)
    root.setContentsMargins(24, 20, 24, 20)
    root.setSpacing(16)

    root.addWidget(_label("医保清算科室影响分析系统", role="title"))
    root.addWidget(_label("主题样张 · 由 design-system/theme.qss 真实渲染（控件全景）", role="caption"))

    summary = QWidget()
    summary.setProperty("role", "summary-bar")
    summary_layout = QHBoxLayout(summary)
    summary_layout.setContentsMargins(16, 12, 16, 12)
    summary_layout.setSpacing(32)
    for caption, value in (("合计差额（元）", "-120.00"), ("已确认", "1"), ("待核实", "2"), ("已排除", "0")):
        box = QVBoxLayout()
        box.setSpacing(2)
        box.addWidget(_label(caption, role="caption"))
        box.addWidget(_label(value, role="numeric"))
        summary_layout.addLayout(box)
    summary_layout.addStretch(1)
    root.addWidget(summary)

    card = _card()
    card_layout = QVBoxLayout(card)
    card_layout.setContentsMargins(16, 12, 16, 12)
    table = QTableView()
    table.setModel(_DifferenceModel())
    table.setItemDelegate(_NumericDelegate())
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    table.setAlternatingRowColors(False)
    table.setShowGrid(False)
    table.setMinimumHeight(220)
    card_layout.addWidget(table)
    root.addWidget(card)

    buttons = QHBoxLayout()
    buttons.setSpacing(8)
    primary = QPushButton("确认并回写待办")
    primary.setProperty("variant", "primary")
    buttons.addWidget(primary)
    buttons.addWidget(QPushButton("重新运行分析"))
    ghost = QPushButton("导出差异清单")
    ghost.setProperty("variant", "ghost")
    buttons.addWidget(ghost)
    danger = QPushButton("撤回本条")
    danger.setProperty("variant", "danger")
    buttons.addWidget(danger)
    disabled = QPushButton("回写协作平台")
    disabled.setEnabled(False)
    buttons.addWidget(disabled)
    buttons.addStretch(1)
    root.addLayout(buttons)

    form = QHBoxLayout()
    form.setSpacing(12)
    normal = QLineEdit()
    normal.setPlaceholderText("按科室或病组码筛选")
    form.addWidget(normal)
    invalid = QLineEdit("2026Q")
    invalid.setProperty("invalid", "true")
    invalid.setToolTip("结算期间格式应为 2026Q1 或 2026-01")
    form.addWidget(invalid)
    combo = QComboBox()
    combo.addItems(["全部状态", "可判定-差异", "待核实", "可判定-一致"])
    form.addWidget(combo)
    checked = QCheckBox("只看有归因候选的科室")
    checked.setChecked(True)
    form.addWidget(checked)
    form.addWidget(QCheckBox("含已排除条目"))
    root.addLayout(form)

    tabs = QTabWidget()
    tabs.addTab(_label("差异清单页签内容占位（骨架阶段）"), "差异清单")
    tabs.addTab(_label("依据三栏页签内容占位（骨架阶段）"), "依据三栏")
    root.addWidget(tabs)

    progress_caption = _label("正在按财务口径查 HRP 成本视图 …", state="loading")
    root.addWidget(progress_caption)
    progress = QProgressBar()
    progress.setRange(0, 100)
    progress.setValue(64)
    progress.setFormat("%p%")
    root.addWidget(progress)

    page.setStyleSheet("")
    return page


def _build_states_page() -> QWidget:
    page = QWidget()
    root = QVBoxLayout(page)
    root.setContentsMargins(24, 20, 24, 20)
    root.setSpacing(16)

    root.addWidget(_label("状态标签与加载 / 空 / 错三态", role="title"))
    root.addWidget(_label("主题样张 · 状态色不单独承载含义（WCAG 1.4.1），每态都带文字", role="caption"))

    status_row = QHBoxLayout()
    status_row.setSpacing(8)
    for text, role in (
        ("可判定-差异", "diff"),
        ("可判定-一致", "same"),
        ("待核实", "unverified"),
        ("应排除", "excluded"),
        ("批次提示", "info"),
    ):
        status_row.addWidget(_label(text, status=role))
    status_row.addStretch(1)
    root.addLayout(status_row)

    root.addWidget(
        _label(
            "还没有待分析的批次。把本期清算反馈放进 watch/settlement-inbox/<期间>/，"
            "托盘会自动接住并开始归因。",
            state="empty",
        )
    )
    root.addWidget(
        _label(
            "只读视图连不上：连接被拒绝（HRP_DB_HOST 无响应）。"
            "本批 12 条差异缺院内成本侧依据，已标为「待核实」，未推进任何状态。",
            state="error",
        )
    )

    loading = _label("正在按财务口径查 HRP 成本视图 …", state="loading")
    root.addWidget(loading)
    for _ in range(3):
        skeleton = QLabel("加载中的差异行占位")
        skeleton.setProperty("role", "skeleton")
        skeleton.setProperty("state", "skeleton")
        skeleton.setMinimumHeight(24)
        root.addWidget(skeleton)

    root.addStretch(1)
    return page


def _grab(widget: QWidget, name: str) -> Path:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = SHOTS_DIR / name
    widget.grab().save(str(path), "PNG")
    return path


def main() -> int:
    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app)

    controls = _build_controls_page()
    controls.resize(1080, 760)
    controls.show()
    app.processEvents()
    controls_path = _grab(controls, "theme-specimen-01-controls.png")

    states = _build_states_page()
    states.resize(1080, 520)
    states.show()
    app.processEvents()
    states_path = _grab(states, "theme-specimen-02-states.png")

    for path in (controls_path, states_path):
        print(f"样张已渲染：{path.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
