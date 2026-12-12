"""T37 脏数据形态：编码探测 / 合并展开 / 行数守恒 / 错误码归集。"""
from settlement_impact.core.cleaning import (
    detect_encoding, collect_error_codes, merge_error_reports,
    expand_merged_column, normalize_row_count, CleanReport,
)
from settlement_impact.errors import Issue

def test_gb18030_rare_char_decode():
    data = "心血管内科".encode("gb18030")
    text, enc = detect_encoding(data)
    assert text == "心血管内科" and enc == "gb18030"

def test_utf8_decode_first():
    text, enc = detect_encoding("测试".encode("utf-8"))
    assert enc == "utf-8-sig" and "测试" in text

def test_merge_expand_downfill():
    vals, n = expand_merged_column(["心血管内科", "", "", "呼吸内科", ""])
    assert vals == ["心血管内科","心血管内科","心血管内科","呼吸内科","呼吸内科"]
    assert n == 3

def test_row_count_conservation():
    kept, skipped = normalize_row_count(100, 7)
    assert kept == 93 and kept + skipped == 100

def test_error_code_aggregation_with_rows():
    issues = [Issue("MISSING_COLUMN","x",row_no=9), Issue("MISSING_COLUMN","y",row_no=12),
              Issue("DIRTY_ROW_SKIPPED","z",row_no=10)]
    rep = merge_error_reports(CleanReport(total_rows=10, kept_rows=9), issues)
    assert rep.error_codes["MISSING_COLUMN"] == 2
    assert rep.code_rows["MISSING_COLUMN"] == [9,12]
    assert "行数守恒" in rep.summary()
