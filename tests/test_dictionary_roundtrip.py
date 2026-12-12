"""T38 未匹配清单 → 回填 → 重解析闭环。"""
from pathlib import Path
import pytest
from settlement_impact.dictionaries.schema import DictEntry
from settlement_impact.dictionaries.unmatched import (
    UnmatchedItem, export_unmatched_csv, roundtrip,
)

def original():
    return [DictEntry("dept_code","心血管内科","H-XNK","v1","2026-01","inferred")]

def test_export_unmatched_csv(tmp_path):
    items = [UnmatchedItem("未知科","2026Q1",3,("H-XNK",),"UNMATCHED")]
    p = export_unmatched_csv(items, tmp_path/"unmatched.csv")
    text = p.read_text(encoding="utf-8-sig")
    assert "原始取值" in text and "未知科" in text

def test_roundtrip_reduces_unmatched(tmp_path):
    maint = tmp_path/"maint.csv"
    maint.write_text("mapping_kind,source_value,target_value,version,effective_from,basis_status\n"
                     "dept_code,未匹配科,H-NEW,v1,2026-01,inferred\n", encoding="utf-8")
    items = [UnmatchedItem("未匹配科","2026Q1",2,(),"UNMATCHED")]
    result = roundtrip(items, original(), maint)
    assert result.improved
    assert result.before == 1 and result.after == 0
    assert len(result.reclassified) == 1

def test_backfill_ambiguous_not_silently_picked(tmp_path):
    maint = tmp_path/"maint.csv"
    maint.write_text("mapping_kind,source_value,target_value,version,effective_from,basis_status\n"
                     "dept_code,歧义科,H-A,v1,2026-01,inferred\n"
                     "dept_code,歧义科,H-B,v1,2026-01,inferred\n", encoding="utf-8")
    items = [UnmatchedItem("歧义科","2026Q1",1,(),"AMBIGUOUS",new_value="歧义科")]
    result = roundtrip(items, [], maint)
    assert not result.improved
    assert any("无法映射" in i.status or i.status == "AMBIGUOUS" for i in result.still_unmatched)
