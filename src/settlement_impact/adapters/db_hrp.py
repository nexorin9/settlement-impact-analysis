"""HRP 只读视图适配器（postgresql+asyncpg，SELECT-only）。

凭据全部从 $HRP_DB_* 环境变量读，无默认账号。业务通过 ``fetch_cost_rows`` 取数：
先经 SQL 守卫校验，失败路径可观测——连不上 / 字段改名 / 无权限 / 非 UTF-8，
各自映射错误码。视图不可用时不猜成本，相关差异标「待核实（缺数据）」。

真实连接用 asyncpg（可选导入，环境未装时只在真正连接时才报错）；
测试用本地协议替身（fetcher 注入），替身不是最终对接方式。
"""
from __future__ import annotations

import os
from decimal import Decimal, InvalidOperation
from typing import Awaitable, Callable, Mapping, Sequence

from ..canonical import CostRow
from ..config import HrpConfig, MissingConfigError
from ..errors import Issue
from .canonical import CostBatch
from .sql_guard import validate_select

# 成本视图期望列（字段名可能因院而异，改名时回显实际列名）
EXPECTED_COLUMNS: tuple[str, ...] = (
    "结算期间", "科室编码", "科室名称", "会计科目编码", "科目名称",
    "发生额", "成本凭证号", "病组码", "口径版本",
)

# fetcher 协议：传入 (dsn, sql) → 返回 (columns, rows) 或抛异常
Fetcher = Callable[[str, str], Awaitable[tuple[Sequence[str], Sequence[Sequence[object]]]]]


class HrpFetchError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def _default_sql() -> str:
    cols = ", ".join(EXPECTED_COLUMNS)
    return f"SELECT {cols} FROM hrp_cost_view WHERE 结算期间 IS NOT NULL"


async def _asyncpg_fetch(dsn: str, sql: str) -> tuple[Sequence[str], Sequence[Sequence[object]]]:
    """真实 asyncpg 取数：只读事务 + SELECT-only 已由守卫保证。"""
    try:
        import asyncpg  # type: ignore
    except ImportError as exc:  # pragma: no cover - 环境未装驱动时给出明确提示
        raise HrpFetchError("DB_UNREACHABLE", "未安装 asyncpg 驱动，无法连接 HRP 只读视图") from exc
    try:
        conn = await asyncpg.connect(dsn)
    except Exception as exc:
        raise HrpFetchError("DB_UNREACHABLE", f"只读视图连不上：{exc}") from exc
    try:
        trx = conn.transaction()
        await trx.start()
        try:
            records = await conn.fetch(sql)
            columns = list(records[0].keys()) if records else list(EXPECTED_COLUMNS)
            rows = [tuple(r.values()) for r in records]
            await trx.commit()
        except Exception:
            await trx.rollback()
            raise
    except HrpFetchError:
        raise
    except Exception as exc:
        msg = str(exc)
        if "permission denied" in msg.lower() or "access" in msg.lower():
            raise HrpFetchError("DB_NO_PERMISSION", f"只读账号无 SELECT 权限：{msg}") from exc
        if "column" in msg.lower() and "does not exist" in msg.lower():
            raise HrpFetchError("COLUMN_RENAMED", f"视图字段改名：{msg}") from exc
        raise HrpFetchError("DB_UNREACHABLE", f"只读视图查询失败：{msg}") from exc
    finally:
        await conn.close()
    return columns, rows


def _to_decimal(raw: object) -> Decimal | None:
    try:
        return Decimal(str(raw).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def _decode(value: object) -> str:
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HrpFetchError("DECODE_ERROR", "取数结果非 UTF-8，解码失败") from exc
    return "" if value is None else str(value)


def _map_rows(columns: Sequence[str], rows: Sequence[Sequence[object]], issues: list[Issue]) -> list[CostRow]:
    """按列名映射为 CostRow；缺列显式回显实际列名供人工映射。"""
    actual = set(columns)
    missing = [c for c in EXPECTED_COLUMNS if c not in actual]
    if missing:
        issues.append(Issue(
            "COLUMN_RENAMED",
            f"视图缺列 {missing}；实际列名为 {'、'.join(actual)}，请人工映射",
        ))
    index = {c: i for i, c in enumerate(columns)}

    def cell(row: Sequence[object], name: str) -> str:
        pos = index.get(name)
        if pos is None or pos >= len(row):
            return ""
        return _decode(row[pos])

    out: list[CostRow] = []
    for row_no, row in enumerate(rows, start=1):
        amount = _to_decimal(cell(row, "发生额") if "发生额" in index else None)
        if amount is None:
            issues.append(Issue("COERCION_FAILED", "发生额无法解析，该行不计入成本小计", row_no=row_no))
            continue
        out.append(CostRow(
            period=cell(row, "结算期间"),
            dept_code=cell(row, "科室编码"),
            dept_name=cell(row, "科室名称"),
            account_code=cell(row, "会计科目编码"),
            account_name=cell(row, "科目名称"),
            amount=amount,
            voucher_no=cell(row, "成本凭证号"),
            drg_code=cell(row, "病组码"),
            caliber_version=cell(row, "口径版本"),
            source_row_no=row_no,
        ))
    return out


async def fetch_cost_rows(
    sql: str | None = None,
    fetcher: Fetcher | None = None,
    config: HrpConfig | None = None,
) -> CostBatch:
    """取成本侧数据。失败不抛给业务层，而是返回带错误码的降级批次。"""
    issues: list[Issue] = []
    cfg = config or HrpConfig.from_env()
    missing = cfg.missing()
    if missing and fetcher is None:
        issues.append(Issue("DB_UNREACHABLE", "缺少 HRP 配置：" + "、".join(missing)))
        return CostBatch(rows=[], issues=issues, source="hrp_view")

    query = sql or _default_sql()
    guard = validate_select(query)
    if not guard.allowed:
        issues.append(Issue(guard.error_code or "SQL_NOT_ALLOWED", guard.reason))
        return CostBatch(rows=[], issues=issues, source="hrp_view")

    do_fetch = fetcher or _asyncpg_fetch
    try:
        columns, rows = await do_fetch(cfg.dsn, query)
    except HrpFetchError as exc:
        issues.append(Issue(exc.code, str(exc)))
        return CostBatch(rows=[], issues=issues, source="hrp_view")
    except Exception as exc:  # 替身可能抛通用异常，按错误文案归类
        msg = str(exc)
        if "permission" in msg.lower():
            code = "DB_NO_PERMISSION"
        elif "column" in msg.lower():
            code = "COLUMN_RENAMED"
        elif "decode" in msg.lower() or "utf" in msg.lower():
            code = "DECODE_ERROR"
        else:
            code = "DB_UNREACHABLE"
        issues.append(Issue(code, f"只读视图取数失败：{msg}"))
        return CostBatch(rows=[], issues=issues, source="hrp_view")

    try:
        cost_rows = _map_rows(columns, rows, issues)
    except HrpFetchError as exc:
        issues.append(Issue(exc.code, str(exc)))
        return CostBatch(rows=[], issues=issues, source="hrp_view")
    return CostBatch(rows=cost_rows, issues=issues, source="hrp_view")
