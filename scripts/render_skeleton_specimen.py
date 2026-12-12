#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""渲染主屏骨架样张（**真实 Qt 渲染**，不是设计稿、不是概念图）。

用途：证明骨架真能跑起来 —— QSS 规则落到控件上、图标渲得出、七态切得动。
骨架期没有业务数据，图里是灰度占位；产品主屏的实测截图在收尾任务采集。

产物：
  docs/screenshots/skeleton-01-main.png       主屏骨架（默认态，1440x900）
  docs/screenshots/skeleton-02-states.png     加载 / 空 / 错三态

运行：
  QT_QPA_PLATFORM=offscreen python3 scripts/render_skeleton_specimen.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from settlement_impact.ui import skeleton, theme  # noqa: E402

SHOTS_DIR = PROJECT_ROOT / "docs" / "screenshots"


def _grab(widget, name: str) -> Path:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = SHOTS_DIR / name
    widget.grab().save(str(path), "PNG")
    return path


def main() -> int:
    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app)

    window = skeleton.SkeletonWindow()
    window.resize(1440, 900)
    window.show()
    app.processEvents()
    main_path = _grab(window, "skeleton-01-main.png")

    # 三态：差异清单区加载中、依据三栏空态、发言抽屉错态。
    window.set_panel_state("difference", "loading")
    window.set_panel_state("evidence", "empty")
    window.set_panel_state("speech", "error")
    window.speech_drawer.set_expanded(True)
    app.processEvents()
    states_path = _grab(window, "skeleton-02-states.png")

    for path in (main_path, states_path):
        print(f"骨架样张已渲染：{path.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
