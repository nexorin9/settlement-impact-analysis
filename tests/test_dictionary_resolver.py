"""字典桥接：列名漂移、歧义拒绝、未匹配清单、经验推断标注。"""
from __future__ import annotations

from pathlib import Path

import pytest

from settlement_impact.dictionaries.loader import load_dict_csv, load_dict_dir
from settlement_impact.dictionaries.resolver import (
    BridgeKey,
    DictionaryResolver,
    silent_pick_count,
)
from settlement_impact.dictionaries.schema import DictEntry, FEE_14

FIX = Path(__file__).parent / "fixtures" / "dict"


def test_column_drift_alias_resolved_and_unrecognized_listed():
    report = load_dict_csv(FIX / "fee_mapping.csv")
    assert len(report.entries) == 2
    assert report.entries[0].mapping_kind == FEE_14
    assert "未识别列" in report.unrecognized_columns


def test_missing_required_column_raises(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("foo,bar\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_dict_csv(p)
    assert "缺必需列" in str(exc.value)


def test_one_to_many_is_ambiguous_no_silent_pick():
    report = load_dict_csv(FIX / "dept_mapping.csv")
    resolver = DictionaryResolver(report.entries)
    result = resolver.resolve("dept_code", "普外科")
    assert result.status == "AMBIGUOUS"
    assert set(result.targets) == {"H-PWK", "H-PWK2"}
    assert silent_pick_count([result]) == 0


def test_many_to_one_is_ambiguous_reverse():
    report = load_dict_csv(FIX / "dept_mapping.csv")
    resolver = DictionaryResolver(report.entries)
    result = resolver.resolve_reverse("dept_code", "H-UNK")
    assert result.status == "AMBIGUOUS"
    assert len(result.targets) == 2


def test_ok_and_unmatched():
    report = load_dict_csv(FIX / "dept_mapping.csv")
    resolver = DictionaryResolver(report.entries)
    assert resolver.resolve("dept_code", "心血管内科").status == "OK"
    unmatched = resolver.resolve("dept_code", "不存在的科")
    assert unmatched.status == "UNMATCHED"


def test_bridge_key_dept_level():
    report = load_dict_csv(FIX / "dept_mapping.csv")
    resolver = DictionaryResolver(report.entries)
    result = resolver.resolve_bridge(BridgeKey("2026Q1", "肿瘤科", ("CV13",)))
    assert result.ok and result.targets == ("H-ZLK",)


def test_unmatched_report_lists_ambiguous():
    report = load_dict_dir(FIX)
    resolver = DictionaryResolver(report.entries)
    rep = resolver.unmatched_report()
    assert any("普外科" in k and "AMBIGUOUS" in v for k, v in rep.items())


def test_inferred_entries_marked_explicitly():
    report = load_dict_csv(FIX / "dept_mapping.csv")
    assert all(e.basis_status == "inferred" for e in report.entries)


def test_14fee_template_all_inferred():
    tpl = Path(__file__).parents[1] / "src" / "settlement_impact" / "dictionaries" / "bridge_14fees.csv"
    report = load_dict_csv(tpl)
    assert len(report.entries) == 14
    assert all(e.basis_status == "inferred" for e in report.entries)
