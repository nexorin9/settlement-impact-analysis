"""确认动作与主按钮状态：只有「已确认」条目可进回写队列。

主按钮在无可确认条目时禁用并给出禁用原因；全窗唯一主按钮，其余为幽灵按钮。
"""
from __future__ import annotations

from PySide6.QtWidgets import QPushButton

from .skeleton import ActionBar


def confirmed_count(rows: list[dict]) -> int:
    return sum(1 for r in rows if str(r.get("状态", "")) == "已确认")


def update_primary_button(bar: ActionBar, rows: list[dict]) -> tuple[bool, str]:
    """按已确认条目数更新主按钮启用态与提示。返回 (是否启用, 提示文案)。"""
    n = confirmed_count(rows)
    enabled = n > 0
    bar.primary_button.setEnabled(enabled)
    tip = f"有 {n} 条已确认条目，可确认并回写待办" if enabled else "已确认条目为 0 条，暂无可回写的待办"
    bar.primary_button.setToolTip(tip)
    return enabled, tip
