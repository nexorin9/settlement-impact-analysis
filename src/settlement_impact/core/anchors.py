"""三处依据锚点装配 + 依据计数门（R2）。

每条差异必须同时绑定三处锚点：
  ① 结算清单原始行 ② 院内成本表对应行 ③ 制度条款原文（含文号）
锚点数少于 1 时按 R2 拒判，不出结论。
"""
from __future__ import annotations

from decimal import Decimal
from typing import Sequence

from ..canonical import (
    FEE_CATEGORIES,
    CostRow,
    EvidenceAnchor,
    PolicyClause,
    SettlementRow,
)

ANCHOR_SETTLEMENT = "settlement_row"
ANCHOR_COST = "cost_row"
ANCHOR_POLICY = "policy_clause"


def settlement_anchor(row: SettlementRow, source_name: str) -> EvidenceAnchor:
    """锚点①：结算清单原始行（带行号、列名与关键取值）。"""
    fee_parts = [
        f"{name}={row.fees.get(name, Decimal('0'))}"
        for name in FEE_CATEGORIES
        if row.fees.get(name, Decimal("0")) != 0
    ]
    excerpt = (
        f"结算清单流水号={row.list_no}；结算期间={row.period}；科别={row.dept_name}；"
        f"主要诊断={row.main_diagnosis_name}({row.main_diagnosis_code})；病组码={row.drg_code}；"
        f"金额合计={row.total_amount}；费用分项：{'、'.join(fee_parts) or '无'}"
    )
    return EvidenceAnchor(
        kind=ANCHOR_SETTLEMENT,
        label="结算清单原始行",
        source_ref=source_name,
        locator=f"第{row.source_row_no}行",
        excerpt=excerpt,
    )


def cost_anchor(cost_rows: Sequence[CostRow], source_name: str) -> EvidenceAnchor | None:
    """锚点②：院内成本表对应行（会计科目分项 + 小计 + 成本凭证号）。"""
    if not cost_rows:
        return None
    total = sum((r.amount for r in cost_rows), Decimal("0"))
    parts = [f"{r.account_code} {r.account_name}={r.amount}" for r in cost_rows]
    vouchers = "、".join(sorted({r.voucher_no for r in cost_rows}))
    return EvidenceAnchor(
        kind=ANCHOR_COST,
        label="院内成本表对应行",
        source_ref=source_name,
        locator=f"第{cost_rows[0].source_row_no}-{cost_rows[-1].source_row_no}行",
        excerpt=f"科室={cost_rows[0].dept_name}({cost_rows[0].dept_code})；{'、'.join(parts)}；小计={total}；凭证={vouchers}",
    )


def policy_anchor(clause: PolicyClause) -> EvidenceAnchor:
    """锚点③：制度条款原文（含文号）。"""
    return EvidenceAnchor(
        kind=ANCHOR_POLICY,
        label="制度条款原文",
        source_ref=f"{clause.doc_no}《{clause.title}》",
        locator=clause.clause_no,
        excerpt=clause.text,
    )


def assemble_anchors(
    row: SettlementRow,
    cost_rows: Sequence[CostRow],
    clause: PolicyClause,
    settlement_source: str,
    cost_source: str,
) -> tuple[EvidenceAnchor, ...]:
    """装配三处锚点；缺失的锚点不补位，留空由判定层记缺口。"""
    anchors: list[EvidenceAnchor] = [settlement_anchor(row, settlement_source)]
    cost = cost_anchor(cost_rows, cost_source)
    if cost is not None:
        anchors.append(cost)
    anchors.append(policy_anchor(clause))
    return tuple(anchors)


def ensure_basis(anchors: Sequence[EvidenceAnchor]) -> tuple[bool, str]:
    """R2 依据计数门：锚点数少于 1 → 拒判。

    返回 (是否可出结论, 缺口说明)。
    """
    if len(anchors) < 1:
        return False, "未绑定任何依据锚点，按 R2（国家医保局令第2号第三十六条）拒判不出结论"
    return True, ""


def missing_anchor_kinds(anchors: Sequence[EvidenceAnchor]) -> tuple[str, ...]:
    """指出三处锚点中缺了哪几处（供导出物显式标注，不静默省略）。"""
    kinds = {a.kind for a in anchors}
    gaps = []
    if ANCHOR_SETTLEMENT not in kinds:
        gaps.append("缺结算清单原始行")
    if ANCHOR_COST not in kinds:
        gaps.append("缺院内成本表对应行")
    if ANCHOR_POLICY not in kinds:
        gaps.append("缺制度条款原文")
    return tuple(gaps)
