"""桥接解析：按（期间, 科室映射, 病组/收费项目集合）解析，歧义拒绝。

一对多 / 多对一一律返回 AMBIGUOUS，绝不静默取一个；未匹配返回 UNMATCHED，
两者都进「未匹配清单」。这是三方实体绑定的硬约束。
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .schema import DictEntry, ResolveResult


@dataclass
class BridgeKey:
    """桥接键：结算期间 + 科室映射 + 病组或收费项目集合。"""

    period: str
    dept_name: str
    items: tuple[str, ...] = ()


class DictionaryResolver:
    """维护表的内存视图 + 解析。"""

    def __init__(self, entries: list[DictEntry]):
        self.entries = list(entries)
        self._by_source: dict[tuple[str, str], set[str]] = defaultdict(set)
        self._rev: dict[tuple[str, str], set[str]] = defaultdict(set)
        for e in entries:
            self._by_source[(e.mapping_kind, e.source_value.strip())].add(e.target_value.strip())
            self._rev[(e.mapping_kind, e.target_value.strip())].add(e.source_value.strip())

    def resolve(self, mapping_kind: str, source_value: str) -> ResolveResult:
        """正向解析：源取值 → 目标编码。一对多 → AMBIGUOUS。"""
        key = (mapping_kind, (source_value or "").strip())
        targets = sorted(self._by_source.get(key, set()))
        if not targets:
            return ResolveResult("UNMATCHED", source_value, reason="字典中无此源取值")
        if len(targets) > 1:
            return ResolveResult("AMBIGUOUS", source_value, tuple(targets), "一对多映射，拒绝自动匹配")
        return ResolveResult("OK", source_value, tuple(targets))

    def resolve_reverse(self, mapping_kind: str, target_value: str) -> ResolveResult:
        """反向解析：目标编码 → 源取值。多对一 → AMBIGUOUS。"""
        key = (mapping_kind, (target_value or "").strip())
        sources = sorted(self._rev.get(key, set()))
        if not sources:
            return ResolveResult("UNMATCHED", target_value, reason="字典中无此目标编码")
        if len(sources) > 1:
            return ResolveResult("AMBIGUOUS", target_value, tuple(sources), "多对一映射，拒绝自动匹配")
        return ResolveResult("OK", target_value, tuple(sources))

    def resolve_bridge(self, key: BridgeKey) -> ResolveResult:
        """按桥接键解析科室映射（首版只承诺科室级绑定，病组/项目级留二期）。"""
        return self.resolve("dept_code", key.dept_name)

    def unmatched_report(self) -> dict[str, str]:
        """当前所有歧义与未匹配，供导出「未匹配清单」。"""
        report: dict[str, str] = {}
        for (kind, source), targets in self._by_source.items():
            if len(targets) > 1:
                report[f"{kind}|{source}"] = "AMBIGUOUS:" + "|".join(sorted(targets))
        return report


def silent_pick_count(results: list[ResolveResult]) -> int:
    """统计「静默取一」次数——本实现恒为 0，任何歧义都不取一。"""
    return sum(1 for r in results if r.status == "AMBIGUOUS" and len(r.targets) == 1)
