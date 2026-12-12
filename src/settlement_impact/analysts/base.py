"""分析员统一输出：AnalysisNote。

源对照 InsightEngine/agent.py::DeepSearchAgent 的多分析员并行 + MAX_CLUSTERED_RESULTS=50
资源护栏 + _deduplicate_results 去重语义。医院侧：三口径就同一笔差额举证。
"""
from __future__ import annotations

from dataclasses import dataclass, field

MAX_CLUSTERED_RESULTS = 50  # 源 agent.py 的资源护栏，原样保留


@dataclass(frozen=True)
class AnalysisNote:
    """一个分析员就一笔差额的结论 + 证据锚点。"""

    analyst: str       # financial | clinical | policy
    item_id: str
    claim: str
    anchors: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()

    @property
    def anchor_count(self) -> int:
        return len(self.anchors)


@dataclass
class DedupResult:
    """分桶去重压缩结果。"""

    notes: list[AnalysisNote]
    truncated: int = 0
    reference_counts: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return len(self.notes)


def deduplicate_and_compress(notes: list[AnalysisNote], limit: int = MAX_CLUSTERED_RESULTS) -> DedupResult:
    """按锚点分桶去重：同一锚点多口径引用保留一份并记录引用口径数；上限 50。"""
    by_anchor: dict[str, AnalysisNote] = {}
    ref_counts: dict[str, int] = {}
    for note in notes:
        for anchor in note.anchors:
            ref_counts[anchor] = ref_counts.get(anchor, 0) + 1
            by_anchor.setdefault(anchor, note)
    kept = list(by_anchor.values()) if by_anchor else list(notes)
    truncated = max(0, len(kept) - limit)
    return DedupResult(notes=kept[:limit], truncated=truncated, reference_counts=ref_counts)
