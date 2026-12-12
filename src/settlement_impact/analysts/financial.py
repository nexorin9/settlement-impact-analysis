"""财务口径分析员：只读 HRP 成本视图工具集，主张成本侧口径解释。"""
from __future__ import annotations

from .base import AnalysisNote


def analyze(case_id: str, cost_rows: list[dict] | None = None, **kw) -> AnalysisNote:
    anchors: list[str] = []
    for r in (cost_rows or []):
        ref = f"cost_row:{r.get('凭证号','')}:{r.get('科目编码','')}"
        anchors.append(ref)
    return AnalysisNote(
        analyst="financial", item_id=case_id,
        claim="财务口径：优先以会计科目发生额与成本凭证解释差额",
        anchors=tuple(dict.fromkeys(anchors)),
        missing_evidence=() if cost_rows else ("缺院内成本侧依据",),
    )
