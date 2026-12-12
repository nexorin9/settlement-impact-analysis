"""T6 SQL SELECT-only 守卫：非 SELECT / 多语句 / 注释绕过 / 凭据来源。"""
from __future__ import annotations

import os

import pytest

from settlement_impact.adapters.sql_guard import strip_comments, validate_select
from settlement_impact.adapters.db_hrp import _default_sql
from settlement_impact.config import HrpConfig

FORBIDDEN_SQL = [
    "DELETE FROM hrp_cost_view",
    "UPDATE hrp_cost_view SET 发生额=0",
    "INSERT INTO hrp_cost_view VALUES (1)",
    "DROP TABLE hrp_cost_view",
    "ALTER TABLE t ADD COLUMN x int",
    "CREATE TABLE t (x int)",
    "SELECT * FROM t; DELETE FROM t",
    "SELECT 1; SELECT 2",
    "SELECT 1 INTO newtable",
    "-- comment\nDELETE FROM t",
    "/* SELECT */ DELETE FROM t",
    "SELECT * FROM (DELETE FROM t) x",
]


@pytest.mark.parametrize("sql", FORBIDDEN_SQL)
def test_forbidden_sql_rejected(sql):
    result = validate_select(sql)
    assert not result.allowed
    assert result.error_code == "SQL_NOT_ALLOWED"


def test_valid_select_allowed():
    assert validate_select("SELECT 结算期间, 发生额 FROM hrp_cost_view WHERE 结算期间='2026Q1'").allowed
    assert validate_select("SELECT * FROM v").allowed
    assert validate_select(_default_sql()).allowed


def test_with_cte_allowed():
    assert validate_select("WITH x AS (SELECT * FROM v) SELECT * FROM x").allowed


def test_comment_strip():
    assert strip_comments("SELECT 1 -- note") == "SELECT 1"


def test_credentials_only_from_env(monkeypatch):
    monkeypatch.delenv("HRP_DB_HOST", raising=False)
    monkeypatch.setenv("HRP_DB_USER", "env_user")
    monkeypatch.setenv("HRP_DB_PASSWORD", "env_pwd")
    cfg = HrpConfig.from_env()
    assert cfg.user == "env_user" and cfg.password == "env_pwd"
    assert "HRP_DB_HOST" in cfg.missing()
    assert "env_user" in cfg.dsn and "env_pwd" in cfg.dsn
