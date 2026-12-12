"""T8 判定内核①：四值判定 + R1/R3/R4 正例反例，依据带文号。"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from settlement_impact.canonical import FEE_CATEGORIES, BatchMeta, SettlementRow
from settlement_impact.core.rules import (
    r1_period_alignment,
    r3_evidence_source_whitelist,
    r4_list_hardcheck,
)
from settlement_impact.core.verdict import (
    VERDICT_CONSISTENT,
    VERDICT_EXCLUDED,
    VERDICT_PENDING,
)

META = BatchMeta(period="2026Q1", granularity="按季", region="示例", source_path="x.xlsx")


def row(**kw) -> SettlementRow:
    fees = {n: Decimal("0") for n in FEE_CATEGORIES}
    fees["床位费"] = Decimal("1000")
    base = SettlementRow(
        list_no="L1", period="2026Q1", dept_name="心血管内科",
        main_diagnosis_name="急性心梗", main_diagnosis_code="I21.9", drg_code="CV13",
        total_amount=Decimal("1000"), fees=fees, admit_date="", discharge_date="",
        medical_type="住院", treatment_category="常规", physician="", remark="", source_row_no=1,
    )
    return replace(base, **kw)


def assert_basis(outcome):
    assert outcome.basis.doc_no
    assert outcome.basis.clause
    assert outcome.basis.quote


# --- R1 ---
def test_r1_aligned():
    out = r1_period_alignment(row(), META)
    assert out.verdict == VERDICT_CONSISTENT and not out.triggered
    assert_basis(out)


def test_r1_period_conflict_pending():
    out = r1_period_alignment(row(period="2026-02"), META)
    assert out.verdict == VERDICT_PENDING and out.triggered
    assert_basis(out)


def test_r1_missing_period_pending():
    out = r1_period_alignment(row(period=""), META)
    assert out.verdict == VERDICT_PENDING


# --- R3 ---
def test_r3_whitelist_ok():
    out = r3_evidence_source_whitelist(row(diagnosis_source="结算清单"), META)
    assert out.verdict == VERDICT_CONSISTENT and not out.triggered
    assert_basis(out)


def test_r3_homepage_source_pending():
    out = r3_evidence_source_whitelist(row(diagnosis_source="病案首页"), META)
    assert out.verdict == VERDICT_PENDING and "白名单" in out.reason
    assert "证据来源不符" in out.gaps
    assert_basis(out)


# --- R4 ---
def test_r4_hardcheck_ok():
    out = r4_list_hardcheck(row(), META)
    assert out.verdict == VERDICT_CONSISTENT and not out.triggered
    assert_basis(out)


@pytest.mark.parametrize("kw", [
    {"main_diagnosis_count": 0},
    {"main_procedure_count": 2},
    {"discharge_mode": "2", "receiving_facility_name": "", "receiving_facility_code": ""},
])
def test_r4_hardcheck_excluded(kw):
    out = r4_list_hardcheck(row(**kw), META)
    assert out.verdict == VERDICT_EXCLUDED and out.triggered
    assert out.gaps
    assert_basis(out)


def test_r4_discharge_2_with_facility_ok():
    out = r4_list_hardcheck(
        row(discharge_mode="2", receiving_facility_name="上级医院", receiving_facility_code="H001"), META
    )
    assert out.verdict == VERDICT_CONSISTENT
