"""受控只读探查计划：结构 + 输入校验 + SELECT-only 执行门禁。

源机制对照 github_ref/BettaFish/InsightEngine/nodes/search_node.py::
FirstSearchNode.validate_input（要求 title+content，非法直接 raise）与
_get_default_search_query（解析失败回退默认查询）。医院侧改写：LLM 只生成受控
只读探查计划，实际执行仍走 sql_guard 的 SELECT-only 校验器。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..adapters.sql_guard import validate_select
from .probe import ProbePlan, ProbePlanInvalid, VALID_DIMENSIONS


class ProbePlanRejected(ProbePlanInvalid):
    """计划被拒（非法输入或非只读 SQL）。"""


@dataclass(frozen=True)
class ControlledProbePlan:
    """受控探查计划：维度 / 过滤 / 目标表 / 期望产出 / 只读 SQL（可选）。"""

    dimension: str
    target: str
    expected_output: str
    filters: tuple[str, ...] = ()
    sql: str = ""

    def to_legacy(self) -> ProbePlan:
        return ProbePlan(
            dimension=self.dimension, filters=self.filters,
            target=self.target, expected_output=self.expected_output,
        )


def validate_controlled_plan(plan: ControlledProbePlan) -> None:
    """校验计划：字段齐全 + 维度合法 + SQL（若有）必须 SELECT-only。"""
    if not plan.dimension or plan.dimension not in VALID_DIMENSIONS:
        raise ProbePlanRejected(f"探查维度非法：{plan.dimension!r}")
    if not plan.target:
        raise ProbePlanRejected("探查计划缺目标表")
    if not plan.expected_output:
        raise ProbePlanRejected("探查计划缺期望产出")
    if plan.sql:
        guard = validate_select(plan.sql)
        if not guard.allowed:
            raise ProbePlanRejected(f"非 SELECT 探查计划被拒：{guard.reason}")


def parse_plan(raw: dict) -> ControlledProbePlan:
    """由模型/调用方给出的字典构造计划并校验；非法直接拒。"""
    plan = ControlledProbePlan(
        dimension=str(raw.get("dimension", "")),
        target=str(raw.get("target", "")),
        expected_output=str(raw.get("expected_output", "")),
        filters=tuple(str(f) for f in raw.get("filters", ()) or ()),
        sql=str(raw.get("sql", "")),
    )
    validate_controlled_plan(plan)
    return plan


def resolve_or_default(raw: dict) -> tuple[ControlledProbePlan, str]:
    """计划不可用则回退确定性默认计划，并写明降级说明（不静默换口径）。"""
    try:
        return parse_plan(raw), ""
    except ProbePlanRejected as exc:
        default = ControlledProbePlan(
            dimension="全量逐行", target="清算反馈文件",
            expected_output="逐行勾稽差异清单", filters=(), sql="",
        )
        return default, f"探查计划不可用（{exc}），已降级为字典驱动的默认逐行勾稽"
