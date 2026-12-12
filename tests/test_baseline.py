"""分组基准表：版本比对、粒度上限、降级来源、官方案例接入。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from settlement_impact.dictionaries.baseline import (
    DEFAULT_GROUPING_VERSION,
    BaselineOutdatedError,
    build_domain_fallback_table,
    check_version,
    granularity_note,
    match_path,
)

ROOT = Path(__file__).parents[1]


def test_official_cases_28_reused_with_confidence():
    p = ROOT / "tests" / "gold" / "official_cases.jsonl"
    cases = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(cases) == 28
    assert all(c["case_id"] and c["confidence"] == "official" for c in cases)
    assert all(c["basis"] for c in cases)


def test_official_cases_cover_r3_r4_r7_r8_subjudgements():
    p = ROOT / "tests" / "gold" / "official_cases.jsonl"
    sources = {json.loads(l)["source_file"] for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}
    assert any("settlement_qc" in s for s in sources)  # R4 / R3 质控
    assert any("drg_mdc" in s for s in sources)        # R7 分组
    assert any("fraud_review" in s for s in sources)   # R8 违规分类


def test_table_scale_in_meta():
    table = build_domain_fallback_table()
    assert table.mdc_count == 26
    assert table.adrg_count == 376
    assert table.drg_count >= 52
    meta = table.meta()
    assert meta["mdc_count"] == 26 and meta["adrg_count"] == 376


def test_domain_fallback_not_empty():
    table = build_domain_fallback_table()
    assert table.source == "domain_fallback"
    assert len(table.entries) > 0  # 断网也不产出空表


def test_match_path_same_version():
    table = build_domain_fallback_table()
    entry = match_path("BR1", table, current_version=DEFAULT_GROUPING_VERSION)
    assert entry is not None
    assert entry.mdc == "MDCB"
    assert entry.adrg_type in {"外科", "内科", "非手术室操作"}


def test_version_mismatch_only_prompt_no_verdict():
    table = build_domain_fallback_table()
    with pytest.raises(BaselineOutdatedError) as exc:
        check_version("CHS-DRG-3.0", table)
    assert "基准待更新" in str(exc.value)


def test_adrg_detail_missing_marks_upper_bound():
    table = build_domain_fallback_table()
    entry = match_path("BR1", table, current_version=DEFAULT_GROUPING_VERSION)
    note = granularity_note(entry)
    assert "粒度上限" in note and "ADRG" in note


def test_group_code_unmatched_pending():
    table = build_domain_fallback_table()
    assert match_path("ZZ99", table, current_version=DEFAULT_GROUPING_VERSION) is None
    assert "待核实" in granularity_note(None)
