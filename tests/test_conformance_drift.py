"""T19 conformance 漂移定位：某一路多取字段或改字段名时定位到字段而非整批丢弃。"""
from __future__ import annotations

from decimal import Decimal

from settlement_impact.adapters.conformance import (
    compare_cost_rows,
    compare_settlement_rows,
)
from settlement_impact.canonical import FEE_CATEGORIES, CostRow, SettlementRow
from tests.test_conformance import make_row


def test_extra_fee_item_located_not_batch_dropped():
    """接口归一时多取了一个费用子项，只对拍定位到该子项，同批其余行不受影响。"""
    normal = make_row("LIST-A")
    extra = make_row("LIST-A")
    extra.fees["附加费用"] = Decimal("5.00")  # 某一路多取一个子字段
    other = make_row("LIST-B")  # 同批未漂移的行
    result = compare_settlement_rows([normal, other], [extra, other])
    hits = [d for d in result.diffs if d.field.endswith(".fees.附加费用")]
    assert hits, result.summary()
    # 未漂移的 LIST-B 不出现在差异里，证明没有整批丢弃
    assert not any("LIST-B" in d.field for d in result.diffs)


def test_renamed_scalar_field_located():
    """字段名映射漂移（科室名被换）定位到 dept_name 字段。"""
    a = make_row()
    from dataclasses import replace
    b = replace(a, dept_name="呼吸内科")
    result = compare_settlement_rows([a], [b])
    assert any(d.field.endswith(".dept_name") for d in result.diffs)
    assert all(d.field for d in result.diffs), "差异必须带字段名"


def test_cost_row_drift_locates_field():
    """成本侧某一路发生额漂移，定位到 amount 字段而非整批。"""
    c1 = CostRow("2026Q1", "H-XNK", "心血管内科", "5001", "床位费", Decimal("100"), "V1", "CV13", "v1")
    c2 = CostRow("2026Q1", "H-XNK", "心血管内科", "5001", "床位费", Decimal("120"), "V1", "CV13", "v1")
    result = compare_cost_rows([c1], [c2])
    assert not result.equal
    assert any("amount" in d.field for d in result.diffs), result.summary()
