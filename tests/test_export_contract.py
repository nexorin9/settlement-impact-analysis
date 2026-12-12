"""T44 CSV 导出契约：列序固定 / 状态枚举可回读 / 字节一致 / 依据摘要含行号条款号。"""
import csv
from pathlib import Path

import pytest

from settlement_impact.export_contract import (
    EXPORT_CONTRACT_COLUMNS, STATE_LABELS, VALID_STATES, REVERSE_STATE_LABELS,
    export_contract_csv, export_bytes, content_hash, normalize_row,
)


def sample_rows():
    return [
        {
            "结算期间": "2026Q1", "科室": "心血管内科", "病组码": "CV13",
            "金额合计": "1200.00", "院内成本额": "1080.00", "差额": "-120.00",
            "差异类型": "费用勾稽差异", "归因候选数": 2, "状态": "待核实",
            "anchors": [
                {"label": "结算清单原始行", "source_ref": "feedback.xlsx", "locator": "第6行"},
                {"label": "制度条款原文", "source_ref": "医保办发〔2021〕34号", "locator": "§1"},
            ],
        },
        {
            "结算期间": "2026Q1", "科室": "呼吸内科", "病组码": "BR21",
            "金额合计": "980.50", "院内成本额": "", "差额": "0.00",
            "状态": "可判定-一致", "确认人": "", "确认时间": "",
        },
    ]


def test_columns_fixed_order():
    assert EXPORT_CONTRACT_COLUMNS == (
        "结算期间", "科室", "病组码", "金额合计", "院内成本额", "差额",
        "差异类型", "归因候选数", "状态", "依据摘要", "确认人", "确认时间",
    )


def test_state_enum_reversible():
    assert set(STATE_LABELS) == VALID_STATES == {"可判定-差异", "可判定-一致", "待核实", "应排除"}
    assert all(REVERSE_STATE_LABELS[v] == k for k, v in STATE_LABELS.items())


def test_export_csv_header_and_rows(tmp_path):
    p = export_contract_csv(sample_rows(), tmp_path / "list.csv")
    with p.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert tuple(rows[0]) == EXPORT_CONTRACT_COLUMNS
    assert len(rows) == 3
    assert rows[1][1] == "心血管内科"


def test_basis_summary_has_locator_and_clause():
    norm = normalize_row(sample_rows()[0])
    assert "第6行" in norm["依据摘要"]
    assert "§1" in norm["依据摘要"] and "医保办发〔2021〕34号" in norm["依据摘要"]


def test_money_two_decimals_empty_blank():
    norm = normalize_row(sample_rows()[1])
    assert norm["金额合计"] == "980.50"
    assert norm["院内成本额"] == ""  # 空值留空，不写 0


def test_two_exports_byte_identical():
    rows = sample_rows()
    assert export_bytes(rows) == export_bytes(rows)
    assert content_hash(rows) == content_hash(rows)


def test_utf8_bom():
    raw = export_bytes(sample_rows())
    assert raw.startswith(b"\xef\xbb\xbf")


def test_state_readable():
    norm = normalize_row({"状态": "待核实"})
    assert norm["状态"] in VALID_STATES
