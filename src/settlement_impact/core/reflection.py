"""反思换维度重查：首轮撑不住时按口径↔科目 / 病组↔项目 / 期间↔期间边界换维度。

源机制对照 github_ref/BettaFish/InsightEngine/nodes/search_node.py::ReflectionNode
（输入必须带 paragraph_latest_state，即反思基于上一轮状态换维度）。医院侧改写：
换维度顺序固定，两轮仍撑不住则降级为字典驱动的确定性查询，产出确定结果并标注降级档。
"""
from __future__ import annotations

from dataclasses import dataclass

from .probe_plan import ControlledProbePlan

# 换维度顺序（首轮 → 反思轮 → 再反思轮）
REFLECTION_SEQUENCE: tuple[str, ...] = (
    "科室×期间",
    "病组×收费项目",
    "期间边界",
)


@dataclass(frozen=True)
class ReflectionRound:
    """一轮探查的结果：维度 + 是否撑住（有可用证据）。"""

    dimension: str
    sufficient: bool
    evidence_count: int = 0
    note: str = ""


@dataclass
class ReflectionResult:
    rounds: list[ReflectionRound]
    final_plan: ControlledProbePlan
    degraded: bool = False
    degrade_tier: str = ""

    @property
    def switched_dimension(self) -> bool:
        return len({r.dimension for r in self.rounds}) > 1

    def summary(self) -> str:
        dims = " → ".join(r.dimension for r in self.rounds)
        tail = f"（降级档 {self.degrade_tier}）" if self.degraded else ""
        return f"探查维度：{dims}；轮次 {len(self.rounds)}{tail}"


def _plan_for(dimension: str) -> ControlledProbePlan:
    return ControlledProbePlan(
        dimension=dimension,
        target="HRP 成本只读视图 + 清算反馈文件",
        expected_output="逐行勾稽差异清单",
    )


def reflect_and_retry(
    base_plan: ControlledProbePlan,
    sufficiency: dict[str, bool],
    max_rounds: int = 3,
) -> ReflectionResult:
    """按反思序列换维度重查；两轮仍撑不住则降级为确定性默认查询。

    sufficiency: 维度 → 该轮是否撑住（由调用方根据证据数判定）。
    """
    rounds: list[ReflectionRound] = []
    dims = [base_plan.dimension] + [d for d in REFLECTION_SEQUENCE if d != base_plan.dimension]
    for dim in dims[:max_rounds]:
        ok = bool(sufficiency.get(dim, False))
        rounds.append(ReflectionRound(dimension=dim, sufficient=ok,
                                      evidence_count=0 if not ok else 1))
        if ok:
            return ReflectionResult(rounds=rounds, final_plan=_plan_for(dim))

    # 撑不住 → 字典驱动的确定性默认查询（固定维度「全量逐行」）
    fallback = ControlledProbePlan(
        dimension="全量逐行", target="清算反馈文件",
        expected_output="逐行勾稽差异清单",
    )
    rounds.append(ReflectionRound(dimension="全量逐行", sufficient=True, note="确定性降级查询"))
    return ReflectionResult(
        rounds=rounds, final_plan=fallback,
        degraded=True, degrade_tier="字典驱动确定性查询",
    )
