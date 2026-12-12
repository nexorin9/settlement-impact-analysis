"""竞争性归因：同一笔差异给出多个候选原因，各带支持/反对证据与缺口，由人拍板。

这是商业对标楔子——规则枚举既不全也不排序，模型生成并排序竞争性解释；无法区分的
标「待核实」进人工确认队列，不硬判。
"""
from __future__ import annotations

from dataclasses import dataclass, field

PENDING_LANE = "待核实"


@dataclass
class Candidate:
    """一个归因候选。"""

    reason: str
    supporting: tuple[str, ...] = ()
    opposing: tuple[str, ...] = ()
    gaps: tuple[str, ...] = ()
    score: float = 0.0

    def describe(self) -> str:
        return (f"{self.reason}（score={self.score:.2f}｜支持 {len(self.supporting)}｜"
                f"反对 {len(self.opposing)}｜缺口 {len(self.gaps)}）")


@dataclass
class AttributionResult:
    item_id: str
    candidates: list[Candidate] = field(default_factory=list)
    lane: str = PENDING_LANE

    @property
    def is_competitive(self) -> bool:
        return len(self.candidates) >= 2

    def summary(self) -> str:
        return f"{self.item_id}：{len(self.candidates)} 个竞争性候选，全部 {self.lane}"


def score_candidate(c: Candidate, in_manual_queue: bool = True) -> float:
    """排序分：支持锚点越多越高，缺口/反对越多越低；在人工队列者微调。"""
    return len(c.supporting) * 2.0 - len(c.opposing) * 1.0 - len(c.gaps) * 0.5 + (0.1 if in_manual_queue else 0.0)


def build_attribution(
    item_id: str,
    candidates: list[Candidate],
    distinguishable: bool = False,
) -> AttributionResult:
    """生成竞争性归因；不可区分时全部保留并列并标待核实。"""
    for c in candidates:
        c.score = score_candidate(c)
    ranked = sorted(candidates, key=lambda c: -c.score)
    if not distinguishable:
        # 无法区分：保留并列，不硬判，全部进人工确认队列
        return AttributionResult(item_id=item_id, candidates=ranked, lane=PENDING_LANE)
    return AttributionResult(item_id=item_id, candidates=ranked[:1], lane="可判定")


def generic_candidates() -> list[Candidate]:
    """四类常见竞争性解释（规则枚举不全，仅作模型输出的确定性兜底）。"""
    return [
        Candidate("病种结构变化", supporting=("病组分布变化",), gaps=("无历史基线",)),
        Candidate("结算口径调整", supporting=("统筹区口径版本变化",), gaps=("缺口径版本对照",)),
        Candidate("院内上报漏项", supporting=("费用分项缺列",), gaps=("缺病历侧证据",)),
        Candidate("期间错配", opposing=("期间键与批次一致",), gaps=()),
    ]
