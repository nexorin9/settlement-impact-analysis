"""受控只读探查 —— 探查计划生成、输入校验、降级默认计划。

这一段对应源产品「受控探查 → 执行 → 结果装配」主路径的前半段：
计划先校验再执行；计划不可用时不硬撑，退回字典驱动的确定性默认计划，
并在探查记录里写明已降级（不静默换一个口径继续跑）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Iterable, Mapping, Sequence

from ..canonical import BatchMeta, SettlementRow

# 允许的探查维度：首轮撑不住时按 口径↔科目 / 病组↔项目 / 期间↔期间边界 换维度重来
VALID_DIMENSIONS: tuple[str, ...] = (
    "科室×期间",
    "病组×收费项目",
    "期间边界",
    "全量逐行",
)


class ProbePlanInvalid(ValueError):
    """探查计划非法。"""


@dataclass(frozen=True)
class ProbePlan:
    """探查计划：维度 / 过滤 / 目标表 / 期望产出。"""

    dimension: str
    filters: tuple[str, ...]
    target: str
    expected_output: str
    fallback: bool = False

    def describe(self) -> str:
        filt = "、".join(self.filters) if self.filters else "无"
        return f"维度={self.dimension}｜过滤={filt}｜目标={self.target}｜期望产出={self.expected_output}"


# 降级默认计划：字典驱动的确定性逐行勾稽，不依赖任何模型输出
DEFAULT_PROBE_PLAN = ProbePlan(
    dimension="全量逐行",
    filters=(),
    target="清算反馈文件",
    expected_output="逐行勾稽差异清单",
    fallback=True,
)


def validate_probe_plan(plan: ProbePlan) -> None:
    """校验探查计划；非法直接拒绝。"""
    if not plan.dimension:
        raise ProbePlanInvalid("探查计划缺少维度")
    if plan.dimension not in VALID_DIMENSIONS:
        raise ProbePlanInvalid(f"不支持的探查维度：{plan.dimension}")
    if not plan.target:
        raise ProbePlanInvalid("探查计划缺少目标表")
    if not plan.expected_output:
        raise ProbePlanInvalid("探查计划缺少期望产出")


def build_probe_plan(spec: Mapping[str, object]) -> ProbePlan:
    """由调用方给出的规格构造探查计划；非法即拒（记 PROBE_PLAN_INVALID）。"""
    plan = ProbePlan(
        dimension=str(spec.get("dimension", "")),
        filters=tuple(str(f) for f in spec.get("filters", ()) or ()),
        target=str(spec.get("target", "")),
        expected_output=str(spec.get("expected_output", "")),
    )
    validate_probe_plan(plan)
    return plan


def resolve_probe_plan(spec: Mapping[str, object]) -> tuple[ProbePlan, str]:
    """计划不可用时降级到确定性默认计划，返回 (计划, 说明)。

    降级不是静默换口径：说明里写明「已降级」，并进入运行摘要。
    """
    try:
        return build_probe_plan(spec), ""
    except ProbePlanInvalid as exc:
        return DEFAULT_PROBE_PLAN, f"探查计划不可用（{exc}），已降级为字典驱动的确定性逐行勾稽"


@dataclass
class ProbeResult:
    """探查执行结果：命中行 + 按维度聚合的盘点 + 降级说明。"""

    plan: ProbePlan
    rows: list[SettlementRow]
    buckets: dict[str, dict[str, object]] = field(default_factory=dict)
    note: str = ""

    @property
    def scanned(self) -> int:
        return len(self.rows)

    def bucket_summary(self) -> str:
        parts = []
        for key in sorted(self.buckets):
            item = self.buckets[key]
            parts.append(f"{key}：{item['count']} 条 / 合计 {item['total']}")
        return "；".join(parts)


def _match(row: SettlementRow, meta: BatchMeta, filters: Sequence[str]) -> bool:
    for flt in filters:
        if "=" not in flt:
            continue
        key, _, value = flt.partition("=")
        key, value = key.strip(), value.strip()
        if key == "结算期间" and row.period != value:
            return False
        if key == "科别" and row.dept_name != value:
            return False
    return True


def run_probe(
    rows: Iterable[SettlementRow],
    meta: BatchMeta,
    plan: ProbePlan,
    note: str = "",
) -> ProbeResult:
    """执行探查：按计划过滤行，并按「科室×期间」盘点金额合计。"""
    scoped = [r for r in rows if _match(r, meta, plan.filters)]
    buckets: dict[str, dict[str, object]] = {}
    for row in scoped:
        key = f"{row.dept_name}×{row.period}"
        item = buckets.setdefault(key, {"count": 0, "total": Decimal("0")})
        item["count"] = int(item["count"]) + 1
        item["total"] = Decimal(item["total"]) + row.total_amount  # type: ignore[operator]
    return ProbeResult(plan=plan, rows=scoped, buckets=buckets, note=note)
