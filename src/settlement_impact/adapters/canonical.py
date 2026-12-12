"""统一内部结构的适配层视图。

真源在 ``settlement_impact.canonical``；本模块只做 re-export 并补一个批次容器，
避免「第二个结构真源」——三种取数形态归一后逐字段相等，指的就是这些 dataclass。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..canonical import (  # noqa: F401
    FEE_CATEGORIES,
    LIST_NO,
    Basis,
    BatchMeta,
    CostRow,
    EvidenceAnchor,
    PolicyClause,
    SettlementRow,
)


@dataclass
class SettlementBatch:
    """一次取数的完整结果：元数据 + 归一行 + 问题清单。"""

    meta: BatchMeta
    rows: list[SettlementRow] = field(default_factory=list)
    issues: list = field(default_factory=list)


@dataclass
class CostBatch:
    """成本侧取数结果：归一成本行 + 问题清单 + 数据来源标记。"""

    rows: list[CostRow] = field(default_factory=list)
    issues: list = field(default_factory=list)
    source: str = ""  # file_snapshot | hrp_view | vendor_api

    def degraded(self) -> bool:
        """来源不可用时为空且带问题清单，调用方据此标「待核实（缺数据）」。"""
        return not self.rows and bool(self.issues)
