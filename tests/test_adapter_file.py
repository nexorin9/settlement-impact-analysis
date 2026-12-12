"""T5 取数适配层①：文件投递的现场真坑与失败路径。"""
from __future__ import annotations

from pathlib import Path

import pytest

from settlement_impact.adapters.file_settlement import read_settlement_batch
from settlement_impact.adapters.fingerprint import FingerprintRegistry, fingerprint

SAMPLES = Path(__file__).parent / "samples"


def test_gb18030_csv_read_with_encoding_recorded():
    meta, rows, issues = read_settlement_batch(SAMPLES / "feedback_gb18030.csv")
    assert meta.encoding == "gb18030"
    assert len(rows) == 3
    assert rows[0].list_no == "LIST-ADP-0001"
    assert rows[0].dept_name == "心血管内科"


def test_multiheader_xlsx_header_detected():
    xlsx = SAMPLES / "feedback_multiheader.xlsx"
    meta, rows, issues = read_settlement_batch(xlsx)
    assert meta.header_row_no >= 3  # 说明行之上
    assert meta.period == "2026Q1"
    assert meta.granularity == "按季"
    assert len(rows) == 3


def test_merged_cell_xlsx_downfilled():
    xlsx = SAMPLES / "feedback_merged.xlsx"
    if not xlsx.exists():
        pytest.skip("合并单元格样例未生成")
    meta, rows, issues = read_settlement_batch(xlsx)
    depts = {r.dept_name for r in rows}
    assert "" not in depts  # 合并单元格已向下填充，无空科别


def test_missing_column_recorded_with_row_no():
    meta, rows, issues = read_settlement_batch(SAMPLES / "feedback_missing_col.csv")
    codes = {(i.code, i.row_no) for i in issues}
    assert any(code == "MISSING_COLUMN" and row_no > 0 for code, row_no in codes)


def test_overlong_field_preserved():
    csvp = SAMPLES / "feedback_overlong.csv"
    if not csvp.exists():
        pytest.skip("超长字段样例未生成")
    meta, rows, issues = read_settlement_batch(csvp)
    assert any(len(r.remark) > 2000 for r in rows)


def test_fingerprint_idempotent(tmp_path):
    f = tmp_path / "batch.csv"
    f.write_text("a,b\n1,2\n", encoding="utf-8")
    fp = fingerprint(f)
    reg = FingerprintRegistry()
    assert reg.register(fp) is True
    assert reg.register(fp) is False
    assert reg.is_duplicate(fp)
    assert len(reg) == 1


def test_fingerprint_persists_across_restart(tmp_path):
    f = tmp_path / "batch.csv"
    f.write_text("a,b\n1,2\n", encoding="utf-8")
    fp = fingerprint(f)
    store = tmp_path / "fp.json"
    FingerprintRegistry(store).register(fp)
    assert FingerprintRegistry(store).is_duplicate(fp)
