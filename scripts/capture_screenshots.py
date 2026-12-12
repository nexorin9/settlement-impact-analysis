#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集真实运行截图：满数据 / 空态 / 错态 / 加载态 × 1440 / 1024 / 768 三视口。

QT_QPA_PLATFORM=offscreen 下真实启动主窗口并注入数据，QWidget.grab() 抓图，
禁止用设计稿/示意图冒充实测截图。截图前金标准回归必须全绿（由命令前置保证）。

运行：
  QT_QPA_PLATFORM=offscreen python3 scripts/capture_screenshots.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# 截图用占位配置，只让启动自检显示「已接线」；不落任何真实凭据。
for _key in (
    "HRP_DB_HOST", "HRP_DB_USER", "HRP_DB_PASSWORD", "HRP_DB_NAME",
    "COLLAB_BASE_URL", "COLLAB_TOKEN", "MODEL_BASE_URL", "MODEL_NAME",
):
    os.environ.setdefault(_key, "screenshot-placeholder")

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from settlement_impact.ui import theme  # noqa: E402
from settlement_impact.ui.main_window import MainWindow  # noqa: E402

SHOTS_DIR = PROJECT_ROOT / "docs" / "screenshots"

VIEWPORTS = ((1440, 900), (1024, 768), (768, 1024))

ANCHORS = [
    {"kind": "settlement_row", "label": "结算清单原始行", "locator": "第6行",
     "source_ref": "settlement_feedback_sample.xlsx", "excerpt": "心血管内科 CV13 金额合计 1200.00"},
    {"kind": "cost_row", "label": "院内成本表对应行", "locator": "第22-31行",
     "source_ref": "cost_side_hrp_export.csv", "excerpt": "床位费 300.00 + ... 小计 1080.00"},
    {"kind": "policy_clause", "label": "制度条款原文", "locator": "§1",
     "source_ref": "医保办发〔2021〕34号", "excerpt": "14 类费用分区，与医疗收费票据口径一致"},
]


def full_rows() -> list[dict]:
    """构造满数据批次（脱敏占位）。"""
    rows = []
    for i in range(12):
        state = ["待核实", "已确认", "已排除"][i % 3]
        rows.append({
            "科室": ["心血管内科", "呼吸内科", "普外科", "骨科"][i % 4],
            "结算期间": "2026Q1",
            "差额（元）": f"{-120.00 * (i+1):.2f}",
            "归因候选数": i % 3 + 1,
            "状态": state,
            "anchors": ANCHORS,
            "speeches": [
                {"analyst": "financial", "text": "财务口径：成本侧发生额低 120 元"},
                {"analyst": "clinical", "text": "临床口径：病组结构无异常"},
                {"analyst": "policy", "text": "制度口径：条款 §1 费用分区"},
            ],
            "verdict": {"converged": False, "conclusion": "口径分歧，交人工拍板"},
        })
    return rows


def grab(window: MainWindow, name: str) -> Path:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = SHOTS_DIR / name
    window.grab().save(str(path), "PNG")
    return path


def main() -> int:
    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app)
    window = MainWindow()
    window.resize(*VIEWPORTS[0])
    window.show()
    app.processEvents()

    produced: list[Path] = []

    # 满数据 1440
    window.load_rows(full_rows())
    app.processEvents()
    produced.append(grab(window, "main-full-1440x900.png"))

    # 选中第一行 → 三栏 + 抽屉（整行选择，确保触发联动）
    idx = window.table_model.index(0, 0)
    flags = window.table.selectionModel().SelectionFlag
    window.table.selectionModel().select(idx, flags.Select | flags.Rows)
    app.processEvents()
    assert "已接线" in window.subtitle_label.text(), "副标题仍为灰度占位"
    assert window._selected is not None, "选行未联动"
    assert "第6行" in "".join(
        label.text() for label in window.evidence_panel.columns[0].findChildren(QLabel)
    ), "依据三栏未填入锚点"
    assert window.speech_drawer.is_expanded(), "发言抽屉未随选行展开"
    produced.append(grab(window, "main-evidence-1440x900.png"))

    # 空态
    window.load_rows([])
    app.processEvents()
    produced.append(grab(window, "main-empty-1440x900.png"))

    # 错态（断开只读视图 → 配置缺失提示）
    window.set_panel_state("difference", "error")
    window.difference_panel.state_host.overlay.setText(
        "只读视图连不上：HRP_DB_HOST 未配置；本批 3 条差异缺院内成本侧依据，已标待核实（缺数据）"
    )
    app.processEvents()
    produced.append(grab(window, "main-error-1440x900.png"))

    # 加载态
    window.set_panel_state("difference", "loading")
    window.difference_panel.state_host.overlay.setText("三口径分析员受控探查中：已完成 8/24 条，正在换维度重查…")
    app.processEvents()
    produced.append(grab(window, "main-loading-1440x900.png"))

    # 三档视口（满数据）
    window.set_panel_state("difference", "default")
    window.load_rows(full_rows())
    for w, h in VIEWPORTS:
        window.resize(w, h)
        app.processEvents()
        produced.append(grab(window, f"main-viewport-{w}x{h}.png"))

    for p in produced:
        print(f"实测截图：{p.relative_to(PROJECT_ROOT)}")
    print(f"共 {len(produced)} 张（四态 + 三视口）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
