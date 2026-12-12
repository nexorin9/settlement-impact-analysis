"""顶部摘要条：合计差额 + 已确认 / 待核实 / 已排除 四个数，走 tabular-nums。

状态标签用语义四色令牌（通过 QSS 属性，不在代码里写色值）。
"""
from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import QWidget

from .skeleton import SUMMARY_METRICS, SummaryBar
from .theme import apply_numeric_feature


def update_summary(
    bar: SummaryBar,
    total_diff: Decimal,
    confirmed: int,
    pending: int,
    excluded: int,
) -> dict[str, str]:
    """把真实计数写进摘要条，返回写入值便于测试断言。"""
    values = {
        SUMMARY_METRICS[0]: f"{total_diff:,.2f}",
        SUMMARY_METRICS[1]: str(confirmed),
        SUMMARY_METRICS[2]: str(pending),
        SUMMARY_METRICS[3]: str(excluded),
    }
    for caption, label in bar.values.items():
        text = values.get(caption, "")
        label.setText(text)
        apply_numeric_feature(label.font())  # 数值列 tabular-nums
    return values


def counts_from_rows(rows: list[dict]) -> tuple[Decimal, int, int, int]:
    """从差异清单行计算四个摘要数。"""
    total = Decimal("0")
    confirmed = pending = excluded = 0
    for r in rows:
        try:
            total += Decimal(str(r.get("差额（元）", 0) or 0))
        except Exception:
            pass
        state = str(r.get("状态", ""))
        if state == "已确认":
            confirmed += 1
        elif state == "待核实":
            pending += 1
        elif state in ("已排除", "应排除"):
            excluded += 1
    return total, confirmed, pending, excluded
