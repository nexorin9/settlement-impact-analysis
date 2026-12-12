"""主持人裁决 + 纯监控降级：输出收敛结论或分歧点 + 各自缺什么证据。

源对照 ForumEngine/monitor.py::LogMonitor（阈值 5）+ llm_host.py::ForumHost。
模块顶部 HOST_AVAILABLE 分支决定走主持还是纯监控——主持端点不可达时不假装收敛。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..analysts.base import AnalysisNote
from .buffer import Speech

HOST_AVAILABLE = True  # 运行时可由降级开关置 False


@dataclass(frozen=True)
class VerdictSpeech:
    """主持人裁决结论。"""

    item_id: str
    converged: bool
    conclusion: str
    divergences: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    degrade_tier: str = ""

    def describe(self) -> str:
        if self.converged:
            return f"[收敛] {self.conclusion}"
        return f"[分歧/待核实] {self.conclusion}；缺口：" + "、".join(self.missing_evidence)


def moderate(
    item_id: str,
    notes: list[AnalysisNote],
    host_available: bool = HOST_AVAILABLE,
) -> VerdictSpeech:
    """三口径发言汇总 → 裁决。不可达时纯监控降级，分歧全部落待核实。"""
    if not host_available:
        return VerdictSpeech(
            item_id=item_id, converged=False,
            conclusion="主持端点不可达，降级为纯监控模式，不产生虚假收敛",
            divergences=tuple(sorted({n.analyst for n in notes})),
            missing_evidence=tuple(dict.fromkeys(
                m for n in notes for m in n.missing_evidence
            )) or ("主持端点不可达",),
            degrade_tier="纯监控降级",
        )

    claims = {n.analyst: n.claim for n in notes}
    anchors = {n.analyst: n.anchors for n in notes}
    # 收敛判据：三个口径引用了同一锚点（有共同行级证据支撑）
    all_anchors = [a for n in notes for a in n.anchors]
    common = set(all_anchors) if all_anchors else set()
    for n in notes:
        common &= set(n.anchors)
    if len(notes) >= 2 and common:
        return VerdictSpeech(
            item_id=item_id, converged=True,
            conclusion="三口径就同一行级锚点达成一致：" + "；".join(f"{k}:{v}" for k, v in sorted(claims.items())),
            divergences=(),
            missing_evidence=tuple(dict.fromkeys(m for n in notes for m in n.missing_evidence)),
        )
    return VerdictSpeech(
        item_id=item_id, converged=False,
        conclusion="口径分歧，交人工拍板；" + "；".join(f"{k}:{v}" for k, v in sorted(claims.items())),
        divergences=tuple(sorted(claims)),
        missing_evidence=tuple(dict.fromkeys(m for n in notes for m in n.missing_evidence)) or ("缺共同行级证据",),
    )
