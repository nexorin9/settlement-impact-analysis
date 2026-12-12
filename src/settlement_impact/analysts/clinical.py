"""临床口径分析员：只读病组与结算视图工具集，主张病组结构解释。"""
from __future__ import annotations

from .base import AnalysisNote


def analyze(case_id: str, drg_code: str = "", settlement_row_ref: str = "", **kw) -> AnalysisNote:
    anchors = tuple(filter(None, [settlement_row_ref]))
    return AnalysisNote(
        analyst="clinical", item_id=case_id,
        claim=f"临床口径：优先以病组码 {drg_code or '未知'} 的入组与费用结构解释差额",
        anchors=anchors,
        missing_evidence=() if anchors else ("缺结算清单原始行",),
    )
