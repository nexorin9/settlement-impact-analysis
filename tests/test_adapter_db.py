"""T6 HRP 只读视图四类失败路径（本地协议替身，仅测数据层）。"""
from __future__ import annotations

import asyncio

import pytest

from settlement_impact.adapters.db_hrp import fetch_cost_rows
from settlement_impact.adapters.sql_guard import validate_select
from settlement_impact.config import HrpConfig

GOOD_COLS = list(__import__("settlement_impact.adapters.db_hrp", fromlist=["EXPECTED_COLUMNS"]).EXPECTED_COLUMNS)
GOOD_ROW = ["2026Q1", "H-XNK", "心血管内科", "5001", "床位费", "100.00", "V001", "CV13", "v1"]


def cfg():
    return HrpConfig(host="127.0.0.1", port="5432", user="ro", password="x", database="hrp")


async def ok_fetcher(dsn, sql):
    return GOOD_COLS, [GOOD_ROW]


async def unreachable(dsn, sql):
    raise TimeoutError("connection refused")


async def no_permission(dsn, sql):
    raise PermissionError("permission denied for table hrp_cost_view")


async def renamed(dsn, sql):
    raise ValueError('column "结算期间" does not exist')


async def bad_utf8(dsn, sql):
    row = list(GOOD_ROW)
    row[2] = b"\xff\xfe"  # 科室名称为非法 UTF-8 字节
    return GOOD_COLS, [row]


def run(fetcher):
    return asyncio.run(fetch_cost_rows(fetcher=fetcher, config=cfg()))


def test_ok_row_mapped_to_costrow():
    batch = run(ok_fetcher)
    assert not batch.degraded()
    assert len(batch.rows) == 1
    assert batch.rows[0].dept_code == "H-XNK"
    assert batch.rows[0].amount == __import__("decimal").Decimal("100.00")
    assert batch.source == "hrp_view"


def test_unreachable_degrades_no_guess():
    batch = run(unreachable)
    assert batch.degraded()
    assert any(i.code == "DB_UNREACHABLE" for i in batch.issues)


def test_no_permission_code():
    batch = run(no_permission)
    assert any(i.code == "DB_NO_PERMISSION" for i in batch.issues)


def test_column_renamed_echoes_actual_columns():
    batch = run(renamed)
    assert any(i.code == "COLUMN_RENAMED" for i in batch.issues)


def test_decode_error_code():
    batch = run(bad_utf8)
    assert any(i.code == "DECODE_ERROR" for i in batch.issues)


def test_non_select_short_circuits():
    batch = asyncio.run(fetch_cost_rows(sql="DELETE FROM t", fetcher=ok_fetcher, config=cfg()))
    assert batch.degraded()
    assert any(i.code == "SQL_NOT_ALLOWED" for i in batch.issues)


def test_missing_credentials_degrades():
    batch = asyncio.run(fetch_cost_rows(fetcher=None, config=HrpConfig()))
    assert any(i.code == "DB_UNREACHABLE" for i in batch.issues)
