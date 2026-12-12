"""制度口径分析员：只读院内医保管理办法文件工具集，主张制度条款解释。"""
from __future__ import annotations

from .base import AnalysisNote


def analyze(case_id: str, clause_ref: str = "", **kw) -> AnalysisNote:
    return AnalysisNote(
        analyst="policy", item_id=case_id,
        claim="制度口径：优先以制度条款原文与文号解释差额",
        anchors=(clause_ref,) if clause_ref else (),
        missing_evidence=() if clause_ref else ("缺制度条款原文",),
    )
