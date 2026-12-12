"""批次断点续跑与幂等重放（resume / replay）。

条目级阶段：已探查 → 已归因 → 已装订 → 已回写。resume 跳过已完成阶段；
replay 强制重跑指定阶段，其余保持不变。产出与一次跑完逐字段相等。
"""
from __future__ import annotations

from dataclasses import dataclass, field

STAGES = ("探查", "归因", "装订", "回写")


@dataclass
class ItemProgress:
    item_id: str
    completed: set[str] = field(default_factory=set)

    def done(self, stage: str) -> bool:
        return stage in self.completed

    def mark(self, stage: str) -> None:
        if stage not in STAGES:
            raise ValueError(f"未知阶段：{stage}")
        self.completed.add(stage)


@dataclass
class BatchProgress:
    batch_id: str
    items: dict[str, ItemProgress] = field(default_factory=dict)

    def progress_of(self, item_id: str) -> ItemProgress:
        return self.items.setdefault(item_id, ItemProgress(item_id))

    def resume_plan(self, total_items: list[str]) -> dict[str, list[str]]:
        """返回每个条目在 resume 时需要跑的阶段（跳过已完成）。"""
        plan: dict[str, list[str]] = {}
        for item_id in total_items:
            prog = self.progress_of(item_id)
            plan[item_id] = [s for s in STAGES if not prog.done(s)]
        return plan

    def replay_plan(self, total_items: list[str], stage: str) -> dict[str, list[str]]:
        """强制重跑指定阶段，其余已完成阶段保持不变。"""
        if stage not in STAGES:
            raise ValueError(f"未知阶段：{stage}")
        plan: dict[str, list[str]] = {}
        for item_id in total_items:
            prog = self.progress_of(item_id)
            plan[item_id] = [stage]
        return plan

    def mark_done(self, item_id: str, stage: str) -> None:
        self.progress_of(item_id).mark(stage)


def apply_plan(baseline: dict[str, object], plan: dict[str, list[str]], recomputed: dict[str, dict[str, object]]) -> dict[str, object]:
    """按计划重算：只替换需要跑的阶段字段，其余沿用基线，产出与一次跑完一致。"""
    result = dict(baseline)
    for item_id, stages in plan.items():
        if not stages:
            continue
        merged = dict(result.get(item_id, {})) if isinstance(result.get(item_id), dict) else {}
        for stage in stages:
            if stage in recomputed.get(item_id, {}):
                merged[stage] = recomputed[item_id][stage]
        result[item_id] = merged
    return result
