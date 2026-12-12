"""T20 判定内核②：R5 勾稽 / R6 护栏 / R7 分组 / R8 分类。"""
from __future__ import annotations

import os
from dataclasses import replace
from decimal import Decimal

import pytest

from settlement_impact.canonical import FEE_CATEGORIES, BatchMeta, SettlementRow
from settlement_impact.core.rules import (
    r5_fee_reconciliation,
    r6_output_guard,
    r7_grouping_path,
    r8_violation_classify,
)
from settlement_impact.core.verdict import (
    VERDICT_CONSISTENT,
    VERDICT_DIFFERENT,
    VERDICT_EXCLUDED,
    VERDICT_PENDING,
)

META = BatchMeta(period="2026Q1", granularity="按季", region="示例", source_path="x.xlsx")


def make_row(total="1000", fee_sum="1000", **kw) -> SettlementRow:
    fees = {n: Decimal("0") for n in FEE_CATEGORIES}
    fees["床位费"] = Decimal(fee_sum)
    fees["西药费"] = Decimal("0")
    base = SettlementRow(
        list_no="L1", period="2026Q1", dept_name="心血管内科",
        main_diagnosis_name="急性心梗", main_diagnosis_code="I21.9", drg_code="CV13",
        total_amount=Decimal(total), fees=fees, admit_date="", discharge_date="",
        medical_type="住院", treatment_category="常规", physician="", remark="", source_row_no=1,
    )
    return replace(base, **kw)


# --- R5 ---
def test_r5_within_tolerance_consistent(monkeypatch):
    monkeypatch.setenv("FEE_RECONCILE_TOLERANCE", "0.01")
    out = r5_fee_reconciliation(make_row("1000.01", "1000.00"), META)
    assert out.verdict == VERDICT_CONSISTENT
    assert "经验推断" in out.basis_note
    assert out.basis.basis_status == "inferred"


def test_r5_beyond_tolerance_different(monkeypatch):
    monkeypatch.setenv("FEE_RECONCILE_TOLERANCE", "0.01")
    out = r5_fee_reconciliation(make_row("1120.00", "1000.00"), META)
    assert out.verdict == VERDICT_DIFFERENT and out.triggered
    assert " inferred" in f" {out.basis.basis_status}" or out.basis.basis_status == "inferred"


def test_r5_missing_columns_pending():
    out = r5_fee_reconciliation(make_row(missing_columns=("卫生材料费",)), META)
    assert out.verdict == VERDICT_PENDING


# --- R6 ---
def test_r6_guard_blocks_banned_field():
    out = r6_output_guard(make_row(raw={"考核扣款建议": "100元"}), META)
    assert out.verdict == VERDICT_EXCLUDED and "考核" in out.reason


def test_r6_clean_payload_ok():
    out = r6_output_guard(make_row(raw={"备注": "正常"}), META)
    assert out.verdict == VERDICT_CONSISTENT


# --- R7 ---
def test_r7_group_ok_marks_granularity_upper_bound():
    out = r7_grouping_path(make_row(drg_code="CV13"), META)
    assert out.verdict == VERDICT_CONSISTENT
    assert "粒度上限" in out.reason


def test_r7_unmatchable_pending():
    out = r7_grouping_path(make_row(drg_code="ZZ99", group_matchable=False), META)
    assert out.verdict == VERDICT_PENDING


# --- R8 ---
def test_r8_classify_only_no_verdict_wording():
    out = r8_violation_classify(make_row(remark="疑似重复收费，待核实"), META)
    assert "重复收费" in out.reason
    assert "人工复核" in out.reason
    assert "认定" not in out.reason or "不作违规认定" in out.reason
    assert out.verdict == VERDICT_CONSISTENT  # 只分类，不产生差异结论


def test_r8_no_feature():
    out = r8_violation_classify(make_row(remark="常规结算"), META)
    assert out.verdict == VERDICT_CONSISTENT and not out.triggered
