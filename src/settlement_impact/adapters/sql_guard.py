"""SQL SELECT-only 强校验器。

非 SELECT 开头、多语句、注释绕过、写操作特征一律拒绝，返回 SQL_NOT_ALLOWED。
这是 HRP 只读视图的硬约束，应用层校验 + 只读账号双保险。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 允许开头的语句关键字
_ALLOWED_START = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)
# 写操作 / DDL 特征（出现在任意位置都拒）
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|MERGE|"
    r"GRANT|REVOKE|COMMIT|ROLLBACK|VACUUM|ATTACH|DETACH|COPY)\b",
    re.IGNORECASE,
)
# 注释：-- 行注释与 /* */ 块注释
_LINE_COMMENT = re.compile(r"--[^\n]*")
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
# INTO 子句（SELECT ... INTO 也是写）
_SELECT_INTO = re.compile(r"\bINTO\b", re.IGNORECASE)


@dataclass(frozen=True)
class GuardResult:
    allowed: bool
    reason: str = ""
    error_code: str = ""

    @property
    def error(self) -> str:
        """拒绝时返回错误码，供错误码字典归集。"""
        return self.error_code if not self.allowed else ""


def validate_select(sql: str) -> GuardResult:
    """校验一条 SQL 是否为只读单语句 SELECT/WITH。"""
    if not isinstance(sql, str) or not sql.strip():
        return GuardResult(False, "SQL 为空", "SQL_NOT_ALLOWED")

    # 去注释后再检查：先剥掉注释，避免用注释夹带关键字绕过
    stripped = _BLOCK_COMMENT.sub(" ", sql)
    stripped = _LINE_COMMENT.sub(" ", stripped)

    if not _ALLOWED_START.match(stripped):
        return GuardResult(False, "仅允许 SELECT / WITH 开头的只读查询", "SQL_NOT_ALLOWED")
    if _FORBIDDEN.search(stripped):
        hit = _FORBIDDEN.search(stripped).group(0)
        return GuardResult(False, f"检测到写操作关键字 {hit}", "SQL_NOT_ALLOWED")
    if _SELECT_INTO.search(stripped):
        return GuardResult(False, "SELECT ... INTO 会写表，已拒绝", "SQL_NOT_ALLOWED")

    # 多语句：分号后还有非空内容即拒（允许结尾单个分号）
    parts = [p.strip() for p in stripped.split(";")]
    meaningful = [p for p in parts if p]
    if len(meaningful) > 1:
        return GuardResult(False, "拒绝多语句执行", "SQL_NOT_ALLOWED")
    return GuardResult(True)


def strip_comments(sql: str) -> str:
    """供测试与日志用：去掉注释后的 SQL。"""
    return _LINE_COMMENT.sub(" ", _BLOCK_COMMENT.sub(" ", sql)).strip()
