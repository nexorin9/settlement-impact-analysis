"""T21 行级三锚点 + R2 依据不足拒判。"""
from decimal import Decimal
from settlement_impact.canonical import CostRow, EvidenceAnchor, PolicyClause, SettlementRow
from settlement_impact.core.anchors import (
    ANCHOR_COST, ANCHOR_POLICY, ANCHOR_SETTLEMENT,
    assemble_anchors, ensure_basis, missing_anchor_kinds,
)

def srow():
    return SettlementRow("L1","2026Q1","心血管内科","心梗","I21.9","CV13",Decimal("1000"),
        {"床位费":Decimal("1000")},"","","住院","常规","","",6)

def crow():
    return CostRow("2026Q1","H-XNK","心血管内科","5001","床位费",Decimal("1000"),"V1","CV13","v1",22)

def clause():
    return PolicyClause("§1","医保办发〔2021〕34号","清单规范","14 类费用分区","全科室","","v1","policy.md")

def test_three_anchors_assembled():
    anchors = assemble_anchors(srow(), [crow()], clause(), "feedback.xlsx", "cost.csv")
    kinds = {a.kind for a in anchors}
    assert kinds == {ANCHOR_SETTLEMENT, ANCHOR_COST, ANCHOR_POLICY}
    assert all(a.locator for a in anchors)

def test_anchor_locators_point_back_to_rows():
    anchors = assemble_anchors(srow(), [crow()], clause(), "feedback.xlsx", "cost.csv")
    by = {a.kind: a for a in anchors}
    assert "第6行" in by[ANCHOR_SETTLEMENT].locator
    assert "第22" in by[ANCHOR_COST].locator
    assert "§1" in by[ANCHOR_POLICY].locator
    assert "医保办发〔2021〕34号" in by[ANCHOR_POLICY].source_ref

def test_r2_rejects_when_no_anchor():
    ok, note = ensure_basis([])
    assert not ok and "R2" in note

def test_r2_allows_with_one_anchor():
    ok, _ = ensure_basis([assemble_anchors(srow(), [], clause(), "f", "c")[0]])
    assert ok

def test_missing_anchor_kinds_explicit():
    anchors = assemble_anchors(srow(), [], clause(), "f", "c")
    missing = missing_anchor_kinds(anchors)
    assert "缺院内成本表对应行" in missing
