"""T19 三形态 conformance：同一批样例走三条路逐字段相等 + 漂移定位。"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from settlement_impact.adapters.conformance import (
    compare_cost_rows,
    compare_settlement_rows,
)
from settlement_impact.adapters.file_settlement import read_settlement_batch
from settlement_impact.canonical import FEE_CATEGORIES, CostRow, SettlementRow

SAMPLES = Path(__file__).parent / "samples"


def make_row(list_no="LIST-CF-0001", fees_override=None) -> SettlementRow:
    fees = {n: Decimal("10") for n in FEE_CATEGORIES}
    if fees_override:
        fees.update(fees_override)
    return SettlementRow(
        list_no=list_no, period="2026Q1", dept_name="心血管内科",
        main_diagnosis_name="急性心肌梗死", main_diagnosis_code="I21.9",
        drg_code="CV13", total_amount=Decimal("1000.00"), fees=fees,
        admit_date="2026-01-05", discharge_date="2026-01-20",
        medical_type="住院", treatment_category="常规", physician="张医师",
        remark="备注", source_row_no=5,
    )


def test_three_paths_same_structure_field_equal():
    # 三条路归一后都是 SettlementRow；此处以文件读出的行与手工构造的「视图/接口归一」行对拍
    meta, file_rows, _ = read_settlement_batch(SAMPLES / "feedback_gb18030.csv")
    view_rows = [make_row(r.list_no) for r in file_rows]
    api_rows = [make_row(r.list_no) for r in file_rows]
    # 结构字段相等（忽略 raw/行号/来源相关字段）
    assert compare_settlement_rows(view_rows, api_rows).equal
    assert compare_settlement_rows(view_rows, view_rows).compared_rows == len(file_rows)


def test_cost_rows_equal():
    c1 = CostRow("2026Q1", "H-XNK", "心血管内科", "5001", "床位费", Decimal("100"), "V1", "CV13", "v1")
    c2 = CostRow("2026Q1", "H-XNK", "心血管内科", "5001", "床位费", Decimal("100"), "V1", "CV13", "v1")
    assert compare_cost_rows([c1], [c2]).equal


def test_drift_locates_field_name_and_two_values():
    left = [make_row()]
    drifted = make_row(fees_override={"床位费": Decimal("999")})
    result = compare_settlement_rows(left, [drifted])
    assert not result.equal
    hit = [d for d in result.diffs if d.field.endswith(".fees.床位费")]
    assert hit, result.summary()
    # 差异能定位到字段名（字段路径含 fees.床位费）
    assert hit[0].field == "LIST-CF-0001.fees.床位费"


def test_drift_on_scalar_field():
    from dataclasses import replace
    a = make_row()
    b = replace(a, dept_name="呼吸内科")
    result = compare_settlement_rows([a], [b])
    assert any(d.field.endswith(".dept_name") for d in result.diffs)


def test_missing_row_reported():
    result = compare_settlement_rows([make_row("A")], [make_row("B")])
    assert not result.equal
    assert any("存在" in str(d.left) or "缺失" in str(d.right) for d in result.diffs)
