"""判定内核骨架：四值判定 + 三分流 + 可组合规则算子。

四值判定：可判定-差异 / 可判定-一致 / 待核实 / 应排除。
三分流：可判定 / 待核实 / 应排除。
规则算子是可组合的函数，每个算子自带 basis（文件 + 文号 + 条款 + 原文摘录）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable

from ..canonical import Basis, BatchMeta, EvidenceAnchor, SettlementRow

VERDICT_DIFFERENT = "可判定-差异"
VERDICT_CONSISTENT = "可判定-一致"
VERDICT_PENDING = "待核实"
VERDICT_EXCLUDED = "应排除"

LANE_DECIDABLE = "可判定"
LANE_PENDING = "待核实"
LANE_EXCLUDED = "应排除"

VERDICT_TO_LANE: dict[str, str] = {
    VERDICT_DIFFERENT: LANE_DECIDABLE,
    VERDICT_CONSISTENT: LANE_DECIDABLE,
    VERDICT_PENDING: LANE_PENDING,
    VERDICT_EXCLUDED: LANE_EXCLUDED,
}


@dataclass
class RuleOutcome:
    """规则算子的输出。"""

    triggered: bool
    verdict: str
    basis: Basis
    reason: str
    gaps: tuple[str, ...] = ()
    rule_id: str = ""
    basis_note: str = ""  # 依据强度提示（如「勾稽式与容差为经验推断」），与判定缺口分开记


@dataclass
class Verdict:
    """一条判定结果（未附锚点）。"""

    rule_id: str
    verdict: str
    basis: Basis
    reason: str
    anchors: tuple[EvidenceAnchor, ...] = ()
    gaps: tuple[str, ...] = ()

    @property
    def lane(self) -> str:
        return VERDICT_TO_LANE[self.verdict]

    @property
    def is_decidable(self) -> bool:
        return self.lane == LANE_DECIDABLE


RuleOperator = Callable[[SettlementRow, BatchMeta], RuleOutcome]

_REGISTRY: dict[str, RuleOperator] = {}


def register_rule(rule_id: str):
    """把规则算子登记到内核，算子按 id 组合执行。"""

    def decorator(fn: RuleOperator) -> RuleOperator:
        _REGISTRY[rule_id] = fn
        return fn

    return decorator


def get_operator(rule_id: str) -> RuleOperator:
    return _REGISTRY[rule_id]


def rule_ids() -> list[str]:
    return sorted(_REGISTRY)


def run_rules(
    row: SettlementRow,
    meta: BatchMeta,
    order: Iterable[str],
) -> list[RuleOutcome]:
    """按给定顺序跑规则算子，返回全部结果（未命中的也会返回，供取舍）。"""
    outcomes: list[RuleOutcome] = []
    for rule_id in order:
        outcome = _REGISTRY[rule_id](row, meta)
        outcome.rule_id = rule_id
        outcomes.append(outcome)
    return outcomes
