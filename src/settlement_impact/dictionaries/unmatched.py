"""未匹配清单导出 + 院内维护表回填 + 重解析闭环。

未匹配清单 → 院内维护表 → 回填 → 重新解析，做成闭环产物；导出 CSV 可直接发信息科维护。
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from .loader import load_dict_csv
from .resolver import DictionaryResolver
from .schema import DictEntry


@dataclass
class UnmatchedItem:
    """一条未匹配/歧义条目。"""

    raw_value: str
    period: str
    occurrences: int
    status: str  # UNMATCHED | AMBIGUOUS
    suggested: tuple[str, ...] = ()
    mapping_kind: str = "dept_code"
    new_value: str = ""  # 回填后的取值


@dataclass
class RoundtripResult:
    """回填闭环结果：未匹配条目数下降，歧义不被静默取一。"""

    before: int
    after: int
    reclassified: list[UnmatchedItem] = field(default_factory=list)
    still_unmatched: list[UnmatchedItem] = field(default_factory=list)

    @property
    def improved(self) -> bool:
        return self.after < self.before

    def summary(self) -> str:
        return f"未匹配/歧义 {self.before} → {self.after}；重分类 {len(self.reclassified)} 条"


def export_unmatched_csv(items: list[UnmatchedItem], path: str | Path) -> Path:
    """导出未匹配清单：原始取值 / 期间 / 出现次数 / 建议候选 / 状态。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["原始取值", "期间", "出现次数", "建议映射候选", "状态", "院内回填值"])
        for it in items:
            w.writerow([
                it.raw_value, it.period, it.occurrences,
                "|".join(it.suggested), it.status, it.new_value,
            ])
    return p


def _build_resolver(entries: list[DictEntry]) -> DictionaryResolver:
    return DictionaryResolver(entries)


def roundtrip(
    items: list[UnmatchedItem],
    original_entries: list[DictEntry],
    maintenance_csv: str | Path,
) -> RoundtripResult:
    """读回院内维护表并重算未匹配清单。

    回填表提供「原始取值 → 院内回填值」映射；回填后歧义条目转可判定或明确列为
    「院内确认后仍无法映射」。任何歧义都不静默取一。
    """
    report = load_dict_csv(maintenance_csv)
    backfill: dict[str, str] = {}
    for e in report.entries:
        backfill[e.source_value.strip()] = e.target_value.strip()

    before = len(items)
    resolver = _build_resolver(original_entries + report.entries)
    reclassified: list[UnmatchedItem] = []
    still: list[UnmatchedItem] = []
    for it in items:
        new_value = backfill.get(it.raw_value, it.new_value)
        if not new_value:
            still.append(it)
            continue
        # 回填表的 source_value 即原始取值，resolver 已含该条目：正向解析原始取值
        result = resolver.resolve(it.mapping_kind, it.raw_value)
        if result.ok and len(result.targets) == 1:
            reclassified.append(
                UnmatchedItem(it.raw_value, it.period, it.occurrences, "OK",
                              result.targets, it.mapping_kind, new_value)
            )
        else:
            # 回填后仍歧义/无映射：明确列出，绝不静默取一
            still.append(
                UnmatchedItem(it.raw_value, it.period, it.occurrences,
                              "院内确认后仍无法映射" if result.status == "UNMATCHED" else result.status,
                              result.targets, it.mapping_kind, new_value)
            )
    return RoundtripResult(before=before, after=len(still),
                           reclassified=reclassified, still_unmatched=still)
